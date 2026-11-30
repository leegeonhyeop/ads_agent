import { refreshCardPhotos } from '@/lib/ad-agent/agent';
import { fetchPhoto } from '@/lib/ad-agent/places';
import { isValidPhotoName } from '@/lib/ad-agent/photo-name';
import { getStore } from '@/lib/ad-agent/store';
import { errorResponse, json } from '@/lib/ad-agent/http';

export const runtime = 'nodejs';

const imageResponse = (res: Response) =>
  new Response(res.body, {
    headers: {
      'content-type': res.headers.get('content-type') ?? 'image/jpeg',
      'cache-control': 'public, max-age=86400',
    },
  });

/**
 * GET ?name=places/.../photos/...&w=400 → image bytes. Keeps the API key on the server.
 * Google photo names expire: on a 4xx we re-resolve the ad's photos from its place ID once and retry.
 */
export async function GET(req: Request) {
  const params = new URL(req.url).searchParams;
  const name = params.get('name') ?? '';
  if (!isValidPhotoName(name)) return json({ error: '사진 이름이 올바르지 않아요' }, 400);
  const w = Math.min(1200, Math.max(100, Number.parseInt(params.get('w') ?? '400', 10) || 400));
  const opts = { apiKey: process.env.GOOGLE_PLACES_API_KEY ?? '', fetchFn: fetch };

  try {
    const store = getStore();
    const card = (await store.list()).find((c) => c.photoName === name || c.photoCandidates.some((p) => p.name === name));
    if (!card) return json({ error: '사진을 찾지 못했어요' }, 404);

    const res = await fetchPhoto(name, w, opts);
    if (res.ok && res.body) return imageResponse(res);
    if (res.status < 400 || res.status >= 500) return json({ error: '사진을 불러오지 못했어요' }, 502);

    // Stale photo name → refresh this ad's photos and serve the replacement.
    const wasChosen = card.photoName === name;
    const index = card.photoCandidates.findIndex((p) => p.name === name);
    const refreshed = await refreshCardPhotos(card, store, opts);
    const replacement = wasChosen ? refreshed.photoName : refreshed.photoCandidates[index]?.name ?? null;
    if (!replacement) return json({ error: '사진이 더 이상 없어요' }, 404);

    const retry = await fetchPhoto(replacement, w, opts);
    return retry.ok && retry.body ? imageResponse(retry) : json({ error: '사진을 불러오지 못했어요' }, 502);
  } catch (e) {
    return errorResponse(e);
  }
}

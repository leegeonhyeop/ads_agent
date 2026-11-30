import { fetchPhoto } from '@/lib/ad-agent/places';
import { isKnownPhoto, isValidPhotoName } from '@/lib/ad-agent/photo-name';
import { getStore } from '@/lib/ad-agent/store';
import { errorResponse, json } from '@/lib/ad-agent/http';

export const runtime = 'nodejs';

/** GET ?name=places/.../photos/...&w=400 → image bytes. Keeps the API key on the server. */
export async function GET(req: Request) {
  const params = new URL(req.url).searchParams;
  const name = params.get('name') ?? '';
  if (!isValidPhotoName(name)) return json({ error: '사진 이름이 올바르지 않아요' }, 400);
  const w = Math.min(1200, Math.max(100, Number.parseInt(params.get('w') ?? '400', 10) || 400));

  try {
    if (!isKnownPhoto(name, await getStore().list())) return json({ error: '사진을 찾지 못했어요' }, 404);
    const res = await fetchPhoto(name, w, { apiKey: process.env.GOOGLE_PLACES_API_KEY ?? '', fetchFn: fetch });
    if (!res.ok || !res.body) return json({ error: '사진을 불러오지 못했어요' }, 502);
    return new Response(res.body, {
      headers: {
        'content-type': res.headers.get('content-type') ?? 'image/jpeg',
        'cache-control': 'public, max-age=86400',
      },
    });
  } catch (e) {
    return errorResponse(e);
  }
}

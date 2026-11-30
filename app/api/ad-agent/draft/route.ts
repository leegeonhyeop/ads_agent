import { createDraft, getStore } from '@/lib/ad-agent';
import { errorResponse, json, requireAdmin } from '@/lib/ad-agent/http';

export const runtime = 'nodejs';
export const maxDuration = 60;

/** POST { input: "가게 URL 또는 주소" } → 201 draft AdCard (admin only) */
export async function POST(req: Request) {
  const denied = requireAdmin(req);
  if (denied) return denied;
  try {
    const body = (await req.json().catch(() => ({}))) as { input?: unknown };
    const card = await createDraft(typeof body.input === 'string' ? body.input : '', {
      placesKey: process.env.GOOGLE_PLACES_API_KEY ?? '',
      geminiKey: process.env.GEMINI_API_KEY || undefined,
      geminiModel: process.env.GEMINI_MODEL || undefined,
      fetchFn: fetch,
      store: getStore(),
    });
    return json(card, 201);
  } catch (e) {
    return errorResponse(e);
  }
}

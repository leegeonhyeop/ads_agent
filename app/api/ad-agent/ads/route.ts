import { getStore } from '@/lib/ad-agent';
import { isAdmin } from '@/lib/ad-agent/auth';
import { errorResponse, json, toPublic, unauthorized } from '@/lib/ad-agent/http';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

/**
 * GET → published ads (public fields only), newest first.
 * GET ?all=1 with admin password → every ad with all fields.
 */
export async function GET(req: Request) {
  try {
    const all = new URL(req.url).searchParams.get('all') === '1';
    const cards = (await getStore().list()).sort((a, b) => b.createdAt.localeCompare(a.createdAt));
    if (all) {
      if (!isAdmin(req)) return unauthorized();
      return json(cards);
    }
    return json(cards.filter((c) => c.status === 'published').map(toPublic));
  } catch (e) {
    return errorResponse(e);
  }
}

import { getStore, updateAd, type AdPatch } from '@/lib/ad-agent';
import { errorResponse, json, requireAdmin } from '@/lib/ad-agent/http';

export const runtime = 'nodejs';

type Ctx = { params: Promise<{ id: string }> };

/** PATCH { headline?, photoName?, status? } (admin only) */
export async function PATCH(req: Request, ctx: Ctx) {
  const denied = requireAdmin(req);
  if (denied) return denied;
  try {
    const { id } = await ctx.params;
    const body = (await req.json().catch(() => ({}))) as Record<string, unknown>;
    const patch: AdPatch = {};
    if ('headline' in body) patch.headline = String(body.headline ?? '');
    if ('photoName' in body) patch.photoName = body.photoName === null ? null : String(body.photoName);
    if ('status' in body) patch.status = body.status as AdPatch['status'];
    return json(await updateAd(id, patch, getStore()));
  } catch (e) {
    return errorResponse(e);
  }
}

/** DELETE (admin only) → 204, or 404 if missing */
export async function DELETE(req: Request, ctx: Ctx) {
  const denied = requireAdmin(req);
  if (denied) return denied;
  try {
    const { id } = await ctx.params;
    const removed = await getStore().remove(id);
    return removed ? new Response(null, { status: 204 }) : json({ error: '광고를 찾지 못했어요' }, 404);
  } catch (e) {
    return errorResponse(e);
  }
}

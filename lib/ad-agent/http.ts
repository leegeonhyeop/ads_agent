import { isAdmin } from './auth';
import { AdAgentError, type AdCard, type PublicAdCard } from './types';

export const json = (body: unknown, status = 200) => Response.json(body, { status });

export const unauthorized = () => json({ error: '관리자 비밀번호가 맞지 않아요' }, 401);

export function requireAdmin(req: Request): Response | null {
  return isAdmin(req) ? null : unauthorized();
}

export function errorResponse(e: unknown): Response {
  if (e instanceof AdAgentError) return json({ error: e.message }, e.status);
  console.error('[ad-agent] unexpected error', e);
  return json({ error: '잠시 후 다시 시도해 주세요' }, 500);
}

export function toPublic(card: AdCard): PublicAdCard {
  const { photoCandidates: _c, sourceInput: _s, ...rest } = card;
  return rest;
}

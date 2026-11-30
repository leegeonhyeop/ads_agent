import { timingSafeEqual } from 'node:crypto';

/**
 * Simple admin check: header `x-admin-password` must equal env ADMIN_PASSWORD.
 * ★ 교체 지점: 팀원 사이트에 로그인 기능이 있으면 그 세션 확인으로 바꾸세요.
 */
export function isAdmin(req: Request): boolean {
  const expected = process.env.ADMIN_PASSWORD;
  if (!expected) return false;
  const given = req.headers.get('x-admin-password') ?? '';
  const a = Buffer.from(given, 'utf8');
  const b = Buffer.from(expected, 'utf8');
  return a.length === b.length && timingSafeEqual(a, b);
}

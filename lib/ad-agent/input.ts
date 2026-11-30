import { AdAgentError } from './types';

export type ClassifiedInput = { kind: 'url'; url: string } | { kind: 'address'; text: string };

const DOMAIN_LIKE = /^(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}(\/\S*)?$/i;

export function classifyInput(raw: string): ClassifiedInput {
  const text = (raw ?? '').trim();
  if (!text) throw new AdAgentError('주소나 사이트를 넣어 주세요', 400);
  if (/^https?:\/\//i.test(text)) return { kind: 'url', url: text };
  if (!/\s/.test(text) && DOMAIN_LIKE.test(text)) return { kind: 'url', url: `https://${text}` };
  return { kind: 'address', text };
}

const ENTITIES: Record<string, string> = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' };

function decodeEntities(s: string): string {
  return s.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (m, code: string) => {
    if (code[0] === '#') {
      const n = code[1].toLowerCase() === 'x' ? parseInt(code.slice(2), 16) : parseInt(code.slice(1), 10);
      return Number.isFinite(n) ? String.fromCodePoint(n) : m;
    }
    return ENTITIES[code.toLowerCase()] ?? m;
  });
}

function metaContent(html: string, prop: string): string | null {
  const tags = html.match(/<meta\b[^>]*>/gi) ?? [];
  for (const tag of tags) {
    const key = tag.match(/\b(?:property|name)\s*=\s*["']([^"']+)["']/i)?.[1];
    if (key?.toLowerCase() !== prop) continue;
    const content = tag.match(/\bcontent\s*=\s*"([^"]*)"|\bcontent\s*=\s*'([^']*)'/i);
    const value = content?.[1] ?? content?.[2];
    if (value?.trim()) return decodeEntities(value.trim());
  }
  return null;
}

export function extractSiteInfo(html: string): { title: string | null; siteName: string | null; ogImage: string | null } {
  const rawTitle = html.match(/<title[^>]*>([\s\S]*?)<\/title>/i)?.[1]?.trim();
  return {
    title: metaContent(html, 'og:title') ?? (rawTitle ? decodeEntities(rawTitle) : null),
    siteName: metaContent(html, 'og:site_name'),
    ogImage: metaContent(html, 'og:image'),
  };
}

const UNREADABLE = '이 링크에서 가게 정보를 못 읽었어요. 가게 주소를 넣어 주세요';
const PLATFORM = '인스타·네이버·카카오 같은 플랫폼 링크는 가게 이름을 알 수 없어요. "상호명 + 동네"나 가게 주소를 넣어 주세요';

/** Hosts whose pages describe the platform, not the shop (would search Places for "Instagram" etc.). */
const PLATFORM_HOSTS = [
  'instagram.com', 'naver.me', 'naver.com', 'kakao.com', 'kakao.co.kr', 'daum.net', 'linktr.ee',
  'facebook.com', 'fb.me', 'youtube.com', 'youtu.be', 'tiktok.com', 'x.com', 'twitter.com',
  'google.com', 'goo.gl', 'baemin.com', 'yogiyo.co.kr', 'coupangeats.com', 'catchtable.co.kr',
];

export function isPlatformUrl(url: string): boolean {
  let host: string;
  try {
    host = new URL(url).hostname.toLowerCase();
  } catch {
    return false;
  }
  return PLATFORM_HOSTS.some((h) => host === h || host.endsWith(`.${h}`));
}

const GENERIC_NAMES = new Set(
  ['instagram', 'naver', '네이버', '네이버 지도', '네이버지도', 'naver map', '카카오맵', 'kakaomap', '카카오', 'kakao',
    'daum', '다음', 'facebook', 'youtube', 'linktree', 'home', 'homepage', '홈', '홈페이지', 'index', 'main', '메인', 'welcome']
    .map((n) => n.toLowerCase()),
);

const isGenericName = (name: string) => GENERIC_NAMES.has(name.trim().toLowerCase());

export async function resolveSearchQuery(raw: string, fetchFn: typeof fetch): Promise<string> {
  const input = classifyInput(raw);
  if (input.kind === 'address') return input.text;
  if (isPlatformUrl(input.url)) throw new AdAgentError(PLATFORM, 422);

  let html: string;
  try {
    const res = await fetchFn(input.url, {
      redirect: 'follow',
      signal: AbortSignal.timeout(5000),
      headers: { 'user-agent': 'Mozilla/5.0 (compatible; HonbapAdAgent/1.0)', accept: 'text/html' },
    });
    const type = res.headers.get('content-type') ?? '';
    if (!res.ok || !type.includes('text/html')) throw new Error(`status ${res.status} ${type}`);
    html = (await res.text()).slice(0, 500_000);
  } catch (e) {
    console.warn('[ad-agent] site fetch failed', input.url, e);
    throw new AdAgentError(UNREADABLE, 422);
  }

  const info = extractSiteInfo(html);
  const name = [info.siteName, info.title].find((n): n is string => !!n && !isGenericName(n));
  if (!name) throw new AdAgentError(UNREADABLE, 422);
  return name;
}

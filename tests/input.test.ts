import { describe, it, expect, vi } from 'vitest';
import { classifyInput, extractSiteInfo, resolveSearchQuery } from '@/lib/ad-agent/input';
import { AdAgentError } from '@/lib/ad-agent/types';

const htmlResponse = (body: string, status = 200, type = 'text/html; charset=utf-8') =>
  new Response(body, { status, headers: { 'content-type': type } });

describe('classifyInput', () => {
  it('rejects blank input with 400', () => {
    try {
      classifyInput('   ');
      expect.unreachable();
    } catch (e) {
      expect(e).toBeInstanceOf(AdAgentError);
      expect((e as AdAgentError).status).toBe(400);
    }
  });
  it('treats bare domain as url and adds https', () => {
    expect(classifyInput('naver.me/abc')).toEqual({ kind: 'url', url: 'https://naver.me/abc' });
  });
  it('keeps explicit http url', () => {
    expect(classifyInput(' http://example.com/a ')).toEqual({ kind: 'url', url: 'http://example.com/a' });
  });
  it('treats korean address as address', () => {
    expect(classifyInput('서울 강남구 테헤란로 1')).toEqual({ kind: 'address', text: '서울 강남구 테헤란로 1' });
  });
  it('treats "상호명 + 동네" text as address', () => {
    expect(classifyInput('김밥천국 역삼점')).toEqual({ kind: 'address', text: '김밥천국 역삼점' });
  });
});

describe('extractSiteInfo', () => {
  it('decodes entities in og:title', () => {
    expect(extractSiteInfo('<meta property="og:title" content="혼밥식당 &amp; 바">').title).toBe('혼밥식당 & 바');
  });
  it('falls back to <title>', () => {
    expect(extractSiteInfo('<html><head><title> 국밥집 </title></head></html>').title).toBe('국밥집');
  });
  it('reads og:site_name and og:image in any attribute order', () => {
    const info = extractSiteInfo('<meta content="혼밥식당" property="og:site_name"><meta property="og:image" content="https://x/y.jpg">');
    expect(info).toEqual({ title: null, siteName: '혼밥식당', ogImage: 'https://x/y.jpg' });
  });
});

describe('resolveSearchQuery', () => {
  it('returns address text without fetching', async () => {
    const fetchFn = vi.fn();
    expect(await resolveSearchQuery('서울 마포구 1', fetchFn as unknown as typeof fetch)).toBe('서울 마포구 1');
    expect(fetchFn).not.toHaveBeenCalled();
  });
  it('throws 422 when site answers 403', async () => {
    const fetchFn = vi.fn().mockResolvedValue(htmlResponse('nope', 403));
    await expect(resolveSearchQuery('https://blocked.example', fetchFn)).rejects.toMatchObject({ status: 422 });
  });
  it('throws 422 for non-html responses', async () => {
    const fetchFn = vi.fn().mockResolvedValue(htmlResponse('{}', 200, 'application/json'));
    await expect(resolveSearchQuery('https://api.example', fetchFn)).rejects.toMatchObject({ status: 422 });
  });
  it('throws 422 when fetch itself fails', async () => {
    const fetchFn = vi.fn().mockRejectedValue(new Error('network'));
    await expect(resolveSearchQuery('https://down.example', fetchFn)).rejects.toMatchObject({ status: 422 });
  });
  it('prefers og:site_name over title', async () => {
    const fetchFn = vi.fn().mockResolvedValue(htmlResponse('<title>홈 | 혼밥식당</title><meta property="og:site_name" content="혼밥식당">'));
    expect(await resolveSearchQuery('https://honbap.example', fetchFn)).toBe('혼밥식당');
  });
  it('throws 422 when page has no name', async () => {
    const fetchFn = vi.fn().mockResolvedValue(htmlResponse('<html></html>'));
    await expect(resolveSearchQuery('https://empty.example', fetchFn)).rejects.toMatchObject({ status: 422 });
  });
});

describe('platform and generic links', () => {
  it.each([
    'https://www.instagram.com/honbap_shop',
    'https://naver.me/xAbC12',
    'https://map.naver.com/p/entry/place/123',
    'https://m.place.naver.com/restaurant/123',
    'https://blog.naver.com/someone/1',
    'https://place.map.kakao.com/12345',
    'https://linktr.ee/honbap',
  ])('rejects %s with 422 without fetching', async (url) => {
    const fetchFn = vi.fn();
    await expect(resolveSearchQuery(url, fetchFn)).rejects.toMatchObject({ status: 422 });
    expect(fetchFn).not.toHaveBeenCalled();
  });

  it.each(['Instagram', '네이버 지도', 'NAVER', '카카오맵', 'Home', '홈'])('rejects a page whose only name is "%s"', async (name) => {
    const fetchFn = vi.fn().mockResolvedValue(htmlResponse(`<meta property="og:site_name" content="${name}"><title>${name}</title>`));
    await expect(resolveSearchQuery('https://shop.example', fetchFn)).rejects.toMatchObject({ status: 422 });
  });

  it('prefers a specific og:title over a generic site name', async () => {
    const fetchFn = vi.fn().mockResolvedValue(htmlResponse('<meta property="og:site_name" content="Home"><meta property="og:title" content="혼밥식당">'));
    expect(await resolveSearchQuery('https://shop.example', fetchFn)).toBe('혼밥식당');
  });
});

import { describe, it, expect, vi } from 'vitest';
import { fallbackHeadline, writeAd, charLength } from '@/lib/ad-agent/copywriter';
import type { PlaceCandidate } from '@/lib/ad-agent/types';

const place: PlaceCandidate = {
  placeId: 'p', name: '혼밥식당', address: '서울', lat: 0, lng: 0, category: '한식당', photos: [],
};
const img = { mimeType: 'image/jpeg', base64: 'AAAA' };
const three = [img, img, img];

const gemini = (obj: unknown) =>
  new Response(JSON.stringify({ candidates: [{ content: { parts: [{ text: typeof obj === 'string' ? obj : JSON.stringify(obj) }] } }] }), {
    status: 200, headers: { 'content-type': 'application/json' },
  });

describe('fallbackHeadline', () => {
  it('uses category and name', () => {
    expect(fallbackHeadline(place)).toBe('혼자 와도 편한 한식당, 혼밥식당');
  });
  it('stays within 30 characters for long names', () => {
    const long = { ...place, name: '가'.repeat(40) };
    expect(charLength(fallbackHeadline(long))).toBeLessThanOrEqual(30);
  });
  it('uses the short form when the long form is over 30', () => {
    const mid = { ...place, name: '가'.repeat(20) };
    expect(fallbackHeadline(mid)).toBe(`혼밥하기 좋은 ${'가'.repeat(20)}`);
  });
});

describe('writeAd', () => {
  it('uses fallback without calling Gemini when no key', async () => {
    const fetchFn = vi.fn();
    expect(await writeAd(place, three, { fetchFn })).toEqual({ photoIndex: 0, headline: fallbackHeadline(place) });
    expect(fetchFn).not.toHaveBeenCalled();
  });
  it('returns null photo when there are no images', async () => {
    const fetchFn = vi.fn().mockResolvedValue(gemini({ photoIndex: 0, headline: '혼밥 성지' }));
    expect((await writeAd(place, [], { apiKey: 'g', fetchFn })).photoIndex).toBeNull();
  });
  it('uses Gemini answer when valid', async () => {
    const fetchFn = vi.fn().mockResolvedValue(gemini({ photoIndex: 2, headline: '혼밥 성지 국밥집' }));
    expect(await writeAd(place, three, { apiKey: 'g', fetchFn })).toEqual({ photoIndex: 2, headline: '혼밥 성지 국밥집' });
    const [url, init] = fetchFn.mock.calls[0];
    expect(url).toBe('https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-lite-latest:generateContent');
    expect(init.headers['x-goog-api-key']).toBe('g');
    expect(String(url)).not.toContain('g&');
    const body = JSON.parse(init.body);
    expect(body.generationConfig.responseMimeType).toBe('application/json');
    expect(body.contents[0].parts.filter((p: { inlineData?: unknown }) => p.inlineData)).toHaveLength(3);
  });
  it('replaces out-of-range photo index with 0', async () => {
    const fetchFn = vi.fn().mockResolvedValue(gemini({ photoIndex: 9, headline: '혼밥 성지' }));
    expect((await writeAd(place, three, { apiKey: 'g', fetchFn })).photoIndex).toBe(0);
  });
  it('replaces a 31-character headline with fallback', async () => {
    const fetchFn = vi.fn().mockResolvedValue(gemini({ photoIndex: 1, headline: '가'.repeat(31) }));
    expect(await writeAd(place, three, { apiKey: 'g', fetchFn })).toEqual({ photoIndex: 1, headline: fallbackHeadline(place) });
  });
  it('falls back fully on non-JSON text without throwing', async () => {
    const fetchFn = vi.fn().mockResolvedValue(gemini('not json'));
    expect(await writeAd(place, three, { apiKey: 'g', fetchFn })).toEqual({ photoIndex: 0, headline: fallbackHeadline(place) });
  });
  it('falls back fully on network error', async () => {
    const fetchFn = vi.fn().mockRejectedValue(new Error('down'));
    expect(await writeAd(place, three, { apiKey: 'g', fetchFn })).toEqual({ photoIndex: 0, headline: fallbackHeadline(place) });
  });
  it('falls back on HTTP error', async () => {
    const fetchFn = vi.fn().mockResolvedValue(new Response('quota', { status: 429 }));
    expect(await writeAd(place, three, { apiKey: 'g', fetchFn })).toEqual({ photoIndex: 0, headline: fallbackHeadline(place) });
  });
});

describe('writeAd with non-object JSON', () => {
  it('falls back when Gemini returns null', async () => {
    const fetchFn = vi.fn().mockResolvedValue(gemini('null'));
    expect(await writeAd(place, three, { apiKey: 'g', fetchFn })).toEqual({ photoIndex: 0, headline: fallbackHeadline(place) });
  });
  it('unwraps a one-element array answer', async () => {
    const fetchFn = vi.fn().mockResolvedValue(gemini([{ photoIndex: 2, headline: '혼밥 성지' }]));
    expect(await writeAd(place, three, { apiKey: 'g', fetchFn })).toEqual({ photoIndex: 2, headline: '혼밥 성지' });
  });
});

describe('writeAd model choice', () => {
  it('uses the model passed in opts', async () => {
    const fetchFn = vi.fn().mockResolvedValue(gemini({ photoIndex: 0, headline: '혼밥 성지' }));
    await writeAd(place, three, { apiKey: 'g', fetchFn, model: 'gemini-3.8-flash' });
    expect(fetchFn.mock.calls[0][0]).toBe('https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent');
  });
});

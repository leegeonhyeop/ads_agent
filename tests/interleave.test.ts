import { describe, it, expect } from 'vitest';
import { interleaveAds } from '@/lib/ad-agent';
import { makeAd } from './fixtures';

const items = (n: number) => Array.from({ length: n }, (_, i) => `store${i}`);
const ads = (n: number) => Array.from({ length: n }, (_, i) => makeAd({ id: `ad${i}` }));

describe('interleaveAds', () => {
  it('puts one ad after every 5 items and never at the end', () => {
    const out = interleaveAds(items(12), ads(3), 5);
    expect(out).toHaveLength(14);
    expect(out.map((x, i) => (x.type === 'ad' ? i : -1)).filter((i) => i >= 0)).toEqual([5, 11]);
  });

  it('does not append an ad right after the last item', () => {
    const out = interleaveAds(items(10), ads(3), 5);
    expect(out.at(-1)).toEqual({ type: 'item', item: 'store9' });
    expect(out.filter((x) => x.type === 'ad')).toHaveLength(1);
  });

  it('returns only items with no ads', () => {
    expect(interleaveAds(items(7), [], 5).every((x) => x.type === 'item')).toBe(true);
  });

  it('adds no ad to a short list', () => {
    expect(interleaveAds(items(3), ads(2), 5)).toHaveLength(3);
  });

  it('treats every < 1 as 5', () => {
    expect(interleaveAds(items(6), ads(1), 0).findIndex((x) => x.type === 'ad')).toBe(5);
  });
});

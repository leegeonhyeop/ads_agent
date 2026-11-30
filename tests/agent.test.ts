import { describe, it, expect, vi } from 'vitest';
import { createDraft, updateAd } from '@/lib/ad-agent';
import { makeAd, memoryStore } from './fixtures';

const json = (b: unknown) => new Response(JSON.stringify(b), { headers: { 'content-type': 'application/json' } });
const placeWith = (photos: unknown[]) => ({
  places: [{ id: 'P1', displayName: { text: '국밥집' }, formattedAddress: '서울 마포구', location: { latitude: 1, longitude: 2 }, photos }],
});
const photos = [0, 1, 2, 3, 4].map((i) => ({ name: `places/P1/photos/x${i}`, widthPx: 1, heightPx: 1 }));

function router(placesBody: unknown, geminiPick: number | null) {
  return vi.fn(async (url: string) => {
    if (url.endsWith('places:searchText')) return json(placesBody);
    if (url.includes('/media?')) {
      if (url.includes('/x1/')) return new Response('bad', { status: 500 });
      return new Response(new Uint8Array([1, 2, 3]), { headers: { 'content-type': 'image/jpeg' } });
    }
    if (url.includes('generativelanguage')) {
      const text = JSON.stringify({ photoIndex: geminiPick, headline: '든든한 혼밥 국밥' });
      return json({ candidates: [{ content: { parts: [{ text }] } }] });
    }
    throw new Error('unexpected ' + url);
  });
}

const deps = (fetchFn: typeof fetch, store = memoryStore()) => ({
  placesKey: 'k',
  geminiKey: 'g',
  fetchFn,
  store,
  now: () => new Date('2026-11-30T01:00:00Z'),
  newId: () => 'new1',
});

describe('createDraft', () => {
  it('builds and saves a draft card using the photo Gemini picked', async () => {
    const store = memoryStore();
    const fetchFn = router(placeWith(photos), 1) as unknown as typeof fetch;
    const card = await createDraft('국밥집 마포', deps(fetchFn, store));
    // x1 fails to download, so downloaded = [x0, x2, x3]; Gemini index 1 → x2
    expect(card).toMatchObject({
      id: 'new1', status: 'draft', name: '국밥집', placeId: 'P1', headline: '든든한 혼밥 국밥',
      photoName: 'places/P1/photos/x2', sourceInput: '국밥집 마포', createdAt: '2026-11-30T01:00:00.000Z',
    });
    expect(card.photoCandidates).toHaveLength(5);
    expect(await store.get('new1')).toEqual(card);
  });

  it('makes a card with no photo when the place has none', async () => {
    const fetchFn = router(placeWith([]), null) as unknown as typeof fetch;
    const card = await createDraft('국밥집', deps(fetchFn));
    expect(card.photoName).toBeNull();
    expect(card.photoAttribution).toBeNull();
  });
});

describe('updateAd', () => {
  it('rejects a 31-character headline', async () => {
    const store = memoryStore([makeAd()]);
    await expect(updateAd('ad1', { headline: '가'.repeat(31) }, store)).rejects.toMatchObject({ status: 400 });
  });

  it('rejects a photo that is not a candidate', async () => {
    const store = memoryStore([makeAd()]);
    await expect(updateAd('ad1', { photoName: 'places/zz/photos/q' }, store)).rejects.toMatchObject({ status: 400 });
  });

  it('switches photo with its attribution and publishes', async () => {
    const store = memoryStore([makeAd()]);
    const out = await updateAd('ad1', { photoName: 'places/p/photos/b', status: 'published' }, store, () => new Date('2026-12-01T00:00:00Z'));
    expect(out).toMatchObject({
      photoName: 'places/p/photos/b', photoAttribution: '이밥', status: 'published', updatedAt: '2026-12-01T00:00:00.000Z',
    });
  });

  it('404s for unknown id', async () => {
    await expect(updateAd('nope', { status: 'published' }, memoryStore())).rejects.toMatchObject({ status: 404 });
  });
});

import { refreshCardPhotos } from '@/lib/ad-agent';

describe('refreshCardPhotos', () => {
  const fresh = (names: string[]) =>
    vi.fn().mockResolvedValue(json({ photos: names.map((name) => ({ name, widthPx: 1, heightPx: 1, authorAttributions: [{ displayName: 'new-' + name.slice(-1) }] })) }));

  it('keeps the same position in the new photo list and saves', async () => {
    const store = memoryStore([makeAd({ photoName: 'places/p/photos/b' })]);
    const card = (await store.get('ad1'))!;
    const out = await refreshCardPhotos(card, store, { apiKey: 'k', fetchFn: fresh(['places/p/photos/A2', 'places/p/photos/B2']) });
    expect(out.photoName).toBe('places/p/photos/B2');
    expect(out.photoAttribution).toBe('new-2');
    expect(out.photoCandidates.map((p) => p.name)).toEqual(['places/p/photos/A2', 'places/p/photos/B2']);
    expect((await store.get('ad1'))!.photoName).toBe('places/p/photos/B2');
  });
  it('falls back to the first photo when the list got shorter', async () => {
    const store = memoryStore([makeAd({ photoName: 'places/p/photos/b' })]);
    const out = await refreshCardPhotos((await store.get('ad1'))!, store, { apiKey: 'k', fetchFn: fresh(['places/p/photos/Z']) });
    expect(out.photoName).toBe('places/p/photos/Z');
  });
  it('clears the photo when the place has none left', async () => {
    const store = memoryStore([makeAd()]);
    const out = await refreshCardPhotos((await store.get('ad1'))!, store, { apiKey: 'k', fetchFn: fresh([]) });
    expect(out.photoName).toBeNull();
    expect(out.photoAttribution).toBeNull();
  });
  it('leaves a card with no photo unchanged in choice (stays null)', async () => {
    const store = memoryStore([makeAd({ photoName: null, photoAttribution: null })]);
    const out = await refreshCardPhotos((await store.get('ad1'))!, store, { apiKey: 'k', fetchFn: fresh(['places/p/photos/A2']) });
    expect(out.photoName).toBeNull();
    expect(out.photoCandidates).toHaveLength(1);
  });
});

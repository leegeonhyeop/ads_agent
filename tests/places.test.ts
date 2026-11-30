import { describe, it, expect, vi } from 'vitest';
import { searchPlace, fetchPhoto } from '@/lib/ad-agent/places';

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });

const place = {
  id: 'ChIJabc',
  displayName: { text: '혼밥식당', languageCode: 'ko' },
  formattedAddress: '서울 강남구 테헤란로 1',
  location: { latitude: 37.5, longitude: 127.03 },
  primaryTypeDisplayName: { text: '한식당' },
  photos: [
    { name: 'places/ChIJabc/photos/p1', widthPx: 800, heightPx: 600, authorAttributions: [{ displayName: '김혼밥' }] },
    { name: 'places/ChIJabc/photos/p2', widthPx: 400, heightPx: 300, authorAttributions: [] },
  ],
};

describe('searchPlace', () => {
  it('sends a Places text search and maps the first result', async () => {
    const fetchFn = vi.fn().mockResolvedValue(json({ places: [place] }));
    const result = await searchPlace('혼밥식당 역삼', { apiKey: 'k', fetchFn });

    const [url, init] = fetchFn.mock.calls[0];
    expect(url).toBe('https://places.googleapis.com/v1/places:searchText');
    expect(init.method).toBe('POST');
    expect(init.headers['X-Goog-Api-Key']).toBe('k');
    expect(init.headers['X-Goog-FieldMask']).toBe(
      'places.id,places.displayName,places.formattedAddress,places.location,places.primaryTypeDisplayName,places.photos',
    );
    expect(JSON.parse(init.body)).toEqual({ textQuery: '혼밥식당 역삼', languageCode: 'ko', regionCode: 'KR', pageSize: 1 });

    expect(result).toEqual({
      placeId: 'ChIJabc',
      name: '혼밥식당',
      address: '서울 강남구 테헤란로 1',
      lat: 37.5,
      lng: 127.03,
      category: '한식당',
      photos: [
        { name: 'places/ChIJabc/photos/p1', widthPx: 800, heightPx: 600, attribution: '김혼밥' },
        { name: 'places/ChIJabc/photos/p2', widthPx: 400, heightPx: 300, attribution: '' },
      ],
    });
  });

  it('defaults category and photos', async () => {
    const { primaryTypeDisplayName, photos, ...bare } = place;
    const fetchFn = vi.fn().mockResolvedValue(json({ places: [bare] }));
    const result = await searchPlace('q', { apiKey: 'k', fetchFn });
    expect(result.category).toBe('음식점');
    expect(result.photos).toEqual([]);
  });

  it('keeps at most 10 photos', async () => {
    const many = Array.from({ length: 12 }, (_, i) => ({ name: `places/a/photos/p${i}`, widthPx: 1, heightPx: 1 }));
    const fetchFn = vi.fn().mockResolvedValue(json({ places: [{ ...place, photos: many }] }));
    expect((await searchPlace('q', { apiKey: 'k', fetchFn })).photos).toHaveLength(10);
  });

  it('throws 404 when nothing found', async () => {
    const fetchFn = vi.fn().mockResolvedValue(json({}));
    await expect(searchPlace('없는가게', { apiKey: 'k', fetchFn })).rejects.toMatchObject({
      status: 404,
      message: '가게를 찾지 못했어요. 상호명과 동네를 함께 넣어 보세요',
    });
  });

  it('throws 502 on Google error', async () => {
    const fetchFn = vi.fn().mockResolvedValue(json({ error: { message: 'API not enabled' } }, 403));
    await expect(searchPlace('q', { apiKey: 'k', fetchFn })).rejects.toMatchObject({
      status: 502,
      message: '구글 장소 검색이 실패했어요 (403)',
    });
  });

  it('throws 500 without calling Google when key missing', async () => {
    const fetchFn = vi.fn();
    await expect(searchPlace('q', { apiKey: '', fetchFn })).rejects.toMatchObject({ status: 500 });
    expect(fetchFn).not.toHaveBeenCalled();
  });
});

describe('fetchPhoto', () => {
  it('puts the key in a header, not the URL', async () => {
    const fetchFn = vi.fn().mockResolvedValue(new Response('img'));
    await fetchPhoto('places/a/photos/b', 400, { apiKey: 'secret', fetchFn });
    const [url, init] = fetchFn.mock.calls[0];
    expect(url).toBe('https://places.googleapis.com/v1/places/a/photos/b/media?maxWidthPx=400');
    expect(url).not.toContain('secret');
    expect(init.headers['X-Goog-Api-Key']).toBe('secret');
  });
});

import { getPlacePhotos } from '@/lib/ad-agent/places';

describe('getPlacePhotos', () => {
  it('reads fresh photos for a place id with a photos field mask', async () => {
    const fetchFn = vi.fn().mockResolvedValue(json({ photos: place.photos }));
    const photos = await getPlacePhotos('ChIJabc', { apiKey: 'k', fetchFn });
    const [url, init] = fetchFn.mock.calls[0];
    expect(url).toBe('https://places.googleapis.com/v1/places/ChIJabc');
    expect(init.headers['X-Goog-FieldMask']).toBe('photos');
    expect(init.headers['X-Goog-Api-Key']).toBe('k');
    expect(photos.map((p) => p.name)).toEqual(['places/ChIJabc/photos/p1', 'places/ChIJabc/photos/p2']);
    expect(photos[0].attribution).toBe('김혼밥');
  });
  it('throws 502 on Google error', async () => {
    const fetchFn = vi.fn().mockResolvedValue(json({}, 404));
    await expect(getPlacePhotos('gone', { apiKey: 'k', fetchFn })).rejects.toMatchObject({ status: 502 });
  });
});

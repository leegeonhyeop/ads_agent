import type { AdCard, AdStore } from '@/lib/ad-agent';

export function makeAd(over: Partial<AdCard> = {}): AdCard {
  return {
    id: 'ad1', placeId: 'p', name: '혼밥식당', address: '서울', lat: 37.5, lng: 127, category: '한식당',
    photoName: 'places/p/photos/a', photoAttribution: '김혼밥',
    photoCandidates: [
      { name: 'places/p/photos/a', widthPx: 1, heightPx: 1, attribution: '김혼밥' },
      { name: 'places/p/photos/b', widthPx: 1, heightPx: 1, attribution: '이밥' },
    ],
    headline: '혼밥 성지', sourceInput: '혼밥식당', status: 'draft',
    createdAt: '2026-11-30T00:00:00.000Z', updatedAt: '2026-11-30T00:00:00.000Z',
    ...over,
  };
}

export function memoryStore(initial: AdCard[] = []): AdStore {
  const m = new Map(initial.map((a) => [a.id, a]));
  return {
    list: async () => [...m.values()],
    get: async (id) => m.get(id) ?? null,
    save: async (a) => void m.set(a.id, a),
    remove: async (id) => m.delete(id),
  };
}

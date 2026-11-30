import { randomUUID } from 'node:crypto';
import { writeAd, charLength, type InlineImage } from './copywriter';
import { resolveSearchQuery } from './input';
import { fetchPhoto, getPlacePhotos, searchPlace, type PlacesOptions } from './places';
import type { AdStore } from './store';
import { AdAgentError, HEADLINE_MAX, type AdCard, type AdStatus, type PhotoRef } from './types';

/** How many photo candidates are sent to Gemini to pick from. */
const PHOTOS_FOR_AI = 4;

export type AgentDeps = {
  placesKey: string;
  geminiKey?: string;
  geminiModel?: string;
  fetchFn: typeof fetch;
  store: AdStore;
  now?: () => Date;
  newId?: () => string;
};

async function downloadPhotos(photos: PhotoRef[], deps: AgentDeps) {
  const results = await Promise.all(
    photos.slice(0, PHOTOS_FOR_AI).map(async (ref) => {
      try {
        const res = await fetchPhoto(ref.name, 400, { apiKey: deps.placesKey, fetchFn: deps.fetchFn });
        if (!res.ok) throw new Error(`photo HTTP ${res.status}`);
        const mimeType = res.headers.get('content-type')?.split(';')[0] || 'image/jpeg';
        const base64 = Buffer.from(await res.arrayBuffer()).toString('base64');
        return { ref, image: { mimeType, base64 } as InlineImage };
      } catch (e) {
        console.warn('[ad-agent] photo download failed', ref.name, e);
        return null;
      }
    }),
  );
  return results.filter((r): r is { ref: PhotoRef; image: InlineImage } => r !== null);
}

/** URL or address in → saved draft ad card out. */
export async function createDraft(raw: string, deps: AgentDeps): Promise<AdCard> {
  const query = await resolveSearchQuery(raw, deps.fetchFn);
  const place = await searchPlace(query, { apiKey: deps.placesKey, fetchFn: deps.fetchFn });
  const downloaded = await downloadPhotos(place.photos, deps);
  const copy = await writeAd(
    place,
    downloaded.map((d) => d.image),
    { apiKey: deps.geminiKey, fetchFn: deps.fetchFn, model: deps.geminiModel },
  );

  const chosen = copy.photoIndex === null ? null : downloaded[copy.photoIndex]?.ref ?? null;
  const now = (deps.now ?? (() => new Date()))().toISOString();

  const card: AdCard = {
    id: (deps.newId ?? randomUUID)(),
    placeId: place.placeId,
    name: place.name,
    address: place.address,
    lat: place.lat,
    lng: place.lng,
    category: place.category,
    photoName: chosen?.name ?? null,
    photoAttribution: chosen ? chosen.attribution : null,
    photoCandidates: place.photos,
    headline: copy.headline,
    sourceInput: raw.trim(),
    status: 'draft',
    createdAt: now,
    updatedAt: now,
  };
  await deps.store.save(card);
  return card;
}

export type AdPatch = { headline?: string; photoName?: string | null; status?: AdStatus };

export async function updateAd(id: string, patch: AdPatch, store: AdStore, now: () => Date = () => new Date()): Promise<AdCard> {
  const card = await store.get(id);
  if (!card) throw new AdAgentError('광고를 찾지 못했어요', 404);
  const next: AdCard = { ...card };

  if (patch.headline !== undefined) {
    const h = String(patch.headline).trim();
    if (!h || charLength(h) > HEADLINE_MAX) throw new AdAgentError(`광고 문구는 1~${HEADLINE_MAX}자로 써 주세요`, 400);
    next.headline = h;
  }

  if (patch.photoName !== undefined) {
    if (patch.photoName === null) {
      next.photoName = null;
      next.photoAttribution = null;
    } else {
      const ref = card.photoCandidates.find((p) => p.name === patch.photoName);
      if (!ref) throw new AdAgentError('이 가게의 사진 후보가 아니에요', 400);
      next.photoName = ref.name;
      next.photoAttribution = ref.attribution;
    }
  }

  if (patch.status !== undefined) {
    if (patch.status !== 'draft' && patch.status !== 'published') throw new AdAgentError('상태 값이 올바르지 않아요', 400);
    next.status = patch.status;
  }

  next.updatedAt = now().toISOString();
  await store.save(next);
  return next;
}

/**
 * Re-resolve a card's photos from its place ID (stored photo names expire).
 * Keeps the chosen photo's position when possible, else the first photo; keeps "no photo" as is.
 */
export async function refreshCardPhotos(card: AdCard, store: AdStore, opts: PlacesOptions, now: () => Date = () => new Date()): Promise<AdCard> {
  const photos = await getPlacePhotos(card.placeId, opts);
  let chosen: PhotoRef | null = null;
  if (card.photoName !== null && photos.length > 0) {
    const oldIndex = card.photoCandidates.findIndex((p) => p.name === card.photoName);
    chosen = photos[oldIndex] ?? photos[0];
  }
  const next: AdCard = {
    ...card,
    photoCandidates: photos,
    photoName: chosen?.name ?? null,
    photoAttribution: chosen ? chosen.attribution : null,
    updatedAt: now().toISOString(),
  };
  await store.save(next);
  return next;
}

import { AdAgentError, type PhotoRef, type PlaceCandidate } from './types';

const BASE = 'https://places.googleapis.com/v1';
const FIELD_MASK =
  'places.id,places.displayName,places.formattedAddress,places.location,places.primaryTypeDisplayName,places.photos';
const MAX_PHOTOS = 10;

export type PlacesOptions = { apiKey: string; fetchFn: typeof fetch };

type RawPhoto = { name: string; widthPx?: number; heightPx?: number; authorAttributions?: { displayName?: string }[] };

const mapPhotos = (photos: RawPhoto[] | undefined): PhotoRef[] =>
  (photos ?? []).slice(0, MAX_PHOTOS).map((ph) => ({
    name: ph.name,
    widthPx: ph.widthPx ?? 0,
    heightPx: ph.heightPx ?? 0,
    attribution: ph.authorAttributions?.[0]?.displayName ?? '',
  }));

type RawPlace = {
  id: string;
  displayName?: { text?: string };
  formattedAddress?: string;
  location?: { latitude?: number; longitude?: number };
  primaryTypeDisplayName?: { text?: string };
  photos?: RawPhoto[];
};

function requireKey(apiKey: string) {
  if (!apiKey) throw new AdAgentError('서버에 GOOGLE_PLACES_API_KEY가 설정되지 않았어요', 500);
}

export async function searchPlace(query: string, opts: PlacesOptions): Promise<PlaceCandidate> {
  requireKey(opts.apiKey);
  const res = await opts.fetchFn(`${BASE}/places:searchText`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Goog-Api-Key': opts.apiKey,
      'X-Goog-FieldMask': FIELD_MASK,
    },
    body: JSON.stringify({ textQuery: query, languageCode: 'ko', regionCode: 'KR', pageSize: 1 }),
  });

  if (!res.ok) {
    const detail = await res.text().catch(() => '');
    console.error('[ad-agent] Places search failed', res.status, detail.slice(0, 500));
    throw new AdAgentError(`구글 장소 검색이 실패했어요 (${res.status})`, 502);
  }

  const data = (await res.json()) as { places?: RawPlace[] };
  const p = data.places?.[0];
  if (!p) throw new AdAgentError('가게를 찾지 못했어요. 상호명과 동네를 함께 넣어 보세요', 404);

  const photos = mapPhotos(p.photos);

  return {
    placeId: p.id,
    name: p.displayName?.text ?? query,
    address: p.formattedAddress ?? '',
    lat: p.location?.latitude ?? 0,
    lng: p.location?.longitude ?? 0,
    category: p.primaryTypeDisplayName?.text ?? '음식점',
    photos,
  };
}

/**
 * Fresh photo list for a known place. Google photo names expire, so stored names are
 * re-resolved from the place ID (which may be stored indefinitely) when they stop working.
 */
export async function getPlacePhotos(placeId: string, opts: PlacesOptions): Promise<PhotoRef[]> {
  requireKey(opts.apiKey);
  const res = await opts.fetchFn(`${BASE}/places/${encodeURIComponent(placeId)}`, {
    headers: { 'X-Goog-Api-Key': opts.apiKey, 'X-Goog-FieldMask': 'photos' },
    signal: AbortSignal.timeout(10_000),
  });
  if (!res.ok) {
    console.error('[ad-agent] Place details failed', res.status, (await res.text().catch(() => '')).slice(0, 300));
    throw new AdAgentError(`구글 장소 정보를 다시 불러오지 못했어요 (${res.status})`, 502);
  }
  return mapPhotos(((await res.json()) as { photos?: RawPhoto[] }).photos);
}

export async function fetchPhoto(photoName: string, maxWidthPx: number, opts: PlacesOptions): Promise<Response> {
  requireKey(opts.apiKey);
  return opts.fetchFn(`${BASE}/${photoName}/media?maxWidthPx=${maxWidthPx}`, {
    headers: { 'X-Goog-Api-Key': opts.apiKey },
    redirect: 'follow',
  });
}

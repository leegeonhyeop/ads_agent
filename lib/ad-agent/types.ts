export type PhotoRef = {
  /** Google Places photo resource name: places/{placeId}/photos/{photoId} */
  name: string;
  widthPx: number;
  heightPx: number;
  attribution: string;
};

export type PlaceCandidate = {
  placeId: string;
  name: string;
  address: string;
  lat: number;
  lng: number;
  category: string;
  photos: PhotoRef[];
};

export type AdStatus = 'draft' | 'published';

export type AdCard = {
  id: string;
  placeId: string;
  name: string;
  address: string;
  lat: number;
  lng: number;
  category: string;
  photoName: string | null;
  photoAttribution: string | null;
  photoCandidates: PhotoRef[];
  headline: string;
  sourceInput: string;
  status: AdStatus;
  createdAt: string;
  updatedAt: string;
};

/** Public shape returned to the site (no admin-only fields). */
export type PublicAdCard = Omit<AdCard, 'photoCandidates' | 'sourceInput'>;

/** Error whose message is safe to show the admin as-is (Korean). */
export class AdAgentError extends Error {
  readonly status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = 'AdAgentError';
    this.status = status;
  }
}

export const HEADLINE_MAX = 30;

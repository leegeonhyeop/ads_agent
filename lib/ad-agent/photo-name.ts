import type { AdCard } from './types';

/** Only Google Places photo resource names may be proxied (blocks SSRF / path tricks). */
export function isValidPhotoName(name: string): boolean {
  return /^places\/[A-Za-z0-9_-]+\/photos\/[A-Za-z0-9_-]+$/.test(name);
}

/** Only photos that belong to a stored ad may be proxied, so strangers can't spend our Places quota. */
export function isKnownPhoto(name: string, cards: AdCard[]): boolean {
  return cards.some((c) => c.photoName === name || c.photoCandidates.some((p) => p.name === name));
}

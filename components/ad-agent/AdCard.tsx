'use client';

import { useState } from 'react';
import type { PublicAdCard } from '@/lib/ad-agent/types';

const CATEGORY_EMOJI: [RegExp, string][] = [
  [/카페|커피|디저트|베이커리/, '☕'],
  [/일식|초밥|스시|라멘/, '🍣'],
  [/중식|중국/, '🥟'],
  [/양식|파스타|피자|이탈리/, '🍝'],
  [/분식|김밥|떡볶이/, '🍙'],
  [/고기|구이|바베큐|삼겹/, '🥩'],
  [/국밥|탕|찌개|한식/, '🍲'],
];

const emojiFor = (category: string) => CATEGORY_EMOJI.find(([re]) => re.test(category))?.[1] ?? '🍚';

export const photoUrl = (name: string, w = 400) => `/api/ad-agent/photo?name=${encodeURIComponent(name)}&w=${w}`;

const kakaoMapLink = (ad: Pick<PublicAdCard, 'name' | 'lat' | 'lng'>) =>
  `https://map.kakao.com/link/map/${encodeURIComponent(ad.name)},${ad.lat},${ad.lng}`;

/** In-feed ad card for the store list. Always shows the "광고" label and photo credit. */
export function AdCard({ ad, href }: { ad: PublicAdCard; href?: string }) {
  // If the photo fails (e.g. expired Google photo name), show the category emoji tile instead of a broken image.
  const [failedPhoto, setFailedPhoto] = useState<string | null>(null);
  const showPhoto = ad.photoName !== null && failedPhoto !== ad.photoName;
  return (
    <a
      href={href ?? kakaoMapLink(ad)}
      target="_blank"
      rel="noopener noreferrer sponsored"
      aria-label={`광고: ${ad.name} — ${ad.headline}`}
      style={{
        display: 'flex', gap: 12, padding: 12, borderRadius: 14, background: '#fff8ec',
        border: '1px solid #f1dcb6', color: 'inherit', textDecoration: 'none', position: 'relative',
      }}
    >
      <div style={{ flex: '0 0 88px' }}>
        {showPhoto && ad.photoName ? (
          <img
            src={photoUrl(ad.photoName, 300)}
            onError={() => setFailedPhoto(ad.photoName)}
            alt={`${ad.name} 사진`}
            width={88}
            height={88}
            loading="lazy"
            style={{ width: 88, height: 88, objectFit: 'cover', borderRadius: 10, display: 'block', background: '#eee' }}
          />
        ) : (
          <div
            aria-hidden
            style={{ width: 88, height: 88, borderRadius: 10, background: '#f3e6cf', display: 'grid', placeItems: 'center', fontSize: 40 }}
          >
            {emojiFor(ad.category)}
          </div>
        )}
        {showPhoto && ad.photoAttribution !== null && (
          <div style={{ fontSize: 9, color: '#999', marginTop: 3, lineHeight: 1.2, wordBreak: 'keep-all' }}>
            사진: {ad.photoAttribution || '구글 사용자'} / Google
          </div>
        )}
      </div>
      <div style={{ minWidth: 0, flex: 1 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <strong style={{ fontSize: 15, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{ad.name}</strong>
          <span style={{ fontSize: 11, color: '#666', flexShrink: 0 }}>{ad.category}</span>
        </div>
        <p style={{ margin: '6px 0', fontSize: 14, lineHeight: 1.4 }}>{ad.headline}</p>
        <div style={{ fontSize: 12, color: '#888', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{ad.address}</div>
      </div>
      <span
        style={{
          position: 'absolute', top: 8, right: 8, fontSize: 11, fontWeight: 700, padding: '2px 6px',
          borderRadius: 6, background: '#222', color: '#fff',
        }}
      >
        광고
      </span>
    </a>
  );
}

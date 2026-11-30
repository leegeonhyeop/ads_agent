'use client';

import { useEffect, useState } from 'react';
import { AdCard } from '@/components/ad-agent/AdCard';
import { interleaveAds } from '@/lib/ad-agent/interleave';
import type { PublicAdCard } from '@/lib/ad-agent/types';

/** 팀원 사이트 연결 예시: 이 부분이 지도 화면의 가게 리스트라고 생각하면 돼요. */
type Store = { id: string; name: string; info: string };

const STORES: Store[] = [
  ['김밥천국 역삼점', '1인석 있음 · 120m'], ['맘스터치 강남점', '키오스크 · 210m'], ['본죽 테헤란점', '혼밥 환영 · 260m'],
  ['미분당 역삼', '바 테이블 · 300m'], ['한솥도시락', '포장 · 330m'], ['이삭토스트', '포장 · 380m'],
  ['홍콩반점0410', '1인 세트 · 420m'], ['고봉민김밥', '1인석 있음 · 450m'], ['서브웨이 역삼', '혼밥 환영 · 500m'],
  ['명동칼국수', '바 테이블 · 540m'], ['교동짬뽕', '1인석 있음 · 600m'], ['스쿨푸드', '혼밥 환영 · 650m'],
].map(([name, info], i) => ({ id: String(i), name, info }));

export default function MapDemo() {
  const [ads, setAds] = useState<PublicAdCard[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch('/api/ad-agent/ads')
      .then(async (r) => (r.ok ? setAds(await r.json()) : setError('광고를 불러오지 못했어요')))
      .catch(() => setError('광고를 불러오지 못했어요'));
  }, []);

  const rows = interleaveAds(STORES, ads, 5);

  return (
    <main style={{ maxWidth: 420, margin: '0 auto', padding: 16 }}>
      <h1 style={{ fontSize: 18 }}>🗺 내 주변 혼밥 지도 (데모)</h1>
      <p style={{ fontSize: 13, color: '#666' }}>게시된 광고 {ads.length}개 · 가게 5개마다 1개씩 들어가요.</p>
      {error && <p style={{ color: '#c00', fontSize: 13 }}>{error}</p>}
      <div style={{ display: 'grid', gap: 10 }}>
        {rows.map((row) =>
          row.type === 'ad' ? (
            <AdCard key={`ad-${row.ad.id}`} ad={row.ad} />
          ) : (
            <div key={row.item.id} style={{ padding: 12, borderRadius: 14, background: '#fff', border: '1px solid #eee' }}>
              <strong style={{ fontSize: 15 }}>{row.item.name}</strong>
              <div style={{ fontSize: 12, color: '#888', marginTop: 4 }}>{row.item.info}</div>
            </div>
          ),
        )}
      </div>
    </main>
  );
}

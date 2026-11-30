# 팀원 사이트에 광고 카드 에이전트 넣기

혼밥 밥친구 사이트(Next.js App Router 기준)에 그대로 옮겨 넣는 방법이에요.

## 1. 복사할 파일

```
lib/ad-agent/            ← 에이전트 본체 (이 폴더 통째로)
components/ad-agent/     ← 광고 카드 컴포넌트
app/api/ad-agent/        ← API 4개 (draft, ads, ads/[id], photo)
app/admin/ads/           ← 관리자 화면
```

`app/map-demo/`는 예시라서 복사하지 않아도 돼요.

- 경로 별칭 `@/`가 프로젝트 루트를 가리켜야 해요. `tsconfig.json`의 `"paths": { "@/*": ["./*"] }`를 확인하세요. `src/` 폴더를 쓰는 프로젝트라면 `src/` 아래에 넣고 별칭도 그에 맞게 바꾸세요.
- 추가로 설치할 패키지는 없어요. Next.js 14 이상, React 18 이상이면 돼요.

## 2. 환경변수

| 이름 | 필수 | 설명 |
|---|---|---|
| `GOOGLE_PLACES_API_KEY` | ✅ | Google Cloud에서 **Places API (New)** 를 사용 설정한 키 |
| `ADMIN_PASSWORD` | ✅ | 관리자 화면 비밀번호 |
| `GEMINI_API_KEY` | 선택 | 없으면 첫 사진 + 기본 문구로 만들어요 (https://aistudio.google.com 에서 무료 발급) |

- 내 컴퓨터: 프로젝트 루트에 `.env.local` (git에 올리지 마세요)
- 실제 사이트: Vercel → 프로젝트 → Settings → Environment Variables에 같은 이름으로 넣은 뒤 다시 배포

**키 보호:** Google Cloud Console에서 키의 API 제한을 *Places API (New)* 로만 걸고, 결제 → 예산 알림을 설정해 두세요. 키는 서버에서만 쓰여서 브라우저로는 나가지 않아요.

## 3. 지도 화면 가게 리스트에 끼우기

가게 리스트를 그리는 컴포넌트에서:

```tsx
'use client';
import { useEffect, useState } from 'react';
import { AdCard } from '@/components/ad-agent/AdCard';
import { interleaveAds } from '@/lib/ad-agent/interleave';
import type { PublicAdCard } from '@/lib/ad-agent/types';

const [ads, setAds] = useState<PublicAdCard[]>([]);
useEffect(() => {
  fetch('/api/ad-agent/ads').then((r) => r.json()).then(setAds).catch(() => {});
}, []);

// stores = 지금 리스트에 보여주는 가게 배열
{interleaveAds(stores, ads, 5).map((row) =>
  row.type === 'ad'
    ? <AdCard key={`ad-${row.ad.id}`} ad={row.ad} />
    : <StoreItem key={row.item.id} store={row.item} />   // 기존 가게 카드
)}
```

- 마지막 인자 `5`가 "가게 몇 개마다 광고 1개"예요.
- 브라우저용 코드에서는 `lib/ad-agent/types`와 `lib/ad-agent/interleave`만 불러오세요. `lib/ad-agent`(index)는 서버 전용이에요.
- 카드를 누르면 기본으로 카카오맵에서 그 가게를 열어요. 사이트 안의 지도에서 짚게 하려면 `<AdCard ad={ad} href={...} />`로 링크를 바꾸거나, 카드를 감싸서 `ad.lat`, `ad.lng`로 지도를 움직이세요.

## 4. ⚠️ 저장소 바꾸기 (Vercel에 올리기 전에 꼭)

지금은 `data/ads.json` 파일에 저장해요. **Vercel에서는 파일 저장이 유지되지 않아서** 실제 사이트에서는 광고가 사라져요. 팀원 사이트가 쓰는 DB로 바꿔 주세요.

`lib/ad-agent/store.ts`의 `getStore()`만 바꾸면 돼요. `AdStore`의 메서드 4개(`list`, `get`, `save`, `remove`)를 구현하면 돼요. Supabase 예시:

```ts
import { createClient } from '@supabase/supabase-js';
import type { AdCard } from './types';

const sb = createClient(process.env.SUPABASE_URL!, process.env.SUPABASE_SERVICE_ROLE_KEY!);

// 테이블: ad_cards (id text primary key, data jsonb)
class SupabaseStore implements AdStore {
  async list() { const { data } = await sb.from('ad_cards').select('data'); return (data ?? []).map((r) => r.data as AdCard); }
  async get(id: string) { const { data } = await sb.from('ad_cards').select('data').eq('id', id).maybeSingle(); return (data?.data as AdCard) ?? null; }
  async save(card: AdCard) { const { error } = await sb.from('ad_cards').upsert({ id: card.id, data: card }); if (error) throw error; }
  async remove(id: string) { const { count, error } = await sb.from('ad_cards').delete({ count: 'exact' }).eq('id', id); if (error) throw error; return (count ?? 0) > 0; }
}

export function getStore(): AdStore { return (store ??= new SupabaseStore()); }
```

### 구글 사진 이름은 만료돼요
구글 장소 사진의 이름(`places/.../photos/...`)은 시간이 지나면 바뀌거나 만료돼요. 그래서 이렇게 처리해요.
- 사진 API가 4xx를 받으면 저장된 `placeId`로 사진 목록을 다시 받아 카드를 갱신하고, 새 사진을 보여줘요.
- 그래도 안 되면 카드에 업종 이모지가 대신 나와요.
- 구글 약관상 장기 보관해도 되는 건 `placeId`뿐이에요. 사진이나 장소 정보를 우리 서버에 따로 복사해 두지 마세요.

## 5. 관리자 로그인 바꾸기 (선택)

사이트에 이미 로그인 기능이 있으면 `lib/ad-agent/auth.ts`의 `isAdmin(req)`를 그 세션 확인으로 바꾸세요. 지금은 `x-admin-password` 헤더와 `ADMIN_PASSWORD`를 비교해요. 시도 횟수 제한이 없으니 **비밀번호는 길고 추측하기 어렵게** 정하세요.

## API 요약

| 메서드 | 경로 | 권한 | 설명 |
|---|---|---|---|
| POST | `/api/ad-agent/draft` | 관리자 | `{ input }` → 초안 카드 생성 |
| GET | `/api/ad-agent/ads` | 누구나 | 게시된 광고만 |
| GET | `/api/ad-agent/ads?all=1` | 관리자 | 전체(초안 포함) |
| PATCH | `/api/ad-agent/ads/{id}` | 관리자 | `{ headline?, photoName?, status? }` |
| DELETE | `/api/ad-agent/ads/{id}` | 관리자 | 삭제 |
| GET | `/api/ad-agent/photo?name=&w=` | 누구나 | 저장된 광고의 사진만 대신 불러옴 (만료 시 자동 갱신) |

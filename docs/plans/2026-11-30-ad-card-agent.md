# 광고 카드 에이전트 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 관리자가 가게 사이트 URL이나 주소를 넣으면 간판/로고 사진 + AI 문구로 광고 카드 초안을 만들고, 확인 후 게시하면 지도 가게 리스트 사이에 끼워 보여주는 Next.js 코드.

**Architecture:** 에이전트 로직은 `lib/ad-agent/`에 순수 함수 + 주입 가능한 `fetch`로 모아 테스트하고 옮기기 쉽게 한다. Next.js App Router API 라우트가 이를 감싸고, 관리자 화면·카드 컴포넌트·데모 리스트가 API를 쓴다. 저장소는 `AdStore` 인터페이스 뒤의 JSON 파일 구현.

**Tech Stack:** Next.js 15 (App Router), React 19, TypeScript, Vitest. 외부 API: Google Places API (New) REST, Gemini `gemini-2.5-flash` generateContent REST. 추가 런타임 의존성 없음.

**Spec:** `docs/specs/2026-11-30-ad-card-agent-design.md`

## Global Constraints

- 키는 서버 환경변수로만: `GOOGLE_PLACES_API_KEY`, `GEMINI_API_KEY`(선택), `ADMIN_PASSWORD`. 클라이언트 번들·응답 JSON·사진 URL에 키가 절대 들어가지 않는다.
- 모든 광고 카드에 "광고" 표시와 사진 출처(구글 사진 작성자) 표시.
- 게시는 관리자 확인 후: 초안 `status: 'draft'`, 게시 시 `'published'`. 공개 목록 API는 `published`만 반환.
- 광고 간격 기본값 5 (가게 5개마다 광고 1개).
- AI 이미지 생성 없음. Gemini 없거나 실패 시 첫 사진 + 기본 문구로 대체.
- 관리자에게 보이는 오류 메시지는 한국어.
- 에이전트 로직은 `lib/ad-agent/` 밖의 코드에 의존하지 않는다.

## Review Focus

1. 주소 검색 결과가 없음 → 초안을 만들지 않고 "가게를 찾지 못했어요. 상호명과 동네를 함께 넣어 보세요" 오류. (Task 3 테스트)
2. 사진이 0장인 가게 → `photoName: null` 카드, 카드는 업종 이모지 기본 이미지로 표시. (Task 4, Task 7 테스트)
3. Gemini가 잘못된 JSON·범위 밖 사진 번호·30자 초과 문구를 줌 → 대체값 사용, 오류 없이 초안 생성. (Task 4 테스트)
4. 네이버/인스타 등 URL을 못 읽음(차단, 비HTML) → "이 링크에서 가게 정보를 못 읽었어요. 가게 주소를 넣어 주세요" 오류. (Task 2 테스트)
5. 사진 프록시에 임의 `name`을 넣어 다른 주소로 요청 → `places/{id}/photos/{id}` 형식만 허용, 아니면 400. (Task 6 테스트)

---

### Task 1: 프로젝트 뼈대 + 타입

**Files:**
- Create: `package.json`, `tsconfig.json`, `next.config.ts`, `vitest.config.ts`, `.gitignore` (`.env*.local`, `data/`, `node_modules`, `.next`), `.env.example`, `app/layout.tsx`, `app/page.tsx`(관리자·데모 링크만)
- Create: `lib/ad-agent/types.ts`

**Interfaces:**
- Produces:
  - `type PhotoRef = { name: string; widthPx: number; heightPx: number; attribution: string }`
  - `type PlaceCandidate = { placeId: string; name: string; address: string; lat: number; lng: number; category: string; photos: PhotoRef[] }`
  - `type AdStatus = 'draft' | 'published'`
  - `type AdCard = { id: string; placeId: string; name: string; address: string; lat: number; lng: number; category: string; photoName: string | null; photoAttribution: string | null; photoCandidates: PhotoRef[]; headline: string; sourceInput: string; status: AdStatus; createdAt: string; updatedAt: string }`
  - `class AdAgentError extends Error` (관리자에게 그대로 보여줄 한국어 메시지, `status: number`)

- [ ] **Step 1:** `npm init`, 설치: `next react react-dom`, dev: `typescript @types/node @types/react vitest`. scripts: `dev`, `build`, `test` (`vitest run`).
- [ ] **Step 2:** 타입 파일 작성.
- [ ] **Step 3:** `npx tsc --noEmit` → 오류 없음.
- [ ] **Step 4:** `git init` 후 커밋 `chore: scaffold ad agent project`.

### Task 2: 입력 해석 (URL/주소)

**Files:** Create `lib/ad-agent/input.ts`, Test `tests/input.test.ts`

**Interfaces:**
- Produces:
  - `classifyInput(raw: string): { kind: 'url'; url: string } | { kind: 'address'; text: string }` — 공백 제거 후 빈 값이면 `AdAgentError('주소나 사이트를 넣어 주세요', 400)`. `http(s)://`로 시작하거나 `www.`/도메인 형태면 url(없는 스킴은 `https://` 붙임).
  - `extractSiteInfo(html: string): { title: string | null; siteName: string | null; ogImage: string | null }` — `og:title`, `og:site_name`, `og:image`, `<title>` 순 정규식 파싱, HTML 엔티티(`&amp;` 등) 해제.
  - `resolveSearchQuery(raw: string, fetchFn: typeof fetch): Promise<string>` — 주소면 그대로, URL이면 5초 타임아웃으로 받아 `siteName ?? title`을 반환. 실패/비HTML/이름 없음 → `AdAgentError('이 링크에서 가게 정보를 못 읽었어요. 가게 주소를 넣어 주세요', 422)`.

- [ ] **Step 1: failing tests**
  - `classifyInput('  ')` throws status 400
  - `classifyInput('naver.me/abc')` → `{ kind: 'url', url: 'https://naver.me/abc' }`
  - `classifyInput('서울 강남구 테헤란로 1')` → `{ kind: 'address', text: '서울 강남구 테헤란로 1' }`
  - `extractSiteInfo('<meta property="og:title" content="혼밥식당 &amp; 바">')` → title `'혼밥식당 & 바'`
  - `resolveSearchQuery` with mocked fetch returning 403 → throws status 422
  - mocked fetch returning `content-type: application/json` → throws 422
  - mocked HTML with `og:site_name=혼밥식당` → `'혼밥식당'`
- [ ] **Step 2:** `npx vitest run tests/input.test.ts` → FAIL
- [ ] **Step 3:** 구현
- [ ] **Step 4:** 같은 명령 → PASS
- [ ] **Step 5:** 커밋 `feat: parse ad agent input`

### Task 3: 구글 Places 검색

**Files:** Create `lib/ad-agent/places.ts`, Test `tests/places.test.ts`

**Interfaces:**
- Consumes: `PlaceCandidate`, `PhotoRef`, `AdAgentError`
- Produces:
  - `searchPlace(query: string, opts: { apiKey: string; fetchFn: typeof fetch }): Promise<PlaceCandidate>` — `POST https://places.googleapis.com/v1/places:searchText`, 헤더 `X-Goog-Api-Key`, `X-Goog-FieldMask: places.id,places.displayName,places.formattedAddress,places.location,places.primaryTypeDisplayName,places.photos`, 본문 `{ textQuery: query, languageCode: 'ko', regionCode: 'KR', pageSize: 1 }`. 사진은 최대 10장, `attribution`은 `authorAttributions[0].displayName ?? ''`.
  - `fetchPhoto(photoName: string, maxWidthPx: number, opts): Promise<Response>` — `GET https://places.googleapis.com/v1/{photoName}/media?maxWidthPx=..` 헤더에 키(쿼리에 키 넣지 않음).
- 오류: 키 없음 → `AdAgentError('서버에 GOOGLE_PLACES_API_KEY가 설정되지 않았어요', 500)`; 결과 0개 → `AdAgentError('가게를 찾지 못했어요. 상호명과 동네를 함께 넣어 보세요', 404)`; 구글 4xx/5xx → `AdAgentError('구글 장소 검색이 실패했어요 (' + status + ')', 502)` (응답 본문의 `error.message`를 서버 로그에만).

- [ ] **Step 1: failing tests** (mock fetch)
  - 요청 URL·헤더·본문 확인, 응답 매핑: `displayName.text`→name, `location.latitude`→lat, `primaryTypeDisplayName.text`→category(없으면 `'음식점'`)
  - `{}` 응답 → throws 404
  - 403 응답 → throws 502
  - `apiKey: ''` → throws 500, fetch 호출 안 됨
  - `photos` 없음 → `photos: []`
- [ ] **Step 2:** FAIL 확인 → **Step 3:** 구현 → **Step 4:** PASS → **Step 5:** 커밋 `feat: search Google Places`

### Task 4: 사진 고르기 + 문구 (Gemini, 대체값)

**Files:** Create `lib/ad-agent/copywriter.ts`, Test `tests/copywriter.test.ts`

**Interfaces:**
- Consumes: `PlaceCandidate`
- Produces:
  - `fallbackHeadline(place: PlaceCandidate): string` → `` `혼자 와도 편한 ${place.category}, ${place.name}` `` 가 30자 넘으면 `` `혼밥하기 좋은 ${place.name}` ``, 그것도 넘으면 name을 잘라 30자.
  - `writeAd(place: PlaceCandidate, images: { mimeType: string; base64: string }[], opts: { apiKey?: string; fetchFn: typeof fetch }): Promise<{ photoIndex: number | null; headline: string }>`
    - 사진 0장 → `photoIndex: null`. 키 없음 → `{ photoIndex: images.length ? 0 : null, headline: fallbackHeadline(place) }`, fetch 안 함.
    - Gemini: `POST https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent`, 헤더 `x-goog-api-key`, `generationConfig.responseMimeType: 'application/json'`. 프롬프트: 사진들 중 간판·로고·가게 외관이 가장 잘 보이는 번호(0부터), 혼밥하는 사람에게 맞는 30자 이내 한국어 광고 문구, 사진에 없는 사실(가격·할인·순위) 지어내지 말 것. 응답 `{ "photoIndex": n, "headline": "..." }`.
    - 검증: photoIndex가 정수이고 범위 안이 아니면 0; headline이 문자열이 아니거나 비었거나 30자 초과면 `fallbackHeadline`. 네트워크/파싱 실패 → 전체 대체값 (예외 던지지 않음, 서버 로그만).

- [ ] **Step 1: failing tests**
  - fallbackHeadline 길이 ≤ 30 (긴 이름 40자 케이스 포함)
  - 키 없음 → fetch 미호출, 대체값
  - Gemini 정상 `{photoIndex:2, headline:'혼밥 성지 국밥집'}` (사진 3장) → 그대로
  - `photoIndex: 9` (사진 3장) → 0
  - headline 31자 → fallback
  - 응답 텍스트 `'not json'` → 대체값, throw 없음
  - images 0장 → `photoIndex: null`
- [ ] **Step 2–4:** FAIL → 구현 → PASS → **Step 5:** 커밋 `feat: pick photo and write ad copy`

### Task 5: 저장소 + 에이전트 조립 + 리스트 끼우기

**Files:** Create `lib/ad-agent/store.ts`, `lib/ad-agent/agent.ts`, `lib/ad-agent/interleave.ts`, `lib/ad-agent/index.ts`(공개 export); Test `tests/store.test.ts`, `tests/agent.test.ts`, `tests/interleave.test.ts`

**Interfaces:**
- Produces:
  - `interface AdStore { list(): Promise<AdCard[]>; get(id: string): Promise<AdCard | null>; save(card: AdCard): Promise<void>; remove(id: string): Promise<boolean> }`
  - `class JsonFileStore implements AdStore` — `constructor(filePath = path.join(process.cwd(), 'data', 'ads.json'))`; 파일 없으면 빈 목록; 쓰기는 임시 파일 후 rename. `getStore(): AdStore` 싱글턴 (교체 지점, 주석으로 표시).
  - `createDraft(raw: string, deps: { placesKey: string; geminiKey?: string; fetchFn: typeof fetch; store: AdStore; now?: () => Date; newId?: () => string }): Promise<AdCard>` — resolveSearchQuery → searchPlace → 사진 앞 4장을 `fetchPhoto(name, 400)`으로 받아 base64 → writeAd → AdCard(`status:'draft'`, photoCandidates=전체 photos) 저장 후 반환. 사진 다운로드 실패한 장은 건너뜀.
  - `updateAd(id, patch: { headline?: string; photoName?: string | null; status?: AdStatus }, store): Promise<AdCard>` — 없으면 `AdAgentError('광고를 찾지 못했어요', 404)`; headline 1–30자 아니면 400; photoName은 null이거나 photoCandidates 안의 name이어야 함, 아니면 400; photoAttribution 함께 갱신; updatedAt 갱신.
  - `interleaveAds<T>(items: T[], ads: AdCard[], every = 5): Array<{ type: 'item'; item: T } | { type: 'ad'; ad: AdCard }>` — 매 `every`개 뒤에 광고를 순서대로 하나씩, 광고가 떨어지면 더 넣지 않음, 리스트 끝에는 붙이지 않음. `every < 1`이면 5로.

- [ ] **Step 1: failing tests**
  - store: 임시 디렉터리에서 save→list→get→remove 왕복, 없는 파일 → `[]`
  - agent: 모든 fetch 목, 결과 `status==='draft'`, `photoName === photos[photoIndex].name`, 저장됨; 사진 0장 → `photoName: null`
  - updateAd: 31자 headline → 400; candidates에 없는 photoName → 400; status 'published' 반영
  - interleave: 12개 item, 광고 3개, every 5 → 위치 5와 11에 광고(총 14개), 세 번째 광고는 끝에 안 붙음; 광고 0개 → item만; items 3개 → 광고 없음
- [ ] **Step 2–4:** FAIL → 구현 → PASS → **Step 5:** 커밋 `feat: assemble ad agent with store`

### Task 6: API 라우트 + 관리자 인증

**Files:** Create `lib/ad-agent/auth.ts`, `app/api/ad-agent/draft/route.ts`, `app/api/ad-agent/ads/route.ts`, `app/api/ad-agent/ads/[id]/route.ts`, `app/api/ad-agent/photo/route.ts`, `lib/ad-agent/photo-name.ts`; Test `tests/auth.test.ts`, `tests/photo-name.test.ts`

**Interfaces:**
- Produces:
  - `isAdmin(req: Request): boolean` — 헤더 `x-admin-password`를 `ADMIN_PASSWORD`와 `crypto.timingSafeEqual`로 비교(길이 다르면 false); `ADMIN_PASSWORD` 미설정이면 항상 false.
  - `isValidPhotoName(name: string): boolean` — `/^places\/[A-Za-z0-9_-]+\/photos\/[A-Za-z0-9_-]+$/`
  - `POST /api/ad-agent/draft` (관리자) `{ input: string }` → `201 AdCard`
  - `GET /api/ad-agent/ads` — 공개: published만, 응답에서 `photoCandidates`·`sourceInput` 제외. `?all=1` + 관리자 → 전체.
  - `PATCH /api/ad-agent/ads/[id]` (관리자) → updateAd; `DELETE` (관리자) → 204/404
  - `GET /api/ad-agent/photo?name=..&w=..` — 이름 검증 실패 400, `w`는 100–1200로 고정, 구글 이미지 스트리밍 + `Cache-Control: public, max-age=86400`
  - 관리자 아님 → 401 `{ error: '관리자 비밀번호가 맞지 않아요' }`. `AdAgentError` → `{ error: message }` + status; 그 외 → 500 `{ error: '잠시 후 다시 시도해 주세요' }`.

- [ ] **Step 1: failing tests**: isAdmin(맞음/틀림/미설정/길이 다름), isValidPhotoName(정상, `../x`, `https://evil`, `places/a/photos/b?x=1` → false)
- [ ] **Step 2–4:** FAIL → 구현(라우트 포함) → PASS, `npx tsc --noEmit` 통과
- [ ] **Step 5:** 커밋 `feat: ad agent API routes`

### Task 7: 카드 컴포넌트, 관리자 화면, 데모 리스트, 연결 문서

**Files:** Create `components/ad-agent/AdCard.tsx`, `app/admin/ads/page.tsx`, `app/map-demo/page.tsx`, `INTEGRATION.md`, `README.md`

**Interfaces:**
- Consumes: Task 6 API, `interleaveAds`, `AdCard` 타입
- Produces: `<AdCard ad={AdCard} />` — 사진(`/api/ad-agent/photo?name=..&w=400`, 없으면 업종 이모지 🍚 칸), 상호명, 문구, 주소, 우상단 **"광고"** 배지, 사진 아래 작은 `사진: {attribution} / Google`. 클릭 시 `https://map.kakao.com/link/map/{name},{lat},{lng}` 새 탭.

- [ ] **Step 1:** 관리자 화면: 비밀번호 입력(sessionStorage 보관) → 주소/URL 입력 + "광고 만들기"(진행 중 표시) → 초안 미리보기(AdCard) + 사진 후보 썸네일 클릭으로 교체 + 문구 수정(30자 카운터) + "게시"/"게시 취소"/"삭제" → 아래에 전체 광고 목록과 상태.
- [ ] **Step 2:** 데모 리스트: 가짜 가게 12개 + `GET /api/ad-agent/ads` + `interleaveAds(…, 5)`로 렌더 (팀원 사이트 연결 예시).
- [ ] **Step 3:** `INTEGRATION.md`: 복사할 폴더 목록, 환경변수(로컬 `.env.local`, Vercel Environment Variables), 리스트에 `interleaveAds`+`AdCard` 끼우는 코드 예시, **Vercel에선 JsonFileStore가 저장 안 되므로 `getStore()`를 DB 구현으로 교체**하는 방법(Supabase 예시 인터페이스), 관리자 로그인 교체 지점, Places API 키 제한 권장.
- [ ] **Step 4:** `npm run build` 성공; `npm run dev` 후 `/admin/ads`, `/map-demo` 화면 확인(키 없으면 한국어 오류가 보이는지 포함).
- [ ] **Step 5:** 커밋 `feat: admin page, ad card, integration guide`

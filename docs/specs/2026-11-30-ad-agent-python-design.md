# 광고 카드 에이전트 — 파이썬판 설계 (팀원 앱 `혼밥 밥친구`용)

이전 설계(`2026-11-30-ad-card-agent-design.md`)의 목표·하지 않을 것·실패 조건은 그대로. 바뀐 점만 적는다.

## 왜 다시 만드나
팀원 앱(`k-1026/4P` → `혼밥/11_앱/혼밥앱`)은 Next.js가 아니라 **HTML 한 장(`public/index.html`) + Vercel 파이썬 함수(`api/*.py`, 표준 라이브러리만)** 이다. 사용자가 "파이썬으로 다시 만들기"를 골랐다.

## 바뀐 점
1. **가게는 팀 DB에서 먼저 찾는다.** `data/혼밥_동성로.db`(391곳, SQLite)의 `혼밥가게`·`식당`·`주요메뉴`·`근거`를 읽는다. 관리자가 이름/주소를 치면 후보 목록이 뜨고 하나를 고른다. 앱 번호(`data/store_ids.json`)도 붙여서 광고를 누르면 **앱 안의 가게 상세(`detail(id)`)** 가 열린다.
   - DB에 없는 가게는 "구글로 찾기"(이전 방식)로 만들 수 있다.
2. **AI 문구는 DB 사실만 쓴다.** 업종, 1인분 메뉴와 가격, '혼밥하기 좋아요' 수, 동네. 지어내기 금지.
3. **저장은 Supabase `ads` 구역** (`ads.ad_cards`, `restaurant_id`로 `honbap.restaurants`에 연결 — 팀 약속). 함수가 service_role 키로 읽고 쓴다. 키가 없으면(내 PC) `data/ads.json` 파일에 저장.
4. **API는 파일 하나** `api/ads.py` (`/api/ads`). Vercel 설정(`vercel.json`) 수정 없이 동작하도록 하위 경로 대신 `?photo=`, `?search=`, POST `{action}`을 쓴다.
5. **앱에 끼우기**: `public/ads.js` 한 파일 + `index.html` 두 줄 수정(스크립트 태그, `drawStores`의 `n.all.map(row)` → `HonbapAds.mix(...)`). 광고 줄은 앱의 `listrow` 모양을 따르고 "광고" 표시를 붙인다.
6. **관리자 화면** `public/admin_ads.html` (프레임워크 없이).
7. **PC 실행**: 팀원 파일을 고치지 않도록 `run_ads_local.py`가 `phone_app.Handler`를 이어받아 `/api/ads`만 더한다.

## 정한 것 (내 판단)
- 파이썬 3.9+ 표준 라이브러리만 (팀 규칙).
- 광고 순서: 기준점(내 위치/동네 가운데)에서 가까운 광고부터, 리스트 5줄마다 1개. 이미 리스트에 있는 같은 가게라도 광고는 따로 보인다.
- 우리 저장소(`ads_agent`)에는 `python/` 폴더에 팀원 앱과 같은 경로로 둔다. Next.js판은 참고용으로 그대로 둔다.

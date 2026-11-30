# 혼밥 밥친구 앱에 광고 카드 넣기 (파이썬판)

팀원 앱 `혼밥/11_앱/혼밥앱`(HTML 한 장 + Vercel 파이썬 함수)에 그대로 넣는 방법이에요. 파이썬 표준 라이브러리만 써요.

## 무엇을 하나
관리자가 **가게 이름·주소·홈페이지 주소** 중 하나를 넣으면 이렇게 처리해요.
1. **팀 혼밥 DB(391곳)에서 가게를 찾아요.** 홈페이지 주소면 페이지에서 가게 이름을 읽어 찾아요. DB에 없으면 구글에서 찾아요.
2. **간판·로고 사진 후보를 모아요.** 가게 홈페이지의 대표 이미지(og:image)와 로고 아이콘, 그리고 구글 장소 사진이에요. AI(Gemini)가 간판이나 로고가 가장 잘 보이는 사진을 골라요.
3. **AI가 광고 문구를 써요.** 30자 이내이고, 팀 DB의 사실(1인분 메뉴·가격, '혼밥하기 좋아요' 수)만 써요.
4. 관리자가 미리보기에서 사진이나 문구를 고치고 **게시**하면, 지도 화면 가게 목록에 **5줄마다 1개씩** "광고" 표시와 함께 나와요. 광고를 누르면 앱의 가게 상세가 열려요.

## 1. 파일 복사 (앱 폴더 `혼밥앱/` 기준)

```
ad_agent/              ← 에이전트 본체 (폴더 통째로)
api/ads.py             ← Vercel 함수 /api/ads
public/ads.js          ← 지도 목록에 광고 끼우기
public/admin_ads.html  ← 관리자 화면 (/admin_ads.html)
run_ads_local.py       ← PC 실행 (run_local.py 대신)
apply_ads_patch.py     ← index.html 자동 수정
```

`vercel.json`은 고치지 않아도 돼요.

## 2. index.html 고치기 (두 군데)

```powershell
python apply_ads_patch.py
```

여러 번 실행해도 한 번만 고쳐요. 고치는 내용은 이래요.
- `<script src="config.js">` 앞에 `<script src="ads.js"></script>`를 넣어요.
- `drawStores()`의 `n.all.map(row)`, `renderMap()`의 `list.map(row)`를 `HonbapAds.mix(…, 기준점)`으로 감싸요.

⚠️ `python agents/real_stores.py`로 index.html을 다시 만들어도 이 부분은 그대로 남아요. 가게 목록(`const R`)만 바뀌기 때문이에요. 혹시 HTML 전체를 새로 받았다면 `apply_ads_patch.py`를 한 번 더 실행하세요.

## 3. Supabase에 광고 표 만들기 (팀 Supabase 주인 계정에서 한 번)

1. SQL Editor에서 `supabase/ads.sql`을 실행해요. `ads` 구역과 `ads.ad_cards` 표가 생기고, `restaurant_id`가 `honbap.restaurants`에 연결돼요.
2. Project Settings → Data API → **Exposed schemas**에 `ads`를 더해요.
3. Project Settings → API에서 **service_role 키**를 복사해요. **서버 환경변수에만** 넣고, 화면이나 GitHub에는 절대 넣지 마세요.

## 4. 환경변수

| 이름 | 필수 | 설명 |
|---|---|---|
| `ADMIN_PASSWORD` | ✅ | 관리자 화면 비밀번호. 길고 추측하기 어렵게 (시도 횟수 제한 없음) |
| `SUPABASE_URL` | ✅ (Vercel) | `https://<프로젝트>.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | ✅ (Vercel) | 서버에서만. 없으면 PC에서는 `data/ads.json`에 저장 |
| `GOOGLE_PLACES_API_KEY` | 권장 | 구글 장소(Places API (New)). 없으면 홈페이지 사진·팀 DB만 씀 |
| `GEMINI_API_KEY` | 권장 | 없으면 기본 문구 + 첫 사진 |
| `GEMINI_MODEL` | 선택 | 기본 `gemini-flash-lite-latest` |

- PC: `.env` 파일 (팀원 앱 `.env.example`과 같은 곳)
- Vercel: Settings → Environment Variables → 다시 배포

## 5. PC에서 실행

```powershell
python run_ads_local.py
```

- 앱: http://localhost:8770
- 광고 관리자: http://localhost:8770/admin_ads.html

## 6. 시험

```powershell
python -m unittest discover -s tests -t tests
```

`tests/` 폴더는 `ads_agent` 저장소의 `python/tests`에 있어요. 외부 API는 전부 가짜로 대체해서 시험해요.

## 알아 둘 것
- **구글 사진:** 지금 쓰는 구글 프로젝트는 사진 요청에 `403 PERMISSION_DENIED`가 나요. 그래서 구글 사진은 안 오고, 홈페이지 로고와 이미지만 쓰여요. Google Cloud에서 결제 계정과 할당량을 확인하면 코드를 고치지 않아도 구글 사진이 함께 들어와요.
- **안전장치:**
  - 인스타·네이버·카카오 같은 플랫폼 링크는 막아요.
  - 내부망 주소(localhost, 사설 IP)는 읽지 않아요. 리다이렉트로 넘어간 주소도 다시 확인해요.
  - 이미지는 jpeg·png·webp·gif만, 3MB까지만 받아요.
  - 사진 프록시는 저장된 광고의 사진만 내보내요.
- **체인점 홈페이지**(예: 맘스터치)는 팀 DB에서 이름이 맞는 첫 지점으로 연결돼요. 미리보기에서 지점을 꼭 확인하세요. 다른 지점이면 검색으로 그 지점을 골라 다시 만들면 돼요.

---

# 앱 아이콘 (밥톨이 삼각김밥)

휴대폰에서 "홈 화면에 추가"했을 때와 브라우저 탭에 보이는 아이콘이에요. 앱 캐릭터 **'밥톨이' Lv.1(삼각김밥)** 그림을 앱 색(크림 → 살구) 배경에 올렸어요.

1. 복사: `public/icons/` 폴더 통째로, `public/manifest.webmanifest`, `apply_icon_patch.py`
2. `python apply_icon_patch.py`를 실행하면 `index.html`의 `<title>` 바로 아래에 아이콘 태그가 들어가요. 여러 번 실행해도 한 번만 들어가요.
3. 배포하고 휴대폰에서 확인해요.
   - 아이폰: 사파리 → 공유 → 홈 화면에 추가
   - 안드로이드: 크롬 ⋮ → 홈 화면에 추가

| 파일 | 쓰이는 곳 |
|---|---|
| `icons/apple-touch-icon.png` (180) | 아이폰 홈 화면 |
| `icons/icon-192.png`, `icons/icon-512.png` | 안드로이드 홈 화면·시작 화면 |
| `icons/icon-maskable-512.png` | 안드로이드가 동그라미 등으로 잘라도 캐릭터가 안 잘리는 판 |
| `icons/favicon.ico`, `icons/favicon-32.png` | 브라우저 탭 |

아이콘을 다시 만들려면 저장소 맨 위 `icons/` 폴더의 프로그램을 써요. 밥톨이를 고해상도로 새로 그린 다음(`python icons/draw_bobtori.py icons/bobtori_hd_2048.png 2048`), 아이콘을 만들어요(`python icons/make_icons.py icons/bobtori_hd_2048.png icons/out`). 큰 판(1024px)과 캐릭터 그림(2048px, 투명 배경)도 함께 나와요.

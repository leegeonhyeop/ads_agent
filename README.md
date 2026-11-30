# 혼밥 밥친구 광고 카드 에이전트

> **팀원 앱(혼밥 밥친구, HTML + 파이썬)에 넣을 버전은 [`python/`](python/) 이에요.** 넣는 방법: [python/INTEGRATION.md](python/INTEGRATION.md)
> 아래 Next.js 버전은 처음 만든 참고용이에요.


관리자가 **가게 사이트 주소나 위치 주소**를 넣으면 에이전트가 처리해요.
1. 구글 장소에서 가게와 사진을 찾아요.
2. Gemini가 **간판/로고 사진**을 고르고 **광고 문구**를 써요.
3. 관리자가 미리보기에서 확인하고 **게시**하면, 지도 가게 리스트에 5개마다 하나씩 광고 카드로 나와요.

## 실행

```bash
npm install
cp .env.example .env.local   # 값 채우기: GOOGLE_PLACES_API_KEY, ADMIN_PASSWORD, (선택) GEMINI_API_KEY
npm run dev
```

- 관리자: http://localhost:3000/admin/ads
- 데모 리스트: http://localhost:3000/map-demo

## 테스트

```bash
npm test          # 단위 테스트 (외부 API는 가짜로 대체)
npm run build     # 빌드 확인
```

팀원 사이트에 넣는 방법은 [INTEGRATION.md](INTEGRATION.md)를 보세요.

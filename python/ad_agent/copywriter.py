"""Gemini로 사진 고르기 + 광고 문구. 실패하면 언제나 대체값(첫 사진 + 기본 문구)."""
import base64
import json

HEADLINE_MAX = 30
DEFAULT_MODEL = "gemini-flash-lite-latest"  # 구글이 최신 Flash-Lite로 계속 이어 주는 이름. GEMINI_MODEL로 바꿀 수 있음


def _clip(text, n):
    return text if len(text) <= n else text[:n]


def fallback_headline(store):
    name = store["name"]
    for text in (f"혼자 와도 편한 {store.get('category') or '식당'}, {name}", f"혼밥하기 좋은 {name}"):
        if len(text) <= HEADLINE_MAX:
            return text
    return _clip(name, HEADLINE_MAX)


def inline_part(image, mime="image/jpeg"):
    return {"inlineData": {"mimeType": mime, "data": base64.b64encode(image).decode()}}


def _facts(store):
    lines = [f"가게: {store['name']}", f"업종: {store.get('category') or '음식점'}"]
    if store.get("dong"):
        lines.append(f"동네: 대구 동성로 {store['dong']}")
    if store.get("one_serving"):
        lines.append(f"1인분 메뉴: {store['one_serving']}")
    menus = [f"{m['name']} {m['price']}원" if m.get("price") else m["name"] for m in store.get("main_menus") or []]
    if menus:
        lines.append(f"주요 메뉴: {', '.join(menus)}")
    if store.get("solo_reviews"):
        lines.append(f"네이버 리뷰 '혼밥하기 좋아요' {store['solo_reviews']}명")
    return "\n".join(lines)


def _prompt(store, count):
    pick = (f"사진 {count}장(0번부터) 중 간판·로고·가게 외관이 가장 잘 보이는 사진 번호를 골라. 없으면 가게를 가장 잘 보여 주는 사진."
            if count else "사진은 없어. photoIndex는 null.")
    return "\n".join([
        '너는 혼자 밥 먹는 사람을 위한 앱 "혼밥 밥친구"의 광고 카드 편집자야.',
        "아래 사실만 써. 적혀 있지 않은 가격·할인·순위·'최고' 같은 말은 지어내지 마.",
        _facts(store),
        pick,
        f"혼밥러에게 이 가게를 추천하는 한국어 광고 문구 한 줄을 {HEADLINE_MAX}자 이내로 써.",
        '반드시 JSON으로만 답해: {"photoIndex": 숫자 또는 null, "headline": "문구"}',
    ])


def write_ad(store, images, api_key, http, model=None, mimes=None):
    """images: 사진 바이트 목록. 돌려주는 값: {"photo_index": 번호 또는 None, "headline": 문구}"""
    fallback = {"photo_index": 0 if images else None, "headline": fallback_headline(store)}
    if not api_key:
        return fallback
    mimes = mimes or ["image/jpeg"] * len(images)
    body = {
        "contents": [{"role": "user", "parts": [{"text": _prompt(store, len(images))}]
                      + [inline_part(img, mime) for img, mime in zip(images, mimes)]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.7},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model or DEFAULT_MODEL}:generateContent"
    try:
        status, _, data = http("POST", url, {"Content-Type": "application/json", "x-goog-api-key": api_key},
                               json.dumps(body, ensure_ascii=False).encode("utf-8"), 20)
        if status >= 400:
            raise RuntimeError(f"Gemini HTTP {status}: {data[:300]!r}")
        parts = json.loads(data)["candidates"][0]["content"]["parts"]
        answer = json.loads("".join(p.get("text", "") for p in parts))
        if isinstance(answer, list):
            answer = answer[0] if answer else None
        if not isinstance(answer, dict):
            raise ValueError("JSON 객체가 아님")
    except Exception as error:  # 어떤 실패든 대체값으로
        print(f"[ad-agent] Gemini 실패, 기본 문구 사용: {type(error).__name__}: {str(error)[:200]}")
        return fallback

    idx = answer.get("photoIndex")
    photo_index = None if not images else idx if isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < len(images) else 0
    headline = answer.get("headline")
    headline = headline.strip() if isinstance(headline, str) else ""
    if not headline or len(headline) > HEADLINE_MAX:
        headline = fallback["headline"]
    return {"photo_index": photo_index, "headline": headline}

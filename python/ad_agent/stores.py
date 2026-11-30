"""팀 혼밥 DB(data/혼밥_동성로.db)에서 광고할 가게를 찾는다. 읽기만 한다.

광고 문구에 쓸 사실(업종, 1인분 메뉴·가격, '혼밥하기 좋아요' 수)과
앱 번호(data/store_ids.json)를 함께 돌려준다. 앱 번호가 있으면 광고를 눌렀을 때 앱의 가게 상세가 열린다.
"""
import json
import os
import re
import sqlite3
import threading

# DB 업종 -> 아이콘 (팀원 앱 agents/real_stores.py 의 KINDS 와 같은 아이콘)
ICONS = {
    "백반/한정식": "🍚", "일식 회/초밥": "🍣", "경양식": "🍛", "김밥/만두/분식": "🍙", "중국집": "🥟",
    "국/탕/찌개류": "🍲", "베트남식 전문": "🍜", "일식 면 요리": "🍜", "마라탕/훠궈": "🌶",
    "토스트/샌드위치/샐러드": "🥪", "버거": "🍔", "돼지고기 구이/찜": "🥓", "국수/칼국수": "🍜",
    "패밀리레스토랑": "🍽", "일식 카레/돈가스/덮밥": "🍛", "소고기 구이/찜": "🥩", "냉면/밀면": "🍜",
    "기타 서양식 음식점": "🍝", "파스타/스테이크": "🍝", "횟집": "🐟", "닭/오리고기 구이/찜": "🍗",
    "기타 일식 음식점": "🍱", "그 외 기타 간이 음식점": "🍴", "뷔페": "🍽", "기타 한식 음식점": "🍚",
    "기타 동남아식 전문": "🍛",
}
DEFAULT_ICON = "🍴"

_LOCK = threading.Lock()
_CACHE = {}


def icon_for(category):
    return ICONS.get(category or "", DEFAULT_ICON)


def _read_ids(ids_path):
    try:
        with open(ids_path, encoding="utf-8") as f:
            return {str(k): int(v) for k, v in json.load(f).items()}
    except (OSError, ValueError, TypeError):
        return {}


def _read(db_path, ids_path):
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        shops = con.execute(
            "SELECT 식당ID, 상호, 업종, 행정동, 도로명주소, 위도, 경도, 혼밥후기수, 일인메뉴 FROM 혼밥가게 ORDER BY 식당ID"
        ).fetchall()
        mains = {}
        for r in con.execute("SELECT 식당ID, 메뉴명, 가격, 가격단위 FROM 주요메뉴 ORDER BY rowid"):
            mains.setdefault(r["식당ID"], []).append({"name": r["메뉴명"], "price": r["가격"], "unit": r["가격단위"]})
    finally:
        con.close()
    ids = _read_ids(ids_path)
    return [
        {
            "restaurant_id": s["식당ID"],
            "app_id": ids.get(s["식당ID"]),
            "name": s["상호"],
            "category": s["업종"] or "",
            "icon": icon_for(s["업종"]),
            "dong": s["행정동"] or "",
            "address": s["도로명주소"] or "",
            "lat": s["위도"],
            "lng": s["경도"],
            "solo_reviews": s["혼밥후기수"],
            "one_serving": s["일인메뉴"],
            "main_menus": mains.get(s["식당ID"], [])[:3],
        }
        for s in shops
    ]


def load_stores(db_path, ids_path):
    """가게 목록. 파일이 바뀌지 않았으면 전에 읽은 것을 다시 쓴다."""
    try:
        key = (os.path.abspath(db_path), os.path.getmtime(db_path), os.path.abspath(ids_path),
               os.path.getmtime(ids_path) if os.path.exists(ids_path) else None)
    except OSError:
        key = None
    with _LOCK:
        if key is not None and _CACHE.get("key") == key:
            return _CACHE["value"]
        value = _read(db_path, ids_path)
        _CACHE.update(key=key, value=value)
        return value


def get_store(stores, restaurant_id):
    return next((s for s in stores if s["restaurant_id"] == restaurant_id), None)


_SPACE = re.compile(r"\s+")


def _norm(text):
    return _SPACE.sub("", str(text or "")).lower()


def search_stores(stores, query, limit=8):
    """이름·주소로 찾기. 낱말이 모두 이름이나 주소에 있어야 하고, 이름에 맞을수록 앞에 온다."""
    words = [_norm(w) for w in _SPACE.split(str(query or "").strip()) if w]
    if not words:
        return []
    whole = _norm(query)
    scored = []
    for s in stores:
        name, addr = _norm(s["name"]), _norm(s["address"])
        score = 0
        for w in words:
            if w in name:
                score += 3
            elif w in addr:
                score += 1
            else:
                score = -1
                break
        if score < 0:
            continue
        if whole in name:
            score += 5
        scored.append((score, s["solo_reviews"] or 0, s))
    scored.sort(key=lambda t: (-t[0], -t[1], t[2]["name"]))
    return [s for _, _, s in scored[:limit]]

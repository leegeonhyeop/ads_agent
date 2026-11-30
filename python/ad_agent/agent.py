"""광고 카드 만들기·고치기.

create_draft(deps, restaurant_id=...)  팀 DB 가게로 초안 (이름·좌표·사실은 DB 값, 사진만 구글)
create_draft(deps, query=...)          DB에 없는 가게: 구글로 찾아서 초안
"""
import math
import uuid
from datetime import datetime, timezone

from . import copywriter, places
from .errors import AdAgentError
from .stores import DEFAULT_ICON, get_store

PHOTOS_FOR_AI = 4
SAME_PLACE_M = 300  # 구글 장소가 DB 가게에서 이보다 멀면 다른 가게로 보고 사진을 쓰지 않는다


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def distance_m(lat1, lng1, lat2, lng2):
    k = math.pi / 180
    x = (lng2 - lng1) * k * math.cos((lat1 + lat2) * k / 2)
    y = (lat2 - lat1) * k
    return math.hypot(x, y) * 6371000


def _download(candidates, deps):
    got = []
    for ref in candidates[:PHOTOS_FOR_AI]:
        try:
            status, image, mime = places.fetch_photo(ref["name"], 400, deps["places_key"], deps["http"])
        except Exception as error:
            print(f"[ad-agent] 사진 받기 실패 {ref['name']}: {type(error).__name__}")
            continue
        if status == 200 and image:
            got.append((ref, image, mime))
    return got


def _google_photos_for(store, deps):
    """팀 DB 가게의 구글 사진 후보와 구글 장소 번호. 못 찾거나 키가 없으면 빈 목록."""
    if not deps.get("places_key"):
        return None, []
    try:
        place = places.search_place(f"{store['name']} {store['address']}", deps["places_key"], deps["http"],
                                    near=(store["lat"], store["lng"]))
    except AdAgentError as error:
        print(f"[ad-agent] 구글에서 사진을 찾지 못함: {error.message}")
        return None, []
    if place["lat"] is None or distance_m(store["lat"], store["lng"], place["lat"], place["lng"]) > SAME_PLACE_M:
        print(f"[ad-agent] 구글 장소가 DB 가게와 멀어서 사진을 쓰지 않음: {place['name']}")
        return None, []
    return place["place_id"], place["photos"]


def create_draft(deps, restaurant_id=None, query=None):
    if restaurant_id:
        store = get_store(deps["stores"], restaurant_id)
        if not store:
            raise AdAgentError("팀 DB에서 이 가게를 찾지 못했어요", 404)
        place_id, candidates = _google_photos_for(store, deps)
        source = f"db:{restaurant_id}"
    else:
        query = (query or "").strip()
        if not query:
            raise AdAgentError("가게를 고르거나 이름·주소를 넣어 주세요", 400)
        place = places.search_place(query, deps.get("places_key"), deps["http"])
        store = {"restaurant_id": None, "app_id": None, "name": place["name"], "category": place["category"],
                 "icon": DEFAULT_ICON, "dong": "", "address": place["address"], "lat": place["lat"], "lng": place["lng"],
                 "solo_reviews": None, "one_serving": None, "main_menus": []}
        place_id, candidates = place["place_id"], place["photos"]
        source = f"google:{query}"

    got = _download(candidates, deps) if candidates else []
    copy = copywriter.write_ad(store, [g[1] for g in got], deps.get("gemini_key"), deps["http"],
                               model=deps.get("gemini_model"), mimes=[g[2] for g in got])
    chosen = got[copy["photo_index"]][0] if copy["photo_index"] is not None and got else None
    now = (deps.get("now") or _now)()
    card = {
        "id": (deps.get("new_id") or (lambda: uuid.uuid4().hex))(),
        "restaurant_id": store["restaurant_id"], "app_id": store["app_id"], "place_id": place_id,
        "name": store["name"], "category": store["category"], "icon": store["icon"], "address": store["address"],
        "lat": store["lat"], "lng": store["lng"],
        "photo_name": chosen["name"] if chosen else None,
        "photo_attribution": chosen["attribution"] if chosen else None,
        "photo_attribution_uri": chosen["attribution_uri"] if chosen else None,
        "photo_candidates": candidates,
        "headline": copy["headline"], "source": source, "status": "draft", "created_at": now, "updated_at": now,
    }
    deps["ad_store"].save(card)
    return card


_MISSING = object()


def update_ad(ad_store, ad_id, headline=None, photo_name=_MISSING, status=None, now=None):
    card = ad_store.get(ad_id)
    if not card:
        raise AdAgentError("광고를 찾지 못했어요", 404)
    card = dict(card)
    if headline is not None:
        text = str(headline).strip()
        if not text or len(text) > copywriter.HEADLINE_MAX:
            raise AdAgentError(f"광고 문구는 1~{copywriter.HEADLINE_MAX}자로 써 주세요", 400)
        card["headline"] = text
    if photo_name is not _MISSING:
        if photo_name is None:
            card.update(photo_name=None, photo_attribution=None, photo_attribution_uri=None)
        else:
            ref = next((p for p in card.get("photo_candidates") or [] if p["name"] == photo_name), None)
            if not ref:
                raise AdAgentError("이 가게의 사진 후보가 아니에요", 400)
            card.update(photo_name=ref["name"], photo_attribution=ref["attribution"], photo_attribution_uri=ref["attribution_uri"])
    if status is not None:
        if status not in ("draft", "published"):
            raise AdAgentError("상태 값이 올바르지 않아요", 400)
        card["status"] = status
    card["updated_at"] = (now or _now)()
    ad_store.save(card)
    return card


def refresh_photos(ad_store, card, api_key, http):
    """만료된 사진 이름을 장소 번호로 새로 받는다. 고른 사진은 같은 순번, 없으면 첫 사진."""
    if not card.get("place_id"):
        return card
    fresh = places.place_photos(card["place_id"], api_key, http)
    old = [p["name"] for p in card.get("photo_candidates") or []]
    chosen = None
    if card.get("photo_name") and fresh:
        i = old.index(card["photo_name"]) if card["photo_name"] in old else 0
        chosen = fresh[i] if i < len(fresh) else fresh[0]
    card = dict(card, photo_candidates=fresh, photo_name=chosen["name"] if chosen else None,
                photo_attribution=chosen["attribution"] if chosen else None,
                photo_attribution_uri=chosen["attribution_uri"] if chosen else None, updated_at=_now())
    ad_store.save(card)
    return card

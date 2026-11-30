"""광고 카드 만들기·고치기.

create_draft(deps, restaurant_id=...)  팀 DB 가게 (이름·좌표·사실은 DB 값, 사진은 홈페이지·구글)
create_draft(deps, url=...)            가게 홈페이지 주소: 이름을 읽어 팀 DB → 구글 순서로 가게를 찾는다
create_draft(deps, query=...)          DB에 없는 가게: 구글로 찾기

사진 후보 = 홈페이지 이미지(og:image·로고, source "site") + 구글 사진(source "google").
AI가 간판·로고가 잘 보이는 것을 고른다.
"""
import math
import re
import uuid
from datetime import datetime, timezone

from . import copywriter, places, site
from .errors import AdAgentError
from .stores import DEFAULT_ICON, get_store, search_stores

PHOTOS_FOR_AI = 4
SAME_PLACE_M = 300  # 구글 장소가 DB 가게에서 이보다 멀면 다른 가게로 보고 쓰지 않는다
SITE_CREDIT = "가게 홈페이지"


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def distance_m(lat1, lng1, lat2, lng2):
    k = math.pi / 180
    x = (lng2 - lng1) * k * math.cos((lat1 + lat2) * k / 2)
    y = (lat2 - lat1) * k
    return math.hypot(x, y) * 6371000


def _resolve(deps):
    return deps.get("resolve") or site._default_resolve


def _site_candidates(info):
    return [{"name": img, "attribution": SITE_CREDIT, "attribution_uri": info["url"], "source": "site"}
            for img in info["images"]]


def _site_info(url, deps):
    """홈페이지를 읽되, 실패하면 None (DB 가게 사진 찾기 같은 '덤' 용도)."""
    if not url:
        return None
    try:
        return site.read_site(url, deps["http"], _resolve(deps))
    except AdAgentError as error:
        print(f"[ad-agent] 홈페이지에서 사진을 못 가져옴: {error.message}")
        return None


def _download(candidates, deps):
    got = []
    for ref in candidates:
        if len(got) >= PHOTOS_FOR_AI:
            break
        try:
            if ref.get("source") == "site":
                result = site.fetch_image(ref["name"], deps["http"], _resolve(deps))
                image, mime = result if result else (None, None)
            else:
                status, image, mime = places.fetch_photo(ref["name"], 400, deps["places_key"], deps["http"])
        except Exception as error:
            print(f"[ad-agent] 사진 받기 실패 {ref['name'][:80]}: {type(error).__name__}")
            continue
        if image:
            got.append((ref, image, mime))
    return got


def _google_for(store, deps):
    """팀 DB 가게에 맞는 구글 장소. 못 찾거나, 키가 없거나, 너무 멀면 None."""
    if not deps.get("places_key"):
        return None
    try:
        place = places.search_place(f"{store['name']} {store['address']}", deps["places_key"], deps["http"],
                                    near=(store["lat"], store["lng"]))
    except AdAgentError as error:
        print(f"[ad-agent] 구글에서 가게를 찾지 못함: {error.message}")
        return None
    if place["lat"] is None or distance_m(store["lat"], store["lng"], place["lat"], place["lng"]) > SAME_PLACE_M:
        print(f"[ad-agent] 구글 장소가 DB 가게와 멀어서 쓰지 않음: {place['name']}")
        return None
    return place


def _norm(text):
    return re.sub(r"\s+", "", text or "").lower()


MIN_MATCH_NAME = 3            # "국밥", "분식"처럼 짧은 이름으로는 DB 가게를 고르지 않는다
AREA = (35.8690, 128.5955)    # 동성로 가운데 (팀원 앱 real_stores.AREA)
AREA_RADIUS_M = 5000          # DB에 없는 가게를 구글로 찾을 때 이보다 멀면 다른 지역 가게로 본다


def _db_match(stores, name):
    """홈페이지 이름과 맞는 팀 DB 가게. 지점이 여러 곳이면 관리자가 고르게 한다(409)."""
    b = _norm(name)
    if len(b) < MIN_MATCH_NAME:
        return None
    hits = [s for s in search_stores(stores, name, limit=20) if b in _norm(s["name"]) or _norm(s["name"]) in b]
    if len(hits) == 1:
        return hits[0]
    if hits:
        names = ", ".join(s["name"] for s in hits[:6]) + (" …" if len(hits) > 6 else "")
        raise AdAgentError(f"'{name}' 지점이 팀 DB에 여러 곳이에요 ({names}). 검색칸에 지점 이름을 넣어 골라 주세요", 409)
    return None


def _google_in_area(name, deps):
    """DB에 없는 가게를 동성로 근처에서 구글로 찾는다. 멀면 None."""
    if not deps.get("places_key"):
        return None
    try:
        place = places.search_place(name, deps["places_key"], deps["http"], near=AREA)
    except AdAgentError as error:
        print(f"[ad-agent] 구글에서 가게를 찾지 못함: {error.message}")
        return None
    if place["lat"] is None or distance_m(AREA[0], AREA[1], place["lat"], place["lng"]) > AREA_RADIUS_M:
        print(f"[ad-agent] 구글 결과가 동성로에서 멀어서 쓰지 않음: {place['name']}")
        return None
    return place


def _google_only_store(place):
    return {"restaurant_id": None, "app_id": None, "name": place["name"], "category": place["category"],
            "icon": DEFAULT_ICON, "dong": "", "address": place["address"], "lat": place["lat"], "lng": place["lng"],
            "solo_reviews": None, "one_serving": None, "main_menus": []}


def create_draft(deps, restaurant_id=None, url=None, query=None):
    place = None
    site_photos = []
    if restaurant_id:
        store = get_store(deps["stores"], restaurant_id)
        if not store:
            raise AdAgentError("팀 DB에서 이 가게를 찾지 못했어요", 404)
        place = _google_for(store, deps)
        info = _site_info(place["website"], deps) if place and place.get("website") else None
        site_photos = _site_candidates(info) if info else []
        source = f"db:{restaurant_id}"
    elif url and url.strip():
        info = site.read_site(url, deps["http"], _resolve(deps))  # 못 읽으면 관리자에게 이유를 보여 준다
        site_photos = _site_candidates(info)
        store = _db_match(deps["stores"], info["name"])
        if store:
            place = _google_for(store, deps)
        else:
            place = _google_in_area(info["name"], deps)
            store = _google_only_store(place) if place else _google_only_store(
                {"name": info["name"], "category": "음식점", "address": "", "lat": None, "lng": None})
        source = f"url:{info['url']}"
    else:
        query = (query or "").strip()
        if not query:
            raise AdAgentError("가게를 고르거나 이름·주소·홈페이지 주소를 넣어 주세요", 400)
        place = places.search_place(query, deps.get("places_key"), deps["http"])
        store = _google_only_store(place)
        info = _site_info(place.get("website"), deps) if place.get("website") else None
        site_photos = _site_candidates(info) if info else []
        source = f"google:{query}"

    candidates = site_photos + (place["photos"] if place else [])
    got = _download(candidates, deps) if candidates else []
    copy = copywriter.write_ad(store, [g[1] for g in got], deps.get("gemini_key"), deps["http"],
                               model=deps.get("gemini_model"), mimes=[g[2] for g in got])
    chosen = got[copy["photo_index"]][0] if copy["photo_index"] is not None and got else None
    now = (deps.get("now") or _now)()
    card = {
        "id": (deps.get("new_id") or (lambda: uuid.uuid4().hex))(),
        "restaurant_id": store["restaurant_id"], "app_id": store["app_id"], "place_id": place["place_id"] if place else None,
        "name": store["name"], "category": store["category"], "icon": store["icon"], "address": store["address"],
        "lat": store["lat"], "lng": store["lng"],
        "photo_candidates": candidates,
        "headline": copy["headline"], "source": source, "status": "draft", "created_at": now, "updated_at": now,
    }
    _set_photo(card, chosen)
    deps["ad_store"].save(card)
    return card


def _set_photo(card, ref):
    card.update(photo_name=ref["name"] if ref else None,
                photo_attribution=ref["attribution"] if ref else None,
                photo_attribution_uri=ref.get("attribution_uri") if ref else None,
                photo_source=ref.get("source", "google") if ref else None)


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
            _set_photo(card, None)
        else:
            ref = next((p for p in card.get("photo_candidates") or [] if p["name"] == photo_name), None)
            if not ref:
                raise AdAgentError("이 가게의 사진 후보가 아니에요", 400)
            _set_photo(card, ref)
    if status is not None:
        if status not in ("draft", "published"):
            raise AdAgentError("상태 값이 올바르지 않아요", 400)
        card["status"] = status
    card["updated_at"] = (now or _now)()
    ad_store.save(card)
    return card


def refresh_photos(ad_store, card, api_key, http):
    """만료된 구글 사진 이름을 장소 번호로 새로 받는다. 홈페이지 사진은 그대로 둔다.
    저장할 때는 가장 최근 카드를 다시 읽어 사진 칸만 바꾼다 (그 사이 관리자가 고친 문구·상태를 덮지 않게)."""
    if not card.get("place_id"):
        return card
    fresh = places.place_photos(card["place_id"], api_key, http)
    latest = ad_store.get(card["id"]) or card
    old_google = [p for p in latest.get("photo_candidates") or [] if p.get("source", "google") == "google"]
    site_photos = [p for p in latest.get("photo_candidates") or [] if p.get("source") == "site"]
    out = dict(latest, photo_candidates=site_photos + fresh, updated_at=_now())
    if latest.get("photo_source", "google") == "google" and latest.get("photo_name"):
        names = [p["name"] for p in old_google]
        i = names.index(latest["photo_name"]) if latest["photo_name"] in names else 0
        _set_photo(out, (fresh[i] if i < len(fresh) else fresh[0]) if fresh else None)
    ad_store.save(out)
    return out

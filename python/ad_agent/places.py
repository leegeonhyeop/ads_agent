"""구글 장소 API (New): 가게 찾기, 사진 목록, 사진 받기. 키는 헤더로만 보낸다."""
import json
import re
from urllib.parse import quote

from .errors import AdAgentError

BASE = "https://places.googleapis.com/v1"
FIELDS = "places.id,places.displayName,places.formattedAddress,places.location,places.primaryTypeDisplayName,places.photos,places.websiteUri"
MAX_PHOTOS = 10
_PHOTO_NAME = re.compile(r"^places/[A-Za-z0-9_-]+/photos/[A-Za-z0-9_-]+$")


def valid_photo_name(name):
    return bool(_PHOTO_NAME.match(name or ""))


def _need_key(api_key):
    if not api_key:
        raise AdAgentError("서버에 GOOGLE_PLACES_API_KEY가 설정되지 않았어요", 500)


def _photos(raw):
    out = []
    for p in (raw or [])[:MAX_PHOTOS]:
        if not valid_photo_name(p.get("name")):
            continue
        author = (p.get("authorAttributions") or [{}])[0]
        out.append({"name": p["name"], "attribution": author.get("displayName", ""), "attribution_uri": author.get("uri", ""),
                    "source": "google"})
    return out


def search_place(query, api_key, http, near=None):
    """가장 잘 맞는 장소 하나. near=(lat, lng)이면 그 근처를 먼저 본다."""
    _need_key(api_key)
    body = {"textQuery": query, "languageCode": "ko", "regionCode": "KR", "pageSize": 1}
    if near:
        body["locationBias"] = {"circle": {"center": {"latitude": near[0], "longitude": near[1]}, "radius": 500.0}}
    status, _, data = http(
        "POST", f"{BASE}/places:searchText",
        {"Content-Type": "application/json", "X-Goog-Api-Key": api_key, "X-Goog-FieldMask": FIELDS},
        json.dumps(body, ensure_ascii=False).encode("utf-8"), 15,
    )
    if status >= 400:
        print(f"[ad-agent] Places search failed {status} {data[:300]!r}")
        raise AdAgentError(f"구글 장소 검색이 실패했어요 ({status})", 502)
    place = (json.loads(data or b"{}").get("places") or [None])[0]
    if not place:
        raise AdAgentError("구글에서 가게를 찾지 못했어요. 상호명과 동네를 함께 넣어 보세요", 404)
    loc = place.get("location") or {}
    return {
        "place_id": place.get("id"),
        "name": (place.get("displayName") or {}).get("text") or query,
        "address": place.get("formattedAddress", ""),
        "lat": loc.get("latitude"),
        "lng": loc.get("longitude"),
        "category": (place.get("primaryTypeDisplayName") or {}).get("text") or "음식점",
        "photos": _photos(place.get("photos")),
        "website": place.get("websiteUri") or "",
    }


def place_photos(place_id, api_key, http):
    """장소 번호로 사진 목록을 새로 받는다 (사진 이름은 시간이 지나면 만료됨)."""
    _need_key(api_key)
    status, _, data = http("GET", f"{BASE}/places/{quote(place_id, safe='')}",
                           {"X-Goog-Api-Key": api_key, "X-Goog-FieldMask": "photos"}, None, 10)
    if status >= 400:
        raise AdAgentError(f"구글 장소 정보를 다시 불러오지 못했어요 ({status})", 502)
    return _photos(json.loads(data or b"{}").get("photos"))


def fetch_photo(photo_name, max_width, api_key, http):
    """사진 바이트와 형식. 구글이 주는 실제 사진 주소는 키 없이 받는다. 실패하면 (상태, None, None)."""
    _need_key(api_key)
    status, _, data = http("GET", f"{BASE}/{photo_name}/media?maxWidthPx={int(max_width)}&skipHttpRedirect=true",
                           {"X-Goog-Api-Key": api_key}, None, 10)
    if status >= 400:
        return status, None, None
    uri = json.loads(data or b"{}").get("photoUri")
    if not uri or not uri.startswith("https://"):
        return 502, None, None
    status, headers, image = http("GET", uri, {}, None, 10)
    if status >= 400 or not image:
        return 502, None, None
    return 200, image, (headers.get("content-type") or "image/jpeg").split(";")[0]

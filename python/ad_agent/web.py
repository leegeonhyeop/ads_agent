"""/api/ads 요청 처리 (Vercel 함수와 PC 실행이 함께 쓴다). 하위 경로 없이 한 주소로 다 한다.

GET                     게시된 광고 (누구나) -> {"ads": [...]}
GET  ?photo=이름&w=폭    광고 사진 (저장된 광고의 사진만, 키는 서버에만)
GET  ?all=1             모든 광고 (관리자)
GET  ?search=검색어      팀 DB 가게 찾기 (관리자) -> {"stores": [...]}
POST {"action": "draft", "restaurant_id" / "url" / "query"}     (관리자) 초안 만들기
POST {"action": "update", "id", "headline"?, "photo_name"?, "status"?}  (관리자)
POST {"action": "delete", "id"}                                  (관리자)
관리자 = 헤더 x-admin-password 가 환경 변수 ADMIN_PASSWORD 와 같음.
"""
import hmac
import json
from dataclasses import dataclass, field
from typing import Any, Callable, Optional
from urllib.parse import parse_qs, urlsplit

from . import agent, places, site
from .errors import AdAgentError
from .stores import search_stores

PUBLIC_FIELDS = ("id", "restaurant_id", "app_id", "name", "category", "icon", "address", "lat", "lng",
                 "photo_name", "photo_attribution", "photo_attribution_uri", "photo_source", "headline", "updated_at")
STORE_FIELDS = ("restaurant_id", "app_id", "name", "category", "icon", "dong", "address", "solo_reviews", "one_serving")
JSON = "application/json; charset=utf-8"
NO_STORE = {"Cache-Control": "no-store"}


@dataclass
class Context:
    env: dict
    stores: list
    ad_store: Any
    http: Any
    resolve: Optional[Callable] = field(default=None)  # 시험용 가짜 DNS


def _json(status, obj, extra=None):
    return status, JSON, json.dumps(obj, ensure_ascii=False).encode("utf-8"), dict(extra or NO_STORE)


def is_admin(env, headers):
    expected = env.get("ADMIN_PASSWORD") or ""
    given = headers.get("x-admin-password") or ""
    return bool(expected) and hmac.compare_digest(given.encode("utf-8"), expected.encode("utf-8"))


def _deps(ctx):
    return dict(stores=ctx.stores, ad_store=ctx.ad_store, http=ctx.http,
                places_key=ctx.env.get("GOOGLE_PLACES_API_KEY", ""), gemini_key=ctx.env.get("GEMINI_API_KEY") or None,
                gemini_model=ctx.env.get("GEMINI_MODEL") or None, resolve=ctx.resolve)


IMAGE_HEADERS = {"Cache-Control": "public, max-age=3600", "X-Content-Type-Options": "nosniff"}
ADMIN_IMAGE_HEADERS = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


def _photo(ctx, name, width, admin):
    """누구나: 게시된 광고가 고른 사진만. 관리자: 모든 광고의 모든 후보 (미리보기용)."""
    is_site = name.startswith(("https://", "http://"))
    if not is_site and not places.valid_photo_name(name):
        return _json(400, {"error": "사진 이름이 올바르지 않아요"})
    if admin:
        card = next((c for c in ctx.ad_store.list()
                     if c.get("photo_name") == name or any(p["name"] == name for p in c.get("photo_candidates") or [])), None)
    else:
        card = next((c for c in ctx.ad_store.list() if c.get("status") == "published" and c.get("photo_name") == name), None)
    if not card:  # 저장된 광고의 사진만, 밖으로 요청하기 전에 거른다
        return _json(404, {"error": "사진을 찾지 못했어요"})
    headers = ADMIN_IMAGE_HEADERS if admin else IMAGE_HEADERS
    if is_site:
        got = site.fetch_image(name, ctx.http, ctx.resolve or site._default_resolve)
        if not got:
            return _json(502, {"error": "사진을 불러오지 못했어요"})
        return 200, got[1], got[0], dict(headers)
    try:
        w = min(1200, max(100, int(width or 400)))
    except ValueError:
        w = 400
    key = ctx.env.get("GOOGLE_PLACES_API_KEY", "")
    status, image, mime = places.fetch_photo(name, w, key, ctx.http)
    if status == 200:
        return 200, mime, image, dict(headers)
    if status in (400, 404) and card.get("place_id"):  # 사진 이름 만료일 때만 새로 받는다 (403 권한 문제는 아님)
        index = next((i for i, p in enumerate(p for p in card.get("photo_candidates") or [] if p.get("source", "google") == "google")
                      if p["name"] == name), 0)
        fresh = agent.refresh_photos(ctx.ad_store, card, key, ctx.http)
        google = [p for p in fresh["photo_candidates"] if p.get("source", "google") == "google"]
        new_name = fresh["photo_name"] if card.get("photo_name") == name else (google[index]["name"] if index < len(google) else None)
        if new_name:
            status, image, mime = places.fetch_photo(new_name, w, key, ctx.http)
            if status == 200:
                return 200, mime, image, dict(headers)
    return _json(502, {"error": "사진을 불러오지 못했어요"})


def _get(ctx, q, headers):
    if "photo" in q:
        return _photo(ctx, q["photo"], q.get("w"), is_admin(ctx.env, headers))
    if "search" in q or "all" in q:
        if not is_admin(ctx.env, headers):
            return _json(401, {"error": "관리자 비밀번호가 맞지 않아요"})
        if "search" in q:
            found = search_stores(ctx.stores, q["search"])
            return _json(200, {"stores": [{k: s[k] for k in STORE_FIELDS} for s in found]})
        return _json(200, {"ads": sorted(ctx.ad_store.list(), key=lambda c: c["created_at"], reverse=True)})
    ads = [c for c in ctx.ad_store.list() if c.get("status") == "published"]
    ads.sort(key=lambda c: c["created_at"])
    return _json(200, {"ads": [{k: c.get(k) for k in PUBLIC_FIELDS} for c in ads]})


def _post(ctx, headers, body):
    origin, host = headers.get("origin"), headers.get("x-forwarded-host") or headers.get("host")
    if origin and urlsplit(origin).netloc != host:  # 이 사이트 화면에서 보낸 요청만
        return _json(403, {"error": "허용하지 않는 요청이에요"})
    if not is_admin(ctx.env, headers):
        return _json(401, {"error": "관리자 비밀번호가 맞지 않아요"})
    try:
        data = json.loads(body.decode("utf-8") or "{}")
        if not isinstance(data, dict):
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        return _json(400, {"error": "보낸 값을 읽지 못했어요"})
    action = data.get("action")
    if action == "draft":
        card = agent.create_draft(_deps(ctx), restaurant_id=data.get("restaurant_id") or None,
                                  url=str(data.get("url") or ""), query=str(data.get("query") or ""))
        return _json(201, card)
    if action == "update":
        kwargs = {k: data[k] for k in ("headline", "photo_name", "status") if k in data}
        return _json(200, agent.update_ad(ctx.ad_store, str(data.get("id") or ""), **kwargs))
    if action == "delete":
        if not ctx.ad_store.remove(str(data.get("id") or "")):
            return _json(404, {"error": "광고를 찾지 못했어요"})
        return _json(200, {"ok": True})
    return _json(400, {"error": "알 수 없는 요청이에요"})


def handle(ctx, method, query, headers, body):
    """-> (상태, Content-Type, 바이트, 추가 헤더). headers 키는 소문자."""
    headers = {k.lower(): v for k, v in (headers or {}).items()}
    q = {k: v[0] for k, v in parse_qs(query or "", keep_blank_values=True).items()}
    try:
        if method == "GET":
            return _get(ctx, q, headers)
        if method == "POST":
            return _post(ctx, headers, body or b"")
        return _json(405, {"error": "지원하지 않는 방식이에요"})
    except AdAgentError as error:
        return _json(error.status, {"error": error.message})
    except Exception as error:  # 자세한 내용은 서버 로그에만
        print(f"[ad-agent] 예상하지 못한 오류: {type(error).__name__}: {error}")
        return _json(500, {"error": "잠시 후 다시 시도해 주세요"})

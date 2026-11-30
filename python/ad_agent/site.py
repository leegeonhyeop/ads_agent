"""가게 홈페이지 읽기: 가게 이름 + 간판/로고로 쓸 이미지(og:image, 로고 아이콘).

안전장치
- http/https 만, 내부망(localhost·사설·링크로컬 IP)은 읽지 않는다. 다른 주소로 넘겨도(리다이렉트) 다시 확인한다.
- 인스타·네이버·카카오 같은 플랫폼 링크는 가게 이름을 알 수 없으니 막고 안내한다.
- HTML 500KB, 이미지 3MB까지만. 이미지는 jpeg/png/webp/gif 만.
"""
import codecs
import html as htmllib
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlsplit

from .errors import AdAgentError

MAX_HTML = 500_000
MAX_IMAGE = 3_000_000
MAX_IMAGES = 4
IMAGE_TYPES = ("image/jpeg", "image/png", "image/webp", "image/gif")
UNREADABLE = "이 링크에서 가게 정보를 못 읽었어요. 가게 이름이나 주소를 넣어 주세요"
PLATFORM = "인스타·네이버·카카오 같은 플랫폼 링크는 가게를 알 수 없어요. 가게 이름이나 주소를 넣어 주세요"
BLOCKED = "이 주소는 읽을 수 없어요 (내부망이거나 http/https가 아니에요)"

PLATFORM_HOSTS = (
    "instagram.com", "naver.me", "naver.com", "kakao.com", "kakao.co.kr", "daum.net", "linktr.ee",
    "facebook.com", "fb.me", "youtube.com", "youtu.be", "tiktok.com", "x.com", "twitter.com",
    "google.com", "goo.gl", "baemin.com", "yogiyo.co.kr", "coupangeats.com", "catchtable.co.kr",
)
GENERIC_NAMES = {n.lower() for n in (
    "instagram", "naver", "네이버", "네이버 지도", "네이버지도", "카카오맵", "kakaomap", "카카오", "kakao", "daum", "다음",
    "facebook", "youtube", "linktree", "home", "homepage", "홈", "홈페이지", "공식 홈페이지", "공식홈페이지", "index",
    "main", "메인", "welcome", "환영합니다")}
_DOMAIN = re.compile(r"^(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}(/\S*)?$", re.I)


def is_url(text):
    t = (text or "").strip()
    return bool(re.match(r"^https?://", t, re.I)) or (" " not in t and bool(_DOMAIN.match(t)))


def normalize_url(text):
    """주소 앞에 방식이 없으면 https:// 를 붙인다. 다른 방식(ftp:// 등)은 그대로 두어 check_url 이 막게 한다."""
    t = (text or "").strip()
    return t if re.match(r"^[a-z][a-z0-9+.-]*://", t, re.I) else f"https://{t}"


def _default_resolve(host):
    return [info[4][0] for info in socket.getaddrinfo(host, None)]


def _is_platform(host):
    return any(host == h or host.endswith("." + h) for h in PLATFORM_HOSTS)


def check_url(url, resolve):
    """읽어도 되는 주소인지 확인하고, 접속할 IP 하나를 돌려준다. 아니면 AdAgentError(422)."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    try:
        port = parts.port
    except ValueError:
        raise AdAgentError(BLOCKED, 422)
    if parts.scheme not in ("http", "https") or not host or port not in (None, 80, 443):
        raise AdAgentError(BLOCKED, 422)
    if _is_platform(host):
        raise AdAgentError(PLATFORM, 422)
    try:
        ips = [ipaddress.ip_address(ip.split("%")[0]) for ip in resolve(host)]
    except (OSError, ValueError):
        raise AdAgentError(UNREADABLE, 422)
    if not ips or any(not ip.is_global for ip in ips):
        raise AdAgentError(BLOCKED, 422)
    return str(ips[0])


def _get(url, http, resolve, accept, limit):
    """리다이렉트를 3번까지 직접 따라가며 매번 주소를 다시 확인한다."""
    for _ in range(4):
        ip = check_url(url, resolve)  # 검사한 그 IP로 접속 (DNS를 다시 묻는 사이에 내부 IP로 바뀌는 것 방지)
        status, headers, body = http("GET", url, {"User-Agent": "Mozilla/5.0 (compatible; HonbapAdAgent/1.0)", "Accept": accept},
                                     None, 8, limit=limit, pin_ip=ip)
        if status in (301, 302, 303, 307, 308) and headers.get("location"):
            url = urljoin(url, headers["location"])
            continue
        if int(headers.get("content-length") or 0) > limit or len(body or b"") > limit:
            return url, status, headers, None
        return url, status, headers, body
    return url, 310, {}, None


_META = re.compile(r"<meta\b[^>]*>", re.I)
_LINK = re.compile(r"<link\b[^>]*>", re.I)


def _attr(tag, name):
    m = re.search(rf'\b{name}\s*=\s*("([^"]*)"|\'([^\']*)\'|([^\s>]+))', tag, re.I)
    return htmllib.unescape((m.group(2) or m.group(3) or m.group(4) or "").strip()) if m else ""


def _meta(page, key):
    for tag in _META.findall(page):
        if (_attr(tag, "property") or _attr(tag, "name")).lower() == key and _attr(tag, "content"):
            return _attr(tag, "content")
    return ""


def _clean_name(text):
    parts = [p.strip() for p in re.split(r"\s+[|\-–·:]+\s+", text or "") if p.strip()]
    return next((p for p in parts if p.lower() not in GENERIC_NAMES), "")


def parse_page(page, base_url):
    title = re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
    candidates = [_meta(page, "og:site_name"), _meta(page, "og:title"), htmllib.unescape(title.group(1)) if title else ""]
    name = next((n for n in (_clean_name(c) for c in candidates) if n), "")

    images = [_meta(page, "og:image"), _meta(page, "og:image:url"), _meta(page, "twitter:image")]
    icons = []
    for tag in _LINK.findall(page):
        rel = _attr(tag, "rel").lower()
        href = _attr(tag, "href")
        if href and ("apple-touch-icon" in rel or rel in ("icon", "shortcut icon")):
            size = max([int(s) for s in re.findall(r"(\d+)x\d+", _attr(tag, "sizes"))] or [180 if "apple" in rel else 32])
            icons.append((size, href))
    images += [href for size, href in sorted(icons, reverse=True) if size >= 64]
    out = []
    for src in images:
        if not src:
            continue
        absolute = urljoin(base_url, src)
        if absolute.startswith(("https://", "http://")) and not absolute.lower().split("?")[0].endswith((".ico", ".svg")) \
                and absolute not in out:
            out.append(absolute)
    return name, out[:MAX_IMAGES]


def _decode(body, ctype):
    """헤더 charset → <meta charset> → utf-8 순서. 모르는 이름이면 utf-8."""
    found = (re.search(r"charset=[\"']?([\w-]+)", ctype, re.I)
             or re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", body[:4096], re.I))
    name = found.group(1) if found else "utf-8"
    name = name.decode("ascii", "ignore") if isinstance(name, bytes) else name
    try:
        codecs.lookup(name)
    except LookupError:
        name = "utf-8"
    return body.decode(name, errors="replace")


def read_site(url, http, resolve=_default_resolve):
    """-> {"url", "name", "images": [절대 주소]}. 못 읽으면 AdAgentError(422)."""
    url = normalize_url(url)
    check_url(url, resolve)
    try:
        final, status, headers, body = _get(url, http, resolve, "text/html", MAX_HTML)
    except AdAgentError:
        raise
    except Exception as error:
        print(f"[ad-agent] 홈페이지 읽기 실패: {type(error).__name__}")
        raise AdAgentError(UNREADABLE, 422)
    ctype = (headers.get("content-type") or "").lower()
    if status != 200 or body is None or not ("text/html" in ctype or "xhtml" in ctype):
        raise AdAgentError(UNREADABLE, 422)
    page = _decode(body, ctype)
    name, images = parse_page(page, final)
    if not name:
        raise AdAgentError(UNREADABLE, 422)
    return {"url": url, "name": name, "images": images}


def fetch_image(url, http, resolve=_default_resolve):
    """-> (바이트, 형식) 또는 None."""
    try:
        _, status, headers, body = _get(url, http, resolve, "image/*", MAX_IMAGE)
    except Exception:
        return None
    mime = (headers.get("content-type") or "").split(";")[0].strip().lower()
    if status != 200 or not body or mime not in IMAGE_TYPES:
        return None
    return body, mime

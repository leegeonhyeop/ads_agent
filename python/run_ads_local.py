"""PC에서 광고까지 함께 실행: python run_ads_local.py  ->  http://localhost:8770
팀원 앱의 run_local.py 와 같지만 /api/ads 를 더한다 (팀원 파일은 고치지 않음).
.env 에 ADMIN_PASSWORD, GOOGLE_PLACES_API_KEY, GEMINI_API_KEY (+ 있으면 SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "agents"))
sys.path.insert(0, HERE)

env = os.path.join(HERE, ".env")
if os.path.exists(env):
    with open(env, encoding="utf-8-sig") as file:
        for line in file:
            key, sep, value = line.strip().partition("=")
            if sep and key and not key.startswith("#"):
                os.environ.setdefault(key.strip(), value.strip())

import phone_app  # noqa: E402
from api.ads import serve  # noqa: E402


# 팀원 PC 서버는 index.html·config.js만 내보낸다. Vercel에서는 public/ 이 통째로 열리니 PC에서만 더해 준다
STATIC = {"/ads.js": ("ads.js", "application/javascript; charset=utf-8"),
          "/admin_ads.html": ("admin_ads.html", "text/html; charset=utf-8")}


ASSET_TYPES = {".png": "image/png", ".ico": "image/x-icon", ".webmanifest": "application/manifest+json"}


def _asset(path):
    """앱 아이콘(/icons/…)과 /manifest.webmanifest. public 폴더 밖은 열지 않는다."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in ASSET_TYPES or not (path.startswith("/icons/") or path == "/manifest.webmanifest"):
        return None
    rel = path.lstrip("/")
    public = os.path.join(HERE, "public")
    full = os.path.normpath(os.path.join(public, rel))
    if not full.startswith(public + os.sep) or not os.path.isfile(full):
        return None
    return rel, ASSET_TYPES[ext]


class Handler(phone_app.Handler):
    def _ads(self):
        return self.path.split("?")[0] == "/api/ads"

    def do_GET(self):
        if self._ads():
            return serve(self, "GET")
        path = self.path.split("?")[0]
        static = STATIC.get(path) or _asset(path)
        if static and self.host_ok():
            with open(os.path.join(HERE, "public", static[0]), "rb") as file:
                return self.send(200, file.read(), static[1])
        return super().do_GET()

    def do_POST(self):
        return serve(self, "POST") if self._ads() else super().do_POST()


port = int(sys.argv[1]) if len(sys.argv) > 1 else phone_app.PORT
print(f"http://localhost:{port} 에서 실행 중 (광고 관리자: http://localhost:{port}/admin_ads.html)")
phone_app.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()

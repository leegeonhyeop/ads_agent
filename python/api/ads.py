"""Vercel 서버 함수: /api/ads -> 광고 카드 에이전트 (자세한 건 ad_agent/web.py)"""
import os
import sys
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ad_agent import adstore, http, stores, web  # noqa: E402

DATA = os.path.join(ROOT, "data")
MAX_BODY = 20000


def context():
    env = dict(os.environ)
    if os.environ.get("VERCEL") and not (env.get("SUPABASE_URL") and env.get("SUPABASE_SERVICE_ROLE_KEY")):
        store = None  # Vercel에서는 파일 저장이 남지 않는다
    else:
        store = adstore.from_env(env, http.request, DATA)
    return web.Context(env=env, stores=stores.load_stores(os.path.join(DATA, "혼밥_동성로.db"),
                                                          os.path.join(DATA, "store_ids.json")),
                       ad_store=store, http=http.request)


def serve(handler, method):
    """BaseHTTPRequestHandler 하나를 처리한다 (Vercel 함수와 run_ads_local.py가 같이 씀)."""
    try:
        length = int(handler.headers.get("Content-Length") or 0)
    except ValueError:
        length = -1
    if length < 0 or length > MAX_BODY:
        status, ctype, data, extra = web._json(413, {"error": "보낸 값이 너무 커요"})
    else:
        body = handler.rfile.read(length) if length else b""
        ctx = context()
        if ctx.ad_store is None:
            status, ctype, data, extra = web._json(500, {"error": "Vercel에서는 SUPABASE_URL과 SUPABASE_SERVICE_ROLE_KEY를 넣어야 광고를 저장할 수 있어요"})
        else:
            status, ctype, data, extra = web.handle(ctx, method, urlsplit(handler.path).query,
                                                   dict(handler.headers.items()), body)
    handler.send_response(status)
    handler.send_header("Content-Type", ctype)
    handler.send_header("Content-Length", str(len(data)))
    for k, v in extra.items():
        handler.send_header(k, v)
    handler.end_headers()
    handler.wfile.write(data)


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        serve(self, "GET")

    def do_POST(self):
        serve(self, "POST")

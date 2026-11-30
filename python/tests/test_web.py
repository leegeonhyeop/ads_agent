import json
import unittest

from helpers import FakeHttp, json_reply, make_db
from ad_agent import stores, web
from ad_agent.adstore import MemoryStore

PLACE = {"id": "G1", "displayName": {"text": "x"}, "location": {"latitude": 35.8681, "longitude": 128.5941},
         "photos": [{"name": "places/G1/photos/a"}]}


class WebTest(unittest.TestCase):
    def setUp(self):
        db, ids = make_db()
        self.store = MemoryStore()
        self.http = FakeHttp(
            ("searchText", json_reply({"places": [PLACE]})),
            ("/media?", json_reply({"photoUri": "https://lh3.googleusercontent.com/p"})),
            ("googleusercontent", (200, {"content-type": "image/png"}, b"PNG")),
            ("generateContent", json_reply({"candidates": [{"content": {"parts": [{"text": '{"photoIndex":0,"headline":"혼밥 국밥"}'}]}}]})),
        )
        self.env = {"ADMIN_PASSWORD": "pw-123", "GOOGLE_PLACES_API_KEY": "k", "GEMINI_API_KEY": "g"}
        self.ctx = web.Context(env=self.env, stores=stores.load_stores(db, ids), ad_store=self.store, http=self.http)

    def call(self, method="GET", query="", body=None, pw=None, origin=None, host="app.test"):
        headers = {"host": host}
        if pw is not None:
            headers["x-admin-password"] = pw
        if origin:
            headers["origin"] = origin
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else b""
        status, ctype, data, extra = web.handle(self.ctx, method, query, headers, raw)
        return status, (json.loads(data) if ctype.startswith("application/json") else data), ctype, extra

    def draft(self):
        return self.call("POST", body={"action": "draft", "restaurant_id": "MA002"}, pw="pw-123")

    def test_public_list_only_published_and_hides_admin_fields(self):
        self.assertEqual(self.call()[1], {"ads": []})
        _, card, _, _ = self.draft()
        self.assertEqual(self.call()[1], {"ads": []})
        self.call("POST", body={"action": "update", "id": card["id"], "status": "published"}, pw="pw-123")
        ads = self.call()[1]["ads"]
        self.assertEqual(len(ads), 1)
        self.assertEqual(ads[0]["name"], "동성로 돼지국밥")
        self.assertEqual(ads[0]["app_id"], 1002)
        for hidden in ("photo_candidates", "source", "place_id"):
            self.assertNotIn(hidden, ads[0])

    def test_admin_actions_need_password(self):
        for method, query, body in [("GET", "all=1", None), ("GET", "search=국밥", None),
                                    ("POST", "", {"action": "draft", "restaurant_id": "MA002"})]:
            for pw in (None, "wrong", "pw-1234"):
                status, out, _, _ = self.call(method, query, body, pw=pw)
                self.assertEqual(status, 401, (method, query, pw))
                self.assertEqual(out["error"], "관리자 비밀번호가 맞지 않아요")

    def test_no_admin_password_configured_blocks_everyone(self):
        self.env.pop("ADMIN_PASSWORD")
        self.assertEqual(self.call("GET", "all=1", pw="")[0], 401)

    def test_search_returns_store_candidates(self):
        status, out, _, _ = self.call("GET", "search=%EB%8F%BC%EC%A7%80%EA%B5%AD%EB%B0%A5", pw="pw-123")  # 돼지국밥
        self.assertEqual(status, 200)
        self.assertEqual([s["restaurant_id"] for s in out["stores"]], ["MA002"])
        self.assertIn("solo_reviews", out["stores"][0])

    def test_draft_update_delete_flow(self):
        status, card, _, _ = self.draft()
        self.assertEqual(status, 201)
        self.assertEqual(card["headline"], "혼밥 국밥")
        status, out, _, _ = self.call("POST", body={"action": "update", "id": card["id"], "headline": "가" * 31}, pw="pw-123")
        self.assertEqual((status, out["error"]), (400, "광고 문구는 1~30자로 써 주세요"))
        status, out, _, _ = self.call("POST", body={"action": "update", "id": card["id"], "photo_name": None}, pw="pw-123")
        self.assertIsNone(out["photo_name"])
        self.assertEqual(self.call("GET", "all=1", pw="pw-123")[1]["ads"][0]["id"], card["id"])
        self.assertEqual(self.call("POST", body={"action": "delete", "id": card["id"]}, pw="pw-123")[0], 200)
        self.assertEqual(self.call("POST", body={"action": "delete", "id": card["id"]}, pw="pw-123")[0], 404)

    def test_bad_requests(self):
        self.assertEqual(self.call("POST", body={"action": "nope"}, pw="pw-123")[0], 400)
        status, _, _, _ = web.handle(self.ctx, "POST", "", {"x-admin-password": "pw-123"}, b"{not json")
        self.assertEqual(status, 400)
        self.assertEqual(self.call("PUT")[0], 405)

    def test_cross_site_post_is_rejected(self):
        status, _, _, _ = self.call("POST", body={"action": "draft", "restaurant_id": "MA002"}, pw="pw-123",
                                    origin="https://evil.example", host="app.test")
        self.assertEqual(status, 403)

    def test_photo_proxy_only_serves_stored_ad_photos(self):
        self.assertEqual(self.call("GET", "photo=https://evil")[0], 404)  # 저장된 광고 사진이 아니면 밖으로 요청하지 않음
        self.assertEqual(self.call("GET", "photo=../etc/passwd")[0], 400)
        self.assertFalse(any("evil" in c["url"] for c in self.http.calls))
        self.assertEqual(self.call("GET", "photo=places/zz/photos/q")[0], 404)
        self.draft()
        status, data, ctype, extra = self.call("GET", "photo=places/G1/photos/a&w=99999", pw="pw-123")  # 초안은 관리자만
        self.assertEqual((status, data, ctype), (200, b"PNG", "image/png"))
        self.assertEqual(extra["X-Content-Type-Options"], "nosniff")  # 관리자 미리보기는 캐시하지 않음 (no-store)
        media = [c for c in self.http.calls if "/media?" in c["url"]][-1]
        self.assertIn("maxWidthPx=1200", media["url"])

    def test_unexpected_error_is_generic_500(self):
        class Broken(MemoryStore):
            def list(self):
                raise RuntimeError("secret detail")
        self.ctx.ad_store = Broken()
        status, out, _, _ = self.call()
        self.assertEqual(status, 500)
        self.assertNotIn("secret", out["error"])


if __name__ == "__main__":
    unittest.main()


class WebUrlTest(unittest.TestCase):
    def setUp(self):
        db, ids = make_db()
        self.store = MemoryStore()
        page = '<meta property="og:site_name" content="동성로 돼지국밥"><meta property="og:image" content="https://shop.example/sign.jpg">'
        self.http = FakeHttp(
            ("shop.example/sign.jpg", (200, {"content-type": "image/jpeg"}, b"SIGN")),
            ("shop.example", (200, {"content-type": "text/html"}, page.encode("utf-8"))),
            ("searchText", json_reply({})),
            ("generateContent", json_reply({"candidates": [{"content": {"parts": [{"text": '{"photoIndex":0,"headline":"간판 국밥"}'}]}}]})),
        )
        env = {"ADMIN_PASSWORD": "pw-123", "GOOGLE_PLACES_API_KEY": "k", "GEMINI_API_KEY": "g"}
        self.ctx = web.Context(env=env, stores=stores.load_stores(db, ids), ad_store=self.store, http=self.http,
                               resolve=lambda h: ["93.184.216.34"])

    def post(self, body):
        status, _, data, _ = web.handle(self.ctx, "POST", "", {"x-admin-password": "pw-123"}, json.dumps(body).encode())
        return status, json.loads(data)

    def test_draft_from_url_and_serve_site_photo(self):
        status, card = self.post({"action": "draft", "url": "https://shop.example/"})
        self.assertEqual(status, 201)
        self.assertEqual((card["restaurant_id"], card["photo_source"]), ("MA002", "site"))
        self.post({"action": "update", "id": card["id"], "status": "published"})
        status, _, data, _ = web.handle(self.ctx, "GET", "", {}, b"")
        self.assertEqual(json.loads(data)["ads"][0]["photo_source"], "site")
        from urllib.parse import quote
        status, ctype, data, _ = web.handle(self.ctx, "GET", "photo=" + quote("https://shop.example/sign.jpg", safe=""), {}, b"")
        self.assertEqual((status, ctype, data), (200, "image/jpeg", b"SIGN"))

    def test_unknown_site_image_is_not_proxied(self):
        status, _, _, _ = web.handle(self.ctx, "GET", "photo=https%3A%2F%2Fevil.example%2Fx.jpg", {}, b"")
        self.assertEqual(status, 404)
        self.assertFalse(any("evil" in c["url"] for c in self.http.calls))

    def test_platform_url_error_is_shown(self):
        status, out = self.post({"action": "draft", "url": "https://www.instagram.com/x"})
        self.assertEqual(status, 422)
        self.assertIn("플랫폼", out["error"])


class ProxyScopeTest(unittest.TestCase):
    def setUp(self):
        db, ids = make_db()
        self.store = MemoryStore()
        self.media_status = 200
        place = {"id": "G1", "displayName": {"text": "x"}, "location": {"latitude": 35.8681, "longitude": 128.5941},
                 "photos": [{"name": "places/G1/photos/a"}, {"name": "places/G1/photos/b"}]}

        def media(method, url, headers, body):
            if self.media_status != 200:
                return json_reply({"error": {}}, self.media_status)
            return json_reply({"photoUri": "https://lh3.googleusercontent.com/p"})
        self.http = FakeHttp(
            ("searchText", json_reply({"places": [place]})),
            ("/media?", media),
            ("googleusercontent", (200, {"content-type": "image/png"}, b"PNG")),
            ("places/G1", json_reply({"photos": [{"name": "places/G1/photos/A2"}, {"name": "places/G1/photos/B2"}]})),
            ("generateContent", json_reply({"candidates": [{"content": {"parts": [{"text": '{"photoIndex":0,"headline":"국밥"}'}]}}]})),
        )
        self.ctx = web.Context(env={"ADMIN_PASSWORD": "pw-123", "GOOGLE_PLACES_API_KEY": "k", "GEMINI_API_KEY": "g"},
                               stores=stores.load_stores(db, ids), ad_store=self.store, http=self.http)
        status, _, data, _ = web.handle(self.ctx, "POST", "", {"x-admin-password": "pw-123"},
                                        json.dumps({"action": "draft", "restaurant_id": "MA002"}).encode())
        self.card = json.loads(data)

    def photo(self, name, admin=False):
        h = {"x-admin-password": "pw-123"} if admin else {}
        return web.handle(self.ctx, "GET", f"photo={name}", h, b"")

    def publish(self):
        web.handle(self.ctx, "POST", "", {"x-admin-password": "pw-123"},
                   json.dumps({"action": "update", "id": self.card["id"], "status": "published"}).encode())

    def test_anonymous_sees_only_chosen_photo_of_published_ads(self):
        self.assertEqual(self.photo("places/G1/photos/a")[0], 404)          # 초안
        self.assertEqual(self.photo("places/G1/photos/a", admin=True)[0], 200)
        self.publish()
        status, _, _, extra = self.photo("places/G1/photos/a")
        self.assertEqual(status, 200)
        self.assertEqual(extra["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.photo("places/G1/photos/b")[0], 404)          # 고르지 않은 후보
        self.assertEqual(self.photo("places/G1/photos/b", admin=True)[0], 200)

    def test_403_does_not_trigger_refresh(self):
        self.publish()
        self.media_status = 403
        self.assertEqual(self.photo("places/G1/photos/a")[0], 502)
        self.assertFalse(any(c["url"].endswith("/places/G1") for c in self.http.calls))

    def test_expired_name_refreshes_without_overwriting_admin_edits(self):
        self.publish()
        stale = self.store.get(self.card["id"])
        web.handle(self.ctx, "POST", "", {"x-admin-password": "pw-123"},
                   json.dumps({"action": "update", "id": self.card["id"], "headline": "관리자가 고침"}).encode())
        from ad_agent import agent
        out = agent.refresh_photos(self.store, stale, "k", self.http)
        self.assertEqual(out["photo_name"], "places/G1/photos/A2")
        saved = self.store.get(self.card["id"])
        self.assertEqual((saved["headline"], saved["status"]), ("관리자가 고침", "published"))

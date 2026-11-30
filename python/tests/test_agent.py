import base64
import json
import unittest

from helpers import FakeHttp, json_reply, make_db
from ad_agent import agent, copywriter, places, stores
from ad_agent.errors import AdAgentError
from ad_agent.adstore import MemoryStore

DB_STORE_PLACE = {
    "id": "G1", "displayName": {"text": "동성로돼지국밥"}, "formattedAddress": "대구 중구 중앙대로 400",
    "location": {"latitude": 35.8681, "longitude": 128.5941}, "primaryTypeDisplayName": {"text": "한식당"},
    "photos": [
        {"name": "places/G1/photos/a", "widthPx": 10, "heightPx": 10, "authorAttributions": [{"displayName": "김혼밥", "uri": "https://maps.google.com/u/1"}]},
        {"name": "places/G1/photos/b", "widthPx": 10, "heightPx": 10, "authorAttributions": []},
    ],
}


def gemini(obj):
    text = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)
    return json_reply({"candidates": [{"content": {"parts": [{"text": text}]}}]})


IMG = (200, {"content-type": "image/jpeg"}, b"\xff\xd8img")


class PlacesTest(unittest.TestCase):
    def test_search_sends_key_in_header_and_maps_photos(self):
        http = FakeHttp(("searchText", json_reply({"places": [DB_STORE_PLACE]})))
        p = places.search_place("동성로 돼지국밥", api_key="k", http=http)
        call = http.calls[0]
        self.assertEqual(call["headers"]["X-Goog-Api-Key"], "k")
        self.assertNotIn("k", call["url"].split("?")[-1] if "?" in call["url"] else "")
        self.assertEqual(json.loads(call["body"])["textQuery"], "동성로 돼지국밥")
        self.assertEqual(p["photos"][0], {"name": "places/G1/photos/a", "attribution": "김혼밥", "attribution_uri": "https://maps.google.com/u/1", "source": "google"})
        self.assertAlmostEqual(p["lat"], 35.8681)

    def test_search_no_result_is_404(self):
        with self.assertRaises(AdAgentError) as e:
            places.search_place("x", api_key="k", http=FakeHttp(("searchText", json_reply({}))))
        self.assertEqual(e.exception.status, 404)

    def test_missing_key_is_500_without_request(self):
        http = FakeHttp()
        with self.assertRaises(AdAgentError) as e:
            places.search_place("x", api_key="", http=http)
        self.assertEqual(e.exception.status, 500)
        self.assertEqual(http.calls, [])

    def test_google_error_is_502(self):
        with self.assertRaises(AdAgentError) as e:
            places.search_place("x", api_key="k", http=FakeHttp(("searchText", json_reply({"error": {}}, 403))))
        self.assertEqual(e.exception.status, 502)

    def test_valid_photo_name(self):
        self.assertTrue(places.valid_photo_name("places/ChIJ_a-b/photos/Ab_1-x"))
        for bad in ["../x", "https://evil/a", "places/a/photos/b?x=1", "places/a/photos/b/../c", ""]:
            self.assertFalse(places.valid_photo_name(bad), bad)


class CopywriterTest(unittest.TestCase):
    store = {"name": "동성로 돼지국밥", "category": "국/탕/찌개류", "dong": "성내2동", "solo_reviews": 12,
             "one_serving": "돼지국밥 9000원", "main_menus": [{"name": "돼지국밥", "price": 9000, "unit": "단품"}]}

    def test_fallback_uses_real_facts_and_fits(self):
        h = copywriter.fallback_headline(self.store)
        self.assertLessEqual(len(h), 30)
        self.assertIn("동성로 돼지국밥", h)

    def test_fallback_for_very_long_name(self):
        self.assertLessEqual(len(copywriter.fallback_headline({**self.store, "name": "가" * 40})), 30)

    def test_no_key_no_request(self):
        http = FakeHttp()
        out = copywriter.write_ad(self.store, [b"1", b"2"], api_key=None, http=http)
        self.assertEqual(out, {"photo_index": 0, "headline": copywriter.fallback_headline(self.store)})
        self.assertEqual(http.calls, [])

    def test_valid_answer_and_prompt_contains_facts(self):
        http = FakeHttp(("generateContent", gemini({"photoIndex": 1, "headline": "혼밥 12명이 찜한 국밥"})))
        out = copywriter.write_ad(self.store, [b"1", b"2"], api_key="g", http=http, model="gemini-x")
        self.assertEqual(out, {"photo_index": 1, "headline": "혼밥 12명이 찜한 국밥"})
        call = http.calls[0]
        self.assertIn("/models/gemini-x:generateContent", call["url"])
        self.assertEqual(call["headers"]["x-goog-api-key"], "g")
        body = json.loads(call["body"])
        prompt = body["contents"][0]["parts"][0]["text"]
        self.assertIn("돼지국밥 9000원", prompt)
        self.assertIn("12", prompt)
        self.assertEqual(len([p for p in body["contents"][0]["parts"] if "inlineData" in p]), 2)

    def test_default_model(self):
        http = FakeHttp(("generateContent", gemini({"photoIndex": 0, "headline": "좋아요"})))
        copywriter.write_ad(self.store, [], api_key="g", http=http)
        self.assertIn(f"/models/{copywriter.DEFAULT_MODEL}:", http.calls[0]["url"])

    def test_bad_answers_fall_back(self):
        fb = copywriter.fallback_headline(self.store)
        cases = [
            (gemini({"photoIndex": 9, "headline": "좋아"}), {"photo_index": 0, "headline": "좋아"}),
            (gemini({"photoIndex": 1, "headline": "가" * 31}), {"photo_index": 1, "headline": fb}),
            (gemini("not json"), {"photo_index": 0, "headline": fb}),
            (gemini("null"), {"photo_index": 0, "headline": fb}),
            (gemini([{"photoIndex": 1, "headline": "배열"}]), {"photo_index": 1, "headline": "배열"}),
            (json_reply({"error": "quota"}, 429), {"photo_index": 0, "headline": fb}),
            (OSError("down"), {"photo_index": 0, "headline": fb}),
        ]
        for reply, want in cases:
            http = FakeHttp(("generateContent", reply))
            self.assertEqual(copywriter.write_ad(self.store, [b"1", b"2"], api_key="g", http=http), want, reply)

    def test_no_images_gives_none(self):
        http = FakeHttp(("generateContent", gemini({"photoIndex": 0, "headline": "좋아요"})))
        self.assertIsNone(copywriter.write_ad(self.store, [], api_key="g", http=http)["photo_index"])


class AgentTest(unittest.TestCase):
    def setUp(self):
        db, ids = make_db()
        self.stores = stores.load_stores(db, ids)
        self.store = MemoryStore()

    def deps(self, http, **over):
        d = dict(stores=self.stores, ad_store=self.store, places_key="k", gemini_key="g", http=http,
                 now=lambda: "2026-11-30T01:00:00+00:00", new_id=lambda: "ad1")
        d.update(over)
        return d

    def http(self, place=DB_STORE_PLACE, pick=1, photo_fail=()):
        def media(method, url, headers, body):
            name = url.split("/photos/")[1].split("/")[0]
            assert "skipHttpRedirect=true" in url
            return json_reply({"photoUri": f"https://lh3.googleusercontent.com/{name}"})

        def image(method, url, headers, body):
            assert "X-Goog-Api-Key" not in (headers or {})  # 실제 사진 주소에는 키를 보내지 않음
            return (500, {}, b"") if url.rsplit("/", 1)[1] in photo_fail else IMG
        return FakeHttp(
            ("searchText", json_reply({"places": [place]} if place else {})),
            ("/media?", media),
            ("googleusercontent", image),
            ("generateContent", gemini({"photoIndex": pick, "headline": "혼밥 12명이 찜한 국밥"})),
        )

    def test_draft_from_team_db_store(self):
        card = agent.create_draft(self.deps(self.http()), restaurant_id="MA002")
        self.assertEqual(card["restaurant_id"], "MA002")
        self.assertEqual(card["app_id"], 1002)
        self.assertEqual(card["name"], "동성로 돼지국밥")  # 이름·좌표는 팀 DB 값
        self.assertAlmostEqual(card["lat"], 35.868)
        self.assertEqual(card["icon"], "🍲")
        self.assertEqual(card["photo_name"], "places/G1/photos/b")
        self.assertEqual(card["headline"], "혼밥 12명이 찜한 국밥")
        self.assertEqual(card["status"], "draft")
        self.assertEqual(self.store.get("ad1"), card)

    def test_google_place_far_from_db_store_gives_no_photos(self):
        far = {**DB_STORE_PLACE, "location": {"latitude": 35.90, "longitude": 128.60}}  # 3km 넘게 떨어짐
        card = agent.create_draft(self.deps(self.http(place=far)), restaurant_id="MA002")
        self.assertIsNone(card["photo_name"])
        self.assertEqual(card["photo_candidates"], [])

    def test_google_not_found_still_makes_card_without_photo(self):
        card = agent.create_draft(self.deps(self.http(place=None)), restaurant_id="MA002")
        self.assertIsNone(card["photo_name"])

    def test_no_places_key_still_makes_card(self):
        card = agent.create_draft(self.deps(self.http(), places_key=""), restaurant_id="MA002")
        self.assertIsNone(card["photo_name"])
        self.assertEqual(card["name"], "동성로 돼지국밥")

    def test_failed_photo_download_is_skipped(self):
        card = agent.create_draft(self.deps(self.http(pick=0, photo_fail=("a",))), restaurant_id="MA002")
        self.assertEqual(card["photo_name"], "places/G1/photos/b")

    def test_unknown_restaurant_is_404(self):
        with self.assertRaises(AdAgentError) as e:
            agent.create_draft(self.deps(self.http()), restaurant_id="nope")
        self.assertEqual(e.exception.status, 404)

    def test_google_only_store_needs_places_key(self):
        card = agent.create_draft(self.deps(self.http()), query="동성로 국밥집 새로 연 곳")
        self.assertIsNone(card["restaurant_id"])
        self.assertIsNone(card["app_id"])
        self.assertEqual(card["name"], "동성로돼지국밥")
        with self.assertRaises(AdAgentError) as e:
            agent.create_draft(self.deps(self.http(), places_key=""), query="아무 가게")
        self.assertEqual(e.exception.status, 500)

    def test_blank_request_is_400(self):
        with self.assertRaises(AdAgentError) as e:
            agent.create_draft(self.deps(self.http()), query="  ")
        self.assertEqual(e.exception.status, 400)

    def test_update_rules(self):
        agent.create_draft(self.deps(self.http()), restaurant_id="MA002")
        with self.assertRaises(AdAgentError):
            agent.update_ad(self.store, "ad1", headline="가" * 31)
        with self.assertRaises(AdAgentError):
            agent.update_ad(self.store, "ad1", photo_name="places/zz/photos/q")
        with self.assertRaises(AdAgentError):
            agent.update_ad(self.store, "ad1", status="weird")
        with self.assertRaises(AdAgentError) as e:
            agent.update_ad(self.store, "none", status="published")
        self.assertEqual(e.exception.status, 404)
        out = agent.update_ad(self.store, "ad1", photo_name="places/G1/photos/a", status="published", now=lambda: "T2")
        self.assertEqual((out["photo_name"], out["photo_attribution"], out["status"], out["updated_at"]),
                         ("places/G1/photos/a", "김혼밥", "published", "T2"))
        out = agent.update_ad(self.store, "ad1", photo_name=None)
        self.assertIsNone(out["photo_attribution"])

    def test_refresh_photos_keeps_position(self):
        agent.create_draft(self.deps(self.http()), restaurant_id="MA002")  # b 선택 (2번째)
        fresh = FakeHttp(("places/G1", json_reply({"photos": [{"name": "places/G1/photos/A2"}, {"name": "places/G1/photos/B2"}]})))
        out = agent.refresh_photos(self.store, self.store.get("ad1"), api_key="k", http=fresh)
        self.assertEqual(out["photo_name"], "places/G1/photos/B2")
        self.assertEqual(fresh.calls[0]["headers"]["X-Goog-FieldMask"], "photos")


class ImagesTest(unittest.TestCase):
    def test_inline_images_are_base64(self):
        self.assertEqual(copywriter.inline_part(b"abc", "image/png"), {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(b"abc").decode()}})


if __name__ == "__main__":
    unittest.main()


SHOP_PAGE = ('<html><head><meta property="og:site_name" content="동성로 돼지국밥">'
             '<meta property="og:image" content="https://shop.example/sign.jpg"></head></html>')
PUBLIC = lambda host: ["93.184.216.34"]  # noqa: E731


class UrlDraftTest(unittest.TestCase):
    def setUp(self):
        db, ids = make_db()
        self.stores = stores.load_stores(db, ids)
        self.store = MemoryStore()

    def deps(self, http, **over):
        d = dict(stores=self.stores, ad_store=self.store, places_key="k", gemini_key="g", http=http, resolve=PUBLIC,
                 now=lambda: "T1", new_id=lambda: "ad1")
        d.update(over)
        return d

    def http(self, place=None, pick=0, page=SHOP_PAGE):
        place = place or {**DB_STORE_PLACE, "photos": []}
        return FakeHttp(
            ("shop.example/sign.jpg", (200, {"content-type": "image/jpeg"}, b"SIGN")),
            ("shop.example", (200, {"content-type": "text/html; charset=utf-8"}, page.encode("utf-8"))),
            ("searchText", json_reply({"places": [place]} if place != "none" else {})),
            ("generateContent", gemini({"photoIndex": pick, "headline": "간판 보고 찾아오세요"})),
        )

    def test_url_of_team_db_store_uses_db_facts_and_site_image(self):
        card = agent.create_draft(self.deps(self.http()), url="https://shop.example/")
        self.assertEqual(card["restaurant_id"], "MA002")
        self.assertEqual(card["app_id"], 1002)
        self.assertEqual(card["photo_name"], "https://shop.example/sign.jpg")
        self.assertEqual(card["photo_source"], "site")
        self.assertEqual(card["photo_attribution"], "가게 홈페이지")
        self.assertEqual(card["photo_candidates"][0]["source"], "site")
        self.assertEqual(card["source"], "url:https://shop.example/")

    def test_url_of_store_not_in_db_uses_google_location(self):
        page = '<meta property="og:site_name" content="새로 연 라멘집"><meta property="og:image" content="https://shop.example/sign.jpg">'
        place = {**DB_STORE_PLACE, "displayName": {"text": "새로 연 라멘집"}}
        card = agent.create_draft(self.deps(self.http(place=place, page=page)), url="shop.example")
        self.assertIsNone(card["restaurant_id"])
        self.assertEqual(card["name"], "새로 연 라멘집")
        self.assertAlmostEqual(card["lat"], 35.8681)
        self.assertEqual([p["source"] for p in card["photo_candidates"]], ["site", "google", "google"])

    def test_url_without_google_match_still_makes_card(self):
        page = '<meta property="og:site_name" content="새로 연 라멘집">'
        card = agent.create_draft(self.deps(self.http(place="none", page=page)), url="https://shop.example")
        self.assertEqual(card["name"], "새로 연 라멘집")
        self.assertIsNone(card["lat"])
        self.assertIsNone(card["photo_name"])

    def test_platform_url_is_rejected(self):
        with self.assertRaises(AdAgentError) as e:
            agent.create_draft(self.deps(FakeHttp()), url="https://naver.me/abc")
        self.assertEqual(e.exception.status, 422)

    def test_db_store_gets_logo_from_google_website(self):
        place = {**DB_STORE_PLACE, "websiteUri": "https://shop.example/", "photos": []}
        card = agent.create_draft(self.deps(self.http(place=place)), restaurant_id="MA002")
        self.assertEqual(card["photo_name"], "https://shop.example/sign.jpg")

    def test_db_store_ignores_platform_website(self):
        place = {**DB_STORE_PLACE, "websiteUri": "https://www.instagram.com/x", "photos": []}
        card = agent.create_draft(self.deps(self.http(place=place)), restaurant_id="MA002")
        self.assertIsNone(card["photo_name"])


class MatchingTest(UrlDraftTest):
    def test_chain_with_several_branches_asks_admin_to_choose(self):
        branch = dict(stores.get_store(self.stores, "MA003"), restaurant_id="MA004", app_id=1004, name="미진분식 2호점")
        self.stores = self.stores + [branch]
        page = '<meta property="og:site_name" content="미진분식">'
        with self.assertRaises(AdAgentError) as e:
            agent.create_draft(self.deps(self.http(page=page)), url="https://shop.example")
        self.assertEqual(e.exception.status, 409)
        self.assertIn("미진분식 2호점", e.exception.message)

    def test_same_name_plus_other_branch_still_asks(self):
        branch = dict(stores.get_store(self.stores, "MA002"), restaurant_id="MA009", name="동성로 돼지국밥 2호점")
        self.stores = self.stores + [branch]
        with self.assertRaises(AdAgentError) as e:
            agent.create_draft(self.deps(self.http()), url="https://shop.example")   # 사이트 이름 = "동성로 돼지국밥"
        self.assertEqual(e.exception.status, 409)

    def test_short_generic_site_name_does_not_match_db(self):
        page = '<meta property="og:site_name" content="국밥">'
        card = agent.create_draft(self.deps(self.http(page=page)), url="https://shop.example")
        self.assertIsNone(card["restaurant_id"])

    def test_google_result_far_from_dongseongro_is_ignored(self):
        page = '<meta property="og:site_name" content="서울에만 있는 라멘집">'
        seoul = {**DB_STORE_PLACE, "displayName": {"text": "서울 라멘"}, "location": {"latitude": 37.5, "longitude": 127.0}}
        http = self.http(place=seoul, page=page)
        card = agent.create_draft(self.deps(http), url="https://shop.example")
        self.assertEqual(card["name"], "서울에만 있는 라멘집")
        self.assertIsNone(card["lat"])
        body = json.loads(next(c for c in http.calls if "searchText" in c["url"])["body"])
        self.assertIn("locationBias", body)

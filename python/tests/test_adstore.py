import json
import os
import tempfile
import unittest

from helpers import FakeHttp, json_reply
from ad_agent import adstore
from ad_agent.errors import AdAgentError


def card(i, **over):
    c = {"id": i, "restaurant_id": "MA001", "status": "draft", "created_at": "T1", "updated_at": "T1", "headline": "h"}
    c.update(over)
    return c


class JsonFileStoreTest(unittest.TestCase):
    def test_round_trip_keeps_order(self):
        path = os.path.join(tempfile.mkdtemp(), "nested", "ads.json")
        s = adstore.JsonFileStore(path)
        self.assertEqual(s.list(), [])
        s.save(card("a"))
        s.save(card("b"))
        s.save(card("a", headline="바뀜"))
        self.assertEqual([c["id"] for c in s.list()], ["a", "b"])
        self.assertEqual(s.get("a")["headline"], "바뀜")
        self.assertTrue(s.remove("a"))
        self.assertFalse(s.remove("a"))
        self.assertIsNone(s.get("a"))


class SupabaseStoreTest(unittest.TestCase):
    def test_list_uses_ads_schema_and_service_key(self):
        http = FakeHttp(("ad_cards", json_reply([{"data": card("a")}])))
        s = adstore.SupabaseStore("https://x.supabase.co/", "svc", http)
        self.assertEqual(s.list(), [card("a")])
        call = http.calls[0]
        self.assertTrue(call["url"].startswith("https://x.supabase.co/rest/v1/ad_cards?"))
        self.assertEqual(call["headers"]["Accept-Profile"], "ads")
        self.assertEqual(call["headers"]["apikey"], "svc")
        self.assertEqual(call["headers"]["Authorization"], "Bearer svc")

    def test_save_upserts_row(self):
        http = FakeHttp(("ad_cards", (201, {}, b"")))
        adstore.SupabaseStore("https://x.supabase.co", "svc", http).save(card("a", status="published"))
        call = http.calls[0]
        self.assertEqual(call["method"], "POST")
        self.assertEqual(call["headers"]["Content-Profile"], "ads")
        self.assertIn("resolution=merge-duplicates", call["headers"]["Prefer"])
        row = json.loads(call["body"])[0]
        self.assertEqual((row["id"], row["restaurant_id"], row["status"]), ("a", "MA001", "published"))
        self.assertEqual(row["data"]["headline"], "h")

    def test_get_and_remove_escape_id(self):
        http = FakeHttp(("id=eq.a%26b", json_reply([])))
        s = adstore.SupabaseStore("https://x.supabase.co", "svc", http)
        self.assertIsNone(s.get("a&b"))
        self.assertFalse(s.remove("a&b"))

    def test_errors_become_502(self):
        http = FakeHttp(("ad_cards", json_reply({"message": "permission denied"}, 401)))
        with self.assertRaises(AdAgentError) as e:
            adstore.SupabaseStore("https://x.supabase.co", "svc", http).list()
        self.assertEqual(e.exception.status, 502)

    def test_from_env_picks_store(self):
        self.assertIsInstance(adstore.from_env({}, None, "/tmp/d"), adstore.JsonFileStore)
        env = {"SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "svc"}
        self.assertIsInstance(adstore.from_env(env, None, "/tmp/d"), adstore.SupabaseStore)


if __name__ == "__main__":
    unittest.main()

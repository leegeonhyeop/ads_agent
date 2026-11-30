import unittest

from helpers import make_db
from ad_agent import stores


class StoresTest(unittest.TestCase):
    def setUp(self):
        self.db, self.ids = make_db()
        self.all = stores.load_stores(self.db, self.ids)

    def test_loads_every_store_with_app_id_and_facts(self):
        self.assertEqual(len(self.all), 3)
        s = stores.get_store(self.all, "MA002")
        self.assertEqual(s["app_id"], 1002)
        self.assertEqual(s["name"], "동성로 돼지국밥")
        self.assertEqual(s["solo_reviews"], 12)
        self.assertEqual(s["one_serving"], "돼지국밥 9000원")
        self.assertEqual([m["name"] for m in s["main_menus"]], ["돼지국밥", "순대국밥"])
        self.assertEqual(s["icon"], "🍲")
        self.assertAlmostEqual(s["lat"], 35.868)

    def test_unknown_id_is_none(self):
        self.assertIsNone(stores.get_store(self.all, "nope"))

    def test_search_by_name_ignores_spaces_and_case(self):
        found = stores.search_stores(self.all, "이삭 토스트")
        self.assertEqual([s["restaurant_id"] for s in found], ["MA001"])

    def test_search_by_address(self):
        found = stores.search_stores(self.all, "중앙대로 400")
        self.assertEqual([s["restaurant_id"] for s in found], ["MA002"])

    def test_search_with_area_words_still_matches_name(self):
        # "동성로"는 거의 모든 가게 주소에 있으니, 이름이 맞는 가게가 먼저 나와야 한다
        found = stores.search_stores(self.all, "돼지국밥 동성로")
        self.assertEqual(found[0]["restaurant_id"], "MA002")

    def test_search_blank_returns_nothing(self):
        self.assertEqual(stores.search_stores(self.all, "  "), [])

    def test_search_no_match(self):
        self.assertEqual(stores.search_stores(self.all, "스타벅스"), [])

    def test_missing_ids_file_gives_none_app_id(self):
        s = stores.load_stores(self.db, self.ids + ".missing")
        self.assertIsNone(s[0]["app_id"])


if __name__ == "__main__":
    unittest.main()

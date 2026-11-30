import unittest

from helpers import FakeHttp
from ad_agent import site
from ad_agent.errors import AdAgentError


def html(body, status=200, ctype="text/html; charset=utf-8", extra=None):
    h = {"content-type": ctype}
    h.update(extra or {})
    return (status, h, body.encode("utf-8"))


PUBLIC = lambda host: ["93.184.216.34"]  # noqa: E731  가짜 DNS: 모두 공인 IP


class UrlTest(unittest.TestCase):
    def test_is_url(self):
        self.assertTrue(site.is_url("https://a.com/x"))
        self.assertTrue(site.is_url("honbap.co.kr"))
        self.assertFalse(site.is_url("이삭토스트 동성로"))
        self.assertFalse(site.is_url("동성로2길 83"))

    def test_normalize_adds_https(self):
        self.assertEqual(site.normalize_url("honbap.co.kr/menu"), "https://honbap.co.kr/menu")

    def test_platform_links_are_rejected_without_fetch(self):
        for url in ["https://www.instagram.com/x", "https://naver.me/abc", "https://m.place.naver.com/r/1",
                    "https://place.map.kakao.com/1", "https://linktr.ee/x", "https://blog.naver.com/a/1"]:
            http = FakeHttp()
            with self.assertRaises(AdAgentError) as e:
                site.read_site(url, http, resolve=PUBLIC)
            self.assertEqual(e.exception.status, 422, url)
            self.assertEqual(http.calls, [])

    def test_private_and_local_addresses_are_rejected(self):
        for host_ips in (["127.0.0.1"], ["10.0.0.5"], ["192.168.0.1"], ["169.254.169.254"], ["::1"], ["93.184.216.34", "10.0.0.1"]):
            http = FakeHttp()
            with self.assertRaises(AdAgentError) as e:
                site.read_site("https://shop.example", http, resolve=lambda h, ips=host_ips: ips)
            self.assertEqual(e.exception.status, 422)
            self.assertEqual(http.calls, [])
        http = FakeHttp()
        with self.assertRaises(AdAgentError) as e:
            site.read_site("ftp://shop.example", http, resolve=PUBLIC)
        self.assertEqual(e.exception.message, site.BLOCKED)
        self.assertEqual(http.calls, [])


class ReadSiteTest(unittest.TestCase):
    PAGE = """<html><head><title>홈 | 동성로 돼지국밥</title>
      <meta property="og:site_name" content="동성로 돼지국밥">
      <meta property="og:image" content="/img/sign.jpg">
      <link rel="apple-touch-icon" href="https://cdn.shop.example/logo-180.png">
      <link rel="icon" href="favicon.ico">
      </head></html>"""

    def test_reads_name_and_images_as_absolute_urls(self):
        info = site.read_site("https://shop.example/menu/", FakeHttp(("shop.example", html(self.PAGE))), resolve=PUBLIC)
        self.assertEqual(info["name"], "동성로 돼지국밥")
        self.assertEqual(info["images"], ["https://shop.example/img/sign.jpg", "https://cdn.shop.example/logo-180.png"])
        self.assertEqual(info["url"], "https://shop.example/menu/")

    def test_generic_site_name_falls_back_to_title(self):
        page = '<meta property="og:site_name" content="Home"><meta property="og:title" content="미진분식">'
        info = site.read_site("https://shop.example", FakeHttp(("shop.example", html(page))), resolve=PUBLIC)
        self.assertEqual(info["name"], "미진분식")

    def test_title_suffix_is_trimmed(self):
        info = site.read_site("https://shop.example", FakeHttp(("shop.example", html("<title>미진분식 - 공식 홈페이지</title>"))), resolve=PUBLIC)
        self.assertEqual(info["name"], "미진분식")

    def test_follows_redirect_and_rechecks_target(self):
        http = FakeHttp(("a.example", (301, {"location": "https://b.example/"}, b"")), ("b.example", html("<title>미진분식</title>")))
        self.assertEqual(site.read_site("https://a.example", http, resolve=PUBLIC)["name"], "미진분식")
        bad = FakeHttp(("a.example", (302, {"location": "http://127.0.0.1/admin"}, b"")))
        with self.assertRaises(AdAgentError):
            site.read_site("https://a.example", bad, resolve=lambda h: ["127.0.0.1"] if h == "127.0.0.1" else ["93.184.216.34"])
        self.assertEqual(len(bad.calls), 1)

    def test_unreadable_pages_are_422(self):
        cases = [html("x", status=403), html("{}", ctype="application/json"), html("<html></html>"), OSError("down")]
        for reply in cases:
            with self.assertRaises(AdAgentError) as e:
                site.read_site("https://shop.example", FakeHttp(("shop.example", reply)), resolve=PUBLIC)
            self.assertEqual(e.exception.status, 422)

    def test_fetch_image_checks_type_and_size(self):
        ok = FakeHttp(("img.example", (200, {"content-type": "image/png"}, b"PNG")))
        self.assertEqual(site.fetch_image("https://img.example/a.png", ok, resolve=PUBLIC), (b"PNG", "image/png"))
        for reply in [(200, {"content-type": "text/html"}, b"<html>"), (200, {"content-type": "image/png"}, b"x" * (site.MAX_IMAGE + 1)),
                      (404, {}, b""), (200, {"content-type": "image/svg+xml"}, b"<svg>")]:
            self.assertIsNone(site.fetch_image("https://img.example/a.png", FakeHttp(("img.example", reply)), resolve=PUBLIC))
        self.assertIsNone(site.fetch_image("http://127.0.0.1/x.png", FakeHttp(), resolve=lambda h: ["127.0.0.1"]))


if __name__ == "__main__":
    unittest.main()


class HardeningTest(unittest.TestCase):
    def test_nonstandard_ports_are_blocked(self):
        http = FakeHttp()
        with self.assertRaises(AdAgentError):
            site.read_site("https://shop.example:8080/", http, resolve=PUBLIC)
        self.assertEqual(http.calls, [])

    def test_requests_are_pinned_to_checked_ip_with_limit(self):
        http = FakeHttp(("shop.example", html("<title>미진분식</title>")))
        site.read_site("https://shop.example", http, resolve=PUBLIC)
        self.assertEqual(http.calls[0]["pin_ip"], "93.184.216.34")
        self.assertEqual(http.calls[0]["limit"], site.MAX_HTML)

    def test_meta_charset_euc_kr(self):
        page = '<meta charset="euc-kr"><title>미진분식</title>'.encode("euc-kr")
        http = FakeHttp(("shop.example", (200, {"content-type": "text/html"}, page)))
        self.assertEqual(site.read_site("https://shop.example", http, resolve=PUBLIC)["name"], "미진분식")

    def test_unknown_charset_falls_back_to_utf8(self):
        http = FakeHttp(("shop.example", (200, {"content-type": "text/html; charset=none"}, "<title>미진분식</title>".encode())))
        self.assertEqual(site.read_site("https://shop.example", http, resolve=PUBLIC)["name"], "미진분식")

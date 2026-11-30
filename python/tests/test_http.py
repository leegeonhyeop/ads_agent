import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ad_agent import http


class Big(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.end_headers()
        if self.path == "/slow":
            try:
                for _ in range(50):
                    self.wfile.write(b"x")
                    self.wfile.flush()
                    time.sleep(0.1)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
            return
        try:
            for _ in range(2000):            # 20MB 를 보내려 함
                self.wfile.write(b"x" * 10000)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def log_message(self, *a):
        pass


class HttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Big)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_stops_reading_at_limit(self):
        status, _, body = http.request("GET", f"http://127.0.0.1:{self.port}/big", limit=1000, timeout=5)
        self.assertEqual(status, 200)
        self.assertEqual(len(body), 1001)

    def test_whole_download_has_a_deadline(self):
        start = time.monotonic()
        with self.assertRaises(TimeoutError):
            http.request("GET", f"http://127.0.0.1:{self.port}/slow", limit=1000, timeout=1)
        self.assertLess(time.monotonic() - start, 3)

    def test_pin_ip_connects_to_given_ip_with_original_host(self):
        status, _, body = http.request("GET", f"http://pinned.example:{self.port}/big", limit=10, timeout=5, pin_ip="127.0.0.1")
        self.assertEqual((status, len(body)), (200, 11))


if __name__ == "__main__":
    unittest.main()

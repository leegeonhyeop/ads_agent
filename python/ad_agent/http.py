"""표준 라이브러리로 하는 HTTP 요청. 시험에서는 같은 모양의 가짜 함수로 바꿔 끼운다.

request(method, url, headers, body, timeout, limit=None, pin_ip=None) -> (status, headers(소문자 키), body bytes)
- 리다이렉트는 따라가지 않는다 (키가 든 헤더가 다른 주소로 가지 않게; 따라갈지는 부르는 쪽이 정함).
- timeout 은 요청 전체의 마감 시간이다 (조금씩 흘려보내는 서버도 끊는다).
- limit 이 있으면 limit+1 바이트까지만 읽고 멈춘다 (부르는 쪽이 len > limit 으로 너무 큰지 안다).
- pin_ip 가 있으면 DNS를 다시 묻지 않고 그 IP로 접속한다 (이미 검사한 IP. Host·TLS 이름은 원래 주소로).
"""
import http.client
import socket
import ssl
import time
from urllib.parse import urlsplit

CHUNK = 65536


class _PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, ip, port, timeout, context):
        super().__init__(host, port, timeout=timeout, context=context)
        self._ip = ip
        self._ctx = context

    def connect(self):
        sock = socket.create_connection((self._ip, self.port), self.timeout)
        self.sock = self._ctx.wrap_socket(sock, server_hostname=self.host)


class _PinnedHTTP(http.client.HTTPConnection):
    def __init__(self, host, ip, port, timeout):
        super().__init__(host, port, timeout=timeout)
        self._ip = ip

    def connect(self):
        self.sock = socket.create_connection((self._ip, self.port), self.timeout)


def request(method, url, headers=None, body=None, timeout=10, limit=None, pin_ip=None):
    deadline = time.monotonic() + timeout
    parts = urlsplit(url)
    host = parts.hostname
    https = parts.scheme == "https"
    port = parts.port or (443 if https else 80)
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    if https:
        ctx = ssl.create_default_context()
        conn = _PinnedHTTPS(host, pin_ip, port, timeout, ctx) if pin_ip else \
            http.client.HTTPSConnection(host, port, timeout=timeout, context=ctx)
    else:
        conn = _PinnedHTTP(host, pin_ip, port, timeout) if pin_ip else http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        conn.request(method, path, body=body, headers=dict(headers or {}))
        res = conn.getresponse()
        out = bytearray()
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("요청 시간이 초과됐어요")
            if conn.sock:
                conn.sock.settimeout(left)
            want = CHUNK if limit is None else min(CHUNK, limit + 1 - len(out))
            if want <= 0:
                break
            chunk = res.read1(want) if hasattr(res, "read1") else res.read(want)
            if not chunk:
                break
            out += chunk
        return res.status, {k.lower(): v for k, v in res.getheaders()}, bytes(out)
    except socket.timeout as error:
        raise TimeoutError("요청 시간이 초과됐어요") from error
    finally:
        conn.close()

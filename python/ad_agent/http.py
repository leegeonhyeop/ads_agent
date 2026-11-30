"""표준 라이브러리로 하는 HTTP 요청. 시험에서는 같은 모양의 가짜 함수로 바꿔 끼운다.

request(method, url, headers, body, timeout) -> (status, headers(소문자 키), body bytes)
"""
import urllib.error
import urllib.request


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # 키가 든 헤더를 다른 주소로 넘기지 않는다
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def request(method, url, headers=None, body=None, timeout=10):
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with _OPENER.open(req, timeout=timeout) as res:
            return res.status, {k.lower(): v for k, v in res.headers.items()}, res.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, e.read() or b""

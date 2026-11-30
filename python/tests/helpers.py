"""시험용 도구: 작은 혼밥 DB 파일과 가짜 HTTP."""
import json
import os
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SCHEMA = """
CREATE TABLE 식당(식당ID TEXT PRIMARY KEY, 상호 TEXT NOT NULL, 업종 TEXT, 구군 TEXT NOT NULL, 행정동 TEXT,
  도로명주소 TEXT NOT NULL, 위도 REAL NOT NULL, 경도 REAL NOT NULL, 지도링크 TEXT, 지도가게번호 TEXT,
  처음넣은날 TEXT NOT NULL, 마지막확인일 TEXT NOT NULL, 겹친ID TEXT);
CREATE TABLE 주요메뉴(식당ID TEXT NOT NULL, 메뉴명 TEXT NOT NULL, 가격 INTEGER, 가격단위 TEXT,
  곁들임일수있음 INTEGER NOT NULL DEFAULT 0, 본날 TEXT NOT NULL);
CREATE TABLE 혼밥가게_표(식당ID TEXT, 혼밥후기수 INTEGER, 일인메뉴 TEXT);
CREATE VIEW 혼밥가게 AS SELECT s.식당ID, s.상호, s.업종, s.행정동, s.도로명주소, s.위도, s.경도, s.지도링크,
  h.혼밥후기수, h.일인메뉴, s.마지막확인일 FROM 식당 s JOIN 혼밥가게_표 h USING(식당ID);
"""

SHOPS = [
    ("MA001", "이삭토스트대구 동성로점", "토스트/샌드위치/샐러드", "성내1동", "대구광역시 중구 동성로2길 83", 35.8697, 128.5970, 440, "프렌치 햄치즈 4000원"),
    ("MA002", "동성로 돼지국밥", "국/탕/찌개류", "성내2동", "대구광역시 중구 중앙대로 400", 35.8680, 128.5940, 12, "돼지국밥 9000원"),
    ("MA003", "미진분식", "김밥/만두/분식", "성내1동", "대구광역시 중구 동성로 1", 35.8700, 128.5960, None, None),
]


def make_db(dirpath=None):
    dirpath = dirpath or tempfile.mkdtemp(prefix="honbap-")
    path = os.path.join(dirpath, "혼밥_동성로.db")
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    for sid, name, cat, dong, addr, lat, lng, cnt, one in SHOPS:
        con.execute("INSERT INTO 식당 VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (sid, name, cat, "중구", dong, addr, lat, lng, None, None, "2026-11-26", "2026-11-26", None))
        con.execute("INSERT INTO 혼밥가게_표 VALUES (?,?,?)", (sid, cnt, one))
    con.execute("INSERT INTO 주요메뉴 VALUES ('MA002','돼지국밥',9000,'단품',0,'2026-11-26')")
    con.execute("INSERT INTO 주요메뉴 VALUES ('MA002','순대국밥',10000,'단품',0,'2026-11-26')")
    con.commit()
    con.close()
    ids = os.path.join(dirpath, "store_ids.json")
    with open(ids, "w", encoding="utf-8") as f:
        json.dump({"MA001": 1001, "MA002": 1002, "MA003": 1003}, f)
    return path, ids


class FakeHttp:
    """http(method, url, headers, body, timeout) -> (status, headers, bytes). 규칙을 순서대로 맞춘다."""

    def __init__(self, *rules):
        self.rules = list(rules)  # (조건 함수 또는 url 안의 글자, 응답 또는 응답 함수)
        self.calls = []

    def __call__(self, method, url, headers=None, body=None, timeout=10, limit=None, pin_ip=None):
        self.calls.append({"method": method, "url": url, "headers": headers or {}, "body": body,
                           "limit": limit, "pin_ip": pin_ip})
        for match, reply in self.rules:
            ok = match(method, url) if callable(match) else match in url
            if ok:
                out = reply(method, url, headers, body) if callable(reply) else reply
                if isinstance(out, Exception):
                    raise out
                if limit is not None and out[2] is not None and len(out[2]) > limit + 1:  # 진짜처럼 limit+1 에서 끊음
                    out = (out[0], out[1], out[2][:limit + 1])
                return out
        raise AssertionError(f"예상하지 못한 요청: {method} {url}")


def json_reply(obj, status=200):
    return (status, {"content-type": "application/json"}, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

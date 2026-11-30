"""광고 저장소. Supabase(ads.ad_cards)가 설정돼 있으면 거기, 아니면 data/ads.json 파일 (내 PC 시험용).

Vercel에서는 파일 저장이 남지 않으니 꼭 SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY를 넣는다.
"""
import json
import os
import threading
from urllib.parse import quote


class MemoryStore:
    def __init__(self):
        self.cards = {}

    def list(self):
        return [dict(c) for c in self.cards.values()]

    def get(self, ad_id):
        c = self.cards.get(ad_id)
        return dict(c) if c else None

    def save(self, card):
        self.cards[card["id"]] = dict(card)

    def remove(self, ad_id):
        return self.cards.pop(ad_id, None) is not None


class JsonFileStore:
    _lock = threading.Lock()

    def __init__(self, path):
        self.path = path

    def _read(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return []

    def _write(self, cards):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cards, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def list(self):
        with self._lock:
            return self._read()

    def get(self, ad_id):
        return next((c for c in self.list() if c["id"] == ad_id), None)

    def save(self, card):
        with self._lock:
            cards = [c for c in self._read() if c["id"] != card["id"]]
            old = [c["id"] for c in self._read()]
            cards.append(card)
            cards.sort(key=lambda c: old.index(c["id"]) if c["id"] in old else len(old))
            self._write(cards)

    def remove(self, ad_id):
        with self._lock:
            cards = self._read()
            left = [c for c in cards if c["id"] != ad_id]
            if len(left) == len(cards):
                return False
            self._write(left)
            return True


class SupabaseStore:
    """PostgREST로 ads.ad_cards 표를 읽고 쓴다 (service_role 키 — 서버에서만)."""

    def __init__(self, url, key, http):
        self.base = url.rstrip("/") + "/rest/v1/ad_cards"
        self.key = key
        self.http = http

    def _headers(self, write=False):
        h = {"apikey": self.key, "Authorization": f"Bearer {self.key}", "Accept-Profile": "ads"}
        if write:
            h.update({"Content-Profile": "ads", "Content-Type": "application/json"})
        return h

    def _check(self, status, data, what):
        if status >= 400:
            print(f"[ad-agent] Supabase {what} 실패 {status} {data[:300]!r}")
            from .errors import AdAgentError
            raise AdAgentError(f"광고 저장소(Supabase) {what}에 실패했어요 ({status})", 502)

    def list(self):
        status, _, data = self.http("GET", self.base + "?select=data&order=created_at.asc", self._headers(), None, 10)
        self._check(status, data, "읽기")
        return [row["data"] for row in json.loads(data or b"[]")]

    def get(self, ad_id):
        status, _, data = self.http("GET", f"{self.base}?select=data&id=eq.{quote(ad_id, safe='')}", self._headers(), None, 10)
        self._check(status, data, "읽기")
        rows = json.loads(data or b"[]")
        return rows[0]["data"] if rows else None

    def save(self, card):
        row = {"id": card["id"], "restaurant_id": card.get("restaurant_id"), "status": card["status"],
               "data": card, "created_at": card["created_at"], "updated_at": card["updated_at"]}
        headers = dict(self._headers(write=True), Prefer="resolution=merge-duplicates,return=minimal")
        status, _, data = self.http("POST", self.base, headers, json.dumps([row], ensure_ascii=False).encode("utf-8"), 10)
        self._check(status, data, "저장")

    def remove(self, ad_id):
        headers = dict(self._headers(write=True), Prefer="return=representation")
        status, _, data = self.http("DELETE", f"{self.base}?id=eq.{quote(ad_id, safe='')}", headers, None, 10)
        self._check(status, data, "삭제")
        return bool(json.loads(data or b"[]"))


def from_env(env, http, data_dir):
    url, key = env.get("SUPABASE_URL"), env.get("SUPABASE_SERVICE_ROLE_KEY")
    if url and key:
        return SupabaseStore(url, key, http)
    return JsonFileStore(os.path.join(data_dir, "ads.json"))

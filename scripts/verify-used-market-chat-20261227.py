#!/usr/bin/env python3
"""중고마켓 실시간 채팅 — 기본 1:1 + 필요할 때만 베오방음 부르기 검수 — 2026-12-27.

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다.
Supabase REST·Realtime WebSocket 은 전부 모의(route / route_web_socket 가로채기) — 운영 DB 쓰기 0 · 외부 요청 0.

  A) 390×844 — 매물 상세 '채팅 문의하기' → 닉네임·연락처·첫 메시지 → 채팅방 + #chat=<token> 링크 1회 + 복사
               구매자 채팅방: 상단 1:1 문구 · 미니 바(매물 요약 + '베오방음 부르기' + '이전설치 견적 받기→quote.html')
               1:1 기본 안내 1줄 · 매니저 미동석 확인 → '베오방음 부르기' → '베오방음 참여 요청됨' 상태 + 시스템 안내 1건
               연락처 자동 마스킹 · 실시간(WS 핑) · 4초 폴링 · 낙관적 전송 + 실패 시 다시 보내기 · 닫으면 상세 복귀 · #chat= 진입
  B) 390×844 — 판매자 '내 매물 관리' 안 1:1 채팅 목록 + 안 읽은 배지 → 원탭 채팅방 → 판매자도 '베오방음 부르기'
  C) 360×800 — 구매자 채팅방·판매자 시트 가로 넘침 0 · 터치 44px 이상
  D) 390×844 — admin.html 중고마켓 '중개 채팅' 탭 — 기본 '호출된 방'만 · 배지(새 메시지·하단 메뉴)도 호출된 방 기준
               → '전체 1:1 보기 (신고·분쟁 확인용)' 토글 → 미호출 방 입장 시 1줄 안내 → 호출된 방에서 템플릿·매니저 발송
  E) 폴백 — 09-market-chat.sql 미적용(PGRST202) 상태에서도 매물 목록·내 매물 관리·admin 중고마켓이
            그대로 동작하고, 채팅 진입만 '준비 중' 안내로 막히는지

사용:
    LD_LIBRARY_PATH=/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
      python3 scripts/verify-used-market-chat-20261227.py --shots /workspace/shots/market-chat-1on1-20261227
"""
import argparse
import datetime
import functools
import http.server
import json
import os
import re
import socketserver
import threading
import time
import uuid

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_MC_TEST_PORT", "8899"))
SHOTS_DEFAULT = os.path.join(os.path.dirname(ROOT), "shots", "market-chat-1on1-20261227")
SB_HOST = "jbqilpvxdzizumjvzgvm.supabase.co"
TOKEN = "a" * 32
ADMIN_KEY = "test-admin-key"

PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print(f"PASS  {name}")
    else:
        FAIL.append(name)
        print(f"FAIL  {name}  — {detail}")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc)


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%f+00:00")


def ago(**kw):
    return iso(utcnow() - datetime.timedelta(**kw))


ID1 = "11111111-1111-4111-8111-111111111111"
ID2 = "22222222-2222-4222-8222-222222222222"
ID3 = "33333333-3333-4333-8333-333333333333"
ID4 = "44444444-4444-4444-8444-444444444444"
PHONE = "01012345678"


# ── 서버 마스킹(09-market-chat.sql beo_private.market_chat_mask) 과 같은 규칙의 파이썬 모사 ──
def mask_text(s):
    out = str(s or "")
    out = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[연락처 비공개]", out)
    out = re.sub(r"(?i)(https?://)?(open\.kakao\.com|link\.kakao\.com|band\.us|t\.me|toss\.me|pay\.naver\.com|kko\.to)/\S+", "[연락처 비공개]", out)
    out = re.sub(r"(?i)(?<![가-힣A-Za-z])(카카오톡|카톡|카카오|오픈채팅|오픈톡|오픈카톡|kakaotalk|kakao|openchat)(\s*(ID|아이디|계정)?\s*[:：=]?\s*@?[A-Za-z0-9_.-]{2,})", "[연락처 비공개]", out)
    out = re.sub(r"(?i)(?<![A-Za-z])(instagram|insta|인스타그램|인스타|telegram|텔레그램|텔레|whatsapp|왓츠앱|wechat|위챗|discord|디스코드)(\s*(ID|아이디|계정)?\s*[:：=]?\s*@?[A-Za-z0-9_.-]{2,})", "[연락처 비공개]", out)
    out = re.sub(r"(?<![0-9])01[016789][-. ]?[0-9]{3,4}[-. ]?[0-9]{4}(?![0-9])", "[연락처 비공개]", out)
    out = re.sub(r"(?<![0-9])0[2-6][0-9]?[-. ][0-9]{3,4}[-. ][0-9]{4}(?![0-9])", "[연락처 비공개]", out)
    out = re.sub(r"(?<![0-9])1[5-8][0-9]{2}[-. ]?[0-9]{4}(?![0-9])", "[연락처 비공개]", out)
    out = re.sub(r"(?<![0-9])[0-9]{10,16}(?![0-9])", "[연락처 비공개]", out)

    def _acct(m):
        c = m.group(0)
        if len(re.sub(r"\D", "", c)) >= 10 and not re.match(r"^(19|20)[0-9]{2}-[0-9]{2}-[0-9]{2}", c):
            return "[연락처 비공개]"
        return c
    out = re.sub(r"(?<![0-9])[0-9]{2,6}(?:[- ][0-9]{2,7}){2,3}(?![0-9])", _acct, out)
    return out


class Mock:
    """운영 DB 대신 쓰는 모의 Supabase 상태 (모두 메모리)."""

    def __init__(self):
        self.reset()

    def reset(self, chat_down=False):
        self.listings = [
            {"id": ID1, "title": "드림디자인 23.31 LS 방음부스 약 2평 · 에어컨 선택", "brand": "드림디자인",
             "width_mm": 2304, "depth_mm": 3100, "height_mm": 2130, "region": "서울", "region_detail": "강남구",
             "floor_info": "3층", "elevator": False, "price": 1400000,
             "description": "2025년 4월 설치한 드림디자인 라이트싱글 확장형입니다. 이사로 판매합니다.",
             "photos": ["assets/studio-best-700.webp"], "status": "active",
             "created_at": ago(days=3, hours=1), "previous_price": 1500000, "price_changed_at": ago(hours=3),
             "last_bumped_at": ago(hours=2), "last_refreshed_at": ago(hours=2), "updated_at": ago(hours=2),
             "seller_name": "판매자A", "seller_contact": "010-1234-5678",
             "pin_set": True, "has_token": True, "failed_attempts": 0, "locked_until": None},
            {"id": ID2, "title": "조용한청년들 싱글 부스 (시창·조명)", "brand": "조용한청년들",
             "width_mm": 1200, "depth_mm": 1200, "height_mm": 2100, "region": "경기", "region_detail": "성남시 분당구",
             "floor_info": "2층", "elevator": True, "price": 800000,
             "description": "깨끗하게 사용한 싱글 부스입니다. 시창과 조명이 있습니다.",
             "photos": ["assets/studio-best-700.webp"], "status": "reserved",
             "created_at": ago(days=5), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=1), "updated_at": ago(days=1),
             "seller_name": "판매자A", "seller_contact": "010-1234-5678",
             "pin_set": True, "has_token": False, "failed_attempts": 0, "locked_until": None},
            {"id": ID3, "title": "베오방음 미니 부스", "brand": "베오방음",
             "width_mm": 1000, "depth_mm": 1000, "height_mm": 2000, "region": "인천", "region_detail": "연수구",
             "floor_info": "1층", "elevator": False, "price": 950000,
             "description": "미니 부스입니다.", "photos": [], "status": "sold",
             "created_at": ago(days=10), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=9), "updated_at": ago(days=9),
             "seller_name": "판매자A", "seller_contact": "010-1234-5678",
             "pin_set": True, "has_token": False, "failed_attempts": 0, "locked_until": None},
            {"id": ID4, "title": "탐소리큐브 1인 부스 (오래된 매물)", "brand": "탐소리큐브",
             "width_mm": 1000, "depth_mm": 1000, "height_mm": 2100, "region": "부산", "region_detail": "해운대구",
             "floor_info": "4층", "elevator": True, "price": 700000,
             "description": "오래전에 올린 매물입니다.", "photos": ["assets/studio-best-700.webp"], "status": "active",
             "created_at": ago(days=21), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=20), "updated_at": ago(days=20),
             "seller_name": "다른판매자", "seller_contact": "010-0000-0000",
             "pin_set": False, "has_token": False, "failed_attempts": 0, "locked_until": None},
        ]
        self.chat_down = chat_down
        self.rooms = {}          # room_id -> dict
        self.messages = []       # list of dict
        self.msg_seq = 0
        self.room_seq = 0
        self.force_chat_send_fail = False
        self.chat_calls = []

    # ---------- helpers ----------
    def by_id(self, i):
        for l in self.listings:
            if l["id"] == i:
                return l
        return None

    def public(self, l):
        keep = ["id", "title", "brand", "width_mm", "depth_mm", "height_mm", "region", "region_detail", "floor_info",
                "elevator", "price", "description", "photos", "status", "created_at", "previous_price",
                "price_changed_at", "last_bumped_at", "last_refreshed_at", "updated_at"]
        return {k: l.get(k) for k in keep}

    def snapshot(self, l):
        return {k: l.get(k) for k in ["id", "title", "brand", "width_mm", "depth_mm", "height_mm",
                                      "region", "region_detail", "price", "status"]}

    def seller_view(self, phone):
        out = []
        for l in self.listings:
            if l["id"] == ID4:
                continue
            d = self.public(l)
            d["pin_set"] = l.get("pin_set", True)
            d["has_token"] = l.get("has_token", False)
            d["failed_attempts"] = 0
            d["locked_until"] = None
            d["bump_ready_at"] = None
            out.append(d)
        return out

    def room_by_token(self, token):
        for r in self.rooms.values():
            if r["token"] == token:
                return r
        return None

    def msgs_of(self, room_id):
        return [m for m in self.messages if m["room_id"] == room_id]

    def add_message(self, room_id, role, name, body):
        self.msg_seq += 1
        mb = body if role == "manager" else mask_text(body)
        m = {"id": self.msg_seq, "room_id": room_id, "sender_role": role, "sender_name": name,
             "body": body, "masked_body": mb, "masked": (mb != body), "created_at": utcnow()}
        self.messages.append(m)
        r = self.rooms.get(room_id)
        if r:
            r["last_message_at"] = m["created_at"]
            r["last_message_preview"] = mb[:80]
            if role == "buyer":
                r["buyer_last_seen"] = m["created_at"]
            elif role == "seller":
                r["seller_last_seen"] = m["created_at"]
            elif role == "manager":
                r["admin_last_seen"] = m["created_at"]
        return m

    def msg_view(self, m, admin=False):
        if admin:
            return {"id": m["id"], "sender_role": m["sender_role"], "sender_name": m["sender_name"],
                    "body": m["body"], "masked_body": m["masked_body"], "masked": m["masked"],
                    "created_at": iso(m["created_at"])}
        return {"id": m["id"], "sender_role": m["sender_role"], "sender_name": m["sender_name"],
                "body": m["masked_body"], "masked": m["masked"], "created_at": iso(m["created_at"])}

    def unread(self, r, role):
        key = {"buyer": "buyer_last_seen", "seller": "seller_last_seen", "manager": "admin_last_seen"}[role]
        last = r.get(key)
        n = 0
        for m in self.msgs_of(r["id"]):
            if m["sender_role"] == role:
                continue
            if last is None or m["created_at"] > last:
                n += 1
        return n

    def room_json(self, r, role, admin=False):
        out = {"id": r["id"], "listing_id": r["listing_id"], "listing": r["snapshot"],
               "buyer_name": r["buyer_name"], "status": "open", "created_at": iso(r["created_at"]),
               "last_message_at": iso(r["last_message_at"]) if r.get("last_message_at") else None,
               "manager_requested": bool(r.get("manager_requested")),
               "manager_requested_at": iso(r["manager_requested_at"]) if r.get("manager_requested_at") else None,
               "manager_requested_by": r.get("manager_requested_by")}
        if admin:
            out["buyer_contact"] = r["buyer_contact"]
            out["seller_name"] = r["seller_name"]
            out["seller_contact"] = r["seller_contact"]
        else:
            out["role"] = role
        return out

    # ---------- RPC ----------
    def rpc(self, name, body):
        if name.startswith("market_chat_") and self.chat_down:
            raise MockHttpError(404, "PGRST202",
                                f"Could not find the function public.{name}({', '.join(sorted(body.keys()))}) in the schema cache")
        if name.startswith("market_chat_"):
            self.chat_calls.append(name)

        if name in ("market_listings_v2", "market_listings"):
            return [self.public(l) for l in self.listings if l["status"] in ("active", "reserved", "sold")]
        if name == "market_seller_auth":
            phone = "".join(ch for ch in str(body.get("p_phone") or "") if ch.isdigit())
            pin = str(body.get("p_pin") or "")
            if phone != PHONE:
                return {"ok": False, "error": "invalid", "locked": False, "remaining": 4}
            if pin != "1234":
                return {"ok": False, "error": "invalid", "locked": False, "remaining": 4}
            return {"ok": True, "via": "pin", "listings": self.seller_view(PHONE)}
        if name == "market_seller_token_auth":
            tok = str(body.get("p_token") or "")
            if tok == TOKEN:
                return {"ok": True, "via": "token", "listings": self.seller_view(PHONE)}
            return {"ok": False, "error": "invalid"}
        if name == "market_seller_update":
            l = self.by_id(body.get("p_id"))
            if not l:
                return {"ok": False, "error": "not_found"}
            act = body.get("p_action")
            p = body.get("p_payload") or {}
            if act == "status":
                l["status"] = p.get("status")
                return {"ok": True, "status": p.get("status")}
            if act == "edit":
                l["price"] = int(p.get("price") or 0)
                l["description"] = p.get("description") or ""
                return {"ok": True, "price": l["price"], "previous_price": l.get("previous_price"),
                        "description": l["description"]}
            if act == "touch":
                l["last_refreshed_at"] = iso(utcnow())
                return {"ok": True, "last_refreshed_at": l["last_refreshed_at"]}
            return {"ok": True}
        if name == "market_create_listing_v2":
            return {"ok": True, "id": str(uuid.uuid4()), "manage_token": "b" * 32}
        if name == "market_create_listing":
            return {"ok": True}
        if name == "market_admin":
            if body.get("p_action") == "list":
                return {"ok": True, "listings": [
                    {"id": l["id"], "title": l["title"], "brand": l["brand"], "price": l["price"],
                     "region": l["region"], "status": l["status"], "seller_name": l["seller_name"],
                     "seller_phone": l["seller_contact"], "width_mm": l["width_mm"], "depth_mm": l["depth_mm"],
                     "height_mm": l["height_mm"], "photos": l["photos"], "description": l["description"],
                     "created_at": l["created_at"]} for l in self.listings], "inquiries": []}
            return {"ok": True}
        if name == "market_admin_v2":
            if body.get("p_action") == "state":
                return {"ok": True, "listings": [
                    {"id": l["id"], "pin_set": l.get("pin_set", True), "has_token": l.get("has_token", False),
                     "failed_attempts": 0, "locked_until": None, "last_bumped_at": l.get("last_bumped_at"),
                     "last_refreshed_at": l.get("last_refreshed_at"), "previous_price": l.get("previous_price"),
                     "price_changed_at": l.get("price_changed_at"), "updated_at": l.get("updated_at")}
                    for l in self.listings]}
            return {"ok": True}

        # ---------- 중개 채팅 ----------
        if name == "market_chat_start":
            lid = body.get("p_listing_id")
            l = self.by_id(lid)
            if not l:
                return {"ok": False, "error": "not_found", "message": "매물을 찾을 수 없습니다."}
            if l["status"] not in ("active", "reserved"):
                return {"ok": False, "error": "listing_unavailable", "message": "지금은 채팅 문의를 받지 않는 매물입니다."}
            name_v = str(body.get("p_buyer_name") or "").strip()[:20]
            contact = str(body.get("p_buyer_contact") or "").strip()
            txt = str(body.get("p_body") or "").strip()
            if not name_v:
                return {"ok": False, "error": "bad_name", "message": "닉네임을 입력해 주세요."}
            if len(re.sub(r"\D", "", contact)) < 8:
                return {"ok": False, "error": "bad_contact", "message": "연락처를 정확히 입력해 주세요."}
            if not txt:
                return {"ok": False, "error": "bad_body", "message": "첫 메시지를 입력해 주세요."}
            self.room_seq += 1
            rid = str(uuid.UUID(int=self.room_seq + 1000))
            tok = ("%032x" % (0xC0FFEE00 + self.room_seq))
            now = utcnow()
            r = {"id": rid, "listing_id": lid, "token": tok, "buyer_name": name_v, "buyer_contact": contact,
                 "snapshot": self.snapshot(l), "seller_name": l["seller_name"], "seller_contact": l["seller_contact"],
                 "created_at": now, "last_message_at": now, "last_message_preview": "",
                 "buyer_last_seen": now, "seller_last_seen": None, "admin_last_seen": None,
                 "manager_requested": False, "manager_requested_at": None, "manager_requested_by": None}
            self.rooms[rid] = r
            m = self.add_message(rid, "buyer", name_v, txt)
            return {"ok": True, "room_id": rid, "chat_token": tok,
                    "room": self.room_json(r, "buyer"),
                    "message": self.msg_view(m)}

        if name == "market_chat_open":
            tok = str(body.get("p_token") or "")
            role = None
            r = None
            if len(tok) >= 16:
                r = self.room_by_token(tok)
                role = "buyer"
            elif body.get("p_seller_token"):
                lid = None
                for l in self.listings:
                    if l.get("has_token") and body.get("p_seller_token") == TOKEN:
                        lid = l["id"]
                if lid:
                    for x in self.rooms.values():
                        if x["id"] == body.get("p_room_id") and x["listing_id"] == lid:
                            r = x
                role = "seller"
            else:
                phone = "".join(ch for ch in str(body.get("p_phone") or "") if ch.isdigit())
                if phone != PHONE or str(body.get("p_pin") or "") != "1234":
                    return {"ok": False, "error": "invalid", "locked": False, "remaining": 4}
                r = self.rooms.get(body.get("p_room_id"))
                if r:
                    owner = self.by_id(r["listing_id"])
                    if not owner or owner["seller_contact"] != "010-1234-5678":
                        r = None
                role = "seller"
            if not r:
                return {"ok": False, "error": "invalid"}
            # 읽음 처리
            key = {"buyer": "buyer_last_seen", "seller": "seller_last_seen"}[role]
            if self.unread(r, role) > 0:
                r[key] = utcnow()
            after = body.get("p_after_id")
            msgs = self.msgs_of(r["id"])
            if after is not None:
                msgs = [m for m in msgs if m["id"] > int(after)]
            return {"ok": True, "role": role, "room": self.room_json(r, role),
                    "messages": [self.msg_view(m) for m in msgs]}

        if name == "market_chat_send":
            if self.force_chat_send_fail:
                raise MockHttpError(500, "XX000", "simulated failure")
            tok = str(body.get("p_token") or "")
            role = None
            r = None
            if len(tok) >= 16:
                r = self.room_by_token(tok)
                role = "buyer"
            elif body.get("p_seller_token") or body.get("p_phone"):
                if body.get("p_seller_token"):
                    ok = body.get("p_seller_token") == TOKEN
                else:
                    phone = "".join(ch for ch in str(body.get("p_phone") or "") if ch.isdigit())
                    ok = (phone == PHONE and str(body.get("p_pin") or "") == "1234")
                if ok:
                    r = self.rooms.get(body.get("p_room_id"))
                role = "seller"
            if not r:
                return {"ok": False, "error": "invalid"}
            txt = str(body.get("p_body") or "").strip()
            if not txt:
                return {"ok": False, "error": "bad_body", "message": "메시지를 입력해 주세요."}
            name_v = r["buyer_name"] if role == "buyer" else r["seller_name"]
            m = self.add_message(r["id"], role, name_v, txt)
            return {"ok": True, "message": self.msg_view(m)}

        if name == "market_chat_seller_rooms":
            if body.get("p_seller_token"):
                ok = body.get("p_seller_token") == TOKEN
            else:
                phone = "".join(ch for ch in str(body.get("p_phone") or "") if ch.isdigit())
                ok = (phone == PHONE and str(body.get("p_pin") or "") == "1234")
            if not ok:
                return {"ok": False, "error": "invalid"}
            rooms = []
            for r in sorted(self.rooms.values(), key=lambda x: x.get("last_message_at") or x["created_at"], reverse=True):
                l = self.by_id(r["listing_id"])
                if not l or l["seller_contact"] != "010-1234-5678":
                    continue
                rooms.append({"id": r["id"], "listing_id": r["listing_id"], "listing_title": l["title"],
                              "listing": r["snapshot"], "buyer_name": r["buyer_name"],
                              "last_message_preview": r.get("last_message_preview", ""),
                              "last_message_at": iso(r.get("last_message_at") or r["created_at"]),
                              "status": "open", "created_at": iso(r["created_at"]),
                              "manager_requested": bool(r.get("manager_requested")),
                              "manager_requested_at": iso(r["manager_requested_at"]) if r.get("manager_requested_at") else None,
                              "manager_requested_by": r.get("manager_requested_by"),
                              "unread": self.unread(r, "seller")})
            return {"ok": True, "rooms": rooms}

        if name == "market_chat_request_manager":
            rid = body.get("p_room_id")
            role = str(body.get("p_role") or "").strip().lower()
            r = self.rooms.get(rid)
            tok = str(body.get("p_token") or "")
            ok = False
            if r and role == "buyer":
                ok = len(tok) >= 16 and tok == r["token"]
            elif r and role == "seller":
                if tok:
                    l = self.by_id(r["listing_id"])
                    ok = tok == TOKEN and bool(l and l.get("has_token"))
                else:
                    phone = "".join(ch for ch in str(body.get("p_phone") or "") if ch.isdigit())
                    ok = phone == PHONE and str(body.get("p_pin") or "") == "1234"
            if not r or role not in ("buyer", "seller") or not ok:
                return {"ok": False, "error": "invalid"}
            if r.get("manager_requested"):
                return {"ok": True, "already": True, "manager_requested": True,
                        "manager_requested_at": iso(r["manager_requested_at"]),
                        "manager_requested_by": r.get("manager_requested_by"), "message": None}
            r["manager_requested"] = True
            r["manager_requested_at"] = utcnow()
            r["manager_requested_by"] = role
            m = self.add_message(r["id"], "system", "안내", "베오방음 매니저에게 이전설치·중개 도움을 요청했습니다.")
            if role == "buyer":
                r["buyer_last_seen"] = m["created_at"]
            else:
                r["seller_last_seen"] = m["created_at"]
            return {"ok": True, "already": False, "manager_requested": True,
                    "manager_requested_at": iso(r["manager_requested_at"]),
                    "manager_requested_by": role, "message": self.msg_view(m)}

        if name == "market_chat_admin_rooms":
            rooms = []
            for r in sorted(self.rooms.values(), key=lambda x: x.get("last_message_at") or x["created_at"], reverse=True):
                l = self.by_id(r["listing_id"])
                rooms.append({"id": r["id"], "listing_id": r["listing_id"],
                              "listing_title": (l or {}).get("title", ""), "listing": r["snapshot"],
                              "buyer_name": r["buyer_name"], "buyer_contact": r["buyer_contact"],
                              "seller_name": r["seller_name"], "seller_contact": r["seller_contact"],
                              "last_message_preview": r.get("last_message_preview", ""),
                              "last_message_at": iso(r.get("last_message_at") or r["created_at"]),
                              "status": "open", "created_at": iso(r["created_at"]),
                              "manager_requested": bool(r.get("manager_requested")),
                              "manager_requested_at": iso(r["manager_requested_at"]) if r.get("manager_requested_at") else None,
                              "manager_requested_by": r.get("manager_requested_by"),
                              "unread": self.unread(r, "manager")})
            called = [x for x in rooms if x["manager_requested"]]
            return {"ok": True, "rooms": rooms, "unread": sum(x["unread"] for x in rooms),
                    "unread_called": sum(x["unread"] for x in called), "called_count": len(called)}

        if name == "market_chat_admin_open":
            r = self.rooms.get(body.get("p_room_id"))
            if not r:
                return {"ok": False, "error": "not_found"}
            if self.unread(r, "manager") > 0:
                r["admin_last_seen"] = utcnow()
            after = body.get("p_after_id")
            msgs = self.msgs_of(r["id"])
            if after is not None:
                msgs = [m for m in msgs if m["id"] > int(after)]
            return {"ok": True, "room": self.room_json(r, "manager", admin=True),
                    "messages": [self.msg_view(m, admin=True) for m in msgs]}

        if name == "market_chat_admin_send":
            if self.force_chat_send_fail:
                raise MockHttpError(500, "XX000", "simulated failure")
            r = self.rooms.get(body.get("p_room_id"))
            if not r:
                return {"ok": False, "error": "not_found"}
            txt = str(body.get("p_body") or "").strip()
            if not txt:
                return {"ok": False, "error": "bad_body"}
            m = self.add_message(r["id"], "manager", "베오방음 매니저", txt)
            return {"ok": True, "message": self.msg_view(m, admin=True)}

        if name == "relocation_admin":
            return {"ok": True, "quotes": []}
        if name == "price_admin":
            return {"ok": True}
        return {"ok": True}


class MockHttpError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


WS_CONNS = []


def make_route(mock, base):
    def handler(route):
        req = route.request
        url = req.url
        if SB_HOST in url:
            if "/rest/v1/rpc/" in url:
                name = url.split("/rest/v1/rpc/")[1].split("?")[0]
                body = {}
                try:
                    body = json.loads(req.post_data or "{}")
                except Exception:
                    pass
                try:
                    res = mock.rpc(name, body)
                    return route.fulfill(status=200, content_type="application/json", body=json.dumps(res))
                except MockHttpError as e:
                    return route.fulfill(status=e.status, content_type="application/json",
                                         body=json.dumps({"code": e.code, "message": e.message, "hint": None}))
            return route.fulfill(status=200, content_type="application/json", body="{}")
        if url.startswith(base):
            return route.continue_()
        return route.abort()
    return handler


def ws_push(payload):
    """모의 Realtime — 접속 중인 모든 WebSocket 으로 이벤트 전달 (실패는 무시)."""
    n = 0
    for ws in list(WS_CONNS):
        try:
            ws.send(json.dumps(payload))
            n += 1
        except Exception:
            pass
    return n


def new_mobile(browser, w, h):
    return browser.new_context(viewport={"width": w, "height": h}, is_mobile=True, has_touch=True)


def bubble_info(pg, sel="#mkc-list"):
    return pg.evaluate("""(sel) => Array.from(document.querySelectorAll(sel + ' .mkc-row')).map(r => ({
        cls: r.className, text: (r.querySelector('.mkc-tx') || {}).textContent || '',
        name: (r.querySelector('.mkc-name') || {}).textContent || '',
        mask: (r.querySelector('.mkc-mask') || {}).textContent || '',
        retry: !!r.querySelector('.mkc-retry')
      }))""", sel)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=SHOTS_DEFAULT)
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    os.chdir(ROOT)
    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"
    shot = lambda n: os.path.join(args.shots, n)

    mock = Mock()
    errs = []

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])

        # ================= A) 390×844 구매자 =================
        ctx = new_mobile(browser, 390, 844)
        ctx.route("**/*", make_route(mock, base))
        ctx.route_web_socket(f"wss://{SB_HOST}/**", lambda ws: WS_CONNS.append(ws))
        pg = ctx.new_page()
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "net::ERR" not in m.text and "Failed to load resource" not in m.text else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERR: " + str(e)))

        pg.goto(base + "index.html#used", wait_until="load")
        pg.wait_for_selector(".mk-card", timeout=10000)
        time.sleep(0.4)
        pg.locator("#mk-market").scroll_into_view_if_needed()
        time.sleep(0.5)

        pg.click(".mk-card-btn")
        pg.wait_for_selector("#mk-modal.is-open")
        time.sleep(0.4)
        btn = pg.locator("#mk-chat-open")
        bh = btn.bounding_box()["height"] if btn.count() else 0
        check("A1 상세 모달 '채팅 문의하기' 버튼(높이 44px 이상)", btn.count() == 1 and bh >= 44, f"h={bh}")
        pg.locator("#mk-chat-open").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("390-01-detail-chat-cta.png"))

        pg.click("#mk-chat-open")
        pg.wait_for_selector("#cs-form")
        time.sleep(0.4)
        pg.fill("#cs-name", "부스찾아요")
        pg.fill("#cs-contact", "01012345678")
        check("A2 연락처 자동 하이픈", pg.input_value("#cs-contact") == "010-1234-5678", pg.input_value("#cs-contact"))
        pg.fill("#cs-body", "이 부스 판매중인가요? 010-9876-5432 나 카톡 abc1234 로 연락주세요")
        pg.locator("#cs-agree").scroll_into_view_if_needed()
        pg.check("#cs-agree")
        time.sleep(0.2)
        pg.screenshot(path=shot("390-02-chat-start-form.png"))
        pg.click("#cs-submit")

        pg.wait_for_selector("#mk-chat:not([hidden])", timeout=6000)
        time.sleep(0.6)
        check("A3 채팅방 생성 즉시 열림", pg.evaluate("!document.getElementById('mk-chat').hidden"))
        link_val = pg.input_value("#mkc-link")
        room = list(mock.rooms.values())[-1]
        check("A4 전용 채팅방 링크(#chat=<token>) 1회 표시", ("#chat=" + room["token"]) in link_val and not pg.evaluate("document.getElementById('mkc-linkbox').hidden"), link_val)
        check("A5 주소창 해시 #chat=<token>", pg.evaluate("location.hash").startswith("#chat="), pg.evaluate("location.hash"))
        bar_title = pg.inner_text("#mkc-l-title")
        bar_meta = pg.inner_text("#mkc-l-meta")
        quote_href = pg.get_attribute("#mkc-quote", "href")
        quote_txt = pg.inner_text("#mkc-quote")
        check("A6 상단 미니 바 — 매물 요약 + 이전설치 견적 받기(quote.html)", "드림디자인" in bar_title and "2,304" in bar_meta and "140만원" in bar_meta
              and quote_href.endswith("quote.html") and "이전설치 견적 받기" in quote_txt, f"{bar_title} | {bar_meta} | {quote_href} | {quote_txt}")
        call_btn = pg.locator("#mkc-call")
        cb = call_btn.bounding_box() if call_btn.count() else None
        acts_ok = pg.evaluate("() => { const a = document.getElementById('mkc-call'), q = document.getElementById('mkc-quote'); return !!(a && q && a.parentElement === q.parentElement && a.parentElement.classList.contains('mkc-acts')); }")
        check("A6b 미니 바 — '베오방음 부르기' 버튼(높이 44px 이상)이 '이전설치 견적 받기' 옆에 배치 · 호출 전 활성",
              call_btn.count() == 1 and cb is not None and cb["height"] >= 44 and call_btn.inner_text().strip() == "베오방음 부르기"
              and call_btn.is_enabled() and acts_ok,
              f"{cb} | {call_btn.inner_text() if call_btn.count() else ''} | acts={acts_ok}")
        sub_txt = pg.inner_text("#mkc-sub")
        check("A6c 채팅방 상단 문구 — 3자 중개가 아닌 둘만의 1:1 느낌",
              "1:1" in sub_txt and "연락처는 자동 가려집니다" in sub_txt and "3자" not in sub_txt and "함께 보는" not in sub_txt, sub_txt)
        notice = pg.inner_text(".mkc-notice")
        check("A7 상단 1줄 안내 — 기본 1:1 · 필요할 때만 베오방음 느낌",
              "1:1" in notice and "베오방음" in notice and "3자" not in notice and "함께 보는" not in notice, notice)
        nb = pg.evaluate("() => { const n = document.querySelector('.mkc-notice'); return {h: n.offsetHeight, sw: n.scrollWidth, cw: n.clientWidth}; }")
        check("A7b 390 안내가 한 줄로 보임(넘침 없음)", nb["h"] <= 32 and nb["sw"] <= nb["cw"] + 1, json.dumps(nb))

        b0 = bubble_info(pg)
        check("A8 첫 메시지 1건 — 구매자 말풍선(내 메시지)", len(b0) == 1 and "b-buyer" in b0[0]["cls"] and "is-mine" in b0[0]["cls"], str(b0))
        check("A9 서버 마스킹 — 휴대폰·카톡 ID 가린 말풍선 + '연락처 비공개' 칩",
              "[연락처 비공개]" in b0[0]["text"] and "9876-5432" not in b0[0]["text"] and "abc1234" not in b0[0]["text"] and b0[0]["mask"] == "연락처 비공개", str(b0))
        check("A10 서버 원문에는 연락처가 그대로 저장됨(DB 확인)",
              "010-9876-5432" in mock.messages[-1]["body"] and mock.messages[-1]["masked"] is True, str(mock.messages[-1]))
        pg.click("#mkc-link-copy")
        time.sleep(0.3)
        check("A11 링크 복사 버튼 반응", "복사됨" in pg.inner_text("#mkc-link-copy"), pg.inner_text("#mkc-link-copy"))
        pg.screenshot(path=shot("390-03-buyer-chat-start-link.png"))
        errs_before_ws = len(errs)

        # --- 실시간: 기본 1:1(매니저 없음) → '베오방음 부르기' → 매니저 메시지가 WS 핑으로 즉시 반영 ---
        m_seller = mock.add_message(room["id"], "seller", "판매자A", "이 부스 아직 판매 중입니다. 상태 좋아요.")
        ws_push({"topic": f"realtime:market-chat-{room['id']}", "event": "broadcast",
                 "payload": {"event": "chat_ping", "payload": {"room_id": room["id"], "event": "message"}}})
        pg.wait_for_function("document.querySelectorAll('#mkc-list .mkc-row.b-seller').length >= 1", timeout=3000)
        time.sleep(0.3)
        b_pre = bubble_info(pg)
        check("A11b 부르기 전 기본은 구매자·판매자 1:1 — 매니저 말풍선 없음",
              len(b_pre) == 2 and any("b-buyer" in x["cls"] for x in b_pre) and any("b-seller" in x["cls"] for x in b_pre)
              and not any("b-manager" in x["cls"] for x in b_pre), str(b_pre))
        check("A11c 매니저 상시 동석 아님 — 호출 버튼 활성 · 상태칩 없음",
              pg.locator("#mkc-call.is-called").count() == 0 and pg.locator("#mkc-call").is_enabled() and room.get("manager_requested") is False)
        pg.screenshot(path=shot("390-04-buyer-chat-1on1.png"))

        # --- 베오방음 부르기 ---
        n_msg_before_call = len(mock.messages)
        pg.click("#mkc-call")
        pg.wait_for_function("document.getElementById('mkc-call').textContent.indexOf('베오방음 참여 요청됨') >= 0", timeout=4000)
        pg.wait_for_function("Array.from(document.querySelectorAll('#mkc-list .mkc-row.b-system .mkc-tx')).some(e => e.textContent.indexOf('베오방음 매니저에게 이전설치·중개 도움을 요청했습니다.') >= 0)", timeout=4000)
        time.sleep(0.3)
        check("A11d '베오방음 부르기' → market_chat_request_manager(구매자 토큰) 호출 · 그 방만 호출 상태",
              "market_chat_request_manager" in mock.chat_calls and room.get("manager_requested") is True
              and room.get("manager_requested_by") == "buyer" and room.get("manager_requested_at") is not None,
              f"{room.get('manager_requested')} {room.get('manager_requested_by')} calls={mock.chat_calls[-3:]}")
        check("A11e 호출 후 버튼 → '베오방음 참여 요청됨' 상태(비활성)",
              pg.inner_text("#mkc-call").strip() == "베오방음 참여 요청됨" and pg.locator("#mkc-call").is_disabled()
              and pg.locator("#mkc-call.is-called").count() == 1, pg.inner_text("#mkc-call"))
        bs = bubble_info(pg)
        sysb = [x for x in bs if "b-system" in x["cls"]]
        check("A11f 시스템 안내 메시지 1건 추가(발신 '안내')",
              len(mock.messages) == n_msg_before_call + 1 and len(sysb) == 1
              and sysb[0]["text"] == "베오방음 매니저에게 이전설치·중개 도움을 요청했습니다." and sysb[0]["name"] == "안내", str(sysb))
        check("A11g 호출 기록은 DB 에 system 메시지로 남음", mock.messages[-1]["sender_role"] == "system" and mock.messages[-1]["masked"] is False, str(mock.messages[-1])[:140])
        pg.screenshot(path=shot("390-05-buyer-chat-called.png"))

        # --- 호출 뒤 매니저 메시지가 들어오면 WS 핑으로 즉시 반영 ---
        m_mgr = mock.add_message(room["id"], "manager", "베오방음 매니저",
                                 "안녕하세요, 베오방음 매니저입니다. 이전설치 비용은 주소와 층수에 따라 달라집니다.")
        ws_push({"topic": f"realtime:public:market_chat_messages", "event": "postgres_changes",
                 "payload": {"data": {"type": "INSERT", "table": "market_chat_messages"}}})
        pg.wait_for_function("document.querySelectorAll('#mkc-list .mkc-row.b-manager').length >= 1", timeout=3000)
        time.sleep(0.3)
        b1 = bubble_info(pg)
        roles = [("b-buyer" in x["cls"], "b-seller" in x["cls"], "b-manager" in x["cls"], "b-system" in x["cls"]) for x in b1]
        check("A12 말풍선 구분(구매자·판매자·베오방음 매니저·시스템 안내)",
              len(b1) == 4 and any(r[0] for r in roles) and any(r[1] for r in roles) and any(r[2] for r in roles) and any(r[3] for r in roles), str(b1))
        mgr = [x for x in b1 if "b-manager" in x["cls"]][0]
        check("A13 매니저 말풍선 이름표 '베오방음 매니저' · WS 실시간 반영", mgr["name"] == "베오방음 매니저" and "이전설치 비용" in mgr["text"], str(mgr))
        check("A14 말풍선 시각(HH:MM) 표기", pg.evaluate("Array.from(document.querySelectorAll('#mkc-list .mkc-meta time')).every(t => /^\\d{2}:\\d{2}$/.test(t.textContent))"))
        check("A15 실시간 반영 중 콘솔 오류 0", len(errs) == errs_before_ws, str(errs[errs_before_ws:][:3]))
        pg.screenshot(path=shot("390-06-buyer-chat-called-manager.png"))

        # --- 폴링(4초) 경로: WS 핑 없이 새 메시지 ---
        mock.add_message(room["id"], "seller", "판매자A", "네, 내일 오후에도 보실 수 있습니다.")
        t0 = time.time()
        pg.wait_for_function("Array.from(document.querySelectorAll('#mkc-list .mkc-tx')).some(e => e.textContent.indexOf('내일 오후에도') >= 0)", timeout=9000)
        check("A16 4초 폴링으로 새 메시지 반영(WS 없이)", time.time() - t0 <= 8, f"{time.time()-t0:.1f}s")

        # --- 낙관적 전송 ---
        n_before = len(mock.messages)
        pg.fill("#mkc-input", "네, 판매중이면 내일 오후에 보고 싶어요.")
        pg.press("#mkc-input", "Enter")
        opt = bubble_info(pg)
        check("A17 낙관적 전송 — 보내자마자 내 말풍선 표시", opt[-1]["text"] == "네, 판매중이면 내일 오후에 보고 싶어요." and "is-mine" in opt[-1]["cls"], str(opt[-1]))
        pg.wait_for_function("document.querySelectorAll('#mkc-list .mkc-row.is-pending').length === 0", timeout=4000)
        time.sleep(0.5)
        check("A18 전송 성공 → 서버 메시지로 교체(대기 표시 사라짐)", len(mock.messages) == n_before + 1 and len(bubble_info(pg)) == len(opt))
        pg.screenshot(path=shot("390-05-buyer-chat-sent.png"))

        # --- 전송 실패 → 다시 보내기 ---
        mock.force_chat_send_fail = True
        pg.fill("#mkc-input", "실패했다가 다시 보낼 메시지")
        pg.press("#mkc-input", "Enter")
        pg.wait_for_selector("#mkc-list .mkc-retry", timeout=5000)
        fb = bubble_info(pg)
        check("A19 전송 실패 → 말풍선 유지 + '다시 보내기' 버튼", "is-failed" in fb[-1]["cls"] and fb[-1]["retry"] and fb[-1]["text"] == "실패했다가 다시 보낼 메시지", str(fb[-1]))
        pg.screenshot(path=shot("390-06-buyer-send-failed.png"))
        mock.force_chat_send_fail = False
        pg.click("#mkc-list .mkc-retry")
        pg.wait_for_function("document.querySelectorAll('#mkc-list .mkc-retry').length === 0", timeout=5000)
        time.sleep(0.5)
        fb2 = bubble_info(pg)
        check("A20 다시 보내기 → 전송 성공", not fb2[-1]["retry"] and "is-failed" not in fb2[-1]["cls"] and fb2[-1]["text"] == "실패했다가 다시 보낼 메시지", str(fb2[-1]))

        # 하단 자동 스크롤
        at_bottom = pg.evaluate("() => { const l = document.getElementById('mkc-list'); return l.scrollHeight - l.scrollTop - l.clientHeight < 30; }")
        check("A21 새 메시지 후 하단 자동 스크롤", at_bottom)

        # 가로 넘침
        ov = pg.evaluate("() => { const l = document.getElementById('mkc-list'); const p = document.querySelector('.mkc-panel'); return {doc: document.documentElement.scrollWidth - document.documentElement.clientWidth, list: l.scrollWidth - l.clientWidth, panel: p.scrollWidth - p.clientWidth}; }")
        check("A22 390 채팅방 가로 넘침 0", ov["doc"] == 0 and ov["list"] <= 0 and ov["panel"] <= 0, json.dumps(ov))

        # 닫기 → 매물 상세 복귀
        pg.click("#mkc-close")
        time.sleep(0.6)
        check("A23 닫기 → 채팅방 닫힘 · 주소 #used 복귀", pg.evaluate("document.getElementById('mk-chat').hidden") and pg.evaluate("location.hash") == "#used", pg.evaluate("location.hash"))
        check("A24 닫으면 매물 상세 모달로 복귀", pg.evaluate("!document.getElementById('mk-modal').hidden") and pg.locator("#mk-chat-open").count() == 1)
        pg.click("#mk-modal-x")
        time.sleep(0.4)

        # #chat= 딥링크(새로고침) 진입
        pg2 = ctx.new_page()
        pg2.on("pageerror", lambda e: errs.append("PAGEERR-deep: " + str(e)))
        pg2.goto(base + "index.html#chat=" + room["token"], wait_until="load")
        pg2.wait_for_selector("#mk-chat:not([hidden])", timeout=6000)
        pg2.wait_for_function("document.querySelectorAll('#mkc-list .mkc-row').length >= 3", timeout=5000)
        time.sleep(0.4)
        check("A25 #chat=<token> 딥링크로 같은 채팅방 재진입", "드림디자인" in pg2.inner_text("#mkc-l-title") and pg2.evaluate("document.getElementById('mkc-linkbox').hidden"))
        check("A25b 딥링크 재진입에도 호출 상태 유지('베오방음 참여 요청됨' · 비활성)",
              pg2.inner_text("#mkc-call").strip() == "베오방음 참여 요청됨" and pg2.locator("#mkc-call").is_disabled(), pg2.inner_text("#mkc-call"))
        pg2.screenshot(path=shot("390-07-buyer-chat-deeplink.png"))
        pg2.close()

        # WS 끊김 → 자동 재연결 + 그 사이에도 폴링으로 수신 (별도 컨텍스트 · WebSocket 래퍼로 끊김 모사)
        ctxA2 = new_mobile(browser, 390, 844)
        ctxA2.route("**/*", make_route(mock, base))
        ctxA2.route_web_socket(f"wss://{SB_HOST}/**", lambda ws: WS_CONNS.append(ws))
        ctxA2.add_init_script("""(function(){
          var RealWS = window.WebSocket;
          window.__wsCount = 0;
          window.WebSocket = function(url){
            var ws = new RealWS(url);
            window.__wsCount++;
            if (window.__wsCount === 1) {
              setTimeout(function(){
                try { ws.close(); } catch (e) {}
                try { if (typeof ws.onclose === 'function') ws.onclose({ code: 1006 }); } catch (e) {}
              }, 400);
            }
            return ws;
          };
        })();""")
        p6 = ctxA2.new_page()
        p6.on("pageerror", lambda e: errs.append("PAGEERR-reconnect: " + str(e)))
        p6.goto(base + "index.html#chat=" + room["token"], wait_until="load")
        p6.wait_for_selector("#mk-chat:not([hidden])", timeout=6000)
        p6.wait_for_function("window.__wsCount >= 1", timeout=4000)
        # 끊김 직후 폴링으로 새 메시지 수신
        mock.add_message(room["id"], "seller", "판매자A", "재연결 중에도 폴링으로 들어오는 메시지")
        p6.wait_for_function("Array.from(document.querySelectorAll('#mkc-list .mkc-tx')).some(e => e.textContent.indexOf('재연결 중에도') >= 0)", timeout=9000)
        check("A26 WS 가 끊겨도 4초 폴링으로 계속 수신", True)
        p6.wait_for_function("window.__wsCount >= 2", timeout=6000)
        check("A27 끊긴 실시간 연결을 자동으로 다시 연결(지수 백오프)", p6.evaluate("window.__wsCount") >= 2, str(p6.evaluate("window.__wsCount")))
        ctxA2.close()
        ctx.close()

        # ================= B) 390×844 판매자 =================
        mock.reset()
        # 방 2개: R2(다른 매물 · 호출 안 됨) / R1(호출 전 1:1 → 판매자가 베오방음 부르기)
        r2_start = mock.rpc("market_chat_start", {"p_listing_id": ID2, "p_buyer_name": "둘째손님",
                                                  "p_buyer_contact": "010-7777-8888",
                                                  "p_body": "조용한청년들 부스 아직 있나요?"})
        rid2 = r2_start["room_id"]
        r2_tok = r2_start["chat_token"]
        mock.add_message(rid2, "seller", "판매자A", "네 남아 있습니다.")
        time.sleep(0.01)
        r_start = mock.rpc("market_chat_start", {"p_listing_id": ID1, "p_buyer_name": "부스찾아요",
                                                  "p_buyer_contact": "010-5555-6666",
                                                  "p_body": "이 부스 판매중인가요? 010-9876-5432로 연락주세요"})
        rid = r_start["room_id"]
        r_tok = r_start["chat_token"]
        mock.add_message(rid, "seller", "판매자A", "네 판매중입니다.")
        mock.add_message(rid, "buyer", "부스찾아요", "내일 볼 수 있을까요? 010-5555-6666 로 연락주세요")
        exp_seller_unread = mock.unread(mock.rooms[rid], "seller")
        check("B0 미리 준비: 호출 전 1:1 방 2개(R1·R2) 모두 manager_requested=false",
              mock.rooms[rid].get("manager_requested") is False and mock.rooms[rid2].get("manager_requested") is False)

        ctx2 = new_mobile(browser, 390, 844)
        ctx2.route("**/*", make_route(mock, base))
        ctx2.route_web_socket(f"wss://{SB_HOST}/**", lambda ws: WS_CONNS.append(ws))
        p3 = ctx2.new_page()
        p3.on("pageerror", lambda e: errs.append("PAGEERR-seller: " + str(e)))
        p3.on("console", lambda m: errs.append(m.text) if m.type == "error" and "net::ERR" not in m.text and "Failed to load resource" not in m.text else None)
        p3.goto(base + "index.html#used", wait_until="load")
        p3.wait_for_selector(".mk-card", timeout=10000)
        time.sleep(0.3)
        p3.click("#mk-mine")
        p3.wait_for_selector("#mk-auth-phone")
        p3.fill("#mk-auth-phone", "01012345678")
        p3.click("#mk-auth-next")
        p3.wait_for_selector("#mk-auth-pin")
        time.sleep(0.3)
        p3.fill("#mk-auth-pin", "1234")
        p3.wait_for_selector("#mk-modal-body .myl", timeout=5000)
        p3.wait_for_selector("#mks-chatbox .mks-chat-row", timeout=5000)
        time.sleep(0.5)
        head = p3.inner_text("#mks-chatbox .mks-chat-head")
        badge = p3.inner_text("#mks-chatbox .mks-chat-badge") if p3.locator("#mks-chatbox .mks-chat-badge").count() else "0"
        row = p3.inner_text("#mks-chatbox .mks-chat-row")
        check("B1 내 매물 관리 안 '💬 1:1 채팅' 목록(매물별)", "1:1 채팅" in head and "드림디자인" in row and "부스찾아요" in row, f"{head} | {row}")
        check("B2 안 읽은 메시지 숫자 배지", int(badge) == exp_seller_unread and exp_seller_unread > 0, f"badge={badge} expected={exp_seller_unread}")
        check("B3 매물 관리 기존 카드 그대로(회귀 없음)", p3.locator("#mk-modal-body .myl").count() == 3)
        p3.screenshot(path=shot("390-08-seller-chat-list.png"))

        # 원탭 → 채팅방
        p3.click("#mks-chatbox .mks-chat-row")
        p3.wait_for_selector("#mk-chat:not([hidden])", timeout=5000)
        p3.wait_for_function("document.querySelectorAll('#mkc-list .mkc-row').length >= 3", timeout=5000)
        time.sleep(0.4)
        sb = bubble_info(p3)
        check("B4 원탭 → 판매자 시점 1:1 채팅방(내 메시지 = 판매자)", "1:1 채팅" in p3.inner_text("#mkc-title") and any("b-seller" in x["cls"] and "is-mine" in x["cls"] for x in sb), str(sb[:2]))
        check("B4b 판매자도 부르기 전엔 1:1 — '베오방음 부르기' 활성 · 매니저 말풍선 없음",
              p3.inner_text("#mkc-call").strip() == "베오방음 부르기" and p3.locator("#mkc-call").is_enabled()
              and not any("b-manager" in x["cls"] for x in sb), str(sb))
        check("B5 판매자도 구매자 연락처는 가려서 본다", all("9876-5432" not in x["text"] for x in sb) and any("[연락처 비공개]" in x["text"] for x in sb), str([x["text"] for x in sb]))
        p3.screenshot(path=shot("390-09-seller-chat-room.png"))

        # 판매자 발신 — 연락처 마스킹
        p3.fill("#mkc-input", "내일 오후 2시면 보실 수 있어요. 제 번호 010-1111-2222 로 연락주세요")
        p3.press("#mkc-input", "Enter")
        p3.wait_for_function("Array.from(document.querySelectorAll('#mkc-list .mkc-row.is-mine .mkc-tx')).some(e => e.textContent.indexOf('내일 오후 2시면') >= 0)", timeout=4000)
        time.sleep(0.6)
        last_m = mock.messages[-1]
        sb2 = bubble_info(p3)
        mine = [x for x in sb2 if "is-mine" in x["cls"]][-1]
        check("B6 판매자 발신 — 상대에게 갈 본문은 [연락처 비공개] 로 가림", "[연락처 비공개]" in mine["text"] and "1111-2222" not in mine["text"], str(mine))
        check("B7 판매자 원문은 DB 에만 저장", last_m["sender_role"] == "seller" and "010-1111-2222" in last_m["body"] and "010-1111-2222" not in last_m["masked_body"])
        p3.screenshot(path=shot("390-10-seller-chat-sent.png"))

        # 판매자도 '베오방음 부르기' — PIN 인증으로 그 방만 호출
        p3.click("#mkc-call")
        p3.wait_for_function("document.getElementById('mkc-call').textContent.indexOf('베오방음 참여 요청됨') >= 0", timeout=4000)
        p3.wait_for_function("document.querySelectorAll('#mkc-list .mkc-row.b-system').length >= 1", timeout=4000)
        time.sleep(0.3)
        check("B7b 판매자 '베오방음 부르기' → manager_requested_by='seller' · '베오방음 참여 요청됨' 상태",
              mock.rooms[rid].get("manager_requested") is True and mock.rooms[rid].get("manager_requested_by") == "seller"
              and p3.inner_text("#mkc-call").strip() == "베오방음 참여 요청됨" and p3.locator("#mkc-call").is_disabled(),
              f"{mock.rooms[rid].get('manager_requested')} {mock.rooms[rid].get('manager_requested_by')} {p3.inner_text('#mkc-call')}")
        check("B7c 호출은 그 방에만 — 미호출 방 R2 는 그대로 1:1(manager_requested=false)", mock.rooms[rid2].get("manager_requested") is False)
        p3.screenshot(path=shot("390-10b-seller-chat-called.png"))

        # 닫기 → 내 매물 관리 시트 복귀 + 안 읽음 해소
        p3.click("#mkc-close")
        time.sleep(0.7)
        p3.wait_for_selector("#mks-chatbox .mks-chat-row", timeout=5000)
        time.sleep(0.4)
        check("B8 닫으면 내 매물 관리로 복귀", p3.evaluate("!document.getElementById('mk-modal').hidden") and p3.locator("#mk-modal-body .myl").count() == 3)
        check("B9 채팅방을 열었으니 안 읽음 배지 사라짐", p3.locator("#mks-chatbox .mks-chat-badge").count() == 0, p3.inner_text("#mks-chatbox .mks-chat-head"))
        rows_txt = p3.locator("#mks-chatbox .mks-chat-row").all_inner_texts()
        check("B10 목록에 '베오방음 요청됨' 칩 — 호출한 방에만",
              any("베오방음 요청됨" in t and "드림디자인" in t for t in rows_txt)
              and all("베오방음 요청됨" not in t for t in rows_txt if "조용한청년들" in t), str(rows_txt))
        p3.screenshot(path=shot("390-11-seller-chat-list-read.png"))
        p3.click("#mk-modal-x")
        time.sleep(0.3)
        ctx2.close()

        # ================= C) 360×800 =================
        ctx3 = new_mobile(browser, 360, 800)
        ctx3.route("**/*", make_route(mock, base))
        ctx3.route_web_socket(f"wss://{SB_HOST}/**", lambda ws: WS_CONNS.append(ws))
        p4 = ctx3.new_page()
        p4.on("pageerror", lambda e: errs.append("PAGEERR-360: " + str(e)))
        p4.goto(base + "index.html#chat=" + r_tok, wait_until="load")
        p4.wait_for_selector("#mk-chat:not([hidden])", timeout=6000)
        p4.wait_for_function("document.querySelectorAll('#mkc-list .mkc-row').length >= 3", timeout=5000)
        time.sleep(0.4)
        ov = p4.evaluate("() => { const l = document.getElementById('mkc-list'); const p = document.querySelector('.mkc-panel'); return {doc: document.documentElement.scrollWidth - document.documentElement.clientWidth, list: l.scrollWidth - l.clientWidth, panel: p.scrollWidth - p.clientWidth}; }")
        check("C1 360 구매자 채팅방 가로 넘침 0", ov["doc"] == 0 and ov["list"] <= 0 and ov["panel"] <= 0, json.dumps(ov))
        nb2 = p4.evaluate("() => { const n = document.querySelector('.mkc-notice'); return {h: n.offsetHeight, sw: n.scrollWidth, cw: n.clientWidth}; }")
        check("C1b 360 안내 문구도 넘치지 않음", nb2["sw"] <= nb2["cw"] + 1, json.dumps(nb2))
        small = p4.evaluate("""() => { const out = []; document.querySelectorAll('#mk-chat button, #mk-chat a, #mk-chat input, #mk-chat textarea').forEach(el => { const r = el.getBoundingClientRect(); if (r.width === 0 || r.height === 0) return;
            if (el.id === 'mkc-link') return;   /* 읽기 전용 링크 칸은 안내용 */
            if (r.height < 44) out.push({id: el.id || el.className, h: Math.round(r.height)}); }); return out; }""")
        check("C2 360 채팅방 터치 영역 44px 이상", len(small) == 0, json.dumps(small, ensure_ascii=False))
        p4.screenshot(path=shot("360-01-buyer-chat.png"))

        # 360 판매자 시트
        p4.click("#mkc-close")
        time.sleep(0.4)
        p4.goto(base + "index.html#used", wait_until="load")
        p4.wait_for_selector(".mk-card", timeout=10000)
        p4.click("#mk-mine")
        p4.wait_for_selector("#mk-auth-phone")
        p4.fill("#mk-auth-phone", "01012345678")
        p4.click("#mk-auth-next")
        p4.wait_for_selector("#mk-auth-pin")
        p4.fill("#mk-auth-pin", "1234")
        p4.wait_for_selector("#mks-chatbox .mks-chat-row", timeout=5000)
        time.sleep(0.4)
        ov2 = p4.evaluate("() => { const b = document.getElementById('mk-modal-body'); const s = document.querySelector('#mk-modal .mk-sheet'); return {doc: document.documentElement.scrollWidth - document.documentElement.clientWidth, body: b.scrollWidth - b.clientWidth, sheet: s.scrollWidth - s.clientWidth}; }")
        check("C3 360 내 매물 관리(채팅 목록 포함) 가로 넘침 0", ov2["doc"] == 0 and ov2["body"] <= 0 and ov2["sheet"] <= 0, json.dumps(ov2))
        p4.screenshot(path=shot("360-02-seller-chat-list.png"))
        ctx3.close()

        # ================= D) admin.html 390 =================
        called_room = mock.rooms[rid]
        other_room = mock.rooms[rid2]
        exp_admin_unread = mock.unread(called_room, "manager")
        exp_other_unread = mock.unread(other_room, "manager")
        total_admin_unread = exp_admin_unread + exp_other_unread
        check("D0 호출된 방 1 · 미호출 방 1(안 읽음 포함) — 배지 분리 확인용 데이터",
              exp_admin_unread > 0 and exp_other_unread > 0 and total_admin_unread > exp_admin_unread,
              f"called={exp_admin_unread} other={exp_other_unread}")
        ctx4 = new_mobile(browser, 390, 844)
        ctx4.route("**/*", make_route(mock, base))
        ctx4.route_web_socket(f"wss://{SB_HOST}/**", lambda ws: WS_CONNS.append(ws))
        ctx4.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','test-admin-key');localStorage.setItem('beo_market_admin_key','test-admin-key');}catch(e){}")
        pa = ctx4.new_page()
        pa.on("pageerror", lambda e: errs.append("PAGEERR-admin: " + str(e)))
        pa.on("console", lambda m: errs.append(m.text) if m.type == "error" and "net::ERR" not in m.text and "Failed to load resource" not in m.text else None)
        pa.on("dialog", lambda d: d.accept())
        pa.goto(base + "admin.html", wait_until="load")
        time.sleep(1.0)
        pa.click('[data-nav="market"]')
        time.sleep(0.4)
        tab_txt = pa.inner_text('[data-mktab="chat"]')
        check("D1 admin '중개 채팅' 탭 숫자·안 읽음 = 호출된 방 기준",
              "중개 채팅 1" in tab_txt and f"안 읽음 {exp_admin_unread}" in tab_txt and f"안 읽음 {total_admin_unread}" not in tab_txt,
              f"{tab_txt} (called unread {exp_admin_unread}, total {total_admin_unread})")
        badge_el = pa.locator("#badge-market")
        badge_txt = badge_el.inner_text().strip() if badge_el.count() and badge_el.is_visible() else "0"
        check("D1b 하단 메뉴 '중고마켓' 배지 = 호출된 방 안 읽음만(미호출 방 안 읽음 제외)",
              int(badge_txt) == exp_admin_unread, f"badge={badge_txt} expected={exp_admin_unread}")
        pa.click('[data-mktab="chat"]')
        time.sleep(0.5)
        body_txt = pa.inner_text("#app")
        check("D2 기본 화면 = 호출된 방만 — 호출된 방 카드(연락처 원문) 보이고 미호출 방은 숨김",
              "드림디자인" in body_txt and "부스찾아요" in body_txt and "010-5555-6666" in body_txt and "010-1234-5678" in body_txt
              and "판매자A" in body_txt and "조용한청년들" not in body_txt and "둘째손님" not in body_txt,
              body_txt.replace("\n", " | ")[:240])
        check("D2b '호출된 방' 필터 활성 + '전체 1:1 보기 (신고·분쟁 확인용)' 보조 토글",
              pa.locator('[data-chatfilter="called"][aria-pressed="true"]').count() == 1
              and pa.locator('[data-chatfilter="all"][aria-pressed="false"]').count() == 1
              and "전체 1:1 보기 (신고·분쟁 확인용)" in body_txt and "호출된 방 1" in body_txt,
              body_txt.replace("\n", " | ")[:160])
        fbtn_h = pa.evaluate("Array.from(document.querySelectorAll('[data-chatfilter]')).map(b => Math.round(b.getBoundingClientRect().height))")
        check("D2c 필터 버튼 터치 44px 이상", len(fbtn_h) == 2 and all(h >= 44 for h in fbtn_h), str(fbtn_h))
        check("D3 새 메시지 배지(호출된 방 안 읽음) · 호출 배지 · 요청 역할 표기",
              pa.locator(".mk-chat-new").count() == 1 and f"새 메시지 {exp_admin_unread}" in body_txt
              and "베오방음 호출됨" in body_txt and "판매자 요청" in body_txt, body_txt.replace("\n", " | ")[:200])
        pa.screenshot(path=shot("390-12-admin-chat-called-filter.png"))

        # 보조 토글: 전체 1:1 보기
        pa.click('[data-chatfilter="all"]')
        time.sleep(0.5)
        all_txt = pa.inner_text("#app")
        check("D3b '전체 1:1 보기' 토글 → 미호출 1:1 방까지 표시(호출 안 됨 배지)",
              "조용한청년들" in all_txt and "둘째손님" in all_txt and "호출 안 됨 · 1:1 대화" in all_txt
              and pa.locator('[data-chatfilter="all"][aria-pressed="true"]').count() == 1,
              all_txt.replace("\n", " | ")[:240])
        check("D3c 미호출 방에는 '새 메시지' 배지 없음 — 배지는 호출된 방만", pa.locator(".mk-chat-new").count() == 1, str(pa.locator(".mk-chat-new").count()))
        pa.screenshot(path=shot("390-13-admin-chat-all-toggle.png"))

        # 미호출 방 입장 → 1줄 안내
        pa.click(f'[data-chatopen="{rid2}"]')
        pa.wait_for_selector("#adm-chat:not([hidden])", timeout=5000)
        pa.wait_for_function("document.querySelectorAll('#admc-list .mkc-row').length >= 2", timeout=5000)
        time.sleep(0.4)
        note_vis = pa.evaluate("() => { const n = document.getElementById('admc-callnote'); return {hidden: n.hidden, text: n.textContent.trim(), h: Math.round(n.getBoundingClientRect().height)}; }")
        check("D4 미호출 방 입장 시 1줄 안내 — '호출되지 않은 방입니다 · 분쟁/신고 확인 시에만 참여'",
              note_vis["hidden"] is False and note_vis["text"] == "호출되지 않은 방입니다 · 분쟁/신고 확인 시에만 참여" and note_vis["h"] > 0,
              json.dumps(note_vis, ensure_ascii=False))
        pa.screenshot(path=shot("390-14-admin-noncalled-room.png"))
        pa.click("#admc-close")
        time.sleep(0.6)
        pa.click('[data-chatfilter="called"]')
        time.sleep(0.5)
        check("D4b 미호출 방 확인 후 기본(호출된 방) 필터로 복귀",
              pa.locator('[data-chatfilter="called"][aria-pressed="true"]').count() == 1 and "조용한청년들" not in pa.inner_text("#app"))

        pa.click(f'[data-chatopen="{rid}"]')
        pa.wait_for_selector("#adm-chat:not([hidden])", timeout=5000)
        pa.wait_for_function("document.querySelectorAll('#admc-list .mkc-row').length >= 5", timeout=5000)
        time.sleep(0.4)
        note_called = pa.evaluate("() => document.getElementById('admc-callnote').hidden")
        check("D4c 호출된 방은 미호출 안내 숨김", note_called is True, str(note_called))
        contacts = pa.inner_text("#admc-contacts")
        check("D5 채팅방 상단 구매자·판매자 연락처 원문 + tel 링크",
              "010-5555-6666" in contacts and "010-1234-5678" in contacts and pa.locator('#admc-contacts a[href^="tel:"]').count() == 2, contacts)
        ab = bubble_info(pa, "#admc-list")
        sysb = [x for x in ab if "b-system" in x["cls"]]
        check("D5b 관리자 화면에 시스템 안내 말풍선 1건(내 메시지 아님)",
              len(sysb) == 1 and "베오방음 매니저에게 이전설치·중개 도움을 요청했습니다." in sysb[0]["text"] and "is-mine" not in sysb[0]["cls"], str(sysb))
        buyer_b = [x for x in ab if "b-buyer" in x["cls"]][0]
        adm_masks = pa.evaluate("Array.from(document.querySelectorAll('#admc-list .mkc-adm-mask')).map(e => e.textContent)")
        check("D6 관리자에겐 원문 말풍선 + 상대 화면 가림본 표시",
              "010-9876-5432" in buyer_b["text"] and buyer_b["mask"] == "가림 있음"
              and len(adm_masks) >= 1 and any("[연락처 비공개]" in t and "010-9876-5432" not in t for t in adm_masks),
              str(buyer_b) + " | " + str(adm_masks[:2]))
        check("D7 채팅방 미니 바 · 매물 요약", "드림디자인" in pa.inner_text("#admc-l-title") and ("140만" in pa.inner_text("#admc-l-meta") or "1,400,000" in pa.inner_text("#admc-l-meta")), pa.inner_text("#admc-l-meta"))

        # 템플릿 삽입
        pa.click("#admc-tpl")
        time.sleep(0.3)
        tpl_val = pa.input_value("#admc-input")
        check("D8 '이전설치 견적 안내' 원탭 템플릿 삽입", "베오방음 매니저" in tpl_val and "relocation.html" in tpl_val and "quote.html" in tpl_val, tpl_val[:80])
        check("D9 템플릿에 금액 없음", not re.search(r"\d+만\s*원|\d{2,3},\d{3}원", tpl_val), tpl_val[:80])
        pa.screenshot(path=shot("390-15-admin-chat-template.png"))

        # 매니저 발송 (실시간으로 구매자 화면에도)
        n_mgr_before = sum(1 for m in mock.messages if m["sender_role"] == "manager")
        pa.click("#admc-send")
        pa.wait_for_function("Array.from(document.querySelectorAll('#admc-list .mkc-row.is-mine .mkc-tx')).some(e => e.textContent.indexOf('relocation.html') >= 0)", timeout=4000)
        time.sleep(0.4)
        check("D10 베오방음 매니저 이름으로 발송", sum(1 for m in mock.messages if m["sender_role"] == "manager") == n_mgr_before + 1 and mock.messages[-1]["sender_name"] == "베오방음 매니저", str(mock.messages[-1])[:160])
        check("D11 매니저 메시지는 마스킹하지 않음(공식 안내)", mock.messages[-1]["masked"] is False and "relocation.html" in mock.messages[-1]["masked_body"])
        pa.screenshot(path=shot("390-16-admin-chat-sent.png"))

        ov3 = pa.evaluate("() => { const l = document.getElementById('admc-list'); const p = document.querySelector('#adm-chat .mkc-panel'); return {doc: document.documentElement.scrollWidth - document.documentElement.clientWidth, list: l.scrollWidth - l.clientWidth, panel: p.scrollWidth - p.clientWidth}; }")
        check("D12 390 admin 채팅방 가로 넘침 0", ov3["doc"] == 0 and ov3["list"] <= 0 and ov3["panel"] <= 0, json.dumps(ov3))
        smalla = pa.evaluate("""() => { const out = []; document.querySelectorAll('#adm-chat button, #adm-chat a, #adm-chat textarea').forEach(el => { const r = el.getBoundingClientRect(); if (r.width === 0 || r.height === 0) return; if (r.height < 44) out.push({id: el.id || el.className, h: Math.round(r.height)}); }); return out; }""")
        check("D13 390 admin 채팅방 터치 44px 이상", len(smalla) == 0, json.dumps(smalla, ensure_ascii=False))

        pa.click("#admc-close")
        time.sleep(0.6)
        check("D14 호출된 방을 열었으니 admin 목록의 안 읽음 0 · 배지 0",
              pa.locator(".mk-chat-new").count() == 0 and "안 읽음" not in pa.inner_text('[data-mktab="chat"]'), pa.inner_text('[data-mktab="chat"]'))
        pa.screenshot(path=shot("390-17-admin-chat-tab-read.png"))
        ctx4.close()

        # ================= E) 폴백 — 09-market-chat.sql 미적용 =================
        mock2 = Mock()
        mock2.reset(chat_down=True)
        ctx5 = new_mobile(browser, 390, 844)
        ctx5.route("**/*", make_route(mock2, base))
        ctx5.route_web_socket(f"wss://{SB_HOST}/**", lambda ws: WS_CONNS.append(ws))
        p5 = ctx5.new_page()
        e5 = []
        p5.on("pageerror", lambda e: e5.append("PAGEERR-fallback: " + str(e)))
        p5.on("console", lambda m: e5.append(m.text) if m.type == "error" and "net::ERR" not in m.text and "Failed to load resource" not in m.text else None)
        p5.goto(base + "index.html#used", wait_until="load")
        p5.wait_for_selector(".mk-card", timeout=10000)
        time.sleep(0.4)
        check("E1 미적용 DB 에서도 기존 매물 목록 정상(카드 4장)", p5.locator(".mk-card").count() == 4, str(p5.locator(".mk-card").count()))
        p5.click(".mk-card-btn")
        p5.wait_for_selector("#mk-modal.is-open")
        time.sleep(0.3)
        p5.click("#mk-chat-open")
        p5.wait_for_selector("#cs-form")
        p5.fill("#cs-name", "테스트")
        p5.fill("#cs-contact", "01012345678")
        p5.fill("#cs-body", "문의합니다")
        p5.check("#cs-agree")
        p5.click("#cs-submit")
        p5.wait_for_function("document.getElementById('cs-msg').textContent.length > 0", timeout=5000)
        msg_txt = p5.inner_text("#cs-msg")
        check("E2 채팅 SQL 미적용 — '준비 중' 안내로 막힘(오류 화면 없음)", "채팅 문의를 준비 중입니다" in msg_txt, msg_txt)
        p5.screenshot(path=shot("390-16-fallback-chat-not-ready.png"))
        p5.click("#mk-modal-x")
        time.sleep(0.4)
        p5.click("#mk-mine")
        p5.wait_for_selector("#mk-auth-phone")
        p5.fill("#mk-auth-phone", "01012345678")
        p5.click("#mk-auth-next")
        p5.wait_for_selector("#mk-auth-pin")
        p5.fill("#mk-auth-pin", "1234")
        p5.wait_for_selector("#mk-modal-body .myl", timeout=5000)
        time.sleep(0.5)
        check("E3 미적용 DB — 내 매물 관리 정상 + 채팅 영역은 숨김", p5.locator("#mk-modal-body .myl").count() == 3 and p5.inner_text("#mks-chatbox").strip() == "", p5.inner_text("#mks-chatbox")[:60])
        check("E4 폴백 흐름 콘솔/페이지 오류 0", len(e5) == 0, str(e5[:3]))
        p5.close()

        ctx6 = new_mobile(browser, 390, 844)
        ctx6.route("**/*", make_route(mock2, base))
        ctx6.route_web_socket(f"wss://{SB_HOST}/**", lambda ws: WS_CONNS.append(ws))
        ctx6.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','test-admin-key');localStorage.setItem('beo_market_admin_key','test-admin-key');}catch(e){}")
        pa2 = ctx6.new_page()
        e6 = []
        pa2.on("pageerror", lambda e: e6.append(str(e)))
        pa2.goto(base + "admin.html", wait_until="load")
        time.sleep(1.0)
        pa2.click('[data-nav="market"]')
        time.sleep(0.4)
        pa2.click('[data-mktab="chat"]')
        time.sleep(0.4)
        fb_txt = pa2.inner_text("#app")
        check("E5 admin 미적용 DB — 중개 채팅 탭은 안내만, 다른 탭 정상", "아직 준비되지 않았습니다" in fb_txt and "검수 대기" in pa2.inner_text("#app"), fb_txt.replace("\n", " | ")[:120])
        pa2.click('[data-mktab="all"]')
        time.sleep(0.4)
        check("E6 admin 미적용 DB — 전체 매물 탭 정상(4건)", pa2.locator(".qsheet").count() == 4, str(pa2.locator(".qsheet").count()))
        pa2.screenshot(path=shot("390-17-admin-fallback.png"))
        check("E7 admin 폴백 흐름 오류 0", len(e6) == 0, str(e6[:2]))
        ctx5.close()
        ctx6.close()

        browser.close()

    # 전체 콘솔 오류 점검
    check("Z1 전체 흐름 콘솔·페이지 오류 0", len(errs) == 0, str(errs[:5]))

    print("\n==== RESULT ====")
    print(f"PASS {len(PASS)} · FAIL {len(FAIL)}")
    for f in FAIL:
        print("  FAIL:", f)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())

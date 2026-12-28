#!/usr/bin/env python3
"""중고 매물 판매자 본인 관리(B안) 검수 — 2026-12-27.

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다.
Supabase 는 전부 모의(route 가로채기) — 운영 DB 쓰기 0 · 외부 요청 0.

  A) 390×844 — 매물 목록 상태 뱃지 · 가격 인하 취소선 · 끌올 · 미갱신 표시
  B) 390×844 — '내 매물 관리' 바텀시트(휴대폰 번호 → 4자리 PIN 4칸 도트 · 자동 제출)
                 · 오입력 shake + 남은 시도 · 5회 잠금 카운트다운 · 비번 미설정 안내
  C) 390×844 — 인증 후 원탭 세그먼트(판매중/예약중/거래완료 · 낙관적 반영 · 실패 롤백)
                 · 가격·설명 인라인 편집(콤마·취소선) · 끌올 · 2단계 내리기 · 새 비번 설정
  D) 390×844 — 등록 폼 4자리 비밀번호(숫자 표시) · 등록 완료 관리 링크 + 링크 복사
  E) 390×844 — 관리 링크(#manage=토큰) 진입 · 바텀시트 스와이프 닫기
  F) 360×800 — 목록·내 매물 시트 가로 넘침 0 · 터치 영역 44px 이상
  G) 390×844 — admin.html 중고 매물 탭: 확인 필요 배지 · 비번 초기화 → 새 관리 링크 배너

사용:
    LD_LIBRARY_PATH=/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
      python3 scripts/verify-used-market-self-manage-20261227.py --shots /workspace/shots/used-market-self-manage-20261227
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
PORT = int(os.environ.get("BEO_MK_TEST_PORT", "8897"))
SHOTS_DEFAULT = os.path.join(os.path.dirname(ROOT), "shots", "used-market-self-manage-20261227")
SB_HOST = "jbqilpvxdzizumjvzgvm.supabase.co"
TOKEN = "a" * 32

PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print(f"PASS  {name}" + (f"  — {detail}" if detail else ""))
    else:
        FAIL.append(name)
        print(f"FAIL  {name}" + (f"  — {detail}" if detail else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc)


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S+00:00")


def ago(**kw):
    return iso(utcnow() - datetime.timedelta(**kw))


ID1 = "11111111-1111-4111-8111-111111111111"
ID2 = "22222222-2222-4222-8222-222222222222"
ID3 = "33333333-3333-4333-8333-333333333333"
ID4 = "44444444-4444-4444-8444-444444444444"
PHONE = "01012345678"
PHONE_NOPIN = "01022223333"


class Mock:
    """운영 DB 대신 쓰는 모의 Supabase 상태 (모두 메모리)."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.listings = [
            {"id": ID1, "title": "드림디자인 23.31 LS 방음부스 약 2평 · 에어컨 선택", "brand": "드림디자인",
             "width_mm": 2304, "depth_mm": 3100, "height_mm": 2130, "region": "서울", "region_detail": "강남구",
             "floor_info": "3층", "elevator": False, "price": 1400000,
             "description": "2025년 4월 설치한 드림디자인 라이트싱글 확장형입니다. 이사로 판매합니다.",
             "photos": ["assets/studio-best-700.webp"], "status": "active",
             "created_at": ago(days=3, hours=1), "previous_price": 1500000, "price_changed_at": ago(hours=3),
             "last_bumped_at": ago(hours=2), "last_refreshed_at": ago(hours=2), "updated_at": ago(hours=2),
             "pin_set": True, "has_token": True, "failed_attempts": 0, "locked_until": None},
            {"id": ID2, "title": "조용한청년들 싱글 부스 (시창·조명)", "brand": "조용한청년들",
             "width_mm": 1200, "depth_mm": 1200, "height_mm": 2100, "region": "경기", "region_detail": "성남시 분당구",
             "floor_info": "2층", "elevator": True, "price": 800000,
             "description": "깨끗하게 사용한 싱글 부스입니다. 시창과 조명이 있습니다.",
             "photos": ["assets/studio-best-700.webp"], "status": "reserved",
             "created_at": ago(days=5), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=1), "updated_at": ago(days=1),
             "pin_set": True, "has_token": False, "failed_attempts": 0, "locked_until": None},
            {"id": ID3, "title": "베오방음 미니 부스", "brand": "베오방음",
             "width_mm": 1000, "depth_mm": 1000, "height_mm": 2000, "region": "인천", "region_detail": "연수구",
             "floor_info": "1층", "elevator": False, "price": 950000,
             "description": "미니 부스입니다.", "photos": [], "status": "sold",
             "created_at": ago(days=10), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=9), "updated_at": ago(days=9),
             "pin_set": True, "has_token": False, "failed_attempts": 0, "locked_until": None},
            {"id": ID4, "title": "탐소리큐브 1인 부스 (오래된 매물)", "brand": "탐소리큐브",
             "width_mm": 1000, "depth_mm": 1000, "height_mm": 2100, "region": "부산", "region_detail": "해운대구",
             "floor_info": "4층", "elevator": True, "price": 700000,
             "description": "오래전에 올린 매물입니다.", "photos": ["assets/studio-best-700.webp"], "status": "active",
             "created_at": ago(days=21), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=20), "updated_at": ago(days=20),
             "pin_set": False, "has_token": False, "failed_attempts": 0, "locked_until": None},
        ]
        self.fails = {}
        self.locked = {}
        self.force_fail = False
        self.calls = []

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

    def seller_view(self, phone):
        out = []
        for l in self.listings:
            if l["id"] == ID4:   # 다른 번호·비번 미설정 매물은 이 판매자 소유가 아니다
                continue
            d = self.public(l)
            d["pin_set"] = l.get("pin_set", True)
            d["has_token"] = l.get("has_token", False)
            d["failed_attempts"] = l.get("failed_attempts", 0)
            d["locked_until"] = l.get("locked_until")
            b = l.get("last_bumped_at")
            d["bump_ready_at"] = (iso(datetime.datetime.fromisoformat(b.replace("+00:00", "+00:00")) +
                                      datetime.timedelta(hours=24)) if b else None)
            out.append(d)
        return out

    def rpc(self, name, body):
        self.calls.append(name)
        if name == "market_listings_v2":
            return [self.public(l) for l in self.listings if l["status"] in ("active", "reserved", "sold")]
        if name == "market_listings":
            return [self.public(l) for l in self.listings if l["status"] in ("active", "reserved", "sold")]
        if name == "market_seller_auth":
            phone = "".join(ch for ch in str(body.get("p_phone") or "") if ch.isdigit())
            pin = str(body.get("p_pin") or "")
            now = utcnow()
            if self.locked.get(phone) and self.locked[phone] > now:
                until = self.locked[phone]
                return {"ok": False, "error": "locked", "locked": True, "remaining": 0,
                        "locked_until": iso(until), "retry_after": int((until - now).total_seconds())}
            if phone == PHONE_NOPIN:
                return {"ok": False, "error": "no_pin"}
            if phone != PHONE:
                n = self.fails.get(phone, 0) + 1
                self.fails[phone] = n
                if n >= 5:
                    self.locked[phone] = now + datetime.timedelta(minutes=15)
                    self.fails[phone] = 0
                    return {"ok": False, "error": "locked", "locked": True, "remaining": 0,
                            "locked_until": iso(self.locked[phone]), "retry_after": 900}
                return {"ok": False, "error": "invalid", "locked": False, "remaining": 5 - n}
            if pin != "1234":
                n = self.fails.get(phone, 0) + 1
                if n >= 5:
                    self.locked[phone] = now + datetime.timedelta(minutes=15)
                    self.fails[phone] = 0
                    return {"ok": False, "error": "locked", "locked": True, "remaining": 0,
                            "locked_until": iso(self.locked[phone]), "retry_after": 900}
                self.fails[phone] = n
                return {"ok": False, "error": "invalid", "locked": False, "remaining": 5 - n}
            self.fails[phone] = 0
            return {"ok": True, "via": "pin", "listings": self.seller_view(PHONE)}
        if name == "market_seller_token_auth":
            tok = str(body.get("p_token") or "")
            if tok == TOKEN:
                return {"ok": True, "via": "token", "listings": self.seller_view(PHONE)}
            return {"ok": False, "error": "invalid"}
        if name == "market_seller_update":
            if self.force_fail:
                return {"ok": False, "error": "server"}
            l = self.by_id(body.get("p_id"))
            if not l:
                return {"ok": False, "error": "not_found"}
            act = body.get("p_action")
            p = body.get("p_payload") or {}
            now = utcnow()
            if act == "status":
                l["status"] = p.get("status")
                if p.get("status") in ("active", "reserved"):
                    l["last_refreshed_at"] = iso(now)
                return {"ok": True, "status": p.get("status")}
            if act == "edit":
                old = l["price"]
                new = int(p.get("price") or 0)
                if new < old and old > 0:
                    l["previous_price"] = old
                    l["price_changed_at"] = iso(now)
                elif new > old:
                    l["previous_price"] = None
                    l["price_changed_at"] = None
                l["price"] = new
                l["description"] = p.get("description") or ""
                return {"ok": True, "price": new, "previous_price": l.get("previous_price"),
                        "description": l["description"]}
            if act == "bump":
                ready = l.get("last_bumped_at")
                if ready and (datetime.datetime.fromisoformat(ready) + datetime.timedelta(hours=24)) > now:
                    r = datetime.datetime.fromisoformat(ready) + datetime.timedelta(hours=24)
                    return {"ok": False, "error": "cooldown", "ready_at": iso(r),
                            "retry_after": int((r - now).total_seconds())}
                l["last_bumped_at"] = iso(now)
                return {"ok": True, "last_bumped_at": iso(now),
                        "ready_at": iso(now + datetime.timedelta(hours=24))}
            if act == "touch":
                l["last_refreshed_at"] = iso(now)
                return {"ok": True, "last_refreshed_at": iso(now)}
            if act == "set_pin":
                l["pin_set"] = True
                return {"ok": True}
            return {"ok": False, "error": "bad_action"}
        if name == "market_create_listing_v2":
            return {"ok": True, "id": str(uuid.uuid4()), "manage_token": "b" * 32}
        if name == "market_admin":
            act = body.get("p_action")
            if act == "list":
                return {"ok": True, "listings": [
                    {"id": l["id"], "title": l["title"], "brand": l["brand"], "price": l["price"],
                     "region": l["region"], "status": l["status"], "seller_name": "판매자A",
                     "seller_phone": "010-0000-0000", "width_mm": l["width_mm"], "depth_mm": l["depth_mm"],
                     "height_mm": l["height_mm"], "photos": l["photos"], "description": l["description"],
                     "created_at": l["created_at"]}
                    for l in self.listings], "inquiries": []}
            return {"ok": True}
        if name == "market_admin_v2":
            if body.get("p_action") == "state":
                return {"ok": True, "listings": [
                    {"id": l["id"], "pin_set": l.get("pin_set", True), "has_token": l.get("has_token", False),
                     "failed_attempts": 2 if l["id"] == ID4 else 0, "locked_until": None,
                     "last_bumped_at": l.get("last_bumped_at"), "last_refreshed_at": l.get("last_refreshed_at"),
                     "previous_price": l.get("previous_price"), "price_changed_at": l.get("price_changed_at"),
                     "updated_at": l.get("updated_at")} for l in self.listings]}
            if body.get("p_action") == "reset_pin":
                l = self.by_id((body.get("p_payload") or {}).get("id"))
                if l:
                    l["pin_set"] = False
                    l["has_token"] = True
                return {"ok": True, "id": (body.get("p_payload") or {}).get("id"),
                        "manage_token": "c" * 32, "pin_set": False}
            return {"ok": True}
        if name == "relocation_admin":
            return {"ok": True, "quotes": []}
        if name == "price_admin":
            return {"ok": True}
        return {"ok": True}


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
                if mock.force_fail and name == "market_seller_update":
                    time.sleep(0.35)
                    return route.fulfill(status=200, content_type="application/json",
                                         body=json.dumps({"ok": False, "error": "server"}))
                return route.fulfill(status=200, content_type="application/json",
                                     body=json.dumps(mock.rpc(name, body)))
            return route.fulfill(status=200, content_type="application/json", body="{}")
        if url.startswith(base):
            return route.continue_()
        return route.abort()
    return handler


def new_mobile(browser, w, h):
    return browser.new_context(viewport={"width": w, "height": h}, is_mobile=True, has_touch=True)


def clear_toast(pg):
    try:
        pg.evaluate("() => { const t = document.getElementById('mk-toast'); if (t) t.classList.remove('is-show'); }")
    except Exception:
        pass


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
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])

        # ================= A~E) 390×844 =================
        ctx = new_mobile(browser, 390, 844)
        ctx.route("**/*", make_route(mock, base))
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "net::ERR" not in m.text else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERR: " + str(e)))

        pg.goto(base + "index.html#used", wait_until="load")
        pg.wait_for_selector(".mk-card", timeout=8000)
        time.sleep(0.5)
        pg.locator("#mk-market").scroll_into_view_if_needed()
        time.sleep(0.9)

        # --- A) 목록 상태 뱃지 ---
        badges = pg.eval_on_selector_all(".mk-card .mk-badge", "els => els.map(e => e.textContent.trim())")
        check("A1 상태 뱃지 4장(판매중·예약중·거래완료·판매중)", badges.count("판매중") == 2 and "예약중" in badges and "거래완료" in badges, str(badges))
        bcls = pg.eval_on_selector_all(".mk-card .mk-badge", "els => els.map(e => e.className)")
        check("A2 뱃지 클래스 active/reserved/sold", any("active" in c for c in bcls) and any("reserved" in c for c in bcls) and any("sold" in c for c in bcls), str(bcls[:4]))
        first_card = pg.inner_text(".mk-card")
        check("A3 가격 인하 취소선(이전가 150만원 + 140만원)", "150만원" in first_card and "140만원" in first_card and pg.locator(".mk-card .mk-prev").count() == 1, first_card.replace("\n", " | ")[:120])
        check("A4 끌올 표시(↑ 끌올)", pg.locator(".mk-bump").count() == 1, str(pg.locator(".mk-bump").count()))
        stale_txt = pg.eval_on_selector_all(".mk-when", "els => els.map(e => e.textContent.trim())")
        check("A5 갱신 시점 표시(방금/시간 전/일 전/14일 이상 미갱신)", any("14일 이상 미갱신" in t for t in stale_txt) and any("시간 전" in t or "방금" in t for t in stale_txt), str(stale_txt))
        check("A6 390 가로 넘침 0", pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        pg.screenshot(path=shot("390-01-list-badges.png"))
        pg.evaluate("window.scrollBy(0, 520)")
        time.sleep(0.8)
        pg.screenshot(path=shot("390-01b-list-more.png"))
        pg.evaluate("window.scrollTo(0, 0)")
        time.sleep(0.3)

        # 상세 모달(공유 버튼·가격 인하 안내)
        pg.click(".mk-card-btn")
        pg.wait_for_selector("#mk-modal.is-open")
        time.sleep(0.4)
        dtxt = pg.inner_text("#mk-modal-body")
        check("A7 상세 모달 — 가격 인하 안내·최근 갱신·공유 버튼", "가격 인하" in dtxt and "최근 갱신" in dtxt and pg.locator("#mk-share-detail").count() == 1)
        pg.screenshot(path=shot("390-02-detail-share.png"))
        pg.click("#mk-modal-x")
        time.sleep(0.45)

        # --- B) 내 매물 관리 — 휴대폰 → PIN ---
        pg.click("#mk-mine")
        pg.wait_for_selector("#mk-auth-phone")
        time.sleep(0.5)
        sheet = pg.eval_on_selector("#mk-modal .mk-sheet", "el => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); return {bottom: Math.round(r.bottom), h: Math.round(r.height), vh: window.innerHeight, radius: cs.borderTopLeftRadius, tf: cs.transform}; }")
        check("B1 390 바텀시트(하단 정렬·상단 둥근 모서리·화면 아래 붙음)", abs(sheet["bottom"] - sheet["vh"]) <= 1 and sheet["radius"].startswith("22px"), json.dumps(sheet))
        check("B2 시트 숫자 키패드 inputmode·one-time-code 설정", pg.get_attribute("#mk-auth-phone", "inputmode") == "numeric")
        pg.screenshot(path=shot("390-03-phone-sheet.png"))
        pg.fill("#mk-auth-phone", "01012345678")
        check("B3 휴대폰 번호 자동 하이픈", pg.input_value("#mk-auth-phone") == "010-1234-5678", pg.input_value("#mk-auth-phone"))
        pg.click("#mk-auth-next")
        pg.wait_for_selector("#mk-auth-pin")
        time.sleep(0.45)
        pin_attrs = pg.evaluate("() => { const el = document.getElementById('mk-auth-pin'); return {im: el.getAttribute('inputmode'), otc: el.getAttribute('autocomplete'), max: el.getAttribute('maxlength'), dots: document.querySelectorAll('#mk-modal-body .pin-dots i').length}; }")
        check("B4 PIN 4칸 도트 + inputmode=numeric + autocomplete=one-time-code", pin_attrs["im"] == "numeric" and pin_attrs["otc"] == "one-time-code" and pin_attrs["max"] == "4" and pin_attrs["dots"] == 4, json.dumps(pin_attrs))
        # 자동 포커스 이동(4칸 채우면 on) + 부분 입력
        pg.fill("#mk-auth-pin", "12")
        on2 = pg.eval_on_selector_all("#mk-modal-body .pin-dots i", "els => els.map(e => e.classList.contains('on'))")
        check("B5 2자리 입력 → 앞 2칸 도트 채움", on2 == [True, True, False, False], str(on2))
        pg.screenshot(path=shot("390-04-pin-dots-2.png"))

        # 오입력 → shake + 균일 문구 + 남은 시도
        pg.fill("#mk-auth-pin", "0000")
        pg.wait_for_function("document.getElementById('mk-pin-msg').textContent.length > 0", timeout=4000)
        time.sleep(0.15)
        m_txt = pg.inner_text("#mk-pin-msg")
        t_txt = pg.inner_text("#mk-pin-tries")
        shake = pg.evaluate("() => { const w = document.querySelector('#mk-modal-body .pin'); return {cls: w.className, anim: getComputedStyle(w).animationName}; }")
        check("B6 오입력 — 문구 통일 '휴대폰 번호 또는 비밀번호를 확인해 주세요.'", m_txt.strip() == "휴대폰 번호 또는 비밀번호를 확인해 주세요.", m_txt)
        check("B7 오입력 — 남은 시도 표시", "남은 시도 4회" in t_txt, t_txt)
        check("B8 오입력 — shake 애니메이션", "is-shake" in shake["cls"], str(shake))
        check("B9 오입력 — 입력창 초기화·다시 입력 가능", pg.input_value("#mk-auth-pin") == "" and not pg.is_disabled("#mk-auth-pin"))
        pg.screenshot(path=shot("390-05-pin-wrong-shake.png"))

        # 정상 PIN → 4자리 입력 시 자동 제출
        pg.fill("#mk-auth-pin", "1234")
        pg.wait_for_selector("#mk-modal-body .myl", timeout=5000)
        time.sleep(0.5)
        check("B10 4자리 입력 → 자동 제출 → 내 매물 목록", pg.locator("#mk-modal-body .myl").count() == 3, str(pg.locator("#mk-modal-body .myl").count()))
        check("B11 세션 PIN 은 저장소에 저장하지 않음", pg.evaluate("JSON.stringify(localStorage).indexOf('1234') < 0 && JSON.stringify(sessionStorage).indexOf('1234') < 0"))
        pg.screenshot(path=shot("390-06-my-listings.png"))

        # --- C) 원탭 세그먼트 · 편집 · 끌올 · 숨김 ---
        seg = pg.locator(f'.seg[data-seg-id="{ID1}"]')
        check("C1 세그먼트 3선택(판매중/예약중/거래완료) + 슬라이딩 썸", seg.locator(".seg-btn").count() == 3 and seg.locator(".seg-thumb").count() == 1 and "transform" in pg.evaluate(f"getComputedStyle(document.querySelector('.seg[data-seg-id=\"{ID1}\"] .seg-thumb')).transitionProperty"), pg.evaluate(f"getComputedStyle(document.querySelector('.seg[data-seg-id=\"{ID1}\"] .seg-thumb')).transitionProperty"))
        pg.click(f'.seg[data-seg-id="{ID1}"] [data-seg="reserved"]')
        time.sleep(0.12)
        st_after = pg.get_attribute(f'.seg[data-seg-id="{ID1}"]', "data-status")
        thumb = pg.evaluate(f"document.querySelector('.seg[data-seg-id=\"{ID1}\"] .seg-thumb').style.getPropertyValue('--i')")
        check("C2 원탭 → 즉시 낙관적 반영(예약중 · 썸 이동)", st_after == "reserved" and thumb == "1", f"status={st_after} --i={thumb}")
        time.sleep(0.35)
        check("C3 토스트 피드백", "예약중으로 바꿨어요" in pg.inner_text("#mk-toast"), pg.inner_text("#mk-toast"))
        pg.screenshot(path=shot("390-07-seg-reserved-toast.png"))

        # 실패 시 자동 롤백 — 클릭 직후(동기)의 낙관적 상태를 그 자리에서 읽는다
        mock.force_fail = True
        optimistic = pg.evaluate(f"""() => {{ const b = document.querySelector('.seg[data-seg-id=\"{ID1}\"] [data-seg=\"sold\"]'); b.click(); return document.querySelector('.seg[data-seg-id=\"{ID1}\"]').getAttribute('data-status'); }}""")
        pg.wait_for_function("document.getElementById('mk-toast').textContent.indexOf('변경하지 못했어요') >= 0", timeout=6000)
        time.sleep(0.6)
        rolled = pg.get_attribute(f'.seg[data-seg-id="{ID1}"]', "data-status")
        toast_err = pg.inner_text("#mk-toast")
        mock.force_fail = False
        check("C4 낙관적 반영 후 실패 시 자동 롤백", optimistic == "sold" and rolled == "reserved" and "변경하지 못했어요" in toast_err, f"opt={optimistic} rollback={rolled} toast={toast_err}")

        # 가격 · 설명 인라인 편집 (콤마 자동 · 가격 인하 → 취소선)
        pg.click(f'[data-myl-act="edit"][data-id="{ID1}"]')
        pg.wait_for_selector(f'[data-edit="{ID1}"]:not([hidden])')
        pg.fill(f"#myl-price-{ID1}", "1300000")
        check("C5 가격 입력 자동 콤마", pg.input_value(f"#myl-price-{ID1}") == "1,300,000", pg.input_value(f"#myl-price-{ID1}"))
        pg.fill(f"#myl-desc-{ID1}", "이사로 판매합니다. 에어컨 포함 옵션도 문의 주세요.")
        clear_toast(pg)
        time.sleep(0.2)
        pg.screenshot(path=shot("390-08-inline-edit.png"))
        pg.click(f'[data-myl-act="save-edit"][data-id="{ID1}"]')
        pg.wait_for_function("document.getElementById('mk-toast').textContent.indexOf('가격을 내렸어요') >= 0", timeout=4000)
        time.sleep(0.3)
        card_txt = pg.inner_text(f'[data-myl="{ID1}"]')
        check("C6 가격 인하 저장 → 이전 가격 취소선(.mk-prev) 표시", "1,400,000원" in card_txt and "130만원" in card_txt and pg.locator(f'[data-myl="{ID1}"] .mk-prev').count() == 1, card_txt.replace("\n", " | ")[:120])
        pg.screenshot(path=shot("390-09-price-dropped.png"))

        # 판매중 확인(최신화)
        pg.click(f'[data-myl-act="touch"][data-id="{ID1}"]')
        pg.wait_for_function("document.getElementById('mk-toast').textContent.indexOf('최신화') >= 0", timeout=4000)
        check("C7 판매중 확인(최신화) → 토스트 · 갱신 시각 '방금'", "방금 갱신" in pg.inner_text(f'[data-myl="{ID1}"]'), pg.inner_text(f'[data-myl="{ID1}"]')[:80])
        time.sleep(0.4)

        # 끌올 24h 쿨타임 — 판매중으로 되돌린 ID1 은 2시간 전 끌올 이력 때문에 비활성
        pg.click(f'.seg[data-seg-id="{ID1}"] [data-seg="active"]')
        pg.wait_for_selector(f'[data-myl-act="bump"][data-id="{ID1}"]', timeout=5000)
        time.sleep(0.2)
        b1 = pg.locator(f'[data-myl-act="bump"][data-id="{ID1}"]')
        check("C8 끌올 쿨타임 — 남은 시간 표시 + 비활성", b1.count() == 1 and b1.is_disabled() and "후" in b1.inner_text(), b1.inner_text() if b1.count() else "버튼 없음")
        pg.click(f'.seg[data-seg-id="{ID2}"] [data-seg="active"]')
        pg.wait_for_selector(f'[data-myl-act="bump"][data-id="{ID2}"]', timeout=5000)
        time.sleep(0.2)
        b2 = pg.locator(f'[data-myl-act="bump"][data-id="{ID2}"]')
        check("C9 예약중 → 판매중 전환 후 끌올 버튼 활성", b2.count() == 1 and not b2.is_disabled(), b2.inner_text() if b2.count() else "버튼 없음")
        b2.click()
        pg.wait_for_function("document.getElementById('mk-toast').textContent.indexOf('맨 위로 올렸어요') >= 0", timeout=5000)
        pg.wait_for_function("() => { const b = document.querySelector('[data-myl-act=\"bump\"][data-id=\"22222222-2222-4222-8222-222222222222\"]'); return b && b.disabled; }", timeout=5000)
        b2b = pg.locator(f'[data-myl-act="bump"][data-id="{ID2}"]')
        check("C10 끌올 → 토스트 + 24시간 쿨타임 잠금", b2b.is_disabled() and "24시간" in b2b.inner_text(), b2b.inner_text())
        pg.screenshot(path=shot("390-10-bumped-cooldown.png"))

        # 2단계 인라인 확인 — 글 내리기
        pg.click(f'[data-myl-act="hide"][data-id="{ID3}"]')
        pg.wait_for_selector(f'[data-confirm="{ID3}"]:not([hidden])')
        check("C11 글 내리기 1단계 — 확인 바 표시(아직 숨김 아님)", mock.by_id(ID3)["status"] == "sold" and "정말 내릴까요" in pg.inner_text(f'[data-confirm="{ID3}"]'))
        clear_toast(pg)
        time.sleep(0.2)
        pg.locator(f'[data-confirm="{ID3}"]').scroll_into_view_if_needed()
        time.sleep(0.4)
        pg.screenshot(path=shot("390-11-hide-confirm.png"))
        pg.click(f'[data-myl-act="cancel-hide"][data-id="{ID3}"]')
        time.sleep(0.15)
        check("C12 확인 바 취소 → 변화 없음", mock.by_id(ID3)["status"] == "sold")
        pg.click(f'[data-myl-act="hide"][data-id="{ID3}"]')
        pg.click(f'[data-myl-act="confirm-hide"][data-id="{ID3}"]')
        pg.wait_for_function("document.getElementById('mk-toast').textContent.indexOf('매물을 내렸어요') >= 0", timeout=4000)
        time.sleep(0.3)
        check("C13 내리기 확인 → 상태 hidden(소프트 삭제) · 다시 올리기 버튼", mock.by_id(ID3)["status"] == "hidden" and pg.locator(f'[data-myl-act="restore"][data-id="{ID3}"]').count() == 1 and "숨김" in pg.inner_text(f'[data-myl="{ID3}"]'))
        pg.screenshot(path=shot("390-12-hidden-card.png"))

        # --- D) 등록 폼 PIN 4칸(숫자 표시) + 완료 관리 링크 ---
        pg.click("#mk-modal-x")
        time.sleep(0.5)
        pg.click("#mk-register")
        pg.wait_for_selector("#rg-form")
        time.sleep(0.5)
        pg.fill("#rg-title", "테스트 중고 부스 (비공개 저장)")
        pg.fill("#rg-name", "테스트")
        pg.fill("#rg-contact", "010-0000-0000")
        pg.locator("#rg-pin").scroll_into_view_if_needed()
        pg.fill("#rg-pin", "4321")
        time.sleep(0.2)
        shown = pg.eval_on_selector_all("#rg-form .pin-dots i b", "els => els.map(e => e.textContent)")
        on = pg.eval_on_selector_all("#rg-form .pin-dots i", "els => els.map(e => e.classList.contains('on'))")
        check("D1 등록 폼 4칸 PIN — 숫자 표시 · 4칸 채움", shown == ["4", "3", "2", "1"] and all(on), f"{shown} {on}")
        pg.screenshot(path=shot("390-13-register-pin.png"))
        pg.locator("#rg-agree").scroll_into_view_if_needed()
        pg.check("#rg-agree")
        pg.click("#rg-submit")
        pg.wait_for_selector("#rg-manage-link", timeout=6000)
        time.sleep(0.4)
        link = pg.input_value("#rg-manage-link")
        check("D2 등록 완료 — 관리 링크(#manage=토큰) 1회 표시", link.startswith("http") and "#manage=" + "b" * 32 in link, link[:80])
        done_txt = pg.inner_text("#mk-modal-body")
        check("D3 완료 화면 안내(1회 표시 · 나에게 보내기 · 비번 표시)", "한 번만" in done_txt and "나에게 보내기" in done_txt and "4321" in done_txt)
        pg.click("#rg-copy-link")
        time.sleep(0.2)
        check("D4 링크 복사 → 버튼 '복사됨 ✓' + 토스트", "복사됨" in pg.inner_text("#rg-copy-link"), pg.inner_text("#rg-copy-link"))
        clear_toast(pg)
        time.sleep(0.25)
        pg.screenshot(path=shot("390-14-register-done-link.png"))
        pg.click("#mk-modal-x")
        time.sleep(0.5)

        # --- E) 관리 링크(#manage=토큰) 진입 · 스와이프 닫기 ---
        pg.goto(base + "index.html#manage=" + TOKEN, wait_until="load")
        pg.wait_for_selector("#mk-modal-body .myl", timeout=6000)
        time.sleep(0.5)
        check("E1 #manage=토큰 → 자동 인증 · 내 매물 목록", "관리 링크로 접속했어요" in pg.inner_text("#mk-modal-body"), pg.inner_text("#mk-modal-body")[:90])
        check("E2 주소창 해시 정리(#used)", pg.evaluate("location.hash") == "#used", pg.evaluate("location.hash"))
        pg.screenshot(path=shot("390-15-token-auth.png"))
        sw = pg.evaluate("""() => {
          const sheet = document.querySelector('#mk-modal .mk-sheet');
          const mk = (y) => new Touch({identifier: 1, target: sheet, clientX: 190, clientY: y});
          const t1 = mk(260);
          sheet.dispatchEvent(new TouchEvent('touchstart', {touches: [t1], bubbles: true}));
          const t2 = mk(420);
          sheet.dispatchEvent(new TouchEvent('touchmove', {touches: [t2], bubbles: true}));
          sheet.dispatchEvent(new TouchEvent('touchend', {touches: [], changedTouches: [t2], bubbles: true}));
          return true;
        }""")
        time.sleep(0.6)
        check("E3 바텀시트 아래로 스와이프 → 닫힘", pg.evaluate("document.getElementById('mk-modal').hidden") is True, str(pg.evaluate("document.getElementById('mk-modal').hidden")))

        # --- B-2) 잠금 · 비번 미설정 안내 (새 페이지 상태) ---
        pg2 = ctx.new_page()
        pg2.on("pageerror", lambda e: errs.append("PAGEERR2: " + str(e)))
        pg2.goto(base + "index.html#used", wait_until="load")
        pg2.wait_for_selector(".mk-card", timeout=8000)
        pg2.click("#mk-mine")
        pg2.wait_for_selector("#mk-auth-phone")
        time.sleep(0.4)
        pg2.click("#mk-auth-next") if False else None
        pg2.fill("#mk-auth-phone", "01012345678")
        pg2.click("#mk-auth-next")
        pg2.wait_for_selector("#mk-auth-pin")
        time.sleep(0.4)
        for i in range(5):
            pg2.fill("#mk-auth-pin", "0000")
            pg2.wait_for_function("document.getElementById('mk-pin-msg').textContent.length > 0 || document.getElementById('mk-pin-tries').textContent.length > 0", timeout=4000)
            time.sleep(0.2)
        lock_msg = pg2.inner_text("#mk-pin-msg")
        lock_tries = pg2.inner_text("#mk-pin-tries")
        check("B12 5회 연속 오입력 → 잠금 안내", "5번 잘못 입력해 잠겼어요" in lock_msg, lock_msg)
        check("B13 잠금 카운트다운(mm:ss) 표시 · 입력 비활성", bool(re.search(r"다시 시도까지 \d{2}:\d{2}", lock_tries)) and pg2.is_disabled("#mk-auth-pin"), lock_tries + f" disabled={pg2.is_disabled('#mk-auth-pin')}")
        pg2.screenshot(path=shot("390-16-lock-countdown.png"))
        pg2.click("#mk-pin-back")
        pg2.wait_for_selector("#mk-auth-phone")
        time.sleep(0.4)
        pg2.fill("#mk-auth-phone", "01022223333")
        pg2.click("#mk-auth-next")
        pg2.wait_for_selector("#mk-auth-pin")
        time.sleep(0.4)
        pg2.fill("#mk-auth-pin", "1234")
        pg2.wait_for_selector(".mks-nopin", timeout=4000)
        time.sleep(0.35)
        nopin = pg2.inner_text("#mk-modal-body")
        check("B14 비번 미설정 매물 — 관리자 초기화 요청 안내", "비밀번호가 아직 설정되지 않은 매물이에요" in nopin and "010-3001-5906" in nopin, nopin.replace("\n", " ")[:100])
        check("B15 안내 전화 버튼은 사업 번호(tel:01030015906)", pg2.get_attribute(".mks-nopin a.btn", "href") == "tel:01030015906")
        pg2.screenshot(path=shot("390-17-nopin-guide.png"))
        pg2.close()

        ctx.close()

        # ================= F) 360×800 =================
        mock.reset()
        ctx2 = new_mobile(browser, 360, 800)
        ctx2.route("**/*", make_route(mock, base))
        p3 = ctx2.new_page()
        e3 = []
        p3.on("pageerror", lambda e: e3.append(str(e)))
        p3.goto(base + "index.html#used", wait_until="load")
        p3.wait_for_selector(".mk-card", timeout=8000)
        time.sleep(0.4)
        check("F1 360 목록 가로 넘침 0", p3.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0, str(p3.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")))
        p3.locator("#mk-market").scroll_into_view_if_needed()
        time.sleep(0.2)
        p3.screenshot(path=shot("360-01-list.png"))
        p3.click("#mk-mine")
        p3.wait_for_selector("#mk-auth-phone")
        time.sleep(0.4)
        p3.fill("#mk-auth-phone", "01012345678")
        p3.click("#mk-auth-next")
        p3.wait_for_selector("#mk-auth-pin")
        time.sleep(0.4)
        p3.screenshot(path=shot("360-02-pin.png"))
        p3.fill("#mk-auth-pin", "1234")
        p3.wait_for_selector("#mk-modal-body .myl", timeout=5000)
        time.sleep(0.5)
        ov = p3.evaluate("""() => { const b = document.getElementById('mk-modal-body'); const s = document.querySelector('#mk-modal .mk-sheet');
            return {doc: document.documentElement.scrollWidth - document.documentElement.clientWidth, body: b.scrollWidth - b.clientWidth, sheet: s.scrollWidth - s.clientWidth}; }""")
        check("F2 360 내 매물 시트 가로 넘침 0", ov["doc"] == 0 and ov["body"] <= 0 and ov["sheet"] <= 0, json.dumps(ov))
        small = p3.evaluate("""() => { const out = []; document.querySelectorAll('#mk-modal-body button, #mk-modal button, #mk-modal .pin-dots i').forEach(el => { const r = el.getBoundingClientRect(); if (r.width === 0 || r.height === 0) return; if (r.height < 44) out.push({t: (el.textContent || el.className || '').trim().slice(0, 20), h: Math.round(r.height), w: Math.round(r.width)}); }); return out; }""")
        check("F3 360 터치 영역 44px 이상(시트 내 버튼)", len(small) == 0, json.dumps(small[:4], ensure_ascii=False))
        p3.screenshot(path=shot("360-03-my-listings.png"))
        p3.click(f'.seg[data-seg-id="{ID1}"] [data-seg="sold"]')
        time.sleep(0.6)
        p3.screenshot(path=shot("360-04-seg-sold.png"))
        p3.locator(f'[data-myl-act="edit"][data-id="{ID1}"]').click()
        time.sleep(0.4)
        p3.screenshot(path=shot("360-05-edit-open.png"))
        check("F4 360 오류 0", not e3, str(e3[:2]))
        ctx2.close()

        # ================= G) admin.html 390 =================
        mock.reset()
        ctx3 = new_mobile(browser, 390, 844)
        ctx3.route("**/*", make_route(mock, base))
        ctx3.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','test-admin-key');localStorage.setItem('beo_market_admin_key','test-admin-key');}catch(e){}")
        pa = ctx3.new_page()
        e4 = []
        pa.on("pageerror", lambda e: e4.append(str(e)))
        dialogs = []
        pa.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))
        pa.goto(base + "admin.html", wait_until="load")
        time.sleep(1.0)
        if pa.locator('[data-nav="market"]').count():
            pa.click('[data-nav="market"]')
            time.sleep(0.4)
        if pa.locator('[data-mktab="all"]').count():
            pa.click('[data-mktab="all"]')
            time.sleep(0.4)
        body = pa.inner_text("#app")
        check("G1 admin 중고 매물 — 14일 이상 미갱신 판매중 '확인 필요' 배지", pa.locator(".mk-stale").count() == 1 and "확인 필요" in body, str(pa.locator(".mk-stale").count()))
        check("G2 admin — 판매자 관리 상태 칩(비번·링크·실패·끌올)", pa.locator(".mk-self-line").count() >= 4 and "비번 미설정" in body and "실패 2/5" in body, body[:160].replace("\n", " "))
        check("G3 admin — 비번 초기화·링크 폐기 버튼", pa.locator("[data-mkreset]").count() >= 4 and pa.locator("[data-mkrevoke]").count() >= 1)
        pa.screenshot(path=shot("390-18-admin-market.png"))
        pa.click(f'[data-mkreset="{ID4}"]')
        pa.wait_for_selector(".mk-reset-banner", timeout=5000)
        time.sleep(0.4)
        rlink = pa.input_value("#mk-reset-link")
        check("G4 비번 초기화 → 새 관리 링크 배너(#manage=토큰)", "#manage=" + "c" * 32 in rlink, rlink[:80])
        check("G5 확인 대화상자(초기화 경고) 노출", any("비밀번호를 초기화" in d for d in dialogs), str(dialogs[:2]))
        pa.click("#mk-reset-copy")
        time.sleep(0.3)
        clear_toast(pa)
        time.sleep(0.25)
        pa.screenshot(path=shot("390-19-admin-reset-banner.png"))
        check("G6 admin 오류 0", not e4, str(e4[:2]))
        ctx3.close()

        browser.close()

    print("\n==== RESULT ====")
    print(f"PASS {len(PASS)} · FAIL {len(FAIL)}")
    for f in FAIL:
        print("  FAIL:", f)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())

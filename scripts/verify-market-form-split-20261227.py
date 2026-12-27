#!/usr/bin/env python3
"""중고마켓 등록 폼 · 상세 모달 칸 분리 검수 — 2026-12-27 (feat/market-form-split).

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다.
Supabase 는 전부 모의(route 가로채기) — 운영 DB 쓰기 0 · 스키마 변경 0 · 외부 요청 0.

  A) 390×844 상세 모달 — 구조화 태그(설치시기·판매사유·내부크기·옵션) 가 위 사양 표로,
     고객 글은 독립 읽기 카드(라운드 12 · 패딩 16~18 · 15px/1.7 · pre-line · 라벨 '판매자 한마디')
  B) 하위 호환 — 기존 자유 서술형 매물 / [부스 유형] 태그만 있는 매물 / [급처] 처럼 모르는 대괄호 줄 /
     태그 뒤 본문이 [주의] 로 시작하는 매물
  C) 390 등록 폼 — 칸 분리 UI(모두 선택) · 칩 토글 · 내부 크기 자동 정리 · 판매 사유 칩/직접 입력
  D) 등록 저장 payload(모의) — 구조화 태그 직렬화 순서 · DB에 없는 키 없음 · 2,000자 가드
  E) 등록 → 모의 목록 반영 → 새로고침 → 상세 모달 슬롯 왕복 일치(저장 태그 원문 비노출)
  F) 내 매물 관리 수정 패널 — 기존 태그 값 미리 채움 · 칩/사유 변경 저장 시 태그 보존
  G) 360×800 — 폼·상세 가로 넘침 0 · 터치 44px · 캡처
  H) 1280×900 — 데스크톱 상세(사양 표 2열 · 옵션 칩 한 줄 · 읽기 카드) 캡처
  I) admin.html — 중고 카드 구조 정보 칩 · 저장 태그 원문 비노출

사용:
    LD_LIBRARY_PATH=/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
      python3 scripts/verify-market-form-split-20261227.py --shots /workspace/shots/market-form-split-20261227
"""
import argparse
import datetime
import functools
import http.server
import json
import os
import socketserver
import threading
import time
import uuid

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_MK_TEST_PORT", "8897"))
SHOTS_DEFAULT = "/workspace/shots/market-form-split-20261227"
SB_HOST = "jbqilpvxdzizumjvzgvm.supabase.co"

PASS, FAIL = [], []

FORBIDDEN = ["120mm", "110mm", "9T", "45T", "스펀지", "보강", "환기", "무상", "A/S", "공기순환구"]
OPTION_LABELS = ["에어컨 포함", "유리 시창 문", "천장 조명", "콘센트", "환풍기", "바닥 마감"]
REASON_LABELS = ["이사", "기변", "공간 정리", "직접 입력"]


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


ID1 = "11111111-1111-4111-8111-111111111111"   # 칸 분리 전체 채운 매물 (구조화 태그 전부)
ID2 = "22222222-2222-4222-8222-222222222222"   # 기존 자유 서술형 매물 (태그 없음 · 줄바꿈/빈 줄)
ID3 = "33333333-3333-4333-8333-333333333333"   # [부스 유형] 태그만 있는 매물
ID4 = "44444444-4444-4444-8444-444444444444"   # [급처] 처럼 모르는 대괄호 줄로 시작하는 기존 매물
ID5 = "55555555-5555-4555-8555-555555555555"   # 태그 뒤 본문이 [주의] 로 시작하는 매물

PHONE = "01012345678"
TOKEN = "t" * 32

MEMO1 = ("조용한 주택가 2층 방에서 1년 조금 넘게 사용했어요.\n\n"
         "문 닫힘은 잘 되고 바람 소리도 크지 않아요.\n"
         "바닥 자재에 작은 스크래치가 한 군데 있어요 — 사진 참고해 주세요.")
MEMO2 = "4면 2중 구조의 더블 부스입니다.\n\n이중문·이중창으로 소리를 막습니다.\n상태 아주 좋아요."
MEMO5 = "[주의] 문 여닫을 때 경첩에서 작은 소리가 나요.\n그 밖에는 이상 없습니다."

DESC1 = ("[부스 유형: 슈퍼싱글 플러스]\n"
         "[설치시기: 2025년 4월]\n"
         "[판매사유: 이사]\n"
         "[내부크기: 1,800 × 1,800 × 2,100 mm]\n"
         "[옵션: 에어컨 포함, 유리 시창 문, 천장 조명]\n"
         "[옵션메모: 에어컨 별도 금액 30만 원]\n"
         + MEMO1)


class Mock:
    """운영 DB 대신 쓰는 모의 Supabase 상태 (모두 메모리). 쓰기 테스트는 여기에만 반영."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.created = []
        self.updated = []
        self.calls = []
        self.listings = [
            {"id": ID1, "title": "베오방음 슈퍼싱글 플러스 방음부스 (2025년 설치)", "brand": "베오방음",
             "width_mm": 2000, "depth_mm": 2000, "height_mm": 2200, "region": "서울", "region_detail": "강남구 역삼동",
             "floor_info": "3층 사무실", "elevator": True, "price": 2900000,
             "description": DESC1,
             "photos": ["assets/studio-best-700.webp"], "status": "active",
             "created_at": ago(days=2), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=1), "updated_at": ago(days=1),
             "seller_phone": PHONE, "seller_name": "홍길동", "edit_pin": "1234", "pin_set": True, "has_token": False},
            {"id": ID2, "title": "드림디자인 더블 방음부스 (이중문·이중창)", "brand": "드림디자인",
             "width_mm": 2200, "depth_mm": 2400, "height_mm": 2200, "region": "경기", "region_detail": "성남시 분당구",
             "floor_info": "2층", "elevator": False, "price": 1500000,
             "description": MEMO2,
             "photos": ["assets/studio-best-700.webp"], "status": "active",
             "created_at": ago(days=3), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=2), "updated_at": ago(days=2),
             "seller_phone": "01099998888", "seller_name": "김철수"},
            {"id": ID3, "title": "바른방음 부스 (싱글형)", "brand": "바른방음",
             "width_mm": 1100, "depth_mm": 1100, "height_mm": 2000, "region": "서울", "region_detail": "마포구",
             "floor_info": "4층", "elevator": False, "price": 950000,
             "description": "[부스 유형: 싱글]\n개인 연습용으로 사용했습니다.",
             "photos": [], "status": "active",
             "created_at": ago(days=6), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=5), "updated_at": ago(days=5),
             "seller_phone": "01099997777", "seller_name": "박영희"},
            {"id": ID4, "title": "도피오 방음부스 상태 좋습니다", "brand": "도피오",
             "width_mm": 1300, "depth_mm": 1300, "height_mm": 2100, "region": "부산", "region_detail": "해운대구",
             "floor_info": "2층", "elevator": True, "price": 700000,
             "description": "[급처] 이전 설치 가능합니다.\n오래 쓰지 않았습니다.",
             "photos": [], "status": "active",
             "created_at": ago(days=7), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=6), "updated_at": ago(days=6),
             "seller_phone": "01099996666", "seller_name": "이순신"},
            {"id": ID5, "title": "쉿방음부스 대형 커스텀 부스", "brand": "쉿방음부스",
             "width_mm": 2500, "depth_mm": 3000, "height_mm": 2300, "region": "경기", "region_detail": "고양시 덕양구",
             "floor_info": "1층", "elevator": False, "price": 4500000,
             "description": "[부스 유형: 더블]\n[설치시기: 2024년 11월]\n[옵션: 콘센트, 환풍기]\n" + MEMO5,
             "photos": [], "status": "active",
             "created_at": ago(days=8), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=7), "updated_at": ago(days=7),
             "seller_phone": "01099995555", "seller_name": "최민수"},
        ]

    def by_id(self, i):
        for l in self.listings:
            if l["id"] == i:
                return l
        return None

    def public(self, l):
        keep = ["id", "title", "brand", "booth_type", "width_mm", "depth_mm", "height_mm", "region", "region_detail",
                "floor_info", "elevator", "price", "description", "photos", "status", "created_at", "previous_price",
                "price_changed_at", "last_bumped_at", "last_refreshed_at", "updated_at"]
        return {k: l[k] for k in keep if k in l}

    def seller_view(self, phone):
        out = []
        for l in self.listings:
            if l.get("seller_phone") != phone:
                continue
            d = self.public(l)
            d["pin_set"] = l.get("pin_set", False)
            d["has_token"] = l.get("has_token", False)
            d["failed_attempts"] = 0
            d["locked_until"] = None
            d["bump_ready_at"] = None
            out.append(d)
        return out

    def rpc(self, name, body):
        self.calls.append((name, body))
        if name in ("market_listings_v2", "market_listings"):
            return [self.public(l) for l in self.listings if l["status"] in ("active", "reserved", "sold")]
        if name in ("market_create_listing_v2", "market_create_listing"):
            p = body.get("p") or {}
            self.created.append({"rpc": name, "p": p})
            nid = str(uuid.uuid4())
            row = {
                "id": nid, "title": p.get("title") or "제목", "brand": p.get("brand") or "기타",
                "width_mm": p.get("width_mm"), "depth_mm": p.get("depth_mm"), "height_mm": p.get("height_mm"),
                "region": p.get("region") or "서울", "region_detail": p.get("region_detail") or "",
                "floor_info": p.get("floor_info") or "", "elevator": bool(p.get("elevator")),
                "price": p.get("price") or 0, "description": p.get("description") or "",
                "photos": p.get("photos") or [], "status": "active",
                "created_at": ago(minutes=1), "previous_price": None, "price_changed_at": None,
                "last_bumped_at": None, "last_refreshed_at": ago(minutes=1), "updated_at": ago(minutes=1),
                "seller_phone": "".join(ch for ch in str(p.get("seller_contact") or "") if ch.isdigit()),
                "seller_name": p.get("seller_name") or "",
                "pin_set": True, "has_token": True,
            }
            self.listings.append(row)
            return {"ok": True, "id": nid, "manage_token": "b" * 32}
        if name == "market_seller_auth":
            phone = "".join(ch for ch in str(body.get("p_phone") or "") if ch.isdigit())
            pin = str(body.get("p_pin") or "")
            if phone == PHONE and pin == "1234":
                return {"ok": True, "via": "pin", "listings": self.seller_view(phone)}
            return {"ok": False, "error": "invalid", "locked": False, "remaining": 4}
        if name == "market_seller_token_auth":
            return {"ok": False, "error": "invalid"}
        if name == "market_seller_update":
            self.updated.append({"id": body.get("p_id"), "action": body.get("p_action"), "payload": body.get("p_payload")})
            l = self.by_id(body.get("p_id"))
            if not l:
                return {"ok": False, "error": "not_found"}
            act = body.get("p_action")
            p = body.get("p_payload") or {}
            if act == "edit":
                old = l["price"]
                new = int(p.get("price") or 0)
                if new < old and old > 0:
                    l["previous_price"] = old
                    l["price_changed_at"] = iso(utcnow())
                l["price"] = new
                l["description"] = p.get("description") or ""
                return {"ok": True, "price": new, "previous_price": l.get("previous_price"),
                        "description": l["description"]}
            if act == "status":
                l["status"] = p.get("status")
                return {"ok": True, "status": l["status"]}
            if act == "touch":
                l["last_refreshed_at"] = iso(utcnow())
                return {"ok": True, "last_refreshed_at": l["last_refreshed_at"]}
            return {"ok": True}
        if name == "market_admin":
            if body.get("p_action") == "list":
                return {"ok": True, "listings": [
                    {"id": l["id"], "title": l["title"], "brand": l["brand"], "booth_type": l.get("booth_type"),
                     "price": l["price"], "region": l["region"], "status": l["status"], "seller_name": l.get("seller_name") or "홍길동",
                     "seller_phone": l.get("seller_phone") or "010-0000-0000", "width_mm": l["width_mm"],
                     "depth_mm": l["depth_mm"], "height_mm": l["height_mm"], "photos": l["photos"],
                     "description": l["description"], "created_at": l["created_at"]}
                    for l in self.listings], "inquiries": []}
            return {"ok": True}
        if name == "market_admin_v2":
            if body.get("p_action") == "state":
                return {"ok": True, "listings": [
                    {"id": l["id"], "pin_set": True, "has_token": False, "failed_attempts": 0,
                     "locked_until": None, "last_bumped_at": None, "last_refreshed_at": l.get("last_refreshed_at"),
                     "previous_price": None, "price_changed_at": None, "updated_at": l.get("updated_at")}
                    for l in self.listings]}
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
                return route.fulfill(status=200, content_type="application/json", body=json.dumps(mock.rpc(name, body)))
            return route.fulfill(status=200, content_type="application/json", body="{}")
        if url.startswith(base):
            return route.continue_()
        return route.abort()
    return handler


def detail_js(pg):
    return pg.evaluate("""() => {
      const body = document.getElementById('mk-modal-body');
      const dl = body.querySelector('.mk-dl');
      const dts = dl ? [...dl.querySelectorAll('dt')].map(e => e.textContent.trim()) : [];
      const dds = dl ? [...dl.querySelectorAll('dd')].map(e => e.textContent.replace(/\\s+/g, ' ').trim()) : [];
      const rows = {};
      if (dl) dl.querySelectorAll(':scope > div').forEach(d => { rows[d.querySelector('dt').textContent.trim()] = d.querySelector('dd').textContent.replace(/\\s+/g, ' ').trim(); });
      const memo = body.querySelector('.mk-memo');
      const memoK = memo ? memo.querySelector('.mk-memo-k') : null;
      const memoTx = memo ? memo.querySelector('.mk-memo-tx') : null;
      const chips = [...body.querySelectorAll('.mk-dl-opt .mk-chip-out')].map(e => e.textContent.trim());
      const optnote = body.querySelector('.mk-dl-opt .mk-optnote');
      const ref = body.querySelector('.mk-ref');
      const out = {
        dts, dds, rows, chips,
        optnote: optnote ? optnote.textContent.trim() : '',
        hasMemo: !!memo, memoK: memoK ? memoK.textContent.trim() : '', memoTx: memoTx ? memoTx.textContent : '',
        hasOldDesc: !!body.querySelector('.mk-desc'),
        text: body.innerText,
        memoStyle: memo ? (() => { const cs = getComputedStyle(memo), ct = getComputedStyle(memoTx), ck = getComputedStyle(memoK);
          return { radius: cs.borderTopLeftRadius, padTop: cs.paddingTop, padLeft: cs.paddingLeft, padBottom: cs.paddingBottom,
            bg: cs.backgroundColor, border: cs.borderTopWidth, fs: ct.fontSize, lh: ct.lineHeight, ws: ct.whiteSpace, color: ct.color,
            kfs: ck.fontSize, kfw: ck.fontWeight, kmb: ck.marginBottom }; })() : null,
        geo: (() => { const r = (el) => el ? el.getBoundingClientRect() : null; const a = r(dl), b = r(memo), c = r(ref);
          return { dlBottom: a ? a.bottom : null, memoTop: b ? b.top : null, memoBottom: b ? b.bottom : null, refTop: c ? c.top : null }; })(),
        ov: (() => { const b2 = document.getElementById('mk-modal-body'); const s = document.querySelector('#mk-modal .mk-sheet');
          return { doc: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                   body: b2.scrollWidth - b2.clientWidth, sheet: s.scrollWidth - s.clientWidth }; })(),
      };
      return out;
    }""")


def open_detail(pg, lid):
    pg.click(f'.mk-card-btn[data-id="{lid}"]')
    pg.wait_for_selector("#mk-modal.is-open")
    time.sleep(0.5)


def close_detail(pg):
    pg.click("#mk-modal-x")
    time.sleep(0.45)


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

        # ================= A) 390 상세 모달 — 칸 분리 =================
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        ctx.route("**/*", make_route(mock, base))
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "net::ERR" not in m.text else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERR: " + str(e)))
        pg.goto(base + "index.html#used", wait_until="load")
        pg.wait_for_selector(".mk-card", timeout=8000)
        time.sleep(0.5)
        pg.locator("#mk-market").scroll_into_view_if_needed()
        time.sleep(0.7)
        check("A0 390 목록 카드 5장", pg.locator(".mk-card").count() == 5, str(pg.locator(".mk-card").count()))

        open_detail(pg, ID1)
        d = detail_js(pg)
        exp_order = ["부스 유형", "브랜드", "외부 규격(가로×세로×높이)", "내부 크기", "지역", "층수·이동",
                     "설치·구매 시기", "판매 사유", "상태", "희망가", "등록일", "최근 갱신", "옵션"]
        check("A1 사양 표 줄 순서 — 간단 정보가 위 사양 표에 기존 스타일 그대로", d["dts"] == exp_order, str(d["dts"]))
        check("A2 값 — 내부 크기 · 설치·구매 시기 · 판매 사유",
              d["rows"].get("내부 크기") == "1,800 × 1,800 × 2,100 mm" and d["rows"].get("설치·구매 시기") == "2025년 4월" and d["rows"].get("판매 사유") == "이사",
              json.dumps({k: d["rows"].get(k) for k in ("내부 크기", "설치·구매 시기", "판매 사유")}, ensure_ascii=False))
        check("A3 옵션 칩 3개(선택된 것만) — 에어컨 포함 · 유리 시창 문 · 천장 조명",
              d["chips"] == ["에어컨 포함", "유리 시창 문", "천장 조명"], str(d["chips"]))
        check("A4 옵션 참고 1줄 — 에어컨 별도 금액 30만 원", d["optnote"] == "에어컨 별도 금액 30만 원", d["optnote"])
        check("A5 저장 태그 원문 비노출", all(t not in d["text"] for t in ["[부스 유형", "[설치시기", "[판매사유", "[내부크기", "[옵션", "[옵션메모"]),
              [t for t in ["[부스 유형", "[설치시기", "[판매사유", "[내부크기", "[옵션"] if t in d["text"]])
        check("A6 읽기 카드 존재 · 라벨 '판매자 한마디'", d["hasMemo"] and d["memoK"] == "판매자 한마디", d["memoK"])
        check("A7 읽기 카드 본문 = 한마디 원문 그대로(빈 줄 포함)", d["memoTx"] == MEMO1, d["memoTx"][:60].replace("\n", "\\n"))
        ms = d["memoStyle"] or {}
        check("A8 읽기 카드 스타일 — 12px 라운드 · 패딩 16~18px · 은은한 배경",
              ms.get("radius") == "12px" and 16 <= float(ms.get("padTop", "0px")[:-2]) <= 18 and 16 <= float(ms.get("padLeft", "0px")[:-2]) <= 18
              and 16 <= float(ms.get("padBottom", "0px")[:-2]) <= 18 and ms.get("bg") == "rgb(251, 249, 244)",
              json.dumps(ms, ensure_ascii=False))
        check("A9 읽기 카드 본문 — 15px · 줄간격 1.7(25.5px) · white-space pre-line",
              ms.get("fs") == "15px" and ms.get("lh") == "25.5px" and ms.get("ws") == "pre-line",
              f"fs={ms.get('fs')} lh={ms.get('lh')} ws={ms.get('ws')}")
        check("A10 라벨 작고 담백 — 11.5px · 800 · muted",
              ms.get("kfs") == "11.5px" and ms.get("kfw") == "800", f"kfs={ms.get('kfs')} kfw={ms.get('kfw')}")
        check("A11 위 사양 표 아래 → 읽기 카드 → 참고 박스 순서",
              d["geo"]["dlBottom"] <= d["geo"]["memoTop"] + 1 and d["geo"]["memoBottom"] <= d["geo"]["refTop"] + 1, json.dumps(d["geo"]))
        check("A12 기존 .mk-desc 단락 제거(읽기 카드로 대체)", not d["hasOldDesc"])
        check("A13 읽기 카드 안 빈 줄 보존(innerText 줄바꿈 2회)", "\n\n" in d["memoTx"], repr(d["memoTx"][:70]))
        check("A14 390 상세 가로 넘침 0", d["ov"]["doc"] == 0 and d["ov"]["body"] <= 0 and d["ov"]["sheet"] <= 0, json.dumps(d["ov"]))
        check("A15 중간에 쪼개진 섹션 제목 없음(■·새 섹션 헤딩 없음)", "■" not in d["text"] and pg.locator("#mk-modal-body .mk-memo").count() == 1)
        bad = [w for w in FORBIDDEN if w in pg.inner_text("#mk-modal-body")]
        check("A16 상세 모달 공개 문구 금지어 10종 0건", not bad, str(bad))
        pg.locator("#mk-modal-body .mk-memo").scroll_into_view_if_needed()
        time.sleep(0.4)
        pg.screenshot(path=shot("390-detail-split.png"))
        pg.locator("#mk-modal-body .mk-dl").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("390-detail-split-top.png"))
        close_detail(pg)

        # ================= B) 하위 호환 =================
        # B1 기존 자유 서술형 매물 (태그 없음)
        open_detail(pg, ID2)
        d2 = detail_js(pg)
        check("B1 기존 자유 서술형 — 새 칸 없음(유형·브랜드·외부 규격·지역·층수·상태·희망가·등록일·최근 갱신만)",
              d2["dts"] == ["부스 유형", "브랜드", "외부 규격(가로×세로×높이)", "지역", "층수·이동", "상태", "희망가", "등록일", "최근 갱신"], str(d2["dts"]))
        check("B2 기존 자유 서술형 — 읽기 카드 안 원문 그대로(빈 줄 포함)",
              d2["hasMemo"] and d2["memoK"] == "판매자 한마디" and d2["memoTx"] == MEMO2, d2["memoTx"][:50].replace("\n", "\\n"))
        check("B3 기존 매물 오류 0", not errs, str(errs[:2]))
        pg.locator("#mk-modal-body .mk-memo").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("390-detail-legacy.png"))
        close_detail(pg)

        # B4 [부스 유형] 태그만 있는 매물
        open_detail(pg, ID3)
        d3 = detail_js(pg)
        check("B4 [부스 유형] 태그만 — 유형 배지 + 추가 칸 없음",
              d3["dts"] == ["부스 유형", "브랜드", "외부 규격(가로×세로×높이)", "지역", "층수·이동", "상태", "희망가", "등록일", "최근 갱신"]
              and d3["rows"].get("부스 유형") == "싱글", str(d3["dts"]))
        check("B5 [부스 유형] 태그 본문만 읽기 카드에", d3["memoTx"] == "개인 연습용으로 사용했습니다.", d3["memoTx"])
        close_detail(pg)

        # B6 모르는 대괄호 줄([급처]) 로 시작하는 기존 매물 — 본문으로 유지
        open_detail(pg, ID4)
        d4 = detail_js(pg)
        check("B6 [급처] 기존 매물 — 태그로 잘못 먹지 않고 본문 그대로",
              d4["memoTx"] == "[급처] 이전 설치 가능합니다.\n오래 쓰지 않았습니다." and "설치·구매 시기" not in d4["dts"], d4["memoTx"][:40])
        close_detail(pg)

        # B7 태그 뒤 본문이 [주의] 로 시작 — 태그는 걷어내고 본문 [주의] 줄은 유지
        open_detail(pg, ID5)
        d5 = detail_js(pg)
        check("B7 태그 + 본문 [주의] 공존 — 칸은 채워지고 본문 대괄호 줄 유지",
              d5["rows"].get("설치·구매 시기") == "2024년 11월" and d5["chips"] == ["콘센트", "환풍기"]
              and d5["memoTx"] == MEMO5 and "판매 사유" not in d5["dts"] and "내부 크기" not in d5["dts"],
              json.dumps({"chips": d5["chips"], "memo": d5["memoTx"][:30]}, ensure_ascii=False))
        close_detail(pg)

        # ================= C) 390 등록 폼 =================
        pg.click("#mk-register")
        pg.wait_for_selector("#rg-form")
        time.sleep(0.5)
        # 기존 필드 유지
        check("C1 기존 필드 유지 — 제목·브랜드·부스 유형·외부 규격(가로/세로/높이)·지역·가격·연락처·비번·동의",
              all(pg.locator(s).count() == 1 for s in ["#rg-title", "#rg-brand", "#rg-type", "#rg-w", "#rg-d", "#rg-h", "#rg-sido", "#rg-price", "#rg-contact", "#rg-pin", "#rg-agree"]))
        check("C2 새 칸 존재 — 설치·구매 시기 · 판매 사유 · 내부 크기 · 판매자 한마디 · 옵션 참고",
              all(pg.locator(s).count() == 1 for s in ["#rg-when", "#rg-reason", "#rg-inner", "#rg-desc", "#rg-optnote"]))
        opt_chips = pg.eval_on_selector_all('#rg-form [data-mkopt="rg"]', "els => els.map(e => ({t:e.textContent.trim(), p:e.getAttribute('aria-pressed')}))")
        check("C3 옵션 칩 6종(에어컨 포함·유리 시창 문·천장 조명·콘센트·환풍기·바닥 마감) · 기본 꺼짐",
              [c["t"] for c in opt_chips] == OPTION_LABELS and all(c["p"] == "false" for c in opt_chips), str([c["t"] for c in opt_chips]))
        reason_chips = pg.eval_on_selector_all('#rg-form [data-mkreason="rg"]', "els => els.map(e => e.textContent.trim())")
        check("C4 판매 사유 칩 — 이사 · 기변 · 공간 정리 · 직접 입력", reason_chips == REASON_LABELS, str(reason_chips))
        check("C5 새 칸 전부 선택(required 표시 없음) — 선택 안 해도 등록 가능",
              pg.locator('#rg-form label.mk-label:has(#rg-when) .req').count() == 0
              and pg.locator('#rg-form .mk-label:has(#rg-reason) .req').count() == 0
              and pg.locator('#rg-form .mk-label:has(#rg-inner) .req').count() == 0
              and pg.locator('#rg-form label.mk-label:has(#rg-desc) .req').count() == 0)
        check("C6 판매자 한마디 라벨 · 안내 문구(회사 안내문 제목 아님 · ■ 없음)",
              "판매자 한마디" in pg.inner_text("#rg-form") and "■" not in pg.inner_text("#rg-form"))
        check("C7 외부 규격과 내부 크기 별도 줄 구분",
              "외부 규격" in pg.inner_text("#rg-form") and "내부 크기" in pg.inner_text("#rg-form"))
        # 힌트/placeholder
        check("C8 내부 크기 placeholder 자유 입력 예시(약 2평 포함)",
              "약 2평" in (pg.get_attribute("#rg-inner", "placeholder") or ""), pg.get_attribute("#rg-inner", "placeholder"))
        check("C9 옵션 참고 1줄 힌트 placeholder(에어컨 별도 금액)",
              "에어컨 별도 금액" in (pg.get_attribute("#rg-optnote", "placeholder") or ""), pg.get_attribute("#rg-optnote", "placeholder"))
        check("C10 390 등록 폼 가로 넘침 0",
              pg.evaluate("() => { const f=document.getElementById('rg-form'); return (f.scrollWidth-f.clientWidth)<=0 && (document.documentElement.scrollWidth-document.documentElement.clientWidth)===0; }"))
        pg.locator("#rg-inner").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("390-form-split.png"))
        pg.locator("#rg-desc").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("390-form-split-memo.png"))
        pg.locator("#rg-title").scroll_into_view_if_needed()
        time.sleep(0.25)

        # --- 칩 동작 ---
        pg.click('#rg-form [data-mkreason="rg"][data-val="이사"]')
        time.sleep(0.15)
        rs1 = pg.evaluate("""() => ({v: document.getElementById('rg-reason').value,
            pressed: [...document.querySelectorAll('#rg-form [data-mkreason="rg"]')].filter(b=>b.getAttribute('aria-pressed')==='true').map(b=>b.dataset.val)})""")
        check("C11 판매 사유 칩 '이사' 탭 → 입력값 '이사' · 칩 켜짐", rs1["v"] == "이사" and rs1["pressed"] == ["이사"], json.dumps(rs1, ensure_ascii=False))
        pg.fill("#rg-reason", "업종 변경")
        time.sleep(0.15)
        rs2 = pg.evaluate("""() => [...document.querySelectorAll('#rg-form [data-mkreason="rg"]')].filter(b=>b.getAttribute('aria-pressed')==='true').map(b=>b.dataset.val)""")
        check("C12 직접 입력 시 '직접 입력' 칩만 켜짐", rs2 == ["__custom"], str(rs2))
        pg.click('#rg-form [data-mkreason="rg"][data-val="이사"]')
        time.sleep(0.15)
        pg.click('#rg-form [data-mkreason="rg"][data-val="__custom"]')
        time.sleep(0.15)
        check("C13 프리셋 선택 중 '직접 입력' 칩 탭 → 입력 비우고 포커스",
              pg.input_value("#rg-reason") == "" and pg.evaluate("document.activeElement && document.activeElement.id === 'rg-reason'"),
              pg.input_value("#rg-reason"))
        pg.fill("#rg-reason", "업종 변경")
        time.sleep(0.1)
        pg.click('#rg-form [data-mkreason="rg"][data-val="__custom"]')
        time.sleep(0.1)
        check("C13b 직접 쓴 사유는 '직접 입력' 탭에도 유지", pg.input_value("#rg-reason") == "업종 변경", pg.input_value("#rg-reason"))
        pg.click('#rg-form [data-mkreason="rg"][data-val="기변"]')
        time.sleep(0.1)
        check("C14 '기변' 칩 탭 → 값 '기변'", pg.input_value("#rg-reason") == "기변")

        pg.click('#rg-form [data-mkopt="rg"][data-val="에어컨 포함"]')
        pg.click('#rg-form [data-mkopt="rg"][data-val="유리 시창 문"]')
        pg.click('#rg-form [data-mkopt="rg"][data-val="천장 조명"]')
        time.sleep(0.1)
        on3 = pg.eval_on_selector_all('#rg-form [data-mkopt="rg"][aria-pressed="true"]', "els => els.map(e => e.textContent.trim())")
        check("C15 옵션 칩 탭 3개 켜짐", on3 == ["에어컨 포함", "유리 시창 문", "천장 조명"], str(on3))
        pg.click('#rg-form [data-mkopt="rg"][data-val="유리 시창 문"]')
        time.sleep(0.1)
        on2 = pg.eval_on_selector_all('#rg-form [data-mkopt="rg"][aria-pressed="true"]', "els => els.map(e => e.textContent.trim())")
        check("C16 같은 칩 한 번 더 탭 → 꺼짐(토글)", on2 == ["에어컨 포함", "천장 조명"], str(on2))
        pg.click('#rg-form [data-mkopt="rg"][data-val="유리 시창 문"]')
        time.sleep(0.1)
        chip_h = pg.evaluate("""() => [...document.querySelectorAll('#rg-form .mk-chip')].map(b => Math.round(b.getBoundingClientRect().height))""")
        check("C17 390 칩 터치 높이 44px 이상", all(h >= 44 for h in chip_h) and len(chip_h) == 10, str(chip_h))
        pg.locator('#rg-form .mk-label:has(#rg-optnote)').scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("390-form-split-chips.png"))

        # 내부 크기 자동 정리
        pg.fill("#rg-inner", "1800x1800x2100")
        pg.evaluate("document.activeElement && document.activeElement.blur()")
        time.sleep(0.15)
        check("C18 내부 크기 '1800x1800x2100' → '1,800 × 1,800 × 2,100 mm' 자동 정리", pg.input_value("#rg-inner") == "1,800 × 1,800 × 2,100 mm", pg.input_value("#rg-inner"))
        pg.fill("#rg-inner", "약 2평")
        pg.evaluate("document.activeElement && document.activeElement.blur()")
        time.sleep(0.15)
        check("C19 내부 크기 자유 입력 '약 2평' 그대로 유지", pg.input_value("#rg-inner") == "약 2평", pg.input_value("#rg-inner"))
        pg.fill("#rg-inner", "1800 × 1800 × 2100 mm")

        # ================= D) 등록 저장 (모의) =================
        pg.select_option("#rg-type", "더블")
        pg.fill("#rg-when", "2025년 11월")
        pg.fill("#rg-optnote", "에어컨 별도 금액 30만 원")
        pg.fill("#rg-desc", "첫 문단입니다.\n\n둘째 문단입니다.\n마지막 줄.\n")
        pg.fill("#rg-title", "테스트 매물 — 드림디자인 더블")
        pg.select_option("#rg-brand", "드림디자인")
        pg.fill("#rg-w", "2200"); pg.fill("#rg-d", "2400"); pg.fill("#rg-h", "2200")
        pg.fill("#rg-price", "180")
        pg.fill("#rg-name", "홍길동")
        pg.fill("#rg-contact", "01012345678")
        pg.fill("#rg-pin", "1234")
        pg.check("#rg-agree")
        pg.click("#rg-submit")
        pg.wait_for_selector("#mk-modal-body .mk-done", timeout=6000)
        time.sleep(0.3)
        sent = mock.created[-1]["p"] if mock.created else {}
        exp_desc = ("[부스 유형: 더블]\n[설치시기: 2025년 11월]\n[판매사유: 기변]\n[내부크기: 1,800 × 1,800 × 2,100 mm]\n"
                    "[옵션: 에어컨 포함, 유리 시창 문, 천장 조명]\n[옵션메모: 에어컨 별도 금액 30만 원]\n"
                    "첫 문단입니다.\n\n둘째 문단입니다.\n마지막 줄.")
        check("D1 저장 description — 구조화 태그 직렬화 순서([부스 유형] → 설치시기 → 판매사유 → 내부크기 → 옵션 → 옵션메모 → 한마디)",
              sent.get("description") == exp_desc, repr((sent.get("description") or "")[:80]))
        check("D2 DB에 없는 키 추가 없음(booth_type·when·options 등 없음)",
              not any(k in sent for k in ["booth_type", "when", "reason", "inner", "options", "optnote"]), str(sorted(sent.keys())))
        check("D3 등록 완료 화면 정상", "등록이 접수됐습니다" in pg.inner_text("#mk-modal-body"))
        new_id = mock.listings[-1]["id"]
        pg.click("#mk-modal-body [data-mk-close]")
        time.sleep(0.5)

        # ================= E) 등록 → 새로고침 → 상세 왕복 =================
        pg.reload(wait_until="load")
        pg.wait_for_selector(".mk-card", timeout=8000)
        pg.locator("#mk-market").scroll_into_view_if_needed()
        time.sleep(0.5)
        pg.click(f'.mk-card-btn[data-id="{new_id}"]')
        pg.wait_for_selector("#mk-modal.is-open")
        time.sleep(0.5)
        de = detail_js(pg)
        check("E1 왕복 — 설치·구매 시기/판매 사유/내부 크기 슬롯 일치",
              de["rows"].get("설치·구매 시기") == "2025년 11월" and de["rows"].get("판매 사유") == "기변" and de["rows"].get("내부 크기") == "1,800 × 1,800 × 2,100 mm",
              json.dumps(de["rows"], ensure_ascii=False)[:160])
        check("E2 왕복 — 옵션 칩 3개 · 옵션 참고 일치", de["chips"] == ["에어컨 포함", "유리 시창 문", "천장 조명"] and de["optnote"] == "에어컨 별도 금액 30만 원",
              json.dumps({"chips": de["chips"], "note": de["optnote"]}, ensure_ascii=False))
        check("E3 왕복 — 한마디 카드 원문(끝 공백 정리 · 빈 줄 보존)", de["memoTx"] == "첫 문단입니다.\n\n둘째 문단입니다.\n마지막 줄.", repr(de["memoTx"]))
        check("E4 왕복 — 저장 태그 원문 비노출 · 부스 유형 배지 '더블'",
              de["rows"].get("부스 유형") == "더블" and not any(t in de["text"] for t in ["[부스 유형", "[설치시기", "[판매사유", "[내부크기", "[옵션"]))
        close_detail(pg)

        # 2,000자 가드 — 칩·태그 포함 직렬화 길이 초과 시 저장 안 함
        pg.click("#mk-register")
        pg.wait_for_selector("#rg-form")
        time.sleep(0.4)
        pg.fill("#rg-title", "길이 가드 테스트")
        pg.fill("#rg-name", "홍길동"); pg.fill("#rg-contact", "01012345678"); pg.fill("#rg-pin", "1234"); pg.check("#rg-agree")
        pg.fill("#rg-when", "가" * 24); pg.fill("#rg-reason", "나" * 24)
        pg.fill("#rg-inner", "다" * 40); pg.fill("#rg-optnote", "라" * 40)
        for lab in OPTION_LABELS:
            pg.click(f'#rg-form [data-mkopt="rg"][data-val="{lab}"]')
        pg.select_option("#rg-type", "더블")
        pg.fill("#rg-desc", "가" * 1800)
        before = len(mock.created)
        pg.click("#rg-submit")
        time.sleep(0.5)
        check("D4 직렬화 2,000자 초과 시 저장 차단(오류 안내 · RPC 호출 없음)",
              len(mock.created) == before and "너무 길어요" in pg.inner_text("#rg-msg"), pg.inner_text("#rg-msg"))
        pg.click("#mk-modal-x")
        time.sleep(0.45)

        # ================= F) 내 매물 관리 수정 패널 =================
        pg.locator("#mk-market").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.click("#mk-mine")
        pg.wait_for_selector("#mk-auth-phone")
        time.sleep(0.4)
        pg.fill("#mk-auth-phone", "01012345678")
        pg.click("#mk-auth-next")
        pg.wait_for_selector("#mk-auth-pin")
        time.sleep(0.4)
        pg.fill("#mk-auth-pin", "1234")
        pg.wait_for_selector("#mk-modal-body .myl", timeout=5000)
        time.sleep(0.4)
        pg.click(f'[data-myl-act="edit"][data-id="{ID1}"]')
        pg.wait_for_selector(f'[data-edit="{ID1}"]:not([hidden])')
        time.sleep(0.3)
        pre = pg.evaluate("""(id) => ({
            when: document.getElementById('myl-' + id + '-when').value,
            reason: document.getElementById('myl-' + id + '-reason').value,
            inner: document.getElementById('myl-' + id + '-inner').value,
            optnote: document.getElementById('myl-' + id + '-optnote').value,
            desc: document.getElementById('myl-desc-' + id).value,
            opts: [...document.querySelectorAll('#mk-modal-body .mks [data-mkopt="myl-' + id + '"][aria-pressed="true"]')].map(b => b.dataset.val),
            reasonOn: [...document.querySelectorAll('#mk-modal-body .mks [data-mkreason="myl-' + id + '"][aria-pressed="true"]')].map(b => b.dataset.val),
        })""", ID1)
        check("F1 수정 패널 — 기존 칸 값 미리 채움(시기·사유·내부크기·옵션·옵션참고·한마디 본문만)",
              pre["when"] == "2025년 4월" and pre["reason"] == "이사" and pre["inner"] == "1,800 × 1,800 × 2,100 mm"
              and pre["optnote"] == "에어컨 별도 금액 30만 원" and pre["desc"] == MEMO1
              and pre["opts"] == ["에어컨 포함", "유리 시창 문", "천장 조명"] and pre["reasonOn"] == ["이사"],
              json.dumps(pre, ensure_ascii=False)[:200])
        # 수정: 사유 칩 '기변', 콘센트 추가, 한마디 수정 → 저장 시 기존 태그 보존
        pg.click(f'#mk-modal-body .mks [data-mkreason="myl-{ID1}"][data-val="기변"]')
        pg.click(f'#mk-modal-body .mks [data-mkopt="myl-{ID1}"][data-val="콘센트"]')
        pg.fill(f"#myl-desc-{ID1}", "수정된 한마디입니다.\n\n둘째 줄.")
        pg.fill(f"#myl-{ID1}-inner", "1800x1800x2100")
        pg.evaluate(f"document.getElementById('myl-{ID1}-inner').blur()")
        time.sleep(0.2)
        check("F2 수정 패널 내부 크기 자동 정리", pg.input_value(f"#myl-{ID1}-inner") == "1,800 × 1,800 × 2,100 mm", pg.input_value(f"#myl-{ID1}-inner"))
        pg.click(f'[data-myl-act="save-edit"][data-id="{ID1}"]')
        pg.wait_for_function("document.getElementById('mk-toast').textContent.indexOf('수정했어요') >= 0", timeout=4000)
        time.sleep(0.3)
        upd = mock.updated[-1]["payload"]["description"] if mock.updated else ""
        exp_upd = ("[부스 유형: 슈퍼싱글 플러스]\n[설치시기: 2025년 4월]\n[판매사유: 기변]\n[내부크기: 1,800 × 1,800 × 2,100 mm]\n"
                   "[옵션: 에어컨 포함, 유리 시창 문, 천장 조명, 콘센트]\n[옵션메모: 에어컨 별도 금액 30만 원]\n수정된 한마디입니다.\n\n둘째 줄.")
        check("F3 수정 저장 — 태그 보존 + 변경분만 갱신 · 한마디 본문만 교체", upd == exp_upd, repr(upd[:90]))
        check("F4 수정 저장 가격·설명 외 키 없음", sorted(mock.updated[-1]["payload"].keys()) == ["description", "price"], str(sorted(mock.updated[-1]["payload"].keys())))
        pg.screenshot(path=shot("390-edit-split.png"))
        check("F5 390 페이지 오류 0", not errs, str(errs[:2]))
        ctx.close()

        # ================= G) 360×800 =================
        mock.reset()
        ctx = browser.new_context(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True)
        ctx.route("**/*", make_route(mock, base))
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(base + "index.html#used", wait_until="load")
        pg.wait_for_selector(".mk-card", timeout=8000)
        time.sleep(0.4)
        pg.locator("#mk-market").scroll_into_view_if_needed()
        time.sleep(0.6)
        open_detail(pg, ID1)
        d360 = detail_js(pg)
        check("G1 360 상세 가로 넘침 0", d360["ov"]["doc"] == 0 and d360["ov"]["body"] <= 0 and d360["ov"]["sheet"] <= 0, json.dumps(d360["ov"]))
        check("G2 360 상세 — 슬롯·옵션 칩·읽기 카드 표시",
              d360["chips"] == ["에어컨 포함", "유리 시창 문", "천장 조명"] and d360["hasMemo"] and d360["rows"].get("설치·구매 시기") == "2025년 4월")
        pg.locator("#mk-modal-body .mk-memo").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("360-detail-split.png"))
        close_detail(pg)
        pg.click("#mk-register")
        pg.wait_for_selector("#rg-form")
        time.sleep(0.4)
        pg.click('#rg-form [data-mkopt="rg"][data-val="에어컨 포함"]')
        pg.click('#rg-form [data-mkreason="rg"][data-val="이사"]')
        pg.fill("#rg-inner", "약 2평")
        f_ov = pg.evaluate("() => { const f=document.getElementById('rg-form'); return {form: f.scrollWidth-f.clientWidth, doc: document.documentElement.scrollWidth-document.documentElement.clientWidth}; }")
        check("G3 360 등록 폼 가로 넘침 0", f_ov["form"] <= 0 and f_ov["doc"] == 0, json.dumps(f_ov))
        tips = pg.evaluate("""() => [...document.querySelectorAll('#rg-form .mk-chip')].filter(b => { const r = b.getBoundingClientRect(); return r.width > 0 && r.height < 44; }).length""")
        check("G4 360 칩 터치 44px 이상", tips == 0, str(tips))
        pg.locator("#rg-inner").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("360-form-split.png"))
        pg.locator("#rg-desc").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("360-form-split-memo.png"))
        check("G5 360 페이지 오류 0", not errs, str(errs[:2]))
        ctx.close()

        # ================= H) 1280×900 데스크톱 =================
        mock.reset()
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        ctx.route("**/*", make_route(mock, base))
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(base + "index.html#used", wait_until="load")
        pg.wait_for_selector(".mk-card", timeout=8000)
        time.sleep(0.4)
        pg.locator("#mk-market").scroll_into_view_if_needed()
        time.sleep(0.5)
        open_detail(pg, ID1)
        d1280 = detail_js(pg)
        check("H1 1280 상세 — 사양 표 2열 · 옵션 칩 · 읽기 카드(17~18px 패딩)",
              d1280["memoStyle"]["radius"] == "12px" and d1280["memoStyle"]["fs"] == "15px" and d1280["memoStyle"]["ws"] == "pre-line"
              and d1280["chips"] == ["에어컨 포함", "유리 시창 문", "천장 조명"] and "설치·구매 시기" in d1280["dts"])
        cols = pg.evaluate("""() => { const dl=document.querySelector('#mk-modal-body .mk-dl'); const kids=[...dl.children].slice(0,4).map(d=>Math.round(d.getBoundingClientRect().left)); return [...new Set(kids)].length; }""")
        check("H2 1280 사양 표가 2열 그리드(첫 4칸 좌표 2종)", cols == 2, str(cols))
        pg.locator("#mk-modal-body .mk-memo").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("1280-detail-split.png"))
        pg.locator("#mk-modal-body .mk-dl").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("1280-detail-split-top.png"))
        close_detail(pg)
        pg.click("#mk-register")
        pg.wait_for_selector("#rg-form")
        time.sleep(0.4)
        pg.click('#rg-form [data-mkopt="rg"][data-val="에어컨 포함"]')
        pg.locator("#rg-inner").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("1280-form-split.png"))
        check("H3 1280 오류 0", not errs, str(errs[:2]))
        ctx.close()

        # ================= I) admin.html =================
        mock.reset()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        ctx.route("**/*", make_route(mock, base))
        ctx.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','test-admin-key');localStorage.setItem('beo_market_admin_key','test-admin-key');}catch(e){}")
        pa = ctx.new_page()
        e4 = []
        pa.on("pageerror", lambda e: e4.append(str(e)))
        pa.on("dialog", lambda d: d.accept())
        pa.goto(base + "admin.html", wait_until="load")
        time.sleep(1.2)
        if pa.locator('[data-nav="market"]').count():
            pa.click('[data-nav="market"]')
            time.sleep(0.5)
        if pa.locator('[data-mktab="all"]').count():
            pa.click('[data-mktab="all"]')
            time.sleep(0.5)
        app = pa.inner_text("#app")
        check("I1 admin 카드 — 구조 정보 칩(설치·사유·내부·옵션·옵션참고)",
              "설치 2025년 4월" in app and "사유 이사" in app and "내부 1,800 × 1,800 × 2,100 mm" in app
              and "옵션 에어컨 포함 · 유리 시창 문 · 천장 조명" in app and "에어컨 별도 금액 30만 원" in app, app[:220].replace("\n", " | "))
        check("I2 admin — 저장 태그 원문 비노출 · 한마디 본문은 memo-box에",
              all(t not in app for t in ["[부스 유형", "[설치시기", "[판매사유", "[내부크기", "[옵션"]) and "조용한 주택가 2층 방에서" in app)
        check("I3 admin — 기존 자유 서술형 매물도 그대로(이중문·이중창 문장)",
              "4면 2중 구조의 더블 부스입니다." in app)
        check("I4 admin 오류 0", not e4, str(e4[:2]))
        pa.locator('.qsheet:has-text("베오방음 슈퍼싱글 플러스")').first.scroll_into_view_if_needed()
        time.sleep(0.3)
        pa.screenshot(path=shot("390-admin-split.png"))
        ctx.close()

        browser.close()

    print("\n==== RESULT ====")
    print(f"PASS {len(PASS)} · FAIL {len(FAIL)}")
    for f in FAIL:
        print("  FAIL:", f)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())

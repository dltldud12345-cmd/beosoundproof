#!/usr/bin/env python3
"""중고마켓 부스 유형 · 신규 시작가 참고 · 홈→중고마켓 진입 링크 검수 — 2026-12-27.

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다.
Supabase 는 전부 모의(route 가로채기) — 운영 DB 쓰기 0 · 외부 요청 0.

  A) 데스크톱 1080·1180·1280·1440 — 상단 헤더 9개 링크 1줄 정렬 · 중고마켓 링크 · CTA 비겹침
  B) 390×844 — 유형 필터 · 카드 유형 배지 · 유형 필터링 · 브랜드 목록 실데이터 순서
  C) 390×844 — 상세 모달: 부스 유형 줄 · 참고 박스(310/480/750만 원 · 별도·변동 문구 · 링크)
  D) 390×844 — 등록 폼: 부스 유형 선택 · 희망가 힌트 · 유형별 신규 시작가 힌트 · 저장 태그(모의)
  E) 390×844 — 모바일 메뉴 6개(01~06 · 중고마켓) · 클릭 시 닫힘 + #used 이동
  F) 360×800 — 목록·필터 2열(마지막 한 줄 전체) · 상세 참고 박스 · 등록 폼 · 가로 넘침 0 · 44px 터치
  G) admin.html — 중고 매물 카드 유형 칩 · 설명 저장 태그 비노출

사용:
    LD_LIBRARY_PATH=/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
      python3 scripts/verify-market-booth-type-20261227.py --shots /workspace/shots/market-booth-type-20261227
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
PORT = int(os.environ.get("BEO_MK_TEST_PORT", "8898"))
SHOTS_DEFAULT = "/workspace/shots/market-booth-type-20261227"
SB_HOST = "jbqilpvxdzizumjvzgvm.supabase.co"

PASS, FAIL = [], []

BRANDS_NEW = ["베오방음", "드림디자인", "조용한청년들", "바른방음", "쉿방음부스", "탐소리큐브", "소리지오", "닥터방음", "기타"]
BOOTH_TYPES = ["싱글", "슈퍼싱글", "슈퍼싱글 플러스", "더블", "기타"]
FORBIDDEN = ["120mm", "110mm", "9T", "45T", "스펀지", "보강", "환기", "무상", "A/S", "공기순환구"]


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


ID1 = "11111111-1111-4111-8111-111111111111"   # 슈퍼싱글 플러스 · 저장 태그 · 베오방음
ID2 = "22222222-2222-4222-8222-222222222222"   # 더블 · 제목 추론 · 드림디자인
ID3 = "33333333-3333-4333-8333-333333333333"   # 유형 없음 · '이중문·이중창' 오탐 금지
ID4 = "44444444-4444-4444-8444-444444444444"   # 슈퍼싱글 추론 · 구 브랜드 뮤트홈 하위 호환
ID5 = "55555555-5555-4555-8555-555555555555"   # 싱글 · 저장 태그 · 바른방음
ID6 = "66666666-6666-4666-8666-666666666666"   # 유형 없음 · 구 브랜드 도피오 하위 호환
ID7 = "77777777-7777-4777-8777-777777777777"   # 기타 · 저장 태그 · 쉿방음부스
ID8 = "88888888-8888-4888-8888-888888888888"   # 태그(슈퍼싱글)가 제목(더블)보다 우선 · 가격이 신규 시작가보다 높음
ID9 = "99999999-9999-4999-8999-999999999999"   # booth_type 컬럼(더블) 우선


class Mock:
    """운영 DB 대신 쓰는 모의 Supabase 상태 (모두 메모리). 쓰기 테스트는 여기에만 반영."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.created = []
        self.calls = []
        self.listings = [
            {"id": ID1, "title": "베오방음 슈퍼싱글 플러스 방음부스 (2025년 설치)", "brand": "베오방음",
             "width_mm": 2000, "depth_mm": 2000, "height_mm": 2200, "region": "서울", "region_detail": "강남구 역삼동",
             "floor_info": "3층 사무실", "elevator": True, "price": 2900000,
             "description": "[부스 유형: 슈퍼싱글 플러스]\n2025년 3월 설치해 8개월 사용했습니다. 이사로 판매합니다.",
             "photos": ["assets/studio-best-700.webp"], "status": "active",
             "created_at": ago(days=2), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=1), "updated_at": ago(days=1)},
            {"id": ID2, "title": "드림디자인 더블 방음부스 (이중문·이중창)", "brand": "드림디자인",
             "width_mm": 2200, "depth_mm": 2400, "height_mm": 2200, "region": "경기", "region_detail": "성남시 분당구",
             "floor_info": "2층", "elevator": False, "price": 1500000,
             "description": "4면 2중 구조의 더블 부스입니다. 이중문·이중창으로 소리를 막습니다.",
             "photos": ["assets/studio-best-700.webp"], "status": "active",
             "created_at": ago(days=3), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=2), "updated_at": ago(days=2)},
            {"id": ID3, "title": "조용한청년들 방음부스 (이중문·이중창 구성)", "brand": "조용한청년들",
             "width_mm": 1200, "depth_mm": 1000, "height_mm": 2100, "region": "인천", "region_detail": "연수구",
             "floor_info": "1층", "elevator": False, "price": 800000,
             "description": "이중문과 이중창으로 소리를 막은 부스입니다. 상태 양호합니다.",
             "photos": ["assets/studio-best-700.webp"], "status": "reserved",
             "created_at": ago(days=4), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=3), "updated_at": ago(days=3)},
            {"id": ID4, "title": "뮤트홈 슈퍼싱글 부스 팝니다", "brand": "뮤트홈",
             "width_mm": 1500, "depth_mm": 1800, "height_mm": 2100, "region": "대구", "region_detail": "수성구",
             "floor_info": "5층", "elevator": True, "price": 1200000,
             "description": "실사용 1년, 깨끗하게 사용했습니다.",
             "photos": [], "status": "active",
             "created_at": ago(days=5), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=4), "updated_at": ago(days=4)},
            {"id": ID5, "title": "바른방음 부스 (싱글형)", "brand": "바른방음",
             "width_mm": 1100, "depth_mm": 1100, "height_mm": 2000, "region": "서울", "region_detail": "마포구",
             "floor_info": "4층", "elevator": False, "price": 950000,
             "description": "[부스 유형: 싱글]\n개인 연습용으로 사용했습니다.",
             "photos": ["assets/studio-best-700.webp"], "status": "active",
             "created_at": ago(days=6), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=5), "updated_at": ago(days=5)},
            {"id": ID6, "title": "도피오 방음부스 상태 좋습니다", "brand": "도피오",
             "width_mm": 1300, "depth_mm": 1300, "height_mm": 2100, "region": "부산", "region_detail": "해운대구",
             "floor_info": "2층", "elevator": True, "price": 700000,
             "description": "이전 설치 가능합니다.",
             "photos": [], "status": "sold",
             "created_at": ago(days=7), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=6), "updated_at": ago(days=6)},
            {"id": ID7, "title": "쉿방음부스 대형 커스텀 부스", "brand": "쉿방음부스",
             "width_mm": 2500, "depth_mm": 3000, "height_mm": 2300, "region": "경기", "region_detail": "고양시 덕양구",
             "floor_info": "1층", "elevator": False, "price": 4500000,
             "description": "[부스 유형: 기타]\n대형 커스텀 제작 부스입니다.",
             "photos": [], "status": "active",
             "created_at": ago(days=8), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=7), "updated_at": ago(days=7)},
            {"id": ID8, "title": "탐소리큐브 더블 부스 (4면 2중)", "brand": "탐소리큐브",
             "width_mm": 2000, "depth_mm": 2000, "height_mm": 2100, "region": "서울", "region_detail": "송파구",
             "floor_info": "3층", "elevator": True, "price": 3500000,
             "description": "[부스 유형: 슈퍼싱글]\n태그가 제목보다 우선하는지 확인하는 매물입니다.",
             "photos": [], "status": "active",
             "created_at": ago(days=9), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=8), "updated_at": ago(days=8)},
            {"id": ID9, "title": "베오방음 리퍼 부스", "brand": "베오방음", "booth_type": "더블",
             "width_mm": 2200, "depth_mm": 2400, "height_mm": 2150, "region": "경기", "region_detail": "용인시 수지구",
             "floor_info": "2층", "elevator": True, "price": 5200000,
             "description": "전시용 리퍼 상품입니다.",
             "photos": [], "status": "active",
             "created_at": ago(days=10), "previous_price": None, "price_changed_at": None,
             "last_bumped_at": None, "last_refreshed_at": ago(days=9), "updated_at": ago(days=9)},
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

    def rpc(self, name, body):
        self.calls.append((name, body))
        if name in ("market_listings_v2", "market_listings"):
            return [self.public(l) for l in self.listings if l["status"] in ("active", "reserved", "sold")]
        if name in ("market_create_listing_v2", "market_create_listing"):
            p = body.get("p") or {}
            self.created.append({"rpc": name, "p": p})
            return {"ok": True, "id": str(uuid.uuid4()), "manage_token": "b" * 32}
        if name == "market_admin":
            if body.get("p_action") == "list":
                return {"ok": True, "listings": [
                    {"id": l["id"], "title": l["title"], "brand": l["brand"], "booth_type": l.get("booth_type"),
                     "price": l["price"], "region": l["region"], "status": l["status"], "seller_name": "홍길동",
                     "seller_phone": "010-0000-0000", "width_mm": l["width_mm"], "depth_mm": l["depth_mm"],
                     "height_mm": l["height_mm"], "photos": l["photos"], "description": l["description"],
                     "created_at": l["created_at"]} for l in self.listings], "inquiries": []}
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


NAV_JS = """() => {
  const nav = document.querySelector('.nav');
  const links = [...nav.querySelectorAll('a')];
  const r = links.map(a => a.getBoundingClientRect());
  const inner = document.querySelector('.site-head .inner').getBoundingClientRect();
  const cta = document.querySelector('.head-cta').getBoundingClientRect();
  const navR = nav.getBoundingClientRect().right;
  return {
    labels: links.map(a => a.textContent.trim()),
    hrefs: links.map(a => a.getAttribute('href')),
    count: links.length,
    tops: r.map(x => Math.round(x.top)),
    heights: r.map(x => Math.round(x.height)),
    sameLine: Math.max(...r.map(x => Math.round(x.top))) - Math.min(...r.map(x => Math.round(x.top))) <= 1,
    maxH: Math.max(...r.map(x => Math.round(x.height))),
    gapToCta: Math.round(cta.left - navR),
    ctaInside: Math.round(cta.right) <= Math.round(inner.right) + 1,
    navOverflow: nav.scrollWidth - nav.clientWidth,
    docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
  };
}"""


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

        # ================= A) 데스크톱 헤더 1줄 정렬 =================
        for w in (1080, 1180, 1280, 1440):
            ctx = browser.new_context(viewport={"width": w, "height": 900})
            ctx.route("**/*", make_route(mock, base))
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(base + "index.html", wait_until="load")
            time.sleep(0.5)
            m = pg.evaluate(NAV_JS)
            check(f"A{w} 상단 헤더 9개 링크 · 중고마켓 포함", m["count"] == 9 and "중고마켓" in m["labels"] and m["hrefs"][m["labels"].index("중고마켓")] == "#used", str(m["labels"]))
            check(f"A{w} 1줄 정렬(줄바꿈 0 · 높이 ≤46)", m["sameLine"] and m["maxH"] <= 46, f"tops={m['tops']} maxH={m['maxH']}")
            check(f"A{w} CTA 비겹침(gap ≥ 8px) · 헤더 안 넘침", m["gapToCta"] >= 8 and m["ctaInside"] and m["navOverflow"] <= 0, f"gap={m['gapToCta']} navOverflow={m['navOverflow']}")
            check(f"A{w} 가로 넘침 0 · 페이지 오류 0", m["docOverflow"] == 0 and not errs, f"doc={m['docOverflow']} errs={errs[:1]}")
            if w in (1280, 1440, 1080):
                pg.screenshot(path=shot(f"{w}-01-header-nav.png"))
            ctx.close()

        # ================= A2) 1440 데스크톱 중고마켓 =================
        mock.reset()
        ctx = browser.new_context(viewport={"width": 1440, "height": 950})
        ctx.route("**/*", make_route(mock, base))
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(base + "index.html#used", wait_until="load")
        pg.wait_for_selector(".mk-card", timeout=8000)
        time.sleep(0.6)
        pg.locator("#mk-market").scroll_into_view_if_needed()
        time.sleep(0.9)
        df = pg.evaluate("""() => { const fs=[...document.querySelectorAll('.mk-filters .mk-field')].map(f=>{const r=f.getBoundingClientRect();return {l:Math.round(r.left),t:Math.round(r.top),w:Math.round(r.width)}});
            const box=document.querySelector('.mk-filters').getBoundingClientRect();
            return {n: fs.length, rows: [...new Set(fs.map(f=>f.t))].length, widths: fs.map(f=>f.w), boxW: Math.round(box.width), overflow: document.querySelector('.mk-filters').scrollWidth - document.querySelector('.mk-filters').clientWidth}; }""")
        check("A2-1 1440 필터 5열 1줄 · 균등 폭 · 넘침 0", df["n"] == 5 and df["rows"] == 1 and (max(df["widths"]) - min(df["widths"]) <= 2) and df["overflow"] <= 0, json.dumps(df))
        check("A2-2 1440 목록 카드 유형 배지 7개 · 가로 넘침 0", pg.locator(".mk-card .mk-type").count() == 7 and pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        pg.screenshot(path=shot("1440-02-used-filters.png"))
        pg.evaluate("window.scrollBy(0, 420)")
        time.sleep(0.6)
        pg.screenshot(path=shot("1440-03-used-list-cards.png"))
        pg.evaluate("window.scrollTo(0, 0)")
        time.sleep(0.3)
        pg.click(".mk-card .mk-card-btn")
        pg.wait_for_selector("#mk-modal.is-open")
        time.sleep(0.5)
        pg.locator("#mk-modal-body .mk-ref").scroll_into_view_if_needed()
        time.sleep(0.4)
        check("A2-3 1440 상세 모달 — 참고 박스·유형 배지·오류 0", "동급 베오방음 플러스 신규 480만 원부터" in pg.inner_text("#mk-modal-body .mk-ref") and pg.locator("#mk-modal-body .mk-dl .mk-type").count() == 1 and not errs, str(errs[:1]))
        pg.screenshot(path=shot("1440-04-detail-ref.png"))
        ctx.close()

        # ================= B) 390×844 목록 · 필터 · 배지 =================
        mock.reset()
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
        time.sleep(0.9)

        field_count = pg.locator(".mk-filters .mk-field").count()
        type_opts = pg.eval_on_selector_all("#mk-type option", "els => els.map(e => e.textContent.trim())")
        brand_opts = pg.eval_on_selector_all("#mk-brand option", "els => els.map(e => e.textContent.trim())")
        check("B1 필터 5개(브랜드·유형·지역·상태·정렬)", field_count == 5, str(field_count))
        check("B2 유형 필터 옵션 = 전체 유형 + 5종", type_opts == ["전체 유형"] + BOOTH_TYPES, str(type_opts))
        check("B3 브랜드 필터 = 실데이터 9개 순서(뮤트홈·도피오 제거)", brand_opts == ["전체 브랜드"] + BRANDS_NEW, str(brand_opts))

        # 카드별 유형 배지
        cards = pg.evaluate("""() => [...document.querySelectorAll('.mk-card')].map(c => ({
            id: c.querySelector('.mk-card-btn').getAttribute('data-id'),
            type: (c.querySelector('.mk-type') || {}).textContent || '',
            brand: (c.querySelector('.mk-meta span:not(.mk-type):not(.dotsep):not(.loc)') || {}).textContent || '',
            text: c.innerText.replace(/\\n/g, ' | ')
        }))""")
        by_id = {c["id"]: c for c in cards}
        check("B4 카드 9장 렌더", len(cards) == 9, str(len(cards)))
        check("B5 저장 태그 → 배지 '슈퍼싱글 플러스'", by_id.get(ID1, {}).get("type") == "슈퍼싱글 플러스", str(by_id.get(ID1)))
        check("B6 제목 추론 → 배지 '더블'", by_id.get(ID2, {}).get("type") == "더블", str(by_id.get(ID2)))
        check("B7 '이중문·이중창' 매물은 유형 없음(더블 오탐 0)", by_id.get(ID3, {}).get("type") == "", str(by_id.get(ID3)))
        check("B8 '슈퍼싱글' 추론(싱글 아님)", by_id.get(ID4, {}).get("type") == "슈퍼싱글", str(by_id.get(ID4)))
        check("B9 태그 '싱글' · '기타' 그대로 표시", by_id.get(ID5, {}).get("type") == "싱글" and by_id.get(ID7, {}).get("type") == "기타", f"{by_id.get(ID5, {}).get('type')} / {by_id.get(ID7, {}).get('type')}")
        check("B10 구 브랜드(뮤트홈·도피오) 하위 호환 렌더", "뮤트홈" in by_id.get(ID4, {}).get("text", "") and "도피오" in by_id.get(ID6, {}).get("text", ""), by_id.get(ID4, {}).get("text", "")[:40])
        check("B11 태그가 제목보다 우선(ID8=슈퍼싱글) · 컬럼 우선(ID9=더블)", by_id.get(ID8, {}).get("type") == "슈퍼싱글" and by_id.get(ID9, {}).get("type") == "더블", f"{by_id.get(ID8, {}).get('type')} / {by_id.get(ID9, {}).get('type')}")
        check("B12 유형 불명 카드 배지 없음(ID3·ID6)", pg.locator(".mk-card .mk-type").count() == 7, str(pg.locator(".mk-card .mk-type").count()))
        check("B13 저장 태그 원문이 카드에 보이지 않음", "[부스 유형" not in pg.inner_text("#mk-market"))
        check("B14 390 목록 가로 넘침 0", pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        pg.screenshot(path=shot("390-01-list-type-badges.png"))
        pg.evaluate("window.scrollBy(0, 430)")
        time.sleep(0.6)
        pg.screenshot(path=shot("390-01b-list-cards.png"))
        pg.evaluate("window.scrollTo(0, 0)")
        time.sleep(0.3)

        # 유형 필터 동작
        pg.select_option("#mk-type", "슈퍼싱글 플러스")
        time.sleep(0.3)
        ids = pg.eval_on_selector_all(".mk-card .mk-card-btn", "els => els.map(e => e.getAttribute('data-id'))")
        check("B15 유형 필터 '슈퍼싱글 플러스' → 1건", ids == [ID1], str(ids))
        pg.screenshot(path=shot("390-02-filter-super-single-plus.png"))
        pg.select_option("#mk-type", "슈퍼싱글")
        time.sleep(0.3)
        ids = pg.eval_on_selector_all(".mk-card .mk-card-btn", "els => els.map(e => e.getAttribute('data-id'))")
        check("B16 유형 필터 '슈퍼싱글' → ID4·ID8 (ID1·ID2 제외)", sorted(ids) == sorted([ID4, ID8]), str(ids))
        pg.select_option("#mk-type", "더블")
        time.sleep(0.3)
        ids = pg.eval_on_selector_all(".mk-card .mk-card-btn", "els => els.map(e => e.getAttribute('data-id'))")
        check("B17 유형 필터 '더블' → ID2·ID9", sorted(ids) == sorted([ID2, ID9]), str(ids))
        pg.select_option("#mk-type", "기타")
        time.sleep(0.3)
        ids = pg.eval_on_selector_all(".mk-card .mk-card-btn", "els => els.map(e => e.getAttribute('data-id'))")
        check("B18 유형 필터 '기타' → ID7만(유형 없는 매물 제외)", ids == [ID7], str(ids))
        pg.select_option("#mk-type", "싱글")
        time.sleep(0.3)
        ids = pg.eval_on_selector_all(".mk-card .mk-card-btn", "els => els.map(e => e.getAttribute('data-id'))")
        check("B19 유형 필터 '싱글' → ID5만", ids == [ID5], str(ids))
        pg.select_option("#mk-type", "")
        time.sleep(0.3)
        check("B20 유형 필터 '전체 유형' 복귀 → 9건", pg.locator(".mk-card").count() == 9, str(pg.locator(".mk-card").count()))

        # 모바일 필터 그리드: 2열 · 마지막(정렬) 한 줄 전체
        fl = pg.evaluate("""() => { const fs=[...document.querySelectorAll('.mk-filters .mk-field')].map(f=>{const r=f.getBoundingClientRect();return {l:Math.round(r.left),t:Math.round(r.top),w:Math.round(r.width)}});
            const box=document.querySelector('.mk-filters').getBoundingClientRect();
            return {fs, boxW: Math.round(box.width), tops: [...new Set(fs.map(f=>f.t))].length, lastW: fs[fs.length-1].w}; }""")
        check("B21 390 필터 2열(3줄) · 정렬은 한 줄 전체", fl["tops"] == 3 and abs(fl["lastW"] - fl["boxW"]) <= 1, json.dumps(fl, ensure_ascii=False))
        touch = pg.evaluate("""() => [...document.querySelectorAll('.mk-filters select')].map(s => Math.round(s.getBoundingClientRect().height))""")
        check("B22 필터 select 높이 44px 이상", all(h >= 44 for h in touch), str(touch))

        # ================= C) 상세 모달 =================
        pg.click(f'.mk-card-btn[data-id="{ID1}"]')
        pg.wait_for_selector("#mk-modal.is-open")
        time.sleep(0.5)
        body = pg.inner_text("#mk-modal-body")
        dts = pg.eval_on_selector_all("#mk-modal-body .mk-dl dt", "els => els.map(e => e.textContent.trim())")
        check("C1 상세 사양 줄에 '부스 유형' + 배지", dts[:2] == ["부스 유형", "브랜드"] and pg.locator("#mk-modal-body .mk-dl dd .mk-type").inner_text() == "슈퍼싱글 플러스", str(dts[:3]))
        check("C2 모달 상단 상태줄에 유형 포함", "슈퍼싱글 플러스" in pg.inner_text("#mk-modal-desc"), pg.inner_text("#mk-modal-desc"))
        ref = pg.inner_text("#mk-modal-body .mk-ref")
        check("C3 참고 박스 — 동급 베오방음 플러스 신규 480만 원부터", "동급 베오방음 플러스 신규 480만 원부터" in ref, ref.replace("\n", " | "))
        check("C4 참고 박스 — 부가세 포함 · 2,000 × 2,000 기준", "부가세 포함 · 2,000 × 2,000 기준" in ref)
        check("C5 참고 박스 — 이전설치 별도 · 현장 조건 변동 문구", "해체·운반·재설치 비용 별도" in ref and "거리·층수·사다리차 등 현장 조건에 따라 변동" in ref)
        check("C6 참고 박스 — 차액 참고(약 190만 원 차이 · 이전설치비 제외)", "약 190만 원 차이" in ref and "이전설치비 제외" in ref, ref.replace("\n", " | "))
        check("C7 참고 박스 링크 — quote.html?spec=ssp · relocation.html", pg.locator('#mk-modal-body .mk-ref-links a[href="quote.html?spec=ssp"]').count() == 1 and pg.locator('#mk-modal-body .mk-ref-links a[href="relocation.html"]').count() == 1)
        check("C8 상세 설명에 저장 태그 원문 비노출", "[부스 유형" not in body and "2025년 3월 설치" in body)
        pg.locator("#mk-modal-body .mk-ref").scroll_into_view_if_needed()
        time.sleep(0.4)
        pg.screenshot(path=shot("390-03-detail-ref-plus.png"))
        pg.click("#mk-modal-x")
        time.sleep(0.45)

        # 싱글(태그) → 최소 등급 기준
        pg.click(f'.mk-card-btn[data-id="{ID5}"]')
        pg.wait_for_selector("#mk-modal.is-open")
        time.sleep(0.4)
        ref5 = pg.inner_text("#mk-modal-body .mk-ref")
        check("C9 싱글 참고 — 베오방음 최소 등급(슈퍼싱글) 신규 310만 원부터 · 차이 215만 원", "베오방음 최소 등급(슈퍼싱글) 신규 310만 원부터" in ref5 and "약 215만 원 차이" in ref5, ref5.replace("\n", " | "))
        check("C10 타사 매물 안내 — 베오방음 신규 시작가 기준 문구", "타사 브랜드 매물 — 베오방음 신규 시작가 기준" in ref5 and "(베오방음 신규 시작가 기준)" in ref5)
        pg.click("#mk-modal-x")
        time.sleep(0.45)

        # 더블(제목 추론) → 750만
        pg.click(f'.mk-card-btn[data-id="{ID2}"]')
        pg.wait_for_selector("#mk-modal.is-open")
        time.sleep(0.4)
        ref2 = pg.inner_text("#mk-modal-body .mk-ref")
        check("C11 더블 참고 — 동급 베오방음 더블 신규 750만 원부터 (2,200 × 2,400)", "동급 베오방음 더블 신규 750만 원부터" in ref2 and "2,200 × 2,400 기준" in ref2, ref2.replace("\n", " | "))
        check("C12 더블 차액 600만 원 · 링크 spec=double", "약 600만 원 차이" in ref2 and pg.locator('#mk-modal-body .mk-ref-links a[href="quote.html?spec=double"]').count() == 1)
        pg.click("#mk-modal-x")
        time.sleep(0.45)

        # 유형 불명 → 신규 시작가 줄 없음
        pg.click(f'.mk-card-btn[data-id="{ID3}"]')
        pg.wait_for_selector("#mk-modal.is-open")
        time.sleep(0.4)
        ref3 = pg.inner_text("#mk-modal-body .mk-ref")
        check("C13 유형 불명 — 신규 시작가 줄 생략 · 이전설치 별도·변동 문구만", "만 원부터" not in ref3 and "차이" not in ref3 and "해체·운반·재설치 비용 별도" in ref3 and "현장 조건에 따라 변동" in ref3, ref3.replace("\n", " | "))
        check("C14 유형 불명 — 링크 quote.html(기본) · relocation.html", pg.locator('#mk-modal-body .mk-ref-links a[href="quote.html"]').count() == 1 and pg.locator('#mk-modal-body .mk-ref-links a[href="relocation.html"]').count() == 1)
        check("C15 유형 불명 — 사양 줄에 부스 유형 없음", "부스 유형" not in pg.inner_text("#mk-modal-body .mk-dl"))
        pg.locator("#mk-modal-body .mk-ref").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("390-04-detail-ref-unknown.png"))
        pg.click("#mk-modal-x")
        time.sleep(0.45)

        # 기타(태그) → 시작가 줄 없음
        pg.click(f'.mk-card-btn[data-id="{ID7}"]')
        pg.wait_for_selector("#mk-modal.is-open")
        time.sleep(0.4)
        ref7 = pg.inner_text("#mk-modal-body .mk-ref")
        check("C16 기타 유형 — 신규 시작가 생략 · '기타' 배지 표시", "만 원부터" not in ref7 and pg.locator("#mk-modal-body .mk-dl dd .mk-type").inner_text() == "기타", ref7.replace("\n", " | "))
        pg.click("#mk-modal-x")
        time.sleep(0.45)

        # 가격이 신규 시작가보다 높으면 차액 줄 없음 (ID8 슈퍼싱글 350만 > 310만)
        pg.click(f'.mk-card-btn[data-id="{ID8}"]')
        pg.wait_for_selector("#mk-modal.is-open")
        time.sleep(0.4)
        ref8 = pg.inner_text("#mk-modal-body .mk-ref")
        check("C17 매물가가 신규 시작가 이상 → 차액 줄 없음(310만 · 차이 없음)", "동급 베오방음 신규 310만 원부터" in ref8 and "차이" not in ref8, ref8.replace("\n", " | "))
        pg.click("#mk-modal-x")
        time.sleep(0.45)

        # 공개 문구 금지어 10종 — 참고 박스·모달에 없음
        all_ref = " ".join(pg.eval_on_selector_all(".mk-ref", "els => els.map(e => e.textContent)"))
        all_modal = pg.inner_text("#mk-modal-body") if pg.locator("#mk-modal-body").count() else ""
        bad = [w for w in FORBIDDEN if w in all_ref or w in all_modal]
        check("C18 참고 박스·모달 금지어 10종 0건", not bad, str(bad))

        # ================= D) 등록 폼 =================
        pg.click("#mk-register")
        pg.wait_for_selector("#rg-form")
        time.sleep(0.4)
        rg_type = pg.eval_on_selector_all("#rg-type option", "els => els.map(e => e.textContent.trim())")
        rg_brand = pg.eval_on_selector_all("#rg-brand option", "els => els.map(e => e.textContent.trim())")
        check("D1 등록 폼 부스 유형 = 선택 안 함 + 5종", rg_type == ["선택 안 함"] + BOOTH_TYPES, str(rg_type))
        check("D2 등록 폼 브랜드 = 실데이터 9개(기본 드림디자인)", rg_brand == BRANDS_NEW and pg.input_value("#rg-brand") == "드림디자인", pg.input_value("#rg-brand"))
        hint = pg.inner_text("#rg-form .mk-row:has(#rg-price) .mk-label:has(#rg-price) .mk-hint")
        check("D3 희망가 힌트 문구", "구매자 부담 이전설치비(거리·층수별 변동)를 고려해 책정하시면 거래가 빠릅니다." in hint, hint.replace("\n", " | "))
        check("D4 유형 미선택 시 신규 시작가 힌트 숨김", pg.locator("#rg-type-ref").is_hidden())
        pg.select_option("#rg-type", "더블")
        time.sleep(0.2)
        ref_hint = pg.inner_text("#rg-type-ref")
        check("D5 유형 선택 → 신규 시작가 힌트(더블 750만 · 2,200 × 2,400)", ref_hint == "참고 · 동급 베오방음 더블 신규 750만 원부터 (부가세 포함 · 2,200 × 2,400 기준)", ref_hint)
        pg.locator("#rg-type").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("390-05-register-form.png"))
        pg.locator("#rg-price").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("390-06-register-price-hint.png"))
        pg.select_option("#rg-type", "슈퍼싱글 플러스")
        time.sleep(0.2)
        check("D6 유형 변경 → 힌트 갱신(플러스 480만 · 2,000 × 2,000)", pg.inner_text("#rg-type-ref") == "참고 · 동급 베오방음 플러스 신규 480만 원부터 (부가세 포함 · 2,000 × 2,000 기준)", pg.inner_text("#rg-type-ref"))
        pg.select_option("#rg-type", "싱글")
        time.sleep(0.2)
        check("D7 싱글 힌트 — 최소 등급(슈퍼싱글) 310만 원부터", pg.inner_text("#rg-type-ref") == "참고 · 베오방음 최소 등급(슈퍼싱글) 신규 310만 원부터 (부가세 포함 · 1,500 × 1,800 기준)", pg.inner_text("#rg-type-ref"))

        # 등록 저장(모의) — 설명 첫 줄에 저장 태그
        pg.select_option("#rg-type", "더블")
        pg.fill("#rg-title", "테스트 매물 — 드림디자인 더블")
        pg.fill("#rg-w", "2200"); pg.fill("#rg-d", "2400"); pg.fill("#rg-h", "2200")
        pg.fill("#rg-price", "180")
        pg.fill("#rg-desc", "이사로 판매합니다. 상태 좋습니다.")
        pg.fill("#rg-name", "홍길동")
        pg.fill("#rg-contact", "01012345678")
        pg.fill("#rg-pin", "1234")
        pg.check("#rg-agree")
        pg.click("#rg-submit")
        pg.wait_for_selector("#mk-modal-body .mk-done", timeout=6000)
        time.sleep(0.3)
        sent = mock.created[-1]["p"] if mock.created else {}
        check("D8 등록 저장 payload — 설명 첫 줄 '[부스 유형: 더블]' 태그", sent.get("description", "").startswith("[부스 유형: 더블]\n") and "이사로 판매합니다." in sent.get("description", ""), sent.get("description", "")[:60].replace("\n", "\\n"))
        check("D9 등록 payload에 DB에 없는 키를 새로 보내지 않음(booth_type 키 없음)", "booth_type" not in sent, str(sorted(sent.keys())))
        check("D10 등록 완료 화면 정상", "등록이 접수됐습니다" in pg.inner_text("#mk-modal-body"))
        pg.screenshot(path=shot("390-07-register-done.png"))
        pg.click("#mk-modal-body [data-mk-close]")
        time.sleep(0.45)
        rg_all = pg.evaluate("""() => document.getElementById('used').innerText""")
        bad2 = [w for w in FORBIDDEN if w in rg_all]
        check("D11 #used 섹션 공개 문구 금지어 10종 0건", not bad2, str(bad2))
        check("D12 390 페이지 오류 0", not errs, str(errs[:2]))
        ctx.close()

        # ================= E) 390 모바일 메뉴 =================
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        ctx.route("**/*", make_route(mock, base))
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(base + "index.html", wait_until="load")
        time.sleep(0.5)
        pg.click("#burger")
        pg.wait_for_selector("#menu.open")
        time.sleep(0.9)
        items = pg.evaluate("""() => [...document.querySelectorAll('.menu-nav .menu-item')].map(a => ({no: a.querySelector('i').textContent.trim(), label: a.querySelector('b').textContent.trim(), em: a.querySelector('em').textContent.trim(), href: a.getAttribute('href'), i: a.style.getPropertyValue('--i')}))""")
        check("E1 메뉴 6개 · 01~06 번호 · --i 0~5", len(items) == 6 and [x["no"] for x in items] == ["01", "02", "03", "04", "05", "06"] and [x["i"] for x in items] == ["0", "1", "2", "3", "4", "5"], str([(x["no"], x["label"], x["i"]) for x in items]))
        check("E2 5번째 '중고마켓' #used · Used Market", items[4]["label"] == "중고마켓" and items[4]["href"] == "#used" and items[4]["em"] == "Used Market", str(items[4]))
        last = pg.evaluate("""() => { const a = [...document.querySelectorAll('.menu-nav .menu-item')].pop().getBoundingClientRect(); return {bottom: Math.round(a.bottom), vh: window.innerHeight}; }""")
        check("E3 390 메뉴 6개 모두 화면 안(스크롤 없이 보임)", last["bottom"] <= last["vh"], json.dumps(last))
        pg.screenshot(path=shot("390-08-menu-open.png"))
        pg.click('.menu-nav .menu-item[href="#used"]')
        time.sleep(1.4)
        closed = pg.evaluate("() => ({open: document.body.classList.contains('menu-open'), hash: location.hash, y: Math.round(window.scrollY), usedTop: Math.round(document.getElementById('used').getBoundingClientRect().top), vh: window.innerHeight})")
        check("E4 중고마켓 클릭 → 메뉴 닫힘 + #used 이동", (not closed["open"]) and closed["hash"] == "#used" and closed["y"] > 500 and closed["usedTop"] < closed["vh"], json.dumps(closed))
        check("E5 390 메뉴 상호작용 오류 0", not errs, str(errs[:2]))
        ctx.close()

        # ================= F) 360×800 =================
        ctx = browser.new_context(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True)
        ctx.route("**/*", make_route(mock, base))
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(base + "index.html#used", wait_until="load")
        pg.wait_for_selector(".mk-card", timeout=8000)
        time.sleep(0.4)
        pg.locator("#mk-market").scroll_into_view_if_needed()
        time.sleep(0.7)
        check("F1 360 가로 넘침 0", pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        fl6 = pg.evaluate("""() => { const fs=[...document.querySelectorAll('.mk-filters .mk-field')].map(f=>{const r=f.getBoundingClientRect();return {t:Math.round(r.top),w:Math.round(r.width)}});
            const box=document.querySelector('.mk-filters').getBoundingClientRect();
            return {tops:[...new Set(fs.map(f=>f.t))].length, lastW: fs[fs.length-1].w, boxW: Math.round(box.width), cols: fs.filter(f=>f.t===fs[0].t).length}; }""")
        check("F2 360 필터 2열 · 정렬 한 줄 전체", fl6["cols"] == 2 and fl6["tops"] == 3 and abs(fl6["lastW"] - fl6["boxW"]) <= 1, json.dumps(fl6))
        pg.screenshot(path=shot("360-01-list-filters.png"))
        pg.evaluate("window.scrollBy(0, 420)")
        time.sleep(0.6)
        pg.screenshot(path=shot("360-01b-list-cards.png"))
        pg.evaluate("window.scrollTo(0, 0)")
        time.sleep(0.3)
        pg.click(f'.mk-card-btn[data-id="{ID1}"]')
        pg.wait_for_selector("#mk-modal.is-open")
        time.sleep(0.5)
        pg.locator("#mk-modal-body .mk-ref").scroll_into_view_if_needed()
        time.sleep(0.4)
        s_ov = pg.evaluate("""() => { const b=document.getElementById('mk-modal-body'); const s=document.querySelector('#mk-modal .mk-sheet'); return {doc: document.documentElement.scrollWidth-document.documentElement.clientWidth, body: b.scrollWidth-b.clientWidth, sheet: s.scrollWidth-s.clientWidth}; }""")
        check("F3 360 상세 시트 가로 넘침 0", s_ov["doc"] == 0 and s_ov["body"] <= 0 and s_ov["sheet"] <= 0, json.dumps(s_ov))
        check("F4 360 상세 — 참고 박스·유형 배지 표시", "동급 베오방음 플러스 신규 480만 원부터" in pg.inner_text("#mk-modal-body .mk-ref") and pg.locator("#mk-modal-body .mk-dl .mk-type").count() == 1)
        small = pg.evaluate("""() => { const out=[]; document.querySelectorAll('#mk-modal-body .mk-ref-links a, #mk-modal-x, #mk-modal-body select').forEach(el=>{const r=el.getBoundingClientRect(); if(r.width===0||r.height===0) return; if(r.height<44) out.push({t:(el.textContent||el.id||'').trim().slice(0,16), h:Math.round(r.height)});}); return out; }""")
        check("F5 360 상세 터치 영역 44px 이상(참고 링크·닫기·select)", len(small) == 0, json.dumps(small[:4], ensure_ascii=False))
        pg.screenshot(path=shot("360-02-detail-ref.png"))
        pg.click("#mk-modal-x")
        time.sleep(0.45)
        pg.click("#mk-register")
        pg.wait_for_selector("#rg-form")
        time.sleep(0.4)
        pg.select_option("#rg-type", "슈퍼싱글 플러스")
        time.sleep(0.2)
        pg.locator("#rg-type").scroll_into_view_if_needed()
        time.sleep(0.3)
        r_ov = pg.evaluate("""() => { const f=document.getElementById('rg-form'); return {form: f.scrollWidth-f.clientWidth, doc: document.documentElement.scrollWidth-document.documentElement.clientWidth}; }""")
        check("F6 360 등록 폼 가로 넘침 0", r_ov["form"] <= 0 and r_ov["doc"] == 0, json.dumps(r_ov))
        pg.locator("#rg-price").scroll_into_view_if_needed()
        time.sleep(0.3)
        pg.screenshot(path=shot("360-03-register-hint.png"))
        check("F7 360 오류 0", not errs, str(errs[:2]))
        ctx.close()

        # 360 메뉴 열림
        ctx = browser.new_context(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True)
        ctx.route("**/*", make_route(mock, base))
        pg = ctx.new_page()
        pg.goto(base + "index.html", wait_until="load")
        time.sleep(0.5)
        pg.click("#burger")
        pg.wait_for_selector("#menu.open")
        time.sleep(0.9)
        last = pg.evaluate("""() => { const a=[...document.querySelectorAll('.menu-nav .menu-item')].pop().getBoundingClientRect(); const m=document.querySelector('.menu'); return {bottom: Math.round(a.bottom), vh: window.innerHeight, scrollable: m.scrollHeight > m.clientHeight}; }""")
        check("F8 360 메뉴 6개 화면 안(마지막 항목 하단 ≤ 800)", last["bottom"] <= last["vh"], json.dumps(last))
        pg.screenshot(path=shot("360-04-menu-open.png"))
        ctx.close()

        # ================= G) admin.html =================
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
        check("G1 admin 중고 매물 카드 — 유형 칩(유형 슈퍼싱글 플러스 · 더블 · 싱글 · 기타)", "유형 슈퍼싱글 플러스" in app and "유형 더블" in app and "유형 싱글" in app and "유형 기타" in app, app[:200].replace("\n", " | "))
        check("G2 admin — 설명 저장 태그 원문 비노출", "[부스 유형" not in app and "2025년 3월 설치해" in app)
        check("G3 admin — '이중문·이중창' 매물 유형 칩 없음(오탐 0)", pa.locator('.qsheet:has-text("조용한청년들 방음부스") .qs-meta span:has-text("유형 ")').count() == 0)
        check("G4 admin 오류 0", not e4, str(e4[:2]))
        pa.locator('.qsheet:has-text("베오방음 슈퍼싱글 플러스")').first.scroll_into_view_if_needed()
        time.sleep(0.3)
        pa.screenshot(path=shot("390-09-admin-market-type.png"))
        ctx.close()

        browser.close()

    print("\n==== RESULT ====")
    print(f"PASS {len(PASS)} · FAIL {len(FAIL)}")
    for f in FAIL:
        print("  FAIL:", f)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())

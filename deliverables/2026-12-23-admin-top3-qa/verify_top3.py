# -*- coding: utf-8 -*-
"""2026-12-23 · 관리자 TOP 3 검증 (헤더 다이어트 · 이전설치 목록 접기/하이픈 검색 · 견적서 1원 오차)
운영 DB 무접촉 — Supabase RPC 전부 모의(route) · 로컬 정적 서버로 admin.html 구동.
390×844 / 1440×900 두 뷰포트. --site 로 옛 admin.html(origin/main)과 비교 측정 가능.
사용: python3 verify_top3.py [--site /workspace/beosoundproof] [--out DIR] [--mode after|before]
"""
import argparse, functools, http.server, json, os, re, socketserver, sys, threading
from playwright.sync_api import sync_playwright

REPO = "/workspace/beosoundproof"
OUT = "/workspace/deliverables/2026-12-23-admin-top3-qa"

# --- id ---
A150 = "a0000001-0000-4000-8000-000000000001"   # 총액 1,150,000 기준 메모
A100 = "a0000001-0000-4000-8000-000000000002"   # 1,000,000
A132 = "a0000001-0000-4000-8000-000000000003"   # 1,320,000
A99  = "a0000001-0000-4000-8000-000000000004"   # 990,000
A250 = "a0000001-0000-4000-8000-000000000005"   # 2,500,000
ACASH= "a0000001-0000-4000-8000-000000000006"   # 현금결제 1,000,000 (부가세 0)
PSUP = "a0000001-0000-4000-8000-000000000007"   # 기기 저장: 공급가액 기준 1,045,455
PTOT = "a0000001-0000-4000-8000-000000000008"   # 기기 저장: 총액 기준 1,150,000
PCASH= "a0000001-0000-4000-8000-000000000009"   # 기기 저장: 총액 기준 현금결제 1,000,000
NEW_ID = "33333333-3333-4333-8333-333333333333"
NEWOFFER_ID = "55555555-5555-4555-8555-555555555555"
TALK_ID = "44444444-4444-4444-8444-444444444444"
MAIN_ID = "11111111-1111-4111-8111-111111111111"
UNDATED_ID = "22222222-2222-4222-8222-222222222222"
DONE_ID = "66666666-6666-4666-8666-666666666666"
FILLERS = ["f0000001-0000-4000-8000-00000000000%d" % i for i in range(1, 6)]
ITIME = "99999999-9999-4999-8999-999999999999"   # 이수연 — 인천 계양→경기 이천 12-26 · 설치 시간이 비어 있음

EXPECT = {
    "금액150만": dict(card=1150000, supply=1045455, vat=104545),
    "금액100만": dict(card=1000000, supply=909091, vat=90909),
    "금액132만": dict(card=1320000, supply=1200000, vat=120000),
    "금액99만":  dict(card=990000, supply=900000, vat=90000),
    "금액250만": dict(card=2500000, supply=2272727, vat=227273),
    "현금100만": dict(card=1000000, supply=1000000, vat=0),
    "파이프공급": dict(card=1150001, supply=1045455, vat=104546),   # 공급가액 기준: round(1,045,455×10%)=104,546
    "파이프총액": dict(card=1150000, supply=1045455, vat=104545),
    "파이프현금": dict(card=1000000, supply=1000000, vat=0),
}

INIT = (
    "localStorage.setItem('beo_relocation_admin_key','TESTKEY');"
    "localStorage.setItem('beo_market_admin_key','TESTKEY');"
    "localStorage.setItem('beo-pipeline-v1', JSON.stringify({"
    "'" + PSUP + "': {supply: 1045455, amtBase: 'supply', pay: '세금계산서'},"
    "'" + PTOT + "': {total: 1150000, amtBase: 'total', supply: '', pay: '카드결제'},"
    "'" + PCASH + "': {total: 1000000, amtBase: 'total', supply: '', pay: '현금결제'},"
    "'" + ITIME + "': {installDate: '2026-12-26', installTime: ''}"
    "}));"
)


def qbase(qid, created, updated, name, phone, status, memo, from_r="", to_r="",
          desired=None, brand="타사부스", booth="슈퍼싱글", w=1800, d=1800, h=2280):
    return {
        "id": qid, "created_at": created, "updated_at": updated, "status": status,
        "customer_name": name, "customer_phone": phone,
        "brand": brand, "booth_type": booth, "width_mm": w, "depth_mm": d, "height_mm": h,
        "from_region": from_r, "from_floor": "3층", "from_elevator": "있음",
        "to_region": to_r, "to_floor": "2층", "to_elevator": "없음",
        "desired_date": desired, "date_flexible": False, "memo": memo, "photos": [],
    }


def money_memo(supply, vat, total, pay="세금계산서"):
    return ("[구분] 이전설치\n[진행]상담중\n[금액]공급가액 %s / 부가세 %s / 합계 %s\n[결제·증빙] %s\n"
            "고객 메모 원문 — 주차 가능") % (format(supply, ","), format(vat, ","), format(total, ","), pay)


def build_quotes():
    qs = []
    # --- 금액 검증용 9건 (최신순 맨 앞) ---
    qs.append(qbase(A150, "2026-12-23T02:00:00+00:00", "2026-12-23T02:00:00+00:00", "금액150만", "01034151111",
                    "contacted", money_memo(1045455, 104545, 1150000), "서울 강남구 테헤란로 1", "경기 김포시 장기동 5"))
    qs.append(qbase(A100, "2026-12-23T01:55:00+00:00", "2026-12-23T01:55:00+00:00", "금액100만", "010-2222-1001",
                    "contacted", money_memo(909091, 90909, 1000000), "서울 송파구 잠실동 1", "경기 성남시 분당구 2"))
    qs.append(qbase(A132, "2026-12-23T01:50:00+00:00", "2026-12-23T01:50:00+00:00", "금액132만", "010-2222-1322",
                    "contacted", money_memo(1200000, 120000, 1320000), "서울 마포구 합정동 1", "서울 은평구 2"))
    qs.append(qbase(A99, "2026-12-23T01:45:00+00:00", "2026-12-23T01:45:00+00:00", "금액99만", "010-2222-0990",
                    "contacted", money_memo(900000, 90000, 990000), "인천 계양구 1", "경기 부천시 2"))
    qs.append(qbase(A250, "2026-12-23T01:40:00+00:00", "2026-12-23T01:40:00+00:00", "금액250만", "010-2222-2500",
                    "contacted", money_memo(2272727, 227273, 2500000), "서울 강서구 1", "경기 고양시 2"))
    qs.append(qbase(ACASH, "2026-12-23T01:35:00+00:00", "2026-12-23T01:35:00+00:00", "현금100만", "010-2222-5000",
                    "contacted", money_memo(1000000, 0, 1000000, "현금결제"), "서울 강남구 역삼동 1", "경기 수원시 영통구 2"))
    qs.append(qbase(PSUP, "2026-12-23T01:30:00+00:00", "2026-12-23T01:30:00+00:00", "파이프공급", "010-2222-7001",
                    "contacted", "[구분] 이전설치\n[진행]상담중\n기기 저장 금액 — 공급가액 기준",
                    "서울 강남구 1", "경기 김포시 2"))
    qs.append(qbase(PTOT, "2026-12-23T01:25:00+00:00", "2026-12-23T01:25:00+00:00", "파이프총액", "010-2222-7002",
                    "contacted", "[구분] 이전설치\n[진행]상담중\n기기 저장 금액 — 총액 기준",
                    "서울 강남구 1", "경기 김포시 2"))
    qs.append(qbase(PCASH, "2026-12-23T01:20:00+00:00", "2026-12-23T01:20:00+00:00", "파이프현금", "010-2222-7003",
                    "contacted", "[구분] 이전설치\n[진행]상담중\n기기 저장 금액 — 총액 기준 현금결제",
                    "서울 강남구 1", "경기 김포시 2"))
    # --- 신규(자동 펼침 대상) 5건 ---
    for i, qid in enumerate(FILLERS, 1):
        qs.append(qbase(qid, "2026-12-22T2%d:00:00+00:00" % min(9, 4 + i), "2026-12-22T23:00:00+00:00",
                        "신규접수%d" % i, "010-3333-000%d" % i, "new",
                        "[구분] 이전설치\n[진행]신규\n[설치일]2026-12-%02d 09:00\n창문 있는 방 %d" % (24 + i, i),
                        "서울 마포구 합정동 %d" % i, "서울 은평구 %d" % i, desired="2026-12-%02d" % (24 + i)))
    # --- #207 검증용 기본 6건 ---
    qs.append(qbase(MAIN_ID, "2026-12-18T01:00:00+00:00", "2026-12-22T02:00:00+00:00", "김테스트", "010-1111-2222",
                    "contacted",
                    "[구분] 이전설치\n[진행]예약확정\n[설치일]2026-12-26 09:00\n"
                    "[금액]공급가액 1,000,000 / 부가세 100,000 / 합계 1,100,000\n"
                    "[결제·증빙] 세금계산서\n[제시] 제시 1,100,000 · 확정 1,000,000 · 2026-12-22 · 메모: 테스트 견적\n"
                    "고객 메모 원문 — 주차 가능",
                    "서울 강남구 테헤란로 1", "경기 김포시 장기동 5"))
    qs.append(qbase(UNDATED_ID, "2026-12-18T03:00:00+00:00", "2026-12-19T03:00:00+00:00", "미정이", "010-2222-3333",
                    "contacted", "[구분] 이전설치\n[진행]예약확정\n[금액]공급가액 800,000 / 부가세 80,000 / 합계 880,000",
                    "서울 송파구 잠실동 1", "경기 성남시 분당구 2"))
    qs.append(qbase(NEW_ID, "2026-12-22T23:00:00+00:00", "2026-12-22T23:00:00+00:00", "신규문의", "010-3333-4444",
                    "new", "[구분] 이전설치\n\n창문 있는 방", "서울 마포구 합정동 1", "서울 은평구 2"))
    qs.append(qbase(TALK_ID, "2026-12-19T01:00:00+00:00", "2026-12-21T05:00:00+00:00", "상담중이", "010-4444-5555",
                    "contacted",
                    "[구분] 이전설치\n[진행]상담중\n[제시] 제시 900,000 · 2026-12-21 · 메모: 1차 안내",
                    "서울 강남구 역삼동 1", "경기 수원시 영통구 2"))
    qs.append(qbase(NEWOFFER_ID, "2026-12-20T01:00:00+00:00", "2026-12-20T06:00:00+00:00", "제시했음", "010-5555-6666",
                    "new", "[구분] 이전설치\n[제시] 제시 750,000 · 2026-12-20 · 메모: 화요일 가능",
                    "인천 계양구 1", "경기 부천시 2"))
    qs.append(qbase(DONE_ID, "2026-12-10T01:00:00+00:00", "2026-12-10T01:00:00+00:00", "끝난이", "010-6666-7777",
                    "done", "[구분] 이전설치\n[진행]설치 완료\n[설치일]2026-12-20 09:00",
                    "서울 강서구 1", "경기 고양시 2"))
    qs.sort(key=lambda q: q["created_at"], reverse=True)
    return qs


def itime_quote():
    """2026-12-23 대표 라이브 확인 — 이수연 고객(인천 계양→경기 이천, 12/26).
    메모 [설치일]에 시간이 없고 기기 저장 installTime도 빈 문자열 → 기본 09:00 도착 기준으로 계산돼야 한다."""
    return qbase(ITIME, "2026-12-20T01:00:00+00:00", "2026-12-20T01:00:00+00:00", "이수연", "010-9999-0000",
                 "contacted",
                 "[구분] 이전설치\n[진행]예약확정\n[설치일]2026-12-26\n"
                 "[금액]공급가액 1,000,000 / 부가세 100,000 / 합계 1,100,000\n[결제·증빙] 세금계산서",
                 "인천 계양구 1", "경기 이천시 2", desired="2026-12-26")


STATE = {"quotes": [], "reqs": []}


def handle_rpc(route, request):
    url = request.url
    fn = url.rsplit("/rpc/", 1)[-1].split("?")[0]
    try:
        body = json.loads(request.post_data or "{}")
    except Exception:
        body = {}
    STATE["reqs"].append({"fn": fn})
    if fn == "relocation_admin":
        act = body.get("p_action")
        p = body.get("p_payload") or {}
        if act == "list":
            resp = {"ok": True, "quotes": STATE["quotes"]}
        elif act == "update":
            for q in STATE["quotes"]:
                if str(q.get("id")) == str(p.get("id")):
                    for k, v in p.items():
                        if k != "id":
                            q[k] = v
                    break
            resp = {"ok": True}
        else:
            resp = {"ok": True}
    elif fn == "market_admin":
        resp = {"ok": True, "listings": [], "inquiries": []}
    elif fn == "price_admin":
        resp = {"ok": True, "base": {}}
    elif fn == "care_admin":
        resp = {"ok": True, "orders": [], "inquiries": []}
    else:
        resp = {"ok": True}
    route.fulfill(status=200, content_type="application/json", body=json.dumps(resp, ensure_ascii=False))


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(directory):
    handler = functools.partial(QuietHandler, directory=directory)
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


class Checks:
    def __init__(self, tag):
        self.tag = tag
        self.ok = []
        self.fail = []

    def must(self, cond, msg, detail=""):
        if cond:
            self.ok.append(msg)
        else:
            self.fail.append(msg + ((" — " + str(detail)) if detail else ""))
        return bool(cond)


def flat(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()


def num(t):
    m = re.search(r"([\d,]+)", str(t or ""))
    return int(m.group(1).replace(",", "")) if m else None


def setup_page(ctx, page, log):
    def handler(route, request):
        url = request.url
        if url.startswith("http://127.0.0.1"):
            route.continue_()
        elif "supabase.co" in url:
            handle_rpc(route, request)
        elif "open-meteo.com" in url:
            route.fulfill(status=200, content_type="application/json", body="{}")
        else:
            ct = "application/javascript" if url.split("?")[0].endswith(".js") else "text/plain"
            route.fulfill(status=200, content_type=ct, body="")
    ctx.route("**/*", handler)
    page.on("pageerror", lambda e: log["pageerror"].append(str(e)))

    def on_console(m):
        if m.type != "error":
            return
        log["console"].append(m.text + " @ " + str((m.location or {}).get("url")))
    page.on("console", on_console)


def open_admin(browser, base, vw, vh, mobile, dsf=2):
    ctx = browser.new_context(viewport={"width": vw, "height": vh},
                              device_scale_factor=dsf, is_mobile=mobile, has_touch=mobile)
    ctx.add_init_script(INIT)
    page = ctx.new_page()
    log = {"console": [], "pageerror": []}
    setup_page(ctx, page, log)
    page.goto(base + "/admin.html", wait_until="networkidle")
    page.wait_for_selector(".qsheet", timeout=20000)
    page.wait_for_timeout(300)
    return ctx, page, log


def card_by_name(page, name):
    cards = page.locator(".qsheet")
    for i in range(cards.count()):
        if flat(cards.nth(i).locator(".qs-name").first.inner_text()) == name:
            return cards.nth(i)
    return None


def topbar_info(page):
    return page.evaluate("""() => {
        const tb = document.querySelector('.topbar');
        const inner = document.querySelector('.topbar-in');
        const kids = Array.from(inner.children).filter(e => !e.hidden && getComputedStyle(e).display !== 'none');
        const tops = kids.map(e => Math.round(e.getBoundingClientRect().top));
        const bots = kids.map(e => Math.round(e.getBoundingClientRect().bottom));
        const sub = document.getElementById('top-sub');
        return {
            h: Math.round(tb.getBoundingClientRect().height),
            innerH: Math.round(inner.getBoundingClientRect().height),
            oneRow: Math.max(...tops) < Math.min(...bots),
            beta: document.querySelectorAll('.topbar .beta-links, .topbar .blink').length,
            sub: sub ? sub.textContent : '',
            subClipped: sub ? (sub.scrollWidth > sub.clientWidth + 1) : false,
            subRight: sub ? Math.round(sub.getBoundingClientRect().right) : null,
        };
    }""")


def doc_lines(page):
    rows = page.evaluate("""() => Array.from(document.querySelectorAll('#qi-sumwrap .qi-line')).map(l => {
        const s = l.querySelector('span'); const b = l.querySelector('b');
        return [s ? s.textContent.trim() : '', b ? b.textContent.trim() : ''];
    })""")
    out = {}
    for label, val in rows:
        if label.startswith("총액") or label.startswith("최종 특별가"):
            out["total"] = num(val)
        elif label == "공급가액":
            out["supply"] = num(val)
        elif label.startswith("부가세"):
            out["vat"] = num(val)
        elif label.startswith("합계"):
            out["sum"] = num(val)
    return out


def run(browser, base, vw, vh, mobile, tag, out_dir, mode="after", shots=False):
    STATE["quotes"] = build_quotes()
    STATE["reqs"] = []
    C = Checks(tag)
    M = {"tag": tag, "vw": vw, "vh": vh}
    ctx, page, log = open_admin(browser, base, vw, vh, mobile)
    try:
        # ---------- 1) 상단 고정 헤더 ----------
        tb_reloc = topbar_info(page)
        M["header_reloc"] = tb_reloc
        if mode == "after":
            if mobile:
                C.must(56 <= tb_reloc["h"] <= 68, "[%s] 상단 고정 헤더 높이 56~68px" % tag, tb_reloc)
            else:
                C.must(tb_reloc["h"] <= 90, "[%s] 상단 고정 헤더 높이 ≤ 90px" % tag, tb_reloc)
            C.must(tb_reloc["oneRow"], "[%s] 헤더 한 줄(두 줄 깨짐 없음)" % tag, tb_reloc)
            C.must(tb_reloc["beta"] == 0, "[%s] 헤더에서 베타 바로가기 제거" % tag, tb_reloc)
        M["overflow_reloc"] = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        if shots and mobile:
            page.evaluate("() => window.scrollTo(0, 0)")
            page.screenshot(path=os.path.join(out_dir, "header-390.png"))

        # ---------- 2) 이전설치 기본(전체) 목록 — 접힘 ----------
        ncards = page.locator(".qsheet").count()
        nopen = page.locator(".qsheet details.qs-detail[open]").count()
        h_doc = page.evaluate("() => document.documentElement.scrollHeight")
        h_grid = page.evaluate("() => Math.round(document.querySelector('#app .grid').getBoundingClientRect().height)")
        M["list"] = {"cards": ncards, "open": nopen, "docH": h_doc, "gridH": h_grid}
        if mode == "after":
            C.must(ncards == 20, "[%s] 전체 20건 카드 표시" % tag, ncards)
            C.must(nopen == 0, "[%s] 기본(전체)에서 자동 펼침 0건" % tag, nopen)
            C.must(h_grid < 16000, "[%s] 기본 목록 높이 16,000px 미만(기존 24,000px대)" % tag, h_grid)
            if shots and mobile:
                page.screenshot(path=os.path.join(out_dir, "reloc-collapsed-390.png"))

        # ---------- 3) 검색 정규화 ----------
        def search(q):
            page.locator("#q-search").fill(q)
            page.wait_for_timeout(450)
            return [flat(t) for t in page.locator(".qsheet .qs-name").all_inner_texts()]

        s_hyphen = search("010-3415")
        s_space = search("010 3415")
        s_digits = search("0103415")
        s_full = search("010-3415-1111")
        s_name = search("김테스트")
        s_region = search("강남")
        s_none = search("999-8888")
        page.locator("#q-search").fill("")
        page.wait_for_timeout(450)
        M["search"] = {"hyphen": s_hyphen, "space": s_space, "digits": s_digits, "full": s_full,
                       "name": s_name, "region": s_region, "none": s_none}
        if mode == "after":
            C.must(s_hyphen == ["금액150만"], "[%s] '010-3415' 검색 → 금액150만 1건" % tag, s_hyphen)
            C.must(s_space == s_hyphen and s_digits == s_hyphen, "[%s] '010 3415'·'0103415' 같은 결과" % tag, [s_space, s_digits])
            C.must(s_full == ["금액150만"], "[%s] '010-3415-1111' 전체 번호도 매칭" % tag, s_full)
            C.must(len(s_name) == 1 and s_name[0] == "김테스트", "[%s] 이름 검색 유지" % tag, s_name)
            C.must(len(s_region) == len([1 for _ in s_region]) and len(s_region) >= 1, "[%s] 지역 검색 유지" % tag, len(s_region))
            C.must(s_none == [], "[%s] 없는 번호는 0건" % tag, s_none)
            if shots and mobile:
                page.locator("#q-search").fill("010-3415")
                page.wait_for_timeout(450)
                page.evaluate("() => window.scrollTo(0, 0)")
                page.screenshot(path=os.path.join(out_dir, "reloc-collapsed-search-390.png"))
                page.locator("#q-search").fill("")
                page.wait_for_timeout(450)

        # ---------- 4) 필터별 자동 펼침 — 신규 상태에서만 · 미정은 종전대로 ----------
        page.locator('.kpi[data-qtab="new"]').click()
        page.wait_for_timeout(350)
        n_new_cards = page.locator(".qsheet").count()
        n_new_open = page.locator(".qsheet details.qs-detail[open]").count()
        M["new_filter"] = {"cards": n_new_cards, "open": n_new_open}
        if mode == "after":
            C.must(n_new_cards == 7, "[%s] 신규 상태 필터 7건" % tag, n_new_cards)
            C.must(n_new_open == n_new_cards, "[%s] 신규 필터에서만 자동 펼침 7건" % tag, n_new_open)
        page.locator('.kpi[data-qtab="all"]').click()
        page.wait_for_timeout(350)

        page.locator('.qquick button[data-qquick="nodate"]').click()
        page.wait_for_timeout(350)
        nd_cards = page.locator(".qsheet").count()
        nd_open = page.locator(".qsheet details.qs-detail[open]").count()
        M["nodate"] = {"cards": nd_cards, "open": nd_open}
        if mode == "after":
            C.must(nd_cards == 1 and nd_open == 1, "[%s] 미정 필터 1건 자동 펼침 유지" % tag, M["nodate"])
        page.locator('.qquick button[data-qquick=""]').click()
        page.wait_for_timeout(350)

        # 탭하면 펼쳐짐
        c0 = card_by_name(page, "금액150만")
        if c0 is not None:
            was_open = c0.locator("details.qs-detail").evaluate("d => d.open")
            if not was_open:
                c0.locator("details.qs-detail > summary").first.click()
                page.wait_for_timeout(250)
            is_open = c0.locator("details.qs-detail").evaluate("d => d.open")
            M["tap_open"] = {"was_open": was_open, "now_open": is_open}
            if mode == "after":
                C.must(is_open, "[%s] 카드 탭하면 상세 펼쳐짐" % tag)

        # ---------- 5) 견적서·계약서 금액 == 카드 금액 (1원 오차 0) ----------
        money_results = {}
        for nm, exp in EXPECT.items():
            card = card_by_name(page, nm)
            if card is None:
                money_results[nm] = {"err": "card missing"}
                continue
            card_total_txt = flat(card.locator(".qs-keyrow .kf b.amt").inner_text())
            card_total = num(card_total_txt)
            if not card.locator("details.qs-detail").evaluate("d => d.open"):
                card.locator("details.qs-detail > summary").first.click()
                page.wait_for_timeout(200)
            card.locator("[data-qdoc]").first.click()
            page.wait_for_selector("#qi-modal:not([hidden])", timeout=8000)
            page.wait_for_timeout(350)
            dq = doc_lines(page)
            # 계약서 모드로 바꿔도 합계 동일 — 문서 설정 접힘이 닫혀 있을 때만 열고 칩을 누른다
            fold = page.locator('#qi-body details[data-qifold="doc"]').first
            if fold.count() and not fold.evaluate("d => d.open"):
                fold.locator("summary").first.click()
                page.wait_for_timeout(200)
            page.locator('#qi-body [data-qi-kind="계약서"]').click()
            page.wait_for_timeout(300)
            dc = doc_lines(page)
            if fold.count() and fold.evaluate("d => d.open"):
                fold.locator("summary").first.click()
                page.wait_for_timeout(150)
            page.locator("#qi-close").click()
            page.wait_for_timeout(250)
            rec = {"cardTxt": card_total_txt, "card": card_total, "doc": dq, "contract": dc}
            money_results[nm] = rec
            if mode == "after":
                C.must(card_total == exp["card"], "[%s] %s 카드 총액 %s" % (tag, nm, format(exp["card"], ",")), card_total_txt)
                C.must(dq.get("total") == card_total, "[%s] %s 견적서 총액 == 카드 총액" % (tag, nm), [card_total, dq])
                C.must(dq.get("supply") == exp["supply"] and dq.get("vat") == exp["vat"],
                       "[%s] %s 공급가액·부가세" % (tag, nm), dq)
                C.must(dq.get("supply", 0) + dq.get("vat", 0) == dq.get("total"), "[%s] %s supply+vat===total" % (tag, nm), dq)
                C.must(dc.get("total") == card_total and dc.get("supply", 0) + dc.get("vat", 0) == dc.get("total"),
                       "[%s] %s 계약서도 동일" % (tag, nm), dc)
            if shots and mobile and nm == "금액150만":
                # 모달을 다시 열어 스크린샷
                card.locator("[data-qdoc]").first.click()
                page.wait_for_selector("#qi-modal:not([hidden])", timeout=8000)
                page.wait_for_timeout(350)
                page.evaluate("() => { const el = document.getElementById('qi-sumwrap'); if (el) el.scrollIntoView({block:'center'}); }")
                page.wait_for_timeout(200)
                page.screenshot(path=os.path.join(out_dir, "doc-rounding-390.png"))
                page.locator("#qi-close").click()
                page.wait_for_timeout(200)
        M["money"] = money_results

        # ---------- 6) 도면·사이트 허브 — 베타 링크 5개 ----------
        page.locator('#bottom-nav [data-nav="hub"]').click()
        page.wait_for_timeout(400)
        hubs = page.evaluate("""() => Array.from(document.querySelectorAll('#app .hub-beta a')).map(a => {
            const r = a.getBoundingClientRect();
            return {t: a.textContent.trim().replace(/\\s+/g,' '), href: a.getAttribute('href'),
                    x: Math.round(r.left), r: Math.round(r.right), w: Math.round(r.width), h: Math.round(r.height),
                    vis: r.width > 0 && r.height > 0};
        })""")
        M["hub_links"] = hubs
        M["overflow_hub"] = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        want = ["beta.html", "configurator-beta.html", "showroom-beta.html", "floorplan-beta.html", "/checkout-beta.html"]
        if mode == "after":
            C.must(len(hubs) == 5, "[%s] 도면·사이트 탭에 베타 링크 5개" % tag, len(hubs))
            C.must([h["href"] for h in hubs] == want, "[%s] 베타 링크 주소 5개 그대로" % tag, [h["href"] for h in hubs])
            C.must(all(h["vis"] and h["h"] >= 44 for h in hubs), "[%s] 베타 링크 5개 모두 보이고 터치 44px+" % tag, hubs)
            C.must(all(h["x"] >= 0 and h["r"] <= vw + 1 for h in hubs), "[%s] 베타 링크 5개 화면 밖으로 잘리지 않음" % tag, hubs)
            C.must(M["overflow_hub"] <= 0, "[%s] 허브 가로 넘침 0" % tag, M["overflow_hub"])
        if shots and mobile:
            page.evaluate("() => window.scrollTo(0, 0)")
            page.screenshot(path=os.path.join(out_dir, "hub-beta-links-390.png"))
        # 링크 하나 눌러 새 탭으로 이동 확인
        if hubs:
            try:
                with page.expect_popup(timeout=5000) as pi:
                    page.locator("#app .hub-beta a").first.click()
                pop = pi.value
                pop.wait_for_timeout(200)
                M["popup_url"] = pop.url
                if mode == "after":
                    C.must("beta.html" in pop.url, "[%s] 베타 놀이터 링크 새 탭으로 열림" % tag, pop.url)
                pop.close()
            except Exception as e:
                M["popup_err"] = str(e)
                if mode == "after":
                    C.must(False, "[%s] 베타 링크 클릭 → 새 탭 열림" % tag, str(e)[:200])

        # ---------- 7) 단가 탭 헤더 ----------
        page.locator('#bottom-nav [data-nav="price"]').click()
        page.wait_for_timeout(500)
        tb_price = topbar_info(page)
        M["header_price"] = tb_price
        if mode == "after":
            if mobile:
                C.must(56 <= tb_price["h"] <= 68, "[%s] 단가 탭 헤더도 56~68px" % tag, tb_price)
            else:
                C.must(tb_price["h"] <= 90, "[%s] 단가 탭 헤더 ≤ 90px" % tag, tb_price)
            C.must(tb_price["oneRow"] and not tb_price["subClipped"], "[%s] 단가 탭 헤더 한 줄·부제 잘림 없음" % tag, tb_price)
            C.must(tb_price["sub"] == "단가·견적", "[%s] 단가 탭 부제 '단가·견적'" % tag, tb_price["sub"])
            C.must(page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 0,
                   "[%s] 단가 탭 가로 넘침 0" % tag)
        if shots and mobile:
            page.evaluate("() => window.scrollTo(0, 0)")
            page.screenshot(path=os.path.join(out_dir, "header-price-390.png"))

        # ---------- 7-1) 이수연 카드 — 설치 시간이 비어 있어도 기본 09:00 기준으로 이동 정보가 찼다 ----------
        STATE["quotes"] = [itime_quote()]
        page.reload(wait_until="networkidle")
        page.wait_for_selector(".qsheet", timeout=20000)
        page.wait_for_timeout(300)
        page.locator('#bottom-nav [data-nav="sched"]').click()
        page.wait_for_selector("#ext-add", timeout=10000)
        page.wait_for_timeout(400)
        page.locator('[data-cal-day="2026-12-26"]').click()
        page.wait_for_timeout(350)
        row_i = page.locator(".srow", has_text="이수연").first
        dg_i = row_i.locator("details.trip")
        it_sum = flat(dg_i.locator("summary").inner_text()) if dg_i.count() else ""
        M["itime_summary"] = it_sum
        if dg_i.count():
            dg_i.locator("summary").click()
            page.wait_for_timeout(250)
            it_cells = [flat(c.inner_text()).replace(" ", "") for c in dg_i.locator(".trip-cell").all()]
            it_note = flat(dg_i.locator(".trip-note").inner_text())
            M["itime"] = {"summary": it_sum, "cells": it_cells, "note": it_note}
            if mode == "after":
                C.must("기상 07:30" in it_sum and "출발 08:10" in it_sum and "도착 09:00" in it_sum and "45km" in it_sum,
                       "[%s] 이수연 시간 비어 있어도 기상 07:30 · 출발 08:10 · 도착 09:00 · 45km" % tag, it_sum)
                C.must(it_cells == ["기상추천07:30", "출발08:10", "도착예정09:00", "거리약45km"],
                       "[%s] 이수연 2×2 값" % tag, it_cells)
                C.must("기본 09:00 기준" in it_sum and "기본 09:00 기준" in it_note and "자동 추정 예상치" in it_note,
                       "[%s] 이수연 ‘기본 09:00 기준’·자동 추정 예상치 문구" % tag, [it_sum, it_note])
        else:
            if mode == "after":
                C.must(False, "[%s] 이수연 일정 카드에 이동 정보 있음" % tag, flat(row_i.inner_text())[:120])

        # ---------- 8) 에러 0 ----------
        M["pageerror"] = log["pageerror"]
        M["console"] = log["console"]
        if mode == "after":
            C.must(not log["pageerror"], "[%s] 페이지 에러 0" % tag, log["pageerror"][:3])
            C.must(not log["console"], "[%s] 콘솔 에러 0" % tag, log["console"][:3])
    except Exception as e:
        C.fail.append("[%s] EXCEPTION: %s" % (tag, str(e)[:300]))
        M["exception"] = str(e)[:500]
    finally:
        try:
            ctx.close()
        except Exception:
            pass
    return C, M


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=REPO)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--mode", default="after")
    ap.add_argument("--name", default="results")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    httpd, port = serve(args.site)
    base = "http://127.0.0.1:%d" % port
    checks, measurements = [], []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for vw, vh, mobile, tag in [(390, 844, True, "390"), (1440, 900, False, "1440")]:
            C, M = run(b, base, vw, vh, mobile, tag, args.out, mode=args.mode, shots=(tag == "390" and args.mode == "after"))
            checks.append({"tag": tag, "mode": args.mode, "pass": len(C.ok), "fail": C.fail})
            measurements.append(M)
            print("[%s %s] PASS %d FAIL %d" % (tag, args.mode, len(C.ok), len(C.fail)))
            for f in C.fail:
                print("  FAIL:", f)
        b.close()
    httpd.shutdown()
    res = {"ok": all(not c["fail"] for c in checks), "checks": checks, "measurements": measurements}
    path = os.path.join(args.out, args.name + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps(res["measurements"], ensure_ascii=False, indent=1)[:6000])
    print("RESULT:", "PASS" if res["ok"] else "FAIL", "→", path)
    if args.mode == "after":
        sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""2026-12-23 · 일정 상세 이동정보 · 날짜 미정 건 일정 제외 · 이전설치 목록 상태/연락/빠른 필터 검증
운영 DB 무접촉 — Supabase RPC 전부 모의(page.route) · 로컬 정적 서버로 admin.html 구동.
390×844 / 1440×900 두 뷰포트에서 같은 플로를 돌린다."""
import functools, http.server, json, os, re, socketserver, threading, uuid, sys
from playwright.sync_api import sync_playwright

REPO = "/workspace/beosoundproof"
OUT = "/workspace/deliverables/2026-12-23-admin-sched-travel-list-qa"
os.makedirs(OUT, exist_ok=True)

MAIN_ID = "11111111-1111-4111-8111-111111111111"      # 예약확정 · 12-26 09:00 · [제시] 12-22
UNDATED_ID = "22222222-2222-4222-8222-222222222222"   # 예약확정 · 날짜/시간 없음 → 일정에서 제외
NEW_ID = "33333333-3333-4333-8333-333333333333"       # 신규 · 기록 없음 → 내 답장 대기
TALK_ID = "44444444-4444-4444-8444-444444444444"      # 상담중 · [제시] 12-21 → 고객 답장 대기
NEWOFFER_ID = "55555555-5555-4555-8555-555555555555"  # 신규 + [제시] 12-20 → 고객 답장 대기
DONE_ID = "66666666-6666-4666-8666-666666666666"      # 설치 완료 → 종료
EXT_DAEGU_ID = "77777777-7777-4777-8777-777777777777" # 외부계약 · 오늘 09:00 대구 · 알람 없음
EXT_ALARM_ID = "88888888-8888-4888-8888-888888888888" # 외부계약 · 12-27 09:30 · 알람 저장됨

INIT = ("localStorage.setItem('beo_relocation_admin_key','TESTKEY');"
        "localStorage.setItem('beo_market_admin_key','TESTKEY');")


def qbase(qid, created, updated, name, phone, status, memo, from_r="", to_r="", desired=None,
          brand="타사부스", booth="슈퍼싱글", w=1800, d=1800, h=2280):
    return {
        "id": qid, "created_at": created, "updated_at": updated, "status": status,
        "customer_name": name, "customer_phone": phone,
        "brand": brand, "booth_type": booth, "width_mm": w, "depth_mm": d, "height_mm": h,
        "from_region": from_r, "from_floor": "3층", "from_elevator": "있음",
        "to_region": to_r, "to_floor": "2층", "to_elevator": "없음",
        "desired_date": desired, "date_flexible": False, "memo": memo, "photos": [],
    }


def build_quotes():
    """서버 list 와 같은 최신순(created_at desc)으로 돌려준다."""
    qs = []
    # 1) 예약확정 12-26 09:00 — 서울 강남구 → 경기 김포시, [제시] 2026-12-22
    qs.append(qbase(MAIN_ID, "2026-12-18T01:00:00+00:00", "2026-12-22T02:00:00+00:00", "김테스트", "010-1111-2222",
                    "contacted",
                    "[구분] 이전설치\n[진행]예약확정\n[설치일]2026-12-26 09:00\n"
                    "[금액]공급가액 1,000,000 / 부가세 100,000 / 합계 1,100,000\n"
                    "[결제·증빙] 세금계산서\n[제시] 제시 1,100,000 · 확정 1,000,000 · 2026-12-22 · 메모: 테스트 견적\n"
                    "고객 메모 원문 — 주차 가능",
                    "서울 강남구 테헤란로 1", "경기 김포시 장기동 5"))
    # 2) 예약확정인데 날짜·시간 없음 → 일정 미정(달력·목록 제외)
    qs.append(qbase(UNDATED_ID, "2026-12-18T03:00:00+00:00", "2026-12-19T03:00:00+00:00", "미정이", "010-2222-3333",
                    "contacted", "[구분] 이전설치\n[진행]예약확정\n[금액]공급가액 800,000 / 부가세 80,000 / 합계 880,000",
                    "서울 송파구 잠실동 1", "경기 성남시 분당구 2"))
    # 3) 신규 · 아무 기록 없음 → 내 답장 대기 · 연락 기록 없음
    qs.append(qbase(NEW_ID, "2026-12-22T23:00:00+00:00", "2026-12-22T23:00:00+00:00", "신규문의", "010-3333-4444",
                    "new", "[구분] 이전설치\n\n창문 있는 방", "서울 마포구 합정동 1", "서울 은평구 2"))
    # 4) 상담중 · [제시] 2026-12-21 → 고객 답장 대기 · 2일 전
    qs.append(qbase(TALK_ID, "2026-12-19T01:00:00+00:00", "2026-12-21T05:00:00+00:00", "상담중이", "010-4444-5555",
                    "contacted",
                    "[구분] 이전설치\n[진행]상담중\n[제시] 제시 900,000 · 2026-12-21 · 메모: 1차 안내",
                    "서울 강남구 역삼동 1", "경기 수원시 영통구 2"))
    # 5) 신규 + [제시] 2026-12-20 → 고객 답장 대기 · 3일 전
    qs.append(qbase(NEWOFFER_ID, "2026-12-20T01:00:00+00:00", "2026-12-20T06:00:00+00:00", "제시했음", "010-5555-6666",
                    "new", "[구분] 이전설치\n[제시] 제시 750,000 · 2026-12-20 · 메모: 화요일 가능",
                    "인천 계양구 1", "경기 부천시 2"))
    # 6) 설치 완료 → 종료
    qs.append(qbase(DONE_ID, "2026-12-10T01:00:00+00:00", "2026-12-10T01:00:00+00:00", "끝난이", "010-6666-7777",
                    "done", "[구분] 이전설치\n[진행]설치 완료\n[설치일]2026-12-20 09:00",
                    "서울 강서구 1", "경기 고양시 2"))
    # 7) 외부계약 · 오늘(12-23) 09:00 대구 · 저장된 알람 없음 → 자동 추정 예상치
    daegu_marker = {"v": 3, "kind": "이전", "date": "2026-12-23", "time": "09:00", "total": 1320000, "deposit": 0,
                    "pay": "", "fromElv": "있음", "toElv": "있음", "ladderFrom": False, "ladderTo": False,
                    "carryFrom": False, "carryTo": False, "carryFromAmt": "", "carryToAmt": "", "done": False,
                    "at": "2026-12-18T23:06:50.173Z"}
    qs.append(qbase(EXT_DAEGU_ID, "2026-12-17T17:12:00+00:00", "2026-12-18T23:06:00+00:00", "대구 조용한청년들", "010-7777-8888",
                    "new", "[외부계약] " + json.dumps(daegu_marker, ensure_ascii=False) + "\n대구 달성군 현장",
                    "대구 달성군 구지면 창리로11길 93 대구소프트웨어마이스터고",
                    "대구 달성군 구지면 창리로11길 93 대구소프트웨어마이스터고"))
    # 8) 외부계약 · 12-27 09:30 부산 · 알람 저장됨(기상 05:10 · 출발 05:50 · 250분 · 340km)
    alarm = {"wake": "05:10", "depart": "05:50", "mins": 250, "km": 340}
    busan_marker = {"v": 3, "kind": "이전", "date": "2026-12-27", "time": "09:30", "total": 2200000, "deposit": 400000,
                    "pay": "세금계산서", "fromElv": "있음", "toElv": "없음", "ladderFrom": False, "ladderTo": False,
                    "carryFrom": False, "carryTo": False, "carryFromAmt": "", "carryToAmt": "", "done": False,
                    "at": "2026-12-22T01:00:00+00:00", "alarm": alarm}
    qs.append(qbase(EXT_ALARM_ID, "2026-12-21T01:00:00+00:00", "2026-12-22T01:00:00+00:00", "부산 알람", "010-8888-9999",
                    "new", "[외부계약] " + json.dumps(busan_marker, ensure_ascii=False) + "\n부산 현장",
                    "부산 해운대구 우동 1", "부산 해운대구 우동 2"))
    qs.sort(key=lambda q: q["created_at"], reverse=True)
    return qs


STATE = {"quotes": [], "reqs": [], "submits": []}


def reset_state():
    STATE["quotes"] = build_quotes()
    STATE["reqs"] = []
    STATE["submits"] = []


def handle_rpc(route, request):
    url = request.url
    fn = url.rsplit("/rpc/", 1)[-1].split("?")[0]
    try:
        body = json.loads(request.post_data or "{}")
    except Exception:
        body = {}
    STATE["reqs"].append({"fn": fn, "body": body})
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
        elif act == "status":
            for q in STATE["quotes"]:
                if str(q.get("id")) == str(p.get("id")):
                    q["status"] = p.get("status")
            resp = {"ok": True}
        elif act == "delete":
            STATE["quotes"] = [q for q in STATE["quotes"] if str(q.get("id")) != str(p.get("id"))]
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


def serve():
    handler = functools.partial(QuietHandler, directory=REPO)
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
        (self.ok if cond else self.fail).append(msg + ((" — " + str(detail)) if (detail and not cond) else ""))
        if not cond:
            raise AssertionError("[" + self.tag + "] FAIL: " + msg + " :: " + str(detail))
        return True


def flat(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()


def setup_page(page, log):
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
    page.route("**/*", handler)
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
    setup_page(page, log)
    page.goto(base + "/admin.html", wait_until="networkidle")
    page.wait_for_selector(".qsheet", timeout=20000)
    return ctx, page, log


def goto_sched(page):
    page.locator('#bottom-nav [data-nav="sched"]').click()
    page.wait_for_selector("#ext-add", timeout=10000)
    page.wait_for_timeout(300)


def overflow_ok(page):
    return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def measure_heights(page, sel):
    return page.evaluate("""(sel) => Array.from(document.querySelectorAll(sel)).map(e => {
        const r = e.getBoundingClientRect();
        return {t: (e.textContent||e.getAttribute('aria-label')||'').trim().slice(0,18), h: Math.round(r.height), w: Math.round(r.width)};
      })""", sel)


def card_by_name(page, name):
    cards = page.locator(".qsheet")
    n = cards.count()
    for i in range(n):
        if name in cards.nth(i).locator(".qs-name").inner_text():
            return cards.nth(i)
    return None


def run_flow(browser, base, vw, vh, mobile, tag, shots=False):
    reset_state()
    C = Checks(tag)
    ctx, page, log = open_admin(browser, base, vw, vh, mobile)
    try:
        # ---------- 1) 이전설치 탭 — 빠른 필터 4칸(전체 포함) · 상태 배지 · 마지막 연락 ----------
        qq = page.locator(".qquick button")
        C.must(qq.count() == 4, "빠른 필터 버튼 4개(전체 · 할 일 · 답장 대기 · 미정)", qq.all_inner_texts())
        C.must(page.locator('.qquick button[aria-pressed="true"]').inner_text().startswith("전체"),
               "기본 탭은 ‘전체’(최신순)")
        qtxt = [flat(t) for t in qq.all_inner_texts()]
        C.must(qtxt[0] == "전체 6" and qtxt[1] == "할 일 2" and qtxt[2] == "답장 대기 2" and qtxt[3] == "미정 1",
               "빠른 필터 건수(전체 6 · 할 일 2 · 답장 대기 2 · 미정 1)", qtxt)
        C.must(page.locator(".qsheet").count() == 6, "전체 6건 카드 표시", page.locator(".qsheet").count())
        # 기본(전체) 카드 순서 = 최신순 (신규문의 → 제시했음 → 미정이 → 상담중이 → 김테스트 → 끝난이)
        names = [flat(n) for n in page.locator(".qsheet .qs-name").all_inner_texts()]
        C.must(names == ["신규문의", "제시했음", "상담중이", "미정이", "김테스트", "끝난이"], "전체 탭 최신순 그대로", names)
        C.must(page.locator(".qsheet .turn-auto").count() == 6 and "자동 추정" in flat(page.locator(".qsheet .turn-auto").first.inner_text()),
               "상태 배지 옆 ‘자동 추정’ 표기")

        # 카드별 상태 배지 · 마지막 연락
        exp = [("신규문의", "내 답장 대기", "연락 기록 없음", "오늘 연락함"),
               ("제시했음", "고객 답장 대기", "마지막 연락 3일 전", "오늘 연락함"),
               ("미정이", "미정", "마지막 연락 4일 전", "오늘 연락함"),
               ("상담중이", "고객 답장 대기", "마지막 연락 2일 전", "오늘 연락함"),
               ("김테스트", "날짜 확정", "마지막 연락 1일 전", "오늘 연락함"),
               ("끝난이", "종료", "연락 기록 없음", "오늘 연락함")]
        for nm, turn, lc, btn in exp:
            card = card_by_name(page, nm)
            C.must(card is not None, "카드 존재 — " + nm)
            C.must(flat(card.locator(".turn-tag").inner_text()) == turn, nm + " 상태 배지 = " + turn,
                   flat(card.locator(".turn-tag").inner_text()))
            C.must(flat(card.locator(".lc-txt").inner_text()) == lc, nm + " 마지막 연락 = " + lc,
                   flat(card.locator(".lc-txt").inner_text()))
            C.must(flat(card.locator(".lc-btn").inner_text()) == btn, nm + " 오늘 연락함 버튼")

        # 카드 1줄 사용성 — 문의일(접수) · 이동 경로 · 설치일 · 금액 (기존 데이터 그대로)
        c_new = card_by_name(page, "신규문의")
        C.must("접수" in flat(c_new.locator(".qs-meta").inner_text()), "문의일(접수) 표시", flat(c_new.locator(".qs-meta").inner_text()))
        c_main = card_by_name(page, "김테스트")
        kr = flat(c_main.locator(".qs-keyrow").inner_text())
        C.must("서울 강남구 테헤란로 1 → 경기 김포시 장기동 5" in kr and "2026.12.26 09:00" in kr, "이동 경로·설치일이 카드 요약에 그대로", kr)
        if shots and mobile:
            page.evaluate("() => window.scrollTo(0, 0)")
            page.screenshot(path=os.path.join(OUT, "reloc-list-390.png"), full_page=False)

        # ---------- 2) 빠른 필터 동작 ----------
        page.locator('.qquick button[data-qquick="todo"]').click()
        page.wait_for_timeout(300)
        tn = [flat(n) for n in page.locator(".qsheet .qs-name").all_inner_texts()]
        C.must(tn == ["김테스트", "신규문의"], "할 일 = 날짜 임박(12-26) → 내 답장 대기 순", tn)
        C.must(page.locator('.qquick button[data-qquick="todo"]').get_attribute("aria-pressed") == "true", "할 일 탭 눌림 상태")
        C.must("할 일" in flat(page.locator(".qquick-hint").inner_text()), "할 일 필터 안내 1줄")

        page.locator('.qquick button[data-qquick="reply"]').click()
        page.wait_for_timeout(300)
        rn = [flat(n) for n in page.locator(".qsheet .qs-name").all_inner_texts()]
        C.must(rn == ["제시했음", "상담중이"], "답장 대기 = 마지막 연락 오래된 순(제시했음 → 상담중이)", rn)

        page.locator('.qquick button[data-qquick="nodate"]').click()
        page.wait_for_timeout(300)
        nn = [flat(n) for n in page.locator(".qsheet .qs-name").all_inner_texts()]
        C.must(nn == ["미정이"], "미정 탭 = 날짜 미정 1건", nn)
        C.must("날짜 미정" in flat(page.locator(".qquick-hint").inner_text()), "미정 필터 안내 문구")
        cu = card_by_name(page, "미정이")
        C.must(cu.locator("details.qs-detail").evaluate("d => d.open"), "미정 탭 카드 상세 자동 펼침(날짜 입력칸 노출)")
        C.must(cu.locator('input[data-inst-id][data-inst-k="date"]').is_visible(), "미정 카드의 작업 날짜 입력칸 보임")
        if shots and mobile:
            page.evaluate("() => window.scrollTo(0, 0)")
            page.screenshot(path=os.path.join(OUT, "reloc-nodate-390.png"), full_page=False)
        # 날짜·시간을 넣으면 일정 달력에 올라갈 수 있게 저장·미정 필터에서 빠짐
        cu.locator('input[data-inst-id][data-inst-k="date"]').fill("2026-12-30")
        cu.locator('input[data-inst-id][data-inst-k="date"]').dispatch_event("change")
        page.wait_for_timeout(500)
        cu = card_by_name(page, "미정이")
        C.must(cu is not None, "날짜만 넣은 동안에는 아직 미정(시간 미입력)으로 남음")
        cu.locator('input[data-inst-id][data-inst-k="time"]').fill("09:00")
        page.wait_for_timeout(400)
        if page.locator(".qsheet").count():
            cu = card_by_name(page, "미정이")
            cu.locator('input[data-inst-id][data-inst-k="time"]').dispatch_event("change")
            page.wait_for_timeout(400)
        C.must(page.locator(".qsheet").count() == 0, "날짜·시간을 넣으면 미정 필터에서 빠짐", page.locator(".qsheet .qs-name").all_inner_texts())
        # 되돌리기: 날짜를 비우면 다시 미정
        page.locator('.qquick button[data-qquick=""]').click()
        page.wait_for_timeout(300)
        cu = card_by_name(page, "미정이")
        if not cu.locator("details.qs-detail").evaluate("d => d.open"):
            cu.locator("details.qs-detail > summary").first.click()
            page.wait_for_timeout(200)
        cu.locator('input[data-inst-id][data-inst-k="date"]').fill("")
        page.wait_for_timeout(300)
        cu = card_by_name(page, "미정이")
        cu.locator('input[data-inst-id][data-inst-k="date"]').dispatch_event("change")
        page.wait_for_timeout(500)
        page.locator('.qquick button[data-qquick=""]').click()
        page.wait_for_timeout(300)
        cu = card_by_name(page, "미정이")
        C.must(flat(cu.locator(".turn-tag").inner_text()) == "미정", "날짜를 비우면 다시 ‘미정’ 상태", flat(cu.locator(".turn-tag").inner_text()))

        # ---------- 3) [오늘 연락함] — 서버 memo [연락] 태그 · 화면 갱신 ----------
        page.locator('.qquick button[data-qquick=""]').click()
        page.wait_for_timeout(300)
        cn = card_by_name(page, "신규문의")
        n_before = len(STATE["reqs"])
        cn.locator(".lc-btn").click()
        page.wait_for_timeout(800)
        ups = [r for r in STATE["reqs"][n_before:] if r["fn"] == "relocation_admin" and r["body"].get("p_action") == "update"]
        C.must(len(ups) >= 1, "오늘 연락함 → relocation_admin update 호출")
        memo_sent = ups[-1]["body"]["p_payload"].get("memo", "") if ups else ""
        C.must("[연락] 2026-12-23" in memo_sent, "저장 memo 에 [연락] 2026-12-23 태그", memo_sent[-200:])
        cn = card_by_name(page, "신규문의")
        C.must(flat(cn.locator(".lc-txt").inner_text()) == "마지막 연락 오늘", "오늘 연락함 후 ‘마지막 연락 오늘’", flat(cn.locator(".lc-txt").inner_text()))
        C.must("오늘 연락함" in flat(cn.locator(".lc-btn").inner_text()) and cn.locator(".lc-btn").get_attribute("class").find("is-today") >= 0,
               "오늘 연락함 버튼이 ✓ 상태로 바뀜", flat(cn.locator(".lc-btn").inner_text()))
        C.must("[연락]" not in flat(cn.inner_text()), "[연락] 태그가 카드에 노출되지 않음(parseMemo 소비)")

        # ---------- 4) 일정 탭 — 오늘(12-23) 대구 일정 · 이동 정보 상세 ----------
        goto_sched(page)
        C.must(overflow_ok(page) <= 0, "일정 탭 가로 넘침 0", overflow_ok(page))
        C.must("2026.12.23 (수)" in flat(page.locator(".sched-day").first.inner_text()),
               "일정 탭 첫 화면 = 오늘(12.23) 선택", flat(page.locator(".sched-day").first.inner_text()))
        today_rows = page.locator(".srow")
        C.must(today_rows.count() == 1 and "대구 조용한청년들" in flat(today_rows.first.inner_text()),
               "오늘 일정 목록에 대구 일정 1건", [flat(t.inner_text())[:60] for t in today_rows.all()])
        C.must("09:00" in flat(today_rows.first.inner_text()), "대구 일정 시간 09:00 표시")

        dg = today_rows.first.locator("details.trip")
        C.must(dg.count() == 1, "대구 카드에 이동 정보(접히는 상세) 있음")
        C.must(dg.evaluate("d => !d.open"), "처음엔 접힌 한 줄 요약")
        stxt = flat(dg.locator("summary").inner_text())
        C.must("기상 04:43" in stxt and "출발 05:23" in stxt and "도착 09:00" in stxt and "298km" in stxt,
               "요약 한 줄: 기상 04:43 · 출발 05:23 · 도착 09:00 · 298km", stxt)
        dg.locator("summary").click()
        page.wait_for_timeout(250)
        C.must(dg.evaluate("d => d.open"), "이동 정보 탭하면 펼쳐짐")
        cells = [flat(c.inner_text()).replace(" ", "") for c in dg.locator(".trip-cell").all()]
        C.must(cells == ["기상추천04:43", "출발05:23", "도착예정09:00", "거리약298km"],
               "상세 4값: 기상 추천 · 출발 · 도착 예정 · 거리(km)", cells)
        note = flat(dg.locator(".trip-note").inner_text())
        C.must("자동 추정 예상치" in note and "(대구)" in note and "소요 약 3시간 37분" in note and "준비 40분" in note,
               "근거: 주소 기준 자동 추정 예상치(대구) · 소요 3시간 37분 · 기상 추천 = 출발 − 준비 40분", note)
        C.must(dg.locator(".trip-links a").count() == 3, "길찾기 3종(네이버·카카오·티맵)", dg.locator(".trip-links a").count())
        if shots and mobile:
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(2300)
            page.screenshot(path=os.path.join(OUT, "sched-today-trip-390.png"), full_page=False)

        # ---------- 5) 날짜 미정 건은 달력·목록에서 제외 + 이전설치 탭 안내·링크 ----------
        apptxt = flat(page.locator("#app").inner_text())
        C.must("미정이" not in apptxt, "날짜 미정 건(미정이)이 일정 달력·목록에 안 뜸")
        C.must(page.locator(".sched-day", has_text="일정 미정").count() == 0, "‘일정 미정’ 목록 섹션 제거")
        summ = flat(page.locator(".sched-sum").inner_text())
        C.must("일정 미정" in summ, "요약에 일정 미정 건수 유지(안내 겸용)", summ)
        C.must(flat(page.locator(".sched-sum .ss-btn b").inner_text()) == "1", "일정 미정 카운트 1", flat(page.locator(".sched-sum .ss-btn").inner_text()))
        und = page.locator(".sched-undated")
        C.must(und.count() == 1 and "날짜 미정 1건" in flat(und.inner_text()), "날짜 미정 1건 안내 배너", flat(und.inner_text()) if und.count() else "none")
        C.must("이전설치 탭에서 날짜 정하기" in flat(und.locator("button").inner_text()), "이전설치 탭 링크 버튼")

        # 달력 12-26 · 12-27 칸: 다른 이동 일정의 이동 정보도 계산된다
        page.locator('[data-cal-day="2026-12-26"]').click()
        page.wait_for_timeout(300)
        r_main = page.locator(".srow", has_text="김테스트").first
        dm = r_main.locator("details.trip")
        sm = flat(dm.locator("summary").inner_text())
        C.must("기상 07:37" in sm and "출발 08:17" in sm and "도착 09:00" in sm and "35km" in sm,
               "김테스트(서울 강남구) 이동 정보 추정: 07:37 기상 · 08:17 출발 · 09:00 도착 · 35km", sm)
        dm.locator("summary").click()
        page.wait_for_timeout(200)
        C.must("자동 추정 예상치" in flat(dm.locator(".trip-note").inner_text()), "김테스트도 예상치 표기")

        page.locator('[data-cal-day="2026-12-27"]').click()
        page.wait_for_timeout(300)
        r_ext2 = page.locator(".srow", has_text="부산 알람").first
        d2 = r_ext2.locator("details.trip")
        s2 = flat(d2.locator("summary").inner_text())
        C.must("기상 05:10" in s2 and "출발 05:50" in s2 and "도착 09:30" in s2 and "340km" in s2,
               "알람 저장된 외부계약: 저장값 그대로(05:10 · 05:50 · 09:30 · 340km)", s2)
        d2.locator("summary").click()
        page.wait_for_timeout(200)
        n2 = flat(d2.locator(".trip-note").inner_text())
        C.must("저장한 출발 알람 기준" in n2, "저장 알람 기준 표기", n2)

        # 리스트 보기에서도 날짜 미정 미노출
        page.locator('.sched-mode [data-smode="list"]').click()
        page.wait_for_timeout(350)
        C.must("미정이" not in flat(page.locator("#app").inner_text()), "리스트 보기에도 날짜 미정 건 없음")
        C.must(page.locator(".sched-undated").count() == 1, "리스트 보기에도 이전설치 안내 배너 유지")
        if shots and mobile:
            page.locator('.sched-mode [data-smode="cal"]').click()
            page.wait_for_timeout(300)
            page.locator('[data-cal-day="2026-12-23"]').click()
            page.wait_for_timeout(250)

        # 안내 배너 → 이전설치 탭 ’미정’ 필터로 이동
        page.locator(".sched-undated-btn").click()
        page.wait_for_timeout(500)
        C.must(page.locator('#bottom-nav [data-nav="reloc"]').get_attribute("aria-selected") == "true", "이전설치 탭으로 이동")
        C.must(page.locator('.qquick button[data-qquick="nodate"]').get_attribute("aria-pressed") == "true", "’미정’ 필터 자동 선택")
        C.must(page.locator(".qsheet").count() == 1 and "미정이" in flat(page.locator(".qsheet .qs-name").inner_text()),
               "이전설치 ’미정’ 필터에 날짜 미정 건 표시")
        C.must(page.locator(".qsheet details.qs-detail").evaluate("d => d.open"), "해당 카드 상세 자동 펼침")
        C.must(page.locator(".qsheet input[data-inst-id][data-inst-k='date']").is_visible(), "작업 날짜 입력칸 바로 보임")

        # ---------- 6) 390 터치 영역 · 글자 잘림 · 가로 넘침 ----------
        if mobile:
            hs = {}
            for sel in [".qquick button", ".lc-btn", ".trip > summary"]:
                hs[sel] = measure_heights(page, sel)
            # 이전설치 탭 기준: qquick/lc-btn 은 보이고, trip summary 는 일정 탭에서 잰다
            page.locator('.qquick button[data-qquick=""]').click()
            page.wait_for_timeout(300)
            for sel in [".qquick button", ".lc-btn"]:
                hs[sel] = measure_heights(page, sel)
            small = {k: v for k, v in hs.items() if v and any(x["h"] < 44 for x in v)}
            C.must(not small, "390px 터치 영역 44px+ (빠른 필터·오늘 연락함)", small)
            C.must(overflow_ok(page) <= 0, "이전설치 탭 390 가로 넘침 0", overflow_ok(page))
            goto_sched(page)
            hs2 = measure_heights(page, ".trip > summary")
            C.must(hs2 and all(x["h"] >= 44 for x in hs2), "390px 이동 정보 요약 터치 44px+", hs2)
            C.must(overflow_ok(page) <= 0, "일정 탭 390 가로 넘침 0(재확인)", overflow_ok(page))
            if shots:
                page.screenshot(path=os.path.join(OUT, "sched-390-full.png"), full_page=True)

        C.must(not log["pageerror"], "페이지 에러 0", log["pageerror"][:3])
        C.must(not log["console"], "콘솔 에러 0", log["console"][:3])
    finally:
        make_shot = False
        try:
            ctx.close()
        except Exception:
            pass
    return C


def main():
    httpd, port = serve()
    base = "http://127.0.0.1:%d" % port
    results = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for vw, vh, mobile, tag in [(390, 844, True, "390"), (1440, 900, False, "1440")]:
            try:
                C = run_flow(b, base, vw, vh, mobile, tag, shots=(tag == "390"))
                results.append({"tag": tag, "pass": len(C.ok), "fail": C.fail})
                print("[%s] PASS %d" % (tag, len(C.ok)))
            except AssertionError as e:
                print(str(e))
                results.append({"tag": tag, "pass": 0, "fail": [str(e)]})
        b.close()
    httpd.shutdown()
    out = {"ok": all(not r["fail"] for r in results), "results": results}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    print("VERIFY:", "PASS" if out["ok"] else "FAIL")
    with open(os.path.join(OUT, "verify_results.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    sys.exit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()

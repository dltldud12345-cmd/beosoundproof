#!/usr/bin/env python3
"""✨ admin '단가·견적' 탭 — 판매가 최종가(부가세 포함) 입력 + 보낸 견적 접이식·초슬림·× 정리 검증 (2026-12-24)

    python3 scripts/check-admin-price-sent-slim.py <스크린샷 폴더> [before|after]

· 운영 DB 무접촉 — Supabase RPC 는 전부 브라우저 안 모의 응답(route)으로만 오간다.
· before : 기준(origin/main 5837987) 화면 측정 + 캡처만
· after  : 새 동작(최종가 직접 입력 · 접힘 배너 · 초슬림 카드 · × 숨김/복원 · 토스트 되돌리기 · hero 자동 펼침) 검증 + 캡처
"""
import copy
import datetime
import functools
import json
import os
import pathlib
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

_SYS = "/workspace/.libs/usr/lib/x86_64-linux-gnu"
if pathlib.Path(_SYS).is_dir():
    os.environ["LD_LIBRARY_PATH"] = _SYS + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("/tmp/beo_slim_shots")
TAG = (sys.argv[2] if len(sys.argv) > 2 else "after").lower()
BEFORE = TAG == "before"

CORS = {
    "access-control-allow-origin": "*",
    "access-control-allow-headers": "*",
    "access-control-allow-methods": "POST, OPTIONS",
}
BASE = {"PSB": 1412532, "PSW": 568936.5, "PSD": 633204, "PSP": 175890, "PSS": 270600, "PSDY": 541200}
NOW = datetime.datetime.now(datetime.timezone.utc)
KEY = "TESTKEY-LOCAL-ONLY"


def ago(days):
    return (NOW - datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def make_doc(i, name, phone, spec, amt, days, status, kind="견적서", qtype="신규설치", sched=None, grade="슈퍼싱글", wmm=2000, dmm=2000):
    d = {
        "kind": kind, "pay": "카드결제", "qtype": qtype, "isNew": qtype == "신규설치",
        "name": name, "phone": phone, "date": ago(days)[:10], "workDate": "", "workTime": "09:00", "workDays": 1,
        "place": "경기 고양시 덕양구 화정동", "fromPlace": "", "headline": "",
        "spec": spec, "fromSpec": "", "toSpec": "", "maker": "베오방음", "grade": grade, "wmm": wmm, "dmm": dmm, "hmm": 2280,
        "items": [{"name": "방음부스", "spec": spec, "qty": 1, "amt": amt}],
        "vatIncluded": True, "deposit": "", "options": {},
        "notes": "", "ladderFrom": False, "ladderTo": False, "carryFrom": False, "carryTo": False,
        "carryFromAmt": "", "carryToAmt": "", "quoteId": "", "docNo": "BEO-Q-2026122%d" % (i % 10),
        "docKey": "d:srv%02d" % i, "serverDocId": "", "disc": 0, "discLabel": "대표 특별 할인", "simUrl": "",
        "status": status, "sentAt": ago(days), "statusAt": "", "careId": "", "sentMemo": "",
    }
    if sched:
        d["schedId"] = "sch-%02d" % i
        d["schedDate"] = sched[0]
        d["schedTime"] = sched[1]
    return d


SPECS = [
    # name, phone, spec, amt, days_ago, status, kind, qtype, sched, grade, w, d
    ("예시고객1", "010-0001-0001", "3,000 × 4,000 mm", 3000000, 0.42, "reserved", "계약서", "이전설치", ("2026-12-26", "09:00"), "더블", 3000, 4000),
    ("예시고객2", "010-0001-0002", "쉿 방음부스 · 싱글 · 1,900 × 1,800 mm", 880000, 4.0, "sent", "견적서", "이전설치", None, "슈퍼싱글", 1900, 1800),
    ("김민준", "010-1111-2222", "슈퍼싱글 · 2,000 × 2,000 mm", 3600000, 0.2, "sent", "견적서", "신규설치", None, "슈퍼싱글", 2000, 2000),
    ("최수아", "010-4444-5555", "슈퍼싱글 · 1,800 × 1,800 mm", 3300000, 0.5, "reserved", "견적서", "신규설치", None, "슈퍼싱글", 1800, 1800),
    ("박지훈", "010-3333-4444", "슈퍼싱글 플러스 · 2,000 × 2,000 mm", 4100000, 4.1, "sent", "견적서", "신규설치", None, "슈퍼싱글 플러스", 2000, 2000),
    ("강도윤", "010-6666-7777", "슈퍼싱글 · 2,000 × 2,000 mm", 3700000, 1.2, "reserved", "견적서", "신규설치", ("2026-12-29", "10:00"), "슈퍼싱글", 2000, 2000),
    ("정하윤", "010-5555-6666", "더블 · 2,000 × 2,500 mm", 5300000, 6.0, "done", "계약서", "신규설치", None, "더블", 2000, 2500),
    ("윤서준", "010-8888-9999", "슈퍼싱글 플러스 · 2,000 × 1,800 mm", 3900000, 1.8, "sent", "견적서", "신규설치", None, "슈퍼싱글 플러스", 2000, 1800),
]


def make_state():
    rows = []
    for i, (name, phone, spec, amt, days, status, kind, qtype, sched, grade, wmm, dmm) in enumerate(SPECS, 1):
        doc = make_doc(i, name, phone, spec, amt, days, status, kind, qtype, sched, grade, wmm, dmm)
        m = {"kind": "신규" if qtype == "신규설치" else "이전", "docOnly": True, "doc": doc, "at": doc["sentAt"]}
        rows.append({
            "id": "srv-%02d" % i, "customer_name": name, "customer_phone": phone,
            "memo": "[외부계약] " + json.dumps(m, ensure_ascii=False),
            "created_at": doc["sentAt"], "status": "new", "desired_date": "",
        })
    return {"rows": rows, "updates": [], "submits": 0}


def rpc_handler(state):
    def handler(route, request):
        if request.method == "OPTIONS":
            return route.fulfill(status=204, headers=CORS, body="")
        try:
            body = json.loads(request.post_data or "{}")
        except Exception:
            body = {}
        name = request.url.rsplit("/rpc/", 1)[-1].split("?")[0]
        if name == "price_admin":
            res = {"ok": True, "base": BASE, "opt": {}}
        elif name == "market_admin":
            res = {"ok": True, "listings": [], "inquiries": []}
        elif name == "relocation_admin":
            action = body.get("p_action")
            if action == "list":
                res = {"ok": True, "quotes": copy.deepcopy(state["rows"])}
            else:
                res = {"ok": True}
        elif name == "relocation_submit":
            state["submits"] += 1
            res = {"ok": True, "id": "srv-new-%02d" % state["submits"]}
        else:
            res = {"ok": True}
        return route.fulfill(status=200, headers={**CORS, "content-type": "application/json"},
                             body=json.dumps(res, ensure_ascii=False))
    return handler


class Runner:
    def __init__(self):
        self.ok = 0
        self.fails = []

    def check(self, cond, label, extra=""):
        if cond:
            self.ok += 1
            print("  PASS  " + label)
        else:
            self.fails.append(label + ((" — " + str(extra)) if extra else ""))
            print("  FAIL  " + label + ((" — " + str(extra)) if extra else ""))


def text_of(pg, sel):
    el = pg.query_selector(sel)
    return (el.text_content() or "").strip() if el else ""


def login(pg, base, ctx):
    # 대표 화면과 같은 상태: 슈퍼싱글 2000×2000 + 프로젝트창 600×600(230,000) + 대표 특별 할인 100,000
    ctx.add_init_script(
        "try{ if(location.pathname.indexOf('admin.html') >= 0) localStorage.setItem('beo_ps', JSON.stringify("
        "{grade:'value',size:'2000x2000',w:2000,d:2000,h:2280,ship:'metro',shipOv:null,regionQ:'',day:1,price:0,"
        "disc:100000,workDays:null,discLabel:'대표 특별 할인',custWin:null,project600:true})); }catch(e){}"
    )
    pg.goto(base + "/admin.html")
    pg.wait_for_timeout(700)
    pg.fill("#key-in", KEY)
    pg.click('#login-form button[type="submit"]')
    pg.wait_for_timeout(1500)
    pg.click('button[data-nav="price"]')
    pg.wait_for_selector("#ps-sent", timeout=8000)
    pg.wait_for_timeout(500)


def expand_sent(pg):
    tog = pg.query_selector("#ps-sent-toggle")
    if tog and tog.get_attribute("aria-expanded") != "true":
        tog.click()
        pg.wait_for_timeout(350)


def metrics(pg):
    return pg.evaluate("""() => {
      const q = s => document.querySelector(s);
      const y = e => e ? Math.round(e.getBoundingClientRect().top + window.scrollY) : null;
      const h = e => e ? Math.round(e.getBoundingClientRect().height) : null;
      const priceCard = q('#ps-price') ? q('#ps-price').closest('.ps-card') : null;
      const rows = [...document.querySelectorAll('#ps-sent-list .ps-sent-row')];
      return {
        priceCardY: y(priceCard), priceInputY: y(q('#ps-price')),
        sentCardY: y(q('#ps-sent')), sentCardH: h(q('#ps-sent')),
        sentBodyHidden: q('#ps-sent-body') ? q('#ps-sent-body').hidden : null,
        rowHeights: rows.map(r => Math.round(r.getBoundingClientRect().height)),
        docScrollW: document.documentElement.scrollWidth, innerW: window.innerWidth
      };
    }""")


def shot_sent(pg, name, pad=70):
    pg.evaluate("(p) => { const el = document.getElementById('ps-sent'); const y = el.getBoundingClientRect().top + window.scrollY - p; window.scrollTo(0, Math.max(0, y)); }", pad)
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(SHOTS / name))


def shot_price_card(pg, name):
    card = pg.locator("#ps-price").locator("xpath=ancestor::div[contains(@class,'ps-card')][1]")
    card.scroll_into_view_if_needed()
    pg.wait_for_timeout(250)
    card.screenshot(path=str(SHOTS / name))


def overflow(pg):
    return pg.evaluate("""() => {
      const d = document.documentElement;
      const card = document.getElementById('ps-sent');
      let maxRight = 0;
      document.querySelectorAll('#ps-sent *').forEach(e => { const r = e.getBoundingClientRect(); if (r.width > 0 && r.right > maxRight) maxRight = r.right; });
      return { docScroll: d.scrollWidth, inner: window.innerWidth, cardScroll: card ? card.scrollWidth : 0, cardClient: card ? card.clientWidth : 0, maxRight: Math.round(maxRight) };
    }""")


def run_view(r, br, base, vp, tag, full):
    print("\n== %s %d ==" % ("Mobile" if vp["width"] < 500 else "PC", vp["width"]))
    state = make_state()
    ctx = br.new_context(viewport=vp, device_scale_factor=2 if vp["width"] < 500 else 1,
                         is_mobile=vp["width"] < 500, has_touch=vp["width"] < 500)
    ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/rest/v1/rpc/**", rpc_handler(state))
    login(pg, base, ctx)

    m0 = metrics(pg)
    print("  initial metrics:", json.dumps(m0, ensure_ascii=False))
    pg.evaluate("window.scrollTo(0, 0)")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(SHOTS / ("first-screen-%s.png" % tag)))

    if BEFORE:
        shot_sent(pg, "sent-expanded-%s.png" % tag)
        shot_price_card(pg, "price-card-%s.png" % tag)
        rows = m0["rowHeights"]
        print("  before row heights:", rows, "avg", (sum(rows) / len(rows)) if rows else 0)
        print("  before sent card height:", m0["sentCardH"], "| price card Y:", m0["priceCardY"])
        ctx.close()
        return

    r.check(m0["sentBodyHidden"] is True, "단가·견적 진입 시 보낸 견적 기본 접힘", m0)
    base_y = 5416 if vp["width"] < 500 else 3811   # before(5837987) 측정값
    gain = base_y - (m0["priceCardY"] or 0)
    r.check(gain >= (2400 if vp["width"] < 500 else 1800),
            "접힌 배너 덕분에 판매가 카드가 크게 위로 (before %d → now %s, %dpx 단축)" % (base_y, m0["priceCardY"], gain))
    r.check(m0["sentCardH"] <= 110, "접힘 상태 보낸 견적 카드 한 줄(≤110px)", m0["sentCardH"])
    r.check(pg.eval_on_selector_all("#ps-sent-list .ps-sent-row", "els => els.length") == len(SPECS),
            "접혀 있어도 목록 DOM 은 유지(펼치면 즉시 표시)", None)

    # 배너 한 줄
    banner = pg.evaluate("""() => { const el = document.querySelector('#ps-sent-toggle'); if (!el) return null; const r = el.getBoundingClientRect(); return { text: el.textContent.replace(/\\s+/g,' ').trim(), h: Math.round(r.height) }; }""")
    print("  banner:", json.dumps(banner, ensure_ascii=False))
    r.check(banner and "보낸 견적" in banner["text"] and "무응답" in banner["text"] and "일정" in banner["text"], "배너 한 줄 요약", banner)
    r.check(banner and banner["h"] <= 52, "배너 높이 한 줄(≤52px)", banner)
    shot_sent(pg, "sent-collapsed-%s.png" % tag)

    # 펼침 → 초슬림 카드 측정
    expand_sent(pg)
    me = metrics(pg)
    print("  expanded metrics:", json.dumps(me, ensure_ascii=False))
    r.check(me["sentBodyHidden"] is False, "배너 탭 → 펼침")
    hs = me["rowHeights"]
    r.check(hs and max(hs) <= 140, "카드 최대 높이 ≤ 140px (초슬림)", hs)
    avg = sum(hs) / len(hs) if hs else 0
    print("  after row heights:", hs, "avg %.1f" % avg)
    base_h = 289.0 if vp["width"] < 500 else 229.0     # before 평균 카드 높이
    r.check(avg <= base_h * 0.5, "카드 평균 높이 절반 이하 (before %.0f → now %.0f px, %.0f%% 감소)" % (base_h, avg, 100 * (1 - avg / base_h)))
    shot_sent(pg, "sent-expanded-%s.png" % tag)

    ov = overflow(pg)
    r.check(ov["docScroll"] <= ov["inner"] + 1 and ov["cardScroll"] <= ov["cardClient"] + 1 and ov["maxRight"] <= ov["inner"] + 1,
            "펼친 상태 가로 넘침 0", ov)

    # × 숨김 → 토스트 되돌리기
    first_key = pg.eval_on_selector("#ps-sent-list .ps-sent-row", "e => e.getAttribute('data-ps-sent-row')")
    before_n = pg.eval_on_selector_all("#ps-sent-list .ps-sent-row", "els => els.length")
    pg.click('#ps-sent-list .ps-sent-row [data-ps-sent-hide]')
    pg.wait_for_timeout(450)
    after_n = pg.eval_on_selector_all("#ps-sent-list .ps-sent-row", "els => els.length")
    r.check(after_n == before_n - 1, "× 클릭 → 기본 목록에서 1건 숨김", (before_n, after_n))
    tt = text_of(pg, "#toast")
    r.check("정리" in tt, "정리 확인 토스트", tt)
    r.check(pg.query_selector("#toast .toast-act") is not None, "토스트 되돌리기 버튼 존재")
    chip = pg.evaluate("""() => { const e = document.querySelector('#ps-sent-chips [data-ps-sent-f="hidden"]'); return e ? e.textContent.replace(/\\s+/g,' ').trim() : null; }""")
    r.check(chip == "정리됨 1", "상태 칩 맨 끝 '정리됨 N' 갱신", chip)
    r.check(pg.eval_on_selector_all("#ps-sent-list [data-ps-sent-row='%s']" % first_key, "els => els.length") == 0, "숨긴 카드 기본 목록에서 사라짐")
    pg.click("#toast .toast-act")
    pg.wait_for_timeout(450)
    r.check(pg.eval_on_selector_all("#ps-sent-list .ps-sent-row", "els => els.length") == before_n, "토스트 되돌리기 → 원복")
    chip0 = pg.evaluate("""() => { const e = document.querySelector('#ps-sent-chips [data-ps-sent-f="hidden"]'); return e ? e.textContent.replace(/\\s+/g,' ').trim() : null; }""")
    r.check(chip0 == "정리됨 0", "되돌린 뒤 정리됨 0", chip0)

    # × 숨김 → 새로고침 유지 → 정리됨 칩 → 복원
    pg.click('#ps-sent-list .ps-sent-row [data-ps-sent-hide]')
    pg.wait_for_timeout(400)
    pg.reload()
    pg.wait_for_selector('button[data-nav="price"]', state="visible", timeout=15000)
    if not pg.query_selector("#ps-sent"):
        pg.click('button[data-nav="price"]')
        pg.wait_for_selector("#ps-sent", timeout=8000)
    pg.wait_for_timeout(450)
    r.check(pg.evaluate("() => { const b = document.getElementById('ps-sent-body'); return b ? b.hidden : false; }") is True, "새로고침 후에도 보낸 견적 기본 접힘")
    expand_sent(pg)
    n_after = pg.eval_on_selector_all("#ps-sent-list .ps-sent-row", "els => els.length")
    r.check(n_after == before_n - 1, "숨김 상태 새로고침 뒤 유지(localStorage)", n_after)
    pg.click('#ps-sent-chips [data-ps-sent-f="hidden"]')
    pg.wait_for_timeout(350)
    r.check(pg.eval_on_selector_all("#ps-sent-list .ps-sent-row", "els => els.length") == 1, "정리됨 칩 → 숨긴 1건만 표시")
    shot_sent(pg, "sent-hidden-tab-%s.png" % tag)
    rb = pg.query_selector("#ps-sent-list [data-ps-sent-restore]")
    r.check(rb is not None, "정리됨 목록에 복원 버튼")
    if rb:
        rb.click()
        pg.wait_for_timeout(450)
    pg.click('#ps-sent-chips [data-ps-sent-f="all"]')
    pg.wait_for_timeout(350)
    r.check(pg.eval_on_selector_all("#ps-sent-list .ps-sent-row", "els => els.length") == before_n, "복원 → 전체 목록 원복", pg.eval_on_selector_all("#ps-sent-list .ps-sent-row", "els => els.length"))

    # ⋯ 상세(메모) 토글
    pg.click('#ps-sent-list .ps-sent-row [data-ps-sent-exp]')
    pg.wait_for_timeout(300)
    r.check(pg.eval_on_selector_all("#ps-sent-list .ps-sent-row:first-child .ps-sent-extra", "els => els.filter(e => !e.hidden).length") == 1, "⋯ 탭 → 상담 메모·상태변경 패널 펼침")
    r.check(pg.query_selector("#ps-sent-list .ps-sent-row:first-child [data-ps-memo]") is not None, "상담 메모 입력칸 유지(펼침 안)")

    # 이전설치 탭 hero → 자동 펼침 + 스크롤
    pg.click('button[data-nav="reloc"]')
    pg.wait_for_timeout(700)
    hero = pg.query_selector("#go-sent-hero")
    if hero:
        hero.scroll_into_view_if_needed()
        hero.click()
        pg.wait_for_timeout(700)
        st = pg.evaluate("""() => { const b = document.getElementById('ps-sent-body'); const el = document.getElementById('ps-sent'); const r = el ? el.getBoundingClientRect() : null; return { hidden: b ? b.hidden : null, top: r ? Math.round(r.top) : null, active: document.querySelector('[data-nav="price"]').getAttribute('aria-selected') }; }""")
        r.check(st["hidden"] is False and st["active"] == "true", "#go-sent-hero → 단가·견적 이동 + 자동 펼침", st)
        r.check(st["top"] is not None and st["top"] < 200, "#go-sent-hero → 보낸 견적 위치로 스크롤", st)
    else:
        r.check(False, "#go-sent-hero 버튼을 찾지 못함")

    # ---- 판매가 카드 ----
    pg.click('button[data-nav="price"]')
    pg.wait_for_timeout(500)
    r.check(pg.evaluate("() => { const b = document.getElementById('ps-sent-body'); return b ? b.hidden : false; }") is True, "탭 재진입 시 다시 접힘")
    val = pg.input_value("#ps-price")
    vat = text_of(pg, "[data-ps-vatline]")
    print("  price input:", val, "| vatline:", vat.replace("\n", " "))
    r.check(val == "3730000", "판매가 입력칸 = 부가세 포함 최종 금액(3,600,000+230,000−100,000)", val)
    r.check("부가세 포함 최종" in vat and "3,730,000원" in vat, "요약줄에 부가세 포함 최종 3,730,000원", vat)
    r.check(pg.evaluate("() => { const e = document.querySelector('[data-ps-vatline] .ps-vat-tax'); return e ? getComputedStyle(e).fontSize : null; }") in ("9.5px", "10px"),
            "공급가·부가세는 세금계산서용 작은 보조 글씨")
    shot_price_card(pg, "price-card-%s.png" % tag)

    # −10만
    pg.click('[data-ps-px="-100000"]')
    pg.wait_for_timeout(450)
    v1 = pg.input_value("#ps-price"); d1 = pg.input_value("#ps-disc")
    r.check(v1 == "3630000", "−10만 → 최종가 정확히 −100,000 (3,630,000)", v1)
    r.check(d1 == "200000", "−10만 → 할인 칸 200,000 (정상가 3,830,000 − 3,630,000)", d1)
    # +10만
    pg.click('[data-ps-px="100000"]')
    pg.wait_for_timeout(450)
    r.check(pg.input_value("#ps-price") == "3730000", "+10만 → 3,730,000 복귀", pg.input_value("#ps-price"))
    # 직접 입력
    pg.fill("#ps-price", "3500000")
    pg.wait_for_timeout(250)
    mid = text_of(pg, "[data-ps-vatline]")
    r.check("3,500,000원" in mid, "입력 중 실시간 요약 3,500,000원", mid)
    pg.press("#ps-price", "Tab")
    pg.wait_for_timeout(450)
    r.check(pg.input_value("#ps-price") == "3500000" and pg.input_value("#ps-disc") == "330000", "직접 입력 3,500,000 → 할인 330,000 자동 정리", (pg.input_value("#ps-price"), pg.input_value("#ps-disc")))

    # 견적서 모달 금액 검증 (total / supply / vat)
    pg.click('[data-ps-doc="quote"]')
    pg.wait_for_timeout(900)
    qsum = text_of(pg, "#qi-sumwrap").replace("\n", " ")
    print("  quote modal sum:", qsum)
    r.check("3,500,000원" in qsum, "견적서 모달 최종 특별가 3,500,000원", qsum)
    r.check("3,181,818원" in qsum, "견적서 모달 공급가액 3,181,818원", qsum)
    r.check("318,182원" in qsum, "견적서 모달 부가세 318,182원", qsum)
    r.check("330,000원" in qsum, "견적서 모달 할인 −330,000원", qsum)
    pg.click("#qi-close")
    pg.wait_for_timeout(400)

    # 계산가로
    pg.click('[data-ps-px="reset"]')
    pg.wait_for_timeout(450)
    r.check(pg.input_value("#ps-price") == "3830000" and pg.input_value("#ps-disc") == "0", "계산가로 → 자동 계산 최종가 3,830,000 · 할인 0", (pg.input_value("#ps-price"), pg.input_value("#ps-disc")))
    # +10만 (정상가 초과 → 정상가 상향)
    pg.click('[data-ps-px="100000"]')
    pg.wait_for_timeout(450)
    r.check(pg.input_value("#ps-price") == "3930000", "+10만(정상가 위) → 3,930,000", pg.input_value("#ps-price"))
    pg.click('[data-ps-px="reset"]')
    pg.wait_for_timeout(450)

    # 기준가 계산 불변
    base_price = pg.evaluate("() => window.__psPriceFor('value', 2000, 2000, 2280)")
    r.check(base_price == 3600000, "단가 엔진 기준가 불변(슈퍼싱글 2000×2000 = 3,600,000)", base_price)

    # 보낸 견적 → 계약금 확인 → 일정 모달 금액(전환 페이로드)
    expand_sent(pg)
    pg.click("#ps-sent-list .ps-sent-row [data-ps-sent-conv]")
    pg.wait_for_timeout(500)
    qs = text_of(pg, "#qs-body").replace("\n", " ")
    print("  qs modal:", qs[:160])
    r.check("총액 (부가세 포함)" in qs and "공급가액" in qs and "원" in qs, "계약금 확인 모달에 총액·공급가액 표시")
    pg.click("#qs-close")
    pg.wait_for_timeout(300)

    ov2 = overflow(pg)
    r.check(ov2["docScroll"] <= ov2["inner"] + 1, "390/1280 최종 가로 넘침 0", ov2)
    r.check(len(errs) == 0, "JS 페이지 오류 0", errs[:3])
    ctx.close()


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(ROOT))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    httpd.daemon_threads = True
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % port
    r = Runner()
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            run_view(r, br, base, {"width": 390, "height": 844}, "390", True)
            run_view(r, br, base, {"width": 1280, "height": 1000}, "1280", True)
            br.close()
    finally:
        httpd.shutdown()
    print("\nPASS %d · FAIL %d" % (r.ok, len(r.fails)))
    if r.fails:
        for f in r.fails:
            print("  - " + f)
        sys.exit(1)
    if BEFORE:
        sys.exit(0)


if __name__ == "__main__":
    main()

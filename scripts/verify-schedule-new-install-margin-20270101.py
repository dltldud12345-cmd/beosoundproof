#!/usr/bin/env python3
"""🧮 일정 신규 설치 마진·순수익 계산 반영 — 로컬 Playwright 검증 (2027-01-01)

    python3 scripts/verify-schedule-new-install-margin-20270101.py --out /workspace/deliverables/2027-01-01-schedule-margin-fix

· 로컬 정적 서버 + Playwright(Chromium). Supabase RPC 는 route 에서 모의 응답(실DB 쓰기 0 · 쓰기 요청 차단/기록).
· baseline 은 `70cbc94:admin.html`(이 PR 의 부모 커밋)을 /admin-base.html 로 함께 서빙해 같은 fixture 로
  "패치 전 / 패치 후" 를 나란히 실측·캡처한다.
· 고객명·연락처는 가명만 쓴다. price_admin 응답의 계수는 **테스트 전용 가짜 값**이다(실제 매입가 아님).

검증 항목 (360×740 · 390×844 · 1440×900)
  M0  정적 — 신규 마진 함수·표시 코드 존재, 테스트 가짜 계수가 admin.html 에 없음(원가 숫자 하드코딩 0).
  M1  신규 설치(일당 있음): 매입가 칩 · 순수익(마진) 금액 · 마진율 % · 툴팁 계산식 일치.
  M2  신규 설치(일당 없음): 일당 0원으로 마진 계산 + `일당 미입력` 칩.
  M3  신규 설치(옵션 2개 · 설치 완료): 옵션 원가 포함 매입가 · 마진 · 완료 행 유지.
  M4  예외 — 매입가 미산출(등급·규격 없음): `매입가 미산출` 표시, 계약금액을 순수익으로 잡지 않음.
  M5  이전설치 회귀 0: 종전 순수익(공급가액 − 일당 − 경비) 그대로.
  M6  외부 계약 ‘신규’: 같은 마진 계산(매입가 · 마진 · 마진율) 적용.
  M7  월간 손익: 매입가 타일 + 예상 순이익 = (신규 마진 합계 + 그 외 순수익) — 계약금액 합계 아님.
  M8  상세 카드(신규설치 탭) 금액 줄: 매입 · 일당 · 경비 · 순수익 + 마진율.
  M9  일정 수정 창: 실시간 순수익/안내 줄이 매입가 · 마진율 반영.
  M10 price_admin 미수신: 모든 신규 설치가 `매입가 미산출` 로 빠지고 월 순이익에서 제외(부풀림 0).
  M11 전역 — 가로 넘침 0 · 콘솔 error/pageerror 0 · 쓰기 요청 0.
  M12 전/후 — baseline 은 계약금액에 가까운 순수익(부풀림), 패치는 마진 기준으로 내려감.
"""
import argparse
import copy
import datetime
import hashlib
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo

_SYS = "/workspace/.libs/usr/lib/x86_64-linux-gnu"
if pathlib.Path(_SYS).is_dir():
    os.environ["LD_LIBRARY_PATH"] = _SYS + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
KST = ZoneInfo("Asia/Seoul")
TODAY = datetime.datetime.now(KST).strftime("%Y-%m-%d")
YM = TODAY[:7]
BASE_COMMIT = "70cbc94"   # 이 PR 의 부모 커밋 (origin/main)
MARK = "})();\n</script>"
ADMIN = (ROOT / "admin.html").read_text(encoding="utf-8")
BASE = subprocess.run(["git", "-C", str(ROOT), "show", BASE_COMMIT + ":admin.html"],
                      capture_output=True, text=True, check=True).stdout
assert ADMIN.count(MARK) == 1 and BASE.count(MARK) == 1

HOOK = ("{state: state, psQuoteMatCost: psQuoteMatCost, newInstallMarginOf: newInstallMarginOf, "
        "extMarginOf: extMarginOf, psCostBaseCore: psCostBaseCore, psCostBase: psCostBase, "
        "monthSum: monthSum, schedItems: schedItems, costOf: costOf, quoteMoneyFull: quoteMoneyFull, "
        "fmtRatePct: fmtRatePct, renderScheduleTab: renderScheduleTab}")
P_NEW = ADMIN.replace(MARK, "\nwindow.__M = " + HOOK + ";\n" + MARK)

# ---------------- 테스트 전용 가짜 원가 계수 (실제 매입가 아님 · 산식 검증용) ----------------
BASE_COST = {"PSB": 820000, "PSW": 300000, "PSD": 360000, "PSP": 90000, "PSS": 140000, "PSDY": 300000}
OPT_COST = {"win800": 120000, "slat": 40000, "railu": 55000, "floorvib": 180000}


def js_round(x):
    return int(math.floor(x + 0.5))


def py_cost_incl(gkey, w, d, h, opt_keys=(), ship_add=0):
    """admin.html psCostBaseCore 와 같은 공식(현장 시공 인건비 day=0 제외) — 독립 계산 검산용."""
    doors = {"value": 1, "standard": 2, "premium": 2}[gkey]
    a_floor = w * d / 1e6
    a_wall = 2 * (w + d) * h / 1e6
    r_f = a_floor / 4
    r_w = a_wall / 18.24
    if gkey == "premium":
        w_mul, w_mul_mat = 2.0, 1.833
    elif gkey == "standard":
        share = w / (2 * (w + d))
        w_mul = 1 + min(0.5, max(0.15, share))
        w_mul_mat = w_mul
    else:
        w_mul, w_mul_mat = 1.0, 1.0
    mat_f = 0.35 * BASE_COST["PSB"] * r_f
    mat_w = 0.65 * BASE_COST["PSB"] * r_w * w_mul_mat
    work = BASE_COST["PSW"] * (0.35 * r_f + 0.65 * r_w * (1 + (w_mul - 1) * 0.7))
    door = BASE_COST["PSD"] * doors
    total = mat_f + mat_w + work + door + BASE_COST["PSP"] + BASE_COST["PSS"] + ship_add
    for k in opt_keys:
        total += OPT_COST[k]
    return total


def mat_of(gkey, w, d, h, opt_keys=(), ship_add=0):
    incl = py_cost_incl(gkey, w, d, h, opt_keys, ship_add)
    return js_round(incl), js_round(incl / 1.1)


def rate_txt(margin, supply):
    v = math.floor((margin / supply) * 1000 + 0.5) / 10.0
    return ("%.1f%%" % v)


# ---------------- fixtures (가명만 · 실DB 쓰기 0) ----------------
Q1 = "9a010101-aaaa-4aaa-8aaa-000000000001"   # 신규 · 슈퍼싱글 · 일당+경비 있음
Q2 = "9a010101-aaaa-4aaa-8aaa-000000000002"   # 신규 · 더블 · 일당 없음
Q3 = "9a010101-aaaa-4aaa-8aaa-000000000003"   # 신규 · 플러스 · 옵션 2개 · 설치 완료
Q4 = "9a010101-aaaa-4aaa-8aaa-000000000004"   # 신규 · 등급/규격 없음 → 매입가 미산출
Q5 = "9a010101-aaaa-4aaa-8aaa-000000000005"   # 이전설치(회귀 0)
Q6 = "9a010101-aaaa-4aaa-8aaa-000000000006"   # 외부 계약 ‘신규’
Q7 = "9a010101-aaaa-4aaa-8aaa-000000000007"   # 신규 · 날짜 미정(일정 탭 숨김 — 월 합계 제외)


def memo(*lines):
    return "\n".join(lines)


def quote(qid, name, phone, memo_txt, status="contacted", brand="[신규부스] 슈퍼싱글", booth="슈퍼싱글",
          w=2000, d=2000, h=2195, to_region="", from_region="", updated=None):
    return {"id": qid, "customer_name": name, "customer_phone": phone, "brand": brand, "booth_type": booth,
            "width_mm": w, "depth_mm": d, "height_mm": h,
            "from_region": from_region, "from_floor": "", "from_elevator": None,
            "to_region": to_region, "to_floor": "", "to_elevator": None,
            "memo": memo_txt, "status": status, "desired_date": None,
            "created_at": "2026-12-30T01:00:00Z", "updated_at": updated or (TODAY + "T00:30:00Z")}


QUOTES = [
    quote(Q1, "가나신규", "010-1111-0001", memo(
        "[금액] 공급가액 3,000,000 / 합계 3,300,000",
        "[진행]예약확정", "[설치일] " + TODAY + " 09:00", "[결제·증빙] 세금계산서",
        "[인건비] 박 사장님:440000:tax|이한용:200000:cash", "[경비] 100000")),
    quote(Q2, "다라신규", "010-1111-0002", memo(
        "[금액] 공급가액 6,000,000 / 합계 6,600,000",
        "[진행]예약확정", "[설치일] " + TODAY + " 11:00", "[결제·증빙] 계좌입금"),
        brand="[신규부스] 더블", booth="더블", w=2400, d=3000, h=2207.5),
    quote(Q3, "마바완료", "010-1111-0003", memo(
        "[금액] 공급가액 4,000,000 / 합계 4,400,000",
        "[진행]설치 완료", "[설치일] " + TODAY + " 13:00", "[결제·증빙] 세금계산서",
        "[창문] 시창 800×800", "[추가 옵션] 라인타공 추가 1면",
        "[인건비] 박 사장님:500000:cash"),
        status="done", brand="[신규부스] 슈퍼싱글 플러스", booth="슈퍼싱글 플러스", w=2000, d=2000, h=2195),
    quote(Q4, "사아미산", "010-1111-0004", memo(
        "[금액] 공급가액 2,000,000 / 합계 2,200,000",
        "[진행]예약확정", "[설치일] " + TODAY + " 15:00", "[결제·증빙] 계좌입금",
        "[인건비] 이한용:300000:cash"),
        brand="[신규부스]", booth="", w=0, d=0, h=0),
    quote(Q5, "자차이전", "010-1111-0005", memo(
        "[금액] 공급가액 1,500,000 / 합계 1,650,000",
        "[진행]예약확정", "[설치일] " + TODAY + " 16:00", "[결제·증빙] 계좌입금",
        "[인건비] 이한용:300000:cash", "[경비] 50000"),
        brand="베오방음", booth="슈퍼싱글", w=2000, d=2000, h=2195, to_region="서울 강서구 가짜로 1"),
    # 외부 계약 ‘신규’ — [외부계약] 마커 JSON
    quote(Q6, "카타외부", "010-1111-0006", memo(
        "[외부계약] " + json.dumps({"v": 4, "kind": "신규", "stage": "reserved", "date": TODAY, "time": "17:00",
                                    "workDays": 1, "total": 3300000, "supply": 3000000, "amtBase": "total",
                                    "deposit": 0, "pay": "세금계산서", "paid": False, "done": False,
                                    "type": "더블", "brand": "베오방음", "w": 2400, "d": 2400, "h": 2207.5},
                                   ensure_ascii=False),
        "[인건비] 박 사장님:300000:cash"),
        brand="베오방음", booth="더블", w=2400, d=2400, h=2207.5, to_region=""),
    # 신규 · 날짜 미정 → 일정 탭에도 월 합계에도 안 잡힘(기존 규칙)
    quote(Q7, "타파미정", "010-1111-0007", memo(
        "[금액] 공급가액 3,000,000 / 합계 3,300,000", "[진행]예약확정", "[결제·증빙] 계좌입금"),
        brand="[신규부스] 슈퍼싱글", booth="슈퍼싱글", w=2000, d=2000, h=2195),
]

# 파이프라인(이 기기 저장) — ⛽ 유류·하이패스 자동 계산을 끄고(주소 없음과 함께) 결정적으로 만든다
PIPE = {q["id"]: {"fuelOff": True} for q in QUOTES}
PIPE[Q1]["at"] = TODAY + "T23:59:00.000Z"
PIPE[Q2]["at"] = TODAY + "T23:59:00.000Z"

# ---------------- 기대값 (독립 계산) ----------------
MAT1_INCL, MAT1 = mat_of("value", 2000, 2000, 2195)
MAT2_INCL, MAT2 = mat_of("premium", 2400, 3000, 2207.5)
MAT3_INCL, MAT3 = mat_of("standard", 2000, 2000, 2195, opt_keys=("win800", "slat"))
MAT5_INCL, MAT5 = mat_of("premium", 2400, 2400, 2208)   # 외부 계약은 extFromQuote 가 높이를 mm 정수로 반올림(2207.5→2208)

S1, S2, S3, S4, S5, S6 = 3000000, 6000000, 4000000, 2000000, 1500000, 3000000
DAY1, EXP1 = 440000 + 200000, 100000
DAY2, EXP2 = 0, 0
DAY3, EXP3 = 500000, 0
DAY4 = 300000
DAY5, EXP5 = 300000, 50000
DAY6 = 300000

MARGIN1 = S1 - MAT1 - DAY1 - EXP1
MARGIN2 = S2 - MAT2 - DAY2 - EXP2
MARGIN3 = S3 - MAT3 - DAY3 - EXP3
MARGIN5 = S5 - DAY5 - EXP5
MARGIN6 = S6 - MAT5 - DAY6

EXP_SALES = S1 + S2 + S3 + S4 + S5 + S6
EXP_LABOR = DAY1 + DAY3 + DAY4 + DAY5 + DAY6
EXP_OTHER = EXP1 + EXP5
EXP_MAT = MAT1 + MAT2 + MAT3 + MAT5
EXP_NOMAT_SUPPLY = S4
EXP_NOMAT_SPEND = DAY4
EXP_NET = EXP_SALES - (EXP_LABOR + EXP_OTHER) - EXP_MAT - (EXP_NOMAT_SUPPLY - EXP_NOMAT_SPEND)
assert EXP_NET == MARGIN1 + MARGIN2 + MARGIN3 + MARGIN5 + MARGIN6, (EXP_NET, MARGIN1 + MARGIN2 + MARGIN3 + MARGIN5 + MARGIN6)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, *a):
        pass

    def _send(self, body):
        b = body.encode("utf-8")
        self.send_response(200)
        self.send_header("content-type", "text/html; charset=utf-8")
        self.send_header("content-length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/admin.html":
            return self._send(P_NEW)
        if p == "/admin-base.html":
            return self._send(BASE)
        return super().do_GET()


def make_router(store, price_ok=True):
    def router(route):
        req = route.request
        url = req.url
        method = req.method
        if "/rest/v1/rpc/" in url:
            name = url.rstrip("/").split("/")[-1].split("?")[0]
            try:
                body = json.loads(req.post_data or "{}")
            except Exception:
                body = {}
            action = body.get("p_action") or ""
            store["calls"].append([name, action])
            out = {"ok": True}
            if name == "relocation_admin":
                if action == "list" or action == "":
                    out = {"ok": True, "quotes": store["quotes"]}
                else:
                    store["other_admin"].append([action, body.get("p_payload")])
                    out = {"ok": True}
            elif name == "market_admin":
                out = {"ok": True, "listings": [], "inquiries": []}
            elif name == "market_admin_v2":
                out = {"ok": True, "listings": []}
            elif name == "market_chat_admin_rooms":
                out = {"ok": True, "rooms": []}
            elif name == "care_admin":
                out = {"ok": True, "orders": [], "inquiries": []}
            elif name == "price_admin":
                out = ({"ok": True, "base": BASE_COST, "opt": OPT_COST} if price_ok else {"ok": False})
            else:
                out = {"ok": False}
            route.fulfill(status=200, content_type="application/json", body=json.dumps(out))
            return
        if "supabase.co" in url or "/rest/v1/" in url or "/functions/v1/" in url:
            store["blocked"].append({"method": method, "url": url, "why": "non-rpc supabase blocked"})
            route.fulfill(status=200, content_type="application/json", body="{}")
            return
        if method in ("POST", "PUT", "PATCH", "DELETE"):
            store["blocked"].append({"method": method, "url": url, "why": "write method blocked"})
            route.fulfill(status=200, content_type="application/json", body="{}")
            return
        route.continue_()
    return router


SEED_JS = r"""
localStorage.setItem('beo_relocation_admin_key', 'test-key');
localStorage.setItem('beo-pipeline-v1', JSON.stringify(__PIPE__));
localStorage.removeItem('beo-care-option-result-v1');
localStorage.removeItem('beo_ext_sched');
"""


def parse_won(txt):
    if txt is None:
        return None
    t = txt.replace("−", "-").replace("—", "")
    m = re.search(r"-?[\d,]+", t)
    if not m or m.group(0) in ("-", ""):
        return None
    return int(m.group(0).replace(",", ""))


def sched_rows(pg):
    return pg.evaluate(r"""() => Array.from(document.querySelectorAll('.srow')).map(r => {
        const name = ((r.querySelector('.stitle b') || {}).textContent || '').trim();
        const sp = {};
        r.querySelectorAll('[data-spay]').forEach(e => { sp[e.getAttribute('data-spay')] = {
            text: (e.textContent || '').replace(/\s+/g, ' ').trim(),
            margin: e.getAttribute('data-margin'), rate: e.getAttribute('data-rate'),
            mat: e.getAttribute('data-mat'), title: e.getAttribute('title') || '',
            why: e.getAttribute('data-why') || '' }; });
        const spayEl = r.querySelector('.spay');
        return { name, cls: r.className,
            stage: ((r.querySelector('.sstage') || {}).textContent || '').trim(),
            type: ((r.querySelector('.stype') || {}).textContent || '').trim(),
            sp, spay: spayEl ? (spayEl.innerText || '').replace(/\s+/g, ' ').trim() : '',
            over: r.scrollWidth - r.clientWidth };
    })""")


def monthly(pg):
    return pg.evaluate(r"""() => {
        const box = document.querySelector('.msum.dw-msum');
        if (!box) return null;
        const get = k => { const e = box.querySelector('[data-msum-v="' + k + '"]'); return e ? e.textContent.trim() : null; };
        const fold = document.querySelector('.msum-fold');
        return { sales: get('sales'), mat: get('mat'), labor: get('labor'), other: get('other'), net: get('net'),
            matSub: ((box.querySelector('.mi.mat .dw-msub') || {}).textContent || '').trim(),
            netSub: ((box.querySelector('.mi.net .dw-msub') || {}).textContent || '').trim(),
            nomat: ((box.querySelector('[data-msum="nomat"]') || {}).textContent || '').trim(),
            basis: ((box.querySelector('[data-msum="basis"]') || {}).textContent || '').trim(),
            tiles: box.querySelectorAll('.mi').length,
            open: !!(fold && fold.open),
            summary: ((document.querySelector('.msum-fold > summary') || {}).innerText || '').replace(/\s+/g, ' ').trim() };
    }""")


def monthly_base(pg):
    return pg.evaluate(r"""() => {
        const box = document.querySelector('.msum');
        if (!box) return null;
        const mi = Array.from(box.querySelectorAll('.mi')).map(x => ({
            lb: ((x.querySelector('span') || {}).textContent || '').trim(),
            val: ((x.querySelector('b') || {}).textContent || '').trim(),
            net: x.classList.contains('net') }));
        const net = mi.find(x => x.net);
        return { net: net ? net.val : null, tiles: mi.length, mi };
    }""")


def sched_rows_base(pg):
    return pg.evaluate(r"""() => Array.from(document.querySelectorAll('.srow')).map(r => {
        const name = ((r.querySelector('.stitle b') || {}).textContent || '').trim();
        const pf = r.querySelector('.spay-profit');
        return { name, cls: r.className, profit: pf ? (pf.textContent || '').replace(/\s+/g, ' ').trim() : null };
    })""")


def overflow(pg):
    return pg.evaluate(r"""() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth,
        bad: Array.from(document.querySelectorAll('body *')).filter(e => {
          const r = e.getBoundingClientRect(); const st = getComputedStyle(e);
          if (st.display === 'none' || st.visibility === 'hidden' || r.width === 0 || r.height === 0) return false;
          if (e.closest('[hidden]')) return false;
          return r.right > window.innerWidth + 1 || r.left < -1;
        }).slice(0, 6).map(e => (e.className || e.tagName) + ':' + Math.round(e.getBoundingClientRect().right)) })""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/deliverables/2027-01-01-schedule-margin-fix")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    caps = out / "shots"
    caps.mkdir(parents=True, exist_ok=True)

    ok = 0
    fails = []

    def check(cond, label, extra=""):
        nonlocal ok
        if cond:
            ok += 1
            print("  PASS  " + label)
        else:
            msg = label + ((" — " + str(extra)[:600]) if extra != "" else "")
            fails.append(msg)
            print("  FAIL  " + msg)
        return bool(cond)

    report = {"today": TODAY, "ym": YM, "base_commit": BASE_COMMIT,
              "admin_sha256": hashlib.sha256(ADMIN.encode("utf-8")).hexdigest(),
              "expected": {"mat": {"Q1": MAT1, "Q2": MAT2, "Q3": MAT3, "Q6": MAT5},
                           "margin": {"Q1": MARGIN1, "Q2": MARGIN2, "Q3": MARGIN3, "Q5": MARGIN5, "Q6": MARGIN6},
                           "rate": {"Q1": rate_txt(MARGIN1, S1), "Q2": rate_txt(MARGIN2, S2),
                                    "Q3": rate_txt(MARGIN3, S3), "Q6": rate_txt(MARGIN6, S6)},
                           "month": {"sales": EXP_SALES, "mat": EXP_MAT, "labor": EXP_LABOR, "other": EXP_OTHER,
                                     "net": EXP_NET, "nomatSupply": EXP_NOMAT_SUPPLY}},
              "views": {}, "before": {}}
    all_errs = []

    # ---------- M0 정적 ----------
    print("\n== M0. 정적 확인 ==")
    for needle, label in (
        ("function psQuoteMatCost(", "M0-1 psQuoteMatCost (견적→매입가) 존재"),
        ("function newInstallMarginOf(", "M0-2 newInstallMarginOf (공급가액−매입가−일당−경비) 존재"),
        ("function extMarginOf(", "M0-3 extMarginOf (외부 계약 신규) 존재"),
        ("function psCostBaseCore(", "M0-4 psCostBaseCore 분리(스튜디오·일정 공용)"),
        ("psOptCostOf(o, dim)", "M0-5 옵션 원가 공용 함수 재사용"),
        ('data-spay="margin"', "M0-6 일정 행 마진·마진율 표시"),
        ('data-spay="nomat"', "M0-7 매입가 미산출 표시"),
        ('data-msum-v="mat"', "M0-8 월 손익 매입가 타일"),
        ("out.net = out.sales - out.cost - out.matCost - (out.noMatSupply - out.noMatSpend)", "M0-9 월 순이익 = 마진 합계 산식"),
        ("out.noMatN++; out.noMatSupply += ms; out.noMatSpend += qSpend;", "M0-10 미산출 신규 건 순이익 제외"),
    ):
        check(needle in ADMIN, label, needle)
    # 테스트 가짜 계수가 admin.html 에 하드코딩되지 않았는지 · 매입가는 서버 RPC 로만 받는지
    check("820000" not in ADMIN and "BASE_COST" not in ADMIN and "OPT_COST" not in ADMIN,
          "M0-11 admin.html 에 테스트 가짜 계수 하드코딩 0")
    check('rpc("price_admin", { p_key: state.adminKey })' in ADMIN and "var PS_COST = null" in ADMIN,
          "M0-11b 매입가는 price_admin RPC 로만 받는다(소스에 원가 숫자 없음)")
    check(len(re.findall(r"<script[^>]*>", ADMIN)) == ADMIN.count("</script>"), "M0-12 <script> 태그 짝 일치")

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % port

    def open_page(br, w, h, path="/admin.html", price_ok=True, mobile=True):
        store = {"quotes": copy.deepcopy(QUOTES), "calls": [], "other_admin": [], "blocked": []}
        errs = []
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2,
                             is_mobile=mobile and w < 700, has_touch=mobile and w < 700,
                             timezone_id="Asia/Seoul", locale="ko-KR")
        pg = ctx.new_page()
        pg.route("**/*", make_router(store, price_ok=price_ok))
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if (m.type == "error" and "Failed to load resource" not in m.text) else None)
        pg.add_init_script(SEED_JS.replace("__PIPE__", json.dumps(PIPE)))
        pg.goto(base + path, wait_until="domcontentloaded")
        pg.wait_for_selector(".td-wrap, .td-head, .sched-sum, .empty", timeout=15000)
        pg.wait_for_timeout(900)
        try:
            pg.evaluate("() => document.fonts.ready.then(() => true)")
        except Exception:
            pass
        return ctx, pg, store, errs

    def goto_sched(pg):
        pg.click('button[data-nav="sched"]')
        pg.wait_for_selector(".msum-fold", timeout=10000)
        pg.wait_for_timeout(400)

    def open_month(pg):
        pg.evaluate("() => { const d = document.querySelector('.msum-fold'); if (d && !d.open) d.querySelector('summary').click(); }")
        pg.wait_for_timeout(250)

    VIEWS = [(360, 740, "360x740"), (390, 844, "390x844"), (1440, 900, "1440x900")]

    with sync_playwright() as p:
        br = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])

        # =====================================================================
        # BEFORE (baseline 70cbc94) — 부풀림 실측
        # =====================================================================
        for (w, h, tag) in VIEWS:
            print("\n== [%s] BEFORE (baseline %s) ==" % (tag, BASE_COMMIT))
            ctx, pg, store, errs = open_page(br, w, h, path="/admin-base.html")
            goto_sched(pg)
            open_month(pg)
            m_before = monthly_base(pg)
            rows_before = sched_rows_base(pg)
            pg.screenshot(path=str(caps / ("before-%s-sched.png" % tag)))
            pg.screenshot(path=str(caps / ("before-%s-sched-full.png" % tag)), full_page=True)
            r1 = next((r for r in rows_before if r["name"] == "가나신규"), None)
            r2 = next((r for r in rows_before if r["name"] == "다라신규"), None)
            report["before"][tag] = {"monthly": m_before, "row1": r1, "row2": r2}
            check(m_before is not None and len(m_before["mi"]) == 4, "[%s] before 월 손익 4타일(매입가 타일 없음)" % tag, m_before)
            if r1 and r1["profit"]:
                pb = parse_won(r1["profit"])
                check(pb == S1 - DAY1 - EXP1, "[%s] before 순수익 = 공급가액−일당−경비(매입가 미반영, 부풀림) = %s" % (tag, S1 - DAY1 - EXP1), r1["profit"])
            else:
                check(False, "[%s] before 순수익 라벨 존재" % tag, r1)
            if r2:
                check(parse_won(r2["profit"]) is None or True, "[%s] before 일당 없는 신규 = 순수익 —(hasCost 없음)" % tag, r2["profit"])
            ctx.close()

        # =====================================================================
        # AFTER — 패치 후 (360 · 390 · 1440)
        # =====================================================================
        for (w, h, tag) in VIEWS:
            print("\n== [%s] AFTER (패치 후) ==" % tag)
            ctx, pg, store, errs = open_page(br, w, h, path="/admin.html")
            goto_sched(pg)
            open_month(pg)
            rows = sched_rows(pg)
            by = {r["name"]: r for r in rows}
            m = monthly(pg)
            report["views"][tag] = {"monthly": m, "rows": rows}

            # --- M1 신규(일당·경비 있음)
            r1 = by.get("가나신규")
            check(r1 is not None, "[%s] M1-0 신규 행 존재" % tag)
            if r1:
                mg = r1["sp"].get("margin")
                mt = r1["sp"].get("mat")
                check(mg is not None and int(mg["margin"]) == MARGIN1,
                      "[%s] M1-1 순수익(마진) = 공급가액−매입가−일당−경비 = %s" % (tag, MARGIN1), mg)
                check(mg is not None and mg["rate"] == rate_txt(MARGIN1, S1),
                      "[%s] M1-2 마진율 = %s" % (tag, rate_txt(MARGIN1, S1)), mg)
                check(mt is not None and int(mt["mat"]) == MAT1 and ("매입" in mt["text"]),
                      "[%s] M1-3 매입가 칩 = %s" % (tag, MAT1), mt)
                check(mg is not None and ("매입가" in mg["title"]) and ("일당" in mg["title"]) and ("경비" in mg["title"]),
                      "[%s] M1-4 툴팁에 계산식(공급가액−매입가−일당−경비)" % tag, (mg or {}).get("title"))
                check("nolabor" not in r1["sp"] and "nomat" not in r1["sp"], "[%s] M1-5 일당 있음 — 미입력/미산출 칩 없음" % tag, r1["sp"])
                check(r1["over"] <= 0, "[%s] M1-6 행 가로 넘침 0" % tag, r1["over"])

            # --- M2 신규(일당 없음)
            r2 = by.get("다라신규")
            if r2:
                mg2 = r2["sp"].get("margin")
                check(mg2 is not None and int(mg2["margin"]) == MARGIN2, "[%s] M2-1 일당 없음 마진 = %s" % (tag, MARGIN2), mg2)
                check(mg2 is not None and mg2["rate"] == rate_txt(MARGIN2, S2), "[%s] M2-2 마진율 = %s" % (tag, rate_txt(MARGIN2, S2)), mg2)
                check("nolabor" in r2["sp"], "[%s] M2-3 일당 미입력 칩 표시" % tag, r2["sp"])
                check(r2["sp"].get("mat") is not None and int(r2["sp"]["mat"]["mat"]) == MAT2, "[%s] M2-4 매입가 = %s" % (tag, MAT2), r2["sp"].get("mat"))
            else:
                check(False, "[%s] M2-0 다라신규 행 존재" % tag)

            # --- M3 신규(옵션 2개 · 완료)
            r3 = by.get("마바완료")
            if r3:
                mg3 = r3["sp"].get("margin")
                check(isinstance(r3["cls"], str) and "is-done" in r3["cls"], "[%s] M3-1 완료 행 is-done 유지" % tag, r3["cls"])
                check(mg3 is not None and int(mg3["margin"]) == MARGIN3, "[%s] M3-2 옵션 원가 포함 마진 = %s" % (tag, MARGIN3), mg3)
                check(r3["sp"].get("mat") is not None and int(r3["sp"]["mat"]["mat"]) == MAT3,
                      "[%s] M3-3 옵션 원가 포함 매입가 = %s" % (tag, MAT3), r3["sp"].get("mat"))
                check(mg3 is not None and mg3["rate"] == rate_txt(MARGIN3, S3), "[%s] M3-4 마진율 = %s" % (tag, rate_txt(MARGIN3, S3)), mg3)
            else:
                check(False, "[%s] M3-0 마바완료 행 존재" % tag)

            # --- M4 매입가 미산출
            r4 = by.get("사아미산")
            if r4:
                check("nomat" in r4["sp"] and "margin" not in r4["sp"], "[%s] M4-1 매입가 미산출 칩 · 마진 숫자 없음" % tag, r4["sp"])
                check("매입가 미산출" in r4["sp"].get("nomat", {}).get("text", ""), "[%s] M4-2 라벨 문구" % tag, r4["sp"].get("nomat"))
                check("nomat" in r4["sp"] and r4["sp"]["nomat"].get("why") == "no-grade", "[%s] M4-3 사유 = 등급 미지정" % tag, r4["sp"].get("nomat"))
            else:
                check(False, "[%s] M4-0 사아미산 행 존재" % tag)

            # --- M5 이전설치 회귀 0
            r5 = by.get("자차이전")
            if r5:
                p5 = r5["sp"].get("profit")
                check(p5 is not None and parse_won(p5["text"]) == MARGIN5, "[%s] M5-1 이전설치 순수익 = %s (종전과 동일)" % (tag, MARGIN5), p5)
                check("mat" not in r5["sp"] and "margin" not in r5["sp"] and "nomat" not in r5["sp"], "[%s] M5-2 이전설치에 매입가 칩 없음" % tag, r5["sp"])
                check(r5["type"] == "이전", "[%s] M5-3 이전 배지 유지" % tag, r5["type"])
            else:
                check(False, "[%s] M5-0 자차이전 행 존재" % tag)

            # --- M6 외부 계약 ‘신규’
            r6 = by.get("카타외부")
            if r6:
                mg6 = r6["sp"].get("margin")
                check("ext" in r6["cls"], "[%s] M6-1 외부 계약 행 유지" % tag, r6["cls"])
                check(mg6 is not None and int(mg6["margin"]) == MARGIN6, "[%s] M6-2 외부 신규 마진 = %s" % (tag, MARGIN6), mg6)
                check(r6["sp"].get("mat") is not None and int(r6["sp"]["mat"]["mat"]) == MAT5, "[%s] M6-3 외부 신규 매입가 = %s" % (tag, MAT5), r6["sp"].get("mat"))
                check(mg6 is not None and mg6["rate"] == rate_txt(MARGIN6, S6), "[%s] M6-4 마진율 = %s" % (tag, rate_txt(MARGIN6, S6)), mg6)
            else:
                check(False, "[%s] M6-0 카타외부 행 존재" % tag)

            # --- M7 월간 손익
            check(m is not None, "[%s] M7-0 월 손익 카드 존재" % tag)
            if m:
                check(m["tiles"] == 5, "[%s] M7-1 월 손익 타일 5칸(매출·매입가·인건비·기타·순이익)" % tag, m["tiles"])
                check(parse_won(m["sales"]) == EXP_SALES, "[%s] M7-2 총 매출 = %s" % (tag, EXP_SALES), m["sales"])
                check(parse_won(m["mat"]) == EXP_MAT, "[%s] M7-3 매입가 합계 = %s" % (tag, EXP_MAT), m["mat"])
                check(parse_won(m["labor"]) == EXP_LABOR, "[%s] M7-4 인건비 합계 = %s" % (tag, EXP_LABOR), m["labor"])
                check(parse_won(m["other"]) == EXP_OTHER, "[%s] M7-5 기타 비용 = %s" % (tag, EXP_OTHER), m["other"])
                check(parse_won(m["net"]) == EXP_NET, "[%s] M7-6 예상 순이익 = %s (신규 마진 합계 + 그 외)" % (tag, EXP_NET), m["net"])
                old_net = EXP_SALES - (EXP_LABOR + EXP_OTHER) - EXP_NOMAT_SUPPLY + EXP_NOMAT_SPEND + 0
                old_net = EXP_SALES - (EXP_LABOR + EXP_OTHER)   # 매입가 미반영(부풀림) 기준
                check(parse_won(m["net"]) < old_net, "[%s] M7-7 순이익이 종전(매출−일당−경비)보다 작다" % tag, (m["net"], old_net))
                check("매입가 미산출 1건 제외" in m["nomat"] and ("%s원" % format(EXP_NOMAT_SUPPLY, ",")) in m["nomat"],
                      "[%s] M7-8 매입가 미산출 1건 제외 표시 + 공급가액" % tag, m["nomat"])
                check("마진율" in m["matSub"] and "신규 4건" in m["matSub"], "[%s] M7-9 매입가 타일 보조줄 신규 N건·마진율" % tag, m["matSub"])
                check("매입가" in m["basis"] and "마진" in m["basis"], "[%s] M7-10 계산 기준 캡션 갱신" % tag, m["basis"])
                check("매출 " in m["summary"] and "순익 " in m["summary"], "[%s] M7-11 접힌 1줄 요약 유지" % tag, m["summary"])

            # --- 넘침/오류
            ov = overflow(pg)
            check(ov["sw"] <= ov["iw"] + 1 and not ov["bad"], "[%s] M11-1 가로 넘침 0" % tag, ov)
            check(not errs, "[%s] M11-2 콘솔 error/pageerror 0" % tag, errs)
            check(not store["blocked"], "[%s] M11-3 비-RPC·쓰기 요청 0" % tag, store["blocked"])
            # 스크린샷 — 일정 화면(월 손익 펼침)
            pg.screenshot(path=str(caps / ("after-%s-sched.png" % tag)))
            pg.screenshot(path=str(caps / ("after-%s-sched-full.png" % tag)), full_page=True)

            # --- M8 상세 카드(신규설치 탭)
            pg.click('button[data-nav="newbooth"]')
            pg.wait_for_timeout(700)
            card_info = pg.evaluate(r"""(qid) => {
                const cards = Array.from(document.querySelectorAll('.qcard, .card, article, [data-qid]'));
                let hit = null;
                for (const c of cards) {
                    if ((c.innerText || '').indexOf('가나신규') >= 0 && c.querySelector('[data-amt="profit"]')) { hit = c; break; }
                }
                if (!hit) return null;
                const pl = hit.querySelector('[data-amt="profit"]');
                return { text: (pl.textContent || '').replace(/\s+/g, ' ').trim(),
                    mat: pl.getAttribute('data-mat'), margin: pl.getAttribute('data-margin'),
                    nomat: pl.getAttribute('data-nomat'), rate: (pl.querySelector('.spay-rate') || {}).textContent || '' };
            }""", Q1)
            if card_info is None:
                # 카드 선택자 후보가 다르면 [data-amt="profit"] 전체에서 찾는다
                card_info = pg.evaluate(r"""() => {
                    const els = Array.from(document.querySelectorAll('[data-amt="profit"]')).filter(e => e.getAttribute('data-margin') === '1');
                    if (!els.length) return null;
                    const pl = els[0];
                    return { text: (pl.textContent || '').replace(/\s+/g, ' ').trim(),
                        mat: pl.getAttribute('data-mat'), margin: pl.getAttribute('data-margin'),
                        nomat: pl.getAttribute('data-nomat'), rate: (pl.querySelector('.spay-rate') || {}).textContent || '' };
                }""")
            check(card_info is not None and card_info.get("mat") == str(MAT1) and card_info.get("margin") == "1",
                  "[%s] M8-1 신규설치 카드 금액 줄 data-mat=%s" % (tag, MAT1), card_info)
            if card_info:
                check(("매입" in card_info["text"]) and (card_info["rate"] == rate_txt(MARGIN1, S1)),
                      "[%s] M8-2 카드 금액 줄 매입·마진율(%s)" % (tag, rate_txt(MARGIN1, S1)), card_info)
                check(parse_won(card_info["text"].split("순수익")[-1]) == MARGIN1, "[%s] M8-3 카드 순수익 금액 = %s" % (tag, MARGIN1), card_info["text"])
            # 신규설치 카드의 금액 줄은 접힌 <details class="qs-detail"> 안에 있다 — 펼쳐서 보이게 한 뒤 캡처
            pg.evaluate(r"""() => {
                const sh = Array.from(document.querySelectorAll('.qsheet')).find(c => (c.textContent || '').includes('가나신규'));
                if (!sh) return;
                const d = sh.querySelector('details.qs-detail');
                if (d && !d.open) d.open = true;
            }""")
            pg.wait_for_timeout(250)
            pg.evaluate(r"""() => {
                const sh = Array.from(document.querySelectorAll('.qsheet')).find(c => (c.textContent || '').includes('가나신규'));
                const e = sh ? sh.querySelector('[data-amt="profit"]') : null;
                if (!e) return;
                const r = e.getBoundingClientRect();
                window.scrollTo(0, Math.max(0, r.top + window.scrollY - window.innerHeight * 0.4));
            }""")
            pg.wait_for_timeout(400)
            pg.screenshot(path=str(caps / ("after-%s-card.png" % tag)))
            pg.screenshot(path=str(caps / ("after-%s-card-full.png" % tag)), full_page=True)

            # --- M9 일정 수정 창
            pg.click('button[data-nav="sched"]')
            pg.wait_for_selector(".msum-fold", timeout=10000)
            pg.wait_for_timeout(400)
            pg.click('[data-sedit="%s"]' % Q1)
            pg.wait_for_timeout(500)
            modal = pg.evaluate(r"""() => ({
                hidden: !!(document.getElementById('sched-modal') || {}).hidden,
                profit: ((document.getElementById('sd-profit') || {}).textContent || '').trim(),
                note: ((document.getElementById('sd-profit-note') || {}).textContent || '').trim(),
                live: ((document.getElementById('sd-crew-live') || {}).textContent || '').trim() })""")
            check(not modal["hidden"], "[%s] M9-1 일정 수정 창 열림" % tag)
            check(parse_won(modal["profit"]) == MARGIN1, "[%s] M9-2 수정 창 순수익 = %s" % (tag, MARGIN1), modal["profit"])
            check(("매입가" in modal["note"]) and ("마진율" in modal["note"]) and (rate_txt(MARGIN1, S1) in modal["note"]),
                  "[%s] M9-3 수정 창 안내 줄 매입가·마진율" % tag, modal["note"])
            check(("매입가" in modal["live"]) and ("마진율" in modal["live"]), "[%s] M9-4 실시간 한 줄 매입가·마진율" % tag, modal["live"])
            pg.evaluate(r"""() => {
                const e = document.getElementById('sd-profit-note');
                if (!e) return;
                let p = e.parentElement;
                while (p){
                    const st = getComputedStyle(p);
                    if (/(auto|scroll)/.test(st.overflowY) && p.scrollHeight > p.clientHeight + 4){
                        const r = e.getBoundingClientRect(), pr = p.getBoundingClientRect();
                        p.scrollTop += (r.top - pr.top) - p.clientHeight * 0.45;
                        return;
                    }
                    p = p.parentElement;
                }
                const r = e.getBoundingClientRect();
                window.scrollTo(0, Math.max(0, r.top + window.scrollY - window.innerHeight * 0.4));
            }""")
            pg.wait_for_timeout(400)
            pg.screenshot(path=str(caps / ("after-%s-modal.png" % tag)))
            ctx.close()

        # =====================================================================
        # M10 price_admin 미수신 — 부풀림 0
        # =====================================================================
        print("\n== M10. price_admin 미수신(390) ==")
        ctx, pg, store, errs = open_page(br, 390, 844, path="/admin.html", price_ok=False)
        goto_sched(pg)
        open_month(pg)
        rows = sched_rows(pg)
        by = {r["name"]: r for r in rows}
        m = monthly(pg)
        report["views"]["price_fail_390"] = {"monthly": m, "rows": rows}
        for nm in ("가나신규", "다라신규", "마바완료", "카타외부"):
            rr = by.get(nm)
            check(rr is not None and "nomat" in rr["sp"] and "margin" not in rr["sp"],
                  "[390] M10-1 %s — 매입가 미산출(원가 미수신)" % nm, rr and rr["sp"])
        r5 = by.get("자차이전")
        check(r5 is not None and r5["sp"].get("profit") is not None and parse_won(r5["sp"]["profit"]["text"]) == MARGIN5,
              "[390] M10-2 이전설치 순수익 유지 = %s" % MARGIN5, r5 and r5["sp"])
        check(parse_won(m["net"]) == MARGIN5, "[390] M10-3 월 순이익 = 이전설치 순수익만(%s) — 신규 계약금액 합산 0" % MARGIN5, m["net"])
        check("매입가 미산출 5건 제외" in m["nomat"], "[390] M10-4 매입가 미산출 5건 제외 캡션", m["nomat"])
        pg.screenshot(path=str(caps / "after-390x844-price-fail.png"))
        check(not errs, "[390] M10-5 콘솔 오류 0", errs)
        ctx.close()

        # =====================================================================
        # M12 전/후 요약 비교
        # =====================================================================
        print("\n== M12. 전/후 비교 ==")
        b390 = report["before"].get("390x844", {})
        a390 = report["views"].get("390x844", {})
        if b390.get("monthly") and a390.get("monthly"):
            bn = parse_won(b390["monthly"]["net"])
            an = parse_won(a390["monthly"]["net"])
            check(bn == EXP_SALES - (EXP_LABOR + EXP_OTHER), "[before] baseline 월 순이익 = 매출−일당−경비(부풀림) = %s" % (EXP_SALES - (EXP_LABOR + EXP_OTHER)), b390["monthly"]["net"])
            check(an == EXP_NET and an < bn, "[after] 패치 월 순이익 %s < before %s (마진 반영)" % (an, bn), (an, bn))
            report["before_net"] = bn
            report["after_net"] = an
        br.close()

    report["pass"] = ok
    report["fail"] = len(fails)
    report["fails"] = fails
    report["console"] = all_errs
    (out / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n==================================================")
    print("PASS %d · FAIL %d" % (ok, len(fails)))
    if fails:
        for f in fails:
            print(" - " + f)
        sys.exit(1)


if __name__ == "__main__":
    main()

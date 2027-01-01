#!/usr/bin/env python3
"""🧮 일정 신규 설치 마진 — 고객 케어 옵션 선택 결과(beo-care-option-result-v1) 옵션 원가 연동 검증 (2027-01-01)

    python3 scripts/verify-schedule-care-option-cost-20270101.py --out /workspace/deliverables/2027-01-01-admin-care-option-cost

· 로컬 정적 서버 + Playwright(Chromium). Supabase RPC 는 route 에서 모의 응답(실DB 쓰기 0 · 쓰기 요청 차단/기록).
· baseline 은 `8159b1d:admin.html`(PR #585 · 매출에 옵션 추가금만 반영되고 옵션 원가는 미반영)을 /admin-base.html 로
  함께 서빙해 같은 fixture 로 "패치 전 / 패치 후" 를 나란히 실측·캡처한다.
· 고객명·연락처는 가명만 쓴다. price_admin 응답의 계수는 **테스트 전용 가짜 값**이다(실제 매입가 아님).

검증 항목 (360×740 · 390×844 · 1440×900)
  C0  정적 — option-select.js 연결 · careOptKeyOf/ResultOf/CostOf · psOptCostOf 재사용 · 테스트 가짜 계수 하드코딩 0.
  C1  케어 옵션 2개(시창 800×800 + 레일등 ㄷ자): 매출 추가금과 짝으로 옵션 원가 2건 반영(매입가·마진·마진율).
  C2  저장값에 요약(sum) 없이 결과 코드만 있는 구형 항목: 코드를 다시 풀어 매출 추가금 + 옵션 원가(바닥 방진·고출력 + 라인타공 추가 1면 장수 비례) 반영.
  C3  이중 계상 0 — 접수 사양([창문] 시창 800×800)에 이미 있는 옵션을 케어 결과도 다시 골랐을 때: 원가 1회만 · 마진은 baseline(#585)과 동일.
  C4  원가 기준 없는 옵션(03 시그니처): 임의 추정 없이 `미반영 옵션 1건` 안내 · 매출 추가금 짝인 시창 원가 1건만 반영.
  C5  금액이 어긋난 옛 결과(매출 미반영): 옵션 원가도 미반영(매출·원가 짝).
  C6  케어 결과 없는 신규 설치: 종전(#585) 그대로 회귀 0.
  C7  월간 손익: 매출·매입가·순이익 = 신규 마진 합계 · 캡션에 고객 선택 옵션 원가 N건 / 옵션 원가 미반영 N건.
  C8  신규설치 상세 카드 · 일정 수정 창에 `미반영 옵션 N건` / 고객 선택 옵션 원가 표시.
  C9  price_admin 미수신: 모든 신규 설치 `매입가 미산출` · 순이익 부풀림 0.
  C10 전역 — 가로 넘침 0 · 콘솔 error/pageerror 0 · 쓰기 요청 0.
  C11 전/후 — baseline(#585) 은 옵션 원가 빠진 마진(부풀림) · 패치는 옵션 원가만큼 낮아진 마진(짝).
"""
import argparse
import base64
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
BASE_COMMIT = "8159b1d"   # PR #585 (origin/main) — 이 PR 의 부모
MARK = "})();\n</script>"
ADMIN = (ROOT / "admin.html").read_text(encoding="utf-8")
BASE = subprocess.run(["git", "-C", str(ROOT), "show", BASE_COMMIT + ":admin.html"],
                      capture_output=True, text=True, check=True).stdout
assert ADMIN.count(MARK) == 1 and BASE.count(MARK) == 1

HOOK = ("{state: state, psQuoteMatCost: psQuoteMatCost, newInstallMarginOf: newInstallMarginOf, "
        "careOptKeyOf: careOptKeyOf, careOptResultOf: careOptResultOf, careOptCostOf: careOptCostOf, "
        "careOptSumOf: careOptSumOf, psCostBaseCore: psCostBaseCore, psCostBase: psCostBase, "
        "apxOptKeys: apxOptKeys, monthSum: monthSum, schedItems: schedItems, costOf: costOf, "
        "quoteMoneyFull: quoteMoneyFull, moneyOf: moneyOf, quoteById: quoteById, fmtRatePct: fmtRatePct}")
P_NEW = ADMIN.replace(MARK, "\nwindow.__M = " + HOOK + ";\n" + MARK)

# ---------------- 테스트 전용 가짜 원가 계수 (실제 매입가 아님 · 산식 검증용) ----------------
BASE_COST = {"PSB": 820000, "PSW": 300000, "PSD": 360000, "PSP": 90000, "PSS": 140000, "PSDY": 300000}
OPT_COST = {"win600": 80000, "win800": 120000, "win1200": 150000, "dblwin": 190000, "casement": 140000,
            "project": 100000, "project600": 120000, "railu": 55000, "slat": 40000,
            "floorvib": 180000, "flame": 90000}


def js_round(x):
    return int(math.floor(x + 0.5))


def py_cost_incl(gkey, w, d, h, extra=0):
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
    return mat_f + mat_w + work + door + BASE_COST["PSP"] + BASE_COST["PSS"] + extra


def mat_of(gkey, w, d, h, extra=0):
    incl = py_cost_incl(gkey, w, d, h, extra)
    return js_round(incl), js_round(incl / 1.1)


def rate_txt(margin, supply):
    v = math.floor((margin / supply) * 1000 + 0.5) / 10.0
    return ("%.1f%%" % v)


def slat_scaled(amt):
    """라인타공 추가 1면 원가 — 기준 3장(120,000원) 대비 장수 비례 (care-admin mgOptCost 와 같은 환산)."""
    return js_round(OPT_COST["slat"] * (amt / 40000.0) / 3.0)


def b64u(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def care_code(cid, name, g, w, d, h, amt, sel, at=None, inc=None):
    """option-select.js encodeResult 와 같은 모양의 결과 코드 (v1 · t:'r' · s:sel)."""
    o = {"v": 1, "t": "r", "id": cid, "n": name, "g": g, "w": w, "d": d, "h": h, "amt": amt,
         "dw": 700, "dep": 1, "dd": TODAY, "dp": 0, "bl": amt, "m": "", "nt": "",
         "i": inc or {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
         "ds": "front", "da": "right", "hg": "right", "df": 1, "s": sel, "at": at or TODAY}
    return b64u(o)


def sel_base(**kw):
    s = {"fin": "off", "ab": "beige", "low": "beige_d", "sl": "maple", "sf": "back", "s2": 0, "sf2": "",
         "win": "none", "wp": "right", "pr": "none", "fl": "oak", "li": "cob4000", "lt": "4000",
         "fm": 0, "fv": 0, "cq": [], "rq": "", "pay": "bank", "rcpt": "tax", "rcptNote": "",
         "pd": [], "da": "right", "hg": "right"}
    s.update(kw)
    return s


# ---------------- fixtures (가명만 · 실DB 쓰기 0) ----------------
C1 = "9a010201-aaaa-4aaa-8aaa-000000000001"   # matched · 시창 800×800 + 레일등 ㄷ자
C2 = "9a010201-aaaa-4aaa-8aaa-000000000002"   # 구형(코드만 · sum 없음) · 더블 2400×3000 · 바닥 방진·고출력 + 라인타공 추가 1면
C3 = "9a010201-aaaa-4aaa-8aaa-000000000003"   # 중복 — 접수 [창문] 시창 800×800 과 케어 결과 시창 800×800
C4 = "9a010201-aaaa-4aaa-8aaa-000000000004"   # 원가 기준 없는 옵션(03 시그니처) + 시창 600×800
C5 = "9a010201-aaaa-4aaa-8aaa-000000000005"   # 금액 불일치 옛 결과(매출 미반영)
C6 = "9a010201-aaaa-4aaa-8aaa-000000000006"   # 케어 결과 없음(회귀 0)


def memo(*lines):
    return "\n".join(lines)


def quote(qid, name, phone, memo_txt, brand="[신규부스] 슈퍼싱글", booth="슈퍼싱글",
          w=2000, d=2000, h=2195, to_region=""):
    return {"id": qid, "customer_name": name, "customer_phone": phone, "brand": brand, "booth_type": booth,
            "width_mm": w, "depth_mm": d, "height_mm": h,
            "from_region": "", "from_floor": "", "from_elevator": None,
            "to_region": to_region, "to_floor": "", "to_elevator": None,
            "memo": memo_txt, "status": "contacted", "desired_date": None,
            "created_at": "2026-12-30T01:00:00Z", "updated_at": TODAY + "T00:30:00Z"}


QUOTES = [
    quote(C1, "가나케어", "010-2222-0001", memo(
        "[금액] 공급가액 3,000,000 / 합계 3,300,000", "[진행]예약확정", "[설치일] " + TODAY + " 09:00",
        "[결제·증빙] 세금계산서", "[인건비] 박 사장님:400000:tax", "[경비] 50000")),
    quote(C2, "다라케어", "010-2222-0002", memo(
        "[금액] 공급가액 6,000,000 / 합계 6,600,000", "[진행]예약확정", "[설치일] " + TODAY + " 10:00",
        "[결제·증빙] 세금계산서", "[인건비] 박 사장님:300000:cash"),
        brand="[신규부스] 더블", booth="더블", w=2400, d=3000, h=2207.5),
    quote(C3, "마바중복", "010-2222-0003", memo(
        "[금액] 공급가액 4,000,000 / 합계 4,400,000", "[진행]예약확정", "[설치일] " + TODAY + " 11:00",
        "[결제·증빙] 세금계산서", "[창문] 시창 800×800", "[인건비] 박 사장님:500000:tax"),
        brand="[신규부스] 슈퍼싱글 플러스", booth="슈퍼싱글 플러스", w=2000, d=2000, h=2195),
    quote(C4, "사아미반영", "010-2222-0004", memo(
        "[금액] 공급가액 3,000,000 / 합계 3,300,000", "[진행]예약확정", "[설치일] " + TODAY + " 12:00",
        "[결제·증빙] 세금계산서", "[인건비] 이한용:250000:cash")),
    quote(C5, "자차불일치", "010-2222-0005", memo(
        "[금액] 공급가액 2,000,000 / 합계 2,200,000", "[진행]예약확정", "[설치일] " + TODAY + " 13:00",
        "[결제·증빙] 계좌입금", "[인건비] 이한용:200000:cash")),
    quote(C6, "카타회귀", "010-2222-0006", memo(
        "[금액] 공급가액 3,000,000 / 합계 3,300,000", "[진행]예약확정", "[설치일] " + TODAY + " 14:00",
        "[결제·증빙] 세금계산서", "[인건비] 박 사장님:400000:tax"),
        brand="[신규부스] 슈퍼싱글 플러스", booth="슈퍼싱글 플러스", w=2000, d=2000, h=2195),
]
PIPE = {q["id"]: {"fuelOff": True} for q in QUOTES}

# ---------------- 케어 옵션 선택 결과 (beo-care-option-result-v1) ----------------
# C1: 시창 800×800(280,000) + 레일등 ㄷ자(100,000) = 추가금 380,000
CODE1 = care_code(C1, "가나케어", "single", 2000, 2000, 2195, 3300000,
                  sel_base(win="800x800", wp="right", li="rail_u"))
# C2: 바닥 방진·고출력(600,000 · 2,400 초과) + 라인타공 추가 1면(좌측 2,780㎜ → 5장 = 200,000) = 800,000 · sum 없는 구형 저장값
CODE2 = care_code(C2, "다라케어", "double", 2400, 3000, 2207.5, 6600000,
                  sel_base(s2=1, sf="back", sf2="left", fv=1), inc={"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""})
# C3: 접수 사양에 이미 있는 시창 800×800 을 결과도 다시 골랐다(계약 포함 i 없음으로 온 옛 결과) → 추가금 280,000 · 원가는 1회만
CODE3 = care_code(C3, "마바중복", "plus", 2000, 2000, 2195, 4400000,
                  sel_base(win="800x800", wp="right"))
# C4: 03 시그니처(120,000 · 원가 기준 없음) + 시창 600×800(240,000) = 360,000
CODE4 = care_code(C4, "사아미반영", "single", 2000, 2000, 2195, 3300000,
                  sel_base(fin="slat", sl="oak", ab="beige", win="600x800", wp="left"))
# C5: 옛 금액 2,300,000 기준 결과 — 현재 견적 총액 2,200,000 과 불일치
CODE5 = care_code(C5, "자차불일치", "single", 2000, 2000, 2195, 2300000,
                  sel_base(win="800x800", wp="right"))

CARE_RES = {
    C1: {"code": CODE1, "at": TODAY, "savedAt": TODAY + "T01:00:00.000Z",
         "sum": {"base": 3300000, "add": 380000, "total": 3680000, "deposit": 1650000, "balance": 2030000}},
    C2: {"code": CODE2, "at": TODAY, "savedAt": TODAY + "T01:00:00.000Z"},   # sum 없음 — 구형(코드만)
    C3: {"code": CODE3, "at": TODAY, "savedAt": TODAY + "T01:00:00.000Z",
         "sum": {"base": 4400000, "add": 280000, "total": 4680000, "deposit": 2200000, "balance": 2480000}},
    C4: {"code": CODE4, "at": TODAY, "savedAt": TODAY + "T01:00:00.000Z",
         "sum": {"base": 3300000, "add": 360000, "total": 3660000, "deposit": 1650000, "balance": 2010000}},
    C5: {"code": CODE5, "at": TODAY, "savedAt": TODAY + "T01:00:00.000Z",
         "sum": {"base": 2300000, "add": 280000, "total": 2580000, "deposit": 1150000, "balance": 1430000}},
}


def apply_care(total, add):
    t = total + add
    vat = js_round(t / 11)
    return t - vat, vat, t


# ---------------- 기대값 (독립 계산 · 테스트 전용 가짜 계수) ----------------
S1, DAY1, EXP1 = 3345455, 400000, 50000            # 공급가액 3,000,000 + 옵션 380,000 → 총 3,680,000
MAT1_INCL, MAT1 = mat_of("value", 2000, 2000, 2195, OPT_COST["win800"] + OPT_COST["railu"])
MARGIN1 = S1 - MAT1 - DAY1 - EXP1

S2, DAY2 = 6727273, 300000                          # 공급가액 6,000,000 + 옵션 800,000 → 총 7,400,000
SLAT2_AMT = 200000
MAT2_INCL, MAT2 = mat_of("premium", 2400, 3000, 2207.5, OPT_COST["floorvib"] + slat_scaled(SLAT2_AMT))
MARGIN2 = S2 - MAT2 - DAY2

S3, DAY3 = 4254545, 500000                          # 공급가액 4,000,000 + 옵션 280,000 → 총 4,680,000 (원가는 시창 1회만)
MAT3_INCL, MAT3 = mat_of("standard", 2000, 2000, 2195, OPT_COST["win800"])
MARGIN3 = S3 - MAT3 - DAY3

S4, DAY4 = 3327273, 250000                          # 공급가액 3,000,000 + 옵션 360,000 → 총 3,660,000 (원가는 시창 600×800 1건만)
MAT4_INCL, MAT4 = mat_of("value", 2000, 2000, 2195, OPT_COST["win600"])
MARGIN4 = S4 - MAT4 - DAY4

S5, DAY5 = 2000000, 200000                          # 불일치 결과 → 추가금·원가 미반영
MAT5_INCL, MAT5 = mat_of("value", 2000, 2000, 2195, 0)
MARGIN5 = S5 - MAT5 - DAY5

S6, DAY6 = 3000000, 400000                          # 케어 결과 없음
MAT6_INCL, MAT6 = mat_of("standard", 2000, 2000, 2195, 0)
MARGIN6 = S6 - MAT6 - DAY6

# baseline(#585) — 옵션 추가금은 매출에(저장된 sum 이 있을 때만) · 옵션 원가는 미반영
S1_BASE = S1
MARGIN1_BASE = S1_BASE - mat_of("value", 2000, 2000, 2195, 0)[1] - DAY1 - EXP1
S2_BASE = 6000000                                   # sum 없는 구형은 baseline 이 코드를 못 풀어 추가금도 미반영
MARGIN2_BASE = S2_BASE - mat_of("premium", 2400, 3000, 2207.5, 0)[1] - DAY2
MARGIN3_BASE = S3 - MAT3 - DAY3                     # 이중 계상 없음 → baseline 과 같은 값
MARGIN4_BASE = S4 - mat_of("value", 2000, 2000, 2195, 0)[1] - DAY4
MARGIN5_BASE = MARGIN5
MARGIN6_BASE = MARGIN6

EXP_SALES = S1 + S2 + S3 + S4 + S5 + S6
EXP_MAT = MAT1 + MAT2 + MAT3 + MAT4 + MAT5 + MAT6
EXP_LABOR = DAY1 + DAY2 + DAY3 + DAY4 + DAY5 + DAY6
EXP_OTHER = EXP1
EXP_NET = EXP_SALES - (EXP_LABOR + EXP_OTHER) - EXP_MAT
assert EXP_NET == MARGIN1 + MARGIN2 + MARGIN3 + MARGIN4 + MARGIN5 + MARGIN6, (EXP_NET,)

BASE_SALES = S1_BASE + S2_BASE + S3 + S4 + S5 + S6
BASE_MAT = (mat_of("value", 2000, 2000, 2195, 0)[1] + mat_of("premium", 2400, 3000, 2207.5, 0)[1]
            + MAT3 + mat_of("value", 2000, 2000, 2195, 0)[1] + MAT5 + MAT6)
BASE_NET = BASE_SALES - (EXP_LABOR + EXP_OTHER) - BASE_MAT
assert BASE_NET == MARGIN1_BASE + MARGIN2_BASE + MARGIN3_BASE + MARGIN4_BASE + MARGIN5_BASE + MARGIN6_BASE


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
localStorage.setItem('beo-care-option-result-v1', JSON.stringify(__CARERES__));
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
            careopt: e.getAttribute('data-careopt'), optmiss: e.getAttribute('data-optmiss'),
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
    ap.add_argument("--out", default="/workspace/deliverables/2027-01-01-admin-care-option-cost")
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
              "expected": {"mat": {"C1": MAT1, "C2": MAT2, "C3": MAT3, "C4": MAT4, "C5": MAT5, "C6": MAT6},
                           "margin": {"C1": MARGIN1, "C2": MARGIN2, "C3": MARGIN3, "C4": MARGIN4, "C5": MARGIN5, "C6": MARGIN6},
                           "rate": {"C1": rate_txt(MARGIN1, S1), "C2": rate_txt(MARGIN2, S2), "C3": rate_txt(MARGIN3, S3),
                                    "C4": rate_txt(MARGIN4, S4), "C5": rate_txt(MARGIN5, S5), "C6": rate_txt(MARGIN6, S6)},
                           "supply": {"C1": S1, "C2": S2, "C3": S3, "C4": S4, "C5": S5, "C6": S6},
                           "month": {"sales": EXP_SALES, "mat": EXP_MAT, "labor": EXP_LABOR, "other": EXP_OTHER, "net": EXP_NET},
                           "baseline": {"sales": BASE_SALES, "mat": BASE_MAT, "net": BASE_NET,
                                        "margin": {"C1": MARGIN1_BASE, "C2": MARGIN2_BASE, "C3": MARGIN3_BASE,
                                                   "C4": MARGIN4_BASE, "C5": MARGIN5_BASE, "C6": MARGIN6_BASE}}},
              "views": {}, "before": {}}

    # ---------- C0 정적 ----------
    print("\n== C0. 정적 확인 ==")
    for needle, label in (
        ('<script src="assets/option-select.js?v=20261231a"></script>', "C0-1 option-select.js 연결(기존 모듈 재사용)"),
        ("function careOptKeyOf(", "C0-2 careOptKeyOf (선택 옵션 → PS_OPTS 키)"),
        ("function careOptResultOf(", "C0-3 careOptResultOf (매출 반영 판정과 같은 careOptSumOf 재사용)"),
        ("function careOptCostOf(", "C0-4 careOptCostOf (옵션 원가)"),
        ("psOptCostOf(o, dim)", "C0-5 기존 psOptCostOf 재사용(원가 상수 중복 0)"),
        ("careOptSumOf(q.id, moneyOf(q).total)", "C0-6 매출 반영과 같은 판정(짝)"),
        ("if (seen && seen[key]){ dup.push(l.label); return; }", "C0-7 접수 사양과 겹치는 옵션 키 제외(이중 계상 0)"),
        ('data-spay="optmiss"', "C0-8 `미반영 옵션 N건` 칩"),
        ("out.optMissN += (qmg.optUnknown || []).length;", "C0-9 월 손익 미반영 옵션 집계"),
    ):
        check(needle in ADMIN, label, needle)
    check("820000" not in ADMIN and "BASE_COST" not in ADMIN and "OPT_COST" not in ADMIN,
          "C0-10 admin.html 에 테스트 가짜 계수 하드코딩 0")
    check('rpc("price_admin", { p_key: state.adminKey })' in ADMIN and "var PS_COST = null" in ADMIN,
          "C0-11 매입가는 price_admin RPC 로만 받는다(원가 숫자 하드코딩 0)")
    check(len(re.findall(r"<script[^>]*>", ADMIN)) == ADMIN.count("</script>"), "C0-12 <script> 태그 짝 일치")

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % port

    seed = SEED_JS.replace("__PIPE__", json.dumps(PIPE, ensure_ascii=False)).replace(
        "__CARERES__", json.dumps(CARE_RES, ensure_ascii=False))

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
        pg.add_init_script(seed)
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
        # BEFORE (baseline 8159b1d = PR #585) — 옵션 원가 빠진 마진(부풀림)
        # =====================================================================
        for (w, h, tag) in VIEWS:
            print("\n== [%s] BEFORE (baseline %s = PR #585) ==" % (tag, BASE_COMMIT))
            ctx, pg, store, errs = open_page(br, w, h, path="/admin-base.html")
            goto_sched(pg)
            open_month(pg)
            rows_b = sched_rows(pg)
            m_b = monthly(pg)
            by_b = {r["name"]: r for r in rows_b}
            pg.screenshot(path=str(caps / ("before-%s-sched.png" % tag)))
            pg.screenshot(path=str(caps / ("before-%s-sched-full.png" % tag)), full_page=True)
            report["before"][tag] = {"monthly": m_b, "rows": rows_b}
            r1b = by_b.get("가나케어")
            check(r1b is not None and r1b["sp"].get("margin") is not None,
                  "[%s] before 가나케어 마진 행 존재(#585)" % tag, r1b and r1b["sp"])
            if r1b and r1b["sp"].get("margin"):
                check(int(r1b["sp"]["margin"]["margin"]) == MARGIN1_BASE,
                      "[%s] before 가나케어 = 옵션 원가 빠진 마진 %s (부풀림)" % (tag, MARGIN1_BASE), r1b["sp"]["margin"])
            r2b = by_b.get("다라케어")
            if r2b and r2b["sp"].get("margin"):
                check(int(r2b["sp"]["margin"]["margin"]) == MARGIN2_BASE,
                      "[%s] before 다라케어(코드만 저장) = 옵션 추가금·원가 모두 미반영 %s" % (tag, MARGIN2_BASE), r2b["sp"]["margin"])
            if m_b:
                check(parse_won(m_b["sales"]) == BASE_SALES and parse_won(m_b["net"]) == BASE_NET,
                      "[%s] before 월 손익 매출 %s · 순이익 %s (baseline)" % (tag, BASE_SALES, BASE_NET), (m_b["sales"], m_b["net"]))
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

            # --- C1 케어 옵션 2개
            r1 = by.get("가나케어")
            if r1:
                mg = r1["sp"].get("margin")
                mt = r1["sp"].get("mat")
                check(mg is not None and int(mg["margin"]) == MARGIN1,
                      "[%s] C1-1 순수익 = 공급가액(옵션 추가금 포함) − 매입가(옵션 원가 포함) − 일당 − 경비 = %s" % (tag, MARGIN1), mg)
                check(mg is not None and mg["rate"] == rate_txt(MARGIN1, S1), "[%s] C1-2 마진율 = %s" % (tag, rate_txt(MARGIN1, S1)), mg)
                check(mt is not None and int(mt["mat"]) == MAT1, "[%s] C1-3 매입가(옵션 원가 2건 포함) = %s" % (tag, MAT1), mt)
                check(mg is not None and mg.get("careopt") == "2", "[%s] C1-4 data-careopt=2 (고객 선택 옵션 2건 원가 반영)" % tag, mg)
                check(mg is not None and "고객 선택 옵션 2건 원가 반영" in mg.get("title", ""), "[%s] C1-5 툴팁에 고객 선택 옵션 2건 원가 반영" % tag, (mg or {}).get("title"))
                check("optmiss" not in r1["sp"], "[%s] C1-6 미반영 옵션 칩 없음" % tag, r1["sp"])
                check(r1["over"] <= 0, "[%s] C1-7 행 가로 넘침 0" % tag, r1["over"])
                # 공급가액(매출)이 옵션 추가금 포함 값인지 행 금액 줄에서 확인
                check("3,345,455" in r1["spay"], "[%s] C1-8 행 공급가액 = 옵션 추가금 포함 %s" % (tag, format(S1, ",")), r1["spay"])
            else:
                check(False, "[%s] C1-0 가나케어 행 존재" % tag)

            # --- C2 구형(코드만) · 바닥 방진·고출력 + 라인타공 장수 비례
            r2 = by.get("다라케어")
            if r2:
                mg2 = r2["sp"].get("margin")
                check(mg2 is not None and int(mg2["margin"]) == MARGIN2,
                      "[%s] C2-1 구형(코드만) — 코드 재해독 매출 + 옵션 원가(방진 2,400 초과 + 라인타공 5장) = %s" % (tag, MARGIN2), mg2)
                check(r2["sp"].get("mat") is not None and int(r2["sp"]["mat"]["mat"]) == MAT2, "[%s] C2-2 매입가 = %s" % (tag, MAT2), r2["sp"].get("mat"))
                check(mg2 is not None and mg2["rate"] == rate_txt(MARGIN2, S2), "[%s] C2-3 마진율 = %s" % (tag, rate_txt(MARGIN2, S2)), mg2)
                check(mg2 is not None and mg2.get("careopt") == "2", "[%s] C2-4 data-careopt=2" % tag, mg2)
                check("optmiss" not in r2["sp"], "[%s] C2-5 미반영 옵션 칩 없음" % tag, r2["sp"])
            else:
                check(False, "[%s] C2-0 다라케어 행 존재" % tag)

            # --- C3 이중 계상 0
            r3 = by.get("마바중복")
            if r3:
                mg3 = r3["sp"].get("margin")
                check(mg3 is not None and int(mg3["margin"]) == MARGIN3,
                      "[%s] C3-1 이중 계상 0 — 접수 사양 시창 원가 1회만 = %s" % (tag, MARGIN3), mg3)
                check(int(mg3["margin"]) == MARGIN3_BASE, "[%s] C3-2 baseline(#585)과 같은 마진 %s" % (tag, MARGIN3_BASE), mg3)
                check(r3["sp"].get("mat") is not None and int(r3["sp"]["mat"]["mat"]) == MAT3, "[%s] C3-3 매입가 = %s (시창 1회)" % (tag, MAT3), r3["sp"].get("mat"))
                check(mg3 is not None and mg3.get("careopt") == "0", "[%s] C3-4 케어 결과에서 중복으로 더한 원가 0건" % tag, mg3)
            else:
                check(False, "[%s] C3-0 마바중복 행 존재" % tag)

            # --- C4 원가 기준 없는 옵션 → 미반영 안내
            r4 = by.get("사아미반영")
            if r4:
                mg4 = r4["sp"].get("margin")
                om4 = r4["sp"].get("optmiss")
                check(mg4 is not None and int(mg4["margin"]) == MARGIN4,
                      "[%s] C4-1 짝인 시창 600×800 원가 1건만 반영 · 03 시그니처는 미반영 = %s" % (tag, MARGIN4), mg4)
                check(r4["sp"].get("mat") is not None and int(r4["sp"]["mat"]["mat"]) == MAT4, "[%s] C4-2 매입가 = %s" % (tag, MAT4), r4["sp"].get("mat"))
                check(mg4 is not None and mg4.get("careopt") == "1", "[%s] C4-3 data-careopt=1" % tag, mg4)
                check(om4 is not None and om4.get("text") == "미반영 옵션 1건", "[%s] C4-4 `미반영 옵션 1건` 칩" % tag, om4)
                check(om4 is not None and "03 시그니처" in om4.get("title", ""), "[%s] C4-5 칩 툴팁에 미반영 옵션 이름" % tag, (om4 or {}).get("title"))
                check(mg4 is not None and mg4.get("optmiss") == "1", "[%s] C4-6 data-optmiss=1" % tag, mg4)
            else:
                check(False, "[%s] C4-0 사아미반영 행 존재" % tag)

            # --- C5 금액 불일치 결과 → 매출·원가 모두 미반영
            r5 = by.get("자차불일치")
            if r5:
                mg5 = r5["sp"].get("margin")
                check(mg5 is not None and int(mg5["margin"]) == MARGIN5,
                      "[%s] C5-1 금액 불일치 결과 — 매출 추가금도 원가도 미반영 = %s" % (tag, MARGIN5), mg5)
                check(mg5 is not None and mg5.get("careopt") == "0" and "optmiss" not in r5["sp"], "[%s] C5-2 careopt=0 · 미반영 칩 없음" % tag, r5["sp"])
            else:
                check(False, "[%s] C5-0 자차불일치 행 존재" % tag)

            # --- C6 케어 결과 없는 신규(회귀 0)
            r6 = by.get("카타회귀")
            if r6:
                mg6 = r6["sp"].get("margin")
                check(mg6 is not None and int(mg6["margin"]) == MARGIN6, "[%s] C6-1 케어 결과 없는 신규 — 종전 그대로 %s" % (tag, MARGIN6), mg6)
                check(mg6 is not None and mg6.get("careopt") == "0" and "optmiss" not in r6["sp"], "[%s] C6-2 careopt=0 · 미반영 칩 없음" % tag, r6["sp"])
            else:
                check(False, "[%s] C6-0 카타회귀 행 존재" % tag)

            # --- C7 월간 손익
            check(m is not None, "[%s] C7-0 월 손익 카드 존재" % tag)
            if m:
                check(m["tiles"] == 5, "[%s] C7-1 월 손익 타일 5칸" % tag, m["tiles"])
                check(parse_won(m["sales"]) == EXP_SALES, "[%s] C7-2 총 매출(옵션 추가금 포함) = %s" % (tag, EXP_SALES), m["sales"])
                check(parse_won(m["mat"]) == EXP_MAT, "[%s] C7-3 매입가 합계(옵션 원가 포함) = %s" % (tag, EXP_MAT), m["mat"])
                check(parse_won(m["labor"]) == EXP_LABOR, "[%s] C7-4 인건비 합계 = %s" % (tag, EXP_LABOR), m["labor"])
                check(parse_won(m["other"]) == EXP_OTHER, "[%s] C7-5 기타 비용 = %s" % (tag, EXP_OTHER), m["other"])
                check(parse_won(m["net"]) == EXP_NET, "[%s] C7-6 예상 순이익 = 신규 마진 합계 = %s" % (tag, EXP_NET), m["net"])
                check("고객 선택 옵션 원가 5건 반영" in m["basis"], "[%s] C7-7 캡션 — 고객 선택 옵션 원가 5건 반영" % tag, m["basis"])
                check("옵션 원가 미반영 1건" in m["basis"], "[%s] C7-8 캡션 — 옵션 원가 미반영 1건" % tag, m["basis"])
                check("마진율" in m["matSub"] and "신규 6건" in m["matSub"], "[%s] C7-9 매입가 타일 보조줄 신규 6건·마진율" % tag, m["matSub"])

            ov = overflow(pg)
            check(ov["sw"] <= ov["iw"] + 1 and not ov["bad"], "[%s] C10-1 가로 넘침 0" % tag, ov)
            check(not errs, "[%s] C10-2 콘솔 error/pageerror 0" % tag, errs)
            check(not store["blocked"], "[%s] C10-3 비-RPC·쓰기 요청 0" % tag, store["blocked"])
            pg.screenshot(path=str(caps / ("after-%s-sched.png" % tag)))
            pg.screenshot(path=str(caps / ("after-%s-sched-full.png" % tag)), full_page=True)

            # --- C8 상세 카드(신규설치 탭) — 사아미반영 카드에 `미반영 옵션 1건`
            pg.click('button[data-nav="newbooth"]')
            pg.wait_for_timeout(700)
            card = pg.evaluate(r"""() => {
                const els = Array.from(document.querySelectorAll('[data-amt="profit"]'));
                const out = [];
                els.forEach(pl => {
                    const sh = pl.closest('.qsheet') || pl.closest('.card') || pl.parentElement;
                    out.push({ text: (pl.textContent || '').replace(/\s+/g, ' ').trim(),
                        mat: pl.getAttribute('data-mat'), margin: pl.getAttribute('data-margin'),
                        careopt: pl.getAttribute('data-careopt'), optmiss: pl.getAttribute('data-optmiss'),
                        chip: ((pl.querySelector('[data-optmiss-chip]') || {}).textContent || '').trim(),
                        sheet: (sh ? (sh.textContent || '') : '').slice(0, 3000) });
                });
                return out;
            }""")
            card_c4 = next((c for c in card if "미반영 옵션 1건" in (c.get("chip") or "")), None)
            check(card_c4 is not None, "[%s] C8-1 카드 금액 줄 `미반영 옵션 1건` 칩" % tag, [c.get("chip") for c in card])
            if card_c4:
                check(card_c4.get("optmiss") == "1" and card_c4.get("careopt") == "1" and card_c4.get("mat") == str(MAT4),
                      "[%s] C8-2 카드 data-optmiss=1 · data-careopt=1 · data-mat=%s" % (tag, MAT4), card_c4)
            card_c1 = next((c for c in card if c.get("mat") == str(MAT1)), None)
            check(card_c1 is not None and card_c1.get("careopt") == "2" and "미반영" not in (card_c1.get("text") or ""),
                  "[%s] C8-3 가나케어 카드 data-careopt=2 · 미반영 없음" % tag, card_c1)
            # 캡처: 사아미반영 카드 펼침
            pg.evaluate(r"""() => {
                const els = Array.from(document.querySelectorAll('[data-amt="profit"]'));
                const hit = els.find(pl => (pl.textContent || '').includes('미반영 옵션 1건'));
                if (!hit) return;
                const sh = hit.closest('.qsheet');
                if (sh) { const d = sh.querySelector('details.qs-detail'); if (d && !d.open) d.open = true; }
                const r = hit.getBoundingClientRect();
                window.scrollTo(0, Math.max(0, r.top + window.scrollY - window.innerHeight * 0.4));
            }""")
            pg.wait_for_timeout(400)
            pg.screenshot(path=str(caps / ("after-%s-card.png" % tag)))

            # --- C8 일정 수정 창(가나케어) — 안내 줄에 고객 선택 옵션 원가 2건 반영
            pg.click('button[data-nav="sched"]')
            pg.wait_for_selector(".msum-fold", timeout=10000)
            pg.wait_for_timeout(400)
            pg.click('[data-sedit="%s"]' % C1)
            pg.wait_for_timeout(500)
            modal = pg.evaluate(r"""() => ({
                hidden: !!(document.getElementById('sched-modal') || {}).hidden,
                profit: ((document.getElementById('sd-profit') || {}).textContent || '').trim(),
                note: ((document.getElementById('sd-profit-note') || {}).textContent || '').trim(),
                money: ((document.getElementById('sd-money-note') || {}).textContent || '').trim(),
                live: ((document.getElementById('sd-crew-live') || {}).textContent || '').trim() })""")
            check(not modal["hidden"], "[%s] C8-4 일정 수정 창 열림" % tag)
            check(parse_won(modal["profit"]) == MARGIN1, "[%s] C8-5 수정 창 순수익 = %s" % (tag, MARGIN1), modal["profit"])
            check("고객 선택 옵션 원가 2건 반영" in modal["note"], "[%s] C8-6 수정 창 안내 줄에 고객 선택 옵션 원가 2건 반영" % tag, modal["note"])
            check("고객 옵션 반영 공급가액" in modal["money"], "[%s] C8-7 수정 창 금액 줄에 고객 옵션 반영 공급가액 안내" % tag, modal["money"])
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
            }""")
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(caps / ("after-%s-modal.png" % tag)))
            ctx.close()

        # =====================================================================
        # C7b JS 훅 — 이중 계상·미반영 목록 직접 확인 (390)
        # =====================================================================
        print("\n== C7b. JS 훅 단위 확인 (390) ==")
        ctx, pg, store, errs = open_page(br, 390, 844, path="/admin.html")
        hook = pg.evaluate(r"""() => {
            const M = window.__M, out = {};
            const ids = ['9a010201-aaaa-4aaa-8aaa-000000000001','9a010201-aaaa-4aaa-8aaa-000000000002',
                         '9a010201-aaaa-4aaa-8aaa-000000000003','9a010201-aaaa-4aaa-8aaa-000000000004',
                         '9a010201-aaaa-4aaa-8aaa-000000000005','9a010201-aaaa-4aaa-8aaa-000000000006'];
            ids.forEach((id, i) => {
                const q = M.quoteById(id);
                const mc = M.psQuoteMatCost(q);
                const mg = mc.ok ? M.newInstallMarginOf(q, M.quoteMoneyFull(q)) : null;
                out['C' + (i + 1)] = { ok: mc.ok, careOptN: mc.careOptN, careOptIncl: mc.careOptIncl, careOptAdd: mc.careOptAdd,
                    careOptUnknown: mc.careOptUnknown, careOptDup: mc.careOptDup, unknown: mc.unknown, optN: mc.optN,
                    margin: mg ? mg.margin : null, keys: M.apxOptKeys(q) };
            });
            return out;
        }""")
        report["hook"] = hook
        check(hook["C1"]["careOptN"] == 2 and hook["C1"]["careOptIncl"] == OPT_COST["win800"] + OPT_COST["railu"],
              "C7b-1 C1 케어 옵션 2건 · 원가 합(가짜 계수) = 옵션 원가 2건 합", hook["C1"])
        check(hook["C2"]["careOptN"] == 2 and hook["C2"]["careOptIncl"] == OPT_COST["floorvib"] + slat_scaled(SLAT2_AMT),
              "C7b-2 C2 구형 코드 재해독 · 2건 · 라인타공 5장 비례 원가", hook["C2"])
        check(hook["C3"]["careOptDup"] and len(hook["C3"]["careOptDup"]) == 1 and hook["C3"]["careOptN"] == 0,
              "C7b-3 C3 접수 사양과 겹치는 키는 dup 으로 빼고 원가 0건 추가(이중 계상 0)", hook["C3"])
        check(hook["C4"]["careOptN"] == 1 and len(hook["C4"]["careOptUnknown"]) == 1 and "시그니처" in hook["C4"]["careOptUnknown"][0],
              "C7b-4 C4 원가 기준 없는 03 시그니처는 unknown 1건(임의 추정 0)", hook["C4"])
        check(hook["C5"]["careOptN"] == 0 and (hook["C5"]["careOptDup"] or []) == [] and hook["C5"]["careOptAdd"] == 0,
              "C7b-5 C5 금액 불일치 옛 결과는 원가·추가금 모두 0", hook["C5"])
        check(hook["C6"]["careOptN"] == 0 and hook["C6"]["careOptIncl"] == 0, "C7b-6 C6 결과 없음 → 케어 옵션 원가 0", hook["C6"])
        check("win800" in hook["C3"]["keys"] and "slat" not in hook["C3"]["keys"],
              "C7b-7 apxOptKeys — 접수 사양 [창문] 의 시창 키 인식(다른 키 없음)", hook["C3"]["keys"])
        check(not errs, "C7b-8 콘솔 오류 0", errs)
        ctx.close()

        # =====================================================================
        # C9 price_admin 미수신 — 매입가 미산출 · 부풀림 0
        # =====================================================================
        print("\n== C9. price_admin 미수신(390) ==")
        ctx, pg, store, errs = open_page(br, 390, 844, path="/admin.html", price_ok=False)
        goto_sched(pg)
        open_month(pg)
        rows = sched_rows(pg)
        by = {r["name"]: r for r in rows}
        m = monthly(pg)
        report["views"]["price_fail_390"] = {"monthly": m, "rows": rows}
        for nm in ("가나케어", "다라케어", "마바중복", "사아미반영", "자차불일치", "카타회귀"):
            rr = by.get(nm)
            check(rr is not None and "nomat" in rr["sp"] and "margin" not in rr["sp"],
                  "[390] C9-1 %s — 매입가 미산출(원가 미수신)" % nm, rr and rr["sp"])
        check(m is not None and "매입가 미산출 6건 제외" in m["nomat"], "[390] C9-2 매입가 미산출 6건 제외 캡션", m and m["nomat"])
        check(m is not None and parse_won(m["net"]) == 0, "[390] C9-3 월 순이익 0 (계약금액 부풀림 0)", m and m["net"])
        pg.screenshot(path=str(caps / "after-390x844-price-fail.png"))
        check(not errs, "[390] C9-4 콘솔 오류 0", errs)
        ctx.close()

        # =====================================================================
        # C11 전/후 요약 비교
        # =====================================================================
        print("\n== C11. 전/후 비교 ==")
        b390 = report["before"].get("390x844", {})
        a390 = report["views"].get("390x844", {})
        if b390.get("monthly") and a390.get("monthly"):
            bn = parse_won(b390["monthly"]["net"])
            an = parse_won(a390["monthly"]["net"])
            check(bn == BASE_NET, "[before] baseline 월 순이익 = %s (옵션 원가 미반영)" % BASE_NET, b390["monthly"]["net"])
            check(an == EXP_NET, "[after] 패치 월 순이익 = %s (신규 마진 합계)" % EXP_NET, a390["monthly"]["net"])
            # 차이 = 구형(코드만) 옵션 추가금 매출 반영(+S2−S2_BASE) − 옵션 원가 합(공급가액 환산)
            opt_cost_supply = EXP_MAT - BASE_MAT
            legacy_add_supply = S2 - S2_BASE
            check(an - bn == legacy_add_supply - opt_cost_supply,
                  "[after] 차이 %s = 구형 옵션 추가금 매출 +%s − 옵션 원가 %s" % (an - bn, legacy_add_supply, opt_cost_supply), an - bn)
            by_b = {r["name"]: r for r in b390["rows"]}
            by_a = {r["name"]: r for r in a390["rows"]}
            check(int(by_b["가나케어"]["sp"]["margin"]["margin"]) - int(by_a["가나케어"]["sp"]["margin"]["margin"]) == MAT1 - MAT5,
                  "[before→after] 가나케어 마진이 옵션 원가(공급가액 환산) %s 만큼 줄어듦" % (MAT1 - MAT5),
                  (by_b["가나케어"]["sp"]["margin"]["margin"], by_a["가나케어"]["sp"]["margin"]["margin"]))
            check(int(by_b["사아미반영"]["sp"]["margin"]["margin"]) - int(by_a["사아미반영"]["sp"]["margin"]["margin"]) == MAT4 - MAT5,
                  "[before→after] 사아미반영 마진이 시창 600×800 원가만큼 %s 줄어듦" % (MAT4 - MAT5),
                  (by_b["사아미반영"]["sp"]["margin"]["margin"], by_a["사아미반영"]["sp"]["margin"]["margin"]))
            check(by_b["마바중복"]["sp"]["margin"]["margin"] == by_a["마바중복"]["sp"]["margin"]["margin"],
                  "[before→after] 마바중복 마진 동일 — 이중 계상 0(baseline 과 같은 단일 계상)",
                  (by_b["마바중복"]["sp"]["margin"]["margin"], by_a["마바중복"]["sp"]["margin"]["margin"]))
            report["before_net"] = bn
            report["after_net"] = an
        br.close()

    report["pass"] = ok
    report["fail"] = len(fails)
    report["fails"] = fails
    (out / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n========================================")
    print("PASS %d / FAIL %d" % (ok, len(fails)))
    if fails:
        print("실패:")
        for f in fails:
            print(" - " + f)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

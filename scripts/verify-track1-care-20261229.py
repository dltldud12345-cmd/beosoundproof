#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Track1 케어센터(care-beta ↔ care-admin) 연동·경합·표기 회귀 검증 — 2026-12-29.

사용: python3 scripts/verify-track1-care-20261229.py [--dir ROOT] [--shots DIR]

  로컬 HTTP 서버 + Supabase 읽기 RPC 모의 응답(운영 DB 쓰기 0 · 가명 고객A~F).
  검증 항목
   A) care-beta ↔ care-admin 금액 정합 (계약금 기본 트림 50% 고정 · 잔금 옵션 합산) — low/std/sig/dbl/lowsig/included
   B) 고객이 care-beta에서 고른 문 위치(경첩·정렬)가 care-admin 요약 카드·시공 의뢰서·발행표에 반영 (df=0 결과 코드)
      · 잠긴 문(df=1)은 admin 확정값 그대로
   C) 「시창 시창」 중복 표기 0 (care-beta 스펙 행 · care-admin 선택 결과 · 미리보기 · 견적서)
   D) B안 예상 마진 — price_admin.opt 없는 폴백 경로에서 라인타공 추가 1면(s2) 원가 장수 비례(4장=88,000)
   E) 발주 모달 전환 경합 — 느린 이전 도면 응답이 지금 모달(제목/내용)을 덮어쓰지 않음
   F) 설치 희망일 1탭 승인 — 오전 09:00 / 오후 13:00 / 무관 시간 없음 · 기존 확정일은 확인 바 후 변경
   G) 저층(외고 ≤ 1,850) 「원형 직부등 1구」 · 내경 높이 외고 − 217 · 콘솔/페이지 오류 0
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import time

LIB_CANDIDATES = [
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/lib/x86_64-linux-gnu",
]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib):
        os.environ["LD_LIBRARY_PATH"] = _lib + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KEY = "qa-readonly-key"
TOKEN = "a" * 32
QID = "11111111-2222-3333-4444-555577770001"
CID = "20261227-QA0000"
ARGS = ["--no-sandbox", "--disable-dev-shm-usage"]

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + ("  — " + str(detail)[:230] if detail else ""))


CASES = {
    # 저층 1,750 · 잠긴 문(정면·좌측 구석·좌경첩) · 시창 + 라인타공 추가 + 방염 · 설치 희망일 3순위
    "low": {
        "quote": {"name": "고객A", "brand": "[신규부스] 슈퍼싱글", "type": "슈퍼싱글", "w": 1300, "d": 2000, "h": 1750,
                  "amt": 3200000, "dw": 600, "created": "2026-12-27T05:00:00+00:00",
                  "memo": "[진행] 예약확정\n[금액] 공급가액 2,909,091 · 합계 3,200,000 · 계약금 1,600,000\n[문] 정면 · 좌경첩 · 좌측 구석 · 문 폭 600\n[실측 메모] 지역A · 현장A · 실측 1818\n[케어1] 2026-12-27 15:00\n[케어2] 2026-12-28 10:20"},
        "contract": {"v": 1, "t": "c", "id": CID, "n": "고객A", "g": "single", "w": 1300, "d": 2000, "h": 1750,
                     "amt": 3200000, "dw": 600, "dep": 1, "dd": "2026-12-28", "dp": 1600000, "bl": 1600000,
                     "m": "", "nt": "", "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
                     "ds": "front", "da": "left", "hg": "left", "df": 1},
        "sel": {"fin": "off", "ab": "gray_d", "low": "gray_l", "sl": "teak", "sf": "back", "s2": 1, "sf2": "left",
                "win": "600x800", "wp": "right", "pr": "none", "fl": "pine", "li": "slim1", "lt": "6500",
                "fm": 1, "fv": 0, "cq": ["door"], "rq": "에어컨 자리 확인 부탁드려요",
                "pay": "bank", "rcpt": "tax", "rcptNote": "베오방음",
                "pd": [{"d": "2027-01-12", "t": "am"}, {"d": "2027-01-14", "t": "pm"}, {"d": "2027-01-16", "t": "any"}],
                "da": "left", "hg": "left"},
        "total": 3560000, "dep": 1600000, "bal": 1960000,
    },
    # 표준 2,195 · 문 미정(df=0 → 고객이 정면·가운데·좌경첩 선택) · 02 투톤 · 레일등 ㄷ자 + 프로젝트창 · 카드결제
    "std": {
        "quote": {"name": "고객B", "brand": "[신규부스] 슈퍼싱글", "type": "슈퍼싱글", "w": 2000, "d": 2000, "h": 2195,
                  "amt": 3600000, "dw": 700, "created": "2026-12-28T01:00:00+00:00",
                  "memo": "[진행] 예약확정\n[금액] 공급가액 3,272,727 · 합계 3,600,000\n[문] 문 폭 700\n[실측 메모] 지역A · 현장B · 실측 2300\n[케어1] 2026-12-28 09:00\n[케어2] 2026-12-28 11:00"},
        "contract": {"v": 1, "t": "c", "id": CID, "n": "고객B", "g": "single", "w": 2000, "d": 2000, "h": 2195,
                     "amt": 3600000, "dw": 700, "dep": 1, "dd": "2026-12-28", "dp": 0, "bl": 3600000,
                     "m": "", "nt": "", "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
                     "ds": "", "da": "right", "hg": "right", "df": 0},
        "sel": {"fin": "art", "ab": "white", "low": "gray_d", "sl": "maple", "sf": "back", "s2": 0, "sf2": "",
                "win": "none", "wp": "right", "pr": "in", "fl": "oak", "li": "rail_u", "lt": "4000",
                "fm": 0, "fv": 0, "cq": [], "rq": "",
                "pay": "card", "rcpt": "", "rcptNote": "",
                "pd": [{"d": "", "t": "any"}, {"d": "", "t": "any"}, {"d": "", "t": "any"}],
                "da": "center", "hg": "left"},
        "total": 4050000, "dep": 1800000, "bal": 2250000,
    },
    # 03 시그니처(추가금 120,000) · 플러스 · 잠긴 문 · 설치 희망일 1순위(오후)
    "sig": {
        "quote": {"name": "고객C", "brand": "[신규부스] 슈퍼싱글 플러스", "type": "슈퍼싱글 플러스", "w": 2000, "d": 2000, "h": 2195,
                  "amt": 4000000, "dw": 600, "created": "2026-12-28T03:00:00+00:00",
                  "memo": "[진행] 예약확정\n[금액] 공급가액 3,636,364 · 합계 4,000,000\n[문] 정면 · 우경첩 · 가운데 · 문 폭 600\n[실측 메모] 지역A · 현장C · 실측 2250\n[케어1] 2026-12-28 13:00"},
        "contract": {"v": 1, "t": "c", "id": CID, "n": "고객C", "g": "plus", "w": 2000, "d": 2000, "h": 2195,
                     "amt": 4000000, "dw": 600, "dep": 1, "dd": "2026-12-28", "dp": 0, "bl": 4000000,
                     "m": "", "nt": "", "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
                     "ds": "front", "da": "center", "hg": "right", "df": 1},
        "sel": {"fin": "slat", "ab": "beige_d", "low": "gray_l", "sl": "oak", "sf": "back", "s2": 0, "sf2": "",
                "win": "800x800", "wp": "right", "pr": "none", "fl": "oak", "li": "cob4000", "lt": "4000",
                "fm": 0, "fv": 0, "cq": [], "rq": "",
                "pay": "bank", "rcpt": "cash", "rcptNote": "",
                "pd": [{"d": "2027-01-15", "t": "pm"}, {"d": "", "t": "any"}, {"d": "", "t": "any"}],
                "da": "center", "hg": "right"},
        "total": 4400000, "dep": 2000000, "bal": 2400000,
    },
    # 더블 2,400×2,400 · 바닥 방진 · 라인타공 추가 1면(4장 160,000) · 방염 — 폴백 원가 환산(D)
    "dbl": {
        "quote": {"name": "고객D", "brand": "[신규부스] 더블", "type": "더블", "w": 2400, "d": 2400, "h": 2207,
                  "amt": 5200000, "dw": 800, "created": "2026-12-27T05:00:00+00:00",
                  "memo": "[진행] 예약확정\n[금액] 공급가액 4,727,273 · 합계 5,200,000\n[문] 정면 · 우경첩 · 가운데 · 문 폭 800\n[실측 메모] 지역A · 현장D · 실측 2450\n[케어1] 2026-12-27 15:00"},
        "contract": {"v": 1, "t": "c", "id": CID, "n": "고객D", "g": "double", "w": 2400, "d": 2400, "h": 2207,
                     "amt": 5200000, "dw": 800, "dep": 1, "dd": "2026-12-28", "dp": 0, "bl": 5200000,
                     "m": "", "nt": "", "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
                     "ds": "front", "da": "center", "hg": "right", "df": 1},
        "sel": {"fin": "off", "ab": "white", "low": "gray_l", "sl": "walnut", "sf": "back", "s2": 1, "sf2": "left",
                "win": "double1200", "wp": "right", "pr": "in600", "fl": "pine", "li": "rail", "lt": "4000",
                "fm": 1, "fv": 1, "cq": [], "rq": "", "pay": "bank", "rcpt": "none", "rcptNote": "",
                "pd": [{"d": "2027-02-03", "t": "am"}, {"d": "", "t": "any"}, {"d": "", "t": "any"}],
                "da": "center", "hg": "right"},
        "total": 6490000, "dep": 2600000, "bal": 3890000,
        # 이중창 308,000 + 프로젝트창600 152,000 + 라인타공 4장 88,000 + 바닥 방진 260,000 = 808,000
        "optCost": 808000,
    },
    # 저층 1,800 · 03 시그니처 · 플러스 · 문 미정(df=0 → 고객이 정면·좌측 구석·우경첩 선택)
    "lowsig": {
        "quote": {"name": "고객E", "brand": "[신규부스] 슈퍼싱글 플러스", "type": "슈퍼싱글 플러스", "w": 2000, "d": 2000, "h": 1800,
                  "amt": 3800000, "dw": 600, "created": "2026-12-27T05:00:00+00:00",
                  "memo": "[진행] 예약확정\n[금액] 공급가액 3,454,545 · 합계 3,800,000\n[문] 문 폭 600\n[실측 메모] 지역A · 현장E · 실측 1900\n[케어1] 2026-12-27 15:00"},
        "contract": {"v": 1, "t": "c", "id": CID, "n": "고객E", "g": "plus", "w": 2000, "d": 2000, "h": 1800,
                     "amt": 3800000, "dw": 600, "dep": 1, "dd": "2026-12-28", "dp": 0, "bl": 3800000,
                     "m": "", "nt": "", "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
                     "ds": "", "da": "right", "hg": "right", "df": 0},
        "sel": {"fin": "slat", "ab": "gray_l", "low": "gray_l", "sl": "ash", "sf": "back", "s2": 0, "sf2": "",
                "win": "none", "wp": "right", "pr": "none", "fl": "oak", "li": "slim1", "lt": "4000",
                "fm": 0, "fv": 0, "cq": [], "rq": "", "pay": "bank", "rcpt": "tax", "rcptNote": "",
                "pd": [{"d": "2027-01-20", "t": "any"}, {"d": "", "t": "any"}, {"d": "", "t": "any"}],
                "da": "left", "hg": "right"},
        "total": 3920000, "dep": 1900000, "bal": 2020000,
    },
    # 계약 포함 옵션(i) — 시창 600×800 · 레일등 ㄷ자 · 프로젝트창 1200×600 (C 검증용 시창 문구 포함)
    "included": {
        "quote": {"name": "고객F", "brand": "[신규부스] 슈퍼싱글", "type": "슈퍼싱글", "w": 2000, "d": 2000, "h": 2195,
                  "amt": 3900000, "dw": 600, "created": "2026-12-27T05:00:00+00:00",
                  "memo": "[진행] 예약확정\n[금액] 공급가액 3,545,455 · 합계 3,900,000\n[문] 정면 · 좌경첩 · 우측 구석 · 문 폭 600\n[실측 메모] 지역A · 현장F · 실측 2300\n[SIM_SPEC] {\"model\":\"ss\",\"w\":2000,\"d\":2000,\"ab\":\"beige\",\"sl\":\"maple\",\"sp\":\"back\",\"light\":\"rail_u\",\"lt\":\"4000\",\"win\":\"600x800\",\"wp\":\"right\",\"pr\":\"in\",\"door\":\"center\",\"hg\":\"right\",\"fl\":\"oak\"}\n[케어1] 2026-12-27 15:00"},
        "contract": {"v": 1, "t": "c", "id": CID, "n": "고객F", "g": "single", "w": 2000, "d": 2000, "h": 2195,
                     "amt": 3900000, "dw": 600, "dep": 1, "dd": "2026-12-28", "dp": 0, "bl": 3900000,
                     "m": "", "nt": "", "i": {"win": "600x800", "pr": "in", "fm": 0, "s2": 0, "fv": 0, "li": "rail_u"},
                     "ds": "front", "da": "right", "hg": "left", "df": 1},
        "sel": {"fin": "off", "ab": "beige", "low": "gray_l", "sl": "maple", "sf": "back", "s2": 0, "sf2": "",
                "win": "600x800", "wp": "right", "pr": "in", "fl": "oak", "li": "rail_u", "lt": "4000",
                "fm": 0, "fv": 0, "cq": [], "rq": "", "pay": "bank", "rcpt": "tax", "rcptNote": "",
                "pd": [], "da": "right", "hg": "left"},
        "total": 3900000, "dep": 1950000, "bal": 1950000,
    },
}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def quote_row(c):
    return {"id": QID, "customer_name": c["name"], "customer_phone": "010-0000-0000",
            "booth_type": c["type"], "brand": c["brand"],
            "width_mm": c["w"], "depth_mm": c["d"], "height_mm": c["h"],
            "from_region": "신규설치", "from_floor": "", "from_elevator": None,
            "to_region": "지역A 모의구", "to_floor": "", "to_elevator": "있음",
            "status": "contacted", "photos": [], "desired_date": None, "date_flexible": True,
            "created_at": c["created"], "updated_at": "2026-12-28T13:25:08+00:00", "memo": c["memo"]}


def make_route(rec, quotes, delay_pk=0.0, delay_box=None):
    """Supabase 모의 응답 + 발주 모달 경합 재현용 선택 지연."""
    def handler(route, request):
        u = request.url
        if "supabase.co" not in u:
            route.continue_()
            return
        try:
            payload = json.loads(request.post_data or "{}")
        except Exception:
            payload = {}

        def ok(obj=None):
            route.fulfill(status=200, content_type="application/json",
                          body=json.dumps(obj if obj is not None else {"ok": True}, ensure_ascii=False))
        if "/rest/v1/rpc/relocation_admin" in u:
            act = payload.get("p_action")
            rec.setdefault("rpc", []).append(act)
            if act == "list":
                if payload.get("p_key") != KEY:
                    ok({"ok": False, "error": "unauthorized"})
                    return
                ok({"ok": True, "quotes": quotes})
                return
            if act == "update":
                rec.setdefault("updates", []).append(payload.get("p_payload"))
            ok({"ok": True})
            return
        if "/rest/v1/rpc/care_admin" in u:
            act = payload.get("p_action")
            rec.setdefault("rpc", []).append("care_admin:" + str(act))
            if act == "state":
                ok({"ok": True, "orders": [{"id": QID, "token": TOKEN}]})
                return
            if act == "inquiries":
                ok({"ok": True, "inquiries": []})
                return
            ok({"ok": True})
            return
        if "/rest/v1/rpc/price_admin" in u:
            rec.setdefault("rpc", []).append("price_admin")
            ok({"ok": True,
                "base": {"PSB": 1412532, "PSW": 568936.5, "PSD": 633204, "PSP": 175890, "PSS": 270600, "PSDY": 541200},
                "opt": {}})
            return
        if "/rest/v1/rpc/get_customer_care" in u:
            ok({"ok": True, "order": {}, "inquiries": []})
            return
        ok({"ok": True})
    return handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=ROOT)
    ap.add_argument("--shots", default="/workspace/shots/verify-track1-care-20261229")
    ap.add_argument("--port", type=int, default=8971)
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    srv = Server(("127.0.0.1", args.port), functools.partial(Quiet, directory=args.dir))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/" % args.port
    result = {}
    try:
        with sync_playwright() as p:
            br = p.chromium.launch(args=ARGS)
            # ---- 코드 생성 (BEOOption) ----
            ctx0 = br.new_context(viewport={"width": 800, "height": 600}, locale="ko-KR")
            pg0 = ctx0.new_page()
            pg0.goto(base + "care-beta.html", wait_until="domcontentloaded")
            pg0.wait_for_function("() => !!window.BEOOption", timeout=20000)
            codes = pg0.evaluate("""(cases) => { const o = {};
              for (const k in cases) { const c = cases[k].c, s = cases[k].s;
                o[k] = { c: BEOOption.encodeContract(c), r: BEOOption.encodeResult(c, s),
                         comp: BEOOption.compute(c, s) }; }
              return o; }""", {k: {"c": v["contract"], "s": v["sel"]} for k, v in CASES.items()})
            ctx0.close()

            # ================= care-beta / care-admin 본 흐름 =================
            for k, ca in CASES.items():
                cc, rc = codes[k]["c"], codes[k]["r"]
                # ---- care-beta (미리보기 ?c=&r=) 390×844 ----
                rec_b = {"console": [], "pageerror": []}
                cb = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                    timezone_id="Asia/Seoul", locale="ko-KR", is_mobile=True, has_touch=True)
                pb = cb.new_page()
                pb.on("console", lambda m, R=rec_b: R["console"].append(m.text[:200]) if m.type == "error" else None)
                pb.on("pageerror", lambda e, R=rec_b: R["pageerror"].append(str(e)[:200]))
                pb.route("**/*", make_route(rec_b, [quote_row(ca["quote"])]))
                pb.goto(base + f"care-beta.html?c={cc}&r={rc}", wait_until="domcontentloaded", timeout=60000)
                pb.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=20000)
                pb.wait_for_timeout(400)
                b = pb.evaluate("""() => {
                  const q = s => document.querySelector(s); const tx = s => { const e = q(s); return e ? e.innerText.replace(/\\s+/g,' ').trim() : null; };
                  return { total: tx('#aiTotal'), dep: tx('#aiDep'), bal: tx('#aiBal'), inner: tx('#aiInner'),
                           rows: q('#specRows') ? q('#specRows').innerText.replace(/\\s+/g,' ').trim() : '',
                           light: q('#aiLightRow') && !q('#aiLightRow').hidden ? tx('#aiLightVal') : null,
                           ov: document.documentElement.scrollWidth - document.documentElement.clientWidth }; }""")
                cb.close()
                t_tot = "{:,}원".format(ca["total"])
                t_dep = "{:,}원".format(ca["dep"])
                t_bal = "{:,}원".format(ca["bal"])
                check(f"A[{k}] care-beta 총액·계약금·잔금 = {t_tot} / {t_dep} / {t_bal}",
                      b["total"] == t_tot and b["dep"] == t_dep and b["bal"] == t_bal, (b["total"], b["dep"], b["bal"]))
                check(f"C[{k}] care-beta 스펙 행 「시창 시창」 중복 0", ("시창 시창" not in b["rows"]) and ("시창시창" not in b["rows"]),
                      b["rows"][:90])
                check(f"E[{k}] care-beta 콘솔·페이지 오류 0 · 가로 넘침 0", not rec_b["console"] and not rec_b["pageerror"] and b["ov"] == 0,
                      (rec_b["console"][:2], rec_b["pageerror"][:2], b["ov"]))
                ih = int(round(ca["quote"]["h"] - 217))
                check(f"G[{k}] care-beta 내경 높이 = 외고 − 217 ({ih:,} mm)", "{:,}".format(ih) in b["inner"], b["inner"])
                if ca["quote"]["h"] <= 1850:
                    check(f"G[{k}] 저층 조명 「원형 직부등 1구」 표기", b["light"] is not None and "원형 직부등 1구" in (b["light"] or ""), b["light"])
                result[f"beta_{k}"] = b

                # ---- care-admin 1280×720 (결과 코드 미리 주입) ----
                rec_a = {"console": [], "pageerror": [], "bad": []}
                ca_ctx = br.new_context(viewport={"width": 1280, "height": 720}, timezone_id="Asia/Seoul", locale="ko-KR")
                ca_ctx.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','%s');localStorage.setItem('beo-market-admin-key','%s');localStorage.setItem('beo-care-option-result-v1', %s);}catch(e){}"
                                       % (KEY, KEY, json.dumps(json.dumps({QID: {"code": rc, "at": "2026-12-29"}}))))
                pa = ca_ctx.new_page()
                pa.on("console", lambda m, R=rec_a: R["console"].append(m.text[:200]) if m.type == "error" else None)
                pa.on("pageerror", lambda e, R=rec_a: R["pageerror"].append(str(e)[:200]))
                pa.route("**/*", make_route(rec_a, [quote_row(ca["quote"])]))
                pa.goto(base + f"care-admin.html?id={QID}&care=1&qv=9911", wait_until="domcontentloaded", timeout=60000)
                pa.wait_for_selector(".ordgrid > .obtn", timeout=30000)
                pa.wait_for_timeout(1200)
                a = pa.evaluate("""() => {
                  const q = s => document.querySelector(s); const tx = s => { const e = q(s); return e ? e.innerText.replace(/\\s+/g,' ').trim() : null; };
                  const mg = q('.mgbox'); if (mg) mg.open = true;
                  const vals = {}; document.querySelectorAll('.mgbox [data-mg]').forEach(e => vals[e.getAttribute('data-mg')] = e.textContent.trim());
                  const doorEl = q('[data-asum="door"]');
                  const amtEl = q('[data-asum="amt"]');
                  const out = { doorText: tx('[data-asum="door"]'), doorDs: doorEl ? doorEl.getAttribute('data-ds') : null,
                    doorDa: doorEl ? doorEl.getAttribute('data-da') : null, doorHg: doorEl ? doorEl.getAttribute('data-hg') : null,
                    doorPicked: doorEl ? doorEl.getAttribute('data-picked') : null,
                    amt: amtEl ? {v: amtEl.getAttribute('data-v'), dp: amtEl.getAttribute('data-dp'), bl: amtEl.getAttribute('data-bl')} : null,
                    optRlist: [...document.querySelectorAll('.opt-rlist .opt-rline')].map(e=>e.innerText.replace(/\\s+/g,' ').trim()),
                    optPrev: tx('[data-optprev]'), optRlink: tx('[data-optresult]'),
                    mg: vals, ov: document.documentElement.scrollWidth - document.documentElement.clientWidth };
                  if (mg) mg.open = false; return out; }""")
                # 박 사장님 시공 의뢰서 모달
                pa.locator(".ordgrid > .obtn[data-ordpark]").click()
                pa.wait_for_selector(".pk-specs, .pk-warn", timeout=15000)
                pa.wait_for_timeout(400)
                park = pa.evaluate("""() => { const s = document.getElementById('ordSheet');
                    const svgs = [...s.querySelectorAll('svg')]; const all = svgs.map(x=>x.textContent).join('\\n');
                    return { warn: [...s.querySelectorAll('.pk-warn')].map(x=>x.textContent.trim()),
                             text: s.innerText.replace(/\\s+/g,' ').trim(),
                             specs: [...s.querySelectorAll('.pk-spec')].map(x=>x.innerText.replace(/\\s+/g,' ').trim()),
                             svgCount: svgs.length, svgAll: all.slice(0, 4000) }; }""")
                pa.screenshot(path=os.path.join(args.shots, f"park-{k}-1280.png"))
                pa.evaluate("() => { const b = document.getElementById('ordClose'); if (b) b.click(); }")
                pa.wait_for_timeout(250)
                # 한경희·비앤비 발주표 모달
                pa.locator(".ordgrid > .obtn[data-ordsup]").click()
                pa.wait_for_selector(".pk-sec, .pk-warn", timeout=15000)
                pa.wait_for_timeout(400)
                sup = pa.evaluate("""() => { const s = document.getElementById('ordSheet');
                    return { secs: [...s.querySelectorAll('.pk-sec h3')].map(x=>x.innerText.replace(/\\s+/g,' ').trim()),
                             text: s.innerText.replace(/\\s+/g,' ').trim() }; }""")
                pa.evaluate("() => { const b = document.getElementById('ordClose'); if (b) b.click(); }")

                check(f"A[{k}] care-admin 총액·계약금·잔금 일치 (data-v/dp/bl)",
                      a["amt"] and int(a["amt"]["v"]) == ca["total"] and int(a["amt"]["dp"]) == ca["dep"] and int(a["amt"]["bl"]) == ca["bal"], a["amt"])
                check(f"C[{k}] care-admin 선택 결과·미리보기 「시창 시창」 0",
                      all("시창 시창" not in x for x in a["optRlist"]) and "시창 시창" not in (a["optPrev"] or ""),
                      [x for x in a["optRlist"] if "시창" in x][:2])
                check(f"E[{k}] care-admin 콘솔·페이지 오류 0 · 가로 넘침 0 · 시공 의뢰서 폴백 0",
                      not rec_a["console"] and not rec_a["pageerror"] and a["ov"] == 0 and not park["warn"] and park["svgCount"] >= 1 and len(rec_a["bad"]) == 0,
                      (rec_a["console"][:2], rec_a["pageerror"][:2], park["warn"][:1], park["svgCount"]))
                if ca["contract"]["df"] == 0:
                    da_lbl = {"left": "좌측 구석", "center": "가운데", "right": "우측 구석"}[ca["sel"]["da"]]
                    hg_lbl = {"left": "좌경첩", "right": "우경첩"}[ca["sel"]["hg"]]
                    want = f"정면 · {da_lbl} · {hg_lbl}"
                    check(f"B[{k}] 고객 선택 문 위치가 care-admin 요약 카드에 반영 ({want} · 고객 선택)",
                          want in (a["doorText"] or "") and "고객 선택 — care-beta 3D" in (a["doorText"] or "") and a["doorPicked"] == "1"
                          and a["doorDs"] == "front" and a["doorDa"] == ca["sel"]["da"] and a["doorHg"] == ca["sel"]["hg"],
                          a["doorText"])
                    check(f"B[{k}] 시공 의뢰서 문구 = 고객 선택 문 위치 (도면과 일치 · 「문 위치 미정」 0)",
                          want in park["text"] and "문 위치 미정" not in park["text"], park["text"][:150])
                    check(f"B[{k}] 발주표 도어 머리글 = 고객 선택 문 위치",
                          any(want in s for s in sup["secs"]), [s for s in sup["secs"] if "도어" in s][:1])
                else:
                    ds_lbl = {"front": "정면", "left": "좌측", "right": "우측", "back": "후면"}[ca["contract"]["ds"]]
                    da_lbl = {"left": "좌측 구석", "center": "가운데", "right": "우측 구석"}[ca["contract"]["da"]]
                    hg_lbl = {"left": "좌경첩", "right": "우경첩"}[ca["contract"]["hg"]]
                    want = f"{ds_lbl} · {da_lbl} · {hg_lbl}"
                    check(f"B[{k}] 잠긴 문(admin 확정) 유지 — 요약 카드·시공 의뢰서·발주표",
                          want in (a["doorText"] or "") and "admin 확정" in (a["doorText"] or "") and want in park["text"] and any(want in s for s in sup["secs"])
                          and a["doorPicked"] is None,
                          (a["doorText"], want))
                if ca["quote"]["h"] <= 1850:
                    check(f"G[{k}] 시공 의뢰서 저층 「원형 직부등 1구」 · 「초슬림」 0",
                          ("원형 직부등 1구" in park["text"]) and ("초슬림" not in park["text"]) and ("초슬림" not in park["svgAll"]),
                          [x for x in park["specs"] if "내경" in x][:1])
                if "optCost" in ca:
                    check(f"D[{k}] B안 예상 마진 옵션 원가 = {ca['optCost']:,}원 (폴백 경로 라인타공 4장 환산 포함)",
                          a["mg"].get("opt-cost", "").endswith("−{:,}원".format(ca["optCost"])), a["mg"].get("opt-cost"))
                result[f"admin_{k}"] = {"door": a["doorText"], "amt": a["amt"], "mg": a["mg"], "park_specs": park["specs"], "sup_secs": sup["secs"]}
                ca_ctx.close()

            # ================= E) 발주 모달 전환 경합 (서버측 pk=1 지연) =================
            class DelayHandler(Quiet):
                def do_GET(self):
                    if "blueprint.html" in self.path and "pk=1" in self.path:
                        time.sleep(1.2)
                    return super().do_GET()
            srv2 = Server(("127.0.0.1", args.port + 1), functools.partial(DelayHandler, directory=args.dir))
            threading.Thread(target=srv2.serve_forever, daemon=True).start()
            base2 = "http://127.0.0.1:%d/" % (args.port + 1)
            rec_r = {"console": [], "pageerror": []}
            cr = br.new_context(viewport={"width": 1280, "height": 900}, timezone_id="Asia/Seoul", locale="ko-KR")
            ca0 = CASES["low"]
            cr.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','%s');localStorage.setItem('beo-market-admin-key','%s');localStorage.setItem('beo-care-option-result-v1', %s);}catch(e){}"
                               % (KEY, KEY, json.dumps(json.dumps({QID: {"code": codes["low"]["r"], "at": "2026-12-29"}}))))
            pr = cr.new_page()
            pr.on("pageerror", lambda e, R=rec_r: R["pageerror"].append(str(e)[:200]))
            pr.route("**/*", make_route(rec_r, [quote_row(ca0["quote"])]))
            pr.goto(base2 + f"care-admin.html?id={QID}&care=1&qv=9911", wait_until="domcontentloaded", timeout=60000)
            pr.wait_for_selector(".ordgrid > .obtn", timeout=30000)
            pr.wait_for_timeout(1100)
            pr.locator(".ordgrid > .obtn[data-ordpark]").click()   # pk=1 → 1.2s 지연
            pr.wait_for_timeout(200)
            pr.evaluate("() => { const b = document.getElementById('ordClose'); if (b) b.click(); }")
            pr.wait_for_timeout(60)
            pr.locator(".ordgrid > .obtn[data-ordsup]").click()    # 지연 없음
            pr.wait_for_selector(".pk-sec, .pk-warn", timeout=8000)
            early = pr.evaluate("""() => ({t:(document.getElementById('ordTitle')||{}).textContent, sup: !!document.querySelector('#ordSheet .pk-sec'), park: !!document.querySelector('#ordSheet .pk-specs')})""")
            pr.wait_for_timeout(2200)   # 늦게 도착한 pk=1 응답이 지나간 뒤
            late = pr.evaluate("""() => ({t:(document.getElementById('ordTitle')||{}).textContent, sup: !!document.querySelector('#ordSheet .pk-sec'), park: !!document.querySelector('#ordSheet .pk-specs')})""")
            check("E 경합 — 곧바로 연 발주표가 먼저 뜬다", early["sup"] and not early["park"], early)
            check("E 경합 — 늦게 도착한 시공 의뢰서 응답이 지금 모달(발주표)을 덮어쓰지 않음",
                  late["sup"] and not late["park"] and "한경희" in (late["t"] or ""), late)
            cr.close()
            srv2.shutdown()

            # ================= F) 설치 희망일 1탭 승인 =================
            rec_f = {"console": [], "pageerror": [], "updates": []}
            cf = br.new_context(viewport={"width": 1280, "height": 900}, timezone_id="Asia/Seoul", locale="ko-KR")
            cf.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','%s');localStorage.setItem('beo-market-admin-key','%s');localStorage.setItem('beo-care-option-result-v1', %s);}catch(e){}"
                               % (KEY, KEY, json.dumps(json.dumps({QID: {"code": codes["low"]["r"], "at": "2026-12-29"}}))))
            pf = cf.new_page()
            pf.on("pageerror", lambda e, R=rec_f: R["pageerror"].append(str(e)[:200]))
            pf.route("**/*", make_route(rec_f, [quote_row(ca0["quote"])]))
            pf.goto(base + f"care-admin.html?id={QID}&care=1&qv=9911", wait_until="domcontentloaded", timeout=60000)
            pf.wait_for_selector(".ordgrid > .obtn", timeout=30000)
            pf.wait_for_timeout(1100)
            pd_head = lambda: pf.evaluate("() => ((document.querySelector('.opt-pd-h')||{}).innerText || '').replace(/\\s+/g,' ').trim()")
            pf.locator("[data-optpdok]").first.click()
            pf.wait_for_timeout(800)
            m1 = rec_f["updates"][-1]["memo"] if rec_f["updates"] else ""
            check("F 1순위 승인 — 오전 → [설치일]YYYY-MM-DD 09:00 저장", "[설치일]2027-01-12 09:00" in m1, m1.split("\n")[:5])
            check("F 승인 후 확정 설치일 표시", "2027.01.12" in pd_head() and "09:00" in pd_head(), pd_head())
            pf.locator("[data-optpdok]").first.click()
            pf.wait_for_timeout(400)
            conf = pf.evaluate("() => !!document.querySelector('.opt-pd-conf')")
            check("F 기존 확정일 있을 때 다른 순위는 확인 바 먼저", conf, conf)
            pf.locator(".opt-pd-conf .opt-pd-cbtn.ok").first.click()
            pf.wait_for_timeout(800)
            m2 = rec_f["updates"][-1]["memo"] if rec_f["updates"] else ""
            check("F 2순위 승인 — 오후 → 13:00 저장", "[설치일]2027-01-14 13:00" in m2, m2.split("\n")[:5])
            pf.locator("[data-optpdok]").last.click()
            pf.wait_for_timeout(400)
            if pf.locator(".opt-pd-conf .opt-pd-cbtn.ok").count():
                pf.locator(".opt-pd-conf .opt-pd-cbtn.ok").first.click()
                pf.wait_for_timeout(800)
            m3 = rec_f["updates"][-1]["memo"] if rec_f["updates"] else ""
            check("F 3순위(무관) 승인 — 시간 없이 [설치일]2027-01-16 저장",
                  "[설치일]2027-01-16" in m3 and "[설치일]2027-01-16 0" not in m3 and "[설치일]2027-01-16 1" not in m3, m3.split("\n")[:5])
            check("F 승인 흐름 콘솔·페이지 오류 0", not rec_f["console"] and not rec_f["pageerror"], (rec_f["console"][:2], rec_f["pageerror"][:2]))
            pf.screenshot(path=os.path.join(args.shots, "pd-approve-1280.png"))
            cf.close()

            # ================= H) PDF 저장·공유 엣지 (인앱 WebView · NotAllowedError · revoke 60s) =================
            PDF_STUB = """
              window.__dl = null; window.__wo = []; window.__rev = []; window.__shareCalls = [];
              const _click = HTMLAnchorElement.prototype.click;
              HTMLAnchorElement.prototype.click = function(){ if (this.download) { window.__dl = {name: this.download}; return; } return _click.apply(this, arguments); };
              window.open = function(u){ window.__wo.push(String(u).slice(0, 12)); return {}; };
              URL.revokeObjectURL = function(u){ window.__rev.push({u: String(u).slice(0, 24), t: Date.now()}); };
            """

            def open_pdf_ctx(ua=None, share_mode=None):
                kw = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                          timezone_id="Asia/Seoul", locale="ko-KR")
                if ua:
                    kw["user_agent"] = ua
                cx = br.new_context(**kw)
                cx.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','%s');localStorage.setItem('beo-market-admin-key','%s');localStorage.setItem('beo-care-option-result-v1', %s);}catch(e){}"
                                      % (KEY, KEY, json.dumps(json.dumps({QID: {"code": codes["low"]["r"], "at": "2026-12-29"}}))))
                cx.add_init_script(PDF_STUB)
                if share_mode == "notallowed":
                    cx.add_init_script("""
                      window.__shareCalls = [];
                      navigator.canShare = function(d){ return !!(d && d.files && d.files.length); };
                      navigator.share = function(d){ window.__shareCalls.push(1);
                        if (window.__shareCalls.length === 1) return Promise.reject(new DOMException('Not allowed', 'NotAllowedError'));
                        return Promise.resolve(); };
                    """)
                px = cx.new_page()
                px.route("**/*", make_route({"console": [], "pageerror": []}, [quote_row(ca0["quote"])]))
                px.goto(base + f"care-admin.html?id={QID}&care=1&qv=9911", wait_until="domcontentloaded", timeout=60000)
                px.wait_for_selector(".ordgrid > .obtn", timeout=30000)
                px.wait_for_timeout(1100)
                px.locator(".ordgrid > .obtn[data-ordpark]").click()
                px.wait_for_selector(".pk-specs, .pk-warn", timeout=15000)
                return cx, px

            toast_txt = lambda px: px.evaluate("() => ((document.getElementById('toast')||{}).textContent || '').trim()")

            # H1 인앱 WebView(카톡 UA) · share 미지원 → <a download> 대신 새 창 + 다른 브라우저 안내
            c_h1, p_h1 = open_pdf_ctx(ua="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 KAKAOTALK 10.3.0")
            p_h1.click("#ordPdf")
            try:
                p_h1.wait_for_function("() => /다른 브라우저/.test((document.getElementById('toast')||{}).textContent || '')", timeout=60000)
            except Exception:
                pass
            h1 = p_h1.evaluate("() => ({toast:(document.getElementById('toast')||{}).textContent||'', dl: window.__dl, wo: window.__wo.length, woBlob: window.__wo.length ? window.__wo[0].startsWith('blob:') : false})")
            check("H1 인앱 WebView — <a download> 거짓 성공 대신 새 창(blob:) + 「다른 브라우저로 열기」 안내",
                  h1["dl"] is None and h1["wo"] == 1 and h1["woBlob"] and "다른 브라우저" in h1["toast"], h1)
            c_h1.close()

            # H2 iOS Safari 프리웜 전 탭 → NotAllowedError → 「한 번 더 누르면 공유 시트」 + 재탭 동기 공유
            c_h2, p_h2 = open_pdf_ctx(share_mode="notallowed")
            p_h2.click("#ordPdf")
            try:
                p_h2.wait_for_function("() => /한 번 더 누르면/.test((document.getElementById('toast')||{}).textContent || '')", timeout=60000)
            except Exception:
                pass
            h2a = p_h2.evaluate("() => ({toast:(document.getElementById('toast')||{}).textContent||'', calls: window.__shareCalls.length, dl: window.__dl})")
            check("H2 NotAllowedError — 「PDF를 만들었어요 — 버튼을 한 번 더 누르면 공유 시트」 안내 (다운로드로 새지 않음)",
                  "한 번 더 누르면 공유 시트" in h2a["toast"] and h2a["dl"] is None, h2a)
            p_h2.click("#ordPdf")
            try:
                p_h2.wait_for_function("() => window.__shareCalls.length >= 2", timeout=15000)
            except Exception:
                pass
            h2b = p_h2.evaluate("() => ({calls: window.__shareCalls.length, dl: window.__dl})")
            check("H2 재탭 — 캐시된 PDF 로 navigator.share 즉시 재호출(동기 공유)", h2b["calls"] >= 2 and h2b["dl"] is None, h2b)
            c_h2.close()

            # H3 일반 UA · share 미지원 → 다운로드 시작 후 6초 안에는 blob URL 을 revoke 하지 않는다 (5s→60s)
            c_h3, p_h3 = open_pdf_ctx()
            p_h3.click("#ordPdf")
            try:
                p_h3.wait_for_function("() => !!window.__dl", timeout=60000)
            except Exception:
                pass
            p_h3.wait_for_timeout(6200)
            h3 = p_h3.evaluate("() => ({dl: window.__dl, rev: window.__rev.length, toast:(document.getElementById('toast')||{}).textContent||''})")
            check("H3 다운로드 폴백 유지(<a download>) · 6초 경과에도 blob URL revoke 0 (60초로 연장)",
                  bool(h3["dl"]) and h3["rev"] == 0 and "저장했습니다" in h3["toast"], h3)
            c_h3.close()
            br.close()
    finally:
        srv.shutdown()

    fp = os.path.join(args.shots, "verify.json")
    open(fp, "w").write(json.dumps({"pass": len(PASS), "fail": len(FAIL), "results": result}, ensure_ascii=False, indent=1))
    print("\n== PASS %d · FAIL %d ==" % (len(PASS), len(FAIL)))
    if FAIL:
        for x in FAIL:
            print("  -", x)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

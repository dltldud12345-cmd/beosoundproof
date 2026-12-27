#!/usr/bin/env python3
"""고객케어 확정 PDF 2D 평면도 검수 (2026-12-27).

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 care-admin.html 확정 사양 확인서(A4 PDF 뷰)를 확인합니다.
실제 DB 쓰기 0건 — Supabase RPC 은 전부 route 에서 가로채 모의 응답합니다.

  A) 저층고 기준 — 1,300×2,000 · 외고 1,750 · 문 폭 600 · 문 위치 좌측 · COB 매립등 2구
     · 외경/내경 치수선 · 높이 · 문 폭/여백 체인 · 벽판 분할선 · 여닫이 호 · 라인타공 해치 · 조명
     · 도면 링크(blueprintUrl) 쿼리: w=1300 d=2000 h=1750 dw=600 da=left hg=left lm=cob
  B) 일반 부스 — 2,200×2,400 · 시창 800×800 · 레일등 ㄷ자 (옵션 결과 ?r= 저장본이 PDF·링크에 덮어쓰임)
     · blueprintUrl: lm=rail_u ws=800x800 wc=1 wn=right lf=back
  C) 짧은 변 2,000mm 미만 — 레일등·레일등 ㄷ자 대신 cob 기본 · 문 위치 기본값(가운데) · 문 폭 기본 702
  D) 프로젝트창(계약 포함) · 레일등 · 시창 1,200×800 후면 · 라인타공 좌측 — 표시/링크 확인
  E) 옵션 결과의 계약 문 위치(dp) 덮어쓰기 (병렬 PR feat/door-width-sync-20261227 포맷) — decode 후 dp 주입
  F) 모든 케이스: SVG 글자끼리 겹침 0 · 글자가 도면 밖 0 · 글자가 치수선에 겹침 0 ·
     PDF 뷰 금지어 10종 + 슬랫 0 · A4 한 장에 들어감 · 가로 넘침 0 · 콘솔 오류 0
  G) 캡처: A4 PDF 뷰(데스크톱) · 시트 · 도면 카드 · 모바일 390×844 / 360×800

고객명·연락처·주소는 전부 검수용 가짜 값(테스트고객 · 010-0000-0000 · 테스트시 테스트구)입니다.

사용:
    python3 scripts/verify-care-pdf-plan-20261227.py --shots /workspace/shots/care-pdf-plan-20261227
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
from urllib.parse import urlparse, parse_qs

LIB_CANDIDATES = [
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib) and _lib not in os.environ.get("LD_LIBRARY_PATH", ""):
        os.environ["LD_LIBRARY_PATH"] = _lib + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
if os.path.isdir("/workspace/.libs/lib/x86_64-linux-gnu"):
    os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/usr/lib/x86_64-linux-gnu:/workspace/.libs/lib/x86_64-linux-gnu"

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_CARE_PDF_PLAN_PORT", "8917"))
SHOTS_DEFAULT = "/workspace/shots/care-pdf-plan-20261227"

TEST_NAME = "테스트고객"
TEST_PHONE = "010-0000-0000"
SAMPLE_AMT = 3600000

Q_EP_ID = "ee111111-1111-1111-1111-111111111111"      # 기준 A: 1,300×2,000 · 외고 1,750 · 문 폭 600 · 문 위치 좌측
Q_GEN_ID = "ee222222-2222-2222-2222-222222222222"     # 일반 부스 (옵션 결과 ?r=)
Q_SHORT_ID = "ee333333-3333-3333-3333-333333333333"   # 짧은 변 < 2,000 · 기본값
Q_PJ_ID = "ee444444-4444-4444-4444-444444444444"      # 프로젝트창 포함

SIM_EP = {
    "model": "ss", "w": 1300, "d": 2000,
    "ab": "beige", "sl": "oak", "sp": "back",
    "light": "cob", "lt": "4000",
    "win": "none", "wp": "right", "pr": "none",
    "door": "left", "hg": "left", "fl": "oak",
}
SIM_GEN = {
    "model": "ss", "w": 2200, "d": 2400,
    "ab": "white", "sl": "maple", "sp": "back",
    "light": "cob", "lt": "4000",
    "win": "none", "wp": "right", "pr": "none",
    "door": "center", "hg": "right", "fl": "oak",
}
SIM_SHORT = {
    "model": "ss", "w": 1300, "d": 2000,
    "ab": "beige", "sl": "oak", "sp": "back",
    "light": "rail_u", "lt": "4000",            # 짧은 변 1,300 < 2,000 → 도면은 cob 기본이어야 함
    "win": "none", "wp": "right", "pr": "none",
    "fl": "oak",                                  # 문 위치·경첩 없음 → da=center · hg=right 기본값
}
SIM_PJ = {
    "model": "ss", "w": 2400, "d": 3000,
    "ab": "beige", "sl": "walnut", "sp": "left",
    "light": "rail", "lt": "4000",
    "win": "1200x800", "wp": "back", "pr": "in600",
    "door": "right", "hg": "right", "fl": "oak",
}

MOCK_QUOTES = [
    {
        "id": Q_EP_ID, "customer_name": TEST_NAME, "customer_phone": TEST_PHONE,
        "booth_type": "슈퍼싱글", "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1300, "depth_mm": 2000, "height_mm": None,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "5", "to_elevator": "없음",
        "status": "contacted", "created_at": "2026-12-25T05:10:00+00:00",
        "memo": ("[진행] 예약확정\n[설치일] 2027-01-05 오전\n"
                 "[금액] 공급가액 3,272,727 합계 3,600,000\n[결제·증빙] 계좌입금\n"
                 "[케어1] 2026-12-25 15:00\n[케어2] 2026-12-27 10:20\n"
                 "[SIM_SPEC] " + json.dumps(SIM_EP, ensure_ascii=False) + "\n"
                 "실측 1,800/1,818 · 외고 1,750 · 문 위 여백 70 · 문 폭 600"),
    },
    {
        "id": Q_GEN_ID, "customer_name": TEST_NAME, "customer_phone": TEST_PHONE,
        "booth_type": "슈퍼싱글", "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 2200, "depth_mm": 2400, "height_mm": 2280,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "2", "to_elevator": "있음",
        "status": "contacted", "created_at": "2026-12-24T03:00:00+00:00",
        "memo": ("[진행] 예약확정\n[설치일] 2027-01-08 오전\n"
                 "[금액] 공급가액 3,272,727 합계 3,600,000\n[결제·증빙] 계좌입금\n"
                 "[케어1] 2026-12-24 11:00\n[케어2] 2026-12-27 09:00\n"
                 "[SIM_SPEC] " + json.dumps(SIM_GEN, ensure_ascii=False)),
    },
    {
        "id": Q_SHORT_ID, "customer_name": TEST_NAME, "customer_phone": TEST_PHONE,
        "booth_type": "슈퍼싱글", "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1300, "depth_mm": 2000, "height_mm": None,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "1", "to_elevator": "",
        "status": "contacted", "created_at": "2026-12-23T03:00:00+00:00",
        "memo": ("[진행] 예약확정\n[금액] 공급가액 3,272,727 합계 3,600,000\n[결제·증빙] 계좌입금\n"
                 "[케어1] 2026-12-23 10:00\n[케어2] 2026-12-27 09:30\n"
                 "[SIM_SPEC] " + json.dumps(SIM_SHORT, ensure_ascii=False)),
    },
    {
        "id": Q_PJ_ID, "customer_name": TEST_NAME, "customer_phone": TEST_PHONE,
        "booth_type": "슈퍼싱글", "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 2400, "depth_mm": 3000, "height_mm": 2280,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "3", "to_elevator": "있음",
        "status": "contacted", "created_at": "2026-12-22T03:00:00+00:00",
        "memo": ("[진행] 예약확정\n[설치일] 2027-01-12 오전\n"
                 "[금액] 공급가액 3,272,727 합계 3,600,000\n[결제·증빙] 계좌입금\n"
                 "[케어1] 2026-12-22 11:00\n[케어2] 2026-12-27 09:40\n"
                 "[SIM_SPEC] " + json.dumps(SIM_PJ, ensure_ascii=False)),
    },
]

# 옵션 결과(?r=) — 일반 부스: 시창 800×800 우측 벽 + 레일등 ㄷ자 + 라인타공 메이플 후면
GEN_CONTRACT = {
    "id": "20261224-EE2222", "n": TEST_NAME, "g": "single",
    "w": 2200, "d": 2400, "h": 2280, "dw": 702, "amt": SAMPLE_AMT,
    "dep": 1, "dd": "2026-12-27", "m": "",
    "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
}
GEN_SEL = {
    "fin": "off", "ab": "white", "low": "charcoal", "sl": "maple", "sf": "back",
    "s2": 0, "sf2": "", "win": "800x800", "wp": "right", "pr": "none", "fl": "oak",
    "li": "rail_u", "lt": "4000", "fm": 0, "fv": 0, "cq": [], "rq": "",
}

BANNED = ["120mm", "110mm", "9T", "45T", "스펀지", "보강", "환기", "무상", "A/S", "공기순환구", "슬랫", "슬랏"]

PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print(f"PASS  {name}" + (f"  — {detail}" if detail else ""))
    else:
        FAIL.append(name)
        print(f"FAIL  {name}  — {detail}")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def make_route(rec):
    def handler(route, request):
        u = request.url
        if "127.0.0.1" in u or "localhost" in u:
            route.continue_()
            return
        if "supabase.co" in u:
            body = None
            try:
                body = request.post_data
            except Exception:
                pass
            payload = {}
            try:
                payload = json.loads(body or "{}")
            except Exception:
                pass
            if "/rest/v1/rpc/relocation_admin" in u:
                if payload.get("p_action") == "list":
                    route.fulfill(status=200, content_type="application/json",
                                  body=json.dumps({"ok": True, "quotes": MOCK_QUOTES}, ensure_ascii=False))
                else:
                    route.fulfill(status=200, content_type="application/json",
                                  body=json.dumps({"ok": True, "id": payload.get("p_payload", {}).get("id", "")}))
                rec["supabase"].append("relocation_admin:" + str(payload.get("p_action", "")))
                return
            if "/rest/v1/rpc/care_admin" in u:
                act = payload.get("p_action")
                if act == "state":
                    data = {"ok": True, "orders": []}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": []}
                else:
                    data = {"ok": True}
                route.fulfill(status=200, content_type="application/json", body=json.dumps(data))
                rec["supabase"].append("care_admin:" + str(act))
                return
            route.fulfill(status=200, content_type="application/json", body="{}")
            return
        rec["blocked"].append(u[:120])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


INIT_JS = """
try { localStorage.setItem('beo_relocation_admin_key', 'test-admin-key'); } catch (e) {}
try {
  var c = navigator.clipboard;
  if (c && c.writeText) {
    var orig = c.writeText.bind(c);
    Object.defineProperty(c, 'writeText', { configurable: true,
      value: function (t) { window.__lastCopy = String(t); try { return orig(t).catch(function(){}); } catch (e) { return Promise.resolve(); } } });
  }
} catch (e) {}
"""

DP_PATCH_JS = """
document.addEventListener('DOMContentLoaded', function () {
  try {
    var O = window.BEOOption;
    if (O && !O.__dpPatched) {
      var orig = O.decode.bind(O);
      O.decode = function (raw) { var d = orig(raw); if (d && d.kind === 'result' && d.contract) d.contract.dp = 'right'; return d; };
      O.__dpPatched = true;
    }
  } catch (e) {}
});
"""

TEXT_GEOM_JS = """() => {
  const svg = document.querySelector('#pdfSheet svg.plan');
  if (!svg) return null;
  const sr = svg.getBoundingClientRect();
  const texts = Array.from(svg.querySelectorAll('text.lbl'));
  const rects = texts.map(t => ({ t: t.textContent.trim(), r: t.getBoundingClientRect() }));
  const overlaps = [];
  for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
    const a = rects[i].r, b = rects[j].r;
    const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    if (ox > 0.8 && oy > 0.8) overlaps.push([rects[i].t, rects[j].t, Math.round(ox * 10) / 10, Math.round(oy * 10) / 10]);
  }
  const outside = rects.filter(o => o.r.left < sr.left - 0.5 || o.r.right > sr.right + 0.5 || o.r.top < sr.top - 0.5 || o.r.bottom > sr.bottom + 0.5).map(o => o.t);
  const lines = Array.from(svg.querySelectorAll('g.dim line')).map(l => l.getBoundingClientRect());
  const hitDim = [];
  for (const o of rects) {
    for (const l of lines) {
      const x1 = Math.min(l.left, l.right), x2 = Math.max(l.left, l.right);
      const y1 = Math.min(l.top, l.bottom), y2 = Math.max(l.top, l.bottom);
      const a = { left: o.r.left + 0.5, right: o.r.right - 0.5, top: o.r.top + 0.5, bottom: o.r.bottom - 0.5 };
      const ox = Math.min(a.right, x2) - Math.max(a.left, x1);
      const oy = Math.min(a.bottom, y2) - Math.max(a.top, y1);
      if (ox > 0.3 && oy > 0.3) { hitDim.push([o.t, Math.round(ox * 10) / 10, Math.round(oy * 10) / 10]); break; }
    }
  }
  return { n: rects.length, overlaps, outside, hitDim, vb: svg.getAttribute('viewBox') };
}"""

SHEET_FIT_JS = """() => {
  const sh = document.getElementById('pdfSheet');
  const foot = sh.querySelector('.sh-foot');
  const plan = sh.querySelector('.sh-plan');
  const legend = sh.querySelector('.sh-legend');
  const sbr = sh.getBoundingClientRect(), fbr = foot.getBoundingClientRect();
  const lgBad = Array.from(sh.querySelectorAll('.sh-legend li span, .sh-legend .lg-sum')).filter(el => el.scrollWidth > el.clientWidth + 1).map(el => el.textContent.trim().slice(0, 30));
  const grid = sh.querySelector('.sh-plan-grid');
  const gbad = grid ? Array.from(grid.children).filter(el => { const r = el.getBoundingClientRect(); return r.right > sbr.right + 0.5 || r.left < sbr.left - 0.5; }).length : 0;
  return {
    clientH: sh.clientHeight, scrollH: sh.scrollHeight,
    footBottom: Math.round(fbr.bottom), sheetBottom: Math.round(sbr.bottom),
    planH: plan ? Math.round(plan.getBoundingClientRect().height) : 0,
    legendH: legend ? Math.round(legend.getBoundingClientRect().height) : 0,
    legendOverflow: lgBad, gridBad: gbad,
    docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    veilOverflow: (() => { const v = document.getElementById('pdfveil'); return v ? v.scrollWidth - v.clientWidth : -1; })(),
    sheetOverflow: sh.scrollWidth - sh.clientWidth
  };
}"""


def new_page(browser, vw, vh, init_js=None):
    rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    ctx.add_init_script(INIT_JS)
    if init_js:
        ctx.add_init_script(init_js)
    page = ctx.new_page()
    page.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    page.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    page.route("**/*", make_route(rec))
    return ctx, page, rec


def bp_params(href):
    q = urlparse(href).query
    return {k: v[0] for k, v in parse_qs(q, keep_blank_values=True).items()}


def open_pdf(page, qid, base):
    page.goto(base + "care-admin.html", wait_until="load")
    page.wait_for_selector('[data-kpi="paid"]', timeout=8000)
    time.sleep(0.3)
    page.click('[data-kpi="paid"]')
    time.sleep(0.25)
    page.click(f'[data-fold="{qid}"]')
    time.sleep(0.3)
    href = page.locator(f'[data-cid="{qid}"] a.tlink[href*="blueprint.html"]').first.get_attribute("href") or ""
    page.click(f'[data-pdf="{qid}"]')
    time.sleep(0.5)
    return href


def pdf_report(page, tag, vw, vh, shots=None, want_text=None, not_text=None):
    """열린 PDF 뷰 공통 검수 — 텍스트·기하·금지어·A4 fit·넘침."""
    txt = page.evaluate("() => document.getElementById('pdfSheet').innerText")
    svg_txt = " ".join(page.evaluate("() => Array.from(document.querySelectorAll('#pdfSheet svg.plan text.lbl')).map(t => t.textContent.trim())"))
    whole = txt + "\n" + svg_txt
    if want_text:
        miss = [x for x in want_text if x not in whole]
        check(f"{tag} 도면·PDF 문구 포함", not miss, "누락: " + json.dumps(miss, ensure_ascii=False) if miss else "")
    if not_text:
        hit = [x for x in not_text if x in whole]
        check(f"{tag} 없어야 할 문구 없음", not hit, json.dumps(hit, ensure_ascii=False))
    banned = [b for b in BANNED if b in whole]
    check(f"{tag} PDF 뷰 금지어 10종+슬랫 0건", not banned, json.dumps(banned, ensure_ascii=False))

    g = page.evaluate(TEXT_GEOM_JS)
    check(f"{tag} SVG 글자 {g['n'] if g else 0}개 서로 겹침 0", g and len(g["overlaps"]) == 0,
          json.dumps(g["overlaps"][:4], ensure_ascii=False) if g else "svg 없음")
    check(f"{tag} SVG 글자가 도면(viewBox) 밖으로 안 나감", g and len(g["outside"]) == 0,
          json.dumps(g["outside"][:4], ensure_ascii=False) if g else "")
    check(f"{tag} SVG 글자가 치수선에 겹치지 않음", g and len(g["hitDim"]) == 0,
          json.dumps(g["hitDim"][:4], ensure_ascii=False) if g else "")

    f = page.evaluate(SHEET_FIT_JS)
    check(f"{tag} A4 한 장에 들어감(297mm 안, 푸터 잘림 없음)", f["scrollH"] <= f["clientH"] + 1 and f["footBottom"] <= f["sheetBottom"] + 1,
          f"clientH {f['clientH']} scrollH {f['scrollH']} foot {f['footBottom']} sheet {f['sheetBottom']} planH {f['planH']}")
    check(f"{tag} 가로 넘침 0px (문서·PDF 뷰·시트)", f["docOverflow"] == 0 and f["veilOverflow"] <= 0 and f["sheetOverflow"] <= 0,
          json.dumps(f, ensure_ascii=False)[:200])
    check(f"{tag} 범례 줄 넘침 0 · 도면·범례가 카드 안", not f["legendOverflow"] and f["gridBad"] == 0,
          json.dumps(f["legendOverflow"], ensure_ascii=False))

    if shots:
        if shots.get("pdf"): page.screenshot(path=shots["pdf"])
        if shots.get("sheet"): page.locator("#pdfSheet").screenshot(path=shots["sheet"])
        if shots.get("plan"): page.locator(".sh-plan").screenshot(path=shots["plan"])
    return f


def close_pdf(page):
    page.click("#pdf-close")
    time.sleep(0.2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=SHOTS_DEFAULT)
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    os.chdir(ROOT)
    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"
    S = lambda n: os.path.join(args.shots, n)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])

        # ================= A) 기준 A — 1,300×2,000 · 외고 1,750 · 문 폭 600 · 문 좌측 · COB 2구 =================
        ctx, pg, rec = new_page(browser, 1000, 1280)
        href = open_pdf(pg, Q_EP_ID, base)
        bp = bp_params(href)
        pdf_report(pg, "[A 1300×2000]", 1000, 1280, shots={
            "pdf": S("ep_a4_pdf_desktop.png"), "sheet": S("ep_a4_sheet.png"), "plan": S("ep_plan.png")},
            want_text=["외경 1,300", "내경 1,080", "외경 2,000", "내경 1,780", "높이 1,750",
                       "문 폭 600", "여백 480", "여닫이 · 바깥 열림 · 좌경첩", "라인타공",
                       "COB 매립등 2구", "중앙등", "벽판 600 모듈 분할", "mm · 참고 평면도",
                       "실제 제작·시공 치수는 현장 조건에 따라 달라질 수 있습니다.",
                       "문 좌측 · 문 폭 600 · 좌경첩"],
            not_text=["레일등", "시창", "프로젝트창", "도어 700"])
        el = pg.evaluate("""() => {
          const svg = document.querySelector('#pdfSheet svg.plan');
          return {
            wallband: svg.querySelectorAll('.wallband').length, wall: svg.querySelectorAll('path.wall').length,
            joints: svg.querySelectorAll('g.joints line').length, slat: svg.querySelectorAll('g.slat line').length,
            doorPath: svg.querySelectorAll('g.door path').length, doorRect: svg.querySelectorAll('g.door rect').length,
            win: svg.querySelectorAll('g.win').length, cobLine: svg.querySelectorAll('.cob-line').length,
            lights: svg.querySelectorAll('g.lights circle').length, dimGroups: svg.querySelectorAll('g.dim').length,
            vb: svg.getAttribute('viewBox')
          };
        }""")
        check("[A 1300×2000] 벽체 4면 밴드 + 벽판 분할선(≥4)", el["wallband"] == 2 and el["wall"] == 1 and el["joints"] >= 4, json.dumps(el, ensure_ascii=False))
        check("[A 1300×2000] 문(여닫이 호 1 · 문짝/개구부 rect 2) · 시창 없음", el["doorPath"] == 1 and el["doorRect"] == 2 and el["win"] == 0, json.dumps(el, ensure_ascii=False))
        check("[A 1300×2000] 조명 COB 점선 1 · 원형 마커(COB 2 + 중앙등 1)", el["cobLine"] == 1 and el["lights"] == 6, json.dumps(el, ensure_ascii=False))
        check("[A 1300×2000] 라인타공 해치 존재", el["slat"] >= 20, str(el["slat"]))
        check("[A 1300×2000] 도면 링크 dw=600 · da=left · hg=left · lm=cob",
              bp.get("w") == "1300" and bp.get("d") == "2000" and bp.get("h") == "1750" and bp.get("dw") == "600"
              and bp.get("da") == "left" and bp.get("hg") == "left" and bp.get("lm") == "cob",
              json.dumps(bp, ensure_ascii=False))
        check("[A 1300×2000] 도면 링크 나머지 — ds=front gr=single lf=back ws=none sl/fl/bb from=care",
              bp.get("ds") == "front" and bp.get("gr") == "single" and bp.get("lf") == "back" and bp.get("ws") == "none"
              and bp.get("sl") == "내추럴 오크" and bp.get("fl") == "멜로우 오크" and bp.get("bb") == "연베이지"
              and bp.get("from") == "care" and "wc" not in bp and "wn" not in bp and "pj" not in bp,
              json.dumps(bp, ensure_ascii=False))
        check("[A 1300×2000] 콘솔 오류 0 · pageerror 0", not rec["console"] and not rec["pageerror"], str((rec["console"] + rec["pageerror"])[:2]))

        # 모바일 390×844 · 360×800 (같은 케이스)
        close_pdf(pg)
        ctx.close()
        for w, h, nm in [(390, 844, "390"), (360, 800, "360")]:
            ctxm, pgm, recm = new_page(browser, w, h)
            open_pdf(pgm, Q_EP_ID, base)
            pdf_report(pgm, f"[A {nm}]", w, h, shots={"pdf": S(f"ep_mobile_{nm}.png")}, want_text=["외경 1,300", "문 폭 600", "높이 1,750"])
            check(f"[A {nm}] 콘솔 오류 0", not recm["console"] and not recm["pageerror"], str((recm["console"] + recm["pageerror"])[:2]))
            ctxm.close()

        # ================= B) 일반 부스 2,200×2,400 · 시창 + 레일등 ㄷ자 (옵션 결과 ?r=) =================
        ctx2, pg2, rec2 = new_page(browser, 1000, 1280)
        pg2.goto(base + "care-admin.html", wait_until="load")
        pg2.wait_for_selector('[data-kpi="paid"]', timeout=8000)
        time.sleep(0.3)
        code = pg2.evaluate("([c, s]) => window.BEOOption.encodeResult(c, s)", [GEN_CONTRACT, GEN_SEL])
        pg2.evaluate("([id, code]) => localStorage.setItem('beo-care-option-result-v1', JSON.stringify({ [id]: { code, at: '2026-12-27' } }))", [Q_GEN_ID, code])
        pg2.reload(wait_until="load")
        pg2.wait_for_selector('[data-kpi="paid"]', timeout=8000)
        time.sleep(0.3)
        pg2.click('[data-kpi="paid"]'); time.sleep(0.25)
        pg2.click(f'[data-fold="{Q_GEN_ID}"]'); time.sleep(0.35)
        href2 = pg2.locator(f'[data-cid="{Q_GEN_ID}"] a.tlink[href*="blueprint.html"]').first.get_attribute("href") or ""
        bp2 = bp_params(href2)
        pg2.click(f'[data-pdf="{Q_GEN_ID}"]'); time.sleep(0.5)
        pdf_report(pg2, "[B 일반]", 1000, 1280, shots={
            "pdf": S("gen_a4_pdf_desktop.png"), "sheet": S("gen_a4_sheet.png"), "plan": S("gen_plan.png")},
            want_text=["외경 2,200", "내경 1,980", "외경 2,400", "내경 2,180", "높이 2,280",
                       "문 폭 702", "여백 639", "여닫이 · 바깥 열림 · 우경첩", "시창 800×800",
                       "레일등 ㄷ자 · 문 쪽 제외 3면", "중앙등", "라인타공 메이플 · 후면 1면",
                       "문 가운데 · 문 폭 702 · 우경첩"],
            not_text=["COB 매립등", "프로젝트창"])
        el2 = pg2.evaluate("""() => {
          const svg = document.querySelector('#pdfSheet svg.plan');
          const lg = document.querySelector('.sh-legend').innerText;
          return { win: svg.querySelectorAll('g.win rect').length, winTxt: svg.querySelectorAll('g.win').length,
                   cobLine: svg.querySelectorAll('.cob-line').length, lightsPath: svg.querySelectorAll('g.lights path').length,
                   lightsCircle: svg.querySelectorAll('g.lights circle').length, legend: lg };
        }""")
        check("[B 일반] 시창(벽 개구부+유리) 그려짐 · COB 없음", el2["win"] >= 2 and el2["winTxt"] == 1 and el2["cobLine"] == 0, json.dumps({k: el2[k] for k in ("win", "winTxt", "cobLine")}))
        check("[B 일반] 레일등 ㄷ자 경로 1 + 스팟(원형) ≥ 10", el2["lightsPath"] == 1 and el2["lightsCircle"] >= 10, f"path {el2['lightsPath']} circle {el2['lightsCircle']}")
        check("[B 일반] 범례에 시창·레일등 ㄷ자·중앙등", all(x in el2["legend"] for x in ["시창 800×800 · 우측 벽", "레일등 ㄷ자 · 문 쪽 제외 3면", "중앙등 1구"]), el2["legend"].replace("\n", " / ")[:120])
        check("[B 일반] 옵션 결과가 도면 링크에 덮어쓰임 — lm=rail_u · ws=800x800 · wc=1 · wn=right · lf=back · sl=메이플 · bb=화이트",
              bp2.get("lm") == "rail_u" and bp2.get("ws") == "800x800" and bp2.get("wc") == "1" and bp2.get("wn") == "right"
              and bp2.get("lf") == "back" and bp2.get("sl") == "메이플" and bp2.get("bb") == "화이트"
              and bp2.get("w") == "2200" and bp2.get("d") == "2400" and bp2.get("h") == "2280" and bp2.get("dw") == "702"
              and bp2.get("da") == "center" and bp2.get("hg") == "right" and bp2.get("fl") == "멜로우 오크",
              json.dumps(bp2, ensure_ascii=False))
        check("[B 일반] 콘솔 오류 0 · pageerror 0", not rec2["console"] and not rec2["pageerror"], str((rec2["console"] + rec2["pageerror"])[:2]))
        close_pdf(pg2)
        ctx2.close()
        for w, h, nm in [(390, 844, "390"), (360, 800, "360")]:
            ctxm, pgm, recm = new_page(browser, w, h)
            pgm.goto(base + "care-admin.html", wait_until="load")
            pgm.wait_for_selector('[data-kpi="paid"]', timeout=8000); time.sleep(0.3)
            pgm.evaluate("([id, code]) => localStorage.setItem('beo-care-option-result-v1', JSON.stringify({ [id]: { code, at: '2026-12-27' } }))", [Q_GEN_ID, code])
            pgm.reload(wait_until="load")
            pgm.wait_for_selector('[data-kpi="paid"]', timeout=8000); time.sleep(0.3)
            pgm.click('[data-kpi="paid"]'); time.sleep(0.25)
            pgm.click(f'[data-fold="{Q_GEN_ID}"]'); time.sleep(0.3)
            pgm.click(f'[data-pdf="{Q_GEN_ID}"]'); time.sleep(0.5)
            pdf_report(pgm, f"[B 일반 {nm}]", w, h, shots={"pdf": S(f"gen_mobile_{nm}.png")}, want_text=["외경 2,200", "레일등 ㄷ자", "시창 800×800"])
            check(f"[B 일반 {nm}] 콘솔 오류 0", not recm["console"] and not recm["pageerror"], str((recm["console"] + recm["pageerror"])[:2]))
            ctxm.close()

        # ================= C) 짧은 변 2,000 미만 → cob 기본 · 기본값 명시 =================
        ctx3, pg3, rec3 = new_page(browser, 1000, 1280)
        href3 = open_pdf(pg3, Q_SHORT_ID, base)
        bp3 = bp_params(href3)
        check("[C 짧은 변] SIM_SPEC rail_u → 도면·링크는 cob 기본 (lm=cob)",
              bp3.get("lm") == "cob", json.dumps(bp3, ensure_ascii=False))
        check("[C 짧은 변] 문 위치·경첩·문 폭·높이 기본값을 링크에 명시(da=center hg=right dw=702 h=2280)",
              bp3.get("da") == "center" and bp3.get("hg") == "right" and bp3.get("dw") == "702" and bp3.get("h") == "2280",
              json.dumps(bp3, ensure_ascii=False))
        pdf_report(pg3, "[C 짧은 변]", 1000, 1280, shots={"plan": S("short_plan.png")},
                   want_text=["COB 매립등 2구", "문 가운데 · 문 폭 702 · 우경첩", "높이 2,280"],
                   not_text=["레일등", "시창", "프로젝트창"])
        short_txts = pg3.evaluate("() => Array.from(document.querySelectorAll('#pdfSheet svg.plan text.lbl')).map(t => t.textContent.trim())")
        check("[C 짧은 변] 좌우 여백 189씩(좁은 칸이라 숫자만) · 문 폭 702", short_txts.count("189") == 2 and "문 폭 702" in short_txts, json.dumps(short_txts, ensure_ascii=False))
        check("[C 짧은 변] 콘솔 오류 0", not rec3["console"] and not rec3["pageerror"], str((rec3["console"] + rec3["pageerror"])[:2]))
        ctx3.close()

        # ================= D) 프로젝트창 + 레일등 + 시창 1,200×800 후면 + 라인타공 좌측 =================
        ctx4, pg4, rec4 = new_page(browser, 1000, 1280)
        href4 = open_pdf(pg4, Q_PJ_ID, base)
        bp4 = bp_params(href4)
        pdf_report(pg4, "[D 프로젝트창]", 1000, 1280, shots={"plan": S("pj_plan.png"), "sheet": S("pj_a4_sheet.png")},
                   want_text=["외경 2,400", "내경 2,180", "외경 3,000", "내경 2,780", "높이 2,280",
                              "시창 1,200×800", "프로젝트창", "천장 프로젝트창 600×600",
                              "라인타공 미디엄 월넛 · 좌측 1면", "레일등", "여닫이 · 바깥 열림 · 우경첩"],
                   not_text=["COB 매립등"])
        check("[D 프로젝트창] 도면 링크 — pj=in600 · lm=rail · ws=1200x800 · wc=1 · wn=back · lf=left · da=right",
              bp4.get("pj") == "in600" and bp4.get("lm") == "rail" and bp4.get("ws") == "1200x800" and bp4.get("wc") == "1"
              and bp4.get("wn") == "back" and bp4.get("lf") == "left" and bp4.get("da") == "right" and bp4.get("hg") == "right"
              and bp4.get("sl") == "미디엄 월넛" and bp4.get("w") == "2400" and bp4.get("d") == "3000",
              json.dumps(bp4, ensure_ascii=False))
        check("[D 프로젝트창] 콘솔 오류 0", not rec4["console"] and not rec4["pageerror"], str((rec4["console"] + rec4["pageerror"])[:2]))
        ctx4.close()

        # ================= E) 옵션 계약 문 위치(dp) 덮어쓰기 (병렬 PR 포맷) =================
        ctx5, pg5, rec5 = new_page(browser, 1000, 1280, init_js=DP_PATCH_JS)
        pg5.goto(base + "care-admin.html", wait_until="load")
        pg5.wait_for_selector('[data-kpi="paid"]', timeout=8000); time.sleep(0.3)
        pg5.evaluate("([id, code]) => localStorage.setItem('beo-care-option-result-v1', JSON.stringify({ [id]: { code, at: '2026-12-27' } }))", [Q_GEN_ID, code])
        pg5.reload(wait_until="load")
        pg5.wait_for_selector('[data-kpi="paid"]', timeout=8000); time.sleep(0.3)
        pg5.click('[data-kpi="paid"]'); time.sleep(0.25)
        pg5.click(f'[data-fold="{Q_GEN_ID}"]'); time.sleep(0.35)
        href5 = pg5.locator(f'[data-cid="{Q_GEN_ID}"] a.tlink[href*="blueprint.html"]').first.get_attribute("href") or ""
        bp5 = bp_params(href5)
        pg5.click(f'[data-pdf="{Q_GEN_ID}"]'); time.sleep(0.5)
        pdf_report(pg5, "[E dp]", 1000, 1280, shots={"plan": S("dp_plan.png")},
                   want_text=["문 우측 · 문 폭 702 · 우경첩", "여백 1,278", "여닫이 · 바깥 열림 · 우경첩"],
                   not_text=["문 가운데"])
        check("[E dp] 옵션 계약 문 위치(dp=right)가 SIM_SPEC(door=center)을 덮어씀 — da=right · hg=right",
              bp5.get("da") == "right" and bp5.get("hg") == "right", json.dumps(bp5, ensure_ascii=False))
        check("[E dp] 콘솔 오류 0", not rec5["console"] and not rec5["pageerror"], str((rec5["console"] + rec5["pageerror"])[:2]))
        ctx5.close()

        browser.close()
    srv.shutdown()

    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
        sys.exit(1)


if __name__ == "__main__":
    main()

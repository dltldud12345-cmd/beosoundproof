#!/usr/bin/env python3
"""care-beta — 3D 기본 메인 · 2D 보조 탭 · iOS sticky 3D 튕김 수정 · 문 좌우 구석 벽 딱 붙임
(2026-12-28 대표 승인 #54279 · #54322 · #54333 · #54355)

verify-care-allinone-20261227.py 의 모의 Supabase/서버를 그대로 재사용한다(실제 DB 쓰기 0 · 가명 고객A).

  S) 정적 검사 — CSS(iOS touch-lock overflow 제거 · 모바일 스테이지 clamp 220~270 · 탭 필 위치) · JS(기본 3D · doorX0Of) · ?v= bump · copy-guard --strict 0건
  A) 390×844 기본 진입 — 3D 미리보기 활성(첫 화면) · [3D 미리보기]|[2D 도면] 탭 순서 · iframe 자동 로드 · is-ready 후 3D · sticky top=58 · 스테이지 270px
  B) 빈 화면 0초 — iframe 지연 2.5초: 2D SVG 포스터 + 하단 로딩 칩 → is-ready 후 3D 페이드인
  C) 2D 도면 보조 탭 — 전환 시 치수·문 위치 칩 정상 · 3D 복귀 재로드 0회(같은 iframe)
  D) iOS sticky 3D 튕김 — aipv-touch-lock 토글에도 overflow hidden 0 · CDP 터치 드래그 중/후 scrollY 변화 0px · .aipvcard top 변화 0px · 3D 회전 정상 · iframe touchstart/touchmove preventDefault
  E) 전체 화면(.is-full) — fixed inset 0 + aipv-full-lock overflow hidden 정상 · 닫으면 sticky 복귀
  F) 기본 진입 스크롤 보호 — is-live 전 스테이지 위 스와이프는 페이지 스크롤(3D에 갇히지 않음) · 탭/토글 후에만 is-live
  G) 기존 회귀 — 01/02/03 트림 · 03 시그니처 +120,000원 즉시 · 내경 −217mm(약 1,533mm) · 4000K 배지 여백 · 가로 넘침 0 · 오류 0
  H) 3D 타임아웃(15초) 안전망 — 2D 포스터 유지 + 안내 카드 + 한 번에 2D 도면 전환
  I) 360×780 — 스테이지 ~250px · 하단 옵션 카드 2줄 이상 노출 · 탭 라벨 맞춤 · 넘침 0
  J) 1440×900 — 데스크톱 3D 기본 · 4:3 비율 · 2컬럼 sticky · 2D 전환/복귀 재로드 0 · 스크린샷
  K) 문 좌우 구석 딱 붙임 — 좌/우 구석 문 개구부 가장자리 = 옆벽 안쪽 면(틈 0) · 안쪽에서 봤을 때 한쪽만 마감 · 가운데 문 대칭 유지 · 문틀이 옆벽/외곽을 뚫지 않음 · configurator.html/beta 공통 · 스크린샷 door-corner-inside-390.png

사용:
    python3 scripts/verify-care-3dmain-fix-20261228.py --shots /workspace/shots/care-3dmain-fix-20261228
"""
import argparse
import base64
import functools
import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if os.path.isdir("/workspace/.libs/lib/x86_64-linux-gnu"):
    os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/usr/lib/x86_64-linux-gnu:/workspace/.libs/lib/x86_64-linux-gnu"
_spec = importlib.util.spec_from_file_location("allin_verify", os.path.join(HERE, "verify-care-allinone-20261227.py"))
ALLIN = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ALLIN)

from playwright.sync_api import sync_playwright  # noqa: E402

PORT = int(os.environ.get("BEO_CARE_3DMAIN_PORT", "8921"))
SHOTS_DEFAULT = "/workspace/shots/care-3dmain-fix-20261228"
PASS, FAIL = [], []
CASE = {"id": "20261228-ATLR01", "n": "고객A", "g": "single", "w": 1300, "d": 2000, "h": 1750, "dw": 600,
        "ds": "front", "da": "left", "hg": "right", "df": 1,
        "amt": 3200000, "dp": 1600000, "bl": 1600000, "dep": 1, "dd": "2026-12-27", "m": "",
        "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}}
HEADER_H = 58
STUCK_TOL = 1.5

BADGE_JS = r"""
() => {
  const btn = document.querySelector('#aiMoodSection .altemp[aria-pressed="true"]');
  const ck = btn && btn.querySelector('.aopt-ck'), b = btn && btn.querySelector('b');
  if (!ck || !b) return null;
  const rng = document.createRange(); rng.selectNodeContents(b);
  const tr = rng.getBoundingClientRect(), cr = ck.getBoundingClientRect(), br = b.getBoundingClientRect();
  const overlap = tr.right > cr.left + 0.5 && br.left < cr.right - 0.5 && tr.bottom > cr.top + 0.5 && tr.top < cr.bottom - 0.5;
  return { v: btn.getAttribute('data-v'), text: b.textContent, display: getComputedStyle(ck).display, overlap: overlap,
           textRight: Math.round(tr.right * 10) / 10, ckLeft: Math.round(cr.left * 10) / 10,
           textBottom: Math.round(tr.bottom * 10) / 10, ckTop: Math.round(cr.top * 10) / 10, ckBottom: Math.round(cr.bottom * 10) / 10,
           cardBottom: Math.round(btn.getBoundingClientRect().bottom * 10) / 10 };
}
"""


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print("PASS  " + name + ("  — " + str(detail) if detail else ""))
    else:
        FAIL.append(name)
        print("FAIL  " + name + ("  — " + str(detail) if detail else ""))


def b64u(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def contract_code(**kw):
    c = {"v": 1, "t": "c"}
    c.update(CASE)
    c.update(kw)
    return b64u(c)


def auto_scroll(pg):
    pg.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; }")


def scroll_to_mood(pg, offset=150, wait_top=True):
    """옵션 섹션(STEP 01)으로 이동 — care-beta 첫 화면 맨 위 고정 타이머(0·120·420·900ms)가 끝난 뒤."""
    time.sleep(1.1)
    sy = 0
    for _ in range(12):
        pg.evaluate("""(off) => { const el = document.getElementById('aiMoodSection'); if (!el) return;
            const y = el.getBoundingClientRect().top + scrollY - off; window.scrollTo(0, y); }""", offset)
        time.sleep(0.35)
        sy = pg.evaluate("() => Math.round(window.scrollY)")
        if sy > 300:
            break
    if wait_top:
        time.sleep(0.25)
    return sy


def wait_ready(pg, timeout=45):
    ok, dt = ALLIN.wait_until(lambda: pg.evaluate("() => document.getElementById('aiPv3d').classList.contains('is-ready')"), timeout)
    return ok, dt


def pv_state(pg):
    return pg.evaluate("""() => {
        const pv = document.getElementById('aiPv'), ai = document.querySelector('.ai');
        const r = pv.getBoundingClientRect(), cs = getComputedStyle(pv);
        const seg = document.getElementById('aiPvSeg');
        const bs = Array.from(seg.querySelectorAll('.aipv-segb'));
        const stage = document.getElementById('aiPvStage').getBoundingClientRect();
        const box = document.getElementById('aiPv3d'), ifr = box.querySelector('iframe');
        return { top: r.top, h: r.height, pos: cs.position, stuck: ai.classList.contains('is-stuck'),
                 mode: seg.getAttribute('data-mode'), labels: bs.map(b => b.innerText.trim()),
                 pressed: bs.map(b => b.getAttribute('aria-pressed')),
                 scrollY: Math.round(window.scrollY), vh: innerHeight, vw: innerWidth,
                 stageH: Math.round(stage.height), stageW: Math.round(stage.width),
                 toggleHidden: document.getElementById('aiPvToggle').hidden,
                 d2hidden: document.getElementById('aiPv2d').hidden, d3hidden: box.hidden,
                 d2aria: document.getElementById('aiPv2d').getAttribute('aria-hidden'),
                 ready: box.classList.contains('is-ready'), live: box.classList.contains('is-live'),
                 full: box.classList.contains('is-full'),
                 iframePE: ifr ? getComputedStyle(ifr).pointerEvents : null,
                 iframeOp: ifr ? getComputedStyle(ifr).opacity : null,
                 gateDisp: getComputedStyle(document.getElementById('aiPvGate')).display,
                 loadCls: document.getElementById('aiPv3dLoad').className,
                 docH: document.documentElement.scrollHeight,
                 overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth };
    }""")


def bar(pg):
    return pg.evaluate("""() => ({
        l1: document.getElementById('aiBarL1').innerText.replace(/\\s+/g, ' ').trim(),
        l2: document.getElementById('aiBarL2').innerText.replace(/\\s+/g, ' ').trim(),
        combo: document.getElementById('aiBarCombo').innerText.replace(/\\s+/g, ' ').trim() })""")


def safe_tap_card(pg, sel, wait=0.35):
    """sticky 3D 카드에 가리지 않게 요소를 화면 중앙으로 스크롤 후 클릭"""
    pg.evaluate("""(s) => {
        const e = document.querySelector(s); if (!e) return;
        const r = e.getBoundingClientRect(), vh = innerHeight;
        const topSafe = innerWidth < 1024 ? Math.min(vh * 0.72, 520) : 120;
        const botSafe = vh - 130;
        const cy = (r.top + r.bottom) / 2;
        if (cy < topSafe || cy > botSafe) window.scrollBy(0, cy - (topSafe + botSafe) / 2);
    }""", sel)
    time.sleep(0.2)
    pg.locator(sel).click()
    time.sleep(wait)


def new_touch_page(browser, vw, vh):
    rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              has_touch=True, is_mobile=True, timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.add_init_script(ALLIN.INIT_JS)
    pg = ctx.new_page()
    pg.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    pg.route("**/*", ALLIN.make_route(rec))
    return ctx, pg, rec


def static_checks():
    css = open(os.path.join(ROOT, "assets/care-allin.css"), encoding="utf-8").read()
    js = open(os.path.join(ROOT, "assets/care-allin.js"), encoding="utf-8").read()
    cfg = open(os.path.join(ROOT, "assets/configurator-beta.js"), encoding="utf-8").read()
    care = open(os.path.join(ROOT, "care-beta.html"), encoding="utf-8").read()
    cbeta = open(os.path.join(ROOT, "configurator-beta.html"), encoding="utf-8").read()
    cmain = open(os.path.join(ROOT, "configurator.html"), encoding="utf-8").read()

    lock_rule = re.search(r"html\.aipv-touch-lock[^{]*\{([^}]*)\}", css)
    check("S1 CSS html.aipv-touch-lock — overflow:hidden 제거(작은 sticky 3D 에서 html/body overflow 를 건드리지 않음)",
          bool(lock_rule) and "overflow" not in lock_rule.group(1) and "touch-action:none" in lock_rule.group(1)
          and "overscroll-behavior:none" in lock_rule.group(1),
          lock_rule.group(0).replace("\n", " ")[:160] if lock_rule else "rule 없음")
    full_rule = re.search(r"html\.aipv-full-lock[^{]*\{([^}]*)\}", css)
    check("S2 CSS 전체 화면 aipv-full-lock — overflow:hidden 유지(.is-full 전용)",
          bool(full_rule) and "overflow:hidden !important" in full_rule.group(1),
          full_rule.group(0)[:120] if full_rule else "rule 없음")
    check("S3 CSS 모바일 스테이지 확대 — clamp(220px, 32vh, 270px) (기존 clamp(150px, 22vh, 210px) 제거)",
          "height:clamp(220px, 32vh, 270px)" in css and "clamp(150px, 22vh, 210px)" not in css)
    check("S4 CSS 탭 필 — 기본 3D(첫 칸) 활성, 2D 선택 시 translateX(100%) · 모바일 탭 폭 188px(라벨 「3D 미리보기」·「2D 도면」)",
          "[data-mode=\"2d\"]::before{ transform:translateX(100%) }" in css
          and "[data-mode=\"3d\"]::before" not in css
          and "flex:0 0 188px; width:188px" in css)
    check("S5 JS 기본 모드 3d · 탭 순서 3D→2D · 포스터 2D 상시 유지 · ensurePv3d 자동 호출 · 버전 20261228g",
          "var pv = { mode: '3d'" in js
          and "data-pv=\"3d\" aria-pressed=\"true\"" in js
          and js.index('data-pv="3d"') < js.index('data-pv="2d"')
          and "d2.hidden = false;" in js
          and "if (pv.mode === '3d'){ ensurePv3d(); pvPostApply(); }" in js
          and "version: '20261228g'" in js)
    check("S6 JS pv3dSlow(15초 타임아웃·오류) — 2D 포스터 + 안내 카드 + 「2D 도면으로 보기」 한 번에 전환",
          "ld.classList.add('is-err')" in js and "2D 도면으로 보기" in js and "setTimeout(pv3dSlow, 15000)" in js)
    m = re.search(r"function doorX0Of\(\)\{([^}]*)\}", cfg)
    body = m.group(1) if m else ""
    check("S7 JS doorX0Of — W(내경) 에서 옆벽 두께 T 를 중복 차감 제거: left W/2 - dw · right -W/2 · center -dw/2",
          "return  W/2 - dw;" in body and "return -W/2;" in body and "return -dw/2;" in body
          and "T - 0.02" not in body and "T + 0.02" not in body,
          body.strip().replace("\n", " ")[:150])
    check("S8 ?v= bump — care-beta care-allin.css/js 20261228g · configurator-beta.js 20261228i (beta·정식 둘 다)",
          "assets/care-allin.css?v=20261228g" in care and "assets/care-allin.js?v=20261228g" in care
          and "assets/configurator-beta.js?v=20261228i" in cbeta
          and "assets/configurator-beta.js?v=20261228i" in cmain
          and "assets/configurator-beta.js?v=20261228h" not in cbeta
          and "assets/configurator-beta.js?v=20261228h" not in cmain)
    check("S9 configurator-beta.html · configurator.html 임베드 터치 핸들러 — !embed 조기 반환 · touchstart/touchmove passive:false preventDefault",
          cbeta.count("if (e.cancelable) e.preventDefault();") >= 2 and cmain.count("if (e.cancelable) e.preventDefault();") >= 2
          and "function initEmbedTouch(){\n    if (!embed) return;" in cbeta
          and "function initEmbedTouch(){\n    if (!embed) return;" in cmain)
    r = subprocess.run([sys.executable, os.path.join(HERE, "check-copy-guard.py"), "--strict"],
                       cwd=ROOT, capture_output=True, text=True)
    check("S10 copy-guard --strict — 검출 0건 · exit 0", r.returncode == 0 and "검출 0건" in r.stdout,
          (r.stdout.strip().splitlines() or [""])[-1][:120] if r.stdout else r.stderr[:120])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=SHOTS_DEFAULT)
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    os.chdir(ROOT)

    def shot(n):
        return os.path.join(args.shots, n)

    static_checks()

    handler = functools.partial(ALLIN.Quiet, directory=ROOT)
    httpd = ALLIN.Server(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"
    code = contract_code()
    url = base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + code + "&p4=" + ALLIN.CASE_P4

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        try:
            # ================= A) 390×844 기본 진입 = 3D 메인 =================
            ctx, pg, rec = ALLIN.new_page(browser, 390, 844)
            pg.goto(url, wait_until="load")
            pg.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            pg.wait_for_selector("#aiPv3d iframe", timeout=6000)
            auto_scroll(pg)
            ok_ready, _ = wait_ready(pg, 60)
            time.sleep(0.6)
            scroll_to_mood(pg)
            time.sleep(0.4)
            s = pv_state(pg)
            check("A1[390] 기본 진입 — 3D 미리보기 활성(첫 칸) | 2D 도면(보조) 탭 순서 · iframe 자동 로드 · is-ready · 링크 열자마자 3D 표시",
                  s["mode"] == "3d" and s["labels"] == ["3D 미리보기", "2D 도면"] and s["pressed"] == ["true", "false"]
                  and s["d3hidden"] is False and s["d2hidden"] is False and s["d2aria"] == "true"
                  and ok_ready and s["ready"] and s["iframeOp"] == "1" and "off" in s["loadCls"]
                  and s["docH"] > 0, json.dumps({k: s[k] for k in ("mode", "labels", "pressed", "ready", "stageH", "stageW", "top", "h", "iframeOp")}, ensure_ascii=False))
            check("A2[390] 모바일 sticky 3D 카드 — top=58 고정 · 스테이지 높이 270px(390×844 · 32vh) · 스크롤 보호(기본 is-live 아님 · iframe pointer-events none · 토글 「↕ 페이지 스크롤」 활성)",
                  abs(s["top"] - HEADER_H) <= STUCK_TOL and s["stuck"] and s["stageH"] == 270 and 330 <= s["stageW"] <= 340
                  and s["live"] is False and s["full"] is False and s["iframePE"] == "none"
                  and s["toggleHidden"] is False and s["gateDisp"] == "flex" and s["overflow"] == 0,
                  json.dumps({k: s[k] for k in ("top", "stuck", "stageH", "stageW", "live", "iframePE", "gateDisp", "overflow")}, ensure_ascii=False))
            tgp = pg.evaluate("() => Array.from(document.querySelectorAll('#aiPvToggle .aipv-tgbtn')).map(b => [b.innerText.trim(), b.getAttribute('aria-pressed')])")
            check("A3[390] 3D 카드 하단 토글 「↕ 페이지 스크롤(활성) / ⟳ 3D 조작」 — 탭 후 조작 원칙 유지",
                  tgp == [["↕ 페이지 스크롤", "true"], ["⟳ 3D 조작", "false"]], json.dumps(tgp, ensure_ascii=False))
            pg.screenshot(path=shot("default-3d-390.png"))

            # ================= C) 2D 보조 탭 전환 · 3D 복귀 재로드 0 =================
            pg.locator('#aiPvSeg [data-pv="2d"]').click(); time.sleep(0.45)
            s2d = pv_state(pg)
            c2d = pg.evaluate("""() => ({
                svg: !!document.getElementById('aiPreviewSvg'),
                svgSize: (() => { const r = document.getElementById('aiPreviewSvg').getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; })(),
                chips: document.getElementById('aiPvChips').innerText.replace(/\\s+/g, ' ').trim(),
                svgAria: document.getElementById('aiPv2d').getAttribute('aria-hidden') })""")
            check("C1[390] 2D 도면 탭 — 2D SVG 정상 표시(치수·문 위치 칩 그대로: 문 정면 · 좌측 구석 · 우경첩 · 주백색 4000K) · 3D 레이어 숨김 · 토글 숨김",
                  s2d["mode"] == "2d" and s2d["pressed"] == ["false", "true"] and s2d["d3hidden"] is True
                  and s2d["d2hidden"] is False and s2d["d2aria"] in (None, "false")
                  and c2d["svg"] and c2d["svgSize"][0] >= 300 and c2d["svgSize"][1] >= 230
                  and "문 정면 · 좌측 구석 · 우경첩" in c2d["chips"] and "주백색 4000K" in c2d["chips"]
                  and s2d["toggleHidden"] is True and abs(s2d["stageH"] - 270) <= 1,
                  json.dumps({"pv": {k: s2d[k] for k in ("mode", "pressed", "d3hidden", "d2hidden", "d2aria", "toggleHidden", "stageH")}, "svg": c2d["svgSize"],
                              "chips": c2d["chips"][:80]}, ensure_ascii=False))
            pg.screenshot(path=shot("tab-2d-390.png"))

            fr = pg.frame(url=lambda u: "configurator-beta.html" in u)
            fr.evaluate("() => { window.__keep3d = 'keep-' + Date.now(); }")
            keep = fr.evaluate("() => window.__keep3d")
            pg.locator('#aiPvSeg [data-pv="3d"]').click(); time.sleep(0.4)
            s3d = pv_state(pg)
            fr2 = pg.frame(url=lambda u: "configurator-beta.html" in u)
            keep2 = fr2.evaluate("() => window.__keep3d") if fr2 else None
            nframes = len(pg.query_selector_all("#aiPv3d iframe"))
            check("C2[390] 3D 미리보기 복귀 — 재로드 0회(같은 iframe 인스턴스 유지 · is-ready 그대로) · 게이트 다시 표시",
                  s3d["mode"] == "3d" and s3d["pressed"] == ["true", "false"] and s3d["d3hidden"] is False
                  and s3d["ready"] is True and keep2 == keep and nframes == 1 and s3d["gateDisp"] == "flex"
                  and s3d["iframePE"] == "none" and s3d["live"] is False,
                  json.dumps({"mode": s3d["mode"], "ready": s3d["ready"], "sameFrame": keep2 == keep, "iframes": nframes}, ensure_ascii=False))
            check("C3[390] 가로 넘침 0 · 콘솔/페이지 오류 0",
                  ALLIN.overflow(pg) == 0 and not rec["console"] and not rec["pageerror"],
                  f"ov={ALLIN.overflow(pg)} {rec['console'][:2] + rec['pageerror'][:2]}")
            ctx.close()

            # ================= B) 빈 화면 0초 — 포스터 + 로딩 칩 → 3D 페이드인 =================
            recB = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
            ctxB = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                       timezone_id="Asia/Seoul", locale="ko-KR")
            pgB = ctxB.new_page()
            pgB.on("console", lambda m: recB["console"].append(m.text[:300]) if m.type == "error" else None)
            pgB.on("pageerror", lambda e: recB["pageerror"].append(str(e)[:300]))
            base_route = ALLIN.make_route(recB)

            def delayed(route, request):
                if "configurator-beta.html" in request.url:
                    time.sleep(4.0)
                base_route(route, request)

            pgB.route("**/*", delayed)
            pgB.goto(url, wait_until="domcontentloaded")
            pgB.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            scroll_to_mood(pgB)
            time.sleep(0.3)
            early = pgB.evaluate("""() => { const q = s => document.querySelector(s);
                const d2 = q('#aiPv2d'), d3 = q('#aiPv3d'), ld = q('#aiPv3dLoad'), ifr = q('#aiPv3d iframe');
                const lr = ld.getBoundingClientRect(), sr = d3.getBoundingClientRect(); const sv = q('#aiPreviewSvg');
                return { ready: d3.classList.contains('is-ready'), d2hidden: d2.hidden, d2aria: d2.getAttribute('aria-hidden'),
                         svg: !!sv, loadCls: ld.className, loadText: ld.innerText.replace(/\\s+/g, ' ').trim(),
                         loadH: Math.round(lr.height), stageH: Math.round(sr.height), loadInsideStage: lr.top >= sr.top && lr.bottom <= sr.bottom + 1,
                         bg3: getComputedStyle(d3).backgroundColor, iframeOp: ifr ? getComputedStyle(ifr).opacity : null }; }""")
            check("B1[390] 3D 준비 전(4초 지연) — 빈 화면 대신 2D SVG 포스터 그대로 노출 · 로딩은 하단 반투명 칩(높이 ≤ 44px · 스테이지 안) · 3D 배경 투명 · iframe opacity 0",
                  early["ready"] is False and early["d2hidden"] is False and early["svg"] and early["d2aria"] == "true"
                  and early["loadCls"] == "aipv-load" and "전용 3D 설계도를 불러오는 중" in early["loadText"]
                  and early["loadH"] <= 44 and early["loadInsideStage"] and 267 <= early["stageH"] <= 270
                  and early["bg3"] in ("rgba(0, 0, 0, 0)", "transparent") and early["iframeOp"] == "0",
                  json.dumps(early, ensure_ascii=False))
            pgB.screenshot(path=shot("poster-loading-390.png"))
            okB, _ = wait_ready(pgB, 15)
            time.sleep(0.65)
            late = pgB.evaluate("""() => { const q = s => document.querySelector(s); const d3 = q('#aiPv3d'), ifr = q('#aiPv3d iframe');
                return { ready: d3.classList.contains('is-ready'), loadCls: q('#aiPv3dLoad').className, bg3: getComputedStyle(d3).backgroundColor,
                         iframeOp: ifr ? getComputedStyle(ifr).opacity : null, iframePE: ifr ? getComputedStyle(ifr).pointerEvents : null,
                         d2aria: q('#aiPv2d').getAttribute('aria-hidden'), gateDisp: getComputedStyle(q('#aiPvGate')).display }; }""")
            check("B2[390] beo:3d-ready 후 — iframe opacity 0→1 페이드인 · 로딩 칩 off · 3D 배경 #1E2427 · 게이트 표시 · 오류 0",
                  okB and late["ready"] and "off" in late["loadCls"] and late["bg3"] == "rgb(30, 36, 39)"
                  and late["iframeOp"] == "1" and late["gateDisp"] == "flex" and not recB["console"] and not recB["pageerror"],
                  json.dumps(late, ensure_ascii=False))
            ctxB.close()

            # ================= H) 15초 타임아웃 안전망 =================
            recH = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
            ctxH = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                       timezone_id="Asia/Seoul", locale="ko-KR")
            pgH = ctxH.new_page()
            pgH.on("console", lambda m: recH["console"].append(m.text[:300]) if m.type == "error" else None)
            pgH.on("pageerror", lambda e: recH["pageerror"].append(str(e)[:300]))
            base_routeH = ALLIN.make_route(recH)

            def stalled(route, request):
                if "configurator-beta.html" in request.url:
                    route.fulfill(status=200, content_type="text/html; charset=utf-8",
                                  body="<!doctype html><html><body><h1>WebGL unavailable</h1></body></html>")
                    return
                base_routeH(route, request)

            pgH.route("**/*", stalled)
            pgH.goto(url, wait_until="domcontentloaded")
            pgH.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            scroll_to_mood(pgH)
            okH, dtH = ALLIN.wait_until(lambda: pgH.evaluate("() => document.getElementById('aiPv3dLoad').classList.contains('is-err')"), 22, step=0.5)
            errst = pgH.evaluate("""() => { const q = s => document.querySelector(s); const ld = q('#aiPv3dLoad'); const btn = ld.querySelector('.aipv-back');
                return { cls: ld.className, text: ld.innerText.replace(/\\s+/g, ' ').trim(), btn: btn ? btn.innerText.trim() : null,
                         d2hidden: q('#aiPv2d').hidden, svg: !!q('#aiPreviewSvg'), ready: q('#aiPv3d').classList.contains('is-ready') }; }""")
            pgH.screenshot(path=shot("timeout-fallback-390.png"))
            pgH.locator("#aiPv3dLoad .aipv-back").click(); time.sleep(0.4)
            fb = pgH.evaluate("""() => { const q = s => document.querySelector(s); return {
                mode: q('#aiPvSeg').getAttribute('data-mode'), d3hidden: q('#aiPv3d').hidden, d2hidden: q('#aiPv2d').hidden,
                svg: !!q('#aiPreviewSvg'), pressed: Array.from(q('#aiPvSeg').querySelectorAll('.aipv-segb')).map(b => b.getAttribute('aria-pressed')) }; }""")
            check("H1[390] 3D 15초 타임아웃 — 2D 포스터 위 안내 카드 「3D 미리보기를 불러오지 못했습니다 · 2D 도면으로 보기」 · 한 번에 2D 도면 전환 · 오류 0",
                  okH and "is-err" in errst["cls"] and "3D 미리보기를 불러오지 못했습니다" in errst["text"]
                  and errst["btn"] == "2D 도면으로 보기" and errst["svg"] and not errst["ready"]
                  and fb["mode"] == "2d" and fb["d3hidden"] is True and fb["d2hidden"] is False and fb["svg"]
                  and fb["pressed"] == ["false", "true"] and not recH["console"] and not recH["pageerror"],
                  f"timeout={round(dtH + 1.5, 1)}s " + json.dumps({"err": errst["text"][:60], "fb": fb}, ensure_ascii=False))
            ctxH.close()

            # ================= D·E·F·G) iOS sticky 3D 튕김 + 전체 화면 + 스크롤 보호 + 회귀 =================
            ctxT, pgT, recT = new_touch_page(browser, 390, 844)
            pgT.goto(url, wait_until="domcontentloaded")
            pgT.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            auto_scroll(pgT)
            scroll_to_mood(pgT)
            okT, _ = wait_ready(pgT, 45)
            time.sleep(0.5)
            t0 = pv_state(pgT)
            cdp = ctxT.new_cdp_session(pgT)
            # D0) aipv-touch-lock 클래스만 토글 — overflow/스크롤 위치/카드 top 변화 0
            lock0 = pgT.evaluate("""() => { const pv = document.getElementById('aiPv');
                document.documentElement.classList.add('aipv-touch-lock');
                return { scrollY: Math.round(scrollY), top: +pv.getBoundingClientRect().top.toFixed(2), docH: document.documentElement.scrollHeight,
                         htmlOy: getComputedStyle(document.documentElement).overflowY, bodyOy: getComputedStyle(document.body).overflowY,
                         bodyInline: document.body.style.overflow }; }""")
            time.sleep(0.15)
            lock1 = pgT.evaluate("""() => { const pv = document.getElementById('aiPv');
                document.documentElement.classList.remove('aipv-touch-lock');
                return { scrollY: Math.round(scrollY), top: +pv.getBoundingClientRect().top.toFixed(2), docH: document.documentElement.scrollHeight,
                         htmlOy: getComputedStyle(document.documentElement).overflowY, bodyOy: getComputedStyle(document.body).overflowY,
                         bodyInline: document.body.style.overflow }; }""")
            check("D0[390] aipv-touch-lock 토글 — html/body overflow hidden 0(htmlOy·bodyOy not hidden · body inline overflow 공백) · scrollY 변화 0px · .aipvcard top 변화 0px · 문서 높이 불변",
                  okT and lock0["htmlOy"] != "hidden" and lock0["bodyOy"] != "hidden" and lock0["bodyInline"] == ""
                  and lock1["htmlOy"] != "hidden" and lock1["bodyOy"] != "hidden"
                  and lock0["scrollY"] == t0["scrollY"] == lock1["scrollY"]
                  and abs(lock0["top"] - t0["top"]) <= 0.01 and abs(lock1["top"] - t0["top"]) <= 0.01
                  and lock0["docH"] == t0["docH"] == lock1["docH"],
                  json.dumps({"before": [t0["scrollY"], round(t0["top"], 2), t0["docH"]], "lock": lock0, "unlock": lock1}, ensure_ascii=False))

            # D1) 「⟳ 3D 조작」 탭 → is-live → CDP 터치 드래그
            pgT.locator('#aiPvToggle [data-pvact="live"]').click(); time.sleep(0.3)
            live0 = pv_state(pgT)
            frT = pgT.frame(url=lambda u: "configurator-beta.html" in u)
            frT.evaluate("""() => { window.__tm = []; window.__ts = [];
                document.addEventListener('touchmove', e => window.__tm.push(e.defaultPrevented), { passive: true });
                document.addEventListener('touchstart', e => window.__ts.push(e.defaultPrevented), { passive: true }); }""")
            cam0 = frT.evaluate("() => ({ theta: +window.__beo.cam.theta.toFixed(4), phi: +window.__beo.cam.phi.toFixed(4), r: +window.__beo.cam.r.toFixed(4) })")
            st = pgT.evaluate("() => document.getElementById('aiPvStage').getBoundingClientRect().toJSON()")
            cx = st["x"] + st["width"] / 2
            cy = st["y"] + st["height"] / 2

            def touch_state():
                return pgT.evaluate("""() => { const pv = document.getElementById('aiPv'), box = document.getElementById('aiPv3d');
                    return { scrollY: Math.round(scrollY), top: +pv.getBoundingClientRect().top.toFixed(2), docH: document.documentElement.scrollHeight,
                             touchLock: document.documentElement.classList.contains('aipv-touch-lock'),
                             htmlOy: getComputedStyle(document.documentElement).overflowY, bodyOy: getComputedStyle(document.body).overflowY,
                             bodyInline: document.body.style.overflow, htmlTA: getComputedStyle(document.documentElement).touchAction,
                             boxTA: getComputedStyle(box).touchAction, live: box.classList.contains('is-live'),
                             iframePE: getComputedStyle(box.querySelector('iframe')).pointerEvents }; }""")

            cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": cx, "y": cy, "id": 1}]})
            time.sleep(0.08)
            ds = touch_state()
            for i in range(1, 7):
                cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": cx + i * 11, "y": cy - i * 13, "id": 1}]})
                time.sleep(0.03)
            dm = touch_state()
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            time.sleep(0.3)
            de = touch_state()
            cam1 = frT.evaluate("() => ({ theta: +window.__beo.cam.theta.toFixed(4), phi: +window.__beo.cam.phi.toFixed(4), r: +window.__beo.cam.r.toFixed(4), tm: window.__tm, ts: window.__ts })")
            check("D1[390] 작은 sticky 3D 조작(⟳ 3D 조작 → CDP 터치 드래그) — 드래그 중·직후 window.scrollY 변화 0px · .aipvcard top 변화 0px · 문서 높이 불변",
                  live0["live"] is True and live0["iframePE"] == "auto"
                  and ds["scrollY"] == t0["scrollY"] == dm["scrollY"] == de["scrollY"]
                  and abs(dm["top"] - t0["top"]) <= 0.01 and abs(de["top"] - t0["top"]) <= 0.01
                  and dm["docH"] == de["docH"] == t0["docH"],
                  json.dumps({"scrollY": [t0["scrollY"], ds["scrollY"], dm["scrollY"], de["scrollY"]],
                              "top": [round(t0["top"], 2), dm["top"], de["top"]], "docH": [t0["docH"], dm["docH"], de["docH"]]}, ensure_ascii=False))
            check("D2[390] 3D 조작 잠금 — 터치 중 aipv-touch-lock ON(터치 후 OFF) · html/body overflow hidden 0 · body inline overflow 공백 유지 · html touch-action none(터치는 막고 overflow 는 안 건드림)",
                  ds["touchLock"] is True and dm["touchLock"] is True and de["touchLock"] is False
                  and ds["htmlOy"] != "hidden" and dm["htmlOy"] != "hidden" and de["htmlOy"] != "hidden"
                  and ds["bodyOy"] != "hidden" and dm["bodyOy"] != "hidden" and dm["bodyInline"] == "" and de["bodyInline"] == ""
                  and dm["htmlTA"] == "none" and dm["boxTA"] == "none" and de["htmlTA"] != "none",
                  json.dumps({"lock": [ds["touchLock"], dm["touchLock"], de["touchLock"]], "htmlOy": dm["htmlOy"], "bodyOy": dm["bodyOy"],
                              "bodyInline": repr(dm["bodyInline"]), "htmlTA": [dm["htmlTA"], de["htmlTA"]]}, ensure_ascii=False))
            check("D3[390] 3D 회전 정상 — 드래그로 카메라 theta/phi 변화 · iframe 안 touchstart/touchmove preventDefault 전부 true(스크롤 전파 차단)",
                  abs(cam1["theta"] - cam0["theta"]) > 0.05 and abs(cam1["phi"] - cam0["phi"]) > 0.02
                  and len(cam1["ts"]) >= 1 and all(cam1["ts"]) and len(cam1["tm"]) >= 2 and all(cam1["tm"]),
                  json.dumps({"cam0": cam0, "cam1": {k: cam1[k] for k in ("theta", "phi")}, "tm": cam1["tm"][:4], "ts": cam1["ts"]}, ensure_ascii=False))
            pgT.screenshot(path=shot("sticky-3d-live-390.png"))

            # E) 전체 화면(.is-full) — 기존처럼 fixed inset 0 + aipv-full-lock overflow hidden
            pgT.locator('#aiPvLivebar [data-pvact="full"]').click(); time.sleep(0.45)
            fs = pgT.evaluate("""() => { const box = document.getElementById('aiPv3d'), r = box.getBoundingClientRect(), cs = getComputedStyle(box);
                const top = document.elementFromPoint(innerWidth / 2, 16), bot = document.elementFromPoint(innerWidth / 2, innerHeight - 16);
                return { full: box.classList.contains('is-full'), pvfull: document.querySelector('.ai').classList.contains('is-pvfull'),
                         left: Math.round(r.left), top: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height), pos: cs.position, z: cs.zIndex,
                         lockCls: document.documentElement.classList.contains('aipv-full-lock'),
                         htmlOy: getComputedStyle(document.documentElement).overflowY, bodyOy: getComputedStyle(document.body).overflowY,
                         bodyInline: document.body.style.overflow, cardPos: getComputedStyle(document.getElementById('aiPv')).position,
                         topIn: !!(top && top.closest('#aiPv3d')), botIn: !!(bot && bot.closest('#aiPv3d')), scrollY: Math.round(scrollY) }; }""")
            check("E1[390] 전체 화면(.is-full) — position:fixed inset 0(390×844) · z-index 400 · aipv-full-lock overflow hidden 정상 동작 · 헤더·하단 바 위로 덮음 · 카드 sticky 해제",
                  fs["full"] and fs["pvfull"] and fs["pos"] == "fixed" and fs["left"] == 0 and fs["top"] == 0
                  and fs["w"] == 390 and fs["h"] == 844 and fs["z"] == "400" and fs["lockCls"]
                  and fs["htmlOy"] == "hidden" and fs["bodyOy"] == "hidden" and fs["bodyInline"] == "hidden"
                  and fs["cardPos"] == "static" and fs["topIn"] and fs["botIn"],
                  json.dumps(fs, ensure_ascii=False))
            pgT.locator("#aiPvFullClose").click(); time.sleep(0.4)
            fs2 = pgT.evaluate("""() => { const box = document.getElementById('aiPv3d'), pv = document.getElementById('aiPv');
                return { full: box.classList.contains('is-full'), pvfull: document.querySelector('.ai').classList.contains('is-pvfull'),
                         pos: getComputedStyle(pv).position, top: +pv.getBoundingClientRect().top.toFixed(2),
                         lockCls: document.documentElement.classList.contains('aipv-full-lock'),
                         htmlOy: getComputedStyle(document.documentElement).overflowY, bodyInline: document.body.style.overflow,
                         scrollY: Math.round(scrollY), live: box.classList.contains('is-live') }; }""")
            check("E2[390] 전체 화면 닫기 — sticky 복귀(top=58) · aipv-full-lock 해제 · overflow 정상 복원 · scrollY 불변",
                  (not fs2["full"]) and (not fs2["pvfull"]) and fs2["pos"] == "sticky" and abs(fs2["top"] - HEADER_H) <= STUCK_TOL
                  and (not fs2["lockCls"]) and fs2["htmlOy"] != "hidden" and fs2["bodyInline"] == ""
                  and fs2["scrollY"] == t0["scrollY"] and fs2["live"] is False,
                  json.dumps(fs2, ensure_ascii=False))

            # F) 기본 진입(is-live 전) 스테이지 위 스와이프 → 페이지 스크롤(3D에 갇히지 않음)
            sc0 = pgT.evaluate("() => Math.round(scrollY)")
            cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": cx, "y": cy + 60, "id": 1}]})
            for i in range(1, 8):
                cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": cx, "y": cy + 60 - i * 18, "id": 1}]})
                time.sleep(0.02)
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            time.sleep(0.5)
            sc1 = pgT.evaluate("() => Math.round(scrollY)")
            lv = pgT.evaluate("() => document.getElementById('aiPv3d').classList.contains('is-live')")
            check("F1[390] 기본 진입 스크롤 보호 — 3D 카드 위 스와이프로 페이지가 정상 스크롤(>40px) · is-live 로 바뀌지 않음(3D에 갇히지 않음)",
                  sc1 - sc0 > 40 and lv is False, f"scrollY {sc0} -> {sc1} (delta {sc1 - sc0}), live={lv}")

            # G) 기존 회귀 — 01/02/03 트림 · 03 시그니처 +120,000원 즉시 · 내경 −217mm · 4000K 배지 여백
            scroll_to_mood(pgT)
            time.sleep(0.3)
            trims = pgT.evaluate("""() => Array.from(document.querySelectorAll('#aiMoodSection .afin')).map(e => ({
                v: e.getAttribute('data-v'), name: e.querySelector('b').textContent.trim(), pr: e.querySelector('.afin-pr').textContent.trim(),
                pressed: e.getAttribute('aria-pressed') }))""")
            safe_tap_card(pgT, '#aiMoodSection .afin[data-v="art"]', wait=0.35)
            b_art = bar(pgT)
            artp = pgT.evaluate("""() => ({ pressed: document.querySelector('#aiMoodSection .afin[data-v="art"]').getAttribute('aria-pressed'),
                presets: Array.from(document.querySelectorAll('#aiMoodSection .apreset')).map(e => e.getAttribute('data-v')) })""")
            safe_tap_card(pgT, '#aiMoodSection .afin[data-v="slat"]', wait=0.35)
            b_slat = bar(pgT)
            slatp = pgT.evaluate("""() => ({ pr: document.querySelector('#aiMoodSection .afin[data-v="slat"] .afin-pr').textContent.trim(),
                pressed: document.querySelector('#aiMoodSection .afin[data-v="slat"]').getAttribute('aria-pressed'),
                presets: Array.from(document.querySelectorAll('#aiMoodSection .apreset')).map(e => e.getAttribute('data-v')) })""")
            safe_tap_card(pgT, '#aiMoodSection .afin[data-v="off"]', wait=0.35)
            b_off = bar(pgT)
            inner = pgT.evaluate("() => ({ txt: document.getElementById('aiInner').innerText.replace(/\\s+/g, ' ').trim(), sub: document.getElementById('aiInnerSub').innerText.trim() })")
            badge = pgT.evaluate(BADGE_JS)
            check("G1[390] 트림 01/02/03 그대로 — 02 투톤 기본 포함(+0원/3,200,000원) · 03 시그니처 즉시 계산 「+120,000원」· 하단 바 「옵션 추가 +120,000원 / 3,320,000원」 · 01 복귀 +0원",
                  [t["name"] for t in trims] == ["01 스탠다드", "02 투톤", "03 시그니처"] and trims[2]["pr"] == "+120,000원"
                  and artp["pressed"] == "true" and artp["presets"] == ["twotone"]
                  and "옵션 추가 +0원" in b_art["l1"] and "3,200,000원" in b_art["l2"]
                  and slatp["pr"] == "+120,000원" and slatp["pressed"] == "true" and slatp["presets"] == ["slat"]
                  and "옵션 추가 +120,000원" in b_slat["l1"] and "3,320,000원" in b_slat["l2"]
                  and "옵션 추가 +0원" in b_off["l1"] and "3,200,000원" in b_off["l2"],
                  json.dumps({"art": b_art["l2"], "slat": [slatp["pr"], b_slat["l1"], b_slat["l2"]], "off": b_off["l1"]}, ensure_ascii=False))
            check("G2[390] 내경 높이(외고 − 217mm · 약 표기) — 1,750mm → 「1,080 × 1,780 × 약 1,533 mm」 그대로",
                  "약 1,533" in inner["txt"] and "1,080 × 1,780" in inner["txt"], json.dumps(inner, ensure_ascii=False))
            check("G3[390] 조명 색감 4000K 배지 여백 — 체크 배지가 제목(K 끝자리)과 겹침 0 · 카드 안에 있음",
                  bool(badge) and badge["display"] != "none" and not badge["overlap"]
                  and badge["ckTop"] >= 0 and badge["ckBottom"] <= badge["cardBottom"],
                  json.dumps(badge, ensure_ascii=False))
            check("G4[390] 가로 넘침 0 · 콘솔/페이지 오류 0",
                  ALLIN.overflow(pgT) == 0 and not recT["console"] and not recT["pageerror"],
                  f"ov={ALLIN.overflow(pgT)} {recT['console'][:2] + recT['pageerror'][:2]}")
            ctxT.close()

            # ================= I) 360×780 — 작은 화면 =================
            ctx3, pg3, rec3 = ALLIN.new_page(browser, 360, 780)
            pg3.goto(url, wait_until="load")
            pg3.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            pg3.wait_for_selector("#aiPv3d iframe", timeout=6000)
            auto_scroll(pg3)
            wait_ready(pg3, 45)
            time.sleep(0.55)
            scroll_to_mood(pg3)
            time.sleep(0.4)
            i360 = pg3.evaluate("""() => { const q = s => document.querySelector(s);
                const card = q('#aiPv').getBoundingClientRect(), stage = q('#aiPvStage').getBoundingClientRect();
                const barR = q('#aiBar').getBoundingClientRect();
                const presets = Array.from(document.querySelectorAll('#aiMoodSection .apreset')).slice(0, 2).map(e => { const r = e.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height), lines: e.innerText.split('\\n').filter(x => x.trim()).length }; });
                const segs = Array.from(document.querySelectorAll('#aiPvSeg .aipv-segb')).map(e => ({ txt: e.innerText.trim(), sw: e.scrollWidth, cw: e.clientWidth }));
                const mood = q('#aiPvMood').getBoundingClientRect(), segR = q('#aiPvSeg').getBoundingClientRect();
                const trims = Array.from(document.querySelectorAll('#aiMoodSection .afin')).map(e => { const r = e.getBoundingClientRect(); return Math.round(r.bottom); });
                return { scrollY: Math.round(scrollY), cardTop: Math.round(card.top), cardH: Math.round(card.height), cardBottom: Math.round(card.bottom),
                         stageH: Math.round(stage.height), stageW: Math.round(stage.width), barTop: Math.round(barR.top),
                         presets, segs, moodRight: Math.round(mood.right), segLeft: Math.round(segR.left),
                         firstTrimBottom: trims[0], stuck: q('.ai').classList.contains('is-stuck'), mode: q('#aiPvSeg').getAttribute('data-mode'),
                         ov: document.documentElement.scrollWidth - document.documentElement.clientWidth }; }""")
            vis_bottom = min(i360["cardBottom"], i360["barTop"])
            first_preset_fully = i360["presets"][0]["top"] >= i360["cardBottom"] - 1 and i360["presets"][0]["bottom"] <= i360["barTop"] + 1
            check("I1[360] 360×780 — 스테이지 250px(32vh · clamp 220~270) · 카드 sticky top=58 · 탭 라벨 넘침 0 · 무드 칩과 탭 겹침 0 · 가로 넘침 0 · 오류 0",
                  i360["mode"] == "3d" and i360["stuck"] and abs(i360["cardTop"] - HEADER_H) <= STUCK_TOL
                  and 245 <= i360["stageH"] <= 255 and all(x["sw"] <= x["cw"] + 1 for x in i360["segs"])
                  and i360["moodRight"] <= i360["segLeft"] and i360["ov"] == 0
                  and not rec3["console"] and not rec3["pageerror"],
                  json.dumps(i360, ensure_ascii=False))
            check("I2[360] 하단 옵션 카드(추천 조합 2종)가 스티키 카드 아래에서 자연스럽게 노출 — 첫 줄 카드 통째로 보이고(140px+) 제목·설명 3줄 이상 표시 · 화면 아래 잘림 없음",
                  first_preset_fully and i360["presets"][0]["h"] >= 140 and i360["presets"][0]["lines"] >= 3
                  and i360["barTop"] > i360["cardBottom"] + 100,
                  json.dumps({"cardBottom": i360["cardBottom"], "barTop": i360["barTop"], "preset": i360["presets"][0], "visibleGap": i360["barTop"] - i360["cardBottom"]}, ensure_ascii=False))
            pg3.screenshot(path=shot("mobile-360.png"))
            ctx3.close()

            # ================= J) 1440×900 데스크톱 =================
            ctxD, pgD, recD = ALLIN.new_page(browser, 1440, 900)
            pgD.goto(url, wait_until="load")
            pgD.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            pgD.wait_for_selector("#aiPv3d iframe", timeout=6000)
            auto_scroll(pgD)
            okD, _ = wait_ready(pgD, 45)
            time.sleep(0.55)
            scroll_to_mood(pgD)
            time.sleep(0.4)
            d1 = pgD.evaluate("""() => { const q = s => document.querySelector(s);
                const pv = q('#aiPv').getBoundingClientRect(), body = q('#aiBody').getBoundingClientRect(), ai = q('.ai'), ar = ai.getBoundingClientRect();
                const stage = q('#aiPvStage').getBoundingClientRect();
                return { mode: q('#aiPvSeg').getAttribute('data-mode'), labels: Array.from(q('#aiPvSeg').querySelectorAll('.aipv-segb')).map(b => b.innerText.trim()),
                         pv: { top: Math.round(pv.top), left: Math.round(pv.left), right: Math.round(pv.right), w: Math.round(pv.width), h: Math.round(pv.height) },
                         body: { left: Math.round(body.left), right: Math.round(body.right), w: Math.round(body.width) }, ai: { left: Math.round(ar.left), right: Math.round(ar.right) },
                         stage: { w: Math.round(stage.width), h: Math.round(stage.height) }, pos: getComputedStyle(q('#aiPv')).position,
                         cols: getComputedStyle(ai).gridTemplateColumns, ready: q('#aiPv3d').classList.contains('is-ready'),
                         ov: document.documentElement.scrollWidth - document.documentElement.clientWidth }; }""")
            ratio = d1["stage"]["w"] / d1["stage"]["h"] if d1["stage"]["h"] else 0
            check("J1[1440] 데스크톱 3D 기본 메인 — 2컬럼(좌 3D sticky top=74 · 우 옵션 420px) · 스테이지 4:3 비율(±0.03) · 탭 「3D 미리보기」|「2D 도면」 · is-ready · 넘침 0 · 오류 0",
                  okD and d1["mode"] == "3d" and d1["labels"] == ["3D 미리보기", "2D 도면"] and d1["pos"] == "sticky"
                  and d1["pv"]["top"] == 74 and d1["pv"]["w"] >= 440 and 380 <= d1["body"]["w"] <= 460
                  and d1["pv"]["right"] + 10 <= d1["body"]["left"] and d1["body"]["right"] <= d1["ai"]["right"] + 1
                  and abs(ratio - 4 / 3) <= 0.03 and len(d1["cols"].split()) == 2 and d1["ready"]
                  and d1["ov"] == 0 and not recD["console"] and not recD["pageerror"],
                  json.dumps({**d1, "ratio": round(ratio, 3)}, ensure_ascii=False))
            pgD.screenshot(path=shot("desktop-1440.png"))
            pgD.locator('#aiPvSeg [data-pv="2d"]').click(); time.sleep(0.4)
            d2 = pgD.evaluate("""() => ({ mode: document.getElementById('aiPvSeg').getAttribute('data-mode'), d3hidden: document.getElementById('aiPv3d').hidden,
                svg: !!document.getElementById('aiPreviewSvg'), toggleHidden: document.getElementById('aiPvToggle').hidden })""")
            frD = pgD.frame(url=lambda u: "configurator-beta.html" in u)
            frD.evaluate("() => { window.__keepD = 'd'; }")
            pgD.locator('#aiPvSeg [data-pv="3d"]').click(); time.sleep(0.4)
            keepD = frD.evaluate("() => window.__keepD")
            d3 = pgD.evaluate("""() => ({ mode: document.getElementById('aiPvSeg').getAttribute('data-mode'), ready: document.getElementById('aiPv3d').classList.contains('is-ready'),
                iframes: document.querySelectorAll('#aiPv3d iframe').length, d3hidden: document.getElementById('aiPv3d').hidden })""")
            check("J2[1440] 데스크톱 2D 전환/3D 복귀 — 2D SVG 표시 · 복귀 재로드 0회(같은 iframe) · 오류 0",
                  d2["mode"] == "2d" and d2["d3hidden"] is True and d2["svg"] and d2["toggleHidden"] is True
                  and d3["mode"] == "3d" and d3["ready"] and d3["d3hidden"] is False and d3["iframes"] == 1 and keepD == "d"
                  and not recD["console"] and not recD["pageerror"], json.dumps({"d2": d2, "d3": d3}, ensure_ascii=False))
            ctxD.close()

            # ================= K) 문 좌우 구석 벽 딱 붙임 =================
            # care-beta iframe 이 실제로 쓰는 src 를 얻는다 (좌측 구석 · 문 폭 600 · 1,300×2,000×1,750)
            ctxK0, pgK0, recK0 = ALLIN.new_page(browser, 390, 844)
            pgK0.goto(url, wait_until="load")
            pgK0.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            pgK0.wait_for_selector("#aiPv3d iframe", timeout=6000)
            src_left_beta = pgK0.get_attribute("#aiPv3d iframe", "src")
            ctxK0.close()

            DOOR_JS = r"""() => {
              const b = window.__beo, T = b.THREE; const dw = b.parts.doorWall; dw.updateMatrixWorld(true);
              const inner = window.__labInner(); const W = inner.w / 1000, D = inner.d / 1000;
              const jambs = []; let minX = 1e9, maxX = -1e9, minZ = 1e9, maxZ = -1e9, leafMinX = 1e9, leafMaxX = -1e9;
              dw.traverse(ch => {
                if (!ch.isMesh) return;
                const bb = new T.Box3().setFromObject(ch);
                minX = Math.min(minX, bb.min.x); maxX = Math.max(maxX, bb.max.x);
                minZ = Math.min(minZ, bb.min.z); maxZ = Math.max(maxZ, bb.max.z);
                const sx = bb.max.x - bb.min.x, sy = bb.max.y - bb.min.y, sz = bb.max.z - bb.min.z;
                if (Math.abs(sx - 0.045) < 0.002 && sy > 1.4 && sz > 0.10 && sz < 0.16) jambs.push([+bb.min.x.toFixed(4), +bb.max.x.toFixed(4)]);
                const col = ch.material && ch.material.color ? ch.material.color.getHexString() : '';
                if (col === 'f8f5ee' && sz > 0.04 && sz < 0.06 && sy > 0.2 && sx > 0.10) { leafMinX = Math.min(leafMinX, bb.min.x); leafMaxX = Math.max(leafMaxX, bb.max.x); }
              });
              jambs.sort((a, b) => a[0] - b[0]);
              return { door: b.state.door, hinge: b.state.hinge, dw: +b.doorWidthM.toFixed(4), W, D,
                       jambs: jambs.slice(0, 2), leaf: [+leafMinX.toFixed(4), +leafMaxX.toFixed(4)],
                       box: [+minX.toFixed(4), +maxX.toFixed(4), +minZ.toFixed(4), +maxZ.toFixed(4)],
                       innerH: inner, open: b.state.open };
            }"""

            def door_metrics(pg):
                return pg.evaluate(DOOR_JS)

            def door_assert(tag, m, kind, Wexp, dwexp):
                js = m["jambs"]
                ok = len(js) == 2
                op0, op1 = (js[0][1], js[1][0]) if ok else (0, 0)
                tight_left = Wexp / 2
                gapL = abs(op0 - (-Wexp / 2))
                gapR = abs(op1 - (Wexp / 2))
                # 문틀이 옆벽/외곽을 뚫지 않음: 전체 문 메시 x 가 외곽(옆벽 바깥면 ±(W/2+T)) 안
                loco = m["box"]
                outside_ok = loco[0] >= -(Wexp / 2 + 0.11) - 0.002 and loco[1] <= (Wexp / 2 + 0.11) + 0.002
                leaf_ok = m["leaf"][0] >= -(Wexp / 2) - 0.001 and m["leaf"][1] <= (Wexp / 2) + 0.001
                width_ok = abs((op1 - op0) - dwexp) <= 0.002
                if kind == "left":
                    cond = ok and gapL <= 0.002 and gapR > 0.05 and width_ok and outside_ok and leaf_ok
                    detail = f"opening=[{op0:+.3f},{op1:+.3f}] W/2={Wexp/2:.3f} gapL={gapL*1000:.1f}mm gapR={gapR*1000:.1f}mm"
                elif kind == "right":
                    cond = ok and gapR <= 0.002 and gapL > 0.05 and width_ok and outside_ok and leaf_ok
                    detail = f"opening=[{op0:+.3f},{op1:+.3f}] W/2={Wexp/2:.3f} gapR={gapR*1000:.1f}mm gapL={gapL*1000:.1f}mm"
                else:
                    cond = ok and abs(gapL - gapR) <= 0.002 and gapL > 0.05 and width_ok and outside_ok and leaf_ok
                    detail = f"opening=[{op0:+.3f},{op1:+.3f}] gapL={gapL*1000:.1f}mm gapR={gapR*1000:.1f}mm"
                check(tag, cond, detail + " box=" + json.dumps(loco) + " leaf=" + json.dumps(m["leaf"]))
                return op0, op1

            recK = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
            ctxK = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                       timezone_id="Asia/Seoul", locale="ko-KR")
            pgK = ctxK.new_page()
            pgK.on("console", lambda m: recK["console"].append(m.text[:300]) if m.type == "error" else None)
            pgK.on("pageerror", lambda e: recK["pageerror"].append(str(e)[:300]))
            pgK.route("**/*", ALLIN.make_route(recK))

            def goto_3d(u):
                pgK.goto(u, wait_until="load", timeout=60000)
                ok, dt = ALLIN.wait_until(lambda: pgK.evaluate("() => !!window.__beo && document.documentElement.classList.contains('beo-3d-ready')"), 50)
                time.sleep(0.5)
                return ok

            okk = goto_3d(base + src_left_beta)
            mk = door_metrics(pgK)
            # 1,300×2,000 싱글 → 내경 1,080 → W=1.08, dw=0.6 → 좌측 구석 문 개구부 world [-0.54, +0.06] (틈 0)
            op0, op1 = door_assert("K1[390] 좌측 구석 문(1,300×2,000 싱글 · 문 폭 600) — 문 개구부 왼쪽 가장자리 = 옆벽 안쪽 면(-540mm)에 딱 붙음(틈 0mm) · 반대쪽만 마감 벽면(여유 600mm) · 문틀·문짝이 옆벽/외곽을 뚫지 않음",
                                   mk, "left", mk["W"], mk["dw"])
            check("K2[390] 좌측 구석 문 — 가운데 옛 130mm 자투리 제거 확인(개구부 시작 = -540mm · 문짝은 옆벽 안쪽으로 들어오지 않음) · door='left' · hinge='right' · 오류 0",
                  mk["door"] == "left" and mk["hinge"] == "right" and abs(mk["dw"] - 0.6) < 1e-4 and abs(op0 + 0.54) <= 0.002
                  and not recK["console"] and not recK["pageerror"],
                  f"door={mk['door']} hinge={mk['hinge']} dw={mk['dw']} op0={op0:+.3f}")

            # 안쪽에서 정면 좌측 구석 문을 바라보는 시점으로 스크린샷 (문틀이 옆벽에 딱 붙고 한쪽만 마감된 모습)
            pgK.evaluate("""() => {
              const b = window.__beo; b.setView('interior', true);
              const hs = document.getElementById('hsLayer'); if (hs) hs.style.display = 'none';
              const inner = window.__labInner(); const W = inner.w / 1000, D = inner.d / 1000;
              const tx = -W / 2 + b.doorWidthM / 2, ty = 1.05, tz = D / 2 - 0.02;
              const cx = W / 2 - 0.18, cy = 1.45, cz = -D / 2 + 0.22;
              const dx = cx - tx, dy = cy - ty, dz = cz - tz; const r = Math.hypot(dx, dy, dz);
              Object.assign(b.camTarget, { theta: Math.atan2(dx, dz), phi: Math.acos(dy / r), r, tx, ty, tz, fov: 68 });
              Object.assign(b.cam, b.camTarget); b.invalidate(3);
            }""")
            time.sleep(0.9)
            pgK.screenshot(path=shot("door-corner-inside-390.png"))
            # 외부 정면(문 뷰)도 참고 컷
            pgK.evaluate("() => { const b = window.__beo; b.setView('door', true); }")
            time.sleep(0.9)
            pgK.screenshot(path=shot("door-corner-front-390.png"))

            # 우측 구석 문
            s_right = pgK.evaluate("""() => { const s = window.__share.snapshot(); s.door = 'right'; s.hinge = 'left'; s.view = 'cut'; return window.__share.encode(s); }""")
            url_right = base + "configurator-beta.html?embed=1&exact=1&view=cut&s=" + s_right + "&dw=600&h=1750&nm=" + ALLIN.CASE_NAME
            okr = goto_3d(url_right)
            mr = door_metrics(pgK)
            door_assert("K3[390] 우측 구석 문 — 문 개구부 오른쪽 가장자리 = 옆벽 안쪽 면(+540mm)에 딱 붙음(틈 0mm) · 반대쪽만 마감 벽면 · 문틀·문짝이 옆벽/외곽을 뚫지 않음",
                        mr, "right", mr["W"], mr["dw"])

            # 가운데 문 — 종전 그대로 좌우 대칭
            s_center = pgK.evaluate("""() => { const s = window.__share.snapshot(); s.door = 'center'; s.hinge = 'right'; s.view = 'cut'; return window.__share.encode(s); }""")
            url_center = base + "configurator-beta.html?embed=1&exact=1&view=cut&s=" + s_center + "&dw=600&h=1750&nm=" + ALLIN.CASE_NAME
            okc = goto_3d(url_center)
            mc = door_metrics(pgK)
            opc0, opc1 = door_assert("K4[390] 가운데 문 — 종전 그대로 좌우 대칭(문 개구부 중심 0 · 양쪽 마감 여유 동일 240mm)",
                                     mc, "center", mc["W"], mc["dw"])
            check("K4a[390] 가운데 문 개구부 중심 = 0mm(대칭) · 왼쪽 여유 = 오른쪽 여유 = 240mm",
                  abs((opc0 + opc1) / 2) <= 0.001 and abs(opc0 + 0.3) <= 0.002 and abs(opc1 - 0.3) <= 0.002,
                  f"opening=[{opc0:+.3f},{opc1:+.3f}]")

            # 다른 규격 — 2,000×2,000 싱글 · 문 폭 800 (내경 1,780 · 개구부 [-0.89, +0.09]) 좌측 구석
            s_big = pgK.evaluate("""() => { const s = window.__share.snapshot(); s.w = 2000; s.d = 2000; s.door = 'left'; s.hinge = 'right'; s.view = 'cut'; return window.__share.encode(s); }""")
            url_big = base + "configurator-beta.html?embed=1&exact=1&view=cut&s=" + s_big + "&dw=800&h=1750&nm=" + ALLIN.CASE_NAME
            okb = goto_3d(url_big)
            mb = door_metrics(pgK)
            door_assert("K5[390] 다른 규격(2,000×2,000 싱글 · 문 폭 800) 좌측 구석 — 내경 1,780mm 기준 문 개구부 왼쪽 가장자리 = -890mm(틈 0mm) · 반대쪽 980mm 마감",
                        mb, "left", mb["W"], mb["dw"])
            check("K5a[390] 다른 규격 — 문짝이 옆벽 안쪽으로 들어오지 않고 개구부 안에만 있음(문짝 좌우 = -875~-105mm)",
                  mb["leaf"][0] >= -0.890 - 0.001 and mb["leaf"][1] <= 0.890 + 0.001
                  and mb["leaf"][0] <= mb["leaf"][1] and abs(mb["leaf"][0] + 0.875) <= 0.01, json.dumps(mb["leaf"]))

            # 정식 configurator.html 도 같은 자산 — 좌측 구석 문 동일 결과
            okm = goto_3d(base + src_left_beta.replace("configurator-beta.html", "configurator.html"))
            mm = door_metrics(pgK)
            door_assert("K6[390] 정식 configurator.html — 같은 configurator-beta.js 공유 · 좌측 구석 문 딱 붙음(틈 0mm) · 문틀·문짝 뚫림 0 · 오류 0",
                        mm, "left", mm["W"], mm["dw"])
            check("K7[390] configurator.html · configurator-beta.html 공통 — 콘솔/페이지 오류 0 · 가로 넘침 0",
                  not recK["console"] and not recK["pageerror"] and ALLIN.overflow(pgK) == 0,
                  f"{recK['console'][:2] + recK['pageerror'][:2]}")
            ctxK.close()

        finally:
            browser.close()

    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()

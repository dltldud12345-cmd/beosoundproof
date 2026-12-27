#!/usr/bin/env python3
"""📱 care-beta — PIN 해제 직후 항상 맨 위(0) + 첫 화면 핵심 금액 카운트업 (2026-12-28) 검증.

로컬 저장소를 http 로 띄우고 Supabase RPC(get_customer_care)는 route 에서 모의 응답한다(실제 DB 쓰기 0).
고객명·연락처는 가명(고객A · 010-0000-0000 · 뒤 4자리 0000).

  A) 정적 검사 — care-beta.html 단독 수정 · force/리셋 타이머 · 카운트업 상수(550ms/easeOutCubic) ·
     tabular-nums · PR #380 스크롤 해소(pointer-events:none · overflow-anchor:none · lux-hair) 보존
  B) BEFORE(origin/main 원본 대조) — PIN 입력으로 scrollY 488 까지 내려간 뒤 해제해도 맨 위로 안 돌아오던 버그 재현
  C) 390×844 · 360×800 · 1280×599 — PIN 게이트: scrollY ≥ 400 으로 내린 뒤 해제 →
     finishLoad 직후·500ms 후 scrollY === 0 · #p4 blur · 카운트업 0.1s 중간값 / 0.7s 원본 문자열 100% 일치 ·
     opacity 1 · transform none · tabular-nums · 한 줄 유지 · 넘침 0 · 콘솔 오류 0
  D) 해제 후 사용자 스크롤(휠) → 다시 0으로 튕기지 않음 (타이머 종료 후 / 420ms 창 안에서 즉시)
  E) 420ms 창 안의 프로그램적 점프(iOS 키보드 닫힘 대체) → 타이머가 다시 0으로 붙잡음
  F) prefers-reduced-motion: reduce → 카운트업 없이 즉시 최종 숫자
  G) 미리보기(?c= · 토큰 없음) → 카운트업 1회 · 레거시 토큰 링크(?c= 없음) → 카운트 대상 0 · 오류 0
  H) 게이트가 3.2초 열려 있어도 카운트업이 미리 돌지 않음(1280×599)

사용:
    python3 scripts/verify-care-pin-top-counter-20261228.py --shots /workspace/shots/care-pin-top-counter-20261228
"""
import argparse
import functools
import http.server
import importlib.util
import json
import os
import re
import socketserver
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
_spec = importlib.util.spec_from_file_location("allin_verify", os.path.join(HERE, "verify-care-allinone-20261227.py"))
ALLIN = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ALLIN)

from playwright.sync_api import sync_playwright  # noqa: E402

PORT = int(os.environ.get("BEO_CARE_PINTOP_PORT", "8978"))
CASE = "고객A"
CONTRACT_PAID = {
    "id": "20261227-16969B", "n": CASE, "g": "single", "w": 1300, "d": 2000, "h": 1750, "dw": 600,
    "amt": 3200000, "dp": 1600000, "bl": 1600000, "dep": 1, "dd": "2026-12-28", "nt": "",
    "ds": "front", "da": "right", "hg": "right", "df": 1,
}
EXPECT = {"aiTotal": "3,200,000원", "aiDep": "1,600,000원", "aiBal": "1,600,000원"}
TARGETS = {"aiTotal": 3200000, "aiDep": 1600000, "aiBal": 1600000}
VIEWPORTS = [(390, 844), (360, 800), (1280, 599)]

PASS, FAIL, RESULTS = [], [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    RESULTS.append({"name": name, "ok": bool(cond), "detail": str(detail)[:500]})
    print(("PASS  " if cond else "FAIL  ") + name + ("  — " + str(detail)[:360] if detail != "" else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


# window.__luxCount 정의를 가로채 카운트업 중 [t(ms), 총액, 계약금, 잔금, scrollY] 를 rAF 로 기록한다.
SAMPLER_INIT = r"""
(function(){
  window.__sampleLog = [];
  window.__countCalls = 0;
  var real = null;
  function wrap(fn){
    return function(){
      window.__countCalls++;
      var t0 = performance.now();
      var g = function(id){ var e = document.getElementById(id); return e ? e.textContent : ""; };
      window.__sampleLog.push([0, g("aiTotal"), g("aiDep"), g("aiBal"), Math.round(window.scrollY)]);
      var r = fn.apply(this, arguments);
      (function loop(){
        var t = performance.now() - t0;
        window.__sampleLog.push([Math.round(t), g("aiTotal"), g("aiDep"), g("aiBal"), Math.round(window.scrollY)]);
        if (t < 900) window.requestAnimationFrame(loop);
      })();
      return r;
    };
  }
  var wrapped;
  try {
    Object.defineProperty(window, "__luxCount", {
      configurable: true,
      get: function(){ return wrapped; },
      set: function(fn){ real = fn; wrapped = wrap(fn); }
    });
  } catch(e){}
})();
"""

SNAP_JS = r"""
() => {
  const q = (id) => document.getElementById(id);
  const cs = (el) => el ? getComputedStyle(el) : null;
  const lines = (el) => { if (!el) return -1; const r = document.createRange(); r.selectNodeContents(el);
    return Array.from(r.getClientRects()).filter(x => x.width > 0 && x.height > 0).length; };
  const box = (el) => { if (!el) return null; const r = el.getBoundingClientRect();
    return { w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right), lines: lines(el),
             ws: cs(el).whiteSpace, fvn: cs(el).fontVariantNumeric, fvf: cs(el).fontFeatureSettings,
             op: cs(el).opacity, tf: cs(el).transform }; };
  const t = q("aiTotal"), d = q("aiDep"), b = q("aiBal"), row = document.querySelector(".ai-r-money");
  const de = document.documentElement;
  const pf = q("planFrame"), ph = q("planHit"), hair = document.querySelector(".hero-cover .lux-hair");
  return {
    y: Math.round(window.scrollY),
    gateHidden: q("gate") ? q("gate").hidden : null,
    active: document.activeElement ? (document.activeElement.id || document.activeElement.tagName) : "",
    mainVis: document.querySelector("main") ? document.querySelector("main").style.visibility : null,
    total: t ? t.textContent : null, dep: d ? d.textContent : null, bal: b ? b.textContent : null,
    countAttrs: { t: t ? t.getAttribute("data-count") : null, d: d ? d.getAttribute("data-count") : null, b: b ? b.getAttribute("data-count") : null },
    countPre: { t: t ? t.getAttribute("data-count-pre") : null, b: b ? b.getAttribute("data-count-suf") : null },
    ti: { t: box(t), d: box(d), b: box(b) },
    rowOp: row ? cs(row).opacity : null, rowTf: row ? cs(row).transform : null,
    ov: de.scrollWidth - de.clientWidth,
    lux: de.classList.contains("lux-motion"), boot: de.classList.contains("is-boot"),
    hairAnim: hair ? cs(hair).animationName : null,
    planFramePE: pf ? cs(pf).pointerEvents : null,
    planHitHref: ph ? ph.getAttribute("href") : null,
    overflowAnchorHtml: cs(de).overflowAnchor, overflowAnchorBody: cs(document.body).overflowAnchor,
    scrollH: de.scrollHeight, innerH: window.innerHeight,
    sampleLog: window.__sampleLog || [], countCalls: window.__countCalls || 0
  };
}
"""


def scroll_to(pg, y):
    return pg.evaluate("""(y) => {
      const de = document.documentElement, p = de.style.scrollBehavior;
      de.style.scrollBehavior = 'auto';
      window.scrollTo(0, y); de.scrollTop = y; if (document.body) document.body.scrollTop = y;
      de.style.scrollBehavior = p || '';
      return Math.round(window.scrollY);
    }""", y)


def get_y(pg):
    return pg.evaluate("Math.round(window.scrollY)")


def num_of(txt):
    m = re.search(r"([\d,]+)", str(txt or ""))
    return int(m.group(1).replace(",", "")) if m else None


def analyze(snap, label):
    """카운트업 샘플 로그 판정."""
    log = snap["sampleLog"]
    final = {"aiTotal": EXPECT["aiTotal"], "aiDep": EXPECT["aiDep"], "aiBal": EXPECT["aiBal"]}
    res = {"n": len(log)}
    if not log:
        return res
    res["first"] = log[0]
    mid = [r for r in log if 60 <= r[0] <= 220]
    late = [r for r in log if r[0] >= 700]
    res["mid"] = mid[len(mid) // 2] if mid else None
    res["late"] = late[-1] if late else log[-1]
    res["last"] = log[-1]
    # 각 시점 텍스트 검증
    res["first_ok"] = (log[0][1] == final["aiTotal"] and log[0][2] == final["aiDep"] and log[0][3] == final["aiBal"] and log[0][4] == 0)
    res["mid_ok"] = bool(res["mid"]) and all(
        res["mid"][i + 1] != final[k] and 0 < (num_of(res["mid"][i + 1]) or -1) < TARGETS[k]
        for i, k in enumerate(["aiTotal", "aiDep", "aiBal"]))
    res["late_ok"] = bool(late) and all(res["late"][i + 1] == final[k] for i, k in enumerate(["aiTotal", "aiDep", "aiBal"]))
    res["last_ok"] = all(log[-1][i + 1] == final[k] for i, k in enumerate(["aiTotal", "aiDep", "aiBal"]))
    # 단조 증가 (총액 기준) — 샘플 0·1 은 카운트 시작 직전의 원본값이므로, 값이 최종보다 작아진 첫 샘플부터 본다
    vals_all = [num_of(r[1]) for r in log]
    si = next((i for i, v in enumerate(vals_all) if v is not None and v < TARGETS["aiTotal"]), None)
    res["start_idx"] = si
    if si is not None:
        vals = vals_all[si:]
        res["mono"] = len(vals) > 1 and all(vals[i] <= vals[i + 1] for i in range(len(vals) - 1))
        res["first_count_zero"] = (vals[0] == 0)
    else:
        res["mono"] = False
        res["first_count_zero"] = False
    res["start_zeroish"] = (vals_all[0] == TARGETS["aiTotal"]) and res["first_count_zero"]
    res["y_all_zero"] = all(r[4] == 0 for r in log if r[0] <= 800)
    res["dur_ok"] = bool(late) and max(r[0] for r in mid) < 400 if mid else False
    res["last_t"] = log[-1][0]
    return res


def new_page(browser, vw, vh):
    rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    ctx.add_init_script(ALLIN.INIT_JS)
    ctx.add_init_script(SAMPLER_INIT)
    page = ctx.new_page()
    page.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    page.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    page.route("**/*", ALLIN.make_route(rec))
    return ctx, page, rec


def new_page_rm(browser, vw, vh):
    rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR", reduced_motion="reduce")
    ctx.add_init_script(ALLIN.INIT_JS)
    ctx.add_init_script(SAMPLER_INIT)
    page = ctx.new_page()
    page.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    page.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    page.route("**/*", ALLIN.make_route(rec))
    return ctx, page, rec


def gate_and_unlock(pg, link, wait_gate=0.6, gate_hold=0.0):
    """게이트 열림 → scrollY ≥ 400 → PIN 타이핑 → 다시 scrollY ≥ 400 → 열기 클릭."""
    pg.goto(link, wait_until="load")
    ALLIN.wait_until(lambda: pg.evaluate("document.getElementById('gate') && !document.getElementById('gate').hidden"), 8)
    time.sleep(wait_gate)
    if gate_hold:
        time.sleep(gate_hold)
    pre = pg.evaluate("""() => {
      const de = document.documentElement;
      return { active: document.activeElement ? document.activeElement.id : '',
               total: document.getElementById('aiTotal').textContent,
               attr: document.getElementById('aiTotal').getAttribute('data-count'),
               max: Math.round(de.scrollHeight - window.innerHeight) };
    }""")
    target = min(pre["max"], 480)
    y1 = scroll_to(pg, target)
    time.sleep(0.08)
    y1 = get_y(pg)
    pg.focus("#p4")
    pg.keyboard.type(ALLIN.CASE_P4, delay=15)
    y2 = scroll_to(pg, target)
    time.sleep(0.05)
    y2 = get_y(pg)
    typed = pg.evaluate("document.getElementById('p4').value")
    return pre, target, y1, y2, typed


def click_open(pg):
    pg.click("#p4go")
    ok = ALLIN.wait_until(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 8, step=0.008)
    return ok[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/shots/care-pin-top-counter-20261228")
    args = ap.parse_args()
    shots = args.shots
    os.makedirs(shots, exist_ok=True)

    # ---------- A) 정적 ----------
    html = open(os.path.join(ROOT, "care-beta.html"), encoding="utf-8").read()
    check("A1 window.__beoTop(force) — free 여도 force===true 면 즉시 0 강제", "function top(force){" in html and "if (free && force !== true) return;" in html)
    check("A2 window.__beoTopReset — free=false 리셋 + 0ms·60ms·200ms·420ms 고정", "window.__beoTopReset = topReset;" in html and "[60, 200, 420].forEach" in html and "if (!free) snap();" in html)
    check("A3 release() 는 타이머 즉시 중단 + 새 touchstart/wheel/pointerdown 에 재잠금(arm)", "function release(){ free = true; clearTimers(); }" in html and "window.addEventListener(EV[i], release, { passive: true, once: true });" in html and "'touchstart','wheel','keydown','mousedown','pointerdown'" in html)
    check("A4 closeGate()·finishLoad() — blur + topReset, main.style.visibility=\"\" 직후 실행", "function closeGate(){ var g = $(\"gate\"); if (g) g.hidden = true; topReset(); }" in html
          and 'if (main) main.style.visibility = "";\n    /* 화면을 보여 준 직후: 키보드 닫기 + 자유 스크롤 잠금 해제 + 0ms·60ms·200ms·420ms 맨 위 강제 고정 */\n    topReset();' in html
          and "function blurGateInput(){" in html and 'if (a && a.blur && a !== document.body) a.blur();' in html)
    check("A5 카운트업 상수 — 550ms · Math.pow(1 - p, 3) easeOutCubic · 1회(counted) · finishLoad 호출", "var DUR = 550" in html and "var e = 1 - Math.pow(1 - p, 3);" in html and "if (counted) return;\n    counted = true;" in html and "if (window.__luxCount) { try { window.__luxCount(); } catch(e){} }" in html)
    check("A6 완료 후 원본 문자열 복원(data-count-text) · reduced-motion 즉시 최종값 · tabular-nums", 'el.setAttribute("data-count-text", txt);' in html and 'function countRestore(){' in html and '.ai-total,.ai-pay3 b{font-variant-numeric:tabular-nums;font-feature-settings:"tnum" 1}' in html and "if (mq && mq.matches){ countRestore(); return; }" in html)
    check("A7 PR #380 스크롤 해소 보존 — pointer-events:none · overflow-anchor:none · lux-hair(0.45s) 유지",
          html.count("overflow-anchor:none") >= 2 and ".plan-body.client-bp iframe{pointer-events:none}" in html and ".plan-hit{" in html and "animation:luxDraw .45s" in html and "html.lux-motion [data-rv],html.lux-motion #aiOptMount .ai > .aic{opacity:1;transform:none}" in html)
    a8_hits = [l for l in html.splitlines() if (".ai-total" in l or ".ai-pay3 b" in l)]
    check("A8 카운트업은 투명·지연 없음 — .ai-total·.ai-pay3 b 규칙에 opacity:0·animation 없음(0ms 즉시 또렷)",
          len(a8_hits) >= 3 and all(("opacity:0" not in l.replace(" ", "") and "animation" not in l) for l in a8_hits), len(a8_hits))
    check("A9 수정 파일 = care-beta.html 단독 (다른 제품 파일 무접촉)", subprocess.run(["git", "-C", ROOT, "diff", "--name-only", "origin/main"], capture_output=True, text=True).stdout.strip() in ("care-beta.html", "care-beta.html\nscripts/verify-care-pin-top-counter-20261228.py"))

    ORIG_HTML = subprocess.run(["git", "-C", ROOT, "show", "origin/main:care-beta.html"], capture_output=True, text=True).stdout

    handler = functools.partial(Quiet, directory=ROOT)
    httpd = Server(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--disable-dev-shm-usage"])

        # ---- 계약 코드 준비 (?c=) ----
        ctx0, pg0, rec0 = new_page(browser, 390, 844)
        pg0.goto(base + "care-beta.html", wait_until="load")
        ALLIN.wait_until(lambda: pg0.evaluate("!!(window.BEOOption && window.BEOOption.encodeContract)"))
        code = pg0.evaluate("(c) => window.BEOOption.encodeContract(c)", CONTRACT_PAID)
        ctx0.close()
        link = base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + code

        # ---------- B) BEFORE — origin/main 원본은 해제 후에도 488 에 남는다 ----------
        ctxB, pgB, recB = ALLIN.new_page(browser, 390, 844)
        pgB.route("**/care-beta.html*", lambda route, req: route.fulfill(status=200, content_type="text/html; charset=utf-8", body=ORIG_HTML))
        preB, tgtB, y1B, y2B, typedB = gate_and_unlock(pgB, link, wait_gate=0.5)
        okB = click_open(pgB)
        time.sleep(0.55)
        before = pgB.evaluate("""() => ({ y: Math.round(window.scrollY), total: document.getElementById('aiTotal').textContent,
            attr: document.getElementById('aiTotal').getAttribute('data-count') })""")
        pgB.screenshot(path=os.path.join(shots, "before-390-unlock-still-scrolled.png"))
        check("B1 BEFORE(origin/main) — scrollY 480 에서 PIN 해제 → 해제 0.55초 뒤에도 scrollY > 400 (버그 재현)", okB and y1B >= 400 and y2B >= 400 and before["y"] > 400,
              {"y1": y1B, "y2": y2B, "after": before["y"], "total": before["total"]})
        check("B2 BEFORE — 카운트업 표식(data-count) 자체가 없음", before["attr"] is None, before["attr"])
        ctxB.close()

        # ---------- C) 메인: 390×844 · 360×800 · 1280×599 ----------
        for idx, (vw, vh) in enumerate(VIEWPORTS):
            tag = f"{vw}x{vh}"
            ctx, pg, rec = new_page(browser, vw, vh)
            hold = 3.2 if vw == 1280 else 0.5   # 1280 은 게이트를 3.2초 열어 둬도 카운트업이 미리 돌지 않는지
            pre, tgt, y1, y2, typed = gate_and_unlock(pg, link, wait_gate=0.6, gate_hold=hold)
            if vw == 390:
                pg.screenshot(path=os.path.join(shots, "after-390-gate-scrolled.png"))
            check(f"C1[{tag}] 게이트 열림 · #p4 포커스 · scrollY ≥ 400 ({y2}) · PIN 4자리 입력",
                  pre["active"] == "p4" and pre["total"] == "" and pre["attr"] is None and tgt >= 400 and y1 >= 400 and y2 >= 400 and typed == ALLIN.CASE_P4,
                  {"active": pre["active"], "preTotal": pre["total"], "max": pre["max"], "y1": y1, "y2": y2, "typed": typed, "hold": hold})
            ok = click_open(pg)
            if vw == 390:
                time.sleep(0.085)
                mid_shot = pg.evaluate("document.getElementById('aiTotal').textContent")
                pg.screenshot(path=os.path.join(shots, "after-390-counting.png"))
            snap = pg.evaluate(SNAP_JS)
            time.sleep(0.5)
            y500 = get_y(pg)
            time.sleep(0.55)
            snap2 = pg.evaluate(SNAP_JS)
            an = analyze(snap2, tag)
            check(f"C2[{tag}] PIN 해제 직후 — gate 닫힘 · #p4 blur(activeElement != p4) · main 표시 · scrollY === 0",
                  ok and snap["gateHidden"] is True and snap["active"] != "p4" and snap["mainVis"] == "" and snap["y"] == 0,
                  {"ok": ok, "active": snap["active"], "y": snap["y"], "mainVis": snap["mainVis"]})
            check(f"C3[{tag}] 해제 500ms 후 scrollY === 0 ({y500}) · 샘플 로그 전 구간(0~800ms) scrollY 0",
                  y500 == 0 and an.get("y_all_zero") is True and an.get("first_ok") is True,
                  {"y500": y500, "first": an.get("first"), "first_ok": an.get("first_ok"), "y_all_zero": an.get("y_all_zero")})
            check(f"C4[{tag}] 카운트업 0.1s 중간값(최종값과 다름·0<값<최종) · 0.7s 이후 원본 문자열 100% 일치",
                  an.get("mid_ok") and an.get("late_ok") and an.get("last_ok"), {"mid": an.get("mid"), "late": an.get("late")})
            check(f"C5[{tag}] 카운트업 0→최종 단조 증가 · 1회만 호출(countCalls={snap2['countCalls']}) · 완료 후 재실행 없음",
                  an.get("mono") and an.get("start_zeroish") and snap2["countCalls"] == 1
                  and snap2["total"] == EXPECT["aiTotal"] and snap2["dep"] == EXPECT["aiDep"] and snap2["bal"] == EXPECT["aiBal"],
                  {"mono": an.get("mono"), "zeroish": an.get("start_zeroish"), "calls": snap2["countCalls"]})
            check(f"C6[{tag}] 0ms 즉시 가시성 — aiTotal/계약금/잔금 opacity 1 · transform none (행 전체 포함)",
                  all(snap["ti"][k]["op"] == "1" and snap["ti"][k]["tf"] == "none" for k in ("t", "d", "b"))
                  and snap["rowOp"] == "1" and snap["rowTf"] == "none",
                  {"op": [snap["ti"][k]["op"] for k in "tdb"], "tf": [snap["ti"][k]["tf"] for k in "tdb"]})
            check(f"C7[{tag}] 숫자 흔들림 방지 — tabular-nums(tnum) 적용 (총액·계약금·잔금)",
                  all(snap2["ti"][k]["fvn"] == "tabular-nums" and "tnum" in str(snap2["ti"][k]["fvf"]) for k in ("t", "d", "b")),
                  {k: (snap2["ti"][k]["fvn"], snap2["ti"][k]["fvf"]) for k in "tdb"})
            check(f"C8[{tag}] 줄바꿈 0(각 1줄 · nowrap) · 가로 넘침 0 · 화면 밖으로 안 넘침",
                  snap2["ov"] == 0 and all(snap2["ti"][k]["lines"] == 1 and snap2["ti"][k]["ws"] == "nowrap" and snap2["ti"][k]["right"] <= vw for k in ("t", "d", "b"))
                  and snap2["total"] == EXPECT["aiTotal"] and snap2["dep"] == EXPECT["aiDep"] and snap2["bal"] == EXPECT["aiBal"],
                  {"ov": snap2["ov"], "lines": {k: snap2["ti"][k]["lines"] for k in "tdb"}, "right": {k: snap2["ti"][k]["right"] for k in "tdb"}, "vw": vw})
            check(f"C9[{tag}] PR #380 기능 보존 — 골드 헤어라인(luxDraw)·도면 iframe pointer-events none·planHit·overflow-anchor none·콘솔 오류 0",
                  snap2["hairAnim"] == "luxDraw" and snap2["planFramePE"] == "none" and (snap2["planHitHref"] or "").find("blueprint.html") >= 0
                  and snap2["overflowAnchorHtml"] == "none" and snap2["overflowAnchorBody"] == "none" and not rec["console"] and not rec["pageerror"],
                  {"hair": snap2["hairAnim"], "pe": snap2["planFramePE"], "hit": (snap2["planHitHref"] or "")[:60], "con": rec["console"][:2], "err": rec["pageerror"][:2]})

            # 390 은 스크린샷 2장 추가
            if vw == 390:
                pg.screenshot(path=os.path.join(shots, "after-390-hero-top.png"))
            if vw == 360:
                pg.screenshot(path=os.path.join(shots, "after-360-hero-top.png"))
            if vw == 1280:
                pg.screenshot(path=os.path.join(shots, "after-1280-hero-top.png"))

            # ---------- D) 해제 후 사용자 스크롤(휠) → 다시 0으로 안 튕김 ----------
            pg.mouse.move(vw // 2, vh // 2)
            pg.mouse.wheel(0, 500)
            time.sleep(0.7)
            yd1 = get_y(pg)
            time.sleep(0.4)
            yd2 = get_y(pg)
            check(f"D1[{tag}] 해제(타이머 종료) 뒤 사용자 휠 스크롤 → scrollY {yd1} 유지 · 0으로 안 튕김",
                  yd1 > 0 and yd1 == yd2, {"y": yd1, "y2": yd2})
            ctx.close()

            # ---------- D2) 420ms 창 안에서 즉시 휠 → 타이머 즉시 중단 ----------
            ctx2, pg2, rec2 = new_page(browser, vw, vh)
            pre2, tgt2, ya, yb, typed2 = gate_and_unlock(pg2, link, wait_gate=0.4)
            ok2 = click_open(pg2)
            # finishLoad 직후 ~1프레임 안: 새 타이머(60/200/420ms)가 아직 남아 있는 시점
            pg2.mouse.move(vw // 2, vh // 2)
            pg2.mouse.wheel(0, 500)
            time.sleep(0.85)
            yd3 = get_y(pg2)
            check(f"D2[{tag}] 해제 직후 420ms 창 안에서 사용자 휠 → 타임아웃 취소 · scrollY {yd3} 유지(0으로 안 튕김)",
                  ok2 and yd3 > 0, {"y": yd3, "ya": ya, "yb": yb})
            check(f"D3[{tag}] 420ms 창 안 스크롤 후에도 콘솔·페이지 오류 0", not rec2["console"] and not rec2["pageerror"], rec2["console"][:2] + rec2["pageerror"][:2])
            ctx2.close()

            # ---------- E) 420ms 창 안의 프로그램적 점프(iOS 키보드 닫힘 대체) → 타이머가 다시 0으로 붙잡음 ----------
            ctx3, pg3, rec3 = new_page(browser, vw, vh)
            pre3, tgt3, yc, yd, typed3 = gate_and_unlock(pg3, link, wait_gate=0.4)
            ok3 = click_open(pg3)
            time.sleep(0.10)
            scroll_to(pg3, 320)     # 사용자 입력 이벤트 없이 화면이 점프한 상황
            time.sleep(0.55)
            ye = get_y(pg3)
            check(f"E1[{tag}] 해제 0.1s 뒤 사용자 입력 없는 화면 점프(320) → 0.42초 타이머가 맨 위로 다시 고정 (scrollY {ye})",
                  ok3 and ye == 0, {"y_after_jump": ye})
            ctx3.close()

        # ---------- F) prefers-reduced-motion: reduce ----------
        for vw, vh in [(390, 844), (360, 800)]:
            ctxR, pgR, recR = new_page_rm(browser, vw, vh)
            pgR.goto(link + "&p4=" + ALLIN.CASE_P4, wait_until="load")
            ALLIN.wait_until(lambda: pgR.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 8)
            s0 = pgR.evaluate(SNAP_JS)
            time.sleep(0.12)
            s1 = pgR.evaluate(SNAP_JS)
            time.sleep(0.6)
            s2 = pgR.evaluate(SNAP_JS)
            check(f"F1[{vw}x{vh}] reduced-motion — 카운트업 없이 즉시 최종 숫자(로드 직후·0.12s·0.7s 모두 원본 문자열)",
                  s0["total"] == EXPECT["aiTotal"] and s0["dep"] == EXPECT["aiDep"] and s0["bal"] == EXPECT["aiBal"]
                  and s1["total"] == EXPECT["aiTotal"] and s1["dep"] == EXPECT["aiDep"] and s1["bal"] == EXPECT["aiBal"]
                  and s2["total"] == EXPECT["aiTotal"] and s2["dep"] == EXPECT["aiDep"] and s2["bal"] == EXPECT["aiBal"],
                  {"t0": s0["total"], "t1": s1["total"], "t2": s2["total"]})
            check(f"F2[{vw}x{vh}] reduced-motion — lux-motion 미적용 · 넘침 0 · scrollY 0 · 오류 0",
                  s0["lux"] is False and s2["ov"] == 0 and s0["y"] == 0 and s2["y"] == 0 and not recR["console"] and not recR["pageerror"],
                  {"lux": s0["lux"], "ov": s2["ov"], "y": s0["y"], "con": recR["console"][:2], "err": recR["pageerror"][:2]})
            if vw == 390:
                pgR.screenshot(path=os.path.join(shots, "after-390-reduced-hero.png"))
            ctxR.close()

        # ---------- G) 미리보기(?c= · 토큰 없음) / 레거시 토큰 링크 ----------
        ctxP, pgP, recP = new_page(browser, 390, 844)
        pgP.goto(base + "care-beta.html?c=" + code, wait_until="load")
        prev_log = pgP.evaluate("""() => new Promise(res => {
          const out = []; const t0 = performance.now();
          (function loop(){
            const t = performance.now() - t0;
            out.push([Math.round(t), document.getElementById('aiTotal').textContent, document.getElementById('aiDep').textContent]);
            if (t < 800) requestAnimationFrame(loop); else res(out);
          })();
        })""")
        time.sleep(0.3)
        prev_final = pgP.evaluate("""() => ({ t: document.getElementById('aiTotal').textContent, d: document.getElementById('aiDep').textContent,
            b: document.getElementById('aiBal').textContent, badge: !document.getElementById('pvBadge').hidden,
            ov: document.documentElement.scrollWidth - document.documentElement.clientWidth })""")
        pv_mid = [r for r in prev_log if 40 <= r[0] <= 260]
        pv_late = [r for r in prev_log if r[0] >= 700]
        check("G1 미리보기(?c= · 토큰 없음) — 카운트업 1회 실행 · 중간값 존재 · 0.7s 원본 문자열 일치 · 예시 배지 유지 · 오류 0",
              bool(pv_mid) and any(r[1] != EXPECT["aiTotal"] and (num_of(r[1]) or 0) < TARGETS["aiTotal"] for r in pv_mid)
              and bool(pv_late) and all(r[1] == EXPECT["aiTotal"] and r[2] == EXPECT["aiDep"] for r in pv_late)
              and prev_final["t"] == EXPECT["aiTotal"] and prev_final["d"] == EXPECT["aiDep"] and prev_final["b"] == EXPECT["aiBal"]
              and prev_final["badge"] and prev_final["ov"] == 0 and not recP["console"] and not recP["pageerror"],
              {"mid": pv_mid[:1], "late": pv_late[-1:] , "final": prev_final, "con": recP["console"][:2], "err": recP["pageerror"][:2]})
        ctxP.close()

        ctxL, pgL, recL = new_page(browser, 390, 844)
        pgL.goto(base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&p4=" + ALLIN.CASE_P4, wait_until="load")
        ALLIN.wait_until(lambda: pgL.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 8)
        time.sleep(0.3)
        legacy = pgL.evaluate("""() => ({ dc: document.querySelectorAll('[data-count]').length, y: Math.round(window.scrollY),
            grade: document.getElementById('sumGrade').textContent, ov: document.documentElement.scrollWidth - document.documentElement.clientWidth })""")
        check("G2 레거시 토큰 링크(?c= 없음) — 카운트 대상 0 · 정상 로드 · scrollY 0 · 넘침 0 · 오류 0",
              legacy["dc"] == 0 and legacy["y"] == 0 and legacy["ov"] == 0 and bool(legacy["grade"]) and not recL["console"] and not recL["pageerror"],
              {**legacy, "con": recL["console"][:2], "err": recL["pageerror"][:2]})
        ctxL.close()

        # ---------- H) 잘못된 PIN → 오류 → 다시 맞는 PIN → 정상 해제·맨 위 ----------
        ctxW, pgW, recW = new_page(browser, 390, 844)
        pgW.goto(link, wait_until="load")
        ALLIN.wait_until(lambda: pgW.evaluate("!document.getElementById('gate').hidden"), 8)
        time.sleep(0.4)
        scroll_to(pgW, 450); time.sleep(0.05)
        pgW.focus("#p4"); pgW.keyboard.type("9999", delay=12); pgW.click("#p4go")
        ALLIN.wait_until(lambda: pgW.evaluate("document.getElementById('gateErr').textContent.length > 0"), 8)
        time.sleep(0.3)
        err_txt = pgW.evaluate("document.getElementById('gateErr').textContent")
        gate_still = pgW.evaluate("!document.getElementById('gate').hidden")
        y_pre = get_y(pgW)
        scroll_to(pgW, 450); time.sleep(0.05)
        pgW.focus("#p4"); pgW.keyboard.type(ALLIN.CASE_P4, delay=12); scroll_to(pgW, 450)
        okw = click_open(pgW)
        yw0 = get_y(pgW)
        time.sleep(0.5)
        yw1 = get_y(pgW)
        time.sleep(0.5)
        tw = pgW.evaluate("document.getElementById('aiTotal').textContent")
        check("H1 잘못된 PIN → 오류 문구 · 게이트 유지 · 이후 올바른 PIN → 맨 위(0) · 금액 원본 일치 · 오류 0",
              gate_still and y_pre > 0 and "맞지 않습니다" in err_txt and okw and yw0 == 0 and yw1 == 0 and tw == EXPECT["aiTotal"]
              and not recW["console"] and not recW["pageerror"],
              {"err": err_txt[:40], "y_pre": y_pre, "yw0": yw0, "yw1": yw1, "total": tw})
        ctxW.close()

        browser.close()

    httpd.shutdown()
    print("\n=== 결과 ===")
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + " | ".join(FAIL))
    out_json = os.path.join(shots, "verify-result.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({"pass": len(PASS), "fail": len(FAIL), "results": RESULTS}, f, ensure_ascii=False, indent=1)
    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()

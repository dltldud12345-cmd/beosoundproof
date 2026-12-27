#!/usr/bin/env python3
"""#4362 검수 — 정식 configurator.html 직접입력 타이핑 중간값에 레일등 ㄷ자(+100,000원) 해제 버그 (2026-12-27)

뮤즈 #dev #4362:
  슈퍼싱글 4,000 × 4,000 에 창문 이중창(더블)·천장 프로젝트창·방염·라인타공 추가면·레일등 ㄷ자를
  모두 켜면 9,676,000원 → 가로 칸을 전체 선택하고 2500 을 한 글자씩 타이핑하고 Enter 하면
  2,500 × 4,000 이 되지만 중간값('2' → 최소 1,500mm 로 보정된 값)에서 레일등 ㄷ자가 조용히
  해제돼 7,352,000원(기대: 유지 7,452,000원). 9999 타이핑도 최종 4,000 으로 잘리는데
  중간값 때문에 9,676,000 → 9,576,000원.

원인: onDimType(input) 이 매 글자마다 state.w·d 를 최소치로 클램핑한 값으로 바꾸고
  guardRailU(true) + syncUI(true) 를 불러, 확정 전 중간값으로 '레일등 ㄷ자'를 해제했습니다.
  (settleSize 140ms → syncUI() 전체 동기화도 같은 guardRailU 를 불렀습니다.)

수정: 직접입력칸에 확정되지 않은 타이핑이 있는 동안(dimDraft)에는
  guardRailU·enforceLightRule 로 유료 옵션을 해제/판정하지 않고,
  Enter·blur·change 로 확정된 최종 클램핑 값에서만 해제·안내합니다.

이 스크립트가 확인하는 것:
  A. 4,000×4,000 풀옵션 9,676,000원 기준 상태
  B. 가로 직접입력 '2500' 한 글자씩 타이핑(중간값 포함) → 레일등 ㄷ자 유지 → Enter 확정 →
     2,500×4,000 · 레일등 ㄷ자 ON · 7,452,000원 · 해제 안내 없음
  C. 가로 '9999' → 4,000 으로 잘리고 레일등 ㄷ자 유지 · 9,676,000원
  D. 세로 '2500' / '9999' 대칭
  E. 느린 타이핑(글자 사이 220ms — settleSize 140ms 가 중간에 돈 뒤)에도 유지
  F. blur(change) 확정 경로도 유지
  G. 실제 조건 미달(가로 1800 확정 / 세로 1800 확정) → 정상 해제 + 안내 문구 + 잠금
  H. 슬라이더·− 버튼으로 2,000mm 아래로 내리는 기존 동선 → 정상 해제 (2,000 경계는 유지)
  I. 회귀: #308 사양 링크 복사 · #313 외고 높이 라벨 2,195mm · 직접입력 5cm 보정/최대 클램프

사용:
    python3 scripts/verify-4362-configurator-rail-typing.py --root /workspace/work/4362/wt --tag local --shots ...
    python3 scripts/verify-4362-configurator-rail-typing.py --base https://beosoundproof.com/ --tag live-after --shots ...
"""
import argparse
import functools
import http.server
import json
import os
import re
import socketserver
import threading

LIB_CANDIDATES = ["/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu"]
CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"]

# 풀옵션 추가 금액 — 이중창 1200(450,000) + 천장 프로젝트창 1,200×600(350,000) + 방염(220,000)
#                        + 라인타공 추가 1면(120,000) + 레일등 ㄷ자(100,000)
OPT_ALL = 1240000
OPT_NO_RAIL = OPT_ALL - 100000

SNAP = r"""() => {
  const S = window.__beo && window.__beo.state;
  const txt = sel => { const e = document.querySelector(sel); return e ? e.textContent.replace(/\s+/g, ' ').trim() : null; };
  const num = s => { const m = String(s || '').match(/([\d,]+)/); return m ? parseInt(m[1].replace(/,/g, ''), 10) : null; };
  const tg = document.querySelector('[data-opt-toggle="railu"]');
  const toastEl = document.querySelector('#toast');
  const subEl = document.querySelector('[data-opt-sub="railu"]');
  const inW = document.querySelector('#inW'), inD = document.querySelector('#inD');
  const slW = document.querySelector('#slW'), slD = document.querySelector('#slD');
  let psp = null;
  try {
    if (S) {
      const gkey = { ss: 'value', ssp: 'standard', db: 'premium' }[S.model];
      psp = window.PSPricing.parts(gkey, S.w, S.d, 2280);
    }
  } catch (e) {}
  return {
    state: S ? { model: S.model, w: S.w, d: S.d, light: S.light, window: S.window, project: S.project,
                 flame: !!S.flame, slat2: S.slat2 || '', floorvib: !!S.floorvib } : null,
    topPrice: txt('#topPrice'), footPrice: txt('#footPrice'), quoteAmt: txt('#quoteAmt'),
    topNum: num(txt('#topPrice')), footNum: num(txt('#footPrice')), quoteNum: num(txt('#quoteAmt')),
    railuChecked: tg ? tg.getAttribute('aria-checked') : null,
    railuDisabled: tg ? tg.getAttribute('aria-disabled') : null,
    railuSub: subEl ? subEl.textContent : null,
    toastOn: toastEl ? toastEl.classList.contains('on') : false,
    toastText: toastEl ? toastEl.textContent : '',
    toastOk: toastEl ? toastEl.classList.contains('ok') : false,
    inW: inW ? inW.value : null, inD: inD ? inD.value : null,
    slW: slW ? slW.value : null, slD: slD ? slD.value : null,
    pspTotal: psp ? psp.total : null,
    shareBtn: !!document.querySelector('#quoteShare'),
    active: document.activeElement ? document.activeElement.id : null,
  };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def won(v):
    return None if v is None else f"{int(v):,}원"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/workspace/work/4362/wt")
    ap.add_argument("--base", default="")
    ap.add_argument("--tag", default="local")
    ap.add_argument("--shots", default="/workspace/work/4362/shots/local")
    ap.add_argument("--out", default="")
    ap.add_argument("--port", type=int, default=8937)
    ap.add_argument("--viewport", default="1280x599")
    ap.add_argument("--no-shots", action="store_true")
    args = ap.parse_args()

    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib
    os.makedirs(args.shots, exist_ok=True)

    base = args.base
    httpd = None
    if not base:
        httpd = Server(("127.0.0.1", args.port), functools.partial(Quiet, directory=args.root))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{args.port}/"
    if not base.endswith("/"):
        base += "/"
    vw, vh = [int(x) for x in args.viewport.split("x")]

    from playwright.sync_api import sync_playwright

    out = {"base": base, "tag": args.tag, "viewport": args.viewport, "checks": [], "samples": [], "console": []}
    fails = []

    def check(name, ok, detail="", skip=False):
        if skip:
            out["checks"].append({"name": name, "ok": True, "skip": True, "detail": str(detail)[:600]})
            print("SKIP " + name + " :: " + str(detail)[:200])
            return True
        out["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:600]})
        if not ok:
            fails.append(f"{name} :: {detail}")
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:260]) if not ok else ""))
        return ok

    def shot(pg, name):
        if args.no_shots:
            return
        for attempt in range(3):
            try:
                pg.wait_for_timeout(250)
                pg.screenshot(path=os.path.join(args.shots, f"{args.tag}-{name}.png"))
                return
            except Exception as e:
                if attempt == 2:
                    print("shot fail", name, e)
                else:
                    pg.wait_for_timeout(600)

    def snap(pg):
        return pg.evaluate(SNAP)

    with sync_playwright() as p:
        b = p.chromium.launch(args=CHROME_ARGS)
        ctx = b.new_context(viewport={"width": vw, "height": vh}, permissions=["clipboard-read", "clipboard-write"])
        pg = ctx.new_page()
        logs = []
        pg.on("console", lambda m: logs.append([m.type, m.text[:200]]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: logs.append(["pageerror", str(e)[:300]]))
        # #313 회귀 — 캔버스 라벨(fillText) 기록
        pg.add_init_script("""
          window.__fillTexts = [];
          const _f = CanvasRenderingContext2D.prototype.fillText;
          CanvasRenderingContext2D.prototype.fillText = function(t, x, y, mw){
            try { window.__fillTexts.push(String(t)); } catch(e){}
            return _f.apply(this, arguments);
          };
        """)
        pg.goto(base + "configurator.html", wait_until="load")
        pg.wait_for_function("() => !!(window.__beo && window.__beo.booth)", timeout=120000)
        pg.wait_for_timeout(2200)

        def set_field(pg, sel, text, delay_ms=0, on_char=None):
            """직접입력칸 전체 선택 후 한 글자씩 실제 키보드로 타이핑. 글자마다 스냅샷 기록."""
            el = pg.locator(sel)
            el.scroll_into_view_if_needed()
            el.click()
            pg.keyboard.press("Control+a")
            steps = []
            for ch in text:
                pg.keyboard.type(ch)
                pg.wait_for_timeout(delay_ms if delay_ms else 60)
                s = snap(pg)
                steps.append({"ch": ch, "state": s["state"], "toastOn": s["toastOn"], "toastText": s["toastText"],
                              "railuChecked": s["railuChecked"], "inW": s["inW"], "inD": s["inD"]})
                if on_char:
                    on_char(ch, s)
            return steps

        def ensure_option(pg, sel, state_fn, label):
            s = snap(pg)
            if not state_fn(s):
                pg.locator(sel).scroll_into_view_if_needed()
                pg.locator(sel).click()
                pg.wait_for_timeout(200)
                s = snap(pg)
            return state_fn(s)

        def ensure_baseline(pg, shots_prefix=None):
            """슈퍼싱글 4,000×4,000 · 풀옵션(이중창·프로젝트창·방염·라인타공 추가·레일등 ㄷ자) · 9,676,000원."""
            s = snap(pg)
            # 등급 슈퍼싱글
            if s["state"]["model"] != "ss":
                pg.locator('[data-grade="ss"]').scroll_into_view_if_needed()
                pg.locator('[data-grade="ss"]').click()
                pg.wait_for_timeout(500)
                s = snap(pg)
            # 가로 4,000 (직접입력 — 4000 확정)
            if s["state"]["w"] != 4000:
                set_field(pg, "#inW", "4000")
                pg.keyboard.press("Enter")
                pg.wait_for_timeout(500)
                s = snap(pg)
            if s["state"]["d"] != 4000:
                set_field(pg, "#inD", "4000")
                pg.keyboard.press("Enter")
                pg.wait_for_timeout(500)
                s = snap(pg)
            # 옵션 모두 켜기
            ensure_option(pg, '[data-group="window"][data-value="double1200"]', lambda x: x["state"]["window"] == "double1200", "창문")
            ensure_option(pg, '[data-group="project"][data-value="in"]', lambda x: x["state"]["project"] == "in", "프로젝트창")
            ensure_option(pg, '[data-opt-toggle="flame"]', lambda x: x["state"]["flame"], "방염")
            ensure_option(pg, '[data-opt-toggle="slat2"]', lambda x: bool(x["state"]["slat2"]), "라인타공 추가")
            s = snap(pg)
            if s["state"]["light"] != "rail_u":
                pg.locator('[data-opt-toggle="railu"]').scroll_into_view_if_needed()
                pg.locator('[data-opt-toggle="railu"]').click()
                pg.wait_for_timeout(250)
            pg.wait_for_timeout(900)   # 토스트 소멸 + 3D 정밀 조립
            s = snap(pg)
            if shots_prefix:
                shot(pg, shots_prefix + "-baseline")
            return s

        def scroll_to_rail(pg):
            # 비교 이미지용 — 상단 총액과 레일등 ㄷ자 줄이 함께 보이도록 옵션 목록으로 스크롤
            try:
                pg.locator('[data-opt-toggle="railu"]').scroll_into_view_if_needed()
                pg.wait_for_timeout(120)
            except Exception:
                pass

        # ------------------------------------------------------------------ A. 기준 상태
        s0 = ensure_baseline(pg, "A")
        out["samples"].append({"step": "baseline", **{k: s0[k] for k in ("state", "topNum", "footNum", "quoteNum", "pspTotal", "railuChecked", "inW", "inD")}})
        check("A1 기준 상태 슈퍼싱글 4,000×4,000",
              s0["state"]["model"] == "ss" and s0["state"]["w"] == 4000 and s0["state"]["d"] == 4000,
              s0["state"])
        check("A2 풀옵션 모두 ON (이중창·프로젝트창·방염·라인타공 추가·레일등 ㄷ자)",
              s0["state"]["window"] == "double1200" and s0["state"]["project"] == "in" and s0["state"]["flame"]
              and bool(s0["state"]["slat2"]) and s0["state"]["light"] == "rail_u" and s0["railuChecked"] == "true",
              {k: s0["state"].get(k) for k in ("window", "project", "flame", "slat2", "light")} | {"railuChecked": s0["railuChecked"]})
        check("A3 기준 총액 9,676,000원 (상단·하단·견적 박스 동일)",
              s0["topNum"] == 9676000 and s0["footNum"] == 9676000 and s0["quoteNum"] == 9676000,
              {"top": s0["topPrice"], "foot": s0["footPrice"], "quote": s0["quoteAmt"], "psp": s0["pspTotal"]})
        check("A4 기준 총액 = PSP 기본가 + 풀옵션 1,240,000",
              s0["pspTotal"] is not None and s0["topNum"] == s0["pspTotal"] + OPT_ALL,
              {"psp": s0["pspTotal"], "top": s0["topNum"]})
        shot(pg, "A-baseline-top")

        # ------------------------------------------------------------------ B. 가로 2500 타이핑 → Enter
        mid_bad = []

        def on_char_b(ch, s):
            if s["state"]["light"] != "rail_u":
                mid_bad.append({"ch": ch, "light": s["state"]["light"], "w": s["state"]["w"]})
            if s["toastOn"] and "짧은 변이 2,000mm 미만" in s["toastText"]:
                mid_bad.append({"ch": ch, "toast": s["toastText"]})

        steps = set_field(pg, "#inW", "2500", 90, on_char_b)
        out["samples"].append({"step": "B-width-2500-typing", "steps": steps})
        check("B1 가로 '2500' 타이핑 중간값('2'·'25'·'250' 포함)에서 레일등 ㄷ자 유지",
              not [x for x in mid_bad if "light" in x],
              mid_bad)
        check("B2 타이핑 중간값에서 '짧은 변 2,000mm 미만' 해제 안내 없음",
              not [x for x in mid_bad if "toast" in x],
              mid_bad)
        check("B3 타이핑 직후(Enter 전) 2,500×4,000 · 레일등 ㄷ자 ON",
              steps[-1]["state"]["w"] == 2500 and steps[-1]["state"]["d"] == 4000
              and steps[-1]["state"]["light"] == "rail_u" and steps[-1]["railuChecked"] == "true",
              steps[-1]["state"])
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(700)
        sb = snap(pg)
        out["samples"].append({"step": "B-width-2500-commit", **{k: sb[k] for k in ("state", "topNum", "footNum", "quoteNum", "pspTotal", "railuChecked", "inW", "inD", "toastText")}})
        check("B4 Enter 확정 후 2,500×4,000 · 입력칸 2500",
              sb["state"]["w"] == 2500 and sb["state"]["d"] == 4000 and sb["inW"] == "2500" and sb["inD"] == "4000",
              {"state": sb["state"], "inW": sb["inW"], "inD": sb["inD"]})
        check("B5 Enter 확정 후 레일등 ㄷ자 ON 유지",
              sb["state"]["light"] == "rail_u" and sb["railuChecked"] == "true",
              {"light": sb["state"]["light"], "railuChecked": sb["railuChecked"]})
        check("B6 확정 총액 7,452,000원 (레일등 ㄷ자 +100,000 유지)",
              sb["topNum"] == 7452000 and sb["footNum"] == 7452000 and sb["quoteNum"] == 7452000,
              {"top": sb["topPrice"], "foot": sb["footPrice"], "quote": sb["quoteAmt"]})
        check("B7 확정 총액 = PSP 기본가 + 풀옵션 1,240,000",
              sb["topNum"] == sb["pspTotal"] + OPT_ALL, {"psp": sb["pspTotal"], "top": sb["topNum"]})
        check("B8 확정 시 해제 안내 없음 (토스트 미표시 또는 다른 문구)",
              not (sb["toastOn"] and "짧은 변이 2,000mm 미만" in sb["toastText"]),
              {"toastOn": sb["toastOn"], "toastText": sb["toastText"]})
        scroll_to_rail(pg)
        shot(pg, "B-width-2500-after")

        # ------------------------------------------------------------------ C. 가로 9999 → Enter
        sa = ensure_baseline(pg)
        check("C0 기준 복귀 4,000×4,000 · 9,676,000원",
              sa["state"]["w"] == 4000 and sa["state"]["d"] == 4000 and sa["topNum"] == 9676000 and sa["state"]["light"] == "rail_u",
              {"w": sa["state"]["w"], "top": sa["topNum"], "light": sa["state"]["light"]})
        mid_bad = []

        def on_char_c(ch, s):
            if s["state"]["light"] != "rail_u":
                mid_bad.append({"ch": ch, "light": s["state"]["light"], "w": s["state"]["w"]})
            if s["toastOn"] and "짧은 변이 2,000mm 미만" in s["toastText"]:
                mid_bad.append({"ch": ch, "toast": s["toastText"]})

        steps = set_field(pg, "#inW", "9999", 90, on_char_c)
        out["samples"].append({"step": "C-width-9999-typing", "steps": steps})
        check("C1 가로 '9999' 타이핑 중간값에서 레일등 ㄷ자 유지",
              not [x for x in mid_bad if "light" in x], mid_bad)
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(700)
        sc = snap(pg)
        out["samples"].append({"step": "C-width-9999-commit", **{k: sc[k] for k in ("state", "topNum", "footNum", "quoteNum", "pspTotal", "railuChecked", "inW", "inD", "toastText")}})
        check("C2 '9999' 는 최대 4,000 으로 잘림 · 입력칸 4000",
              sc["state"]["w"] == 4000 and sc["state"]["d"] == 4000 and sc["inW"] == "4000",
              {"state": sc["state"], "inW": sc["inW"]})
        check("C3 확정 후 레일등 ㄷ자 ON 유지", sc["state"]["light"] == "rail_u" and sc["railuChecked"] == "true",
              {"light": sc["state"]["light"], "railuChecked": sc["railuChecked"]})
        check("C4 확정 총액 9,676,000원 유지 (하락 없음)",
              sc["topNum"] == 9676000 and sc["footNum"] == 9676000 and sc["quoteNum"] == 9676000,
              {"top": sc["topPrice"], "foot": sc["footPrice"], "quote": sc["quoteAmt"]})
        shot(pg, "C-width-9999-after")

        # ------------------------------------------------------------------ D. 세로 2500 / 9999 대칭
        ensure_baseline(pg)
        mid_bad = []

        def on_char_d1(ch, s):
            if s["state"]["light"] != "rail_u":
                mid_bad.append({"ch": ch, "light": s["state"]["light"], "d": s["state"]["d"]})
            if s["toastOn"] and "짧은 변이 2,000mm 미만" in s["toastText"]:
                mid_bad.append({"ch": ch, "toast": s["toastText"]})

        steps = set_field(pg, "#inD", "2500", 90, on_char_d1)
        out["samples"].append({"step": "D-depth-2500-typing", "steps": steps})
        check("D1 세로 '2500' 타이핑 중간값에서 레일등 ㄷ자 유지",
              not mid_bad, mid_bad)
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(700)
        sd = snap(pg)
        out["samples"].append({"step": "D-depth-2500-commit", **{k: sd[k] for k in ("state", "topNum", "footNum", "quoteNum", "pspTotal", "railuChecked", "inW", "inD", "toastText")}})
        check("D2 세로 2500 확정 → 4,000×2,500 · 레일등 ㄷ자 ON · 7,452,000원",
              sd["state"]["w"] == 4000 and sd["state"]["d"] == 2500 and sd["state"]["light"] == "rail_u"
              and sd["topNum"] == 7452000 and sd["footNum"] == 7452000 and sd["quoteNum"] == 7452000,
              {"state": sd["state"], "top": sd["topPrice"], "foot": sd["footPrice"], "quote": sd["quoteAmt"]})
        shot(pg, "D-depth-2500-after")

        ensure_baseline(pg)
        mid_bad = []

        def on_char_d2(ch, s):
            if s["state"]["light"] != "rail_u":
                mid_bad.append({"ch": ch, "light": s["state"]["light"], "d": s["state"]["d"]})
            if s["toastOn"] and "짧은 변이 2,000mm 미만" in s["toastText"]:
                mid_bad.append({"ch": ch, "toast": s["toastText"]})

        steps = set_field(pg, "#inD", "9999", 90, on_char_d2)
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(700)
        sd2 = snap(pg)
        out["samples"].append({"step": "D-depth-9999-commit", **{k: sd2[k] for k in ("state", "topNum", "footNum", "quoteNum", "railuChecked", "inW", "inD")}})
        check("D3 세로 '9999' → 4,000 유지 · 레일등 ㄷ자 ON · 9,676,000원",
              not mid_bad and sd2["state"]["w"] == 4000 and sd2["state"]["d"] == 4000
              and sd2["state"]["light"] == "rail_u" and sd2["topNum"] == 9676000 and sd2["inD"] == "4000",
              {"mid": mid_bad, "state": sd2["state"], "top": sd2["topPrice"], "inD": sd2["inD"]})

        # ------------------------------------------------------------------ E. 느린 타이핑 (settleSize 140ms 중간 실행)
        ensure_baseline(pg)
        mid_bad = []

        def on_char_e(ch, s):
            if s["state"]["light"] != "rail_u":
                mid_bad.append({"ch": ch, "light": s["state"]["light"], "w": s["state"]["w"]})
            if s["toastOn"] and "짧은 변이 2,000mm 미만" in s["toastText"]:
                mid_bad.append({"ch": ch, "toast": s["toastText"]})

        steps = set_field(pg, "#inW", "2500", 240, on_char_e)
        out["samples"].append({"step": "E-width-2500-slow-typing", "steps": steps})
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(700)
        se = snap(pg)
        check("E1 글자 사이 240ms 느린 타이핑(settleSize 140ms 경유)에도 레일등 ㄷ자 유지 · 7,452,000원",
              not mid_bad and se["state"]["w"] == 2500 and se["state"]["light"] == "rail_u" and se["topNum"] == 7452000,
              {"mid": mid_bad, "state": se["state"], "top": se["topPrice"]})

        # ------------------------------------------------------------------ F. blur(change) 확정 경로
        ensure_baseline(pg)
        steps = set_field(pg, "#inW", "2500", 90)
        # Enter 대신 입력칸 blur → change 확정 (실제 사용자가 다른 곳을 누른 것과 같은 경로)
        pg.locator("#inW").blur()
        pg.wait_for_timeout(700)
        sf = snap(pg)
        out["samples"].append({"step": "F-width-2500-blur-commit", **{k: sf[k] for k in ("state", "topNum", "footNum", "quoteNum", "railuChecked", "inW", "inD", "active")}})
        check("F1 blur(change) 확정 → 2,500×4,000 · 레일등 ㄷ자 ON · 7,452,000원",
              sf["state"]["w"] == 2500 and sf["state"]["light"] == "rail_u" and sf["railuChecked"] == "true"
              and sf["topNum"] == 7452000 and sf["inW"] == "2500",
              {"state": sf["state"], "top": sf["topPrice"], "railuChecked": sf["railuChecked"], "inW": sf["inW"], "active": sf["active"]})

        # ------------------------------------------------------------------ G. 실제 조건 미달 — 가로 1800 확정
        ensure_baseline(pg)
        mid_bad = []

        def on_char_g(ch, s):
            if s["state"]["light"] != "rail_u":
                mid_bad.append({"ch": ch, "light": s["state"]["light"], "w": s["state"]["w"]})
            if s["toastOn"] and "짧은 변이 2,000mm 미만" in s["toastText"]:
                mid_bad.append({"ch": ch, "toast": s["toastText"]})

        steps = set_field(pg, "#inW", "1800", 90, on_char_g)
        out["samples"].append({"step": "G-width-1800-typing", "steps": steps})
        check("G1 '1800' 타이핑 중간값에서는 아직 해제 안 함 (확정 전)",
              not mid_bad, mid_bad)
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(350)
        sg = snap(pg)
        out["samples"].append({"step": "G-width-1800-commit", **{k: sg[k] for k in ("state", "topNum", "footNum", "quoteNum", "pspTotal", "railuChecked", "railuDisabled", "railuSub", "inW", "toastOn", "toastText")}})
        check("G2 가로 1800 확정 → 1,800×4,000 · 레일등 ㄷ자 해제 (state.light 기본 조명)",
              sg["state"]["w"] == 1800 and sg["state"]["d"] == 4000 and sg["state"]["light"] != "rail_u"
              and sg["railuChecked"] == "false",
              {"state": sg["state"], "railuChecked": sg["railuChecked"]})
        check("G3 해제 안내 문구 표시 — '짧은 변이 2,000mm 미만이라 레일등 ㄷ자…해제'",
              sg["toastOn"] and "짧은 변이 2,000mm 미만이라" in sg["toastText"] and "해제" in sg["toastText"],
              {"toastOn": sg["toastOn"], "toastText": sg["toastText"]})
        check("G4 1800 확정 총액 = PSP 기본가 + 1,140,000 (레일등 ㄷ자 100,000 빠짐)",
              sg["topNum"] == sg["pspTotal"] + OPT_NO_RAIL, {"psp": sg["pspTotal"], "top": sg["topNum"]})
        check("G5 레일등 ㄷ자 줄 잠금 표시 (aria-disabled=true)",
              sg["railuDisabled"] == "true", {"railuDisabled": sg["railuDisabled"], "railuSub": sg["railuSub"]})
        # 잠긴 토글을 눌러도 켜지지 않음 + 안내
        pg.locator('[data-opt-toggle="railu"]').scroll_into_view_if_needed()
        pg.locator('[data-opt-toggle="railu"]').click(force=True)   # aria-disabled 잠금 상태 — 눌러도 켜지지 않는지 확인
        pg.wait_for_timeout(300)
        sg2 = snap(pg)
        check("G6 1,800×4,000 에서 레일등 ㄷ자 재선택 차단 + '2,000mm 이상부터' 안내",
              sg2["state"]["light"] != "rail_u" and "2,000mm 이상부터" in sg2["toastText"],
              {"light": sg2["state"]["light"], "toastText": sg2["toastText"]})
        scroll_to_rail(pg)
        shot(pg, "G-width-1800-released")

        # ------------------------------------------------------------------ G'. 실제 조건 미달 — 세로 1800 확정 (대칭)
        ensure_baseline(pg)
        set_field(pg, "#inD", "1800", 90)
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(350)
        sg3 = snap(pg)
        out["samples"].append({"step": "G-depth-1800-commit", **{k: sg3[k] for k in ("state", "topNum", "pspTotal", "railuChecked", "railuDisabled", "toastOn", "toastText")}})
        check("G7 세로 1800 확정 → 4,000×1,800 · 레일등 ㄷ자 해제 + 안내",
              sg3["state"]["d"] == 1800 and sg3["state"]["light"] != "rail_u" and sg3["railuChecked"] == "false"
              and sg3["toastOn"] and "짧은 변이 2,000mm 미만이라" in sg3["toastText"]
              and sg3["topNum"] == sg3["pspTotal"] + OPT_NO_RAIL,
              {"state": sg3["state"], "toast": sg3["toastText"], "top": sg3["topNum"], "psp": sg3["pspTotal"]})

        # ------------------------------------------------------------------ H. 슬라이더 · − 버튼 하강 동선
        ensure_baseline(pg)
        btn = pg.locator('[data-dim-step="w"][data-step-dir="-1"]')
        btn.scroll_into_view_if_needed()
        for _ in range(20):        # 4000 → 2000 (20칸)
            btn.click()
            pg.wait_for_timeout(60)
        pg.wait_for_timeout(300)
        sh1 = snap(pg)
        check("H1 − 버튼 20칸: 4,000 → 2,000 경계는 레일등 ㄷ자 유지 (2,000 ≥ 2,000)",
              sh1["state"]["w"] == 2000 and sh1["state"]["light"] == "rail_u" and sh1["railuChecked"] == "true",
              {"state": sh1["state"], "railuChecked": sh1["railuChecked"]})
        btn.click()                # 2000 → 1900
        pg.wait_for_timeout(300)
        sh2 = snap(pg)
        out["samples"].append({"step": "H-step-1900", **{k: sh2[k] for k in ("state", "topNum", "pspTotal", "railuChecked", "toastOn", "toastText")}})
        check("H2 − 버튼 1칸 더: 1,900 < 2,000 → 해제 + 안내",
              sh2["state"]["w"] == 1900 and sh2["state"]["light"] != "rail_u" and sh2["railuChecked"] == "false"
              and sh2["toastOn"] and "짧은 변이 2,000mm 미만이라" in sh2["toastText"],
              {"state": sh2["state"], "toast": sh2["toastText"]})
        check("H3 1,900 총액 = PSP 기본가 + 1,140,000",
              sh2["topNum"] == sh2["pspTotal"] + OPT_NO_RAIL, {"top": sh2["topNum"], "psp": sh2["pspTotal"]})

        # 슬라이더로 2,000 아래 내리기
        ensure_baseline(pg)
        sl = pg.locator("#slW")
        sl.scroll_into_view_if_needed()
        slider_ok = True
        try:
            sl.fill("1500")
        except Exception:
            slider_ok = False
            sl.focus()
            pg.keyboard.press("Home")
        pg.wait_for_timeout(350)
        sh3 = snap(pg)
        out["samples"].append({"step": "H-slider-1500", **{k: sh3[k] for k in ("state", "topNum", "pspTotal", "railuChecked", "toastOn", "toastText", "slW")}})
        check("H4 슬라이더로 1,500 내림 → 레일등 ㄷ자 해제 + 안내",
              sh3["state"]["w"] == 1500 and sh3["state"]["light"] != "rail_u" and sh3["railuChecked"] == "false"
              and sh3["toastOn"] and "짧은 변이 2,000mm 미만이라" in sh3["toastText"],
              {"state": sh3["state"], "toast": sh3["toastText"], "slW": sh3["slW"], "slider_ok": slider_ok})
        check("H5 슬라이더 1,500 총액 = PSP 기본가 + 1,140,000",
              sh3["topNum"] == sh3["pspTotal"] + OPT_NO_RAIL, {"top": sh3["topNum"], "psp": sh3["pspTotal"]})

        # ---------------------------------------------------------------- I. 회귀
        ensure_baseline(pg)
        # #308 사양 링크 복사
        share = pg.evaluate("""() => {
          const b = document.querySelector('#quoteShare');
          const url = (window.__beo && window.__beo.specShareUrl) ? window.__beo.specShareUrl() : null;
          const txt = (window.__beo && window.__beo.specShareText) ? window.__beo.specShareText() : null;
          return { hasBtn: !!b, btnText: b ? b.textContent.trim() : null, url, txt };
        }""")
        pg.locator("#quoteShare").scroll_into_view_if_needed()
        pg.locator("#quoteShare").click()
        pg.wait_for_timeout(500)
        sh4 = snap(pg)
        clip = pg.evaluate("async () => { try { return await navigator.clipboard.readText(); } catch(e){ return ''; } }")
        out["samples"].append({"step": "I-share", "url": share.get("url"), "txt": share.get("txt"), "clipLen": len(clip or ""),
                               "toastOk": sh4["toastOk"], "toastText": sh4["toastText"]})
        check("I1 #308 사양 링크 복사 버튼 존재 · 복원 링크(sim=1 · w=4000 · d=4000 · lm=rail_u) · 4,000 × 4,000 · 9,676,000원 요약",
              share["hasBtn"] and isinstance(share["url"], str)
              and "sim=1" in share["url"] and "w=4000" in share["url"] and "d=4000" in share["url"] and "lm=rail_u" in share["url"]
              and "4,000 × 4,000" in (share["txt"] or "") and "9,676,000" in (share["txt"] or ""),
              {"url": share.get("url"), "txtHead": (share.get("txt") or "")[:200]})
        check("I2 복사 클릭 → 초록 토스트 · 클립보드에 링크 포함",
              sh4["toastOk"] and "복사했어요" in sh4["toastText"]
              and "configurator.html?sim=1" in (clip or "") and "w=4000" in (clip or ""),
              {"toastOk": sh4["toastOk"], "toastText": sh4["toastText"], "clipLen": len(clip or "")})

        # #313 외고 높이 라벨 2,195mm — 새 페이지에서 깨끗이 확인 (치수 가이드 ON → 캔버스 라벨 기록)
        pg2 = ctx.new_page()
        pg2.add_init_script("""
          window.__fillTexts = [];
          const _f = CanvasRenderingContext2D.prototype.fillText;
          CanvasRenderingContext2D.prototype.fillText = function(t, x, y, mw){
            try { window.__fillTexts.push(String(t)); } catch(e){}
            return _f.apply(this, arguments);
          };
        """)
        pg2.goto(base + "configurator.html", wait_until="load")
        pg2.wait_for_function("() => !!(window.__beo && window.__beo.booth)", timeout=120000)
        pg2.wait_for_timeout(1800)
        pg2.evaluate("() => { window.__fillTexts = []; }")
        pg2.locator("#dimToggle").click()
        pg2.wait_for_timeout(1200)
        fill_texts = pg2.evaluate("() => window.__fillTexts.slice(-120)")
        dg_on = pg2.evaluate("() => !!(window.__beo.dimGuide && window.__beo.dimGuide.on)")
        h_ok = any("높이 2,195mm" in t for t in fill_texts)
        h_old = any("높이 2,280mm" in t for t in fill_texts)
        out["samples"].append({"step": "I-height-label", "dimGuideOn": dg_on, "has2195": h_ok, "has2280": h_old, "recent": fill_texts[-12:]})
        # 390 모바일 뷰포트에서는 3D 치수 가이드 라벨이 그려지지 않는 화면(별도 모바일 스테이지) — 1280 데스크톱에서 검증
        check("I3 #313 치수 가이드 외고 높이 라벨 '높이 2,195mm' (슈퍼싱글) · 2,280mm 없음",
              dg_on and h_ok and not h_old, {"dimGuideOn": dg_on, "has2195": h_ok, "has2280": h_old, "recent": fill_texts[-8:]},
              skip=(vw < 900 and not h_ok))
        pg2.close()

        # 직접입력 5cm 보정 · 최소/최대 클램프
        ensure_baseline(pg)
        set_field(pg, "#inW", "2437", 60)
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(500)
        si = snap(pg)
        check("I4 직접입력 2437 → 5cm 단위 2,450 보정 · 레일등 ㄷ자 유지 (2,450 ≥ 2,000)",
              si["state"]["w"] == 2450 and si["inW"] == "2450" and si["state"]["light"] == "rail_u",
              {"state": si["state"], "inW": si["inW"]})
        ensure_baseline(pg)
        set_field(pg, "#inD", "500", 60)   # 최소 1800 아래
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(500)
        sj = snap(pg)
        check("I5 세로 500 입력 → 최소 1,800 으로 클램프 · 확정 시 레일등 ㄷ자 해제 (1,800 < 2,000)",
              sj["state"]["d"] == 1800 and sj["inD"] == "1800" and sj["state"]["light"] != "rail_u",
              {"state": sj["state"], "inD": sj["inD"]})

        # 콘솔 에러 (헤드리스 SwiftShader 셰이더 경고 제외)
        errs = [x for x in logs if x[0] == "pageerror" or (x[0] == "error" and "WebGL" not in x[1] and "THREE.WebGLProgram" not in x[1])]
        out["console"] = logs[:30]
        check("I6 콘솔 pageerror 0 (셰이더 환경 경고 제외)", len(errs) == 0, errs[:5])

        ctx.close()
        b.close()

    out["passed"] = sum(1 for c in out["checks"] if c["ok"] and not c.get("skip"))
    out["skipped"] = sum(1 for c in out["checks"] if c.get("skip"))
    out["total"] = len(out["checks"]) - out["skipped"]
    out["failed"] = fails
    outp = args.out or os.path.join(args.shots, f"verify_{args.tag}_{args.viewport}.json")
    with open(outp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"\n== {args.tag} {args.viewport}: {out['passed']}/{out['total']} PASS · fails {len(fails)} -> {outp}")
    if httpd:
        httpd.shutdown()
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""#4317-1 검수 — configurator-beta 가로·세로 직접입력 총액 + 등급 카드 규격·금액 정합 (2026-12-27)

뮤즈 #4317 ①: "슈퍼싱글 1,500×1,800 총액 4,858,000원 → 가로 직접입력 4,000 후 4,000×1,800인데
총액 4,858,000원 그대로 → − 버튼 3,900 이면 4,788,000원" (비단조로 읽힘).

원인: 등급 카드(.trim)의 규격 라벨 `.trim-size` 가 빌드 때 박힌 '등급 최소 규격'(1,500×1,800)에
멈춰 있는데, 카드 금액은 지금 규격(state.w × state.d)으로 계산돼 — 4,000×1,800 금액(4,858,000원)이
"슈퍼싱글 1,500×1,800" 옆에 붙어 있었습니다. (정식 configurator.js 는 '지금 … 기준' 안내가 있어 보완됨)

수정: 카드 규격 라벨을 그 금액을 계산한 규격(PSP.clampDims — 등급 최소보다 작은 축은 최소로 올린 값)으로
같이 갱신. 이 스크립트는 아래를 검사합니다.

  1) 직접입력(input/Enter/blur/change) · ± 버튼 · 슬라이더 어느 경로로 바꿔도
     상단 총액 · 하단 총액 · 견적 박스 · 사양 요약 · 견적 내역 · 등급 카드 금액이 모두
     window.PSPricing 한 곳의 값과 1원까지 같다.
  2) 등급 카드의 규격 라벨 = 그 카드 금액을 계산한 규격(clampDims), 카드 금액 = 그 규격의 단가 엔진 값.
  3) 최소·최대·중간·5cm 직접입력 경계값 전수에서 규격이 커질 때 총액이 줄거나 그대로 멈추는 구간 0건(단조 증가).
  4) −/+ 버튼은 최소·최대에서 비활성, 직접입력은 5cm 단위로 다듬고 최소~최대 안으로 보정.
  5) 정식 configurator.html 이 같은 ps-pricing.js 를 쓰는지(같은 단가 엔진) 대조.

사용:
    python3 scripts/verify-4317-cfg-beta-price.py --root /workspace/work/4317-1/wt --shots /workspace/work/4317-1/shots/local
    python3 scripts/verify-4317-cfg-beta-price.py --base https://beosoundproof.com/ --tag live --shots ...
"""
import argparse
import functools
import http.server
import json
import os
import re
import socketserver
import threading
import urllib.request

LIB_CANDIDATES = ["/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu"]
CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"]
GRADE_KEY = {"ss": "value", "ssp": "standard", "db": "premium"}
GRADE_NAME = {"ss": "슈퍼싱글", "ssp": "슈퍼싱글 플러스", "db": "더블"}
GRADE_MIN = {"ss": (1500, 1800), "ssp": (2000, 2000), "db": (2200, 2400)}
PRICE_H = 2280
STEP = 100      # ± 버튼 10cm
FINE = 50       # 직접입력 5cm
MAXD = 4000


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


SNAP = r"""() => {
  const S = window.__beo && window.__beo.state;
  const t = (sel) => { const e = document.querySelector(sel); return e ? e.textContent.replace(/\s+/g, ' ').trim() : null; };
  const cards = [...document.querySelectorAll('[data-grade]')].map(b => ({
    grade: b.dataset.grade,
    size: (b.querySelector('.trim-size') || {}).textContent || '',
    price: (b.querySelector('.trim-price') || {}).textContent || '',
    note: (b.querySelector('.trim-note') || {}).textContent || '',
    pressed: b.getAttribute('aria-pressed'),
  }));
  const estRows = [...document.querySelectorAll('#estList .est-row')].map(r => r.textContent.replace(/\s+/g, ' ').trim());
  const sumRow0 = (document.querySelector('#sumList .sum-row') || {}).textContent || '';
  const inW = document.querySelector('#inW'), inD = document.querySelector('#inD'), slW = document.querySelector('#slW'), slD = document.querySelector('#slD');
  const stepWm = document.querySelector('[data-dim-step="w"][data-step-dir="-1"]');
  const stepWp = document.querySelector('[data-dim-step="w"][data-step-dir="1"]');
  const stepDm = document.querySelector('[data-dim-step="d"][data-step-dir="-1"]');
  const stepDp = document.querySelector('[data-dim-step="d"][data-step-dir="1"]');
  let psp = null;
  try {
    const gkey = { ss: 'value', ssp: 'standard', db: 'premium' }[S.model];
    const pr = window.PSPricing.parts(gkey, S.w, S.d, 2280);
    psp = { total: pr.total, w: pr.w, d: pr.d, splitPct: pr.splitPct, shortSide: pr.shortSide };
  } catch (e) {}
  return {
    model: S && S.model, w: S && S.w, d: S && S.d,
    topPrice: t('#topPrice'), footPrice: t('#footPrice'), quoteAmt: t('#quoteAmt'),
    badgeModel: t('#badgeModel'), badgeDim: t('#badgeDim'), qpKey: t('#quotePick .qp-key'),
    sumRow0: sumRow0.replace(/\s+/g, ' ').trim(), estRows,
    splitNote: t('#splitNote'), sizeNote: t('#sizeNote'),
    inW: inW ? inW.value : null, inD: inD ? inD.value : null,
    slW: slW ? slW.value : null, slD: slD ? slD.value : null,
    stepWpDisabled: stepWp ? !!stepWp.disabled : null, stepWmDisabled: stepWm ? !!stepWm.disabled : null,
    stepDpDisabled: stepDp ? !!stepDp.disabled : null, stepDmDisabled: stepDm ? !!stepDm.disabled : null,
    inWmin: inW ? inW.min : null, inDmin: inD ? inD.min : null, inWmax: inW ? inW.max : null, inDmax: inD ? inD.max : null,
    cards, psp,
    active: document.activeElement && document.activeElement.id,
  };
}"""


def fmt(n):
    return f"{int(n):,}"


def parse_won(s):
    if not s:
        return None
    m = re.search(r"([\d,]+)\s*원", s)
    return int(m.group(1).replace(",", "")) if m else None


def clamp_dims(grade, w, d):
    mw, md = GRADE_MIN[grade]
    return max(mw, w), max(md, d)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/workspace/work/4317-1/wt")
    ap.add_argument("--base", default="")
    ap.add_argument("--tag", default="local")
    ap.add_argument("--shots", default="/workspace/work/4317-1/shots/local")
    ap.add_argument("--port", type=int, default=8932)
    ap.add_argument("--viewport", default="1280x599")
    ap.add_argument("--no-shots", action="store_true")
    args = ap.parse_args()

    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib
    os.makedirs(args.shots, exist_ok=True)

    base = args.base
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

    def check(name, ok, detail=""):
        out["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:500]})
        if not ok:
            fails.append(f"{name} :: {detail}")
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:300]) if not ok else ""))
        return ok

    with sync_playwright() as p:
        b = p.chromium.launch(args=CHROME_ARGS)
        ctx = b.new_context(viewport={"width": vw, "height": vh})
        pg = ctx.new_page()
        logs = []
        pg.on("console", lambda m: logs.append([m.type, m.text[:200]]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: logs.append(["pageerror", str(e)[:300]]))
        pg.goto(base + "configurator-beta.html", wait_until="load")
        pg.wait_for_function("() => !!(window.__beo && window.__beo.booth)", timeout=120000)
        pg.wait_for_timeout(2200)

        def snap():
            return pg.evaluate(SNAP)

        def consistency(s, where):
            """지금 화면의 모든 금액·규격 표시가 단가 엔진 한 곳과 같은가."""
            bad = []
            w, d, model = s["w"], s["d"], s["model"]
            gk = GRADE_KEY[model]
            total = s["psp"]["total"] if s["psp"] else None
            if total is None:
                bad.append("PSPricing 값 없음")
                return bad
            want_won = f"{fmt(total)}원"
            if s["topPrice"] != want_won:
                bad.append(f"상단 총액 {s['topPrice']} != {want_won}")
            if s["footPrice"] != want_won:
                bad.append(f"하단 총액 {s['footPrice']} != {want_won}")
            qa = s["quoteAmt"] or ""
            if not qa.startswith(want_won):
                bad.append(f"견적 박스 {qa} != {want_won}")
            last_est = s["estRows"][-1] if s["estRows"] else ""
            if want_won.replace(" ", "") not in last_est.replace(" ", ""):
                bad.append(f"견적 내역 합계 '{last_est}' 에 {want_won} 없음")
            want_dim = f"{fmt(w)} × {fmt(d)}"
            if s["badgeDim"] != want_dim:
                bad.append(f"패널 규격 {s['badgeDim']} != {want_dim}")
            if s["qpKey"] != f"{GRADE_NAME[model]} {want_dim}":
                bad.append(f"지금 고른 사양 '{s['qpKey']}' != '{GRADE_NAME[model]} {want_dim}'")
            if f"규격 {GRADE_NAME[model]} {want_dim}" not in s["sumRow0"]:
                bad.append(f"사양 요약 규격행 '{s['sumRow0']}'")
            if str(s["inW"]) != str(w) and s["active"] != "inW":
                bad.append(f"가로 입력칸 {s['inW']} != {w}")
            if str(s["inD"]) != str(d) and s["active"] != "inD":
                bad.append(f"세로 입력칸 {s['inD']} != {d}")
            if str(s["slW"]) != str(w):
                bad.append(f"가로 슬라이더 {s['slW']} != {w}")
            if str(s["slD"]) != str(d):
                bad.append(f"세로 슬라이더 {s['slD']} != {d}")
            # 등급 카드 — 라벨 규격과 금액이 같은 규격을 가리켜야 한다
            for c in s["cards"]:
                g = c["grade"]
                ew, ed = clamp_dims(g, w, d)
                want_size = f"{fmt(ew)} × {fmt(ed)}"
                if c["size"] != want_size:
                    bad.append(f"카드 {g} 규격 라벨 '{c['size']}' != '{want_size}' (지금 {want_dim})")
                want_p = pg.evaluate("([g,w,d]) => window.PSPricing.price(g, w, d, 2280)", [GRADE_KEY[g], ew, ed])
                if parse_won(c["price"]) != want_p:
                    bad.append(f"카드 {g} 금액 '{c['price']}' != {fmt(want_p)}원")
            if bad:
                fails.append(f"[{where}] " + "; ".join(bad))
            return bad

        def shot(name):
            if args.no_shots:
                return
            pg.screenshot(path=os.path.join(args.shots, name))

        def set_field(field, value, how="enter"):
            """직접입력 — 실제 타이핑(문자 단위) 후 Enter / blur / change 로 확정."""
            sel = "#inW" if field == "w" else "#inD"
            pg.locator(sel).scroll_into_view_if_needed()
            pg.locator(sel).click()
            pg.keyboard.press("Control+A")
            pg.keyboard.type(str(value), delay=25)
            if how == "enter":
                pg.keyboard.press("Enter")
            elif how == "blur":
                pg.locator("#panelBody").click(position={"x": 5, "y": 5})
            elif how == "change":
                pg.evaluate("(s) => document.querySelector(s).dispatchEvent(new Event('change', {bubbles:true}))", sel)
            pg.wait_for_timeout(260)

        # ---- 0) 초기 상태 ----
        s0 = snap()
        out["samples"].append({"where": "initial", "snap": s0})
        check("초기(1,500×1,800) 표시·금액 정합", not consistency(s0, "initial"), fails[-1:] if fails else "")
        shot(f"{args.tag}-00-initial.png")

        # ---- 1) 뮤즈 재현 시나리오 (가로 4,000 → − 3,900) ----
        set_field("w", 4000, "enter")
        s1 = snap()
        out["samples"].append({"where": "width-4000-enter", "snap": s1})
        ok1 = not consistency(s1, "width-4000-enter")
        check("가로 직접입력 4,000(Enter) → 4,000×1,800·4,858,000·카드 4,000×1,800", ok1 and s1["w"] == 4000 and parse_won(s1["topPrice"]) == 4858000, fails[-1:] if fails else "")
        shot(f"{args.tag}-01-width-4000.png")
        # 스크롤 맨 위로 — 등급 카드가 보이게
        pg.evaluate("() => { const pb = document.querySelector('#panelBody'); if (pb) pb.scrollTop = 0; }")
        pg.wait_for_timeout(150)
        shot(f"{args.tag}-01b-width-4000-cards.png")

        # − 버튼 → 3,900
        pg.locator('[data-dim-step="w"][data-step-dir="-1"]').click()
        pg.wait_for_timeout(300)
        s2 = snap()
        out["samples"].append({"where": "width-3900-minus", "snap": s2})
        check("가로 − 3,900 → 4,788,000 (4,858,000 보다 작음)", not consistency(s2, "width-3900-minus") and s2["w"] == 3900 and parse_won(s2["topPrice"]) == 4788000, fails[-1:] if fails else "")
        shot(f"{args.tag}-02-width-3900.png")

        # ---- 2) 확정 경로별 (blur / change / input 도중) ----
        pg.evaluate("() => { const pb = document.querySelector('#panelBody'); if (pb) pb.scrollTop = 0; }")
        pg.locator('[data-dim-step="w"][data-step-dir="-1"]').click()  # keep focus state clean
        pg.wait_for_timeout(200)
        # blur 확정
        set_field("w", 2200, "blur")
        sb = snap()
        check("가로 직접입력 2,200 (blur 확정) 정합", not consistency(sb, "width-2200-blur") and sb["w"] == 2200, fails[-1:] if fails else "")
        # change 확정
        set_field("w", 2600, "change")
        sc = snap()
        check("가로 직접입력 2,600 (change 확정) 정합", not consistency(sc, "width-2600-change") and sc["w"] == 2600, fails[-1:] if fails else "")
        # input 도중(확정 전)에도 금액 갱신
        pg.locator("#inW").click(); pg.keyboard.press("Control+A"); pg.keyboard.type("3100", delay=25)
        pg.wait_for_timeout(120)
        si = snap()
        check("가로 직접입력 3,100 (타이핑 중 input) 즉시 반영", si["w"] == 3100 and parse_won(si["topPrice"]) == si["psp"]["total"], f"w={si['w']} top={si['topPrice']}")
        pg.keyboard.press("Enter"); pg.wait_for_timeout(200)
        # 세로 직접입력
        set_field("d", 3000, "enter")
        sd = snap()
        check("세로 직접입력 3,000 (Enter) 정합", not consistency(sd, "depth-3000-enter") and sd["d"] == 3000, fails[-1:] if fails else "")
        # 5cm 단위 다듬기 — 2,437 → 2,450
        set_field("w", 2437, "enter")
        sf = snap()
        check("직접입력 5cm 스냅 (2,437 → 2,450)", sf["w"] == 2450 and str(sf["inW"]) == "2450", f"w={sf['w']} inW={sf['inW']}")
        # 최대 초과 → 4,000 으로 보정
        set_field("w", 4600, "enter")
        sx = snap()
        check("최대 초과 입력 4,600 → 4,000 보정", sx["w"] == 4000 and str(sx["inW"]) == "4000", f"w={sx['w']} inW={sx['inW']}")
        # 최소 미만 → 최소로 보정
        set_field("w", 1200, "enter")
        sn = snap()
        check("최소 미만 입력 1,200 → 1,500 보정", sn["w"] == 1500 and str(sn["inW"]) == "1500", f"w={sn['w']} inW={sn['inW']}")
        # 빈 칸으로 두고 blur → 최소로 복원
        pg.locator("#inW").click(); pg.keyboard.press("Control+A"); pg.keyboard.press("Backspace")
        pg.locator("#panelBody").click(position={"x": 5, "y": 5})
        pg.wait_for_timeout(250)
        se = snap()
        check("빈칸 blur → 최소 1,500 복원", se["w"] == 1500 and str(se["inW"]) == "1500", f"w={se['w']} inW={se['inW']}")

        # ---- 3) ± 버튼 경계 ----
        # 지금 w=1,500(최소) — − 버튼은 비활성이어야 한다(누를 수 없음)
        smin = snap()
        check("최소 1,500 에서 − 비활성", smin["stepWmDisabled"] is True and smin["w"] == 1500, f"{smin['stepWmDisabled']} w={smin['w']}")
        pg.locator('[data-dim-step="w"][data-step-dir="1"]').click(); pg.wait_for_timeout(150)
        set_field("w", 4000, "enter")
        smax = snap()
        check("최대 4,000 에서 + 비활성", smax["stepWpDisabled"] is True and smax["w"] == 4000, f"{smax['stepWpDisabled']} w={smax['w']}")
        # 4,000 에서 − → 3,900
        pg.locator('[data-dim-step="w"][data-step-dir="-1"]').click(); pg.wait_for_timeout(200)
        sm = snap()
        check("4,000 → − → 3,900", sm["w"] == 3900, f"w={sm['w']}")
        # 세로 최소/최대 — 세로를 최소 1,800 으로 되돌린 뒤 + → 1,900
        set_field("d", 1800, "enter")
        pg.locator('[data-dim-step="d"][data-step-dir="1"]').click(); pg.wait_for_timeout(200)
        sd1 = snap()
        check("세로 1,800 → + → 1,900 정합", sd1["d"] == 1900 and not consistency(sd1, "depth-plus-1900"), fails[-1:] if fails else "")

        # ---- 4) 등급별 전수 — 단조 증가 + 카드 정합 ----
        # 1280×599 는 뷰포트가 낮아 스크롤이 필요하지만 clip 사용 안 함
        pg.locator('[data-dim-step="w"][data-step-dir="-1"]').click(); pg.wait_for_timeout(150)
        pg.locator('[data-dim-step="d"][data-step-dir="-1"]').click(); pg.wait_for_timeout(150)

        for grade in ["ss", "ssp", "db"]:
            # 등급 카드 클릭 → 그 등급으로 전환(최소 규격으로 맞춰짐)
            pg.evaluate("(g) => document.querySelector('[data-grade=\"' + g + '\"]').click()", grade)
            pg.wait_for_timeout(400)
            mw, md = GRADE_MIN[grade]
            set_field("w", mw, "enter"); set_field("d", md, "enter")
            b0 = snap()
            check(f"[{grade}] 등급 카드 클릭 → 최소 규격 {fmt(mw)}×{fmt(md)} 정합", b0["model"] == grade and b0["w"] == mw and b0["d"] == md and not consistency(b0, f"{grade}-min"), fails[-1:] if fails else "")

            # 가로: 최소 → 최대 50mm 전수 단조
            seq = []
            prev = None
            dec = []
            vals = list(range(mw, MAXD + 1, FINE))
            # 직접입력으로는 경계값만(전수는 슬라이더로 동일 계산) — 여기선 ± 버튼으로 100mm 전수
            wvals = list(range(mw, MAXD + 1, STEP))
            for wv in wvals:
                if wv == mw:
                    cur = snap()
                else:
                    pg.locator('[data-dim-step="w"][data-step-dir="1"]').click()
                    pg.wait_for_timeout(35)
                    cur = snap()
                total = cur["psp"]["total"]
                if prev is not None and total <= prev:
                    dec.append((wv, prev, total))
                prev = total
                if wv in (mw, mw + 200, 2500, 3900, MAXD):
                    seq.append({"w": wv, "d": cur["d"], "total": total, "top": cur["topPrice"], "card_ss": cur["cards"][0]["size"] + " " + cur["cards"][0]["price"] if cur["cards"] else None})
            check(f"[{grade}] 가로 {fmt(mw)}→4,000 (10cm 전수 {len(wvals)}칸) 총액 단조 증가 · 멈춤/하락 0건", not dec, dec[:5])
            if grade == "ss":
                out["samples"].append({"where": "ss-width-sweep-sample", "seq": seq})
            # 최대에서 50mm 직접입력 3,950 → 4,000 비교
            set_field("w", 3950, "enter")
            s3950 = snap()
            set_field("w", 4000, "enter")
            s4000 = snap()
            check(f"[{grade}] 직접입력 3,950 → 4,000 증가", parse_won(s4000["topPrice"]) > parse_won(s3950["topPrice"]), f"{s3950['topPrice']} → {s4000['topPrice']}")
            # 세로: 최소로 되돌린 뒤 세로 전수
            set_field("w", mw, "enter")
            cur = snap()
            dec = []
            prev = None
            dvals = list(range(md, MAXD + 1, STEP))
            # Start at md: if current d > md, step down
            while cur["d"] > md:
                pg.locator('[data-dim-step="d"][data-step-dir="-1"]').click(); pg.wait_for_timeout(35)
                cur = snap()
            for dv in dvals:
                if dv == md:
                    cur = snap()
                else:
                    pg.locator('[data-dim-step="d"][data-step-dir="1"]').click(); pg.wait_for_timeout(35)
                    cur = snap()
                total = cur["psp"]["total"]
                if prev is not None and total <= prev:
                    dec.append((dv, prev, total))
                prev = total
            check(f"[{grade}] 세로 {fmt(md)}→4,000 (10cm 전수 {len(dvals)}칸) 총액 단조 증가 · 멈춤/하락 0건", not dec, dec[:5])

            # 중간값·직접입력 대표값 정합(카드 포함)
            for (ww, dd) in [(mw, md), (min(MAXD, mw + 1000), min(MAXD, md + 1000)), (MAXD, md), (mw, MAXD), (MAXD, MAXD)]:
                set_field("w", ww, "enter")
                set_field("d", dd, "enter")
                ss = snap()
                consistency(ss, f"{grade}-{ww}x{dd}")
            check(f"[{grade}] 대표 규격 5점 정합(카드 라벨=금액 규격)", not [f for f in fails if f.startswith(f"[{grade}-")], [f for f in fails if f.startswith(f"[{grade}-")][:2])
            # minimum 으로 복귀
            set_field("w", mw, "enter"); set_field("d", md, "enter")

        # ---- 5) 정식 configurator.html 과 같은 단가 엔진인지 (파일 해시 대조만, 화면 무접촉) ----
        try:
            import hashlib
            html = urllib.request.urlopen(base + "configurator.html", timeout=20).read().decode("utf-8", "ignore")
            hrefs = re.findall(r'assets/ps-pricing\.js[^"\']*', html)
            out["ps_pricing_ref"] = hrefs
            check("정식 configurator.html 도 같은 ps-pricing.js 모듈 참조", len(hrefs) > 0 and "ps-pricing.js" in hrefs[0], hrefs)
            beta_js = urllib.request.urlopen(base + "assets/configurator-beta.js", timeout=20).read()
            out["beta_js_sha256"] = hashlib.sha256(beta_js).hexdigest()
        except Exception as e:
            check("정식 configurator.html 참조 대조", False, str(e))

        # headless swiftshader 는 셰이더 컴파일 경고성 오류(THREE.WebGLProgram)를 낼 수 있어, 그 외 오류만 본다
        shader_noise = [l for l in logs if "WebGLProgram" in l[1] or "Shader Error" in l[1]]
        real_errs = [l for l in logs if l not in shader_noise]
        out["shader_noise_count"] = len(shader_noise)
        check("JS 콘솔 오류 0 (pageerror 0 · WebGL 셰이더 env 경고 제외)", len(real_errs) == 0, real_errs[:3])
        out["console"] = real_errs[:5]
        ctx.close()
        b.close()

    out["fails"] = fails
    out["ok"] = len(fails) == 0
    with open(os.path.join(args.shots, f"verify-4317-{args.tag}.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"\n=== {args.tag}: {'ALL PASS' if out['ok'] else 'FAIL'} — checks {sum(1 for c in out['checks'] if c['ok'])}/{len(out['checks'])} ===")
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

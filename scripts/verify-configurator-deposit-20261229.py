#!/usr/bin/env python3
"""3D 시뮬레이터 계약금 = 기본 트림 50% 통일 검수 (2026-12-29 · dev #4664 · 대표 승인 #4658)

정액(150/200/250만) 폐지 → 계약금은 항상 '기본 트림(옵션 추가 전) 가격의 50%'.
정본 공식 assets/beo-pay-math.js BEO_PAY.depositOf(base) = Math.floor(base / 2),
checkout-beta.html depOfBase(base) 와 1원 단위까지 같은 공식.

이 스크립트가 확인하는 것 (390×844 · Playwright + swiftshader):
  1. 기본 슈퍼싱글 1500×1800 — #pzDep 1,550,000원 (기본가 3,100,000원의 50%)
  2. ?gr=ssp&w=3000&d=3000 — #pzDep 3,770,500원 (기본가 7,541,000원의 50%)
  3. 03 시그니처(+120,000원)를 골라도 계약금은 1,550,000원 유지 · 잔금만 1,670,000원
  4. 결제 이동(goCheckout) — sessionStorage · URL 의 dep 가 3D 표시와 같은 값
  5. checkout-beta.html 이 3D 와 같은 계약금(3,770,500원)을 표시 — 점프 0
  6. 정식 configurator.html 도 같은 값
  7. BEO_PAY.depositOf 정본 로드 · 콘솔 오류 0

사용:
  python3 scripts/verify-configurator-deposit-20261229.py --root . --tag after
  python3 scripts/verify-configurator-deposit-20261229.py --base https://beosoundproof.com/ --tag live
"""
import argparse, asyncio, functools, http.server, json, os, socketserver, threading

LIB_CANDIDATES = ["/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu"]
CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"]

from playwright.async_api import async_playwright


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


READ_DOM = r"""() => {
  const t = sel => { const e = document.querySelector(sel); return e ? e.textContent.replace(/\s+/g, ' ').trim() : null; };
  const baseRow = [...document.querySelectorAll('#estList .est-row')].find(r => (r.querySelector('dt') || {}).textContent.indexOf('부스 기본') >= 0);
  return {
    dep: t('#pzDep'),
    base: baseRow ? baseRow.querySelector('dd').textContent.trim() : null,
    total: t('#quoteAmt'),
    foot: t('#footWon'),
    note: t('#payZone .pz-note'),
    beoPay: !!(window.BEO_PAY && window.BEO_PAY.depositOf),
    beoPayDep: (window.BEO_PAY && window.BEO_PAY.depositOf) ? window.BEO_PAY.depositOf(7541000) : null,
    model: (typeof state !== 'undefined') ? state.model : null
  };
}"""

READ_STORAGE = r"""() => {
  try { const d = JSON.parse(sessionStorage.getItem('beo_checkout_from_3d') || 'null'); return d ? { total: d.total, deposit: d.deposit, balance: d.balance, tier: d.tier, w: d.w, d: d.d } : null; }
  catch (e) { return null; }
}"""


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/workspace/beosoundproof")
    ap.add_argument("--base", default="")
    ap.add_argument("--tag", default="after")
    ap.add_argument("--port", type=int, default=8951)
    args = ap.parse_args()

    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib

    httpd = None
    base = args.base.rstrip("/") + "/" if args.base else ""
    if not base:
        httpd = Server(("127.0.0.1", args.port), functools.partial(Quiet, directory=args.root))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{args.port}/"

    R = {"tag": args.tag, "base": base, "checks": [], "measure": {}}

    def chk(name, ok, detail=""):
        R["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
        print(("  PASS  " if ok else "  FAIL  ") + name + ("  " + detail if detail else ""))

    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=CHROME_ARGS)
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        pg = await ctx.new_page()
        logs = []
        pg.on("console", lambda m: logs.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda e: logs.append("PAGEERROR " + str(e)))

        async def open_cfg(page, query=""):
            await pg.goto(base + page + query, wait_until="load", timeout=60000)
            await pg.wait_for_function("() => !!window.__beo", timeout=60000)
            await pg.wait_for_timeout(700)
            return await pg.evaluate(READ_DOM)

        # ---------- 1. 기본 슈퍼싱글 1500×1800 ----------
        d1 = await open_cfg("configurator-beta.html")
        R["measure"]["ss-default"] = d1
        chk("1a 기본 ss 1500×1800 — 기본가 3,100,000원", d1["base"] == "3,100,000원", str(d1["base"]))
        chk("1b 기본 ss 1500×1800 — 계약금 #pzDep 1,550,000원 (정액 1,500,000 아님)", d1["dep"] == "1,550,000원", str(d1["dep"]))
        chk("1c BEO_PAY.depositOf 정본 로드 · 7,541,000 → 3,770,500", d1["beoPay"] and d1["beoPayDep"] == 3770500, f"loaded={d1['beoPay']} dep={d1['beoPayDep']}")
        chk("1d 기본 ss 잔금 = 3,100,000 − 1,550,000 = 1,550,000원", (d1["note"] or "").startswith("잔금 1,550,000원"), str(d1["note"]))

        # ---------- 3. 03 시그니처(+120,000원) — 계약금은 오르지 않는다 ----------
        await pg.evaluate("() => document.querySelector('[data-strim=\"signature\"]').click()")
        await pg.wait_for_timeout(600)
        d3 = await pg.evaluate(READ_DOM)
        R["measure"]["ss-signature"] = d3
        chk("3a 03 시그니처 — 총액 3,220,000원 (+120,000)", "3,220,000" in (d3["total"] or ""), str(d3["total"]))
        chk("3b 03 시그니처 — 계약금 1,550,000원 유지 (옵션 추가금으로 오르지 않음)", d3["dep"] == "1,550,000원", str(d3["dep"]))
        chk("3c 03 시그니처 — 잔금 1,670,000원 (3,220,000 − 1,550,000)", (d3["note"] or "").startswith("잔금 1,670,000원"), str(d3["note"]))
        await pg.evaluate("() => document.querySelector('[data-strim=\"plain\"]').click()")
        await pg.wait_for_timeout(300)

        # ---------- 2. ?gr=ssp&w=3000&d=3000 ----------
        d2 = await open_cfg("configurator-beta.html", "?gr=ssp&w=3000&d=3000")
        R["measure"]["ssp-3000x3000"] = d2
        chk("2a ssp 3000×3000 — 기본가 7,541,000원", d2["base"] == "7,541,000원", str(d2["base"]))
        chk("2b ssp 3000×3000 — 계약금 #pzDep 3,770,500원 (정액 2,000,000 아님)", d2["dep"] == "3,770,500원", str(d2["dep"]))

        # ---------- 4. 결제 이동 — sessionStorage · URL dep ----------
        captured = {"url": None}

        async def block_checkout(route):
            captured["url"] = route.request.url
            await route.fulfill(status=204, body="")
        await pg.route("**/checkout-beta.html*", block_checkout)
        await pg.evaluate("() => { const b = document.querySelector('[data-checkout-3d]'); if (b) b.click(); }")
        await pg.wait_for_timeout(600)
        st = await pg.evaluate(READ_STORAGE)
        R["measure"]["handoff-storage"] = st
        R["measure"]["handoff-url"] = captured["url"]
        dep_in_url = None
        if captured["url"] and "dep=" in captured["url"]:
            from urllib.parse import urlparse, parse_qs
            dep_in_url = parse_qs(urlparse(captured["url"]).query).get("dep", [None])[0]
        chk("4a 결제 이동 sessionStorage.deposit = 3,770,500", bool(st) and st["deposit"] == 3770500, str(st))
        chk("4b 결제 이동 URL dep=3770500", dep_in_url == "3770500", str(dep_in_url))
        chk("4c 결제 이동 잔금 = 총액 − 3,770,500 (0 이상)", bool(st) and st["balance"] == max(0, (st["total"] or 0) - 3770500), str(st and st["balance"]))
        await pg.unroute("**/checkout-beta.html*", block_checkout)

        # ---------- 5. checkout-beta.html 대조 — 같은 금액인지 ----------
        await pg.goto(base + "checkout-beta.html?from=3d&tier=ssp&w=3000&d=3000&total=7541000&dep=3770500", wait_until="load", timeout=60000)
        await pg.wait_for_timeout(800)
        ck = await pg.evaluate(r"""() => {
          const t = sel => { const e = document.querySelector(sel); return e ? e.textContent.replace(/\s+/g, ' ').trim() : null; };
          return { p3dDep: t('#p3dDep'), bar: t('#barWon') };
        }""")
        R["measure"]["checkout-beta"] = ck
        chk("5 checkout-beta.html 계약금 = 3D #pzDep 와 같은 3,770,500원 (점프 0)", (ck.get("p3dDep") or "").replace(" ", "") == "3,770,500원", str(ck))

        # ---------- 6. 정식 configurator.html ----------
        d6 = await open_cfg("configurator.html", "?gr=ssp&w=3000&d=3000")
        R["measure"]["live-ssp-3000x3000"] = d6
        chk("6 정식 configurator.html ssp 3000×3000 — 계약금 3,770,500원", d6["dep"] == "3,770,500원", str(d6["dep"]))

        chk("7 콘솔·페이지 오류 0", not logs, str(logs[:3]))
        await b.close()

    npass = sum(1 for c in R["checks"] if c["ok"])
    n = len(R["checks"])
    print(f"\n[{args.tag}] {npass}/{n} PASS")
    out = f"/workspace/shots/configurator-smooth-20261229/deposit-report-{args.tag}.json"
    try:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(R, fh, ensure_ascii=False, indent=2)
        print("report:", out)
    except Exception as e:
        print("report skip:", e)
    if httpd:
        httpd.shutdown()
    raise SystemExit(0 if npass == n else 1)


if __name__ == "__main__":
    asyncio.run(main())

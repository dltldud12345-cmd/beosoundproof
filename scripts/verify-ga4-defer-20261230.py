#!/usr/bin/env python3
"""GA4 gtag.js·당근 픽셀 지연 로딩 정적 검증 (2026-12-30 · 4개 페이지).

대상 (충돌 0 · 이번 PR 범위): quote.html · clinic.html · relocation.html · privacy.html
  · PG 심사 보호로 checkout.html · terms.html 은 무접촉(변경하지 않았는지 확인만)
  · index · options · care-beta · configurator* · Draft #269 무접촉

검사 항목
1. head/문서에 `gtag/js` 즉시 로드(`<script async src=…/gtag/js`) 없음 — 로더는 1곳에서만 지연 주입
2. `dataLayer` 스텁 · `gtag('js'…)` · `gtag('config', 'G-R6BJY75WQN')` 는 그대로(이벤트 유실 0)
3. 로더: `requestIdleCallback(loadGtag, { timeout: 2500 })` · 폴백 `setTimeout(loadGtag, 1200)` ·
   `fetchpriority="low"` · `visibilitychange`(hidden → 즉시 로드) · `__beoGtagLoaded` 중복 가드
4. quote.html·relocation.html: 당근 픽셀도 같은 스케줄러로 지연
   (`requestIdleCallback(loadKarrot…` · `setTimeout(loadKarrot, 1200)` · `fetchpriority="low"`),
   스텁 queue 에 `init(id)`·`track('ViewPage')` 는 스크립트 주입보다 먼저 예약
5. 무접촉 확인: checkout.html·terms.html 에는 `<script async src="…/gtag/js` 가 그대로 남아 있다
   (PG 심사 보호 — 이 PR 에서 손대지 않음)

사용
    python3 scripts/verify-ga4-defer-20261230.py            # 로컬 저장소 검사
    python3 scripts/verify-ga4-defer-20261230.py --json
종료 코드: 0 = PASS, 1 = FAIL
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ("quote.html", "clinic.html", "relocation.html", "privacy.html")
KARROT_PAGES = ("quote.html", "relocation.html")
NO_TOUCH_ASYNC = ("checkout.html", "terms.html")
GTAG_ASYNC = '<script async src="https://www.googletagmanager.com/gtag/js?id=G-R6BJY75WQN"></script>'


def checks_for(name, text):
    out = []

    def chk(cid, ok, detail=""):
        out.append({"page": name, "id": cid, "ok": bool(ok), "detail": detail})

    chk("head-stub", "window.dataLayer = window.dataLayer || [];" in text and "function gtag(){dataLayer.push(arguments);}" in text)
    chk("gtag-config", "gtag('config', 'G-R6BJY75WQN');" in text and "gtag('js', new Date());" in text)
    chk("no-async-tag", GTAG_ASYNC not in text and not re.search(r"<script[^>]+async[^>]+googletagmanager\.com/gtag/js", text))
    chk("gtag-url-once", text.count("googletagmanager.com/gtag/js") == 1,
        f"count={text.count('googletagmanager.com/gtag/js')}")
    chk("loader-ric", "requestIdleCallback(loadGtag, { timeout: 2500 })" in text)
    chk("loader-fallback-1200", "setTimeout(loadGtag, 1200)" in text)
    chk("loader-low-priority", "s.setAttribute('fetchpriority', 'low');" in text)
    chk("loader-visibilitychange",
        "document.addEventListener('visibilitychange', function () {" in text
        and "if (document.visibilityState === 'hidden') loadGtag();" in text)
    chk("loader-guard", "window.__beoGtagLoaded" in text)
    # 로더가 load 이후로 미뤄졌는지 (load 이벤트 바인딩 + readyState complete 처리)
    chk("loader-after-load",
        "window.addEventListener('load', schedule, { once: true })" in text
        and "if (document.readyState === 'complete') schedule();" in text)

    if name in KARROT_PAGES:
        chk("karrot-ric", "requestIdleCallback(loadKarrot, { timeout: 2500 })" in text)
        chk("karrot-fallback-1200", "setTimeout(loadKarrot, 1200)" in text)
        chk("karrot-low-priority", text.count("s.setAttribute('fetchpriority', 'low');") >= 2)
        chk("karrot-no-immediate-inject", "f && f.parentNode ? f.parentNode.insertBefore(s, f)" not in text)
        chk("karrot-stub-queue-before-load",
            text.find("w.karrotPixel.track('ViewPage');") < text.find("function loadKarrot()")
            and "var k = { stub: true, queue: [] };" in text)
        chk("karrot-visibilitychange", "if (d.visibilityState === 'hidden') loadKarrot();" in text)
        chk("karrot-url-once", text.count("karrot-pixel.business.daangn.com/karrot-pixel.js") == 1,
            f"count={text.count('karrot-pixel.business.daangn.com/karrot-pixel.js')}")
    else:
        chk("no-karrot", "karrot-pixel.business.daangn.com" not in text)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    results = []
    for pg in PAGES:
        with open(os.path.join(ROOT, pg), encoding="utf-8") as fh:
            results += checks_for(pg, fh.read())
    for pg in NO_TOUCH_ASYNC:
        with open(os.path.join(ROOT, pg), encoding="utf-8") as fh:
            text = fh.read()
        results.append({"page": pg, "id": "no-touch-pg-review", "ok": GTAG_ASYNC in text,
                        "detail": "PG 심사 보호 — gtag async 태그 그대로" if GTAG_ASYNC in text else "변경됨!"})
    # quote.html 대표 시공 컷은 첫 화면 밖(390px y≈3869) → preload 하지 않는다
    with open(os.path.join(ROOT, "quote.html"), encoding="utf-8") as fh:
        q = fh.read()
    results.append({"page": "quote.html", "id": "no-hero-preload", "ok": 'rel="preload" as="image"' not in q,
                    "detail": "첫 화면 밖 lazy 이미지 선반입 없음"})

    fails = [r for r in results if not r["ok"]]
    if args.json:
        print(json.dumps({"total": len(results), "fail": len(fails), "results": results}, ensure_ascii=False, indent=1))
    else:
        for r in results:
            print(("✅" if r["ok"] else "❌"), f"{r['page']} · {r['id']}", (r["detail"] or ""))
        print(f"\nRESULT: {'PASS' if not fails else 'FAIL'} — {len(results)-len(fails)}/{len(results)}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""care-beta 확정 사양 — 외경 · 내경 행 분리 · mm 고립 줄바꿈 0 (2026-12-28 #53290 · #53293).

verify-care-allinone-20261227.py 의 모의 Supabase/서버를 그대로 재사용한다(실제 DB 쓰기 0 · 가명 고객A).

  1) 확정 사양 카드(CONFIRMED SPECIFICATION) — 외경 1,300 × 2,000 × 1,750 mm(가로 × 세로 × 외고) 와
     내경 1,080 × 1,780 mm(가로 × 세로) 가 각각 별도 행 · 내경 텍스트가 외경 행에 섞이지 않는다
  2) 접힘 목록(확정 사양 보기) · 구형 요약 카드 · 제작 전 최종 확인 ① 줄 — 같은 기준으로 외경 / 내경 분리
  3) 390×844 · 375×812 · 360×780 — mm/㎜ 만 홀로 줄바꿈되는 줄 0건 · 가로 넘침 0 · 콘솔 오류 0
     대표님 아이폰 캡처(#53290 · #53293) 상태(입금 확인 전 · 옵션 미선택 · 저층 외고 1,750) 재현 캡처

사용:
    python3 scripts/verify-care-spec-inner-outer-20261228.py --shots /workspace/shots/care-spec-split-20261228
"""
import argparse
import functools
import importlib.util
import json
import os
import sys
import threading
import time
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
_spec = importlib.util.spec_from_file_location("allin_verify", os.path.join(HERE, "verify-care-allinone-20261227.py"))
ALLIN = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ALLIN)

from playwright.sync_api import sync_playwright  # noqa: E402

PORT = int(os.environ.get("BEO_CARE_SPEC_PORT", "8895"))
SHOTS_DEFAULT = "/workspace/shots/care-spec-split-20261228"
PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print("PASS  " + name + ("  — " + str(detail) if detail else ""))
    else:
        FAIL.append(name)
        print("FAIL  " + name + ("  — " + str(detail) if detail else ""))


# 줄 단위 토큰 분해 — 같은 시각적 줄에 있는 글자 토큰을 모아 "줄 목록"으로 돌려주고,
# mm / ㎜ 만 홀로 남은 줄(고립 줄바꿈)을 orphans 로 뽑는다.
LINES_JS = r"""
(sel) => {
  function tokenLines(el) {
    const lines = [];
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null);
    let n;
    while ((n = walker.nextNode())) {
      const txt = n.nodeValue || '';
      const re = /\S+/g; let m;
      while ((m = re.exec(txt))) {
        const r = document.createRange();
        r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
        const rects = r.getClientRects();
        if (!rects.length) continue;
        const top = Math.round(rects[0].top);
        let line = lines.find(l => Math.abs(l.top - top) <= 2);
        if (!line) { line = { top: top, parts: [] }; lines.push(line); }
        line.parts.push(m[0]);
      }
    }
    lines.sort((a, b) => a.top - b.top);
    return lines.map(l => l.parts.join(' '));
  }
  const out = [];
  document.querySelectorAll(sel).forEach(el => {
    if (el.closest('[hidden]') || el.hidden) return;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return;
    const lines = tokenLines(el);
    const orphans = lines.filter(l => /^(mm|㎜)$/i.test(l.trim()));
    out.push({ id: el.id || el.className || el.tagName, text: (el.innerText || '').replace(/\n/g, ' | ').slice(0, 200),
               lines: lines, orphans: orphans });
  });
  return out;
}
"""

# nowrap 치수(.ai-dim)가 부모 칸을 넘는지 — 넘치면 가로 스크롤/잘림의 원인
DIM_FIT_JS = r"""
() => {
  const bad = [];
  document.querySelectorAll('.ai-dim').forEach(el => {
    if (el.closest('[hidden]')) return;
    const r = el.getBoundingClientRect();
    if (!r.width) return;
    const p = el.closest('dd, .s-v, b, span') || el.parentElement;
    const pr = p.getBoundingClientRect();
    if (r.right > pr.right + 1 || r.left < pr.left - 1) {
      bad.push({ id: el.id || el.className, right: Math.round(r.right), boxRight: Math.round(pr.right),
                 text: (el.textContent || '').slice(0, 60) });
    }
  });
  return bad;
}
"""

ROWS_JS = r"""
() => {
  const rows = Array.from(document.querySelectorAll('#aiSpec .ai-rows > .ai-r'))
    .filter(r => !r.hidden && r.getBoundingClientRect().height > 0)
    .map(r => ({
      dt: (r.querySelector('dt') || {}).textContent.trim(),
      dd: ((r.querySelector('dd') || {}).innerText || '').replace(/\s+/g, ' ').trim(),
      dim: ((r.querySelector('.ai-dim') || {}).textContent || '').trim(),
    }));
  return rows;
}
"""

SPEC_ROWS_JS = r"""
() => Array.from(document.querySelectorAll('#specRows .row')).map(r => ({
  dt: (r.querySelector('dt') || {}).textContent.trim(),
  dd: ((r.querySelector('dd') || {}).innerText || '').replace(/\s+/g, ' ').trim(),
}))
"""

SUMMARY_ROWS_JS = r"""
() => Array.from(document.querySelectorAll('#summaryBox .s-row')).map(r => ({
  k: (r.querySelector('.s-k') || {}).textContent.trim(),
  v: ((r.querySelector('.s-v') || {}).innerText || '').replace(/\s+/g, ' ').trim(),
}))
"""


def norm(s):
    return " ".join(str(s).split())


def orphans_of(snap):
    return [(x["id"], o) for x in snap for o in x["orphans"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=SHOTS_DEFAULT)
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)

    def shot(n):
        return os.path.join(args.shots, n)

    handler = functools.partial(ALLIN.Quiet, directory=ROOT)
    httpd = ALLIN.Server(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        try:
            # ---------- 0) care-admin → 올인원 링크 복사 (기존 검증 스크립트와 같은 모의 응답) ----------
            ctxA, pgA, recA = ALLIN.new_page(browser, 390, 844)
            pgA.goto(base + "care-admin.html", wait_until="load")
            pgA.wait_for_selector('[data-kpi="paid"]', timeout=9000)
            time.sleep(0.4)
            pgA.click('[data-kpi="paid"]'); time.sleep(0.3)
            pgA.click(f'[data-fold="{ALLIN.Q_PAID}"]'); time.sleep(0.5)
            ALLIN.in_card(pgA, ALLIN.Q_PAID, "[data-allincopy]").click(); time.sleep(0.4)
            link = pgA.evaluate("() => window.__lastCopy || ''")
            ctxA.close()
            check("S0 올인원 링크 확보 (care-beta.html?token=…&c=… · 고객A · 1,300×2,000×1,750 · 문 폭 600)",
                  "care-beta.html?token=" + ALLIN.TOKEN_PAID in link and "&c=" in link, f"길이 {len(link)}")

            # ---------- 1) 입금 확인 완료 · 옵션 선택 완료 고객 (390 · 360) — 스펙 카드 + 접힘 목록 + 최종 확인 시트 ----------
            for vw, vh in ((390, 844), (360, 780)):
                ctx, pg, rec = ALLIN.new_page(browser, vw, vh)
                pg.goto(base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + parse_qs(urlparse(link).query)["c"][0] + "&p4=" + ALLIN.CASE_P4, wait_until="load")
                pg.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
                time.sleep(0.4)
                rows = pg.evaluate(ROWS_JS)
                dts = [r["dt"] for r in rows]
                exp_size = "1,300 × 2,000 × 1,750 mm 가로 × 세로 × 외고"
                exp_inner = "1,080 × 1,780 mm 가로 × 세로"
                by_dt = {r["dt"]: r["dd"] for r in rows}
                check(f"S1[{vw}] 확정 사양 카드 — 외경 행 「{exp_size}」 · 내경 행 「{exp_inner}」 별도 분리 (내경 텍스트가 외경 행에 없음)",
                      by_dt.get("외경") == exp_size and by_dt.get("내경") == exp_inner
                      and "내경" not in by_dt.get("외경", "") and "1,080" not in by_dt.get("외경", "")
                      and "외경" not in by_dt.get("내경", "")
                      and "외경" in dts and "내경" in dts and dts.index("내경") == dts.index("외경") + 1,
                      f"dt={dts} 외경={by_dt.get('외경')!r} 내경={by_dt.get('내경')!r}")
                check(f"S2[{vw}] 문 폭 행 — 600 mm 한 덩어리 · 바깥 열림",
                      by_dt.get("문 폭") == "600 mm 바깥 열림", repr(by_dt.get("문 폭")))
                check(f"S3[{vw}] 스펙 카드 — 치수(m) 숫자+단위에 nowrap 적용 (넘침 0)",
                      pg.evaluate(DIM_FIT_JS) == [], json.dumps(pg.evaluate(DIM_FIT_JS), ensure_ascii=False)[:160])

                # 접힘 목록(확정 사양 보기)
                pg.click("#btnSpec"); time.sleep(0.3)
                srows = pg.evaluate(SPEC_ROWS_JS)
                sby = {r["dt"]: r["dd"] for r in srows}
                sdts = [r["dt"] for r in srows]
                check(f"S4[{vw}] 접힘 목록(확정 사양 보기) — 외경 · 내경 별도 행",
                      sby.get("외경") == "1,300 × 2,000 × 1,750 mm 가로 × 세로 × 외고"
                      and sby.get("내경") == "1,080 × 1,780 mm 가로 × 세로"
                      and "규격" not in sdts, f"dt={sdts}")
                snap = pg.evaluate(LINES_JS, "#aiSpec dd, #specRows dd")
                check(f"S5[{vw}] mm/㎜ 만 홀로 줄바꿈된 줄 0건 (스펙 카드 + 접힘 목록)",
                      len(orphans_of(snap)) == 0, json.dumps(orphans_of(snap), ensure_ascii=False)[:200])
                check(f"S6[{vw}] 가로 넘침 0 · 콘솔/페이지 오류 0",
                      ALLIN.overflow(pg) == 0 and not rec["console"] and not rec["pageerror"],
                      f"overflow={ALLIN.overflow(pg)} {rec['console'][:2] + rec['pageerror'][:2]}")
                pg.click("#btnSpec"); time.sleep(0.2)

                # 제작 전 최종 확인 ① 규격 · 외고 — 외경 / 내경 각 줄
                if pg.locator("#aiBtnDone").count():
                    pg.click("#aiBtnDone"); time.sleep(0.5)
                    conf = pg.evaluate("""() => {
                      const w = document.getElementById('aiFinalCheck');
                      const dims = Array.from(w.querySelectorAll('.aick-dim')).map(d => {
                        const r = d.getBoundingClientRect(), pr = d.parentElement.getBoundingClientRect();
                        return { txt: d.innerText.replace(/\\s+/g, ' ').trim(), top: Math.round(r.top), fit: r.right <= pr.right + 1 };
                      });
                      return { n: w.querySelectorAll('input[data-conf]').length,
                               txt: w.innerText.replace(/\\s+/g, ' ').trim(), dims: dims };
                    }""")
                    dims = conf["dims"]
                    check(f"S7[{vw}] 최종 확인 ① 줄 — 외경 · 내경 각각 별도 줄 (「외경 슈퍼싱글 · 1,300 × 2,000 × 1,750 ㎜」 / 「내경 1,080 × 1,780 ㎜」) · 칸 넘침 0",
                          conf["n"] == 4 and len(dims) == 2 and dims[0]["txt"].startswith("외경 슈퍼싱글 · 1,300 × 2,000 × 1,750 ㎜")
                          and dims[1]["txt"] == "내경 1,080 × 1,780 ㎜" and dims[0]["top"] != dims[1]["top"]
                          and dims[0]["fit"] and dims[1]["fit"]
                          and "(내경" not in conf["txt"], json.dumps(dims, ensure_ascii=False)[:220])
                    if vw == 360:
                        pg.locator("#aiFinalCheck").screenshot(path=shot("spec-confirm-360.png"))
                    pg.click("#aiSheetIn [data-aisheet=\"close\"]") if pg.locator("#aiSheetIn [data-aisheet=\"close\"]").count() else pg.keyboard.press("Escape")
                    time.sleep(0.3)
                ctx.close()

            # ---------- 2) 대표님 아이폰 캡처 상태 재현 — 입금 확인 전 · 옵션 미선택 · 저층(외고 1,750) ----------
            # 모의 주문에서 [SIM_SPEC]·sim 을 빼면 '옵션 미선택' 고객이 된다(실제 캡처와 같은 상태).
            ALLIN.ORDER_PAID["sim"] = {}
            ALLIN.ORDER_PAID["memo"] = ALLIN.ORDER_PAID["memo"].split("[SIM_SPEC]")[0].rstrip()

            ctxT, pgT, recT = ALLIN.new_page(browser, 390, 844)
            pgT.goto(base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + parse_qs(urlparse(link).query)["c"][0] + "&p4=" + ALLIN.CASE_P4, wait_until="load")
            pgT.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            code_unpaid = pgT.evaluate("""(code) => {
              const c = BEOOption.decode(code).contract;
              c.dep = 0; c.dd = '';
              return BEOOption.encodeContract(c);
            }""", parse_qs(urlparse(link).query)["c"][0])
            ctxT.close()
            link_unpaid = base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + code_unpaid + "&p4=" + ALLIN.CASE_P4

            for vw, vh in ((390, 844), (375, 812), (360, 780)):
                ctx, pg, rec = ALLIN.new_page(browser, vw, vh)
                pg.goto(link_unpaid, wait_until="load")
                pg.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
                time.sleep(0.5)
                rows = pg.evaluate(ROWS_JS)
                by_dt = {r["dt"]: r["dd"] for r in rows}
                dts = [r["dt"] for r in rows]
                check(f"S8[{vw}] 입금 확인 전 상태 — 배지 「입금 확인 전」 · 마감·옵션 미선택 행 · 저층 조명 행",
                      pg.inner_text("#aiPayBadge").strip() == "입금 확인 전" and "마감 · 옵션" in dts
                      and "조명" in dts and by_dt.get("외경") == "1,300 × 2,000 × 1,750 mm 가로 × 세로 × 외고"
                      and by_dt.get("내경") == "1,080 × 1,780 mm 가로 × 세로", f"dt={dts}")
                snap = pg.evaluate(LINES_JS, "#aiSpec dd")
                check(f"S9[{vw}] 스펙 카드 mm 고립 줄바꿈 0건 · 가로 넘침 0 · 오류 0",
                      len(orphans_of(snap)) == 0 and ALLIN.overflow(pg) == 0 and not rec["console"] and not rec["pageerror"],
                      json.dumps(orphans_of(snap), ensure_ascii=False)[:160] + f" ov={ALLIN.overflow(pg)}")
                pg.evaluate("() => { const el = document.getElementById('aiSpec'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 8); }")
                time.sleep(0.45)
                pg.locator("#aiSpec").screenshot(path=shot(f"spec-{vw}.png"))
                if vw == 390:
                    pg.screenshot(path=shot("spec-390-viewport.png"))
                    pg.click("#btnSpec"); time.sleep(0.3)
                    pg.locator("#specSheet").screenshot(path=shot("spec-folded-390.png"))
                    ctx.close()
                else:
                    ctx.close()

            # ---------- 3) 구형 토큰 링크(?token= 만) — 요약 카드도 외경 · 내경 분리 ----------
            ctxL, pgL, recL = ALLIN.new_page(browser, 390, 844)
            pgL.goto(base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&p4=" + ALLIN.CASE_P4, wait_until="load")
            pgL.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            time.sleep(0.4)
            srows = pgL.evaluate(SUMMARY_ROWS_JS)
            smap = {r["k"]: r["v"] for r in srows}
            check("S10 구형 토큰 요약 카드 — 외경 · 내경 별도 행 (규격 한 줄에 섞지 않음)",
                  smap.get("외경") == "1,300 × 2,000 mm 가로 × 세로 · 높이 1,750 mm"
                  and smap.get("내경") == "1,080 × 1,780 mm 가로 × 세로" and "규격" not in smap,
                  json.dumps(srows, ensure_ascii=False)[:220])
            snapL = pgL.evaluate(LINES_JS, "#summaryBox .s-v, #specRows dd")
            check("S11 구형 토큰 페이지 — mm 고립 줄바꿈 0건 · 가로 넘침 0 · 오류 0",
                  len(orphans_of(snapL)) == 0 and ALLIN.overflow(pgL) == 0 and not recL["console"] and not recL["pageerror"],
                  json.dumps(orphans_of(snapL), ensure_ascii=False)[:160] + f" ov={ALLIN.overflow(pgL)}")
            pgL.locator("#summaryBox").screenshot(path=shot("legacy-summary-390.png"))
            ctxL.close()
        finally:
            browser.close()

    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()

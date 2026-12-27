#!/usr/bin/env python3
"""BEO ATELIER 럭셔리 리디자인 · 정본 통일 · 문 위치 2단계 분기 (2026-12-27) — 최종 쇼케이스 점검.

verify-care-allinone-20261227.py 의 모의 Supabase/저장소를 그대로 재사용해
  · care-admin 정리 화면(이중 입력폼 0 · 정본 요약 + 발송 5종)
  · care-beta 럭셔리 표지·스펙 시트·전용 3D·4줄 최종 확인
  · 확정 PDF (구형 시뮬레이터 링크 0 · 새 전용 3D 링크)
를 확인하고 대표 제출용 스크린샷 6장을 만든다. 실제 DB 쓰기 0 · 가명 고객A.

사용:
    python3 scripts/verify-care-luxury-20261227.py --shots /workspace/shots/care-luxury-master-20261227
"""
import argparse
import functools
import http.server
import importlib.util
import json
import os
import socketserver
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
_spec = importlib.util.spec_from_file_location("allin_verify", os.path.join(HERE, "verify-care-allinone-20261227.py"))
ALLIN = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ALLIN)

from playwright.sync_api import sync_playwright  # noqa: E402

PORT = int(os.environ.get("BEO_CARE_LUX_PORT", "8896"))
PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print("PASS  " + name + ("  — " + str(detail) if detail else ""))
    else:
        FAIL.append(name)
        print("FAIL  " + name + ("  — " + str(detail) if detail else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/shots/care-luxury-master-20261227")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)

    def shot(n):
        return os.path.join(args.shots, n)

    handler = functools.partial(ALLIN.Quiet, directory=ROOT)
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        try:
            # ---------- 1) care-admin 390 — 깔끔한 발송 전용 창구 ----------
            ctxA, pgA, recA = ALLIN.new_page(browser, 390, 844)
            pgA.goto(base + "care-admin.html", wait_until="load")
            pgA.wait_for_selector('[data-kpi="paid"]', timeout=9000)
            time.sleep(0.4)
            pgA.click('[data-kpi="paid"]'); time.sleep(0.3)
            pgA.click(f'[data-fold="{ALLIN.Q_PAID}"]'); time.sleep(0.5)
            box = pgA.locator(f'[data-cid="{ALLIN.Q_PAID}"] .optbox.allinbox')
            box.scroll_into_view_if_needed(); time.sleep(0.4)
            # 전체 박스가 한 화면에 — 카드 머리(요약)부터
            pgA.evaluate("""(qid) => { const b = document.querySelector('[data-cid="' + qid + '"] [data-allinbox]');
                const y = b.getBoundingClientRect().top + window.scrollY - 12; window.scrollTo(0, y); }""", ALLIN.Q_PAID)
            time.sleep(0.5)
            pgA.screenshot(path=shot("care-admin-clean-390.png"))
            adm = pgA.evaluate("""(qid) => { const b = document.querySelector('[data-cid="' + qid + '"] [data-allinbox]');
                const q = (s) => b.querySelector(s);
                return { form: q('.allin-form') ? 1 : 0, af: b.querySelectorAll('[data-af]').length,
                         sum: (q('[data-allin-sum]') || {}).innerText || '', edit: (q('[data-allin-edit]') || {}).outerHTML || '',
                         acts: b.querySelectorAll('.opt-acts .obtn').length,
                         ov: document.documentElement.scrollWidth - document.documentElement.clientWidth }; }""", ALLIN.Q_PAID)
            check("L1 care-admin 390 — 이중 입력폼 0 · 읽기 전용 정본 요약 + ✏️ 사양·금액 수정(admin) + 발송 5종 · 넘침 0",
                  adm["form"] == 0 and adm["af"] == 0 and "admin.html" in adm["edit"] and "사양·금액 수정" in adm["edit"]
                  and all(x in adm["sum"] for x in ["1,300 × 2,000 × 1,750 ㎜", "정면 · 좌측 구석 · 우경첩", "3,200,000원", "2,560,000원"])
                  and adm["acts"] >= 5 and adm["ov"] == 0, json.dumps({k: adm[k] for k in ("form", "af", "acts", "ov")}))
            pgA.evaluate("() => { window.__lastCopy = ''; }")
            pgA.locator(f'[data-cid="{ALLIN.Q_PAID}"] [data-allincopy]').click(); time.sleep(0.3)
            link = pgA.evaluate("() => window.__lastCopy || ''")
            check("L2 올인원 링크 복사 — care-beta.html?token=…&c=… (연락처·주소 0)",
                  "care-beta.html?token=" + ALLIN.TOKEN_PAID in link and "&c=" in link and "0000" not in link, f"길이 {len(link)}")

            # ---------- 2) care-beta 390 — 럭셔리 표지 · 스펙 시트 ----------
            ctxB, pgB, recB = ALLIN.new_page(browser, 390, 844)
            pgB.goto(link + "&p4=" + ALLIN.CASE_P4, wait_until="load")
            pgB.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            pgB.evaluate("() => window.scrollTo(0, 0)")
            time.sleep(0.9)
            pgB.screenshot(path=shot("beta-luxury-hero-390.png"))
            lux = pgB.evaluate("""() => {
              const q = (s) => document.querySelector(s);
              const cs = (s) => getComputedStyle(q(s));
              return { cover: cs('.hero-cover').backgroundImage || cs('.hero-cover').backgroundColor,
                       heroFont: cs('#heroName').fontFamily, kicker: q('#heroKicker').textContent,
                       h1: q('#heroName').textContent, pill: q('#heroStatePill').textContent,
                       ov: document.documentElement.scrollWidth - document.documentElement.clientWidth };
            }""")
            check("L3 럭셔리 표지 — 딥 네이비 커버 + 세리프 타이포 · BEO ATELIER · PRIVATE STUDIO · 맞춤 설계 스튜디오 · 진행 상태 배지",
                  ("rgb(23, 43, 68)" in lux["cover"] and "linear-gradient" in lux["cover"]) and "serif" in lux["heroFont"].lower()
                  and lux["kicker"] == "BEO ATELIER · PRIVATE STUDIO" and lux["h1"].strip() == ALLIN.CASE_NAME + " 님 맞춤 설계 스튜디오"
                  and lux["pill"].strip() == "제작 준비" and lux["ov"] == 0, json.dumps(lux, ensure_ascii=False)[:240])
            pgB.locator("#aiSpec").scroll_into_view_if_needed(); time.sleep(0.4)
            pgB.screenshot(path=shot("beta-luxury-spec-390.png"))

            # ---------- 3) 전용 3D 쇼케이스 ----------
            pgB.click('#aiPvSeg [data-pv="3d"]')
            pgB.wait_for_selector("#aiPv3d iframe", timeout=8000)
            ok3, _ = ALLIN.wait_until(lambda: pgB.evaluate("() => document.getElementById('aiPv3d').classList.contains('is-ready')"), 45)
            st = ALLIN.frame_state(pgB)
            pgB.evaluate("""() => { const el = document.getElementById('aiPv'); const y = el.getBoundingClientRect().top + window.scrollY - 8; window.scrollTo(0, y); }""")
            time.sleep(0.6)
            pgB.screenshot(path=shot("beta-luxury-3d-390.png"))
            check("L4 전용 3D 쇼케이스 — 1,300 × 2,000 × 1,750 확정 규격 · 문 위치 좌측 구석(door=left) · 우경첩(hinge=right)",
                  ok3 and st and st["w"] == 1300 and st["d"] == 2000 and st.get("door") == "left" and st.get("hinge") == "right",
                  json.dumps({k: (st or {}).get(k) for k in ("w", "d", "door", "hinge")}, ensure_ascii=False))
            door = pgB.evaluate("""() => ({ locked: (document.getElementById('aiDoorSection') || {}).getAttribute ? document.getElementById('aiDoorSection').getAttribute('data-door-locked') : null,
                txt: (document.getElementById('aiDoorLockedVal') || {}).textContent || '' })""")
            check("L5 확정 고객 — 잠긴 사양 배지(정면 · 좌측 구석 · 우경첩 · 문 폭 600 ㎜)", door["locked"] == "1" and "정면 · 좌측 구석 · 우경첩 · 문 폭 600 ㎜" in door["txt"], json.dumps(door, ensure_ascii=False))

            # ---------- 4) 4줄 최종 확인 + 제작 요청 ----------
            pgB.click("#aiBtnDone"); time.sleep(0.5)
            # 시트 상단이 잘 보이도록 살짝 스크롤
            pgB.evaluate("""() => { const s = document.getElementById('aiSheetIn'); if (s) s.scrollTop = 0; }""")
            time.sleep(0.3)
            pgB.screenshot(path=shot("beta-luxury-confirm-390.png"))
            conf = pgB.evaluate("""() => ({ n: document.querySelectorAll('#aiFinalCheck input[data-conf]').length,
                txt: document.getElementById('aiFinalCheck').innerText.replace(/\\s+/g, ' ') })""")
            check("L6 최종 확인 4줄 — ① 규격·외고 ② 문 위치·경첩·문 폭 ③ 내부 마감·아트보드 ④ 총액·결제/증빙",
                  conf["n"] == 4 and all(x in conf["txt"] for x in ["① 규격 · 외고", "② 문 위치 · 경첩 · 문 폭", "정면 · 좌측 구석 · 우경첩 · 문 폭 600 ㎜",
                                                                   "③ 내부 마감 · 아트보드", "④ 총액 · 결제/증빙"]), conf["txt"][:200])
            check("L7 care-beta 390 오류 0 · 넘침 0", not recB["console"] and not recB["pageerror"] and ALLIN.overflow(pgB) == 0,
                  str(recB["console"][:2] + recB["pageerror"][:2]))
            ctxB.close()

            # ---------- 5) 1440 PC ----------
            ctxD, pgD, recD = ALLIN.new_page(browser, 1440, 900)
            pgD.goto(link + "&p4=" + ALLIN.CASE_P4, wait_until="load")
            pgD.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            time.sleep(1.0)
            pgD.screenshot(path=shot("beta-luxury-desktop-1440.png"))
            pgD.screenshot(path=shot("beta-luxury-desktop-1440-full.png"), full_page=True)
            check("L8 1440 PC — 가로 넘침 0 · 오류 0", ALLIN.overflow(pgD) == 0 and not recD["console"] and not recD["pageerror"],
                  str(recD["console"][:2] + recD["pageerror"][:2]))
            ctxD.close()

            # ---------- 5b) 대표 지정 시나리오 금액 — 계약금 1,600,000 / 잔금 1,600,000 (50/50) ----------
            ctxE, pgE, recE = ALLIN.new_page(browser, 390, 844)
            pgE.goto(link + "&p4=" + ALLIN.CASE_P4, wait_until="load")
            pgE.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            code_half = pgE.evaluate("""() => {
              const u = new URL(location.href); const c = BEOOption.decode(u.searchParams.get('c')).contract;
              c.dp = 1600000; c.bl = 1600000; c.amt = 3200000;
              return BEOOption.encodeContract(c);
            }""")
            pgE.goto(base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + code_half + "&p4=" + ALLIN.CASE_P4, wait_until="load")
            pgE.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            time.sleep(0.5)
            half = pgE.evaluate("""() => ({ dep: document.getElementById('aiDep').textContent, bal: document.getElementById('aiBal').textContent,
                tot: document.getElementById('aiTotal').textContent,
                door: document.getElementById('aiDoorPos').innerText.replace(/\\s+/g, ' ') })""")
            check("L8b 대표 지정 시나리오 — 1,300×2,000×1,750 · 문 600 · 정면·좌측 구석·우경첩 · 3,200,000원(계약금 1,600,000 / 잔금 1,600,000)",
                  half["tot"] == "3,200,000원" and half["dep"] == "1,600,000원" and half["bal"] == "1,600,000원"
                  and "정면 · 좌측 구석 · 우경첩 · 문 600 ㎜" in half["door"] and not recE["console"] and not recE["pageerror"],
                  json.dumps(half, ensure_ascii=False)[:200])
            ctxE.close()

            # ---------- 6) care-admin 확정 PDF (구형 시뮬레이터 링크 0) ----------
            pgA.bring_to_front()
            pgA.locator(f'[data-cid="{ALLIN.Q_PAID}"] [data-allinbox] [data-pdf="{ALLIN.Q_PAID}"]').click(); time.sleep(0.8)
            pdf = pgA.evaluate("""() => { const s = document.getElementById('pdfSheet');
                if (!s) return null;
                const links = Array.from(s.querySelectorAll('a')).map(a => a.getAttribute('href') || a.textContent);
                return { vis: !document.getElementById('pdfveil').hidden, txt: s.innerText.replace(/\\s+/g, ' '), links: links,
                         html: s.innerHTML }; }""")
            check("L9 확정 PDF — 열림 · 문 위치 정본 · 문 폭 600 · 구형 시뮬레이터 링크(configurator.html) 0건 · 새 전용 3D(configurator-beta?s=) 링크",
                  pdf and pdf["vis"] and "1,300 × 2,000 × 1,750 ㎜" in pdf["txt"] and "문 폭 600 ㎜" in pdf["txt"]
                  and "정면 · 좌측 구석 · 우경첩" in pdf["txt"]
                  and "configurator.html" not in pdf["html"] and "sim=1" not in pdf["html"]
                  and any("configurator-beta.html?s=" in x for x in pdf["links"])
                  and any("blueprint.html" in x and "client=1" in x and "da=left" in x and "hg=right" in x for x in pdf["links"]),
                  json.dumps({"links": [x[:90] for x in (pdf or {}).get("links", [])]}, ensure_ascii=False)[:260])
            pgA.evaluate("""() => { const st = document.getElementById('pdfStage'); const y = document.getElementById('pdfveil').getBoundingClientRect().top; return y; }""")
            time.sleep(0.3)
            pgA.screenshot(path=shot("care-admin-pdf-no-sim1-390.png"))
            check("L10 care-admin PDF 화면 390 — 넘침 0 · 오류 0", ALLIN.overflow(pgA) == 0 and not recA["pageerror"], str(recA["pageerror"][:2]))
            ctxA.close()
        finally:
            browser.close()

    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()

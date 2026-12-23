#!/usr/bin/env python3
"""#3809(견적 에어컨 매설 별도 협의 · 3D 보컬 판정) + #3825(견적 추천 규격·옵션 URL 동기화) 검수 (2026-12-24).

검수 항목
  1) quote.html · quote-beta.html · quote-beta-p0.html (1280 / 390)
     - '에어컨 라인 벽체 매설' 체크 → 지금 고른 사양에 '(별도 협의)', 최종 정가 아래
       '현장 조건별 별도 협의' 행 표시, 합계 금액은 그대로. 해제 → 행이 사라짐.
     - '방과 실외기 위치' 상담 라디오 선택 → '에어컨 상담 · 현장 조건별 별도 협의' 행 표시, 합계 그대로.
  2) configurator.html · configurator-beta.html (1280 / 390)
     - 더블 2,200×2,400 보컬: '여유' 판정 · 문짝 닿음 없음 · 규격 키우기 유도 없음.
     - 2,200×2,600: '이 악기 기준 최소 실속 규격입니다' 배지 없음(공식) · 2,200×2,400 최소 실속 버튼.
     - 문짝 앞으로 옮기면 '문짝 피해서 다시 배치' 버튼 → 누르면 같은 규격에서 '여유'로 회복.
     - 타 악기(전자피아노·전자드럼) 판정 유지.
  3) #3825 — 3D 사양 진입(sim=1) 화면에서 추천 규격(실속 추천)·시창(벽면 시창 600×800/800×800/
     1,200×800 · 이중창)·천장 프로젝트창을 바꾼 뒤 새로고침해도 규격·옵션·금액이 같은지.

사용:
    python3 scripts/verify-quote-ac-vocal-3825-20261224.py --shots /workspace/deliverables/2026-12-24-quote-ac-vocal-3825
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import threading
from urllib.parse import quote as urlquote

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_3809_TEST_PORT", "8871"))
LIB_CANDIDATES = [
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
]
CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox"]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


QUOTE_STATE = """() => {
  const chk = (n) => [...document.querySelectorAll('input[name="' + n + '"]:checked')].map(e => e.value);
  const cw = document.getElementById('cw'), cd = document.getElementById('cd');
  const txt = (sel) => { const el = document.querySelector(sel); return el ? el.textContent.replace(/\\s+/g, ' ').trim() : ''; };
  return {
    url: location.search,
    grade: chk('grade'), size: chk('size'), win: chk('win'), opt: chk('opt'), ac: chk('ac'),
    cw: cw ? cw.value : '', cd: cd ? cd.value : '',
    total: txt('#bp2-total') || txt('#bp-total'),
    totalTop: txt('#bp-total'),
    lines: [...document.querySelectorAll('#bp2-lines li')].map(li => li.textContent.replace(/\\s+/g, ' ').trim()),
    linesTop: [...document.querySelectorAll('#bp-lines li')].map(li => li.textContent.replace(/\\s+/g, ' ').trim()),
  };
}"""

LAB_STATE = """() => {
  const g = window.__labGet();
  const card = document.querySelector('#labFit');
  const txt = card ? card.innerText.replace(/\\n+/g, ' | ').replace(/\\s+/g, ' ').trim() : '';
  const btns = card ? [...card.querySelectorAll('button')].map(b => b.innerText.replace(/\\s+/g, ' ').trim()) : [];
  return {
    inst: g.inst, status: g.status, doorHit: g.doorHit, freePct: g.freePct, pos: g.pos,
    state: { model: window.__beo.state.model, w: window.__beo.state.w, d: window.__beo.state.d },
    compactNow: txt.includes('최소 실속 규격입니다'),
    compactBtn: btns.find(b => b.includes('최소 실속 규격으로 맞추기')) || '',
    recBtn: btns.find(b => b.includes('키우고 배치하기') || b.includes('키우기')) || '',
    doorFixBtn: btns.find(b => b.includes('문짝 피해서 다시 배치')) || '',
    btns, txt,
  };
}"""

WINDOWS = ["벽면 시창 (600×800)", "벽면 시창 (800×800)", "벽면 시창 (1,200×800)", "이중창 (1,200×800)"]
PJ_IN = "천장 프로젝트창 1,200×600 (시스템에어컨 연동)"
PJ_600 = "천장 프로젝트창 600×600 (시스템에어컨 연동)"
AC_ITEM = "에어컨 라인 벽체 매설"


def sim_url(base, extra=""):
    q = ("sim=1&w=2200&d=2400&gr=double&da=right&hg=right&lf=back&lm=cob"
         "&bb=" + urlquote("연베이지") + "&sl=" + urlquote("메이플") +
         "&fl=" + urlquote("화이트 파인") + "&mo=" + urlquote("화이트") + "&sh=metro")
    return base + "?" + q + extra


def click_input(pg, name, value):
    return pg.evaluate("""(a) => {
      const [n, v] = a;
      const el = [...document.querySelectorAll('input[name="' + n + '"]')].find(i => i.value === v);
      if (!el) return false;
      el.click();
      return true;
    }""", [name, value])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/deliverables/2026-12-24-quote-ac-vocal-3825")
    args = ap.parse_args()
    ONLY = os.environ.get("BEO_ONLY", "")
    shots = args.shots
    os.makedirs(shots, exist_ok=True)
    report_path = os.path.join(shots, ("qa-report-%s.json" % ONLY) if ONLY else "qa-report.json")

    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib

    httpd = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"

    out = {"checks": [], "console": []}
    fails = []

    def check(name, ok, detail=""):
        out["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            fails.append(f"{name} :: {detail}")
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:220]) if not ok else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(args=CHROME_ARGS)

        def new_page(w, h):
            ctx = browser.new_context(viewport={"width": w, "height": h})
            pg = ctx.new_page()
            logs = []
            pg.on("console", lambda m: logs.append([m.type, m.text[:200]]) if m.type == "error" else None)
            pg.on("pageerror", lambda e: logs.append(["pageerror", str(e)[:200]]))
            return ctx, pg, logs

        def flush_logs(tag, logs):
            if logs:
                out["console"].append({"where": tag, "logs": logs[:6]})
            check(f"{tag} JS 오류 0", len(logs) == 0, logs[:3])

        if not ONLY or ONLY == "ac":
            # ---------------- 1) quote AC 별도 협의 (#3809-1) ----------------
            for vp, (w, h) in [("1280", (1280, 900)), ("390", (390, 844))]:
                for fname in ["quote.html", "quote-beta.html", "quote-beta-p0.html"]:
                    tag = f"AC[{fname}@{vp}]"
                    ctx, pg, logs = new_page(w, h)
                    try:
                        pg.goto(base + fname, wait_until="load")
                        pg.wait_for_timeout(500)
                        click_input(pg, "grade", "double")
                        pg.wait_for_timeout(200)
                        click_input(pg, "size", "2200x2400")
                        pg.wait_for_timeout(300)
                        base_state = pg.evaluate(QUOTE_STATE)
                        # AC 패널 열기
                        pg.evaluate("() => { const t = document.getElementById('ac-toggle'); if (t) t.click(); }")
                        pg.wait_for_timeout(250)
                        # 매설 체크
                        hit = click_input(pg, "opt", AC_ITEM)
                        pg.wait_for_timeout(300)
                        on_state = pg.evaluate(QUOTE_STATE)
                        check(f"{tag} 매설 옵션 존재", hit)
                        check(f"{tag} 매설 체크 → 합계 불변", on_state["total"] == base_state["total"],
                              f"{base_state['total']} -> {on_state['total']}")
                        consult = [l for l in on_state["lines"] if "별도 협의" in l]
                        consult_top = [l for l in on_state["linesTop"] if "별도 협의" in l]
                        check(f"{tag} 최종 정가 아래 '별도 협의' 행", len(consult) == 1 and AC_ITEM in consult[0] and "현장 조건별 별도 협의" in consult[0], consult)
                        check(f"{tag} 상단 미리보기 카드에도 '별도 협의' 행", len(consult_top) == 1, consult_top)
                        chip_txt = pg.evaluate("""() => { const el = [...document.querySelectorAll('input[name="opt"]')].find(i => i.value === '에어컨 라인 벽체 매설'); return el && el.closest('label') ? el.closest('label').textContent.replace(/\\s+/g,' ').trim() : ''; }""")
                        check(f"{tag} 매설 칩에 '(별도 협의)' 표기", "별도 협의" in chip_txt, chip_txt)
                        note_txt = pg.evaluate("""() => [...document.querySelectorAll('.bp-note')].map(e => e.textContent).join(' || ')""")
                        check(f"{tag} 정가 아래 안내 문구에 별도 협의 연결", "에어컨 상담·라인 벽체 매설은 현장 조건별 별도 협의" in note_txt)
                        bsum_txt = pg.evaluate("""() => { const el = document.getElementById('bsum-list'); return el ? el.textContent.replace(/\\s+/g,' ').trim() : ''; }""")
                        if bsum_txt:
                            check(f"{tag} '지금 고른 사양'에 (별도 협의) 표기", f"{AC_ITEM} (별도 협의)" in bsum_txt, bsum_txt[-160:])
                        if vp == "1280":
                            pg.evaluate("() => { const el = document.getElementById('bp-card-bottom'); if (el) el.scrollIntoView({block:'center'}); }")
                            pg.wait_for_timeout(250)
                            card = pg.query_selector("#bp-card-bottom")
                            if card:
                                try:
                                    card.screenshot(path=os.path.join(shots, f"ac-consult-{fname.replace('.html','')}-{vp}.png"), timeout=6000)
                                except Exception:
                                    pg.screenshot(path=os.path.join(shots, f"ac-consult-{fname.replace('.html','')}-{vp}.png"))
                        # 해제
                        click_input(pg, "opt", AC_ITEM)
                        pg.wait_for_timeout(300)
                        off_state = pg.evaluate(QUOTE_STATE)
                        check(f"{tag} 매설 해제 → '별도 협의' 행 사라짐",
                              not any("별도 협의" in l for l in off_state["lines"]) and off_state["total"] == base_state["total"],
                              [l for l in off_state["lines"] if "별도 협의" in l])
                        # 상담 라디오 선택
                        pg.evaluate("""() => { const r = document.querySelector('input[name="ac"]'); if (r) r.click(); }""")
                        pg.wait_for_timeout(300)
                        ac_state = pg.evaluate(QUOTE_STATE)
                        ac_rows = [l for l in ac_state["lines"] if "별도 협의" in l]
                        check(f"{tag} 에어컨 상담 선택 → '별도 협의' 행(에어컨 상담)",
                              len(ac_rows) == 1 and "에어컨 상담" in ac_rows[0] and "현장 조건별 별도 협의" in ac_rows[0] and ac_state["total"] == base_state["total"],
                              ac_rows)
                    finally:
                        flush_logs(tag, logs)
                        ctx.close()

        if not ONLY or ONLY == "3d":
            # ---------------- 2) configurator 보컬 판정 (#3809-2) ----------------
            for vp, (w, h) in [("1280", (1280, 900)), ("390", (390, 844))]:
                for fname, has_compact in [("configurator.html", True), ("configurator-beta.html", False)]:
                    tag = f"3D[{fname}@{vp}]"
                    ctx, pg, logs = new_page(w, h)
                    try:
                        pg.goto(base + fname, wait_until="load")
                        pg.wait_for_function("() => !!(window.__beo && window.__beo.booth)", timeout=90000)
                        pg.wait_for_timeout(1500)
                        pg.evaluate("() => { const el = document.querySelector('[data-grade=\"db\"]'); if (el) el.click(); }")
                        pg.wait_for_timeout(1300)
                        # 판정 카드가 보이도록 '내 공간 체험' 섹션을 펼친다 (스크린샷·검수용)
                        pg.evaluate("() => { const sec = document.querySelector('.xsec-space'); const b = sec && sec.querySelector('.xsec-b'); if (b && b.hidden){ const h = sec.querySelector('.xsec-h'); if (h) h.click(); } }")
                        pg.wait_for_timeout(500)
                        st = pg.evaluate(LAB_STATE)
                        check(f"{tag} 더블 최소 2,200×2,400 진입", st["state"]["model"] == "db" and st["state"]["w"] == 2200 and st["state"]["d"] == 2400, st["state"])
                        check(f"{tag} 보컬 판정 '주의' 모순 해소 → 여유", st["inst"] == "vocal" and st["status"] == "roomy" and not st["doorHit"], f"status={st['status']} doorHit={st['doorHit']}")
                        check(f"{tag} 문짝 닿음 배지 없음", "문짝 닿음" not in st["txt"])
                        check(f"{tag} 규격 키우기 유도 버튼 없음", st["recBtn"] == "", st["recBtn"])
                        check(f"{tag} 여유 70% 표시", st["freePct"] == 70 and "여유 70%" in st["txt"], st["freePct"])
                        if has_compact:
                            check(f"{tag} 2,200×2,400은 이 악기 기준 최소 실속 규격", st["compactNow"], st["txt"][-120:])
                        if vp == "1280":
                            box = pg.query_selector("#labFit")
                            if box:
                                try:
                                    box.screenshot(path=os.path.join(shots, f"3d-db-2200x2400-{fname.replace('.html','')}-{vp}.png"), timeout=8000)
                                except Exception as e:
                                    out["console"].append({"where": tag + " shot2400", "note": str(e)[:100]})
                        # 2,200×2,600 — 깊이 +200
                        pg.fill("#inD", "2600")
                        pg.evaluate("() => { const el = document.getElementById('inD'); if (el) el.blur(); }")
                        pg.wait_for_timeout(1400)
                        st2 = pg.evaluate(LAB_STATE)
                        check(f"{tag} 2,200×2,600 적용", st2["state"]["w"] == 2200 and st2["state"]["d"] == 2600, st2["state"])
                        check(f"{tag} 2,200×2,600 판정 여유 유지", st2["status"] == "roomy" and not st2["doorHit"], st2["status"])
                        check(f"{tag} 2,200×2,600 '최소 실속 규격입니다' 배지 없음", not st2["compactNow"], st2["txt"][-120:])
                        if has_compact:
                            check(f"{tag} 2,200×2,600 → 최소 실속(2,200×2,400) 맞추기 버튼", "2,200 × 2,400" in st2["compactBtn"], st2["compactBtn"])
                        if vp == "1280":
                            box = pg.query_selector("#labFit")
                            if box:
                                try:
                                    box.screenshot(path=os.path.join(shots, f"3d-db-2200x2600-{fname.replace('.html','')}-{vp}.png"), timeout=8000)
                                except Exception as e:
                                    out["console"].append({"where": tag + " shot2600", "note": str(e)[:100]})
                        # 문짝 앞으로 옮긴 상황 — 같은 규격에서 배치로 해결
                        pg.evaluate("() => { const L = window.__beo.lab; L.pos = { x: 0, z: -0.02, rot: 0 }; window.__labRotate(0); }")
                        pg.wait_for_timeout(400)
                        st3 = pg.evaluate(LAB_STATE)
                        check(f"{tag} 문짝 앞 배치 → 주의 + 문짝 피해서 다시 배치 버튼",
                              st3["status"] == "caution" and st3["doorHit"] and bool(st3["doorFixBtn"]) and "여유는 충분" in st3["txt"],
                              f"status={st3['status']} btn={st3['doorFixBtn']}")
                        pg.evaluate("() => { const b = document.querySelector('#labFit [data-lab-doorfit]'); if (b) b.click(); }")
                        pg.wait_for_timeout(700)
                        st4 = pg.evaluate(LAB_STATE)
                        check(f"{tag} 버튼 클릭 → 같은 규격에서 여유 회복·금액 유지",
                              st4["status"] == "roomy" and not st4["doorHit"] and st4["state"]["w"] == 2200 and st4["state"]["d"] == 2600,
                              f"status={st4['status']} state={st4['state']}")
                        # 타 악기 회귀 — 더블 2,200×2,400 기준
                        pg.fill("#inD", "2400")
                        pg.evaluate("() => { const el = document.getElementById('inD'); if (el) el.blur(); }")
                        pg.wait_for_timeout(1200)
                        for inst, exp_status in [("digital", "ok"), ("drum", "caution"), ("vocal", "roomy")]:
                            pg.evaluate("(i) => window.__labSetInst(i)", inst)
                            pg.wait_for_timeout(700)
                            r = pg.evaluate(LAB_STATE)
                            check(f"{tag} 회귀 {inst} 판정 유지 ({exp_status})", r["status"] == exp_status, r["status"])
                        if vp == "1280":
                            pg.screenshot(path=os.path.join(shots, f"3d-db-full-{fname.replace('.html','')}-{vp}.png"))
                    finally:
                        flush_logs(tag, logs)
                        ctx.close()

        if not ONLY or ONLY == "url":
            # ---------------- 3) #3825 URL 동기화 ----------------
            for vp, (w, h) in [("1280", (1280, 900)), ("390", (390, 844))]:
                for fname in ["quote.html", "quote-beta.html", "quote-beta-p0.html"]:
                    tag = f"URL[{fname}@{vp}]"
                    if vp == "390" and fname != "quote.html":
                        continue
                    ctx, pg, logs = new_page(w, h)
                    try:
                        # 3-1) 시창 낱개 — 클릭 → 새로고침 후 유지
                        for win in WINDOWS:
                            pg.goto(sim_url(base + fname), wait_until="load")
                            pg.wait_for_timeout(450)
                            before = pg.evaluate(QUOTE_STATE)
                            click_input(pg, "win", win)
                            pg.wait_for_timeout(300)
                            after = pg.evaluate(QUOTE_STATE)
                            pg.reload(wait_until="load")
                            pg.wait_for_timeout(450)
                            rel = pg.evaluate(QUOTE_STATE)
                            ok = (after["win"] == [win] and rel["win"] == [win] and rel["total"] == after["total"] == rel["totalTop"] and after["total"] != before["total"])
                            check(f"{tag} 시창 '{win}' → 새로고침 유지", ok,
                                  f"after={after['win']}/{after['total']} reload={rel['win']}/{rel['total']}")
                            if vp == "1280" and fname == "quote.html" and win == WINDOWS[0]:
                                pg.evaluate("() => { const el = document.getElementById('bp-card-bottom'); if (el) el.scrollIntoView({block:'center'}); }")
                                pg.wait_for_timeout(200)
                                pg.screenshot(path=os.path.join(shots, f"url-win-{fname.replace('.html','')}-{vp}.png"))
                        # 3-2) 시창 여러 개
                        pg.goto(sim_url(base + fname), wait_until="load")
                        pg.wait_for_timeout(450)
                        for win in [WINDOWS[0], WINDOWS[2], WINDOWS[3]]:
                            click_input(pg, "win", win)
                            pg.wait_for_timeout(180)
                        after = pg.evaluate(QUOTE_STATE)
                        pg.reload(wait_until="load")
                        pg.wait_for_timeout(450)
                        rel = pg.evaluate(QUOTE_STATE)
                        check(f"{tag} 시창 3개 선택 → 새로고침 유지", set(rel["win"]) == set([WINDOWS[0], WINDOWS[2], WINDOWS[3]]) and rel["total"] == after["total"],
                              f"after={after['win']}/{after['total']} rel={rel['win']}/{rel['total']} url={rel['url'][:140]}")
                        # 3-3) 천장 프로젝트창 — 선택·전환·해제
                        pg.goto(sim_url(base + fname), wait_until="load")
                        pg.wait_for_timeout(450)
                        pg.evaluate("() => { const t = document.getElementById('ac-toggle'); if (t) t.click(); }")
                        pg.wait_for_timeout(200)
                        click_input(pg, "opt", PJ_IN)
                        pg.wait_for_timeout(300)
                        after = pg.evaluate(QUOTE_STATE)
                        pg.reload(wait_until="load")
                        pg.wait_for_timeout(450)
                        rel = pg.evaluate(QUOTE_STATE)
                        check(f"{tag} 천장 프로젝트창 1,200×600 → 새로고침 유지", PJ_IN in rel["opt"] and rel["total"] == after["total"],
                              f"after={after['opt']}/{after['total']} rel={rel['opt']}/{rel['total']}")
                        pg.evaluate("() => { const t = document.getElementById('ac-toggle'); if (t) t.click(); }")
                        pg.wait_for_timeout(200)
                        click_input(pg, "opt", PJ_600)
                        pg.wait_for_timeout(300)
                        after = pg.evaluate(QUOTE_STATE)
                        pg.reload(wait_until="load")
                        pg.wait_for_timeout(450)
                        rel = pg.evaluate(QUOTE_STATE)
                        check(f"{tag} 천장 프로젝트창 600×600 전환 → 새로고침 유지", PJ_600 in rel["opt"] and PJ_IN not in rel["opt"] and rel["total"] == after["total"],
                              f"after={after['opt']}/{after['total']} rel={rel['opt']}/{rel['total']}")
                        pg.evaluate("() => { const t = document.getElementById('ac-toggle'); if (t) t.click(); }")
                        pg.wait_for_timeout(200)
                        click_input(pg, "opt", PJ_600)
                        pg.wait_for_timeout(300)
                        after = pg.evaluate(QUOTE_STATE)
                        pg.reload(wait_until="load")
                        pg.wait_for_timeout(450)
                        rel = pg.evaluate(QUOTE_STATE)
                        check(f"{tag} 천장 프로젝트창 해제 → 새로고침 유지", not any("프로젝트창" in o for o in rel["opt"]) and rel["total"] == after["total"],
                              f"after={after['opt']}/{after['total']} rel={rel['opt']}/{rel['total']}")
                        # 3-4) 실속 추천(추천 규격 버튼) — quote.html · p0
                        has_cost = pg.evaluate("() => !!document.querySelector('[data-cost-pick]')")
                        if has_cost:
                            pg.goto(sim_url(base + fname), wait_until="load")
                            pg.wait_for_timeout(450)
                            pg.evaluate("() => { const b = document.querySelector('[data-cost-pick=\"ssp\"]'); if (b) b.click(); }")
                            pg.wait_for_timeout(350)
                            after = pg.evaluate(QUOTE_STATE)
                            pg.reload(wait_until="load")
                            pg.wait_for_timeout(450)
                            rel = pg.evaluate(QUOTE_STATE)
                            check(f"{tag} 실속 추천(슈퍼싱글 플러스 2,000×2,400) → 새로고침 유지",
                                  rel["grade"] == ["ssp"] and rel["cw"] == "2000" and rel["cd"] == "2400" and rel["total"] == after["total"],
                                  f"after={after['grade']}/{after['cw']}x{after['cd']}/{after['total']} rel={rel['grade']}/{rel['size']}/{rel['cw']}x{rel['cd']}/{rel['total']}")
                            pg.evaluate("() => { const b = document.querySelector('[data-cost-pick=\"double\"]'); if (b) b.click(); }")
                            pg.wait_for_timeout(350)
                            after = pg.evaluate(QUOTE_STATE)
                            pg.reload(wait_until="load")
                            pg.wait_for_timeout(450)
                            rel = pg.evaluate(QUOTE_STATE)
                            check(f"{tag} 실속 추천(더블 2,400×3,000) → 새로고침 유지",
                                  rel["grade"] == ["double"] and rel["total"] == after["total"] and
                                  ((rel["size"] == ["2400x3000"]) or (rel["cw"] == "2400" and rel["cd"] == "3000")),
                                  f"after={after['grade']}/{after['total']} rel={rel['grade']}/{rel['size']}/{rel['cw']}x{rel['cd']}/{rel['total']}")
                    finally:
                        flush_logs(tag, logs)
                        ctx.close()

        browser.close()

    out["fails"] = fails
    out["passed"] = len(out["checks"]) - len(fails)
    out["total"] = len(out["checks"])
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"\n=== {out['passed']}/{out['total']} passed · report {report_path}")
    if fails:
        print("FAILS:")
        for x in fails:
            print(" -", x)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

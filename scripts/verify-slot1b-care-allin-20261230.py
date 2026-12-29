#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Slot 1-B — care-allin.js + care-beta.html · PR #441(02 투톤 반반 · 재고/주문재 배지) 연계 마무리 검증.

  ① 02 투톤 반반(50:50) — 표준 벽체 2,000 → 1,000/1,000 · 저층 외고 1,800 → 800/800
     03 시그니처 800/1,200(저층 1,000/600) 은 현행 유지
  ② applyAct('preset') art 분기 — 02 투톤 프리셋 클릭 시 포인트 1면 라인타공 색 sel.sl 도 반영
  ③ 한경희마루 RG-LT3203 재고 3색(001·003·008) / 주문재 5색 배지 — 스와치 + 선택 라벨
  ④ care-beta.html 캐시버스팅 (option-select.js ?v= · care-allin.js ?v=) + PR #447 지연 로드 무손상

실행:
    LD_LIBRARY_PATH=/workspace/sysroot/usr/lib/x86_64-linux-gnu \
      python3 scripts/verify-slot1b-care-allin-20261230.py --shots /workspace/deliverables/2026-12-30-slot1b-care-allin-twotone-stock
"""
import argparse
import base64
import functools
import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import threading
import time

for _lib in ("/workspace/sysroot/usr/lib/x86_64-linux-gnu",):
    if os.path.isdir(_lib):
        os.environ["LD_LIBRARY_PATH"] = _lib + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print("PASS  " + name + ("  — " + str(detail)[:260] if detail else ""))
    else:
        FAIL.append(name)
        print("FAIL  " + name + "  — " + str(detail)[:420])


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def b64u(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def contract_obj(h=2195, w=2000, d=2000, amt=3000000):
    return {"v": 1, "t": "c", "id": "20261230-TEST", "n": "고객A", "g": "single", "w": w, "d": d, "h": h,
            "dw": 700, "amt": amt, "dep": 1, "dd": "2026-12-29", "dp": amt // 2, "bl": amt - amt // 2,
            "ds": "front", "da": "right", "hg": "right", "df": 1, "m": "",
            "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}}


def syntax_ok(fn):
    try:
        import esprima
    except ImportError:
        return None, "esprima 미설치"
    try:
        src = open(os.path.join(ROOT, fn), encoding="utf-8").read()
        esprima.parseScript(src)
        return True, ""
    except Exception as e:  # noqa: BLE001
        return False, str(e)[:200]


def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


FORBIDDEN = ["100T", "95T", "60T", "45T", "24K", "차음재", "다중겹", "슬랫", "슬랏", "사전 실측", "전용 차량", "번호 태깅"]


def page_text(pg):
    return pg.evaluate("() => document.body.innerText")


def new_page(browser, vw, vh):
    rec = {"console": [], "pageerror": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    page = ctx.new_page()
    page.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    page.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    return ctx, page, rec


def art_state(pg):
    return pg.evaluate("""() => {
      const hint = Array.from(document.querySelectorAll('.ai .asubhead')).map(h => (h.textContent || '').trim());
      const note = Array.from(document.querySelectorAll('.ai .asec-note')).map(n => (n.textContent || '').trim()).join(' | ');
      const sel = {};
      document.querySelectorAll('.ai .aswbtn[aria-pressed="true"]').forEach(b => { sel[b.getAttribute('data-act')] = b.getAttribute('data-v'); });
      const svg = document.getElementById('aiPreviewSvg');
      let split = null;
      if (svg) {
        const rTop = svg.querySelector('rect[x="96"][y="70"][width="168"]');
        if (rTop) {
          const hTop = Number(rTop.getAttribute('height'));
          const y2 = 70 + hTop;
          const rLow = Array.from(svg.querySelectorAll('rect[x="96"][width="168"]')).find(r => Math.abs(Number(r.getAttribute('y')) - y2) < 0.2);
          if (rLow) split = { top: hTop, low: Number(rLow.getAttribute('height')) };
        }
      }
      return { hint, note, sel, split, fin: svg ? svg.getAttribute('data-fin') : null };
    }""")


def sel_saved(pg):
    return pg.evaluate("""() => {
      const k = Object.keys(localStorage).filter(x => x.indexOf('beo-opt-sel-v1:') === 0)[0];
      return k ? JSON.parse(localStorage.getItem(k)).sel : null;
    }""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/deliverables/2026-12-30-slot1b-care-allin-twotone-stock")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    os.chdir(ROOT)

    def shot(name):
        return os.path.join(args.shots, name)

    # ---------- 0) 정적 검사 ----------
    print("\n[0] 정적 검사")
    cg = subprocess.run([sys.executable, "scripts/check-copy-guard.py", "--strict"], cwd=ROOT, capture_output=True, text=True)
    check("0-1 copy-guard --strict 검출 0건", cg.returncode == 0 and "검출 0건" in (cg.stdout + cg.stderr),
          (cg.stdout + cg.stderr).strip().splitlines()[-1] if (cg.stdout + cg.stderr).strip() else "")
    ok, detail = syntax_ok("assets/care-allin.js")
    check("0-2 구문 assets/care-allin.js", ok is True, detail)

    js = open(os.path.join(ROOT, "assets/care-allin.js"), encoding="utf-8").read()
    cb = open(os.path.join(ROOT, "care-beta.html"), encoding="utf-8").read()
    check("0-3 care-allin.js — 02 투톤 색상 블록·안내문이 O.artSplit / O.artSplitText 사용",
          "var tsA = O.artSplit(contract);" in js and "O.artSplitText(contract)" in js
          and "허리 몰딩 없이 상·하 아트보드가 반반으로 만나는 투톤 구성입니다" in js,
          "artSplit 사용")
    check("0-4 care-allin.js — 2D 미리보기 분할선 art→artSplit / slat→toneSplit 분리",
          "var tsP = (sel.fin === 'art') ? O.artSplit(contract) : O.toneSplit(contract);" in js)
    check("0-5 care-allin.js — 03 시그니처 toneSplit 유지",
          "var tsS = O.toneSplit(contract);" in js and "var ts = O.toneSplit(c);" in js)
    check("0-6 care-allin.js — applyAct preset art 분기 sel.sl 반영",
          "if (p.set.fin === 'art') { sel.low = p.set.low; sel.sl = p.set.sl; sel.s2 = 0; sel.sf2 = ''; }" in js)
    check("0-7 care-allin.js — slatStock/slatStockLabel 배지 (asw-stk · data-stock · aria-label)",
          "O.slatStock(x)" in js and "O.slatStockLabel(x)" in js and "asw-stk" in js and "data-stock=" in js
          and "8색 · 재고 3색 · 주문재 5색" in js)
    check("0-8 care-allin.js — 02 투톤 트림 카드 부제 반반 반영",
          "sub:'상·하 반반 아트보드\\n배색'" in js)
    check("0-9 care-beta.html — 캐시버스팅 option-select.js·care-allin.js 20261230b (care-allin.css 20261230a 유지)",
          "assets/option-select.js?v=20261230b" in cb and "assets/care-allin.js?v=20261230b" in cb
          and "assets/care-allin.css?v=20261230a" in cb)
    check("0-10 care-beta.html — PR #447 도면 iframe 지연 로드·__beoTop 가드 무손상",
          "__beoPlanStart" in cb and "data-src" in cb and "__beoTop" in cb and "IntersectionObserver" in cb)
    check("0-11 care-beta.html — 재고/주문재 배지 전용 CSS (asw-stk · aipv-stk)",
          ".ai .asw-stk{" in cb and ".ai .asw-stk.ord{" in cb and ".ai .aipv-stk{" in cb and ".ai .aipv-stk.ord{" in cb)

    srv = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/" % srv.server_address[1]
    code_std = b64u(contract_obj(2195))
    code_low = b64u(contract_obj(1800))

    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])

        # ---------- A) 390 · 표준(2195) ----------
        print("\n[A] care-beta 390 · 표준 외고 2,195")
        ctx, pg, rec = new_page(br, 390, 844)
        pg.goto(base + "care-beta.html?c=" + code_std, wait_until="load")
        pg.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=15000)
        time.sleep(0.8)

        # 기본: 01 스탠다드 재고/주문재 스와치 8색
        sw = pg.evaluate("""() => Array.from(document.querySelectorAll('.ai .aswbtn[data-act="sl"]')).map(b => ({
          v: b.getAttribute('data-v'), stock: b.getAttribute('data-stock'),
          badge: (b.querySelector('.asw-stk') || {}).textContent || '',
          ord: !!(b.querySelector('.asw-stk.ord')), aria: b.getAttribute('aria-label') || ''
        }))""")
        exp_stock = {"oak": "재고", "walnut": "주문재", "white": "재고", "whitewash": "주문재",
                     "maple": "주문재", "teak": "주문재", "ash": "주문재", "dark": "재고"}
        check("A1 01 스탠다드 라인타공 스와치 8색 — 재고 3색(001·003·008) / 주문재 5색 배지",
              len(sw) == 8 and all(s["badge"] == exp_stock[s["v"]] and s["stock"] == ("1" if exp_stock[s["v"]] == "재고" else "0")
                                   and s["ord"] == (exp_stock[s["v"]] == "주문재") and exp_stock[s["v"]] in s["aria"] for s in sw),
              [(s["v"], s["badge"], s["stock"]) for s in sw])
        hint_txt = pg.inner_text("#aiDetailSection") if pg.locator("#aiDetailSection").count() else page_text(pg)
        chips = pg.evaluate("""() => Array.from(document.querySelectorAll('#aiPvChips .aipv-chip')).map(c => ({ t: c.textContent.trim(),
            stk: (c.querySelector('.aipv-stk') || {}).textContent || '', ord: !!(c.querySelector('.aipv-stk.ord')) }))""")
        chip_sl = [c for c in chips if "라인타공" in c["t"]]
        check("A2 선택 라벨(미리보기 칩)에 주문재 배지 — 기본 라인타공 005 메이플",
              "8색 · 재고 3색 · 주문재 5색" in hint_txt and chip_sl and chip_sl[0]["stk"] == "주문재" and chip_sl[0]["ord"],
              chips)
        pg.screenshot(path=shot("01_390_off_swatch_stock.png"), full_page=False)
        pg.evaluate("() => { const h = Array.from(document.querySelectorAll('#aiDetailSection .asubhead h3')).find(x => x.textContent.indexOf('라인타공 색') === 0); if (h) h.scrollIntoView({ block: 'center' }); }")
        time.sleep(0.3)
        pg.screenshot(path=shot("01b_390_off_swatch_stock_visible.png"))
        if pg.locator('.ai .aswgrid.sl').count():
            pg.locator('.ai .aswgrid.sl').first.screenshot(path=shot("01c_390_off_swatch_grid.png"))

        # 02 투톤 클릭 → 반반 1,000/1,000 · 기본 조합 연베이지 × 진베이지
        pg.click('.ai .afin[data-v="art"]')
        time.sleep(0.5)
        a = art_state(pg)
        low_pressed = pg.get_attribute('.ai .aswbtn[data-act="low"][aria-pressed="true"]', "data-v") if pg.locator('.ai .aswbtn[data-act="low"][aria-pressed="true"]').count() else None
        ab_pressed = pg.get_attribute('.ai .aswbtn[data-act="ab"][aria-pressed="true"]', "data-v") if pg.locator('.ai .aswbtn[data-act="ab"][aria-pressed="true"]').count() else None
        hint_join = " ".join(a["hint"])
        split_ratio = (a["split"]["low"] / (a["split"]["top"] + a["split"]["low"])) if a["split"] else None
        check("A3 02 투톤 색상 블록 — 상단 1,000mm · 반반 / 하단 1,000mm · 반반 (표준 벽체 2,000 반반)",
              "상단 1,000mm · 반반" in hint_join and "하단 1,000mm · 반반" in hint_join,
              hint_join[:240])
        check("A4 02 투톤 안내 문구 — 하단 1,000 · 상단 1,000 (반반 · 허리 몰딩 없음 · 포인트 1면 라인타공 포함)",
              "반반으로 만나는 투톤 구성" in a["note"] and "하단 1,000 · 상단 1,000" in a["note"]
              and "포인트 1면 라인타공까지 기본 포함" in a["note"], a["note"][:240])
        check("A5 02 투톤 2D 미리보기 분할선 반반(50:50)", split_ratio is not None and abs(split_ratio - 0.5) < 0.02,
              f"ratio={split_ratio} split={a['split']}")
        ab_stk = pg.evaluate("() => ({ ab: document.querySelectorAll('.ai .aswbtn[data-act=\"ab\"] .asw-stk').length, low: document.querySelectorAll('.ai .aswbtn[data-act=\"low\"] .asw-stk').length, stockAttr: Array.from(document.querySelectorAll('.ai .aswbtn[data-act=\"ab\"], .ai .aswbtn[data-act=\"low\"]')).filter(b => b.getAttribute('data-stock')).length })")
        check("A5b 아트보드 색 스와치(흰색 키 'white' 포함)에는 재고/주문재 배지 0 — 라인타공 전용",
              ab_stk["ab"] == 0 and ab_stk["low"] == 0 and ab_stk["stockAttr"] == 0, ab_stk)
        check("A6 02 투톤 기본 조합 연베이지(상단) × 진베이지(하단) — ab=beige · low=beige_d · BEST 추천 조합 활성",
              ab_pressed == "beige" and low_pressed == "beige_d"
              and pg.get_attribute('.apreset[data-v="twotone-beige-d"]', "aria-pressed") == "true"
              and "BEST" in pg.inner_text('.apreset[data-v="twotone-beige-d"]'),
              f"ab={ab_pressed} low={low_pressed}")
        pg.evaluate("() => { const h = Array.from(document.querySelectorAll('#aiDetailSection .asubhead h3')).find(x => x.textContent.indexOf('상단 아트보드 색') === 0); if (h) h.scrollIntoView({ block: 'center' }); }")
        time.sleep(0.3)
        pg.screenshot(path=shot("02_390_art_1000_1000.png"))
        if pg.locator('#aiDetailSection .aswgrid.ab').count() >= 2:
            pg.locator('#aiDetailSection .aswgrid.ab').nth(0).screenshot(path=shot("02b_390_art_top_grid.png"))
            pg.locator('#aiDetailSection .aswgrid.ab').nth(1).screenshot(path=shot("02c_390_art_low_grid.png"))

        # 02 투톤 프리셋 클릭 → sel.sl 반영 (twotone-white-gray → white / twotone-gray-black → dark / twotone-beige-d → oak)
        for pid, slv in (("twotone-white-gray", "white"), ("twotone-gray-black", "dark"), ("twotone-beige-d", "oak")):
            pg.click('.apreset[data-v="%s"]' % pid)
            time.sleep(0.35)
            sv = sel_saved(pg)
            check("A7-%s 02 투톤 프리셋 '%s' → sel.sl=%s 반영" % (pid, pid, slv),
                  sv and sv.get("fin") == "art" and sv.get("sl") == slv, sv and {k: sv.get(k) for k in ("fin", "ab", "low", "sl")})

        # 03 시그니처 → 800/1,200 유지 · 스와치 4색 재고/주문재
        pg.click('.ai .afin[data-v="slat"]')
        time.sleep(0.5)
        s = art_state(pg)
        hint_s = " ".join(s["hint"])
        ratio_s = (s["split"]["low"] / (s["split"]["top"] + s["split"]["low"])) if s["split"] else None
        sws = pg.evaluate("""() => Array.from(document.querySelectorAll('.ai .aswbtn[data-act="sl"]')).map(b => ({
          v: b.getAttribute('data-v'), badge: (b.querySelector('.asw-stk') || {}).textContent || '' }))""")
        check("A8 03 시그니처 — 상단 1,200mm / 하단 800mm 유지 (toneSplit)",
              "상단 1,200mm" in hint_s and "하단 세로결 라인타공 색" in hint_s and "하단 800 · 상단 1,200" in s["note"],
              hint_s[:200] + " | " + s["note"][:120])
        check("A9 03 시그니처 2D 미리보기 분할선 800/1,200 (하단 비율 0.4)", ratio_s is not None and abs(ratio_s - 0.4) < 0.02,
              f"ratio={ratio_s}")
        check("A10 03 시그니처 시공 4색 스와치 — 001 오크 재고 / 002·004·007 주문재",
              len(sws) == 4 and [x["v"] for x in sws] == ["oak", "walnut", "whitewash", "ash"]
              and sws[0]["badge"] == "재고" and all(x["badge"] == "주문재" for x in sws[1:]),
              [(x["v"], x["badge"]) for x in sws])
        pg.evaluate("() => { const h = Array.from(document.querySelectorAll('#aiDetailSection .asubhead h3')).find(x => x.textContent.indexOf('하단 세로결 라인타공 색') === 0); if (h) h.scrollIntoView({ block: 'center' }); }")
        time.sleep(0.3)
        pg.screenshot(path=shot("03_390_slat_800_1200.png"))
        if pg.locator('#aiDetailSection .aswgrid.sl').count():
            pg.locator('#aiDetailSection .aswgrid.sl').first.screenshot(path=shot("03b_390_slat_grid.png"))

        # 확인 시트(desc) — 선택 라벨 재고 배지
        pg.click("#aiBtnDone")
        time.sleep(0.5)
        sheet_ok = pg.evaluate("""() => {
          const rows = Array.from(document.querySelectorAll('.adesc-row'));
          return rows.map(r => ({ k: (r.querySelector('.adesc-k') || {}).textContent || '',
            stk: (r.querySelector('b .asw-stk') || {}).textContent || '' })).filter(x => x.stk);
        }""")
        check("A11 확인 시트 선택 요약 라벨에도 재고/주문재 배지 (03 시그니처 마감 줄)",
              len(sheet_ok) >= 1 and sheet_ok[0]["stk"] in ("재고", "주문재"), sheet_ok)
        pg.keyboard.press("Escape")
        time.sleep(0.3)

        txt = page_text(pg)
        bad_words = [w for w in FORBIDDEN if w in txt.replace(" ", "") or w in txt]
        check("A12 금지어 0건 (런타임 visible text)", len(bad_words) == 0, bad_words)
        # 새 반영 문구에는 금액 숫자 없음 (기존 계약 금액 외 새 금액 0)
        note_nums = re.findall(r"[\d,]+원", " ".join(a["hint"]) + " " + a["note"] + " " + hint_s)
        check("A13 반반 안내·색상 힌트에 금액 노출 0건 (기존 '+0원' 포함 문구만)", all(x == "0원" for x in note_nums), note_nums)
        check("A14 390 콘솔 오류 0 · 페이지 예외 0 · 가로 넘침 0",
              not rec["console"] and not rec["pageerror"] and overflow(pg) == 0,
              f"ov={overflow(pg)} err={rec['console'][:2]} {rec['pageerror'][:2]}")
        ctx.close()

        # ---------- B) 390 · 저층(1800) ----------
        print("\n[B] care-beta 390 · 저층 외고 1,800")
        ctx, pg, rec = new_page(br, 390, 844)
        pg.goto(base + "care-beta.html?c=" + code_low, wait_until="load")
        pg.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=15000)
        time.sleep(0.8)
        pg.click('.ai .afin[data-v="art"]')
        time.sleep(0.5)
        al = art_state(pg)
        hl = " ".join(al["hint"])
        rl = (al["split"]["low"] / (al["split"]["top"] + al["split"]["low"])) if al["split"] else None
        check("B1 저층 02 투톤 — 상단 800mm · 반반 / 하단 800mm · 반반 (벽체 1,600 ÷ 2)",
              "상단 800mm · 반반" in hl and "하단 800mm · 반반" in hl and "하단 800 · 상단 800" in al["note"],
              hl[:200] + " | " + al["note"][:120])
        check("B2 저층 02 투톤 2D 분할선 반반(50:50)", rl is not None and abs(rl - 0.5) < 0.02, f"ratio={rl}")
        pg.evaluate("() => { const h = Array.from(document.querySelectorAll('#aiDetailSection .asubhead h3')).find(x => x.textContent.indexOf('상단 아트보드 색') === 0); if (h) h.scrollIntoView({ block: 'center' }); }")
        time.sleep(0.3)
        pg.screenshot(path=shot("04_390_art_low_800_800.png"))
        if pg.locator('#aiDetailSection .aswgrid.ab').count() >= 2:
            pg.locator('#aiDetailSection .aswgrid.ab').nth(0).screenshot(path=shot("04b_390_art_low_top_grid.png"))
        pg.click('.ai .afin[data-v="slat"]')
        time.sleep(0.5)
        sl_ = art_state(pg)
        hl2 = " ".join(sl_["hint"])
        rl2 = (sl_["split"]["low"] / (sl_["split"]["top"] + sl_["split"]["low"])) if sl_["split"] else None
        check("B3 저층 03 시그니처 — 상단 600mm / 하단 1,000mm 유지 (toneSplit)",
              "상단 600mm" in hl2 and "하단 1,000 · 상단 600" in sl_["note"] and abs((rl2 or 0) - 0.625) < 0.02,
              hl2[:160] + f" ratio={rl2}")
        check("B4 저층 콘솔 0 · 예외 0 · 가로 넘침 0",
              not rec["console"] and not rec["pageerror"] and overflow(pg) == 0,
              f"ov={overflow(pg)} err={rec['console'][:2]}")
        ctx.close()

        # ---------- C) 820 · 1440 ----------
        print("\n[C] care-beta 820 · 1440")
        for vw, vh, tag in ((820, 1180, "820"), (1440, 900, "1440")):
            ctx, pg, rec = new_page(br, vw, vh)
            pg.goto(base + "care-beta.html?c=" + code_std, wait_until="load")
            pg.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=15000)
            time.sleep(0.8)
            pg.click('.ai .afin[data-v="art"]')
            time.sleep(0.4)
            a2 = art_state(pg)
            pg.evaluate("() => { const h = Array.from(document.querySelectorAll('#aiDetailSection .asubhead h3')).find(x => x.textContent.indexOf('상단 아트보드 색') === 0); if (h) h.scrollIntoView({ block: 'center' }); }")
            time.sleep(0.3)
            pg.screenshot(path=shot("05_%s_art_1000_1000.png" % tag))
            if pg.locator('#aiDetailSection .aswgrid.ab').count() >= 2:
                pg.locator('#aiDetailSection .aswgrid.ab').nth(0).screenshot(path=shot("05b_%s_art_top_grid.png" % tag))
            pg.click('.ai .afin[data-v="off"]')
            time.sleep(0.4)
            sw_ok = pg.evaluate("""() => {
              const bs = Array.from(document.querySelectorAll('.ai .aswbtn[data-act="sl"]'));
              const bad = bs.filter(b => { const e = b.querySelector('.asw-stk'); const r = e ? e.getBoundingClientRect() : null;
                return !e || !r || r.width < 10 || r.height < 8; });
              const over = bs.filter(b => b.getBoundingClientRect().right > document.documentElement.clientWidth + 0.5);
              return { n: bs.length, bad: bad.length, over: over.length };
            }""")
            pg.screenshot(path=shot("06_%s_off_swatch_stock.png" % tag))
            check("C-%s 02 투톤 반반 1,000/1,000 · 콘솔 0 · 넘침 0 · 재고 배지 표시" % tag,
                  "상단 1,000mm · 반반" in " ".join(a2["hint"]) and not rec["console"] and not rec["pageerror"]
                  and overflow(pg) == 0 and sw_ok["n"] == 8 and sw_ok["bad"] == 0 and sw_ok["over"] == 0,
                  f"ov={overflow(pg)} sw={sw_ok} err={rec['console'][:2]}")
            ctx.close()

        br.close()

    print("\n──── 결과: PASS %d · FAIL %d ────" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
        sys.exit(1)


if __name__ == "__main__":
    main()

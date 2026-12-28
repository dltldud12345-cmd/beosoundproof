#!/usr/bin/env python3
"""care-beta — 인앱 sticky 3D 슬림화 + 01/02/03 트림 부제 구분 + 03 도면 배치 미리보기 점검 (2026-12-28 #54457).

아이폰 인앱 브라우저(숨고 등)는 상단(~105px)·하단(~75px) 바가 ~180px 을 먹어 가용 뷰포트가 390×664 수준이다.
그 안에서 sticky 3D 카드가 옵션 영역을 덮지 않도록 슬림화했는지, 트림 부제가 서로 다르게 읽히는지,
「03 도면 · 배치」 바깥 미리보기(고객용 A-101 iframe)가 정상 노출되는지 검증한다.

verify-care-allinone-20261227.py 의 모의 Supabase/서버를 그대로 재사용한다(실제 DB 쓰기 0 · 가명 고객A).

  A) 정적 — 수정 파일(care-beta.html 은 ?v= bump 2줄만) · copy-guard --strict 0건
  I) 390×664 (아이폰 인앱 브라우저 시뮬레이션)
     I1 card 전체 높이 ≤ 290px · 상단 고정(top=58) · 아래 옵션 가시 영역(하단 바 위 ~ 카드 아래) ≥ 220px
     I2 스테이지 clamp(185px, 24dvh, 215px) ≈ 185px · 상단 바 ≤ 36px · 토글 ≤ 38px · 카드 상하 padding 6/8
     I3 무드 칩 줄 = sticky 카드 밖(바로 아래 흐름) · 칩 100%(7종) 유지 · 가로 잘림 0 · wrap
     I4 트림 3칸 카드 통째 노출 · 01/02/03 부제 서로 다름 (01 포인트 1면 라인타공 / 02 상·하 아트보드 배색 / 03 + 상단 아트보드 1,200)
     I5 03 시그니처 +120,000원 회귀 0 (클릭 즉시 하단 바 +120,000원 · 3,320,000원 / 01·02 기본 포함 +0원)
  M) 390×844 (일반 모바일)
     M1 sticky 고정 · 카드 높이 ≤ 300 · 아래 가시 영역 확대
     M2 3D 기본 메인 · 2D 보조 탭 · overflow:hidden 0 · 탭 전환 시 scrollY Δ0 · iframe pointer-events:none
     M3 03 도면 · 배치 바깥 미리보기 — #planBox.client-bp iframe 높이·비율(794/1123)·가시성·문서 SVG 로드
     M4 02 투톤 선택 → 도면 iframe src 갱신(bb=…) 후에도 A-101 시트 정상 로드
  R) 360×780 · 1440×900(데스크톱 2컬럼 4:3·칩 카드 안 유지) 회귀 PASS
  C) copy-guard --strict 0건

사용:
    python3 scripts/verify-care-inapp-slim-20261228.py --shots /workspace/shots/care-inapp-slim-20261228
"""
import argparse
import base64
import functools
import importlib.util
import json
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("allin_verify", os.path.join(HERE, "verify-care-allinone-20261227.py"))
ALLIN = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ALLIN)

from playwright.sync_api import sync_playwright  # noqa: E402

PORT = int(os.environ.get("BEO_CARE_INAPP_SLIM_PORT", "8895"))
SHOTS_DEFAULT = "/workspace/shots/care-inapp-slim-20261228"
PASS, FAIL = [], []
CASE = {"id": "20261228-ATLR01", "n": "고객A", "g": "single", "w": 1300, "d": 2000, "h": 1750, "dw": 600,
        "ds": "front", "da": "left", "hg": "right", "df": 1,
        "amt": 3200000, "dp": 1600000, "bl": 1600000, "dep": 1, "dd": "2026-12-27", "m": "",
        "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}}
HEADER_H = 58          # .top 헤더 높이(모바일)
STUCK_TOL = 1.5        # sticky top 오차 허용(px)
CARD_MAX = 290         # 인앱(390×664) sticky 카드 상한
BAND_MIN = 220         # 인앱(390×664) 아래 옵션 가시 영역 하한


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


def wait_ready(pg):
    pg.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
    time.sleep(1.15)   # care-beta 첫 화면 맨 위 고정 타이머(0·120·420·900ms)가 끝난 뒤


def scroll_into_options(pg, offset=150):
    """옵션 섹션(STEP 01)으로 이동 — 첫 화면 맨 위 고정 타이머가 끝난 뒤 scrollY>300 이 유지될 때까지 재시도."""
    sy = 0
    for _ in range(12):
        pg.evaluate("""(off) => { const el = document.getElementById('aiMoodSection'); if (!el) return;
            const y = el.getBoundingClientRect().top + scrollY - off; window.scrollTo(0, y); }""", offset)
        time.sleep(0.32)
        sy = pg.evaluate("() => Math.round(window.scrollY)")
        if sy > 300:
            return sy
    return sy


def place_below_sticky(pg, sel, gap=12):
    """요소(트림 1행)의 top 이 sticky 카드 bottom + gap 에 오도록 스크롤 — 카드에 가리지 않는 실제 가시 상태."""
    r = None
    for _ in range(10):
        r = pg.evaluate("""(sel) => {
            const e = document.querySelector(sel), c = document.getElementById('aiPv');
            if (!e || !c) return null;
            const cb = c.getBoundingClientRect();
            return { top: e.getBoundingClientRect().top, cardBottom: cb.bottom }; }""", sel)
        if not r:
            return None
        d = r["top"] - (r["cardBottom"] + gap)
        if abs(d) < 1:
            break
        pg.evaluate("(d) => window.scrollBy(0, d)", d)
        time.sleep(0.25)
    return r


def pv_metrics(pg):
    return pg.evaluate("""() => {
        const q = s => document.querySelector(s);
        const R = e => { if (!e) return null; const b = e.getBoundingClientRect(); return { top: Math.round(b.top * 10) / 10, bottom: Math.round(b.bottom * 10) / 10, height: Math.round(b.height * 10) / 10, width: Math.round(b.width * 10) / 10 }; };
        const card = q('#aiPv'), bar = q('#aiBar'), tg = q('#aiPvToggle'), seg = q('#aiPvSeg'), stg = q('#aiPvStage'), chips = q('#aiPvChips');
        const cr = R(card), br = R(bar);
        const cs = getComputedStyle(card);
        return { card: cr, bar: br, stage: R(stg), seg: R(seg), toggle: R(tg), chips: R(chips),
                 cardPadTop: parseFloat(cs.paddingTop), cardPadBottom: parseFloat(cs.paddingBottom),
                 cardPos: cs.position, cardTopCss: cs.top, stuck: q('.ai').classList.contains('is-stuck'),
                 band: br ? Math.round((br.top - cr.bottom) * 10) / 10 : null,
                 scrollY: Math.round(window.scrollY), vw: innerWidth, vh: innerHeight };
    }""")


def chips_state(pg):
    return pg.evaluate("""() => {
        const card = document.getElementById('aiPv'), chips = document.getElementById('aiPvChips');
        const cs = getComputedStyle(chips);
        const arr = Array.from(chips.querySelectorAll('.aipv-chip')).map(e => {
            const r = e.getBoundingClientRect();
            return { t: e.textContent.trim(), left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width), h: Math.round(r.height),
                     sw: e.scrollWidth, cw: e.clientWidth };
        });
        return { parentIsCard: chips.parentNode === card, prevIsCard: chips.previousElementSibling === card,
                 isCardNextSibling: !!(card.nextElementSibling === chips),
                 display: cs.display, wrap: cs.flexWrap, overflowX: cs.overflowX, count: arr.length, chips: arr,
                 docOv: document.documentElement.scrollWidth - document.documentElement.clientWidth };
    }""")


def trim_state(pg):
    return pg.evaluate("""() => {
        const card = document.getElementById('aiPv').getBoundingClientRect(), bar = document.getElementById('aiBar').getBoundingClientRect();
        return {
            cardBottom: card.bottom, barTop: bar.top,
            items: Array.from(document.querySelectorAll('#aiMoodSection .afin')).map(e => {
                const r = e.getBoundingClientRect(), sm = e.querySelector('small');
                const sr = sm.getBoundingClientRect();
                return { v: e.getAttribute('data-v'), name: e.querySelector('b').textContent.trim(),
                         sub: sm.innerText.replace(/\\s+/g, ' ').trim(),
                         price: e.querySelector('.afin-pr').textContent.trim(),
                         top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right), height: Math.round(r.height),
                         subOverflow: sm.scrollWidth - sm.clientWidth, subRight: Math.round(sr.right), subBoxRight: Math.round(r.right) };
            }) };
    }""")


def plan_state(pg):
    return pg.evaluate("""() => {
        const sec = document.querySelector('.plan'), box = document.getElementById('planBox'), fr = document.getElementById('planFrame');
        const R = e => { if (!e) return null; const b = e.getBoundingClientRect(), cs = getComputedStyle(e);
            return { top: Math.round(b.top), bottom: Math.round(b.bottom), height: Math.round(b.height * 10) / 10, width: Math.round(b.width * 10) / 10,
                     opacity: cs.opacity, display: cs.display, visibility: cs.visibility }; };
        let docSvg = false, docTitle = null, docNodes = 0, docSvgH = 0;
        try {
            const d = fr && (fr.contentDocument || fr.contentWindow.document);
            const svg = d && d.querySelector('svg[data-bp-client-sheet]');
            docSvg = !!svg; docTitle = d ? d.title : null;
            if (svg){ docNodes = svg.querySelectorAll('*').length; docSvgH = Math.round(svg.getBoundingClientRect().height); }
        } catch (e) {}
        const hit = document.getElementById('planHit');
        return { sec: R(sec), head: R(document.querySelector('.plan-h')), headTx: (document.querySelector('.plan-h') || {}).innerText || '',
                 box: R(box), boxClass: box ? box.className : null, fr: R(fr), frSrc: fr ? fr.getAttribute('src') : null,
                 docSvg, docTitle, docNodes, docSvgH,
                 hit: hit ? { href: hit.getAttribute('href'), ...R(hit) } : null,
                 note: R(document.getElementById('planNote')),
                 rvOp: Array.from(document.querySelectorAll('.plan [data-rv]')).map(e => getComputedStyle(e).opacity),
                 vh: innerHeight, vw: innerWidth };
    }""")


def bar(pg):
    return pg.evaluate("""() => ({
        l1: document.getElementById('aiBarL1').innerText.replace(/\\s+/g, ' ').trim(),
        l2: document.getElementById('aiBarL2').innerText.replace(/\\s+/g, ' ').trim(),
        combo: document.getElementById('aiBarCombo').innerText.replace(/\\s+/g, ' ').trim() })""")


def safe_tap(pg, sel, idx=0, wait=0.35):
    pg.evaluate("""([s, i]) => {
        const e = document.querySelectorAll(s)[i]; if (!e) return;
        const r = e.getBoundingClientRect(), vh = innerHeight;
        const topSafe = innerWidth < 1024 ? Math.min(vh * 0.62, 380) : 110;
        const botSafe = vh - 120;
        const cy = (r.top + r.bottom) / 2;
        if (cy < topSafe || cy > botSafe) window.scrollBy(0, cy - (topSafe + botSafe) / 2);
    }""", [sel, idx])
    time.sleep(0.2)
    pg.locator(sel).nth(idx).click()
    time.sleep(wait)


def run(pg):
    return ALLIN.wait_until(lambda: pg.evaluate("() => document.getElementById('aiPv3d').classList.contains('is-ready')"), 70)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=SHOTS_DEFAULT)
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)

    def shot(n):
        return os.path.join(args.shots, n)

    # ================= A) 정적 — 수정 범위 · copy-guard =================
    def git(*argv):
        return subprocess.run(["git"] + list(argv), cwd=ROOT, capture_output=True, text=True).stdout

    def _clean(paths):
        return [x.strip() for x in paths if x.strip() and "__pycache__" not in x and not x.endswith(".pyc")]

    changed_now = set(_clean(git("diff", "--name-only", "origin/main").splitlines()))
    changed_now |= set(_clean(git("ls-files", "--others", "--exclude-standard").splitlines()))
    # 커밋 후에는 origin/main...HEAD 기준으로 확인한다
    if not changed_now:
        changed_now = set(_clean(git("diff", "--name-only", "origin/main...HEAD").splitlines()))
    allowed = {"care-beta.html", "assets/care-allin.css", "assets/care-allin.js", "scripts/verify-care-inapp-slim-20261228.py"}
    check("A1 정적 — 변경 파일은 care-beta.html · assets/care-allin.css · assets/care-allin.js · 이 검증 스크립트만",
          changed_now <= allowed and "assets/care-allin.css" in changed_now and "assets/care-allin.js" in changed_now,
          "changed=" + json.dumps(sorted(changed_now), ensure_ascii=False))

    def cb_lines(diff_txt):
        return [ln for ln in diff_txt.splitlines()
                if (ln.startswith("+") or ln.startswith("-")) and not ln.startswith("+++") and not ln.startswith("---")]
    cb_changed = cb_lines(git("diff", "origin/main", "--", "care-beta.html"))
    if not cb_changed:   # 커밋 후(origin/main...HEAD)
        cb_changed = cb_lines(git("diff", "origin/main...HEAD", "--", "care-beta.html"))
    cb_plus = [ln for ln in cb_changed if ln.startswith("+")]
    cb_minus = [ln for ln in cb_changed if ln.startswith("-")]
    cb_ok = (len(cb_plus) == 2 and len(cb_minus) == 2
             and all(("care-allin.css?v=20261228" in ln or "care-allin.js?v=20261228" in ln) for ln in cb_changed)
             and any("care-allin.css?v=20261228h" in ln for ln in cb_plus)
             and any("care-allin.js?v=20261228h" in ln for ln in cb_plus))
    check("A2 정적 — care-beta.html 수정 최소(자산 ?v= bump 2줄만 · PR #391 충돌 최소)",
          cb_ok, " | ".join(x.strip() for x in cb_changed))

    cg = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check-copy-guard.py"), "--strict"],
                        cwd=ROOT, capture_output=True, text=True)
    check("A3 copy-guard --strict — 검출 0건 (exit 0)", cg.returncode == 0 and "검출 0건" in (cg.stdout + cg.stderr),
          (cg.stdout + cg.stderr).strip().splitlines()[-1] if (cg.stdout + cg.stderr).strip() else "")

    handler = functools.partial(ALLIN.Quiet, directory=ROOT)
    httpd = ALLIN.Server(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"
    code = contract_code()
    url = base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + code + "&p4=" + ALLIN.CASE_P4

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        try:
            # ================= I) 390×664 — 아이폰 인앱 브라우저 시뮬레이션 =================
            ctx, pg, rec = ALLIN.new_page(browser, 390, 664)
            pg.goto(url, wait_until="load")
            wait_ready(pg)
            auto_scroll(pg)

            # 스크롤 전 토글/칩 위치 확인용 — 옵션 섹션으로
            scroll_into_options(pg)
            time.sleep(0.4)
            m = pv_metrics(pg)
            check("I1[390×664] sticky 카드 상단 고정(top=58) · 전체 높이 ≤ 290px · 아래 옵션 가시 영역(하단 바 위 ~ 카드 아래) ≥ 220px",
                  m["cardPos"] == "sticky" and abs(m["card"]["top"] - HEADER_H) <= STUCK_TOL and m["stuck"]
                  and m["card"]["height"] <= CARD_MAX and m["band"] >= BAND_MIN,
                  f"card={m['card']['height']}px top={m['card']['top']} band={m['band']}px barTop={m['bar']['top']} cardBottom={m['card']['bottom']}")

            check("I2[390×664] 슬림 수치 — 스테이지 clamp(185px, 24dvh, 215px)≈185px · 상단 바 ≤ 36px · 토글 ≤ 38px · 카드 padding 상하 6/8",
                  abs(m["stage"]["height"] - 185) <= 2.5 and m["seg"]["height"] <= 36.5 and m["toggle"]["height"] <= 38.5
                  and abs(m["cardPadTop"] - 6) <= 0.6 and abs(m["cardPadBottom"] - 8) <= 0.6,
                  f"stage={m['stage']['height']} seg={m['seg']['height']} toggle={m['toggle']['height']} pad={m['cardPadTop']}/{m['cardPadBottom']}")

            # I3: 무드 칩 줄 — sticky 카드 밖 · 100% · 가로 잘림 0
            ch = chips_state(pg)
            chips_ok = (ch["isCardNextSibling"] and not ch["parentIsCard"] and ch["wrap"] == "wrap"
                        and ch["count"] >= 6 and ch["docOv"] == 0
                        and all(c["right"] <= 390 and c["w"] > 0 and c["h"] > 0 and c["sw"] <= c["cw"] + 1 for c in ch["chips"]))
            texts = [c["t"] for c in ch["chips"]]
            check("I3[390×664] 무드 칩 줄 = sticky 카드 밖(카드 바로 아래 흐름) · wrap 접힘 · 칩 100% 유지 · 가로 잘림 0",
                  chips_ok and any("라인타공 메이플 005" in t for t in texts) and any(t == "외부 화이트" for t in texts)
                  and any("아트보드 연베이지" in t for t in texts) and any(t.startswith("문 ") for t in texts),
                  f"count={ch['count']} wrap={ch['wrap']} parentIsCard={ch['parentIsCard']} nextSibling={ch['isCardNextSibling']} "
                  f"maxRight={max(c['right'] for c in ch['chips'])} cut={[c['t'] for c in ch['chips'] if c['sw'] > c['cw'] + 1]}")
            pg.evaluate("() => { const c = document.getElementById('aiPvChips'); window.scrollTo(0, c.getBoundingClientRect().top + scrollY - 360); }")
            time.sleep(0.35)
            pg.screenshot(path=shot("inapp-390x664-chips.png"))

            # I4: 트림 3칸 카드 통째 노출 + 부제 구분
            place_below_sticky(pg, "#aiMoodSection .afins", 12)
            time.sleep(0.35)
            tr = trim_state(pg)
            items = tr["items"]
            fully = all(it["top"] >= tr["cardBottom"] - 0.5 and it["bottom"] <= tr["barTop"] + 0.5 and it["left"] >= 0 and it["right"] <= 390 for it in items)
            subs = [it["sub"] for it in items]
            names = [it["name"] for it in items]
            check("I4[390×664] 트림 3칸 카드(01 스탠다드 · 02 투톤 · 03 시그니처) 한 행 통째 노출 — sticky 카드 아래 ~ 하단 바 위",
                  len(items) == 3 and names == ["01 스탠다드", "02 투톤", "03 시그니처"] and fully
                  and all(it["subOverflow"] <= 1 for it in items),
                  f"row={items[0]['top']}~{items[0]['bottom']} cardBottom={round(tr['cardBottom'])} barTop={round(tr['barTop'])} h={items[0]['height']}")
            check("I4a[390×664] 01/02/03 부제 서로 다름 — 01 「포인트 1면 라인타공」 · 02 「상·하 아트보드 배색」 · 03 「+ 상단 아트보드 1,200」",
                  len(set(subs)) == 3
                  and subs[0] == "통 아트보드 포인트 1면 라인타공" and subs[1] == "상·하 아트보드 배색"
                  and subs[2] == "하단 세로결 800 + 상단 아트보드 1,200"
                  and "포인트 1면 라인타공 기본" not in " ".join(subs),
                  json.dumps(subs, ensure_ascii=False))
            pg.screenshot(path=shot("inapp-390x664-sticky.png"))

            # I5: 03 시그니처 +120,000원 회귀 0 · 01/02 기본 포함 +0원
            p01, p02, p03 = items[0]["price"], items[1]["price"], items[2]["price"]
            b0 = bar(pg)
            safe_tap(pg, '#aiMoodSection .afin[data-v="slat"]', wait=0.3)
            b3 = bar(pg)
            safe_tap(pg, '#aiMoodSection .afin[data-v="art"]', wait=0.3)
            b2 = bar(pg)
            safe_tap(pg, '#aiMoodSection .afin[data-v="off"]', wait=0.3)
            b1 = bar(pg)
            check("I5[390×664] 금액 회귀 0 — 01·02 「기본 포함 (+0원)」 · 03 「+120,000원」 → 클릭 즉시 하단 바 옵션 추가 +120,000원 / 최종 3,320,000원 (투톤 3,200,000원 유지)",
                  p01 == "기본 포함 (+0원)" and p02 == "기본 포함 (+0원)" and p03 == "+120,000원"
                  and "옵션 추가 +0원" in b0["l1"] and "3,200,000원" in b0["l2"]
                  and "옵션 추가 +120,000원" in b3["l1"] and "3,320,000원" in b3["l2"]
                  and "옵션 추가 +0원" in b2["l1"] and "3,200,000원" in b2["l2"]
                  and "옵션 추가 +0원" in b1["l1"] and "3,200,000원" in b1["l2"],
                  json.dumps({"prices": [p01, p02, p03], "sig": b3["l1"] + " / " + b3["l2"], "art": b2["l1"] + " / " + b2["l2"]}, ensure_ascii=False))

            # I6: 3D 모드에서도 카드 높이 유지(토글·3D iframe 포함)
            ok3, _ = run(pg)
            safe_tap(pg, '#aiPvSeg [data-pv="3d"]', wait=0.2)
            time.sleep(0.5)
            m3 = pv_metrics(pg)
            check("I6[390×664] 3D 모드에서도 카드 높이 ≤ 290px 유지 · 토글 34px 보존 · 아래 가시 영역 ≥ 220px",
                  ok3 and m3["card"]["height"] <= CARD_MAX and m3["band"] >= BAND_MIN and m3["toggle"]["height"] <= 38.5,
                  f"card={m3['card']['height']} band={m3['band']} toggle={m3['toggle']['height']} ready={ok3}")
            check("I7[390×664] 가로 넘침 0 · 콘솔/페이지 오류 0",
                  ALLIN.overflow(pg) == 0 and not rec["console"] and not rec["pageerror"],
                  f"ov={ALLIN.overflow(pg)} {rec['console'][:2] + rec['pageerror'][:2]}")
            ctx.close()

            # ================= M) 390×844 — 일반 모바일 =================
            ctx2, pg2, rec2 = ALLIN.new_page(browser, 390, 844)
            pg2.goto(url, wait_until="load")
            wait_ready(pg2)
            auto_scroll(pg2)
            scroll_into_options(pg2)
            time.sleep(0.4)
            m8 = pv_metrics(pg2)
            check("M1[390×844] sticky 고정(top=58) · 카드 높이 ≤ 300px(기존 434 → 슬림) · 아래 가시 영역 ≥ 300px",
                  m8["cardPos"] == "sticky" and abs(m8["card"]["top"] - HEADER_H) <= STUCK_TOL and m8["stuck"]
                  and m8["card"]["height"] <= 300 and m8["band"] >= 300
                  and 190 <= m8["stage"]["height"] <= 215,
                  f"card={m8['card']['height']} stage={m8['stage']['height']} band={m8['band']}")

            # M2: 3D 기본 메인 · 2D 보조 탭
            ok3m, t3 = run(pg2)
            time.sleep(0.6)
            st_3d = pg2.evaluate("""() => ({
                pvMode: document.getElementById('aiPvStage').getAttribute('data-pvmode'),
                p3d: document.querySelector('#aiPvSeg [data-pv="3d"]').getAttribute('aria-pressed'),
                p2d: document.querySelector('#aiPvSeg [data-pv="2d"]').getAttribute('aria-pressed'),
                h3: document.getElementById('aiPv3d').hidden, hidden2d: document.getElementById('aiPv2d').getAttribute('aria-hidden'),
                pe: getComputedStyle(document.querySelector('#aiPv3d iframe')).pointerEvents,
                htmlOvY: getComputedStyle(document.documentElement).overflowY, bodyOvY: getComputedStyle(document.body).overflowY,
                htmlOvX: getComputedStyle(document.documentElement).overflowX, bodyOvX: getComputedStyle(document.body).overflowX,
                touchLock: document.documentElement.classList.contains('aipv-touch-lock'),
                fullLock: document.documentElement.classList.contains('aipv-full-lock') })""")
            check("M2[390×844] 3D 기본 메인 — 3D 미리보기 활성(aria-pressed=true) · 3D iframe 준비(is-ready) · 2D 보조 탭(aria-pressed=false) · pointer-events:none",
                  ok3m and st_3d["pvMode"] == "3d" and st_3d["p3d"] == "true" and st_3d["p2d"] == "false"
                  and st_3d["h3"] is False and st_3d["hidden2d"] == "true" and st_3d["pe"] == "none",
                  json.dumps({"ready": ok3m, "t": round(t3, 1), **st_3d}, ensure_ascii=False))
            check("M2a[390×844] overflow:hidden 0 — html/body overflowY·overflowX 모두 hidden 아님 · 터치/전체화면 잠금 클래스 없음",
                  all(st_3d[k] != "hidden" for k in ("htmlOvY", "bodyOvY", "htmlOvX", "bodyOvX"))
                  and not st_3d["touchLock"] and not st_3d["fullLock"],
                  json.dumps({k: st_3d[k] for k in ("htmlOvY", "bodyOvY", "htmlOvX", "bodyOvX", "touchLock", "fullLock")}, ensure_ascii=False))

            sy0 = pg2.evaluate("() => Math.round(window.scrollY)")
            pg2.locator('#aiPvSeg [data-pv="2d"]').click()
            time.sleep(0.4)
            sy1 = pg2.evaluate("() => Math.round(window.scrollY)")
            st_2d = pg2.evaluate("""() => { const svg = document.querySelector('#aiPvWrap svg'); const r = svg.getBoundingClientRect();
                return { pvMode: document.getElementById('aiPvStage').getAttribute('data-pvmode'),
                         p3d: document.querySelector('#aiPvSeg [data-pv="3d"]').getAttribute('aria-pressed'),
                         p2d: document.querySelector('#aiPvSeg [data-pv="2d"]').getAttribute('aria-pressed'),
                         h3: document.getElementById('aiPv3d').hidden, hidden2d: document.getElementById('aiPv2d').getAttribute('aria-hidden'),
                         svgW: Math.round(r.width), svgH: Math.round(r.height),
                         pv2dHidden: document.getElementById('aiPv2d').hidden }; }""")
            check("M2b[390×844] 2D 도면 보조 탭 — data-pvmode=2d · 3D 레이어 hidden · 2D SVG(폭>0) 노출 · 탭 전환 시 scrollY Δ0",
                  st_2d["pvMode"] == "2d" and st_2d["p3d"] == "false" and st_2d["p2d"] == "true" and st_2d["h3"] is True
                  and st_2d["hidden2d"] is None and st_2d["svgW"] > 200 and st_2d["svgH"] > 100
                  and abs(sy1 - sy0) == 0,
                  json.dumps({**st_2d, "dScrollY": sy1 - sy0}, ensure_ascii=False))
            pg2.locator('#aiPvSeg [data-pv="3d"]').click()
            time.sleep(0.4)
            sy2 = pg2.evaluate("() => Math.round(window.scrollY)")
            st_back = pg2.evaluate("""() => ({ pvMode: document.getElementById('aiPvStage').getAttribute('data-pvmode'),
                h3: document.getElementById('aiPv3d').hidden, ready: document.getElementById('aiPv3d').classList.contains('is-ready'),
                iframes: document.querySelectorAll('#aiPv3d iframe').length })""")
            check("M2c[390×844] 3D 탭 복귀 — 같은 iframe 유지(재생성 0) · data-pvmode=3d · scrollY Δ0",
                  st_back["pvMode"] == "3d" and st_back["h3"] is False and st_back["ready"] and st_back["iframes"] == 1
                  and abs(sy2 - sy1) == 0,
                  json.dumps({**st_back, "dScrollY": sy2 - sy1}, ensure_ascii=False))
            place_below_sticky(pg2, "#aiMoodSection .afins", 12)
            time.sleep(0.35)
            pg2.screenshot(path=shot("mobile-390x844-sticky.png"))

            # M3: 03 도면 · 배치 바깥 미리보기 정상 노출
            pg2.evaluate("() => { const el = document.querySelector('.plan'); window.scrollTo(0, el.getBoundingClientRect().top + scrollY - 66); }")
            time.sleep(0.8)
            pl = plan_state(pg2)
            ratio = pl["fr"]["height"] / pl["fr"]["width"] if pl["fr"] else 0
            vis_in_view = pl["head"] and pl["fr"] and pl["head"]["top"] >= HEADER_H and pl["fr"]["bottom"] <= 844 + 1
            check("M3[390×844] 03 도면 · 배치 바깥 미리보기 정상 — 헤더 「03 도면 · 배치」 노출 · #planBox.client-bp · iframe 비율 794/1123(≈470px) · opacity 1 · 뷰포트 안",
                  "03" in pl["headTx"] and "도면" in pl["headTx"] and pl["boxClass"] == "plan-body client-bp"
                  and pl["fr"] and pl["fr"]["height"] >= 440 and abs(ratio - 1123 / 794) <= 0.02
                  and pl["fr"]["opacity"] == "1" and pl["fr"]["display"] == "block" and pl["fr"]["visibility"] == "visible"
                  and vis_in_view and all(o == "1" for o in pl["rvOp"]) and pl["box"]["height"] >= 480,
                  json.dumps({"head": pl["headTx"].replace("\n", " "), "boxClass": pl["boxClass"], "fr": pl["fr"], "ratio": round(ratio, 4),
                              "rvOp": pl["rvOp"]}, ensure_ascii=False))
            check("M3a[390×844] 도면 미리보기 문서 실제 로드 — iframe contentDocument 에 svg[data-bp-client-sheet] · 제목 「고객용 A-101 벽체 평면도 — 고객A」 · plan-hit 링크 걸림",
                  pl["docSvg"] and pl["docNodes"] > 40 and pl["docTitle"] and "A-101" in pl["docTitle"] and "고객A" in pl["docTitle"]
                  and pl["hit"] and "blueprint.html" in (pl["hit"]["href"] or "") and "client=1" in (pl["hit"]["href"] or "")
                  and pl["hit"]["height"] >= pl["box"]["height"] - 30,
                  json.dumps({"docSvg": pl["docSvg"], "nodes": pl["docNodes"], "title": pl["docTitle"], "src": (pl["frSrc"] or "")[:120]}, ensure_ascii=False))
            pg2.screenshot(path=shot("plan-section-390.png"))

            # M4: 02 투톤 선택 + 상단 아트보드 색 변경 → 도면 iframe src 갱신 후에도 정상 로드
            src_before = pl["frSrc"]
            safe_tap(pg2, '#aiMoodSection .afin[data-v="art"]', wait=0.45)
            safe_tap(pg2, '#aiDetailSection [data-act="ab"][data-v="white"]', wait=0.5)
            time.sleep(0.6)
            res = ALLIN.wait_until(lambda: pg2.evaluate("""() => { try { const fr = document.getElementById('planFrame');
                const d = fr && (fr.contentDocument || fr.contentWindow.document);
                return !!(d && d.querySelector('svg[data-bp-client-sheet]')); } catch (e) { return false; } }"""), 15)
            pg2.evaluate("() => { const el = document.querySelector('.plan'); window.scrollTo(0, el.getBoundingClientRect().top + scrollY - 66); }")
            time.sleep(0.5)
            pl2 = plan_state(pg2)
            check("M4[390×844] 02 투톤 + 상단 아트보드 화이트 → 도면 iframe src 갱신(bb=…) · #planBox.client-bp + A-101 시트 정상 재로드 · 높이 유지",
                  src_before != pl2["frSrc"] and "bb=%ED%99%94%EC%9D%B4%ED%8A%B8" in (pl2["frSrc"] or "")
                  and res[0] and pl2["boxClass"] == "plan-body client-bp"
                  and pl2["docSvg"] and pl2["fr"]["height"] >= 440 and ALLIN.overflow(pg2) == 0,
                  json.dumps({"changed": src_before != pl2["frSrc"], "src": (pl2["frSrc"] or "")[:150], "okIn": round(res[1], 1)}, ensure_ascii=False))
            pg2.screenshot(path=shot("plan-section-390-twotone.png"))

            # M5: 스크롤 내 3D 미리보기 고정 유지 (옵션 패널만 스크롤)
            scroll_into_options(pg2)
            time.sleep(0.3)
            tops = []
            for dy in (500, 900):
                pg2.evaluate("(d) => window.scrollBy(0, d)", dy)
                time.sleep(0.3)
                tops.append(pv_metrics(pg2)["card"]["top"])
            check("M5[390×844] 아래로 1,400px 스크롤해도 미리보기 top=58 고정 유지 · is-stuck",
                  all(abs(t - HEADER_H) <= STUCK_TOL for t in tops) and pv_metrics(pg2)["stuck"], f"tops={tops}")
            check("M6[390×844] 가로 넘침 0 · 콘솔/페이지 오류 0",
                  ALLIN.overflow(pg2) == 0 and not rec2["console"] and not rec2["pageerror"],
                  f"ov={ALLIN.overflow(pg2)} {rec2['console'][:2] + rec2['pageerror'][:2]}")
            ctx2.close()

            # ================= R) 360×780 회귀 =================
            ctx3, pg3, rec3 = ALLIN.new_page(browser, 360, 780)
            pg3.goto(url, wait_until="load")
            wait_ready(pg3)
            auto_scroll(pg3)
            scroll_into_options(pg3)
            time.sleep(0.4)
            m36 = pv_metrics(pg3)
            place_below_sticky(pg3, "#aiMoodSection .afins", 12)
            time.sleep(0.3)
            tr36 = trim_state(pg3)
            ch36 = chips_state(pg3)
            ov36 = pg3.evaluate("""() => { const over = [];
                document.querySelectorAll('#aiMoodSection .afin, #aiMoodSection .apreset, #aiMoodSection .altemp, #aiPv .aipv-segb, #aiPv .aipv-mood, #aiPvToggle .aipv-tgbtn').forEach(e => {
                  if (e.scrollWidth > e.clientWidth + 1) over.push('inner:' + (e.className || '') + ':' + (e.textContent || '').trim().slice(0, 12));
                });
                return over; }""")
            full36 = all(it["top"] >= tr36["cardBottom"] - 0.5 and it["bottom"] <= tr36["barTop"] + 0.5 and it["left"] >= 0 and it["right"] <= 360
                         and it["subOverflow"] <= 1 for it in tr36["items"])
            check("R1[360×780] 회귀 — sticky top=58 · 카드 ≤ 290px · 아래 가시 ≥ 220px · 트림 3칸 통째 · 가로 넘침 0 · 오류 0",
                  m36["cardPos"] == "sticky" and abs(m36["card"]["top"] - HEADER_H) <= STUCK_TOL and m36["stuck"]
                  and m36["card"]["height"] <= CARD_MAX and m36["band"] >= BAND_MIN and full36
                  and ALLIN.overflow(pg3) == 0 and ch36["docOv"] == 0 and not ov36
                  and not rec3["console"] and not rec3["pageerror"],
                  f"card={m36['card']['height']} band={m36['band']} trimsFull={full36} ov={ov36} docOv={ALLIN.overflow(pg3)}")
            ctx3.close()

            # ================= D) 1440×900 데스크톱 회귀 =================
            ctx4, pg4, rec4 = ALLIN.new_page(browser, 1440, 900)
            pg4.goto(url, wait_until="load")
            wait_ready(pg4)
            auto_scroll(pg4)
            pg4.evaluate("() => { const el = document.getElementById('aiMoodSection'); window.scrollTo(0, el.getBoundingClientRect().top + scrollY - 100); }")
            time.sleep(0.4)
            d = pv_metrics(pg4)
            dg = pg4.evaluate("""() => { const ai = document.querySelector('.ai'); const cs = getComputedStyle(ai);
                const chips = document.getElementById('aiPvChips');
                return { display: cs.display, cols: cs.gridTemplateColumns.split(' ').length,
                         chipsInCard: chips.parentNode === document.getElementById('aiPv'),
                         chipsWrap: getComputedStyle(chips).flexWrap,
                         bodyW: Math.round(document.getElementById('aiBody').getBoundingClientRect().width) }; }""")
            check("D1[1440×900] 데스크톱 2컬럼 유지 — 좌 3D sticky 카드 고정(top=74 · 폭 518) · 스테이지 4:3(490×368 · 기존 비율 유지) · 상단 바 52 · 토글 46 · 칩 카드 안(기존 그대로)",
                  dg["display"] == "grid" and dg["cols"] == 2 and dg["chipsInCard"] and dg["chipsWrap"] == "wrap" and dg["bodyW"] == 420
                  and d["cardPos"] == "sticky" and abs(d["card"]["top"] - 74) <= 1.5 and abs(d["card"]["width"] - 518) <= 2
                  and abs(d["stage"]["width"] - 490) <= 2 and abs(d["stage"]["height"] - 368) <= 4
                  and abs(d["seg"]["height"] - 52) <= 1.5 and abs(d["toggle"]["height"] - 46) <= 1.5,
                  json.dumps({"grid": dg, "card": d["card"], "stage": d["stage"], "seg": d["seg"]["height"], "toggle": d["toggle"]["height"]}, ensure_ascii=False))
            pg4.screenshot(path=shot("desktop-1440.png"))
            check("D2[1440×900] 데스크톱 콘솔/페이지 오류 0 · 가로 넘침 0",
                  ALLIN.overflow(pg4) == 0 and not rec4["console"] and not rec4["pageerror"],
                  f"ov={ALLIN.overflow(pg4)} {rec4['console'][:2] + rec4['pageerror'][:2]}")
            ctx4.close()
        finally:
            browser.close()
    httpd.shutdown()

    print("\n===== RESULT =====")
    print(f"PASS {len(PASS)} · FAIL {len(FAIL)}")
    if FAIL:
        for f in FAIL:
            print("  FAIL: " + f)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())

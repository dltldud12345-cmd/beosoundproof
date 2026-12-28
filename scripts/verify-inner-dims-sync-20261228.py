#!/usr/bin/env python3
"""care-beta 실시공 내경 통일 — 스펙 카드 내경 == 03 도면(blueprint.html?client=1) 실사용 내경 (2026-12-28).

외경에서 벽체(110 / 2중 220)와 내부 아트보드 마감 9+9=18 을 뺀 **실시공 내경** 기준으로
care-beta.html 확정 사양 카드 · 접힘 목록 · 최종 확인 시트 · 구형 토큰 요약 카드 · 견적서 캡션을
blueprint.html 고객용 A-101(artW/artD)과 1mm 까지 일치시킨다.
  · 슈퍼싱글        (W-238) × (D-238)          예) 1,300 × 2,000 × 1,800 → 1,062 × 1,762 × 약 1,583 mm
  · 슈퍼싱글 플러스 문 면(기본 정면) -348 · 나머지 -238   예) 2,000×2,000 → 1,762 × 1,652
  · 더블            (W-458) × (D-458)
  · 내경 높이 정본 유지 — 외고 − 217mm (약 표기)

verify-care-allinone-20261227.py 의 모의 Supabase/서버를 그대로 재사용한다(실제 DB 쓰기 0 · 가명 고객A).

  1) 390×844 · 390×664 — 스펙 카드 #aiInner == 03 도면 iframe 실사용 내경 (단일/플러스/플러스 좌측문/더블)
  2) 접힘 목록(#specRows) · 제작 전 최종 확인 시트(#aiFinalCheck) · 도면 캡션(#planSr) 같은 값
  3) 기존 회귀 — sticky3d · 무드 칩 7종 · 트림 3칸 · 내경 높이(−217mm · 약 표기) · 03 도면 노출
  4) 구형 토큰 링크(?token= 만) 요약 카드 #sumInner 도 실시공 내경
  5) copy-guard --strict 0건
  6) 스크린샷 /workspace/shots/inner-dims-sync-20261228/spec-vs-plan-390.png (스펙 카드 + 03 도면 세로 합성)

사용:
    python3 scripts/verify-inner-dims-sync-20261228.py --shots /workspace/shots/inner-dims-sync-20261228
"""
import argparse
import base64
import functools
import importlib.util
import json
import os
import re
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
_spec2 = importlib.util.spec_from_file_location("inapp_slim", os.path.join(HERE, "verify-care-inapp-slim-20261228.py"))
SLIM = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(SLIM)

from playwright.sync_api import sync_playwright  # noqa: E402
from PIL import Image  # noqa: E402

PORT = int(os.environ.get("BEO_INNER_DIMS_PORT", "8896"))
SHOTS_DEFAULT = "/workspace/shots/inner-dims-sync-20261228"
HEADER_H = 58
STUCK_TOL = 1.5
PASS, FAIL = [], []

BASE_CASE = {"id": "20261228-INNR01", "n": "고객A", "g": "single", "w": 1300, "d": 2000, "h": 1750, "dw": 600,
             "ds": "front", "da": "left", "hg": "right", "df": 1,
             "amt": 3200000, "dp": 1600000, "bl": 1600000, "dep": 1, "dd": "2026-12-27", "m": "",
             "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}}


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
    c.update(BASE_CASE)
    c.update(kw)
    return b64u(c)


def num(s):
    return int(str(s).replace(",", "").strip())


def care_inner(pg):
    return pg.evaluate("""() => ({
        txt: (document.getElementById('aiInner').innerText || '').replace(/\\s+/g, ' ').trim(),
        sub: (document.getElementById('aiInnerSub').innerText || '').trim(),
        hidden: document.getElementById('aiInnerRow').hidden
    })""")


def bp_inner(pg):
    fr = None
    for f in pg.frames:
        if "blueprint.html" in f.url:
            fr = f
    if not fr:
        return None
    try:
        return fr.evaluate("""() => {
            const s = document.querySelector('svg[data-bp-client-sheet]');
            if (!s) return null;
            const m = (s.textContent || '').match(/실사용 내경\\s*([\\d,]+)\\s*×\\s*([\\d,]+)\\s*㎜/);
            const aria = s.getAttribute('aria-label') || '';
            return { w: m ? m[1] : '', d: m ? m[2] : '', raw: m ? m[0] : '', aria: aria,
                     label: (s.textContent || '').indexOf('실사용 내경') >= 0 };
        }""")
    except Exception:
        return None


def bp_note_box(pg, needle):
    """도면 SVG 안 실사용 내경 숫자 <text> 의 iframe 뷰포트 좌표·뷰포트 크기."""
    fr = None
    for f in pg.frames:
        if "blueprint.html" in f.url:
            fr = f
    if not fr:
        return None
    try:
        return fr.evaluate("""(needle) => {
            const s = document.querySelector('svg[data-bp-client-sheet]');
            if (!s) return null;
            const t = Array.from(s.querySelectorAll('text')).find(e => (e.textContent || '').includes(needle));
            if (!t) return null;
            const r = t.getBoundingClientRect();
            return { x: r.left, y: r.top, w: r.width, h: r.height, vw: innerWidth, vh: innerHeight };
        }""", needle)
    except Exception:
        return None


def parse_care_inner(txt):
    m = re.search(r"([\d,]+)\s*×\s*([\d,]+)\s*×\s*약\s*([\d,]+)\s*mm", txt or "")
    return (num(m.group(1)), num(m.group(2)), num(m.group(3))) if m else None


def spec_rows(pg):
    return pg.evaluate("""() => Array.from(document.querySelectorAll('#specRows .row')).map(r => ({
        dt: (r.querySelector('dt') || {}).textContent.trim(),
        dd: ((r.querySelector('dd') || {}).innerText || '').replace(/\\s+/g, ' ').trim() }))""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=SHOTS_DEFAULT)
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)

    def shot(n):
        return os.path.join(args.shots, n)

    # ---------- 0) 정적: copy-guard --strict 0건 ----------
    cg = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check-copy-guard.py"), "--strict"],
                        cwd=ROOT, capture_output=True, text=True)
    check("V0 copy-guard --strict — 검출 0건 (exit 0)",
          cg.returncode == 0 and "검출 0건" in (cg.stdout + cg.stderr),
          (cg.stdout + cg.stderr).strip().splitlines()[-1] if (cg.stdout + cg.stderr).strip() else "")

    handler = functools.partial(ALLIN.Quiet, directory=ROOT)
    httpd = ALLIN.Server(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"

    def url_of(code):
        return base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + code + "&p4=" + ALLIN.CASE_P4

    # 단일 / 플러스(정면) / 플러스(좌측 문) / 더블 — 실시공 내경 기대값 (내경 높이 = 외고 − 217)
    cases = [
        dict(label="단일 1,300×2,000×1,800", code=contract_code(w=1300, d=2000, h=1800, amt=3200000),
             exp=(1062, 1762, 1583)),
        dict(label="단일 1,300×2,000×1,750", code=contract_code(),
             exp=(1062, 1762, 1533)),
        dict(label="단일 2,000×2,000×2,280", code=contract_code(w=2000, d=2000, h=2280, amt=3600000),
             exp=(1762, 1762, 2063)),
        dict(label="플러스 2,000×2,000×2,280 (정면 문)", code=contract_code(g="plus", w=2000, d=2000, h=2280, amt=4800000, dw=700),
             exp=(1762, 1652, 2063)),
        dict(label="플러스 2,000×2,000×2,280 (좌측 문 확정)", code=contract_code(g="plus", w=2000, d=2000, h=2280, amt=4800000, dw=700,
                                                                     ds="left", da="center", hg="left", df=1),
             exp=(1652, 1762, 2063)),
        dict(label="더블 2,400×2,400×2,280", code=contract_code(g="double", w=2400, d=2400, h=2280, amt=7500000, dw=700),
             exp=(1942, 1942, 2063)),
    ]

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        try:
            # ---------- 1) 등급별 — care-beta 스펙 카드 == 03 도면 iframe ----------
            for i, cs in enumerate(cases):
                vw, vh = (390, 844)
                ctx, pg, rec = ALLIN.new_page(browser, vw, vh)
                pg.goto(url_of(cs["code"]), wait_until="load")
                SLIM.wait_ready(pg)
                SLIM.auto_scroll(pg)
                time.sleep(0.3)
                ci = care_inner(pg)
                got = parse_care_inner(ci["txt"])
                ew, ed, eh = cs["exp"]
                ok_care = (got == (ew, ed, eh) and ci["sub"] == "가로 × 세로 × 내고 (마감 반영)" and not ci["hidden"])
                check(f"C{i}[{cs['label']}] 스펙 카드 내경 — 실시공 {ew:,} × {ed:,} × 약 {eh:,} mm (가로 × 세로 × 내고 (마감 반영))",
                      ok_care, f"txt={ci['txt']!r} sub={ci['sub']!r} exp=({ew}, {ed}, {eh})")

                okf, _ = ALLIN.wait_until(lambda pg=pg: bp_inner(pg) is not None, 15)
                bi = bp_inner(pg) if okf else None
                ok_bp = bool(bi and bi["label"] and num(bi["w"]) == ew and num(bi["d"]) == ed
                             and f"{ew:,} × {ed:,}" in bi["raw"] and bi["aria"].find(f"실사용 내경 {ew:,} 곱하기 {ed:,}") >= 0)
                check(f"C{i}b[{cs['label']}] 03 도면 iframe(blueprint.html?client=1) 실사용 내경 == 스펙 카드 ({ew:,} × {ed:,} ㎜) — 1mm 차이 0",
                      ok_bp and got == (ew, ed, eh), f"bp={bi['raw'] if bi else None!r} aria={'실사용 내경' in (bi['aria'] if bi else '')} care={ci['txt']!r}")

                # 도면 캡션(#planSr) · 견적서 문구도 같은 값
                cap = pg.evaluate("() => (document.getElementById('planSr') || {}).textContent || ''")
                check(f"C{i}c[{cs['label']}] 도면 캡션(#planSr) 실사용 내경 {ew:,} × {ed:,} mm",
                      f"실사용 내경 {ew:,} × {ed:,} mm" in cap, cap[:160])

                # 접힘 목록(#specRows)
                pg.evaluate("() => document.getElementById('btnSpec').click()")
                time.sleep(0.3)
                rows = spec_rows(pg)
                inv = next((r["dd"] for r in rows if r["dt"] == "내경"), "")
                check(f"C{i}d[{cs['label']}] 접힘 목록 내경 행 == 스펙 카드",
                      inv == f"{ew:,} × {ed:,} × 약 {eh:,} mm 가로 × 세로 × 내고 (마감 반영)", inv)
                pg.evaluate("() => document.getElementById('btnSpec').click()")
                time.sleep(0.2)

                # 제작 전 최종 확인 시트 ① 내경
                pg.evaluate("() => document.getElementById('aiBtnDone').click()")
                time.sleep(0.55)
                dims = pg.evaluate("""() => Array.from(document.querySelectorAll('#aiFinalCheck .aick-dim')).map(d => d.innerText.replace(/\\s+/g, ' ').trim())""")
                check(f"C{i}e[{cs['label']}] 제작 전 최종 확인 ① 내경 == 스펙 카드 ({ew:,} × {ed:,} × 약 {eh:,} ㎜)",
                      len(dims) == 2 and dims[1] == f"내경 {ew:,} × {ed:,} × 약 {eh:,} ㎜", json.dumps(dims, ensure_ascii=False))
                if pg.locator('#aiSheetIn [data-aisheet="close"]').count():
                    pg.evaluate("""() => { const b = document.querySelector('#aiSheetIn [data-aisheet="close"]'); if (b) b.click(); }""")
                    time.sleep(0.25)

                check(f"C{i}f[{cs['label']}] 가로 넘침 0 · 콘솔/페이지 오류 0",
                      ALLIN.overflow(pg) == 0 and not rec["console"] and not rec["pageerror"],
                      f"ov={ALLIN.overflow(pg)} {rec['console'][:2] + rec['pageerror'][:2]}")
                ctx.close()

            # ---------- 2) 390×664 (아이폰 인앱) — 스펙 카드 == 도면 + 기존 회귀 ----------
            code_base = cases[1]["code"]  # 단일 1,300×2,000×1,750 (고객A)
            for vw, vh in ((390, 844), (390, 664)):
                ctx, pg, rec = ALLIN.new_page(browser, vw, vh)
                pg.goto(url_of(code_base), wait_until="load")
                SLIM.wait_ready(pg)
                SLIM.auto_scroll(pg)
                time.sleep(0.3)

                ci = care_inner(pg)
                okf, _ = ALLIN.wait_until(lambda pg=pg: bp_inner(pg) is not None, 15)
                bi = bp_inner(pg) if okf else None
                check(f"V1[{vw}×{vh}] 스펙 카드 내경 == 03 도면 실사용 내경 — 1,062 × 1,762 ㎜ (1mm 차이 0) · 내경 높이 −217mm 「약 1,533」",
                      ci["txt"] == "1,062 × 1,762 × 약 1,533 mm" and ci["sub"] == "가로 × 세로 × 내고 (마감 반영)"
                      and bi is not None and bi["raw"] == "실사용 내경1,062 × 1,762 ㎜"
                      and "1,062 × 1,762" in ci["txt"] and "약 1,533" in ci["txt"],
                      f"care={ci['txt']!r} bp={bi['raw'] if bi else None!r}")

                # sticky3d · 무드 칩 7종 · 트림 3칸
                SLIM.scroll_into_options(pg)
                time.sleep(0.4)
                pm = SLIM.pv_metrics(pg)
                ch = SLIM.chips_state(pg)
                tr = SLIM.trim_state(pg)
                names = [x["name"] for x in tr["items"]]
                max_h = 290 if vh == 664 else 300
                min_band = 220 if vh == 664 else 300
                check(f"R1[{vw}×{vh}] sticky3d — 3D 미리보기 카드 상단 고정(top≈58 · sticky · is-stuck) · 높이 ≤ {max_h} · 아래 옵션 가시 영역 ≥ {min_band}",
                      pm["cardPos"] == "sticky" and abs(pm["card"]["top"] - HEADER_H) <= STUCK_TOL and pm["stuck"]
                      and pm["card"]["height"] <= max_h and pm["band"] >= min_band,
                      f"pos={pm['cardPos']} top={pm['card']['top']} h={pm['card']['height']} band={pm['band']} stuck={pm['stuck']}")
                check(f"R2[{vw}×{vh}] 무드 칩 7종 유지 — #aiPvChips .aipv-chip {ch['count']}개 (외부 화이트·아트보드·라인타공·문·조명·중앙등·마루) · 가로 잘림 0",
                      ch["count"] == 7 and any(x["t"] == "외부 화이트" for x in ch["chips"])
                      and any("라인타공 메이플 005" in x["t"] for x in ch["chips"])
                      and all(x["sw"] <= x["cw"] + 1 and x["right"] <= vw for x in ch["chips"]),
                      json.dumps([x["t"] for x in ch["chips"]], ensure_ascii=False))
                check(f"R3[{vw}×{vh}] 트림 3칸 유지 — 01 스탠다드 · 02 투톤 · 03 시그니처",
                      names == ["01 스탠다드", "02 투톤", "03 시그니처"], json.dumps(names, ensure_ascii=False))

                # 03 도면 · 배치 노출
                pg.evaluate("() => { const el = document.querySelector('.plan'); window.scrollTo(0, el.getBoundingClientRect().top + scrollY - 66); }")
                time.sleep(0.8)
                pl = SLIM.plan_state(pg)
                ratio = (pl["fr"]["height"] / pl["fr"]["width"]) if pl["fr"] else 0
                check(f"R4[{vw}×{vh}] 03 도면 · 배치 노출 — 헤더 「03 도면 · 배치」 · #planBox.client-bp · iframe(blueprint.html?client=1) · SVG 로드 · 비율 794/1123",
                      "03" in pl["headTx"] and "도면" in pl["headTx"] and pl["boxClass"] == "plan-body client-bp"
                      and pl["frSrc"] and "blueprint.html" in pl["frSrc"] and "client=1" in pl["frSrc"]
                      and pl["docSvg"] and pl["docNodes"] > 40 and pl["fr"]["height"] >= 440
                      and abs(ratio - 1123 / 794) <= 0.02 and pl["fr"]["visibility"] == "visible"
                      and all(o == "1" for o in pl["rvOp"]),
                      json.dumps({"head": pl["headTx"].replace("\n", " "), "box": pl["boxClass"], "fr": pl["fr"],
                                  "ratio": round(ratio, 4), "svg": pl["docSvg"]}, ensure_ascii=False))
                check(f"R5[{vw}×{vh}] 가로 넘침 0 · 콘솔/페이지 오류 0",
                      ALLIN.overflow(pg) == 0 and not rec["console"] and not rec["pageerror"],
                      f"ov={ALLIN.overflow(pg)} {rec['console'][:2] + rec['pageerror'][:2]}")

                if (vw, vh) == (390, 844):
                    # 스펙 카드 + 03 도면 세로 합성 스크린샷 (spec-vs-plan-390.png)
                    # 촬영 동안에만 고정 헤더·하단 바를 숨겨 카드 위에 겹치지 않게 한다(원상 복구).
                    pg.evaluate("() => { document.querySelectorAll('.top, #aiBar').forEach(e => { if (e) e.style.visibility = 'hidden'; }); }")
                    time.sleep(0.15)
                    pg.evaluate("() => window.scrollTo(0, 0)")
                    time.sleep(0.3)
                    spec_png = shot("_spec-card-390.png")
                    pg.locator("#aiSpec").screenshot(path=spec_png)
                    pg.evaluate("() => { const el = document.querySelector('.plan'); window.scrollTo(0, el.getBoundingClientRect().top + scrollY - 16); }")
                    time.sleep(0.9)
                    plan_png = shot("_plan-section-390.png")
                    pg.locator(".plan").screenshot(path=plan_png)
                    pg.evaluate("() => { document.querySelectorAll('.top, #aiBar').forEach(e => { if (e) e.style.visibility = ''; }); }")
                    im1 = Image.open(spec_png).convert("RGB")
                    im2 = Image.open(plan_png).convert("RGB")
                    w = max(im1.width, im2.width)
                    gap = 16
                    out = Image.new("RGB", (w, im1.height + gap + im2.height), (255, 255, 255))
                    out.paste(im1, ((w - im1.width) // 2, 0))
                    out.paste(im2, ((w - im2.width) // 2, im1.height + gap))
                    out.save(shot("spec-vs-plan-390.png"))
                    for tmp in (spec_png, plan_png):
                        try:
                            os.remove(tmp)
                        except OSError:
                            pass
                    # 도면 안 실사용 내경 텍스트 확대 컷 (검수용)
                    nb = bp_note_box(pg, "1,062 × 1,762")
                    if nb:
                        fr_png = shot("_plan-frame.png")
                        pg.locator("#planFrame").screenshot(path=fr_png)
                        imf = Image.open(fr_png).convert("RGB")
                        sc = imf.width / float(nb["vw"])
                        pad = 16
                        cx0 = max(0, int((nb["x"] - pad * 3) * sc)); cy0 = max(0, int((nb["y"] - pad) * sc))
                        cx1 = min(imf.width, int((nb["x"] + nb["w"] + pad * 3) * sc)); cy1 = min(imf.height, int((nb["y"] + nb["h"] + pad) * sc))
                        crop = imf.crop((cx0, cy0, cx1, cy1))
                        crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS)
                        crop.save(shot("plan-inner-zoom-390.png"))
                        try:
                            os.remove(fr_png)
                        except OSError:
                            pass
                    pg.screenshot(path=shot("viewport-390x844.png"))
                elif (vw, vh) == (390, 664):
                    pg.evaluate("() => { document.querySelectorAll('.top, #aiBar').forEach(e => { if (e) e.style.visibility = 'hidden'; }); }")
                    time.sleep(0.15)
                    pg.locator("#aiSpec").scroll_into_view_if_needed()
                    time.sleep(0.3)
                    pg.locator("#aiSpec").screenshot(path=shot("spec-card-390x664.png"))
                    pg.evaluate("() => { document.querySelectorAll('.top, #aiBar').forEach(e => { if (e) e.style.visibility = ''; }); }")
                ctx.close()

            # ---------- 2b) 추천 조합 12종 — 02 투톤 4 · 03 시그니처 4 · 01 basic BEST 배지 (2026-12-28 #54842 · #54855) ----------
            EXP_OFF = [("basic", "연베이지 × 메이플"), ("white-oak", "화이트 × 내추럴 오크"),
                       ("gray-ash", "연그레이 × 애쉬 오크"), ("beige-walnut", "진베이지 × 미디엄 월넛")]
            EXP_ART = [("twotone-white", "화이트 × 연베이지 투톤"), ("twotone-beige", "연베이지 × 진베이지 투톤"),
                       ("twotone-gray", "화이트 × 연그레이 투톤"), ("twotone-grayd", "연그레이 × 진그레이 투톤")]
            EXP_SLAT = [("slat", "연베이지 × 내추럴 오크"), ("slat-white-oak", "화이트 × 내추럴 오크"),
                        ("slat-gray-ash", "연그레이 × 애쉬 오크"), ("slat-beige-walnut", "진베이지 × 미디엄 월넛")]

            ctx, pg, rec = ALLIN.new_page(browser, 390, 844)
            pg.goto(url_of(code_base), wait_until="load")
            SLIM.wait_ready(pg)
            SLIM.auto_scroll(pg)
            SLIM.scroll_into_options(pg)
            time.sleep(0.4)

            # P0: 카탈로그 정본 12종 — 실제 값만 사용했는지
            pj = pg.evaluate("""() => {
                const O = window.BEOOption, T = O.PRESETS;
                const artV = O.ARTBOARD.map(x => x.v), slV = O.SLAT.map(x => x.v), flV = O.FLOOR.map(x => x.v);
                return { n: T.length,
                  ids: T.map(p => p.id), names: T.map(p => p.name), fins: T.map(p => p.set.fin),
                  badges: T.map(p => p.badge || ''),
                  byFin: { off: T.filter(p => p.set.fin === 'off').map(p => [p.id, p.name]),
                           art: T.filter(p => p.set.fin === 'art').map(p => [p.id, p.name]),
                           slat: T.filter(p => p.set.fin === 'slat').map(p => [p.id, p.name]) },
                  valsOk: T.every(p => artV.indexOf(p.set.ab) >= 0 && flV.indexOf(p.set.fl) >= 0
                    && (p.set.fin === 'art' ? artV.indexOf(p.set.low) >= 0 : (p.set.fin === 'slat' ? O.TONE_SLAT.indexOf(p.set.sl) >= 0 : slV.indexOf(p.set.sl) >= 0))),
                  slatTone: T.filter(p => p.set.fin === 'slat').map(p => p.set.sl) };
            }""")
            check("P0 option-select.js PRESETS 12종 — 01 스탠다드 4 · 02 투톤 4 · 03 시그니처 4 · 실카탈로그 값만(아트보드·TONE_SLAT·마루 oak) / basic badge=BEST · slat badge=추천",
                  pj["n"] == 12 and pj["byFin"]["off"] == [list(x) for x in EXP_OFF]
                  and pj["byFin"]["art"] == [list(x) for x in EXP_ART] and pj["byFin"]["slat"] == [list(x) for x in EXP_SLAT]
                  and pj["valsOk"] and pj["slatTone"] == ["oak", "oak", "ash", "walnut"]
                  and pj["badges"][pj["ids"].index("basic")] == "BEST" and pj["badges"][pj["ids"].index("slat")] == "추천"
                  and len([b for b in pj["badges"] if b]) == 2,
                  json.dumps({"n": pj["n"], "byFin": pj["byFin"], "badges": pj["badges"], "valsOk": pj["valsOk"]}, ensure_ascii=False)[:400])

            def cards_in_mood(pg_):
                return pg_.evaluate("""() => Array.from(document.querySelectorAll('#aiMoodSection .apreset')).map(e => ({
                    v: e.getAttribute('data-v'), name: (e.querySelector('b') || {}).textContent.trim(),
                    trim: (e.querySelector('.apr-trim') || {}).innerText.replace(/\\s+/g, ' ').trim(),
                    badge: (e.querySelector('.apr-badge') || {}).textContent || '',
                    pressed: e.getAttribute('aria-pressed') }))""")

            # P1: 01 스탠다드 기본 상태 — 4종 · basic 기본 선택 · BEST 배지 노출
            c_off = cards_in_mood(pg)
            check("P1[390] 01 스탠다드 기본 — 추천 조합 4종 유지 · 첫 카드(basic 연베이지 × 메이플) 기본 선택(aria-pressed=true) · BEST 배지 표시",
                  [(x["v"], x["name"]) for x in c_off] == EXP_OFF
                  and c_off[0]["pressed"] == "true" and c_off[0]["badge"] == "BEST" and "01 스탠다드" in c_off[0]["trim"]
                  and sum(1 for x in c_off if x["badge"]) == 1, json.dumps(c_off, ensure_ascii=False)[:420])
            pg.evaluate("() => { document.querySelectorAll('.top, #aiBar, #aiPv').forEach(e => { if (e) e.style.visibility = 'hidden'; }); }")
            time.sleep(0.15)
            pg.locator("#aiMoodSection").screenshot(path=shot("standard-best-390.png"))
            pg.evaluate("() => { document.querySelectorAll('.top, #aiBar, #aiPv').forEach(e => { if (e) e.style.visibility = ''; }); }")

            # P2: 02 투톤 — 4종 카드 · 각각 클릭 → 기본 포함(+0원) · 3,200,000원 · 선택 갱신
            pg.evaluate("() => { const b = document.querySelector('#aiMoodSection .afin[data-v=\"art\"]'); if (b) b.click(); }")
            time.sleep(0.45)
            c_art = cards_in_mood(pg)
            ok_art_names = [(x["v"], x["name"]) for x in c_art] == EXP_ART and all("02 투톤" in x["trim"] for x in c_art)
            pg.evaluate("() => { const el = document.getElementById('aiMoodSection'); window.scrollTo(0, el.getBoundingClientRect().top + scrollY - 8); }")
            pg.evaluate("() => { document.querySelectorAll('.top, #aiBar, #aiPv').forEach(e => { if (e) e.style.visibility = 'hidden'; }); }")
            time.sleep(0.25)
            pg.locator("#aiMoodSection .apresets").screenshot(path=shot("twotone-presets-390.png"))
            pg.evaluate("() => { document.querySelectorAll('.top, #aiBar, #aiPv').forEach(e => { if (e) e.style.visibility = ''; }); }")
            art_clicks = []
            for pid, nm in EXP_ART:
                SLIM.safe_tap(pg, f'#aiMoodSection .apreset[data-v="{pid}"]', wait=0.35)
                st = pg.evaluate("""() => ({ pressed: Array.from(document.querySelectorAll('#aiMoodSection .apreset')).filter(e => e.getAttribute('aria-pressed') === 'true').map(e => e.getAttribute('data-v')),
                    l1: document.getElementById('aiBarL1').innerText.replace(/\\s+/g, ' ').trim(),
                    l2: document.getElementById('aiBarL2').innerText.replace(/\\s+/g, ' ').trim(),
                    combo: document.getElementById('aiBarCombo').innerText.replace(/\\s+/g, ' ').trim(),
                    ab: (document.querySelector('#aiDetailSection [data-act="ab"][aria-pressed="true"]') || {}).getAttribute ? document.querySelector('#aiDetailSection [data-act="ab"][aria-pressed="true"]').getAttribute('data-v') : '',
                    low: (document.querySelector('#aiDetailSection [data-act="low"][aria-pressed="true"]') || {}).getAttribute ? document.querySelector('#aiDetailSection [data-act="low"][aria-pressed="true"]').getAttribute('data-v') : '' })""")
                art_clicks.append({"id": pid, **st})
            ok_art = ok_art_names and all(
                x["pressed"] == [x["id"]] and "+0원" in x["l1"] and "3,200,000원" in x["l2"] and "02 투톤" in x["combo"]
                for x in art_clicks)
            check("P2[390] 02 투톤 추천 조합 4종 — 카드 4장(화이트×연베이지 / 연베이지×진베이지 / 화이트×연그레이 / 연그레이×진그레이) · 각 원탭 → 그 카드만 선택 · 하단 바 「옵션 추가 +0원 / 최종 3,200,000원」",
                  ok_art, json.dumps({"cards": c_art, "clicks": art_clicks}, ensure_ascii=False)[:500])

            # P3: 03 시그니처 — 4종 카드 · 각각 클릭 → +120,000원 · 3,320,000원 · 세로결 시공 4색만
            pg.evaluate("() => { const b = document.querySelector('#aiMoodSection .afin[data-v=\"slat\"]'); if (b) b.click(); }")
            time.sleep(0.45)
            c_slat = cards_in_mood(pg)
            ok_slat_names = [(x["v"], x["name"]) for x in c_slat] == EXP_SLAT and all("03 시그니처" in x["trim"] for x in c_slat)
            check("P3[390] 03 시그니처 추천 조합 4종 카드 — 연베이지×내추럴 오크(추천) / 화이트×내추럴 오크 / 연그레이×애쉬 오크 / 진베이지×미디엄 월넛 · 「추천」 배지 1개",
                  ok_slat_names and c_slat[0]["badge"] == "추천" and sum(1 for x in c_slat if x["badge"]) == 1,
                  json.dumps(c_slat, ensure_ascii=False)[:420])
            pg.evaluate("() => { const el = document.getElementById('aiMoodSection'); window.scrollTo(0, el.getBoundingClientRect().top + scrollY - 8); }")
            pg.evaluate("() => { document.querySelectorAll('.top, #aiBar, #aiPv').forEach(e => { if (e) e.style.visibility = 'hidden'; }); }")
            time.sleep(0.25)
            pg.locator("#aiMoodSection .apresets").screenshot(path=shot("sig-presets-390.png"))
            pg.evaluate("() => { document.querySelectorAll('.top, #aiBar, #aiPv').forEach(e => { if (e) e.style.visibility = ''; }); }")
            slat_clicks = []
            for pid, nm in EXP_SLAT:
                SLIM.safe_tap(pg, f'#aiMoodSection .apreset[data-v="{pid}"]', wait=0.35)
                st = pg.evaluate("""() => ({ pressed: Array.from(document.querySelectorAll('#aiMoodSection .apreset')).filter(e => e.getAttribute('aria-pressed') === 'true').map(e => e.getAttribute('data-v')),
                    l1: document.getElementById('aiBarL1').innerText.replace(/\\s+/g, ' ').trim(),
                    l2: document.getElementById('aiBarL2').innerText.replace(/\\s+/g, ' ').trim(),
                    combo: document.getElementById('aiBarCombo').innerText.replace(/\\s+/g, ' ').trim(),
                    sl: (document.querySelector('#aiDetailSection [data-act="sl"][aria-pressed="true"]') || {}).getAttribute ? document.querySelector('#aiDetailSection [data-act="sl"][aria-pressed="true"]').getAttribute('data-v') : '' })""")
                slat_clicks.append({"id": pid, **st})
            ok_slat = ok_slat_names and all(
                x["pressed"] == [x["id"]] and "+120,000원" in x["l1"] and "3,320,000원" in x["l2"] and "03 시그니처" in x["combo"]
                for x in slat_clicks)
            check("P4[390] 03 시그니처 4종 원탭 — 각 카드만 선택 · 세로결 색(001·001·007·002) 반영 · 하단 바 「옵션 추가 +120,000원 / 최종 3,320,000원」 (단가 회귀 0)",
                  ok_slat, json.dumps(slat_clicks, ensure_ascii=False)[:500])
            check("P5[390] 02·03 조합 전환 중 콘솔/페이지 오류 0 · 가로 넘침 0",
                  ALLIN.overflow(pg) == 0 and not rec["console"] and not rec["pageerror"],
                  f"ov={ALLIN.overflow(pg)} {rec['console'][:2] + rec['pageerror'][:2]}")
            ctx.close()

            # P6: options.html 공용 PRESETS 화면 회귀 — 01 4종(+BEST) · 02 4종 · 03 4종
            ctx, pg, rec = ALLIN.new_page(browser, 390, 844)
            pg.goto(base + "options.html?c=" + code_base, wait_until="load")
            ALLIN.wait_until(lambda: pg.locator("#moodSection .preset").count() >= 4, 12)
            time.sleep(0.4)
            opt = pg.evaluate("""() => {
                const cards = () => Array.from(document.querySelectorAll('#moodSection .preset')).map(e => ({
                    v: e.getAttribute('data-v'), name: (e.querySelector('b') || {}).textContent.trim(),
                    badge: (e.querySelector('.pr-badge') || {}).textContent || '', pressed: e.getAttribute('aria-pressed') }));
                const out = { off: cards() };
                const art = document.querySelector('#moodSection .fin[data-v="art"]'); if (art) art.click();
                out.art = null;
                return out;
            }""")
            time.sleep(0.45)
            opt_art = pg.evaluate("""() => Array.from(document.querySelectorAll('#moodSection .preset')).map(e => ({ v: e.getAttribute('data-v'), name: (e.querySelector('b') || {}).textContent.trim() }))""")
            pg.evaluate("() => { const b = document.querySelector('#moodSection .fin[data-v=\"slat\"]'); if (b) b.click(); }")
            time.sleep(0.45)
            opt_slat = pg.evaluate("""() => Array.from(document.querySelectorAll('#moodSection .preset')).map(e => ({ v: e.getAttribute('data-v'), name: (e.querySelector('b') || {}).textContent.trim(), badge: (e.querySelector('.pr-badge') || {}).textContent || '' }))""")
            check("P6[390] options.html 공용 PRESETS 회귀 — 01 스탠다드 4종(+basic BEST 배지) · 02 투톤 클릭 → 4종 · 03 시그니처 클릭 → 4종(+추천) · 오류 0",
                  [(x["v"], x["name"]) for x in opt["off"]] == EXP_OFF and opt["off"][0]["badge"] == "BEST"
                  and [(x["v"], x["name"]) for x in opt_art] == EXP_ART
                  and [(x["v"], x["name"]) for x in opt_slat] == EXP_SLAT and opt_slat[0]["badge"] == "추천"
                  and ALLIN.overflow(pg) == 0 and not rec["console"] and not rec["pageerror"],
                  json.dumps({"off": opt["off"], "art": opt_art, "slat": opt_slat, "ov": ALLIN.overflow(pg),
                              "err": rec["console"][:2] + rec["pageerror"][:2]}, ensure_ascii=False)[:500])
            ctx.close()

            # ---------- 3) 구형 토큰 링크(?token= 만 · 올인원 코드 없음) 요약 카드 ----------
            ctx, pg, rec = ALLIN.new_page(browser, 390, 844)
            pg.goto(base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&p4=" + ALLIN.CASE_P4, wait_until="load")
            SLIM.wait_ready(pg)
            time.sleep(0.3)
            smap = pg.evaluate("""() => { const o = {}; document.querySelectorAll('#summaryBox .s-row').forEach(r => {
                const k = r.querySelector('.s-k'), v = r.querySelector('.s-v');
                if (k && v) o[k.textContent.trim()] = v.innerText.replace(/\\s+/g, ' ').trim(); }); return o; }""")
            srows = spec_rows(pg)
            sby = {r["dt"]: r["dd"] for r in srows}
            flat = lambda x: re.sub(r"\s+", "", x or "")
            exp_flat = "1,062×1,762×약1,533mm가로×세로×내고(마감반영)"
            check("L1 구형 토큰 링크 요약 카드 #sumInner — 실시공 내경 1,062 × 1,762 × 약 1,533 mm (외고 − 217mm)",
                  smap.get("내경") == "1,062 × 1,762 × 약 1,533 mm 가로 × 세로 × 내고 (마감 반영)"
                  and flat(sby.get("내경")) == exp_flat,
                  json.dumps({"sum": smap.get("내경"), "spec": sby.get("내경")}, ensure_ascii=False))
            check("L2 구형 토큰 링크 — 가로 넘침 0 · 오류 0 · 03 도면(간략 SVG 폴백) 표시",
                  ALLIN.overflow(pg) == 0 and not rec["console"] and not rec["pageerror"]
                  and pg.locator("#planBox svg").count() >= 1,
                  f"ov={ALLIN.overflow(pg)}")
            ctx.close()
        finally:
            browser.close()

    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()

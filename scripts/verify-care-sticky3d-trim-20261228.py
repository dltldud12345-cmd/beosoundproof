#!/usr/bin/env python3
"""care-beta — STICKY STUDIO(3D 항상 고정) · 트림별 STEP 01/02 정리 · 금액 즉시 반영
(2026-12-28 대표 확정 #53746 · #53755 · #53757)

verify-care-allinone-20261227.py 의 모의 Supabase/서버를 그대로 재사용한다(실제 DB 쓰기 0 · 가명 고객A).

  S) STICKY STUDIO — 모바일(390·360) 상단 3D 미리보기 고정 / 데스크톱(1440) 좌 3D sticky · 우 옵션 2컬럼
  T) 트림별 STEP 01(기본 스타일 → 추천 조합 필터 → 조명 색감) · STEP 02(세부: 색상·라인타공 → 마루 → 시창 → 조명)
  P) 금액 즉시 반영 — 02 투톤「기본 포함」 · 03 시그니처 즉시 계산(+120,000원) · 라인타공 추가 1면 체크 → 하단 바 즉시 갱신
  F) 3D 고정 상태 + iOS Safari 3중 잠금 · [페이지 스크롤 / 3D 조작] 토글 보존 · 전체 화면(z-index) 보존

사용:
    python3 scripts/verify-care-sticky3d-trim-20261228.py --shots /workspace/shots/care-sticky3d-trim-20261228
"""
import argparse
import base64
import functools
import importlib.util
import json
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
_spec = importlib.util.spec_from_file_location("allin_verify", os.path.join(HERE, "verify-care-allinone-20261227.py"))
ALLIN = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ALLIN)

from playwright.sync_api import sync_playwright  # noqa: E402

PORT = int(os.environ.get("BEO_CARE_STICKY_PORT", "8892"))
SHOTS_DEFAULT = "/workspace/shots/care-sticky3d-trim-20261228"
PASS, FAIL = [], []
CASE = {"id": "20261228-ATLR01", "n": "고객A", "g": "single", "w": 1300, "d": 2000, "h": 1750, "dw": 600,
        "ds": "front", "da": "left", "hg": "right", "df": 1,
        "amt": 3200000, "dp": 1600000, "bl": 1600000, "dep": 1, "dd": "2026-12-27", "m": "",
        "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}}
HEADER_H = 58          # .top 헤더 높이(모바일)
STUCK_TOL = 1.5        # sticky top 오차 허용(px)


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


def safe_tap(pg, sel, idx=0, wait=0.4):
    """sticky 3D 미리보기(모바일 상단 ~350px)에 가리지 않는 화면 중앙으로 스크롤 후 클릭."""
    pg.evaluate("""([s, i]) => {
        const e = document.querySelectorAll(s)[i]; if (!e) return;
        const r = e.getBoundingClientRect(), vh = innerHeight;
        const topSafe = innerWidth < 1024 ? Math.min(vh * 0.64, 440) : 110;
        const botSafe = vh - 120;
        const cy = (r.top + r.bottom) / 2;
        if (cy < topSafe || cy > botSafe) window.scrollBy(0, cy - (topSafe + botSafe) / 2);
    }""", [sel, idx])
    time.sleep(0.2)
    pg.locator(sel).nth(idx).click()
    time.sleep(wait)


def scroll_to_mood(pg, offset=150):
    """옵션 섹션(STEP 01)으로 이동.
    care-beta 는 첫 화면을 맨 위(0)로 붙잡는 타이머(0·120·420·900ms · #384)를 돌리므로
    그 타이머가 끝난 뒤 위치가 유지되는지(0.35초 뒤에도 scrollY>300) 확인될 때까지 재시도한다."""
    time.sleep(1.1)
    sy = 0
    for _ in range(12):
        pg.evaluate("""(off) => { const el = document.getElementById('aiMoodSection'); if (!el) return;
            const y = el.getBoundingClientRect().top + scrollY - off; window.scrollTo(0, y); }""", offset)
        time.sleep(0.35)
        sy = pg.evaluate("() => Math.round(window.scrollY)")
        if sy > 300:
            return sy
    return sy


def bar(pg):
    return pg.evaluate("""() => ({
        l1: document.getElementById('aiBarL1').innerText.replace(/\\s+/g, ' ').trim(),
        l2: document.getElementById('aiBarL2').innerText.replace(/\\s+/g, ' ').trim(),
        combo: document.getElementById('aiBarCombo').innerText.replace(/\\s+/g, ' ').trim() })""")


def money(pg):
    return pg.evaluate("""() => {
        const n = s => Number(String(s || '').replace(/[^0-9]/g, '') || 0);
        const t = id => ((document.getElementById(id) || {}).textContent || '').trim();
        return { bar1: t('aiBarL1'), bar2: t('aiBarL2'), heroT: t('aiTotal'), depT: t('aiDep'), balT: t('aiBal'),
                 add: n(t('aiBarL1')), total: n(t('aiBarL2')), heroTotal: n(t('aiTotal')), dep: n(t('aiDep')), bal: n(t('aiBal')) };
    }""")


def sig_price(w, d):
    """03 시그니처 정본 — 내경 둘레 2×(inW+inD) ≤ 7,500 → 120,000 / 초과 2,000mm 마다 +30,000 (전 등급 통일)."""
    perim = 2 * ((w - 220) + (d - 220))
    if perim <= 7500:
        return 120000
    n = -(-(perim - 7500) // 2000)
    return 120000 + n * 30000


def s2_price(w, d, face="left"):
    """라인타공 추가 1면 — 판 1장 40,000원 × ceil(면 폭 / 600). 싱글 등급: 면 폭 = 가로·세로 − 220."""
    width = (d - 220) if face in ("left", "right") else (w - 220)
    return -(-width // 600) * 40000


MONEY_ROWS = []


def money_row(pg, label, exp_add, base, fixed_dep, note=""):
    m = money(pg)
    exp_total = base + exp_add
    ok = (m["add"] == exp_add and m["total"] == exp_total and m["heroTotal"] == exp_total
          and m["dep"] == fixed_dep and m["bal"] == exp_total - fixed_dep
          and m["dep"] + m["bal"] == m["total"] and m["heroTotal"] == m["total"])
    MONEY_ROWS.append({"case": label, "옵션추가": exp_add, "최종": exp_total, "계약금": m["dep"], "잔금": m["bal"],
                       "bar1": m["bar1"], "bar2": m["bar2"], "hero": m["heroT"] + " / " + m["depT"] + " / " + m["balT"], "ok": ok})
    return ok, m


def pv_state(pg):
    return pg.evaluate("""() => {
        const pv = document.getElementById('aiPv'), ai = document.querySelector('.ai');
        const r = pv.getBoundingClientRect(), cs = getComputedStyle(pv);
        return { top: r.top, bottom: r.bottom, left: r.left, right: r.right, w: r.width, h: r.height,
                 pos: cs.position, topCss: cs.top, z: cs.zIndex, stuck: ai.classList.contains('is-stuck'),
                 scrollY: Math.round(window.scrollY), vh: innerHeight, vw: innerWidth };
    }""")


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
    code = contract_code()
    url = base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + code + "&p4=" + ALLIN.CASE_P4

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        try:
            # ================= S) 모바일 390 — sticky 3D · 트림 STEP 01/02 · 금액 즉시 반영 =================
            ctx, pg, rec = ALLIN.new_page(browser, 390, 844)
            pg.goto(url, wait_until="load")
            pg.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            auto_scroll(pg)
            time.sleep(0.5)

            # --- S1: 옵션 섹션 진입 → 3D 미리보기 상단 고정 ---
            scroll_to_mood(pg)
            s1 = pv_state(pg)
            check("S1[390] 옵션 섹션 진입 — 3D 미리보기 카드가 헤더(58px) 바로 아래 상단 고정(position:sticky · top=58 · 컴팩트 높이 ≤ 360)",
                  s1["pos"] == "sticky" and abs(s1["top"] - HEADER_H) <= STUCK_TOL and s1["stuck"]
                  and s1["h"] <= 360 and s1["bottom"] <= 420,
                  json.dumps({k: round(v, 1) if isinstance(v, float) else v for k, v in s1.items()}, ensure_ascii=False))
            pg.screenshot(path=shot("mobile-sticky-390.png"))

            # --- S2: 그 아래 옵션 패널만 스크롤 — 미리보기 위치 불변 ---
            tops = []
            for dy in (500, 900, 1400):
                pg.evaluate("(d) => window.scrollBy(0, d)", dy)
                time.sleep(0.35)
                st = pv_state(pg)
                tops.append(round(st["top"], 1))
            check("S2[390] 아래로 2,800px 스크롤해도 미리보기 top=58 고정 유지(옵션 패널만 스크롤) · is-stuck",
                  all(abs(t - HEADER_H) <= STUCK_TOL for t in tops) and pv_state(pg)["stuck"], f"tops={tops}")

            # --- S3: 트림 먼저 → 추천 조합 필터 → 조명 색감 순서 ---
            scroll_to_mood(pg, 120)
            t1 = pg.evaluate("""() => { const m = document.getElementById('aiMoodSection');
                const af = m.querySelector('.afins'), pr = m.querySelector('.apresets'), te = m.querySelector('.altemps');
                const before = (a, b) => !!(a && b && (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING));
                return { eyebrow: (m.querySelector('.aiceyebrow') || {}).textContent || '',
                         h2: (m.querySelector('.aic-h') || {}).textContent || '',
                         trims: Array.from(m.querySelectorAll('.afin')).map(e => e.querySelector('b').textContent.trim() + ' | ' + e.querySelector('.afin-pr').textContent.trim()),
                         trimFirst: before(af, pr), presetThenTemp: before(pr, te),
                         presets: Array.from(m.querySelectorAll('.apreset')).map(e => e.getAttribute('data-v')),
                         lt: Array.from(m.querySelectorAll('[data-act="lt"]')).map(e => e.getAttribute('data-v')),
                         detailEyebrow: (document.querySelector('#aiDetailSection .aiceyebrow') || {}).textContent || '',
                         detailH2: (document.querySelector('#aiDetailSection .aic-h') || {}).textContent || '',
                         detailTxt: document.getElementById('aiDetailSection').innerText }; }""")
            check("S3[390] STEP 01 = 기본 스타일 — 트림 3종(01 스탠다드/02 투톤/03 시그니처)이 제일 먼저 · 그 밑 추천 조합(현재 트림만 4종) · 그 밑 조명 색감",
                  "STEP 01" in t1["eyebrow"] and [x.split(" | ")[0] for x in t1["trims"]] == ["01 스탠다드", "02 투톤", "03 시그니처"]
                  and t1["trimFirst"] and t1["presetThenTemp"] and t1["presets"] == ["basic", "white-oak", "gray-ash", "charcoal-walnut"]
                  and t1["lt"] == ["4000", "6500"],
                  json.dumps({k: v for k, v in t1.items() if k != "detailTxt"}, ensure_ascii=False))
            check("S3a[390] STEP 02 = 세부 선택(색상·라인타공·마루·시창·조명) — 선택한 트림(01 스탠다드)에 맞는 항목만: 아트보드 색 · 라인타공 1면 위치 · 라인타공 색 · 라인타공 추가 1면",
                  "STEP 02" in t1["detailEyebrow"] and "색상" in t1["detailH2"]
                  and all(x in t1["detailTxt"] for x in ("아트보드 색", "라인타공 1면 위치", "라인타공 색", "라인타공 추가 1면", "바닥 마루", "시창", "조명 기구"))
                  and "상단 아트보드 색" not in t1["detailTxt"],
                  t1["detailEyebrow"] + " / " + t1["detailH2"])

            # --- P1: 02 투톤 — 「기본 포함」 · 금액 협의 중 0건 · 전환 즉시 +0원 ---
            safe_tap(pg, '#aiMoodSection .afin[data-v="art"]', wait=0.35)
            p_art = pg.evaluate("""() => ({ mood: document.getElementById('aiMoodSection').innerText,
                pr: document.querySelector('#aiMoodSection .afin[data-v="art"] .afin-pr').textContent.trim(),
                artPressed: document.querySelector('#aiMoodSection .afin[data-v="art"]').getAttribute('aria-pressed'),
                presets: Array.from(document.querySelectorAll('#aiMoodSection .apreset')).map(e => e.getAttribute('data-v')),
                detail: document.getElementById('aiDetailSection').innerText })""")
            b_art = bar(pg)
            check("P1[390] 02 투톤 — 카드 아래 「기본 포함 (+0원)」(금액 협의 중 0건) · 추천 조합은 투톤 1종만 · 하단 바 옵션 추가 +0원 / 최종 금액 3,200,000원 즉시 반영",
                  p_art["pr"] == "기본 포함 (+0원)" and "금액 협의 중" not in p_art["mood"] and "상담 후 안내" not in p_art["mood"]
                  and p_art["artPressed"] == "true" and p_art["presets"] == ["twotone"]
                  and "옵션 추가 +0원" in b_art["l1"] and "3,200,000원" in b_art["l2"],
                  json.dumps({"pr": p_art["pr"], "presets": p_art["presets"], "bar": b_art}, ensure_ascii=False))
            check("P1a[390] 02 투톤 STEP 02 — 상단·하단 아트보드 색만 노출(라인타공 1면 위치·라인타공 색 0건) · 허리 몰딩 없는 투톤 구성 안내",
                  "상단 아트보드 색" in p_art["detail"] and "하단 아트보드 색" in p_art["detail"]
                  and "라인타공 1면 위치" not in p_art["detail"] and "라인타공 색" not in p_art["detail"]
                  and "기본 포함(+0원)" in p_art["detail"], p_art["detail"][:120].replace("\n", " "))
            pg.screenshot(path=shot("trim02-twotone-390.png"))

            # --- P2: 03 시그니처 — 카드 금액 즉시 계산 · 클릭 직후(대기 0) 하단 바 즉시 갱신 ---
            safe_tap(pg, '#aiMoodSection .afin[data-v="slat"]', wait=0.3)
            pg.locator('#aiMoodSection .afin[data-v="slat"]').click()
            b_slat_now = bar(pg)
            p_slat = pg.evaluate("""() => ({ pr: document.querySelector('#aiMoodSection .afin[data-v="slat"] .afin-pr').textContent.trim(),
                presets: Array.from(document.querySelectorAll('#aiMoodSection .apreset')).map(e => e.getAttribute('data-v')),
                detail: document.getElementById('aiDetailSection').innerText,
                note: (document.querySelector('#aiDetailSection .asec-note') || {}).textContent || '' })""")
            time.sleep(0.3)
            check("P2[390] 03 시그니처 — 카드에 즉시 계산 금액 「+120,000원」 · 클릭 직후(대기 0) 하단 바 옵션 추가 +120,000원 / 최종 금액 3,320,000원 즉시 갱신",
                  p_slat["pr"] == "+120,000원" and "상담 후 안내" not in pg.inner_text("#aiMoodSection")
                  and "옵션 추가 +120,000원" in b_slat_now["l1"] and "3,320,000원" in b_slat_now["l2"],
                  json.dumps({"pr": p_slat["pr"], "bar": b_slat_now}, ensure_ascii=False))
            check("P2a[390] 03 시그니처 STEP 02 — 상단 아트보드 색 + 하단 세로결 라인타공 색(시공 4색)만 · 내경 둘레 구간 자동 계산 안내(둘레 5,720mm)",
                  "상단 아트보드 색" in p_slat["detail"] and "하단 세로결 라인타공 색" in p_slat["detail"]
                  and "라인타공 1면 위치" not in p_slat["detail"] and "하단 아트보드 색" not in p_slat["detail"]
                  and "5,720mm" in p_slat["note"] and "+120,000원" in p_slat["note"], p_slat["note"])
            pg.screenshot(path=shot("trim03-signature-390.png"))

            # --- P3: 01 스탠다드 복귀 → 라인타공 추가 1면 체크/해제 즉시 반영 · 투톤 전환 시 추가 1면 해제 ---
            safe_tap(pg, '#aiMoodSection .afin[data-v="off"]', wait=0.35)
            b_off = bar(pg)
            safe_tap(pg, '#aiDetailSection [data-act="s2"]', wait=0.05)   # 체크 → 즉시
            b_s2_on = bar(pg)
            s2_state = pg.get_attribute('#aiDetailSection [data-act="s2"]', "aria-pressed")
            pg.locator('#aiDetailSection [data-act="s2"]').click()        # 해제 → 즉시
            b_s2_off = bar(pg)
            pg.locator('#aiDetailSection [data-act="s2"]').click()        # 다시 체크(켜 둔 채로 투톤 전환)
            b_s2_on2 = bar(pg)
            safe_tap(pg, '#aiMoodSection .afin[data-v="art"]', wait=0.3)
            b_art2 = bar(pg)
            check("P3[390] 라인타공 추가 1면 체크 → 하단 바 옵션 추가 +120,000원 / 최종 금액 3,320,000원 즉시 · 해제 → +0원 · 02 투톤 전환 시 추가 1면 자동 해제(+0원)",
                  "옵션 추가 +0원" in b_off["l1"] and "옵션 추가 +120,000원" in b_s2_on["l1"] and "3,320,000원" in b_s2_on["l2"]
                  and "옵션 추가 +0원" in b_s2_off["l1"] and "옵션 추가 +120,000원" in b_s2_on2["l1"]
                  and "옵션 추가 +0원" in b_art2["l1"] and "3,200,000원" in b_art2["l2"],
                  json.dumps({"off": b_off["l1"], "on": b_s2_on["l1"] + " / " + b_s2_on["l2"], "s2": s2_state,
                              "off2": b_s2_off["l1"], "art": b_art2["l1"]}, ensure_ascii=False))
            # 02 투톤 추천 조합 원탭 → 3D/금액 즉시 (투톤은 +0원 유지)
            safe_tap(pg, '#aiMoodSection .apreset[data-v="twotone"]', wait=0.3)
            b_tw = bar(pg)
            check("P3a[390] 02 투톤 추천 조합 원탭 → 하단 바 조합 문구 「투톤 모던 · 연베이지 → 화이트」 · 옵션 추가 +0원 / 3,200,000원 유지",
                  "투톤 모던" in b_tw["combo"] and "화이트" in b_tw["combo"]
                  and "옵션 추가 +0원" in b_tw["l1"] and "3,200,000원" in b_tw["l2"], json.dumps(b_tw, ensure_ascii=False))

            # ================= M) 금액 정산표 — 1원 오차 0 (#53867 · #53893) =================
            # 기준: 확정 계약 금액(amt) 3,200,000원(부가세 포함) · 기입금 계약금 1,600,000원 고정 · 잔금 = 최종금액 − 1,600,000원
            safe_tap(pg, '#aiMoodSection .afin[data-v="off"]', wait=0.3)
            safe_tap(pg, '#aiMoodSection .apreset[data-v="basic"]', wait=0.3)
            rows_ok = []
            okA, mA = money_row(pg, "01 스탠다드 (기본)", 0, 3200000, 1600000)
            rows_ok.append(okA)
            safe_tap(pg, '#aiMoodSection .afin[data-v="art"]', wait=0.3)
            okB, mB = money_row(pg, "02 투톤", 0, 3200000, 1600000); rows_ok.append(okB)
            safe_tap(pg, '#aiMoodSection .afin[data-v="slat"]', wait=0.3)
            okC, mC = money_row(pg, "03 시그니처 (둘레 5,720mm)", sig_price(1300, 2000), 3200000, 1600000); rows_ok.append(okC)
            safe_tap(pg, '#aiMoodSection .afin[data-v="off"]', wait=0.3)
            safe_tap(pg, '#aiDetailSection [data-act="s2"]', wait=0.3)
            okD, mD = money_row(pg, "01 + 라인타공 추가 1면 (좌측 1,780mm · 3장)", s2_price(1300, 2000), 3200000, 1600000); rows_ok.append(okD)
            safe_tap(pg, '#aiDetailSection [data-act="win"][data-v="600x800"]', wait=0.3)
            okE, mE = money_row(pg, "01 + 라인타공 추가 1면 + 시창 600×800", s2_price(1300, 2000) + 240000, 3200000, 1600000); rows_ok.append(okE)
            safe_tap(pg, '#aiDetailSection [data-act="s2"]', wait=0.3)          # 추가 1면 해제
            safe_tap(pg, '#aiDetailSection [data-act="win"][data-v="800x800"]', wait=0.3)
            safe_tap(pg, '#aiDetailSection [data-act="pr"][data-v="in"]', wait=0.3)
            okF, mF = money_row(pg, "01 + 시창 800×800 + 천장 프로젝트창 1,200×600", 280000 + 350000, 3200000, 1600000); rows_ok.append(okF)
            safe_tap(pg, '#aiDetailSection [data-act="win"][data-v="600x800"]', wait=0.3)
            safe_tap(pg, '#aiDetailSection [data-act="pr"][data-v="none"]', wait=0.3)
            safe_tap(pg, '#aiMoodSection .afin[data-v="slat"]', wait=0.3)
            okG, mG = money_row(pg, "03 시그니처 + 시창 600×800", sig_price(1300, 2000) + 240000, 3200000, 1600000); rows_ok.append(okG)
            safe_tap(pg, '#aiDetailSection [data-act="win"][data-v="none"]', wait=0.3)
            safe_tap(pg, '#aiMoodSection .afin[data-v="art"]', wait=0.3)
            okH, mH = money_row(pg, "02 투톤 (시창 없음)", 0, 3200000, 1600000); rows_ok.append(okH)
            check("M1[390] 금액 정산표 8조합 — 옵션 추가금 합계 · 최종 금액 · 히어로 총액 · 계약금 1,600,000원 고정 · 잔금 = 최종금액 − 1,600,000원 (계약금+잔금=총액) · 1원 오차 0",
                  all(rows_ok), " || ".join(f"{r['case']}: +{r['옵션추가']} → {r['최종']} (계약금 {r['계약금']} + 잔금 {r['잔금']}) ok={r['ok']}" for r in MONEY_ROWS[:8]))
            check("M2[390] 02 투톤 재확인 — 옵션 추가 +0원 · 최종 금액 3,200,000원 · 잔금 1,600,000원 (기본 확정 금액 그대로, 추가금 0)",
                  mH["bar1"] == "옵션 추가 +0원" and mH["total"] == 3200000 and mH["bal"] == 1600000 and mH["dep"] == 1600000,
                  json.dumps(mH, ensure_ascii=False))
            check("M3[390] 03 시그니처 잔금 — 총액 3,320,000원 · 기입금 계약금 1,600,000원 고정 · 잔금 1,720,000원 (추가금 +120,000원이 잔금에만 합산)",
                  mC["dep"] == 1600000 and mC["bal"] == 1720000 and mC["heroTotal"] == 3320000,
                  f"hero={mC['heroT']} / {mC['depT']} / {mC['balT']}")
            # 확인 시트 · 견적서도 같은 숫자를 쓰는가
            safe_tap(pg, '#aiMoodSection .afin[data-v="slat"]', wait=0.3)
            pg.evaluate("() => document.getElementById('aiBtnDone').click()"); time.sleep(0.45)
            sheet_txt = pg.inner_text("#aiSheetIn").replace("\n", " ")
            pg.locator('#aiSheetIn [data-aisheet="close"]').first.click(); time.sleep(0.25)
            check("M4[390] 제작 요청 확인 시트 — 계약 금액 3,200,000원 + 03 시그니처 +120,000원 = 최종 금액 3,320,000원 (부가세 포함) 한 번만",
                  "계약금액3,200,000원" in sheet_txt.replace(" ", "") and "+120,000원" in sheet_txt
                  and "최종금액3,320,000원" in sheet_txt.replace(" ", ""), sheet_txt[-220:])
            pg.evaluate("() => document.getElementById('btnQuote').click()"); time.sleep(0.5)
            quote_txt = pg.evaluate("() => { const q = document.getElementById('quoteSheet') || document.getElementById('quoteModal'); return q ? q.innerText.replace(/\\s+/g, ' ') : ''; }")
            pg.evaluate("() => { const b = document.getElementById('qmClose'); if (b) b.click(); }"); time.sleep(0.3)
            check("M5[390] 공식 견적서 — 총액 3,320,000원 · 계약금 1,600,000원 · 잔금 1,720,000원 (추가 옵션 +120,000원 반영)",
                  "3,320,000" in quote_txt and "1,600,000" in quote_txt and "1,720,000" in quote_txt, quote_txt[:200])

            # --- F) 3D 모드에서도 고정 + 토글 보존 ---
            safe_tap(pg, '#aiMoodSection .afin[data-v="art"]', wait=0.3)
            safe_tap(pg, '#aiPvSeg [data-pv="3d"]', wait=0.1)
            pg.wait_for_selector("#aiPv3d iframe", timeout=8000)
            ok3, _ = ALLIN.wait_until(lambda: pg.evaluate("() => document.getElementById('aiPv3d').classList.contains('is-ready')"), 60)
            time.sleep(0.7)
            st3 = ALLIN.frame_state(pg) or {}
            scroll_to_mood(pg)
            f1 = pv_state(pg)
            tg = pg.evaluate("""() => { const tg = document.getElementById('aiPvToggle'); const b = Array.from(tg.querySelectorAll('.aipv-tgbtn'));
                return { hidden: tg.hidden, text: b.map(x => x.textContent.trim()), pressed: b.map(x => x.getAttribute('aria-pressed')),
                         boxTA: getComputedStyle(document.getElementById('aiPv3d')).touchAction,
                         pe: getComputedStyle(document.querySelector('#aiPv3d iframe')).pointerEvents }; }""")
            check("F1[390] 3D 모드에서도 상단 고정 유지(컴팩트 높이 ≤ 420) · [↕ 페이지 스크롤 / ⟳ 3D 조작] 토글 100% 보존 · iframe pointer-events:none(기본 스크롤)",
                  ok3 and abs(f1["top"] - HEADER_H) <= STUCK_TOL and f1["h"] <= 420
                  and tg["hidden"] is False and "스크롤" in tg["text"][0] and "3D 조작" in tg["text"][1]
                  and tg["pressed"] == ["true", "false"] and tg["boxTA"] == "none" and tg["pe"] == "none"
                  and st3.get("tone") == "art",
                  json.dumps({"pv": {k: round(v, 1) for k, v in f1.items() if isinstance(v, (int, float))}, "tg": tg, "tone": st3.get("tone")}, ensure_ascii=False))
            pg.screenshot(path=shot("mobile-3d-sticky-390.png"))

            # --- F2: 전체 화면 3D 는 sticky 카드 밖(z-index 400) — 헤더·하단 바 위로 올라온다 ---
            pg.click('#aiPvToggle [data-pvact="live"]'); time.sleep(0.3)
            pg.click('#aiPvLivebar [data-pvact="full"]'); time.sleep(0.5)
            fs = pg.evaluate("""() => { const box = document.getElementById('aiPv3d'), r = box.getBoundingClientRect();
                const top = document.elementFromPoint(innerWidth / 2, 16), bot = document.elementFromPoint(innerWidth / 2, innerHeight - 16);
                return { full: box.classList.contains('is-full'), pvfull: document.querySelector('.ai').classList.contains('is-pvfull'),
                         w: Math.round(r.width), h: Math.round(r.height),
                         topIn: !!(top && top.closest('#aiPv3d')), botIn: !!(bot && bot.closest('#aiPv3d')),
                         cardPos: getComputedStyle(document.getElementById('aiPv')).position }; }""")
            check("F2[390] 3D 전체 화면 — sticky 카드 stacking context 탈출(is-pvfull · 카드 position:static) · 화면 맨 위·맨 아래 모두 3D가 덮는다(헤더·하단 바 위)",
                  fs["full"] and fs["pvfull"] and fs["cardPos"] == "static" and fs["topIn"] and fs["botIn"]
                  and fs["w"] == 390 and fs["h"] == 844, json.dumps(fs, ensure_ascii=False))
            pg.click('#aiPvFullClose'); time.sleep(0.35)
            fs2 = pg.evaluate("""() => ({ full: document.getElementById('aiPv3d').classList.contains('is-full'),
                pvfull: document.querySelector('.ai').classList.contains('is-pvfull'),
                pos: getComputedStyle(document.getElementById('aiPv')).position })""")
            check("F2a[390] 전체 화면 닫기 → 카드 sticky 복귀(is-pvfull 해제) · 3D 미리보기 다시 상단 고정",
                  (not fs2["full"]) and (not fs2["pvfull"]) and fs2["pos"] == "sticky", json.dumps(fs2, ensure_ascii=False))
            pg.click('#aiPvToggle [data-pvact="liveoff"]'); time.sleep(0.2)

            check("F3[390] 가로 넘침 0 · 콘솔/페이지 오류 0",
                  ALLIN.overflow(pg) == 0 and not rec["console"] and not rec["pageerror"],
                  f"ov={ALLIN.overflow(pg)} {rec['console'][:2] + rec['pageerror'][:2]}")
            ctx.close()

            # ================= 모바일 360 — 고정·넘침 =================
            ctx3, pg3, rec3 = ALLIN.new_page(browser, 360, 780)
            pg3.goto(url, wait_until="load")
            pg3.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            auto_scroll(pg3)
            time.sleep(0.45)
            scroll_to_mood(pg3)
            s360 = pv_state(pg3)
            ov360 = pg3.evaluate("""() => { const over = [];
                document.querySelectorAll('#aiMoodSection .afin, #aiMoodSection .apreset, #aiMoodSection .altemp, #aiMoodSection .afin-pr, #aiPv .aipv-segb, #aiPv .aipv-mood').forEach(e => {
                  const r = e.getBoundingClientRect(), p = e.parentElement.getBoundingClientRect();
                  if (r.right > p.right + 1 || r.left < p.left - 1) over.push((e.className || '') + ':' + Math.round(r.right) + '>' + Math.round(p.right));
                  if (e.scrollWidth > e.clientWidth + 1) over.push('inner:' + (e.className || ''));
                });
                return { over, docOv: document.documentElement.scrollWidth - document.documentElement.clientWidth }; }""")
            check("S4[360] 상단 3D 미리보기 고정(top=58 · 높이 ≤ 340) · 트림 카드·추천 조합·칸 넘침 0 · 가로 넘침 0 · 오류 0",
                  s360["pos"] == "sticky" and abs(s360["top"] - HEADER_H) <= STUCK_TOL and s360["stuck"] and s360["h"] <= 340
                  and ov360["docOv"] == 0 and len(ov360["over"]) == 0 and not rec3["console"] and not rec3["pageerror"],
                  json.dumps({"pv": {k: round(v, 1) for k, v in s360.items() if isinstance(v, (int, float))}, "ov": ov360}, ensure_ascii=False))
            pg3.screenshot(path=shot("mobile-sticky-360.png"))
            ctx3.close()

            # ================= 데스크톱 1440 — 좌 3D sticky · 우 옵션 2컬럼 스튜디오 =================
            ctxD, pgD, recD = ALLIN.new_page(browser, 1440, 900)
            pgD.goto(url, wait_until="load")
            pgD.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            auto_scroll(pgD)
            time.sleep(0.5)
            scroll_to_mood(pgD)
            d1 = pgD.evaluate("""() => { const pv = document.getElementById('aiPv').getBoundingClientRect(), body = document.getElementById('aiBody').getBoundingClientRect();
                const ai = document.querySelector('.ai'), ar = ai.getBoundingClientRect();
                return { pv: { top: Math.round(pv.top), left: Math.round(pv.left), right: Math.round(pv.right), w: Math.round(pv.width), h: Math.round(pv.height) },
                         body: { left: Math.round(body.left), right: Math.round(body.right), w: Math.round(body.width) },
                         ai: { left: Math.round(ar.left), right: Math.round(ar.right) },
                         cols: getComputedStyle(ai).gridTemplateColumns, pos: getComputedStyle(document.getElementById('aiPv')).position }; }""")
            check("D1[1440] 데스크톱 스튜디오 2컬럼 — 좌측 3D 미리보기(518px · sticky · top=74) · 우측 옵션 패널(420px) 나란히, 겹침 0 · 컨테이너 안",
                  d1["pos"] == "sticky" and d1["pv"]["top"] == 74 and d1["pv"]["w"] >= 440 and 380 <= d1["body"]["w"] <= 460
                  and d1["pv"]["right"] + 10 <= d1["body"]["left"] and d1["body"]["right"] <= d1["ai"]["right"] + 1
                  and len(d1["cols"].split()) == 2, json.dumps(d1, ensure_ascii=False))
            pgD.screenshot(path=shot("desktop-studio-1440.png"))
            tops_d = []
            for dy in (500, 700, 900):
                pgD.evaluate("(d) => window.scrollBy(0, d)", dy)
                time.sleep(0.35)
                tops_d.append(round(pgD.evaluate("() => document.getElementById('aiPv').getBoundingClientRect().top"), 1))
            check("D2[1440] 우측 옵션을 2,100px 스크롤해도 좌측 3D는 top=74 고정(sticky) — 옵션은 우측 컬럼에서 계속 내려간다",
                  all(abs(t - 74) <= STUCK_TOL for t in tops_d)
                  and pgD.evaluate("() => document.getElementById('aiDetailSection').getBoundingClientRect().top") < 900,
                  f"tops={tops_d}")
            pgD.screenshot(path=shot("desktop-studio-scrolled-1440.png"))
            # 데스크톱도 트림 전환·금액 즉시
            safe_tap(pgD, '#aiMoodSection .afin[data-v="slat"]', wait=0.35)
            bd = bar(pgD)
            check("D3[1440] 데스크톱 트림 03 시그니처 클릭 → 추천 조합 1종(시그니처 세로결) · 하단 바 즉시 +120,000원 / 3,320,000원 · 넘침 0 · 오류 0",
                  "옵션 추가 +120,000원" in bd["l1"] and "3,320,000원" in bd["l2"]
                  and pgD.evaluate("() => Array.from(document.querySelectorAll('#aiMoodSection .apreset')).map(e => e.getAttribute('data-v'))") == ["slat"]
                  and ALLIN.overflow(pgD) == 0 and not recD["console"] and not recD["pageerror"],
                  json.dumps({"bar": bd, "ov": ALLIN.overflow(pgD)}, ensure_ascii=False))
            ctxD.close()

            # ================= M6) 다른 규격 — 2,400×2,400 (총액 4,000,000 · 계약금 2,000,000) 시그니처 구간 +150,000 · 라인타공 4장 +160,000 =================
            code2 = contract_code(w=2400, d=2400, h=2280, amt=4000000, dp=2000000, bl=2000000)
            ctx2, pg2, rec2 = ALLIN.new_page(browser, 390, 844)
            pg2.goto(base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + code2 + "&p4=" + ALLIN.CASE_P4, wait_until="load")
            pg2.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            auto_scroll(pg2); time.sleep(0.6)
            scroll_to_mood(pg2)
            exp_sig2 = sig_price(2400, 2400)   # 8,720mm → 120,000 + 30,000 = 150,000
            exp_s2_2 = s2_price(2400, 2400)    # 2,180mm → 4장 × 40,000 = 160,000
            safe_tap(pg2, '#aiMoodSection .afin[data-v="slat"]', wait=0.3)
            okI, mI = money_row(pg2, "2,400×2,400 · 03 시그니처 (둘레 8,720mm)", exp_sig2, 4000000, 2000000)
            slat_card2 = pg2.inner_text('#aiMoodSection .afin[data-v="slat"] .afin-pr').strip()
            safe_tap(pg2, '#aiMoodSection .afin[data-v="off"]', wait=0.3)
            safe_tap(pg2, '#aiDetailSection [data-act="s2"]', wait=0.3)
            okJ, mJ = money_row(pg2, "2,400×2,400 · 01 + 라인타공 추가 1면 (2,180mm · 4장)", exp_s2_2, 4000000, 2000000)
            check("M6[390] 2,400×2,400 계약 — 03 시그니처 +150,000원(둘레 8,720mm 구간 · 카드 표기 일치) / 라인타공 추가 1면 +160,000원(4장) · 계약금 2,000,000원 고정 · 잔금 = 총액 − 2,000,000원",
                  okI and okJ and exp_sig2 == 150000 and exp_s2_2 == 160000 and slat_card2 == "+150,000원"
                  and mI["bal"] == 4150000 - 2000000 and mJ["bal"] == 4160000 - 2000000,
                  json.dumps({"sig": {"exp": exp_sig2, "bar": mI["bar2"], "bal": mI["balT"], "card": slat_card2},
                              "s2": {"exp": exp_s2_2, "bar": mJ["bar2"], "bal": mJ["balT"]}}, ensure_ascii=False))
            ctx2.close()

            # ================= M7) 입금 확인 전 계약 — 옵션 잠금 · 총액 = 계약금 + 잔금 (기존 메모 계약금 640,000 규칙 유지) =================
            code3 = contract_code(dep=0, dp=0, bl=0, dd="")
            ctxU, pgU, recU = ALLIN.new_page(browser, 390, 844)
            pgU.goto(base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + code3 + "&p4=" + ALLIN.CASE_P4, wait_until="load")
            pgU.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            auto_scroll(pgU); time.sleep(1.1)
            u = pgU.evaluate("""() => { const n = s => Number(String(s || '').replace(/[^0-9]/g, '') || 0);
                return { badge: document.getElementById('aiPayBadge').textContent.trim(), total: n(document.getElementById('aiTotal').textContent),
                         dep: n(document.getElementById('aiDep').textContent), bal: n(document.getElementById('aiBal').textContent),
                         locked: !document.getElementById('aiOptLock').hidden, bar: !!document.getElementById('aiBar'), optSec: document.getElementById('aiOptSec').hidden }; }""")
            check("M7[390] 입금 확인 전 — 배지 「입금 확인 전」 · 옵션 잠금(선택 불가) · 총액 3,200,000원 = 계약금 640,000원 + 잔금 2,560,000원 (기존 규칙)",
                  "입금 확인 전" in u["badge"] and u["locked"] and (not u["bar"])
                  and u["total"] == 3200000 and u["dep"] == 640000 and u["bal"] == 2560000 and u["dep"] + u["bal"] == u["total"],
                  json.dumps(u, ensure_ascii=False))
            ctxU.close()
        finally:
            browser.close()

    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()

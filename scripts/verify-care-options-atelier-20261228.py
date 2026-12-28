#!/usr/bin/env python3
"""care-beta · options.html — 베오 추천 조합 6종 · 공홈급 무드 보드 · 조명 색감(분위기 단계) · iOS Safari 3D 스크롤 잠금
(2026-12-28 #53334 · #53347 · #53376 · #53440)

verify-care-allinone-20261227.py 의 모의 Supabase/서버를 그대로 재사용한다(실제 DB 쓰기 0 · 가명 고객A).

  A) care-beta 390 — 추천 조합 6종(option-select.js PRESETS 정본) · 각진 무드 보드(세로결 질감) · 원탭 → 3D/금액 즉시 반영
  B) 조명 색감(주백색 4000K / 주광색 6500K) — 분위기·무드 단계 추천 조합 바로 아래 단 한 곳 (조명 카드·맨 밑 중복 0)
     저층(1,750) · 일반 층고(2,280) 모두 열림 · 선택 → 3D ledTemp · 요약 · 최종 확인 시트 반영
     체크 배지(aopt-ck) 여백 보정(2026-12-28) — 360/375/390에서 선택 카드 체크 배지가 제목(K 끝자리)과 겹침 0
  C) iOS Safari 3D 스크롤 전파 3중 잠금 — touch-action/overscroll-behavior · beo:3d-touch 잠금/해제 · [페이지 스크롤 / 3D 조작] 토글
  D) 공홈 일반 모드 vs care-beta embed 3D — 같은 규격·같은 시점 상태·품질 비교 캡처(조명·몸딩·바닥·세로결)
  E) options.html — 같은 추천 조합 6종 · 조명 색감 2칸 · 프리뷰 동기화 · 390/360 넘침 0

사용:
    python3 scripts/verify-care-options-atelier-20261228.py --shots /workspace/shots/care-options-atelier-20261228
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
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
_spec = importlib.util.spec_from_file_location("allin_verify", os.path.join(HERE, "verify-care-allinone-20261227.py"))
ALLIN = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ALLIN)

from playwright.sync_api import sync_playwright  # noqa: E402

PORT = int(os.environ.get("BEO_CARE_ATELIER_PORT", "8891"))
SHOTS_DEFAULT = "/workspace/shots/care-options-atelier-20261228"
PASS, FAIL = [], []
CASE = {"id": "20261228-ATLR01", "n": "고객A", "g": "single", "w": 1300, "d": 2000, "h": 1750, "dw": 600,
        "ds": "front", "da": "left", "hg": "right", "df": 1,
        "amt": 3200000, "dp": 1600000, "bl": 1600000, "dep": 1, "dd": "2026-12-27", "m": "",
        "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}}
PRESET_IDS = ["basic", "white-oak", "gray-ash", "charcoal-walnut", "twotone", "slat"]
EXPECT_3D = {
    # preset → (tone, artboard, toneLow, slat, floor, molding)
    "basic":           ("off",  "beige",    "charcoal", "maple",  "oak", "maple"),
    "white-oak":       ("off",  "white",    "charcoal", "oak",    "oak", "white"),
    "gray-ash":        ("off",  "gray_l",   "charcoal", "ash",    "oak", "white"),
    "charcoal-walnut": ("off",  "charcoal", "charcoal", "walnut", "oak", "black"),
    "twotone":         ("art",  "beige",    "white",    "maple",  "oak", "maple"),
    "slat":            ("slat", "beige",    "charcoal", "oak",    "oak", "maple"),
}


def auto_scroll(pg):
    """html{scroll-behavior:smooth} 를 꺼서 스크롤 이동을 즉시 끝낸다(측정·캡처 정확도)."""
    pg.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; }")


def safe_tap(pg, sel, idx=0, wait=0.45):
    """모바일 상단 고정(STICKY STUDIO) 3D 미리보기(약 350px)에 가리지 않는 화면 중앙으로
    요소를 스크롤한 뒤 클릭한다 — 2026-12-28 sticky 레이아웃 대응."""
    pg.evaluate("""([s, i]) => {
        const e = document.querySelectorAll(s)[i]; if (!e) return;
        const r = e.getBoundingClientRect(), vh = innerHeight;
        const topSafe = innerWidth < 1024 ? Math.min(vh * 0.64, 440) : 110;
        const botSafe = vh - 120;
        const cy = (r.top + r.bottom) / 2;
        if (cy < topSafe || cy > botSafe) window.scrollBy(0, cy - (topSafe + botSafe) / 2);
    }""", [sel, idx])
    time.sleep(0.25)
    pg.locator(sel).nth(idx).click()
    time.sleep(wait)


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print("PASS  " + name + ("  — " + str(detail) if detail else ""))
    else:
        FAIL.append(name)
        print("FAIL  " + name + ("  — " + str(detail) if detail else ""))

# 조명 색감 카드 체크 배지(aopt-ck) ↔ 제목(b) 텍스트 실제 글자 영역(Range) 겹침 측정
BADGE_JS = r"""
() => {
  const btn = document.querySelector('#aiMoodSection .altemp[aria-pressed="true"]');
  const ck = btn && btn.querySelector('.aopt-ck'), b = btn && btn.querySelector('b');
  if (!ck || !b) return null;
  const rng = document.createRange(); rng.selectNodeContents(b);
  const tr = rng.getBoundingClientRect(), cr = ck.getBoundingClientRect(), br = b.getBoundingClientRect();
  const overlap = tr.right > cr.left + 0.5 && br.left < cr.right - 0.5 && tr.bottom > cr.top + 0.5 && tr.top < cr.bottom - 0.5;
  return { v: btn.getAttribute('data-v'), text: b.textContent, display: getComputedStyle(ck).display, overlap: overlap,
           textRight: Math.round(tr.right * 10) / 10, ckLeft: Math.round(cr.left * 10) / 10,
           textBottom: Math.round(tr.bottom * 10) / 10, ckTop: Math.round(cr.top * 10) / 10, ckBottom: Math.round(cr.bottom * 10) / 10,
           cardBottom: Math.round(btn.getBoundingClientRect().bottom * 10) / 10 };
}
"""


def b64u(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def contract_code(**kw):
    c = {"v": 1, "t": "c"}
    c.update(CASE); c.update(kw)
    return b64u(c)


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
            # ---------- 0) care-admin → 올인원 링크 (모의) ----------
            ctxA, pgA, recA = ALLIN.new_page(browser, 390, 844)
            pgA.goto(base + "care-admin.html", wait_until="load")
            pgA.wait_for_selector('[data-kpi="paid"]', timeout=9000); time.sleep(0.4)
            pgA.click('[data-kpi="paid"]'); time.sleep(0.3)
            pgA.click(f'[data-fold="{ALLIN.Q_PAID}"]'); time.sleep(0.5)
            ALLIN.in_card(pgA, ALLIN.Q_PAID, "[data-allincopy]").click(); time.sleep(0.4)
            link = pgA.evaluate("() => window.__lastCopy || ''")
            ctxA.close()
            code = parse_qs(urlparse(link).query)["c"][0]
            check("A0 올인원 링크 확보 (care-beta.html?token=…&c=… · 고객A)", "care-beta.html?token=" + ALLIN.TOKEN_PAID in link, f"길이 {len(link)}")

            # ---------- 1) care-beta 390 (입금 확인 완료 · 옵션 선택) ----------
            ctx, pg, rec = ALLIN.new_page(browser, 390, 844)
            pg.goto(base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + code + "&p4=" + ALLIN.CASE_P4, wait_until="load")
            pg.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            auto_scroll(pg)
            time.sleep(0.5)

            def presets_now():
                return pg.evaluate("""() => Array.from(document.querySelectorAll('#aiMoodSection .apreset')).map(b => ({
                    id: b.getAttribute('data-v'), name: b.querySelector('b').textContent.trim(),
                    trim: (b.querySelector('.apr-trim') || {}).textContent.trim(),
                    board: !!b.querySelector('.apr-board'), slat: !!b.querySelector('.apr-low.slat'),
                    pressed: b.getAttribute('aria-pressed') }))""")

            # ---- 2026-12-28 STEP 01 기본 스타일(#53746 · #53755 · #53757): 트림 먼저 → 트림별 추천 조합 필터 → 조명 색감 ----
            presets = presets_now()
            check("A1 STEP 01 — 01 스탠다드 선택 시 추천 조합은 스탠다드 4종만 (option-select.js PRESETS 정본: 연베이지×메이플 · 화이트×내추럴 오크 · 라이트그레이×애쉬 오크 · 차콜×미디엄 월넛)",
                  [x["id"] for x in presets] == PRESET_IDS[:4] and presets[0]["name"] == "연베이지 × 메이플"
                  and presets[1]["name"] == "화이트 × 내추럴 오크" and presets[2]["name"] == "라이트그레이 × 애쉬 오크"
                  and presets[3]["name"] == "차콜 × 미디엄 월넛" and all(x["board"] for x in presets)
                  and all(x["trim"].startswith("01 스탠다드") for x in presets) and presets[0]["pressed"] == "true",
                  json.dumps([x["id"] + ":" + x["name"] for x in presets], ensure_ascii=False))
            order = pg.evaluate("""() => { const m = document.getElementById('aiMoodSection');
                const af = m.querySelector('.afins'), pr = m.querySelector('.apresets'), te = m.querySelector('.altemps');
                const before = (a, b) => !!(a && b && (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING));
                return { trims: Array.from(m.querySelectorAll('.afin')).map(e => e.getAttribute('data-v') + ':' + e.querySelector('b').textContent.trim() + ':' + e.querySelector('.afin-pr').textContent.trim()),
                         trimFirst: before(af, pr), presetThenTemp: before(pr, te),
                         eyebrow: (m.querySelector('.aiceyebrow') || {}).textContent || '',
                         stillPresets: m.querySelectorAll('.apreset').length,
                         swatchesInMood: m.querySelectorAll('.asw-dot').length, swatchesInDetail: document.querySelectorAll('#aiDetailSection .asw-dot').length }; }""")
            check("A2 STEP 01 순서 — 기본 스타일(트림 3종) → 추천 조합 → 조명 색감 · 색상 스와치는 STEP 02(세부 선택)로 이동",
                  [t.split(":")[1] for t in order["trims"]] == ["01 스탠다드", "02 투톤", "03 시그니처"]
                  and order["trimFirst"] and order["presetThenTemp"] and "STEP 01" in order["eyebrow"]
                  and order["swatchesInMood"] == 0 and order["swatchesInDetail"] > 0,
                  json.dumps(order, ensure_ascii=False))
            check("A2a 트림별 금액 표기 — 01 스탠다드·02 투톤 「기본 포함 (+0원)」 · 03 시그니처 즉시 계산 금액(+120,000원) · 「금액 협의 중」·「상담 후 안내」 0건",
                  order["trims"][0].endswith("기본 포함 (+0원)") and order["trims"][1].endswith("기본 포함 (+0원)")
                  and order["trims"][2].endswith("+120,000원")
                  and not any(x in pg.inner_text("#aiMoodSection") for x in ("금액 협의 중", "상담 후 안내")),
                  json.dumps(order["trims"], ensure_ascii=False))
            # 트림 전환 → 그 트림 추천 조합만 남는가
            trim_sets = {}
            for fv in ("art", "slat", "off"):
                safe_tap(pg, f'#aiMoodSection .afin[data-v="{fv}"]', wait=0.45)
                trim_sets[fv] = [(x["id"], x["trim"], x["slat"]) for x in presets_now()]
            check("A2b 트림 전환 — 02 투톤 → 투톤 추천 1종(연베이지×화이트) · 03 시그니처 → 시그니처 세로결 1종(세로결 보드) · 01 스탠다드 → 4종 복귀",
                  [x[0] for x in trim_sets["art"]] == ["twotone"] and trim_sets["art"][0][1].startswith("02 투톤")
                  and [x[0] for x in trim_sets["slat"]] == ["slat"] and trim_sets["slat"][0][2] is True
                  and [x[0] for x in trim_sets["off"]] == PRESET_IDS[:4],
                  json.dumps({k: [x[0] for x in v] for k, v in trim_sets.items()}, ensure_ascii=False))
            css = pg.evaluate("""() => {
                const cs = (s) => getComputedStyle(document.querySelector(s));
                return { dotR: parseFloat(cs('#aiDetailSection .asw-dot').borderTopLeftRadius), dotW: cs('#aiDetailSection .asw-dot').width,
                         dotH: cs('#aiDetailSection .asw-dot').height, presetR: parseFloat(cs('#aiMoodSection .apreset').borderTopLeftRadius),
                         presetFont: cs('#aiMoodSection .apreset b').fontFamily };
            }""")
            check("A3 스와치 — 둥근 원색 동그라미(반지름 50%) 아님: 각진 자재판 스와치(반지름 ≤ 6px) · 추천 조합 세리프 제목",
                  css["dotR"] <= 6 and css["presetR"] <= 10 and ("serif" in css["presetFont"].lower() or "Serif" in css["presetFont"]),
                  json.dumps(css, ensure_ascii=False))

            # ---- 조명 색감: 분위기·무드 단계 한 곳 (추천 조합 바로 아래) ----
            lt = pg.evaluate("""() => {
                const mood = document.getElementById('aiMoodSection'), det = document.getElementById('aiDetailSection');
                const inMood = Array.from(mood.querySelectorAll('[data-act="lt"]'));
                const pre = mood.querySelector('.apresets'), temps = mood.querySelector('.altemps');
                const after = !!(pre && temps && (pre.compareDocumentPosition(temps) & Node.DOCUMENT_POSITION_FOLLOWING));
                return { moodN: inMood.length, detN: det ? det.querySelectorAll('[data-act="lt"]').length : 0,
                         after: after, v: inMood.map(b => b.getAttribute('data-v')),
                         labels: inMood.map(b => b.innerText.replace(/\\s+/g, ' ').trim()),
                         note: (document.getElementById('ledTempNote') || {}).textContent || '',
                         secH: (document.getElementById('aiDetailSection').innerText || '') };
            }""")
            check("B1 조명 색감 2칸(주백색 4000K · 주광색 6500K)이 분위기·무드 단계 추천 조합 바로 아래 — 조명 카드·별도 색온도 섹션 중복 0",
                  lt["moodN"] == 2 and lt["v"] == ["4000", "6500"] and lt["after"] and lt["detN"] == 0
                  and "주백색 4000K" in lt["labels"][0] and "따뜻하고 아늑한 톤" in lt["labels"][0]
                  and "주광색 6500K" in lt["labels"][1] and "맑고 선명한 작업 톤" in lt["labels"][1]
                  and "중앙등 색온도" not in lt["secH"], json.dumps(lt["labels"], ensure_ascii=False))
            check("B2 색온도 안내 1줄 — 실제 현장 조명은 화면 밝기 설정에 따라 다르게 보일 수 있어요",
                  "실제 현장 조명은 모바일 화면 밝기 설정에 따라 미세하게 다르게 보일 수 있어요" in lt["note"], lt["note"])
            # ---- 체크 배지 여백 보정(2026-12-28) — 선택 카드(주백색 4000K) 체크 배지가 제목 K 끝자리와 겹치지 않는다 ----
            bg390 = pg.evaluate(BADGE_JS)
            check("B2a[390] 조명 색감 선택 카드(주백색 4000K) — 체크 배지가 제목(K 끝자리)과 겹침 0 · 카드 안에 있음",
                  bool(bg390) and bg390["display"] != "none" and not bg390["overlap"]
                  and bg390["ckTop"] >= 0 and bg390["ckBottom"] <= bg390["cardBottom"], json.dumps(bg390, ensure_ascii=False))

            # ---- 3D 켜기 (iframe 1개) ----
            pg.locator("#aiPv").scroll_into_view_if_needed(); time.sleep(0.3)
            pg.click('#aiPvSeg [data-pv="3d"]')
            pg.wait_for_selector("#aiPv3d iframe", timeout=8000)
            ok3, _ = ALLIN.wait_until(lambda: pg.evaluate("() => document.getElementById('aiPv3d').classList.contains('is-ready')"), 60)
            time.sleep(0.8)
            st0 = ALLIN.frame_state(pg) or {}
            check("A4 3D 미리보기 열림 — 1,300×2,000 저층(1,750) · 원형 직부등 1구(slim1) · 3,200,000원",
                  ok3 and st0.get("w") == 1300 and st0.get("d") == 2000 and st0.get("light") == "slim1"
                  and "3,200,000" in pg.inner_text("#aiBarL2"), json.dumps({k: st0.get(k) for k in ("w", "d", "light")}, ensure_ascii=False))

            # ---- 원탭 추천 조합 → 3D 상태 · 금액 즉시 반영 ----
            for pid in PRESET_IDS:
                # 2026-12-28 추천 조합은 트림별로 필터링 — 그 추천의 트림을 먼저 누른 뒤 추천 조합을 누른다
                trim_of = {"basic": "off", "white-oak": "off", "gray-ash": "off", "charcoal-walnut": "off", "twotone": "art", "slat": "slat"}[pid]
                safe_tap(pg, f'#aiMoodSection .afin[data-v="{trim_of}"]', wait=0.4)
                safe_tap(pg, f'#aiMoodSection .apreset[data-v="{pid}"]', wait=0.5)
                st = ALLIN.frame_state(pg) or {}
                exp = EXPECT_3D[pid]   # (tone, artboard, toneLow, slat, floor, molding)
                tone = exp[0]
                if tone == "art":      # 투톤은 하단 색(toneLow)만 의미 — slat 색은 안 씀
                    got = (st.get("tone"), st.get("artboard"), st.get("toneLow"), st.get("floor"), st.get("molding"))
                    want = (exp[0], exp[1], exp[2], exp[4], exp[5])
                    desc = f"tone {exp[0]} · artboard {exp[1]} · 하단 {exp[2]} · floor {exp[4]} · molding {exp[5]}"
                else:                  # 스탠다드·시그니처는 라인타공 색(slat) — toneLow 는 안 씀
                    got = (st.get("tone"), st.get("artboard"), st.get("slat"), st.get("floor"), st.get("molding"))
                    want = (exp[0], exp[1], exp[3], exp[4], exp[5])
                    desc = f"tone {exp[0]} · artboard {exp[1]} · slat {exp[3]} · floor {exp[4]} · molding {exp[5]}"
                has = pg.evaluate("(id) => document.querySelector('.apreset[data-v=\"' + id + '\"]').getAttribute('aria-pressed') === 'true'", pid)
                amt_ok = ("3,320,000" in pg.inner_text("#aiBarL2")) if pid == "slat" else ("3,200,000" in pg.inner_text("#aiBarL2"))
                check(f"A5[{pid}] 원탭 → 3D 즉시 반영 ({desc}) · 금액 동기화",
                      got == want and has and amt_ok and st.get("slatPos") == "back",
                      f"got={got} pressed={has} bar={pg.inner_text('#aiBarL2')!r}")

            # ---- 조명 색감 6500K → 3D ledTemp + 요약 + 확인 시트 ----
            safe_tap(pg, '#aiMoodSection [data-act="lt"][data-v="6500"]', wait=0.5)
            st = ALLIN.frame_state(pg) or {}
            chips = pg.inner_text("#aiPvChips").replace("\n", " ")
            check("B3 저층(1,750 · 원형 직부등 고정)에서도 조명 색감 자유 선택 — 6500K → 3D ledTemp=6500 · 요약 칩 반영",
                  st.get("ledTemp") == "6500" and "주광색 6500K" in chips
                  and pg.get_attribute('#aiMoodSection [data-act="lt"][data-v="6500"]', "aria-pressed") == "true",
                  f"ledTemp={st.get('ledTemp')} chips={chips[:120]}")
            bg6500 = pg.evaluate(BADGE_JS)
            check("B3a[390] 조명 색감 선택 카드(주광색 6500K) — 체크 배지가 제목과 겹침 0",
                  bg6500 and bg6500["v"] == "6500" and bg6500["display"] != "none" and not bg6500["overlap"],
                  json.dumps(bg6500, ensure_ascii=False))    
            pg.evaluate("() => document.getElementById('btnSpec').click()"); time.sleep(0.3)
            folded = pg.inner_text("#specRows").replace("\n", " ")
            pg.evaluate("() => document.getElementById('btnSpec').click()"); time.sleep(0.2)
            check("B4 접힘 사양 목록에도 주광색 6500K 반영", "주광색 6500K" in folded, folded[:160])
            # 최종 확인 시트
            pg.click("#aiBtnDone"); time.sleep(0.5)
            sheet = pg.inner_text("#aiSheetIn").replace("\n", " ")
            check("B5 제작 전 최종 확인 시트 — 조명 색감(주광색 6500K) 반영 · 4줄 확인 유지",
                  "주광색 6500K" in sheet and pg.locator("#aiFinalCheck input[data-conf]").count() == 4, sheet[:200])
            pg.locator('#aiSheetIn [data-aisheet="close"]').first.click(); time.sleep(0.3)

            # ---- iOS Safari 3D 스크롤 전파 3중 잠금 ----
            lock = pg.evaluate("""() => {
                const box = document.getElementById('aiPv3d'), fr = box.querySelector('iframe');
                const cb = getComputedStyle(box), cf = getComputedStyle(fr);
                const tg = document.getElementById('aiPvToggle');
                const btns = Array.from(tg.querySelectorAll('.aipv-tgbtn'));
                return { boxTA: cb.touchAction, boxOB: cb.overscrollBehavior, frTA: cf.touchAction, frOB: cf.overscrollBehavior,
                         pe: cf.pointerEvents, tgHidden: tg.hidden,
                         pressed: btns.map(b => b.getAttribute('data-pvact') + '=' + b.getAttribute('aria-pressed')),
                         tgText: btns.map(b => b.textContent.trim()) };
            }""")
            check("C1 3단계 잠금 ① CSS — 3D 카드·iframe 에 touch-action:none · overscroll-behavior:none · 하단 [페이지 스크롤 / 3D 조작] 토글",
                  lock["boxTA"] == "none" and lock["frTA"] == "none" and lock["boxOB"] == "none" and lock["frOB"] == "none"
                  and not lock["tgHidden"] and lock["pressed"] == ["liveoff=true", "live=false"]
                  and "스크롤" in lock["tgText"][0] and "3D 조작" in lock["tgText"][1], json.dumps(lock, ensure_ascii=False))
            check("C2 기본 상태 — 페이지 스크롤 편하게: iframe pointer-events:none (3D 가 터치를 가로채지 않음)",
                  lock["pe"] == "none", lock["pe"])

            fr = next((f for f in pg.frames if "configurator-beta" in (f.url or "")), None)
            fresco = fr.evaluate("""() => ({ sceneTA: getComputedStyle(document.getElementById('scene')).touchAction,
                htmlOB: getComputedStyle(document.documentElement).overscrollBehavior, bodyOB: getComputedStyle(document.body).overscrollBehavior })""") if fr else {}
            check("C1b 임베드 3D 쪽 CSS — canvas#scene touch-action:none · html/body overscroll-behavior:none",
                  fresco.get("sceneTA") == "none" and fresco.get("htmlOB") == "none" and fresco.get("bodyOB") == "none",
                  json.dumps(fresco, ensure_ascii=False))

            # 토글: 3D 조작 켜기 → is-live · pointer-events:auto
            pg.click('#aiPvToggle [data-pvact="live"]'); time.sleep(0.3)
            tl = pg.evaluate("""() => ({ live: document.getElementById('aiPv3d').classList.contains('is-live'),
                pe: getComputedStyle(document.querySelector('#aiPv3d iframe')).pointerEvents,
                pressed: Array.from(document.querySelectorAll('#aiPvToggle .aipv-tgbtn')).map(b => b.getAttribute('data-pvact') + '=' + b.getAttribute('aria-pressed')) })""")
            check("C3 [3D 조작] 토글 → is-live · iframe pointer-events:auto · 토글 상태 전환",
                  tl["live"] and tl["pe"] == "auto" and tl["pressed"] == ["liveoff=false", "live=true"], json.dumps(tl, ensure_ascii=False))
            pg.locator("#aiPv").scroll_into_view_if_needed(); time.sleep(0.3)
            pg.screenshot(path=shot("3d-live-toggle-390.png"))

            # 3D 안 손가락 → touchmove preventDefault + 부모 잠금 (beo:3d-touch)
            touch_res = fr.evaluate("""() => {
                const st = document.getElementById('stage');
                const ev = (type) => { const e = new TouchEvent(type, { bubbles: true, cancelable: true }); st.dispatchEvent(e); return e.defaultPrevented; };
                window.__t = {};
                window.__t.start = ev('touchstart');
                window.__t.move = ev('touchmove');
                return window.__t;
            }""") if fr else {}
            time.sleep(0.25)
            locked = pg.evaluate("() => ({ cls: document.documentElement.classList.contains('aipv-touch-lock'), ov: getComputedStyle(document.documentElement).overflow })")
            if fr:
                fr.evaluate("""() => { const st = document.getElementById('stage');
                    st.dispatchEvent(new TouchEvent('touchend', { bubbles: true, cancelable: true })); }""")
            time.sleep(0.25)
            unlocked = pg.evaluate("() => document.documentElement.classList.contains('aipv-touch-lock')")
            check("C4 3단계 잠금 ② — 3D 영역 touchmove preventDefault · 부모(html.aipv-touch-lock) 잠금 → touchend 즉시 해제",
                  touch_res.get("move") is True and locked["cls"] and locked["ov"] == "hidden" and not unlocked,
                  f"movePrevented={touch_res.get('move')} locked={locked} afterEnd={unlocked}")

            # [페이지 스크롤] 로 되돌리기
            pg.click('#aiPvToggle [data-pvact="liveoff"]'); time.sleep(0.3)
            off = pg.evaluate("""() => ({ live: document.getElementById('aiPv3d').classList.contains('is-live'),
                pe: getComputedStyle(document.querySelector('#aiPv3d iframe')).pointerEvents,
                lock: document.documentElement.classList.contains('aipv-touch-lock'),
                pressed: Array.from(document.querySelectorAll('#aiPvToggle .aipv-tgbtn')).map(b => b.getAttribute('data-pvact') + '=' + b.getAttribute('aria-pressed')) })""")
            check("C5 [페이지 스크롤] 토글 → 돌려보기 종료 · iframe pointer-events:none · 잠금 해제",
                  (not off["live"]) and off["pe"] == "none" and (not off["lock"]) and off["pressed"] == ["liveoff=true", "live=false"], json.dumps(off, ensure_ascii=False))

            # ---- D) 공홈 일반 모드 vs care-beta embed 3D 같은 상태 비교 ----
            # 지금 화면의 선택(03 시그니처 + 주광색 6500K)을 그대로 공홈 공유 코드(?s=)로 만들어 같은 시점(view=cut · h=1750)으로 연다
            sim_url = pg.evaluate("""(c) => {
                const cc = BEOOption.normalizeContract(c);
                const sel = BEOOption.normalizeSel({ fin: 'slat', ab: 'beige', sl: 'oak', fl: 'oak', sf: 'back', lt: '6500' }, cc);
                return BEOOption.simUrl(cc, sel);
            }""", CASE)
            ctxP, pgP, recP = ALLIN.new_page(browser, 390, 844)
            pgP.goto(base + sim_url.split("&view=")[0] + "&view=cut", wait_until="load")
            ALLIN.wait_until(lambda: pgP.evaluate("() => !!(window.__beo && window.__beo.state)"), 60)
            time.sleep(2.5)
            pub = pgP.evaluate("""() => { const s = window.__beo.state; return { w: s.w, d: s.d, tone: s.tone, artboard: s.artboard,
                toneLow: s.toneLow, slat: s.slat, floor: s.floor, light: s.light, ledTemp: s.ledTemp, molding: s.molding } }""")
            pgP.screenshot(path=shot("3d-public-normal-390.png"))
            ctxP.close()
            emb = {k: (ALLIN.frame_state(pg) or {}).get(k) for k in ("w", "d", "tone", "artboard", "toneLow", "slat", "floor", "light", "ledTemp", "molding")}
            check("D1 공홈 일반 모드와 care-beta embed 3D — 같은 계약·같은 시점에서 규격·마감·조명·색온도·몰딩 상태 동일",
                  pub.get("w") == emb.get("w") and pub.get("d") == emb.get("d") and pub.get("light") == emb.get("light") == "slim1"
                  and pub.get("ledTemp") == emb.get("ledTemp") == "6500" and pub.get("floor") == emb.get("floor")
                  and pub.get("molding") == emb.get("molding"),
                  f"public={{w:{pub.get('w')},d:{pub.get('d')},light:{pub.get('light')},ledTemp:{pub.get('ledTemp')},molding:{pub.get('molding')}}} embed={emb}")
            pg.click('#aiPvToggle [data-pvact="live"]'); time.sleep(0.5)   # 게이트 오버레이를 걷고 3D 화면만 캡처
            pg.locator("#aiPv3d").screenshot(path=shot("3d-care-embed-390.png"))
            pg.click('#aiPvToggle [data-pvact="liveoff"]'); time.sleep(0.2)
            try:
                from PIL import Image
                a = Image.open(shot("3d-public-normal-390.png")).convert("RGB")
                bimg = Image.open(shot("3d-care-embed-390.png")).convert("RGB")
                hh = max(a.height, bimg.height)
                out = Image.new("RGB", (a.width + bimg.width + 16, hh), (245, 240, 230))
                out.paste(a, (0, 0)); out.paste(bimg, (a.width + 16, 0))
                out.save(shot("3d-compare-public-vs-care-390.png"))
                cmp_ok = True
            except Exception as e:  # noqa: BLE001
                cmp_ok = False; print("compare composite failed:", e)
            check("D2 비교 스크린샷 — 3d-public-normal-390.png · 3d-care-embed-390.png · 3d-compare-public-vs-care-390.png",
                  cmp_ok and os.path.exists(shot("3d-compare-public-vs-care-390.png")))

            # ---- 무드 보드 + 조명 색감 캡처 ----
            pg.locator("#aiMoodSection").scroll_into_view_if_needed(); time.sleep(0.4)
            pg.locator("#aiMoodSection").screenshot(path=shot("mood-board-390.png"))
            check("A6 390 — 가로 넘침 0 · 콘솔/페이지 오류 0", ALLIN.overflow(pg) == 0 and not rec["console"] and not rec["pageerror"],
                  f"ov={ALLIN.overflow(pg)} {rec['console'][:2] + rec['pageerror'][:2]}")
            ctx.close()

            # ---------- 2) 360 · 375 — 무드 보드 · 조명 색감 · 토글 넘침 없음 ----------
            for vw, vh in ((375, 812), (360, 780)):
                ctxw, pgw, recw = ALLIN.new_page(browser, vw, vh)
                pgw.goto(base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + code + "&p4=" + ALLIN.CASE_P4, wait_until="load")
                pgw.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
                auto_scroll(pgw)
                time.sleep(0.4)
                safe_tap(pgw, '#aiPvSeg [data-pv="3d"]', wait=0.1)
                pgw.wait_for_selector("#aiPv3d iframe", timeout=8000)
                ALLIN.wait_until(lambda: pgw.evaluate("() => document.getElementById('aiPv3d').classList.contains('is-ready')"), 60)
                time.sleep(0.5)
                w = pgw.evaluate("""() => {
                    const over = [];
                    document.querySelectorAll('#aiMoodSection .apreset, #aiMoodSection .altemp, #aiMoodSection .afin, #aiDetailSection .asw-dot, #aiPvToggle .aipv-tgbtn').forEach(e => {
                        const r = e.getBoundingClientRect(); const p = e.parentElement.getBoundingClientRect();
                        if (r.right > p.right + 1 || r.left < p.left - 1) over.push((e.className || '') + ':' + Math.round(r.right) + '>' + Math.round(p.right));
                        if (e.scrollWidth > e.clientWidth + 1) over.push('inner:' + (e.className || ''));
                    });
                    const alt = document.querySelector('#aiMoodSection .altemp b');
                    return { over, altW: alt ? { sw: alt.scrollWidth, cw: alt.clientWidth } : null,
                             docOv: document.documentElement.scrollWidth - document.documentElement.clientWidth };
                }""")
                check(f"E1[{vw}] 무드 보드 6종 · 조명 색감 2칸 · 토글 — 칸 넘침 0 · 가로 넘침 0 · 오류 0",
                      w["docOv"] == 0 and len(w["over"]) == 0 and not recw["console"] and not recw["pageerror"],
                      json.dumps(w, ensure_ascii=False)[:200] + f" err={recw['console'][:2] + recw['pageerror'][:2]}")
                bgw = pgw.evaluate(BADGE_JS)
                check(f"E1b[{vw}] 조명 색감 선택 카드(주백색 4000K) — 체크 배지가 제목(K 끝자리)과 겹침 0",
                      bgw and bgw["display"] != "none" and not bgw["overlap"], json.dumps(bgw, ensure_ascii=False))
                if vw == 360:
                    pgw.locator("#aiMoodSection").scroll_into_view_if_needed(); time.sleep(0.3)
                    pgw.locator("#aiMoodSection").screenshot(path=shot("mood-board-360.png"))
                ctxw.close()

            # ---------- 3) 일반 층고(2,280) — 조명 카드 COB/레일등 · 조명 색감은 무드 단계 그대로 ----------
            code_h = contract_code(h=2280)
            ctxH, pgH, recH = ALLIN.new_page(browser, 390, 844)
            pgH.goto(base + "care-beta.html?token=" + ALLIN.TOKEN_PAID + "&c=" + code_h + "&p4=" + ALLIN.CASE_P4, wait_until="load")
            pgH.wait_for_function("() => document.documentElement.getAttribute('data-care-loaded') === '1'", timeout=9000)
            auto_scroll(pgH)
            time.sleep(0.4)
            hres = pgH.evaluate("""() => {
                const mood = document.getElementById('aiMoodSection'), det = document.getElementById('aiDetailSection');
                return { moodLT: mood.querySelectorAll('[data-act="lt"]').length, detLT: det.querySelectorAll('[data-act="lt"]').length,
                         detTxt: det.innerText.replace(/\\s+/g, ' '),
                         slimLocked: det.querySelectorAll('.aopt.locked[aria-pressed="true"]').length };
            }""")
            check("B6 일반 층고(2,280) — 조명 카드에 COB 매립등·레일등 정상(원형 직부등 잠금 0) · 조명 색감은 무드 단계 2칸 그대로",
                  hres["moodLT"] == 2 and hres["detLT"] == 0 and "COB 매립등 2구" in hres["detTxt"] and "레일등" in hres["detTxt"]
                  and "원형 직부등 1구" not in hres["detTxt"] and hres["slimLocked"] == 0,
                  json.dumps({k: (v[:120] if isinstance(v, str) else v) for k, v in hres.items()}, ensure_ascii=False))
            safe_tap(pgH, '#aiMoodSection [data-act="lt"][data-v="6500"]', wait=0.4)
            safe_tap(pgH, '#aiPvSeg [data-pv="3d"]', wait=0.1)
            pgH.wait_for_selector("#aiPv3d iframe", timeout=8000)
            ALLIN.wait_until(lambda: pgH.evaluate("() => document.getElementById('aiPv3d').classList.contains('is-ready')"), 60)
            time.sleep(0.6)
            stH = ALLIN.frame_state(pgH) or {}
            check("B7 일반 층고 6500K 선택 → 3D ledTemp 6500 (조명 기구는 COB 매립등 2구 그대로)",
                  stH.get("ledTemp") == "6500" and stH.get("light") in ("cob4000",), json.dumps({k: stH.get(k) for k in ("ledTemp", "light")}))
            ctxH.close()

            # ---------- 4) options.html — 같은 추천 조합 6종 · 조명 색감 2칸 · 프리뷰 동기화 ----------
            oc = contract_code()
            ctxO, pgO, recO = ALLIN.new_page(browser, 390, 844)
            pgO.goto(base + "options.html?c=" + oc, wait_until="load")
            ALLIN.wait_until(lambda: pgO.evaluate("() => document.querySelectorAll('#moodSection .preset').length > 0"), 20)
            time.sleep(0.5)
            o1 = pgO.evaluate("""() => {
                const mood = document.getElementById('moodSection'), det = document.getElementById('detailSection');
                const fins = mood.querySelector('.fins'), pre = mood.querySelector('.presets'), temps = mood.querySelector('.altemps');
                const before = (a, b) => !!(a && b && (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING));
                return { ids: Array.from(mood.querySelectorAll('.preset')).map(b => b.getAttribute('data-v')),
                         boards: mood.querySelectorAll('.preset .pr-board').length,
                         fins: Array.from(mood.querySelectorAll('.fin')).map(b => b.getAttribute('data-v') + ':' + b.querySelector('.fin-pr').textContent.trim()),
                         trimFirst: before(fins, pre) && before(pre, temps),
                         moodLT: mood.querySelectorAll('[data-act="lt"]').length, detLT: det ? det.querySelectorAll('[data-act="lt"]').length : 0,
                         after: before(pre, temps),
                         note: (document.getElementById('ledTempNote') || {}).textContent || '',
                         dotR: parseFloat(getComputedStyle(det.querySelector('.sw-dot')).borderTopLeftRadius),
                         detFirst: (det.querySelector('.subhead h3') || {}).textContent || '' };
            }""")
            check("E2 options.html 390 — care-beta 와 같은 순서: 트림 3종 먼저(01·02 기본 포함 (+0원) · 03 +120,000원) → 추천 조합 4종 필터(같은 PRESETS 정본) → 조명 색감 2칸 · 색상 스와치는 STEP 02",
                  o1["ids"] == PRESET_IDS[:4] and o1["boards"] == 4 and o1["moodLT"] == 2 and o1["detLT"] == 0 and o1["after"]
                  and o1["trimFirst"] and o1["fins"][0].endswith("기본 포함 (+0원)") and o1["fins"][1].endswith("기본 포함 (+0원)")
                  and o1["fins"][2].endswith("+120,000원") and o1["detFirst"] == "아트보드 색"
                  and o1["dotR"] <= 6 and "화면 밝기 설정" in o1["note"], json.dumps(o1, ensure_ascii=False))
            pgO.click('#moodSection .fin[data-v="art"]'); time.sleep(0.5)
            o1b = pgO.evaluate("""() => ({ ids: Array.from(document.querySelectorAll('#moodSection .preset')).map(b => b.getAttribute('data-v')),
                det: (document.querySelector('#detailSection .subhead h3') || {}).textContent || '' })""")
            check("E2b options.html 트림 02 투톤 → 추천 조합 투톤 1종 · STEP 02 첫 항목 「상단 아트보드 색」",
                  o1b["ids"] == ["twotone"] and o1b["det"] == "상단 아트보드 색", json.dumps(o1b, ensure_ascii=False))
            pgO.click('#moodSection .fin[data-v="off"]'); time.sleep(0.5)
            pgO.click('#moodSection .preset[data-v="white-oak"]'); time.sleep(0.5)
            o2 = pgO.evaluate("""() => { const s = document.getElementById('previewSvg');
                return { fin: s && s.getAttribute('data-fin'), ab: s && s.getAttribute('data-ab'), sl: s && s.getAttribute('data-sl'), fl: s && s.getAttribute('data-fl'),
                         pressed: document.querySelector('.preset[data-v="white-oak"]').getAttribute('aria-pressed'),
                         amt: (document.getElementById('topAmt') || {}).textContent || '' } }""")
            check("E3 options.html 원탭 추천 조합(화이트 × 내추럴 오크) → 2D 프리뷰 즉시 반영",
                  o2["ab"] == "white" and o2["sl"] == "oak" and o2["fl"] == "oak" and o2["pressed"] == "true", json.dumps(o2, ensure_ascii=False))
            pgO.click('#moodSection [data-act="lt"][data-v="6500"]'); time.sleep(0.4)
            o3 = pgO.evaluate("""() => { const s = document.getElementById('previewSvg');
                return { lt: s && s.getAttribute('data-lt'), pressed: document.querySelector('#moodSection [data-act="lt"][data-v="6500"]').getAttribute('aria-pressed') } }""")
            check("E4 options.html 조명 색감 6500K → 2D 프리뷰 data-lt=6500", o3["lt"] == "6500" and o3["pressed"] == "true", json.dumps(o3))
            pgO.locator("#moodSection").scroll_into_view_if_needed(); time.sleep(0.4)
            pgO.locator("#moodSection").screenshot(path=shot("options-mood-390.png"))
            check("E5 options.html 390 — 가로 넘침 0 · 오류 0", ALLIN.overflow(pgO) == 0 and not recO["console"] and not recO["pageerror"],
                  f"ov={ALLIN.overflow(pgO)} {recO['console'][:2] + recO['pageerror'][:2]}")
            ctxO.close()
        finally:
            browser.close()

    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()

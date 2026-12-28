#!/usr/bin/env python3
"""옵션 선택 고급 리디자인 검수 — options.html · option-admin.html (2026-12-27).

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다. 운영 DB·외부 요청 없음.

  A) 고객 options.html 390×844 (서울 예시구 샘플 · 가명 고객A · `?c=` 코드)
     · 상단 고정 확정 요약(계약금 확인 · 고객명 · 등급 · 가로×세로×높이 · 문 폭 · 금액 · 포함 옵션)
     · 본문 첫 섹션 = '내부 분위기 · 아트보드 색상 조합' (원탭 프리셋 4 · 마감 스타일 3 · 색상 스와치)
     · 실시간 SVG 미리보기 반영 · 라인타공 추가 1면 장수 비례(3장 120,000원) · 레일등 ㄷ자 잠금
     · 메모 칸 기본 닫힘 → 토글 · 하단 고정 바 '이대로 제작 요청!' → 최종 확인 시트 → `?r=` 결과 코드
  B) 결과 화면 360×800 (`?r=`) · 다시 수정하기(`?c=`) · localStorage 선택 보존
  C) 포함 옵션이 계약에 들어간 계약 — 포함 항목은 재선택 카드 없이 완료 칩으로만 표시
  D) 관리자 option-admin.html — `?preset=ep&name=` 요약 카드 뷰(기본 접힘) · 직접 수정 아코디언 ·
     입금 확인 → 고객용 옵션 링크 발급(복사 · 문자 · 미리보기) · 외고 표준(2,195 / 2,207.5) ·
     빠른 시작(예시구 h=1,750 · 문 폭 600 · 알판 1,800 · 문 위 여백 70) · `?r=` 결과 확인 뷰(스와치·아이콘 칩·제작 요청 상태·추가금)
  E) 360×800 · 1440×900 가로 넘침 0 · 터치 44px · 명도 대비 · 콘솔 오류 0 · 하위 호환(`?c=`/`?r=` 디코드)

고객명은 환경변수 BEO_CASE_NAME 으로만 넘깁니다(저장소·기본값에 실명을 남기지 않기 위함 · 기본 '고객A').
검수용 계약 금액은 실제 계약 금액이 아닌 예시값(BEO_SAMPLE_AMT, 기본 3,600,000원)입니다.

사용:
    LD_LIBRARY_PATH=/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
      python3 scripts/verify-options-luxury-ux-20261227.py --shots /workspace/shots/options-luxury-ux-20261227
"""
import argparse
import base64
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import time

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_OPT_UX_TEST_PORT", "8896"))
CASE_NAME = os.environ.get("BEO_CASE_NAME", "고객A")
SAMPLE_AMT = int(os.environ.get("BEO_SAMPLE_AMT", "3600000"))
TEST_PHONE = "010-0000-0000"
TODAY = time.strftime("%Y-%m-%d")
SAMPLE_MEMO = ("서울 예시구 · 실측 1,800/1,818 · 외고 1,750 · 알판 높이 1,800(100mm 단위) · "
           "문 위 여백 70(표준 140) · 천장 위 45mm 한 겹")
SHOTS_DEFAULT = os.path.join(os.path.dirname(ROOT), "shots", "options-luxury-ux-20261227")

PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print(f"PASS  {name}" + (f"  — {detail}" if detail else ""))
    else:
        FAIL.append(name)
        print(f"FAIL  {name}  — {detail}")


def b64u(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def make_contract(**kw):
    """assets/option-select.js encodeContract 와 같은 JSON 규격(v=1, t='c')."""
    c = {
        "v": 1, "t": "c", "id": "20261227-01", "n": CASE_NAME, "g": "single",
        "w": 1300, "d": 2000, "h": 1750, "dw": 600, "amt": SAMPLE_AMT, "dep": 1,
        "dd": "2026-12-27", "m": SAMPLE_MEMO,
        "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
    }
    c.update(kw)
    return b64u(c)


def make_result(contract, sel, at="2026-12-27"):
    """encodeResult 와 같은 JSON 규격(v=1, t='r', s=선택, at=날짜)."""
    o = dict(contract)
    o.pop("t", None)
    o["v"] = 1
    o["t"] = "r"
    o["s"] = sel
    o["at"] = at
    return b64u(o)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


SMALL_TARGETS_JS = """() => {
  const sel = 'button, a[href], summary, select, textarea, input:not([type=hidden]):not([type=checkbox]):not([type=radio])';
  const out = [];
  document.querySelectorAll(sel).forEach(el => {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return;
    if (el.closest('[hidden]')) return;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') return;
    if (r.height < 44 || r.width < 44) out.push({tag: el.tagName, id: el.id, cls: String(el.className || '').slice(0, 36), w: Math.round(r.width), h: Math.round(r.height), tx: (el.innerText || el.value || '').trim().slice(0, 18)});
  });
  return out;
}"""

CONTRAST_JS = """(picks) => {
  function parse(c){ const m = String(c).match(/rgba?\\(([\\d.]+),\\s*([\\d.]+),\\s*([\\d.]+)(?:,\\s*([\\d.]+))?\\)/); return m ? [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]] : null; }
  function lum(rgb){ const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2]); }
  function bgOf(el){
    let n = el;
    while (n && n !== document.documentElement) {
      const cs = getComputedStyle(n);
      const p = parse(cs.backgroundColor);
      if (p && p[3] >= 0.85) return p;
      n = n.parentElement;
    }
    return [255, 255, 255, 1];
  }
  const res = [];
  picks.forEach(sel => {
    const el = document.querySelector(sel);
    if (!el) return;
    const cs = getComputedStyle(el);
    const fg = parse(cs.color);
    if (!fg) return;
    const b = bgOf(el);
    const L1 = lum(fg), L2 = lum(b);
    const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
    res.push({ sel, ratio: Math.round(ratio * 100) / 100 });
  });
  return res;
}"""

CONTRAST_OPTS = ["#topName", "#topSpec", ".hero-sub", ".spec span", ".spec b small", ".incl-lb", ".donechip",
                 ".linkbtn", ".atelier-mood", ".pv-chip", ".preset b", ".preset small", ".fin b", ".fin small",
                 ".fin-pr", ".sw-lb", ".segbtn", ".opt-tx b", ".opt-tx small", ".opt-pr.wait", ".sec-sub",
                 ".sec-note", ".inline-note", "#barCombo", "#barL1", ".bar-l2 b"]
CONTRAST_ADMIN = ["#topName", ".steps .st.on", ".sec-sub", ".seal", ".sum-name", ".sum-id", ".sum-amt b", ".mini span",
                  ".mini b", ".mini b small", ".lbl", ".ichip", ".ichip.idle", ".check", ".msg", ".line span",
                  ".line b", ".btn.ghost", ".res-moodtx small", ".tabs"]


def contrast_fails(pg, picks, min_ratio=4.5):
    rows = pg.evaluate(CONTRAST_JS, picks)
    bad = [r for r in rows if r["ratio"] < min_ratio]
    return rows, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=SHOTS_DEFAULT)
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    os.chdir(ROOT)
    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"
    shot = lambda n: os.path.join(args.shots, n)

    ep_code = make_contract()
    inc_contract = {
        "id": "20261227-02", "n": CASE_NAME, "g": "plus", "w": 2000, "d": 2000, "h": 2195, "dw": 702,
        "amt": 4800000, "dep": 1, "dd": "2026-12-27", "m": "",
        "i": {"win": "800x800", "pr": "in", "fm": 1, "s2": 1, "fv": 0, "li": "rail"},
    }
    inc_code = make_contract(**inc_contract)
    unpaid_code = make_contract(id="20261227-09", dep=0, dd="")

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])

        # =====================================================================
        # A) 고객 options.html — 390×844 · 서울 예시구 샘플 (?c=, 가명 고객A)
        # =====================================================================
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERR: " + str(e)))
        pg.goto(base + "options.html?c=" + ep_code, wait_until="load")
        time.sleep(0.45)

        check("A1 고객 화면 오류 0", not errs, str(errs[:2]))
        check("A2 390 가로 넘침 0", overflow(pg) == 0, str(overflow(pg)))
        top_txt = pg.inner_text("#top")
        check("A3 상단 고정 요약 — 계약금 확인 · 고객명 · 규격 · 금액",
              all(x in top_txt for x in ["계약금 확인 완료", CASE_NAME + " 님", "1,300 × 2,000 × 1,750", "문 폭 600", f"{SAMPLE_AMT:,}원"]),
              top_txt.replace("\n", " / "))
        top_pos = pg.evaluate("getComputedStyle(document.querySelector('#top')).position")
        pg.evaluate("window.scrollTo(0, 900)")
        time.sleep(0.2)
        top_y = pg.evaluate("document.querySelector('#top').getBoundingClientRect().top")
        pg.evaluate("window.scrollTo(0, 0)")
        check("A4 상단 요약바 sticky 고정", top_pos == "sticky" and abs(top_y) <= 1, f"{top_pos} top={top_y}")
        hero_txt = pg.inner_text(".hero")
        check("A5 확정 사양 카드 — 등급·가로×세로·높이·문 폭·금액·포함 옵션",
              all(x in hero_txt for x in ["계약금 입금 확인 완료", "슈퍼싱글", "1,300 × 2,000", "1,750", "600", f"{SAMPLE_AMT:,}원", "계약에 포함된 사양"]),
              hero_txt.replace("\n", " / ")[:160])
        check("A6 포함 옵션 없는 계약 — 안내 칩", "계약에 포함된 별도 옵션 없음" in hero_txt)
        # 본문 첫 섹션 = 내부 분위기
        order = pg.evaluate("""() => {
          const m = document.querySelector('#moodSection'), d = document.querySelector('#detailSection'), r = document.querySelector('#requestSection');
          return { moodFirst: !!(m && d && r) && (m.compareDocumentPosition(d) & Node.DOCUMENT_POSITION_FOLLOWING) > 0 && (m.compareDocumentPosition(r) & Node.DOCUMENT_POSITION_FOLLOWING) > 0,
                   h: m ? m.querySelector('h2').textContent : '' };
        }""")
        check("A7 본문 첫 섹션 = '내부 분위기 · 아트보드 색상 조합'", order["moodFirst"] and "내부 분위기" in order["h"] and "아트보드 색상 조합" in order["h"], order["h"])
        pg.screenshot(path=shot("01_options_390_ep_top.png"))
        pg.screenshot(path=shot("01_options_390_ep_full.png"), full_page=True)

        # 프리셋
        presets = pg.eval_on_selector_all(".preset", "els => els.map(e => e.innerText.replace(/\\n/g,' '))")
        check("A8 원탭 추천 분위기 프리셋 4개", len(presets) == 4 and all(k in " ".join(presets) for k in ["베이직", "투톤 모던", "세로결 프리미엄", "모노 다크"]) and "추천" in " ".join(presets), " | ".join(x[:24] for x in presets))
        before_svg = pg.inner_html("#previewSvg")
        pg.click('[data-act="preset"][data-v="slat"]')
        time.sleep(0.3)
        pv = pg.evaluate("""() => { const s = document.querySelector('#previewSvg'); return {fin:s.dataset.fin, ab:s.dataset.ab, sl:s.dataset.sl, low:s.dataset.low, fl:s.dataset.fl, html:s.outerHTML}; }""")
        check("A9 세로결 프리미엄 원탭 → 선택·미리보기·금액 동시 반영",
              pv["fin"] == "slat" and pv["ab"] == "beige" and pv["sl"] == "oak"
              and "협의 중 1건" in pg.inner_text("#barL1") and f"{SAMPLE_AMT:,}원" in pg.inner_text("#barL2"),
              f'{pv["fin"]}/{pv["ab"]}/{pv["sl"]} · {pg.inner_text("#barL1")} · {pg.inner_text("#barL2")}')
        check("A10 미리보기 SVG 즉시 변경(세로결 패턴 #8C6E44 · #CBB594)", before_svg != pv["html"] and "#8C6E44" in pv["html"] and "#CBB594" in pv["html"])
        check("A11 프리셋 선택 표시(aria-pressed)", pg.get_attribute('[data-act="preset"][data-v="slat"]', "aria-pressed") == "true")
        check("A12 세로결 프리미엄 하단 색은 시공 4색(001·002·004·007)",
              pg.locator('.swgrid.sl .swbtn').count() == 4 and pg.locator('.swgrid.sl .swbtn[data-v="white"]').count() == 0 and pg.locator('.swgrid.sl .swbtn[data-v="oak"]').count() == 1,
              str(pg.eval_on_selector_all('.swgrid.sl .swbtn', 'els => els.map(e => e.getAttribute("data-v"))')))
        pg.evaluate("document.querySelector('#moodSection').scrollIntoView(); window.scrollBy(0,-70)")
        time.sleep(0.25)
        pg.screenshot(path=shot("02_options_390_ep_mood_preset.png"))
        pg.evaluate("document.querySelector('.atelier').scrollIntoView(); window.scrollBy(0,-70)")
        time.sleep(0.25)
        pg.screenshot(path=shot("03_options_390_preview_slat.png"))

        # 아트보드 색상 스와치
        pg.click('[data-act="ab"][data-v="gray_d"]')
        time.sleep(0.25)
        pv2 = pg.evaluate("""() => { const s = document.querySelector('#previewSvg'); return {ab:s.dataset.ab, html:s.outerHTML}; }""")
        check("A13 아트보드 스와치(진그레이) → 미리보기 반영(#6E6D6B)", pv2["ab"] == "gray_d" and "#6E6D6B" in pv2["html"])
        check("A14 아트보드 색 6종 스와치", pg.locator('.swgrid.ab .swbtn').count() == 6)
        pg.click('[data-act="fin"][data-v="off"]')
        time.sleep(0.25)
        check("A15 기본 1단 — 라인타공 색 8종 스와치", pg.locator('.swgrid.sl .swbtn').count() == 8)

        # 마감 스타일 3종 · 2단 투톤
        check("A16 마감 스타일 카드 3종(아이콘 SVG 포함)", pg.locator(".fin").count() == 3 and pg.locator(".fin .fin-ic svg").count() == 3)
        pg.click('[data-act="fin"][data-v="art"]')
        time.sleep(0.25)
        check("A17 2단 투톤 전환 — 라인타공 추가 1면 숨김", pg.locator('[data-act="s2"]').count() == 0)
        pg.click('[data-act="low"][data-v="black"]')
        time.sleep(0.2)
        pv3 = pg.evaluate("""() => { const s = document.querySelector('#previewSvg'); return {fin:s.dataset.fin, low:s.dataset.low, html:s.outerHTML}; }""")
        check("A18 2단 투톤 하단 스와치(블랙) → 미리보기 반영(#26292C)", pv3["fin"] == "art" and pv3["low"] == "black" and "#26292C" in pv3["html"])

        # 기본 1단 복귀 + 라인타공 추가 1면 장수 비례
        pg.click('[data-act="fin"][data-v="off"]')
        time.sleep(0.25)
        pg.click('[data-act="ab"][data-v="beige"]')
        time.sleep(0.2)
        s2_txt = pg.inner_text('[data-act="s2"]')
        check("A19 라인타공 추가 1면 — 장수 비례 문구(좌측 벽 3장 × 40,000원 · 면 폭 1,780mm)", "3장 × 40,000원" in s2_txt and "1,780mm" in s2_txt, s2_txt.replace("\n", " "))
        pg.click('[data-act="s2"]')
        time.sleep(0.25)
        check("A20 추가 1면 선택 → +120,000원 · 최종 합계 반영",
              "+120,000원" in pg.inner_text("#barL1").replace(" ", "") and f"{SAMPLE_AMT + 120000:,}원" in pg.inner_text("#barL2"),
              pg.inner_text("#barL1") + " / " + pg.inner_text("#barL2"))
        check("A21 추가 라인타공 면 선택 칩 표시(기본 1면과 다른 벽은 비활성)", pg.locator('[data-act="sf2"]').count() == 3 and pg.locator('[data-act="sf2"][data-v="back"]').is_disabled())
        pg.click('[data-act="s2"]')
        time.sleep(0.2)
        # 추가 1면 끄기
        if pg.get_attribute('[data-act="s2"]', "aria-pressed") == "true":
            pg.click('[data-act="s2"]')
            time.sleep(0.2)
        check("A22 추가 1면 해제 → +0원", "+0원" in pg.inner_text("#barL1").replace(" ", ""), pg.inner_text("#barL1"))

        # 세부 선택 — 시창 · 프로젝트창 · 조명 · 바닥 · 색온도 · 추가 옵션
        pg.click('[data-act="win"][data-v="800x800"]')
        time.sleep(0.2)
        pg.click('[data-act="wp"][data-v="left"]')
        time.sleep(0.15)
        pg.click('[data-act="pr"][data-v="in600"]')
        time.sleep(0.15)
        pg.click('[data-act="fl"][data-v="pine"]')
        time.sleep(0.15)
        pg.click('[data-act="lt"][data-v="6500"]')
        time.sleep(0.15)
        pg.click('[data-act="li"][data-v="rail"]')
        time.sleep(0.15)
        check("A23 짧은 면 2,000mm 미만 → 레일등 ㄷ자 선택 불가(잠금 카드)", pg.locator('[data-act="li"][data-v="rail_u"]').count() == 0 and "선택 불가" in pg.inner_text("#detailSection"))
        check("A24 시창 + 프로젝트창 + 선택 반영 → +510,000원",
              "+510,000원" in pg.inner_text("#barL1").replace(" ", "") and f"{SAMPLE_AMT + 510000:,}원" in pg.inner_text("#barL2"),
              pg.inner_text("#barL1") + " / " + pg.inner_text("#barL2"))
        pv4 = pg.evaluate("""() => { const s = document.querySelector('#previewSvg'); return {win:s.dataset.win, pr:s.dataset.pr, fl:s.dataset.fl, lt:s.dataset.lt, html:s.outerHTML}; }""")
        check("A25 미리보기 — 시창(800×800) · 프로젝트창(600×600) · 화이트 파인 · 6500K 반영",
              pv4["win"] == "800x800" and pv4["pr"] == "in600" and pv4["fl"] == "pine" and pv4["lt"] == "6500"
              and "#E4DDD0" in pv4["html"] and "#BCD7FF" in pv4["html"])
        pg.click('[data-act="fm"]')
        time.sleep(0.2)
        check("A26 방염 아트보드(협의 중) 토글 → 협의 중 1건", "협의 중 1건" in pg.inner_text("#barL1"), pg.inner_text("#barL1"))

        # 메모 칸 기본 닫힘 토글
        check("A27 메모 칸 기본 닫힘", pg.locator("#memoWrap").is_hidden() and pg.get_attribute('[data-act="memoToggle"]', "aria-expanded") == "false")
        pg.click('[data-act="memoToggle"]')
        time.sleep(0.2)
        check("A28 '추가 요청이 있을 때만 열기' 토글 → 메모 칸 열림", pg.locator("#memoWrap").is_visible())
        pg.fill("#rq", "선반 하나 요청")
        time.sleep(0.15)
        pg.click('[data-act="cq"][data-v="door"]')
        time.sleep(0.2)
        check("A29 상담 요청(방음도어) 토글 + 메모 유지", pg.locator("#rq").input_value() == "선반 하나 요청" and pg.get_attribute('[data-act="cq"][data-v="door"]', "aria-pressed") == "true")

        # 2단 투톤으로 최종 선택(결과 링크 검증용)
        pg.click('[data-act="fin"][data-v="art"]')
        time.sleep(0.2)
        pg.click('[data-act="low"][data-v="black"]')
        time.sleep(0.2)
        check("A30 최종: 추가금 +510,000원 · 협의 중 2건 · 최종 4,110,000원",
              "+510,000원" in pg.inner_text("#barL1").replace(" ", "") and "협의 중 2건" in pg.inner_text("#barL1") and f"{SAMPLE_AMT + 510000:,}원" in pg.inner_text("#barL2"),
              pg.inner_text("#barL1") + " / " + pg.inner_text("#barL2"))
        check("A31 하단 바 — 선택 조합 요약 + 고정 액션 바",
              "투톤 모던" in pg.inner_text("#barCombo") and pg.evaluate("getComputedStyle(document.querySelector('#bar')).position") == "fixed",
              pg.inner_text("#barCombo"))
        check("A32 메인 버튼 '이대로 제작 요청!'", pg.inner_text("#btnDone").strip() == "이대로 제작 요청!")
        pg.evaluate("document.querySelector('#requestSection').scrollIntoView(); window.scrollBy(0,-70)")
        time.sleep(0.2)
        pg.screenshot(path=shot("04_options_390_detail_request.png"))

        sm = pg.evaluate(SMALL_TARGETS_JS)
        check("A33 390 터치 영역 44px 미만 0개", len(sm) == 0, json.dumps(sm[:5], ensure_ascii=False))
        crows, cbad = contrast_fails(pg, CONTRAST_OPTS)
        check("A34 390 명도 대비 4.5:1 이상", len(cbad) == 0, json.dumps(cbad[:5], ensure_ascii=False))

        # 최종 확인 시트
        pg.click("#btnDone")
        time.sleep(0.35)
        sheet_txt = pg.inner_text("#sheetIn")
        check("A35 '이대로 제작 요청!' → 최종 확인 시트", pg.is_visible("#sheet") and "이대로 제작 요청할까요?" in sheet_txt)
        check("A36 시트 — 선택 요약 · 금액 · 협의 중 표시",
              all(x in sheet_txt for x in ["2단 투톤 아트보드 (상단 연베이지 · 하단 블랙)", "시창 800×800 · 좌측 벽", "천장 프로젝트창 600×600",
                                            "방음도어 추가 1짝", "선반 하나 요청", f"{SAMPLE_AMT + 510000:,}원", "금액 협의 중"]),
              sheet_txt[-120:].replace("\n", " / "))
        result_url = pg.input_value("#sheetUrl")
        check("A37 결과 링크 ?r= 생성", "options.html?r=" in result_url and len(result_url) < 900, f"길이 {len(result_url)}")
        pg.screenshot(path=shot("05_options_390_sheet.png"))
        dec = pg.evaluate("""(url) => { const c = BEOOption.decode(new URLSearchParams(new URL(url).search).get('r')); return {kind:c.kind, at:c.at, c:c.contract, sel:c.sel, cal:BEOOption.compute(c.contract, c.sel)}; }""", result_url)
        check("A38 ?r= 코드 하위 호환(규격·선택·합계 일치)",
              dec["kind"] == "result" and dec["c"]["n"] == CASE_NAME and dec["c"]["w"] == 1300 and dec["c"]["d"] == 2000 and dec["c"]["h"] == 1750
              and dec["c"]["dw"] == 600 and dec["c"]["amt"] == SAMPLE_AMT and dec["sel"]["fin"] == "art" and dec["sel"]["low"] == "black"
              and dec["sel"]["win"] == "800x800" and dec["sel"]["wp"] == "left" and dec["sel"]["pr"] == "in600" and dec["sel"]["fl"] == "pine"
              and dec["sel"]["li"] == "rail" and dec["sel"]["lt"] == "6500" and dec["sel"]["fm"] == 1 and dec["sel"]["cq"] == ["door"]
              and dec["sel"]["rq"] == "선반 하나 요청" and dec["cal"]["add"] == 510000 and dec["cal"]["total"] == SAMPLE_AMT + 510000,
              json.dumps({k: dec["cal"][k] for k in ("add", "total")}))
        seldump = pg.evaluate("""(id) => { try { return JSON.parse(localStorage.getItem('beo-opt-sel-v1:' + id) || 'null'); } catch(e){ return null; } }""", "20261227-01")
        check("A39 선택값 localStorage 저장(키 beo-opt-sel-v1:<계약번호>)", bool(seldump and seldump.get("sel", {}).get("fin") == "art"))

        # =====================================================================
        # B) 결과 화면 360×800 (?r=) · 다시 수정하기(?c=)
        # =====================================================================
        ctx3 = browser.new_context(viewport={"width": 360, "height": 800}, device_scale_factor=2)
        pg3 = ctx3.new_page()
        e3 = []
        pg3.on("console", lambda m: e3.append(m.text) if m.type == "error" else None)
        pg3.on("pageerror", lambda e: e3.append("PAGEERR: " + str(e)))
        pg3.goto(result_url, wait_until="load")
        time.sleep(0.4)
        rtxt = pg3.inner_text("main")
        check("B1 결과 화면 360 오류 0", not e3, str(e3[:2]))
        check("B2 결과 360 가로 넘침 0", overflow(pg3) == 0, str(overflow(pg3)))
        check("B3 결과 화면 요약(고르신 옵션표 · 선택값 · 금액)",
              all(x in rtxt for x in [CASE_NAME, "고르신 옵션표", "2단 투톤 아트보드 (상단 연베이지 · 하단 블랙)", "시창 800×800 · 좌측 벽",
                                       "천장 프로젝트창 600×600", "화이트 파인", "방염 아트보드", "방음도어 추가 1짝", "선반 하나 요청", f"{SAMPLE_AMT + 510000:,}원"]),
              rtxt[:120].replace("\n", " / "))
        check("B4 결과 화면 버튼 4종", pg3.locator('[data-act="copyResult"]').count() == 1 and pg3.locator('[data-act="editAgain"]').count() == 1
              and "3D로 내 부스 보기" in rtxt and "문자로 베오방음에 보내기" in rtxt)
        links = pg3.evaluate("""() => { const c = BEOOption.decode(new URLSearchParams(location.search).get('r'));
          return {sim: BEOOption.simUrl(c.contract, c.sel), bp: BEOOption.blueprintUrl(c.contract, c.sel, true), memo: BEOOption.finalMemoText(c.contract, c.sel, 'https://beosoundproof.com/'), w: BEOOption.bpWarnings(c.contract, c.sel)}; }""")
        check("B5 도면 링크 파라미터(1300×2000×1750 · 시창 800×800 좌측 · 프로젝트 600 · 문 폭 dw=600)",
              all(x in links["bp"] for x in ["w=1300", "d=2000", "h=1750", "gr=single", "pj=in600", "ws=800x800", "wn=left", "lt=6500", "lf=back", "lm=rail", "dw=600"]), links["bp"])
        check("B6 3D 링크 ?s= &h=1750 연결 유지", "configurator-beta.html?s=" in links["sim"] and "&h=1750" in links["sim"], links["sim"][-42:])
        check("B7 최종 메모(금액·상담·도면/3D)", all(x in links["memo"] for x in ["최종 금액", f"{SAMPLE_AMT + 510000:,}원", "상담 요청: 방음도어", "[도면]", "[3D]"]))
        pg3.screenshot(path=shot("06_options_360_result.png"))
        pg3.screenshot(path=shot("06_options_360_result_full.png"), full_page=True)
        sm3 = pg3.evaluate(SMALL_TARGETS_JS)
        check("B8 결과 360 터치 영역 44px 미만 0개", len(sm3) == 0, json.dumps(sm3[:4], ensure_ascii=False))

        pg3.click('[data-act="editAgain"]')
        time.sleep(0.35)
        check("B9 '선택 다시 수정하기' → ?c= 편집 화면 + 선택 유지",
              "options.html?c=" in pg3.url and pg3.get_attribute("#previewSvg", "data-fin") == "art" and "+510,000원" in pg3.inner_text("#barL1").replace(" ", ""),
              pg3.url[:60] + " | " + pg3.inner_text("#barL1"))

        # 결제 전(입금 확인 전) · 잘못된 링크 상태
        pg4 = ctx3.new_page()
        e4 = []
        pg4.on("pageerror", lambda e: e4.append("PAGEERR: " + str(e)))
        pg4.goto(base + "options.html?c=" + unpaid_code, wait_until="load")
        time.sleep(0.3)
        check("B10 입금 확인 전 링크 → 안내 화면 · 하단 바 숨김", "아직 입금 확인 전입니다" in pg4.inner_text("main") and pg4.locator("#bar").is_hidden())
        pg4.goto(base + "options.html", wait_until="load")
        time.sleep(0.25)
        check("B11 잘못된 링크 → 안내 화면(오류 0)", "링크를 확인해 주세요" in pg4.inner_text("main") and not e4, str(e4[:2]))
        pg4.close()

        # =====================================================================
        # C) 계약에 포함된 옵션이 있는 계약 — 완료 칩으로만 표시
        # =====================================================================
        ctx2b = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg2b = ctx2b.new_page()
        e2b = []
        pg2b.on("pageerror", lambda e: e2b.append("PAGEERR: " + str(e)))
        pg2b.goto(base + "options.html?c=" + inc_code, wait_until="load")
        time.sleep(0.4)
        hero_inc = pg2b.inner_text(".hero")
        check("C1 포함 옵션 5종이 확정 사양 카드에 완료 칩으로",
              all(x in hero_inc for x in ["시창 800×800", "천장 프로젝트창 1,200×600", "방염 아트보드", "라인타공 추가 1면", "레일등"]),
              hero_inc.replace("\n", " / ")[:170])
        check("C2 포함된 시창·프로젝트창·조명·방염은 본문에서 재선택 카드 없음(완료 칩만)",
              pg2b.locator('[data-act="win"]').count() == 0 and pg2b.locator('[data-act="pr"]').count() == 0
              and pg2b.locator('[data-act="li"]').count() == 0 and pg2b.locator('[data-act="fm"]').count() == 0
              and pg2b.locator('[data-act="s2"]').count() == 0)
        check("C3 남은 선택(시창 위치 · 추가 라인타공 면 · 마루 · 색온도)은 그대로 가능",
              pg2b.locator('[data-act="wp"]').count() == 3 and pg2b.locator('[data-act="sf2"]').count() == 3
              and pg2b.locator('[data-act="fl"]').count() == 2 and pg2b.locator('[data-act="lt"]').count() == 2)
        check("C4 포함 계약 오류 0 · 390 넘침 0", not e2b and overflow(pg2b) == 0, str(e2b[:2]))
        pg2b.click('[data-act="preset"][data-v="twotone"]')
        time.sleep(0.25)
        check("C5 포함 계약에서도 원탭 프리셋 동작", pg2b.get_attribute("#previewSvg", "data-fin") == "art" and "협의 중 1건" in pg2b.inner_text("#barL1"), pg2b.inner_text("#barL1"))
        pg2b.evaluate("document.querySelector('#detailSection').scrollIntoView(); window.scrollBy(0,-70)")
        time.sleep(0.2)
        pg2b.screenshot(path=shot("07_options_390_included_detail.png"))
        ctx2b.close()

        # =====================================================================
        # D) 관리자 option-admin.html — 390
        # =====================================================================
        ctxa = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pa = ctxa.new_page()
        ea = []
        pa.on("console", lambda m: ea.append(m.text) if m.type == "error" else None)
        pa.on("pageerror", lambda e: ea.append("PAGEERR: " + str(e)))
        pa.goto(base + "option-admin.html?preset=ep&name=" + CASE_NAME, wait_until="load")
        time.sleep(0.5)
        sum_txt = pa.inner_text("#sumCard")
        check("D1 `?preset=ep&name=` 진입 → 요약 카드 뷰(계약 정보 10칸 기본 접힘)",
              pa.evaluate("document.querySelector('#editFold').open") is False
              and all(x in sum_txt for x in [CASE_NAME, "슈퍼싱글", "1,300 × 2,000", "1,750", "600", "계약 20261227-01", "금액 미입력"]),
              sum_txt.replace("\n", " / ")[:150])
        check("D2 빠른 시작 프리셋·서울 예시구(외고 1,750 · 문 폭 600 · 알판 1,800 · 문 위 여백 70)",
              pa.input_value("#fW") == "1300" and pa.input_value("#fD") == "2000" and pa.input_value("#fH") == "1750"
              and pa.input_value("#fDw") == "600" and "여백 70" in pa.input_value("#fMemo") and "1,800" in pa.input_value("#fMemo"))
        check("D3 입금 확인 전 링크 잠금", pa.is_disabled("#btnMakeLink"))
        check("D4 관리자 390 오류 0 · 넘침 0", not ea and overflow(pa) == 0, str(ea[:2]))
        sma = pa.evaluate(SMALL_TARGETS_JS)
        check("D5 관리자 390 터치 영역 44px 미만 0개", len(sma) == 0, json.dumps(sma[:4], ensure_ascii=False))
        time.sleep(2.2)   # 프리셋 토스트 사라진 뒤 캡처
        pa.screenshot(path=shot("08_admin_390_ep_summary.png"))

        # 직접 수정 아코디언 열기 → 외고 표준 힌트
        pa.click("#editFold summary")
        time.sleep(0.25)
        check("D6 '직접 수정 / 새 계약 입력' 아코디언 열림", pa.evaluate("document.querySelector('#editFold').open") is True)
        h_intro = pa.inner_text("#hHint")
        check("D7 외고 표준 힌트 — 2,195(슈퍼싱글·플러스) / 2,207.5(더블) · 옛 '표준 2,280' 제거",
              "2,195" in h_intro and "2,207.5" in h_intro and "표준 2,280" not in h_intro, h_intro.strip())

        pa.fill("#fPhone", TEST_PHONE)
        pa.fill("#fAmt", str(SAMPLE_AMT))
        time.sleep(0.1)
        check("D8 금액만 입력 시 아직 잠금(입금 확인 전)", pa.is_disabled("#btnMakeLink"))
        pa.check("#fDep")
        time.sleep(0.2)
        check("D9 입금 확인 체크 → 링크 버튼 활성 · 확인일 자동", (not pa.is_disabled("#btnMakeLink")) and bool(pa.input_value("#fDd")), pa.input_value("#fDd"))
        pa.click("#btnMakeLink")
        time.sleep(0.3)
        link = pa.input_value("#linkInput")
        check("D10 고객 옵션 링크 생성(?c=)", "options.html?c=" in link and len(link) < 700, f"길이 {len(link)}")
        check("D11 링크 발급 후 — 복사 · 문자 열기 · 미리보기 3버튼 원탭",
              pa.is_visible("#linkOut") and pa.is_visible("#btnCopyLink") and pa.is_visible("#btnSms") and pa.is_visible("#btnOpenLink")
              and pa.get_attribute("#btnCopyLink", "aria-label") == "고객용 옵션 링크 복사"
              and pa.get_attribute("#btnSms", "href").startswith("sms:01000000000?&body="), pa.get_attribute("#btnSms", "href")[:34])
        check("D12 링크에 연락처 없음 · 계약값 일치",
              TEST_PHONE.replace("-", "") not in link and "0000" not in link)
        dec_link = pa.evaluate("""(u) => { const c = BEOOption.decode(new URLSearchParams(new URL(u).search).get('c')); return {kind:c.kind, c:c.contract, hasPhone: JSON.stringify(c).indexOf('010') >= 0}; }""", link)
        c0 = dec_link["c"]
        check("D13 ?c= 디코드 — 고객명·규격·금액·입금 확인",
              dec_link["kind"] == "contract" and c0["n"] == CASE_NAME and c0["w"] == 1300 and c0["d"] == 2000 and c0["h"] == 1750
              and c0["dw"] == 600 and c0["amt"] == SAMPLE_AMT and c0["dep"] == 1 and not dec_link["hasPhone"],
              json.dumps({k: c0[k] for k in ("n", "w", "d", "h", "dw", "amt", "dep")}, ensure_ascii=False))
        check("D14 링크에 담기지 않은 연락처는 로컬 문자 링크에만", "01000000000" in pa.get_attribute("#btnSms", "href") and "0000" not in link)
        warn_txt = pa.inner_text("#bpWarn")
        check("D15 도면 경고(1750 · 3D 최소 규격) · 문 폭 경고 제거(도면 링크 dw= 로 전달 · #52414)",
              all(x in warn_txt for x in ["1750", "최소 규격"]) and "문 폭" not in warn_txt, warn_txt.replace("\n", " / ")[:120])
        check("D16 입금 후 상단 태그 · 요약 카드 갱신",
              pa.inner_text("#depTag").strip() == "입금 확인" and "계약금 확인 완료" in pa.inner_text("#sumCard") and f"{SAMPLE_AMT:,}원" in pa.inner_text("#sumCard"))

        # 아코디언 접고 요약 + 링크 발급 뷰 캡처
        pa.click("#editFold summary")
        time.sleep(0.25)
        check("D17 아코디언 다시 접힘 → 요약 뷰", pa.evaluate("document.querySelector('#editFold').open") is False)
        pa.evaluate("window.scrollTo(0, 0)")
        time.sleep(2.4)   # 링크 생성 토스트 사라진 뒤 캡처
        pa.screenshot(path=shot("09_admin_390_summary_link.png"))
        pa.screenshot(path=shot("09_admin_390_summary_link_full.png"), full_page=True)
        crows_a, cbad_a = contrast_fails(pa, CONTRAST_ADMIN)
        check("D18 관리자 390 명도 대비 4.5:1 이상", len(cbad_a) == 0, json.dumps(cbad_a[:5], ensure_ascii=False))
        check("D19 최근 계약에 방금 발급한 계약 저장", CASE_NAME in pa.inner_text("#recs") and "링크 발급" in pa.inner_text("#recs"))

        # 고객 링크 실제 열기(360) — 발급 링크 회귀 확인
        ctxg = browser.new_context(viewport={"width": 360, "height": 800}, device_scale_factor=2)
        pgg = ctxg.new_page()
        egg = []
        pgg.on("pageerror", lambda e: egg.append("PAGEERR: " + str(e)))
        pgg.goto(link, wait_until="load")
        time.sleep(0.4)
        check("D20 발급 링크 실제 열기(360) — 확정 요약 · 넘침 0 · 오류 0",
              not egg and overflow(pgg) == 0 and CASE_NAME + " 님" in pgg.inner_text("#top") and f"{SAMPLE_AMT:,}원" in pgg.inner_text("#topAmt"),
              pgg.inner_text("#topSpec"))
        pgg.screenshot(path=shot("10_options_360_ep_top.png"))
        pgg.screenshot(path=shot("10_options_360_ep_full.png"), full_page=True)
        ctxg.close()

        # 프리셋 높이 기준 — 슈퍼싱글/플러스 2,195 · 더블 2,207.5(정규화 반올림 2,208)
        pa.click("#editFold summary")
        time.sleep(0.2)
        pa.click('[data-preset="ss2000"]')
        time.sleep(0.25)
        ss_h = pa.input_value("#fH")
        ss_hint = pa.inner_text("#hHint")
        pa.click('[data-preset="db"]')
        time.sleep(0.25)
        db_h = pa.input_value("#fH")
        db_amt = pa.input_value("#fAmt")
        db_hint = pa.inner_text("#hHint")
        check("D21 프리셋 외고 — 슈퍼싱글 2,195 · 더블 2,207.5(표시 반올림 2,208) · 금액 초기화",
              ss_h == "2195" and "2,195" in ss_hint and db_h == "2208" and "2,207.5" in db_hint and db_amt == "",
              f"ss={ss_h} / db={db_h} / {db_hint.strip()}")
        pa.click('[data-preset="ep"]')
        time.sleep(0.25)
        check("D22 서울 예시구 프리셋 재선택 — h 1,750 · 문 폭 600 유지", pa.input_value("#fH") == "1750" and pa.input_value("#fDw") == "600")

        # =====================================================================
        # E) 관리자 ?r= 결과 확인 뷰
        # =====================================================================
        r_contract = {
            "id": "20261227-03", "n": CASE_NAME, "g": "single", "w": 1300, "d": 2000, "h": 1750, "dw": 600,
            "amt": SAMPLE_AMT, "dep": 1, "dd": "2026-12-27", "m": "",
            "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
        }
        r_sel = {"fin": "art", "ab": "beige", "low": "black", "sl": "maple", "sf": "back", "s2": 0, "sf2": "",
                 "win": "800x800", "wp": "left", "pr": "in600", "fl": "pine", "li": "cob4000", "lt": "6500",
                 "fm": 1, "fv": 0, "cq": ["door"], "rq": "선반 하나 요청"}
        r_code = make_result(dict(r_contract, v=1), r_sel, at="2026-12-27")
        epa = ctxa.new_page()
        eea = []
        epa.on("console", lambda m: eea.append(m.text) if m.type == "error" else None)
        epa.on("pageerror", lambda e: eea.append("PAGEERR: " + str(e)))
        epa.goto(base + "option-admin.html?r=" + r_code, wait_until="load")
        time.sleep(0.55)
        rp = epa.inner_text("#resultPanel")
        check("E1 `?r=` 진입 → 결과 자동 불러오기", "고객 선택을 불러왔습니다." in epa.inner_text("#importMsg") and not eea, str(eea[:2]))
        check("E2 결과 카드 — 고객명 · 제작 요청 상태 · 추가금",
              all(x in rp for x in [CASE_NAME + " 님 선택", "제작 요청 완료", "2026-12-27", "+510,000원", f"{SAMPLE_AMT + 510000:,}원"]),
              rp.replace("\n", " / ")[:150])
        check("E3 결과 카드 — 아트보드 색상 스와치 2개 + 아이콘 칩(시창·프로젝트·조명·마루·방염·요청)",
              epa.locator(".res-card .dot-big").count() == 2 and epa.locator(".res-chips .ichip").count() >= 7
              and epa.locator(".res-chips .ichip.req").count() >= 2
              and all(x in rp for x in ["2단 투톤 아트보드", "시창 800×800 · 좌측", "600×600", "화이트 파인", "방염 아트보드", "방음도어 추가 1짝 요청"]),
              f'dots={epa.locator(".res-card .dot-big").count()} chips={epa.locator(".res-chips .ichip").count()}')
        check("E4 결과 카드 — 금액 재계산 · 메모 버튼",
              "+280,000원" in rp and "+230,000원" in rp and "금액 협의 중" in rp and epa.locator("#btnFinalMemo").count() == 1 and epa.locator("#btnResBp").count() == 1 and epa.locator("#btnResSim").count() == 1)
        check("E5 결과 진입 시 편집 폼은 접힘", epa.evaluate("document.querySelector('#editFold').open") is False)
        check("E6 결과 뷰 390 넘침 0", overflow(epa) == 0)
        epa.evaluate("document.querySelector('#resultPanel').scrollIntoView(); window.scrollBy(0,-70)")
        time.sleep(2.4)   # 불러오기 토스트 사라진 뒤 캡처
        epa.screenshot(path=shot("11_admin_390_result.png"))
        epa.screenshot(path=shot("11_admin_390_result_full.png"), full_page=True)
        epa.close()

        # =====================================================================
        # F) 1440×900 데스크톱 — 가로 넘침 0 · 2단 레이아웃
        # =====================================================================
        ctx6 = browser.new_context(viewport={"width": 1440, "height": 900})
        pg6 = ctx6.new_page()
        e6 = []
        pg6.on("pageerror", lambda e: e6.append("PAGEERR: " + str(e)))
        pg6.goto(base + "options.html?c=" + ep_code, wait_until="load")
        time.sleep(0.45)
        check("F1 옵션 1440 넘침 0 · 2단 레이아웃(좌 미리보기 · 우 선택)", overflow(pg6) == 0 and pg6.evaluate("getComputedStyle(document.querySelector('.layout')).gridTemplateColumns.split(' ').length") == 2)
        pg6.click('[data-act="preset"][data-v="slat"]')
        time.sleep(0.3)
        pg6.screenshot(path=shot("12_options_1440_top.png"))
        pg6.screenshot(path=shot("12_options_1440_full.png"), full_page=True)
        pg6.goto(result_url, wait_until="load")
        time.sleep(0.35)
        check("F2 결과 1440 넘침 0", overflow(pg6) == 0)
        pg6.screenshot(path=shot("13_options_1440_result.png"))
        pg6.goto(base + "option-admin.html?preset=ep&name=" + CASE_NAME, wait_until="load")
        time.sleep(0.4)
        check("F3 관리자 1440 넘침 0", overflow(pg6) == 0)
        time.sleep(2.0)
        pg6.screenshot(path=shot("14_admin_1440_top.png"))
        pg6.goto(base + "option-admin.html?r=" + r_code, wait_until="load")
        time.sleep(0.4)
        check("F4 관리자 결과 1440 넘침 0", overflow(pg6) == 0)
        pg6.evaluate("document.querySelector('#resultPanel').scrollIntoView(); window.scrollBy(0,-70)")
        time.sleep(2.4)
        pg6.screenshot(path=shot("15_admin_1440_result.png"))
        check("F5 1440 오류 0", not e6, str(e6[:2]))

        # =====================================================================
        # G) 하위 호환 — 예전과 같은 ?c= / ?r= 코드 형식 그대로 디코드
        # =====================================================================
        compat = pg6.evaluate("""(args) => {
          const c = BEOOption.decode(args.c), r = BEOOption.decode(args.r);
          return { cKind: c && c.kind, cName: c && c.contract.n, cH: c && c.contract.h, cDep: c && c.contract.dep, cIncl: c && BEOOption.contractIncludedText(c.contract),
                   rKind: r && r.kind, rFin: r && r.sel.fin, rCq: r && r.sel.cq, rAt: r && r.at,
                   rt: (() => { const e = BEOOption.encodeContract(c.contract); const d = BEOOption.decode(e); return d && d.contract && d.contract.w === c.contract.w && d.contract.n === c.contract.n && d.contract.h === c.contract.h; })() };
        }""", {"c": inc_code, "r": r_code})
        check("G1 기존 ?c=/?r= 코드 규격 100% 호환(디코드 · 재인코드 왕복)",
              compat["cKind"] == "contract" and compat["cName"] == CASE_NAME and compat["cH"] == 2195 and compat["cDep"] == 1
              and len(compat["cIncl"]) == 5 and compat["rKind"] == "result" and compat["rFin"] == "art" and compat["rCq"] == ["door"] and compat["rAt"] == "2026-12-27" and compat["rt"],
              json.dumps(compat, ensure_ascii=False)[:200])
        check("G2 공용 모듈 assets/option-select.js 무수정(같은 해시·같은 버전)", pg6.evaluate("document.querySelector('script[src*=\"option-select.js\"]').getAttribute('src')") == "assets/option-select.js?v=20261227a")

        browser.close()
    srv.shutdown()

    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
        sys.exit(1)


if __name__ == "__main__":
    main()

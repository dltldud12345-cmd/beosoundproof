#!/usr/bin/env python3
"""고객 옵션 선택 · 계약/도면 링크 시스템 검수 (2026-12-27).

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다.

  A) 관리자 390px — 은평 다락방 프리셋(1,300×2,000×1,750 · 문 600) · 입금 확인 전 링크 잠금
     → 계약 금액 입력 → 입금 확인 체크 → 링크 생성 · 링크에 연락처가 없는지
  B) 고객 390px — 옵션 선택마다 합계 실시간 증가 · 레일등 ㄷ자 잠금(짧은 변 2,000 미만) ·
     라인타공 추가 1면 장수 비례(1,780mm → 3장 120,000원) · 확인 시트 → 결과 링크
  C) 결과 360px — 고른 옵션표·금액·3D/도면 링크 · 가로 넘침 0
  D) 관리자 — 결과 링크 불러오기 · 금액 재계산 일치 · 메모 · 경고
  E) 표준 2,000×2,000 — 레일등 ㄷ자(+100,000) · 추가 1면 · 3D 공유 코드 값 대조
  F) 3D 베타 &h=1750 높이 미리보기 — 비율 축소 · 칩 표시 · 최소 규격 보정 경고 확인

고객명은 환경변수 BEO_CASE_NAME 으로만 넘깁니다(저장소·캡처에 개인정보를 남기지 않기 위함).
검수용 계약 금액은 실제 계약 금액이 아닌 예시값(BEO_SAMPLE_AMT, 기본 3,600,000원)입니다.

사용:
    LD_LIBRARY_PATH=/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
      BEO_CASE_NAME=테스트고객 python3 scripts/verify-option-select-20261227.py --shots /workspace/shots/option-select-20261227
"""
import argparse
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
PORT = int(os.environ.get("BEO_OPT_TEST_PORT", "8895"))
CASE_NAME = os.environ.get("BEO_CASE_NAME", "테스트고객")
SAMPLE_AMT = int(os.environ.get("BEO_SAMPLE_AMT", "3600000"))
TEST_PHONE = "010-0000-0000"
SHOTS_DEFAULT = os.path.join(os.path.dirname(ROOT), "shots", "option-select-20261227")

PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print(f"PASS  {name}" + (f"  — {detail}" if detail else ""))
    else:
        FAIL.append(name)
        print(f"FAIL  {name}  — {detail}")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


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

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        ctx = browser.new_context(viewport={"width": 390, "height": 844})
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERR: " + str(e)))

        # ---------- A) 관리자 390 ----------
        pg.goto(base + "option-admin.html?preset=ep&name=" + CASE_NAME, wait_until="load")
        time.sleep(0.4)
        check("A1 프리셋 고객명", pg.input_value("#fName") == CASE_NAME, pg.input_value("#fName"))
        check("A2 프리셋 규격 1,300×2,000×1,750·문 600",
              pg.input_value("#fW") == "1300" and pg.input_value("#fD") == "2000"
              and pg.input_value("#fH") == "1750" and pg.input_value("#fDw") == "600",
              f'{pg.input_value("#fW")}×{pg.input_value("#fD")}×{pg.input_value("#fH")} 문 {pg.input_value("#fDw")}')
        memo = pg.input_value("#fMemo")
        check("A3 프리셋 메모(문 위 여백 70 · 알판 1,800)", "여백 70" in memo and "1,800" in memo, memo)
        check("A4 입금 확인 전 링크 잠금", pg.is_disabled("#btnMakeLink"))
        pg.fill("#fPhone", TEST_PHONE)
        pg.fill("#fAmt", str(SAMPLE_AMT))
        check("A5 금액만 넣으면 아직 잠금", pg.is_disabled("#btnMakeLink"))
        pg.check("#fDep")
        dd = pg.input_value("#fDd")
        check("A6 입금 확인 체크 → 링크 열림 · 확인일 자동", (not pg.is_disabled("#btnMakeLink")) and bool(dd), dd)
        pg.click("#btnMakeLink")
        time.sleep(0.2)
        link = pg.input_value("#linkInput")
        check("A7 계약 링크 생성 (?c=)", "options.html?c=" in link and len(link) < 700, f"길이 {len(link)}")
        dec = pg.evaluate("""() => { const c = BEOOption.decode(new URLSearchParams(new URL(document.querySelector('#linkInput').value).search).get('c')); return {kind:c.kind, c:c.contract, hasPhone: JSON.stringify(c).indexOf('010') >= 0}; }""")
        c0 = dec["c"]
        check("A8 링크에 고객·규격·금액·입금 확인 반영",
              dec["kind"] == "contract" and c0["n"] == CASE_NAME and c0["w"] == 1300 and c0["d"] == 2000
              and c0["h"] == 1750 and c0["dw"] == 600 and c0["amt"] == SAMPLE_AMT and c0["dep"] == 1,
              json.dumps({k: c0[k] for k in ("n", "w", "d", "h", "dw", "amt", "dep")}, ensure_ascii=False))
        check("A9 링크에 연락처 없음", ("phone" not in c0) and (not dec["hasPhone"]) and ("0000" not in link))
        sms_href = pg.get_attribute("#btnSms", "href") or ""
        check("A10 문자 앱 링크(연락처는 로컬에서만)", sms_href.startswith("sms:01000000000?&body="), sms_href[:36])
        warn = pg.inner_text("#bpWarn")
        check("A11 도면 경고(층고·3D 최소 규격) · 문 폭은 경고 대신 도면 링크 dw=600 으로 전달(2026-12-27 #52414)",
              "1750" in warn and "최소 규격" in warn and "문 폭" not in warn
              and "dw=600" in pg.evaluate("""() => BEOOption.blueprintUrl({ id: 'x', n: '고객A', g: 'single', w: 1300, d: 2000, h: 1750, dw: 600, amt: 3200000, dep: 1, dd: '2027-01-05', m: '', i: { win: 'none', pr: 'none', fm: 0, s2: 0, fv: 0, li: '' } }, null, true)"""),
              warn.replace("\n", " / ")[:150])
        pg.screenshot(path=shot("admin_390.png"), full_page=False)

        # ---------- B) 고객 390 ----------
        e2 = []
        pg2 = ctx.new_page()
        pg2.on("console", lambda m: e2.append(m.text) if m.type == "error" else None)
        pg2.on("pageerror", lambda e: e2.append("PAGEERR: " + str(e)))
        pg2.goto(link, wait_until="load")
        time.sleep(0.3)
        check("B1 고객 화면 오류 0", not e2, str(e2[:2]))
        check("B2 390 가로 넘침 0", pg2.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        check("B3 기본 합계 = 계약 금액", f"{SAMPLE_AMT:,}원" in pg2.inner_text("#barL2"), pg2.inner_text("#barL2"))
        pg2.screenshot(path=shot("options_390_top.png"), full_page=False)

        pg2.click('[data-act="fin"][data-v="art"]'); time.sleep(0.15)
        check("B4 2단 투톤 선택 시 금액 미더함·협의 중 표시",
              "+0원" in pg2.inner_text("#barL1") and "협의 중 1건" in pg2.inner_text("#barL1"),
              pg2.inner_text("#barL1"))
        check("B5 2단 투톤에서는 라인타공 섹션 숨김", pg2.locator('[data-act="s2"]').count() == 0)
        pg2.click('[data-act="low"][data-v="black"]'); time.sleep(0.1)
        pg2.click('[data-act="win"][data-v="800x800"]'); time.sleep(0.1)
        pg2.click('[data-act="wp"][data-v="left"]'); time.sleep(0.1)
        pg2.click('[data-act="pr"][data-v="in600"]'); time.sleep(0.1)
        pg2.click('[data-act="fl"][data-v="pine"]'); time.sleep(0.1)
        pg2.click('[data-act="lt"][data-v="6500"]'); time.sleep(0.1)
        check("B6 시창+프로젝트창 반영", f"+510,000원" in pg2.inner_text("#barL1"), pg2.inner_text("#barL1"))
        rail_blocked = pg2.locator('[data-act="li"][data-v="rail_u"]').count() == 0
        check("B7 짧은 변 2,000 미만 → 레일등 ㄷ자 잠금", rail_blocked)
        pg2.click('[data-act="fm"]'); time.sleep(0.1)
        pg2.click('[data-act="cq"][data-v="door"]'); time.sleep(0.1)
        pg2.fill("#rq", "선반 하나 요청"); time.sleep(0.1)
        check("B8 협의 중 2건(투톤·방염) 표시", "협의 중 2건" in pg2.inner_text("#barL1"), pg2.inner_text("#barL1"))
        check("B9 최종 합계 = 계약 + 510,000", f"{SAMPLE_AMT + 510000:,}원" in pg2.inner_text("#barL2"), pg2.inner_text("#barL2"))
        check("B10 390 넘침 0(하단 바 포함)", pg2.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        pg2.screenshot(path=shot("options_390_full.png"), full_page=True)

        # Run 1(2단 투톤) 결과 링크 — 확인 시트 열어 캡처
        pg2.click("#btnDone"); time.sleep(0.3)
        check("B14 확인 시트 열림", pg2.is_visible("#sheet"))
        sheet_txt = pg2.inner_text("#sheetIn")
        check("B15 시트에 최종 금액·상담 요청",
              f"{SAMPLE_AMT + 510000:,}원" in sheet_txt and "방음도어 추가 1짝" in sheet_txt and "금액 협의 중" in sheet_txt)
        result_url = pg2.input_value("#sheetUrl")
        check("B16 결과 링크 (?r=)", "options.html?r=" in result_url and len(result_url) < 900, f"길이 {len(result_url)}")
        pg2.screenshot(path=shot("options_390_sheet.png"), full_page=False)

        # Run 2 — 새 컨텍스트(저장값 없음): 기본 1단 + 라인타공 추가 1면(장수 비례) + 시창 + 프로젝트창
        ctx2b = browser.new_context(viewport={"width": 390, "height": 844})
        pg2b = ctx2b.new_page(); e2b = []
        pg2b.on("pageerror", lambda e: e2b.append(str(e)))
        pg2b.goto(link, wait_until="load"); time.sleep(0.2)
        pg2b.click('[data-act="s2"]'); time.sleep(0.15)
        bar1 = pg2b.inner_text("#barL1")
        check("B11 라인타공 추가 1면 장수 비례(세로면 1,780→3장 120,000)", "+120,000원" in bar1, bar1)
        s2_txt = pg2b.inner_text('[data-act="s2"]')
        check("B12 추가 1면 설명 3장 × 40,000원", "3장 × 40,000원" in s2_txt and "1,780mm" in s2_txt, s2_txt.replace("\n", " "))
        pg2b.click('[data-act="win"][data-v="800x800"]'); time.sleep(0.1)
        pg2b.click('[data-act="wp"][data-v="left"]'); time.sleep(0.1)
        pg2b.click('[data-act="pr"][data-v="in600"]'); time.sleep(0.1)
        pg2b.click('[data-act="fl"][data-v="pine"]'); time.sleep(0.1)
        pg2b.click('[data-act="lt"][data-v="6500"]'); time.sleep(0.1)
        pg2b.click('[data-act="fm"]'); time.sleep(0.1)
        pg2b.click('[data-act="cq"][data-v="door"]'); time.sleep(0.1)
        pg2b.fill("#rq", "선반 하나 요청"); time.sleep(0.1)
        check("B13 기본 1단+옵션 합계 = 계약 + 630,000",
              f"{SAMPLE_AMT + 630000:,}원" in pg2b.inner_text("#barL2") and "+630,000원" in pg2b.inner_text("#barL1") and "협의 중 1건" in pg2b.inner_text("#barL1"),
              pg2b.inner_text("#barL1") + " / " + pg2b.inner_text("#barL2"))
        check("B17 Run2 오류 0", not e2b, str(e2b[:2]))
        ctx2b.close()

        # ---------- C) 결과 360 ----------
        ctx3 = browser.new_context(viewport={"width": 360, "height": 800})
        pg3 = ctx3.new_page(); e3 = []
        pg3.on("console", lambda m: e3.append(m.text) if m.type == "error" else None)
        pg3.on("pageerror", lambda e: e3.append("PAGEERR: " + str(e)))
        pg3.goto(result_url, wait_until="load"); time.sleep(0.3)
        rtxt = pg3.inner_text("main")
        check("C1 결과 화면 오류 0", not e3, str(e3[:2]))
        check("C2 360 가로 넘침 0", pg3.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        check("C3 결과 요약 항목",
              all(x in rtxt for x in [CASE_NAME, "고르신 옵션표", "2단 투톤 아트보드 (상단 연베이지 · 하단 블랙)", "시창 800×800 · 좌측 벽",
                                       "천장 프로젝트창 600×600", "화이트 파인", "방염 아트보드", "방음도어 추가 1짝", "선반 하나 요청"]),
              rtxt[:120].replace("\n", " / "))
        check("C4 결과 최종 금액", f"{SAMPLE_AMT + 510000:,}원" in rtxt)
        pg3.screenshot(path=shot("result_360_full.png"), full_page=True)
        pg3.screenshot(path=shot("result_360.png"), full_page=False)
        links = pg3.evaluate("""() => { const c = BEOOption.decode(new URLSearchParams(location.search).get('r')); return {sim: BEOOption.simUrl(c.contract, c.sel), bp: BEOOption.blueprintUrl(c.contract, c.sel, true), memo: BEOOption.finalMemoText(c.contract, c.sel, 'https://beosoundproof.com/'), w: BEOOption.bpWarnings(c.contract, c.sel)}; }""")
        check("C5 도면 링크 파라미터(문 폭 dw=600 포함)", all(x in links["bp"] for x in ["w=1300", "d=2000", "h=1750", "gr=single", "pj=in600", "ws=800x800", "wn=left", "lt=6500", "lm=cob", "lf=back", "dw=600"]), links["bp"])
        check("C6 3D 링크에 ?s= 와 &h=1750", "configurator-beta.html?s=" in links["sim"] and "&h=1750" in links["sim"], links["sim"][-40:])
        check("C7 최종 메모에 금액·상담·도면/3D", all(x in links["memo"] for x in ["최종 금액", f"{SAMPLE_AMT + 510000:,}원", "상담 요청: 방음도어", "[도면]", "[3D]"]))
        check("C8 경고에 2단 투톤 한계 포함", any("2단 투톤" in w for w in links["w"]), " / ".join(links["w"])[:140])

        # ---------- D) 관리자 불러오기 ----------
        pg.bring_to_front()
        pg.fill("#importText", result_url)
        pg.click("#btnImport"); time.sleep(0.3)
        check("D1 불러오기 성공", "불러왔습니다" in pg.inner_text("#importMsg"), pg.inner_text("#importMsg"))
        res_txt = pg.inner_text("#resultPanel")
        check("D2 선택·금액 반영",
              f"{SAMPLE_AMT + 510000:,}원" in res_txt and "+280,000원" in res_txt and "+230,000원" in res_txt
              and "2단 투톤 아트보드" in res_txt and "방음도어 추가 1짝" in res_txt)
        cal = pg.evaluate("""() => { const d = BEOOption.decode(BEOOption.extractCode(document.querySelector('#importText').value)); const cal = BEOOption.compute(d.contract, d.sel); return {add:cal.add, total:cal.total, pending:cal.pending.length, consult:cal.consult.length, lines:cal.lines, sel:d.sel}; }""")
        check("D3 재계산 일치", cal["add"] == 510000 and cal["total"] == SAMPLE_AMT + 510000 and cal["pending"] == 2 and cal["consult"] == 1, json.dumps({k: cal[k] for k in ("add", "total", "pending", "consult")}))
        check("D4 선택 값(투톤 하단 블랙·시창 좌측·라인타공 추가 없음)", cal["sel"]["fin"] == "art" and cal["sel"]["low"] == "black" and cal["sel"]["win"] == "800x800" and cal["sel"]["wp"] == "left" and cal["sel"]["s2"] == 0)
        warn2 = pg.inner_text("#bpWarn")
        check("D5 불러온 뒤 경고(투톤·최소 규격)", "2단 투톤" in warn2 and "최소 규격" in warn2, warn2.replace("\n", " / ")[:140])
        pg.screenshot(path=shot("admin_result_390.png"), full_page=False)

        # ---------- E) 표준 2,000×2,000 — 레일등 ㄷ자·추가 1면·3D 코드 ----------
        std = pg.evaluate("""() => {
          const c = {id:'QA-STD-01', n:'QA표준', g:'single', w:2000, d:2000, h:2280, dw:702, amt:3600000, dep:1, dd:BEOOption.today(), m:'', i:{win:'none',pr:'none',fm:0,s2:0,fv:0,li:''}};
          const s = {fin:'off', ab:'beige', low:'charcoal', sl:'oak', sf:'back', s2:1, sf2:'left', win:'1200x800', wp:'right', pr:'in', fl:'oak', li:'rail_u', lt:'4000', fm:1, fv:0, cq:['aircon'], rq:''};
          const cal = BEOOption.compute(c, s);
          return {add:cal.add, total:cal.total, pending:cal.pending.length, lines:cal.lines, sel:BEOOption.normalizeSel(s,c), sim:BEOOption.simUrl(c,s), hasH: BEOOption.simUrl(c,s).indexOf('&h=') >= 0};
        }""")
        check("E1 표준 규격 합계 = 350,000+350,000+100,000+120,000 = 920,000",
              std["add"] == 920000 and std["total"] == 4520000 and std["pending"] == 1 and std["sel"]["li"] == "rail_u" and std["sel"]["s2"] == 1,
              json.dumps({k: std[k] for k in ("add", "total", "pending")}))
        check("E2 표준 높이 3D 링크에는 &h 없음", not std["hasH"])
        pg4 = ctx.new_page(); e4 = []
        pg4.on("console", lambda m: e4.append(m.text) if m.type == "error" else None)
        pg4.on("pageerror", lambda e: e4.append("PAGEERR: " + str(e)))
        pg4.goto(base + std["sim"], wait_until="load", timeout=60000)
        try:
            pg4.wait_for_function("() => window.__share && window.__share.snapshot", timeout=40000)
            time.sleep(1.5)
            snap_std = pg4.evaluate("() => window.__share.snapshot()")
            check("E3 3D 공유 코드 값 대조",
                  snap_std["w"] == 2000 and snap_std["d"] == 2000 and snap_std["model"] == "ss" and snap_std["ab"] == "beige"
                  and snap_std["sl"] == "oak" and snap_std["sp"] == "back" and snap_std["sl2"] == "left" and snap_std["light"] == "rail_u"
                  and snap_std["win"] == "1200x800" and snap_std["wp"] == "right" and snap_std["pr"] == "in" and snap_std["fm"] is True
                  and snap_std["tone"] == "off",
                  json.dumps({k: snap_std[k] for k in ("w", "d", "model", "sl", "sl2", "light", "win", "wp", "pr", "fm", "tone")}, ensure_ascii=False))
            check("E4 표준 높이에서는 높이 칩 숨김", pg4.evaluate("() => { const c = document.getElementById('hPreviewChip'); return !c || c.hidden; }"))
            check("E5 3D 오류 0", not [x for x in e4 if "PAGEERR" in x], str([x for x in e4 if "PAGEERR" in x][:2]))
        except Exception as ex:
            check("E3 3D 공유 코드 값 대조", False, "3D 로드 시간 초과: " + str(ex)[:120])
        pg4.close()

        # ---------- F) 3D 낮은 높이 미리보기 ----------
        pg5 = ctx.new_page(); e5 = []
        pg5.on("pageerror", lambda e: e5.append("PAGEERR: " + str(e)))
        pg5.goto(base + links["sim"], wait_until="load", timeout=60000)
        try:
            pg5.wait_for_function("() => window.__share && window.__beoHeightPreview", timeout=40000)
            time.sleep(1.5)
            hp = pg5.evaluate("() => window.__beoHeightPreview")
            snap = pg5.evaluate("() => window.__share.snapshot()")
            chip = pg5.evaluate("() => { const c = document.getElementById('hPreviewChip'); return {hidden:c.hidden, text:c.textContent}; }")
            check("F1 높이 미리보기 1,750 · 비율 1750/2280", hp["on"] and hp["mm"] == 1750 and abs(hp["scale"] - 1750 / 2280) < 1e-6, json.dumps(hp))
            check("F2 높이 칩 표시", (not chip["hidden"]) and "1,750" in chip["text"], chip["text"])
            check("F3 선택 반영(투톤 상단 연베이지·하단 블랙·시창 좌측·프로젝트 600)",
                  snap["tone"] == "art" and snap["toneLow"] == "black" and snap["ab"] == "beige" and snap["win"] == "800x800"
                  and snap["wp"] == "left" and snap["pr"] == "in600" and snap["fl"] == "pine" and snap["fm"] is True
                  and snap["lt"] == "6500" and snap["labOn"] is False,
                  json.dumps({k: snap[k] for k in ("tone", "toneLow", "ab", "win", "wp", "pr", "fl", "fm", "lt", "labOn")}, ensure_ascii=False))
            check("F4 3D 최소 규격 보정으로 가로 1,500 표시(경고 대상)", snap["w"] == 1500 and snap["d"] == 2000, f'{snap["w"]}×{snap["d"]}')
            check("F5 3D 오류 0", not e5, str(e5[:2]))
            pg5.screenshot(path=shot("3d_height_390.png"), full_page=False)
            pg5.set_viewport_size({"width": 1440, "height": 900}); time.sleep(1.5)
            pg5.screenshot(path=shot("3d_height_1440.png"), full_page=False)
        except Exception as ex:
            check("F1 높이 미리보기", False, "3D 로드 시간 초과: " + str(ex)[:120])
        pg5.close()

        # ---------- G) 데스크톱 1440 넘침 ----------
        ctx6 = browser.new_context(viewport={"width": 1440, "height": 900})
        pg6 = ctx6.new_page(); pg6.goto(link, wait_until="load"); time.sleep(0.2)
        check("G1 데스크톱 1440 넘침 0", pg6.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        pg6.goto(base + "option-admin.html?preset=ep&name=" + CASE_NAME, wait_until="load"); time.sleep(0.2)
        check("G2 관리자 1440 넘침 0", pg6.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)

        check("Z1 관리자 콘솔 오류 0", not errs, str(errs[:3]))
        browser.close()
    srv.shutdown()

    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
        sys.exit(1)


if __name__ == "__main__":
    main()

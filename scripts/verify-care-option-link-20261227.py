#!/usr/bin/env python3
"""고객케어(care-admin.html) × 옵션 선택 링크 통합 검수 (2026-12-27).

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다. 실제 DB 쓰기 0건 —
Supabase RPC(relocation_admin · care_admin)는 전부 route 에서 가로채 모의 응답합니다.

  A) 390px 로드 — 3단계 (입금 전 1 · 입금 완료 2 · 시공 완료 1) · 콘솔 오류 0
  B) 입금 전 상세 — 옵션 선택 버튼 3개 잠김(disabled) + "계약금 입금 완료 시 옵션 링크가 열립니다."
     · option-admin.html 수동 보조 링크 유지
  C) 입금 완료 상세 — 고객명·규격(외고 1,750 · 문 폭 600 메모 파싱)·계약번호·계약 금액 자동 채움
     · 옵션 선택 링크 복사(?) · 고객 화면 열기 · 문자로 보내기 활성
     · ?c= 링크를 BEOOption.decode 로 풀어 연락처·주소·내부 메모 0건 확인
  D) 고객 화면(options.html?c=) — 계약 포함 시창 800×800 고정 · 프로젝트창 600×600(+230,000) ·
     2단 투톤(협의 중) · 마루 화이트 파인 · 상담(방음도어) · 요청 메모 → 결과 링크(?r=)
  E) 결과 링크를 카드 안에 붙여넣기 → 선택·추가 금액·최종 합계·상담 요청·메모 펼침
     · 발주·도면 메모 복사 내용 · 새로고침 뒤 유지 · 결과 지우기 · 잘못된 링크 안내
  F) 금액 누락 카드 — 링크 생성 막힘 + 금액 입력 안내 · 높이/문 폭 기본값 경고 1줄
  G) 시공 완료 카드 — 옵션 선택 블록 없음
  H) 360px · 390px · 1440px — 가로 넘침 0 · 버튼이 카드 밖으로 넘치지 않음 · 모바일 캡처 저장

고객명·연락처·주소는 전부 검수용 가짜 값(테스트고객 · 010-0000-0000 · 테스트시 테스트구)입니다.
계약 금액도 실제 금액이 아닌 예시값(3,600,000원)입니다.

사용:
    python3 scripts/verify-care-option-link-20261227.py --shots /workspace/shots/care-option-link-20261227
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
from urllib.parse import unquote

LIB_CANDIDATES = [
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib) and _lib not in os.environ.get("LD_LIBRARY_PATH", ""):
        os.environ["LD_LIBRARY_PATH"] = _lib + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
if os.path.isdir("/workspace/.libs/lib/x86_64-linux-gnu"):
    os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/usr/lib/x86_64-linux-gnu:/workspace/.libs/lib/x86_64-linux-gnu"

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_CARE_TEST_PORT", "8896"))
SHOTS_DEFAULT = "/workspace/shots/care-option-link-20261227"

TEST_NAME = "테스트고객"
TEST_PHONE = "010-0000-0000"
SAMPLE_AMT = 3600000
SAMPLE_SUPPLY = 3272727

Q_CONTRACT_ID = "aaaa1111-2222-3333-4444-555566667777"
Q_PAID_ID = "bbbb2222-3333-4444-5555-666677778888"
Q_NOAMT_ID = "cccc3333-4444-5555-6666-777788889999"
Q_DONE_ID = "dddd4444-5555-6666-7777-888899990000"

SIM_SPEC_PAID = {
    "model": "ss", "w": 1300, "d": 2000,
    "ab": "beige", "sl": "oak", "sp": "back",
    "light": "cob", "lt": "4000",
    "win": "800x800", "wp": "left", "pr": "none",
    "door": "right", "hg": "right", "fl": "oak",
}

MOCK_QUOTES = [
    {
        "id": Q_CONTRACT_ID,
        "customer_name": TEST_NAME,
        "customer_phone": TEST_PHONE,
        "booth_type": "슈퍼싱글",
        "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 2000, "depth_mm": 2000, "height_mm": None,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "3", "to_elevator": "있음",
        "status": "contacted",
        "created_at": "2026-12-26T03:00:00+00:00",
        "memo": ("[진행] 상담중\n[금액] 공급가액 3,272,727 합계 3,600,000\n"
                 "[결제·증빙] 계좌입금\n[케어1] 2026-12-26 10:00"),
    },
    {
        "id": Q_PAID_ID,
        "customer_name": TEST_NAME,
        "customer_phone": TEST_PHONE,
        "booth_type": "슈퍼싱글",
        "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1300, "depth_mm": 2000, "height_mm": None,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "5", "to_elevator": "없음",
        "status": "contacted",
        "created_at": "2026-12-25T05:10:00+00:00",
        "memo": ("[진행] 예약확정\n[설치일] 2027-01-05 오전\n"
                 "[금액] 공급가액 3,272,727 합계 3,600,000\n[결제·증빙] 계좌입금\n"
                 "[케어1] 2026-12-25 15:00\n[케어2] 2026-12-27 10:20\n"
                 "[SIM_SPEC] " + json.dumps(SIM_SPEC_PAID, ensure_ascii=False) + "\n"
                 "실측 1,800/1,818 · 외고 1,750 · 문 위 여백 70 · 문 폭 600"),
    },
    {
        "id": Q_NOAMT_ID,
        "customer_name": TEST_NAME,
        "customer_phone": "",
        "booth_type": "슈퍼싱글",
        "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 2000, "depth_mm": 2000, "height_mm": None,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "1", "to_elevator": "",
        "status": "contacted",
        "created_at": "2026-12-26T03:00:00+00:00",
        "memo": "[진행] 예약확정\n계약서 확인 중",
    },
    {
        "id": Q_DONE_ID,
        "customer_name": TEST_NAME,
        "customer_phone": TEST_PHONE,
        "booth_type": "슈퍼싱글",
        "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 2000, "depth_mm": 2000, "height_mm": 2280,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "2", "to_elevator": "",
        "status": "done",
        "created_at": "2026-12-20T03:00:00+00:00",
        "memo": "[진행] 설치완료\n[금액] 공급가액 3,272,727 합계 3,600,000",
    },
]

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


def make_route(rec):
    def handler(route, request):
        u = request.url
        if "127.0.0.1" in u or "localhost" in u:
            route.continue_()
            return
        if "supabase.co" in u:
            body = None
            try:
                body = request.post_data
            except Exception:
                pass
            payload = {}
            try:
                payload = json.loads(body or "{}")
            except Exception:
                pass
            if "/rest/v1/rpc/relocation_admin" in u:
                if payload.get("p_action") == "list":
                    route.fulfill(status=200, content_type="application/json",
                                  body=json.dumps({"ok": True, "quotes": MOCK_QUOTES}, ensure_ascii=False))
                else:
                    route.fulfill(status=200, content_type="application/json",
                                  body=json.dumps({"ok": True, "id": payload.get("p_payload", {}).get("id", "")}))
                rec["supabase"].append(u.rsplit("/", 1)[-1] + ":" + str(payload.get("p_action", "")))
                return
            if "/rest/v1/rpc/care_admin" in u:
                act = payload.get("p_action")
                if act == "state":
                    data = {"ok": True, "orders": []}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": []}
                else:
                    data = {"ok": True}
                route.fulfill(status=200, content_type="application/json", body=json.dumps(data))
                rec["supabase"].append("care_admin:" + str(act))
                return
            route.fulfill(status=200, content_type="application/json", body="{}")
            return
        rec["blocked"].append(u[:120])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


INIT_JS = """
try {
  localStorage.setItem('beo_relocation_admin_key', 'test-admin-key');
} catch (e) {}
try {
  var c = navigator.clipboard;
  if (c && c.writeText) {
    var orig = c.writeText.bind(c);
    Object.defineProperty(c, 'writeText', {
      configurable: true,
      value: function (t) { window.__lastCopy = String(t); try { return orig(t).catch(function(){}); } catch (e) { return Promise.resolve(); } }
    });
  }
} catch (e) {}
"""


def new_page(browser, vw, vh):
    rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    ctx.add_init_script(INIT_JS)
    page = ctx.new_page()
    page.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    page.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    page.route("**/*", make_route(rec))
    return ctx, page, rec


def in_card(page, qid, sel):
    return page.locator(f'[data-cid="{qid}"] {sel}')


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
        browser = p.chromium.launch(args=["--no-sandbox"])

        # ---------- A) 390 로드 ----------
        ctx, pg, rec = new_page(browser, 390, 844)
        pg.goto(base + "care-admin.html", wait_until="load")
        pg.wait_for_selector('[data-kpi="paid"]', timeout=8000)
        time.sleep(0.3)
        tabs_txt = pg.inner_text(".tabs").replace("\n", " ")
        check("A1 3단계 탭 렌더(입금 전 1 · 입금 완료 2 · 시공 완료 1)",
              "입금 전 1" in tabs_txt and "입금 완료 2" in tabs_txt and "시공 완료 1" in tabs_txt, tabs_txt)
        check("A2 옵션 모듈(BEOOption) 로드", pg.evaluate("() => !!(window.BEOOption && window.BEOOption.VERSION === 1)"))
        check("A3 390 가로 넘침 0", pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)

        # ---------- B) 입금 전 잠금 ----------
        pg.click('[data-kpi="contract"]'); time.sleep(0.3)
        pg.click(f'[data-fold="{Q_CONTRACT_ID}"]'); time.sleep(0.3)
        box_c = in_card(pg, Q_CONTRACT_ID, ".optbox")
        check("B1 입금 전 카드에 옵션 선택 블록", box_c.count() == 1)
        lock_msg = box_c.locator("[data-optlockedmsg]").inner_text()
        check("B2 잠금 안내 문구", lock_msg.strip() == "계약금 입금 완료 시 옵션 링크가 열립니다.", lock_msg)
        copy_c = box_c.locator("[data-optcopy]")
        open_c = box_c.locator("[data-optopen]")
        sms_c = box_c.locator("[data-optsms]")
        check("B3 입금 전 버튼 3개 잠김(disabled)",
              copy_c.is_disabled() and open_c.is_disabled() and sms_c.is_disabled()
              and copy_c.evaluate("el => el.tagName") == "BUTTON" and open_c.evaluate("el => el.tagName") == "BUTTON",
              f"copy={copy_c.is_disabled()} open={open_c.is_disabled()} sms={sms_c.is_disabled()}")
        check("B4 입금 전에는 ?c= 링크 미생성", box_c.locator("a[href*='options.html?c=']").count() == 0)
        check("B5 option-admin.html 수동 보조 링크 유지", box_c.locator("a[href='option-admin.html']").count() == 1)
        box_c.scroll_into_view_if_needed(); time.sleep(0.2)
        pg.screenshot(path=shot("care_contract_locked_390.png"))

        # ---------- C) 입금 완료 자동 채움 + 링크 ----------
        pg.click('[data-kpi="paid"]'); time.sleep(0.3)
        pg.click(f'[data-fold="{Q_PAID_ID}"]'); time.sleep(0.3)
        box_p = in_card(pg, Q_PAID_ID, ".optbox")
        check("C1 입금 완료 카드에 옵션 선택 블록", box_p.count() == 1)
        kv_txt = box_p.locator(".opt-kv").inner_text().replace("\n", " ")
        check("C2 자동 채움 — 고객명·규격(외고 1,750·문 폭 600 메모 파싱)·계약번호·금액",
              all(x in kv_txt for x in [TEST_NAME, "슈퍼싱글", "1,300 × 2,000 × 1,750 ㎜", "문 폭 600 ㎜",
                                         "20261225-BBBB22", "3,600,000원", "부가세 포함"]), kv_txt)
        check("C3 경고·막힘 없음(메모 파싱 성공이라 기본값 경고 0)",
              box_p.locator("[data-optwarn]").count() == 0 and box_p.locator("[data-optblock]").count() == 0)
        copy_p = box_p.locator("[data-optcopy]")
        open_p = box_p.locator("[data-optopen]")
        sms_p = box_p.locator("[data-optsms]")
        check("C4 입금 완료 버튼 활성 — 링크 복사 버튼 · 고객 화면 열기 링크 · 문자로 보내기 링크",
              (not copy_p.is_disabled()) and copy_p.evaluate("el => el.tagName") == "BUTTON"
              and open_p.evaluate("el => el.tagName") == "A" and sms_p.evaluate("el => el.tagName") == "A")
        open_href = open_p.get_attribute("href") or ""
        sms_href = sms_p.get_attribute("href") or ""
        check("C5 고객 화면 열기 href 에 options.html?c=", open_href.startswith(base + "options.html?c=") and len(open_href) < 900,
              f"길이 {len(open_href)}")
        check("C6 문자로 보내기 — 연락처는 sms: 에만 있고 본문에 링크", sms_href.startswith("sms:01000000000?&body="),
              sms_href[:36])
        sms_body = unquote(sms_href.split("body=", 1)[-1]) if "body=" in sms_href else ""
        check("C7 문자 본문에 옵션 링크 포함", ("options.html?c=" in sms_body) and (TEST_NAME in sms_body) and ("테스트시" not in sms_body))
        check("C8 연락처·주소 비노출 안내 문구",
              "링크에는 고객명·계약번호·규격·계약 금액만 담깁니다. 연락처·주소는 들어가지 않습니다." in box_p.inner_text())

        # 링크 복사 → 클립보드 캡처 후 디코드
        copy_p.click(); time.sleep(0.2)
        last_copy = pg.evaluate("() => window.__lastCopy || ''")
        check("C9 옵션 선택 링크 복사 = 고객 화면 열기 href", last_copy == open_href and "options.html?c=" in last_copy,
              f"길이 {len(last_copy)}")
        dec = pg.evaluate("""() => {
          const link = window.__lastCopy || '';
          const code = new URL(link).searchParams.get('c') || '';
          const d = BEOOption.decode(code);
          if (!d) return null;
          const raw = JSON.stringify(d);
          return { kind: d.kind, c: d.contract, rawHasPhone: raw.indexOf('010') >= 0 || raw.indexOf('0000-0000') >= 0,
                   rawHasAddr: raw.indexOf('테스트시') >= 0 || raw.indexOf('주소') >= 0,
                   rawHasPhoneKey: /"(phone|tel|addr|address|region|floor)"\s*:/i.test(raw) };
        }""")
        c0 = (dec or {}).get("c") or {}
        check("C10 ?c= 링크 계약값 — 고객명·등급·규격·높이·문 폭·금액·입금확인",
              dec and dec["kind"] == "contract" and c0.get("n") == TEST_NAME and c0.get("g") == "single"
              and c0.get("w") == 1300 and c0.get("d") == 2000 and c0.get("h") == 1750 and c0.get("dw") == 600
              and c0.get("amt") == SAMPLE_AMT and c0.get("dep") == 1 and c0.get("dd") == "2026-12-27"
              and c0.get("id") == "20261225-BBBB22" and c0.get("m") == "",
              json.dumps({k: c0.get(k) for k in ("n", "g", "w", "d", "h", "dw", "amt", "dep", "dd", "id", "m")}, ensure_ascii=False))
        check("C11 ?c= 링크에 연락처·주소·전화 키 없음",
              dec and (not dec["rawHasPhone"]) and (not dec["rawHasAddr"]) and (not dec["rawHasPhoneKey"])
              and ("010" not in last_copy) and ("0000-0000" not in last_copy),
              json.dumps({"phone": dec and dec["rawHasPhone"], "addr": dec and dec["rawHasAddr"], "key": dec and dec["rawHasPhoneKey"], "inLink010": "010" in last_copy}))
        check("C12 계약 포함 옵션(SIM_SPEC 시창 800×800) 반영",
              (c0.get("i") or {}).get("win") == "800x800" and (c0.get("i") or {}).get("pr") == "none"
              and (c0.get("i") or {}).get("li") == "",
              json.dumps(c0.get("i"), ensure_ascii=False))
        box_p.scroll_into_view_if_needed(); time.sleep(2.5)
        pg.screenshot(path=shot("care_paid_ready_390.png"))

        # ---------- D) 고객 화면 열기 → 선택 → 결과 링크 ----------
        pg2 = ctx.new_page(); e2 = []
        pg2.on("console", lambda m: e2.append(m.text[:200]) if m.type == "error" else None)
        pg2.on("pageerror", lambda e: e2.append("PAGEERR: " + str(e)[:200]))
        pg2.goto(open_href, wait_until="load"); time.sleep(0.4)
        hero = pg2.inner_text("main")
        check("D1 고객 화면 오류 0 · 390 넘침 0",
              (not e2) and pg2.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0, str(e2[:2]))
        check("D2 고객 화면 헤더 — 고객명·계약번호·규격·높이·문 폭·금액",
              all(x in hero for x in [TEST_NAME + " 님", "계약 20261225-BBBB22", "가로 1,300 × 세로 2,000 mm",
                                       "높이 1,750 mm", "문 폭 600 mm", "3,600,000원", "시창 800×800"]),
              hero.replace("\n", " ")[:160])
        pg2.click('[data-act="fin"][data-v="art"]'); time.sleep(0.15)
        pg2.click('[data-act="low"][data-v="black"]'); time.sleep(0.15)
        pg2.click('[data-act="pr"][data-v="in600"]'); time.sleep(0.15)
        pg2.click('[data-act="fl"][data-v="pine"]'); time.sleep(0.15)
        pg2.click('[data-act="cq"][data-v="door"]'); time.sleep(0.15)
        pg2.fill("#rq", "선반 하나 요청"); time.sleep(0.15)
        bar1 = pg2.inner_text("#barL1"); bar2 = pg2.inner_text("#barL2")
        check("D3 선택 반영 — 시창은 계약 포함(추가금 0), 프로젝트창 +230,000 · 협의 중 1건",
              "+230,000원" in bar1 and "협의 중 1건" in bar1 and "3,830,000원" in bar2, bar1 + " / " + bar2)
        pg2.click("#btnDone"); time.sleep(0.35)
        result_url = pg2.input_value("#sheetUrl")
        check("D4 결과 링크(?r=) 생성 · 연락처·주소 없음",
              "options.html?r=" in result_url and "010" not in result_url and "0000" not in result_url
              and "테스트시" not in result_url, f"길이 {len(result_url)}")
        rcode = result_url.split("r=", 1)[-1] if "r=" in result_url else ""
        pg2.close()

        # ---------- E) 결과 링크 붙여넣기 ----------
        pg.bring_to_front()
        det_p = in_card(pg, Q_PAID_ID, "[data-optres]")
        det_p.locator("summary").click(); time.sleep(0.2)
        # 먼저 잘못된 링크 → 안내 문구
        ta_p = in_card(pg, Q_PAID_ID, "[data-optimport]")
        ta_p.fill("링크 아님"); time.sleep(0.1)
        in_card(pg, Q_PAID_ID, "[data-optload]").click(); time.sleep(0.2)
        msg_wrong = in_card(pg, Q_PAID_ID, "[data-optmsg]").inner_text()
        check("E1 잘못된 입력 안내", "읽을 수 없습니다" in msg_wrong, msg_wrong)
        # 계약 링크(?c=)를 넣으면 결과 링크가 필요하다고 안내
        ta_p = in_card(pg, Q_PAID_ID, "[data-optimport]")
        ta_p.fill(open_href); time.sleep(0.15)
        in_card(pg, Q_PAID_ID, "[data-optload]").click(); time.sleep(0.2)
        msg_contract = in_card(pg, Q_PAID_ID, "[data-optmsg]").inner_text()
        check("E2 계약 링크(?c=)는 결과 링크가 필요하다고 안내", "결과 링크(?r=)가 필요합니다" in msg_contract, msg_contract)
        # 실제 결과 링크를 붙여넣으면 자동 반영
        ta_p = in_card(pg, Q_PAID_ID, "[data-optimport]")
        ta_p.fill(result_url); time.sleep(0.45)
        res_box = in_card(pg, Q_PAID_ID, "[data-optresult]")
        check("E3 붙여넣기 즉시 결과 패널 펼침", res_box.count() == 1 and res_box.is_visible())
        res_txt = in_card(pg, Q_PAID_ID, ".optbox").inner_text().replace("\n", " ")
        check("E4 선택 내역·추가 금액·최종 합계·상담 요청·메모 표시",
              all(x in res_txt for x in [
                  TEST_NAME + " 님 선택", "2단 투톤 아트보드 (상단 연베이지 · 하단 블랙)",
                  "천장 프로젝트창 600×600", "화이트 파인", "방음도어 추가 1짝", "선반 하나 요청",
                  "계약 금액 3,600,000원", "+230,000원", "최종 금액", "3,830,000원", "협의 중 항목 별도",
                  "추가 금액 협의 중 · 별도 안내"]), res_txt[:260])
        check("E5 계약 정보 일치(불일치 안내 없음) · 완료 날짜 배지",
              ("계약 정보와 결과 링크의 계약 정보가 다릅니다" not in res_txt) and "완료" in res_box.locator(".opt-badge").inner_text(),
              res_box.locator(".opt-badge").inner_text())
        check("E6 저장 유지(새로고침 전 localStorage)",
              pg.evaluate("() => { const o = JSON.parse(localStorage.getItem('beo-care-option-result-v1') || '{}'); return !!(o[%s] && o[%s].code); }" % (json.dumps(Q_PAID_ID), json.dumps(Q_PAID_ID))))
        # 발주·도면 메모 복사
        in_card(pg, Q_PAID_ID, "[data-optmemo]").click(); time.sleep(0.25)
        memo = pg.evaluate("() => window.__lastCopy || ''")
        check("E7 발주·도면 메모 복사 — 확정 요약·금액·상담·도면·3D 링크",
              all(x in memo for x in ["[베오방음 옵션 확정]", "계약번호: 20261225-BBBB22", "고객명: " + TEST_NAME,
                                       "최종 금액: 3,830,000원", "+ 천장 프로젝트창 600×600: 230,000원",
                                       "상담 요청: 방음도어 추가 1짝", "요청 메모: 선반 하나 요청",
                                       "[도면] " + base + "blueprint.html?", "w=1300", "d=2000", "h=1750",
                                       "[3D] " + base + "configurator-beta.html?s=", "&h=1750"]),
              memo.replace("\n", " / ")[:220])
        check("E8 메모에 연락처·주소 없음", ("0000" not in memo) and ("010" not in memo) and ("테스트시" not in memo))
        # 도면·3D 버튼 존재
        check("E9 선택 반영 도면 열기 · 3D 열기 버튼",
              in_card(pg, Q_PAID_ID, "[data-optbp]").count() == 1 and in_card(pg, Q_PAID_ID, "[data-optsim]").count() == 1)
        check("E13 도면 자동 반영 한계는 접힘(문서 한계 5건)",
              in_card(pg, Q_PAID_ID, "[data-optbwarn]").count() == 1
              and "도면 자동 반영 한계" in in_card(pg, Q_PAID_ID, "[data-optbwarn] summary").inner_text())
        in_card(pg, Q_PAID_ID, ".optbox").scroll_into_view_if_needed(); time.sleep(2.5)
        pg.screenshot(path=shot("care_result_390.png"))

        # 새로고침 뒤 유지
        pg.reload(wait_until="load"); pg.wait_for_selector('[data-kpi="paid"]', timeout=8000); time.sleep(0.3)
        pg.click('[data-kpi="paid"]'); time.sleep(0.3)
        pg.click(f'[data-fold="{Q_PAID_ID}"]'); time.sleep(0.3)
        check("E10 새로고침 뒤에도 결과 패널 유지",
              in_card(pg, Q_PAID_ID, "[data-optresult]").count() == 1
              and "3,830,000원" in in_card(pg, Q_PAID_ID, ".optbox").inner_text())
        # 결과 지우기
        in_card(pg, Q_PAID_ID, "[data-optclear]").click(); time.sleep(0.25)
        check("E11 결과 지우기 — 패널 사라짐 · 저장 삭제",
              in_card(pg, Q_PAID_ID, "[data-optresult]").count() == 0
              and pg.evaluate("() => { const o = JSON.parse(localStorage.getItem('beo-care-option-result-v1') || '{}'); return !o[%s]; }" % json.dumps(Q_PAID_ID)))
        # 잘못된 링크를 넣어도 저장 안 됨
        # (다시 불러오기 버튼 흐름 — auto import 가 먼저 잡으므로 버튼은 빈 입력 안내만 확인)
        in_card(pg, Q_PAID_ID, "[data-optres] summary").click(); time.sleep(0.15)
        in_card(pg, Q_PAID_ID, "[data-optload]").click(); time.sleep(0.15)
        check("E12 빈 입력으로 불러오기 누르면 안내",
              pg.evaluate("() => document.getElementById('toast').textContent").find("붙여넣어") >= 0)

        # ---------- F) 금액 누락 + 기본값 경고 ----------
        box_n = in_card(pg, Q_NOAMT_ID, ".optbox")
        if box_n.count() == 0:
            pg.click(f'[data-fold="{Q_NOAMT_ID}"]'); time.sleep(0.3)
            box_n = in_card(pg, Q_NOAMT_ID, ".optbox")
        blk_txt = box_n.locator("[data-optblock]").inner_text() if box_n.locator("[data-optblock]").count() else ""
        wrn_txt = box_n.locator("[data-optwarn]").inner_text() if box_n.locator("[data-optwarn]").count() else ""
        check("F1 계약 금액 비어 있으면 링크 생성 막힘 + 금액 입력 안내",
              "계약 금액(총액)이 비어 있어" in blk_txt and "먼저 입력" in blk_txt
              and box_n.locator("[data-optcopy]").is_disabled()
              and box_n.locator("[data-optopen]").is_disabled()
              and box_n.locator("[data-optsms]").is_disabled(), blk_txt.replace("\n", " "))
        check("F2 높이·문 폭 기본값 사용 경고 1줄",
              "표준(높이 2,280 · 문 폭 702)" in wrn_txt and box_n.locator("[data-optwarn]").count() == 1,
              wrn_txt)
        check("F3 계약 금액 칸 '미입력' 표시", "미입력" in box_n.locator(".opt-kv").inner_text())
        box_n.scroll_into_view_if_needed(); time.sleep(0.2)
        pg.screenshot(path=shot("care_paid_blocked_390.png"))

        # ---------- G) 시공 완료 카드 ----------
        pg.click('[data-kpi="done"]'); time.sleep(0.3)
        pg.click(f'[data-fold="{Q_DONE_ID}"]'); time.sleep(0.3)
        check("G1 시공 완료 카드에는 옵션 선택 블록 없음",
              pg.locator(f'[data-cid="{Q_DONE_ID}"] .c-detail').count() == 1
              and pg.locator(f'[data-cid="{Q_DONE_ID}"] .optbox').count() == 0)

        check("Z1 390 페이지 콘솔 오류 0 · pageerror 0", (not rec["console"]) and (not rec["pageerror"]),
              str((rec["console"] + rec["pageerror"])[:2]))
        ctx.close()

        # ---------- H) 360px ----------
        ctx3, pg3, rec3 = new_page(browser, 360, 800)
        pg3.goto(base + "care-admin.html", wait_until="load")
        pg3.wait_for_selector('[data-kpi="contract"]', timeout=8000); time.sleep(0.3)
        pg3.click('[data-kpi="contract"]'); time.sleep(0.25)
        pg3.click(f'[data-fold="{Q_CONTRACT_ID}"]'); time.sleep(0.3)
        in_card(pg3, Q_CONTRACT_ID, ".optbox").scroll_into_view_if_needed(); time.sleep(0.2)
        pg3.screenshot(path=shot("care_contract_locked_360.png"))
        ov_c = pg3.evaluate("() => ({doc: document.documentElement.scrollWidth - document.documentElement.clientWidth, card: (() => { const a = document.querySelector('[data-cid]'); return a.scrollWidth - a.clientWidth; })()})")
        check("H1 360 입금 전 카드 가로 넘침 0", ov_c["doc"] == 0 and ov_c["card"] == 0, json.dumps(ov_c))
        inside_c = pg3.evaluate("""() => {
          const card = document.querySelector('[data-cid]'); const cr = card.getBoundingClientRect();
          return Array.from(card.querySelectorAll('.obtn')).every(b => { const r = b.getBoundingClientRect(); return r.left >= cr.left - 0.5 && r.right <= cr.right + 0.5 && r.height >= 44; });
        }""")
        check("H2 360 입금 전 버튼 카드 안 · 터치 44px 이상", inside_c)

        pg3.click('[data-kpi="paid"]'); time.sleep(0.25)
        pg3.click(f'[data-fold="{Q_PAID_ID}"]'); time.sleep(0.3)
        box_p3 = in_card(pg3, Q_PAID_ID, ".optbox")
        box_p3.scroll_into_view_if_needed(); time.sleep(0.2)
        pg3.screenshot(path=shot("care_paid_ready_360.png"))
        ov_p = pg3.evaluate("() => ({doc: document.documentElement.scrollWidth - document.documentElement.clientWidth, box: (() => { const b = document.querySelector('.optbox'); return b.scrollWidth - b.clientWidth; })()})")
        check("H3 360 입금 완료 카드 가로 넘침 0", ov_p["doc"] == 0 and ov_p["box"] == 0, json.dumps(ov_p))
        inside_p = pg3.evaluate("""() => {
          const card = document.querySelector('[data-cid="%s"]'); const cr = card.getBoundingClientRect();
          return Array.from(card.querySelectorAll('.obtn')).every(b => { const r = b.getBoundingClientRect(); return r.left >= cr.left - 0.5 && r.right <= cr.right + 0.5 && r.height >= 44 && r.width > 0; });
        }""" % Q_PAID_ID)
        check("H4 360 입금 완료 버튼 카드 안 · 터치 44px 이상", inside_p)
        # 줄바꿈 확인 — 고객명/규격 값이 잘리지 않고 줄바꿈되어 카드 안에 들어옴
        wrap_ok = pg3.evaluate("""() => {
          const dds = document.querySelectorAll('[data-cid="%s"] .opt-kv dd');
          return Array.from(dds).every(d => d.scrollWidth <= d.clientWidth + 1);
        }""" % Q_PAID_ID)
        check("H5 360 자동 채움 값 줄바꿈 정상(칸 넘침 0)", wrap_ok)
        # 360 결과 패널
        pg3.evaluate("""([id, code]) => { localStorage.setItem('beo-care-option-result-v1', JSON.stringify({ [id]: { code, at: '2026-12-27' } })); }""", [Q_PAID_ID, rcode])
        pg3.reload(wait_until="load"); pg3.wait_for_selector('[data-kpi="paid"]', timeout=8000); time.sleep(0.3)
        pg3.click('[data-kpi="paid"]'); time.sleep(0.25)
        pg3.click(f'[data-fold="{Q_PAID_ID}"]'); time.sleep(0.35)
        in_card(pg3, Q_PAID_ID, "[data-optresult]").scroll_into_view_if_needed(); time.sleep(0.2)
        pg3.screenshot(path=shot("care_result_360.png"))
        ov_r = pg3.evaluate("() => ({doc: document.documentElement.scrollWidth - document.documentElement.clientWidth, box: (() => { const b = document.querySelector('.optbox'); return b.scrollWidth - b.clientWidth; })()})")
        check("H6 360 결과 패널 가로 넘침 0 · 라벨 한 줄(단어 중간 줄바꿈 없음)",
              ov_r["doc"] == 0 and ov_r["box"] == 0
              and pg3.evaluate("() => Array.from(document.querySelectorAll('.opt-rline span')).every(s => s.getBoundingClientRect().height <= 26)"),
              json.dumps(ov_r))
        check("Z2 360 페이지 콘솔 오류 0 · pageerror 0", (not rec3["console"]) and (not rec3["pageerror"]),
              str((rec3["console"] + rec3["pageerror"])[:2]))
        ctx3.close()

        # ---------- H-2) 390 결과 패널 넘침 · 데스크톱 1440 ----------
        ctx4, pg4, rec4 = new_page(browser, 1440, 900)
        pg4.goto(base + "care-admin.html", wait_until="load")
        pg4.wait_for_selector('[data-kpi="paid"]', timeout=8000); time.sleep(0.3)
        pg4.click('[data-kpi="paid"]'); time.sleep(0.25)
        pg4.click(f'[data-fold="{Q_PAID_ID}"]'); time.sleep(0.3)
        ov_d = pg4.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("H7 1440 가로 넘침 0", ov_d == 0, str(ov_d))
        in_card(pg4, Q_PAID_ID, ".optbox").scroll_into_view_if_needed(); time.sleep(0.2)
        pg4.screenshot(path=shot("care_paid_ready_1440.png"))
        check("Z3 1440 콘솔 오류 0", (not rec4["console"]) and (not rec4["pageerror"]),
              str((rec4["console"] + rec4["pageerror"])[:2]))
        ctx4.close()

        browser.close()
    srv.shutdown()

    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
        sys.exit(1)


if __name__ == "__main__":
    main()

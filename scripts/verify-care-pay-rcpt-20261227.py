#!/usr/bin/env python3
"""고객케어 올인원 — 결제 방법(계좌입금/카드결제) · 증빙(세금계산서/현금영수증/미발행) 선택 (2026-12-27).

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인한다. 실제 DB 쓰기 0건 —
Supabase RPC(relocation_admin · care_admin · get_customer_care)는 전부 route 에서 가로채 모의 응답한다.
고객명은 저장소·캡처에 실명을 남기지 않도록 전부 가명 `고객A`(계약 금액 예시 3,200,000원)다.

  A) care-beta 390 편집 화면 — 「STEP 04 · 결제 · 증빙 방법」 섹션이 「추가 요청」 아래 · 하단 바 위에 있고,
     기본 = 계좌입금 선택 + 계좌입금 패널 펼침(계좌 안내) · 카드결제 패널 접힘(inert)
  B) 계좌입금 → 세금계산서 — 회사명·메일 선택 입력 · 확인 시트 1줄 요약 · 결과 코드 ?r= s.pay=bank · s.rcpt=tax · s.rcptNote
     · 문자 초안에 「결제·증빙: 계좌입금 · 세금계산서 (…)」
  C) 결과 링크(?r=) 완료 화면 — 결제·증빙 1줄 요약 표시 · 문자 초안 유지 · 「선택 수정하기」로 편집 복귀(결제·증빙 유지)
  D) 계좌입금 → 현금영수증 — 안내 문구 · 휴대폰/사업자번호는 링크에 담지 않고 제거 + 경고 문구 · 결과 코드 비노출
  E) 카드결제 — 증빙 패널 부드럽게 접힘(inert · 높이 0) · 스마트스토어 결제 링크 안내(페이히어 없음) · 결과 코드 s.pay=card
     · 결과 화면 「카드결제 · 스마트스토어 결제 링크 안내 필요」
  F) 카드결제 → 계좌입금 복귀 — 직전에 고른 증빙(현금영수증·메모)을 기억해 되살림
  G) care-admin 결과 붙여넣기 — 배지 「결제 방법: 계좌입금」 「증빙: 세금계산서 · …」 / 「결제 방법: 카드결제 (스마트스토어 결제 링크 안내 필요)」
  H) 구형(결제·증빙 필드 없는) ?r= 결과 코드 100% 하위 호환 — care-beta · care-admin 배지 0 · options.html 정상
  I) 360×800 / 390 터치 44px+ · 가로 넘침 0 · 콘솔 오류 0 · 금지 문구(페이히어·할인·부가세 제외) 0

사용:
    python3 scripts/verify-care-pay-rcpt-20261227.py --shots /workspace/shots/care-pay-rcpt-20261227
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
PORT = int(os.environ.get("BEO_CARE_PAY_PORT", "8898"))
SHOTS_DEFAULT = "/workspace/shots/care-pay-rcpt-20261227"

CASE_NAME = "고객A"
CASE_PHONE = "010-0000-0000"
CASE_P4 = "0000"
SAMPLE_AMT = 3200000
SAMPLE_DP = 640000
SAMPLE_BL = 2560000
TOKEN_PAID = "b" * 32
CONTRACT_ID = "20261225-BBBB22"
ACCOUNT_NO = "기업은행 301-115608-04-019"

Q_PAID = "bbbb2222-3333-4444-5555-666677778888"

SIM_SPEC = {
    "model": "ss", "w": 1300, "d": 2000,
    "ab": "beige", "sl": "oak", "sp": "back",
    "light": "cob", "lt": "4000",
    "win": "none", "wp": "right", "pr": "none",
    "door": "right", "hg": "right", "fl": "oak",
}

ORDER_PAID = {
    "order_no": "BEO 2026.12.25",
    "name": CASE_NAME,
    "phone_masked": "010-****-0000",
    "created_at": "2026-12-25T05:10:00+00:00",
    "status": "reserved",
    "booth_type": "슈퍼싱글",
    "brand": "[신규부스] 슈퍼싱글",
    "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
    "region": "테스트시 테스트구", "floor": "5층", "elevator": "없음",
    "desired_date": "",
    "memo": ("[진행] 예약확정\n[설치일] 2027-01-05 오전\n"
             "[금액] 공급가액 2,909,091 · 합계 3,200,000 · 계약금 640,000\n"
             "[결제·증빙] 계좌입금\n[케어1] 2026-12-25 15:00\n[케어2] 2026-12-27 10:20\n"
             "[SIM_SPEC] " + json.dumps(SIM_SPEC, ensure_ascii=False)),
    "sim": SIM_SPEC,
    "link_3d": "configurator.html?sim=1&w=1300&d=2000&gr=single&from=care",
    "phone_checked": True,
}

MOCK_QUOTES = [
    {
        "id": Q_PAID,
        "customer_name": CASE_NAME,
        "customer_phone": CASE_PHONE,
        "booth_type": "슈퍼싱글",
        "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1300, "depth_mm": 2000, "height_mm": None,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "5", "to_elevator": "없음",
        "status": "contacted",
        "created_at": "2026-12-25T05:10:00+00:00",
        "memo": ("[진행] 예약확정\n[설치일] 2027-01-05 오전\n"
                 "[금액] 공급가액 2,909,091 합계 3,200,000 계약금 640,000\n"
                 "[결제·증빙] 계좌입금\n[케어1] 2026-12-25 15:00\n[케어2] 2026-12-27 10:20\n"
                 "[SIM_SPEC] " + json.dumps(SIM_SPEC, ensure_ascii=False) + "\n"
                 "실측 1,800/1,818 · 외고 1,750 · 문 위 여백 70 · 문 폭 600"),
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
                rec["supabase"].append("relocation_admin:" + str(payload.get("p_action", "")))
                return
            if "/rest/v1/rpc/care_admin" in u:
                act = payload.get("p_action")
                if act == "state":
                    data = {"ok": True, "orders": [{
                        "id": Q_PAID, "token": TOKEN_PAID, "token_at": "2026-12-25T06:00:00+00:00",
                        "phone4": True, "has_3d": True, "inquiries_new": 0, "inquiries_all": 0, "last_inquiry_at": None,
                    }]}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": []}
                else:
                    data = {"ok": True}
                route.fulfill(status=200, content_type="application/json", body=json.dumps(data))
                rec["supabase"].append("care_admin:" + str(act))
                return
            if "/rest/v1/rpc/get_customer_care" in u:
                p4 = str(payload.get("p_phone4") or "")
                tok = str(payload.get("p_token") or "")
                if tok != TOKEN_PAID:
                    data = {"ok": False, "error": "not_found"}
                elif not p4:
                    data = {"ok": False, "error": "need_phone4"}
                elif p4 != CASE_P4:
                    data = {"ok": False, "error": "bad_phone4"}
                else:
                    data = {"ok": True, "order": ORDER_PAID, "inquiries": []}
                route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
                rec["supabase"].append("get_customer_care")
                return
            route.fulfill(status=200, content_type="application/json", body="{}")
            return
        rec["blocked"].append(u[:120])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


INIT_JS = """
try { localStorage.setItem('beo_relocation_admin_key', 'test-admin-key'); } catch (e) {}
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


def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


def small_targets(pg, selector):
    return pg.evaluate("""(sel) => {
      const out = [];
      document.querySelectorAll(sel).forEach(function (e) {
        if (e.closest('[hidden]') || e.closest('[inert]') || e.hidden) return;
        const r = e.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        const cs = getComputedStyle(e);
        if (cs.visibility === 'hidden' || cs.display === 'none') return;
        if (r.height < 43.5) out.push({ t: (e.textContent || e.getAttribute('aria-label') || '').trim().slice(0, 18), h: Math.round(r.height) });
      });
      return out;
    }""", selector)


def in_card(pg, qid, sel):
    return pg.locator(f'[data-cid="{qid}"] {sel}')


def decode_code(pg, code):
    return pg.evaluate("""(code) => {
      const d = BEOOption.decode(code); if (!d) return null;
      return { kind: d.kind, n: d.contract.n, id: d.contract.id, amt: d.contract.amt, at: d.at,
               pay: d.sel ? d.sel.pay : null, rcpt: d.sel ? d.sel.rcpt : null,
               rcptNote: d.sel ? d.sel.rcptNote : null,
               hasPayKey: d.sel ? Object.prototype.hasOwnProperty.call(d.sel, 'pay') : false,
               selRaw: d.sel ? JSON.stringify(d.sel) : '' };
    }""", code)


def code_of(url):
    """?r= 결과 코드만 뽑는다(없으면 ?c=)."""
    from urllib.parse import urlparse, parse_qs
    q = parse_qs(urlparse(url).query)
    return (q.get("r") or q.get("c") or [""])[0]


def build_legacy_code(pg, code):
    """결제·증빙 필드(pay·rcpt·rcptNote)가 없던 구형 결과 코드를 만든다 — 하위 호환 회귀용."""
    return pg.evaluate("""(code) => {
      const dec = BEOOption.decode(code);
      const c = dec.contract;
      const s = Object.assign({}, dec.sel);
      delete s.pay; delete s.rcpt; delete s.rcptNote;
      const o = Object.assign({}, c, { v: 1, t: 'r', s: s, at: dec.at });
      const bytes = new TextEncoder().encode(JSON.stringify(o));
      let bin = '';
      for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
      return btoa(bin).replace(/\\+/g, '-').replace(/\\//g, '_').replace(/=+$/, '');
    }""", code)


def open_client(browser, url):
    ctx, pg, rec = new_page(browser, 390, 844)
    pg.goto(url, wait_until="load")
    time.sleep(0.4)
    pg.fill("#p4", CASE_P4)
    pg.click("#p4go")
    time.sleep(1.0)
    return ctx, pg, rec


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

        # ================= 사전: care-admin 에서 올인원 링크(?token&c) 만들기 =================
        ctx, pg, rec = new_page(browser, 390, 844)
        pg.goto(base + "care-admin.html", wait_until="load")
        pg.wait_for_selector('[data-kpi="paid"]', timeout=8000)
        time.sleep(0.4)
        pg.click('[data-kpi="paid"]'); time.sleep(0.3)
        pg.click(f'[data-fold="{Q_PAID}"]'); time.sleep(0.4)
        in_card(pg, Q_PAID, "[data-allincopy]").click(); time.sleep(0.4)
        link_c = pg.evaluate("() => window.__lastCopy || ''")
        check("0A care-admin 올인원 링크(?token&c) 생성", "care-beta.html?token=" + TOKEN_PAID in link_c and "&c=" in link_c,
              f"길이 {len(link_c)}")

        # ================= A) care-beta 390 편집 — 결제·증빙 섹션 =================
        ctx2, pg2, rec2 = open_client(browser, link_c)
        check("A0 고객 화면 열림 — 콘솔 오류 0 · 390 넘침 0",
              pg2.evaluate("() => document.documentElement.getAttribute('data-care-loaded') === '1'")
              and overflow(pg2) == 0 and not rec2["console"] and not rec2["pageerror"],
              f"err={rec2['console'][:2]} {rec2['pageerror'][:2]}")
        check("A1 「STEP 04 · 결제 · 증빙 방법」 섹션 — 추가 요청 아래 · 하단 안내 문구 위",
              pg2.locator("#aiPaySection").count() == 1 and pg2.locator("#aiPaySection").is_visible()
              and pg2.evaluate("""() => {
                const pay = document.getElementById('aiPaySection');
                const req = document.getElementById('aiRequestSection');
                const note = document.querySelector('.ainline-note');
                return !!(pay && req && note) && (req.compareDocumentPosition(pay) & Node.DOCUMENT_POSITION_FOLLOWING) > 0
                  && (pay.compareDocumentPosition(note) & Node.DOCUMENT_POSITION_FOLLOWING) > 0
                  && document.getElementById('aiBody').lastElementChild === note;
              }"""))
        pay_txt = pg2.inner_text("#aiPaySection").replace("\n", " ")
        check("A2 계좌입금·카드결제 2장 카드 · 「부가세 포함 같은 금액」 안내",
              "계좌입금" in pay_txt and "카드결제" in pay_txt and "부가세 포함 같은 금액" in pay_txt
              and pg2.locator('#aiPaySection [data-act="pay"]').count() == 2
              and all(x in pay_txt for x in ["부가세 포함", "기업은행 계좌로 입금", "스마트스토어 결제 링크"]), pay_txt[:160])
        check("A3 기본 — 계좌입금 선택 · 계좌 패널 펼침 · 카드 패널 접힘(inert)",
              pg2.get_attribute('#aiPaySection [data-act="pay"][data-v="bank"]', "aria-pressed") == "true"
              and pg2.get_attribute('#aiPaySection [data-act="pay"][data-v="card"]', "aria-pressed") == "false"
              and pg2.get_attribute("#aiPayBank", "data-open") == "true"
              and pg2.get_attribute("#aiPayCard", "data-open") == "false"
              and pg2.evaluate("() => document.getElementById('aiPayBank').hasAttribute('inert') === false && document.getElementById('aiPayCard').hasAttribute('inert') === true"),
              pg2.evaluate("() => ({ bankH: Math.round(document.getElementById('aiPayBank').getBoundingClientRect().height), cardH: Math.round(document.getElementById('aiPayCard').getBoundingClientRect().height) })"))
        check("A4 증빙 3택(세금계산서 · 현금영수증 · 미발행) · 기본 미선택",
              [pg2.inner_text(f'#aiPaySection [data-act="rcpt"][data-v="{v}"]').strip() for v in ("tax", "cash", "none")] == ["세금계산서", "현금영수증", "미발행"]
              and pg2.locator('#aiPaySection [data-act="rcpt"][aria-pressed="true"]').count() == 0
              and "선택 안 하셔도 됩니다" in pg2.inner_text("#aiPaySection"))
        check("A5 입금 계좌 안내 — 기업은행 301-115608-04-019 (예금주 베오방음) · 한 줄에 다 보임",
              ACCOUNT_NO in pg2.inner_text("#aiPayBank") and "예금주 베오방음" in pg2.inner_text("#aiPayBank")
              and pg2.evaluate("""() => {
                const n = document.querySelector('.aipay-acct-n'), b = document.querySelector('.aipay-acct');
                if (!n || !b) return false;
                const rn = n.getBoundingClientRect(), rb = b.getBoundingClientRect();
                return n.scrollWidth <= n.clientWidth + 1 && rn.right <= rb.right + 0.5 && rn.left >= rb.left - 0.5;
              }"""))
        pg2.click('#aiPaySection [data-act="copyAcct"]'); time.sleep(0.25)
        check("A6 계좌 복사 → 기업은행 301-115608-04-019", pg2.evaluate("() => window.__lastCopy || ''") == ACCOUNT_NO,
              pg2.evaluate("() => window.__lastCopy || ''"))

        # ================= B) 계좌입금 → 세금계산서 =================
        pg2.click('#aiPaySection [data-act="rcpt"][data-v="tax"]'); time.sleep(0.35)
        check("B1 세금계산서 선택 → 선택 표시 · 회사명·받을 메일 선택 입력 열림",
              pg2.get_attribute('#aiPaySection [data-act="rcpt"][data-v="tax"]', "aria-pressed") == "true"
              and pg2.locator("#aiRcptNote").is_visible()
              and "회사명 · 받을 메일" in pg2.inner_text("#aiRcptDetail"), pg2.inner_text("#aiRcptDetail")[:120])
        tax_hint = pg2.inner_text("#aiRcptDetail")
        check("B2 세금계산서 안내 — 「사업자등록증은 문자로 보내 주시면 됩니다」 · 번호는 적지 않도록 안내",
              "사업자등록증은 문자로 보내 주시면 됩니다" in tax_hint and "사업자등록번호·휴대폰 번호는 적지 않으셔도 됩니다" in tax_hint)
        tax_note = "○○상사 · bill@example.com"
        pg2.fill("#aiRcptNote", tax_note); time.sleep(0.25)
        check("B3 메모 입력 → 경고 숨김 · 로컬 저장(beo-opt-sel-v1)",
              pg2.evaluate("() => document.getElementById('aiRcptNoteWarn').hidden === true")
              and json.loads(pg2.evaluate(f"() => localStorage.getItem('beo-opt-sel-v1:{CONTRACT_ID}')") or "{}").get("sel", {}).get("rcptNote") == tax_note)
        pg2.locator("#aiPaySection").scroll_into_view_if_needed(); time.sleep(2.3)  # 토스트 사라진 뒤 캡처
        pg2.screenshot(path=shot("01_pay_rcpt_bank_tax_390.png"))

        pg2.click("#aiBtnDone"); time.sleep(0.5)
        sheet_txt = pg2.inner_text("#aiSheetIn").replace("\n", " ")
        check("B4 확인 시트 — 「결제 · 증빙」 1줄 요약 「계좌입금 · 세금계산서 (○○상사 · bill@example.com)」",
              "결제 · 증빙" in sheet_txt and f"계좌입금 · 세금계산서 ({tax_note})" in sheet_txt, sheet_txt[:220])
        res_tax = pg2.input_value("#aiSheetUrl")
        dec_tax = decode_code(pg2, code_of(res_tax))
        check("B5 결과 코드 ?r= — s.pay=bank · s.rcpt=tax · s.rcptNote · 연락처·주소 없음",
              dec_tax and dec_tax["kind"] == "result" and dec_tax["pay"] == "bank" and dec_tax["rcpt"] == "tax"
              and dec_tax["rcptNote"] == tax_note and "010" not in res_tax and "0000-0000" not in res_tax and "테스트시" not in res_tax,
              json.dumps({k: dec_tax.get(k) for k in ("pay", "rcpt", "rcptNote")}, ensure_ascii=False) if dec_tax else "null")
        sms_href = pg2.get_attribute("#aiSheetIn a[data-allin-sms]", "href") or ""
        sms_body = unquote(sms_href.split("body=")[1]) if "body=" in sms_href else ""
        check("B6 확인 시트 문자 초안 — 「결제·증빙: 계좌입금 · 세금계산서 (…)」 한 줄",
              "결제·증빙: 계좌입금 · 세금계산서 (" + tax_note + ")" in sms_body and "선택 링크: " in sms_body,
              sms_body.replace("\n", " | ")[:180])
        for _k in ("1", "2", "3", "4"):
            pg2.check(f'#aiFinalCheck input[data-conf="{_k}"]')
        time.sleep(0.2)
        pg2.click("#aiSheetCopy"); time.sleep(0.3)
        check("B7 결과 링크 복사 = 시트 링크", pg2.evaluate("() => window.__lastCopy || ''") == res_tax)
        pg2.click('[data-aisheet="close"]'); time.sleep(0.3)

        # ================= C) 결과 링크(?r=) 완료 화면 =================
        ctx3, pg3, rec3 = open_client(browser, res_tax)
        check("C1 결과 링크 열림 — 오류 0 · 390 넘침 0",
              pg3.evaluate("() => document.documentElement.getAttribute('data-care-loaded') === '1'") and overflow(pg3) == 0
              and not rec3["console"] and not rec3["pageerror"], str(rec3["console"][:2] + rec3["pageerror"][:2]))
        res_txt = pg3.inner_text("#aiOptMount").replace("\n", " ")
        check("C2 「제작 요청 완료」 화면 — 결제 · 증빙 1줄 요약 표시",
              "제작 요청 완료" in res_txt and pg3.locator("#aiOptMount .aires-pay").count() == 1
              and f"계좌입금 · 세금계산서 ({tax_note})" in pg3.inner_text("#aiOptMount .aires-pay"),
              pg3.inner_text("#aiOptMount .aires-pay").replace("\n", " ") if pg3.locator("#aiOptMount .aires-pay").count() else "none")
        res_sms = unquote((pg3.get_attribute("#aiOptMount a[data-allin-sms]", "href") or "").split("body=")[1]) if "body=" in (pg3.get_attribute("#aiOptMount a[data-allin-sms]", "href") or "") else ""
        check("C3 결과 화면 문자 초안에도 「결제·증빙」 한 줄", ("결제·증빙: 계좌입금 · 세금계산서 (" + tax_note + ")") in res_sms,
              res_sms.replace("\n", " | ")[:160])
        pg3.click('#aiOptMount [data-act="editAgain"]'); time.sleep(0.9)
        check("C4 선택 수정하기 → 편집 복귀 · 계좌입금·세금계산서·메모 유지",
              pg3.locator("#aiPaySection").count() == 1
              and pg3.get_attribute('#aiPaySection [data-act="pay"][data-v="bank"]', "aria-pressed") == "true"
              and pg3.get_attribute('#aiPaySection [data-act="rcpt"][data-v="tax"]', "aria-pressed") == "true"
              and pg3.input_value("#aiRcptNote") == tax_note and "&r=" not in pg3.url,
              pg3.url[-70:])
        ctx3.close()

        # ================= D) 계좌입금 → 현금영수증 + 개인정보 제거 =================
        pg2.click('#aiPaySection [data-act="rcpt"][data-v="cash"]'); time.sleep(0.35)
        check("D1 현금영수증 선택 — 안내 「휴대폰 번호 · 사업자번호는 문자로 알려 주시면 됩니다」 · 세금계산서 메모 비움",
              pg2.get_attribute('#aiPaySection [data-act="rcpt"][data-v="cash"]', "aria-pressed") == "true"
              and "휴대폰 번호 · 사업자번호는 문자로 알려 주시면 됩니다" in pg2.inner_text("#aiRcptDetail")
              and pg2.input_value("#aiRcptNote") == "", pg2.inner_text("#aiRcptDetail")[:120])
        pg2.fill("#aiRcptNote", "지출증빙 010-1234-5678 123-45-67890"); time.sleep(0.3)
        check("D2 휴대폰·사업자번호 입력 → 링크에 담지 않도록 제거 + 경고 문구 표시",
              pg2.evaluate("() => document.getElementById('aiRcptNoteWarn').hidden === false")
              and "문자로 보내 주시면 됩니다" in pg2.inner_text("#aiRcptNoteWarn")
              and json.loads(pg2.evaluate(f"() => localStorage.getItem('beo-opt-sel-v1:{CONTRACT_ID}')") or "{}").get("sel", {}).get("rcptNote") == "지출증빙",
              pg2.evaluate(f"() => (JSON.parse(localStorage.getItem('beo-opt-sel-v1:{CONTRACT_ID}')||'{{}}').sel||{{}}).rcptNote"))
        pg2.locator("#aiRcptNote").blur(); time.sleep(0.25)
        check("D3 입력칸에서 번호 제거 — 「지출증빙」만 남음", pg2.input_value("#aiRcptNote") == "지출증빙", pg2.input_value("#aiRcptNote"))
        pg2.click("#aiBtnDone"); time.sleep(0.5)
        sheet_cash = pg2.inner_text("#aiSheetIn").replace("\n", " ")
        res_cash = pg2.input_value("#aiSheetUrl")
        dec_cash = decode_code(pg2, code_of(res_cash))
        check("D4 확인 시트 — 「계좌입금 · 현금영수증 (지출증빙)」",
              "계좌입금 · 현금영수증 (지출증빙)" in sheet_cash, sheet_cash[:180])
        check("D5 결과 코드 ?r= — s.rcpt=cash · s.rcptNote=지출증빙 · 링크에 010·사업자번호 0건",
              dec_cash and dec_cash["pay"] == "bank" and dec_cash["rcpt"] == "cash" and dec_cash["rcptNote"] == "지출증빙"
              and "010" not in dec_cash["selRaw"] and "1234" not in dec_cash["selRaw"] and "67890" not in dec_cash["selRaw"]
              and "010" not in res_cash,
              json.dumps({k: dec_cash.get(k) for k in ("pay", "rcpt", "rcptNote")}, ensure_ascii=False) if dec_cash else "null")
        pg2.click('[data-aisheet="close"]'); time.sleep(0.3)

        # ================= E) 카드결제 =================
        pg2.click('#aiPaySection [data-act="pay"][data-v="card"]'); time.sleep(0.6)
        h_card = pg2.evaluate("""() => ({
          bankH: Math.round(document.getElementById('aiPayBank').getBoundingClientRect().height),
          cardH: Math.round(document.getElementById('aiPayCard').getBoundingClientRect().height),
          bankOpen: document.getElementById('aiPayBank').getAttribute('data-open'),
          cardOpen: document.getElementById('aiPayCard').getAttribute('data-open'),
          bankInert: document.getElementById('aiPayBank').hasAttribute('inert'),
          cardInert: document.getElementById('aiPayCard').hasAttribute('inert'),
          det: (document.getElementById('aiRcptDetail') || {}).innerHTML || ''
        })""")
        check("E1 카드결제 선택 → 증빙 패널 부드럽게 접힘(높이 0 · inert) · 카드 안내 펼침",
              h_card["bankOpen"] == "false" and h_card["cardOpen"] == "true"
              and h_card["bankH"] == 0 and h_card["bankInert"] and not h_card["cardInert"]
              and h_card["cardH"] > 20 and h_card["det"] == ""
              and pg2.get_attribute('#aiPaySection [data-act="pay"][data-v="card"]', "aria-pressed") == "true"
              and pg2.get_attribute('#aiPaySection [data-act="pay"][data-v="bank"]', "aria-pressed") == "false",
              json.dumps({k: h_card[k] for k in ("bankH", "cardH", "bankOpen", "cardOpen", "bankInert", "cardInert")}, ensure_ascii=False))
        card_txt = pg2.inner_text("#aiPayCard").replace("\n", " ")
        check("E2 카드결제 안내 — 「요청 주시면 확정 사양에 맞춘 스마트스토어 결제 링크를 문자로 보내드립니다」 · 네이버페이 · 페이히어 0건",
              "요청 주시면 확정 사양에 맞춘 스마트스토어 결제 링크를 문자로 보내드립니다" in card_txt
              and "네이버페이" in card_txt and "페이히어" not in card_txt and "부가세 포함" in card_txt, card_txt[:200])
        pg2.locator("#aiPaySection").scroll_into_view_if_needed(); time.sleep(0.3)
        pg2.screenshot(path=shot("02_pay_card_390.png"))

        pg2.click("#aiBtnDone"); time.sleep(0.5)
        sheet_card = pg2.inner_text("#aiSheetIn").replace("\n", " ")
        res_card = pg2.input_value("#aiSheetUrl")
        dec_card = decode_code(pg2, code_of(res_card))
        check("E3 카드결제 확인 시트 — 「카드결제 · 스마트스토어 결제 링크 안내 필요」",
              "결제 · 증빙" in sheet_card and "카드결제 · 스마트스토어 결제 링크 안내 필요" in sheet_card, sheet_card[:180])
        check("E4 결과 코드 ?r= — s.pay=card · s.rcpt='' · s.rcptNote='' (증빙 필드 비움)",
              dec_card and dec_card["pay"] == "card" and dec_card["rcpt"] == "" and dec_card["rcptNote"] == "",
              json.dumps({k: dec_card.get(k) for k in ("pay", "rcpt", "rcptNote")}, ensure_ascii=False) if dec_card else "null")
        for _k in ("1", "2", "3", "4"):
            pg2.check(f'#aiFinalCheck input[data-conf="{_k}"]')
        time.sleep(0.2)
        pg2.click("#aiSheetCopy"); time.sleep(0.3)
        ctx4, pg4, rec4 = open_client(browser, res_card)
        check("E5 카드결제 결과 화면 — 「카드결제 · 스마트스토어 결제 링크 안내 필요」 · 오류 0",
              pg4.locator("#aiOptMount .aires-pay").count() == 1
              and "카드결제 · 스마트스토어 결제 링크 안내 필요" in pg4.inner_text("#aiOptMount .aires-pay")
              and not rec4["console"] and not rec4["pageerror"] and overflow(pg4) == 0,
              pg4.inner_text("#aiOptMount .aires-pay").replace("\n", " ") if pg4.locator("#aiOptMount .aires-pay").count() else "none")
        ctx4.close()
        pg2.click('[data-aisheet="close"]'); time.sleep(0.3)

        # ================= F) 카드결제 → 계좌입금 복귀 =================
        pg2.click('#aiPaySection [data-act="pay"][data-v="bank"]'); time.sleep(0.6)
        check("F1 계좌입금으로 되돌아오면 직전 증빙(현금영수증 · 지출증빙)을 기억해 되살림",
              pg2.get_attribute("#aiPayBank", "data-open") == "true"
              and pg2.get_attribute('#aiPaySection [data-act="rcpt"][data-v="cash"]', "aria-pressed") == "true"
              and pg2.input_value("#aiRcptNote") == "지출증빙"
              and pg2.evaluate("() => document.getElementById('aiPayBank').hasAttribute('inert') === false"),
              pg2.input_value("#aiRcptNote"))

        # ================= G) care-admin 결과 붙여넣기 배지 =================
        pg.bring_to_front()
        def paste_result(url):
            box = in_card(pg, Q_PAID, '[data-optimport="' + Q_PAID + '"]')
            if box.count() == 0 or not box.is_visible():
                pg.click('[data-kpi="paid"]'); time.sleep(0.25)
                if in_card(pg, Q_PAID, ".optbox.allinbox").count() == 0 or not in_card(pg, Q_PAID, ".optbox.allinbox").is_visible():
                    pg.click(f'[data-fold="{Q_PAID}"]'); time.sleep(0.3)
            det_p = in_card(pg, Q_PAID, "[data-optres]")
            if det_p.count() and not det_p.evaluate("e => e.open"):
                det_p.locator("summary").click(); time.sleep(0.25)
            box = in_card(pg, Q_PAID, '[data-optimport="' + Q_PAID + '"]')
            box.fill(url); time.sleep(0.7)
            if in_card(pg, Q_PAID, ".opt-rpay").count() == 0 and in_card(pg, Q_PAID, "[data-optresult]").count() == 0:
                in_card(pg, Q_PAID, "[data-optload]").click(); time.sleep(0.5)

        paste_result(res_tax)
        adm_tax = in_card(pg, Q_PAID, ".opt-rpay")
        adm_tax_txt = adm_tax.inner_text().replace("\n", " ") if adm_tax.count() else ""
        check("G1 결과 붙여넣기 — 배지 「결제 방법: 계좌입금」 · 「증빙: 세금계산서 · ○○상사 · bill@example.com」 · 「확인: 사업자등록증은 문자로 확인」",
              adm_tax.count() == 1 and "결제 방법: 계좌입금" in adm_tax_txt and f"증빙: 세금계산서 · {tax_note}" in adm_tax_txt
              and "확인: 사업자등록증은 문자로 확인" in adm_tax_txt, adm_tax_txt[:160])
        pg.locator(f'[data-cid="{Q_PAID}"] .opt-rpay').scroll_into_view_if_needed(); time.sleep(0.25)
        pg.screenshot(path=shot("03_admin_pay_badges_390.png"))

        paste_result(res_card)
        adm_card = in_card(pg, Q_PAID, ".opt-rpay")
        adm_card_txt = adm_card.inner_text().replace("\n", " ") if adm_card.count() else ""
        check("G2 카드결제 결과 붙여넣기 — 배지 「결제 방법: 카드결제 (스마트스토어 결제 링크 안내 필요)」",
              adm_card.count() == 1 and "결제 방법: 카드결제 (스마트스토어 결제 링크 안내 필요)" in adm_card_txt, adm_card_txt[:160])
        paste_result(res_cash)
        adm_cash = in_card(pg, Q_PAID, ".opt-rpay")
        adm_cash_txt = adm_cash.inner_text().replace("\n", " ") if adm_cash.count() else ""
        check("G3 현금영수증 결과 붙여넣기 — 배지 「증빙: 현금영수증 · 지출증빙」 · 「확인: 현금영수증 번호는 문자로 확인」",
              adm_cash.count() == 1 and "증빙: 현금영수증 · 지출증빙" in adm_cash_txt
              and "확인: 현금영수증 번호는 문자로 확인" in adm_cash_txt, adm_cash_txt[:160])
        # 발주·도면 메모에도 결제·증빙 한 줄
        in_card(pg, Q_PAID, "[data-optmemo]").click(); time.sleep(0.3)
        memo_txt = pg.evaluate("() => window.__lastCopy || ''")
        check("G4 발주·도면 메모 복사에 「결제·증빙: 계좌입금 · 현금영수증 (지출증빙)」 포함",
              "결제·증빙: 계좌입금 · 현금영수증 (지출증빙)" in memo_txt, memo_txt[-140:].replace("\n", " | "))

        # ================= H) 구형 ?r= 결과 코드 하위 호환 =================
        legacy = build_legacy_code(pg2, code_of(res_tax))
        raw_keys = pg2.evaluate("""(code) => {
          let b = code.replace(/-/g, '+').replace(/_/g, '/');
          while (b.length % 4) b += '=';
          const bytes = Uint8Array.from(atob(b), c => c.charCodeAt(0));
          const o = JSON.parse(new TextDecoder().decode(bytes));
          return { hasPay: Object.prototype.hasOwnProperty.call(o.s, 'pay'),
                   hasRcpt: Object.prototype.hasOwnProperty.call(o.s, 'rcpt'),
                   hasNote: Object.prototype.hasOwnProperty.call(o.s, 'rcptNote'), t: o.t };
        }""", legacy)
        dec_leg = decode_code(pg2, legacy)
        check("H1 구형 결과 코드 생성 — 원본 JSON s 에 pay·rcpt·rcptNote 키 없음 · decode 시 '' 로 읽힘",
              dec_leg and dec_leg["kind"] == "result" and raw_keys["t"] == "r"
              and not raw_keys["hasPay"] and not raw_keys["hasRcpt"] and not raw_keys["hasNote"]
              and dec_leg["pay"] == "" and dec_leg["rcpt"] == "" and dec_leg["rcptNote"] == "",
              json.dumps(raw_keys, ensure_ascii=False) + " / " + json.dumps({k: dec_leg.get(k) for k in ("pay", "rcpt", "rcptNote")}, ensure_ascii=False) if dec_leg else "null")
        legacy_url = base + "care-beta.html?token=" + TOKEN_PAID + "&r=" + legacy
        ctx5, pg5, rec5 = open_client(browser, legacy_url)
        check("H2 구형 ?r= care-beta 열림 — 오류 0 · 「제작 요청 완료」 · 결제·증빙 요약 없음",
              pg5.evaluate("() => document.documentElement.getAttribute('data-care-loaded') === '1'") and overflow(pg5) == 0
              and not rec5["console"] and not rec5["pageerror"]
              and "제작 요청 완료" in pg5.inner_text("#aiOptMount")
              and pg5.locator("#aiOptMount .aires-pay").count() == 0
              and pg5.locator("#aiOptMount .adesc-row").count() > 0,
              str(rec5["console"][:2] + rec5["pageerror"][:2]))
        ctx5.close()

        paste_result(legacy_url)
        adm_leg_badges = in_card(pg, Q_PAID, ".opt-paybadge").count()
        adm_leg_res = in_card(pg, Q_PAID, "[data-optresult]").count()
        check("H3 구형 결과 붙여넣기 — 결과 표시는 그대로 · 결제·증빙 배지 0개",
              adm_leg_res == 1 and adm_leg_badges == 0 and in_card(pg, Q_PAID, ".opt-rpay").count() == 0,
              f"badges={adm_leg_badges}")
        ctx6, pg6, rec6 = new_page(browser, 390, 844)
        pg6.goto(base + "options.html?r=" + legacy, wait_until="load"); time.sleep(0.6)
        opt_txt = pg6.inner_text("body").replace("\n", " ")
        check("H4 구형 ?r= options.html 열림 — 오류 0 · 「고르신 옵션표」 · 결제·증빙 UI 없음",
              not rec6["console"] and not rec6["pageerror"] and overflow(pg6) == 0
              and "고르신 옵션표" in opt_txt and "스마트스토어" not in opt_txt and "결제 · 증빙" not in opt_txt,
              str(rec6["console"][:2] + rec6["pageerror"][:2]))
        ctx6.close()

        # ================= I) 360×800 · 390 터치 44px · 넘침 0 =================
        ctx7, pg7, rec7 = open_client(browser, link_c)
        ok7 = pg7.evaluate("() => document.documentElement.getAttribute('data-care-loaded') === '1'")
        pg7.locator("#aiPaySection").scroll_into_view_if_needed(); time.sleep(0.3)
        small7 = small_targets(pg7, "#aiPaySection button, #aiPaySection input")
        check("I1 360×800 — 결제·증빙 섹션 열림 · 가로 넘침 0 · 콘솔 오류 0",
              ok7 and overflow(pg7) == 0 and not rec7["console"] and not rec7["pageerror"]
              and pg7.locator("#aiPaySection").count() == 1
              and pg7.evaluate("() => { const s = document.getElementById('aiPaySection'); return s.scrollWidth <= s.clientWidth + 1; }"),
              f"overflow={overflow(pg7)} err={rec7['console'][:2]}")
        check("I2 360×800 — 결제·증빙 버튼 터치 44px 미만 0개", len(small7) == 0, str(small7[:5]))
        pg7.click('#aiPaySection [data-act="rcpt"][data-v="tax"]'); time.sleep(0.35)
        pg7.fill("#aiRcptNote", tax_note); time.sleep(0.25)
        small7b = small_targets(pg7, "#aiPaySection button, #aiPaySection input")
        pg7.click('#aiPaySection [data-act="pay"][data-v="card"]'); time.sleep(0.6)
        check("I3 360×800 — 카드결제 전환 시 접힘·펼침 정상 · 입력칸 포함 터치 44px 미만 0개 · 넘침 0",
              len(small7b) == 0 and pg7.evaluate("() => Math.round(document.getElementById('aiPayBank').getBoundingClientRect().height) === 0")
              and pg7.evaluate("() => document.getElementById('aiPayCard').getBoundingClientRect().height > 20")
              and overflow(pg7) == 0 and pg7.evaluate("() => { const s = document.getElementById('aiPaySection'); return s.scrollWidth <= s.clientWidth + 1; }"),
              f"small={small7b[:4]} overflow={overflow(pg7)}")
        ctx7.close()

        small2 = small_targets(pg2, "#aiPaySection button, #aiPaySection input")
        check("I4 390 편집 화면 — 결제·증빙 버튼 터치 44px 미만 0개 · 390 넘침 0",
              len(small2) == 0 and overflow(pg2) == 0, str(small2[:5]))
        pay_all = pg2.inner_text("#aiPaySection")
        check("I5 금지 문구 0건 — 페이히어 · 할인 · 부가세 제외 · 무상 · 환기",
              all(w not in pay_all for w in ["페이히어", "할인", "제외", "무상", "환기"]) and "부가세 포함" in pay_all)
        check("I6 390 편집 화면 콘솔 오류 0", not rec2["console"] and not rec2["pageerror"],
              str(rec2["console"][:2] + rec2["pageerror"][:2]))

        browser.close()

    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""💳 카드 결제 요청 페이히어 원탭 접수 · admin/care-admin 배지 (2026-12-28) 검증.

로컬 저장소를 http 로 띄우고 Supabase RPC 는 route 에서 모의 응답한다(실제 DB 쓰기 0).
고객명·연락처는 가명(고객A · 010-0000-0000).

  A) 공개 문구·링크 정적 검사 (care-beta.html · care-allin.js · option-select.js)
  B) care-beta(토큰 링크) — 카드 결제 요청 원탭 접수:
     · 질문: 버튼은 <button>(sms: 링크 없음) · DOM·이동·팝업에 sms: 0건
     · care_inquiry_submit payload: [카드 결제 요청] + 구분(계약금) · 금액 · 계약번호 · 고객명
     · 완료 시트 「결제 요청이 접수되었습니다」 + 「페이히어 결제 링크」 + 금액·계약번호
     · 중복 방지: 다시 탭 → 재호출 0 · 새로고침(sessionStorage) → 접수 완료 유지
     · 서버 inquiries 에 이미 접수된 건이 있으면 불러오기만으로 접수 완료 상태
     · 오류(too_many) → 재시도 + 전화 상담 폴백 (sms 0) → 다시 시도 성공
  C) care-beta(토큰 + 계약금 완료) — 잔금 카드 결제 요청 + STEP 04 카드결제 패널
     · 페이히어 문구 · 「잔금 카드·할부 결제 요청하기」 버튼 → care_inquiry_submit(구분: 잔금)
     · 결과 코드 결제 줄 = 「카드결제 · 페이히어 결제 링크 안내 필요」
  D) care-admin — 상단 「카드 결제 요청 1건」 배지 · 문의 카드의 💳 카드 결제 요청 ·
     안내 멘트 복사(계약번호·금액·페이히어 결제 링크 자리 표시자) · 발송 완료(care_admin reply) → 배지 내림
  E) admin.html — 상단 고정 「💳 카드 결제 요청 1건」 배지 → 신규설치 탭 배너 · 복사 · 발송 완료
  F) 360 · 390 · 1280 가로 넘침 0 · 콘솔/페이지 오류 0

사용:
    python3 scripts/verify-care-payhere-20261228.py --out /workspace/deliverables/2026-12-28-feat-care-payhere-request
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import threading
import time

LIB = ["/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu"]
for _l in LIB:
    if os.path.isdir(_l) and _l not in os.environ.get("LD_LIBRARY_PATH", ""):
        os.environ["LD_LIBRARY_PATH"] = _l + ((":" + os.environ["LD_LIBRARY_PATH"]) if os.environ.get("LD_LIBRARY_PATH") else "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_PAYHERE_PORT", "8936"))
TOKEN = "c" * 32
P4 = "0000"
Q_CARE = "dec0de01-0000-4000-8000-000000000001"   # DEMO_TOKEN — 모의 토큰(가명), 실제 고객 토큰 아님
CASE_NAME = "고객A"
CONTRACT_ID = "20261227-DEC0DE"   # Q_CARE(dec0de01…)에서 파생되는 모의 계약번호
CARD_INQ_ID = "11111111-2222-3333-4444-555566667777"

MEMO = ("[등급] 슈퍼싱글 [규격] 1,300 × 2,000 · 외고 1,750 · 문 폭 600 "
        "[문] 정면 · 우경첩 · 우측 구석\n[금액] 공급가액 2,909,091 / 부가세 290,909 / 합계 3,200,000 / 계약금 1,600,000")
MOCK_QUOTES = [{
    "id": Q_CARE, "customer_name": CASE_NAME, "customer_phone": "010-0000-0000",
    "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
    "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
    "from_region": "", "from_floor": "", "from_elevator": "",
    "to_region": "서울시 예시구 예시동", "to_floor": "", "to_elevator": "",
    "status": "contacted", "created_at": "2026-12-27T09:15:15+00:00", "memo": MEMO,
}]
ORDER_CARE = {
    "order_no": "BEO 2026.12.27", "name": CASE_NAME, "phone_masked": "010-****-0000",
    "created_at": "2026-12-27T09:15:15+00:00", "status": "contacted",
    "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
    "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
    "region": "서울시 예시구 예시동", "floor": "", "elevator": "", "desired_date": None,
    "memo": "[진행]상담중\n[문] 정면 · 우경첩 · 우측 구석\n[금액]공급가액 2,909,091 / 부가세 290,909 / 합계 3,200,000 / 계약금 1,600,000",
    "sim": {}, "link_3d": "", "phone_checked": True,
}
CARD_INQ_MSG = "\n".join([
    "[카드 결제 요청]", "구분: 계약금", "금액: 1,600,000원",
    "계약번호: " + CONTRACT_ID, "고객명: " + CASE_NAME,
    "결제 방법: 카드·할부 · 페이히어 결제 링크 요청",
])
INQ_SERVER_LIST = [{
    "id": "55555555-6666-7777-8888-999900001111", "quote_id": Q_CARE, "customer_name": CASE_NAME,
    "customer_phone": "010-0000-0000", "message": CARD_INQ_MSG, "status": "new", "reply": None,
    "replied_at": None, "created_at": "2026-12-27T18:21:00+00:00",
}]
INQ_CARE_LIST = [{
    "id": CARD_INQ_ID, "quote_id": Q_CARE, "customer_name": CASE_NAME,
    "customer_phone": "010-0000-0000", "message": CARD_INQ_MSG, "status": "new", "reply": None,
    "replied_at": None, "created_at": "2026-12-27T18:21:00+00:00",
}]

CONTRACT_UNPAID = {
    "id": CONTRACT_ID, "n": CASE_NAME, "g": "single", "w": 1300, "d": 2000, "h": 1750, "dw": 600,
    "amt": 3200000, "dp": 1600000, "bl": 1600000, "dep": 0, "dd": "", "nt": "",
    "ds": "front", "da": "right", "hg": "right", "df": 1,
}
CONTRACT_PAID = dict(CONTRACT_UNPAID, dep=1, dd="2026-12-28")

PASS, FAIL, RESULTS = [], [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    RESULTS.append({"name": name, "ok": bool(cond), "detail": str(detail)[:400]})
    print(("PASS  " if cond else "FAIL  ") + name + ("  — " + str(detail)[:300] if detail != "" else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def new_ctl():
    return {
        "submit_mode": "ok",          # ok | too_many | http500
        "submit_calls": [],
        "next_id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
        "submit_at": "2026-12-27T18:40:00+00:00",
        "get_inquiries": [],          # get_customer_care 가 돌려줄 inquiries
        "need_p4_only": False,
        "care_inq": [dict(x) for x in INQ_CARE_LIST],
        "reply_calls": [],
        "rpc": [],
    }


def make_route(rec, ctl):
    def handler(route, request):
        u = request.url
        if "127.0.0.1" in u or "localhost" in u:
            route.continue_()
            return
        if "supabase.co" in u:
            payload = {}
            try:
                payload = json.loads(request.post_data or "{}")
            except Exception:
                pass
            name = u.split("/rest/v1/rpc/")[-1].split("?")[0] if "/rest/v1/rpc/" in u else ""
            ctl["rpc"].append({"name": name, "payload": payload})
            if name == "get_customer_care":
                tok = str(payload.get("p_token") or "")
                p4 = str(payload.get("p_phone4") or "")
                if tok != TOKEN:
                    data = {"ok": False, "error": "not_found"}
                elif not p4:
                    data = {"ok": False, "error": "need_phone4"}
                elif p4 != P4:
                    data = {"ok": False, "error": "bad_phone4"}
                else:
                    data = {"ok": True, "order": ORDER_CARE, "inquiries": ctl["get_inquiries"]}
            elif name == "care_inquiry_submit":
                ctl["submit_calls"].append(payload)
                mode = ctl["submit_mode"]
                if mode == "too_many":
                    data = {"ok": False, "error": "too_many"}
                elif mode == "http500":
                    rec["fail_500"] = rec.get("fail_500", 0) + 1
                    route.fulfill(status=500, content_type="application/json",
                                  body=json.dumps({"message": "boom"}))
                    return
                else:
                    data = {"ok": True, "id": ctl["next_id"], "at": ctl["submit_at"]}
            elif name == "relocation_admin":
                data = {"ok": True, "quotes": MOCK_QUOTES} if payload.get("p_action") == "list" else {"ok": True}
            elif name == "care_admin":
                act = payload.get("p_action")
                if act == "state":
                    data = {"ok": True, "orders": [{
                        "id": Q_CARE, "token": TOKEN, "token_at": "2026-12-27T11:05:08+00:00",
                        "phone4": True, "has_3d": False,
                        "inquiries_new": len([x for x in ctl["care_inq"] if x["status"] == "new"]),
                        "inquiries_all": len(ctl["care_inq"]), "last_inquiry_at": "2026-12-27T18:21:00+00:00",
                    }]}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": ctl["care_inq"]}
                elif act == "reply":
                    p = payload.get("p_payload") or {}
                    ctl["reply_calls"].append(p)
                    for x in ctl["care_inq"]:
                        if x["id"] == p.get("id"):
                            x["reply"] = p.get("reply")
                            x["replied_at"] = "2026-12-27T18:30:00+00:00"
                            x["status"] = "replied"
                    data = {"ok": True}
                else:
                    data = {"ok": True}
            elif name in ("market_admin", "market_admin_v2"):
                data = {"ok": True, "listings": [], "inquiries": []}
            elif name == "market_chat_admin_rooms":
                data = {"ok": True, "rooms": [], "unread": 0}
            elif name == "price_admin":
                data = {"ok": True, "items": []}
            else:
                data = {"ok": True}
            route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
            return
        rec["blocked"].append(u[:120])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


INIT_JS = """
try { localStorage.setItem('beo_relocation_admin_key', 'test-admin-key'); } catch (e) {}
try {
  var c = navigator.clipboard;
  if (c && c.writeText) Object.defineProperty(c, 'writeText', { configurable: true, value: function (t) { window.__lastCopy = String(t); return Promise.resolve(); } });
} catch (e) {}
"""


def new_page(browser, vw, vh, ctl, dsf=2):
    rec = {"console": [], "pageerror": [], "blocked": [], "popups": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=dsf,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    ctx.add_init_script(INIT_JS)
    pg = ctx.new_page()
    pg.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    pg.on("popup", lambda p: rec["popups"].append(p.url))
    pg.route("**/*", make_route(rec, ctl))
    return ctx, pg, rec


def wait_for(fn, timeout=25, step=0.15):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(step)
    return False


def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


def card_code(pg, base):
    pg.goto(base + "care-beta.html", wait_until="load")
    wait_for(lambda: pg.evaluate("!!(window.BEOOption && window.BEOOption.encodeContract)"))
    return pg.evaluate("""(c) => window.BEOOption.encodeContract(c)""", CONTRACT_UNPAID)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/deliverables/2026-12-28-feat-care-payhere-request")
    args = ap.parse_args()
    raw = os.path.join(args.out, "raw")
    os.makedirs(raw, exist_ok=True)

    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"

    def shot(pg, name):
        p = os.path.join(raw, name)
        pg.screenshot(path=p, full_page=False)
        return p

    # ---------- A) 정적 ─----------
    cb = open(os.path.join(ROOT, "care-beta.html"), encoding="utf-8").read()
    cj = open(os.path.join(ROOT, "assets/care-allin.js"), encoding="utf-8").read()
    oj = open(os.path.join(ROOT, "assets/option-select.js"), encoding="utf-8").read()
    check("A1 care-beta.html sms: 0건", "sms:" not in cb, cb.count("sms:"))
    check("A2 care-beta.html 「스마트스토어 결제 링크」 0건", "스마트스토어 결제 링크" not in cb)
    check("A3 care-allin.js 「스마트스토어 결제 링크」 0건", "스마트스토어 결제 링크" not in cj)
    check("A4 care-allin.js 카드결제 패널 = 「페이히어 결제 링크」 · 네이버페이 0건",
          "페이히어 결제 링크로 안내드립니다" in cj and "네이버페이" not in cj)
    check("A5 option-select.js 「페이히어 결제 링크 안내 필요」", "페이히어 결제 링크 안내 필요" in oj and "스마트스토어 결제 링크" not in oj)
    check("A6 care-beta.html 「페이히어 결제 링크」 포함 · 「결제 요청이 접수되었습니다」", "페이히어 결제 링크" in cb and "결제 요청이 접수되었습니다" in cb)
    caj = open(os.path.join(ROOT, "care-admin.html"), encoding="utf-8").read()
    amj = open(os.path.join(ROOT, "admin.html"), encoding="utf-8").read()
    check("A7 care-admin·admin 결제링크 문구 「스마트스토어 결제 링크」 0건",
          "스마트스토어 결제 링크" not in caj and "스마트스토어 결제 링크" not in amj)
    check("A8 실제 스마트스토어 판매 링크 무접촉 (admin.html · index.html · terms.html 보존)",
          all("https://smartstore.naver.com/beosoundproof" in open(os.path.join(ROOT, f), encoding="utf-8").read()
              for f in ("admin.html", "index.html", "terms.html")))
    check("A9 텔레그램 코드 추가 0건 (care-beta·care-allin·care-admin 새 코드에 tg/sendMessage 없음)",
          "api.telegram.org" not in cb and "api.telegram.org" not in cj and "api.telegram.org" not in caj)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader",
                                          "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"])

        # 계약 코드 생성
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        ctx.close()
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + "care-beta.html", wait_until="load")
        wait_for(lambda: pg.evaluate("!!(window.BEOOption && window.BEOOption.encodeContract)"))
        code = pg.evaluate("(c) => window.BEOOption.encodeContract(c)", CONTRACT_UNPAID)
        ctx.close()

        # ---------- B) care-beta(미입금 · 계약금) 토큰 링크 ----------
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + f"care-beta.html?token={TOKEN}&c={code}&p4={P4}", wait_until="load")
        ok = wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(0.5)
        b0 = pg.evaluate("""() => {
          const b = document.getElementById('aiCardReq'), a = document.getElementById('aiAcct');
          const r = b ? b.getBoundingClientRect() : null;
          return { ok: !!b, tag: b ? b.tagName : '', href: b ? b.getAttribute('href') : null,
                   type: b ? b.getAttribute('type') : null, text: b ? b.textContent.trim() : '',
                   h: r ? Math.round(r.height) : 0, vis: !!(a && !a.hidden && r && r.width > 0),
                   lead: (document.getElementById('aiCardReqLead') || {}).textContent || '',
                   smsLinks: document.querySelectorAll('a[href^="sms:"]').length };
        }""")
        check("B1 care-beta 로드 · 카드 결제 요청 버튼 = <button> (sms: href 없음 · 44px+)",
              ok and b0["tag"] == "BUTTON" and b0["href"] is None and b0["type"] == "button"
              and b0["vis"] and b0["h"] >= 44 and b0["text"] == "카드·할부 결제 요청 →", b0)
        check("B2 미입금 고객 — 문구 「카드·할부로 계약금 결제하시겠어요?」 · DOM sms: 링크 0건",
              "계약금" in b0["lead"] and b0["smsLinks"] == 0, b0["lead"])
        pg.evaluate("document.getElementById('aiAcct').scrollIntoView({block:'center'})")
        time.sleep(0.3)
        shot(pg, "after-care-390-acct-before.png")
        pg.click("#aiCardReq")
        shown = wait_for(lambda: pg.evaluate("!document.getElementById('crqModal').hidden"), 10)
        time.sleep(0.3)
        b1 = pg.evaluate("""() => {
          const body = document.getElementById('crqBody');
          const txt = body ? body.innerText : '';
          return { shown: !document.getElementById('crqModal').hidden, title: (document.getElementById('crqTitle') || {}).textContent || '',
                   txt, payhere: txt.includes('페이히어 결제 링크'), smart: txt.includes('스마트스토어'),
                   amount: txt.includes('1,600,000원'), cid: txt.includes('20261227-DEC0DE'),
                   btn: document.getElementById('aiCardReq').textContent.trim(),
                   doneShown: !document.getElementById('aiCardReqDone').hidden,
                   doneTxt: document.getElementById('aiCardReqDone').innerText,
                   url: location.href, smsLinks: document.querySelectorAll('a[href^="sms:"]').length };
        }""")
        check("B3 완료 시트 「결제 요청이 접수되었습니다」 + 「페이히어 결제 링크」 + 계약금 1,600,000원 + 계약번호",
              shown and b1["shown"] and b1["title"] == "결제 요청이 접수되었습니다" and b1["payhere"]
              and not b1["smart"] and b1["amount"] and b1["cid"], b1["txt"][:180])
        sc = ctl["submit_calls"]
        msg0 = (sc[0] or {}).get("p_message", "") if sc else ""
        check("B4 care_inquiry_submit 1회 호출 · payload(p_token·p_phone4·[카드 결제 요청] 태그)",
              len(sc) == 1 and sc[0].get("p_token") == TOKEN and str(sc[0].get("p_phone4")) == P4
              and msg0.startswith("[카드 결제 요청]\n구분: 계약금\n금액: 1,600,000원\n계약번호: " + CONTRACT_ID + "\n고객명: " + CASE_NAME),
              msg0.replace("\n", " | "))
        bad_net = [u for u in rec["blocked"] if u.startswith("sms:") or u.startswith("tel:")]
        check("B5 문자 앱 미호출 (URL 유지 · 팝업 0 · sms: 링크 0 · sms/tel 요청 0)",
              b1["url"].startswith(base) and len(rec["popups"]) == 0 and b1["smsLinks"] == 0 and len(bad_net) == 0,
              (b1["url"][:80], rec["popups"], bad_net[:2]))
        check("B6 접수 후 버튼 「접수 완료 ✓」 · 안내 「계약금 1,600,000원 접수 완료 … 페이히어 결제 링크」",
              b1["btn"] == "접수 완료 ✓" and b1["doneShown"] and "1,600,000원" in b1["doneTxt"] and "페이히어 결제 링크" in b1["doneTxt"], b1["doneTxt"])
        shot(pg, "after-care-390-cardreq-done.png")

        # 중복: 확인 닫고 다시 탭 → 재호출 0, 이미 접수 안내
        pg.click("#crqClose")
        time.sleep(0.25)
        closed = pg.evaluate("document.getElementById('crqModal').hidden")
        pg.click("#aiCardReq")
        time.sleep(0.5)
        b2 = pg.evaluate("""() => ({ shown: !document.getElementById('crqModal').hidden,
          txt: document.getElementById('crqBody').innerText })""")
        check("B7 확인으로 닫힘 · 다시 탭 시 재호출 0 (이미 접수 안내 시트)",
              closed and b2["shown"] and len(ctl["submit_calls"]) == 1 and "이미 접수된 결제 요청입니다" in b2["txt"], b2["txt"][-90:])
        pg.click("#crqClose")
        time.sleep(0.2)

        # 새로고침 (sessionStorage 유지)
        pg.reload(wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(0.5)
        b3 = pg.evaluate("""() => ({ btn: document.getElementById('aiCardReq').textContent.trim(),
          doneShown: !document.getElementById('aiCardReqDone').hidden,
          doneTxt: document.getElementById('aiCardReqDone').innerText,
          lead: (document.getElementById('aiCardReqLead') || {}).textContent || '',
          calls: 0 })""")
        pg.click("#aiCardReq")
        time.sleep(0.4)
        check("B8 새로고침 후에도 접수 완료 유지 (sessionStorage) · 재호출 0",
              b3["btn"] == "접수 완료 ✓" and b3["doneShown"] and "접수" in b3["lead"]
              and len(ctl["submit_calls"]) == 1, b3)
        pg.click("#crqClose")
        ov390 = overflow(pg)
        check("F1 care-beta 390 가로 넘침 0 · 오류 0",
              ov390 <= 0 and not rec["console"] and not rec["pageerror"], (ov390, rec["console"][:2], rec["pageerror"][:2]))
        ctx.close()

        # 서버 inquiries 로 이미 접수된 상태 (새 컨텍스트 · 세션 저장 없음)
        ctl = new_ctl()
        ctl["get_inquiries"] = [{"id": "55555555-6666-7777-8888-999900001111", "at": "2026-12-27T18:21:00+00:00",
                                 "message": CARD_INQ_MSG, "reply": None, "replied_at": None}]
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + f"care-beta.html?token={TOKEN}&c={code}&p4={P4}", wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(0.5)
        b4 = pg.evaluate("""() => ({ btn: document.getElementById('aiCardReq').textContent.trim(),
          doneShown: !document.getElementById('aiCardReqDone').hidden, lead: (document.getElementById('aiCardReqLead')||{}).textContent||'' })""")
        check("B9 서버 inquiries 에 접수 이력이 있으면 불러오기만으로 「접수 완료 ✓」",
              b4["btn"] == "접수 완료 ✓" and b4["doneShown"] and "접수" in b4["lead"], b4)
        ctx.close()

        # 오류(too_many) → 재시도 안내 → 다시 시도 성공
        ctl = new_ctl()
        ctl["submit_mode"] = "too_many"
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + f"care-beta.html?token={TOKEN}&c={code}&p4={P4}", wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(0.5)
        pg.evaluate("document.getElementById('aiAcct').scrollIntoView({block:'center'})")
        pg.click("#aiCardReq")
        wait_for(lambda: pg.evaluate("!document.getElementById('aiCardReqErr').hidden"), 10)
        e1 = pg.evaluate("""() => ({ modal: !document.getElementById('crqModal').hidden,
          err: document.getElementById('aiCardReqErr').innerText,
          tel: !!document.querySelector('#aiCardReqErr a[href^="tel:"]'),
          sms: document.querySelectorAll('a[href^="sms:"]').length,
          btn: document.getElementById('aiCardReq').textContent.trim() })""")
        check("B10 오류(too_many) → 재시도 + 전화 상담 안내(문자 앱 0) · 버튼 원복",
              not e1["modal"] and "다시 시도" in e1["err"] and e1["tel"] and e1["sms"] == 0
              and e1["btn"] == "카드·할부 결제 요청 →", e1)
        shot(pg, "after-care-390-cardreq-error.png")
        ctl["submit_mode"] = "ok"
        pg.click("#aiCardReq")
        ok2 = wait_for(lambda: pg.evaluate("!document.getElementById('crqModal').hidden"), 10)
        check("B11 다시 시도 → 접수 성공 · 호출 2회",
              ok2 and len(ctl["submit_calls"]) == 2 and pg.evaluate("document.getElementById('aiCardReq').textContent.trim()") == "접수 완료 ✓")
        ctx.close()

        # ---------- C) care-beta(계약금 완료 · 잔금) ----------
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + "care-beta.html", wait_until="load")
        wait_for(lambda: pg.evaluate("!!(window.BEOOption && window.BEOOption.encodeContract)"))
        code_paid = pg.evaluate("(c) => window.BEOOption.encodeContract(c)", CONTRACT_PAID)
        pg.goto(base + f"care-beta.html?token={TOKEN}&c={code_paid}&p4={P4}", wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(0.7)
        c0 = pg.evaluate("""() => ({ lead: (document.getElementById('aiCardReqLead')||{}).textContent||'',
          acct: (document.getElementById('aiAcctLab')||{}).textContent||'',
          btn: document.getElementById('aiCardReq').textContent.trim(),
          optMountHidden: document.getElementById('aiOptMount').hidden,
          hasPaySec: !!document.getElementById('aiPaySection') })""")
        check("C1 계약금 완료 고객 — 「잔금을 카드·할부로 결제하시겠어요?」 · SOP 04 패널 표시",
              "잔금" in c0["lead"] and "잔금" in c0["acct"] and c0["hasPaySec"], c0)
        # STEP 04 카드결제 선택
        pg.evaluate("document.getElementById('aiPaySection').scrollIntoView({block:'start'})")
        pg.click('#aiPaySection [data-act="pay"][data-v="card"]')
        time.sleep(0.5)
        c1 = pg.evaluate("""() => {
          const p = document.getElementById('aiPayCard');
          const txt = p ? p.innerText : '';
          const b = document.getElementById('aiPayCardReq');
          return { open: p ? p.getAttribute('data-open') : null, txt,
                   payhere: txt.includes('페이히어 결제 링크로 안내드립니다'), smart: txt.includes('스마트스토어'),
                   btn: b ? b.textContent.trim() : '', vis: !!(b && b.getBoundingClientRect().height > 0) };
        }""")
        check("C2 STEP 04 카드결제 패널 — 페이히어 안내(스마트스토어 0) + 「잔금 카드·할부 결제 요청하기」 버튼",
              c1["open"] == "true" and c1["payhere"] and not c1["smart"] and c1["vis"]
              and "잔금 카드·할부 결제 요청하기" in c1["btn"], c1["txt"][:160])
        pg.evaluate("document.getElementById('aiPayCard').scrollIntoView({block:'center'})")
        time.sleep(0.3)
        shot(pg, "after-care-390-step04-card.png")
        pg.click("#aiPayCardReq")
        ok3 = wait_for(lambda: pg.evaluate("!document.getElementById('crqModal').hidden"), 10)
        time.sleep(0.3)
        c2 = pg.evaluate("""() => ({ title: (document.getElementById('crqTitle')||{}).textContent||'',
          txt: document.getElementById('crqBody').innerText,
          optBtn: (document.getElementById('aiPayCardReq')||{}).textContent.trim(),
          heroBtn: document.getElementById('aiCardReq').textContent.trim() })""")
        sc2 = ctl["submit_calls"]
        msg2 = (sc2[0] or {}).get("p_message", "") if sc2 else ""
        check("C3 STEP 04 버튼 → care_inquiry_submit(구분: 잔금 · 금액 1,600,000원) · 완료 시트",
              ok3 and len(sc2) == 1 and msg2.startswith("[카드 결제 요청]\n구분: 잔금\n금액: 1,600,000원\n")
              and c2["title"] == "결제 요청이 접수되었습니다" and "잔금" in c2["txt"] and "페이히어 결제 링크" in c2["txt"],
              msg2.replace("\n", " | "))
        check("C4 접수 후 STEP 04 버튼·히어로 버튼 모두 접수 완료로 동기화",
              "결제 요청 접수 완료" in c2["optBtn"] and c2["heroBtn"] == "접수 완료 ✓", (c2["optBtn"], c2["heroBtn"]))
        pg.click("#crqClose")
        time.sleep(0.25)
        pl = pg.evaluate("window.BEOOption.payRcptLine({pay:'card'})")
        check("C5 결과 코드 결제 줄 — 「카드결제 · 페이히어 결제 링크 안내 필요」",
              pl == "카드결제 · 페이히어 결제 링크 안내 필요", pl)
        ov390p = overflow(pg)
        check("F2 care-beta(계약금 완료) 390 가로 넘침 0 · 오류 0",
              ov390p <= 0 and not rec["console"] and not rec["pageerror"], (ov390p, rec["console"][:2], rec["pageerror"][:2]))
        ctx.close()

        # ---------- D) care-admin ----------
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + "care-admin.html", wait_until="load")
        okd = wait_for(lambda: pg.evaluate("!!document.getElementById('crBar')"), 25)
        time.sleep(0.5)
        d0 = pg.evaluate("""() => ({
          bar: (document.getElementById('crBar')||{}).innerText||'',
          barP: document.querySelectorAll('.crbar').length,
          inqOpen: !document.getElementById('inq-body').hidden,
          item: !!document.querySelector('.inq-item.is-crq'),
          itemTxt: (document.querySelector('.inq-item.is-crq')||{}).innerText||'',
          tagCrq: (document.querySelector('.inq-item.is-crq .tag.crq')||{}).textContent||'',
          pill: (document.querySelector('.pill.payreq')||{}).textContent||'',
          copyBtn: !!document.querySelector('[data-crq-copy]'), doneBtn: !!document.querySelector('[data-crq-done]'),
          jumpBtn: !!document.getElementById('crBar'),
        })""")
        check("D1 care-admin 상단 「카드 결제 요청 1건」 배지 · 문의 자동 펼침",
              okd and "카드 결제 요청 1건" in d0["bar"] and "페이히어 결제 링크" in d0["bar"] and d0["inqOpen"], d0["bar"].replace("\n", " "))
        check("D2 문의 카드 — 💳 카드 결제 요청 태그 · 계약금 1,600,000원 · 계약번호 · 고객 카드 💳 배지",
              d0["item"] and "카드 결제 요청" in d0["tagCrq"] and "계약금" in d0["itemTxt"]
              and "1,600,000원" in d0["itemTxt"] and CONTRACT_ID in d0["itemTxt"] and "카드 결제 요청" in d0["pill"], d0["itemTxt"][:140])
        check("D3 안내 멘트 복사 · 발송 완료 버튼 존재", d0["copyBtn"] and d0["doneBtn"])
        shot(pg, "after-care-admin-390.png")
        pg.click("#crBar")
        time.sleep(0.8)
        inView = pg.evaluate("""() => { const el = document.querySelector('.inq-item.is-crq'); if (!el) return null; const r = el.getBoundingClientRect(); return { top: Math.round(r.top), bot: Math.round(r.bottom), h: innerHeight }; }""")
        check("D4 배지 탭 → 접수된 카드 결제 요청 문의로 스크롤",
              inView is not None and inView["bot"] > 0 and inView["top"] < inView["h"], inView)
        pg.click("[data-crq-copy]")
        time.sleep(0.3)
        cp = pg.evaluate("window.__lastCopy || ''")
        check("D5 안내 멘트 복사 — 고객명·계약금·금액·계약번호·「페이히어 결제 링크」 자리 표시자 포함",
              CASE_NAME in cp and "계약금" in cp and "1,600,000원" in cp and CONTRACT_ID in cp
              and "페이히어 결제 링크" in cp and "여기에 붙여넣어" in cp, cp.replace("\n", " | ")[:200])
        pg.click("[data-crq-done]")
        okr = wait_for(lambda: len(ctl["reply_calls"]) == 1, 10)
        time.sleep(0.5)
        d1 = pg.evaluate("""() => ({ bar: !!document.getElementById('crBar'),
          cls: (document.querySelector('.inq-item.is-crq')||{}).className||'',
          txt: (document.querySelector('.inq-item.is-crq')||{}).innerText||'',
          pill: document.querySelectorAll('.pill.payreq').length })""")
        rp = ctl["reply_calls"][0] if ctl["reply_calls"] else {}
        check("D6 발송 완료 → care_admin reply 저장(페이히어 결제 링크 문구) · 배지 내림 · 💳 배지 0",
              okr and rp.get("id") == CARD_INQ_ID and "페이히어 결제 링크" in (rp.get("reply") or "")
              and d1["bar"] is False and "is-done" in d1["cls"] and "발송 완료" in d1["txt"] and d1["pill"] == 0, (rp, d1["cls"]))
        ov390d = overflow(pg)
        check("F3 care-admin 390 가로 넘침 0 · 오류 0",
              ov390d <= 0 and not rec["console"] and not rec["pageerror"], (ov390d, rec["console"][:2], rec["pageerror"][:2]))
        ctx.close()

        # care-admin — 고객 카드 이동 (새 컨텍스트)
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + "care-admin.html", wait_until="load")
        wait_for(lambda: pg.evaluate("!!document.querySelector('[data-crq-open]')"), 25)
        time.sleep(0.3)
        pg.click("[data-crq-open]")
        time.sleep(0.9)
        d2 = pg.evaluate("""() => { const el = document.querySelector('[data-cid="%s"]'); const r = el ? el.getBoundingClientRect() : null;
          return { focus: el ? el.classList.contains('focus') : false, detOpen: el ? !!el.querySelector('.c-detail') && !el.querySelector('.c-detail').hidden : false,
                   top: r ? Math.round(r.top) : null, bot: r ? Math.round(r.bottom) : null, h: innerHeight }; }""" % Q_CARE)
        check("D7 「고객 카드」 → 해당 고객 카드 펼침 + 포커스 이동(화면 안)",
              d2["focus"] and d2["detOpen"] and d2["top"] is not None and d2["bot"] > 80 and d2["top"] < d2["h"] - 80, d2)
        ctx.close()

        # ---------- E) admin.html ----------
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + "admin.html", wait_until="load")
        oke = wait_for(lambda: pg.evaluate("""() => { const b = document.getElementById('top-cardreq'); return b && !b.hidden; }"""), 30)
        time.sleep(0.4)
        e0 = pg.evaluate("""() => ({ badge: document.getElementById('top-cardreq').textContent,
          hidden: document.getElementById('top-cardreq').hidden,
          banner: !!document.getElementById('cardReqBanner'), h: document.getElementById('top-cardreq').getBoundingClientRect().height })""")
        check("E1 admin 상단 고정 「💳 카드 결제 요청 1건」 배지 표시",
              oke and "💳 카드 결제 요청 1건" in e0["badge"] and not e0["hidden"] and e0["h"] >= 30, e0)
        pg.click("#top-cardreq")
        oke2 = wait_for(lambda: pg.evaluate("!!document.getElementById('cardReqBanner')"), 10)
        time.sleep(0.6)
        e1 = pg.evaluate("""() => ({
          nav: document.getElementById('top-sub').textContent,
          banner: (document.getElementById('cardReqBanner')||{}).innerText||'',
          row: (document.querySelector('#cardReqBanner .crb-row')||{}).innerText||'',
          cf: (document.querySelector('.carefold-row .cf-crq')||{}).textContent||'',
          copyBtn: !!document.querySelector('#cardReqBanner [data-crq-copy]'),
          doneBtn: !!document.querySelector('#cardReqBanner [data-crq-done]'),
        })""")
        check("E2 배지 탭 → 신규설치 탭 + 상단 「카드 결제 요청 1건」 배너(고객A · 계약금 · 1,600,000원 · 계약번호)",
              oke2 and e1["nav"].strip() == "신규설치" and "카드 결제 요청 1건" in e1["banner"]
              and CASE_NAME in e1["row"] and "계약금" in e1["row"] and "1,600,000원" in e1["row"]
              and CONTRACT_ID in e1["row"], e1["banner"].replace("\n", " "))
        check("E3 고객 케어 접힘 줄에 💳 카드 결제 요청 배지 · 복사/발송 완료 버튼",
              "카드 결제 요청" in e1["cf"] and e1["copyBtn"] and e1["doneBtn"])
        shot(pg, "after-admin-390.png")
        pg.click("#cardReqBanner [data-crq-copy]")
        time.sleep(0.3)
        cp2 = pg.evaluate("window.__lastCopy || ''")
        check("E4 admin 안내 멘트 복사 — 계약번호·요청 금액·페이히어 결제 링크 자리 표시자",
              CASE_NAME in cp2 and "1,600,000원" in cp2 and CONTRACT_ID in cp2 and "페이히어 결제 링크" in cp2, cp2.replace("\n", " | ")[:160])
        pg.click("#cardReqBanner [data-crq-done]")
        okr2 = wait_for(lambda: len(ctl["reply_calls"]) == 1, 10)
        time.sleep(0.6)
        e2 = pg.evaluate("""() => ({ badgeHidden: document.getElementById('top-cardreq').hidden,
          banner: !!document.getElementById('cardReqBanner'), cf: document.querySelectorAll('.cf-crq').length })""")
        check("E5 발송 완료 → care_admin reply → admin 배지·배너 내려감",
              okr2 and ctl["reply_calls"][0].get("id") == CARD_INQ_ID
              and e2["badgeHidden"] and e2["banner"] is False and e2["cf"] == 0, e2)
        ov390a = overflow(pg)
        check("F4 admin 390 가로 넘침 0 · 오류 0",
              ov390a <= 0 and not rec["console"] and not rec["pageerror"], (ov390a, rec["console"][:2], rec["pageerror"][:2]))
        ctx.close()

        # ---------- F) 360 / 1280 ----------
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 360, 800, ctl)
        pg.goto(base + f"care-beta.html?token={TOKEN}&c={code}&p4={P4}", wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(0.5)
        pg.click("#aiCardReq")
        wait_for(lambda: pg.evaluate("!document.getElementById('crqModal').hidden"), 10)
        time.sleep(0.3)
        ov360 = overflow(pg)
        modal360 = pg.evaluate("""() => { const c = document.getElementById('crqBody'); const r = c.getBoundingClientRect();
          const btn = document.getElementById('crqClose').getBoundingClientRect();
          return { fit: r.left >= 0 && r.right <= innerWidth + 1 && btn.height >= 44, h: Math.round(btn.height) }; }""")
        shot(pg, "after-care-360-cardreq-done.png")
        check("F5 care-beta 360 완료 시트 — 가로 넘침 0 · 시트 뷰포트 안 · 확인 버튼 44px+ · 오류 0",
              ov360 <= 0 and modal360["fit"] and modal360["h"] >= 44 and not rec["console"] and not rec["pageerror"],
              (ov360, modal360, rec["console"][:2]))
        ctx.close()

        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 1280, 800, ctl)
        pg.goto(base + "care-admin.html", wait_until="load")
        wait_for(lambda: pg.evaluate("!!document.getElementById('crBar')"), 25)
        time.sleep(0.4)
        ov1280c = overflow(pg)
        shot(pg, "after-care-admin-1280.png")
        check("F6 care-admin 1280 가로 넘침 0 · 오류 0",
              ov1280c <= 0 and not rec["console"] and not rec["pageerror"], (ov1280c, rec["console"][:2], rec["pageerror"][:2]))
        ctx.close()

        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 1280, 800, ctl)
        pg.goto(base + "admin.html", wait_until="load")
        wait_for(lambda: pg.evaluate("""() => { const b = document.getElementById('top-cardreq'); return b && !b.hidden; }"""), 30)
        pg.click("#top-cardreq")
        wait_for(lambda: pg.evaluate("!!document.getElementById('cardReqBanner')"), 10)
        time.sleep(0.4)
        ov1280a = overflow(pg)
        shot(pg, "after-admin-1280.png")
        check("F7 admin 1280 가로 넘침 0 · 오류 0",
              ov1280a <= 0 and not rec["console"] and not rec["pageerror"], (ov1280a, rec["console"][:2], rec["pageerror"][:2]))
        ctx.close()

        # ---------- G) 회귀 — 카드 요청이 없을 때 / 미리보기 / 구형 링크 ----------
        ctl = new_ctl(); ctl["care_inq"] = []; ctl["get_inquiries"] = []
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + "care-admin.html", wait_until="load")
        wait_for(lambda: pg.evaluate("document.querySelectorAll('article.cust').length > 0"), 25)
        time.sleep(0.4)
        g1 = pg.evaluate("""() => ({ bar: !!document.getElementById('crBar'), inq: !!document.querySelector('.inq'), pill: document.querySelectorAll('.pill.payreq').length })""")
        check("G1 care-admin — 카드 결제 요청 없을 때 배지·전용 표시 0 · 오류 0",
              not g1["bar"] and not g1["inq"] and g1["pill"] == 0 and not rec["console"] and not rec["pageerror"], (g1, rec["console"][:2]))
        ctx.close()

        ctl = new_ctl(); ctl["care_inq"] = []
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + "admin.html", wait_until="load")
        wait_for(lambda: pg.evaluate("document.querySelectorAll('.qsheet').length > 0"), 30)
        time.sleep(0.4)
        g2 = pg.evaluate("""() => ({ hidden: document.getElementById('top-cardreq').hidden, bar: !!document.getElementById('cardReqBanner') })""")
        check("G2 admin — 카드 결제 요청 없을 때 상단 배지 숨김 · 배너 0 · 오류 0",
              g2["hidden"] and not g2["bar"] and not rec["console"] and not rec["pageerror"], (g2, rec["console"][:2]))
        ctx.close()

        # 미리보기(?c= · 토큰 없음) — DB 접수 없이 같은 완료 시트
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + "care-beta.html?c=" + code, wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(0.5)
        pg.click("#aiCardReq")
        okg = wait_for(lambda: pg.evaluate("!document.getElementById('crqModal').hidden"), 10)
        g3 = pg.evaluate("""() => ({ title: (document.getElementById('crqTitle')||{}).textContent||'',
          btn: document.getElementById('aiCardReq').textContent.trim(), pv: !document.getElementById('pvBadge').hidden })""")
        check("G3 care-beta 미리보기(?c=) — 카드 요청 → 완료 시트 · 테스트 RPC 호출 0 · 예시 배지 유지",
              okg and g3["title"] == "결제 요청이 접수되었습니다" and g3["btn"] == "접수 완료 ✓" and g3["pv"]
              and len(ctl["submit_calls"]) == 0 and not rec["console"] and not rec["pageerror"], (g3, len(ctl["submit_calls"])))
        ctx.close()

        # 구형 링크 (token 만 · c 없음) — 그대로 동작
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + f"care-beta.html?token={TOKEN}&p4={P4}", wait_until="load")
        okold = wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(0.4)
        g4 = pg.evaluate("""() => ({ acctHidden: document.getElementById('aiAcct').hidden,
          sms: document.querySelectorAll('a[href^="sms:"]').length })""")
        check("G4 care-beta 구형 토큰 링크(c 없음) — 그대로 로드 · 오류 0 · sms: 링크 0",
              okold and g4["acctHidden"] and g4["sms"] == 0 and not rec["console"] and not rec["pageerror"], (g4, rec["console"][:2]))
        ctx.close()

        browser.close()

    srv.shutdown()
    out = {"pass": len(PASS), "fail": len(FAIL), "results": RESULTS}
    with open(os.path.join(args.out, "verify", "verify.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"\n== {len(PASS)} PASS / {len(FAIL)} FAIL ==")
    if FAIL:
        print("FAILED:", FAIL)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

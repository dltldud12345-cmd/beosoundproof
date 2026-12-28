#!/usr/bin/env python3
"""💰 계약금(기본 트림 50% 고정) · 옵션 추가금 → 총액·잔금 자동 연동 (2026-12-28) 검증.

로컬 저장소를 http 로 띄우고 Supabase RPC 는 route 에서 모의 응답한다(실제 DB 쓰기 0).
고객명·연락처는 가명(고객A · 010-0000-0000).

  A) 계산 정본(assets/beo-pay-math.js · option-select.js compute)
     · 기본 3,200,000 + 0      → 총액 3,200,000 / 계약금 1,600,000 / 잔금 1,600,000
     · 기본 3,200,000 + 240,000 → 총액 3,440,000 / 계약금 1,600,000 / 잔금 1,840,000
     · dp 기록 없음 → 계약금 = 기본 트림 50%(1,600,000) 고정 (총액의 절반 아님)
  B) care-beta(계약금 확인 완료) — 옵션 선택 즉시 히어로 · 하단 바 · 확인 시트 · 견적서 ·
     잔금 카드 결제 요청 금액(1,840,000원)까지 같은 숫자
  C) care-beta(입금 전) — 계약금 카드 결제 요청 금액 = 1,600,000원 (기본 트림 50% 고정)
  D) care-admin — 선택 결과 불러오기 후 요약 카드 · 결과 패널 · 안내 문구 · 발주 메모가 같은 숫자
     · 카드 결제 요청(Payhere) 안내 멘트에 잔금 1,840,000원 · 상품명
  E) admin.html — 카드 결제 요청 배너/멘트(잔금 1,840,000원 · 상품명 · 페이히어) · 고객 카드 옵션 반영 잔금
  F) care-doc.html — 계약 문서 금액(총액 3,440,000 / 계약금 1,600,000 / 잔금 1,840,000)
  G) 390 · 360 · 1280 가로 넘침 0 · 콘솔/페이지 오류 0 · 스크린샷

사용:
    python3 scripts/verify-balance-option-sync-20261228.py --out /workspace/shots/balance-option-sync-20261228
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
PORT = int(os.environ.get("BEO_BALANCE_SYNC_PORT", "8946"))
TOKEN = "c" * 32
P4 = "0000"
Q_CARE = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"   # 모의 고객 ID(SAMPLE) — 실제 고객 토큰 금지
CASE_NAME = "고객A"
CONTRACT_ID = "20261227-SAMPLE"
BASE = 3200000
DEP = 1600000
ADD = 240000          # 시창 600×800
TOTAL = BASE + ADD    # 3,440,000
BAL = TOTAL - DEP     # 1,840,000

MEMO = ("[등급] 슈퍼싱글 [규격] 1,300 × 2,000 · 외고 1,750 · 문 폭 600 "
        "[문] 정면 · 우경첩 · 우측 구석\n[금액] 공급가액 2,909,091 / 부가세 290,909 / 합계 3,200,000 / 계약금 1,600,000")
MOCK_QUOTES = [{
    "id": Q_CARE, "customer_name": CASE_NAME, "customer_phone": "010-0000-0000",
    "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
    "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
    "from_region": "", "from_floor": "", "from_elevator": "",
    "to_region": "서울시 모의구 샘플동", "to_floor": "", "to_elevator": "",
    "status": "contacted", "created_at": "2026-12-27T09:15:15+00:00", "memo": MEMO,
}]
ORDER_CARE = {
    "order_no": "BEO 2026.12.27", "name": CASE_NAME, "phone_masked": "010-****-0000",
    "created_at": "2026-12-27T09:15:15+00:00", "status": "contacted",
    "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
    "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
    "region": "서울시 모의구 샘플동", "floor": "", "elevator": "", "desired_date": None,
    "memo": "[진행]상담중\n[문] 정면 · 우경첩 · 우측 구석\n[금액]공급가액 2,909,091 / 부가세 290,909 / 합계 3,200,000 / 계약금 1,600,000",
    "sim": {}, "link_3d": "", "phone_checked": True,
}
INQ_MSG_BAL = "\n".join([
    "[카드 결제 요청]", "구분: 잔금", "금액: 1,840,000원",
    "계약번호: " + CONTRACT_ID, "고객명: " + CASE_NAME,
    "결제 방법: 카드·할부 · 페이히어 결제 링크 요청",
])
INQ_MSG_DEP = INQ_MSG_BAL.replace("구분: 잔금", "구분: 계약금").replace("1,840,000원", "1,600,000원")
INQ_CARE_BAL = {
    "id": "11111111-2222-3333-4444-555566667777", "quote_id": Q_CARE, "customer_name": CASE_NAME,
    "customer_phone": "010-0000-0000", "message": INQ_MSG_BAL, "status": "new", "reply": None,
    "replied_at": None, "created_at": "2026-12-28T08:10:00+00:00",
}

CONTRACT_PAID = {
    "id": CONTRACT_ID, "n": CASE_NAME, "g": "single", "w": 1300, "d": 2000, "h": 1750, "dw": 600,
    "amt": BASE, "dp": DEP, "bl": DEP, "dep": 1, "dd": "2026-12-28", "nt": "",
    "ds": "front", "da": "right", "hg": "right", "df": 1,
    "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
}
CONTRACT_UNPAID = dict(CONTRACT_PAID, dep=0, dd="")
CONTRACT_NODP = dict(CONTRACT_PAID, dp=0, bl=0)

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
    return {"submit_calls": [], "next_id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
            "submit_at": "2026-12-28T08:10:00+00:00", "get_inquiries": [],
            "care_inq": [dict(INQ_CARE_BAL)], "reply_calls": [], "rpc": []}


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
                        "inquiries_all": len(ctl["care_inq"]), "last_inquiry_at": "2026-12-28T08:10:00+00:00",
                    }]}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": ctl["care_inq"]}
                elif act == "reply":
                    p = payload.get("p_payload") or {}
                    ctl["reply_calls"].append(p)
                    for x in ctl["care_inq"]:
                        if x["id"] == p.get("id"):
                            x["reply"] = p.get("reply")
                            x["status"] = "replied"
                            x["replied_at"] = "2026-12-28T08:30:00+00:00"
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


def new_page(browser, vw, vh, ctl, init_extra=""):
    rec = {"console": [], "pageerror": [], "blocked": [], "popups": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    ctx.add_init_script(INIT_JS + init_extra)
    pg = ctx.new_page()
    pg.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    pg.on("popup", lambda p: rec["popups"].append(p.url))
    ctx.route("**/*", make_route(rec, ctl))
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


def n(pg, txt):
    return pg.evaluate("""(s) => Number(String(s || '').replace(/[^0-9]/g, '') || 0)""", txt)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/shots/balance-option-sync-20261228")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"

    def shot(pg, name, full=False):
        p = os.path.join(args.out, name)
        pg.screenshot(path=p, full_page=full)
        return p

    def shot_el(pg, sel, name):
        pg.evaluate("(s) => { const e = document.querySelector(s); if (e) e.scrollIntoView({block:'center'}); }", sel)
        time.sleep(0.35)
        return shot(pg, name)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader",
                                          "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"])

        # ---------- A) 계산 정본 ----------
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + "care-beta.html", wait_until="load")
        wait_for(lambda: pg.evaluate("!!(window.BEOOption && window.BEO_PAY && window.BEOOption.encodeContract)"))
        calc = pg.evaluate("""() => {
          const P = window.BEO_PAY, O = window.BEOOption;
          const a = P.calc(3200000, 0, 1600000);
          const b = P.calc(3200000, 240000, 1600000);
          const c = P.calc(3200000, 240000, 0);          // 기록 계약금 없음 → 기본 트림 50% 고정
          const c0 = { id: 'QA', n: '고객A', g: 'single', w: 1300, d: 2000, h: 1750, dw: 600, amt: 3200000, dp: 0, bl: 0, dep: 1, dd: '', nt: '', ds: 'front', da: 'right', hg: 'right', df: 1,
                       i: { win: 'none', pr: 'none', fm: 0, s2: 0, fv: 0, li: '' } };
          const c1 = Object.assign({}, c0, { dp: 1600000, bl: 1600000 });
          const s0 = { fin: 'off', ab: 'beige', low: 'charcoal', sl: 'maple', sf: 'back', s2: 0, sf2: '', win: 'none', wp: 'right', pr: 'none', fl: 'oak', li: 'cob4000', lt: '4000', fm: 0, fv: 0, cq: [], rq: '', pay: 'card', rcpt: '', rcptNote: '' };
          const s1 = Object.assign({}, s0, { win: '600x800' });
          const k0 = O.compute(c1, s0), k1 = O.compute(c1, s1), k2 = O.compute(c0, s1);
          const memo = O.finalMemoText(c1, s1, 'https://beosoundproof.com/');
          const cmemo = O.contractMemoText(c1, 'https://beosoundproof.com/');
          return { a, b, c, k0, k1, k2, memo, cmemo };
        }""")
        a, b, c = calc["a"], calc["b"], calc["c"]
        check("A1 BEO_PAY 기본 3,200,000 + 0 → 총액 3,200,000 / 계약금 1,600,000 / 잔금 1,600,000",
              a["total"] == 3200000 and a["deposit"] == 1600000 and a["balance"] == 1600000, a)
        check("A2 BEO_PAY 기본 3,200,000 + 옵션 240,000 → 총액 3,440,000 / 계약금 1,600,000 고정 / 잔금 1,840,000",
              b["total"] == 3440000 and b["deposit"] == 1600000 and b["balance"] == 1840000, b)
        check("A3 기록 계약금 없음 → 계약금 = 기본 트림 50%(1,600,000) 고정 (총액의 절반 1,720,000 아님)",
              c["total"] == 3440000 and c["deposit"] == 1600000 and c["balance"] == 1840000, c)
        k0, k1, k2 = calc["k0"], calc["k1"], calc["k2"]
        check("A4 option-select compute — 옵션 0 → 3,200,000 / 1,600,000 / 1,600,000",
              k0["total"] == 3200000 and k0["deposit"] == 1600000 and k0["balance"] == 1600000, {x: k0[x] for x in ("total", "deposit", "balance")})
        check("A5 option-select compute — 시창 600×800(+240,000) → 3,440,000 / 1,600,000 / 1,840,000",
              k1["total"] == 3440000 and k1["add"] == 240000 and k1["deposit"] == 1600000 and k1["balance"] == 1840000,
              {x: k1[x] for x in ("total", "add", "deposit", "balance")})
        check("A6 option-select compute(dp 0) — 계약금 1,600,000 고정 · 잔금 1,840,000 (옵션은 잔금에만)",
              k2["total"] == 3440000 and k2["deposit"] == 1600000 and k2["balance"] == 1840000,
              {x: k2[x] for x in ("total", "deposit", "balance")})
        check("A7 옵션 확정 메모(finalMemoText) — 최종 금액 3,440,000원 · 계약금 1,600,000원 · 잔금 1,840,000원",
              all(x in calc["memo"] for x in ["최종 금액: 3,440,000원", "계약금: 1,600,000원 (기본 트림 50% 고정", "잔금: 1,840,000원"]),
              calc["memo"][-260:])
        check("A8 계약 메모(contractMemoText) — 계약금 1,600,000원 · 잔금 1,600,000원",
              "계약금: 1,600,000원" in calc["cmemo"] and "잔금: 1,600,000원" in calc["cmemo"], calc["cmemo"][:220])

        # 옵션 결과 코드(시창 600×800 +240,000)
        code_paid = pg.evaluate("(c) => window.BEOOption.encodeContract(c)", CONTRACT_PAID)
        code_unpaid = pg.evaluate("(c) => window.BEOOption.encodeContract(c)", CONTRACT_UNPAID)
        code_nodp = pg.evaluate("(c) => window.BEOOption.encodeContract(c)", CONTRACT_NODP)
        res_code = pg.evaluate("""(c) => {
          const s = { fin: 'off', ab: 'beige', low: 'charcoal', sl: 'maple', sf: 'back', s2: 0, sf2: '', win: '600x800', wp: 'right', pr: 'none', fl: 'oak', li: 'cob4000', lt: '4000', fm: 0, fv: 0, cq: [], rq: '', pay: 'card', rcpt: '', rcptNote: '' };
          return window.BEOOption.encodeResult(c, s);
        }""", CONTRACT_PAID)
        ctx.close()

        # ---------- B) care-beta (입금 완료) — 옵션 선택 → 잔금 자동 연동 ----------
        ctl = new_ctl()
        ctl["get_inquiries"] = []
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + f"care-beta.html?token={TOKEN}&c={code_paid}&p4={P4}", wait_until="load")
        ok = wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(0.6)

        def hero(pg):
            return pg.evaluate("""() => {
              const t = (id) => (document.getElementById(id) || {}).textContent || '';
              const nn = (s) => Number(String(s || '').replace(/[^0-9]/g, '') || 0);
              return { total: nn(t('aiTotal')), dep: nn(t('aiDep')), bal: nn(t('aiBal')),
                       bar2: (document.getElementById('aiBarL2') || {}).innerText || '',
                       cardNote: (document.getElementById('aiPayCardReqNote') || {}).innerText || '',
                       cardBtn: (document.getElementById('aiPayCardReq') || {}).textContent || '' };
            }""")
        h0 = hero(pg)
        check("B1 care-beta 로드(계약금 완료 · 옵션 0) — 총액 3,200,000 / 계약금 1,600,000 / 잔금 1,600,000",
              ok and h0["total"] == 3200000 and h0["dep"] == 1600000 and h0["bal"] == 1600000, h0)
        # 시창 600×800 (+240,000) 선택
        pg.evaluate("""() => { const b = document.querySelector('#aiDetailSection [data-act="win"][data-v="600x800"]'); if (b) b.click(); }""")
        time.sleep(0.6)
        h1 = hero(pg)
        check("B2 시창 600×800(+240,000) 선택 즉시 — 히어로 총액 3,440,000 · 계약금 1,600,000 고정 · 잔금 1,840,000",
              h1["total"] == 3440000 and h1["dep"] == 1600000 and h1["bal"] == 1840000, h1)
        check("B3 하단 바 최종 금액 3,440,000원 · 잔금 카드 결제 요청 안내 1,840,000원",
              "3,440,000" in h1["bar2"] and "1,840,000" in h1["cardNote"] and "잔금" in (h1["cardNote"] + h1["cardBtn"]), h1)
        shot(pg, "care-beta-390-option240-hero.png")

        # 확인 시트
        pg.evaluate("() => document.getElementById('aiBtnDone').click()")
        wait_for(lambda: pg.evaluate("!document.getElementById('aiSheet').hidden"), 8)
        time.sleep(0.4)
        sheet = pg.evaluate("() => document.getElementById('aiSheetIn').innerText.replace(/\\s+/g, ' ')")
        check("B4 확인 시트 — 최종 금액 3,440,000원 · 계약금 1,600,000원(고정) · 잔금 1,840,000원",
              all(x in sheet.replace(" ", "") for x in ["최종금액3,440,000원", "계약금", "1,600,000원", "잔금", "1,840,000원", "옵션추가금반영"]),
              sheet[-300:])
        shot(pg, "care-beta-390-option240-sheet.png")
        shot_el(pg, "#aiSheetIn .aline.paydep", "care-beta-390-option240-sheet-money.png")
        pg.locator('#aiSheetIn [data-aisheet="close"]').first.click()
        time.sleep(0.25)

        # 견적서
        pg.evaluate("() => document.getElementById('btnQuote').click()")
        wait_for(lambda: pg.evaluate("!document.getElementById('quoteModal').hidden"), 8)
        time.sleep(0.5)
        quote_txt = pg.evaluate("() => (document.getElementById('quoteSheet') || document.getElementById('quoteModal')).innerText.replace(/\\s+/g, ' ')")
        check("B5 공식 견적서 — 총액 3,440,000원 · 계약금 1,600,000원 · 잔금 1,840,000원",
              all(x in quote_txt for x in ["3,440,000", "1,600,000", "1,840,000"]), quote_txt[:240])
        shot(pg, "care-beta-390-option240-quote.png")
        pg.evaluate("() => { const b = document.getElementById('qmClose'); if (b) b.click(); }")
        time.sleep(0.25)

        # 잔금 카드 결제 요청 → care_inquiry_submit 금액 = 1,840,000원
        pg.evaluate("""() => { const s = document.getElementById('aiPaySection'); if (s) s.scrollIntoView({block:'start'});
            const b = document.querySelector('#aiPaySection [data-act="pay"][data-v="card"]'); if (b) b.click(); }""")
        time.sleep(0.5)
        bsel = pg.evaluate("""() => { const b = document.getElementById('aiPayCardReq'); return b ? { txt: b.textContent.trim(), note: (document.getElementById('aiPayCardReqNote')||{}).innerText||'' } : null; }""")
        check("B6 STEP 04 카드결제 패널 — 「잔금 카드·할부 결제 요청하기」 버튼 · 1,840,000원 안내",
              bsel and "잔금" in bsel["txt"] and "1,840,000" in bsel["note"], bsel)
        pg.evaluate("() => { const b = document.getElementById('aiPayCardReq'); if (b) b.click(); }")
        wait_for(lambda: pg.evaluate("!document.getElementById('crqModal').hidden"), 8)
        time.sleep(0.3)
        sc = ctl["submit_calls"]
        msg = (sc[0] or {}).get("p_message", "") if sc else ""
        modal_txt = pg.evaluate("() => document.getElementById('crqBody').innerText")
        check("B7 잔금 카드 결제 요청 접수 — 구분: 잔금 · 금액: 1,840,000원 (옵션 +240,000 자동 합산)",
              len(sc) == 1 and msg.startswith("[카드 결제 요청]\n구분: 잔금\n금액: 1,840,000원\n계약번호: " + CONTRACT_ID)
              and "1,840,000원" in modal_txt, msg.replace("\n", " | "))
        shot(pg, "care-beta-390-option240-cardreq.png")
        pg.evaluate("() => { const b = document.getElementById('crqClose'); if (b) b.click(); }")
        time.sleep(0.2)
        # 옵션을 다시 끄면 잔금 원복 (3,200,000 / 1,600,000 / 1,600,000)
        pg.evaluate("""() => { const b = document.querySelector('#aiDetailSection [data-act="win"][data-v="none"]'); if (b) b.click(); }""")
        time.sleep(0.5)
        h2 = hero(pg)
        check("B8 시창 해제 → 잔금·총액 즉시 원복 (3,200,000 / 1,600,000 / 1,600,000)",
              h2["total"] == 3200000 and h2["dep"] == 1600000 and h2["bal"] == 1600000, h2)
        ovB = overflow(pg)
        check("B9 care-beta 390 가로 넘침 0 · 오류 0",
              ovB <= 0 and not rec["console"] and not rec["pageerror"], (ovB, rec["console"][:2], rec["pageerror"][:2]))
        ctx.close()

        # ---------- C) care-beta (입금 전) — 계약금 카드 결제 요청 = 1,600,000원 ----------
        ctl = new_ctl()
        ctl["get_inquiries"] = []
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + f"care-beta.html?token={TOKEN}&c={code_unpaid}&p4={P4}", wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(0.5)
        pg.evaluate("() => document.getElementById('aiCardReq').scrollIntoView({block:'center'})")
        time.sleep(0.2)
        pg.click("#aiCardReq")
        wait_for(lambda: pg.evaluate("!document.getElementById('crqModal').hidden"), 8)
        time.sleep(0.3)
        sc = ctl["submit_calls"]
        msg = (sc[0] or {}).get("p_message", "") if sc else ""
        check("C1 입금 전 계약금 카드 결제 요청 — 구분: 계약금 · 금액: 1,600,000원 (기본 트림 50% 고정)",
              len(sc) == 1 and msg.startswith("[카드 결제 요청]\n구분: 계약금\n금액: 1,600,000원\n"), msg.replace("\n", " | "))
        ctx.close()

        # 입금 전 · dp 기록 0(기록 계약금 없음 → 기본 트림 50% 고정)
        ctl = new_ctl()
        ctl["get_inquiries"] = []
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + f"care-beta.html?token={TOKEN}&c={code_nodp}&p4={P4}", wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(1.4)
        hn = hero(pg)
        check("C2 계약 dp=0 이어도 기본 트림 50% 고정 (총액 3,200,000 / 계약금 1,600,000 / 잔금 1,600,000)",
              hn["total"] == 3200000 and hn["dep"] == 1600000 and hn["bal"] == 1600000, hn)
        ctx.close()

        # ---------- D) care-admin — 선택 결과 불러오기 → 요약·결과·안내·발주 메모 ----------
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + "care-admin.html", wait_until="load")
        okd = wait_for(lambda: pg.evaluate("!!document.querySelector('[data-cid=\"%s\"] [data-fold]')" % Q_CARE), 25)
        time.sleep(0.5)
        if pg.evaluate("() => { const b = document.querySelector('[data-cid=\"%s\"] [data-fold]'); return !!(b && b.getAttribute('aria-expanded') !== 'true'); }" % Q_CARE):
            pg.evaluate("() => document.querySelector('[data-cid=\"%s\"] [data-fold]').click()" % Q_CARE)
            time.sleep(0.5)
        d0 = pg.evaluate("""(qid) => {
          const b = document.querySelector('[data-cid="' + qid + '"]');
          const dd = b ? b.querySelector('[data-asum="amt"]') : null;
          return { ok: !!b, v: dd ? dd.dataset.v : null, dp: dd ? dd.dataset.dp : null, bl: dd ? dd.dataset.bl : null,
                   txt: dd ? dd.innerText.replace(/\\s+/g, ' ') : '' };
        }""", Q_CARE)
        check("D1 care-admin 결과 불러오기 전 — 요약 카드 총액 3,200,000 · 계약금 1,600,000 · 잔금 1,600,000",
              okd and d0["v"] == "3200000" and d0["dp"] == "1600000" and d0["bl"] == "1600000", d0)
        # 결과 링크 붙여넣기
        res_url = "https://beosoundproof.com/care-beta.html?token=" + TOKEN + "&r=" + res_code
        pg.evaluate("""([qid, url]) => {
          const b = document.querySelector('[data-cid="' + qid + '"]');
          const d = b.querySelector('details.opt-res'); if (d) d.open = true;
          const ta = b.querySelector('[data-optimport]'); if (ta) ta.value = url;
          const lb = b.querySelector('[data-optload]'); if (lb) lb.click();
        }""", [Q_CARE, res_url])
        okload = wait_for(lambda: pg.evaluate("() => !!document.querySelector('[data-cid=\"%s\"] [data-optresult]')" % Q_CARE), 10)
        time.sleep(0.6)
        d1 = pg.evaluate("""(qid) => {
          const b = document.querySelector('[data-cid="' + qid + '"]');
          const dd = b ? b.querySelector('[data-asum="amt"]') : null;
          const rl = b ? b.querySelector('[data-optres] .opt-rlist') : null;
          const det = b ? b.querySelector('.d-list') : null;
          let stored = null; try { stored = JSON.parse(localStorage.getItem('beo-care-option-result-v1') || '{}')[qid] || null; } catch(e){}
          return { dd: dd ? { v: dd.dataset.v, base: dd.dataset.base, add: dd.dataset.add, dp: dd.dataset.dp, bl: dd.dataset.bl, txt: dd.innerText.replace(/\\s+/g, ' ') } : null,
                   sumTxt: (b.querySelector('[data-allin-sum]') || {}).innerText.replace(/\\s+/g, ' ') || '',
                   resTxt: rl ? rl.innerText.replace(/\\s+/g, ' ') : '',
                   detTxt: det ? det.innerText.replace(/\\s+/g, ' ') : '',
                   sum: stored && stored.sum ? stored.sum : null };
        }""", Q_CARE)
        dd = d1["dd"] or {}
        check("D2 care-admin 선택 결과 불러오기 후 — 요약 카드 총액 3,440,000 · 옵션 +240,000 · 계약금 1,600,000 고정 · 잔금 1,840,000",
              okload and dd.get("v") == "3440000" and dd.get("base") == "3200000" and dd.get("add") == "240000"
              and dd.get("dp") == "1600000" and dd.get("bl") == "1840000"
              and "3,440,000" in d1["sumTxt"] and "1,840,000" in d1["sumTxt"] and "1,600,000" in d1["sumTxt"] and "옵션 +240,000" in d1["sumTxt"],
              (dd, d1["sumTxt"][-200:]))
        check("D3 결과 패널 — 계약금 1,600,000원(고정) · 잔금 1,840,000원(옵션 추가금 반영)",
              "계약금" in d1["resTxt"] and "1,600,000원" in d1["resTxt"] and "잔금" in d1["resTxt"] and "1,840,000원" in d1["resTxt"],
              d1["resTxt"][-220:])
        check("D4 계약·입금 줄 — 확정 3,440,000원 · 계약금 1,600,000원 · 잔금 1,840,000원 · 옵션 +240,000원",
              all(x in d1["detTxt"] for x in ["3,440,000원", "1,600,000원", "1,840,000원", "옵션 +240,000원"]), d1["detTxt"][:200])
        check("D5 localStorage 결과 요약(sum) 저장 — base 3,200,000 · add 240,000 · total 3,440,000 · deposit 1,600,000 · balance 1,840,000",
              d1["sum"] == {"base": 3200000, "add": 240000, "total": 3440000, "deposit": 1600000, "balance": 1840000}, d1["sum"])
        shot(pg, "care-admin-390-option240-summary.png")
        shot_el(pg, '[data-cid="%s"] [data-allin-sum]' % Q_CARE, "care-admin-390-option240-sum-row.png")
        shot_el(pg, '[data-cid="%s"] [data-optres] .opt-rlist' % Q_CARE, "care-admin-390-option240-result.png")
        # 발주·도면 메모 복사
        pg.evaluate("() => { const b = document.querySelector('[data-optmemo]'); if (b) b.click(); }")
        time.sleep(0.35)
        memo_copy = pg.evaluate("window.__lastCopy || ''")
        check("D6 발주·도면 메모 복사 — 최종 금액 3,440,000원 · 계약금 1,600,000원 · 잔금 1,840,000원",
              all(x in memo_copy for x in ["최종 금액: 3,440,000원", "계약금: 1,600,000원", "잔금: 1,840,000원"]), memo_copy[-240:])
        # Payhere 안내 멘트(잔금 1,840,000원 요청)
        pg.evaluate("() => { const b = document.querySelector('[data-crq-copy]'); if (b) b.click(); }")
        time.sleep(0.35)
        crq_copy = pg.evaluate("window.__lastCopy || ''")
        check("D7 Payhere 안내 멘트 — 잔금 1,840,000원 · 계약번호 · 상품명(잔금) · 페이히어 링크 자리",
              all(x in crq_copy for x in ["구분 — 잔금", "요청 금액 — 1,840,000원", CONTRACT_ID, "상품명 — 베오방음 방음부스 제작 잔금", "페이히어 결제 링크"]),
              crq_copy.replace("\n", " | ")[:240])
        ovD = overflow(pg)
        check("D8 care-admin 390 가로 넘침 0 · 오류 0",
              ovD <= 0 and not rec["console"] and not rec["pageerror"], (ovD, rec["console"][:2], rec["pageerror"][:2]))
        # 같은 브라우저 컨텍스트에서 care-doc 문서 확인 (localStorage 결과 공유)
        doc_ctx = ctx
        dpg = doc_ctx.new_page()
        drec = {"console": [], "pageerror": []}
        dpg.on("console", lambda m: drec["console"].append(m.text[:300]) if m.type == "error" else None)
        dpg.on("pageerror", lambda e: drec["pageerror"].append(str(e)[:300]))
        dpg.goto(base + f"care-doc.html?id={Q_CARE}&stage=1", wait_until="load")
        okdoc = wait_for(lambda: dpg.evaluate("!!document.querySelector('.pages .page')"), 25)
        time.sleep(0.5)
        doc_txt = dpg.evaluate("() => document.body.innerText.replace(/\\s+/g, ' ')")
        check("F1 care-doc.html(같은 브라우저 · 옵션 결과 반영) — 총액 3,440,000 · 계약금 1,600,000 · 잔금 1,840,000 · 옵션 +240,000",
              okdoc and all(x in doc_txt for x in ["3,440,000", "1,600,000", "1,840,000", "옵션 추가 +240,000"]), doc_txt[:260])
        dpg.screenshot(path=os.path.join(args.out, "care-doc-390-option240.png"))
        try:
            dpg.evaluate("() => { const rows = document.querySelectorAll('.page table.spec tr'); const tr = rows[rows.length - 1]; if (tr) tr.scrollIntoView({block:'center'}); }")
            time.sleep(0.35)
            dpg.screenshot(path=os.path.join(args.out, "care-doc-390-option240-money.png"))
        except Exception:
            pass
        dpg.close()
        ctx.close()

        # ---------- E) admin.html — 카드 결제 요청 배너 · 멘트 · 고객 카드 옵션 반영 잔금 ----------
        opt_store = json.dumps({Q_CARE: {"code": res_code, "at": "2026-12-28", "savedAt": "2026-12-28T08:20:00Z",
                                          "sum": {"base": BASE, "add": ADD, "total": TOTAL, "deposit": DEP, "balance": BAL}}}, ensure_ascii=False)
        init_admin = "\ntry { localStorage.setItem('beo-care-option-result-v1', %s); } catch (e) {}\n" % json.dumps(opt_store)
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl, init_extra=init_admin)
        pg.goto(base + "admin.html", wait_until="load")
        oke = wait_for(lambda: pg.evaluate("() => { const b = document.getElementById('top-cardreq'); return b && !b.hidden; }"), 30)
        time.sleep(0.4)
        pg.click("#top-cardreq")
        wait_for(lambda: pg.evaluate("!!document.getElementById('cardReqBanner')"), 10)
        time.sleep(0.6)
        e0 = pg.evaluate("""() => ({ banner: (document.getElementById('cardReqBanner') || {}).innerText.replace(/\\s+/g, ' ') || '',
            row: (document.querySelector('#cardReqBanner .crb-row') || {}).innerText.replace(/\\s+/g, ' ') || '' })""")
        check("E1 admin 카드 결제 요청 배너 — 잔금 · 1,840,000원 · 계약번호",
              oke and "1,840,000원" in e0["row"] and "잔금" in e0["row"] and CONTRACT_ID in e0["row"], e0["row"])
        pg.click("#cardReqBanner [data-crq-copy]")
        time.sleep(0.35)
        cp = pg.evaluate("window.__lastCopy || ''")
        check("E2 admin Payhere 안내 멘트 복사 — 잔금 1,840,000원 · 상품명(잔금) · 페이히어 링크 자리",
              all(x in cp for x in ["구분 — 잔금", "요청 금액 — 1,840,000원", "상품명 — 베오방음 방음부스 제작 잔금", "페이히어 결제 링크"]),
              cp.replace("\n", " | ")[:220])
        shot(pg, "admin-390-cardreq-balance.png")
        ctx.close()

        # admin.html?id= — 고객 카드 금액 칸에 옵션 반영 잔금
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl, init_extra=init_admin)
        pg.goto(base + "admin.html?id=" + Q_CARE, wait_until="load")
        okid = wait_for(lambda: pg.evaluate("() => !!document.querySelector('.qsheet, [data-amt=\"optsync\"]')"), 30)
        time.sleep(0.8)
        e3 = pg.evaluate("""() => {
          const os = document.querySelector('[data-amt="optsync"]');
          const bal = document.querySelector('[data-amt="balance"]');
          return { hasSheet: !!document.querySelector('.qsheet'), os: os ? { txt: os.innerText.replace(/\\s+/g, ' '), add: os.dataset.add, total: os.dataset.total, dp: os.dataset.dp, bl: os.dataset.bl } : null,
                   bal: bal ? bal.innerText.replace(/\\s+/g, ' ') : '' };
        }""")
        check("E3 admin 고객 카드 — 옵션 반영 잔금 안내(옵션 +240,000 · 총액 3,440,000 · 계약금 1,600,000 · 잔금 1,840,000) · 잔금 칸 1,840,000원",
              okid and e3["os"] is not None and e3["os"]["add"] == "240000" and e3["os"]["total"] == "3440000"
              and e3["os"]["dp"] == "1600000" and e3["os"]["bl"] == "1840000"
              and "1,840,000" in e3["bal"] and "3,440,000" in e3["os"]["txt"] and "1,600,000" in e3["os"]["txt"], e3)
        shot(pg, "admin-390-customer-option-sync.png")
        shot_el(pg, '[data-amt="optsync"]', "admin-390-option-sync-money.png")
        # 📄 견적서 · 계약서 (qiDoc) — 옵션 추가금이 총액·잔금에 반영, 계약금은 기본 트림 50% 고정
        pg.evaluate("(qid) => { const b = document.querySelector('[data-qdoc=\"' + qid + '\"]'); if (b) b.click(); }", Q_CARE)
        okq = wait_for(lambda: pg.evaluate("() => { const m = document.getElementById('qi-modal'); return m && !m.hidden; }"), 12)
        time.sleep(0.6)
        e5a = pg.evaluate("""() => {
          const sw = document.getElementById('qi-sumwrap'), b = document.getElementById('qi-body');
          const ta = document.querySelector('#qi-body textarea[data-qi="notes"]');
          return { sum: sw ? sw.innerText.replace(/\\s+/g, ' ') : '', body: b ? b.innerText.replace(/\\s+/g, ' ') : '', notes: ta ? ta.value : '' };
        }""")
        check("E5 admin 견적서(qiDoc) — 고객 옵션 반영 총액 3,440,000원 · 특약에 「선택 옵션 반영 · 옵션 추가금 +240,000원」 안내",
              okq and "3,440,000" in e5a["sum"] and "선택 옵션 반영" in e5a["notes"] and "옵션 추가금 +240,000원" in e5a["notes"],
              (e5a["sum"][:160], e5a["notes"][-120:]))
        pg.evaluate("() => { const b = document.querySelector('#qi-modal [data-qi-kind=\"계약서\"]'); if (b) b.click(); }")
        time.sleep(0.7)
        e5b = pg.evaluate("() => { const b = document.getElementById('qi-body'); return b ? b.innerText.replace(/\\s+/g, ' ') : ''; }")
        check("E6 admin 계약서(qiDoc) — 총액 3,440,000원 · 계약금 1,600,000원(고정) · 잔금 1,840,000원",
              all(x in e5b for x in ["3,440,000", "1,600,000", "1,840,000"]), e5b[:260])
        shot(pg, "admin-390-quote-contract-option.png")
        pg.evaluate("() => { const m = document.getElementById('qi-modal'); if (m) m.hidden = true; }")
        time.sleep(0.2)
        ovE = overflow(pg)
        check("E4 admin 390 가로 넘침 0 · 오류 0",
              ovE <= 0 and not rec["console"] and not rec["pageerror"], (ovE, rec["console"][:2], rec["pageerror"][:2]))
        ctx.close()

        # ---------- F2) care-doc 옵션 결과 없음 — 기본 금액 그대로 ----------
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + f"care-doc.html?id={Q_CARE}&stage=1", wait_until="load")
        okdoc0 = wait_for(lambda: pg.evaluate("!!document.querySelector('.pages .page')"), 25)
        time.sleep(0.4)
        doc0 = pg.evaluate("() => document.body.innerText.replace(/\\s+/g, ' ')")
        check("F2 care-doc(옵션 결과 없음) — 총액 3,200,000 · 계약금 1,600,000 · 잔금 1,600,000",
              okdoc0 and all(x in doc0 for x in ["3,200,000", "1,600,000"]), doc0[:200])
        ctx.close()

        # ---------- H) options.html(구 옵션 링크) — 같은 공식 ----------
        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 390, 844, ctl)
        pg.goto(base + "options.html?r=" + res_code, wait_until="load")
        time.sleep(0.8)
        hopt = pg.evaluate("""() => {
          const pd = document.querySelector('.line.paydep'), pb = document.querySelector('.line.paybal'), gr = document.querySelector('.grand');
          const sms = document.querySelector('a[href^="sms:"]');
          return { pd: pd ? pd.innerText.replace(/\\s+/g, ' ') : '', pb: pb ? pb.innerText.replace(/\\s+/g, ' ') : '',
                   grand: gr ? gr.innerText.replace(/\\s+/g, ' ') : '', sms: sms ? decodeURIComponent(sms.getAttribute('href') || '') : '' };
        }""")
        check("H1 options.html 결과 링크 — 최종 금액 3,440,000원 · 계약금 1,600,000원(고정) · 잔금 1,840,000원",
              "3,440,000" in hopt["grand"] and "1,600,000" in hopt["pd"] and "1,840,000" in hopt["pb"],
              hopt)
        check("H2 options.html 문자 본문 — 계약금 1,600,000원(고정) · 잔금 1,840,000원(옵션 추가금 반영)",
              "계약금 1,600,000원 (기본 트림 50% 고정)" in hopt["sms"] and "잔금 1,840,000원 (옵션 추가금 반영)" in hopt["sms"],
              hopt["sms"][:220])
        shot(pg, "options-390-option240.png")
        check("H3 options.html 390 가로 넘침 0 · 오류 0",
              overflow(pg) <= 0 and not rec["console"] and not rec["pageerror"], (overflow(pg), rec["console"][:2], rec["pageerror"][:2]))
        ctx.close()

        # ---------- G) 360 · 1280 캡처 ----------
        ctl = new_ctl()
        ctl["get_inquiries"] = []
        ctx, pg, rec = new_page(browser, 360, 800, ctl)
        pg.goto(base + f"care-beta.html?token={TOKEN}&c={code_paid}&p4={P4}", wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(0.5)
        pg.evaluate("""() => { const b = document.querySelector('#aiDetailSection [data-act="win"][data-v="600x800"]'); if (b) b.click(); }""")
        time.sleep(0.6)
        h360 = hero(pg)
        pg.evaluate("() => document.getElementById('aiBtnDone').click()")
        wait_for(lambda: pg.evaluate("!document.getElementById('aiSheet').hidden"), 8)
        time.sleep(0.4)
        sh360 = pg.evaluate("() => { const s = document.getElementById('aiSheetIn'); const r = s.getBoundingClientRect(); return { fit: r.left >= 0 && r.right <= innerWidth + 1, txt: s.innerText.replace(/\\s+/g, ' ') }; }")
        shot(pg, "care-beta-360-option240-sheet.png")
        shot_el(pg, "#aiSheetIn .aline.paydep", "care-beta-360-option240-sheet-money.png")
        check("G1 360 care-beta — 히어로 3,440,000 / 1,600,000 / 1,840,000 · 시트 뷰포트 안 · 가로 넘침 0 · 오류 0",
              h360["total"] == 3440000 and h360["dep"] == 1600000 and h360["bal"] == 1840000 and sh360["fit"]
              and overflow(pg) <= 0 and not rec["console"] and not rec["pageerror"],
              (h360, sh360["fit"], overflow(pg)))
        ctx.close()

        ctl = new_ctl()
        ctx, pg, rec = new_page(browser, 1280, 900, ctl)
        pg.goto(base + f"care-beta.html?token={TOKEN}&c={code_paid}&p4={P4}", wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 25)
        time.sleep(0.5)
        pg.evaluate("""() => { const b = document.querySelector('#aiDetailSection [data-act="win"][data-v="600x800"]'); if (b) b.click(); }""")
        time.sleep(0.6)
        h1280 = hero(pg)
        shot(pg, "care-beta-1280-option240-hero.png")
        check("G2 1280 care-beta — 히어로 3,440,000 / 1,600,000 / 1,840,000 · 가로 넘침 0 · 오류 0",
              h1280["total"] == 3440000 and h1280["dep"] == 1600000 and h1280["bal"] == 1840000
              and overflow(pg) <= 0 and not rec["console"] and not rec["pageerror"], (h1280, overflow(pg)))
        ctx.close()

        browser.close()

    out_json = os.path.join(args.out, "result.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({"pass": len(PASS), "fail": len(FAIL), "results": RESULTS}, f, ensure_ascii=False, indent=2)
    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록: " + ", ".join(FAIL))
    print("result.json → " + out_json)
    raise SystemExit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""고객케어(care-admin.html) 개별 삭제(2단계 인라인 확인) 검수 (2026-12-27).

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다. 실제 DB 쓰기 0건 —
Supabase RPC(relocation_admin · care_admin · care_inquiry_delete)는 전부 route 에서 가로채 모의 응답합니다.

  A) 390 로드 — 카드마다 삭제 버튼 1개 · 터치 44px 이상 · 카드 안 · 가로 넘침 0
  B) 첫 탭 `삭제` → 인라인 확인 바(`이 건을 삭제할까요?` · 취소 · 삭제 확정) · 모달/alert 0
     · 이 단계에서는 서버 삭제 요청 0 (실수로 한 번 눌러 바로 지워지지 않음)
  C) `취소` → 확인 바 닫힘 · 카드 유지 · 삭제 요청 0
  D) `삭제 확정` → relocation_admin p_action 'delete' + id 전송 1회 · 카드 제거 · 토스트 `삭제했습니다`
     · 그 주문의 고객 문의(케어 cascade)도 패널에서 함께 사라짐 · 기기 저장(진행·케어·옵션 결과) 정리
  E) 실패 응답 → 카드 유지 · 확인 바 유지 · 오류 토스트
  F) 고객 문의 항목 `삭제` → 확인 바 → `삭제 확정` → care_inquiry_delete(p_key, p_id) 1회 · 항목 제거 · 토스트
  G) 문의 삭제 SQL 미적용(404 PGRST202) → 항목 유지 · 안내 토스트 · 콘솔 오류 0
  H) 360px — 가로 넘침 0 · 확인 바 카드 안 · 버튼 44px 이상
  I) 명도 대비 4.5:1 이상 (삭제 버튼·확인 바 글자·확정 버튼·취소 버튼·보조 문구)

고객명·연락처·주소는 전부 검수용 가짜 값(테스트고객 · 010-0000-0000 · 테스트시 테스트구)입니다.
계약 금액도 실제 금액이 아닌 예시값(3,600,000원)입니다.

사용:
    python3 scripts/verify-care-admin-delete-20261227.py --shots /workspace/shots/care-admin-delete-20261227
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
PORT = int(os.environ.get("BEO_CARE_DEL_TEST_PORT", "8897"))
SHOTS_DEFAULT = "/workspace/shots/care-admin-delete-20261227"

TEST_NAME = "테스트고객"
TEST_PHONE = "010-0000-0000"

Q_CONTRACT_ID = "aaaa1111-2222-3333-4444-555566667777"
Q_PAID_ID = "bbbb2222-3333-4444-5555-666677778888"
Q_DONE_ID = "cccc3333-4444-5555-6666-777788889999"

INQ_1 = "11111111-aaaa-bbbb-cccc-222222222222"   # Q_CONTRACT_ID 문의 (카드 삭제 시 cascade 로 사라져야 함)
INQ_2 = "33333333-aaaa-bbbb-cccc-444444444444"   # Q_PAID_ID 문의 (문의 삭제 성공)
INQ_3 = "55555555-aaaa-bbbb-cccc-666666666666"   # Q_PAID_ID 문의 (SQL 미적용 실패)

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
        "memo": "[진행] 상담중\n[금액] 공급가액 3,272,727 합계 3,600,000\n[결제·증빙] 계좌입금\n[케어1] 2026-12-26 10:00",
    },
    {
        "id": Q_PAID_ID,
        "customer_name": TEST_NAME,
        "customer_phone": TEST_PHONE,
        "booth_type": "슈퍼싱글 플러스",
        "brand": "[신규부스] 슈퍼싱글 플러스",
        "width_mm": 1300, "depth_mm": 2000, "height_mm": None,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "5", "to_elevator": "없음",
        "status": "contacted",
        "created_at": "2026-12-25T05:10:00+00:00",
        "memo": "[진행] 예약확정\n[설치일] 2027-01-05 오전\n[금액] 공급가액 3,272,727 합계 3,600,000\n[결제·증빙] 계좌입금\n[케어1] 2026-12-25 15:00",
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

MOCK_CARE_STATE = [
    {"id": Q_CONTRACT_ID, "token": "a" * 32, "token_at": "2026-12-26T03:10:00+00:00", "phone4": True,
     "has_3d": True, "inquiries_new": 1, "inquiries_all": 1, "last_inquiry_at": "2026-12-26T04:00:00+00:00"},
    {"id": Q_PAID_ID, "token": "b" * 32, "token_at": "2026-12-25T05:20:00+00:00", "phone4": True,
     "has_3d": True, "inquiries_new": 2, "inquiries_all": 2, "last_inquiry_at": "2026-12-27T01:00:00+00:00"},
]

MOCK_INQUIRIES = [
    {"id": INQ_1, "quote_id": Q_CONTRACT_ID, "customer_name": TEST_NAME, "customer_phone": TEST_PHONE,
     "message": "테스트 문의 1 — 이 주문과 함께 지워져야 합니다.", "status": "new", "reply": None,
     "replied_at": None, "created_at": "2026-12-26T04:00:00+00:00"},
    {"id": INQ_2, "quote_id": Q_PAID_ID, "customer_name": TEST_NAME, "customer_phone": TEST_PHONE,
     "message": "테스트 문의 2 — 개별 삭제 성공 대상입니다.", "status": "new", "reply": None,
     "replied_at": None, "created_at": "2026-12-26T09:00:00+00:00"},
    {"id": INQ_3, "quote_id": Q_PAID_ID, "customer_name": TEST_NAME, "customer_phone": TEST_PHONE,
     "message": "테스트 문의 3 — SQL 미적용 안내 대상입니다.", "status": "read", "reply": None,
     "replied_at": None, "created_at": "2026-12-27T01:00:00+00:00"},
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
                act = payload.get("p_action")
                rec["calls"].append({"rpc": "relocation_admin", "action": act, "payload": payload})
                if act == "list":
                    route.fulfill(status=200, content_type="application/json",
                                  body=json.dumps({"ok": True, "quotes": MOCK_QUOTES}, ensure_ascii=False))
                elif act == "delete":
                    mode = rec["mode"].get("quote", "ok")
                    if mode == "fail":
                        route.fulfill(status=200, content_type="application/json",
                                      body=json.dumps({"ok": False, "error": "boom"}))
                    elif mode == "notfound":
                        route.fulfill(status=200, content_type="application/json",
                                      body=json.dumps({"ok": False, "error": "찾을 수 없습니다"}))
                    else:
                        route.fulfill(status=200, content_type="application/json",
                                      body=json.dumps({"ok": True, "id": payload.get("p_payload", {}).get("id", "")}))
                else:
                    route.fulfill(status=200, content_type="application/json",
                                  body=json.dumps({"ok": True, "id": payload.get("p_payload", {}).get("id", "")}))
                return
            if "/rest/v1/rpc/care_admin" in u:
                act = payload.get("p_action")
                rec["calls"].append({"rpc": "care_admin", "action": act, "payload": payload})
                if act == "state":
                    data = {"ok": True, "orders": MOCK_CARE_STATE}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": MOCK_INQUIRIES}
                else:
                    data = {"ok": True}
                route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
                return
            if "/rest/v1/rpc/care_inquiry_delete" in u:
                rec["calls"].append({"rpc": "care_inquiry_delete", "action": "delete", "payload": payload})
                mode = rec["mode"].get("inq", "ok")
                if mode == "missing":
                    route.fulfill(status=404, content_type="application/json",
                                  body=json.dumps({"code": "PGRST202", "details": None, "hint": None,
                                                   "message": "Could not find the function public.care_inquiry_delete(p_id, p_key) in the schema cache"},
                                                  ensure_ascii=False))
                elif mode == "fail":
                    route.fulfill(status=200, content_type="application/json",
                                  body=json.dumps({"ok": False, "error": "boom"}))
                elif mode == "unauthorized":
                    route.fulfill(status=200, content_type="application/json",
                                  body=json.dumps({"ok": False, "error": "unauthorized"}))
                else:
                    route.fulfill(status=200, content_type="application/json",
                                  body=json.dumps({"ok": True, "id": payload.get("p_id", "")}))
                return
            route.fulfill(status=200, content_type="application/json", body="{}")
            return
        rec["blocked"].append(u[:120])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


INIT_JS = """
try {
  localStorage.setItem('beo_relocation_admin_key', 'test-admin-key');
  localStorage.setItem('beo-pipeline-v1', JSON.stringify({
    'aaaa1111-2222-3333-4444-555566667777': { stage: 'talk' },
    'bbbb2222-3333-4444-5555-666677778888': { stage: 'reserved' }
  }));
  localStorage.setItem('beo-care-v1', JSON.stringify({
    'aaaa1111-2222-3333-4444-555566667777': { s1: '2026-12-26 10:00', at: '2026-12-26T01:00:00Z' }
  }));
  localStorage.setItem('beo-care-option-result-v1', JSON.stringify({
    'aaaa1111-2222-3333-4444-555566667777': { code: 'test-code', at: '2026-12-26' }
  }));
} catch (e) {}
"""


def new_page(browser, vw, vh):
    rec = {"console": [], "pageerror": [], "calls": [], "blocked": [], "dialogs": [],
           "mode": {"quote": "ok", "inq": "ok"}}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.add_init_script(INIT_JS)
    page = ctx.new_page()
    page.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    page.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    page.on("dialog", lambda d: (rec["dialogs"].append(d.type + ":" + d.message[:120]), d.dismiss()))
    page.route("**/*", make_route(rec))
    return ctx, page, rec


def card(page, qid):
    return page.locator(f'[data-cid="{qid}"]')


def del_calls(rec):
    return [c for c in rec["calls"] if c["rpc"] in ("relocation_admin", "care_inquiry_delete") and c["action"] == "delete"]


CONTRAST_JS = """
() => {
  function rgb(s){ const m = s.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/); return m ? [+m[1], +m[2], +m[3]] : null; }
  function lum(c){ const a = c.map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
    return 0.2126 * a[0] + 0.7152 * a[1] + 0.0722 * a[2]; }
  function bgOf(el){ let e = el; while (e) { const c = rgb(getComputedStyle(e).backgroundColor);
      if (c && getComputedStyle(e).backgroundColor !== 'rgba(0, 0, 0, 0)') return c; e = e.parentElement; } return [255,255,255]; }
  function ratio(el){ const f = rgb(getComputedStyle(el).color), b = bgOf(el);
    const l1 = lum(f), l2 = lum(b); const hi = Math.max(l1, l2), lo = Math.min(l1, l2); return (hi + 0.05) / (lo + 0.05); }
  const out = {};
  for (const [k, sel] of Object.entries({delbtn: '.delbtn', dq: '.delbox .dq', small: '.delbox .dq small',
                                         ok: '.delbox .db.ok', cancel: '.delbox .db.cancel'})) {
    const el = document.querySelector(sel);
    if (el) out[k] = Math.round(ratio(el) * 100) / 100;
  }
  return out;
}
"""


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
        time.sleep(0.4)

        n_cards = pg.locator("article.cust").count()
        n_btns = pg.locator("article.cust .delbtn").count()
        check("A1 카드 3장 · 카드마다 삭제 버튼 1개", n_cards == 3 and n_btns == 3, f"cards={n_cards} btns={n_btns}")
        check("A2 삭제 버튼 터치 44px 이상 · 카드 안 · 텍스트 `삭제`",
              pg.evaluate("""() => Array.from(document.querySelectorAll('article.cust .delbtn')).every(b => {
                  const r = b.getBoundingClientRect(); const c = b.closest('article.cust').getBoundingClientRect();
                  return r.height >= 44 && r.width >= 44 && r.left >= c.left - 0.5 && r.right <= c.right + 0.5 && b.textContent.trim() === '삭제';
                })"""))
        check("A3 390 가로 넘침 0", pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        c0 = pg.evaluate(CONTRAST_JS)
        check("A4 삭제 버튼 명도 대비 4.5:1 이상", c0.get("delbtn", 0) >= 4.5, json.dumps(c0, ensure_ascii=False))
        pg.screenshot(path=shot("care_del_btn_390.png"))

        # ---------- B) 첫 탭 → 인라인 확인 바 (아직 삭제 요청 0) ----------
        btn1 = card(pg, Q_CONTRACT_ID).locator(".delbtn")
        check("B1 기본 카드(입금 전) 삭제 버튼 보임", btn1.is_visible())
        btn1.click()
        time.sleep(0.25)
        box = card(pg, Q_CONTRACT_ID).locator("[data-delbox]")
        check("B2 첫 탭 → 카드 안 인라인 확인 바", box.count() == 1 and box.is_visible() and box.locator(".dq").inner_text().split("\n")[0].strip() == "이 건을 삭제할까요?",
              box.inner_text().replace("\n", " / ") if box.count() else "없음")
        check("B3 확인 바 버튼 = 취소 · 삭제 확정",
              box.locator("[data-del-cancel]").inner_text().strip() == "취소" and box.locator("[data-del-ok]").inner_text().strip() == "삭제 확정")
        check("B4 확인 전에는 삭제 요청 0 · 카드 유지 · 모달/alert 0",
              len(del_calls(rec)) == 0 and card(pg, Q_CONTRACT_ID).count() == 1 and len(rec["dialogs"]) == 0,
              f"delCalls={len(del_calls(rec))} dialogs={len(rec['dialogs'])}")
        check("B5 확인 바 버튼 터치 44px 이상 · 확인 바 카드 안",
              pg.evaluate("""() => { const b = document.querySelector('[data-delbox]'); const cr = b.closest('article.cust').getBoundingClientRect(); const br = b.getBoundingClientRect();
                  return Array.from(b.querySelectorAll('.db')).every(x => x.getBoundingClientRect().height >= 44) && br.left >= cr.left - 0.5 && br.right <= cr.right + 0.5; }"""))
        c1 = pg.evaluate(CONTRAST_JS)
        check("B6 확인 바 글자·버튼 명도 대비 4.5:1 이상",
              all(c1.get(k, 0) >= 4.5 for k in ("dq", "small", "ok", "cancel")), json.dumps(c1, ensure_ascii=False))
        check("B7 첫 탭 뒤 포커스가 취소(안전한 기본값)에", pg.evaluate("() => document.activeElement && document.activeElement.getAttribute('data-del-cancel')") == f"quote:{Q_CONTRACT_ID}")
        box.scroll_into_view_if_needed()
        time.sleep(0.25)
        pg.screenshot(path=shot("care_del_confirm_390.png"))

        # ---------- C) 취소 ----------
        box.locator("[data-del-cancel]").click()
        time.sleep(0.25)
        check("C1 취소 → 확인 바 닫힘 · 카드 유지 · 삭제 요청 0",
              card(pg, Q_CONTRACT_ID).locator("[data-delbox]").count() == 0
              and card(pg, Q_CONTRACT_ID).locator(".delbtn").count() == 1
              and len(del_calls(rec)) == 0)
        check("C2 취소 뒤 포커스가 삭제 버튼으로 복귀",
              pg.evaluate("() => document.activeElement && document.activeElement.getAttribute('data-del')") == f"quote:{Q_CONTRACT_ID}")

        # ---------- D) 삭제 확정 → 성공 ----------
        card(pg, Q_CONTRACT_ID).locator(".delbtn").click()
        time.sleep(0.2)
        card(pg, Q_CONTRACT_ID).locator("[data-del-ok]").click()
        time.sleep(0.35)
        dc = del_calls(rec)
        check("D1 relocation_admin delete 1회 — id 일치",
              len(dc) == 1 and dc[0]["rpc"] == "relocation_admin" and dc[0]["payload"].get("p_key") == "test-admin-key"
              and dc[0]["payload"].get("p_payload", {}).get("id") == Q_CONTRACT_ID,
              json.dumps(dc[0]["payload"].get("p_payload") if dc else None, ensure_ascii=False))
        check("D2 성공 → 카드 부드럽게 제거(카드 3→2) · 확인 바 없음",
              card(pg, Q_CONTRACT_ID).count() == 0 and pg.locator("article.cust").count() == 2
              and pg.locator("[data-delbox]").count() == 0)
        toast_txt = pg.evaluate("() => document.getElementById('toast').textContent")
        toast_show = pg.evaluate("() => document.getElementById('toast').classList.contains('show')")
        check("D3 하단 토스트 `삭제했습니다` 표시", toast_txt.strip() == "삭제했습니다" and toast_show, f"{toast_txt!r} show={toast_show}")
        pg.screenshot(path=shot("care_del_done_toast_390.png"))
        # cascade — 그 주문의 문의는 패널에서도 사라짐
        pg.click("#inq-h")
        time.sleep(0.3)
        inq_txt = pg.locator(".inq").inner_text() if pg.locator(".inq").count() else ""
        check("D4 그 주문의 고객 문의(케어 cascade)도 함께 사라짐",
              "테스트 문의 1" not in inq_txt and "테스트 문의 2" in inq_txt and "전체 2건" in inq_txt,
              inq_txt.replace("\n", " ")[:160])
        pg.click("#inq-h")
        time.sleep(0.2)
        # 기기 저장 정리
        ls = pg.evaluate("""() => ({pipe: JSON.parse(localStorage.getItem('beo-pipeline-v1') || '{}'),
                                    care: JSON.parse(localStorage.getItem('beo-care-v1') || '{}'),
                                    opt: JSON.parse(localStorage.getItem('beo-care-option-result-v1') || '{}')})""")
        k = Q_CONTRACT_ID
        check("D5 기기 저장(진행·케어·옵션 결과) 정리", (k not in ls["pipe"]) and (k not in ls["care"]) and (k not in ls["opt"]),
              json.dumps({x: (k in ls[x]) for x in ls}))
        ph_txt = pg.locator(".phasebar").text_content() or ""
        check("D6 단계 탭 숫자 갱신 — 전체 3명→2명 · 입금 전 0",
              "전체 2명" in ph_txt and "입금 전 0" in ph_txt.replace("\n", " ").replace("  ", " "), ph_txt)

        # ---------- E) 실패 → 카드 유지 + 오류 토스트 ----------
        rec["mode"]["quote"] = "fail"
        card(pg, Q_DONE_ID).locator(".delbtn").click()
        time.sleep(0.2)
        card(pg, Q_DONE_ID).locator("[data-del-ok]").click()
        time.sleep(0.35)
        t_fail = pg.evaluate("() => document.getElementById('toast').textContent")
        check("E1 서버 오류 → 카드 유지 · 확인 바 유지 · 오류 토스트",
              card(pg, Q_DONE_ID).count() == 1 and card(pg, Q_DONE_ID).locator("[data-delbox]").count() == 1
              and "삭제하지 못했습니다" in t_fail and "boom" in t_fail, t_fail)
        check("E2 실패 뒤 삭제 확정 버튼 다시 활성(재시도 가능)",
              not card(pg, Q_DONE_ID).locator("[data-del-ok]").is_disabled())
        # 취소로 닫고 정리
        card(pg, Q_DONE_ID).locator("[data-del-cancel]").click()
        time.sleep(0.2)
        check("E3 취소 → 카드 그대로 · 확인 바 닫힘",
              card(pg, Q_DONE_ID).count() == 1 and card(pg, Q_DONE_ID).locator("[data-delbox]").count() == 0)
        rec["mode"]["quote"] = "ok"

        # 서버에 이미 없는 건(not found) → 성공 처리
        rec["mode"]["quote"] = "notfound"
        card(pg, Q_DONE_ID).locator(".delbtn").click()
        time.sleep(0.2)
        card(pg, Q_DONE_ID).locator("[data-del-ok]").click()
        time.sleep(0.35)
        t_nf = pg.evaluate("() => document.getElementById('toast').textContent")
        check("E4 이미 없는 건(not found) → 카드 정리 + `삭제했습니다`",
              card(pg, Q_DONE_ID).count() == 0 and t_nf.strip() == "삭제했습니다" and pg.locator("article.cust").count() == 1, t_nf)
        rec["mode"]["quote"] = "ok"

        # ---------- F) 고객 문의 개별 삭제 ----------
        pg.click("#inq-h")
        time.sleep(0.3)
        item2 = pg.locator(f'.inq-item:has([data-del="inq:{INQ_2}"])')
        check("F1 고객 문의 항목마다 삭제 버튼 · 터치 44px 이상",
              pg.locator(".inq-item .delbtn").count() == 2
              and pg.evaluate("() => Array.from(document.querySelectorAll('.inq-item .delbtn')).every(b => b.getBoundingClientRect().height >= 44)"))
        item2.scroll_into_view_if_needed(); time.sleep(0.2)
        item2.locator(".delbtn").click()
        time.sleep(0.25)
        ibox = pg.locator(f'.inq-item:has([data-delbox="inq:{INQ_2}"]) [data-delbox]')
        check("F2 문의 첫 탭 → 인라인 확인 바 · 아직 요청 0",
              ibox.count() == 1 and "이 건을 삭제할까요?" in ibox.inner_text() and not any(c["rpc"] == "care_inquiry_delete" for c in rec["calls"]))
        ibox.scroll_into_view_if_needed(); time.sleep(0.2)
        pg.screenshot(path=shot("care_inq_confirm_390.png"))
        ibox.locator("[data-del-ok]").click()
        time.sleep(0.35)
        ic = [c for c in rec["calls"] if c["rpc"] == "care_inquiry_delete"]
        check("F3 care_inquiry_delete 1회 — p_key·p_id 일치",
              len(ic) == 1 and ic[0]["payload"].get("p_key") == "test-admin-key" and ic[0]["payload"].get("p_id") == INQ_2,
              json.dumps(ic[0]["payload"] if ic else None, ensure_ascii=False))
        check("F4 문의 항목 제거 · 나머지 유지 · 토스트 `삭제했습니다`",
              ("테스트 문의 2" not in pg.locator(".inq").inner_text())
              and ("테스트 문의 3" in pg.locator(".inq").inner_text())
              and pg.evaluate("() => document.getElementById('toast').textContent").strip() == "삭제했습니다")
        pg.screenshot(path=shot("care_inq_done_toast_390.png"))

        # ---------- G) 문의 삭제 SQL 미적용 → 안내만, 항목 유지 ----------
        rec["mode"]["inq"] = "missing"
        item3 = pg.locator(f'.inq-item:has([data-del="inq:{INQ_3}"])')
        item3.locator(".delbtn").click()
        time.sleep(0.25)
        pg.locator(f'[data-delbox="inq:{INQ_3}"] [data-del-ok]').click()
        time.sleep(0.35)
        t_miss = pg.evaluate("() => document.getElementById('toast').textContent")
        console_real = [m for m in rec["console"] if "status of 404" not in m]
        miss_item = pg.locator('.inq-item:has-text("테스트 문의 3")')
        check("G1 SQL 미적용(404) → 항목 유지 · 안내 토스트 · JS 오류 0",
              miss_item.count() == 1 and miss_item.locator(f'[data-delbox="inq:{INQ_3}"]').count() == 1
              and "아직 서버에 연결되지 않았습니다" in t_miss
              and not console_real and not rec["pageerror"],
              f"item={miss_item.count()} box={miss_item.locator(f'[data-delbox=\"inq:{INQ_3}\"]').count()} toast={t_miss!r} console={console_real[:2]} pageerr={rec['pageerror'][:2]}")
        pg.locator(f'[data-delbox="inq:{INQ_3}"] [data-del-cancel]').click()
        time.sleep(0.2)
        rec["mode"]["inq"] = "ok"

        console_real = [m for m in rec["console"] if "status of 404" not in m]
        check("G2 390 페이지 JS 오류 0 · pageerror 0 · 모달/alert 0 (모의 404 리소스 로그 제외)",
              (not console_real) and (not rec["pageerror"]) and (not rec["dialogs"]),
              str((console_real + rec["pageerror"] + rec["dialogs"])[:3]))
        check("G3 390 최종 가로 넘침 0",
              pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        ctx.close()

        # ---------- H) 360px ----------
        ctx3, pg3, rec3 = new_page(browser, 360, 800)
        pg3.goto(base + "care-admin.html", wait_until="load")
        pg3.wait_for_selector('[data-kpi="contract"]', timeout=8000)
        time.sleep(0.4)
        check("H1 360 삭제 버튼 카드 안 · 터치 44px 이상 · 가로 넘침 0",
              pg3.evaluate("""() => { const doc = document.documentElement.scrollWidth - document.documentElement.clientWidth;
                  const ok = Array.from(document.querySelectorAll('article.cust .delbtn')).every(b => { const r = b.getBoundingClientRect(); const c = b.closest('article.cust').getBoundingClientRect();
                    return r.height >= 44 && r.left >= c.left - 0.5 && r.right <= c.right + 0.5; });
                  const card0 = document.querySelector('article.cust'); return doc === 0 && ok && card0.scrollWidth - card0.clientWidth === 0; }"""))
        pg3.screenshot(path=shot("care_del_btn_360.png"))
        card(pg3, Q_PAID_ID).locator(".delbtn").click()
        time.sleep(0.25)
        check("H2 360 확인 바 카드 안 · 버튼 44px 이상 · 가로 넘침 0",
              pg3.evaluate("""() => { const doc = document.documentElement.scrollWidth - document.documentElement.clientWidth;
                  const b = document.querySelector('[data-delbox]'); if (!b) return false;
                  const cr = b.closest('article.cust').getBoundingClientRect(); const br = b.getBoundingClientRect();
                  return doc === 0 && b.scrollWidth - b.clientWidth === 0 && br.left >= cr.left - 0.5 && br.right <= cr.right + 0.5
                    && Array.from(b.querySelectorAll('.db')).every(x => x.getBoundingClientRect().height >= 44 && x.getBoundingClientRect().right <= cr.right + 0.5); }"""))
        pg3.locator("[data-delbox]").scroll_into_view_if_needed(); time.sleep(0.25)
        pg3.screenshot(path=shot("care_del_confirm_360.png"))
        pg3.locator("[data-del-cancel]").click(); time.sleep(0.2)
        pg3.click("#inq-h"); time.sleep(0.3)
        pg3.locator(".inq .delbtn").first.scroll_into_view_if_needed(); time.sleep(0.2)
        pg3.locator(".inq .delbtn").first.click(); time.sleep(0.25)
        check("H3 360 문의 확인 바 가로 넘침 0 · 버튼 카드 밖으로 안 넘침",
              pg3.evaluate("""() => { const doc = document.documentElement.scrollWidth - document.documentElement.clientWidth;
                  const b = document.querySelector('.inq [data-delbox]'); if (!b) return false;
                  const ir = b.closest('.inq').getBoundingClientRect(); const br = b.getBoundingClientRect();
                  return doc === 0 && b.scrollWidth - b.clientWidth === 0 && br.right <= ir.right + 0.5
                    && Array.from(b.querySelectorAll('.db')).every(x => x.getBoundingClientRect().height >= 44); }"""))
        pg3.screenshot(path=shot("care_inq_confirm_360.png"))
        check("H4 360 콘솔 오류 0 · pageerror 0", (not rec3["console"]) and (not rec3["pageerror"]),
              str((rec3["console"] + rec3["pageerror"])[:2]))
        ctx3.close()

        # ---------- I) 1440 ----------
        ctx4, pg4, rec4 = new_page(browser, 1440, 900)
        pg4.goto(base + "care-admin.html", wait_until="load")
        pg4.wait_for_selector('[data-kpi="paid"]', timeout=8000)
        time.sleep(0.35)
        check("I1 1440 가로 넘침 0 · 콘솔 오류 0",
              pg4.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0
              and (not rec4["console"]) and (not rec4["pageerror"]))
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

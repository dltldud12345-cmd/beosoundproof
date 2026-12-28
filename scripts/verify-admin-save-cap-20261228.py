#!/usr/bin/env python3
"""admin.html 「서버 저장 경로를 찾지 못했습니다」 none 캐시 핫픽스 검수 (2026-12-28).

보고: admin.html ⚡ 수정 저장이 「⚠ 서버 저장 경로를 찾지 못했습니다 — 이 기기에만 반영됐습니다」로 실패.
원인: localStorage CAP_KEY(beo-pipeline-db-cap)에 "none" 이 한 번 저장되면 24시간 동안 실제 RPC 를
      호출조차 하지 않고 reject 하던 로직.
검수 환경: 로컬 정적 서버 + Playwright(Chromium) 390×844. 운영 DB 쓰기 0건 — Supabase RPC 는 전부
          route 에서 가로채 모의 응답한다. 고객명은 전부 가명 `고객A`(금액도 예시값).

  S0) 정적 — 3개 관리자 페이지(admin · relocation-admin · care-admin)에 「none = 저장 차단」 잔존 0
      · 「none」을 읽으면 삭제 후 "" 반환 · 실패를 none 으로 기억하지 않음
  S1) admin · CAP_KEY="none"(1시간 전) 미리 심음 → ⚡ 수정 저장 → 실제 relocation_admin(update) 호출 · 200 → ✓ 저장됨
  S2) admin · CAP_KEY="none" + 목 RPC 404(3경로) → 실제 에러·상태코드 표시(고정 문구 없음) · none 재저장 없음
      → 목 RPC 200 복귀 후 다시 저장 → 즉시 재시도 성공
  S3) admin · CAP_KEY="none" + ① relocation_admin "unknown action" → ② relocation_admin_update 로 넘어가 성공
      → 다음 저장은 기억된 ②를 첫 경로로 호출
  S4) admin · CAP_KEY="none" + unauthorized → 1경로에서 멈추고 「관리자 키가 만료되었거나 맞지 않습니다 (unauthorized)」
      · none 기억 없음 → 200 복귀 후 재저장 성공
  S5) relocation-admin.html · CAP_KEY="none" → 제시가 저장 · 진행 단계 저장 모두 실제 RPC 시도 / 404 시 실제 코드 표시
  S6) care-admin.html · CAP_KEY="none" → 케어 단계 기록이 실제 RPC 를 시도

사용:
    python3 scripts/verify-admin-save-cap-20261228.py [--shots /workspace/shots/admin-save-cap-20261228]
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import threading
from urllib.parse import urlparse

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
PORT = int(os.environ.get("BEO_ADMIN_CAP_PORT", "8903"))
SHOTS_DEFAULT = "/workspace/shots/admin-save-cap-20261228"

CASE_NAME = "고객A"
CASE_PHONE = "010-0000-0000"

Q_NEW = "aaaa1111-2222-3333-4444-555566667777"     # 신규설치 (admin 신규설치 탭 · care-admin 노출)
Q_RELOC = "bbbb2222-3333-4444-5555-666677778888"   # 이전설치 (relocation-admin 기본 목록)

SIM_SPEC = {
    "model": "ss", "w": 1300, "d": 2000,
    "ab": "beige", "sl": "oak", "sp": "back",
    "light": "cob", "lt": "4000",
    "win": "none", "wp": "right", "pr": "none",
    "door": "right", "hg": "right", "fl": "oak",
}


def new_memo():
    return ("[진행] 예약확정\n"
            "[설치일] 2027-01-05 오전\n"
            "[금액] 공급가액 2,909,091 / 부가세 290,909 / 합계 3,200,000 / 계약금 640,000\n"
            "[결제·증빙] 계좌입금\n"
            "[제작]출고\n"
            "[문] 정면 · 우경첩 · 우측 구석\n"
            "[SIM_SPEC] " + json.dumps(SIM_SPEC, ensure_ascii=False) + "\n"
            "실측 1,800/1,818 · 외고 1,750 · 문 위 여백 70 · 문 폭 600")


class Mock:
    """운영 DB 대신 쓰는 모의 Supabase 상태 (모두 메모리). update_mode 로 저장 경로 응답을 바꾼다."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.calls = []
        self.blocked = []
        self.update_mode = "ok"     # ok | 404 | unknown_then_ok | unauthorized
        self.care_orders = []       # care_admin state 주문 (S6 care-admin 에서 채운다)
        self.quotes = [
            {
                "id": Q_NEW, "customer_name": CASE_NAME, "customer_phone": CASE_PHONE,
                "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
                "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
                "from_region": "신규설치", "from_floor": "", "from_elevator": "",
                "to_region": "테스트시 테스트구", "to_floor": "5", "to_elevator": "없음",
                "status": "contacted", "created_at": "2026-12-27T09:15:00+00:00",
                "updated_at": "2026-12-27T09:15:00+00:00",
                "memo": new_memo(), "photos": [],
            },
            {
                "id": Q_RELOC, "customer_name": CASE_NAME, "customer_phone": CASE_PHONE,
                "booth_type": "싱글", "brand": "베오방음",
                "width_mm": 1500, "depth_mm": 1800, "height_mm": 2280,
                "from_region": "서울시 강남구", "from_floor": "3층", "from_elevator": "있음",
                "to_region": "경기도 성남시", "to_floor": "2층", "to_elevator": "없음",
                "status": "contacted", "created_at": "2026-12-26T09:00:00+00:00",
                "updated_at": "2026-12-26T09:00:00+00:00",
                "memo": "[진행] 상담중\n[금액] 공급가액 1,363,636 / 합계 1,500,000", "photos": [],
            },
        ]

    def find(self, qid):
        for q in self.quotes:
            if str(q["id"]) == str(qid):
                return q
        return None

    def apply_update(self, payload):
        p = payload.get("p_payload") or {}
        q = self.find(p.get("id"))
        if not q:
            return
        for k in ("customer_name", "customer_phone", "booth_type", "brand", "width_mm", "depth_mm",
                  "height_mm", "from_region", "from_floor", "from_elevator", "to_region", "to_floor",
                  "to_elevator", "status", "install_date", "install_time", "pay", "total", "vat",
                  "supply", "deposit", "day_cost", "expense", "memo"):
            if k in p:
                q[k] = p[k]
        q["updated_at"] = "2026-12-28T10:40:00+00:00"

    def update_calls(self, since=0):
        out = []
        for c in self.calls[since:]:
            if c["last"] == "relocation_admin" and c["payload"].get("p_action") == "update":
                out.append(c)
            elif c["last"] in ("relocation_admin_update", "quote_admin") and "p_payload" in c["payload"]:
                out.append(c)
        return out

    def update_names(self, since=0):
        return [c["last"] for c in self.update_calls(since)]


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


def make_route(mock):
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
            last = urlparse(u).path.rsplit("/", 1)[-1]
            mock.calls.append({"last": last, "payload": payload})
            act = payload.get("p_action")
            is_update = (last == "relocation_admin" and act == "update") \
                or (last == "relocation_admin_update") \
                or (last == "quote_admin" and act == "update")
            if is_update:
                mode = mock.update_mode
                if mode == "404":
                    route.fulfill(status=404, content_type="application/json",
                                  body=json.dumps({"code": "PGRST202", "message": "simulated not found"}))
                    return
                if mode == "unauthorized":
                    route.fulfill(status=200, content_type="application/json",
                                  body=json.dumps({"ok": False, "error": "unauthorized"}))
                    return
                if mode == "unknown_then_ok" and last == "relocation_admin":
                    route.fulfill(status=200, content_type="application/json",
                                  body=json.dumps({"ok": False, "error": "unknown action"}))
                    return
                mock.apply_update(payload)
                route.fulfill(status=200, content_type="application/json",
                              body=json.dumps({"ok": True, "id": (payload.get("p_payload") or {}).get("id")},
                                              ensure_ascii=False))
                return
            if last == "relocation_admin":
                if act == "list":
                    data = {"ok": True, "quotes": mock.quotes}
                else:
                    data = {"ok": True}
            elif last == "market_admin":
                data = {"ok": True, "listings": [], "inquiries": []}
            elif last == "market_admin_v2":
                data = {"ok": True, "listings": []}
            elif last == "market_chat_admin_rooms":
                data = {"ok": True, "rooms": [], "unread": 0}
            elif last == "price_admin":
                data = {"ok": True, "base": {}}
            elif last == "care_admin":
                if act == "state":
                    data = {"ok": True, "orders": mock.care_orders}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": []}
                else:
                    data = {"ok": True}
            else:
                data = {"ok": True}
            route.fulfill(status=200, content_type="application/json",
                          body=json.dumps(data, ensure_ascii=False))
            return
        mock.blocked.append(u[:160])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


# 첫 로드(탭당 1회)에만 관리자 키 + 「none」(1시간 전) 캐시를 심는다 — 배포 직후 아이폰 상태 재현
INIT_JS = """
try {
  localStorage.setItem('beo_relocation_admin_key', 'test-admin-key');
  localStorage.setItem('beo_market_admin_key', 'test-admin-key');
  if (!sessionStorage.getItem('cap_inited')) {
    localStorage.setItem('beo-pipeline-db-cap', 'none');
    localStorage.setItem('beo-pipeline-db-cap-at', String(Date.now() - 3600 * 1000));
    sessionStorage.setItem('cap_inited', '1');
  }
} catch (e) {}
"""

CAP_JS = """
() => {
  try {
    return {
      cap: localStorage.getItem('beo-pipeline-db-cap'),
      at: localStorage.getItem('beo-pipeline-db-cap-at'),
    };
  } catch (e) { return { cap: null, at: null }; }
}
"""

SET_NONE_JS = """
() => {
  localStorage.setItem('beo-pipeline-db-cap', 'none');
  localStorage.setItem('beo-pipeline-db-cap-at', String(Date.now() - 3600 * 1000));
  return localStorage.getItem('beo-pipeline-db-cap');
}
"""


def new_page(ctx):
    rec = {"console": [], "pageerror": [], "dialogs": []}
    pg = ctx.new_page()
    pg.on("console", lambda m: rec["console"].append({"type": m.type, "text": m.text[:300]}) if m.type == "error" else None)
    pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    pg.on("dialog", lambda d: (rec["dialogs"].append(d.type + ":" + d.message[:120]), d.dismiss()))
    return pg, rec


def console_errors(rec, ignore_network404=False):
    errs = [c["text"] for c in rec["console"]]
    if ignore_network404:
        errs = [t for t in errs if "Failed to load resource" not in t]
    return errs


def static_checks():
    files = ["admin.html", "relocation-admin.html", "care-admin.html"]
    src = {f: open(os.path.join(ROOT, f), encoding="utf-8").read() for f in files}
    check("S0-1 admin.html — 「none 으로 막는」 잔존 0 (`markMemoCap(\"none\")` · `cap === \"none\"` reject · `memoCapable() === \"none\"` return)",
          'markMemoCap("none")' not in src["admin.html"]
          and 'if (cap === "none")' not in src["admin.html"]
          and 'memoCapable() === "none"' not in src["admin.html"]
          and '서버 저장 경로를 찾지 못했습니다' not in src["admin.html"])
    check("S0-2 admin.html — memoCapable() 가 none 을 읽으면 removeItem 후 \"\" 반환",
          'if (v === "none")' in src["admin.html"] and "localStorage.removeItem(CAP_KEY)" in src["admin.html"])
    check("S0-3 admin.html — 실패 메시지에 경로·코드 포함 (`모두 실패` + `HTTP ` + `fails`)",
          '모두 실패' in src["admin.html"] and 'HTTP " + st' in src["admin.html"] and "fails.join" in src["admin.html"])
    check("S0-4 relocation-admin.html — none 차단 제거 · none 삭제 · 고정 문구 제거",
          'markMemoCap("none")' not in src["relocation-admin.html"]
          and 'if (cap === "none")' not in src["relocation-admin.html"]
          and 'memoCapable() === "none"' not in src["relocation-admin.html"]
          and '서버 저장 경로를 찾지 못했습니다' not in src["relocation-admin.html"]
          and 'if (v === "none")' in src["relocation-admin.html"])
    check("S0-5 care-admin.html — none 차단 제거 · none 삭제 · none 기억 제거",
          'memoSaveMark("none")' not in src["care-admin.html"]
          and 'cap === "none"' not in src["care-admin.html"]
          and 'if (v === "none")' in src["care-admin.html"])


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

    static_checks()

    mock = Mock()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  timezone_id="Asia/Seoul", locale="ko-KR")
        ctx.add_init_script(INIT_JS)
        ctx.route("**/*", make_route(mock))

        # ================= S1) admin · none 캐시 선행 → ⚡ 수정 저장 성공 =================
        pg, rec = new_page(ctx)
        pg.goto(base + "admin.html", wait_until="load")
        pg.wait_for_selector("#bottom-nav:not([hidden])", timeout=9000)
        pg.wait_for_timeout(400)
        cap0 = pg.evaluate(CAP_JS)
        check("S1-1 로드 직후 localStorage CAP_KEY=`none`(1시간 전 · 구버전 24시간 차단 상태) · JS 오류 0",
              cap0["cap"] == "none" and not rec["pageerror"], json.dumps(cap0, ensure_ascii=False) + " / " + str(rec["pageerror"][:2]))
        pg.click('[data-nav="newbooth"]')
        pg.wait_for_selector(f'article.qsheet[data-cid="{Q_NEW}"]', timeout=9000)
        pg.wait_for_timeout(500)
        card = pg.locator(f'article.qsheet[data-cid="{Q_NEW}"]')
        qe = card.locator("[data-qe-box]")
        check("S1-1b 신규설치 카드 렌더 · ⚡ 빠른 수정 박스 1개", card.count() == 1 and qe.count() == 1)

        n0 = len(mock.calls)
        dwin = qe.locator('[data-qe-k="doorw"]')
        dwin.click()
        dwin.fill("800")
        pg.wait_for_timeout(150)
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(600)
        ucalls = mock.update_calls(n0)
        msg = qe.locator("[data-qe-msg]").inner_text().strip()
        cap1 = pg.evaluate(CAP_JS)
        check("S1-2 none 캐시여도 ⚡ 수정 저장 → 실제 RPC relocation_admin(update) 1회 호출",
              mock.update_names(n0) == ["relocation_admin"]
              and (ucalls[0]["payload"].get("p_payload") or {}).get("id") == Q_NEW,
              str(mock.update_names(n0)))
        check("S1-3 목 RPC 200 → 인라인 `✓ 저장됨 · 문 폭 800 mm` · 토스트 `✓ 저장 — 문 폭 800 mm`",
              "✓ 저장됨 · 문 폭 800 mm" in msg and "문 폭 800 mm" in pg.locator("#toast").inner_text(),
              msg + " / toast=" + pg.locator("#toast").inner_text().strip())
        check("S1-4 CAP_KEY 가 none → `relocation_admin`(성공 경로)로 갱신",
              cap1["cap"] == "relocation_admin", json.dumps(cap1, ensure_ascii=False))
        check("S1-5 콘솔 오류 0 · pageerror 0",
              len(console_errors(rec)) == 0 and len(rec["pageerror"]) == 0,
              str(console_errors(rec)[:3] + rec["pageerror"][:3]))

        # ================= S2) admin · none + 목 RPC 404 → 실제 에러 표시 · none 재저장 없음 =================
        pg.evaluate(SET_NONE_JS)
        mock.update_mode = "404"
        n1 = len(mock.calls)
        dwin.fill("900")
        pg.wait_for_timeout(150)
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(900)
        names = mock.update_names(n1)
        msg2 = qe.locator("[data-qe-msg]").inner_text().strip()
        cap2 = pg.evaluate(CAP_JS)
        check("S2-1 none + 404 → 세 경로 모두 실제 시도 (relocation_admin → relocation_admin_update → quote_admin)",
              names == ["relocation_admin", "relocation_admin_update", "quote_admin"], str(names))
        check("S2-2 인라인에 실제 상태코드·경로 표시 (`저장 경로 3개 모두 실패` · `relocation_admin: HTTP 404` · 세 경로명) · 고정 문구 없음",
              "저장 경로 3개 모두 실패" in msg2 and "relocation_admin: HTTP 404" in msg2
              and "relocation_admin_update: HTTP 404" in msg2 and "quote_admin: HTTP 404" in msg2
              and "서버 저장 경로를 찾지 못했습니다" not in msg2,
              msg2)
        check("S2-3 실패해도 CAP_KEY 에 none 을 다시 저장하지 않음 (키 제거)",
              cap2["cap"] is None, json.dumps(cap2, ensure_ascii=False))
        errs2 = console_errors(rec, ignore_network404=True)
        check("S2-4 pageerror 0 · 모의 404 네트워크 로그 외 콘솔 오류 0",
              len(rec["pageerror"]) == 0 and len(errs2) == 0,
              "net404=" + str(len(console_errors(rec))) + " other=" + str(errs2[:3]) + " pe=" + str(rec["pageerror"][:3]))

        # 404 뒤 200 복귀 → 같은 버튼 재클릭으로 즉시 재시도 성공 (none 으로 막히지 않음)
        mock.update_mode = "ok"
        n2 = len(mock.calls)
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(700)
        msg3 = qe.locator("[data-qe-msg]").inner_text().strip()
        cap3 = pg.evaluate(CAP_JS)
        check("S2-5 200 복귀 후 다시 저장 → 즉시 재시도 성공(`✓ 저장됨 · 문 폭 900 mm`) · CAP_KEY `relocation_admin`",
              mock.update_names(n2) == ["relocation_admin"] and "✓ 저장됨 · 문 폭 900 mm" in msg3
              and cap3["cap"] == "relocation_admin"
              and len(console_errors(rec, ignore_network404=True)) == 0 and len(rec["pageerror"]) == 0,
              msg3 + " / " + json.dumps(cap3, ensure_ascii=False))

        # ================= S3) admin · none + ① unknown action → ② relocation_admin_update 성공 =================
        pg.evaluate(SET_NONE_JS)
        mock.update_mode = "unknown_then_ok"
        n3 = len(mock.calls)
        dwin.fill("700")
        pg.wait_for_timeout(150)
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(800)
        names3 = mock.update_names(n3)
        msg4 = qe.locator("[data-qe-msg]").inner_text().strip()
        cap4 = pg.evaluate(CAP_JS)
        check("S3-1 ① relocation_admin 이 `unknown action` → ② relocation_admin_update 로 넘어가 성공",
              names3 == ["relocation_admin", "relocation_admin_update"]
              and "✓ 저장됨 · 문 폭 700 mm" in msg4 and cap4["cap"] == "relocation_admin_update",
              str(names3) + " / " + msg4 + " / " + json.dumps(cap4, ensure_ascii=False))
        mock.update_mode = "ok"
        n4 = len(mock.calls)
        dwin.fill("800")
        pg.wait_for_timeout(150)
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(700)
        check("S3-2 다음 저장 — 기억된 ②(relocation_admin_update)를 첫 경로로 1회 호출 성공",
              mock.update_names(n4) == ["relocation_admin_update"]
              and "✓ 저장됨 · 문 폭 800 mm" in qe.locator("[data-qe-msg]").inner_text(),
              str(mock.update_names(n4)))

        # ================= S4) admin · none + unauthorized =================
        pg.evaluate(SET_NONE_JS)
        mock.update_mode = "unauthorized"
        n5 = len(mock.calls)
        dwin.fill("900")
        pg.wait_for_timeout(150)
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(700)
        msg5 = qe.locator("[data-qe-msg]").inner_text().strip()
        cap5 = pg.evaluate(CAP_JS)
        check("S4-1 unauthorized → ①에서 멈추고 `관리자 키가 만료되었거나 맞지 않습니다 (unauthorized)`",
              mock.update_names(n5) == ["relocation_admin"]
              and "관리자 키가 만료되었거나 맞지 않습니다 (unauthorized)" in msg5,
              str(mock.update_names(n5)) + " / " + msg5)
        check("S4-2 unauthorized 도 none 으로 기억하지 않음(키 제거) · 페이지 오류 0 · 콘솔 오류 0",
              cap5["cap"] is None and len(rec["pageerror"]) == 0 and len(console_errors(rec, ignore_network404=True)) == 0,
              json.dumps(cap5, ensure_ascii=False))
        mock.update_mode = "ok"
        n6 = len(mock.calls)
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(700)
        msg6 = qe.locator("[data-qe-msg]").inner_text().strip()
        check("S4-3 200 복귀 후 다시 저장 → ①부터 재시도해 성공(`✓ 저장됨 · 문 폭 900 mm`) · CAP_KEY `relocation_admin`",
              mock.update_names(n6) == ["relocation_admin"] and "✓ 저장됨 · 문 폭 900 mm" in msg6
              and pg.evaluate(CAP_JS)["cap"] == "relocation_admin",
              str(mock.update_names(n6)) + " / " + msg6)

        pg.evaluate("""(id) => { const c = document.querySelector('article.qsheet[data-cid="' + id + '"]'); if (c) c.scrollIntoView({block:'start'}); }""", Q_NEW)
        pg.wait_for_timeout(300)
        pg.screenshot(path=shot("admin-save-cap-success-390.png"))
        pg.close()

        # ================= S5) relocation-admin.html · none → 제시가 저장 =================
        mock.reset()
        pg2, rec2 = new_page(ctx)
        pg2.goto(base + "relocation-admin.html", wait_until="load")
        pg2.wait_for_selector("article.qsheet", timeout=9000)
        pg2.wait_for_timeout(500)
        capr0 = pg2.evaluate(CAP_JS)
        check("S5-1 relocation-admin 로드 · CAP_KEY=`none` 선행 상태 · JS 오류 0",
              capr0["cap"] == "none" and not rec2["pageerror"], json.dumps(capr0, ensure_ascii=False) + " " + str(rec2["pageerror"][:2]))
        # 이전설치 카드만 기본 노출 — 펼쳐서 제시가 저장
        fold = pg2.locator(f'[data-fold="{Q_RELOC}"]')
        if fold.count():
            fold.first.click()
            pg2.wait_for_timeout(400)
        pin = pg2.locator(f'.offer-box[data-offer-id="{Q_RELOC}"] [data-offer-k="price"]')
        n7 = len(mock.calls)
        pin.click()
        pin.fill("990000")
        pg2.wait_for_timeout(120)
        pg2.locator(f'[data-offer-save="{Q_RELOC}"]').click()
        pg2.wait_for_timeout(800)
        offer_st = pg2.locator(f'[data-offer-st="{Q_RELOC}"]').inner_text().strip()
        capr1 = pg2.evaluate(CAP_JS)
        check("S5-2 none 캐시여도 제시가 저장 → relocation_admin(update) 1회 · `✓ 저장했어요` · CAP_KEY `relocation_admin`",
              mock.update_names(n7) == ["relocation_admin"] and "✓ 저장했어요" in offer_st and capr1["cap"] == "relocation_admin",
              str(mock.update_names(n7)) + " / " + offer_st + " / " + json.dumps(capr1, ensure_ascii=False))
        # 404 → 실제 코드 표시 · 고정 문구 없음
        pg2.evaluate(SET_NONE_JS)
        mock.update_mode = "404"
        n8 = len(mock.calls)
        pin.click()
        pin.fill("880000")
        pg2.wait_for_timeout(120)
        pg2.locator(f'[data-offer-save="{Q_RELOC}"]').click()
        pg2.wait_for_timeout(900)
        offer_st2 = pg2.locator(f'[data-offer-st="{Q_RELOC}"]').inner_text().strip()
        capr2 = pg2.evaluate(CAP_JS)
        check("S5-3 none + 404 → 두 경로 모두 시도 · `저장 경로 2개 모두 실패` + `HTTP 404` 표시 · 고정 문구 없음 · none 미저장",
              mock.update_names(n8) == ["relocation_admin", "relocation_admin_update"]
              and "저장 경로 2개 모두 실패" in offer_st2 and "HTTP 404" in offer_st2
              and "서버 저장 경로를 찾지 못했습니다" not in offer_st2 and capr2["cap"] is None,
              str(mock.update_names(n8)) + " / " + offer_st2 + " / " + json.dumps(capr2, ensure_ascii=False))
        # 진행 단계 저장(pushMemoUpdate) — none + 200 복귀 → 실제 RPC 시도
        pg2.evaluate(SET_NONE_JS)
        mock.update_mode = "ok"
        n9 = len(mock.calls)
        stbtn = pg2.locator(f'[data-qstage="talk"][data-id="{Q_RELOC}"]')
        stbtn.click()
        pg2.wait_for_timeout(900)
        names9 = mock.update_names(n9)
        capr3 = pg2.evaluate(CAP_JS)
        check("S5-4 진행 단계 저장(pushMemoUpdate) — none 이어도 실제 update RPC 시도 · CAP_KEY `relocation_admin`",
              len(names9) >= 1 and names9[0] == "relocation_admin" and capr3["cap"] == "relocation_admin",
              str(names9) + " / " + json.dumps(capr3, ensure_ascii=False))
        errs5 = console_errors(rec2, ignore_network404=True)
        check("S5-5 relocation-admin pageerror 0 · 모의 404 네트워크 로그 외 콘솔 오류 0",
              len(rec2["pageerror"]) == 0 and len(errs5) == 0,
              "net=" + str(len(console_errors(rec2))) + " other=" + str(errs5[:3]) + " pe=" + str(rec2["pageerror"][:3]))
        pg2.close()

        # ================= S6) care-admin.html · none → 케어 단계 저장 =================
        mock.reset()
        mock.care_orders = [
            {"id": Q_NEW, "token": "a" * 32, "token_at": "2026-12-27T09:20:00+00:00",
             "phone4": True, "has_3d": True, "inquiries_new": 0, "inquiries_all": 0},
        ]
        pg3, rec3 = new_page(ctx)
        pg3.goto(base + "care-admin.html", wait_until="load")
        pg3.wait_for_timeout(1200)
        capc0 = pg3.evaluate(CAP_JS)
        # 신규부스 카드가 접혀 있으면 펼친 뒤 케어 단계 버튼 클릭
        fbtn = pg3.locator(f'[data-fold="{Q_NEW}"]')
        if fbtn.count() and fbtn.first.is_visible():
            fbtn.first.click()
            pg3.wait_for_timeout(400)
        tbtn = pg3.locator(f'[data-toggle="{Q_NEW}:1"]')
        n10 = len(mock.calls)
        if tbtn.count():
            tbtn.first.click()
            pg3.wait_for_timeout(900)
        names10 = mock.update_names(n10)
        capc1 = pg3.evaluate(CAP_JS)
        check("S6-1 care-admin · none 캐시여도 케어 단계 저장이 실제 relocation_admin(update) 호출 · CAP_KEY `relocation_admin`",
              capc0["cap"] == "none" and len(names10) >= 1 and names10[0] == "relocation_admin" and capc1["cap"] == "relocation_admin",
              "cap0=" + str(capc0["cap"]) + " calls=" + str(names10) + " cap1=" + json.dumps(capc1, ensure_ascii=False) + " btn=" + str(tbtn.count()))
        check("S6-2 care-admin pageerror 0 · 콘솔 오류 0",
              len(rec3["pageerror"]) == 0 and len(console_errors(rec3)) == 0,
              str(console_errors(rec3)[:3] + rec3["pageerror"][:3]))
        pg3.close()

        browser.close()

    print()
    print(f"RESULT  PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAILED: " + " | ".join(FAIL))
    raise SystemExit(1 if FAIL else 0)


if __name__ == "__main__":
    main()

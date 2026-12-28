#!/usr/bin/env python3
"""고객 링크 정리 통합 (2026-12-27) — 고객케어 메모 정리 · 도면 뒤로가기 · 중복 분리 · admin?id= · 문 폭 칩 · 카드 결제 요청.

로컬 저장소를 http 로 띄우고 Supabase RPC 는 route 에서 모의 응답한다(실제 DB 쓰기 0).
고객명·연락처는 가명(고객A·고객B·고객C · 010-0000-0000), 메모 모양은 2026-12-27 실측(IMG_0792)과 같게 만든다.

  M) care-admin 메모 칸 — 사람 글이 먼저(실측 메모), eyJ2 원문·기계 태그는 기본 미노출 → 「원문 보기」 클릭 시 확인
  L) care-admin 목록 — 고객 케어 등록 고객(토큰·[케어])만 + ?id= 직접 진입 예외
  A) admin 신규설치 — 고객 케어 진행 중 고객은 1줄 배지로 접힘(기본) · 토글로 펼침 · 케어 링크 href
  D) admin.html?id=<quoteId> — 신규설치 탭 전환 · 카드 펼침 · 스크롤
  W) 문 폭 빠른 선택 600·700·800·900 · 702 저장 카드는 700 칩 선택 표시
  B) care-beta — 카드·할부 결제 요청 버튼(sms 초안: 고객명·계약번호·총액) · 계좌 복사 유지
  N) care-beta → 고객용 도면 같은 탭 이동(target 없음) → blueprint?client=1 「← 돌아가기」 → care-beta 로 복귀
     · 히스토리 없는 직접 진입은 ?back= 으로 복귀 · 돌아가기 버튼은 인쇄/PDF 옆 · 390 넘침 0
  R) 390 / 820 / 1440 가로 넘침 0 · 콘솔 오류 0

사용:
    python3 scripts/verify-care-link-20261227.py --shots /workspace/shots/care-link-1227
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import threading
import time
from urllib.parse import unquote, quote

LIB = "/workspace/sysroot/usr/lib/x86_64-linux-gnu"
if os.path.isdir(LIB) and LIB not in os.environ.get("LD_LIBRARY_PATH", ""):
    os.environ["LD_LIBRARY_PATH"] = LIB + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_CARE_LINK_PORT", "8896"))

CASE_NAME = "고객A"
CASE_PHONE = "010-0000-0000"
CASE_P4 = "0000"
TOKEN = "c" * 32
Q_CARE = "dec0de01-0000-4000-8000-000000000001"   # DEMO_TOKEN — 모의 토큰(가명), 실제 고객 토큰 아님
Q_PLAIN = "aaaa1111-2222-3333-4444-555566667777"
Q_CARE_TAG = "bbbb2222-3333-4444-5555-666677778888"
Q_DW702 = "cccc3333-4444-5555-6666-777788889999"

EYJ = "eyJ2IjoxLCJpZCI6IjIwMjYxMjI3LTAxIn0"
MEMO_CARE = (
    "[등급] 슈퍼싱글 [규격] 1,300 × 2,000 · 외고 1,750 · 문 폭 600 "
    "[실측 메모] 예시구 예시동 · 실측 1,800/1,818 · 외고 1,750 · 알판 1,800 · 문 위 여백 70 · 천장 마블 45mm · "
    "2,400mm 판재 반입 여부/콘센트 위치 확인 필요 "
    "[옵션 링크] https://beosoundproof.com/options.html?c=" + EYJ + " · 계약금 160만원 입금 확인 후 발송 "
    "[문] 정면 · 우경첩 · 좌측 구석 [유류] 8,000 (44km) 자동\n"
    "[금액] 공급가액 2,909,091 / 부가세 290,909 / 합계 3,200,000 / 계약금 1,600,000"
)
MEMO_PLAIN = (
    "[등급] 슈퍼싱글 [규격] 1,500 × 2,000 · 외고 2,280 · 문 폭 702 [문] 정면 · 우경첩 · 가운데\n"
    "[금액] 공급가액 2,272,727 / 부가세 227,273 / 합계 2,500,000"
)
MEMO_TAG = (
    "[진행] 예약확정\n[금액] 공급가액 2,272,727 / 부가세 227,273 / 합계 2,500,000\n"
    "[문] 정면 · 우경첩 · 가운데\n[케어1] 2026-12-26 10:00\n[케어2] 2026-12-27 10:20"
)

MOCK_QUOTES = [
    {
        "id": Q_CARE, "customer_name": CASE_NAME, "customer_phone": CASE_PHONE,
        "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "서울시 예시구 예시동", "to_floor": "", "to_elevator": "",
        "status": "contacted", "created_at": "2026-12-27T09:15:15+00:00", "memo": MEMO_CARE,
    },
    {
        "id": Q_PLAIN, "customer_name": "고객B", "customer_phone": "010-0000-1111",
        "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1500, "depth_mm": 2000, "height_mm": 2280,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "서울시 마포구", "to_floor": "", "to_elevator": "",
        "status": "contacted", "created_at": "2026-12-27T08:00:00+00:00", "memo": MEMO_PLAIN,
    },
    {
        "id": Q_CARE_TAG, "customer_name": "고객C", "customer_phone": "010-0000-2222",
        "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1500, "depth_mm": 2000, "height_mm": 2280,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "서울시 강서구", "to_floor": "", "to_elevator": "",
        "status": "contacted", "created_at": "2026-12-26T01:00:00+00:00", "memo": MEMO_TAG,
    },
    {
        "id": Q_DW702, "customer_name": "고객D", "customer_phone": "010-0000-3333",
        "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1500, "depth_mm": 2000, "height_mm": 2280,
        "from_region": "", "from_floor": "", "from_elevator": "",
        "to_region": "서울시 송파구", "to_floor": "", "to_elevator": "",
        "status": "new", "created_at": "2026-12-26T02:00:00+00:00",
        "memo": "[등급] 슈퍼싱글 [규격] 1,500 × 2,000 · 외고 2,280 · 문 폭 702 [금액] 합계 2,500,000",
    },
]

# 실 DB get_customer_care 응답 모양 그대로 (2026-12-27 실측): 문 폭·금액 구조필드 없음, memo 는 화이트리스트만
ORDER_CARE = {
    "order_no": "BEO 2026.12.27",
    "name": CASE_NAME,
    "phone_masked": "010-****-0000",
    "created_at": "2026-12-27T09:15:15+00:00",
    "status": "contacted",
    "booth_type": "싱글",
    "brand": "[신규부스] 슈퍼싱글",
    "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
    "region": "서울시 예시구 예시동", "floor": "", "elevator": "",
    "desired_date": None,
    "memo": "[진행]상담중\n[문] 정면 · 우경첩 · 좌측 구석\n[금액]공급가액 2,909,091 / 부가세 290,909 / 합계 3,200,000 / 계약금 1,600,000",
    "sim": {},
    "link_3d": "https://beosoundproof.com/configurator.html?sim=1&w=1300&d=2000&lm=cob",
    "phone_checked": True,
}

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS  " if cond else "FAIL  ") + name + ("  — " + str(detail) if detail else ""))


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
            payload = {}
            try:
                payload = json.loads(request.post_data or "{}")
            except Exception:
                pass
            name = u.split("/rest/v1/rpc/")[-1].split("?")[0] if "/rest/v1/rpc/" in u else ""
            if name == "relocation_admin":
                if payload.get("p_action") == "list":
                    data = {"ok": True, "quotes": MOCK_QUOTES}
                else:
                    data = {"ok": True, "id": (payload.get("p_payload") or {}).get("id", "")}
                rec["supabase"].append("relocation_admin:" + str(payload.get("p_action", "")))
            elif name == "care_admin":
                act = payload.get("p_action")
                if act == "state":
                    data = {"ok": True, "orders": [{
                        "id": Q_CARE, "token": TOKEN, "token_at": "2026-12-27T11:05:08+00:00",
                        "phone4": True, "has_3d": True, "inquiries_new": 0, "inquiries_all": 0,
                        "last_inquiry_at": None,
                    }]}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": []}
                else:
                    data = {"ok": True}
                rec["supabase"].append("care_admin:" + str(act))
            elif name == "get_customer_care":
                tok = str(payload.get("p_token") or "")
                p4 = str(payload.get("p_phone4") or "")
                if tok != TOKEN:
                    data = {"ok": False, "error": "not_found"}
                elif not p4:
                    data = {"ok": False, "error": "need_phone4"}
                elif p4 != CASE_P4:
                    data = {"ok": False, "error": "bad_phone4"}
                else:
                    data = {"ok": True, "order": ORDER_CARE, "inquiries": []}
                rec["supabase"].append("get_customer_care")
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
  if (c && c.writeText) {
    Object.defineProperty(c, 'writeText', {
      configurable: true,
      value: function (t) { window.__lastCopy = String(t); return Promise.resolve(); }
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
    pg = ctx.new_page()
    pg.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    pg.route("**/*", make_route(rec))
    return ctx, pg, rec


def wait_for(fn, timeout=30, step=0.25):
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/shots/care-link-1227")
    ap.add_argument("--base", default="")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    srv = None
    if args.base:
        base = args.base.rstrip("/") + "/"
    else:
        srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{PORT}/"

    def shot(pg, name):
        p = os.path.join(args.shots, name)
        pg.screenshot(path=p, full_page=False)
        return p

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])

        # ================= M · L : care-admin =================
        ctx, pg, rec = new_page(browser, 390, 844)
        pg.goto(base + "care-admin.html", wait_until="load")
        wait_for(lambda: pg.locator("article.cust").count() > 0)
        time.sleep(0.4)
        ids = pg.evaluate("Array.from(document.querySelectorAll('article.cust')).map(e=>e.getAttribute('data-cid'))")
        check("L1 care-admin 목록 = 케어 등록 고객만 (토큰 Q_CARE · [케어] Q_CARE_TAG)", Q_CARE in ids and Q_CARE_TAG in ids and Q_PLAIN not in ids and Q_DW702 not in ids, ids)
        total_txt = pg.locator(".total").inner_text()
        check("L2 전체 인원 = 2명 (등록 고객 기준)", "2명" in total_txt, total_txt)
        check("L3 고객 케어 state 를 admin 목록과 별도로 1회만 조회", rec["supabase"].count("care_admin:state") <= 1, rec["supabase"])

        pg.click(f'[data-fold="{Q_CARE}"]')
        pg.wait_for_selector(f'#d-{Q_CARE} .d-list')
        time.sleep(0.3)
        memo_info = pg.evaluate("""(qid) => {
          const rows = Array.from(document.querySelectorAll('#d-' + qid + ' .d-list .dr'));
          const row = rows.find(r => r.querySelector('dt') && r.querySelector('dt').textContent.trim() === '메모');
          if (!row) return null;
          const dd = row.querySelector('dd');
          const det = dd.querySelector('details.memo-raw');
          return { text: dd.innerText, hasEyj: dd.innerText.includes('eyJ2'), hasTag: dd.innerText.includes('[옵션 링크]'),
                   det: !!det, open: det ? det.open : null, html: dd.innerHTML.length };
        }""", Q_CARE)
        check("M1 메모 칸에 사람 메모 먼저 (실측 메모 · 예시구 예시동)", bool(memo_info) and "예시구 예시동" in memo_info["text"] and "실측 메모" in memo_info["text"], (memo_info or {}).get("text", "")[:120].replace("\n", " | "))
        check("M2 메모 칸에 eyJ2 원문·[옵션 링크] 기본 미노출", bool(memo_info) and not memo_info["hasEyj"] and not memo_info["hasTag"], (memo_info or {}).get("text", "")[:80])
        check("M3 [등급]·[규격]·[문]·[유류] 기계 태그도 기본 미노출", "유류" not in memo_info["text"] and "8,000 (44km)" not in memo_info["text"])
        check("M4 「원문 보기」 토글 존재 · 기본 닫힘", bool(memo_info) and memo_info["det"] and memo_info["open"] is False)
        pg.evaluate(f"""() => {{
          const rows = Array.from(document.querySelectorAll('#d-{Q_CARE} .d-list .dr'));
          const row = rows.find(r => r.querySelector('dt') && r.querySelector('dt').textContent.trim() === '메모');
          if (row) row.scrollIntoView({{block: 'center'}});
        }}""")
        time.sleep(0.25)
        shot(pg, "01_care_admin_390_memo_clean.png")
        pg.click(f'#d-{Q_CARE} details.memo-raw summary')
        time.sleep(0.25)
        raw_info = pg.evaluate("""(qid) => {
          const rows = Array.from(document.querySelectorAll('#d-' + qid + ' .d-list .dr'));
          const row = rows.find(r => r.querySelector('dt') && r.querySelector('dt').textContent.trim() === '메모');
          const dd = row.querySelector('dd'); const det = dd.querySelector('details.memo-raw');
          return { text: dd.innerText, open: det.open };
        }""", Q_CARE)
        check("M5 「원문 보기」 클릭 → eyJ2 원문 확인 가능", raw_info["open"] and "eyJ2" in raw_info["text"] and "[옵션 링크]" in raw_info["text"])
        shot(pg, "02_care_admin_390_memo_raw_open.png")
        pg.click(f'#d-{Q_CARE} details.memo-raw summary')

        # 링크 · 수정 링크
        hrefs = pg.evaluate("""(qid) => {
          const open = document.querySelector('#d-' + qid + ' [data-allinopen]');
          const edit = document.querySelector('#d-' + qid + ' .allin-edit');
          return { open: open ? open.getAttribute('href') : '', edit: edit ? edit.getAttribute('href') : '' };
        }""", Q_CARE)
        check("L4 올인원 링크 = 기존 ?token=…&c=… 유지 (RPC 누락 필드 있어 미전환)", "care-beta.html?token=" + TOKEN + "&c=" in hrefs["open"], str(len(hrefs["open"])) + "자")
        check("D1-l care-admin ✏️ 사양·금액 수정 → admin.html?id=<quoteId>", hrefs["edit"] == "admin.html?id=" + Q_CARE, hrefs["edit"])
        pg.click(f'[data-fold="{Q_CARE}"]')
        ov390 = overflow(pg)
        check("R care-admin 390 가로 넘침 0", ov390 <= 0, ov390)

        # ?id= 예외 (비등록 고객도 직접 진입하면 보임)
        pg.goto(base + "care-admin.html?id=" + Q_PLAIN, wait_until="load")
        wait_for(lambda: pg.locator(f'article.cust[data-cid="{Q_PLAIN}"]').count() > 0)
        ids2 = pg.evaluate("Array.from(document.querySelectorAll('article.cust')).map(e=>e.getAttribute('data-cid'))")
        check("L5 ?id= 직접 진입 고객은 필터와 무관하게 항상 표시", Q_PLAIN in ids2, ids2)
        ctx.close()

        # 1440 대조
        ctx, pg, rec = new_page(browser, 1440, 900)
        pg.goto(base + "care-admin.html", wait_until="load")
        wait_for(lambda: pg.locator("article.cust").count() > 0)
        pg.click(f'[data-fold="{Q_CARE}"]')
        time.sleep(0.3)
        shot(pg, "03_care_admin_1440_detail.png")
        check("R care-admin 1440 가로 넘침 0", overflow(pg) <= 0, overflow(pg))
        check("R care-admin 콘솔/페이지 오류 0", len(rec["console"]) == 0 and len(rec["pageerror"]) == 0, rec["console"][:2] + rec["pageerror"][:2])
        ctx.close()

        # ================= A · D · W : admin.html =================
        ctx, pg, rec = new_page(browser, 390, 844)
        pg.goto(base + "admin.html", wait_until="load")
        wait_for(lambda: pg.locator("#bottom-nav [data-nav='newbooth']").count() > 0, 40)
        pg.click("#bottom-nav [data-nav='newbooth']")
        wait_for(lambda: pg.locator(".carefold").count() > 0, 20)
        time.sleep(0.4)
        fold = pg.evaluate("""() => {
          const f = document.querySelector('.carefold');
          if (!f) return null;
          return { txt: f.innerText, rows: Array.from(f.querySelectorAll('a.carefold-row')).map(a => ({ href: a.getAttribute('href'), txt: a.innerText })),
                   btn: (f.querySelector('[data-carefold]') || {}).innerText };
        }""")
        cards = pg.evaluate("Array.from(document.querySelectorAll('.qsheet[data-cid]')).map(e=>e.getAttribute('data-cid'))")
        check("A1 신규설치 기본 보기 — 고객 케어 고객이 1줄 배지로 접힘", bool(fold) and "고객 케어 진행 중 2명" in fold["txt"] and Q_CARE not in cards and Q_CARE_TAG not in cards, (fold or {}).get("txt", "")[:100])
        check("A2 접힌 배지 = 🛡️ 고객 케어 진행 중 → 고객 케어 · care-admin?id= 링크", any(r["href"] == "care-admin.html?id=" + Q_CARE and "고객 케어" in r["txt"] for r in (fold or {}).get("rows", [])), (fold or {}).get("rows"))
        check("A3 고객 케어 아닌 고객 카드는 그대로 (고객B · 고객D)", Q_PLAIN in cards and Q_DW702 in cards)
        shot(pg, "04_admin_390_newbooth_folded.png")
        pg.click(".carefold [data-carefold]")
        wait_for(lambda: pg.locator(f'.qsheet[data-cid="{Q_CARE}"]').count() > 0)
        btn2 = pg.locator(".carefold [data-carefold]").inner_text()
        check("A4 토글 → 카드 펼쳐 보기 (기본 접힘 · 토글로 펼침)", btn2.strip() == "다시 접기" and pg.locator(f'.qsheet[data-cid="{Q_CARE}"]').count() == 1, btn2)
        pg.click(".carefold [data-carefold]")
        wait_for(lambda: pg.locator(f'.qsheet[data-cid="{Q_CARE}"]').count() == 0)
        check("A5 다시 접기 → 카드 다시 숨김", pg.locator(f'.qsheet[data-cid="{Q_CARE}"]').count() == 0)

        # 문 폭 칩
        chips = pg.evaluate("""(qid) => {
          const box = document.querySelector('[data-qe-box="' + qid + '"]');
          if (!box) return null;
          const cs = Array.from(box.querySelectorAll('.qe-chips [data-qe-chip]'));
          return { vals: cs.map(c => c.textContent.trim()), on: cs.filter(c => c.classList.contains('on')).map(c => c.textContent.trim()),
                   pressed: cs.filter(c => c.getAttribute('aria-pressed') === 'true').map(c => c.textContent.trim()) };
        }""", Q_DW702)
        check("W1 문 폭 빠른 선택 = 600·700·800·900 (702 없음)", bool(chips) and chips["vals"] == ["600", "700", "800", "900"], (chips or {}).get("vals"))
        check("W2 702 저장 카드 → 700 칩이 선택된 것처럼 표시(하위 호환)", bool(chips) and chips["on"] == ["700"] and chips["pressed"] == ["700"], (chips or {}).get("on"))
        chips_care = pg.evaluate("""(qid) => {
          const box = document.querySelector('[data-qe-box="' + qid + '"]');
          if (!box) return null;
          const cs = Array.from(box.querySelectorAll('.qe-chips [data-qe-chip]'));
          return cs.filter(c => c.classList.contains('on')).map(c => c.textContent.trim());
        }""", Q_DW702)
        header_link = pg.evaluate("""(qid) => {
          const a = document.querySelector('.qsheet[data-cid="' + qid + '"] a.carelink');
          return a ? a.getAttribute('href') : '';
        }""", Q_PLAIN)
        check("A6 카드의 🛡️ 고객 케어 링크 = care-admin.html?id=<quoteId>", header_link.startswith("care-admin.html?id=" + Q_PLAIN), header_link)
        ov = overflow(pg)
        check("R admin 390 가로 넘침 0", ov <= 0, ov)
        ctx.close()

        # admin?id=
        ctx, pg, rec = new_page(browser, 390, 844)
        pg.goto(base + "admin.html?id=" + Q_CARE, wait_until="load")
        ok = wait_for(lambda: pg.locator(f'.qsheet[data-cid="{Q_CARE}"]').count() > 0, 40)
        time.sleep(0.8)
        st = pg.evaluate("""(qid) => {
          const el = document.querySelector('.qsheet[data-cid="' + qid + '"]');
          const det = el ? el.querySelector('details.qs-detail') : null;
          const r = el ? el.getBoundingClientRect() : null;
          return { exists: !!el, open: det ? det.open : null, top: r ? Math.round(r.top) : null,
                   navig: document.querySelector('#bottom-nav [data-nav="newbooth"]').getAttribute('aria-selected'),
                   sub: (document.getElementById('top-sub') || {}).textContent };
        }""", Q_CARE)
        check("D2 admin.html?id= → 신규설치 탭 전환", ok and st["navig"] == "true" and "신규설치" in (st["sub"] or ""), st)
        check("D3 그 카드가 펼쳐져 화면에 보임 (details open · 스크롤)", st["exists"] and st["open"] is True and st["top"] is not None and -80 <= st["top"] <= 600, st)
        shot(pg, "05_admin_390_deeplink_id.png")
        check("R admin?id= 콘솔/페이지 오류 0", len(rec["console"]) == 0 and len(rec["pageerror"]) == 0, rec["console"][:2] + rec["pageerror"][:2])
        ctx.close()

        # 820 / 1440 admin
        for vw, vh, nm in [(820, 1180, "06_admin_820_newbooth.png"), (1440, 900, "07_admin_1440_newbooth.png")]:
            ctx, pg, rec = new_page(browser, vw, vh)
            pg.goto(base + "admin.html", wait_until="load")
            wait_for(lambda: pg.locator("#bottom-nav [data-nav='newbooth']").count() > 0, 40)
            pg.click("#bottom-nav [data-nav='newbooth']")
            wait_for(lambda: pg.locator(".carefold").count() > 0, 20)
            time.sleep(0.3)
            shot(pg, nm)
            check(f"R admin {vw} 가로 넘침 0 · 오류 0", overflow(pg) <= 0 and not rec["console"] and not rec["pageerror"], (overflow(pg), rec["console"][:1], rec["pageerror"][:1]))
            ctx.close()

        # ================= B · N : care-beta → 도면 → 돌아가기 =================
        # 먼저 care-admin 이 만든 실제 링크를 그대로 쓴다
        ctx, pgc, recc = new_page(browser, 390, 844)
        pgc.goto(base + "care-admin.html", wait_until="load")
        wait_for(lambda: pgc.locator("article.cust").count() > 0)
        pgc.click(f'[data-fold="{Q_CARE}"]')
        pgc.wait_for_selector(f'#d-{Q_CARE} [data-allinopen]')
        full_link = pgc.evaluate(f"document.querySelector('#d-{Q_CARE} [data-allinopen]').getAttribute('href')")
        ctx.close()

        ctx, pg, rec = new_page(browser, 390, 844)
        pg.goto(base + "care-beta.html?token=" + TOKEN + "&c=" + full_link.split("&c=")[1].split("&")[0] + "&p4=" + CASE_P4, wait_until="load")
        ok = wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 20)
        time.sleep(0.5)
        cardreq = pg.evaluate("""() => {
          const a = document.getElementById('aiCardReq');
          if (!a) return null;
          const acct = document.getElementById('aiAcct');
          const r = a.getBoundingClientRect();
          return { href: a.getAttribute('href'), text: a.textContent.trim(), visible: !!(acct && !acct.hidden && r.width > 0 && r.height > 0),
                   h: Math.round(r.height), draft: a.getAttribute('data-draft') || '' };
        }""")
        body = unquote((cardreq or {}).get("href", "").split("body=")[-1]) if cardreq else ""
        check("B1 care-beta 로드 · 카드·할부 결제 요청 버튼 보임 (계좌 박스 안)", ok and bool(cardreq) and cardreq["visible"] and cardreq["text"] == "카드·할부 결제 요청 →" and cardreq["h"] >= 44, cardreq)
        check("B2 탭 → sms:01030015906 문자 초안 (고객명·계약번호·총액·요청 문구)", (cardreq or {}).get("href", "").startswith("sms:01030015906?&body=") and all(x in body for x in (CASE_NAME, "20261227-DEC0DE", "3,200,000원", "카드·할부 결제 링크 요청드립니다")), body.replace("\n", " / "))
        check("B3 계좌 복사 버튼 기존 그대로 유지", pg.locator("#aiAcctCopy").count() == 1 and "기업은행 301-115608-04-019" in pg.locator("#aiAcctNo").inner_text())
        pg.locator("#aiAcct").scroll_into_view_if_needed()
        pg.evaluate("document.getElementById('aiAcct').scrollIntoView({block:'center'})")
        time.sleep(0.25)
        shot(pg, "08_care_beta_390_acct_cardreq.png")
        # 클릭 → 복사 fallback
        pg.click("#aiCardReq")
        time.sleep(0.3)
        copied = pg.evaluate("window.__lastCopy || ''")
        check("B4 클릭 시 문자 문구 클립보드 fallback 복사", "카드·할부 결제 링크 요청드립니다" in copied and CASE_NAME in copied, copied.replace("\n", " / ")[:80])

        tgt = pg.evaluate("""() => {
          const a = document.getElementById('linkBlueprint'), b = document.getElementById('linkBlueprint2');
          return { aT: a ? a.getAttribute('target') : null, bT: b ? b.getAttribute('target') : null,
                   aHref: a ? a.getAttribute('href') : '', bHref: b ? b.getAttribute('href') : '',
                   aTxt: a ? a.textContent.trim() : '', bTxt: b ? b.textContent.trim() : '' };
        }""")
        check("N1 고객용 도면 링크 = 같은 탭 (target=_blank 제거 · 화살표 제거)", tgt["aT"] is None and tgt["bT"] is None and "↗" not in tgt["aTxt"] and "↗" not in tgt["bTxt"], tgt)
        check("N2 도면 링크 = blueprint.html?client=1", "blueprint.html?" in tgt["aHref"] and "client=1" in tgt["aHref"])
        check("R care-beta 390 가로 넘침 0", overflow(pg) <= 0, overflow(pg))
        shot(pg, "09_care_beta_390_before_blueprint.png")

        # 같은 탭 이동
        pg.locator("#linkBlueprint").scroll_into_view_if_needed()
        pg.click("#linkBlueprint")
        wait_for(lambda: "blueprint.html" in pg.url, 15)
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-bp-client') === '1'"), 20)
        time.sleep(0.5)
        bp = pg.evaluate("""() => {
          const b = document.getElementById('clientBack'), pr = document.getElementById('clientPrint');
          const rb = b ? b.getBoundingClientRect() : null, rp = pr ? pr.getBoundingClientRect() : null;
          return { url: location.href, back: b ? b.textContent.trim() : '', visible: !!(rb && rb.width > 0 && rb.height > 0),
                   h: rb ? Math.round(rb.height) : 0, left: rb ? Math.round(rb.left) : -1, printLeft: rp ? Math.round(rp.left) : -1,
                   backHref: b ? b.getAttribute('href') : null, hist: history.length, client: document.documentElement.getAttribute('data-bp-client') };
        }""")
        check("N3 같은 탭으로 도면 열림 (client=1)", "blueprint.html" in pg.url and "client=1" in pg.url and bp["client"] == "1", bp["url"][:90])
        check("N4 상단 왼쪽 「← 돌아가기」 버튼 (44px 이상 · 인쇄 버튼 왼쪽)", bp["visible"] and bp["back"] == "← 돌아가기" and bp["h"] >= 44 and bp["left"] < bp["printLeft"], bp)
        check("R blueprint client 390 가로 넘침 0", overflow(pg) <= 0, overflow(pg))
        shot(pg, "10_blueprint_client_390_backbtn.png")

        pg.click("#clientBack")
        okback = wait_for(lambda: "care-beta.html" in pg.url, 10)
        okload = wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 20) if okback else False
        hero = pg.locator("#heroName").inner_text() if okload else ""
        check("N5 ← 돌아가기 → care-beta 고객 화면으로 복귀 (고객명 그대로)", okback and okload and CASE_NAME in hero, (pg.url[:80], hero[:40]))
        shot(pg, "11_care_beta_390_back_from_blueprint.png")
        check("R care-beta 콘솔/페이지 오류 0 (도면 왕복 포함)", len(rec["console"]) == 0 and len(rec["pageerror"]) == 0, rec["console"][:2] + rec["pageerror"][:2])
        ctx.close()

        # 히스토리 없는 직접 진입 → ?back= fallback
        ctx, pg, rec = new_page(browser, 390, 844)
        back_url = base + "care-beta.html?token=" + TOKEN + "&c=" + full_link.split("&c=")[1].split("&")[0] + "&p4=" + CASE_P4
        bp_only = base + "blueprint.html?w=1300&d=2000&h=1750&gr=single&ds=front&da=left&hg=right&dw=600&from=care&client=1&cu=" + quote(CASE_NAME) + "&back=" + quote(back_url, safe="")
        pg.goto(bp_only, wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-bp-client') === '1'"), 20)
        time.sleep(0.4)
        pg.click("#clientBack")
        okfb = wait_for(lambda: "care-beta.html" in pg.url, 10)
        okl = wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 20) if okfb else False
        check("N6 히스토리 없는 직접 진입 → ?back= 지정 URL 로 복귀", okfb and okl and CASE_NAME in (pg.locator("#heroName").inner_text() if okl else ""), pg.url[:70])
        ctx.close()

        # 820 / 1440 blueprint + care-beta
        ctx, pg, rec = new_page(browser, 820, 1180)
        pg.goto(bp_only, wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-bp-client') === '1'"), 20)
        time.sleep(0.4)
        shot(pg, "12_blueprint_client_820.png")
        check("R blueprint client 820 가로 넘침 0", overflow(pg) <= 0, overflow(pg))
        ctx.close()
        ctx, pg, rec = new_page(browser, 820, 1180)
        pg.goto(base + "care-beta.html?token=" + TOKEN + "&c=" + full_link.split("&c=")[1].split("&")[0] + "&p4=" + CASE_P4, wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 20)
        time.sleep(0.5)
        pg.evaluate("document.getElementById('aiAcct').scrollIntoView({block:'center'})")
        time.sleep(0.25)
        shot(pg, "13_care_beta_820_acct_cardreq.png")
        check("R care-beta 820 가로 넘침 0 · 오류 0", overflow(pg) <= 0 and not rec["console"] and not rec["pageerror"], (overflow(pg), rec["console"][:1], rec["pageerror"][:1]))
        ctx.close()
        ctx, pg, rec = new_page(browser, 1440, 900)
        pg.goto(base + "care-beta.html?token=" + TOKEN + "&c=" + full_link.split("&c=")[1].split("&")[0] + "&p4=" + CASE_P4, wait_until="load")
        wait_for(lambda: pg.evaluate("document.documentElement.getAttribute('data-care-loaded') === '1'"), 20)
        time.sleep(0.5)
        pg.evaluate("document.getElementById('aiAcct').scrollIntoView({block:'center'})")
        time.sleep(0.25)
        shot(pg, "13_care_beta_1440_acct_cardreq.png")
        check("R care-beta 1440 가로 넘침 0 · 오류 0", overflow(pg) <= 0 and not rec["console"] and not rec["pageerror"], (overflow(pg), rec["console"][:1], rec["pageerror"][:1]))
        ctx.close()

        browser.close()

    if srv:
        srv.shutdown()
    print(f"\n===== PASS {len(PASS)} / FAIL {len(FAIL)} =====")
    if FAIL:
        for f in FAIL:
            print("FAILED:", f)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

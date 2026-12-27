#!/usr/bin/env python3
"""admin.html 문 폭(mm) 직접 입력·수정 + ⚡ 빠른 수정 정리 + 👷 박 사장님 메뉴 분리 + 도면 dw 전달 검수 (2026-12-27).

대표 지시 #52318 · #52339 · #52351 · #52414 · #52427.
로컬 저장소를 http 로 띄우고 Playwright(Chromium) 390×844 로 확인한다. 실제 DB 쓰기 0건 —
Supabase RPC(relocation_admin · market_admin · market_admin_v2 · care_admin)는 전부 route 에서 가로채 모의 응답한다.
저장소·캡처에 실명을 남기지 않도록 고객명은 전부 가명 `고객A`(금액도 예시값 3,200,000원)다.

  A) admin 390 — 신규설치 카드 맨 위 ⚡ 빠른 수정(가로·세로·외고·문 폭·금액) · 문 폭 600 표시 · 500~1,200 안내 · 칩
     · 👷 박 사장님 제작·현장 전달은 기본 접힘 <details> (진행 단계 배지 1줄 요약 · 내부 버튼 100% 보존)
  B) 문 폭 수정(600→800) → ⚡ 수정 저장 → relocation_admin(update) payload 검증(메모 "문 폭 800" 제자리 갱신 · 다른 값 무손실)
     · 범위 밖(300) 거부 · 빈칸 해제 · 칩 600 원탭 저장 · 카드 요약/상세 갱신
  C) 가로·외고·금액 한 번에 저장 → payload(width_mm · height_mm · total · [금액] 태그)
  D) 📐 이 치수로 도면 열기 href 에 dw=600 → blueprint.html 이 문 폭 600 으로 열림(화면 · 모델 dw) · dw 없으면 기본 702 유지
     · care-admin 도면 링크에도 dw=600 · BEOOption.blueprintUrl(선택 반영 도면)에도 dw
  E) care-admin 390 — admin 이 저장한 "문 폭 600" 을 올인원 폼 문 폭 칸이 그대로 읽음
  F) 박 사장님 메뉴 펼침/접힘 · 제작 단계/문 위치/정산 기존 기능 무손실(저장 payload 확인)
  G) 390·360 — 카드 하단 버튼 그리드 · care-admin 상단/박스 아이콘·텍스트 세로 가운데 정렬 · 줄바꿈/높이 · 가로 넘침 0
  스크린샷: admin-doorwidth-390.png · admin-compact-390.png (+ 보조 캡처)

사용:
    python3 scripts/verify-admin-doorwidth-20261227.py --shots /workspace/shots/admin-doorwidth-20261227
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import threading
import time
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
PORT = int(os.environ.get("BEO_ADMIN_DW_PORT", "8896"))
SHOTS_DEFAULT = "/workspace/shots/admin-doorwidth-20261227"

CASE_NAME = "고객A"
CASE_PHONE = "010-0000-0000"

Q_NEW = "aaaa1111-2222-3333-4444-555566667777"     # 신규설치 · 문 폭 600 (고객 메모 줄)
Q_MEMO = "cccc3333-4444-5555-6666-777788889999"    # 신규설치 · 컬럼 비어 있고 [규격]·외고 메모만
Q_RELOC = "bbbb2222-3333-4444-5555-666677778888"   # 이전설치 (빠른 수정 없음 확인)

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


MEMO_ONLY = ("[진행] 상담중\n"
             "[규격] 1,300 × 2,000\n"
             "실측 메모 · 외고 1,750 · 문 폭 600")


class Mock:
    """운영 DB 대신 쓰는 모의 Supabase 상태 (모두 메모리)."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.calls = []
        self.blocked = []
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
                "id": Q_MEMO, "customer_name": CASE_NAME, "customer_phone": CASE_PHONE,
                "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
                "width_mm": None, "depth_mm": None, "height_mm": None,
                "from_region": "신규설치", "from_floor": "", "from_elevator": "",
                "to_region": "테스트시 테스트구", "to_floor": "2", "to_elevator": "없음",
                "status": "new", "created_at": "2026-12-27T08:00:00+00:00",
                "updated_at": "2026-12-27T08:00:00+00:00",
                "memo": MEMO_ONLY, "photos": [],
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
        q["updated_at"] = "2026-12-27T10:40:00+00:00"

    def updates(self):
        return [c for c in self.calls if c["last"] == "relocation_admin" and c["payload"].get("p_action") == "update"]

    def updates_for(self, qid):
        return [c for c in self.updates() if str((c["payload"].get("p_payload") or {}).get("id")) == str(qid)]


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
            if last == "relocation_admin":
                if act == "list":
                    data = {"ok": True, "quotes": mock.quotes}
                elif act == "update":
                    mock.apply_update(payload)
                    data = {"ok": True, "id": (payload.get("p_payload") or {}).get("id")}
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
                    data = {"ok": True, "orders": [
                        {"id": Q_NEW, "token": "a" * 32, "token_at": "2026-12-27T09:20:00+00:00",
                         "phone4": True, "has_3d": True, "inquiries_new": 0, "inquiries_all": 0},
                    ]}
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


INIT_JS = """
try {
  localStorage.setItem('beo_relocation_admin_key', 'test-admin-key');
  localStorage.setItem('beo_market_admin_key', 'test-admin-key');
} catch (e) {}
"""

ALIGN_JS = """
(sel) => {
  const out = [];
  document.querySelectorAll(sel).forEach((b) => {
    const cs = getComputedStyle(b);
    const r = b.getBoundingClientRect();
    const bi = b.querySelector('.bi'), bt = b.querySelector('.bt');
    let dy = null, biH = null, btH = null;
    let label = (b.textContent || '').trim();
    if (bi && bt) {
      const a = bi.getBoundingClientRect(), c = bt.getBoundingClientRect();
      dy = Math.round(((a.top + a.height / 2) - (c.top + c.height / 2)) * 10) / 10;
      biH = Math.round(a.height * 10) / 10; btH = Math.round(c.height * 10) / 10;
      label = (bt.textContent || '').trim();
    }
    out.push({
      text: (b.textContent || '').trim(), label: label,
      display: cs.display, align: cs.alignItems, justify: cs.justifyContent, gap: cs.columnGap,
      h: Math.round(r.height * 10) / 10, w: Math.round(r.width * 10) / 10,
      sw: b.scrollWidth, cw: b.clientWidth, dy: dy, biH: biH, btH: btH,
    });
  });
  return out;
}
"""


def new_ctx(browser, mock, vw=390, vh=844, dsf=2):
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=dsf,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.add_init_script(INIT_JS)
    ctx.route("**/*", make_route(mock))
    return ctx


def new_page(ctx):
    rec = {"console": [], "pageerror": [], "dialogs": []}
    pg = ctx.new_page()
    pg.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    pg.on("dialog", lambda d: (rec["dialogs"].append(d.type + ":" + d.message[:120]), d.dismiss()))
    return pg, rec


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

    mock = Mock()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        ctx = new_ctx(browser, mock, 390, 844)
        pg, rec = new_page(ctx)

        # ================= A) admin 390 — 카드 · 빠른 수정 · 접힌 박 사장님 메뉴 =================
        pg.goto(base + "admin.html", wait_until="load")
        pg.wait_for_selector("#bottom-nav:not([hidden])", timeout=9000)
        pg.wait_for_timeout(int(0.4 * 1000))
        pg.click('[data-nav="newbooth"]')
        pg.wait_for_selector(f'article.qsheet[data-cid="{Q_NEW}"]', timeout=9000)
        pg.wait_for_timeout(int(0.5 * 1000))

        card = pg.locator(f'article.qsheet[data-cid="{Q_NEW}"]')
        check("A1 admin 390 신규설치 카드 렌더 · JS 오류 0", card.count() == 1 and not rec["pageerror"],
              str(rec["pageerror"][:2]))
        key_txt = card.locator("[data-size-key]").inner_text().strip()
        sv_txt = (card.locator("[data-size-sv]").text_content() or "").strip()
        check("A2 카드 요약 규격에 `1,300 × 2,000 × 1,750 mm · 문 폭 600 mm`",
              key_txt == "1,300 × 2,000 × 1,750 mm · 문 폭 600 mm", key_txt)
        check("A3 카드 상세 크기 칸에도 같은 문 폭 문구", sv_txt == "1,300 × 2,000 × 1,750 mm · 문 폭 600 mm", sv_txt)

        qe = card.locator("[data-qe-box]")
        check("A4 ⚡ 빠른 수정 박스 1개 · keyrow 아래·단계 바 위(카드 위쪽)",
              qe.count() == 1 and pg.evaluate("""(id) => {
                  const c = document.querySelector('article.qsheet[data-cid="' + id + '"]');
                  const q = c.querySelector('[data-qe-box]'), k = c.querySelector('.qs-keyrow'), s = c.querySelector('.stage-bar');
                  return !!q && !!k && !!s && (k.compareDocumentPosition(q) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0
                         && (q.compareDocumentPosition(s) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
                }""", Q_NEW))
        vals = {k: qe.locator(f'[data-qe-k="{k}"]').input_value() for k in ("width", "depth", "height", "doorw", "total")}
        check("A5 빠른 수정 초기값 — 가로 1300 · 세로 2000 · 외고 1750 · 문 폭 600 · 금액 3200000",
              vals == {"width": "1300", "depth": "2000", "height": "1750", "doorw": "600", "total": "3200000"},
              json.dumps(vals, ensure_ascii=False))
        # [규격] 메모만 있는 카드 — 메모에서 끌어와 채움
        card2 = pg.locator(f'article.qsheet[data-cid="{Q_MEMO}"]')
        vals2 = {k: card2.locator(f'[data-qe-k="{k}"]').input_value() for k in ("width", "depth", "height", "doorw")}
        check("A6 컬럼이 비어 있어도 [규격]·외고·문 폭 메모에서 초기값 채움 (1300·2000·1750·600)",
              vals2 == {"width": "1300", "depth": "2000", "height": "1750", "doorw": "600"},
              json.dumps(vals2, ensure_ascii=False))

        chips = qe.locator("[data-qe-chip]")
        chip_txt = [chips.nth(i).inner_text().strip() for i in range(chips.count())]
        on600 = pg.evaluate("""(id) => {
            const b = document.querySelector('article.qsheet[data-cid="' + id + '"] [data-qe-chip="600"]');
            return !!b && b.classList.contains('on') && b.getAttribute('aria-pressed') === 'true';
        }""", Q_NEW)
        check("A7 문 폭 빠른 칩 600/702/800/900 · 현재 600 활성", chip_txt == ["600", "702", "800", "900"] and on600,
              str(chip_txt))
        default_msg = qe.locator("[data-qe-msg]").inner_text().strip()
        check("A8 기본 안내 `문 폭 500~1,200 mm · 빈칸 = 미지정`", "500~1,200" in default_msg and "빈칸 = 미지정" in default_msg, default_msg)

        # 👷 박 사장님 메뉴 — 기본 접힘 + 헤더 1줄 요약 + 내부 컨트롤 보존
        boss = card.locator("details.boss-box")
        boss_open0 = pg.evaluate("(id) => document.querySelector('article.qsheet[data-cid=\"' + id + '\"] details.boss-box').open", Q_NEW)
        boss_sum = " ".join((boss.locator("summary.boss-sum").text_content() or "").split())
        boss_vis0 = boss.locator(".prod-bar .pp").first.is_visible()
        check("A9 👷 박 사장님 제작·현장 전달 = 기본 접힘 <details> · 요약 1줄(진행 배지 출고 · 문 정면 우경첩 · 정산 0/2)",
              boss.count() == 1 and boss_open0 is False and boss_vis0 is False
              and "👷 박 사장님 제작·현장 전달" in boss_sum and "출고" in boss_sum and "문 정면 우경첩" in boss_sum and "정산 0/2" in boss_sum,
              boss_sum)
        inner = pg.evaluate("""(id) => {
            const c = document.querySelector('article.qsheet[data-cid="' + id + '"] details.boss-box');
            return {
              prod: c.querySelectorAll('.prod-bar .pp').length,
              doorSel: c.querySelectorAll('[data-door-k="wall"] option').length,
              hingeSel: c.querySelectorAll('[data-door-k="hinge"] option').length,
              note: !!c.querySelector('[data-door-k="note"]'),
              settle: c.querySelectorAll('[data-settle]').length,
              inCard: !!c.closest('article.qsheet'),
            };
        }""", Q_NEW)
        check("A10 박 사장님 내부 컨트롤 100% 보존 (제작 7단계 · 문 벽/경첩/메모 · 정산 2버튼)",
              inner == {"prod": 7, "doorSel": 5, "hingeSel": 3, "note": True, "settle": 2, "inCard": True},
              json.dumps(inner, ensure_ascii=False))
        check("A11 390 가로 넘침 0", pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)

        # compact 스크린샷 — 상세를 펼쳐도 👷 박 사장님 제작·현장 전달은 1줄로 접혀 있어 카드가 짧다
        pg.evaluate("""(id) => { const d = document.querySelector('article.qsheet[data-cid="' + id + '"] details.qs-detail'); if (d) d.open = true; }""", Q_NEW)
        pg.wait_for_timeout(350)
        pg.evaluate("""(id) => {
            const b = document.querySelector('article.qsheet[data-cid="' + id + '"] details.boss-box');
            const r = b.getBoundingClientRect();
            window.scrollBy(0, r.top - 200);
        }""", Q_NEW)
        pg.wait_for_timeout(350)
        pg.screenshot(path=shot("admin-compact-390.png"))

        # ================= B) 문 폭 수정 → 저장 =================
        n0 = len(mock.updates_for(Q_NEW))
        dwin = qe.locator('[data-qe-k="doorw"]')
        dwin.click()
        dwin.fill("800")
        pg.wait_for_timeout(int(0.15 * 1000))
        live = qe.locator("[data-qe-msg]").inner_text().strip()
        check("B1 문 폭 800 입력 → 안내 `문 폭 800 mm — ⚡ 수정 저장을 누르면 반영` · 칩 800 활성",
              "문 폭 800 mm" in live and pg.evaluate("""(id) => document.querySelector('article.qsheet[data-cid="' + id + '"] [data-qe-chip="800"]').classList.contains('on')""", Q_NEW),
              live)
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(int(0.5 * 1000))
        ups = mock.updates_for(Q_NEW)
        check("B2 ⚡ 수정 저장 → relocation_admin update 1회", len(ups) == n0 + 1 and len(mock.updates_for(Q_NEW)) == 1,
              f"{len(ups)} calls")
        pl = (ups[-1]["payload"].get("p_payload") or {}) if ups else {}
        memo = pl.get("memo", "")
        check("B3 payload.memo — `문 폭 800` 제자리 갱신(1회) · `문 폭 600` 없음 · 나머지 메모 유지",
              memo.count("문 폭 800") == 1 and "문 폭 600" not in memo
              and "실측 1,800/1,818" in memo and "문 위 여백 70" in memo and "공급가액 2,909,091" in memo,
              memo.replace("\n", " | ")[:220])
        check("B4 다른 값 무손실 — width 1300 · depth 2000 · height 1750 · total 3200000 유지",
              pl.get("width_mm") == 1300 and pl.get("depth_mm") == 2000 and pl.get("height_mm") == 1750
              and pl.get("total") == 3200000,
              json.dumps({k: pl.get(k) for k in ("width_mm", "depth_mm", "height_mm", "total")}))
        check("B5 저장 직후 — 요약·상세 `문 폭 800 mm` 갱신 · 인라인 `✓ 저장됨 · 문 폭 800 mm` · 토스트",
              (card.locator("[data-size-key]").text_content() or "").strip() == "1,300 × 2,000 × 1,750 mm · 문 폭 800 mm"
              and (card.locator("[data-size-sv]").text_content() or "").strip() == "1,300 × 2,000 × 1,750 mm · 문 폭 800 mm"
              and "✓ 저장됨 · 문 폭 800 mm" in qe.locator("[data-qe-msg]").inner_text()
              and "문 폭 800 mm" in pg.locator("#toast").inner_text(),
              qe.locator("[data-qe-msg]").inner_text().strip())

        # 범위 밖 거부
        n1 = len(mock.updates_for(Q_NEW))
        dwin.fill("300")
        pg.wait_for_timeout(int(0.15 * 1000))
        err_txt = qe.locator("[data-qe-msg]").inner_text().strip()
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(int(0.35 * 1000))
        check("B6 문 폭 300 → `문 폭은 500~1,200 mm 사이로 입력해 주세요` · 저장 요청 0",
              "500~1,200" in err_txt and len(mock.updates_for(Q_NEW)) == n1, err_txt)

        # 빈칸 = 미지정(해제)
        dwin.fill("")
        pg.wait_for_timeout(int(0.1 * 1000))
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(int(0.5 * 1000))
        ups = mock.updates_for(Q_NEW)
        memo2 = (ups[-1]["payload"].get("p_payload") or {}).get("memo", "") if ups else ""
        check("B7 빈칸 저장 → 메모에서 문 폭 해제(남은 `문 위 여백 70` 유지 · `· ·` 없음) · 요약에서 문 폭 사라짐",
              len(ups) == n1 + 1 and "문 폭" not in memo2 and "문 위 여백 70" in memo2 and "· ·" not in memo2 and "·\n" not in memo2
              and (card.locator("[data-size-key]").text_content() or "").strip() == "1,300 × 2,000 × 1,750 mm",
              memo2.replace("\n", " | ")[:200] + " / key=" + (card.locator("[data-size-key]").text_content() or "").strip())

        # 칩 600 원탭 저장
        n2 = len(mock.updates_for(Q_NEW))
        qe.locator('[data-qe-chip="600"]').click()
        pg.wait_for_timeout(int(0.5 * 1000))
        ups = mock.updates_for(Q_NEW)
        memo3 = (ups[-1]["payload"].get("p_payload") or {}).get("memo", "") if ups else ""
        check("B8 칩 600 원탭 → 바로 저장 · payload.memo `문 폭 600` · 요약 `… · 문 폭 600 mm`",
              len(ups) == n2 + 1 and memo3.count("문 폭 600") == 1
              and (card.locator("[data-size-key]").text_content() or "").strip() == "1,300 × 2,000 × 1,750 mm · 문 폭 600 mm",
              memo3.replace("\n", " | ")[-80:])

        # 스크린샷(대표 산출물) — 문 폭 600 · 빠른 수정 박스가 보이는 카드 위쪽 (토스트 사라진 뒤)
        pg.wait_for_timeout(2500)
        pg.evaluate("""(id) => {
            const c = document.querySelector('article.qsheet[data-cid="' + id + '"]');
            c.scrollIntoView({block: 'start'});
            window.scrollBy(0, -56);
        }""", Q_NEW)
        pg.wait_for_timeout(350)
        pg.screenshot(path=shot("admin-doorwidth-390.png"))

        # ================= C) 가로·외고·금액 한 번에 저장 =================
        n_c0 = len(mock.updates_for(Q_NEW))
        qe.locator('[data-qe-k="width"]').fill("1400")
        qe.locator('[data-qe-k="height"]').fill("1800")
        qe.locator('[data-qe-k="total"]').fill("330")
        pg.wait_for_timeout(int(0.15 * 1000))
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(int(0.5 * 1000))
        ups = mock.updates_for(Q_NEW)
        pl4 = (ups[-1]["payload"].get("p_payload") or {}) if ups else {}
        memo4 = pl4.get("memo", "")
        check("C1 가로 1400 · 외고 1800 · 금액 330(→330만) → 저장 한 번에 update 1회",
              len(ups) == n_c0 + 1, f"{len(ups) - n_c0} calls")
        check("C2 payload — width_mm 1400 · height_mm 1800 · total 3,300,000 · supply 3,000,000 · vat 300,000",
              pl4.get("width_mm") == 1400 and pl4.get("height_mm") == 1800 and pl4.get("total") == 3300000
              and pl4.get("supply") == 3000000 and pl4.get("vat") == 300000,
              json.dumps({k: pl4.get(k) for k in ("width_mm", "height_mm", "total", "supply", "vat")}))
        check("C3 memo — [금액] 합계 3,300,000 · `문 폭 600` 유지 · 요약 `1,400 × 2,000 × 1,800 mm · 문 폭 600 mm`",
              "합계 3,300,000" in memo4 and "문 폭 600" in memo4
              and (card.locator("[data-size-key]").text_content() or "").strip() == "1,400 × 2,000 × 1,800 mm · 문 폭 600 mm",
              (card.locator("[data-size-key]").text_content() or "").strip() + " | " + memo4.replace("\n", " | ")[:160])

        n3 = len(mock.updates_for(Q_NEW))
        qe.locator('[data-qe-k="height"]').fill("900")
        pg.wait_for_timeout(int(0.1 * 1000))
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(int(0.3 * 1000))
        check("C4 외고 900(범위 밖) → `외고는 1,200~3,000 mm 사이로 입력해 주세요` · 요청 0",
              "외고는 1,200~3,000" in qe.locator("[data-qe-msg]").inner_text() and len(mock.updates_for(Q_NEW)) == n3,
              qe.locator("[data-qe-msg]").inner_text().strip())
        qe.locator('[data-qe-k="height"]').fill("1800")   # 원복(값 변경 없음 상태로)

        # ================= D) 도면 링크 · blueprint.html dw=600 =================
        bp_href = card.locator("[data-bp-link]").get_attribute("href") or ""
        check("D1 `📐 이 치수로 도면 열기` href 에 dw=600 (blueprint.html 파라미터)", "dw=600" in bp_href, bp_href[:160])

        pg2, rec2 = new_page(ctx)
        pg2.goto(base + bp_href, wait_until="load")
        pg2.wait_for_function("() => window.__beo && window.__beo.model", timeout=15000)
        pg.wait_for_timeout(int(0.5 * 1000))
        dw_val = pg2.locator("#doorW").input_value()
        model_dw = pg2.evaluate("() => (window.__beo && window.__beo.model) ? window.__beo.model.dw : null")
        sheets_txt = (pg2.locator("#sheets").text_content() or "") if pg2.locator("#sheets").count() else ""
        check("D2 blueprint.html 이 dw=600 으로 열림 — 문 폭 칸 600 · 모델 dw 600",
              dw_val == "600" and model_dw == 600, f"input={dw_val} model={model_dw}")
        check("D3 도면 화면 글자에 문 600 표시", ("문 600" in sheets_txt) or ("문 개구부 600" in sheets_txt),
              (sheets_txt[:120]).replace("\n", " "))
        pg2.screenshot(path=shot("blueprint-dw600-390.png"))
        pg2.close()

        pg3, rec3 = new_page(ctx)
        pg3.goto(base + "blueprint.html?w=1300&d=2000&h=1750&gr=single&from=admin", wait_until="load")
        pg3.wait_for_function("() => window.__beo && window.__beo.model", timeout=15000)
        pg.wait_for_timeout(int(0.5 * 1000))
        dw_default = pg3.locator("#doorW").input_value()
        check("D4 dw 없는 도면 링크는 기존대로 기본 702 (회귀 0)", dw_default == "702", dw_default)
        pg3.goto(base + "blueprint.html?w=1300&d=2000&h=1750&dw=300&from=admin", wait_until="load")
        pg3.wait_for_function("() => window.__beo && window.__beo.model", timeout=15000)
        pg.wait_for_timeout(int(0.5 * 1000))
        dw_bad = pg3.locator("#doorW").input_value()
        check("D5 dw 범위 밖(300)은 무시하고 기본 702", dw_bad == "702", dw_bad)
        pg3.close()

        # ================= E) care-admin 연동 =================
        pg4, rec4 = new_page(ctx)
        pg4.goto(base + "care-admin.html?id=" + Q_NEW, wait_until="load")
        pg4.wait_for_selector("article.cust", timeout=9000)
        pg.wait_for_timeout(int(0.6 * 1000))
        c4 = pg4.locator(f'article.cust[data-cid="{Q_NEW}"]')
        if c4.locator('[data-af="dw"]').count() == 0:
            c4.locator("[data-fold]").click()
            pg.wait_for_timeout(int(0.6 * 1000))
        dw_care = c4.locator('[data-af="dw"]').input_value()
        check("E1 care-admin 올인원 폼 문 폭 칸이 admin 저장값 600 을 그대로 읽음", dw_care == "600", dw_care)
        check("E2 care-admin 390 JS 오류 0", not rec4["pageerror"], str(rec4["pageerror"][:2]))

        # 상세 안 도면 링크 확인 (dw=600)
        bp_care = c4.locator('a[href*="blueprint.html"]').first.get_attribute("href") or ""
        check("E3 care-admin 도면 링크에 dw=600 포함", "dw=600" in bp_care, bp_care[:160])
        opt_bp = pg4.evaluate("""() => {
            if (!window.BEOOption) return null;
            const c = { id: 'x', n: '고객A', g: 'single', w: 1300, d: 2000, h: 1750, dw: 600, amt: 3200000, dep: 1,
                        dd: '2027-01-05', m: '', i: { win: 'none', pr: 'none', fm: 0, s2: 0, fv: 0, li: '' } };
            try { return window.BEOOption.blueprintUrl(c, null, true); } catch (e) { return 'ERR:' + e.message; }
        }""")
        check("E4 선택 반영 도면(BEOOption.blueprintUrl)에도 dw=600", bool(opt_bp) and "dw=600" in opt_bp, str(opt_bp)[:160])
        check("E5 care-admin 도면 자동 반영 경고에서 문 폭 항목 제거",
              pg4.evaluate("""() => (window.BEOOption && window.BEOOption.bpWarnings) ?
                  window.BEOOption.bpWarnings({ id:'x', n:'고객A', g:'single', w:1300, d:2000, h:1750, dw:600, amt:3200000, dep:1, dd:'2027-01-05', m:'', i:{win:'none',pr:'none',fm:0,s2:0,fv:0,li:''} }, null)
                    .filter(x => x.indexOf('문 폭') >= 0).length : -1""") == 0)

        # care-admin 아이콘 정렬 (390)
        al_care = pg4.evaluate("""() => {
            const out = [];
            document.querySelectorAll('.tbtn, .obtn, .tlink, .foldbtn, .pdfbtn').forEach(b => {
              const cs = getComputedStyle(b);
              out.push({t: (b.textContent||'').trim().slice(0,16), d: cs.display, a: cs.alignItems, j: cs.justifyContent, g: cs.columnGap,
                        sw: b.scrollWidth, cw: b.clientWidth, h: Math.round(b.getBoundingClientRect().height)});
            });
            return out;
        }""")
        bad_care = [x for x in al_care if x["d"] not in ("inline-flex", "flex") or x["a"] != "center" or x["j"] != "center" or x["g"] != "6px"]
        check("G-care-admin 390 — 상단·박스 버튼 아이콘/텍스트 가운데 정렬 + gap 6px",
              len(al_care) >= 6 and not bad_care, json.dumps(bad_care[:3], ensure_ascii=False))
        check("G-care-admin 390 — 가로 넘침 0 · 텍스트 넘침 0",
              pg4.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0
              and all(x["sw"] <= x["cw"] + 1 for x in al_care),
              str([(x["t"], x["sw"], x["cw"]) for x in al_care if x["sw"] > x["cw"] + 1][:3]))
        pg4.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(int(0.25 * 1000))
        pg4.screenshot(path=shot("care-admin-aligned-390.png"))
        pg4.close()

        # ================= F) 박 사장님 메뉴 펼침·접힘 + 기존 기능 무손실 =================
        pg.evaluate("""(id) => { const d = document.querySelector('article.qsheet[data-cid="' + id + '"] details.qs-detail'); if (d && !d.open) d.open = true; }""", Q_NEW)
        pg.wait_for_timeout(int(0.3 * 1000))
        card.scroll_into_view_if_needed()
        boss.locator("summary.boss-sum").click()
        pg.wait_for_timeout(int(0.35 * 1000))
        check("F1 박 사장님 메뉴 탭 → 펼침 · 제작 버튼 보임",
              pg.evaluate("(id) => document.querySelector('article.qsheet[data-cid=\"' + id + '\"] details.boss-box').open", Q_NEW) is True
              and boss.locator(".prod-bar .pp").first.is_visible())

        n5 = len(mock.updates_for(Q_NEW))
        boss.locator('[data-prod="load"]').click()
        pg.wait_for_timeout(int(0.4 * 1000))
        ups = mock.updates_for(Q_NEW)
        memo5 = (ups[-1]["payload"].get("p_payload") or {}).get("memo", "") if ups else ""
        check("F1b 제작 단계 `상차` 클릭 → update 1회 · memo `[제작]상차` · 헤더 배지·요약 배지 갱신",
              len(ups) == n5 + 1 and "[제작]상차" in memo5
              and (card.locator("[data-prod-tag]").text_content() or "").strip() == "상차"
              and (boss.locator("[data-boss-st]").text_content() or "").strip() == "상차",
              (card.locator("[data-prod-tag]").text_content() or "").strip() + " / " + memo5.replace("\n", " | ")[:120])

        n6 = len(mock.updates_for(Q_NEW))
        boss.locator('[data-door-k="wall"]').select_option("좌측")
        pg.wait_for_timeout(int(0.4 * 1000))
        ups = mock.updates_for(Q_NEW)
        memo6 = (ups[-1]["payload"].get("p_payload") or {}).get("memo", "") if ups else ""
        # 2026-12-27 #52642 후속 — 벽을 다른 벽으로 바꾸면 이전 벽 기준이던 면 위 정렬 낱말(우측 구석)은 지워진다(새 벽 기본 가운데)
        check("F2 문 위치 — 벽 `좌측` → update · memo `[문] 좌측 · 우경첩`(우측 구석 정리) · 요약 갱신",
              len(ups) == n6 + 1 and "[문] 좌측 · 우경첩" in memo6 and "우측 구석" not in memo6
              and "문 좌측 우경첩" in (boss.locator("[data-boss-sub]").text_content() or ""),
              (boss.locator("[data-boss-sub]").text_content() or "").strip())

        n7 = len(mock.updates_for(Q_NEW))
        boss.locator('[data-settle="pay"]').click()
        pg.wait_for_timeout(int(0.4 * 1000))
        ups = mock.updates_for(Q_NEW)
        memo7 = (ups[-1]["payload"].get("p_payload") or {}).get("memo", "") if ups else ""
        check("F3 정산 — 시공비 이체 완료 → update · memo `[정산] 시공비이체✔` · 요약 `정산 1/2`",
              len(ups) == n7 + 1 and "[정산] 시공비이체✔" in memo7 and "정산 1/2" in (boss.locator("[data-boss-sub]").text_content() or ""),
              (boss.locator("[data-boss-sub]").text_content() or "").strip())

        boss.locator("summary.boss-sum").click()
        pg.wait_for_timeout(int(0.3 * 1000))
        check("F4 박 사장님 메뉴 다시 탭 → 접힘 · 요약 1줄만",
              pg.evaluate("(id) => document.querySelector('article.qsheet[data-cid=\"' + id + '\"] details.boss-box').open", Q_NEW) is False
              and not boss.locator(".prod-bar .pp").first.is_visible())

        # 상세(details.qs-detail) 안 기존 입력칸 보존 — 공급가액·계약금·일정·✏️ 수정
        pg.evaluate("""(id) => { const d = document.querySelector('article.qsheet[data-cid="' + id + '"] details.qs-detail'); if (d) d.open = true; }""", Q_NEW)
        pg.wait_for_timeout(int(0.3 * 1000))
        keep = pg.evaluate("""(id) => {
            const c = document.querySelector('article.qsheet[data-cid="' + id + '"]');
            return {
              supply: !!c.querySelector('details.qs-detail [data-money-k="supply"]'),
              deposit: !!c.querySelector('details.qs-detail [data-money-k="deposit"]'),
              totalInDetails: !!c.querySelector('details.qs-detail [data-money-k="total"]'),
              inst: !!c.querySelector('[data-inst-k="date"]'),
              edit: !!c.querySelector('[data-qedit]'),
              care: !!c.querySelector('a.carelink[href^="care-admin.html?id=' + id + '"]'),
              qdoc: !!c.querySelector('[data-qdoc]'),
            };
        }""", Q_NEW)
        check("F5 상세 안 기존 입력칸 보존 (공급가액·계약금·일정·✏️수정·케어링크·견적서) · 전체금액은 위로 이동",
              keep == {"supply": True, "deposit": True, "totalInDetails": False, "inst": True, "edit": True, "care": True, "qdoc": True},
              json.dumps(keep, ensure_ascii=False))

        n8 = len(mock.updates_for(Q_NEW))
        sup = card.locator('details.qs-detail [data-money-k="supply"]')
        sup.fill("2500000")
        sup.dispatch_event("change")
        pg.wait_for_timeout(int(0.4 * 1000))
        ups = mock.updates_for(Q_NEW)
        memo8 = (ups[-1]["payload"].get("p_payload") or {}).get("memo", "") if ups else ""
        check("F6 상세 공급가액 2,500,000 변경 → 기존 저장 경로 그대로 · [금액]에 반영 · 빠른 수정 금액 칸 동기화",
              len(ups) == n8 + 1 and "공급가액 2,500,000" in memo8
              and qe.locator('[data-qe-k="total"]').input_value() == "2750000",
              qe.locator('[data-qe-k="total"]').input_value())

        # 이전설치 카드 — 빠른 수정 없음 · 버튼·기능 그대로
        pg.click('[data-nav="reloc"]')
        pg.wait_for_selector(f'article.qsheet[data-cid="{Q_RELOC}"]', timeout=9000)
        pg.wait_for_timeout(int(0.4 * 1000))
        rc = pg.locator(f'article.qsheet[data-cid="{Q_RELOC}"]')
        check("F7 이전설치 카드에는 ⚡ 빠른 수정 없음 · 하단 버튼(전화/문자/견적 복사…) 정상 · 고객 케어 링크 없음",
              rc.locator("[data-qe-box]").count() == 0 and rc.locator('[data-qquote]').count() == 1
              and rc.locator('[data-qconfirm]').count() == 1 and rc.locator("a.carelink").count() == 0
              and rc.locator("[data-qdoc]").count() == 1)

        # ================= G) 390/360 아이콘 정렬 (#52427) =================
        pg.click('[data-nav="newbooth"]')
        pg.wait_for_selector(f'article.qsheet[data-cid="{Q_NEW}"]', timeout=9000)
        pg.wait_for_timeout(int(0.4 * 1000))
        card = pg.locator(f'article.qsheet[data-cid="{Q_NEW}"]')
        # details 닫아도 하단 버튼 그리드는 그대로
        pg.evaluate("""(id) => { const d = document.querySelector('article.qsheet[data-cid="' + id + '"] details.qs-detail'); if (d) d.open = false; }""", Q_NEW)
        pg.wait_for_timeout(int(0.2 * 1000))
        al390 = pg.evaluate(ALIGN_JS, f'article.qsheet[data-cid="{Q_NEW}"] .qs-foot .abtn')
        labels = [x["label"] for x in al390]
        check("G1 390 하단 버튼 9+2개 — 전화·문자·시뮬레이터·이 치수로 도면 열기·단가 계산·고객 케어·간단 견적 복사·예약 확정 복사·견적서·계약서·설치 완료·삭제",
              labels == ["전화", "문자", "시뮬레이터", "이 치수로 도면 열기", "단가 계산", "고객 케어", "간단 견적 복사", "예약 확정 복사", "견적서 · 계약서", "설치 완료", "삭제"],
              str(labels))
        bad390 = [x for x in al390 if x["display"] not in ("inline-flex", "flex") or x["align"] != "center" or x["justify"] != "center"]
        check("G2 390 — 모든 하단 버튼 inline-flex · align-items center · justify-content center",
              not bad390, json.dumps(bad390[:3], ensure_ascii=False))
        icons390 = [x for x in al390 if x["dy"] is not None]
        check("G3 390 — 아이콘·텍스트 세로 중심 차이 ≤ 1px (아이콘 있는 버튼 10개) · gap 6px",
              len(icons390) == 10 and all(abs(x["dy"]) <= 1.0 for x in icons390) and all(x["gap"] == "6px" for x in icons390),
              json.dumps([(x["text"].split(" ")[-1], x["dy"], x["gap"]) for x in icons390], ensure_ascii=False))
        check("G4 390 — 버튼 높이 44px 이상 · 텍스트 넘침 0",
              all(x["h"] >= 44 for x in al390) and all(x["sw"] <= x["cw"] + 1 for x in al390),
              json.dumps([(x["text"], x["h"], x["sw"], x["cw"]) for x in al390 if x["h"] < 44 or x["sw"] > x["cw"] + 1][:4], ensure_ascii=False))
        pg.evaluate("""(id) => { const f = document.querySelector('article.qsheet[data-cid="' + id + '"] .qs-foot'); f.scrollIntoView({block: 'center'}); }""", Q_NEW)
        pg.wait_for_timeout(int(0.3 * 1000))
        pg.screenshot(path=shot("admin-footer-390.png"))

        # 360
        pg.set_viewport_size({"width": 360, "height": 800})
        pg.wait_for_timeout(int(0.4 * 1000))
        al360 = pg.evaluate(ALIGN_JS, f'article.qsheet[data-cid="{Q_NEW}"] .qs-foot .abtn')
        check("G5 360 — 가로 넘침 0 · 버튼 height ≥ 44 · 텍스트 넘침 0",
              pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0
              and all(x["h"] >= 44 for x in al360) and all(x["sw"] <= x["cw"] + 1 for x in al360),
              json.dumps([(x["text"], x["h"], x["sw"], x["cw"]) for x in al360 if x["h"] < 44 or x["sw"] > x["cw"] + 1][:5], ensure_ascii=False))
        icons360 = [x for x in al360 if x["dy"] is not None]
        check("G6 360 — 아이콘·텍스트 세로 중심 차이 ≤ 1px · 두 줄 버튼 높이 균형(겹침 0)",
              len(icons360) == 10 and all(abs(x["dy"]) <= 1.0 for x in icons360)
              and pg.evaluate("""() => {
                  const bs = [...document.querySelectorAll('article.qsheet[data-cid="aaaa1111-2222-3333-4444-555566667777"] .qs-foot .abtn')].map(b => b.getBoundingClientRect());
                  for (let i = 0; i < bs.length; i++) for (let j = i + 1; j < bs.length; j++) {
                    const a = bs[i], b = bs[j];
                    if (a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom - 0.5 && b.top < a.bottom - 0.5) return false;
                  }
                  return true;
                }"""),
              json.dumps([(x["text"], x["dy"]) for x in icons360], ensure_ascii=False))
        # 빠른 수정 박스 360 — 가로 넘침 0 · 입력칸 높이 44
        qe_stats = pg.evaluate("""(id) => {
            const c = document.querySelector('article.qsheet[data-cid="' + id + '"]');
            const box = c.querySelector('[data-qe-box]');
            const ins = [...box.querySelectorAll('input')].map(i => i.getBoundingClientRect());
            const br = box.getBoundingClientRect();
            return { overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                     inBox: ins.every(r => r.left >= br.left - 0.5 && r.right <= br.right + 0.5),
                     minH: Math.min(...ins.map(r => r.height)),
                     cols: getComputedStyle(box.querySelector('.qe-cells')).gridTemplateColumns.split(' ').length };
        }""", Q_NEW)
        check("G7 360 ⚡ 빠른 수정 — 입력칸 5개 상자 안 · 높이 44 · 2열 · 가로 넘침 0",
              qe_stats["inBox"] and qe_stats["minH"] >= 44 and qe_stats["cols"] == 2 and qe_stats["overflow"] == 0,
              json.dumps(qe_stats, ensure_ascii=False))
        pg.wait_for_timeout(2500)   # 토스트가 사라진 뒤
        pg.evaluate("""(id) => { const c = document.querySelector('article.qsheet[data-cid="' + id + '"]'); c.scrollIntoView({block: 'start'}); window.scrollBy(0, -56); }""", Q_NEW)
        pg.wait_for_timeout(350)
        pg.screenshot(path=shot("admin-compact-360.png"))
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(int(0.3 * 1000))

        # care-admin 360 아이콘 정렬
        pg5, rec5 = new_page(ctx)
        pg5.set_viewport_size({"width": 360, "height": 800})
        pg5.goto(base + "care-admin.html?id=" + Q_NEW, wait_until="load")
        pg5.wait_for_selector("article.cust", timeout=9000)
        pg.wait_for_timeout(int(0.5 * 1000))
        pg5.locator(f'article.cust[data-cid="{Q_NEW}"] [data-fold]').click()
        pg.wait_for_timeout(int(0.4 * 1000))
        al_c360 = pg5.evaluate("""() => {
            const out = [];
            document.querySelectorAll('.tbtn, .obtn, .tlink, .foldbtn, .pdfbtn').forEach(b => {
              const cs = getComputedStyle(b);
              out.push({t: (b.textContent||'').trim().slice(0,14), d: cs.display, a: cs.alignItems, j: cs.justifyContent, g: cs.columnGap,
                        sw: b.scrollWidth, cw: b.clientWidth, h: Math.round(b.getBoundingClientRect().height)});
            });
            return out;
        }""")
        bad360 = [x for x in al_c360 if x["d"] not in ("inline-flex", "flex") or x["a"] != "center" or x["j"] != "center" or x["g"] != "6px"]
        check("G8 care-admin 360 — 아이콘/텍스트 가운데 정렬 · gap 6px · 텍스트 넘침 0 · 가로 넘침 0",
              not bad360 and all(x["sw"] <= x["cw"] + 1 for x in al_c360)
              and pg5.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0,
              json.dumps(bad360[:3], ensure_ascii=False))
        pg5.close()

        # console/페이지 오류 최종
        check("Z1 admin 390 JS 예외 0 · 콘솔 오류 0 (외부 차단 요청 0)",
              not rec["pageerror"] and not rec["console"] and not mock.blocked,
              f"pageerror={rec['pageerror'][:2]} console={rec['console'][:2]} blocked={mock.blocked[:2]}")
        check("Z2 모의 저장 호출 총계 — relocation_admin update 모두 p_key test-admin-key · id Q_NEW 외 0",
              all(c["payload"].get("p_key") == "test-admin-key" for c in mock.updates())
              and all(str((c["payload"].get("p_payload") or {}).get("id")) == Q_NEW for c in mock.updates()),
              str(len(mock.updates())))
        ctx.close()
        browser.close()

    print("\n==== RESULT ====")
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        for f in FAIL:
            print("  FAIL:", f)
    raise SystemExit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()

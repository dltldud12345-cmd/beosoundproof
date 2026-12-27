#!/usr/bin/env python3
"""admin.html ⚡ 빠른 수정 — 문 위치(벽 · 면 위 정렬) · 경첩 + 도면 좌우(문 위치) 반영 검수 (2026-12-27).

대표 지시 #52642 — "문 위치도 설정할 수 있게 해야지. 문 위치 왼쪽이라는데 계속 오른쪽에 있고."
로컬 저장소를 http 로 띄우고 Playwright(Chromium) 390×844 로 확인한다. 실제 DB 쓰기 0건 —
Supabase RPC(relocation_admin · market_admin · market_admin_v2 · care_admin)는 전부 route 에서 가로채 모의 응답한다.
저장소·캡처에 실명을 남기지 않도록 고객명은 전부 가명 `고객A`(금액도 예시값)다.

  A) admin 390 — ⚡ 빠른 수정 문 위치 칩(벽 정면/좌측/우측/후면 · 면 위 정렬 좌측 구석/가운데/우측 구석 · 경첩 좌경첩/우경첩/무경첩)
     · 초기값 = 메모 [문] 정본(정면 · 우경첩 · 우측 구석) · 초기 도면 href ds=front&da=right&hg=right
  B) 벽 `좌측` 원탭 → 대기(칩만) → ⚡ 수정 저장 1회 → payload memo `[문] 좌측 · 우경첩` (이전 벽 기준 우측 구석 정리)
     · 박 사장님 메뉴 select·메모·요약이 같은 카드에서 즉시 동기화 · 도면 href ds=left&da=center&hg=right
     · blueprint.html 실제 A-101 — 문이 좌측 벽 가운데에 그려짐 (blueprint-left-390.png)
  C) 벽 `정면` + 면 위 정렬 `좌측 구석` + 경첩 `좌경첩` → 저장 → href ds=front&da=left&hg=left
     → blueprint A-101 문이 앞면(아래) 왼쪽 구석에 그려짐 (blueprint-frontleft-390.png) · 무경첩 → 메모에서 경첩 제거
  D) 👷 박 사장님 메뉴에서 벽 `후면` · 경첩 `우경첩` · 메모 `우측 구석 700` → 같은 정본 → ⚡ 칩·도면 href 즉시 반영
  E) 메모의 위치 낱말만 바꾸고 폭 메모(`700`)는 보존 — `좌측 구석 700` → 선택 해제 시 `700`
  F) 접수 폼 예전 줄 `[문] 우경첩 (기본)` — 경첩으로 읽고 벽은 미정 · 시뮬 정렬·경첩 fallback
  G) `[설계도]` 저장 링크가 있어도 정본 문 위치(ds·da·hg)로 갈아 끼운다 (옛 right 가 남지 않음)
  H) 390 · 360 레이아웃(가로 넘침 0 · 칩 높이 ≥44 · JS 오류 0)
  스크린샷: admin-quick-doorpos-390.png · blueprint-left-390.png (+ blueprint-frontleft-390.png · admin-quick-doorpos-360.png)

사용:
    python3 scripts/verify-admin-doorpos-20261227.py --shots /workspace/shots/admin-doorpos-20261227
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import threading
from urllib.parse import parse_qs, urlparse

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
PORT = int(os.environ.get("BEO_ADMIN_DOORPOS_PORT", "8897"))
SHOTS_DEFAULT = "/workspace/shots/admin-doorpos-20261227"

CASE_NAME = "고객A"
CASE_PHONE = "010-0000-0000"

Q_NEW = "aaaa1111-2222-3333-4444-555566667777"      # 신규설치 · [문] 정면 · 우경첩 · 우측 구석 · SIM_SPEC door right
Q_NOTE = "dddd4444-5555-6666-7777-888899990000"     # 신규설치 · [문] 정면 · 우경첩 · 우측 구석 700 (폭 메모 보존)
Q_LEGACY = "eeee5555-6666-7777-8888-999900001111"   # 신규설치 · 접수 폼 예전 줄 [문] 우경첩 (기본) · SIM_SPEC
Q_BPURL = "ffff6666-7777-8888-9999-000011112222"    # 신규설치 · [문] 좌측 · 좌경첩 + [설계도] 옛 링크(ds=front&da=right)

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


NOTE_MEMO = ("[진행] 상담중\n"
             "[문] 정면 · 우경첩 · 우측 구석 700\n"
             "실측 메모 · 외고 1,750 · 문 폭 600")

LEGACY_MEMO = ("[진행] 접수\n"
               "[문] 우경첩 (기본)\n"
               "[SIM_SPEC] " + json.dumps(SIM_SPEC, ensure_ascii=False) + "\n"
               "문 폭 600")

BPURL = ("https://beosoundproof.com/blueprint.html?w=1300&d=2000&h=1750"
         "&ds=front&da=right&hg=right&gr=single&dw=702&bb=%EC%97%B0%EB%B2%A0%EC%9D%B4%EC%A7%80&from=quote")
BPURL_MEMO = ("[진행] 상담중\n"
              "[문] 좌측 · 좌경첩\n"
              "[설계도] " + BPURL + "\n"
              "문 폭 600")


def quote(qid, memo, status="contacted", created="2026-12-27T09:15:00+00:00"):
    return {
        "id": qid, "customer_name": CASE_NAME, "customer_phone": CASE_PHONE,
        "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
        "from_region": "신규설치", "from_floor": "", "from_elevator": "",
        "to_region": "테스트시 테스트구", "to_floor": "5", "to_elevator": "없음",
        "status": status, "created_at": created, "updated_at": created,
        "memo": memo, "photos": [],
    }


class Mock:
    """운영 DB 대신 쓰는 모의 Supabase 상태 (모두 메모리)."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.calls = []
        self.blocked = []
        self.quotes = [
            quote(Q_NEW, new_memo()),
            quote(Q_NOTE, NOTE_MEMO, status="new", created="2026-12-27T08:30:00+00:00"),
            quote(Q_LEGACY, LEGACY_MEMO, status="new", created="2026-12-27T08:00:00+00:00"),
            quote(Q_BPURL, BPURL_MEMO, status="new", created="2026-12-27T07:30:00+00:00"),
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
        q["updated_at"] = "2026-12-27T11:30:00+00:00"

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
                data = {"ok": True, "orders": [], "inquiries": []}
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


def qs_of(href):
    return {k: v[0] for k, v in parse_qs(urlparse(href).query).items()}


def open_blueprint(ctx, base, href):
    pg, rec = new_page(ctx)
    pg.goto(base + href, wait_until="load")
    pg.wait_for_function("() => window.__beo && window.__beo.model", timeout=15000)
    pg.wait_for_timeout(500)
    return pg, rec


def model_state(pg):
    return pg.evaluate("""() => {
      const m = window.__beo.model, s = window.__beo.state;
      const sideDoor = k => { const d = m.sides.find(x => x.k === k); const p = d && (d.pieces || []).find(x => x.kind === 'door'); return p ? { w: p.w, at: p.at } : null; };
      return {
        doorSide: m.doorSide, doorAlign: m.doorAlign, usedAlign: m.usedAlign, doorHinge: m.doorHinge,
        doorDrawnLeft: m.doorDrawnLeft, dw: m.dw, W: m.W, D: m.D,
        doors: { front: sideDoor('front'), back: sideDoor('back'), left: sideDoor('left'), right: sideDoor('right') },
        stateSide: s.doorSide, stateAlign: s.doorAlign, stateHinge: s.doorHinge,
      };
    }""")


def chip_states(card, attr):
    return card.evaluate("""(c, attr) => Array.from(c.querySelectorAll('[data-qe-' + attr + ']')).map(b => ({
        v: b.getAttribute('data-qe-' + attr), on: b.classList.contains('on'), pressed: b.getAttribute('aria-pressed'),
        text: (b.textContent || '').trim(), h: Math.round(b.getBoundingClientRect().height),
        sw: b.scrollWidth, cw: b.clientWidth }))""", attr)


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

        # ================= A) admin 390 — ⚡ 빠른 수정 문 위치 칩 =================
        pg.goto(base + "admin.html", wait_until="load")
        pg.wait_for_selector("#bottom-nav:not([hidden])", timeout=9000)
        pg.wait_for_timeout(400)
        pg.click('[data-nav="newbooth"]')
        pg.wait_for_selector(f'article.qsheet[data-cid="{Q_NEW}"]', timeout=9000)
        pg.wait_for_timeout(500)
        card = pg.locator(f'article.qsheet[data-cid="{Q_NEW}"]')
        qe = card.locator("[data-qe-box]")
        check("A1 admin 390 신규설치 카드 렌더 · JS 오류 0", card.count() == 1 and not rec["pageerror"], str(rec["pageerror"][:2]))

        dbox = qe.locator("[data-qe-doorbox]")
        place = pg.evaluate("""(id) => {
            const c = document.querySelector('article.qsheet[data-cid="' + id + '"]');
            const box = c.querySelector('[data-qe-doorbox]');
            const chips = c.querySelector('.qe-chips');
            const foot = c.querySelector('.qe-foot');
            const cells = c.querySelector('.qe-cells');
            return { n: c.querySelectorAll('[data-qe-doorbox]').length,
                     afterChips: (chips.compareDocumentPosition(box) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0,
                     beforeFoot: (box.compareDocumentPosition(foot) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0,
                     beforeCells: (cells.compareDocumentPosition(box) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0 };
        }""", Q_NEW)
        check("A2 문 위치 박스 1개 — 문 폭 칩 바로 아래 · ⚡ 수정 저장 위 (치수 칸 아래)",
              dbox.count() == 1 and place["n"] == 1 and place["afterChips"] and place["beforeFoot"] and place["beforeCells"],
              json.dumps(place, ensure_ascii=False))

        walls, aligns, hinges = chip_states(card, "dwall"), chip_states(card, "dalign"), chip_states(card, "dhinge")
        check("A3 문 위치(벽) 칩 4개 — 정면 · 좌측 · 우측 · 후면",
              [x["text"] for x in walls] == ["정면", "좌측", "우측", "후면"], str([x["text"] for x in walls]))
        check("A4 면 위 정렬 칩 3개 — 좌측 구석 · 가운데 · 우측 구석",
              [x["text"] for x in aligns] == ["좌측 구석", "가운데", "우측 구석"], str([x["text"] for x in aligns]))
        check("A5 경첩 칩 3개 — 좌경첩 · 우경첩 · 무경첩",
              [x["text"] for x in hinges] == ["좌경첩", "우경첩", "무경첩"], str([x["text"] for x in hinges]))
        check("A6 초기 활성 = 메모 [문] 정본 (정면 · 우측 구석 · 우경첩)",
              [x["text"] for x in walls if x["on"]] == ["정면"]
              and [x["text"] for x in aligns if x["on"]] == ["우측 구석"]
              and [x["text"] for x in hinges if x["on"]] == ["우경첩"],
              str(([x["text"] for x in walls if x["on"]], [x["text"] for x in aligns if x["on"]], [x["text"] for x in hinges if x["on"]])))

        href0 = card.locator("[data-bp-link]").get_attribute("href") or ""
        q0 = qs_of(href0)
        check("A7 초기 도면 href — 정본 그대로 ds=front · da=right · hg=right · dw=600",
              q0.get("ds") == "front" and q0.get("da") == "right" and q0.get("hg") == "right" and q0.get("dw") == "600",
              href0[:170])
        check("A8 390 가로 넘침 0", pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
        check("A9 390 문 위치 칩 높이 ≥ 44 · 글자 넘침 0",
              all(x["h"] >= 44 for x in walls + aligns + hinges) and all(x["sw"] <= x["cw"] + 1 for x in walls + aligns + hinges),
              str([(x["text"], x["h"], x["sw"], x["cw"]) for x in walls + aligns + hinges if x["h"] < 44 or x["sw"] > x["cw"] + 1][:4]))

        # ================= B) 벽 `좌측` 원탭 → ⚡ 수정 저장 → 도면 왼쪽 =================
        n0 = len(mock.updates_for(Q_NEW))
        card.locator('[data-qe-dwall="좌측"]').click()
        pg.wait_for_timeout(200)
        walls1, aligns1 = chip_states(card, "dwall"), chip_states(card, "dalign")
        msg1 = qe.locator("[data-qe-msg]").inner_text().strip()
        check("B1 벽 `좌측` 원탭 — 칩 활성 · 다른 벽 기준이던 면 위 정렬 칩은 꺼짐(기본 가운데)",
              [x["text"] for x in walls1 if x["on"]] == ["좌측"] and all(not x["on"] for x in aligns1),
              str(([x["text"] for x in walls1 if x["on"]], [x["text"] for x in aligns1 if x["on"]])))
        check("B2 대기 안내 `문 위치 좌측 · 우경첩 — ⚡ 수정 저장을 누르면 반영` · 아직 저장 요청 0",
              "문 위치 좌측 · 우경첩" in msg1 and "수정 저장" in msg1 and len(mock.updates_for(Q_NEW)) == n0, msg1)

        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(500)
        ups = mock.updates_for(Q_NEW)
        pl = (ups[-1]["payload"].get("p_payload") or {}) if ups else {}
        memo1 = pl.get("memo", "")
        check("B3 ⚡ 수정 저장 1회 → relocation_admin update · memo `[문] 좌측 · 우경첩` · 이전 `우측 구석` 정리",
              len(ups) == n0 + 1 and "[문] 좌측 · 우경첩" in memo1 and "우측 구석" not in memo1,
              memo1.replace("\n", " | ")[:200])
        check("B4 payload 다른 값 무손실 — width 1300 · depth 2000 · height 1750 · total 3200000 · 문 폭 600 유지",
              pl.get("width_mm") == 1300 and pl.get("depth_mm") == 2000 and pl.get("height_mm") == 1750
              and pl.get("total") == 3200000 and "문 폭 600" in memo1 and "실측 1,800/1,818" in memo1,
              json.dumps({k: pl.get(k) for k in ("width_mm", "depth_mm", "height_mm", "total")}, ensure_ascii=False))
        msg2 = qe.locator("[data-qe-msg]").inner_text().strip()
        check("B5 저장 직후 — 안내 `✓ 저장됨 · 문 위치 좌측 · 우경첩` · 토스트 · 칩 초기값 갱신",
              "✓ 저장됨" in msg2 and "문 위치 좌측 · 우경첩" in msg2 and "문 위치 좌측" in pg.locator("#toast").inner_text()
              and pg.evaluate("""(id) => { const b = document.querySelector('article.qsheet[data-cid="' + id + '"] [data-qe-doorbox]');
                   return b.getAttribute('data-dwall-init') + '|' + b.getAttribute('data-dalign-init') + '|' + b.getAttribute('data-dhinge-init'); }""", Q_NEW) == "좌측||우경첩",
              msg2)

        # 박 사장님 메뉴(같은 카드)와 100% 같은 정본 — select · 메모 · 요약 즉시 동기화
        pg.evaluate("""(id) => { const c = document.querySelector('article.qsheet[data-cid="' + id + '"]');
            const d = c.querySelector('details.qs-detail'); if (d) d.open = true;
            const b = c.querySelector('details.boss-box'); if (b) b.open = true; }""", Q_NEW)
        pg.wait_for_timeout(250)
        boss = card.locator("details.boss-box")
        sync = pg.evaluate("""(id) => {
            const c = document.querySelector('article.qsheet[data-cid="' + id + '"] details.boss-box');
            return { wall: c.querySelector('[data-door-k="wall"]').value, hinge: c.querySelector('[data-door-k="hinge"]').value,
                     note: c.querySelector('[data-door-k="note"]').value, sub: c.querySelector('[data-boss-sub]').textContent };
        }""", Q_NEW)
        check("B6 박 사장님 메뉴 정본 공유 — select 벽=좌측 · 경첩=우경첩 · 메모 빈칸 · 요약 `문 좌측 우경첩`",
              sync["wall"] == "좌측" and sync["hinge"] == "우경첩" and sync["note"] == "" and "문 좌측 우경첩" in sync["sub"],
              json.dumps(sync, ensure_ascii=False))

        href1 = card.locator("[data-bp-link]").get_attribute("href") or ""
        q1 = qs_of(href1)
        check("B7 `📐 이 치수로 도면 열기` href — ds=left · da=center · hg=right · dw=600 (저장 즉시 갱신)",
              q1.get("ds") == "left" and q1.get("da") == "center" and q1.get("hg") == "right" and q1.get("dw") == "600",
              href1[:170])

        # 390 대표 스크린샷 — 저장된 문 위치 좌측 · ⚡ 빠른 수정(문 위치 칩 · ⚡ 수정 저장)이 한 화면에
        pg.wait_for_timeout(2400)
        pg.evaluate("""(id) => { const c = document.querySelector('article.qsheet[data-cid="' + id + '"]');
            const q = c.querySelector('[data-qe-box]'); q.scrollIntoView({ block: 'start' }); window.scrollBy(0, -64); }""", Q_NEW)
        pg.wait_for_timeout(300)
        pg.screenshot(path=shot("admin-quick-doorpos-390.png"))

        # blueprint 실제 평면도 — 문이 왼쪽에 그려지는지 눈으로 확인
        pg2, rec2 = open_blueprint(ctx, base, href1)
        st2 = model_state(pg2)
        txt2 = pg2.locator("#sheets").text_content() or ""
        hdr2 = pg2.locator("#simNote").count() and pg2.locator("body").inner_text() or ""
        check("B8 blueprint 모델 — doorSide=left · doorAlign=center · doorHinge=right · dw=600",
              st2["doorSide"] == "left" and st2["doorAlign"] == "center" and st2["doorHinge"] == "right" and st2["dw"] == 600,
              json.dumps({k: st2[k] for k in ("doorSide", "doorAlign", "doorHinge", "dw", "doorDrawnLeft")}, ensure_ascii=False))
        check("B9 A-101 좌측 벽에만 문 개구부(폭 600) — 앞면·뒷면·우측 벽에는 문 없음",
              st2["doors"]["left"] is not None and st2["doors"]["left"]["w"] == 600
              and st2["doors"]["front"] is None and st2["doors"]["back"] is None and st2["doors"]["right"] is None,
              json.dumps(st2["doors"], ensure_ascii=False))
        check("B10 도면 상단 요약 `문 좌측면` · A-101 글자 `문 600`",
              "문 좌측면" in hdr2 and "문 600" in txt2, ("문 좌측면" in hdr2, "문 600" in txt2))
        pressed2 = pg2.evaluate("""() => ({
            side: Array.from(document.querySelectorAll('#doorSide button')).filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.textContent.trim()),
            align: Array.from(document.querySelectorAll('#doorAlign button')).filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.textContent.trim()),
            hinge: Array.from(document.querySelectorAll('#doorHinge button')).filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.textContent.trim()),
        })""")
        check("B11 blueprint 패널 — 설치 면 `좌측` · 문 위치 `가운데` · 문 경첩 `우경첩`",
              pressed2["side"] == ["좌측"] and pressed2["align"] == ["가운데"] and pressed2["hinge"] == ["우경첩"],
              json.dumps(pressed2, ensure_ascii=False))
        pg2.evaluate("window.scrollTo(0, 0)")
        pg2.wait_for_timeout(250)
        pg2.screenshot(path=shot("blueprint-left-390.png"))
        check("B12 blueprint JS 오류 0", not rec2["pageerror"], str(rec2["pageerror"][:2]))
        pg2.close()

        # ================= C) 정면 + 면 위 정렬 `좌측 구석` + 경첩 `좌경첩` =================
        n1 = len(mock.updates_for(Q_NEW))
        card.locator('[data-qe-dwall="정면"]').click()
        pg.wait_for_timeout(150)
        card.locator('[data-qe-dalign="left"]').click()
        pg.wait_for_timeout(150)
        card.locator('[data-qe-dhinge="좌경첩"]').click()
        pg.wait_for_timeout(150)
        msg3 = qe.locator("[data-qe-msg]").inner_text().strip()
        check("C1 벽 정면 + 정렬 좌측 구석 + 경첩 좌경첩 선택 — 안내 `문 위치 정면 · 좌측 구석 · 좌경첩 — ⚡ 수정 저장을 누르면 반영`",
              "문 위치 정면 · 좌측 구석 · 좌경첩" in msg3, msg3)
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(500)
        ups = mock.updates_for(Q_NEW)
        memo2 = (ups[-1]["payload"].get("p_payload") or {}).get("memo", "") if ups else ""
        check("C2 저장 → memo `[문] 정면 · 좌경첩 · 좌측 구석` · update 1회",
              len(ups) == n1 + 1 and "[문] 정면 · 좌경첩 · 좌측 구석" in memo2, memo2.replace("\n", " | ")[-120:])
        href2 = card.locator("[data-bp-link]").get_attribute("href") or ""
        q2 = qs_of(href2)
        check("C3 도면 href — ds=front · da=left · hg=left",
              q2.get("ds") == "front" and q2.get("da") == "left" and q2.get("hg") == "left", href2[:170])
        pg3, rec3 = open_blueprint(ctx, base, href2)
        st3 = model_state(pg3)
        check("C4 blueprint A-101 — 앞면(아래) 왼쪽 구석에 문 (doorAlign=left · doorHinge=left · 앞면 문 at=0)",
              st3["doorSide"] == "front" and st3["doorAlign"] == "left" and st3["doorHinge"] == "left"
              and st3["doors"]["front"] is not None and st3["doors"]["front"]["at"] == 0
              and st3["doors"]["left"] is None and st3["doors"]["right"] is None,
              json.dumps({k: st3[k] for k in ("doorSide", "doorAlign", "doorHinge", "doorDrawnLeft")}, ensure_ascii=False) + " " + json.dumps(st3["doors"], ensure_ascii=False))
        pg3.evaluate("window.scrollTo(0, 0)")
        pg3.wait_for_timeout(250)
        pg3.screenshot(path=shot("blueprint-frontleft-390.png"))
        pg3.close()

        # 경첩 무경첩 → 메모에서 경첩 제거 · 도면 경첩은 정렬(좌측)을 따름
        n2 = len(mock.updates_for(Q_NEW))
        card.locator('[data-qe-dhinge=""]').click()
        pg.wait_for_timeout(150)
        qe.locator("[data-qe-save]").click()
        pg.wait_for_timeout(500)
        ups = mock.updates_for(Q_NEW)
        memo3 = (ups[-1]["payload"].get("p_payload") or {}).get("memo", "") if ups else ""
        href3 = card.locator("[data-bp-link]").get_attribute("href") or ""
        q3 = qs_of(href3)
        sub3 = card.locator("details.boss-box [data-boss-sub]").text_content() or ""
        check("C5 무경첩 → memo `[문] 정면 · 좌측 구석`(경첩 없음) · 요약 `문 정면` · 도면 hg=left(좌측 구석 자동)",
              len(ups) == n2 + 1 and "[문] 정면 · 좌측 구석" in memo3 and "경첩" not in memo3
              and "문 정면" in sub3 and "경첩" not in sub3 and q3.get("hg") == "left" and q3.get("da") == "left",
              memo3.replace("\n", " | ")[-80:] + " / " + json.dumps(q3, ensure_ascii=False))

        # ================= D) 박 사장님 메뉴에서 바꾸기 → ⚡ 칩 · 도면 href 로 반영 =================
        n3 = len(mock.updates_for(Q_NEW))
        boss.locator('[data-door-k="wall"]').select_option("후면")
        pg.wait_for_timeout(450)
        ups = mock.updates_for(Q_NEW)
        memo4 = (ups[-1]["payload"].get("p_payload") or {}).get("memo", "") if ups else ""
        chip4 = pg.evaluate("""(id) => { const c = document.querySelector('article.qsheet[data-cid="' + id + '"]');
            const on = a => Array.from(c.querySelectorAll('[data-qe-' + a + ']')).filter(b => b.classList.contains('on')).map(b => b.getAttribute('data-qe-' + a));
            return { wall: on('dwall'), align: on('dalign'), hinge: on('dhinge') }; }""", Q_NEW)
        q4 = qs_of(card.locator("[data-bp-link]").get_attribute("href") or "")
        check("D1 메뉴 벽 `후면` → memo `[문] 후면`(이전 벽 정렬 낱말 정리) · ⚡ 칩 후면 on · 무경첩 on · 도면 ds=back",
              len(ups) == n3 + 1 and "[문] 후면" in memo4 and "좌측 구석" not in memo4
              and chip4["wall"] == ["후면"] and chip4["align"] == [] and chip4["hinge"] == [""]
              and q4.get("ds") == "back" and q4.get("da") == "center",
              memo4.replace("\n", " | ")[-60:] + " / " + json.dumps(chip4, ensure_ascii=False) + " / " + json.dumps(q4, ensure_ascii=False))
        boss.locator('[data-door-k="hinge"]').select_option("우경첩")
        pg.wait_for_timeout(450)
        # 메모 입력에 위치 낱말 + 폭 메모
        nin = boss.locator('[data-door-k="note"]')
        nin.fill("우측 구석 700")
        nin.dispatch_event("change")
        pg.wait_for_timeout(450)
        ups = mock.updates_for(Q_NEW)
        memo5 = (ups[-1]["payload"].get("p_payload") or {}).get("memo", "") if ups else ""
        chip5 = pg.evaluate("""(id) => { const c = document.querySelector('article.qsheet[data-cid="' + id + '"]');
            const on = a => Array.from(c.querySelectorAll('[data-qe-' + a + ']')).filter(b => b.classList.contains('on')).map(b => b.getAttribute('data-qe-' + a));
            return { wall: on('dwall'), align: on('dalign'), hinge: on('dhinge') }; }""", Q_NEW)
        q5 = qs_of(card.locator("[data-bp-link]").get_attribute("href") or "")
        check("D2 메뉴 경첩 `우경첩` · 메모 `우측 구석 700` → memo `[문] 후면 · 우경첩 · 우측 구석 700` · ⚡ 칩 정렬 우측 구석 on · 도면 da=right·hg=right",
              "[문] 후면 · 우경첩 · 우측 구석 700" in memo5 and chip5["align"] == ["right"] and chip5["hinge"] == ["우경첩"]
              and q5.get("ds") == "back" and q5.get("da") == "right" and q5.get("hg") == "right",
              memo5.replace("\n", " | ")[-60:] + " / " + json.dumps(chip5, ensure_ascii=False) + " / " + json.dumps(q5, ensure_ascii=False))

        # ================= E) Q_NOTE — 위치 낱말만 바꾸고 폭 메모 700 보존 =================
        cardN = pg.locator(f'article.qsheet[data-cid="{Q_NOTE}"]')
        qeN = cardN.locator("[data-qe-box]")
        deskN = pg.evaluate("""(id) => { const c = document.querySelector('article.qsheet[data-cid="' + id + '"]');
            const on = a => Array.from(c.querySelectorAll('[data-qe-' + a + ']')).filter(b => b.classList.contains('on')).map(b => b.getAttribute('data-qe-' + a));
            return { wall: on('dwall'), align: on('dalign'), hinge: on('dhinge') }; }""", Q_NOTE)
        check("E1 Q_NOTE 초기 — `[문] 정면 · 우경첩 · 우측 구석 700` → 정면 · 우측 구석 · 우경첩 활성",
              deskN["wall"] == ["정면"] and deskN["align"] == ["right"] and deskN["hinge"] == ["우경첩"],
              json.dumps(deskN, ensure_ascii=False))
        nN0 = len(mock.updates_for(Q_NOTE))
        cardN.locator('[data-qe-dalign="left"]').click()
        pg.wait_for_timeout(150)
        qeN.locator("[data-qe-save]").click()
        pg.wait_for_timeout(500)
        upsN = mock.updates_for(Q_NOTE)
        memoN = (upsN[-1]["payload"].get("p_payload") or {}).get("memo", "") if upsN else ""
        qN = qs_of(cardN.locator("[data-bp-link]").get_attribute("href") or "")
        check("E2 정렬 `좌측 구석` 칩 → memo `[문] 정면 · 우경첩 · 좌측 구석 700` (폭 메모 700 보존) · 도면 da=left",
              len(upsN) == nN0 + 1 and "[문] 정면 · 우경첩 · 좌측 구석 700" in memoN and qN.get("da") == "left" and qN.get("ds") == "front",
              memoN.replace("\n", " | ")[-80:] + " / " + json.dumps(qN, ensure_ascii=False))
        # 같은 칩 다시 눌러 해제 → 위치 낱말 지움 (700 유지) · da=center
        cardN.locator('[data-qe-dalign="left"]').click()
        pg.wait_for_timeout(150)
        qeN.locator("[data-qe-save]").click()
        pg.wait_for_timeout(500)
        upsN = mock.updates_for(Q_NOTE)
        memoN2 = (upsN[-1]["payload"].get("p_payload") or {}).get("memo", "") if upsN else ""
        qN2 = qs_of(cardN.locator("[data-bp-link]").get_attribute("href") or "")
        check("E3 정렬 칩 다시 눌러 해제 → memo `[문] 정면 · 우경첩 · 700` · 도면 da=center",
              "[문] 정면 · 우경첩 · 700" in memoN2 and qN2.get("da") == "center" and qN2.get("ds") == "front",
              memoN2.replace("\n", " | ")[-80:] + " / " + json.dumps(qN2, ensure_ascii=False))

        # ================= F) 예전 접수 줄 [문] 우경첩 (기본) =================
        cardL = pg.locator(f'article.qsheet[data-cid="{Q_LEGACY}"]')
        leg = pg.evaluate("""(id) => { const c = document.querySelector('article.qsheet[data-cid="' + id + '"]');
            const on = a => Array.from(c.querySelectorAll('[data-qe-' + a + ']')).filter(b => b.classList.contains('on')).map(b => b.getAttribute('data-qe-' + a));
            return { wall: on('dwall'), align: on('dalign'), hinge: on('dhinge'), sub: c.querySelector('[data-boss-sub]').textContent }; }""", Q_LEGACY)
        qL = qs_of(cardL.locator("[data-bp-link]").get_attribute("href") or "")
        check("F1 `[문] 우경첩 (기본)` — 벽 미정 · 경첩 우경첩으로 읽음 (벽 칸에 경첩이 들어가지 않음)",
              leg["wall"] == [] and leg["hinge"] == ["우경첩"] and "우경첩 (기본)" not in leg["sub"]
              and qL.get("ds") == "front" and qL.get("da") == "right" and qL.get("hg") == "right" and qL.get("dw") == "600",
              json.dumps(leg, ensure_ascii=False) + " / " + json.dumps(qL, ensure_ascii=False))
        cardL.locator('[data-qe-dwall="좌측"]').click()
        pg.wait_for_timeout(150)
        cardL.locator("[data-qe-save]").click()
        pg.wait_for_timeout(500)
        upsL = mock.updates_for(Q_LEGACY)
        memoL = (upsL[-1]["payload"].get("p_payload") or {}).get("memo", "") if upsL else ""
        qL2 = qs_of(cardL.locator("[data-bp-link]").get_attribute("href") or "")
        check("F2 벽 미정 → `좌측` 선택 저장 → memo `[문] 좌측 · 우경첩` · 도면 ds=left · da=center · hg=right",
              "[문] 좌측 · 우경첩" in memoL and qL2.get("ds") == "left" and qL2.get("da") == "center" and qL2.get("hg") == "right",
              memoL.replace("\n", " | ")[-70:] + " / " + json.dumps(qL2, ensure_ascii=False))

        # ================= G) [설계도] 저장 링크도 정본 문 위치로 갈아 끼운다 =================
        cardB = pg.locator(f'article.qsheet[data-cid="{Q_BPURL}"]')
        hrefB = cardB.locator("[data-bp-link]").get_attribute("href") or ""
        qb = qs_of(hrefB)
        check("G1 [설계도] 옛 링크(ds=front&da=right) 대신 정본 [문] 좌측 · 좌경첩 → ds=left · da=center · hg=left · 카드 문 폭 dw=600 · 견적 파라미터 유지",
              qb.get("ds") == "left" and qb.get("da") == "center" and qb.get("hg") == "left"
              and qb.get("w") == "1300" and qb.get("d") == "2000" and qb.get("h") == "1750"
              and qb.get("gr") == "single" and qb.get("dw") == "600" and qb.get("bb") == "연베이지" and qb.get("from") == "admin",
              hrefB[:220])
        pg5, rec5 = open_blueprint(ctx, base, hrefB)
        st5 = model_state(pg5)
        check("G2 [설계도] 링크 도면 — 문 좌측 벽 가운데 · 좌경첩",
              st5["doorSide"] == "left" and st5["doorAlign"] == "center" and st5["doorHinge"] == "left"
              and st5["doors"]["left"] is not None and st5["doors"]["front"] is None,
              json.dumps({k: st5[k] for k in ("doorSide", "doorAlign", "doorHinge")}, ensure_ascii=False))
        pg5.close()

        # ================= H) 360 레이아웃 =================
        ctx2 = new_ctx(browser, mock, 360, 800)
        pg6, rec6 = new_page(ctx2)
        pg6.goto(base + "admin.html", wait_until="load")
        pg6.wait_for_selector("#bottom-nav:not([hidden])", timeout=9000)
        pg6.wait_for_timeout(400)
        pg6.click('[data-nav="newbooth"]')
        pg6.wait_for_selector(f'article.qsheet[data-cid="{Q_LEGACY}"]', timeout=9000)
        pg6.wait_for_timeout(500)
        c6 = pg6.locator(f'article.qsheet[data-cid="{Q_LEGACY}"]')
        h6 = c6.evaluate("""(c) => {
            const box = c.querySelector('[data-qe-doorbox]');
            const chips = Array.from(box.querySelectorAll('.qe-chip')).map(b => ({ t: b.textContent.trim(), h: Math.round(b.getBoundingClientRect().height), sw: b.scrollWidth, cw: b.clientWidth }));
            const rows = Array.from(box.querySelectorAll('.qe-drow')).map(r => ({ sw: r.scrollWidth, cw: r.clientWidth }));
            const r = box.getBoundingClientRect();
            return { chips, rows, boxW: Math.round(r.width), docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth };
        }""")
        check("H1 360 — 문 위치 칩 10개 높이 ≥44 · 글자 넘침 0 · 줄 넘침 0",
              len(h6["chips"]) == 10 and all(x["h"] >= 44 and x["sw"] <= x["cw"] + 1 for x in h6["chips"])
              and all(r["sw"] <= r["cw"] + 1 for r in h6["rows"]),
              json.dumps([x for x in h6["chips"] if x["h"] < 44 or x["sw"] > x["cw"] + 1][:3], ensure_ascii=False))
        check("H2 360 가로 넘침 0", h6["docOverflow"] == 0, str(h6["docOverflow"]))
        pg6.evaluate("""(id) => { const c = document.querySelector('article.qsheet[data-cid="' + id + '"]');
            const b = c.querySelector('[data-qe-doorbox]'); b.scrollIntoView({ block: 'start' }); window.scrollBy(0, -110); }""", Q_LEGACY)
        pg6.wait_for_timeout(300)
        pg6.screenshot(path=shot("admin-quick-doorpos-360.png"))
        ctx2.close()

        check("Z1 admin 390 JS 예외 0 · 콘솔 오류 0 · 외부 차단 요청 0",
              not rec["pageerror"] and not rec["console"] and not mock.blocked and not rec["dialogs"],
              f"pageerror={rec['pageerror'][:2]} console={rec['console'][:2]} blocked={mock.blocked[:2]} dialogs={rec['dialogs'][:2]}")
        check("Z2 모의 저장 호출 — relocation_admin update 모두 내 테스트 고객 id · p_key test-admin-key",
              all(c["payload"].get("p_key") == "test-admin-key" for c in mock.updates()) and len(mock.updates()) >= 7,
              str(len(mock.updates())))

        browser.close()

    print("\n==== RESULT ====")
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    for f in FAIL:
        print("  FAIL:", f)
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())

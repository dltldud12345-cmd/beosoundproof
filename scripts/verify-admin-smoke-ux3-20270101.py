#!/usr/bin/env python3
"""🧩 admin PR #574 UX 감점 3건(A안) — 로컬 Playwright 검증 (2027-01-01)

    python3 scripts/verify-admin-smoke-ux3-20270101.py --out /workspace/deliverables/2027-01-01-admin-smoke-ux3

· 로컬 정적 서버 + Playwright(Chromium). Supabase RPC 는 route 에서 모의 응답(실DB 쓰기 0 · 차단 기록).
· baseline 은 `38822a4:admin.html`(PR #574 = 이 PR 의 부모 커밋)을 /admin-base.html 로 함께 서빙해
  같은 fixture 로 "패치 전 / 패치 후" 를 나란히 실측·캡처한다.
· 고객명·연락처는 가명만 쓴다.

검증 항목 (360×740 · 390×844 · 1440×900)
  U1  오늘 일정 todayN = 설치 완료 포함 오늘 전체 — 요약 타일 `2 오늘 일정` + `완료 1건 포함` 캡션,
      달력 날짜 헤더 `2건` · 오늘 현장 헤더 `2건` 과 3곳 일치. 접힘 안내에 정의 1줄.
      완료가 없는 날은 캡션 미출력(타일 기존과 동일).
  U2  일정 행 지도 버튼 `.sabtn.map` — `🗺️ 지도` 라벨, 전 뷰포트 44×44px+, href == 오늘 현장 `.td-addr-btn` href,
      같은 그린 그라데이션 · 데스크톱 hover 에서도 색 유지(:not(.map) 제외).
  U3  복구 성공 → `tdRevealRestored` — 카드 `td-restored` 링, 상단바 실측+12px 기준 `scrollIntoView`,
      카드 헤더가 첫 화면 안, 포커스 이동, 2.6초 뒤 링 제거, reduced-motion 즉시 이동.
      카드가 없는 id 는 조용히 반환(예외 0).
  U4  PR #574 회귀 0 — stageOf/resolveSaveStage 단조 가드 · buildQuotePatch · 숨김 배너 문구 · 복구 payload.
  U5  전역 — 가로 넘침 0 · 콘솔 error/pageerror 0 · 비-RPC Supabase·쓰기 요청 차단 0.
"""
import argparse
import copy
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo

_SYS = "/workspace/.libs/usr/lib/x86_64-linux-gnu"
if pathlib.Path(_SYS).is_dir():
    os.environ["LD_LIBRARY_PATH"] = _SYS + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
KST = ZoneInfo("Asia/Seoul")
TODAY = datetime.datetime.now(KST).strftime("%Y-%m-%d")
DAY_DOT = TODAY.replace("-", ".")
BASE_COMMIT = "38822a4"   # PR #574 머지 커밋 (이 PR 의 부모)
MARK = "})();\n</script>"
ADMIN = (ROOT / "admin.html").read_text(encoding="utf-8")
BASE = subprocess.run(["git", "-C", str(ROOT), "show", BASE_COMMIT + ":admin.html"],
                      capture_output=True, text=True, check=True).stdout
assert ADMIN.count(MARK) == 1 and BASE.count(MARK) == 1

HOOK = ("{state: state, stageOf: stageOf, serverStageOf: serverStageOf, resolveSaveStage: resolveSaveStage, "
        "buildQuotePatch: buildQuotePatch, renderTodayTab: renderTodayTab, renderScheduleTab: renderScheduleTab, "
        "tdRevealRestored: tdRevealRestored, schedItems: schedItems, tdTodayModels: tdTodayModels}")
P_NEW = ADMIN.replace(MARK, "\nwindow.__T = " + HOOK + ";\n" + MARK)

# ---------------- fixtures (가명만) ----------------
Q_FIXED = "1f472d73-aaaa-4aaa-8aaa-000000000001"     # 박예약 — [진행]예약확정 · 오늘 09:00 · 기기 캐시 talk(at 최신)
Q_DONE = "1f472d73-aaaa-4aaa-8aaa-000000000002"      # 김완료 — [진행]설치 완료 · 오늘 08:00
Q_HIDDEN = "1f472d73-aaaa-4aaa-8aaa-000000000003"    # 정상담 — [진행]상담중 · 오늘 10:00 (숨김 → 복구 대상)


def memo(*lines):
    return "\n".join(lines)


def quote(qid, name, phone, memo_txt, status, updated, brand="베오방음", booth="슈퍼싱글"):
    return {"id": qid, "customer_name": name, "customer_phone": phone, "brand": brand, "booth_type": booth,
            "width_mm": 1500, "depth_mm": 1800, "height_mm": 2200,
            "from_region": "서울 강서구 ○○로 10", "from_floor": "2층", "from_elevator": "없음",
            "to_region": "서울 강서구 ○○로 10", "to_floor": "2층", "to_elevator": "없음",
            "memo": memo_txt, "status": status, "desired_date": None,
            "created_at": "2026-12-30T01:00:00Z", "updated_at": updated}


Q_FIXED_ROW = quote(Q_FIXED, "박예약", "010-1111-2222", memo(
    "[금액] 공급가액 1,000,000 / 부가세 100,000 / 합계 1,100,000 / 계약금 300,000",
    "[진행]예약확정", "[설치일]" + TODAY + " 09:00", "[결제·증빙] 카드결제"), "contacted", TODAY + "T00:30:00Z")
Q_DONE_ROW = quote(Q_DONE, "김완료", "010-2222-3333", memo(
    "[금액] 공급가액 2,000,000 / 부가세 200,000 / 합계 2,200,000",
    "[진행]설치 완료", "[설치일]" + TODAY + " 08:00", "[결제·증빙] 계좌입금"), "done", TODAY + "T00:20:00Z")
Q_HIDDEN_ROW = quote(Q_HIDDEN, "정상담", "010-3333-4444", memo(
    "[금액] 공급가액 818,182 / 부가세 81,818 / 합계 900,000 / 계약금 450,000",
    "[진행]상담중", "[설치일]" + TODAY + " 10:00", "[결제·증빙] 카드결제"), "contacted", TODAY + "T00:40:00Z")

PIPE_MAIN = {
    Q_FIXED: {"stage": "talk", "at": TODAY + "T01:00:00.000Z"},
    Q_DONE: {"stage": "talk", "at": TODAY + "T01:00:00.000Z"},
}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, *a):
        pass

    def _send(self, body):
        b = body.encode("utf-8")
        self.send_response(200)
        self.send_header("content-type", "text/html; charset=utf-8")
        self.send_header("content-length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/admin.html":
            return self._send(P_NEW)
        if p == "/admin-base.html":
            return self._send(BASE)
        return super().do_GET()


def make_router(store):
    def router(route):
        req = route.request
        url = req.url
        method = req.method
        if "/rest/v1/rpc/" in url:
            name = url.rstrip("/").split("/")[-1].split("?")[0]
            try:
                body = json.loads(req.post_data or "{}")
            except Exception:
                body = {}
            action = body.get("p_action") or ""
            store["calls"].append([name, action])
            out = {"ok": True}
            if name == "relocation_admin":
                if action == "update":
                    store["updates"].append(body.get("p_payload") or {})
                elif action == "status":
                    store["statuses"].append(body.get("p_payload") or {})
                else:
                    out = {"ok": True, "quotes": store["quotes"]}
            elif name == "market_admin":
                out = {"ok": True, "listings": [], "inquiries": []}
            elif name == "market_admin_v2":
                out = {"ok": True, "listings": []}
            elif name == "market_chat_admin_rooms":
                out = {"ok": True, "rooms": []}
            elif name == "care_admin":
                out = {"ok": True, "orders": [], "inquiries": []}
            elif name == "quote_admin":
                out = {"ok": True}
            elif name == "price_admin":
                out = {"ok": False}
            else:
                out = {"ok": False}
            route.fulfill(status=200, content_type="application/json", body=json.dumps(out))
            return
        if "supabase.co" in url or "/rest/v1/" in url or "/functions/v1/" in url:
            store["blocked"].append({"method": method, "url": url, "why": "non-rpc supabase blocked"})
            route.fulfill(status=200, content_type="application/json", body="{}")
            return
        if method in ("POST", "PUT", "PATCH", "DELETE"):
            store["blocked"].append({"method": method, "url": url, "why": "write method blocked"})
            route.fulfill(status=200, content_type="application/json", body="{}")
            return
        route.continue_()
    return router


SEED_JS = r"""
localStorage.setItem('beo_relocation_admin_key', 'test-key');
localStorage.setItem('beo-pipeline-v1', JSON.stringify(__PIPE__));
"""


def cards_info(pg):
    return pg.evaluate(r"""() => Array.from(document.querySelectorAll('.td-card')).map(c => ({
        id: c.getAttribute('data-td-card'),
        name: ((c.querySelector('.td-name') || {}).textContent || '').trim(),
        when: ((c.querySelector('.td-when') || {}).textContent || '').trim(),
        stage: ((c.querySelector('.td-tag.stage') || {}).textContent || '').trim(),
        addrs: Array.from(c.querySelectorAll('a.td-addr-btn')).map(a => ({
            href: a.getAttribute('href'), h: Math.round(a.getBoundingClientRect().height),
            w: Math.round(a.getBoundingClientRect().width), label: a.getAttribute('aria-label') || '' }))
    }))""")


def today_head(pg):
    return pg.evaluate(r"""() => ({
        date: ((document.querySelector('.td-date') || {}).textContent || '').trim(),
        sub: ((document.querySelector('.td-sub') || {}).textContent || '').trim()
    })""")


def overflow(pg):
    return pg.evaluate(r"""() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth,
        bad: Array.from(document.querySelectorAll('body *')).filter(e => {
          const r = e.getBoundingClientRect(); const st = getComputedStyle(e);
          if (st.display === 'none' || st.visibility === 'hidden' || r.width === 0 || r.height === 0) return false;
          if (e.closest('[hidden]')) return false;
          return r.right > window.innerWidth + 1 || r.left < -1;
        }).slice(0, 5).map(e => (e.className || e.tagName) + ':' + Math.round(e.getBoundingClientRect().right)) })""")


def sched_info(pg):
    return pg.evaluate(r"""() => ({
        nav: (window.__T && window.__T.state) ? window.__T.state.nav : null,
        tiles: Array.from(document.querySelectorAll('.sched-sum .ss')).map(x => {
          const em = x.querySelector('em');
          const b = x.querySelector('b'), sp = x.querySelector('span');
          return { b: ((b || {}).textContent || '').trim(), span: ((sp || {}).textContent || '').trim(),
            em: ((em || {}).textContent || '').trim(),
            h: Math.round(x.getBoundingClientRect().height), w: Math.round(x.getBoundingClientRect().width),
            sw: x.scrollWidth, cw: x.clientWidth,
            emSw: em ? em.scrollWidth : 0, emCw: em ? em.clientWidth : 0,
            emH: em ? Math.round(em.getBoundingClientRect().height) : 0 };
        }),
        dayHeads: Array.from(document.querySelectorAll('.sched-day')).map(x => x.innerText.replace(/\s+/g, ' ').trim()),
        maps: Array.from(document.querySelectorAll('a.sabtn.map')).map(a => {
          const r = a.getBoundingClientRect(); const st = getComputedStyle(a);
          return { text: (a.innerText || '').trim(), aria: a.getAttribute('aria-label') || '',
            title: a.getAttribute('title') || '', href: a.getAttribute('href') || '',
            h: Math.round(r.height), w: Math.round(r.width),
            bgImage: st.backgroundImage, color: st.color, radius: st.borderRadius,
            fs: st.fontSize, fw: st.fontWeight };
        }),
        oldMapIcons: Array.from(document.querySelectorAll('a.sabtn[aria-label="지도"]:not(.map)')).length,
        foldOpen: !!(document.querySelector('.sched-note-fold') || {}).open,
        foldText: ((document.querySelector('.sched-note-fold .sched-note') || {}).textContent || '')
    })""")


def restore_state(pg, qid):
    return pg.evaluate(r"""(qid) => {
        const card = Array.from(document.querySelectorAll('[data-td-card]')).find(c => c.getAttribute('data-td-card') === qid);
        const tb = document.querySelector('.topbar');
        const tbr = tb ? tb.getBoundingClientRect() : null;
        if (!card) return { exists: false, tbH: tbr ? tbr.height : null, tbBottom: tbr ? tbr.bottom : null };
        const r = card.getBoundingClientRect();
        const cs = getComputedStyle(card);
        return { exists: true, cls: card.className, hasRing: card.classList.contains('td-restored'),
          top: r.top, bottom: r.bottom, height: r.height, left: r.left, right: r.right,
          innerH: window.innerHeight, innerW: window.innerWidth, scrollY: window.scrollY,
          tbH: tbr ? tbr.height : null, tbBottom: tbr ? tbr.bottom : null,
          active: document.activeElement === card, activeTag: document.activeElement ? (document.activeElement.tagName + '.' + document.activeElement.className) : null,
          marginTop: card.style.scrollMarginTop, compMarginTop: cs.scrollMarginTop,
          tabindex: card.getAttribute('tabindex'),
          boxShadow: cs.boxShadow, borderColor: cs.borderTopColor };
    }""", qid)


def banner_text(pg):
    return pg.evaluate(r"""() => {
        const b = document.querySelector('[data-td-hidebar]');
        return b ? b.innerText.replace(/\s+/g, ' ').trim() : '';
    }""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/deliverables/2027-01-01-admin-smoke-ux3")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    caps = out / "captures"
    caps.mkdir(parents=True, exist_ok=True)

    ok = 0
    fails = []

    def check(cond, label, extra=""):
        nonlocal ok
        if cond:
            ok += 1
            print("  PASS  " + label)
        else:
            msg = label + ((" — " + str(extra)[:500]) if extra != "" else "")
            fails.append(msg)
            print("  FAIL  " + msg)
        return bool(cond)

    report = {"today": TODAY, "base_commit": BASE_COMMIT,
              "admin_sha256": __import__("hashlib").sha256(ADMIN.encode("utf-8")).hexdigest()}
    all_errs = []

    # ---------- U0 정적 ----------
    print("\n== U0. 정적 확인 ==")
    for needle, label in (
        ("function tdRevealRestored(", "U0-1 tdRevealRestored helper 존재"),
        ("tdRevealRestored(hid)", "U0-2 복구 핸들러가 helper 호출"),
        (".sabtn.map{", "U0-3 .sabtn.map CSS 존재"),
        (".sabtn:not(.share):not(.done):not(.map):active,", "U0-4 active 선택자 :not(.map)"),
        (".sabtn:not(.share):not(.done):not(.undo):not(.map):hover", "U0-5 hover 선택자 :not(.map)"),
        (".td-card.td-restored{", "U0-6 .td-card.td-restored CSS 존재"),
        (".sched-sum .ss em{", "U0-7 .sched-sum .ss em CSS 존재"),
        ("완료 ' + todayDoneN + '건 포함", "U0-8 완료 N건 포함 캡션 코드"),
        ("오늘 날짜의 전체 일정(설치 완료 포함) 수", "U0-9 접힘 안내 정의 1줄"),
        ('class="sabtn map"', "U0-10 일정 행 지도 링크 class sabtn map"),
    ):
        check(needle in ADMIN, label, needle)
    check(len(re.findall(r"<script[^>]*>", ADMIN)) == ADMIN.count("</script>"),
          "U0-11 <script> 태그 짝 일치")

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % port

    def open_page(br, w, h, quotes, pipe, path="/admin.html", mobile=True, reduced=False):
        store = {"quotes": copy.deepcopy(quotes), "calls": [], "updates": [], "statuses": [], "blocked": []}
        errs = []
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2,
                             is_mobile=mobile and w < 700, has_touch=mobile and w < 700,
                             timezone_id="Asia/Seoul", locale="ko-KR",
                             reduced_motion="reduce" if reduced else "no-preference")
        pg = ctx.new_page()
        pg.route("**/*", make_router(store))
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if (m.type == "error" and "Failed to load resource" not in m.text) else None)
        pg.add_init_script(SEED_JS.replace("__PIPE__", json.dumps(pipe)))
        pg.goto(base + path, wait_until="domcontentloaded")
        pg.wait_for_selector(".td-wrap, .td-head, .sched-sum", timeout=15000)
        pg.wait_for_timeout(1000)
        try:
            pg.evaluate("() => document.fonts.ready.then(() => true)")
        except Exception:
            pass
        return ctx, pg, store, errs

    VIEWS = [(360, 740, "360x740"), (390, 844, "390x844"), (1440, 900, "1440x900")]
    report["views"] = {}
    report["before"] = {}

    with sync_playwright() as p:
        br = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])

        # =====================================================================
        # U1 ~ U4 — 패치 후 (360 · 390 · 1440)
        # =====================================================================
        for (w, h, tag) in VIEWS:
            print("\n== [%s] 패치 후 — U1 요약 · U2 지도 · U3 복구 · U4 회귀 ==" % tag)
            ctx, pg, store, errs = open_page(br, w, h, [Q_FIXED_ROW, Q_DONE_ROW, Q_HIDDEN_ROW], PIPE_MAIN)
            now = {}

            # --- 오늘 현장 탭
            head = today_head(pg)
            check("오늘 현장 2건" in head["sub"], "[%s] U1-1 오늘 현장 헤더 `오늘 현장 2건`" % tag, head)
            cards = cards_info(pg)
            by = {c["id"]: c for c in cards}
            today_maps = {cid: c["addrs"][0] for cid, c in by.items() if c["addrs"]}
            check(set(today_maps) == {Q_FIXED, Q_DONE} and all(m["h"] >= 44 for m in today_maps.values()),
                  "[%s] U2-1 오늘 현장 지도 버튼(48px·2건) 유지" % tag, today_maps)
            pg.screenshot(path=str(caps / ("%s-01-today.png" % tag)), full_page=False)

            # --- #574 단조 가드 회귀
            guard = pg.evaluate(r"""() => {
                const q = n => window.__T.state.quotes.find(x => x.customer_name === n);
                const fx = q('박예약'), dn = q('김완료'), hd = q('정상담');
                return { stageFixed: window.__T.stageOf(fx), stageDone: window.__T.stageOf(dn), stageHidden: window.__T.stageOf(hd),
                  resFixedTalk: window.__T.resolveSaveStage(fx, 'talk'), resFixedNew: window.__T.resolveSaveStage(fx, 'new'),
                  resDoneTalk: window.__T.resolveSaveStage(dn, 'talk'),
                  resFixedTalkExplicit: window.__T.resolveSaveStage(fx, 'talk', {explicitStage: true}),
                  patchFixedMemo: window.__T.buildQuotePatch(fx, 'talk').memo,
                  patchFixedStatus: window.__T.buildQuotePatch(fx, 'talk').status,
                  patchDoneMemo: window.__T.buildQuotePatch(dn, 'talk').memo,
                  patchDoneStatus: window.__T.buildQuotePatch(dn, 'talk').status };
            }""")
            check(guard["stageFixed"] == "reserved" and guard["stageDone"] == "done" and guard["stageHidden"] == "talk",
                  "[%s] U4-1 stageOf — 기기 캐시 talk(at 최신)보다 서버 단계 우선(예약확정·설치 완료 유지)" % tag,
                  [guard["stageFixed"], guard["stageDone"], guard["stageHidden"]])
            check(guard["resFixedTalk"] == "reserved" and guard["resFixedNew"] == "reserved" and guard["resDoneTalk"] == "done"
                  and guard["resFixedTalkExplicit"] == "talk",
                  "[%s] U4-2 resolveSaveStage — 비명시 강등 차단 · 명시적 변경만 허용" % tag,
                  [guard["resFixedTalk"], guard["resFixedNew"], guard["resDoneTalk"], guard["resFixedTalkExplicit"]])
            check("[진행]예약확정" in guard["patchFixedMemo"] and "[진행]상담중" not in guard["patchFixedMemo"]
                  and guard["patchFixedStatus"] == "contacted",
                  "[%s] U4-3 buildQuotePatch(박예약, talk) — memo [진행]예약확정 · status contacted" % tag,
                  guard["patchFixedMemo"][:120])
            check("[진행]설치 완료" in guard["patchDoneMemo"] and guard["patchDoneStatus"] == "done",
                  "[%s] U4-4 buildQuotePatch(김완료, talk) — memo [진행]설치 완료 · status done" % tag,
                  guard["patchDoneMemo"][:120])
            btxt = banner_text(pg)
            check("오늘 날짜인데 [상담중]으로 숨겨진 현장 1건" in btxt and "바로 보기" in btxt,
                  "[%s] U4-5 숨김 배너 문구 유지 — 오늘 날짜인데 [상담중]으로 숨겨진 현장 1건 · 바로 보기" % tag, btxt)

            # --- 일정 탭
            pg.locator('.bnav-btn[data-nav="sched"]').click()
            pg.wait_for_selector(".sched-sum", timeout=15000)
            pg.wait_for_timeout(500)
            s = sched_info(pg)
            t = s["tiles"]
            check(len(t) == 3, "[%s] U1-2 요약 타일 3개" % tag, len(t))
            if len(t) == 3:
                check(t[0]["b"] == "2" and t[0]["span"] == "오늘 일정" and t[0]["em"] == "완료 1건 포함",
                      "[%s] U1-3 오늘 일정 타일 = `2 오늘 일정` + `완료 1건 포함`" % tag, t[0])
                check(t[1]["b"] == "1" and t[1]["span"] == "남은 일정", "[%s] U1-4 남은 일정 타일 = `1` 유지" % tag, t[1])
                check(t[2]["b"] == "0" and t[2]["span"] == "일정 미정", "[%s] U1-5 일정 미정 타일 = `0` 유지" % tag, t[2])
            check(any(DAY_DOT in x and "2건" in x for x in s["dayHeads"]),
                  "[%s] U1-6 달력 날짜 헤더 `%s 2건`" % (tag, DAY_DOT), s["dayHeads"][:4])
            pg.evaluate("() => window.scrollTo(0, 0)")
            pg.wait_for_timeout(120)
            pg.screenshot(path=str(caps / ("%s-02-sched.png" % tag)), full_page=False)
            try:
                pg.locator(".sched-sum").screenshot(path=str(caps / ("%s-02b-summary.png" % tag)))
            except Exception:
                pass
            # 접힘 안내 정의 1줄
            pg.locator(".sched-note-fold > summary").click()
            pg.wait_for_timeout(250)
            s2 = sched_info(pg)
            check(s2["foldOpen"] and "오늘 일정은 오늘 날짜의 전체 일정(설치 완료 포함) 수" in s2["foldText"]
                  and "남은 일정은 설치 완료를 뺀 전체 일정 수" in s2["foldText"],
                  "[%s] U1-7 접힘 안내에 정의 1줄(오늘 일정=설치 완료 포함 / 남은 일정=제외)" % tag,
                  s2["foldText"][-160:])
            pg.locator(".sched-note-fold > summary").click()
            pg.wait_for_timeout(200)
            # 지도 버튼
            maps = s2["maps"]
            check(len(maps) == 2 and s2["oldMapIcons"] == 0,
                  "[%s] U2-2 일정 행 지도 버튼 2개 모두 `.sabtn.map`(아이콘만 버튼 0)" % tag, s2["maps"])
            check(all(m["h"] >= 44 and m["w"] >= 44 for m in maps),
                  "[%s] U2-3 지도 버튼 44×44px+ (실측 %s)" % (tag, [(m["w"], m["h"]) for m in maps]), maps)
            check(all("지도" in m["text"] and m["aria"] == "지도" for m in maps),
                  "[%s] U2-4 지도 버튼 라벨 `🗺️ 지도` · aria-label 지도 일치" % tag, [m["text"] for m in maps])
            check(all("linear-gradient" in m["bgImage"] for m in maps),
                  "[%s] U2-5 지도 버튼 같은 그린 그라데이션" % tag, [m["bgImage"][:60] for m in maps])
            check(all(m["color"] == "rgb(255, 255, 255)" for m in maps),
                  "[%s] U2-6 지도 버튼 흰 글씨" % tag, [m["color"] for m in maps])
            href_today = set(m["href"] for m in today_maps.values())
            href_sched = set(m["href"] for m in maps)
            check(href_sched == href_today, "[%s] U2-7 지도 href 일정 행 == 오늘 현장 (2건 동일)" % tag,
                  {"today": list(href_today), "sched": list(href_sched)})
            if w == 1440:
                pg.locator("a.sabtn.map").first.hover()
                pg.wait_for_timeout(250)
                hv = pg.evaluate(r"""() => { const a = document.querySelector('a.sabtn.map'); const st = getComputedStyle(a);
                    return { bgImage: st.backgroundImage, color: st.color, borderColor: st.borderTopColor }; }""")
                check("linear-gradient" in hv["bgImage"] and hv["color"] == "rgb(255, 255, 255)",
                      "[%s] U2-8 데스크톱 hover 에서도 그린 그라데이션·흰 글씨 유지(:not(.map))" % tag, hv)
                now["map_hover"] = hv
            if len(t) == 3:
                min_tile = min(x["w"] for x in t)
                cap_fit = all(x["sw"] <= x["cw"] + 1 for x in t) and t[0]["emSw"] <= t[0]["emCw"] + 1
                check(cap_fit, "[%s] U1-8 타일·캡션 텍스트 가로 넘침 0 (타일 최소폭 %dpx · 캡션 %s/%s)" % (
                    tag, min_tile, t[0]["emSw"], t[0]["emCw"]), t[0])
            ov = overflow(pg)
            check(ov["sw"] == ov["iw"] and not ov["bad"], "[%s] U5-1 일정 탭 가로 넘침 0" % tag, ov)
            try:
                pg.locator("a.sabtn.map").first.screenshot(path=str(caps / ("%s-02c-mapbtn.png" % tag)))
                pg.screenshot(path=str(caps / ("%s-02d-sched-full.png" % tag)), full_page=True)
            except Exception:
                pass
            now["sched"] = {"tiles": t, "dayHeads": s["dayHeads"][:4],
                            "maps": [{k: m[k] for k in ("text", "aria", "href", "w", "h", "color", "fs", "fw", "radius")} for m in maps],
                            "fold_tail": s2["foldText"][-90:]}

            # --- 오늘 현장 복귀 → 배너 → 복구
            pg.locator('.bnav-btn[data-nav="today"]').click()
            pg.wait_for_selector(".td-wrap", timeout=15000)
            pg.wait_for_timeout(450)
            pg.locator("[data-td-hidden-toggle]").click()
            pg.wait_for_timeout(300)
            n_up = len(store["updates"])
            pg.locator('[data-td-hide-fix="%s"]' % Q_HIDDEN).click()
            pg.wait_for_timeout(1000)   # helper 80ms + 부드러운 스크롤 완료 + 링 유지(2.6s) 중간
            rs = restore_state(pg, Q_HIDDEN)
            check(rs.get("exists") is True and rs.get("hasRing") is True,
                  "[%s] U3-1 복구 카드가 DOM 에 있고 `td-restored` 강조 링 보유" % tag, rs)
            check(rs.get("exists") and rs["top"] >= (rs["tbBottom"] - 1.5) and rs["top"] < rs["innerH"],
                  "[%s] U3-2 복구 카드 헤더가 상단바 아래 첫 화면 안 (top %.0f / 상단바 %.0f / 화면 %d)" % (
                      tag, rs.get("top", -1), rs.get("tbBottom", -1), rs.get("innerH", -1)), rs)
            check(rs.get("marginTop") == "%dpx" % round((rs.get("tbH") or 0) + 12) or
                  abs(float((rs.get("marginTop") or "0px").replace("px", "")) - ((rs.get("tbH") or 0) + 12)) <= 1.01,
                  "[%s] U3-3 scroll-margin-top = 상단바 실측 + 12px (%s · 상단바 %s)" % (
                      tag, rs.get("marginTop"), rs.get("tbH")), rs)
            check(rs.get("active") is True, "[%s] U3-4 포커스가 복구 카드로 이동(document.activeElement===card)" % tag,
                  rs.get("activeTag"))
            check(rs.get("scrollY", 0) > 0, "[%s] U3-5 스크롤이 카드로 이동(scrollY %s)" % (tag, rs.get("scrollY")), None)
            pg.screenshot(path=str(caps / ("%s-03-restored-ring.png" % tag)), full_page=False)
            pg.wait_for_timeout(2000)   # 클릭 후 ~3.0s → 2.6s 링 제거 확인
            rs2 = restore_state(pg, Q_HIDDEN)
            check(rs2.get("exists") is True and rs2.get("hasRing") is False,
                  "[%s] U3-6 2.6초 뒤 강조 링 자동 제거" % tag, rs2.get("cls"))
            pg.screenshot(path=str(caps / ("%s-04-restored-after.png" % tag)), full_page=False)
            upd = store["updates"][n_up:]
            check(len(upd) == 1 and "[진행]예약확정" in (upd[0].get("memo") or "")
                  and "[진행]상담중" not in (upd[0].get("memo") or "") and upd[0].get("status") == "contacted",
                  "[%s] U4-6 복구 update payload — memo [진행]예약확정 · status contacted" % tag,
                  (upd[0].get("memo") or "")[:140] if upd else upd)
            cards2 = {c["id"]: c for c in cards_info(pg)}
            check(Q_HIDDEN in cards2 and cards2[Q_HIDDEN]["stage"] == "예약확정" and "10:00" in cards2[Q_HIDDEN]["when"],
                  "[%s] U4-7 복구 후 정상담 카드(10:00 · 예약확정) 복귀 · 배너 소멸" % tag,
                  {"card": cards2.get(Q_HIDDEN), "banner": banner_text(pg)})
            check(banner_text(pg) == "", "[%s] U4-8 남은 숨김 0건 → 배너 사라짐" % tag, banner_text(pg))
            ov2 = overflow(pg)
            check(ov2["sw"] == ov2["iw"] and not ov2["bad"], "[%s] U5-2 복구 후 가로 넘침 0" % tag, ov2)
            check(errs == [], "[%s] U5-3 콘솔 error · pageerror 0" % tag, errs[:4])
            check(store["blocked"] == [], "[%s] U5-4 비-RPC Supabase·쓰기 요청 차단 0(실DB 쓰기 시도 0)" % tag, store["blocked"][:3])
            now["restore"] = {"ring": rs, "after": {k: rs2.get(k) for k in ("hasRing", "cls", "top", "active")},
                             "update_memo": (upd[0].get("memo") or "")[:200] if upd else "",
                             "update_status": upd[0].get("status") if upd else None,
                             "calls": store["calls"], "blocked": store["blocked"], "errors": errs}
            report["views"][tag] = now
            all_errs += errs
            ctx.close()

        # =====================================================================
        # U3-b. reduced-motion (390)
        # =====================================================================
        print("\n== [390x844] U3-b. prefers-reduced-motion: reduce — 즉시 이동 + 링 유지 ==")
        ctx, pg, store, errs = open_page(br, 390, 844, [Q_FIXED_ROW, Q_DONE_ROW, Q_HIDDEN_ROW], PIPE_MAIN, reduced=True)
        rm = pg.evaluate("() => matchMedia('(prefers-reduced-motion: reduce)').matches")
        check(rm is True, "U3b-1 reduced-motion 에뮬레이션 활성", rm)
        pg.locator("[data-td-hidden-toggle]").click()
        pg.wait_for_timeout(300)
        pg.locator('[data-td-hide-fix="%s"]' % Q_HIDDEN).click()
        pg.wait_for_timeout(400)   # 즉시 이동이므로 0.4s 에 이미 카드·링 확인 가능
        rs = restore_state(pg, Q_HIDDEN)
        check(rs.get("exists") and rs.get("hasRing") and rs["top"] >= rs["tbBottom"] - 1.5 and rs["top"] < rs["innerH"],
              "U3b-2 reduced-motion — 즉시 이동해 카드 헤더가 첫 화면 안 + 링 유지", rs)
        check(rs.get("active") is True, "U3b-3 reduced-motion — 포커스 이동", rs.get("activeTag"))
        pg.screenshot(path=str(caps / "390x844-05-reduced-ring.png"), full_page=False)
        pg.wait_for_timeout(2800)
        rs2 = restore_state(pg, Q_HIDDEN)
        check(rs2.get("exists") and rs2.get("hasRing") is False, "U3b-4 reduced-motion — 2.6초 뒤 링 제거", rs2.get("cls"))
        check(errs == [], "U3b-5 콘솔 error · pageerror 0", errs[:4])
        report["reduced_motion"] = {"ring": rs, "after": {k: rs2.get(k) for k in ("hasRing", "cls")}, "errors": errs}
        ctx.close()

        # =====================================================================
        # U1-c. 완료 0건인 날 — 캡션 미출력 (390) · U3-c. 카드 없음 조용히 반환
        # =====================================================================
        print("\n== [390x844] U1-c. 완료 0건 날 — 캡션 미출력 / U3-c. 카드 없음 조용히 반환 ==")
        ctx, pg, store, errs = open_page(br, 390, 844, [Q_FIXED_ROW, Q_HIDDEN_ROW], {})
        pg.locator('.bnav-btn[data-nav="sched"]').click()
        pg.wait_for_selector(".sched-sum", timeout=15000)
        pg.wait_for_timeout(400)
        s = sched_info(pg)
        t = s["tiles"]
        check(len(t) == 3 and t[0]["b"] == "1" and t[0]["span"] == "오늘 일정" and t[0]["em"] == "",
              "U1c-1 완료 0건 날 — `1 오늘 일정` · 캡션 미출력(타일 기존과 동일)", t[:1])
        check(len(t) == 3 and t[1]["b"] == "1", "U1c-2 남은 일정 = 1", t[1:2])
        pg.screenshot(path=str(caps / "390x844-06-nodone-sched.png"), full_page=False)
        pg.locator('.bnav-btn[data-nav="today"]').click()
        pg.wait_for_selector(".td-wrap", timeout=15000)
        pg.wait_for_timeout(400)
        pg.evaluate("() => window.__T.tdRevealRestored('no-such-card-id')")
        pg.wait_for_timeout(350)
        rings = pg.evaluate("() => document.querySelectorAll('.td-restored').length")
        check(rings == 0 and errs == [], "U3c-1 카드 없는 id → 조용히 반환(링 0 · 예외 0)", {"rings": rings, "errs": errs[:3]})
        report["edges"] = {"nodone_tile": t[:2], "missing_card_rings": rings, "errors": errs}
        ctx.close()

        # =====================================================================
        # BEFORE — baseline 38822a4 (PR #574) 같은 fixture 전후 비교 캡처
        # =====================================================================
        for (w, h, tag) in VIEWS:
            print("\n== [%s] BEFORE — baseline %s (PR #574) 같은 fixture ==" % (tag, BASE_COMMIT))
            ctx, pg, store, errs = open_page(br, w, h, [Q_FIXED_ROW, Q_DONE_ROW, Q_HIDDEN_ROW], PIPE_MAIN, path="/admin-base.html")
            pg.screenshot(path=str(caps / ("%s-before-01-today.png" % tag)), full_page=False)
            pg.locator('.bnav-btn[data-nav="sched"]').click()
            pg.wait_for_selector(".sched-sum", timeout=15000)
            pg.wait_for_timeout(500)
            bs = pg.evaluate(r"""() => ({
                tiles: Array.from(document.querySelectorAll('.sched-sum .ss')).map(x => x.innerText.replace(/\s+/g, ' ').trim()),
                maps: Array.from(document.querySelectorAll('a.sabtn[aria-label="지도"]')).map(a => {
                    const r = a.getBoundingClientRect(); const st = getComputedStyle(a);
                    return { text: (a.innerText || '').trim(), w: Math.round(r.width), h: Math.round(r.height), isMap: a.classList.contains('map'), color: st.color, bgImage: st.backgroundImage.slice(0, 40) };
                }),
                dayHeads: Array.from(document.querySelectorAll('.sched-day')).map(x => x.innerText.replace(/\s+/g, ' ').trim())
            })""")
            pg.screenshot(path=str(caps / ("%s-before-02-sched.png" % tag)), full_page=False)
            # 복구 전 화면(첫 화면 밖) 재현
            pg.locator('.bnav-btn[data-nav="today"]').click()
            pg.wait_for_selector(".td-wrap", timeout=15000)
            pg.wait_for_timeout(450)
            pg.locator("[data-td-hidden-toggle]").click()
            pg.wait_for_timeout(300)
            pg.locator('[data-td-hide-fix="%s"]' % Q_HIDDEN).click()
            pg.wait_for_timeout(1000)
            brs = restore_state(pg, Q_HIDDEN)
            pg.screenshot(path=str(caps / ("%s-before-03-restored.png" % tag)), full_page=False)
            report["before"][tag] = {"tiles": bs["tiles"], "maps": bs["maps"], "dayHeads": bs["dayHeads"][:3],
                                     "restore": {k: brs.get(k) for k in ("exists", "hasRing", "top", "innerH", "tbBottom", "active", "scrollY")}}
            if w == 390:
                check("1 오늘 일정" in " ".join(bs["tiles"]) and "완료" not in " ".join(bs["tiles"]),
                      "[%s] BEFORE-1 재현 — 요약 타일 `1 오늘 일정`(캡션 없음)" % tag, bs["tiles"])
                check(any("2건" in x for x in bs["dayHeads"]),
                      "[%s] BEFORE-2 재현 — 같은 날짜 헤더는 `2건`(탭 간 숫자 불일치 원형)" % tag, bs["dayHeads"][:3])
                check(all(m["h"] == 44 and m["isMap"] is False and "지도" not in m["text"] for m in bs["maps"]),
                      "[%s] BEFORE-3 재현 — 일정 행 지도 버튼은 아이콘만 44px(.map 없음)" % tag, bs["maps"])
                check(brs.get("exists") is True and (brs.get("top", 0) >= brs.get("innerH", 9999) or brs.get("active") is False),
                      "[%s] BEFORE-4 재현 — 복구 직후 카드가 첫 화면 밖/포커스 없음(링 없음)" % tag, brs)
            if w == 1440:
                check(all(m["h"] == 34 and m["isMap"] is False for m in bs["maps"]),
                      "[%s] BEFORE-5 재현 — 데스크톱 지도 버튼 34px(아이콘만)" % tag, bs["maps"])
            check(errs == [], "[%s] BEFORE 콘솔 error 0" % tag, errs[:3])
            ctx.close()

        br.close()

    srv.shutdown()
    report["pass"] = ok
    report["fails"] = fails
    report["page_errs"] = all_errs
    (out / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n== RESULT ==  PASS %d / FAIL %d" % (ok, len(fails)))
    for f in fails:
        print("  FAIL:", f[:220])
    sys.exit(0 if not fails else 1)


if __name__ == "__main__":
    main()

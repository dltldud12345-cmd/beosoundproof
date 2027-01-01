#!/usr/bin/env python3
"""🚨 admin P0 단계 덮어쓰기 가드 + 오늘 현장 안전망 배너 — 검증 (2027-01-01)

    python3 scripts/verify-admin-p0-stage-guard-20270101.py --out /workspace/shots/admin-p0-stage-guard-pr

· 로컬 정적 서버 + Playwright(Chromium). Supabase RPC 는 route 에서 모의 응답(운영 DB 쓰기 0 · 실제 네트워크 0).
· 고객명·연락처는 가명만 쓴다.
· 검증 항목
    V0  copy-guard --strict 0건 · pr-integrity html PASS · 새 코드 정적 존재
    V1  stageOf() — 기기 옛 캐시(stage 'talk', at 이 서버보다 최신)가 서버 [진행]예약확정을 낮추지 못한다
        serverStageOf / knownStageOf / resolveSaveStage 단위 검증 · explicitStage 만 강등 허용
    V2  금액·계약금 저장 가드(오늘 현장 인라인 수정) — 저장 payload [진행]예약확정 유지 · status contacted
        + 카드 유지 + pipe stage reserved · at 유지(keepAt) + 설치 완료 건은 done 유지
    V3  기준선(origin/main = #568) 대비 전후 — 같은 모의 데이터에서 기준선은 [진행]상담중으로 덮어씀(재현),
        새 코드는 [진행]예약확정 유지(차단)
    V4  다른 비명시 저장 경로(연락·일당·메모) 도 가드 · 명시적 단계 변경(saveStage) 만 강등 허용
    V5  오늘 현장 안전망 배너 — 오늘 날짜 [설치일] + 상담중(숨김) N건 → “오늘 날짜인데 [상담중]으로 숨겨진 현장 1건 · 바로 보기”
        [바로 보기] 펼침 → 인라인 행(이름·단계·시각·총액·[✓ 예약확정으로 복구]·[이전설치에서 보기 →])
        [예약확정으로 복구] → [진행]예약확정 저장 + 오늘 현장 카드로 복귀
        보이는 오늘 현장이 0건인 경우 — [상담중·신규] 2건 배너 + 빈 상태 문구 + [신규설치에서 보기 →] 이동
    V6  360·390·1440px 레이아웃 — 가로 넘침 0 · 배너 줄바꿈 · 터치 영역 44px+ · 콘솔/JS 에러 0
    V7  #566·#568 회귀 — 3탭 · 지도 버튼 48px대 · normalizeMapQuery · 오늘 현장 카드/시간 미정 안내 유지
· 산출물: today-banner-360.png · today-banner-390.png · today-banner-open-390.png · today-restored-390.png ·
          today-banner-1440.png · hidden-only-390.png · result.json
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo

_SYS = "/workspace/.libs/usr/lib/x86_64-linux-gnu"
if pathlib.Path(_SYS).is_dir():
    os.environ["LD_LIBRARY_PATH"] = _SYS + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
KST = ZoneInfo("Asia/Seoul")
_NOW = datetime.datetime.now(KST)
TODAY = _NOW.strftime("%Y-%m-%d")

MARK = "})();\n</script>"
ADMIN = (ROOT / "admin.html").read_text(encoding="utf-8")
BASE = subprocess.run(["git", "-C", str(ROOT), "show", "origin/main:admin.html"],
                      capture_output=True, text=True, check=True).stdout
assert ADMIN.count(MARK) == 1 and BASE.count(MARK) == 1

HOOK = ("{state: state, stageOf: stageOf, serverStageOf: serverStageOf, knownStageOf: knownStageOf, "
        "resolveSaveStage: resolveSaveStage, buildQuotePatch: buildQuotePatch, pushQuoteUpdateAsync: pushQuoteUpdateAsync, "
        "saveStage: saveStage, schedItems: schedItems, tdTodayModels: tdTodayModels, tdTodayHiddenList: tdTodayHiddenList, "
        "installOf: installOf, parseMemo: parseMemo, moneyOf: moneyOf, tdRec: tdRec, render: render, "
        "renderTodayTab: renderTodayTab, normalizeMapQuery: normalizeMapQuery, naverMapUrl: naverMapUrl, "
        "hiddenDated: function(){ return SCHED_HIDDEN_DATED; }, markContactToday: markContactToday}")
P_NEW = ADMIN.replace(MARK, "\nwindow.__T = " + HOOK + ";\n" + MARK)
HOOK_BASE = ("{state: state, stageOf: stageOf, buildQuotePatch: buildQuotePatch, pushQuoteUpdateAsync: pushQuoteUpdateAsync, "
             "saveStage: saveStage, schedItems: schedItems, tdTodayModels: tdTodayModels, installOf: installOf, "
             "parseMemo: parseMemo, moneyOf: moneyOf, tdRec: tdRec, render: render, renderTodayTab: renderTodayTab, "
             "normalizeMapQuery: normalizeMapQuery, naverMapUrl: naverMapUrl, markContactToday: markContactToday}")
P_BASE = BASE.replace(MARK, "\nwindow.__T = " + HOOK_BASE + ";\n" + MARK)

# ---------------- fixtures (가명만) ----------------
Q_FIXED = "1f472d73-aaaa-4aaa-8aaa-000000000001"     # 박예약 — 서버 예약확정 · 기기 캐시 talk(at 최신) = 10:05 재현
Q_DONE = "1f472d73-aaaa-4aaa-8aaa-000000000002"      # 김완료 — 서버 설치 완료 · 기기 캐시 talk
Q_HIDDEN = "1f472d73-aaaa-4aaa-8aaa-000000000003"    # 정상담 — 서버 상담중 · 오늘 10:00 (숨김)
Q_NEW = "1f472d73-aaaa-4aaa-8aaa-000000000004"       # 최신규 — 서버 신규 · 오늘 11:30 (숨김)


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
    "[진행]예약확정", "[설치일]" + TODAY + " 09:00", "[결제·증빙] 카드결제"), "contacted", "2027-01-01T00:30:00Z")
Q_DONE_ROW = quote(Q_DONE, "김완료", "010-2222-3333", memo(
    "[금액] 공급가액 2,000,000 / 부가세 200,000 / 합계 2,200,000",
    "[진행]설치 완료", "[설치일]" + TODAY + " 08:00", "[결제·증빙] 계좌입금"), "done", "2027-01-01T00:20:00Z")
Q_HIDDEN_ROW = quote(Q_HIDDEN, "정상담", "010-3333-4444", memo(
    "[금액] 공급가액 818,182 / 부가세 81,818 / 합계 900,000 / 계약금 450,000",
    "[진행]상담중", "[설치일]" + TODAY + " 10:00", "[결제·증빙] 카드결제"), "contacted", "2027-01-01T00:40:00Z")
Q_NEW_ROW = quote(Q_NEW, "최신규", "010-4444-5555", memo(
    "[진행]신규", "[설치일]" + TODAY + " 11:30"), "new", "2027-01-01T00:50:00Z",
    brand="[신규부스] 슈퍼싱글", booth="슈퍼싱글")

# 기기 캐시 — 박예약·김완료: 옛 '상담중' 이 남아 있고 at(10:00 KST)이 서버 updated_at(09:30 KST)보다 ‘최신’
PIPE_MAIN = {
    Q_FIXED: {"stage": "talk", "at": "2027-01-01T01:00:00.000Z"},
    Q_DONE: {"stage": "talk", "at": "2027-01-01T01:00:00.000Z"},
}
PIPE_EMPTY = {}

STATE = {"quotes": [], "calls": [], "updates": [], "statuses": []}
STATE_BASE = {"quotes": [], "calls": [], "updates": [], "statuses": []}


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
            return self._send(P_BASE)
        return super().do_GET()


def make_rpc(store):
    def rpc(route):
        name = route.request.url.rstrip("/").split("/")[-1]
        try:
            body = json.loads(route.request.post_data or "{}")
        except Exception:
            body = {}
        action = body.get("p_action") or ""
        store["calls"].append([name, action])
        if name == "relocation_admin":
            if action == "update":
                store["updates"].append(body.get("p_payload") or {})
                out = {"ok": True}
            elif action == "status":
                store["statuses"].append(body.get("p_payload") or {})
                out = {"ok": True}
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
        else:
            out = {"ok": False}
        route.fulfill(status=200, content_type="application/json", body=json.dumps(out))
    return rpc


SEED_JS = r"""
localStorage.setItem('beo_relocation_admin_key', 'test-key');
localStorage.setItem('beo-pipeline-v1', JSON.stringify(__PIPE__));
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/shots/admin-p0-stage-guard-pr")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    shot = lambda n: str(out / n)

    ok = 0
    fails = []

    def check(cond, label, extra=""):
        nonlocal ok
        if cond:
            ok += 1
            print("  PASS  " + label)
        else:
            fails.append(label + ((" — " + str(extra)[:400]) if extra else ""))
            print("  FAIL  " + label + ((" — " + str(extra)[:400]) if extra else ""))

    report = {"today": TODAY}

    # ---------- V0 정적 게이트 ----------
    print("\n== V0. copy-guard --strict · HTML 무결성 · 정적 확인 ==")
    cg = subprocess.run([sys.executable, str(ROOT / "scripts" / "check-copy-guard.py"), "--strict"], capture_output=True, text=True, cwd=str(ROOT))
    check(cg.returncode == 0, "V0-1 copy-guard --strict 검출 0건 (exit 0)", (cg.stdout or "")[-300:])
    pi_html = subprocess.run([sys.executable, str(ROOT / "scripts" / "check-pr-integrity.py"), "--only", "html"], capture_output=True, text=True, cwd=str(ROOT))
    check(pi_html.returncode == 0 and "PASS" in (pi_html.stdout or ""), "V0-2 pr-integrity --only html PASS", (pi_html.stdout or "")[-300:])
    for needle, label in (
        ("function resolveSaveStage(", "V0-3 resolveSaveStage 가드 존재"),
        ("function knownStageOf(", "V0-4 knownStageOf 존재"),
        ("function serverStageOf(", "V0-5 serverStageOf 존재"),
        ("explicitStage: true", "V0-6 saveStage 명시적 예외 플래그"),
        ("data-td-hidden-toggle", "V0-7 안전망 배너 바로 보기 버튼 코드"),
        ("data-td-hide-fix", "V0-8 단계 복구 버튼 코드"),
        ("td-hidebar", "V0-9 안전망 배너 CSS"),
    ):
        check(needle in ADMIN, label, needle)
    # 비명시 저장 호출부가 모두 stageOf → resolveSaveStage 경유인지(직접 status 를 덮는 곳 0)
    check("var st = stage || stageOf(q);" not in ADMIN, "V0-10 buildQuotePatch 가 resolveSaveStage 로 단일화(예전 직접 대입 0)")
    check("pushMemoUpdate(raw, nextStage, { explicitStage: nextStage !== before })" in ADMIN, "V0-11 일정 수정 모달 — 드롭다운 실제 변경 시만 explicit")
    script_open = len(re.findall(r"<script[^>]*>", ADMIN))
    script_close = ADMIN.count("</script>")
    check(script_open == script_close and script_open >= 1, "V0-12 <script> 태그 짝 일치(%d개) — JS 구문은 V1 로드 시 pageerror 0 으로 확인" % script_open, (script_open, script_close))

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    page_errs = []

    def wire(ctx, pg, store):
        ctx.route("**/rest/v1/rpc/**", make_rpc(store))
        pg.on("pageerror", lambda e: page_errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: page_errs.append("console: " + m.text) if (m.type == "error" and "Failed to load resource" not in m.text) else None)

    def open_page(br, width, height, quotes, pipe, path="/admin.html", store=None, mobile=True):
        store = store if store is not None else STATE
        store["quotes"] = quotes
        store["calls"] = []
        store["updates"] = []
        store["statuses"] = []
        ctx = br.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                             is_mobile=mobile and width < 700, has_touch=mobile and width < 700,
                             timezone_id="Asia/Seoul", locale="ko-KR")
        pg = ctx.new_page()
        wire(ctx, pg, store)
        pg.add_init_script(SEED_JS.replace("__PIPE__", json.dumps(pipe)))
        pg.goto(base + path)
        pg.wait_for_timeout(1200)
        try:
            pg.evaluate("() => document.fonts.ready.then(() => true)")
        except Exception:
            pass
        return ctx, pg

    def overflow(pg):
        return pg.evaluate("""() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth,
            bad: Array.from(document.querySelectorAll('body *')).filter(e => {
              const r = e.getBoundingClientRect(); const st = getComputedStyle(e);
              if (st.display === 'none' || st.visibility === 'hidden' || r.width === 0 || r.height === 0) return false;
              if (e.closest('[hidden]')) return false;
              return r.right > window.innerWidth + 1 || r.left < -1;
            }).slice(0, 5).map(e => (e.className || e.tagName) + ':' + Math.round(e.getBoundingClientRect().right)) })""")

    def banner_info(pg):
        return pg.evaluate("""() => {
          const b = document.querySelector('[data-td-hidebar]');
          if (!b) return null;
          const btn = b.querySelector('[data-td-hidden-toggle]');
          const br = b.getBoundingClientRect();
          const r = btn.getBoundingClientRect();
          const rows = Array.from(document.querySelectorAll('[data-td-hide-row]')).map(x => ({
            id: x.getAttribute('data-td-hide-row'), txt: x.innerText.replace(/\\s+/g, ' ').trim(),
            h: Math.round(x.getBoundingClientRect().height),
            fix: (() => { const f = x.querySelector('[data-td-hide-fix]'); const g = f.getBoundingClientRect(); return {h: Math.round(g.height), w: Math.round(g.width), t: f.innerText.trim()}; })(),
            more: (() => { const f = x.querySelector('[data-td-hide-goto]'); const g = f.getBoundingClientRect(); return {h: Math.round(g.height), w: Math.round(g.width), t: f.innerText.trim()}; })()
          }));
          return { txt: b.innerText.replace(/\\s+/g, ' ').trim(), h: Math.round(br.height), w: Math.round(br.width),
                   btn: { txt: btn.innerText.trim(), h: Math.round(r.height), w: Math.round(r.width), expanded: btn.getAttribute('aria-expanded') },
                   rows: rows };
        }""")

    def cards_info(pg):
        return pg.evaluate("""() => Array.from(document.querySelectorAll('.td-card')).map(c => ({
            id: c.getAttribute('data-td-card'),
            name: (c.querySelector('.td-name') || {}).textContent || '',
            when: (c.querySelector('.td-when') || {}).textContent || '',
            stage: (c.querySelector('.td-tag.stage') || {}).textContent || '',
            tabs: Array.from(c.querySelectorAll('[data-td-sttab]')).map(b => b.innerText.trim()),
            tabH: Array.from(c.querySelectorAll('[data-td-sttab]')).map(b => Math.round(b.getBoundingClientRect().height)),
            maps: Array.from(c.querySelectorAll('a.td-addr-btn')).map(a => ({h: Math.round(a.getBoundingClientRect().height), href: a.getAttribute('href')}))
        }))""")

    with sync_playwright() as p:
        br = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])

        # =====================================================================
        # PAGE A — 390×844 : V1 가드 단위 · V5 배너 · V4 명시적 변경
        # =====================================================================
        print("\n== V1. stageOf / resolveSaveStage — 단계 덮어쓰기 가드 단위 검증 (390px) ==")
        ctxA, pg = open_page(br, 390, 844, [Q_FIXED_ROW, Q_DONE_ROW, Q_HIDDEN_ROW], PIPE_MAIN)
        check(pg.evaluate("() => typeof window.__T === 'object' && !!window.__T.stageOf") is True,
              "V1-0 페이지 로드 + 인라인 JS 구문 정상(window.__T 훅 생성 · pageerror 0)", page_errs[-3:])
        unit = pg.evaluate("""() => {
          const q = id => window.__T.state.quotes.find(x => String(x.id) === id);
          const fx = q('%s'), dn = q('%s'), hd = q('%s');
          return {
            srvFixed: window.__T.serverStageOf(fx), srvDone: window.__T.serverStageOf(dn), srvHidden: window.__T.serverStageOf(hd),
            stageFixed: window.__T.stageOf(fx), stageDone: window.__T.stageOf(dn), stageHidden: window.__T.stageOf(hd),
            knownFixed: window.__T.knownStageOf(fx), knownHidden: window.__T.knownStageOf(hd),
            resFixedTalk: window.__T.resolveSaveStage(fx, 'talk'),
            resFixedNew: window.__T.resolveSaveStage(fx, 'new'),
            resFixedTalkExplicit: window.__T.resolveSaveStage(fx, 'talk', {explicitStage: true}),
            resFixedEmpty: window.__T.resolveSaveStage(fx, ''),
            resDoneTalk: window.__T.resolveSaveStage(dn, 'talk'),
            resDoneTalkExplicit: window.__T.resolveSaveStage(dn, 'talk', {explicitStage: true}),
            resHiddenTalk: window.__T.resolveSaveStage(hd, 'talk'),
            resHiddenReserved: window.__T.resolveSaveStage(hd, 'reserved'),
            resHiddenReservedExplicit: window.__T.resolveSaveStage(hd, 'reserved', {explicitStage: true}),
            resFixedDone: window.__T.resolveSaveStage(fx, 'done'),
            resFixedDoneExplicit: window.__T.resolveSaveStage(fx, 'done', {explicitStage: true}),
            patchFixed: window.__T.buildQuotePatch(fx, 'talk'),
            patchDone: window.__T.buildQuotePatch(dn, 'talk'),
            normAlias: ['계약금','예약중','예약확정','계약완료','시공완료','설치완료'].map(v => [v, window.__T.parseMemo('[진행]' + v).stage])
          };
        }""" % (Q_FIXED, Q_DONE, Q_HIDDEN))
        check(unit["srvFixed"] == "reserved" and unit["srvDone"] == "done" and unit["srvHidden"] == "talk",
              "V1-1 serverStageOf — 메모 [진행] 태그 우선(서버 기록만)", unit)
        check(unit["stageFixed"] == "reserved", "V1-2 stageOf(박예약) — 기기 캐시 talk(at 최신)이 서버 예약확정을 낮추지 못함(reserved)", unit["stageFixed"])
        check(unit["stageDone"] == "done", "V1-3 stageOf(김완료) — 기기 캐시 talk 무시, 설치 완료 유지", unit["stageDone"])
        check(unit["stageHidden"] == "talk", "V1-4 stageOf(정상담) — 서버 상담중 그대로 talk", unit["stageHidden"])
        check(unit["knownFixed"] == "reserved" and unit["knownHidden"] == "talk", "V1-5 knownStageOf — 서버/기기 중 상위 단계(확정 하한선)", unit)
        check(unit["resFixedTalk"] == "reserved" and unit["resFixedNew"] == "reserved",
              "V1-6 resolveSaveStage(박예약, 비명시 'talk'/'new') → reserved 로 보존", [unit["resFixedTalk"], unit["resFixedNew"]])
        check(unit["resFixedEmpty"] == "reserved", "V1-7 resolveSaveStage(박예약, 빈 단계) → reserved", unit["resFixedEmpty"])
        check(unit["resFixedTalkExplicit"] == "talk", "V1-8 resolveSaveStage(명시적 변경 explicitStage) → talk 허용", unit["resFixedTalkExplicit"])
        check(unit["resDoneTalk"] == "done" and unit["resDoneTalkExplicit"] == "talk",
              "V1-9 설치 완료(김완료) — 비명시 talk 저장은 done 유지, 명시적 변경만 허용", [unit["resDoneTalk"], unit["resDoneTalkExplicit"]])
        check(unit["resHiddenTalk"] == "talk" and unit["resHiddenReserved"] == "reserved",
              "V1-10 상담중(정상담) — 상담중 저장 유지 · 예약확정 업그레이드 허용", [unit["resHiddenTalk"], unit["resHiddenReserved"]])
        check(unit["resFixedDone"] == "done" and unit["resFixedDoneExplicit"] == "done",
              "V1-11 예약확정→설치 완료 상향 저장 허용", [unit["resFixedDone"], unit["resFixedDoneExplicit"]])
        pf = unit["patchFixed"]
        pd = unit["patchDone"]
        check("[진행]예약확정" in pf["memo"] and "[진행]상담중" not in pf["memo"] and pf["status"] == "contacted",
              "V1-12 buildQuotePatch(박예약, 'talk') — memo [진행]예약확정 + status contacted (강등 차단)", pf.get("memo"))
        check("[진행]설치 완료" in pd["memo"] and pd["status"] == "done",
              "V1-13 buildQuotePatch(김완료, 'talk') — memo [진행]설치 완료 + status done", pd.get("memo"))
        check(unit["normAlias"] == [["계약금", "계약금"], ["예약중", "예약중"], ["예약확정", "예약확정"], ["계약완료", "계약완료"], ["시공완료", "시공완료"], ["설치완료", "설치완료"]],
              "V1-14 parseMemo [진행] 옛·새 라벨 원문 유지(별칭은 normStage 가 해석)", unit["normAlias"])
        alias_chk = pg.evaluate("() => ['계약금','예약중','계약완료','시공완료','설치완료'].map(v => window.__T.resolveSaveStage(window.__T.state.quotes.find(x => x.customer_name === '박예약'), v, {explicitStage: true}))")
        check(alias_chk == ["reserved", "reserved", "reserved", "done", "done"], "V1-15 계약완료→reserved · 시공완료/설치완료→done 별칭 해석", alias_chk)
        report["v1"] = unit

        cards0 = cards_info(pg)
        c_by = {c["id"]: c for c in cards0}
        check(Q_FIXED in c_by and "09:00" in c_by[Q_FIXED]["when"] and c_by[Q_FIXED]["stage"] == "예약확정",
              "V1-16 오늘 현장 카드 — 박예약 09:00 · 예약확정 표시", c_by.get(Q_FIXED))
        check(Q_DONE in c_by and c_by[Q_DONE]["stage"] == "설치 완료", "V1-17 오늘 현장 카드 — 김완료 설치 완료 표시", c_by.get(Q_DONE))
        check(Q_HIDDEN not in c_by, "V1-18 상담중 정상담은 오늘 현장 카드에 없음(숨김)", list(c_by.keys()))

        print("\n== V5. 오늘 현장 안전망 배너 (390px) ==")
        bi = banner_info(pg)
        check(bi is not None, "V5-1 배너 노출", bi)
        check(bi and "오늘 날짜인데 [상담중]으로 숨겨진 현장 1건" in bi["txt"] and "바로 보기" in (bi["btn"]["txt"] or ""),
              "V5-2 배너 문구 — ‘오늘 날짜인데 [상담중]으로 숨겨진 현장 1건 · 바로 보기’", bi and bi["txt"])
        check(bi and bi["btn"]["h"] >= 44, "V5-3 [바로 보기] 터치 높이 44px+", bi and bi["btn"])
        check(bi and bi["btn"]["expanded"] == "false" and len(bi["rows"]) == 0, "V5-4 기본 접힘(목록 0행)", bi and bi["rows"])
        pg.screenshot(path=shot("today-banner-390.png"), full_page=False)

        pg.locator("[data-td-hidden-toggle]").click()
        pg.wait_for_timeout(350)
        bi2 = banner_info(pg)
        check(bi2 and bi2["btn"]["expanded"] == "true" and len(bi2["rows"]) == 1,
              "V5-5 [바로 보기] 탭 → 인라인 펼침(1행)", bi2)
        row0 = bi2["rows"][0] if bi2 and bi2["rows"] else {}
        check(row0.get("id") == Q_HIDDEN and "정상담" in row0.get("txt", "") and "상담중" in row0.get("txt", "")
              and "오늘 10:00 시작" in row0.get("txt", "") and "900,000원" in row0.get("txt", ""),
              "V5-6 행 내용 — 이름·상담중·오늘 10:00 시작·총액 900,000원", row0)
        check(row0.get("fix", {}).get("t", "").find("예약확정으로 복구") >= 0 and row0.get("fix", {}).get("h", 0) >= 44
              and row0.get("more", {}).get("t", "").find("이전설치에서 보기") >= 0 and row0.get("more", {}).get("h", 0) >= 44,
              "V5-7 [✓ 예약확정으로 복구] · [이전설치에서 보기 →] 버튼 44px+", row0)
        ov390 = overflow(pg)
        check(ov390["sw"] == ov390["iw"] and not ov390["bad"], "V5-8 390px 가로 넘침 0", ov390)
        pg.screenshot(path=shot("today-banner-open-390.png"), full_page=True)

        # ---- 복구 버튼 ----
        n_upd = len(STATE["updates"])
        pg.locator('[data-td-hide-fix="%s"]' % Q_HIDDEN).click()
        pg.wait_for_timeout(900)
        upd = STATE["updates"][n_upd:]
        check(len(upd) == 1 and "[진행]예약확정" in (upd[0].get("memo") or "") and upd[0].get("status") == "contacted",
              "V5-9 [예약확정으로 복구] → update payload [진행]예약확정 (status contacted)", upd and upd[0].get("memo"))
        toast_txt = pg.evaluate("() => (document.querySelector('.toast, #toast') || {}).innerText || ''")
        cards1 = cards_info(pg)
        c1 = {c["id"]: c for c in cards1}
        check(Q_HIDDEN in c1 and c1[Q_HIDDEN]["stage"] == "예약확정" and "10:00" in c1[Q_HIDDEN]["when"],
              "V5-10 복구 후 오늘 현장 카드로 복귀 — 정상담 10:00 · 예약확정", c1.get(Q_HIDDEN))
        bi3 = banner_info(pg)
        check(bi3 is None, "V5-11 남은 숨김 0건 → 배너 사라짐", bi3)
        check("복구" in toast_txt, "V5-12 복구 토스트 안내", toast_txt)
        pg.screenshot(path=shot("today-restored-390.png"), full_page=True)
        report["v5_main"] = {"banner": bi, "open": bi2, "restored": c1.get(Q_HIDDEN), "toast": toast_txt}

        # =====================================================================
        # PAGE B — 390×844 : V2 금액 저장 가드 (새 코드) + V4 다른 경로
        # =====================================================================
        print("\n== V2. 금액·계약금 저장 가드 — 오늘 현장 인라인 수정 (390px) ==")
        ctxB, pgB = open_page(br, 390, 844, [Q_FIXED_ROW, Q_DONE_ROW, Q_HIDDEN_ROW], PIPE_MAIN)
        check(len(STATE["updates"]) == 0, "V2-0 초기 로드 update RPC 0회(읽기 전용 mock)", STATE["calls"][:4])
        pgB.locator('[data-td-card="%s"] .td-medit-open' % Q_FIXED).click()
        pgB.wait_for_timeout(350)
        pgB.fill('[data-td-medit-box] [data-td-me="total"]', "1,200,000")
        pgB.fill('[data-td-medit-box] [data-td-me="deposit"]', "300,000")
        pgB.wait_for_timeout(150)
        pgB.locator('[data-td-me-save="%s"]' % Q_FIXED).click()
        pgB.wait_for_timeout(1000)
        upds = STATE["updates"]
        last = upds[-1] if upds else {}
        check(len(upds) == 1, "V2-1 금액 저장 1회 → relocation_admin update 1회", len(upds))
        check(last.get("id") == Q_FIXED, "V2-2 저장 대상 id = 박예약", last.get("id"))
        check("[진행]예약확정" in (last.get("memo") or "") and "[진행]상담중" not in (last.get("memo") or ""),
              "V2-3 🚨 저장 payload memo — [진행]예약확정 유지(상담중으로 안 내려감)", (last.get("memo") or "")[:300])
        check(last.get("status") == "contacted", "V2-4 status = contacted (예약확정의 DB 매핑값 유지)", last.get("status"))
        check("합계 1,200,000" in (last.get("memo") or "") and "계약금 300,000" in (last.get("memo") or ""),
              "V2-5 [금액] 태그 — 합계 1,200,000 · 계약금 300,000 반영", last.get("memo"))
        check(last.get("total") == 1200000 and last.get("deposit") == 300000, "V2-6 total 1,200,000 · deposit 300,000 칼럼", [last.get("total"), last.get("deposit")])
        check("[설치일]" + TODAY + " 09:00" in (last.get("memo") or ""), "V2-7 [설치일] 오늘 09:00 유지", last.get("memo"))
        cardsB = {c["id"]: c for c in cards_info(pgB)}
        check(Q_FIXED in cardsB and cardsB[Q_FIXED]["stage"] == "예약확정" and "09:00" in cardsB[Q_FIXED]["when"],
              "V2-8 저장 후에도 오늘 현장 카드 유지 · 예약확정", cardsB.get(Q_FIXED))
        pipe_after = pgB.evaluate("() => JSON.parse(localStorage.getItem('beo-pipeline-v1') || '{}')")
        pfix = pipe_after.get(Q_FIXED, {})
        check(pfix.get("stage") == "reserved", "V2-9 기기 캐시 stage = reserved 로 동기화(옛 talk 제거)", pfix.get("stage"))
        check(pfix.get("at") == "2027-01-01T01:00:00.000Z", "V2-10 금액 저장은 at 을 갱신하지 않음(keepAt 유지)", pfix.get("at"))
        check(pfix.get("total") == 1200000 and pfix.get("deposit") == 300000, "V2-11 기기 캐시 total/deposit 갱신", [pfix.get("total"), pfix.get("deposit")])
        txt_now = pgB.evaluate("() => document.querySelector('[data-td-card=\"%s\"]').innerText.replace(/\\s+/g, ' ')" % Q_FIXED)
        check("1,200,000원" in txt_now and "300,000원" in txt_now and "900,000원" in txt_now,
              "V2-12 카드 표시 금액 — 총액 1,200,000원 · 계약금 300,000원 · 잔금 900,000원", txt_now[:400])
        report["v2"] = {"payload": last, "pipe": pfix}

        print("\n== V4. 다른 비명시 저장 경로 가드 · 명시적 단계 변경만 허용 ==")
        n0 = len(STATE["updates"])
        r4 = pgB.evaluate("""async () => {
          const find = n => window.__T.state.quotes.find(x => x.customer_name === n);
          const fx = find('박예약');
          const out = {};
          // (a) 연락 기록(비명시) — 예전 setPipe → stageOf 순서로 강등될 수 있던 경로
          await window.__T.markContactToday(fx);
          out.contact = true;
          // (b) 메모류 직접 push (비명시 · 잘못된 'talk' 를 넘겨도 가드)
          await window.__T.pushQuoteUpdateAsync(fx, 'talk');
          // (c) 설치 완료 건에 비명시 'talk' 저장 시도
          const dn = find('김완료');
          await window.__T.pushQuoteUpdateAsync(dn, 'talk');
          // (d) 명시적 단계 변경: 박예약 → 상담중 (허용되어야 함)
          await window.__T.saveStage(String(fx.id), 'talk');
          return out;
        }""")
        upd4 = STATE["updates"][n0:]
        check(len(upd4) == 4, "V4-1 네 경로 모두 update 1회씩 기록", len(upd4))
        check(all("[진행]예약확정" in (u.get("memo") or "") for u in upd4[:2]),
              "V4-2 (a) 오늘 연락함 · (b) 비명시 'talk' push → [진행]예약확정 유지", [u.get("memo", "")[:60] for u in upd4[:2]])
        check("[진행]설치 완료" in (upd4[2].get("memo") or "") and upd4[2].get("status") == "done",
              "V4-3 (c) 설치 완료 건 비명시 'talk' → [진행]설치 완료 · status done 유지", (upd4[2].get("memo") or "")[:80])
        check("[진행]상담중" in (upd4[3].get("memo") or "") and upd4[3].get("status") == "contacted",
              "V4-4 (d) 명시적 saveStage('talk') → [진행]상담중 · status contacted (사용자가 고른 변경만 허용)", (upd4[3].get("memo") or "")[:80])
        # 되돌리기 — 명시적 예약확정 복구 + 렌더
        pgB.evaluate("""async () => { const fx = window.__T.state.quotes.find(x => x.customer_name === '박예약'); await window.__T.saveStage(String(fx.id), 'reserved'); window.__T.renderTodayTab(); }""")
        pgB.wait_for_timeout(500)
        cardsB2 = {c["id"]: c for c in cards_info(pgB)}
        check(Q_FIXED in cardsB2 and cardsB2[Q_FIXED]["stage"] == "예약확정", "V4-5 명시적 예약확정 복구 후 오늘 현장 카드 복귀", cardsB2.get(Q_FIXED))
        check(page_errs == [], "V4-6 콘솔 error · pageerror 0 (V1~V5 전 구간)", page_errs[:5])
        report["v4"] = [{"id": u.get("id"), "status": u.get("status"), "memo": (u.get("memo") or "")[:120]} for u in upd4]

        # =====================================================================
        # PAGE C — 기준선(origin/main #568) 대비 전후 재현
        # =====================================================================
        print("\n== V3. 기준선(origin/main = #568) 전후 비교 — 같은 모의 데이터·같은 저장 ==")
        PIPE_OLD = {Q_FIXED: {"stage": "talk", "at": "2026-12-31T00:00:00.000Z"}}   # 서버(09:30 KST)보다 오래된 기기 캐시 talk
        ctxC, pgC = open_page(br, 390, 844, [Q_FIXED_ROW, Q_DONE_ROW, Q_HIDDEN_ROW], PIPE_OLD, path="/admin-base.html", store=STATE_BASE)
        bc0 = {c["id"]: c for c in cards_info(pgC)}
        check(Q_FIXED in bc0 and bc0[Q_FIXED]["stage"] == "예약확정", "V3-1 기준선 — 이 시점엔 카드 보임(서버 최신 우선)", list(bc0.keys()))
        pgC.evaluate("""async () => { const fx = window.__T.state.quotes.find(x => x.customer_name === '박예약'); await window.__T.markContactToday(fx); }""")
        pgC.wait_for_timeout(500)
        blast = STATE_BASE["updates"][-1] if STATE_BASE["updates"] else {}
        check("[진행]상담중" in (blast.get("memo") or "") and "[진행]예약확정" not in (blast.get("memo") or ""),
              "V3-2 기준선(#568) — ‘오늘 연락함’ 저장(setPipe→stageOf)이 [진행]상담중으로 덮어씀 (P0 같은 뿌리 재현)", (blast.get("memo") or "")[:200])
        ctxC.close()

        BASE_MAIN = {"quotes": [Q_FIXED_ROW, Q_DONE_ROW, Q_HIDDEN_ROW], "calls": [], "updates": [], "statuses": []}
        ctxC2, pgC2 = open_page(br, 390, 844, [Q_FIXED_ROW, Q_DONE_ROW, Q_HIDDEN_ROW], PIPE_MAIN, path="/admin-base.html", store=BASE_MAIN)
        bc2 = {c["id"]: c for c in cards_info(pgC2)}
        check(Q_FIXED not in bc2, "V3-3 기준선 — 기기 캐시 at 이 더 최신이면 서버 예약확정 무시하고 박예약 카드 증발(오늘 현장 누락 증상)", list(bc2.keys()))
        ctxC2.close()

        NEW_OLD = {"quotes": [Q_FIXED_ROW, Q_DONE_ROW, Q_HIDDEN_ROW], "calls": [], "updates": [], "statuses": []}
        ctxC3, pgC3 = open_page(br, 390, 844, [Q_FIXED_ROW, Q_DONE_ROW, Q_HIDDEN_ROW], PIPE_OLD, store=NEW_OLD)
        pgC3.evaluate("""async () => { const fx = window.__T.state.quotes.find(x => x.customer_name === '박예약'); await window.__T.markContactToday(fx); }""")
        pgC3.wait_for_timeout(500)
        nlast = NEW_OLD["updates"][-1] if NEW_OLD["updates"] else {}
        check("[진행]예약확정" in (nlast.get("memo") or "") and "[진행]상담중" not in (nlast.get("memo") or ""),
              "V3-4 새 코드 — 같은 조건(같은 모의 데이터·같은 저장)에서 [진행]예약확정 유지 + 카드 유지", (nlast.get("memo") or "")[:200])
        ctxC3.close()
        report["v3_before_after"] = {"base_memo": (blast.get("memo") or "")[:200], "new_memo": (nlast.get("memo") or "")[:200],
                                     "base_cards_at_newer_pipe": list(bc2.keys()), "new_cards": list(cardsB.keys())}

        # =====================================================================
        # PAGE D — 390×844 : 숨김만 있는 날 (보이는 오늘 현장 0건) — 배너 [상담중·신규] 2건 + 빈 상태 + 탭 이동
        # =====================================================================
        print("\n== V5-b. 보이는 오늘 현장 0건 — 배너 2건([상담중·신규]) · 빈 상태 · [신규설치에서 보기 →] ==")
        ctxD, pgD = open_page(br, 390, 844, [Q_HIDDEN_ROW, Q_NEW_ROW], PIPE_EMPTY)
        bd = banner_info(pgD)
        check(bd is not None and "오늘 날짜인데 [상담중·신규]로 숨겨진 현장 2건" in (bd["txt"] or ""),
              "V5b-1 배너 문구 — ‘오늘 날짜인데 [상담중·신규]로 숨겨진 현장 2건 · 바로 보기’", bd and bd["txt"])
        empty = pgD.evaluate("() => (document.querySelector('.td-empty') || {}).innerText || ''")
        sub = pgD.evaluate("() => (document.querySelector('.td-sub') || {}).innerText || ''")
        check("빠져 있습니다" in empty and "바로 보기" in empty and "2건이" in sub,
              "V5b-2 빈 상태·헤더 부제 — 숨겨진 현장 2건 안내(모순 문구 제거)", {"empty": empty[:120], "sub": sub})
        cardD = cards_info(pgD)
        liveD = [c for c in cardD if c["id"] != "manual"]
        check(len(liveD) == 0 and any(c["id"] == "manual" for c in cardD),
              "V5b-3 보이는 오늘 현장 카드 0장(빈 상태 → 직접 입력 카드만)", [c["id"] for c in cardD])
        pgD.screenshot(path=shot("hidden-only-390.png"), full_page=False)
        pgD.locator("[data-td-hidden-toggle]").click()
        pgD.wait_for_timeout(350)
        bd2 = banner_info(pgD)
        check(bd2 and len(bd2["rows"]) == 2 and bd2["rows"][0]["id"] == Q_HIDDEN and bd2["rows"][1]["id"] == Q_NEW,
              "V5b-4 펼침 2행 — 시간순 정렬(정상담 10:00 → 최신규 11:30)", bd2 and [r["id"] for r in bd2["rows"]])
        # 복구: 정상담만 → 카드 1장 + 배너 1건 [신규]
        pgD.locator('[data-td-hide-fix="%s"]' % Q_HIDDEN).click()
        pgD.wait_for_timeout(900)
        bd3 = banner_info(pgD)
        cD = cards_info(pgD)
        check(len(cD) == 1 and cD[0]["id"] == Q_HIDDEN and cD[0]["stage"] == "예약확정", "V5b-5 정상담 복구 → 오늘 현장 카드 1장 등장", cD)
        check(bd3 and "오늘 날짜인데 [신규]로 숨겨진 현장 1건" in (bd3["txt"] or ""), "V5b-6 배너 — 남은 숨김 [신규] 1건으로 갱신", bd3 and bd3["txt"])
        # [신규설치에서 보기 →] → 신규설치 탭 + 그 카드 펼침
        pgD.locator('[data-td-hide-goto="%s"]' % Q_NEW).click()
        pgD.wait_for_timeout(700)
        nav = pgD.evaluate("() => window.__T.state.nav")
        focused = pgD.evaluate("""() => { const el = document.querySelector('[data-cid="%s"]'); return el ? {found: true, txt: (el.innerText || '').replace(/\\s+/g, ' ').slice(0, 60), detailsOpen: !!el.querySelector('details[open]')} : {found: false}; }""" % Q_NEW)
        check(nav == "newbooth" and focused.get("found") and "최신규" in focused.get("txt", ""),
              "V5b-7 [신규설치에서 보기 →] → 신규설치 탭 이동 + 최신규 카드 펼침", {"nav": nav, "focused": focused})
        ovD = overflow(pgD)
        check(ovD["sw"] == ovD["iw"] and not ovD["bad"], "V5b-8 390px 넘침 0", ovD)
        ctxD.close()

        # =====================================================================
        # PAGE E — 360×800 레이아웃 + 금액 저장 가드
        # =====================================================================
        print("\n== V6-a. 360px 레이아웃 · 터치 44px · 가드 ==")
        ctxE, pgE = open_page(br, 360, 800, [Q_FIXED_ROW, Q_DONE_ROW, Q_HIDDEN_ROW], PIPE_MAIN)
        ovE0 = overflow(pgE)
        check(ovE0["sw"] == ovE0["iw"] and not ovE0["bad"], "V6a-1 360px 가로 넘침 0", ovE0)
        bE = banner_info(pgE)
        check(bE and "오늘 날짜인데 [상담중]으로 숨겨진 현장 1건" in bE["txt"] and bE["btn"]["h"] >= 44,
              "V6a-2 360px 배너 — 문구 유지 · [바로 보기] 44px+", bE)
        pgE.screenshot(path=shot("today-banner-360.png"), full_page=False)
        pgE.locator("[data-td-hidden-toggle]").click()
        pgE.wait_for_timeout(350)
        bE2 = banner_info(pgE)
        ovE1 = overflow(pgE)
        check(bE2 and len(bE2["rows"]) == 1 and ovE1["sw"] == ovE1["iw"] and not ovE1["bad"],
              "V6a-3 360px 펼침 — 행 줄바꿈 정상 · 가로 넘침 0", {"ov": ovE1, "rows": bE2 and len(bE2["rows"])})
        rowE = bE2["rows"][0]
        check(rowE["fix"]["h"] >= 44 and rowE["more"]["h"] >= 44 and rowE["fix"]["w"] >= 44 and rowE["more"]["w"] >= 44,
              "V6a-4 360px 행 버튼 — [복구]·[에서 보기] 모두 44×44px+", rowE)
        pgE.screenshot(path=shot("today-banner-open-360.png"), full_page=True)
        # 금액 저장 가드 (360)
        pgE.locator('[data-td-hidden-toggle]').click()
        pgE.wait_for_timeout(250)
        pgE.locator('[data-td-card="%s"] .td-medit-open' % Q_FIXED).click()
        pgE.wait_for_timeout(300)
        pgE.fill('[data-td-medit-box] [data-td-me="total"]', "1,250,000")
        pgE.fill('[data-td-medit-box] [data-td-me="deposit"]', "300,000")
        pgE.wait_for_timeout(120)
        pgE.locator('[data-td-me-save="%s"]' % Q_FIXED).click()
        pgE.wait_for_timeout(900)
        uE = STATE["updates"][-1] if STATE["updates"] else {}
        cardsE = {c["id"]: c for c in cards_info(pgE)}
        check("[진행]예약확정" in (uE.get("memo") or "") and Q_FIXED in cardsE and cardsE[Q_FIXED]["stage"] == "예약확정",
              "V6a-5 360px 금액 저장 — [진행]예약확정 유지 + 카드 유지", (uE.get("memo") or "")[:120])
        ctxE.close()

        # =====================================================================
        # PAGE F — 1440×900 레이아웃 + 배너 + 금액 저장 가드 + 회귀
        # =====================================================================
        print("\n== V6-b. 1440px 레이아웃 · 회귀(#566·#568) ==")
        ctxF, pgF = open_page(br, 1440, 900, [Q_FIXED_ROW, Q_DONE_ROW, Q_HIDDEN_ROW], PIPE_MAIN, mobile=False)
        ovF0 = overflow(pgF)
        check(ovF0["sw"] == ovF0["iw"] and not ovF0["bad"], "V6b-1 1440px 가로 넘침 0", ovF0)
        bF = banner_info(pgF)
        check(bF and "오늘 날짜인데 [상담중]으로 숨겨진 현장 1건" in bF["txt"] and bF["btn"]["h"] >= 44 and bF["h"] < 80,
              "V6b-2 1440px 배너 — 한 줄(높이 80 미만) · 문구 유지", bF)
        pgF.screenshot(path=shot("today-banner-1440.png"), full_page=False)
        pgF.locator("[data-td-hidden-toggle]").click()
        pgF.wait_for_timeout(350)
        bF2 = banner_info(pgF)
        check(bF2 and len(bF2["rows"]) == 1 and bF2["rows"][0]["fix"]["h"] >= 44, "V6b-3 1440px 펼침 1행 · 복구 버튼 44px+", bF2 and bF2["rows"][0])
        # 금액 저장 가드(1440)
        pgF.locator('[data-td-hidden-toggle]').click()
        pgF.wait_for_timeout(250)
        pgF.locator('[data-td-card="%s"] .td-medit-open' % Q_FIXED).click()
        pgF.wait_for_timeout(300)
        pgF.fill('[data-td-medit-box] [data-td-me="total"]', "1,300,000")
        pgF.fill('[data-td-medit-box] [data-td-me="deposit"]', "300,000")
        pgF.wait_for_timeout(120)
        pgF.locator('[data-td-me-save="%s"]' % Q_FIXED).click()
        pgF.wait_for_timeout(900)
        uF = STATE["updates"][-1] if STATE["updates"] else {}
        cardsF = {c["id"]: c for c in cards_info(pgF)}
        check("[진행]예약확정" in (uF.get("memo") or "") and Q_FIXED in cardsF and cardsF[Q_FIXED]["stage"] == "예약확정",
              "V6b-4 1440px 금액 저장 — [진행]예약확정 유지 + 카드 유지", (uF.get("memo") or "")[:120])

        print("\n== V7. #566·#568 회귀 ==")
        cf = cardsF.get(Q_FIXED, {})
        check(cf.get("tabs") == ["💳 카드결제", "🧾 현금영수증", "📄 세금계산서"] and all(h >= 44 for h in cf.get("tabH", [])),
              "V7-1 결제·증빙 3탭 유지 — 라벨 3개 · 44px+", cf.get("tabs"))
        cd = cardsF.get(Q_DONE, {})
        check(bool(cd.get("maps")) and all(m["h"] >= 44 for m in cd.get("maps", [])),
              "V7-2 주소 카드 네이버 지도 버튼 44px+ 유지(#568)", cd.get("maps"))
        norm = pgF.evaluate("() => [window.__T.normalizeMapQuery('부산시 해운대구 우동2로 32번길 43-9'), window.__T.normalizeMapQuery('서울 강서구 567-8'), window.__T.normalizeMapQuery('인천시 연수구 ○○로 66')]")
        check(norm == ["부산광역시 해운대구 우동2로 32번길 43-9", "서울특별시 강서구 567-8", "인천광역시 연수구 ○○로 66"],
              "V7-3 normalizeMapQuery 유지(#568)", norm)
        check(page_errs == [], "V7-4 전 구간 콘솔 error · pageerror 0", page_errs[:5])
        report["v6_7"] = {"banner_1440": bF, "cards_1440": list(cardsF.keys()), "norm": norm}
        ctxF.close()

        ctxA.close()
        ctxB.close()
        ctxE.close()
        br.close()

    srv.shutdown()
    report["pass"] = ok
    report["fails"] = fails
    report["page_errs"] = page_errs
    (out / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n== RESULT ==  PASS %d / FAIL %d" % (ok, len(fails)))
    for f in fails:
        print("  FAIL:", f[:200])
    sys.exit(0 if not fails else 1)


if __name__ == "__main__":
    main()

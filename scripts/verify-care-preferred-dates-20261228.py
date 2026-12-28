#!/usr/bin/env python3
"""care-beta — 설치 희망일 1~3순위 입력 + 01 스탠다드 썸네일/하단 바 문구 정리 (2026-12-28).

대표님 승인(2026-12-28 15:22 [#54927]) — 대표님 일정·예약 달력은 절대 공개하지 않고,
고객이 원하는 설치 희망일 1·2·3순위(날짜 + 오전/오후/무관)만 적어 보내면 최종 날짜는 대표님이 확정한다.
같은 날 실기기 캡처 지시([#55045]·[#55060]) — 01 스탠다드 추천 카드 썸네일(좌측 포인트 1면 라인타공 + 우측 통 아트보드)과
하단 바 조합 문구(01 스탠다드 · 02 투톤 · 03 시그니처)도 함께 검증한다.

verify-care-pay-rcpt-20261227.py 의 모의 Supabase/서버 하네스를 그대로 재사용한다(실제 DB 쓰기 0 · 가명 고객A).

  A) 390×844 — 설치 희망일 1~3순위 입력 → 최종 확인 시트 요약 → SMS 문자 본문에 정확히 포함
     · 1·2·3순위 날짜 + 시간대 칩(오전/오후/무관) → 결과 링크(?r=) s.pd
     · 2순위 비움(1·3순위만) → 빈 순위 생략 · 2·3순위 비움(1순위만) → 정상 진행 · 전부 비움 → 안내문 + 정상 진행
     · 과거 날짜 거부(min = 내일) · 새로고침 후 선택 유지 · 트림 변경 후에도 희망일 유지
  B) 390×664(인앱) · 1440×900(데스크톱) — 날짜 입력·칩 줄바꿈/넘침 0 · 터치 44px+ · sticky 3D 정상
  C) 이미 admin.html [설치일] 확정된 고객 — 입력 폼 숨김 · 「확정 설치일: 2027. 1. 5 (화)」 배지 · 시트/SMS 도 확정일
  D) 기존 회귀 0 — 1,062 × 1,762 실사용 내경 · PRESETS 12종 · BEST 배지 · 02 투톤 썸네일 하단 색 ·
     03 시그니처 +120,000원 · 01/02/03 썸네일 구분 · 하단 바 문구 · sticky 3D · 구형 결과 코드(pd 없음) 하위 호환
  E) options.html — 01 스탠다드 썸네일(pr-board.one) · 하단 바 문구 동일
  F) copy-guard --strict 0건 · 콘솔 오류 0
  G) 스크린샷 — dates-form-390.png · dates-confirm-390.png · standard-thumb-390.png (+ locked-390 · 1440)

사용:
    python3 scripts/verify-care-preferred-dates-20261228.py --shots /workspace/shots/care-preferred-dates-20261228
"""
import argparse
import base64
import datetime
import functools
import http.server
import json
import os
import socketserver
import subprocess
import sys
import threading
import time
from urllib.parse import unquote, urlparse, parse_qs
from zoneinfo import ZoneInfo

LIB_CANDIDATES = [
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib) and _lib not in os.environ.get("LD_LIBRARY_PATH", ""):
        os.environ["LD_LIBRARY_PATH"] = _lib + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
if os.path.isdir("/workspace/.libs/lib/x86_64-linux-gnu"):
    os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/usr/lib/x86_64-linux-gnu:/workspace/.libs/lib/x86_64-linux-gnu"

from playwright.sync_api import sync_playwright  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PORT = int(os.environ.get("BEO_CARE_PD_PORT", "8894"))
SHOTS_DEFAULT = "/workspace/shots/care-preferred-dates-20261228"

CASE_NAME = "고객A"
CASE_P4 = "0000"
CONTRACT_ID = "20261228-PD01"
TOKEN_NODATE = "a" * 32
TOKEN_DATED = "b" * 32
Q_NODATE = "aaaa1111-2222-3333-4444-555566667777"
Q_DATED = "bbbb2222-3333-4444-5555-666677778888"
HEADER_H = 58
STUCK_TOL = 1.5

WD_KR = ["월", "화", "수", "목", "금", "토", "일"]  # python weekday(): 월=0
WD_KR_SUN0 = ["일", "월", "화", "수", "목", "금", "토"]
HELPER_NOTE = "적어 주신 1~3순위 중 제작·팀 일정을 확인해 확정 날짜를 문자로 안내해 드립니다."


def kst_today():
    return datetime.datetime.now(ZoneInfo("Asia/Seoul")).date()


def d_off(days):
    return (kst_today() + datetime.timedelta(days=days)).isoformat()


def fmt_short(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.year}.{d.month:02d}.{d.day:02d} ({WD_KR_SUN0[(d.weekday() + 1) % 7]})"


def pd_short(iso, tlabel):
    d = datetime.date.fromisoformat(iso)
    return f"{d.month}/{d.day}({WD_KR_SUN0[(d.weekday() + 1) % 7]}) {tlabel}"


BASE_CASE = {"id": CONTRACT_ID, "n": CASE_NAME, "g": "single", "w": 1300, "d": 2000, "h": 1750, "dw": 600,
             "ds": "front", "da": "left", "hg": "right", "df": 1,
             "amt": 3200000, "dp": 1600000, "bl": 1600000, "dep": 1, "dd": "2026-12-27", "m": "",
             "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}}


def b64u(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def contract_code(**kw):
    c = {"v": 1, "t": "c"}
    c.update(BASE_CASE)
    c.update(kw)
    return b64u(c)


def order_of(token_kind):
    base = {
        "order_no": "BEO 2026.12.28",
        "name": CASE_NAME,
        "phone_masked": "010-****-0000",
        "created_at": "2026-12-28T05:10:00+00:00",
        "status": "reserved",
        "booth_type": "슈퍼싱글",
        "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1300, "depth_mm": 2000, "height_mm": 1750,
        "region": "테스트시 테스트구", "floor": "5층", "elevator": "없음",
        "desired_date": "",
        "sim": {},
        "link_3d": "",
        "phone_checked": True,
    }
    if token_kind == "dated":
        base["memo"] = ("[진행] 예약확정\n[설치일] 2027-01-05 오전\n"
                        "[금액] 공급가액 2,909,091 · 합계 3,200,000 · 계약금 640,000\n"
                        "[결제·증빙] 계좌입금\n[케어1] 2026-12-25 15:00\n[케어2] 2026-12-28 10:20")
    else:
        base["memo"] = ("[진행] 예약확정\n"
                        "[금액] 공급가액 2,909,091 · 합계 3,200,000 · 계약금 640,000\n"
                        "[결제·증빙] 계좌입금\n[케어1] 2026-12-28 10:20")
    return base


ORDERS = {"nodate": order_of("nodate"), "dated": order_of("dated")}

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
            if "/rest/v1/rpc/get_customer_care" in u:
                p4 = str(payload.get("p_phone4") or "")
                tok = str(payload.get("p_token") or "")
                kind = "dated" if tok == TOKEN_DATED else ("nodate" if tok == TOKEN_NODATE else "")
                if not kind:
                    data = {"ok": False, "error": "not_found"}
                elif not p4:
                    data = {"ok": False, "error": "need_phone4"}
                elif p4 != CASE_P4:
                    data = {"ok": False, "error": "bad_phone4"}
                else:
                    data = {"ok": True, "order": ORDERS[kind], "inquiries": []}
                route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
                rec["supabase"].append("get_customer_care")
                return
            route.fulfill(status=200, content_type="application/json", body="{}")
            return
        rec["blocked"].append(u[:120])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


INIT_JS = """
try {
  var c = navigator.clipboard;
  if (c && c.writeText) {
    Object.defineProperty(c, 'writeText', { configurable: true, value: function (t) { window.__lastCopy = String(t); return Promise.resolve(); } });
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


def open_client(browser, url, vw=390, vh=844):
    ctx, pg, rec = new_page(browser, vw, vh)
    pg.goto(url, wait_until="load")
    time.sleep(0.4)
    if pg.locator("#p4").count():
        pg.fill("#p4", CASE_P4)
        pg.click("#p4go")
    time.sleep(1.2)
    return ctx, pg, rec


# ---------------------------------------------------------------
# H) care-admin — 설치 희망일 1~3순위 1탭 승인 (2026-12-29)
# ---------------------------------------------------------------
H_QID = "cccc3333-4444-5555-6666-777788889999"
H_MEMO = ("[등급] 슈퍼싱글\n"
          "[규격] 1,300 × 2,000 · 외고 1,800 · 문 폭 600\n"
          "[진행]예약확정\n"
          "[문] 정면 · 좌경첩 · 좌측 구석\n"
          "[금액]공급가액 2,909,091 / 부가세 290,909 / 합계 3,200,000 / 계약금 1,600,000\n"
          "[결제·증빙] 카드결제\n"
          "[케어1] 2026-12-28 10:20")


def admin_quote():
    return {"id": H_QID, "customer_name": "고객A", "customer_phone": "010-0000-0000",
            "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
            "width_mm": 1300, "depth_mm": 2000, "height_mm": 1800,
            "from_region": "신규설치", "from_floor": "", "from_elevator": None,
            "to_region": "서울시 모의구 샘플동", "to_floor": "", "to_elevator": "있음",
            "status": "contacted", "photos": [], "desired_date": None, "date_flexible": True,
            "created_at": "2026-12-27T09:15:15.736705+00:00",
            "updated_at": "2026-12-28T13:25:08.079909+00:00", "memo": H_MEMO}


def make_admin_route(rec, hst):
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
            if "/rest/v1/rpc/relocation_admin" in u:
                act = payload.get("p_action")
                if act == "list":
                    data = {"ok": True, "quotes": hst["quotes"]}
                elif act == "update":
                    pl = payload.get("p_payload") or {}
                    hst["updates"].append(pl)
                    data = {"ok": True, "id": pl.get("id")}
                else:
                    data = {"ok": True}
                route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
                return
            if "/rest/v1/rpc/care_admin" in u:
                act = payload.get("p_action")
                if act == "state":
                    data = {"ok": True, "orders": [{"id": H_QID, "token": "c" * 32}]}
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": []}
                else:
                    data = {"ok": True}
                route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
                return
            route.fulfill(status=200, content_type="application/json", body="{}")
            return
        rec["blocked"].append(u[:120])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


def new_admin_page(browser, hst, vw=390, vh=844):
    rec = {"console": [], "pageerror": [], "blocked": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','test-admin-key');}catch(e){}")
    page = ctx.new_page()
    page.on("console", lambda m: rec["console"].append(m.text[:300]) if m.type == "error" else None)
    page.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:300]))
    page.route("**/*", make_admin_route(rec, hst))
    return ctx, page, rec


def wait_updates(hst, n, secs=3.0):
    t0 = time.time()
    while time.time() - t0 < secs:
        if len(hst["updates"]) >= n:
            return True
        time.sleep(0.1)
    return len(hst["updates"]) >= n


def code_of(url):
    q = parse_qs(urlparse(url).query)
    return (q.get("r") or q.get("c") or [""])[0]


def sms_body_of(href):
    """sms:01030015906?&body=... → 디코드한 본문"""
    i = href.find("body=")
    if i < 0:
        return ""
    return unquote(href[i + 5:])


def pd_line(entries):
    return " · ".join(f"{i}) {txt}" for i, txt in entries)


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
    ccode = contract_code()
    url_nodate = base + "care-beta.html?token=" + TOKEN_NODATE + "&c=" + ccode
    url_dated = base + "care-beta.html?token=" + TOKEN_DATED + "&c=" + ccode

    d1, d2, d3 = d_off(15), d_off(17), d_off(19)
    yesterday = d_off(-1)
    tomorrow = d_off(1)
    e1 = (1, pd_short(d1, "오전"))
    e2 = (2, pd_short(d2, "오후"))
    e3 = (3, pd_short(d3, "무관"))
    line123 = pd_line([e1, e2, e3])

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])

        # ============================================================
        # A) 390×844 — 설치 희망일 1~3순위 입력 → 확인 시트 → SMS
        # ============================================================
        ctx, pg, rec = open_client(browser, url_nodate, 390, 844)
        pg.wait_for_selector("#aiDatesSection", timeout=8000)
        sec = pg.locator("#aiDatesSection")
        info = pg.evaluate("""() => {
          const s = document.querySelector('#aiDatesSection');
          if (!s) return null;
          const rows = Array.from(s.querySelectorAll('.aidate-row'));
          return {
            locked: s.getAttribute('data-dates-locked'),
            prevId: s.previousElementSibling ? s.previousElementSibling.id : '',
            eyebrow: (s.querySelector('.aiceyebrow') || {}).textContent || '',
            h2: (s.querySelector('.aic-h') || {}).textContent || '',
            note: ((s.querySelector('#aiDatesNote') || {}).innerText || '').trim(),
            text: s.innerText,
            rows: rows.length,
            inputs: s.querySelectorAll('input[type="date"]').length,
            min: rows.length ? rows[0].querySelector('input[type="date"]').getAttribute('min') : '',
            chips: rows.map(r => Array.from(r.querySelectorAll('.aidate-chip')).map(c => ({ t: c.textContent.trim(), p: c.getAttribute('aria-pressed'), v: c.getAttribute('data-v') }))),
            vals: Array.from(s.querySelectorAll('input[type="date"]')).map(i => i.value),
            rankLabels: rows.map(r => (r.querySelector('.aidate-rank') || {}).innerText || ''),
          };
        }""")
        check("A1[390×844] 설치 희망일 섹션 — 결제·증빙(STEP 04) 바로 다음 입력 카드 (STEP 05 · 설치 희망일 · 1~3순위 3행)",
              info and info["prevId"] in ("aiPaySection", "aiPaidNote") and "STEP 05" in info["eyebrow"] and "설치 희망일" in info["h2"]
              and info["rows"] == 3 and info["inputs"] == 3 and info["locked"] is None,
              json.dumps(info, ensure_ascii=False)[:260] if info else "no section")
        check("A2 1순위=권장 · 2·3순위=선택 라벨 · 시간대 칩 3개(오전/오후/무관) × 3행 · 보조 안내 1줄",
              info and "1순위" in info["rankLabels"][0] and "권장" in info["rankLabels"][0]
              and "2순위" in info["rankLabels"][1] and "선택" in info["rankLabels"][1]
              and "3순위" in info["rankLabels"][2] and "선택" in info["rankLabels"][2]
              and all([c["t"] for c in info["chips"][i]] == ["오전", "오후", "무관"] for i in range(3))
              and HELPER_NOTE in info["note"],
              json.dumps({"ranks": info["rankLabels"], "note": info["note"], "chips0": info["chips"][0]}, ensure_ascii=False)[:260])
        check("A3 날짜 min = 내일(오늘+1일) — 과거·당일 선택 방지 · 초기값 빈 값",
              info and info["min"] == tomorrow and all(v == "" for v in info["vals"]),
              f"min={info['min'] if info else ''} expect={tomorrow}")

        # 과거 날짜 거부 — 어제를 강제로 넣으면 비워지고 저장되지 않는다
        pg.evaluate("""(v) => {
          const i = document.querySelector('#aiPd1');
          i.value = v; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true }));
        }""", yesterday)
        time.sleep(0.25)
        rej = pg.evaluate("""() => {
          const s = window.BEOCareAllIn ? null : null;
          const i = document.querySelector('#aiPd1');
          const raw = JSON.parse(localStorage.getItem('beo-opt-sel-v1:' + %s) || '{}');
          return { val: i.value, stored: raw && raw.sel ? raw.sel.pd : null, toast: (document.getElementById('aiToast') || {}).textContent || '' };
        }""" % json.dumps(CONTRACT_ID))
        check("A4 과거 날짜(어제) 거부 — 입력 비움 · 저장값 빈 값 · 안내 토스트",
              rej["val"] == "" and (rej["stored"] is None or rej["stored"][0]["d"] == "") and "날짜" in rej["toast"],
              json.dumps(rej, ensure_ascii=False)[:220])

        # 1·2·3순위 입력 + 시간대 칩
        pg.fill("#aiPd1", d1)
        pg.click('.aidate-chip[data-v="1:am"]')
        time.sleep(0.2)
        pg.fill("#aiPd2", d2)
        pg.click('.aidate-chip[data-v="2:pm"]')
        time.sleep(0.2)
        pg.fill("#aiPd3", d3)
        # 3순위는 기본 '무관' 그대로 — 다시 눌러 선택 확인
        pg.click('.aidate-chip[data-v="3:any"]')
        time.sleep(0.25)
        state = pg.evaluate("""() => {
          const s = document.querySelector('#aiDatesSection');
          return {
            vals: Array.from(s.querySelectorAll('input[type="date"]')).map(i => i.value),
            pressed: Array.from(s.querySelectorAll('.aidate-chip[aria-pressed="true"]')).map(b => b.getAttribute('data-v')),
            stored: (JSON.parse(localStorage.getItem('beo-opt-sel-v1:' + %s) || '{}').sel || {}).pd || null,
            toast: (document.getElementById('aiToast') || {}).textContent || '',
          };
        }""" % json.dumps(CONTRACT_ID))
        check("A5 1·2·3순위 날짜 + 시간대(오전/오후/무관) 입력 — 칩 선택 상태 · 로컬 저장 s.pd 3칸",
              state["vals"] == [d1, d2, d3] and set(state["pressed"]) == {"1:am", "2:pm", "3:any"}
              and state["stored"] == [{"d": d1, "t": "am"}, {"d": d2, "t": "pm"}, {"d": d3, "t": "any"}],
              json.dumps(state, ensure_ascii=False)[:300])

        # 스크린샷 1 — 입력 카드 (390) — sticky 3D 아래로 날짜 카드가 온전히 보이게 스크롤
        pg.evaluate("""() => { const el = document.querySelector('#aiDatesSection'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 380); }""")
        time.sleep(0.5)
        pg.screenshot(path=shot("dates-form-390.png"))

        # 트림을 바꿔도 희망일이 유지된다
        pg.click('[data-act="fin"][data-v="art"]')
        time.sleep(0.3)
        kept_art = pg.evaluate("() => Array.from(document.querySelectorAll('#aiDatesSection input[type=date]')).map(i => i.value)")
        pg.click('[data-act="fin"][data-v="off"]')
        time.sleep(0.3)
        kept_off = pg.evaluate("() => Array.from(document.querySelectorAll('#aiDatesSection input[type=date]')).map(i => i.value)")
        check("A6 트림(02 투톤 → 01 스탠다드) 변경 후에도 희망일 3칸 유지",
              kept_art == [d1, d2, d3] and kept_off == [d1, d2, d3],
              f"art={kept_art} off={kept_off}")

        # 최종 확인 시트
        pg.click("#aiBtnDone")
        pg.wait_for_selector("#aiSheet:not([hidden])", timeout=4000)
        time.sleep(0.35)
        sheet = pg.evaluate("""() => {
          const s = document.querySelector('#aiSheetIn');
          const pd = document.querySelector('#aiSheetPdVal');
          const a = s.querySelector('a[data-allin-sms="1"]');
          const url = document.querySelector('#aiSheetUrl');
          return {
            hasBlock: !!document.querySelector('#aiSheetDates'),
            pdText: pd ? pd.textContent : '',
            blockText: (document.querySelector('#aiSheetDates') || {}).innerText || '',
            smsHref: a ? a.getAttribute('href') : '',
            url: url ? url.value : '',
            checks: s.querySelectorAll('[data-conf]').length,
          };
        }""")
        sms_body = sms_body_of(sheet["smsHref"])
        expect_line = "설치 희망: " + line123
        check("A7 최종 확인 시트 — 「설치 희망일」 블록에 1~3순위 요약 정확히 표시 · 안내 1줄",
              sheet["hasBlock"] and sheet["pdText"] == line123
              and "설치 희망" in sheet["blockText"]
              and HELPER_NOTE in sheet["blockText"].replace("\n", " "),
              f"pd={sheet['pdText']!r} block={sheet['blockText'][:140]!r}")
        check("A8 SMS 문자 본문 — 「설치 희망: " + line123 + "」 정확히 포함 (예: 1) 1/12(화) 오전 · 2) … 형식)",
              expect_line in sms_body and "[베오방음]" in sms_body,
              sms_body.replace("\n", " | ")[:260])
        rcode = code_of(sheet["url"])
        dec = pg.evaluate("""(code) => {
          const d = BEOOption.decode(code);
          return d ? { kind: d.kind, pd: d.sel.pd, line: BEOOption.pdLine(d.sel) } : null;
        }""", rcode)
        check("A9 결과 링크(?r=) 디코드 — s.pd = 3칸(오전/오후/무관) · pdLine 일치",
              dec and dec["kind"] == "result" and dec["pd"] == [{"d": d1, "t": "am"}, {"d": d2, "t": "pm"}, {"d": d3, "t": "any"}]
              and dec["line"] == line123,
              json.dumps(dec, ensure_ascii=False)[:240])

        # 스크린샷 2 — 확인 시트 (희망일 블록이 보이게 스크롤)
        pg.locator("#aiSheetDates").scroll_into_view_if_needed()
        time.sleep(0.4)
        pg.screenshot(path=shot("dates-confirm-390.png"))

        # A10) 2순위 비움 → 빈 순위 생략
        pg.click('#aiSheet button[data-aisheet="close"]')
        time.sleep(0.25)
        pg.evaluate("""() => {
          const i = document.querySelector('#aiPd2');
          i.value = ''; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true }));
        }""")
        time.sleep(0.2)
        pg.click("#aiBtnDone")
        pg.wait_for_selector("#aiSheet:not([hidden])", timeout=4000)
        time.sleep(0.25)
        s13 = pg.evaluate("""() => ({
          pd: (document.querySelector('#aiSheetPdVal') || {}).textContent || '',
          sms: (document.querySelector('#aiSheetIn a[data-allin-sms="1"]') || {}).getAttribute ? document.querySelector('#aiSheetIn a[data-allin-sms="1"]').getAttribute('href') : ''
        })""")
        line13 = pd_line([e1, e3])
        check("A10 2순위를 비움 → 확인 시트·SMS 에 빈 순위 생략(1) … · 3) …)",
              s13["pd"] == line13 and ("설치 희망: " + line13) in sms_body_of(s13["sms"]) and "2)" not in s13["pd"],
              f"pd={s13['pd']!r}")
        pg.click('#aiSheet button[data-aisheet="close"]')
        time.sleep(0.2)

        # A11) 2·3순위 비움 (1순위만) → 정상 진행
        pg.evaluate("""() => {
          for (const id of ['#aiPd2', '#aiPd3']) {
            const i = document.querySelector(id);
            i.value = ''; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true }));
          }
        }""")
        time.sleep(0.2)
        pg.click("#aiBtnDone")
        pg.wait_for_selector("#aiSheet:not([hidden])", timeout=4000)
        time.sleep(0.25)
        s1 = pg.evaluate("""() => ({
          pd: (document.querySelector('#aiSheetPdVal') || {}).textContent || '',
          sms: document.querySelector('#aiSheetIn a[data-allin-sms="1"]').getAttribute('href'),
          checks: document.querySelectorAll('#aiSheetIn [data-conf]').length
        })""")
        line1 = pd_line([e1])
        check("A11 2·3순위 비움 — 1순위만으로 시트·SMS 정상 진행 (4가지 최종 확인 유지)",
              s1["pd"] == line1 and ("설치 희망: " + line1) in sms_body_of(s1["sms"]) and s1["checks"] == 4,
              f"pd={s1['pd']!r}")
        pg.click('#aiSheet button[data-aisheet="close"]')
        time.sleep(0.2)

        # A12) 전부 비움 → 안내문 · SMS 에 설치 희망 줄 없음 · 정상 진행
        pg.evaluate("""() => {
          const i = document.querySelector('#aiPd1');
          i.value = ''; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true }));
        }""")
        time.sleep(0.2)
        pg.click("#aiBtnDone")
        pg.wait_for_selector("#aiSheet:not([hidden])", timeout=4000)
        time.sleep(0.25)
        s0 = pg.evaluate("""() => ({
          txt: (document.querySelector('#aiSheetPd') || {}).innerText || '',
          empty: !!document.querySelector('#aiSheetPd.is-empty'),
          sms: document.querySelector('#aiSheetIn a[data-allin-sms="1"]').getAttribute('href'),
          pdval: !!document.querySelector('#aiSheetPdVal')
        })""")
        check("A12 희망일 전부 비움 — 시트 안내문 표시 · SMS 에 「설치 희망」 줄 없음 · 정상 진행",
              s0["empty"] and "아직 설치 희망일을 적지 않으셨습니다" in s0["txt"]
              and "설치 희망:" not in sms_body_of(s0["sms"]) and not s0["pdval"],
              f"txt={s0['txt'][:80]!r}")
        pg.click('#aiSheet button[data-aisheet="close"]')
        time.sleep(0.2)

        # 다시 1·2·3순위 채우고 새로고침 후 유지 확인 + 결과 링크 오픈(완료 화면)
        pg.fill("#aiPd1", d1); pg.click('.aidate-chip[data-v="1:am"]'); time.sleep(0.15)
        pg.fill("#aiPd2", d2); pg.click('.aidate-chip[data-v="2:pm"]'); time.sleep(0.15)
        pg.fill("#aiPd3", d3); time.sleep(0.2)
        pg.reload(wait_until="load")
        time.sleep(1.2)
        if pg.locator("#p4").count() and pg.locator("#gate:not([hidden])").count():
            pg.fill("#p4", CASE_P4); pg.click("#p4go"); time.sleep(1.2)
        pg.wait_for_selector("#aiDatesSection", timeout=8000)
        after = pg.evaluate("""() => ({
          vals: Array.from(document.querySelectorAll('#aiDatesSection input[type=date]')).map(i => i.value),
          pressed: Array.from(document.querySelectorAll('#aiDatesSection .aidate-chip[aria-pressed="true"]')).map(b => b.getAttribute('data-v'))
        })""")
        check("A13 새로고침 후에도 1~3순위 날짜·시간대 선택 유지 (로컬 저장 복원)",
              after["vals"] == [d1, d2, d3] and set(after["pressed"]) == {"1:am", "2:pm", "3:any"},
              json.dumps(after, ensure_ascii=False))

        # 결과 링크 열기 → 제작 요청 완료 화면에 「설치 희망일」 행 표시
        pg.click("#aiBtnDone")
        pg.wait_for_selector("#aiSheet:not([hidden])", timeout=4000)
        time.sleep(0.25)
        rurl = pg.evaluate("() => document.querySelector('#aiSheetUrl').value")
        pg.click('#aiSheet button[data-aisheet="close"]')
        time.sleep(0.2)
        ctx2, pg2, rec2 = open_client(browser, rurl, 390, 844)
        pg2.wait_for_selector(".aires-badge", timeout=8000)
        res = pg2.evaluate("""() => {
          const b = document.querySelector('.ai');
          return { badge: (document.querySelector('.aires-badge') || {}).innerText || '', txt: b ? b.innerText : '',
                   sms: (document.querySelector('a[data-allin-sms="1"]') || {}).getAttribute ? document.querySelector('a[data-allin-sms="1"]').getAttribute('href') : '' };
        }""")
        check("A14 결과 링크(?r=) 완료 화면 — 「제작 요청 완료」 · 고르신 옵션표에 설치 희망일 1~3순위 표시 · 문자 초안 유지",
              "제작 요청 완료" in res["badge"] and "설치 희망일" in res["txt"] and line123 in res["txt"]
              and ("설치 희망: " + line123) in sms_body_of(res["sms"]),
              res["txt"][:160].replace("\n", " | "))
        pg2.close(); ctx2.close()

        # ============================================================
        # D) 회귀 — 내경 · PRESETS 12종 · BEST · 썸네일 · 03 시그니처 +120,000 · 하단 바 · sticky 3D
        # ============================================================
        time.sleep(0.2)
        reg = pg.evaluate("""() => {
          const O = window.BEOOption;
          const presets = O.PRESETS;
          const cards = Array.from(document.querySelectorAll('.apreset'));
          const basic = document.querySelector('.apreset[data-v="basic"]');
          const bb = basic ? basic.querySelector('.apr-board') : null;
          const side = basic ? basic.querySelector('.apr-side') : null;
          const wall = basic ? basic.querySelector('.apr-wall') : null;
          const fl = basic ? basic.querySelector('.apr-floor') : null;
          const cs = (el) => el ? getComputedStyle(el) : null;
          const innerTxt = (document.querySelector('#aiInner') || {}).innerText || '';
          const bar = (document.querySelector('#aiBarCombo') || {}).textContent || '';
          const cvs = cs(bb), cside = cs(side), cwall = cs(wall);
          return {
            presetCount: presets.length,
            presetIds: presets.map(p => p.id),
            cardCount: cards.length,
            cardFins: cards.map(c => c.getAttribute('data-fin')),
            badge: basic && basic.querySelector('.apr-badge') ? basic.querySelector('.apr-badge').textContent : '',
            one: !!(bb && bb.classList.contains('one')),
            hasSide: !!side, hasWall: !!wall, hasFloor: !!fl,
            lowInBasic: basic ? basic.querySelectorAll('.apr-low').length : -1,
            sideW: side && bb ? side.getBoundingClientRect().width / bb.getBoundingClientRect().width : -1,
            sideBg: cside ? cside.backgroundImage : '',
            sideCols: cvs ? cvs.gridTemplateColumns : '',
            wallBg: cwall ? cwall.backgroundColor : '',
            innerTxt: innerTxt,
            bar: bar,
            topCardTxt: basic ? basic.innerText.replace(/\\n/g, ' ') : ''
          };
        }""")
        check("D1 실사용 내경 1,062 × 1,762 유지 (슈퍼싱글 1,300×2,000 · 스펙 카드 #aiInner)",
              "1,062" in reg["innerTxt"] and "1,762" in reg["innerTxt"], reg["innerTxt"][:80])
        check("D2 PRESETS 12종(스탠다드 4 · 투톤 4 · 시그니처 4) · 현재 트림 01 스탠다드 추천 카드 4장",
              reg["presetCount"] == 12 and reg["cardCount"] == 4 and all(f == "off" for f in reg["cardFins"]),
              f"presets={reg['presetCount']} cards={reg['cardCount']} fins={set(reg['cardFins'])}")
        check("D3 01 스탠다드 첫 추천 카드 = BEST 배지(연베이지 × 메이플) · 썸네일 = 좌측 라인타공 1면(약 29%) + 우측 통 아트보드 + 바닥 마루 · 하단 전체 슬랫 아님",
              reg["badge"] == "BEST" and reg["one"] and reg["hasSide"] and reg["hasWall"] and reg["hasFloor"]
              and reg["lowInBasic"] == 0 and 0.25 <= reg["sideW"] <= 0.33
              and "repeating-linear-gradient" in reg["sideBg"]
              and "rgb(220, 200, 164)" in reg["wallBg"] and "rgb(224, 203, 166)" in reg["sideBg"],
              json.dumps({k: reg[k] for k in ("badge", "one", "hasSide", "hasWall", "lowInBasic", "sideW", "wallBg")}, ensure_ascii=False) + " sideBg=" + reg["sideBg"][:90])
        check("D4 하단 바 조합 문구 — 「01 스탠다드 · 연베이지 / 메이플 005」 (기본 1단 → 01 스탠다드 명칭 통일)",
              reg["bar"] == "01 스탠다드 · 연베이지 / 메이플 005", reg["bar"])

        # 02 투톤 · 03 시그니처 썸네일
        pg.click('[data-act="fin"][data-v="art"]')
        time.sleep(0.3)
        art = pg.evaluate("""() => {
          const c = document.querySelector('.apreset[data-v="twotone-white"]');
          const board = c.querySelector('.apr-board');
          const top = c.querySelector('.apr-top'), low = c.querySelector('.apr-low'), fl = c.querySelector('.apr-floor');
          return { one: board.classList.contains('one'), cls: low.className,
                   topBg: getComputedStyle(top).backgroundColor, lowBg: getComputedStyle(low).backgroundColor,
                   lowImg: getComputedStyle(low).backgroundImage, floor: !!fl, bar: document.getElementById('aiBarCombo').textContent };
        }""")
        check("D5 02 투톤 썸네일 — 상단 아트보드(화이트) / 하단 아트보드(연베이지 · background-color 보존, 슬랫 아님) · 하단 바 「02 투톤 · …」",
              (not art["one"]) and "slat" not in art["cls"] and art["topBg"] == "rgb(242, 238, 229)"
              and art["lowBg"] == "rgb(220, 200, 164)" and "repeating-linear-gradient" not in art["lowImg"]
              and art["floor"] and art["bar"].startswith("02 투톤 · "),
              json.dumps(art, ensure_ascii=False)[:240])

        pg.click('[data-act="fin"][data-v="slat"]')
        time.sleep(0.3)
        slat = pg.evaluate("""() => {
          const c = document.querySelector('.apreset[data-v="slat"]');
          const board = c.querySelector('.apr-board');
          const top = c.querySelector('.apr-top'), low = c.querySelector('.apr-low');
          const bar = document.getElementById('aiBarCombo').textContent;
          const l1 = document.getElementById('aiBarL1').innerText, l2 = document.getElementById('aiBarL2').innerText;
          return { one: board.classList.contains('one'), lowCls: low.className,
                   topBg: getComputedStyle(top).backgroundColor, lowImg: getComputedStyle(low).backgroundImage,
                   bar, l1, l2, prices: Array.from(document.querySelectorAll('.afin')).map(b => ({ v: b.getAttribute('data-v'), pr: (b.querySelector('.afin-pr') || {}).textContent || '' })) };
        }""")
        check("D6 03 시그니처 썸네일 — 상단 아트보드 / 하단 세로결 라인타공(repeating) · 하단 바 「03 시그니처 · …」 · +120,000원 → 3,320,000원",
              (not slat["one"]) and "slat" in slat["lowCls"] and slat["topBg"] == "rgb(220, 200, 164)"
              and "repeating-linear-gradient" in slat["lowImg"]
              and slat["bar"].startswith("03 시그니처 · ") and "+120,000원" in slat["l1"] and "3,320,000원" in slat["l2"]
              and any(x["v"] == "slat" and "+120,000원" in x["pr"] for x in slat["prices"]),
              json.dumps({k: slat[k] for k in ("one", "lowCls", "bar", "l1", "l2")}, ensure_ascii=False)[:240])
        pg.click('[data-act="fin"][data-v="off"]')
        time.sleep(0.25)
        # 01 스탠다드 기본 추천(BEST) 선택 상태로 되돌린 뒤 썸네일 캡처
        pg.click('.apreset[data-v="basic"]')
        time.sleep(0.3)

        # 스크린샷 3 — 01 스탠다드 썸네일 (390)
        pg.evaluate("""() => { const el = document.querySelector('#aiMoodSection .apresets'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 360); }""")
        time.sleep(0.5)
        pg.screenshot(path=shot("standard-thumb-390.png"))

        # sticky 3D 상태
        pg.locator("#aiDatesSection").scroll_into_view_if_needed()
        time.sleep(0.5)
        st = pg.evaluate("""() => {
          const c = document.querySelector('.aipvcard'); const r = c.getBoundingClientRect();
          const top = parseFloat(getComputedStyle(c).top) || 0;
          return { top: Math.round(r.top * 10) / 10, cssTop: top, h: Math.round(r.height), stuck: document.querySelector('.ai').classList.contains('is-stuck'),
                   iframe: !!document.querySelector('#aiPv3d iframe'), pvMode: document.getElementById('aiPvStage').getAttribute('data-pvmode') };
        }""")
        check("D7[390×844] sticky 3D 정상 — 상단 고정(top=58) · 높이 ≤ 310 · is-stuck · 3D iframe 로드",
              abs(st["top"] - HEADER_H) <= STUCK_TOL and st["h"] <= 310 and st["stuck"] and st["iframe"] and st["pvMode"] == "3d",
              json.dumps(st))
        check("D8[390×844] 가로 넘침 0 · 터치 타깃(날짜 입력·칩) 44px 이상 · 콘솔 오류 0",
              overflow(pg) <= 0 and len(small_targets(pg, "#aiDatesSection .aidate-chip, #aiDatesSection .aidate-inp")) == 0
              and not rec["pageerror"] and not rec["console"],
              f"overflow={overflow(pg)} small={small_targets(pg, '#aiDatesSection .aidate-chip, #aiDatesSection .aidate-inp')} err={rec['pageerror'][:1]} console={rec['console'][:1]}")
        ctx.close()

        # ============================================================
        # C) 이미 [설치일] 확정된 고객 — 입력 폼 숨김 · 확정 배지
        # ============================================================
        ctxc, pgc, recc = open_client(browser, url_dated, 390, 844)
        pgc.wait_for_selector("#aiDatesSection", timeout=8000)
        cd = pgc.evaluate("""() => {
          const s = document.querySelector('#aiDatesSection');
          return {
            locked: s.getAttribute('data-dates-locked'), cls: s.className,
            fixed: (s.querySelector('#aiFixedDate') || {}).textContent || '',
            txt: s.innerText,
            inputs: s.querySelectorAll('input').length, chips: s.querySelectorAll('.aidate-chip').length,
            heroDate: (document.querySelector('#aiDate') || {}).innerText || '',
            specDate: (document.querySelector('#sumDate') || {}).innerText || '',
          };
        }""")
        check("C1[390] 이미 [설치일] 확정 고객 — 입력 폼(날짜·칩) 숨김 · 잠금 배지 「확정 설치일: 2027. 1. 5 (화)」",
              cd["locked"] == "1" and "is-locked" in cd["cls"] and cd["fixed"] == "확정 설치일: 2027. 1. 5 (화)"
              and cd["inputs"] == 0 and cd["chips"] == 0 and "확정 설치일" in cd["txt"],
              json.dumps(cd, ensure_ascii=False)[:260])
        check("C2 확정 고객 히어로·스펙 설치일 유지 — 2027. 1. 5 (화) · 오전",
              "2027. 1. 5 (화)" in cd["heroDate"] and "오전" in cd["heroDate"],
              f"hero={cd['heroDate']!r}")
        pgc.evaluate("""() => { const el = document.querySelector('#aiDatesSection'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 380); }""")
        time.sleep(0.5)
        pgc.screenshot(path=shot("dates-locked-390.png"))
        pgc.click("#aiBtnDone")
        pgc.wait_for_selector("#aiSheet:not([hidden])", timeout=4000)
        time.sleep(0.3)
        cs = pgc.evaluate("""() => ({
          fixed: (document.querySelector('#aiSheetFixedDate') || {}).textContent || '',
          pd: !!document.querySelector('#aiSheetPd'),
          sms: document.querySelector('#aiSheetIn a[data-allin-sms="1"]').getAttribute('href')
        })""")
        csv = sms_body_of(cs["sms"])
        check("C3 확정 고객 확인 시트 — 「확정 설치일 2027. 1. 5 (화)」 · 희망일 입력 요구 없음 · SMS 「확정 설치일: 2027. 1. 5 (화) 오전」",
              cs["fixed"] == "2027. 1. 5 (화)" and not cs["pd"] and "확정 설치일: 2027. 1. 5 (화) 오전" in csv
              and "설치 희망:" not in csv,
              csv.replace("\n", " | ")[:240])
        pgc.click('#aiSheet button[data-aisheet="close"]')
        pgc.close(); ctxc.close()

        # ============================================================
        # B) 390×664 (인앱) · 1440×900 (데스크톱) 레이아웃
        # ============================================================
        for vw, vh in [(390, 664), (1440, 900)]:
            ctxb, pgb, recb = open_client(browser, url_nodate, vw, vh)
            pgb.wait_for_selector("#aiDatesSection", timeout=8000)
            pgb.locator("#aiDatesSection").scroll_into_view_if_needed()
            time.sleep(0.5)
            geo = pgb.evaluate("""() => {
              const s = document.querySelector('#aiDatesSection');
              const sr = s.getBoundingClientRect();
              const rows = Array.from(s.querySelectorAll('.aidate-row')).map(r => {
                const rr = r.getBoundingClientRect();
                const inp = r.querySelector('input[type=date]').getBoundingClientRect();
                const lbl = r.querySelector('.aidate-rank').getBoundingClientRect();
                const chips = Array.from(r.querySelectorAll('.aidate-chip')).map(c => c.getBoundingClientRect());
                return { rowL: rr.left, rowR: rr.right, rowT: rr.top, rowB: rr.bottom,
                         inL: inp.left, inR: inp.right, inT: inp.top, inB: inp.bottom, inW: inp.width, inH: inp.height,
                         lbL: lbl.left, lbR: lbl.right, lbT: lbl.top, lbB: lbl.bottom,
                         chips: chips.map(c => ({ l: c.left, r: c.right, t: c.top, b: c.bottom, w: c.width, h: c.height })) };
              });
              const pv = document.querySelector('.aipvcard').getBoundingClientRect();
              const ai = document.querySelector('.ai');
              return { secL: sr.left, secR: sr.right, secW: sr.width, rows: rows,
                       overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                       cols: getComputedStyle(ai).gridTemplateColumns,
                       pvT: Math.round(pv.top), pvH: Math.round(pv.height), pvR: pv.right, pvL: pv.left,
                       secT: Math.round(sr.top), winW: window.innerWidth };
            }""")
            ok_rows = True
            detail = []
            for i, r in enumerate(geo["rows"]):
                overlap = r["lbR"] > r["inL"] + 0.5
                within = r["inR"] <= r["rowR"] + 0.5 and r["inL"] >= r["rowL"] - 0.5 and r["inH"] >= 44
                chip_ok = len(r["chips"]) == 3 and all(c["h"] >= 43.5 and c["r"] <= r["rowR"] + 0.5 and c["w"] >= 40 for c in r["chips"])
                widths = [c["w"] for c in r["chips"]]
                eq = (max(widths) - min(widths)) <= 2.5
                # 날짜 입력과 칩이 두 줄(같은 행 안)로 겹치지 않음
                no_v_overlap = r["inB"] <= r["chips"][0]["t"] + 0.5
                if not (within and chip_ok and eq and no_v_overlap and not overlap):
                    ok_rows = False
                    detail.append({"i": i, "overlap": overlap, "within": within, "chip_ok": chip_ok, "eq": eq, "no_v_overlap": no_v_overlap})
            check(f"B1[{vw}×{vh}] 날짜 입력·시간대 칩 — 줄바꿈/겹침/넘침 0 · 입력 높이 44px+ · 칩 3칸 균등 44px+",
                  ok_rows and geo["overflow"] <= 0, f"overflow={geo['overflow']} {detail}"[:240])
            if vw == 390:
                check("B2[390×664] 인앱 sticky 3D 정상 — 카드 높이 ≤ 290 · 상단 고정(58) · dates 카드와 겹치지 않음",
                      geo["pvH"] <= 290 and abs(geo["pvT"] - HEADER_H) <= STUCK_TOL,
                      f"pvT={geo['pvT']} pvH={geo['pvH']} secT={geo['secT']}")
            else:
                halves = geo["cols"].split(" ")
                check("B3[1440×900] 데스크톱 2컬럼 — 3D 좌측 고정 · 설치 희망일 카드 우측 컬럼 · 가로 넘침 0",
                      len(halves) == 2 and geo["secL"] >= geo["pvR"] - 1 and geo["overflow"] <= 0,
                      f"cols={geo['cols'][:60]} secL={geo['secL']:.0f} pvR={geo['pvR']:.0f}")
                pgb.screenshot(path=shot("dates-desktop-1440.png"))
            check(f"B4[{vw}×{vh}] 콘솔·페이지 오류 0",
                  not recb["pageerror"] and not recb["console"], f"{recb['pageerror'][:1]} {recb['console'][:1]}")
            ctxb.close()

        # ============================================================
        # D9) 구형 결과 코드(pd 없음) 하위 호환
        # ============================================================
        ctxl, pgl, recl = new_page(browser, 390, 844)
        pgl.goto(base + "care-beta.html?c=" + ccode, wait_until="load")
        pgl.wait_for_selector("#aiDatesSection", timeout=8000)
        time.sleep(0.4)
        legacy = pgl.evaluate("""() => {
          const c = BEOOption.normalizeContract(%s);
          const s = BEOOption.defaultSel(c);
          delete s.pd;
          const old = BEOOption.normalizeSel(s, c);
          const enc = BEOOption.encodeResult(c, s);
          const dec = BEOOption.decode(enc);
          const desc = BEOOption.describe(c, dec.sel);
          return { pd: old.pd, decPd: dec.sel.pd, pdLine: BEOOption.pdLine(dec.sel),
                   hasPdRow: desc.some(x => x.k === 'pd'),
                   form: document.querySelectorAll('#aiDatesSection input[type=date]').length };
        }""" % json.dumps(BASE_CASE, ensure_ascii=False))
        check("D9 구형 결과 코드(pd 필드 없음) 하위 호환 — normalizeSel 이 빈 3칸 pd 로 읽음 · pdLine 빈 문자열 · describe 에 설치 희망일 행 없음 · 입력 폼 정상",
              legacy["pd"] == [{"d": "", "t": "any"}] * 3 and legacy["decPd"] == [{"d": "", "t": "any"}] * 3
              and legacy["pdLine"] == "" and not legacy["hasPdRow"] and legacy["form"] == 3,
              json.dumps(legacy, ensure_ascii=False)[:240])
        pgl.close(); ctxl.close()

        # ============================================================
        # E) options.html — 01 스탠다드 썸네일 · 하단 바 문구
        # ============================================================
        ctxo, pgo, reco = new_page(browser, 390, 844)
        pgo.goto(base + "options.html?c=" + ccode, wait_until="load")
        pgo.wait_for_selector(".pr-board", timeout=8000)
        time.sleep(0.5)
        opt = pgo.evaluate("""() => {
          const basic = document.querySelector('.preset[data-v="basic"]');
          const bb = basic.querySelector('.pr-board'), side = basic.querySelector('.pr-side'), wall = basic.querySelector('.pr-wall');
          return { one: bb.classList.contains('one'), side: !!side, wall: !!wall,
                   lowInBasic: basic.querySelectorAll('.pr-low').length,
                   sideW: side && bb ? side.getBoundingClientRect().width / bb.getBoundingClientRect().width : -1,
                   sideBg: side ? getComputedStyle(side).backgroundImage : '',
                   wallBg: wall ? getComputedStyle(wall).backgroundColor : '',
                   bar: document.getElementById('barCombo').textContent,
                   presets: document.querySelectorAll('.preset').length };
        }""")
        check("E1 options.html — 01 스탠다드 썸네일 = 좌측 라인타공 1면(약 29%) + 우측 통 아트보드 · 하단 바 「01 스탠다드 · …」 · 스탠다드 추천 4장",
              opt["one"] and opt["side"] and opt["wall"] and opt["lowInBasic"] == 0 and 0.25 <= opt["sideW"] <= 0.33
              and "repeating-linear-gradient" in opt["sideBg"] and "rgb(220, 200, 164)" in opt["wallBg"]
              and opt["bar"] == "01 스탠다드 · 연베이지 / 메이플 005" and opt["presets"] == 4,
              json.dumps(opt, ensure_ascii=False)[:260])
        pgo.click('[data-act="fin"][data-v="art"]')
        time.sleep(0.3)
        opt2 = pgo.evaluate("""() => {
          const c = document.querySelector('.preset[data-v="twotone-white"]');
          const low = c.querySelector('.pr-low');
          return { cls: low.className, bg: getComputedStyle(low).backgroundColor, bar: document.getElementById('barCombo').textContent };
        }""")
        check("E2 options.html — 02 투톤 썸네일 하단 아트보드 색 보존(연베이지) · 하단 바 「02 투톤 · …」",
              "slat" not in opt2["cls"] and opt2["bg"] == "rgb(220, 200, 164)" and opt2["bar"].startswith("02 투톤 · "),
              json.dumps(opt2, ensure_ascii=False))
        pgo.close(); ctxo.close()

        # ============================================================
        # H) care-admin — 설치 희망일 1~3순위 1탭 승인 → [설치일] 저장
        #    오전 → 09:00 · 오후 → 13:00 · 무관 → 시간 없음 · 기존 [설치일] 은 확인 후 교체
        # ============================================================
        hst = {"quotes": [admin_quote()], "updates": []}
        hctx, hpg, hrec = new_admin_page(browser, hst, 390, 844)
        hpg.goto(base + "care-admin.html", wait_until="load")
        hpg.wait_for_selector('[data-cid="' + H_QID + '"]', timeout=8000)
        time.sleep(0.4)
        hpg.click('[data-fold="' + H_QID + '"]')
        hpg.wait_for_selector('[data-optres="' + H_QID + '"] summary', timeout=6000)
        hpg.click('[data-optres="' + H_QID + '"] summary')
        hpg.wait_for_selector('[data-optimport="' + H_QID + '"]', timeout=6000)
        time.sleep(0.3)
        hcode = hpg.evaluate("""() => {
          const c = BEOOption.normalizeContract(%s);
          const s = BEOOption.defaultSel(c);
          s.pd = [{ d: %s, t: 'am' }, { d: %s, t: 'pm' }, { d: %s, t: 'any' }];
          return BEOOption.encodeResult(c, s);
        }""" % (json.dumps(BASE_CASE, ensure_ascii=False), json.dumps(d1), json.dumps(d2), json.dumps(d3)))
        hpg.fill('[data-optimport="' + H_QID + '"]', "https://beosoundproof.com/care-beta.html?token=" + TOKEN_NODATE + "&r=" + hcode)
        hpg.wait_for_selector('[data-optpd="' + H_QID + '"]', timeout=6000)
        time.sleep(0.5)
        hp1 = hpg.evaluate("""() => {
          const box = document.querySelector('[data-optpd="' + %s + '"]');
          const rows = Array.from(box.querySelectorAll('.opt-pd-row'));
          return {
            head: box.querySelector('.opt-pd-h span').textContent.trim(),
            rowCount: rows.length,
            ranks: rows.map(r => r.querySelector('.opt-pd-r').textContent.trim()),
            dates: rows.map(r => r.querySelector('.opt-pd-d').textContent.trim()),
            times: rows.map(r => r.querySelector('.opt-pd-t').textContent.trim()),
            btns: rows.map(r => { const b = r.querySelector('.opt-pd-btn'); return b ? { t: b.textContent.trim(), h: Math.round(b.getBoundingClientRect().height) } : null; }),
            note: box.querySelector('.opt-pd-note').textContent,
            overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            err: null
          };
        }""" % json.dumps(H_QID))
        check("H1[390] care-admin 고객 선택 결과 → 설치 희망일 1~3순위 승인 블록 (3행 · 순위/날짜/시간대 · [승인] 버튼 3개 44px+ · 「아직 미확정」)",
              hp1["head"] == "아직 미확정" and hp1["rowCount"] == 3
              and hp1["ranks"] == ["1순위", "2순위", "3순위"]
              and hp1["dates"] == [pd_short(d1, "오전"), pd_short(d2, "오후"), pd_short(d3, "무관")]
              and hp1["times"] == ["09:00 설치", "13:00 설치", "시간 미지정"]
              and all(b and b["t"] == "승인" and b["h"] >= 44 for b in hp1["btns"])
              and "오전 → 09:00" in hp1["note"] and "무관은 시간 없이" in hp1["note"]
              and hp1["overflow"] == 0,
              json.dumps({k: hp1[k] for k in ("head", "ranks", "dates", "times", "btns")}, ensure_ascii=False)[:260])

        # 1순위(오전) 승인 → 바로 저장 (기존 [설치일] 없음)
        hpg.click('[data-optpdok="' + H_QID + ':1"]')
        ok1 = wait_updates(hst, 1)
        time.sleep(0.6)
        up1 = hst["updates"][0] if hst["updates"] else {}
        m1 = str(up1.get("memo") or "")
        lines1 = m1.split("\n")
        at1 = next((i for i, l in enumerate(lines1) if l.startswith("[문]")), -1)
        check("H2 1순위(오전) 승인 → 운영 RPC relocation_admin update: memo 「[설치일]%s 09:00」 · [문] 다음 줄 · 기존 메모 줄 그대로 · install_date/시간 09:00" % d1,
              ok1 and len(hst["updates"]) == 1 and ("[설치일]" + d1 + " 09:00") in lines1
              and at1 >= 0 and lines1[at1 + 1] == "[설치일]" + d1 + " 09:00"
              and all(ln in lines1 for ln in H_MEMO.split("\n"))
              and up1.get("install_date") == d1 and up1.get("install_time") == "09:00",
              f"updates={len(hst['updates'])} lines={lines1[at1:at1+2] if at1>=0 else lines1[:3]}")
        hp2 = hpg.evaluate("""() => {
          const box = document.querySelector('[data-optpd="' + %s + '"]');
          const r1 = box.querySelector('[data-optpdrow="1"]');
          return { head: box.querySelector('.opt-pd-h span').textContent.trim(),
                   on1: !!(r1 && r1.querySelector('[data-optpdon]')),
                   btn1: !!(r1 && r1.querySelector('.opt-pd-btn')),
                   due: (document.querySelector('[data-cid="' + %s + '"] .due') || {}).textContent || '',
                   toast: (document.getElementById('toast') || {}).textContent || '' };
        }""" % (json.dumps(H_QID), json.dumps(H_QID)))
        check("H3 승인 직후 즉시 갱신 — 1순위 행 「✓ 확정」 · 헤더 「확정 설치일 %s 09:00」 · 고객 카드 설치 칩 갱신 · 토스트" % fmt_short(d1),
              hp2["on1"] and not hp2["btn1"] and hp2["head"].startswith("확정 설치일") and fmt_short(d1) in hp2["head"]
              and "09:00" in hp2["head"] and "설치" in hp2["due"] and "09:00" in hp2["due"]
              and "설치일 확정" in hp2["toast"] and "admin.html 일정 탭" in hp2["toast"],
              json.dumps(hp2, ensure_ascii=False)[:240])

        # 2순위(오후 13:00) 승인 → 기존 [설치일] 있음 → 인라인 확인 바 먼저
        hpg.click('[data-optpdok="' + H_QID + ':2"]')
        time.sleep(0.5)
        hp3 = hpg.evaluate("""() => {
          const cf = document.querySelector('[data-optpd="' + %s + '"] .opt-pd-conf');
          return { conf: !!cf, txt: cf ? cf.textContent.replace(/\\s+/g, ' ').trim() : '',
                   okBtn: !!(cf && cf.querySelector('.opt-pd-cbtn.ok')),
                   cancel: !!(cf && cf.querySelector('[data-optpdcancel]')) };
        }""" % json.dumps(H_QID))
        check("H4 기존 [설치일] 이 있으면 바로 덮지 않음 — 2순위(오후 13:00) 승인 시 인라인 확인 바(기존 → 변경) 표시 · 저장 0건 추가",
              hp3["conf"] and hp3["okBtn"] and hp3["cancel"] and "바꿀까요" in hp3["txt"]
              and fmt_short(d1) in hp3["txt"] and pd_short(d2, "오후") in hp3["txt"]
              and len(hst["updates"]) == 1,
              json.dumps(hp3, ensure_ascii=False)[:240])
        hpg.click('[data-optpd="' + H_QID + '"] .opt-pd-cbtn.ok')
        ok2 = wait_updates(hst, 2)
        time.sleep(0.6)
        up2 = hst["updates"][1] if len(hst["updates"]) > 1 else {}
        lines2 = str(up2.get("memo") or "").split("\n")
        sel2 = [l for l in lines2 if l.startswith("[설치일]")]
        at2 = next((i for i, l in enumerate(lines2) if l.startswith("[문]")), -1)
        check("H5 변경 승인 → update 2회차: 「[설치일]%s 13:00」 한 줄만(기존 [설치일] 교체 · 중복 0 · 09:00 잔존 0) · [문] 다음 줄" % d2,
              ok2 and len(hst["updates"]) == 2 and sel2 == ["[설치일]" + d2 + " 13:00"]
              and at2 >= 0 and lines2[at2 + 1] == "[설치일]" + d2 + " 13:00"
              and all(ln in lines2 for ln in H_MEMO.split("\n")),
              f"updates={len(hst['updates'])} sel={sel2}")

        # 3순위(무관) 승인 → 확인 후 시간 없이 저장
        hpg.click('[data-optpdok="' + H_QID + ':3"]')
        time.sleep(0.4)
        hpg.click('[data-optpd="' + H_QID + '"] .opt-pd-cbtn.ok')
        ok3 = wait_updates(hst, 3)
        time.sleep(0.6)
        up3 = hst["updates"][2] if len(hst["updates"]) > 2 else {}
        lines3 = str(up3.get("memo") or "").split("\n")
        sel3 = [l for l in lines3 if l.startswith("[설치일]")]
        hp4 = hpg.evaluate("""() => {
          const box = document.querySelector('[data-optpd="' + %s + '"]');
          return { head: box.querySelector('.opt-pd-h span').textContent.trim(),
                   note: box.querySelector('.opt-pd-note').textContent,
                   on3: !!(box.querySelector('[data-optpdrow="3"] [data-optpdon]')) };
        }""" % json.dumps(H_QID))
        check("H6 3순위(무관) 승인 → 「[설치일]%s」 시간 없이 저장 · 헤더 「시간 미지정」 · 안내에 「날짜만 확인됨」 문구 · 3순위 ✓ 확정" % d3,
              ok3 and len(hst["updates"]) == 3 and sel3 == ["[설치일]" + d3]
              and up3.get("install_time") == "" and hp4["on3"]
              and "시간 미지정" in hp4["head"] and "날짜만 확인됨" in hp4["note"],
              f"updates={len(hst['updates'])} sel={sel3} head={hp4['head']}")

        # 확인 바 취소 → 저장 0건
        hpg.click('[data-optpdok="' + H_QID + ':1"]')
        time.sleep(0.4)
        hpg.click('[data-optpd="' + H_QID + '"] [data-optpdcancel]')
        time.sleep(0.4)
        hp5 = hpg.evaluate("""() => ({ conf: !!document.querySelector('[data-optpd="' + %s + '"] .opt-pd-conf') })""" % json.dumps(H_QID))
        check("H7 확인 바 「취소」 → 닫히고 저장 0건 유지", (not hp5["conf"]) and len(hst["updates"]) == 3,
              f"conf={hp5['conf']} updates={len(hst['updates'])}")

        hpg.locator('[data-optpd="' + H_QID + '"]').scroll_into_view_if_needed()
        time.sleep(0.4)
        hpg.screenshot(path=shot("admin-pd-approve-390.png"))
        hov = hpg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("H8[390] care-admin 승인 블록 가로 넘침 0 · 콘솔·페이지 오류 0",
              hov == 0 and not hrec["pageerror"] and not hrec["console"],
              f"overflow={hov} err={hrec['pageerror'][:1]} console={hrec['console'][:1]}")
        hctx.close()

        browser.close()

    # ============================================================
    # F) copy-guard --strict 0건
    # ============================================================
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "check-copy-guard.py"), "--strict"],
                       cwd=ROOT, capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else ""
    check("F1 copy-guard --strict 0건", r.returncode == 0, tail[:180])

    print("\n==== SUMMARY ====")
    print(f"PASS {len(PASS)} · FAIL {len(FAIL)}")
    if FAIL:
        for f in FAIL:
            print("  FAIL:", f)
        sys.exit(1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PR #374 라이브 QA 5건 통합 검수 — 2026-12-28.

  P1  저층(?h≤1,850) 조명 COB 누출 제거 — slim1 정규화 · lm 생략 · h 전달 · 안내문/칩/요약/[SIM_SPEC]/admin
  P2  #4282③ 기본 공유 요약 '보컬' 제거 — 악기를 직접 고른 경우에만 표시
  P2  #4282① 라인타공 8종 스와치 001~008 번호 표시 (390·1280 넘침 0)
  P2  admin.html 시그니처(03 slat) · 투톤(02 art) 트림 연동 — 배지 · 사양 줄 · 도면 링크(h·lm)
  P2  options.html 웹폰트 Pretendard Variable · Inter · Noto Serif KR 로드
  P3  #lampNote 마침표 중복(`..`) 제거

사용:
  python3 scripts/verify-374-qa-unified-20261228.py --root /workspace/work/fix-374-qa-unified/wt --tag local --shots <dir>
  python3 scripts/verify-374-qa-unified-20261228.py --base https://beosoundproof.com/ --tag live --shots <dir>
"""
import argparse
import base64
import functools
import http.server
import json
import os
import socketserver
import threading
import time
from urllib.parse import urlparse

LIB_CANDIDATES = ["/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu"]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib) and _lib not in os.environ.get("LD_LIBRARY_PATH", ""):
        os.environ["LD_LIBRARY_PATH"] = _lib + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
if os.path.isdir("/workspace/.libs/lib/x86_64-linux-gnu"):
    os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/usr/lib/x86_64-linux-gnu:/workspace/.libs/lib/x86_64-linux-gnu"

CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"]
LOW_MSG = "저층 공간(외고 1,850㎜ 이하)은 눈부심·머리 위 열감 방지를 위해 원형 직부등 1구로 쾌적하게 시공됩니다."
SLAT_CODES = ["001", "002", "003", "004", "005", "006", "007", "008"]
SLAT_NAMES = ["내추럴 오크", "미디엄 월넛", "화이트", "화이트워시", "메이플", "티크", "애쉬 오크", "다크 월넛"]
SLIM = "원형 직부등 1구"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def b64u(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def make_contract(**kw):
    """가명 계약(고객A · 예시 금액 3,200,000원) — option-select.js encodeContract 규격(v=1, t='c')."""
    c = {"v": 1, "t": "c", "id": "20261228-QA0374", "n": "고객A", "g": "single",
         "w": 1300, "d": 2000, "h": 1750, "dw": 600,
         "ds": "front", "da": "left", "hg": "right", "df": 1,
         "amt": 3200000, "dp": 1600000, "bl": 1600000, "dep": 1, "dd": "2026-12-27",
         "m": "", "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}}
    c.update(kw)
    return b64u(c)


# ---------------- admin.html 모의 Supabase ----------------
Q_SLIM = "aaaa1111-2222-3333-4444-555566667777"   # 저층 slim1 + 03 시그니처 1,500×1,800 (+120,000)
Q_BIG = "bbbb2222-3333-4444-5555-666677778888"    # 03 시그니처 4,000×4,000 (+240,000)
Q_OLD = "cccc3333-4444-5555-6666-777788889999"    # 기존 접수 — tone·h 없음 (하위 호환)
Q_ART = "dddd4444-5555-6666-7777-88889999aaaa"    # 02 투톤 아트보드 + 레일등

SIM_SLIM = {"w": 1500, "d": 1800, "model": "ss", "ab": "beige", "sl": "maple", "sp": "back", "sl2": "", "mo": "maple",
            "light": "slim1", "lt": "4000", "fl": "oak", "door": "right", "hg": "right", "d2": False, "fm": False,
            "win": "none", "wp": "right", "pr": "none", "fv": False, "sh": "metro", "tone": "slat", "tl": "charcoal",
            "lamp": "center", "ac": {"use": "vocal", "pkg": "none", "bass": 0, "diff": 0, "cloud": 0}, "h": 1750}
SIM_BIG = {"w": 4000, "d": 4000, "model": "ss", "ab": "beige", "sl": "oak", "sp": "back", "sl2": "", "mo": "maple",
           "light": "cob4000", "lt": "4000", "fl": "oak", "door": "right", "hg": "right", "d2": False, "fm": False,
           "win": "none", "wp": "right", "pr": "none", "fv": False, "sh": "metro", "tone": "slat", "tl": "charcoal",
           "lamp": "all", "ac": {"use": "vocal", "pkg": "none", "bass": 0, "diff": 0, "cloud": 0}}
SIM_OLD = {"model": "ss", "w": 1500, "d": 1800, "ab": "beige", "sl": "maple", "sp": "back", "light": "cob4000",
           "lt": "4000", "win": "none", "wp": "right", "pr": "none", "door": "right", "hg": "right", "fl": "oak"}
SIM_ART = dict(SIM_OLD, tone="art", tl="charcoal", light="rail")


def _admin_quote(qid, sim):
    memo = ("[진행] 상담중\n[금액] 합계 3,200,000\n[SIM_SPEC] " + json.dumps(sim, ensure_ascii=False)
            + "\n[기본 정가] 3,220,000원\n실측 메모 · 외고 1,750 · 문 폭 600")
    return {"id": qid, "customer_name": "고객A", "customer_phone": "010-0000-0000", "booth_type": "싱글",
            "brand": "[신규부스] 슈퍼싱글", "width_mm": sim.get("w"), "depth_mm": sim.get("d"), "height_mm": None,
            "from_region": "신규설치", "from_floor": "", "from_elevator": "", "to_region": "테스트시 테스트구",
            "to_floor": "5", "to_elevator": "없음", "status": "contacted",
            "created_at": "2026-12-27T09:15:00+00:00", "updated_at": "2026-12-27T09:15:00+00:00",
            "memo": memo, "photos": []}


ADMIN_QUOTES = [_admin_quote(Q_SLIM, SIM_SLIM), _admin_quote(Q_BIG, SIM_BIG), _admin_quote(Q_OLD, SIM_OLD), _admin_quote(Q_ART, SIM_ART)]


def make_route(base_origin):
    def handler(route, request):
        u = request.url
        if u.startswith(base_origin):
            route.continue_()
            return
        if "supabase.co" in u:
            try:
                payload = json.loads(request.post_data or "{}")
            except Exception:
                payload = {}
            last = urlparse(u).path.rsplit("/", 1)[-1]
            act = payload.get("p_action")
            if last == "relocation_admin" and act == "list":
                data = {"ok": True, "quotes": ADMIN_QUOTES}
            elif last == "care_admin" and act == "state":
                data = {"ok": True, "orders": []}
            elif last == "care_admin":
                data = {"ok": True, "inquiries": []}
            elif last == "market_admin":
                data = {"ok": True, "listings": [], "inquiries": []}
            elif last == "market_admin_v2":
                data = {"ok": True, "listings": []}
            elif last == "price_admin":
                data = {"ok": True, "base": {}}
            else:
                data = {"ok": True}
            route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
            return
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


ADMIN_INIT = "try{localStorage.setItem('beo_relocation_admin_key','test-admin-key');localStorage.setItem('beo_market_admin_key','test-admin-key');}catch(e){}"


CFG_SNAP = r"""() => {
  const S = window.__beo && window.__beo.state;
  const t = s => { const e = document.querySelector(s); return e ? e.textContent.replace(/\s+/g, ' ').trim() : null; };
  const chips = [...document.querySelectorAll('[data-group="light"]')].map(b => ({ v: b.dataset.value, pressed: b.getAttribute('aria-pressed'), disabled: b.disabled, hidden: b.hidden, title: b.title }));
  const vis = chips.filter(c => !c.hidden);
  let spec = null, sum = '', qs = '', bpHref = '', memo = '', selfHref = '';
  try { spec = window.__beo.simSpec(); } catch (e) {}
  try { sum = window.__beo.specSummary(window.__beo.simSpec()); } catch (e) {}
  try { qs = window.__beo.simQueryStr(); } catch (e) {}
  try { bpHref = window.__beo.blueprintHref(window.__beo.simSpec()); } catch (e) {}
  try { memo = window.__beo.leadMemoText(); } catch (e) {}
  try { selfHref = window.__beo.selfHref ? window.__beo.selfHref() : ''; } catch (e) {}
  const slatSw = [...document.querySelectorAll('#slatRow .csw')].map(b => {
    const r = b.getBoundingClientRect(); const cn = b.querySelector('.cn'); const cl = b.querySelector('.cl');
    const cr = cn ? cn.getBoundingClientRect() : null;
    return { value: b.dataset.value, code: cn ? cn.textContent.trim() : '', name: cl ? cl.textContent.replace(cn ? cn.textContent : '', '').trim() : '',
             w: Math.round(r.width), h: Math.round(r.height), cnVisible: !!(cr && cr.width > 0 && cr.height > 0),
             clOver: cl ? (cl.scrollWidth > cl.clientWidth + 1) : null, cellOver: b.scrollWidth > b.clientWidth + 1,
             cnFont: cn ? parseFloat(getComputedStyle(cn).fontSize) : null };
  });
  const row = document.querySelector('#slatRow');
  let parts = null;
  try { parts = { lightGroup: window.__beo.parts.lightGroup ? window.__beo.parts.lightGroup.visible : null, led: window.__beo.parts.led ? window.__beo.parts.led.visible : null }; } catch (e) {}
  return {
    state: S ? { light: S.light, lampMode: S.lampMode, w: S.w, d: S.d, model: S.model } : null,
    chips, visValues: vis.map(c => c.v), spec, sum, qs, bpHref, memo, selfHref, parts,
    lightNote: t('#lightNote'), lampNote: t('#lampNote'), shareSummary: t('#shareSummary'),
    included: [...document.querySelectorAll('.inc li')].map(li => li.textContent.trim()),
    slatSw, rowW: row ? Math.round(row.getBoundingClientRect().width) : 0,
    rowOver: row ? (row.scrollWidth > row.clientWidth + 1) : null,
    docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
  };
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/workspace/work/fix-374-qa-unified/wt")
    ap.add_argument("--base", default="")
    ap.add_argument("--tag", default="local")
    ap.add_argument("--shots", default="/workspace/work/fix-374-qa-unified/shots")
    ap.add_argument("--port", type=int, default=8971)
    ap.add_argument("--out", default="")
    ap.add_argument("--skip-options", action="store_true")
    ap.add_argument("--skip-admin", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)

    base = args.base
    httpd = None
    if not base:
        httpd = Server(("127.0.0.1", args.port), functools.partial(Quiet, directory=args.root))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{args.port}/"
    if not base.endswith("/"):
        base += "/"
    origin = base.rstrip("/")

    from playwright.sync_api import sync_playwright

    out = {"base": base, "tag": args.tag, "time": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": [], "console": []}
    fails = []

    def check(name, ok, detail=""):
        out["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:700]})
        if not ok:
            fails.append(f"{name} :: {str(detail)[:300]}")
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:260]) if not ok else ""), flush=True)
        return bool(ok)

    def shot(pg, name):
        try:
            pg.screenshot(path=os.path.join(args.shots, f"{args.tag}-{name}.png"))
        except Exception as e:
            print("shot fail", name, e, flush=True)

    def open_style(pg):
        pg.evaluate("() => document.querySelector('#pillarTab2').click()")
        pg.wait_for_timeout(250)
        pg.evaluate("() => { const d = document.querySelector('#styleMore'); if (d) d.open = true; }")
        pg.wait_for_timeout(400)

    def open_opt(pg):
        pg.evaluate("() => document.querySelector('#pillarTab3').click()")
        pg.wait_for_timeout(250)
        pg.evaluate("() => { const d = document.querySelector('#optMore'); if (d) d.open = true; }")
        pg.wait_for_timeout(400)

    def scroll_panel_to(pg, sel, pad=70):
        pg.evaluate("""(a) => { const r = document.querySelector(a.sel); if (!r) return; const sc = document.querySelector('#panelBody');
            const rr = r.getBoundingClientRect(), sr = sc.getBoundingClientRect();
            if (innerWidth <= 900) window.scrollTo(0, window.scrollY + rr.top - a.pad);
            else sc.scrollTop += (rr.top - sr.top) - a.pad; }""", {"sel": sel, "pad": pad})
        pg.wait_for_timeout(350)

    with sync_playwright() as p:
        b = p.chromium.launch(args=CHROME_ARGS)

        # =====================================================================
        # A. configurator-beta 저층 (?h=1750) — 1280×599 · 390×844
        # =====================================================================
        low = {}
        for vw, vh in [(1280, 599), (390, 844)]:
            ctx = b.new_context(viewport={"width": vw, "height": vh}, locale="ko-KR", timezone_id="Asia/Seoul")
            pg = ctx.new_page()
            logs = []
            pg.on("console", lambda m: logs.append([m.type, m.text[:200]]) if m.type == "error" else None)
            pg.on("pageerror", lambda e: logs.append(["pageerror", str(e)[:300]]))
            pg.goto(base + "configurator-beta.html?h=1750", wait_until="load")
            pg.wait_for_function("() => !!(window.__beo && window.__beo.booth)", timeout=120000)
            pg.wait_for_timeout(2300)
            s = pg.evaluate(CFG_SNAP)
            low[vw] = s
            # 3D 확인은 QA 와 같은 내부 시점(camY < 천장)에서 — 컷어웨이는 카메라가 천장 위라 등기구를 걷어 낸다
            v0 = pg.evaluate("() => window.__beo.state.view")
            pg.evaluate("() => window.__beo.setView('interior', true)")
            pg.wait_for_timeout(800)
            s_int = pg.evaluate(CFG_SNAP)
            pg.evaluate("(v) => window.__beo.setView(v, true)", v0)
            pg.wait_for_timeout(500)
            check(f"A[{vw}] 저층 state.light='slim1' · lampMode='center'", s["state"]["light"] == "slim1" and s["state"]["lampMode"] == "center", s["state"])
            vis = [c for c in s["chips"] if not c["hidden"]]
            check(f"A[{vw}] 조명 칩 — 원형 직부등 1구 하나만 표시·선택(pressed)·잠금",
                  [c["v"] for c in vis] == ["slim1"] and vis[0]["pressed"] == "true" and vis[0]["disabled"] is True,
                  [(c["v"], c["pressed"], c["disabled"], c["hidden"]) for c in s["chips"]])
            check(f"A[{vw}] COB·레일등 칩 3종 숨김", all(c["hidden"] for c in s["chips"] if c["v"] != "slim1"), s["chips"])
            check(f"A[{vw}] #lightNote = 저층 원형 직부등 안내(COB 0)", s["lightNote"] == LOW_MSG and "COB" not in (s["lightNote"] or ""), s["lightNote"])
            check(f"A[{vw}] #lampNote 마침표 1개('..' 0)", s["lampNote"] == LOW_MSG and ".." not in (s["lampNote"] or ""), s["lampNote"])
            check(f"A[{vw}] specSummary — 원형 직부등 1구 · COB 0", SLIM in s["sum"] and "COB" not in s["sum"], s["sum"])
            check(f"A[{vw}] simSpec().light='slim1' · h=1750", s["spec"].get("light") == "slim1" and s["spec"].get("h") == 1750, {"light": s["spec"].get("light"), "h": s["spec"].get("h")})
            check(f"A[{vw}] simQueryStr — h=1750 포함 · lm 없음 · cob 0",
                  "h=1750" in s["qs"] and "lm=" not in s["qs"] and "cob" not in s["qs"].lower(), s["qs"])
            check(f"A[{vw}] blueprintHref — h=1750 · lm 없음", "h=1750" in s["bpHref"] and "lm=" not in s["bpHref"], s["bpHref"])
            memo = s["memo"] or ""
            sim_line = [l for l in memo.split("\n") if l.startswith("[SIM_SPEC]")]
            check(f"A[{vw}] [SIM_SPEC] light=slim1 · h=1750 · cob4000 0",
                  bool(sim_line) and '"light":"slim1"' in sim_line[0] and '"h":1750' in sim_line[0] and "cob" not in sim_line[0].lower(), sim_line[:1])
            bp_line = [l for l in memo.split("\n") if l.startswith("[설계도]")]
            simurl = [l for l in memo.split("\n") if l.startswith("[시뮬레이터]")]
            check(f"A[{vw}] 메모 [설계도]·[시뮬레이터] — h=1750 · lm=cob 0",
                  bool(bp_line) and "h=1750" in bp_line[0] and "lm=" not in bp_line[0]
                  and bool(simurl) and "h=1750" in simurl[0] and "lm=" not in simurl[0], (bp_line[:1], simurl[:1]))
            check(f"A[{vw}] 메모 사람용 '조명: 원형 직부등 1구 (주백색 4000K)' · 중앙등 중복 줄 0 · COB 줄 0",
                  "조명: 원형 직부등 1구 (주백색 4000K)" in memo and "조명: COB" not in memo and "\n중앙등:" not in memo, [l for l in memo.split("\n") if l.startswith("조명") or l.startswith("중앙등")])
            check(f"A[{vw}] 기본 포함 목록 — 원형 직부등 1구 하나만 · COB 매립등 2구 0 · 중앙 LED등 0",
                  SLIM in s["included"] and "COB 매립등 2구" not in s["included"] and "중앙 LED등" not in s["included"], s["included"])
            check(f"A[{vw}] 3D 내부 시점 — 보조등 lightGroup 숨김 · 중앙등 led 표시", s_int["parts"] == {"lightGroup": False, "led": True}, s_int["parts"])
            check(f"A[{vw}] 기본 공유 요약 — '보컬' 0", s["shareSummary"] == "슈퍼싱글 1,500×1,800 · 치수 OFF · 내 방 OFF", s["shareSummary"])
            check(f"A[{vw}] 콘솔·페이지 오류 0 · 가로 넘침 0", not logs and s["docOverflow"] == 0, (logs[:3], s["docOverflow"]))
            # 공유 링크(?s=…&h=1750) 왕복 — 받은 사람도 같은 저층 원형 직부등 화면
            su = pg.evaluate("() => window.__share.url()")
            dec = pg.evaluate("() => { const u = new URL(window.__share.url()); const d = window.__share.decode(u.searchParams.get('s')); return { h: u.searchParams.get('h'), light: d && d.light, lamp: d && d.lamp }; }")
            check(f"A[{vw}] 공유 링크 — s 코드 light=slim1 · &h=1750 붙음", ("&h=1750" in su) and dec["h"] == "1750" and dec["light"] == "slim1" and dec["lamp"] == "center", (su[:140], dec))
            if vw == 1280:
                pg.goto(su, wait_until="load")
                pg.wait_for_function("() => !!(window.__beo && window.__beo.booth)", timeout=120000)
                pg.wait_for_timeout(1800)
                sr = pg.evaluate(CFG_SNAP)
                check("A[1280] 공유 링크 재접속 — slim1 유지 · lm 없음 · h=1750 · 요약 '보컬' 0 · lightNote 저층 안내",
                      sr["state"]["light"] == "slim1" and "h=1750" in sr["qs"] and "lm=" not in sr["qs"] and SLIM in sr["sum"]
                      and sr["lightNote"] == LOW_MSG and "보컬" not in (sr["shareSummary"] or ""),
                      (sr["state"], sr["qs"], sr["sum"], sr["shareSummary"]))

            # 스와치 001~008 (02 스타일 ▸ 세부)
            open_style(pg)
            s2 = pg.evaluate(CFG_SNAP)
            sw = s2["slatSw"]
            check(f"A[{vw}] 라인타공 8종 번호 001~008 · 이름 8/8 일치",
                  [x["code"] for x in sw] == SLAT_CODES and [x["name"] for x in sw] == SLAT_NAMES,
                  [(x["code"], x["name"]) for x in sw])
            check(f"A[{vw}] 스와치 번호 보임 · 8×8.5px 이상 · 줄넘침/셀 넘침 0 · 행 넘침 0",
                  all(x["cnVisible"] and (x["cnFont"] or 0) >= 8 and not x["cellOver"] and not x["clOver"] for x in sw) and not s2["rowOver"],
                  [{k: x[k] for k in ("value", "cnVisible", "cnFont", "cellOver", "clOver", "w", "h")} for x in sw])
            scroll_panel_to(pg, "#slatRow", 90)
            shot(pg, f"slat-{vw}")
            open_opt(pg)
            scroll_panel_to(pg, '[data-seckey="light"]', 70)
            shot(pg, f"light-{vw}")
            ctx.close()

        # =====================================================================
        # B. 정상 높이(기본) — 회귀 + #4282③ + 4,000 저층
        # =====================================================================
        ctx = b.new_context(viewport={"width": 1280, "height": 599}, locale="ko-KR", timezone_id="Asia/Seoul")
        pg = ctx.new_page()
        logs = []
        pg.on("console", lambda m: logs.append([m.type, m.text[:200]]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: logs.append(["pageerror", str(e)[:300]]))
        pg.goto(base + "configurator-beta.html", wait_until="load")
        pg.wait_for_function("() => !!(window.__beo && window.__beo.booth)", timeout=120000)
        pg.wait_for_timeout(2300)
        n = pg.evaluate(CFG_SNAP)
        v0n = pg.evaluate("() => window.__beo.state.view")
        pg.evaluate("() => window.__beo.setView('interior', true)")
        pg.wait_for_timeout(800)
        n_int = pg.evaluate(CFG_SNAP)
        pg.evaluate("(v) => window.__beo.setView(v, true)", v0n)
        pg.wait_for_timeout(500)
        check("B1 기본 높이 — 조명 칩 3종 표시(원형 직부등 칩 숨김)", n["visValues"] == ["cob4000", "rail", "rail_u"], n["visValues"])
        check("B2 기본 높이 — state.light=cob4000 · lightNote COB 안내", n["state"]["light"] == "cob4000" and "COB 매립등 2구" in (n["lightNote"] or ""), (n["state"], n["lightNote"]))
        check("B3 기본 높이 — simQueryStr lm=cob · h 없음 · simSpec h 키 없음",
              "lm=cob" in n["qs"] and "h=" not in n["qs"] and "h" not in n["spec"], (n["qs"], list(n["spec"].keys())[-3:]))
        check("B4 기본 높이 — specSummary COB 2구 · 포함 목록 COB 매립등 2구(회귀 0)",
              "COB 2구" in n["sum"] and "COB 매립등 2구" in n["included"], (n["sum"], n["included"]))
        check("B5 기본 공유 요약 — '보컬' 미노출(#4282③)", "보컬" not in (n["shareSummary"] or "") and n["shareSummary"] == "슈퍼싱글 1,500×1,800 · 치수 OFF · 내 방 OFF", n["shareSummary"])
        check("B6 기본 높이 3D 내부 시점 — 보조등·중앙등 표시(회귀 0)", n_int["parts"] == {"lightGroup": True, "led": True}, n_int["parts"])
        check("B7 기본 높이 — 콘솔·페이지 오류 0 · 가로 넘침 0", not logs and n["docOverflow"] == 0, (logs[:3], n["docOverflow"]))
        shot(pg, "normal-1280")

        # 악기 직접 선택 → 요약에 이름 표시
        pg.evaluate("() => { const b = document.querySelector('[data-lab-inst=\"digital\"]'); if (b) b.click(); }")
        pg.wait_for_timeout(900)
        s_pick = pg.evaluate("() => document.querySelector('#shareSummary').textContent.replace(/\\s+/g, ' ').trim()")
        check("B8 전자피아노 직접 선택 → 공유 요약에 '전자피아노' 표시", "전자피아노" in s_pick, s_pick)
        # 같은 악기 다시 누르면 끄기 → 요약에서 제거
        pg.evaluate("() => { const b = document.querySelector('[data-lab-inst=\"digital\"]'); if (b) b.click(); }")
        pg.wait_for_timeout(700)
        s_off = pg.evaluate("() => document.querySelector('#shareSummary').textContent.replace(/\\s+/g, ' ').trim()")
        check("B9 악기 배치 끄면 요약에서 제거", "전자피아노" not in s_off and "보컬" not in s_off, s_off)

        # 03 시그니처 회귀(기존): 클릭 시 +120,000 유지 · low ceiling 아님
        pg.evaluate("() => document.querySelector('#pillarTab2').click()")
        pg.wait_for_timeout(250)
        pg.evaluate("() => { const b = document.querySelector('[data-strim=\"signature\"]'); if (b) b.click(); }")
        pg.wait_for_timeout(700)
        sig = pg.evaluate("() => ({ tone: window.__beo.state.tone, light: window.__beo.state.light, sum: window.__beo.specSummary(window.__beo.simSpec()), foot: (document.querySelector('#footPrice')||{}).textContent, spec: window.__beo.simSpec() })")
        check("B10 03 시그니처 선택 — tone=slat · specSummary '2단 투톤 세로결' · 금액 3,220,000원", sig["tone"] == "slat" and "세로결" in sig["sum"] and "3,220,000" in (sig["foot"] or ""), sig)
        ctx.close()

        # 저층 4,000×4,000 — 레일등 자동 전환이 slim1 을 덮지 않는다
        ctx = b.new_context(viewport={"width": 1280, "height": 599}, locale="ko-KR", timezone_id="Asia/Seoul")
        pg = ctx.new_page()
        logs = []
        pg.on("pageerror", lambda e: logs.append(str(e)[:250]))
        pg.goto(base + "configurator-beta.html?h=1750&w=4000&d=4000", wait_until="load")
        pg.wait_for_function("() => !!(window.__beo && window.__beo.booth)", timeout=120000)
        pg.wait_for_timeout(2000)
        big = pg.evaluate(CFG_SNAP)
        check("B11 저층 4,000×4,000 — 레일등 자동 전환에도 slim1 고정 · lm 없음 · h=1750",
              big["state"]["light"] == "slim1" and "lm=" not in big["qs"] and "h=1750" in big["qs"] and SLIM in big["sum"] and not logs,
              (big["state"], big["qs"], big["sum"], logs[:2]))
        ctx.close()

        # =====================================================================
        # C. options.html 웹폰트
        # =====================================================================
        if not args.skip_options:
            ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul")
            pg = ctx.new_page()
            errs, fails = [], []
            pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)[:200]))
            pg.on("requestfailed", lambda r: fails.append(r.url[:160]))
            pg.goto(base + "options.html?c=" + make_contract(), wait_until="load")
            pg.wait_for_timeout(3200)
            cdp = ctx.new_cdp_session(pg)
            cdp.send("DOM.enable"); cdp.send("CSS.enable")
            doc = cdp.send("DOM.getDocument", {"depth": 1})

            def plat(sel):
                nid = cdp.send("DOM.querySelector", {"nodeId": doc["root"]["nodeId"], "selector": sel}).get("nodeId")
                if not nid:
                    return []
                return cdp.send("CSS.getPlatformFontsForNode", {"nodeId": nid}).get("fonts", [])

            links = pg.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')].map(l => l.href)")
            has_pre = any("pretendardvariable-dynamic-subset.min.css" in u for u in links)
            has_int = any("fonts.googleapis.com/css2" in u and "Inter" in u for u in links)
            has_serif = any("fonts.googleapis.com/css2" in u and "Noto+Serif+KR" in u for u in links)
            check("C1 options.html <head> — Pretendard Variable · Inter · Noto Serif KR 링크", has_pre and has_int and has_serif, links)
            ff = pg.evaluate("() => [...new Set([...document.fonts].map(f => f.family + '|' + f.status))]")
            loaded = [x for x in ff if x.endswith("|loaded")]
            check("C2 document.fonts — Pretendard Variable · Noto Serif KR loaded", any(x.startswith("Pretendard Variable|loaded") for x in ff) and any(x.startswith("Noto Serif KR|loaded") for x in ff), ff)
            h1f = [f.get("familyName") for f in plat("h1")]
            bodyf = [f.get("familyName") for f in plat("body")]
            check("C3 실제 렌더 폰트 — h1 Noto Serif KR(커스텀) · body Pretendard Variable(커스텀)",
                  any("Noto Serif KR" in x for x in h1f) and any("Pretendard" in x for x in bodyf), (h1f, bodyf))
            ov = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            top = pg.evaluate(r"""() => { const e = document.querySelector('#top'); const sp = document.querySelector('#topSpec'); return { head: e ? e.innerText.replace(/\s+/g, ' ').trim() : null, spec: sp ? sp.textContent.replace(/\s+/g, ' ').trim() : null }; }""")
            check("C4 options 본문 회귀 0 — 가로 넘침 0 · 콘솔 오류 0 · 실패 요청 0 · 상단 요약(고객A · 3,200,000원 · 문 폭 600 mm) 유지",
                  ov == 0 and not errs and not fails and "고객A" in (top["head"] or "") and "3,200,000" in (top["head"] or "")
                  and "1,300 × 2,000 × 1,750 mm" in (top["spec"] or "") and "문 폭 600 mm" in (top["spec"] or ""), (ov, errs[:2], fails[:2], top))
            shot(pg, "options-390")
            ctx.close()

        # =====================================================================
        # D. admin.html — 시그니처/투톤 트림 · slim1 · 도면 링크
        # =====================================================================
        if not args.skip_admin:
            ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul")
            ctx.add_init_script(ADMIN_INIT)
            ctx.route("**/*", make_route(origin))
            pg = ctx.new_page()
            errs = []
            pg.on("console", lambda m: errs.append("console:" + m.text[:200]) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)[:250]))
            pg.goto(base + "admin.html", wait_until="load")
            pg.wait_for_selector("#bottom-nav:not([hidden])", timeout=15000)
            pg.click('[data-nav="newbooth"]')
            pg.wait_for_selector(f'article.qsheet[data-cid="{Q_SLIM}"]', timeout=15000)
            pg.wait_for_timeout(500)

            def card_data(qid):
                q = [x for x in ADMIN_QUOTES if x["id"] == qid][0]
                return pg.evaluate("""(a) => { const c = document.querySelector('article.qsheet[data-cid="' + a.id + '"]'); if (!c) return null;
                    const badges = [...c.querySelectorAll('.sim-box .sim-item')].map(x => x.textContent.replace(/\\s+/g, ' ').trim());
                    const bp = c.querySelector('[data-bp-link]');
                    return { badges, bp: bp ? bp.getAttribute('href') : null, rows: window.__adminSpecsFor(a.q) }; }""", {"id": qid, "q": q})

            d1 = card_data(Q_SLIM)
            check("D1 admin — 결제 카드 배지 · '시그니처 트림 하단 세로결 800 + 상단 아트보드 1,200 · +120,000원'",
                  any("시그니처 트림" in x and "하단 세로결 800 + 상단 아트보드 1,200" in x and "+120,000원" in x for x in d1["badges"]), d1["badges"])
            check("D2 admin — slim1 배지 '원형 직부등 1구' · COB 배지 0",
                  any("조명원형 직부등 1구" in x for x in d1["badges"]) and not any("COB" in x for x in d1["badges"]), d1["badges"])
            rows1 = dict((r[0], r[1]) for r in (d1["rows"] or []))
            check("D3 admin 사양 줄 — '마감 트림: 03 시그니처 … 내경 둘레 5,720mm · +120,000원'",
                  rows1.get("마감 트림", "").startswith("03 시그니처") and "5,720mm" in rows1.get("마감 트림", "") and "+120,000원" in rows1.get("마감 트림", ""), rows1.get("마감 트림"))
            check("D4 admin 사양 줄 — 조명 '원형 직부등 1구 · 주백색 4000K'(중앙등 중복 0) · 외부 규격 '× 1,750 mm'",
                  rows1.get("조명", "").startswith("원형 직부등 1구") and "주백색 4000K" in rows1.get("조명", "") and "중앙등" not in rows1.get("조명", "") and "1,750 mm" in rows1.get("외부 규격", ""), (rows1.get("조명"), rows1.get("외부 규격")))
            bp1 = d1["bp"] or ""
            check("D5 admin 도면 링크(href) — h=1750 포함 · lm 없음", "h=1750" in bp1 and "lm=" not in bp1, bp1)

            d2 = card_data(Q_BIG)
            rows2 = dict((r[0], r[1]) for r in (d2["rows"] or []))
            check("D6 admin 4,000×4,000 시그니처 — 배지 +240,000원 · 사양 줄 둘레 15,120mm · +240,000원",
                  any("+240,000원" in x for x in d2["badges"]) and "15,120mm" in rows2.get("마감 트림", "") and "+240,000원" in rows2.get("마감 트림", ""),
                  (d2["badges"], rows2.get("마감 트림")))
            check("D7 admin 4,000×4,000 — 조명 COB 유지 · lm=cob 유지(회귀 0)", "COB 매립등 2구" in rows2.get("조명", "") and "lm=cob" in (d2["bp"] or ""), (rows2.get("조명"), d2["bp"]))

            d3 = card_data(Q_OLD)
            rows3 = dict((r[0], r[1]) for r in (d3["rows"] or []))
            check("D8 하위 호환 — tone·h 없는 기존 접수: 트림 배지 0 · '마감 트림' 행 0 · 조명 COB · 규격에 높이 없음 · lm=cob",
                  not any("트림" in x for x in d3["badges"]) and "마감 트림" not in rows3 and "COB 매립등 2구" in rows3.get("조명", "")
                  and rows3.get("외부 규격") == "1,500 × 1,800 mm" and "lm=cob" in (d3["bp"] or ""),
                  (d3["badges"], rows3.get("외부 규격"), d3["bp"]))

            d4 = card_data(Q_ART)
            rows4 = dict((r[0], r[1]) for r in (d4["rows"] or []))
            check("D9 02 투톤 아트보드 — 배지 '투톤 트림 02 투톤 · 상단 연베이지 · 하단 진그레이' · 사양 줄 · 레일등 유지",
                  any("투톤 트림" in x and "상단 연베이지" in x and "하단 진그레이" in x for x in d4["badges"])
                  and rows4.get("마감 트림", "").startswith("02 투톤") and "레일등" in rows4.get("조명", ""),
                  (d4["badges"], rows4.get("마감 트림"), rows4.get("조명")))
            check("D10 admin 콘솔·페이지 오류 0", not errs, errs[:4])
            shot(pg, "admin-390")
            ctx.close()

        b.close()
    out["fail"] = fails
    out["pass"] = sum(1 for c in out["checks"] if c["ok"])
    out["total"] = len(out["checks"])
    out["result"] = "PASS" if not fails else "FAIL"
    print(f"\n=== {args.tag}: PASS {out['pass']} / {out['total']} · FAIL {len(fails)} ===")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    if httpd:
        httpd.shutdown()
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())

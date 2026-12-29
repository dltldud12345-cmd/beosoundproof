#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""3D→견적→도면 왕복 누락 수정 검증 — 2026-12-29 (Track 2)

발견한 결함(새 엣지케이스)
  P1  quote.html `bpParamsOf()` — [설계도](blueprint) 링크에 저층 외고(h)·02/03 트림(fin)·
      투톤 하단색(low)·방염(fm)이 빠져 3D에서 고른 사양이 도면에서 01 스탠다드·2,195mm·
      비방염으로 열림. 3D 직접 접수 [설계도](simQueryStr)도 tone/tl/mo 키라 blueprint 가 못 읽음.
  P2  blueprint.html URL 복원 — fm=1 미입력, tone/tl/mo(3D 라벨) 미지원, 3D '화이트' 몰딩이
      도면 정본 '백색'과 다른 이름으로 고정됨.
  P2  quote.html '원래 사양으로 되돌리기' — 추천 조합(combo)을 골랐다 되돌리면 조합 칩·기준 사진·
      '스타일·조명' 요약 줄이 바뀐 조합 이름으로 남음 (색은 원래대로 돌아갔는데 요약이 모순).

검증
  ① tone=art · tl=gray_d (연그레이+메이플) → quote → [설계도] URL fin=art·low=진그레이·mc=백색
     → blueprint finTrim=art · bbLow=진그레이 · moldColor=백색 · 02 투톤 발주표
  ② tone=slat → [설계도] fin=slat → blueprint finTrim=slat · 03 시그니처 재단표
  ③ 저층 h=1750 → [설계도] h=1750 · lm 없음 → blueprint H=1750 · lowLight · 원형 직부등 1구
  ④ 방염 fm=1 → [설계도] fm=1 → blueprint bbFlame=flame
  ⑤ 3D 직접 [설계도](blueprintHref: tone/tl/mo 키) → blueprint 가 fin/low/mc 로 읽음 (하위 호환)
  ⑥ quote 조합 선택 → '원래 사양으로 되돌리기' → 조합 칩·기준 사진·스타일 줄이 색과 일치
  ⑦ 기본 도면(파라미터 없음) 회귀 없음 — finTrim off · bbLow 화이트 · bbFlame non · 자동 몰딩
  ⑧ 390×844 저층 케이스 가로 넘침 0 · 콘솔/페이지 에러 0
  ⑨ WebGL 폴백 안내 — 홈에서 넘어온 사양(?model=ssp&w=2000&d=2000) 요약 · 간편 견적 CTA(quote.html?sim=1…) ·
     폴백 안에 잘림 없음 · 가로 넘침 0 (1280/390)
  ⑩ checkout-beta '3D에서 다시 보기'(p3dBack) 왕복 — gr·w·d 만 담겨 와도 저장한 공유 코드로 3D 구성 유지 ·
     다른 등급으로 돌아오면 옛 구성으로 덮지 않음

사용:
  python3 scripts/verify-blueprint-quote-roundtrip-20261229.py --root <site root> --out verify.json
  python3 scripts/verify-blueprint-quote-roundtrip-20261229.py --live --out verify_live.json
읽기 전용 — 접수는 Playwright route 로 가로채 실제 전송 0. Supabase RPC 는 모의 응답.
"""
import argparse, functools, http.server, json, os, socketserver, sys, threading, urllib.parse
from playwright.sync_api import sync_playwright

for _lib in ("/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/.libs/lib/x86_64-linux-gnu"):
    if os.path.isdir(_lib) and _lib not in os.environ.get("LD_LIBRARY_PATH", ""):
        os.environ["LD_LIBRARY_PATH"] = _lib + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")

CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"]
LIVE = "https://beosoundproof.com/"
ADMIN_STUB = "try { localStorage.setItem('beo_relocation_admin_key','localtest'); } catch(e){}"
NO_WEBGL = "try { Object.defineProperty(window, 'WebGLRenderingContext', { value: undefined, configurable: true }); } catch(e){}"

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

def start_server(root):
    srv = Srv(("127.0.0.1", 0), functools.partial(Quiet, directory=root))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, "http://127.0.0.1:%d/" % port

BP_PROBE = r"""() => {
  const val = id => { const e = document.getElementById(id); return e ? e.value : null; };
  const seg = id => { const e = document.getElementById(id); const b = e && e.querySelector('button[aria-pressed="true"]'); return b ? b.dataset.v : null; };
  let m = null;
  try { m = window.__beo && window.__beo.model; } catch(e){}
  const body = document.body.innerText || '';
  return {
    H: val('H'), finTrim: val('finTrim'), bbColor: val('bbColor'), bbLow: val('bbLow'),
    slatColor: val('slatColor'), floorColor: val('floorColor'), moldColor: val('moldColor'),
    moldPh: (document.getElementById('moldColor') || {}).placeholder || '',
    lightMode: seg('lightMode'), ledTemp: seg('ledTemp'), projectWin: seg('projectWin'),
    winSpec: seg('winSpec'), bbFlame: seg('bbFlame'), lineFace: seg('lineFace'), grade: seg('grade'),
    lowLight: !!(m && m.lowLight), mLightMode: m ? m.lightMode : null,
    bodyHas: { 원형직부등: body.includes('원형 직부등 1구'), 시그니처: body.includes('03 시그니처'),
               투톤: body.includes('02 투톤'), 비방염줄: /연베이지 아트보드 비방염|아트보드 비방염/.test(body) },
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
  };
}"""

COMBO_PROBE = r"""() => {
  const val = n => { const e = document.querySelector('#q-form input[name="' + n + '"]:checked'); return e ? e.value : ''; };
  const txt = id => { const e = document.getElementById(id); return e ? (e.textContent || '').replace(/\s+/g, ' ').trim() : ''; };
  const rows = {};
  document.querySelectorAll('#bsum-list .bsum-row').forEach(r => {
    rows[r.querySelector('dt').textContent.replace(/\s+/g, ' ').trim()] = r.querySelector('dd').textContent.replace(/\s+/g, ' ').trim();
  });
  const ch = document.getElementById('x-changed');
  return { combo: val('combo'), board: val('board'), slat: val('slat'), row: rows['스타일·조명'] || '',
           refName: txt('ref-name'), xsumOpt: txt('xsum-opt'), changedHidden: ch ? ch.hidden : null,
           overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth };
}"""

def qs(url, k):
    try:
        return urllib.parse.parse_qs(urllib.parse.urlparse(url).query, keep_blank_values=True).get(k, [""])[0]
    except Exception:
        return ""

def qs_has(url, k):
    return k in urllib.parse.parse_qs(urllib.parse.urlparse(url).query, keep_blank_values=True)

class Checker:
    def __init__(self):
        self.checks = []
    def ck(self, scen, name, ok, detail=""):
        ok = bool(ok)
        self.checks.append({"scen": scen, "name": name, "ok": ok, "detail": str(detail)[:900]})
        print(("PASS " if ok else "FAIL ") + "[%s] %s" % (scen, name) + ((" :: " + str(detail)[:400]) if not ok else ""), flush=True)

def new_ctx(browser, base, vw, vh, mobile=False, admin=False):
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1, is_mobile=mobile, has_touch=mobile)
    if admin:
        ctx.add_init_script(ADMIN_STUB)
    pg = ctx.new_page()
    logs = []
    pg.on("console", lambda m: logs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: logs.append(str(e)))
    return ctx, pg, logs

def stub_rpc(route):
    route.fulfill(status=200, content_type="application/json", body="[]")

def flow_3d_to_bp(browser, base, ck, scen, cfg_rel, vw=1280, vh=844, mobile=False):
    """3D → quote → 접수 가로채기 → [설계도] URL → blueprint 로드."""
    out = {}
    ctx, pg, logs = new_ctx(browser, base, vw, vh, mobile)
    pg.route("**/rest/v1/**", stub_rpc)
    pg.goto(base + cfg_rel, wait_until="domcontentloaded")
    pg.wait_for_function("() => window.__beo && window.__beo.state && document.querySelector('#ctaQuote')", timeout=30000)
    pg.wait_for_timeout(1200)
    cfg = pg.evaluate("""() => ({ href: document.querySelector('#ctaQuote').getAttribute('href') || '',
        bpHref: (window.__beo.blueprintHref ? window.__beo.blueprintHref(window.__beo.simSpec()) : ''),
        state: { tone: window.__beo.state.tone, toneLow: window.__beo.state.toneLow, light: window.__beo.state.light, flame: window.__beo.state.flame } })""")
    ck.ck(scen, "3D 로드 · 에러 0", len(logs) == 0, logs[:3])
    ctx.close()
    out["cfg"] = cfg

    captured = {}
    def handle(route):
        try:
            captured["body"] = route.request.post_data
        except Exception as e:
            captured["err"] = str(e)
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "id": "verify0001"}))
    ctx2, pg2, logs2 = new_ctx(browser, base, vw, vh, mobile)
    pg2.route("**/rest/v1/**", handle)
    pg2.goto(base + cfg["href"], wait_until="domcontentloaded")
    pg2.wait_for_function("() => window.BEOQ_SIM_SPEC && document.getElementById('xsum-total') && document.getElementById('xsum-total').textContent.trim() !== '—'", timeout=20000)
    pg2.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
    pg2.wait_for_timeout(3200)
    pg2.evaluate("""() => {
      const set = (id, v) => { const e = document.getElementById(id); if (!e) return; e.value = v;
        e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); };
      set('name', '검증용'); set('phone', '010-0000-0000'); set('area', '김포시 구래동');
    }""")
    pg2.check("#agree", force=True)
    pg2.wait_for_timeout(150)
    pg2.click("#submit", force=True)
    pg2.wait_for_timeout(1500)
    memo = ""
    try:
        memo = json.loads(captured.get("body") or "")["p"]["memo"]
    except Exception:
        pass
    lines = memo.split("\n")
    bp_url = next((l for l in lines if l.startswith("[설계도]")), "").replace("[설계도]", "").strip()
    out["bp_url"] = bp_url
    out["sim_line"] = next((l for l in lines if l.startswith("[SIM_SPEC]")), "")
    ck.ck(scen, "quote 접수 가로채기 · [설계도] URL 있음", bool(bp_url), memo[:200])
    ck.ck(scen, "quote 로드 · 에러 0", len(logs2) == 0, logs2[:3])
    ck.ck(scen, "quote 가로 넘침 0", pg2.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0, "")
    ctx2.close()

    if bp_url:
        rel = bp_url.replace("https://beosoundproof.com/", "")
        ctx3, pg3, logs3 = new_ctx(browser, base, vw, vh, mobile, admin=True)
        pg3.route("**/*", lambda r: stub_rpc(r) if "supabase.co" in r.request.url else r.continue_())
        pg3.goto(base + rel, wait_until="load")
        pg3.wait_for_function("() => window.__beo && window.__beo.model && document.getElementById('finTrim')", timeout=25000)
        try:
            pg3.wait_for_function("() => document.getElementById('gate') && document.getElementById('gate').hidden", timeout=8000)
        except Exception:
            pass
        pg3.wait_for_timeout(800)
        out["bp"] = pg3.evaluate(BP_PROBE)
        ck.ck(scen, "blueprint 로드 · 에러 0", len(logs3) == 0, logs3[:3])
        ck.ck(scen, "blueprint 가로 넘침 0", out["bp"]["overflow"] == 0, out["bp"]["overflow"])
        ctx3.close()
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--out", required=True)
    ap.add_argument("--shots", default=None)
    a = ap.parse_args()
    srv = None
    if a.live:
        base = LIVE
    else:
        srv, base = start_server(a.root)
    ck = Checker()
    res = {"base": base, "cases": {}}
    if a.shots:
        os.makedirs(a.shots, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=CHROME_ARGS)

        # ① 02 투톤
        r = flow_3d_to_bp(browser, base, ck, "①투톤", "configurator.html?w=2000&d=2000&gr=single&tone=art&tl=gray_d&bb=" + urllib.parse.quote("연그레이") + "&sl=" + urllib.parse.quote("메이플"))
        res["cases"]["art"] = r
        u, bp = r.get("bp_url", ""), r.get("bp", {})
        ck.ck("①투톤", "[설계도] fin=art · low=진그레이 · mc=백색", qs(u, "fin") == "art" and qs(u, "low") == "진그레이" and qs(u, "mc") == "백색", u)
        ck.ck("①투톤", "blueprint finTrim=art", bp.get("finTrim") == "art", bp.get("finTrim"))
        ck.ck("①투톤", "blueprint bbLow=진그레이 · bbColor=연그레이", bp.get("bbLow") == "진그레이" and bp.get("bbColor") == "연그레이", (bp.get("bbLow"), bp.get("bbColor")))
        ck.ck("①투톤", "blueprint moldColor=백색 (도면 정본)", bp.get("moldColor") == "백색", (bp.get("moldColor"), bp.get("moldPh")))

        # ② 03 시그니처
        r = flow_3d_to_bp(browser, base, ck, "②시그니처", "configurator.html?w=2100&d=2200&gr=plus&tone=slat&bb=" + urllib.parse.quote("화이트") + "&sl=" + urllib.parse.quote("내추럴 오크"))
        res["cases"]["slat"] = r
        u, bp = r.get("bp_url", ""), r.get("bp", {})
        ck.ck("②시그니처", "[설계도] fin=slat", qs(u, "fin") == "slat", u)
        ck.ck("②시그니처", "blueprint finTrim=slat · 03 시그니처 본문", bp.get("finTrim") == "slat" and bp.get("bodyHas", {}).get("시그니처"), bp.get("finTrim"))

        # ③ 저층 1,750
        r = flow_3d_to_bp(browser, base, ck, "③저층1750", "configurator.html?w=2000&d=2000&gr=single&h=1750")
        res["cases"]["low"] = r
        u, bp = r.get("bp_url", ""), r.get("bp", {})
        ck.ck("③저층1750", "[설계도] h=1750 · lm 없음", qs(u, "h") == "1750" and not qs_has(u, "lm"), u)
        ck.ck("③저층1750", "blueprint H=1750 · lowLight · lightMode slim", bp.get("H") == "1750" and bp.get("lowLight") and bp.get("mLightMode") == "slim", (bp.get("H"), bp.get("lowLight"), bp.get("mLightMode")))
        ck.ck("③저층1750", "blueprint 본문 원형 직부등 1구", bp.get("bodyHas", {}).get("원형직부등"), bp.get("bodyHas"))

        # ④ 방염
        r = flow_3d_to_bp(browser, base, ck, "④방염", "configurator.html?w=2000&d=2000&gr=single&fm=1")
        res["cases"]["flame"] = r
        u, bp = r.get("bp_url", ""), r.get("bp", {})
        ck.ck("④방염", "[설계도] fm=1", qs(u, "fm") == "1", u)
        ck.ck("④방염", "blueprint bbFlame=flame", bp.get("bbFlame") == "flame", bp.get("bbFlame"))
        ck.ck("④방염", "blueprint 발주표 비방염 표기 아님", not bp.get("bodyHas", {}).get("비방염줄"), bp.get("bodyHas"))

        # ⑤ 3D 직접 [설계도](blueprintHref) — tone/tl/mo 키 하위 호환
        ctx, pg, logs = new_ctx(browser, base, 1280, 844)
        pg.route("**/rest/v1/**", stub_rpc)
        pg.goto(base + "configurator.html?w=2000&d=2000&gr=single&tone=art&tl=gray_d&bb=" + urllib.parse.quote("연그레이") + "&sl=" + urllib.parse.quote("메이플"), wait_until="domcontentloaded")
        pg.wait_for_function("() => window.__beo && window.__beo.blueprintHref && window.__beo.simSpec", timeout=30000)
        pg.wait_for_timeout(1200)
        bpHref = pg.evaluate("() => window.__beo.blueprintHref(window.__beo.simSpec())")
        ctx.close()
        res["cases"]["direct_bpHref"] = bpHref
        ck.ck("⑤3D직접", "blueprintHref 에 tone/tl/mo 키 (기존 3D 링크)", qs(bpHref, "tone") == "art" and qs(bpHref, "tl") == "gray_d", bpHref)
        ctx3, pg3, logs3 = new_ctx(browser, base, 1280, 844, admin=True)
        pg3.route("**/*", lambda r: stub_rpc(r) if "supabase.co" in r.request.url else r.continue_())
        pg3.goto(base + bpHref, wait_until="load")
        pg3.wait_for_function("() => window.__beo && window.__beo.model && document.getElementById('finTrim')", timeout=25000)
        try:
            pg3.wait_for_function("() => document.getElementById('gate') && document.getElementById('gate').hidden", timeout=8000)
        except Exception:
            pass
        pg3.wait_for_timeout(800)
        bp = pg3.evaluate(BP_PROBE)
        res["cases"]["direct_bp"] = bp
        ck.ck("⑤3D직접", "blueprint tone→finTrim art · tl→bbLow 진그레이 · mo=화이트→백색",
              bp.get("finTrim") == "art" and bp.get("bbLow") == "진그레이" and bp.get("moldColor") == "백색",
              (bp.get("finTrim"), bp.get("bbLow"), bp.get("moldColor")))
        ck.ck("⑤3D직접", "blueprint 로드 에러 0", len(logs3) == 0, logs3[:3])
        ctx3.close()

        # ⑥ quote 조합 선택 → 원래 사양으로 되돌리기
        qrel = "quote.html?" + urllib.parse.urlencode({"sim": "1", "w": "2000", "d": "2000", "gr": "single", "da": "right", "hg": "right", "lf": "back", "lm": "cob", "bb": "연그레이", "sl": "메이플", "mo": "화이트", "fl": "멜로우 오크"})
        ctx, pg, logs = new_ctx(browser, base, 1280, 844)
        pg.route("**/rest/v1/**", stub_rpc)
        pg.goto(base + qrel, wait_until="domcontentloaded")
        pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.getElementById('xsum-total') && document.getElementById('xsum-total').textContent.trim() !== '—'", timeout=20000)
        pg.wait_for_timeout(600)
        init = pg.evaluate(COMBO_PROBE)
        pg.evaluate("""() => { const e = document.querySelector('#q-form input[name="combo"][value="클린 화이트"]'); e.checked = true; e.dispatchEvent(new Event('change', {bubbles:true})); }""")
        pg.wait_for_timeout(400)
        mid = pg.evaluate(COMBO_PROBE)
        pg.evaluate("() => { const b = document.getElementById('x-restore'); if (b) b.click(); }")
        pg.wait_for_timeout(500)
        rest = pg.evaluate(COMBO_PROBE)
        res["cases"]["combo"] = {"init": init, "mid": mid, "rest": rest}
        ck.ck("⑥되돌리기", "조합 선택 → board 화이트·slat 004 화이트워시 · 요약 '클린 화이트'", mid.get("combo") == "클린 화이트" and mid.get("board") == "화이트" and mid.get("row", "").startswith("클린 화이트"), mid)
        ck.ck("⑥되돌리기", "되돌리기 → board 연그레이 · slat 005 메이플 복원", rest.get("board") == "연그레이" and rest.get("slat") == "005 메이플", rest)
        ck.ck("⑥되돌리기", "되돌리기 → 조합 칩 '직접 고르기' · 기준 사진 '직접 고르기'", rest.get("combo") == "직접 고르기" and rest.get("refName") == "직접 고르기", (rest.get("combo"), rest.get("refName")))
        ck.ck("⑥되돌리기", "되돌리기 → 스타일 줄이 색과 일치 (클린 화이트 0 · 아트보드 연그레이 · 005 메이플)",
              "클린 화이트" not in rest.get("row", "") and "아트보드 연그레이" in rest.get("row", "") and "005 메이플" in rest.get("row", ""), rest.get("row"))
        ck.ck("⑥되돌리기", "되돌리기 → 변경 배너 숨김 · 에러 0", rest.get("changedHidden") is True and len(logs) == 0, (rest.get("changedHidden"), logs[:3]))
        ctx.close()

        # ⑦ 기본 도면 회귀
        ctx, pg, logs = new_ctx(browser, base, 1280, 900, admin=True)
        pg.route("**/*", lambda r: stub_rpc(r) if "supabase.co" in r.request.url else r.continue_())
        pg.goto(base + "blueprint.html", wait_until="load")
        pg.wait_for_function("() => window.__beo && window.__beo.model && document.getElementById('finTrim')", timeout=25000)
        try:
            pg.wait_for_function("() => document.getElementById('gate') && document.getElementById('gate').hidden", timeout=8000)
        except Exception:
            pass
        pg.wait_for_timeout(600)
        d0 = pg.evaluate(BP_PROBE)
        res["cases"]["default"] = d0
        ck.ck("⑦기본도면", "finTrim off · bbLow 화이트 · bbFlame non · H 2195",
              d0.get("finTrim") == "off" and d0.get("bbLow") == "화이트" and d0.get("bbFlame") == "non" and d0.get("H") == "2195", d0)
        ck.ck("⑦기본도면", "기본 몰딩 자동 메이플 · 에러 0", d0.get("moldColor") == "메이플" and len(logs) == 0, (d0.get("moldColor"), logs[:3]))
        ctx.close()

        # ⑧ 390 저층
        r = flow_3d_to_bp(browser, base, ck, "⑧390저층", "configurator.html?w=2000&d=2000&gr=single&h=1750", 390, 844, True)
        res["cases"]["low390"] = r
        bp = r.get("bp", {})
        ck.ck("⑧390저층", "받은 blueprint H=1750 · lowLight · 원형 직부등 1구", bp.get("H") == "1750" and bp.get("lowLight") and bp.get("bodyHas", {}).get("원형직부등"), bp.get("H"))

        # ⑨ WebGL 폴백 안내 — 사양 요약 · 간편 견적 CTA
        for vpname, vw, vh, mobile in (("1280", 1280, 844, False), ("390", 390, 844, True), ("360", 360, 800, True)):
            ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1, is_mobile=mobile, has_touch=mobile)
            ctx.add_init_script(NO_WEBGL)
            pg, logs = ctx.new_page(), []
            pg.on("console", lambda m: logs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: logs.append(str(e)))
            pg.route("**/rest/v1/**", stub_rpc)
            pg.goto(base + "configurator.html?model=ssp&w=2000&d=2000", wait_until="load")
            pg.wait_for_function("() => document.getElementById('stageFallback') && document.getElementById('stageFallback').classList.contains('on')", timeout=20000)
            pg.wait_for_timeout(900)
            fb = pg.evaluate("""() => {
              const fb = document.getElementById('stageFallback'), spec = document.getElementById('sfSpec'), sq = document.getElementById('sfQuote');
              const stage = fb ? fb.parentElement : null;
              const s = stage ? stage.getBoundingClientRect() : null;
              const items = fb ? Array.from(fb.children).map(c => c.getBoundingClientRect()) : [];
              return { on: fb ? fb.classList.contains('on') : null, specHidden: spec ? spec.hidden : null,
                spec: spec ? spec.textContent : '', href: sq ? sq.getAttribute('href') : '',
                overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                bottomOver: (s && items.length) ? Math.round(Math.max(...items.map(i => i.bottom)) - s.bottom) : null,
                topGap: (s && items.length) ? Math.round(Math.min(...items.map(i => i.top)) - s.top) : null };
            }""")
            res["cases"]["fallback_" + vpname] = fb
            ck.ck("⑨폴백" + vpname, "폴백 on · 사양 요약(홈 ss+2000×2000 → 슈퍼싱글 플러스 · 4,800,000원)",
                  fb.get("on") and not fb.get("specHidden") and "슈퍼싱글 플러스" in fb.get("spec", "") and "2,000×2,000" in fb.get("spec", "") and "4,800,000원" in fb.get("spec", ""), fb.get("spec"))
            ck.ck("⑨폴백" + vpname, "간편 견적 CTA — quote.html?sim=1&w=2000&d=2000&gr=plus",
                  "quote.html?sim=1" in (fb.get("href") or "") and "w=2000" in (fb.get("href") or "") and "gr=plus" in (fb.get("href") or ""), fb.get("href"))
            ck.ck("⑨폴백" + vpname, "폴백 안에 잘림 없음 · 가로 넘침 0 · 에러 0",
                  fb.get("overflow") == 0 and (fb.get("bottomOver") is not None and fb.get("bottomOver") <= 0) and (fb.get("topGap") is not None and fb.get("topGap") >= 0) and len(logs) == 0, (fb, logs[:3]))
            ctx.close()

        # ⑩ checkout-beta '3D에서 다시 보기'(p3dBack) 왕복 — 3D 구성 유지
        STATE_JS = """() => { const S = window.__beo && window.__beo.state; if (!S) return null;
          return { w:S.w, d:S.d, model:S.model, artboard:S.artboard, slat:S.slat, slatPos:S.slatPos, slat2:S.slat2, molding:S.molding,
                   light:S.light, ledTemp:S.ledTemp, floor:S.floor, door:S.door, hinge:S.hinge, window:S.window, winPos:S.winPos,
                   project:S.project, flame:S.flame, floorvib:S.floorvib, tone:S.tone, toneLow:S.toneLow, ship:S.ship }; }"""
        cref = ("configurator-beta.html?w=2100&d=2200&gr=ssp&bb=" + urllib.parse.quote("진그레이") + "&sl=" + urllib.parse.quote("내추럴 오크")
                + "&fl=" + urllib.parse.quote("화이트 파인") + "&ws=800x800&wn=left&pj=in600&lm=rail_u&lt=6500&fm=1&tone=art&tl=gray_l&da=left&hg=left&sh=near")
        ctx, pg, logs = new_ctx(browser, base, 1280, 844)
        pg.route("**/*", lambda r: stub_rpc(r) if ("supabase.co" in r.request.url or "/rest/v1/" in r.request.url) else r.continue_())
        pg.goto(base + cref, wait_until="domcontentloaded")
        pg.wait_for_function("() => window.__beo && window.__beo.state && window.__beo.state.view !== undefined", timeout=40000)
        pg.wait_for_timeout(1500)
        orig = pg.evaluate(STATE_JS)
        pg.evaluate("() => document.querySelector('[data-checkout-3d]').click()")
        pg.wait_for_url("**/checkout-beta.html**", timeout=20000)
        pg.wait_for_timeout(1100)
        p3d = pg.get_attribute("#p3dBack", "href") or ""
        pg.click("#p3dBack")
        pg.wait_for_url("**/configurator-beta.html**", timeout=20000)
        pg.wait_for_function("() => window.__beo && window.__beo.state && window.__beo.state.view !== undefined", timeout=40000)
        pg.wait_for_timeout(1800)
        back = pg.evaluate(STATE_JS)
        diff = {k: [v, back.get(k)] for k, v in orig.items() if back.get(k) != v}
        res["cases"]["checkout_back"] = {"p3dBack": p3d, "diff": diff, "orig": orig, "back": back}
        ck.ck("⑩결제복귀", "p3dBack 링크는 종전처럼 gr·w·d만", "from=checkout" in p3d and "s=" not in p3d, p3d)
        ck.ck("⑩결제복귀", "복귀 후 3D 구성 전부 일치 (색·마루·창·조명·투톤·방염·경첩·운송)", len(diff) == 0, diff)
        ck.ck("⑩결제복귀", "복귀 로드 에러 0", len(logs) == 0, logs[:3])
        # 다른 등급으로 돌아오면 옛 구성으로 덮지 않음
        pg.goto(base + "configurator-beta.html?from=checkout&gr=double&w=2200&d=2400", wait_until="domcontentloaded")
        pg.wait_for_function("() => window.__beo && window.__beo.state && window.__beo.state.view !== undefined", timeout=40000)
        pg.wait_for_timeout(1200)
        other = pg.evaluate(STATE_JS)
        res["cases"]["checkout_back_other_tier"] = other
        ck.ck("⑩결제복귀", "다른 등급(db)으로 복귀 — 저장된 ssp 구성 미적용 (artboard 기본 · w=2200)",
              other.get("model") == "db" and other.get("w") == 2200 and other.get("artboard") != "gray_d", other)
        ctx.close()

        browser.close()
    if srv:
        srv.shutdown()
    total = len(ck.checks); passed = sum(1 for c in ck.checks if c["ok"])
    res["summary"] = {"total": total, "pass": passed, "fail": total - passed,
                      "fails": [c for c in ck.checks if not c["ok"]]}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("\n===== SUMMARY: %d/%d PASS · %d FAIL =====" % (passed, total, total - passed))
    print("saved", a.out)
    sys.exit(0 if passed == total else 1)

if __name__ == "__main__":
    main()

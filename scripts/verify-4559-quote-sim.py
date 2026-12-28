#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""#4559 quote 3D 인수 파라미터 pj·lm·lt 연동 검증 — 2026-12-28

재현(#dev #4559) → 수정 검증
  configurator.html 더블 2,200×2,400 · 03 시그니처(+120,000) · 바닥 화이트 파인 ·
  벽면창 1,200×800(+350,000) · 천장 프로젝트창 600×600(+230,000) · 레일등 ㄷ자(+100,000) ·
  중앙등 주광색 6500K → 04 견적 8,300,000원 → '이 사양으로 상담 신청서' → quote.html
  ① 재현 케이스
     · quote.html 합계 8,300,000원 (xsum == bp-total == bp2-total == qbar) · 3D 와 동일
     · 레일등 ㄷ자 라디오 checked · 천장 프로젝트창 600×600 checked · 중앙등 주광색 6500K checked
     · #xsum-opt · #bsum-list · #bp2-lines · 접수 메모 [SIM_SPEC] 반영 · 'ㄷ자 ㄷ자' 중복 0
     · 접수 가로채기(실제 전송 0) — [조명] 레일등 ㄷ자 · [중앙등] 주광색 (6500K) · [예상 견적] 8,300,000원
  ② 다른 lm/pj/lt 조합 — 3D 금액 == quote 금액
     · rail + pj=in + 4000K · rail_u + pj=in600 + 6500K + 시창 600×800 · cob + 6500K + 창 없음
     · cob + 4000K · rail + pj=in + 6500K + 투톤(tone=art)
  ③ 저층(h=1750) — 원형 직부등 1구 고정 · 색온도 4000K/6500K · COB 0 · lm=rail_u 가 와도 유지
  ④ 전 시나리오 1280×844 · 390×844 가로 넘침 0 · 콘솔/페이지 에러 0

사용:
  python3 scripts/verify-4559-quote-sim.py --root <before|wt> --out verify_before.json
  python3 scripts/verify-4559-quote-sim.py --live --out verify_live.json
"""
import argparse, functools, http.server, json, os, socketserver, threading, urllib.parse
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
LIB_CANDIDATES = ["/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/.libs/lib/x86_64-linux-gnu"]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib) and _lib not in os.environ.get("LD_LIBRARY_PATH", ""):
        os.environ["LD_LIBRARY_PATH"] = _lib + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")

CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"]
VIEWPORTS = [("1280x844", 1280, 844, False), ("390x844", 390, 844, True)]
CANON = "https://beosoundproof.com/"

# ① 재현 — 더블 2200×2400 · 레일등 ㄷ자 · 시창 1200×800 · 프로젝트창 in600 · 6500K · 화이트 파인 (+ 시그니처 클릭)
REPRO_URL = ("configurator.html?w=2200&d=2400&gr=double&lm=rail_u&ws=1200x800&pj=in600&lt=6500&fl="
             + urllib.parse.quote("화이트 파인"))

VARIANT_CFG = [
    ("②-1", "ss 2000×2000 레일등 · 프로젝트창 in · 4000K · 시창 800×800",
     "configurator.html?w=2000&d=2000&gr=single&lm=rail&ws=800x800&pj=in&lt=4000",
     {"total": "4,230,000원", "light": "레일등", "cen": "주백색 (4000K)",
      "opt": "천장 프로젝트창 1,200×600 (시스템에어컨 연동)", "win": "벽면 시창 (800×800)",
      "xsum": ["레일등 · 중앙등 주백색 4000K", "시창 800×800 +280,000원", "천장 프로젝트창 1,200×600 +350,000원"]}),
    ("②-2", "ssp 2000×2200 레일등 ㄷ자 · 프로젝트창 600×600 · 6500K · 시창 600×800",
     "configurator.html?w=2000&d=2200&gr=plus&lm=rail_u&ws=600x800&pj=in600&lt=6500",
     {"total": "5,512,000원", "light": "레일등 ㄷ자 (문 쪽 제외 3면)", "cen": "주광색 (6500K)",
      "opt": "천장 프로젝트창 600×600 (시스템에어컨 연동)", "win": "벽면 시창 (600×800)",
      "xsum": ["레일등 ㄷ자 · 중앙등 주광색 6500K", "시창 600×800 +240,000원", "천장 프로젝트창 600×600 +230,000원"]}),
    ("②-3", "db 2200×2400 COB · 창 없음 · 6500K",
     "configurator.html?w=2200&d=2400&gr=double&lm=cob&lt=6500",
     {"total": "7,500,000원", "light": "COB 매립등 2구 (주백색 4000K)", "cen": "주광색 (6500K)",
      "opt": None, "win": None,
      "xsum": ["COB 매립등 2구 · 중앙등 주광색 6500K"]}),
    ("②-4", "ss 2000×2000 COB · 창 없음 · 4000K",
     "configurator.html?w=2000&d=2000&gr=single&lm=cob",
     {"total": "3,600,000원", "light": "COB 매립등 2구 (주백색 4000K)", "cen": "주백색 (4000K)",
      "opt": None, "win": None,
      "xsum": ["COB 매립등 2구 · 중앙등 주백색 4000K"]}),
    ("②-5", "db 2200×2400 레일등 · 프로젝트창 in · 6500K · 02 투톤(art)",
     "configurator.html?w=2200&d=2400&gr=double&lm=rail&pj=in&lt=6500&tone=art&tl=gray_d",
     {"total": "7,850,000원", "light": "레일등", "cen": "주광색 (6500K)",
      "opt": "천장 프로젝트창 1,200×600 (시스템에어컨 연동)", "win": None,
      "xsum": ["투톤 아트보드", "레일등 · 중앙등 주광색 6500K", "천장 프로젝트창 1,200×600 +350,000원"]}),
]

LOW_URL = "configurator.html?h=1750"

INIT = r"""
  (function(){
    try {
      window.print = function(){ window.__printed = (window.__printed || 0) + 1; };
      window.__clipLog = [];
      if (navigator.clipboard) {
        navigator.clipboard.writeText = function(t){ window.__clipLog.push(t); return Promise.resolve(); };
      }
    } catch(e){}
  })();
"""

CFG_STATE = r"""() => {
  const S = window.__beo && window.__beo.state;
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  return {
    state: S ? { w:S.w, d:S.d, model:S.model, tone:S.tone, floor:S.floor, light:S.light,
                 ledTemp:S.ledTemp, window:S.window, project:S.project } : null,
    href: (() => { const a = document.querySelector('#ctaQuote'); return a ? a.getAttribute('href') : ''; })(),
    foot: norm((document.querySelector('#footPrice')||{}).textContent),
    quoteAmt: norm((document.querySelector('#quoteAmt')||{}).textContent),
    strim: Array.from(document.querySelectorAll('[data-strim]')).map(x => [x.dataset.strim, x.getAttribute('aria-pressed')])
  };
}"""

Q_STATE = r"""() => {
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const txt = s => { const e = document.querySelector(s); return e ? norm(e.textContent) : ''; };
  const val = (name) => { const e = document.querySelector('#q-form input[name="' + name + '"]:checked'); return e ? e.value : ''; };
  const vals = (name) => Array.from(document.querySelectorAll('#q-form input[name="' + name + '"]:checked')).map(e => e.value);
  const hidden = id => { const e = document.getElementById(id); return e ? e.value : ''; };
  const rows = {};
  document.querySelectorAll('#bsum-list .bsum-row').forEach(r => {
    rows[norm(r.querySelector('dt').textContent)] = norm(r.querySelector('dd').textContent);
  });
  const linesArr = Array.from(document.querySelectorAll('#bp2-lines li')).map(li => norm(li.textContent));
  const back = document.getElementById('xsum-back');
  const bodyTxt = document.body.innerText || '';
  const slim = document.querySelector('#q-form input[name="light"][value="원형 직부등 1구"]');
  const cob = document.querySelector('#q-form input[name="light"][value="COB 매립등 2구 (주백색 4000K)"]');
  return {
    isExpress: document.documentElement.classList.contains('is-express'),
    xsumOpt: txt('#xsum-opt'), xsumTotal: txt('#xsum-total'),
    bsumStyle: rows['스타일·조명'] || '', bsumOpt: rows['창·옵션'] || '',
    bpTotal: txt('#bp-total'), bp2Total: txt('#bp2-total'), qbarTotal: txt('#qb-total'),
    linesArr, lines: linesArr.join(' | '),
    memo: ((document.getElementById('memo') || {}).value || ''),
    hidden: { tone: hidden('q-tone'), tl: hidden('q-tl'), flmat: hidden('q-flmat'), h: hidden('q-h') },
    lightChecked: val('light'), cenChecked: val('cen'),
    optChecked: vals('opt'), winChecked: vals('win'),
    slimDisabled: slim ? !!slim.disabled : null, cobDisabled: cob ? !!cob.disabled : null,
    simSpec: (typeof window.BEOQ_SIM_SPEC === 'function') ? window.BEOQ_SIM_SPEC() : null,
    backHref: back ? back.getAttribute('href') : '',
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    hasChoSeulim: bodyTxt.includes('초슬림') || document.documentElement.outerHTML.includes('초슬림'),
    clipLog: (window.__clipLog || []).slice(-1)[0] || ''
  };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def serve(directory, port):
    srv = Server(("127.0.0.1", port), functools.partial(Quiet, directory=directory))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def qs_get(href, key):
    try:
        return urllib.parse.parse_qs(urllib.parse.urlparse(href).query, keep_blank_values=True).get(key, [""])[0]
    except Exception:
        return ""


def qs_has(href, key):
    try:
        return key in urllib.parse.parse_qs(urllib.parse.urlparse(href).query, keep_blank_values=True)
    except Exception:
        return False


class Checker:
    def __init__(self):
        self.checks, self.fails = [], []

    def ck(self, vp, scen, name, ok, detail=""):
        self.checks.append({"vp": vp, "scenario": scen, "name": name, "ok": bool(ok), "detail": str(detail)[:900]})
        if not ok:
            self.fails.append("[%s/%s] %s :: %s" % (vp, scen, name, str(detail)[:400]))
        print(("PASS " if ok else "FAIL ") + "%s %s · %s" % (vp, scen, name) + ((" :: " + str(detail)[:400]) if not ok else ""), flush=True)

    def summary(self):
        return {"total": len(self.checks), "pass": sum(1 for c in self.checks if c["ok"]),
                "fail": len(self.fails), "fails": self.fails}


def open_page(browser, base, rel, vw, vh, mobile, errs, intercept=None):
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1,
                              is_mobile=mobile, has_touch=mobile)
    ctx.add_init_script(INIT)
    pg = ctx.new_page()
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    if intercept is not None:
        pg.route("**/rest/v1/**", intercept)
    pg.goto(base + rel, wait_until="domcontentloaded")
    return ctx, pg


def read_cfg(browser, base, cfg_url, wait_ms=1200):
    errs = []
    ctx, pg = open_page(browser, base, cfg_url, 1280, 844, False, errs)
    pg.wait_for_function("() => window.__beo && window.__beo.state && document.querySelector('#ctaQuote')", timeout=30000)
    pg.wait_for_timeout(wait_ms)
    return ctx, pg, errs


def run_repro(browser, base, ck):
    """① 재현 — 3D 실제 클릭(시그니처) → 상담 신청서 링크 → quote."""
    vp0 = "1280x844"
    ctx, pg, errs0 = read_cfg(browser, base, REPRO_URL)
    pg.evaluate("""() => {
      const s = document.querySelector('[data-strim="signature"]'); if (s) s.click();
    }""")
    pg.wait_for_timeout(700)
    cfg = pg.evaluate(CFG_STATE)
    ctx.close()
    st = cfg.get("state") or {}
    ck.ck(vp0, "①", "3D 상태 — db 2200×2400 · 시그니처(tone=slat) · 화이트 파인 · rail_u · 1200×800 · in600 · 6500K",
          st.get("model") == "db" and st.get("w") == 2200 and st.get("d") == 2400 and st.get("tone") == "slat"
          and st.get("floor") == "pine" and st.get("light") == "rail_u" and st.get("window") == "1200x800"
          and st.get("project") == "in600" and st.get("ledTemp") == "6500", st)
    ck.ck(vp0, "①", "3D 04 견적 합계 8,300,000원 (footPrice == quoteAmt)",
          "8,300,000원" in cfg.get("foot", "") and "8,300,000원" in cfg.get("quoteAmt", ""),
          {"foot": cfg.get("foot"), "quoteAmt": cfg.get("quoteAmt")})
    href = cfg.get("href") or ""
    ck.ck(vp0, "①", "상담 신청서 링크 — sim=1 · lm=rail_u · pj=in600 · lt=6500 · ws=1200x800 · tone=slat · gr=double",
          qs_get(href, "sim") == "1" and qs_get(href, "lm") == "rail_u" and qs_get(href, "pj") == "in600"
          and qs_get(href, "lt") == "6500" and qs_get(href, "ws") == "1200x800"
          and qs_get(href, "tone") == "slat" and qs_get(href, "gr") == "double"
          and qs_get(href, "w") == "2200" and qs_get(href, "d") == "2400", href)
    ck.ck(vp0, "①", "3D 페이지 콘솔·페이지 에러 0 · 시그니처 버튼 활성", len(errs0) == 0
          and ["signature", "true"] in (cfg.get("strim") or []), {"errs": errs0[:3], "strim": cfg.get("strim")})

    for vp, vw, vh, mobile in VIEWPORTS:
        errs = []
        ctx, pg = open_page(browser, base, href, vw, vh, mobile, errs)
        pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
        pg.wait_for_timeout(900)
        q = pg.evaluate(Q_STATE)
        xo = q["xsumOpt"]
        ck.ck(vp, "①", "★합계 8,300,000원 (xsum == bp-total == bp2-total == qbar)",
              q["xsumTotal"] == "8,300,000원" and q["bpTotal"] == "8,300,000원"
              and q["bp2Total"] == "8,300,000원" and q["qbarTotal"] == "8,300,000원",
              {k: q[k] for k in ("xsumTotal", "bpTotal", "bp2Total", "qbarTotal")})
        ck.ck(vp, "①", "★조명 라디오 = 레일등 ㄷ자 (문 쪽 제외 3면)",
              q["lightChecked"] == "레일등 ㄷ자 (문 쪽 제외 3면)", q["lightChecked"])
        ck.ck(vp, "①", "★중앙등 색온도 = 주광색 (6500K)",
              q["cenChecked"] == "주광색 (6500K)", q["cenChecked"])
        ck.ck(vp, "①", "★천장 프로젝트창 600×600 체크 (1,200×600 아님)",
              q["optChecked"] == ["천장 프로젝트창 600×600 (시스템에어컨 연동)"], q["optChecked"])
        ck.ck(vp, "①", "벽면 시창 1,200×800 체크",
              q["winChecked"] == ["벽면 시창 (1,200×800)"], q["winChecked"])
        ck.ck(vp, "①", "★#xsum-opt — 레일등 ㄷ자 · 6500K · 프로젝트창 +230,000원 · 시그니처 +120,000원 · 화이트 파인",
              "레일등 ㄷ자" in xo and "중앙등 주광색 6500K" in xo and "천장 프로젝트창 600×600 +230,000원" in xo
              and "시그니처 트림 +120,000원" in xo and "마루 화이트 파인" in xo and "시창 1,200×800 +350,000원" in xo, xo)
        ck.ck(vp, "①", "★#xsum-opt 'ㄷ자 ㄷ자' 중복 0 · 'ㄷ자' 1회",
              "ㄷ자 ㄷ자" not in xo and xo.count("ㄷ자") == 1, {"xsum": xo, "count": xo.count("ㄷ자")})
        ck.ck(vp, "①", "#bsum-list 스타일·조명 — 레일등 ㄷ자 +100,000원 · 중앙등 주광색 6500K · 시그니처 +120,000원",
              "레일등 ㄷ자 +100,000원" in q["bsumStyle"] and "중앙등 주광색 6500K" in q["bsumStyle"]
              and "시그니처 트림 +120,000원" in q["bsumStyle"] and "마루 화이트 파인" in q["bsumStyle"], q["bsumStyle"])
        ck.ck(vp, "①", "#bsum-list 창·옵션 — 천장 프로젝트창 600×600 +230,000원 · 시창 1,200×800 +350,000원",
              "천장 프로젝트창 600×600 +230,000원 (시스템에어컨 연동)" in q["bsumOpt"]
              and "시창 1,200×800 +350,000원" in q["bsumOpt"], q["bsumOpt"])
        ck.ck(vp, "①", "#bp2-lines 금액 내역 — 레일등 ㄷ자 +100,000원 · 천장 프로젝트창 600×600 +230,000원 · 합계 8,300,000원",
              "레일등 ㄷ자 (문 쪽 제외 3면)+100,000원" in q["lines"]
              and "천장 프로젝트창 600×600+230,000원" in q["lines"]
              and "시그니처 트림+120,000원" in q["lines"]
              and "8,300,000원" in q["lines"], q["lines"][-500:])
        ck.ck(vp, "①", "#bp2-lines 'ㄷ자 ㄷ자' 중복 0",
              "ㄷ자 ㄷ자" not in q["lines"], q["lines"][-300:])
        ss = q.get("simSpec") or {}
        ck.ck(vp, "①", "[SIM_SPEC] light=rail_u · lt=6500 · pr=in600 · win=1200x800 · tone=slat · fl=pine",
              ss.get("light") == "rail_u" and ss.get("lt") == "6500" and ss.get("pr") == "in600"
              and ss.get("win") == "1200x800" and ss.get("tone") == "slat" and ss.get("fl") == "pine"
              and ss.get("w") == 2200 and ss.get("d") == 2400, ss)
        ck.ck(vp, "①", "자동 메모 — 천장 프로젝트창 600×600 · 시그니처 트림 · 마루 화이트 파인 포함",
              "천장 프로젝트창 600×600" in q["memo"] and "시그니처 트림" in q["memo"]
              and "마루 화이트 파인" in q["memo"], q["memo"][:400])
        ck.ck(vp, "①", "3D 복귀 링크 — lm=rail_u · pj=in600 · lt=6500 유지",
              qs_get(q["backHref"], "lm") == "rail_u" and qs_get(q["backHref"], "pj") == "in600"
              and qs_get(q["backHref"], "lt") == "6500", q["backHref"][:400])
        ck.ck(vp, "①", "가로 넘침 0 · 콘솔/페이지 에러 0 · '초슬림' 0",
              q["overflow"] <= 0 and len(errs) == 0 and not q["hasChoSeulim"],
              {"overflow": q["overflow"], "errs": errs[:3], "cho": q["hasChoSeulim"]})
        ctx.close()

    # 접수 가로채기 (1280 · 실제 전송 0)
    captured = {}

    def handle(route):
        try:
            captured["body"] = route.request.post_data
        except Exception as e:
            captured["err"] = str(e)
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "id": "test4559abcd"}))

    errs = []
    ctx, pg = open_page(browser, base, href, 1280, 844, False, errs, intercept=handle)
    pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
    pg.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
    pg.wait_for_timeout(3200)
    pg.evaluate("""() => {
      const set = (id, v) => { const e = document.getElementById(id); if (!e) return; e.value = v;
        e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); };
      set('name', '검증용'); set('phone', '010-0000-0018'); set('area', '김포시 구래동');
    }""")
    pg.check("#agree", force=True)
    pg.wait_for_timeout(150)
    pg.click("#submit", force=True)
    pg.wait_for_timeout(1500)
    body = captured.get("body") or ""
    memo = ""
    try:
        memo = json.loads(body)["p"]["memo"]
    except Exception:
        pass
    sim_line = next((l for l in memo.split("\n") if l.startswith("[SIM_SPEC]")), "")
    ck.ck("1280x844", "①", "접수 가로채기 성공 (실제 전송 0)", bool(body), captured.get("err", ""))
    ck.ck("1280x844", "①", "접수 메모 [조명] 레일등 ㄷ자 (문 쪽 제외 3면) · [중앙등] 주광색 (6500K)",
          "[조명] 레일등 ㄷ자 (문 쪽 제외 3면)" in memo and "[중앙등] 주광색 (6500K)" in memo, memo[:500])
    ck.ck("1280x844", "①", "접수 메모 [추가 옵션] 천장 프로젝트창 600×600 · [예상 견적] 8,300,000원",
          "[추가 옵션] 천장 프로젝트창 600×600 (시스템에어컨 연동)" in memo
          and "[예상 견적] 8,300,000원" in memo, memo[:600])
    ck.ck("1280x844", "①", "접수 메모 [SIM_SPEC] light=rail_u · lt=6500 · pr=in600",
          '"light":"rail_u"' in sim_line and '"lt":"6500"' in sim_line and '"pr":"in600"' in sim_line, sim_line)
    ck.ck("1280x844", "①", "접수 가로채기 콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
    ctx.close()


def run_variants(browser, base, ck):
    """② 다른 lm/pj/lt 조합 — 3D 금액 == quote 금액."""
    for scen, label, cfg_url, exp in VARIANT_CFG:
        ctx, pg, errs0 = read_cfg(browser, base, cfg_url)
        cfg = pg.evaluate(CFG_STATE)
        ctx.close()
        href = cfg.get("href") or ""
        foot = cfg.get("foot", "")
        ck.ck("1280x844", scen, "3D 합계 == " + exp["total"] + " · 링크 전달 (" + label + ")",
              exp["total"] in foot and "sim=1" in href, {"foot": foot, "href": href[:300], "errs": errs0[:2]})
        for vp, vw, vh, mobile in VIEWPORTS:
            errs = []
            ctx, pg = open_page(browser, base, href, vw, vh, mobile, errs)
            pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
            pg.wait_for_timeout(800)
            q = pg.evaluate(Q_STATE)
            ss = q.get("simSpec") or {}
            ok_total = (q["xsumTotal"] == exp["total"] and q["bpTotal"] == exp["total"]
                        and q["bp2Total"] == exp["total"] and q["qbarTotal"] == exp["total"])
            ck.ck(vp, scen, "★" + label + " — quote 합계 " + exp["total"] + " (3D 와 동일)",
                  ok_total, {k: q[k] for k in ("xsumTotal", "bpTotal", "bp2Total", "qbarTotal")})
            ck.ck(vp, scen, "★" + label + " — 조명/색온도 반영 (" + exp["light"] + " / " + exp["cen"] + ")",
                  q["lightChecked"] == exp["light"] and q["cenChecked"] == exp["cen"],
                  {"light": q["lightChecked"], "cen": q["cenChecked"]})
            opt_ok = (q["optChecked"] == [exp["opt"]]) if exp["opt"] else (q["optChecked"] == [])
            win_ok = (q["winChecked"] == [exp["win"]]) if exp["win"] else (q["winChecked"] == [])
            ck.ck(vp, scen, "★" + label + " — 체크 상태 프로젝트창/시창", opt_ok and win_ok,
                  {"opt": q["optChecked"], "win": q["winChecked"]})
            xo = q["xsumOpt"]
            ck.ck(vp, scen, "★" + label + " — #xsum-opt 내용·'ㄷ자 ㄷ자' 중복 0",
                  all(s in xo for s in exp["xsum"]) and "ㄷ자 ㄷ자" not in xo
                  and (not exp["opt"] or "천장 프로젝트창" in xo) and (not exp["win"] or "시창" in xo), xo)
            ck.ck(vp, scen, label + " — 가로 넘침 0 · 콘솔/페이지 에러 0",
                  q["overflow"] <= 0 and len(errs) == 0, {"overflow": q["overflow"], "errs": errs[:2]})
            ctx.close()


def run_low(browser, base, ck):
    """③ 저층(h=1750) — 원형 직부등 1구 고정 · 4000K/6500K."""
    ctx, pg, errs0 = read_cfg(browser, base, LOW_URL)
    cfg = pg.evaluate(CFG_STATE)
    ctx.close()
    st = cfg.get("state") or {}
    href = cfg.get("href") or ""
    ck.ck("1280x844", "③", "3D 저층(?h=1750) — light=slim1 · 3,100,000원 · 링크 h=1750 · lm 없음",
          st.get("light") == "slim1" and "3,100,000" in cfg.get("foot", "") and qs_get(href, "h") == "1750"
          and not qs_has(href, "lm"), {"state": st, "foot": cfg.get("foot"), "href": href[:300]})

    for vp, vw, vh, mobile in VIEWPORTS:
        errs = []
        ctx, pg = open_page(browser, base, href, vw, vh, mobile, errs)
        pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
        pg.wait_for_timeout(800)
        q = pg.evaluate(Q_STATE)
        ss = q.get("simSpec") or {}
        ck.ck(vp, "③", "★저층 — 원형 직부등 1구 (주백색 4000K) · COB 0 · 합계 3,100,000원",
              q["lightChecked"] == "원형 직부등 1구" and "원형 직부등 1구 (주백색 4000K)" in q["xsumOpt"]
              and "COB 매립등" not in q["xsumOpt"] and q["cenChecked"] == "주백색 (4000K)"
              and q["xsumTotal"] == "3,100,000원" and q["bpTotal"] == "3,100,000원"
              and ss.get("light") == "slim1" and ss.get("h") == 1750 and not q["hasChoSeulim"],
              {"light": q["lightChecked"], "xsum": q["xsumOpt"], "ss": ss, "tot": q["xsumTotal"]})
        ck.ck(vp, "③", "저층 4000K — 가로 넘침 0 · 콘솔/페이지 에러 0",
              q["overflow"] <= 0 and len(errs) == 0, {"overflow": q["overflow"], "errs": errs[:2]})
        ctx.close()

    # 저층 6500K — 링크에 lt=6500
    href6500 = href + ("&" if "?" in href else "?") + "lt=6500"
    for vp, vw, vh, mobile in VIEWPORTS:
        errs = []
        ctx, pg = open_page(browser, base, href6500, vw, vh, mobile, errs)
        pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
        pg.wait_for_timeout(800)
        q = pg.evaluate(Q_STATE)
        ss = q.get("simSpec") or {}
        ck.ck(vp, "③", "★저층 6500K — 원형 직부등 1구 (주광색 6500K) · cen 6500K · 합계 3,100,000원",
              q["lightChecked"] == "원형 직부등 1구" and "원형 직부등 1구 (주광색 6500K)" in q["xsumOpt"]
              and "COB 매립등" not in q["xsumOpt"] and q["cenChecked"] == "주광색 (6500K)"
              and q["xsumTotal"] == "3,100,000원" and ss.get("light") == "slim1" and ss.get("lt") == "6500"
              and len(errs) == 0, {"light": q["lightChecked"], "xsum": q["xsumOpt"], "ss": ss, "errs": errs[:2]})
        ctx.close()

    # 저층인데 lm=rail_u 가 실려 와도 slim1 고정 (COB·레일 누출 0)
    leak_rel = "quote.html?sim=1&w=1500&d=1800&gr=single&h=1750&lm=rail_u&lt=6500"
    for vp, vw, vh, mobile in VIEWPORTS:
        errs = []
        ctx, pg = open_page(browser, base, leak_rel, vw, vh, mobile, errs)
        pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
        pg.wait_for_timeout(800)
        q = pg.evaluate(Q_STATE)
        ss = q.get("simSpec") or {}
        ck.ck(vp, "③", "★저층 + lm=rail_u 가 와도 원형 직부등 1구 고정 · COB/레일 0 · 3,100,000원",
              q["lightChecked"] == "원형 직부등 1구" and q["cenChecked"] == "주광색 (6500K)"
              and "원형 직부등 1구 (주광색 6500K)" in q["xsumOpt"]
              and "레일등" not in q["xsumOpt"] and "COB 매립등" not in q["xsumOpt"]
              and q["xsumTotal"] == "3,100,000원" and ss.get("light") == "slim1"
              and ss.get("lt") == "6500" and q["overflow"] <= 0 and len(errs) == 0,
              {"light": q["lightChecked"], "xsum": q["xsumOpt"], "ss": ss, "errs": errs[:2]})
        ctx.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--port", type=int, default=8795)
    a = ap.parse_args()

    ck = Checker()
    srv = None
    if a.live:
        base = CANON
    elif a.root:
        srv = serve(a.root, a.port)
        base = "http://127.0.0.1:%d/" % a.port
    else:
        raise SystemExit("--root or --live required")

    with sync_playwright() as p:
        browser = p.chromium.launch(args=CHROME_ARGS)
        try:
            run_repro(browser, base, ck)
            run_variants(browser, base, ck)
            run_low(browser, base, ck)
        finally:
            browser.close()
    if srv:
        srv.shutdown()
    summary = ck.summary()
    print("\n===== SUMMARY: %d/%d PASS · %d FAIL =====" % (summary["pass"], summary["total"], summary["fail"]))
    for f in summary["fails"]:
        print("  - " + f)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fp:
            json.dump({"base": base, "summary": summary, "checks": ck.checks}, fp, ensure_ascii=False, indent=1)
        print("saved", a.out)
    raise SystemExit(1 if summary["fail"] else 0)


if __name__ == "__main__":
    main()

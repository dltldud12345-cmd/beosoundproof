#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""#4516 quote 시그니처·바닥·저층조명 연동 검증 — 2026-12-28

재현(#dev #4516) → 수정 검증
  ① 3D `configurator.html` 에서 슈퍼싱글 플러스 2,100×2,200 · 02 스타일 '시그니처 +120,000원' ·
     바닥 '화이트 파인' · 시창 800×800 · 천장 프로젝트창 600×600 · 방염 · 레일등 ㄷ자 →
     '이 사양으로 상담 신청서' → quote.html
       · 경로에 tone=slat · fl=화이트 파인 이 실린다
       · #xsum-opt(마감·옵션) · #bsum-list(스타일·조명) · #bp2-lines 에 시그니처 +120,000원 · 마루 화이트 파인
       · 합계 5,982,000원 (xsum == bp-total == bp2-total == qbar)
       · [SIM_SPEC] tone=slat · fl=pine · [예상 견적] 5,982,000원
       · 3D 복귀 링크 왕복 시 3D 상태 tone=slat · floor=pine · 금액 5,982,000원
       · '이 사양 링크 복사' 링크 tone=slat · fl=pine · 복원 후 합계·요약 동일
  ② 저층(?h=1750) 사양 → quote.html
       · 조명 '원형 직부등 1구' · COB 매립등 2구 0 · 색온도 4000K/6500K 유지
       · 합계 3,100,000원 동일 · '초슬림' 0건 · [SIM_SPEC] light=slim1 · h=1750
       · 3D 복귀 링크 h=1750 · lm 없음 → 3D 상태 light=slim1 · 금액 3,100,000원
  ③ 02 투톤(tone=art, +0원) · 대형(4,000×4,000) 시그니처 +240,000원 정본 산식
  ④ 1280×844 · 390×844 가로 넘침 0 · 콘솔/페이지 에러 0

사용:
  python3 scripts/verify-4516-quote-handoff.py --root <before|wt> --out verify_before.json
  python3 scripts/verify-4516-quote-handoff.py --live --out verify_live.json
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
SIG_URL = ("configurator.html?w=2100&d=2200&gr=plus&lm=rail_u&ws=800x800&pj=in600&fm=1"
           "&fl=" + urllib.parse.quote("화이트 파인"))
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
  return {
    state: S ? { w:S.w, d:S.d, model:S.model, tone:S.tone, floor:S.floor, slat:S.slat,
                 artboard:S.artboard, light:S.light, ledTemp:S.ledTemp, flame:S.flame,
                 window:S.window, project:S.project } : null,
    href: (() => { const a = document.querySelector('#ctaQuote'); return a ? a.getAttribute('href') : ''; })(),
    foot: ((document.querySelector('#footPrice')||{}).textContent||'').replace(/\s+/g,' ').trim(),
    quoteAmt: ((document.querySelector('#quoteAmt')||{}).textContent||'').replace(/\s+/g,' ').trim(),
    strim: Array.from(document.querySelectorAll('[data-strim]')).map(x => [x.dataset.strim, x.getAttribute('aria-pressed')]),
    errs: []
  };
}"""

Q_STATE = r"""() => {
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const txt = s => { const e = document.querySelector(s); return e ? norm(e.textContent) : ''; };
  const val = (name) => { const e = document.querySelector('#q-form input[name="' + name + '"]:checked'); return e ? e.value : ''; };
  const hidden = id => { const e = document.getElementById(id); return e ? e.value : ''; };
  const rows = {};
  document.querySelectorAll('#bsum-list .bsum-row').forEach(r => {
    rows[norm(r.querySelector('dt').textContent)] = norm(r.querySelector('dd').textContent);
  });
  const linesArr = Array.from(document.querySelectorAll('#bp2-lines li')).map(li => norm(li.textContent));
  const slim = document.querySelector('#q-form input[name="light"][value="원형 직부등 1구"]');
  const cob = document.querySelector('#q-form input[name="light"][value="COB 매립등 2구 (주백색 4000K)"]');
  const slimChip = slim && slim.closest ? slim.closest('label') : null;
  const cobChip = cob && cob.closest ? cob.closest('label') : null;
  const back = document.getElementById('xsum-back');
  const bodyTxt = document.body.innerText || '';
  return {
    isExpress: document.documentElement.classList.contains('is-express'),
    xsumOpt: txt('#xsum-opt'), xsumTotal: txt('#xsum-total'),
    bsumStyle: rows['스타일·조명'] || '', bsumOpt: rows['창·옵션'] || '',
    bpTotal: txt('#bp-total'), bp2Total: txt('#bp2-total'), qbarTotal: txt('#qb-total'),
    bpSub: txt('#bp-sub'), linesArr, lines: linesArr.join(' | '),
    memo: ((document.getElementById('memo') || {}).value || ''),
    hidden: { tone: hidden('q-tone'), tl: hidden('q-tl'), flmat: hidden('q-flmat'), h: hidden('q-h') },
    lightChecked: val('light'), cenChecked: val('cen'),
    slimExists: !!slim, slimHidden: slimChip ? !!slimChip.hidden : null, slimDisabled: slim ? !!slim.disabled : null,
    cobLocked: cobChip ? cobChip.classList.contains('is-locked') : null, cobDisabled: cob ? !!cob.disabled : null,
    lightRule: txt('#light-rule'), lightLb: txt('#light-lb'),
    backHref: back ? back.getAttribute('href') : '',
    hasChoSeulim: bodyTxt.includes('초슬림') || document.documentElement.outerHTML.includes('초슬림'),
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    simSpec: (typeof window.BEOQ_SIM_SPEC === 'function') ? window.BEOQ_SIM_SPEC() : null,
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


def run_signature_flow(browser, base, ck):
    """3D configurator 에서 시그니처+화이트파인을 실제로 클릭해 넘긴다."""
    vp0 = "1280x844"
    ctx, pg, errs0 = read_cfg(browser, base, SIG_URL)
    pg.evaluate("""() => {
      const s = document.querySelector('[data-strim="signature"]'); if (s) s.click();
    }""")
    pg.wait_for_timeout(400)
    pg.evaluate("""() => {
      const f = document.querySelector('[data-group="floor"][data-value="pine"]'); if (f) f.click();
    }""")
    pg.wait_for_timeout(800)
    cfg = pg.evaluate(CFG_STATE)
    ctx.close()
    st = cfg.get("state") or {}
    ck.ck(vp0, "①", "3D 상태 — 시그니처(tone=slat) · 바닥 화이트 파인(pine) · 총액 5,982,000원",
          st.get("tone") == "slat" and st.get("floor") == "pine" and "5,982,000" in cfg.get("foot", ""),
          {"state": st, "foot": cfg.get("foot")})
    href = cfg.get("href") or ""
    ck.ck(vp0, "①", "상담 신청서 링크에 tone=slat · fl=화이트 파인 포함",
          qs_get(href, "tone") == "slat" and qs_get(href, "fl") == "화이트 파인" and qs_get(href, "lm") == "rail_u",
          href)
    ck.ck(vp0, "①", "3D 페이지 콘솔·페이지 에러 0", len(errs0) == 0, errs0[:3])

    # quote.html — 1280 · 390
    for vp, vw, vh, mobile in VIEWPORTS:
        errs = []
        ctx, pg = open_page(browser, base, href, vw, vh, mobile, errs)
        pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
        pg.wait_for_timeout(900)
        q = pg.evaluate(Q_STATE)
        xo = q["xsumOpt"]
        ck.ck(vp, "①", "★#xsum-opt(마감·옵션) — 시그니처 트림 +120,000원 · 마루 화이트 파인",
              "시그니처 트림 +120,000원" in xo and "마루 화이트 파인" in xo and xo.count("시그니처") == 1 and xo.count("마루") == 1, xo)
        ck.ck(vp, "①", "★합계 5,982,000원 (xsum == bp-total == bp2-total == qbar)",
              q["xsumTotal"] == "5,982,000원" and q["bpTotal"] == "5,982,000원"
              and q["bp2Total"] == "5,982,000원" and q["qbarTotal"] == "5,982,000원",
              {k: q[k] for k in ("xsumTotal", "bpTotal", "bp2Total", "qbarTotal")})
        ck.ck(vp, "①", "★#bsum-list 스타일·조명 — 시그니처 트림 +120,000원 · 마루 화이트 파인",
              "시그니처 트림 +120,000원" in q["bsumStyle"] and "마루 화이트 파인" in q["bsumStyle"]
              and "레일등 ㄷ자 +100,000원" in q["bsumStyle"], q["bsumStyle"])
        ck.ck(vp, "①", "#bp2-lines 금액 내역 — 시그니처 트림 +120,000원 줄 · 합계 5,982,000원",
              "시그니처 트림+120,000원" in q["lines"] and "5,982,000원" in q["lines"], q["lines"][-400:])
        ck.ck(vp, "①", "창·옵션 줄에 시그니처 중복 없음 (시그니처는 스타일 줄에만)",
              "시그니처" not in q["bsumOpt"], q["bsumOpt"])
        ck.ck(vp, "①", "숨김 값 tone=slat · flmat=화이트 파인",
              q["hidden"].get("tone") == "slat" and q["hidden"].get("flmat") == "화이트 파인", q["hidden"])
        ss = q.get("simSpec") or {}
        ck.ck(vp, "①", "[SIM_SPEC] tone=slat · fl=pine · x배열 2100×2200 · light=rail_u",
              ss.get("tone") == "slat" and ss.get("fl") == "pine" and ss.get("w") == 2100
              and ss.get("d") == 2200 and ss.get("light") == "rail_u", ss)
        ck.ck(vp, "①", "3D 복귀 링크 tone=slat · fl=화이트 파인 포함",
              qs_get(q["backHref"], "tone") == "slat" and qs_get(q["backHref"], "fl") == "화이트 파인", q["backHref"][:400])
        ck.ck(vp, "①", "가로 넘침 0 · 콘솔/페이지 에러 0", q["overflow"] <= 0 and len(errs) == 0,
              {"overflow": q["overflow"], "errs": errs[:3]})
        ck.ck(vp, "①", "'초슬림' 금지어 0건", not q["hasChoSeulim"], q["hasChoSeulim"])

        # 1280 전용: 복귀 왕복 · 공유 링크 · 접수 가로채기
        if vp == "1280x844":
            # 3D 복귀 링크 → 로컬/라이브 configurator 에서 같은 상태로 열리는지
            back_rel = q["backHref"]
            if back_rel.startswith("http"):
                back_rel = back_rel.split("beosoundproof.com/", 1)[-1]
            ctx2, pg2, errs2 = read_cfg(browser, base, back_rel)
            c2 = pg2.evaluate(CFG_STATE)
            s2 = c2.get("state") or {}
            ctx2.close()
            ck.ck(vp, "①", "3D 복귀 왕복 — tone=slat · floor=pine · 5,982,000원 · 에러 0",
                  s2.get("tone") == "slat" and s2.get("floor") == "pine" and "5,982,000" in c2.get("foot", "")
                  and len(errs2) == 0, {"state": s2, "foot": c2.get("foot"), "errs": errs2[:2]})

            # '이 사양 링크 복사'
            pg.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
            pg.wait_for_timeout(150)
            copy_btn = pg.locator("#xsum-copy")
            if copy_btn.count() == 0:
                copy_btn = pg.locator("#bsum-copy")
            copy_btn.first.click(force=True)
            pg.wait_for_timeout(300)
            q2 = pg.evaluate(Q_STATE)
            clip = q2.get("clipLog") or ""
            link_line = next((l for l in clip.split("\n") if l.startswith("복원 링크:")), "")
            ck.ck(vp, "①", "공유 링크 복사 — 문구에 시그니처 트림 · 마루 화이트 파인 · 5,982,000원",
                  "시그니처 트림" in clip and "마루 화이트 파인" in clip and "5,982,000원" in clip, clip[:400])
            ck.ck(vp, "①", "공유 링크 파라미터 tone=slat · fl=pine",
                  "tone=slat" in link_line and "fl=pine" in link_line, link_line)
            if link_line:
                share_rel = link_line.split("복원 링크:", 1)[1].strip()
                if share_rel.startswith("http"):
                    share_rel = share_rel.split("beosoundproof.com/", 1)[-1]
                errs3 = []
                ctx3, pg3 = open_page(browser, base, share_rel, vw, vh, mobile, errs3)
                pg3.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
                pg3.wait_for_timeout(800)
                q3 = pg3.evaluate(Q_STATE)
                ctx3.close()
                ck.ck(vp, "①", "공유 링크 복원 — 시그니처 트림 +120,000원 · 마루 화이트 파인 · 5,982,000원",
                      "시그니처 트림 +120,000원" in q3["xsumOpt"] and "마루 화이트 파인" in q3["xsumOpt"]
                      and q3["xsumTotal"] == "5,982,000원" and len(errs3) == 0,
                      {"xsum": q3["xsumOpt"][:250], "total": q3["xsumTotal"], "errs": errs3[:2]})
        ctx.close()

    # 접수 가로채기 (1280 전용 · 실제 전송 0)
    captured = {}

    def handle(route):
        try:
            captured["body"] = route.request.post_data
        except Exception as e:
            captured["err"] = str(e)
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "id": "test4516abcd"}))

    errs = []
    ctx, pg = open_page(browser, base, href, 1280, 844, False, errs, intercept=handle)
    pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
    pg.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
    pg.wait_for_timeout(3200)
    pg.evaluate("""() => {
      const set = (id, v) => { const e = document.getElementById(id); if (!e) return; e.value = v;
        e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); };
      set('name', '검증용'); set('phone', '010-0000-0016'); set('area', '김포시 구래동');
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
    ck.ck("1280x844", "①", "접수 메모 [예상 견적] 5,982,000원",
          "[예상 견적] 5,982,000원" in memo, memo[:500])
    ck.ck("1280x844", "①", "접수 메모 [SIM_SPEC] tone=slat · fl=pine · light=rail_u",
          '"tone":"slat"' in sim_line and '"fl":"pine"' in sim_line and '"light":"rail_u"' in sim_line, sim_line)
    ck.ck("1280x844", "①", "접수 가로채기 콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
    ctx.close()


def run_low_flow(browser, base, ck):
    """저층(?h=1750) 3D → quote."""
    vp0 = "1280x844"
    ctx, pg, errs0 = read_cfg(browser, base, LOW_URL)
    cfg = pg.evaluate(CFG_STATE)
    ctx.close()
    st = cfg.get("state") or {}
    href = cfg.get("href") or ""
    ck.ck(vp0, "②", "3D 저층(?h=1750) — light=slim1 · 3,100,000원",
          st.get("light") == "slim1" and "3,100,000" in cfg.get("foot", ""), {"state": st, "foot": cfg.get("foot")})
    ck.ck(vp0, "②", "상담 신청서 링크 — h=1750 · lm 없음",
          qs_get(href, "h") == "1750" and not qs_has(href, "lm"), href)
    ck.ck(vp0, "②", "3D 저층 페이지 콘솔·페이지 에러 0", len(errs0) == 0, errs0[:3])

    for vp, vw, vh, mobile in VIEWPORTS:
        errs = []
        ctx, pg = open_page(browser, base, href, vw, vh, mobile, errs)
        pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
        pg.wait_for_timeout(900)
        q = pg.evaluate(Q_STATE)
        xo = q["xsumOpt"]
        ck.ck(vp, "②", "★#xsum-opt 조명 — 원형 직부등 1구 (4000K) · COB 매립등 0",
              "원형 직부등 1구 (주백색 4000K)" in xo and "COB 매립등" not in xo, xo)
        ck.ck(vp, "②", "★#bsum-list — 원형 직부등 1구 (주백색 4000K) · COB 0",
              "원형 직부등 1구 (주백색 4000K)" in q["bsumStyle"] and "COB 매립등" not in q["bsumStyle"], q["bsumStyle"])
        ck.ck(vp, "②", "조명 라디오 = 원형 직부등 1구 · COB 잠금 · 칩 표시",
              q["lightChecked"] == "원형 직부등 1구" and q["slimHidden"] is False and q["slimDisabled"] is False
              and q["cobLocked"] is True and q["cobDisabled"] is True,
              {k: q[k] for k in ("lightChecked", "slimHidden", "slimDisabled", "cobLocked", "cobDisabled")})
        ck.ck(vp, "②", "색온도 4000K 유지 · 합계 3,100,000원 동일 · '초슬림' 0건",
              q["cenChecked"] == "주백색 (4000K)" and q["xsumTotal"] == "3,100,000원"
              and q["bpTotal"] == "3,100,000원" and q["bp2Total"] == "3,100,000원" and not q["hasChoSeulim"],
              {"cen": q["cenChecked"], "tot": q["xsumTotal"], "cho": q["hasChoSeulim"]})
        ss = q.get("simSpec") or {}
        ck.ck(vp, "②", "[SIM_SPEC] light=slim1 · h=1750 · lt=4000",
              ss.get("light") == "slim1" and ss.get("h") == 1750 and ss.get("lt") == "4000", ss)
        ck.ck(vp, "②", "3D 복귀 링크 h=1750 · lm 없음",
              qs_get(q["backHref"], "h") == "1750" and not qs_has(q["backHref"], "lm"), q["backHref"][:400])
        ck.ck(vp, "②", "가로 넘침 0 · 콘솔/페이지 에러 0", q["overflow"] <= 0 and len(errs) == 0,
              {"overflow": q["overflow"], "errs": errs[:3]})
        ck.ck(vp, "②", "조명 안내문 — 저층 1,850mm · 원형 직부등 1구",
              "1,850mm" in q["lightRule"] and "원형 직부등 1구" in q["lightRule"], q["lightRule"])
        if vp == "1280x844":
            back_rel = q["backHref"]
            if back_rel.startswith("http"):
                back_rel = back_rel.split("beosoundproof.com/", 1)[-1]
            ctx2, pg2, errs2 = read_cfg(browser, base, back_rel)
            c2 = pg2.evaluate(CFG_STATE)
            ctx2.close()
            s2 = c2.get("state") or {}
            ck.ck(vp, "②", "3D 복귀 왕복 — light=slim1 · 3,100,000원 · 에러 0",
                  s2.get("light") == "slim1" and "3,100,000" in c2.get("foot", "") and len(errs2) == 0,
                  {"state": s2, "foot": c2.get("foot"), "errs": errs2[:2]})
        ctx.close()

    # 색온도 6500K 유지 — 저층 링크에 lt=6500
    href6500 = href + ("&" if "?" in href else "?") + "lt=6500"
    for vp, vw, vh, mobile in VIEWPORTS:
        errs = []
        ctx, pg = open_page(browser, base, href6500, vw, vh, mobile, errs)
        pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
        pg.wait_for_timeout(800)
        q = pg.evaluate(Q_STATE)
        ss = q.get("simSpec") or {}
        ck.ck(vp, "②", "저층 6500K — 원형 직부등 1구 (주광색 6500K) · COB 0",
              "원형 직부등 1구 (주광색 6500K)" in q["xsumOpt"] and "COB 매립등" not in q["xsumOpt"]
              and q["cenChecked"] == "주광색 (6500K)", {"xsum": q["xsumOpt"], "cen": q["cenChecked"]})
        ck.ck(vp, "②", "저층 6500K — [SIM_SPEC] light=slim1 · lt=6500 · 합계 3,100,000원",
              ss.get("light") == "slim1" and ss.get("lt") == "6500" and q["xsumTotal"] == "3,100,000원"
              and len(errs) == 0, {"ss": ss, "total": q["xsumTotal"], "errs": errs[:2]})
        ctx.close()

    # 접수 가로채기 (6500K · 1280 · 실제 전송 0)
    captured = {}

    def handle(route):
        try:
            captured["body"] = route.request.post_data
        except Exception as e:
            captured["err"] = str(e)
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "id": "test4516low"}))

    errs = []
    ctx, pg = open_page(browser, base, href6500, 1280, 844, False, errs, intercept=handle)
    pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
    pg.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
    pg.wait_for_timeout(3200)
    pg.evaluate("""() => {
      const set = (id, v) => { const e = document.getElementById(id); if (!e) return; e.value = v;
        e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); };
      set('name', '검증용'); set('phone', '010-0000-0017'); set('area', '김포시 구래동');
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
    ck.ck("1280x844", "②", "저층 접수 가로채기 성공 (실제 전송 0)", bool(body), captured.get("err", ""))
    ck.ck("1280x844", "②", "저층 접수 메모 [조명] 원형 직부등 1구 · [SIM_SPEC] slim1 · h=1750 · lt=6500",
          "[조명] 원형 직부등 1구" in memo and '"light":"slim1"' in sim_line
          and '"h":1750' in sim_line and '"lt":"6500"' in sim_line and "COB 매립" not in memo,
          {"memo": memo[:500], "sim": sim_line})
    ck.ck("1280x844", "②", "저층 접수 가로채기 콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
    ctx.close()


def run_variants(browser, base, ck):
    # 02 투톤 (tone=art, +0원)
    art_rel = "quote.html?sim=1&w=2000&d=2000&gr=single&tone=art&tl=charcoal&lm=cob&fl=" + urllib.parse.quote("화이트 파인")
    for vp, vw, vh, mobile in VIEWPORTS:
        errs = []
        ctx, pg = open_page(browser, base, art_rel, vw, vh, mobile, errs)
        pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
        pg.wait_for_timeout(700)
        q = pg.evaluate(Q_STATE)
        ss = q.get("simSpec") or {}
        ck.ck(vp, "③", "02 투톤(art) — 요약 '투톤 아트보드' · 시그니처/추가금 없음 · 합계 3,600,000원",
              "투톤 아트보드" in q["xsumOpt"] and "시그니처" not in q["xsumOpt"] and "투톤 아트보드" in q["bsumStyle"]
              and q["xsumTotal"] == "3,600,000원" and len(errs) == 0,
              {"xsum": q["xsumOpt"], "total": q["xsumTotal"], "errs": errs[:2]})
        ck.ck(vp, "③", "02 투톤 [SIM_SPEC] tone=art · tl=charcoal → gray_d 정규화 · 무액션 시그니처 0",
              ss.get("tone") == "art" and ss.get("tl") == "gray_d", ss)
        ctx.close()

    # 대형 시그니처 산식 — ss 4,000×4,000: 내경 3,780×3,780 → 둘레 15,120 → +240,000원
    big_rel = "quote.html?sim=1&w=4000&d=4000&gr=single&tone=slat&lm=cob&fl=" + urllib.parse.quote("화이트 파인")
    for vp, vw, vh, mobile in VIEWPORTS:
        errs = []
        ctx, pg = open_page(browser, base, big_rel, vw, vh, mobile, errs)
        pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
        pg.wait_for_timeout(700)
        q = pg.evaluate(Q_STATE)
        base_num = 0
        try:
            base_num = pg.evaluate("() => window.PSPricing.price('value', 4000, 4000)")
        except Exception:
            pass
        expect_num = int(round(base_num)) + 240000 if base_num else 0
        expect = ("{:,}".format(expect_num) + "원") if expect_num else ""
        ck.ck(vp, "③", "대형(4,000×4,000 ss) 시그니처 — +240,000원 정본 산식 · 합계 일치",
              "시그니처 트림 +240,000원" in q["xsumOpt"] and bool(expect) and q["xsumTotal"] == expect
              and q["bpTotal"] == expect and len(errs) == 0,
              {"xsum": q["xsumOpt"][:200], "total": q["xsumTotal"], "expect": expect, "errs": errs[:2]})
        ctx.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--port", type=int, default=8794)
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
            run_signature_flow(browser, base, ck)
            run_low_flow(browser, base, ck)
            run_variants(browser, base, ck)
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

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""#4604 quote express '원래 사양으로 되돌리기' 지역·운송 구간 복원 + 변경 배너 지역 표시 검증 — 2026-12-29

뮤즈 공개 QA(#dev #4604, 9.5점) 재현 동선
  configurator: 슈퍼싱글 1,700×1,900 · 투톤 상단 화이트·하단 블랙 · 이중창 · 천장창 1,200×600 ·
  문 가운데·좌경첩 · 시창 우측 · 지역 검색 천안(근거리) → 4,309,000원
  → quote.html 도착(근거리 · 4,309,000원) → 등급 슈퍼싱글 플러스 + 지역 초원거리로 변경
  → 변경 배너 '바꾼 내용'에 등급·규격·지역 표시 → '원래 사양으로 되돌리기'
  → 제목·지역 구간(근거리)·요약·총액 4,309,000원 완전 복원

검증 케이스
  ① 뮤즈 정확한 동선 (등급+규격+지역 변경 → 배너 → 되돌리기 → 4,309,000원 복원)
  ② 지역 단독 변경 (초원거리 · 수도권) — 배너에 지역/운송 변경 표시 + 되돌리기 복원
  ③ 지역 미선택 진입(?spec=ss&grade=ss) 뒤 지역 선택 → 배너 + 되돌리기 시 미선택 복원
  ④ 지역명 검색(부산)으로 변경 → 자동 상세 지역까지 정리 + 복원 / 직접 적은 상세 지역은 보존
  ⑤ 1280×599(뮤즈 PC) · 390×844 · 360×800 — 가로 넘침 0 · 콘솔/페이지 에러 0

사용:
  python3 scripts/verify-4604-quote-region-revert.py --root . --out verify_4604.json
  python3 scripts/verify-4604-quote-region-revert.py --live --out verify_4604_live.json
  python3 scripts/verify-4604-quote-region-revert.py --root . --shots-dir /tmp/shots
"""
import argparse, functools, http.server, json, os, socketserver, threading, urllib.parse
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
LIB_CANDIDATES = ["/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/.libs/lib/x86_64-linux-gnu"]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib) and _lib not in os.environ.get("LD_LIBRARY_PATH", ""):
        os.environ["LD_LIBRARY_PATH"] = _lib + (":" + os.environ.get("LD_LIBRARY_PATH") if os.environ.get("LD_LIBRARY_PATH") else "")

CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"]
# 뮤즈 PC 뷰포트 1280×599 · 모바일 390×844 · 360×800
VIEWPORTS = [("1280x599", 1280, 599, False), ("390x844", 390, 844, True), ("360x800", 360, 800, True)]
CANON = "https://beosoundproof.com/"

# 뮤즈 #4604 조합 — 슈퍼싱글 1,700×1,900 · 투톤(상단 화이트·하단 블랙) · 이중창 · 천장창 1,200×600
# · 문 가운데·좌경첩 · 시창 우측 · 천안(근거리)
MUSE_CFG_Q = urllib.parse.urlencode({
    "w": "1700", "d": "1900", "gr": "single",
    "tone": "art", "tl": "black", "bb": "화이트",
    "ws": "double1200", "wn": "right", "pj": "in",
    "da": "center", "hg": "left", "sh": "near",
})
MUSE_CFG = "configurator.html?" + MUSE_CFG_Q

Q_STATE = r"""() => {
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const txt = s => { const e = document.querySelector(s); return e ? norm(e.textContent) : ''; };
  const val = n => { const e = document.querySelector('#q-form input[name="' + n + '"]:checked'); return e ? e.value : ''; };
  return {
    isExpress: document.documentElement.classList.contains('is-express'),
    grade: val('grade'), size: val('size'), region: val('region'),
    regionRadio: Array.from(document.querySelectorAll('#q-form input[name="region"]')).filter(e => e.checked).map(e => e.value),
    bp2Pressed: Array.from(document.querySelectorAll('#bp2-region [data-region]'))
      .filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.dataset.region),
    rq: (document.getElementById('region-q') || {}).value || '',
    area: (document.getElementById('area') || {}).value || '',
    rmsg: txt('#region-q-msg'), rmsgCls: (document.getElementById('region-q-msg') || {}).className || '',
    xsumGs: txt('#xsum-gs'), xsumOpt: txt('#xsum-opt'), xsumTotal: txt('#xsum-total'),
    bpTotal: txt('#bp-total'), bp2Total: txt('#bp2-total'), qbarTotal: txt('#qb-total'),
    title: txt('#intro h1'), lead: txt('#intro .lead'),
    noticeHidden: document.getElementById('x-changed').hidden,
    noticeT: txt('#x-changed-t'), noticeWhat: txt('#x-changed-what'),
    memo: ((document.getElementById('memo') || {}).value || ''),
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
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


def open_page(browser, base, rel, vw, vh, mobile, errs):
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1,
                              is_mobile=mobile, has_touch=mobile)
    pg = ctx.new_page()
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(base + rel, wait_until="domcontentloaded")
    return ctx, pg


def wait_quote(pg):
    pg.wait_for_function("() => window.BEOQ_SIM_SPEC && document.querySelector('#xsum-opt')", timeout=15000)
    pg.wait_for_timeout(700)


def click_grade(pg, value):
    pg.click("#x-chg-grade")
    pg.wait_for_timeout(150)
    pg.click('label:has(input[name="grade"][value="%s"]) span' % value)
    pg.wait_for_timeout(350)


def click_region(pg, value):
    pg.click('label:has(input[name="region"][value="%s"]) span' % value)
    pg.wait_for_timeout(350)


def click_restore(pg):
    pg.click("#x-restore")
    pg.wait_for_timeout(450)


def shot(pg, shots_dir, name):
    if not shots_dir:
        return
    pg.evaluate("window.scrollTo(0, 0)")
    pg.wait_for_timeout(150)
    pg.screenshot(path=os.path.join(shots_dir, name))


def get_muse_quote_href(browser, base, ck):
    errs = []
    ctx, pg = open_page(browser, base, MUSE_CFG, 1280, 844, False, errs)
    pg.wait_for_function("() => window.__beo && window.__beo.state && document.querySelector('#ctaQuote')", timeout=30000)
    pg.wait_for_timeout(1000)
    cfg = pg.evaluate(r"""() => {
      const a = document.querySelector('#ctaQuote');
      const norm = s => (s || '').replace(/\s+/g, ' ').trim();
      return { href: a ? a.getAttribute('href') : '',
               foot: norm((document.querySelector('#footPrice') || {}).textContent),
               quote: norm((document.querySelector('#quoteAmt') || {}).textContent),
               state: window.__beo && window.__beo.state };
    }""")
    ctx.close()
    st = cfg.get("state") or {}
    href = cfg.get("href") or ""
    ck.ck("1280x844", "①", "3D 조합 — 슈퍼싱글 1,700×1,900 · 투톤 상단 화이트·하단 블랙 · 이중창 · 천장창 1,200×600 · 문 가운데·좌경첩 · 시창 우측 · 근거리",
          st.get("model") == "ss" and st.get("w") == 1700 and st.get("d") == 1900
          and st.get("tone") == "art" and st.get("artboard") == "white" and st.get("toneLow") == "black"
          and st.get("window") == "double1200" and st.get("winPos") == "right" and st.get("project") == "in"
          and st.get("door") == "center" and st.get("hinge") == "left" and st.get("ship") == "near", st)
    ck.ck("1280x844", "①", "3D 04 견적 합계 4,309,000원 (footPrice == quoteAmt)",
          "4,309,000원" in cfg.get("foot", "") and "4,309,000원" in cfg.get("quote", ""),
          {"foot": cfg.get("foot"), "quote": cfg.get("quote")})
    ck.ck("1280x844", "①", "quote 링크 — sim=1 · w=1700 · d=1900 · gr=single · sh=near · tone=art · tl=black",
          "sim=1" in href and "w=1700" in href and "d=1900" in href and "gr=single" in href
          and "sh=near" in href and "tone=art" in href and "tl=black" in href, href[:400])
    ck.ck("1280x844", "①", "3D 페이지 콘솔·페이지 에러 0", len(errs) == 0, errs[:3])
    return href


def run_case1(browser, base, href, ck, shots_dir):
    """① 뮤즈 정확한 동선 — 등급+지역 변경 → 배너 → 되돌리기 → 4,309,000원 복원."""
    for vp, vw, vh, mobile in VIEWPORTS:
        errs = []
        ctx, pg = open_page(browser, base, href, vw, vh, mobile, errs)
        wait_quote(pg)
        q0 = pg.evaluate(Q_STATE)
        ck.ck(vp, "①", "도착 화면 — 슈퍼싱글 · 1,700 × 1,900 mm · 운송 근거리 +200,000원 · 4,309,000원 · 배너 숨김",
              q0["grade"] == "ss" and q0["xsumGs"] == "슈퍼싱글 · 1,700 × 1,900 mm"
              and q0["region"] == "근거리" and "운송 근거리 +200,000원" in q0["xsumOpt"]
              and q0["xsumTotal"] == "4,309,000원" and q0["bpTotal"] == "4,309,000원"
              and q0["qbarTotal"] == "4,309,000원" and q0["noticeHidden"] is True,
              {k: q0[k] for k in ("grade", "xsumGs", "region", "xsumTotal", "bpTotal", "qbarTotal", "noticeHidden", "xsumOpt")})

        click_grade(pg, "ssp")
        click_region(pg, "초원거리")
        q1 = pg.evaluate(Q_STATE)
        want_what = "바꾼 내용: 등급 슈퍼싱글 플러스 · 규격 2,000 × 2,000 mm · 지역 초원거리 (운송 +500,000원) — 이 사양으로 접수됩니다."
        ck.ck(vp, "①", "등급+지역 변경 — 변경 배너 표시 · '바꾼 내용'에 등급·규격·지역(운송 +500,000원) 모두 표시",
              q1["noticeHidden"] is False and q1["noticeWhat"] == want_what
              and "등급 슈퍼싱글 플러스" in q1["noticeWhat"] and "규격 2,000 × 2,000 mm" in q1["noticeWhat"]
              and "지역 초원거리 (운송 +500,000원)" in q1["noticeWhat"],
              {"noticeHidden": q1["noticeHidden"], "what": q1["noticeWhat"]})
        ck.ck(vp, "①", "변경 상태 — 슈퍼싱글 플러스 · 2,000 × 2,000 mm · 초원거리 · 6,100,000원",
              q1["grade"] == "ssp" and q1["xsumGs"] == "슈퍼싱글 플러스 · 2,000 × 2,000 mm"
              and q1["region"] == "초원거리" and "운송 초원거리 +500,000원" in q1["xsumOpt"]
              and q1["xsumTotal"] == "6,100,000원" and q1["bpTotal"] == "6,100,000원"
              and q1["bp2Total"] == "6,100,000원" and q1["qbarTotal"] == "6,100,000원"
              and q1["bp2Pressed"] == ["초원거리"],
              {k: q1[k] for k in ("grade", "xsumGs", "region", "xsumTotal", "bpTotal", "bp2Total", "qbarTotal", "bp2Pressed")})
        shot(pg, shots_dir, "4604-%s-1-banner.png" % vp)

        click_restore(pg)
        q2 = pg.evaluate(Q_STATE)
        ck.ck(vp, "①", "★되돌리기 후 — 제목 '3D에서 고른 사양 그대로' · 배너 숨김",
              "3D에서 고른 사양 그대로" in q2["title"] and q2["noticeHidden"] is True
              and q2["noticeWhat"] == "" and "3D에서 고른 값으로 채워져" in q2["lead"],
              {"title": q2["title"], "noticeHidden": q2["noticeHidden"], "what": q2["noticeWhat"], "lead": q2["lead"]})
        ck.ck(vp, "①", "★되돌리기 후 — 등급·규격 복원 (슈퍼싱글 · 1,700 × 1,900 mm)",
              q2["grade"] == "ss" and q2["xsumGs"] == "슈퍼싱글 · 1,700 × 1,900 mm", q2["xsumGs"])
        ck.ck(vp, "①", "★되돌리기 후 — 지역 구간 '근거리' 복원 (라디오 · 하단 지역 칩 · 요약 운송 +200,000원 · 초원거리 0)",
              q2["region"] == "근거리" and q2["regionRadio"] == ["근거리"] and q2["bp2Pressed"] == ["근거리"]
              and "운송 근거리 +200,000원" in q2["xsumOpt"] and "초원거리" not in q2["xsumOpt"]
              and "초원거리" not in q2["memo"],
              {k: q2[k] for k in ("region", "regionRadio", "bp2Pressed", "xsumOpt", "memo")})
        ck.ck(vp, "①", "★되돌리기 후 — 총액 4,309,000원 (xsum == bp-total == bp2-total == qbar)",
              q2["xsumTotal"] == "4,309,000원" and q2["bpTotal"] == "4,309,000원"
              and q2["bp2Total"] == "4,309,000원" and q2["qbarTotal"] == "4,309,000원",
              {k: q2[k] for k in ("xsumTotal", "bpTotal", "bp2Total", "qbarTotal")})
        ck.ck(vp, "①", "가로 넘침 0 · 콘솔/페이지 에러 0",
              q2["overflow"] <= 0 and len(errs) == 0, {"overflow": q2["overflow"], "errs": errs[:3]})
        shot(pg, shots_dir, "4604-%s-2-restored.png" % vp)
        ctx.close()


def run_case2(browser, base, href, ck):
    """② 지역 단독 변경 — 초원거리 · 수도권."""
    for vp, vw, vh, mobile in VIEWPORTS:
        errs = []
        ctx, pg = open_page(browser, base, href, vw, vh, mobile, errs)
        wait_quote(pg)

        click_region(pg, "초원거리")
        q1 = pg.evaluate(Q_STATE)
        ck.ck(vp, "②", "지역만 변경(초원거리) — 배너 표시 · '바꾼 내용'에 지역 초원거리 (운송 +500,000원)만",
              q1["noticeHidden"] is False
              and q1["noticeWhat"] == "바꾼 내용: 지역 초원거리 (운송 +500,000원) — 이 사양으로 접수됩니다.",
              {"noticeHidden": q1["noticeHidden"], "what": q1["noticeWhat"]})
        ck.ck(vp, "②", "지역만 변경(초원거리) — 총액 4,609,000원 · 요약 운송 초원거리 +500,000원",
              q1["xsumTotal"] == "4,609,000원" and q1["bpTotal"] == "4,609,000원"
              and q1["bp2Total"] == "4,609,000원" and q1["qbarTotal"] == "4,609,000원"
              and "운송 초원거리 +500,000원" in q1["xsumOpt"] and q1["bp2Pressed"] == ["초원거리"],
              {k: q1[k] for k in ("xsumTotal", "bpTotal", "bp2Total", "qbarTotal", "bp2Pressed")})
        click_restore(pg)
        q2 = pg.evaluate(Q_STATE)
        ck.ck(vp, "②", "지역만 변경(초원거리) 되돌리기 — 근거리 · 4,309,000원 · 배너 숨김",
              q2["region"] == "근거리" and q2["bp2Pressed"] == ["근거리"]
              and "운송 근거리 +200,000원" in q2["xsumOpt"] and "초원거리" not in q2["xsumOpt"]
              and q2["xsumTotal"] == "4,309,000원" and q2["bpTotal"] == "4,309,000원"
              and q2["qbarTotal"] == "4,309,000원" and q2["noticeHidden"] is True
              and "3D에서 고른 사양 그대로" in q2["title"],
              {k: q2[k] for k in ("region", "xsumTotal", "bpTotal", "qbarTotal", "noticeHidden", "title")})

        click_region(pg, "수도권")
        q3 = pg.evaluate(Q_STATE)
        ck.ck(vp, "②", "지역만 변경(수도권) — '지역 수도권 (운송 포함)' 표시 · 4,109,000원",
              q3["noticeHidden"] is False
              and q3["noticeWhat"] == "바꾼 내용: 지역 수도권 (운송 포함) — 이 사양으로 접수됩니다."
              and q3["xsumTotal"] == "4,109,000원" and q3["bpTotal"] == "4,109,000원",
              {"what": q3["noticeWhat"], "total": q3["xsumTotal"]})
        click_restore(pg)
        q4 = pg.evaluate(Q_STATE)
        ck.ck(vp, "②", "지역만 변경(수도권) 되돌리기 — 근거리 · 4,309,000원 · 배너 숨김 · 에러 0 · 넘침 0",
              q4["region"] == "근거리" and q4["xsumTotal"] == "4,309,000원"
              and q4["noticeHidden"] is True and q4["overflow"] <= 0 and len(errs) == 0,
              {"q": {k: q4[k] for k in ("region", "xsumTotal", "noticeHidden")}, "overflow": q4["overflow"], "errs": errs[:2]})
        ctx.close()


def run_case3(browser, base, ck):
    """③ 지역 미선택 진입(?spec=ss&grade=ss) → 지역 선택 → 되돌리기 시 미선택 복원."""
    rel = "quote.html?spec=ss&grade=ss"
    for vp, vw, vh, mobile in VIEWPORTS:
        errs = []
        ctx, pg = open_page(browser, base, rel, vw, vh, mobile, errs)
        wait_quote(pg)
        q0 = pg.evaluate(Q_STATE)
        ck.ck(vp, "③", "지역 미선택 진입 — 슈퍼싱글 1,500×1,800 · 지역 없음 · 3,100,000원 · 배너 숨김",
              q0["isExpress"] is True and q0["grade"] == "ss" and q0["region"] == ""
              and q0["regionRadio"] == [] and q0["bp2Pressed"] == []
              and q0["xsumTotal"] == "3,100,000원" and q0["noticeHidden"] is True,
              {k: q0[k] for k in ("isExpress", "grade", "region", "regionRadio", "bp2Pressed", "xsumTotal", "noticeHidden")})

        click_region(pg, "초원거리")
        q1 = pg.evaluate(Q_STATE)
        ck.ck(vp, "③", "지역 선택 후 — 배너 표시 · '지역 초원거리 (운송 +500,000원)' · 3,600,000원",
              q1["noticeHidden"] is False
              and q1["noticeWhat"] == "바꾼 내용: 지역 초원거리 (운송 +500,000원) — 이 사양으로 접수됩니다."
              and q1["region"] == "초원거리" and q1["xsumTotal"] == "3,600,000원",
              {"what": q1["noticeWhat"], "total": q1["xsumTotal"]})
        click_restore(pg)
        q2 = pg.evaluate(Q_STATE)
        ck.ck(vp, "③", "되돌리기 — 지역 미선택으로 복원 · 요약에 운송 없음 · 3,100,000원 · 배너 숨김 · 제목 원복",
              q2["region"] == "" and q2["regionRadio"] == [] and q2["bp2Pressed"] == []
              and "운송" not in q2["xsumOpt"] and q2["xsumTotal"] == "3,100,000원"
              and q2["bpTotal"] == "3,100,000원" and q2["qbarTotal"] == "3,100,000원"
              and q2["noticeHidden"] is True and "선택하신 사양 그대로" in q2["title"],
              {k: q2[k] for k in ("region", "regionRadio", "bp2Pressed", "xsumOpt", "xsumTotal", "bpTotal", "qbarTotal", "noticeHidden", "title")})
        ck.ck(vp, "③", "③ 가로 넘침 0 · 콘솔/페이지 에러 0",
              q2["overflow"] <= 0 and len(errs) == 0, {"overflow": q2["overflow"], "errs": errs[:2]})
        ctx.close()


def run_case4(browser, base, href, ck):
    """④ 지역명 검색(부산)으로 변경 → 자동 상세 지역 정리 + 복원 / 직접 적은 상세 지역 보존."""
    errs = []
    ctx, pg = open_page(browser, base, href, 1280, 844, False, errs)
    wait_quote(pg)
    pg.fill("#region-q", "부산")
    pg.wait_for_timeout(450)
    q1 = pg.evaluate(Q_STATE)
    ck.ck("1280x844", "④", "검색 '부산' — 초원거리 · 상세 지역 자동 '부산' · 안내 문구 · 배너 '지역 초원거리 (운송 +500,000원)' · 4,609,000원",
          q1["region"] == "초원거리" and q1["area"] == "부산" and q1["rq"] == "부산"
          and "부산" in q1["rmsg"] and "초원거리" in q1["rmsg"]
          and q1["noticeHidden"] is False
          and q1["noticeWhat"] == "바꾼 내용: 지역 초원거리 (운송 +500,000원) — 이 사양으로 접수됩니다."
          and q1["xsumTotal"] == "4,609,000원",
          {k: q1[k] for k in ("region", "area", "rq", "rmsg", "noticeWhat", "xsumTotal")})
    click_restore(pg)
    q2 = pg.evaluate(Q_STATE)
    ck.ck("1280x844", "④", "검색 변경 되돌리기 — 근거리 · 검색어/자동 상세 지역 비움 · 안내 초기 문구 · 4,309,000원 · 배너 숨김",
          q2["region"] == "근거리" and q2["rq"] == "" and q2["area"] == ""
          and q2["rmsg"] == "지역 이름을 치면 운송 구간이 자동으로 골라집니다."
          and "운송 근거리 +200,000원" in q2["xsumOpt"]
          and q2["xsumTotal"] == "4,309,000원" and q2["noticeHidden"] is True,
          {k: q2[k] for k in ("region", "rq", "area", "rmsg", "xsumTotal", "noticeHidden")})

    # 직접 적은 상세 지역은 되돌리기가 지우지 않는다 (구간과 다르면 안내만)
    pg.fill("#area", "천안시 불당동")
    pg.wait_for_timeout(250)
    click_region(pg, "초원거리")
    pg.wait_for_timeout(200)
    click_restore(pg)
    q3 = pg.evaluate(Q_STATE)
    ck.ck("1280x844", "④", "직접 적은 상세 지역('천안시 불당동')은 되돌리기가 지우지 않음 · 근거리 · 4,309,000원",
          q3["region"] == "근거리" and q3["area"] == "천안시 불당동" and "운송 근거리 +200,000원" in q3["xsumOpt"]
          and q3["xsumTotal"] == "4,309,000원" and q3["noticeHidden"] is True and len(errs) == 0,
          {k: q3[k] for k in ("region", "area", "xsumTotal", "noticeHidden")})
    ck.ck("1280x844", "④", "④ 가로 넘침 0 · 콘솔/페이지 에러 0", q3["overflow"] <= 0 and len(errs) == 0,
          {"overflow": q3["overflow"], "errs": errs[:3]})
    ctx.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--port", type=int, default=8794)
    ap.add_argument("--shots-dir")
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
    if a.shots_dir:
        os.makedirs(a.shots_dir, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=CHROME_ARGS)
        try:
            href = get_muse_quote_href(browser, base, ck)
            run_case1(browser, base, href, ck, a.shots_dir)
            run_case2(browser, base, href, ck)
            run_case3(browser, base, ck)
            run_case4(browser, base, href, ck)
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

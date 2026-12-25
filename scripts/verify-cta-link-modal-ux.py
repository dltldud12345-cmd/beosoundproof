#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""3D 상단 '신규 견적 →' 링크 사양 연동 + 상담 모달 첫 화면 개선 검수 (2026-12-25 PR-1·PR-3).

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다. 실제 DB 쓰기 0건 —
Supabase 요청(relocation_submit 포함)은 전부 route 에서 가로채 모의 응답하고 payload만 기록합니다.

  A) mobile390  390×844 · 모바일 터치
     - 상단 .top-link.primary href 가 처음부터 quote.html?sim=1… 이고 #ctaQuote 와 같음
     - 등급·문·아트보드·라인타공·조명·마루·운송 변경 직후마다 두 링크가 즉시 같이 바뀜
     - 모달 오픈: 성함·연락처·동의·제출 버튼이 스크롤 없이 첫 화면(844) 안, 터치 높이 44px 이상
     - '추가 정보 입력 (선택)' 펼쳐 주소·결제 증빙·메모 입력 → 모의 제출 성공 + payload 매핑 확인
  B) mobile360  360×800 — 같은 모달 첫 화면 확인 · 가로 넘침 0
  C) desktop1280 1280×900 — 상단 링크 연동 · 모달은 예전처럼 요약·선택 항목이 펼쳐진 상태
  · 전 뷰포트: 콘솔 에러 0 · pageerror 0 · 가로 넘침 0

사용:
    python3 scripts/verify-cta-link-modal-ux.py --out /workspace/deliverables/2026-12-25-pr1-3-3d-funnel
    python3 scripts/verify-cta-link-modal-ux.py --root /tmp/beo-main-before --label before --no-assert --out ...
"""
import argparse
import http.server
import json
import os
import socketserver
import threading
import time
from urllib.parse import urlparse, parse_qs

LIB_CANDIDATES = [
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib) and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = _lib + ":/workspace/.libs/lib/x86_64-linux-gnu"
        break
if os.path.isdir("/workspace/.libs/lib/x86_64-linux-gnu"):
    os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/usr/lib/x86_64-linux-gnu:/workspace/.libs/lib/x86_64-linux-gnu"

from playwright.sync_api import sync_playwright

MOCK_ID = "verifypr13000-0000-0000-0000-000000000000"
SUPA_HOST = "supabase.co"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(root, port):
    handler = lambda *a, **k: Quiet(*a, directory=root, **k)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def make_handler(rec):
    def handler(route, request):
        u = request.url
        host = urlparse(u).hostname or ""
        if host in ("127.0.0.1", "localhost"):
            route.continue_()
            return
        if SUPA_HOST in host:
            body = None
            try:
                body = request.post_data
            except Exception:
                pass
            is_submit = "/rpc/relocation_submit" in u
            rec["supabase"].append({
                "url": urlparse(u).path,
                "method": request.method,
                "is_submit": is_submit,
                "payload": body if is_submit else None,
            })
            if is_submit:
                route.fulfill(status=200, content_type="application/json",
                              body=json.dumps({"ok": True, "id": MOCK_ID}))
            else:
                route.fulfill(status=200, content_type="application/json", body="{}")
            return
        rec["blocked_ext"].append(u[:160])
        ct = "application/javascript" if (urlparse(u).path.endswith(".js") or "gtag/js" in u) else "text/plain"
        route.fulfill(status=200, content_type=ct, body="")
    return handler


def new_page(browser, vw, vh, mobile=True):
    rec = {"console": [], "console_warn": [], "pageerror": [], "failed": [], "supabase": [], "blocked_ext": []}
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              is_mobile=mobile, has_touch=mobile, timezone_id="Asia/Seoul", locale="ko-KR")
    page = ctx.new_page()
    page.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:400]))
    page.on("console", lambda m: (rec["console"].append(m.text[:400]) if m.type == "error"
                                  else (rec["console_warn"].append(m.text[:400]) if m.type == "warning" else None)))
    page.on("requestfailed", lambda r: rec["failed"].append({"url": r.url[:200], "err": str(r.failure)[:200]}))
    page.route("**/*", make_handler(rec))
    return ctx, page, rec


LINK_JS = r"""() => {
  const top = document.querySelector('.topbar .top-link.primary');
  const cta = document.querySelector('#ctaQuote');
  const href = el => el ? el.getAttribute('href') : null;
  const parse = h => { if (!h) return null; const u = new URL(h, location.href); const o = {}; u.searchParams.forEach((v,k) => o[k]=v); return o; };
  const th = href(top), ch = href(cta);
  const r = el => { if (!el) return null; const b = el.getBoundingClientRect(); return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height)}; };
  const st = (window.__beo && window.__beo.state) ? window.__beo.state : null;
  return {
    topHref: th, ctaHref: ch, same: !!th && th === ch,
    topParams: parse(th), ctaParams: parse(ch),
    hasSim1: !!(th && /[?&]sim=1(&|$)/.test(th)),
    isQuote: !!(th && th.startsWith('quote.html?')),
    topRect: r(top), topText: top ? top.innerText.replace(/\s+/g,' ').trim() : null,
    state: st ? {model: st.model, w: st.w, d: st.d, door: st.door, artboard: st.artboard, slat: st.slat, light: st.light, floor: st.floor, ship: st.ship} : null,
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
  };
}"""

MODAL_JS = r"""() => {
  const m = document.getElementById('specModal');
  const card = m.querySelector('.modal-card');
  const r = el => { if (!el) return null; const b = el.getBoundingClientRect(); return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height)}; };
  const inVp = el => { if (!el) return false; const b = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    return b.width > 0 && b.height > 0 && b.top >= 0 && b.bottom <= innerHeight && cs.display !== 'none' && cs.visibility !== 'hidden'; };
  const tap = el => { if (!el) return null; const b = el.getBoundingClientRect(); return Math.round(b.height); };
  const ids = ['leadName','leadPhone','leadAgree','leadSend'];
  const fields = {};
  ids.forEach(id => { const e = document.getElementById(id); fields[id] = e ? {rect: r(e), inVp: inVp(e), h: tap(e)} : null; });
  const chkLabel = document.querySelector('#leadForm label.lead-chk');
  const fold = document.getElementById('msumFold'), lmore = document.getElementById('leadMore');
  const brief = document.querySelector('.msum-brief'), lmSum = lmore ? lmore.querySelector('summary') : null;
  const msMoreSum = document.querySelector('#specMore > summary');
  const opt = {leadAddr: r(document.getElementById('leadAddr')), leadPay: r(document.getElementById('leadPay')), leadMemo: r(document.getElementById('leadMemo'))};
  const optVisible = {leadAddr: inVp(document.getElementById('leadAddr')), leadPay: inVp(document.getElementById('leadPay')), leadMemo: inVp(document.getElementById('leadMemo'))};
  const tapTargets = {
    leadName: tap(document.getElementById('leadName')),
    leadPhone: tap(document.getElementById('leadPhone')),
    leadAgreeRow: chkLabel ? Math.round(chkLabel.getBoundingClientRect().height) : null,
    leadSend: tap(document.getElementById('leadSend')),
    msumBrief: brief ? Math.round(brief.getBoundingClientRect().height) : null,
    leadMoreSummary: lmSum ? Math.round(lmSum.getBoundingClientRect().height) : null,
    specMoreSummary: msMoreSum ? Math.round(msMoreSum.getBoundingClientRect().height) : null,
  };
  return {
    open: m.classList.contains('on'),
    vh: innerHeight, vw: innerWidth,
    card: r(card), cardScrollH: card.scrollHeight, cardClientH: card.clientHeight,
    cardScrollTop: card.scrollTop,
    modalOverflowX: m.scrollWidth - m.clientWidth,
    pageOverflowX: document.documentElement.scrollWidth - window.innerWidth,
    fields, opt, optVisible,
    msumFoldOpen: fold ? fold.open : null,
    leadMoreOpen: lmore ? lmore.open : null,
    msumBriefText: document.getElementById('msumBrief') ? document.getElementById('msumBrief').textContent : null,
    msumBriefAmt: document.getElementById('msumBriefAmt') ? document.getElementById('msumBriefAmt').textContent : null,
    msumVisible: !!document.querySelector('#msum .ms-total') && document.querySelector('#msum .ms-total').getBoundingClientRect().height > 0,
    msumRows: document.querySelectorAll('#msum .ms-row').length,
    tapTargets,
    active: document.activeElement ? (document.activeElement.id || document.activeElement.className || document.activeElement.tagName) : null,
  };
}"""


def wait_ready(page, timeout=60000):
    """모듈 초기화 완료 — 상단 링크가 sim 주소로 바뀔 때까지."""
    try:
        page.wait_for_function(
            "() => { const a = document.querySelector('.topbar .top-link.primary'); return !!(a && /sim=1/.test(a.getAttribute('href')||'')); }",
            timeout=timeout)
        return True
    except Exception:
        return False


def open_section(page, selector):
    """모바일에서 접힌 섹션이면 제목을 눌러 펼친다."""
    page.evaluate("""(sel) => {
      const b = document.querySelector(sel); if (!b) return;
      const sec = b.closest('.sec');
      if (sec && sec.classList.contains('closed')) { const h = sec.querySelector('.sec-h'); if (h) h.click(); }
    }""", selector)
    page.wait_for_timeout(120)


def click_opt(page, selector):
    open_section(page, selector)
    loc = page.locator(selector).first
    loc.scroll_into_view_if_needed()
    loc.click()
    page.wait_for_timeout(220)


# 변경 순서: 등급 → 문 → 아트보드 → 라인타공 → 조명 → 마루 → 운송
CHANGES = [
    ("grade_ssp", '[data-grade="ssp"]', "gr"),
    ("door_left", '[data-group="door"][data-value="left"]', "da"),
    ("artboard_2", '[data-group="artboard"]:nth-of-type(2)', "bb"),
    ("slat_2", '[data-group="slat"]:nth-of-type(2)', "sl"),
    ("light_rail", '[data-group="light"][data-value="rail"]', "lm"),
    ("floor_2", '[data-group="floor"]:nth-of-type(2)', "fl"),
    ("ship_2", '[data-ship]:nth-of-type(2)', "sh"),
]


def option_sweep(page, out_dir, label_prefix):
    rows = []
    first = page.evaluate(LINK_JS)
    rows.append({"step": "initial", **first})
    sel_used = []
    for name, sel, param in CHANGES:
        # 실제로 존재하는 버튼만 (nth-of-type 선택자는 부모 안에서만 유효 → evaluate 로 찾아 data 속성 클릭)
        found = page.evaluate("""(sel) => {
          try { const el = document.querySelector(sel); if (!el) return null;
            const a = el.getAttribute('data-grade') || el.getAttribute('data-value') || el.getAttribute('data-ship') || el.className;
            return {tag: el.tagName, key: a, id: el.id};
          } catch(e){ return null; } }""", sel)
        if not found:
            rows.append({"step": name, "skipped": True, "sel": sel})
            continue
        before = page.evaluate(LINK_JS)
        click_opt(page, sel)
        page.wait_for_timeout(120)
        after = page.evaluate(LINK_JS)
        rows.append({
            "step": name, "sel": sel, "param": param,
            "topHref": after["topHref"], "ctaHref": after["ctaHref"], "same": after["same"],
            "hasSim1": after["hasSim1"],
            "changedFromPrev": before["topHref"] != after["topHref"],
            "paramBefore": before["topParams"].get(param) if before["topParams"] else None,
            "paramAfter": after["topParams"].get(param) if after["topParams"] else None,
            "state": after["state"],
        })
        sel_used.append(name)
    return rows


def run_mobile(browser, base, out_dir, label, vw, vh, full_flow=True):
    ctx, page, rec = new_page(browser, vw, vh, mobile=True)
    R = {"viewport": f"{vw}x{vh}", "label": label}
    t0 = time.time()
    page.goto(base + "configurator.html", wait_until="domcontentloaded", timeout=60000)
    R["ready"] = wait_ready(page)
    R["ready_secs"] = round(time.time() - t0, 2)
    page.wait_for_timeout(500)

    R["link_initial"] = page.evaluate(LINK_JS)
    if full_flow:
        R["option_sweep"] = option_sweep(page, out_dir, label)
        # sm/slat 등 data-group 의 nth-of-type 은 부모 기준이라 빠질 수 있어, 라벨로 다시 한 번 보완 확인
        R["scrollX_after_sweep"] = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        page.screenshot(path=os.path.join(out_dir, f"top-link-{vw}-{label}.png"))

    # 모달
    try:
        page.locator("#ctaMain").click(timeout=8000)
        page.wait_for_selector("#specModal.on", timeout=8000)
        page.wait_for_timeout(400)
        R["modal"] = page.evaluate(MODAL_JS)
        page.screenshot(path=os.path.join(out_dir, f"modal-{vw}-{label}.png"))

        if full_flow:
            # 1) 접힘 토글 동작 — 사양 요약 펼치기
            page.locator(".msum-brief").click()
            page.wait_for_timeout(200)
            R["after_brief_tap"] = page.evaluate(MODAL_JS)
            page.locator(".msum-brief").click()
            page.wait_for_timeout(150)
            # 2) '추가 정보 입력 (선택)' 펼쳐 선택 항목이 보이는지 + 입력
            page.locator("#leadMore > summary").click()
            page.wait_for_timeout(200)
            R["after_leadmore_open"] = page.evaluate(MODAL_JS)
            page.locator("#leadName").fill("검수테스트")
            page.locator("#leadPhone").fill("010-0000-0003")
            page.locator("#leadAddr").fill("서울시 강남구 역삼동 123")
            page.locator("#leadPay").select_option("세금계산서")
            page.locator("#leadMemo").fill("3층 · 엘리베이터 있음")
            page.locator("#leadForm label.lead-chk").click()
            page.wait_for_timeout(2300)   # LEAD_MIN_MS 2000
            page.locator("#leadSend").click()
            try:
                page.wait_for_function("() => !document.getElementById('leadDone').hidden", timeout=10000)
                R["submit"] = {"done": True}
            except Exception as e:
                R["submit"] = {"done": False, "err": str(e)[:200],
                               "msg": page.evaluate("() => (document.getElementById('leadMsg')||{}).innerText")}
            R["done_text"] = page.evaluate("() => (document.getElementById('leadDone')||{}).innerText?.slice(0,240)")
            page.screenshot(path=os.path.join(out_dir, f"modal-done-{vw}-{label}.png"))
    except Exception as e:
        R["modal_error"] = str(e)[:300]

    R["supabase"] = rec["supabase"]
    R["console"] = rec["console"]
    R["pageerror"] = rec["pageerror"]
    R["failed"] = rec["failed"]
    ctx.close()
    return R


def run_desktop(browser, base, out_dir, label):
    ctx, page, rec = new_page(browser, 1280, 900, mobile=False)
    R = {"viewport": "1280x900", "label": label}
    page.goto(base + "configurator.html", wait_until="domcontentloaded", timeout=60000)
    R["ready"] = wait_ready(page)
    page.wait_for_timeout(600)
    R["link_initial"] = page.evaluate(LINK_JS)
    R["option_sweep"] = option_sweep(page, out_dir, label)
    R["scrollX_after_sweep"] = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    page.screenshot(path=os.path.join(out_dir, f"top-link-1280-{label}.png"))
    try:
        page.locator("#ctaMain").click(timeout=8000)
        page.wait_for_selector("#specModal.on", timeout=8000)
        page.wait_for_timeout(400)
        R["modal"] = page.evaluate(MODAL_JS)
        page.screenshot(path=os.path.join(out_dir, f"modal-1280-{label}.png"))
    except Exception as e:
        R["modal_error"] = str(e)[:300]
    R["console"] = rec["console"]
    R["pageerror"] = rec["pageerror"]
    R["failed"] = rec["failed"]
    ctx.close()
    return R


def checks_mobile(R, full=True):
    c = []
    def add(name, ok, detail=""):
        c.append({"check": name, "ok": bool(ok), "detail": detail})
    li = R.get("link_initial") or {}
    add("top link has sim=1 on load", li.get("hasSim1"), str(li.get("topHref"))[:120])
    add("top link == #ctaQuote", li.get("same"), f"top={li.get('topHref')} cta={li.get('ctaHref')}")
    add("top link points to quote.html?sim=1…", li.get("isQuote") and li.get("hasSim1"))
    if full:
        sweep = R.get("option_sweep", [])
        ran = [s for s in sweep if not s.get("skipped") and s.get("step") != "initial"]
        add("option sweep ran", len(ran) >= 4, f"{len(ran)} steps: {[s['step'] for s in ran]}")
        for s in ran:
            add(f"href synced after {s['step']}", s.get("same") and s.get("hasSim1") and s.get("changedFromPrev"),
                f"param {s.get('param')}: {s.get('paramBefore')} → {s.get('paramAfter')}")
        add("no horizontal overflow (page)", (R.get("scrollX_after_sweep") or 0) <= 0, str(R.get("scrollX_after_sweep")))
    m = R.get("modal") or {}
    f = m.get("fields") or {}
    for fid in ("leadName", "leadPhone", "leadAgree", "leadSend"):
        add(f"{fid} visible in first screen", f.get(fid, {}).get("inVp"),
            f"rect={f.get(fid, {}).get('rect')}")
    if full:
        add("msum folded on mobile", m.get("msumFoldOpen") is False, str(m.get("msumFoldOpen")))
        add("leadMore folded on mobile", m.get("leadMoreOpen") is False, str(m.get("leadMoreOpen")))
        add("brief summary has text", bool(m.get("msumBriefText")) and bool(m.get("msumBriefAmt")),
            f"{m.get('msumBriefText')} / {m.get('msumBriefAmt')}")
        tt = m.get("tapTargets") or {}
        for k, v in tt.items():
            add(f"tap target >=44px: {k}", v is not None and v >= 44, str(v))
        add("no modal horizontal overflow", (m.get("modalOverflowX") or 0) <= 0, str(m.get("modalOverflowX")))
    add("no page horizontal overflow (modal open)", (m.get("pageOverflowX") or 0) <= 0, str(m.get("pageOverflowX")))
    sub = R.get("submit") or {}
    if full:
        add("mock submit succeeds", sub.get("done"), str(sub))
        s = (R.get("supabase") or [])
        subs = [x for x in s if x.get("is_submit")]
        add("relocation_submit called once", len(subs) == 1, f"{len(subs)} calls")
        if subs:
            p = json.loads(subs[0]["payload"]).get("p", {})
            memo = p.get("memo", "")
            add("payload maps address → to_region", p.get("to_region") == "서울시 강남구 역삼동 123", str(p.get("to_region")))
            add("payload maps pay → memo [결제·증빙]", "[결제·증빙] 세금계산서" in memo, "memo has [결제·증빙]")
            add("payload has [SIM_SPEC] + [동의]", "[SIM_SPEC]" in memo and "[동의]" in memo)
            add("payload name/phone", p.get("customer_name") == "검수테스트" and p.get("customer_phone") == "010-0000-0003")
            R["_payload"] = {k: (v[:300] if isinstance(v, str) and len(v) > 300 else v) for k, v in p.items() if k != "memo"}
    add("console errors 0", len(R.get("console") or []) == 0, str(R.get("console"))[:200])
    add("pageerrors 0", len(R.get("pageerror") or []) == 0, str(R.get("pageerror"))[:200])
    add("failed requests 0", len(R.get("failed") or []) == 0, str(R.get("failed"))[:200])
    return c


def checks_desktop(R):
    c = []
    def add(name, ok, detail=""):
        c.append({"check": name, "ok": bool(ok), "detail": detail})
    li = R.get("link_initial") or {}
    add("top link has sim=1 on load", li.get("hasSim1"), str(li.get("topHref"))[:120])
    add("top link == #ctaQuote", li.get("same"))
    sweep = [s for s in R.get("option_sweep", []) if not s.get("skipped") and s.get("step") != "initial"]
    add("option sweep ran", len(sweep) >= 4, f"{len(sweep)}: {[s['step'] for s in sweep]}")
    for s in sweep:
        add(f"href synced after {s['step']}", s.get("same") and s.get("hasSim1") and s.get("changedFromPrev"))
    m = R.get("modal") or {}
    add("desktop modal open", m.get("open"))
    add("desktop msum expanded", m.get("msumFoldOpen") is True, str(m.get("msumFoldOpen")))
    add("desktop leadMore expanded", m.get("leadMoreOpen") is True, str(m.get("leadMoreOpen")))
    add("desktop msum rows rendered", m.get("msumVisible") and (m.get("msumRows") or 0) >= 4, str(m.get("msumRows")))
    add("desktop modal fields present", all((m.get("fields") or {}).get(k, {}).get("rect") for k in ("leadName", "leadPhone", "leadAgree", "leadSend")))
    add("no horizontal overflow", (R.get("scrollX_after_sweep") or 0) <= 0)
    add("console errors 0", len(R.get("console") or []) == 0, str(R.get("console"))[:200])
    add("pageerrors 0", len(R.get("pageerror") or []) == 0)
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--out", default="/workspace/deliverables/2026-12-25-pr1-3-3d-funnel")
    ap.add_argument("--label", default="after")
    ap.add_argument("--port", type=int, default=8813)
    ap.add_argument("--only", default="")
    ap.add_argument("--no-assert", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    httpd = serve(args.root, args.port)
    base = f"http://127.0.0.1:{args.port}/"
    out = {"label": args.label, "root": args.root, "base": base}
    only = [x.strip() for x in args.only.split(",") if x.strip()]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox"])
        try:
            if not only or "mobile390" in only:
                r = run_mobile(browser, base, args.out, args.label, 390, 844, full_flow=True)
                r["checks"] = checks_mobile(r)
                out["mobile390"] = r
                print(f"[mobile390] checks {sum(1 for x in r['checks'] if x['ok'])}/{len(r['checks'])}")
            if not only or "mobile360" in only:
                r = run_mobile(browser, base, args.out, args.label, 360, 800, full_flow=False)
                r["checks"] = checks_mobile(r, full=False)
                out["mobile360"] = r
                print(f"[mobile360] checks {sum(1 for x in r['checks'] if x['ok'])}/{len(r['checks'])}")
            if not only or "desktop1280" in only:
                r = run_desktop(browser, base, args.out, args.label)
                r["checks"] = checks_desktop(r)
                out["desktop1280"] = r
                print(f"[desktop1280] checks {sum(1 for x in r['checks'] if x['ok'])}/{len(r['checks'])}")
        finally:
            browser.close()
    httpd.shutdown()

    def strip(o):
        if isinstance(o, dict):
            return {k: strip(v) for k, v in o.items() if not k.startswith("_")}
        if isinstance(o, list):
            return [strip(v) for v in o]
        return o

    result_path = os.path.join(args.out, f"top-link-verify-{args.label}.json" if args.label != "after" else "top-link-verify.json")
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(strip(out), f, ensure_ascii=False, indent=2)
    print("saved", result_path)

    if not args.no_assert:
        failed = []
        for stage in ("mobile390", "mobile360", "desktop1280"):
            if stage in out:
                failed += [f"{stage}: {c['check']} ({c['detail']})" for c in out[stage]["checks"] if not c["ok"]]
        for line in failed:
            print("FAIL", line)
        if failed:
            raise SystemExit(1)
        print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()

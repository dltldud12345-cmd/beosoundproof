#!/usr/bin/env python3
"""b2b-beta.html 에디토리얼·반투명 10.0 검수 (2027-01-02, S1)

확인 항목
  A. 정적: 문서 텍스트 before == after (S2B 3곳 · twitter:description · JSON-LD 100% 보존)
  B. 레이아웃 실측 (360 · 390 · 1440, 추가 768 · 900 · 1024)
     - <11px 활자 0 · 터치 44px 미만 0 · 가로 넘침 0 · 깨진 이미지 0
     - 콘솔 에러 0 · requestfailed 0 · 로컬 4xx/5xx 0
  C. 구조: JSON-LD 6노드 · 미해소 @id 0 · twitter:description 존재
  D. 기능: 탭 전환(클릭·키보드) · FAQ 아코디언 · 폼 검증 · 폼 접수(모의 Supabase) · 새 문의
  E. 다이어트 지표: 알약(radius≥100px)·네모 테두리 박스·글래스 표면 개수 before vs after
  F. 캡처: before/after 전체·히어로(360·390·1440) + 비교 이미지

사용:
  python3 scripts/verify-b2b-editorial-20270102.py \
    --before /workspace/work/s1-b2b-editorial/base \
    --after  /workspace/work/s1-b2b-editorial/wt \
    --out    /workspace/deliverables/2027-01-02-b2b-editorial
"""
import argparse
import functools
import http.server
import json
import os
import re
import socketserver
import threading

LIB_CANDIDATES = ["/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu"]
CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"]
SITE = "https://beosoundproof.com/b2b-beta.html"

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

def serve(root):
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=root))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]

MEASURE_JS = r"""() => {
  const vis = el => {
    const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden' || cs.opacity === '0') return false;
    const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0;
  };
  const fs = n => parseFloat(n) || 0;
  // 1) <11px 활자
  const small = [];
  for (const el of document.querySelectorAll('body *')) {
    if (!vis(el)) continue;
    const hasText = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length);
    if (!hasText) continue;
    const s = fs(getComputedStyle(el).fontSize);
    if (s < 11) small.push({tag: el.tagName, cls: el.className && el.className.baseVal !== undefined ? '' : String(el.className), text: (el.textContent || '').trim().slice(0, 30), px: s});
  }
  // 2) 터치 44px 미만 (버튼류·폼·단독 링크. 문장 속 인라인 링크는 제외)
  const touch = [];
  const cand = new Set();
  for (const el of document.querySelectorAll('a[href], button, summary, select, textarea, input:not([type="hidden"]), label')) {
    if (!vis(el)) continue;
    if (el.closest('.bb-hp')) continue;
    const t = el.tagName.toLowerCase();
    if (t === 'a') {
      const d = getComputedStyle(el).display;
      if (d === 'inline' && el.closest('p, .a, .bb-agree, .bb-common, .bb-docl, .bb-form-note, .bb-done')) continue; // 문장 속 링크
    }
    if (t === 'input' && ['checkbox', 'radio'].includes(el.type)) { const l = el.closest('label'); if (l) cand.add(l); continue; }
    if (t === 'label') continue; // 라디오·체크 라벨은 위에서 input 기준으로 이미 담김. 텍스트 입력 라벨은 터치 대상 아님
    cand.add(el);
  }
  for (const el of cand) {
    if (!vis(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.height < 43.5 || r.width < 43.5) touch.push({tag: el.tagName, cls: String(el.className || ''), text: (el.textContent || el.getAttribute('aria-label') || el.name || '').trim().slice(0, 24), w: Math.round(r.width), h: Math.round(r.height)});
  }
  // 3) 넘침
  const doc = document.documentElement;
  const overflow = Math.max(doc.scrollWidth, document.body.scrollWidth) - window.innerWidth;
  const wideEls = [];
  if (overflow > 0) {
    for (const el of document.querySelectorAll('body *')) {
      const r = el.getBoundingClientRect();
      if (r.right > window.innerWidth + 1 && r.width > 0) wideEls.push({tag: el.tagName, cls: String(el.className || ''), right: Math.round(r.right)});
    }
  }
  // 4) 이미지
  const imgs = [...document.images].map(i => ({src: (i.currentSrc || i.getAttribute('src') || '').split('/').pop(), ok: i.complete && i.naturalWidth > 0, complete: i.complete, naturalWidth: i.naturalWidth, hiddenPanel: !!i.closest('[hidden]')}));
  // 5) 다이어트 지표
  const pills = [], boxed = [], glass = [];
  for (const el of document.querySelectorAll('body *')) {
    if (!vis(el)) continue;
    const cs = getComputedStyle(el);
    const rad = parseFloat(cs.borderTopLeftRadius) || 0;
    const cls = String(el.className || '');
    const r = el.getBoundingClientRect();
    if (rad >= 100 && r.width >= 24 && r.height >= 14) pills.push({tag: el.tagName, cls, text: (el.textContent || '').trim().slice(0, 18)});
    const bw = ['Top', 'Right', 'Bottom', 'Left'].map(s => parseFloat(cs['border' + s + 'Width']) || 0);
    const bcol = ['Top', 'Right', 'Bottom', 'Left'].map(s => cs['border' + s + 'Color']);
    const visible = i => bw[i] > 0 && cs['border' + ['Top', 'Right', 'Bottom', 'Left'][i] + 'Style'] !== 'none' && !/rgba\(0, 0, 0, 0\)|transparent/.test(bcol[i]);
    const all4 = bw.every((w, i) => visible(i));
    const skipBox = ['INPUT', 'TEXTAREA', 'SELECT', 'IMG', 'A', 'BUTTON', 'LABEL', 'SUMMARY'].includes(el.tagName) || el.classList.contains('ph') || el.closest('.bb-done[hidden]');
    if (all4 && r.width >= 120 && r.height >= 48 && !skipBox) boxed.push({tag: el.tagName, cls});
    if ((cs.backdropFilter && cs.backdropFilter !== 'none') || (cs.webkitBackdropFilter && cs.webkitBackdropFilter !== 'none')) glass.push({tag: el.tagName, cls});
  }
  // 6) 정보 구조
  const ld = [...document.querySelectorAll('script[type="application/ld+json"]')].map(s => s.textContent);
  return {
    small, touch, overflow, wideEls, imgs,
    pills: pills, boxed: boxed, glass: glass,
    ld,
    twitterDesc: (document.querySelector('meta[name="twitter:description"]') || {}).content || null,
    textLen: document.body.textContent.replace(/\s+/g, ' ').trim().length,
    textHashInput: document.body.textContent.replace(/\s+/g, ' ').trim(),
    linkHrefs: [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href')),
    imgCount: document.images.length,
    sectionCount: document.querySelectorAll('main > section').length,
  };
}"""

def ld_report(blocks):
    nodes, ids, refs = [], set(), []
    for raw in blocks:
        data = json.loads(raw)
        graph = data.get("@graph", [data])
        for n in graph:
            nodes.append(n.get("@type"))
            if isinstance(n.get("@id"), str):
                ids.add(n["@id"])
            stack = [n]
            while stack:
                cur = stack.pop()
                if isinstance(cur, dict):
                    if set(cur.keys()) == {"@id"}:
                        refs.append(cur["@id"])
                    else:
                        stack.extend(cur.values())
                elif isinstance(cur, list):
                    stack.extend(cur)
    return {"nodes": nodes, "nodeCount": len(nodes), "ids": sorted(ids), "refs": sorted(set(refs)), "unresolved": sorted(set(r for r in refs if r not in ids))}

def measure(pw, root, width, shots_dir=None, tag=None, height=None):
    httpd, port = serve(root)
    url = f"http://127.0.0.1:{port}/b2b-beta.html"
    res = {"width": width}
    try:
        h = height or (844 if width <= 500 else 900)
        b = pw.chromium.launch(args=CHROME_ARGS)
        ctx = b.new_context(viewport={"width": width, "height": h}, device_scale_factor=1, is_mobile=width <= 500, has_touch=width <= 500)
        pg = ctx.new_page()
        console_errors, page_errors, failed, bad_resp = [], [], [], []
        pg.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: page_errors.append(str(e)))
        pg.on("requestfailed", lambda r: failed.append({"url": r.url[:120], "err": r.failure}))
        pg.on("response", lambda r: bad_resp.append({"url": r.url[:120], "status": r.status}) if r.status >= 400 and ("127.0.0.1" in r.url or "beosoundproof.com" in r.url) else None)
        def net_guard(route):
            u = route.request.url
            if "supabase.co" in u:
                return route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "id": "abcd1234efgh"}))
            if "googletagmanager.com" in u:
                return route.fulfill(status=200, content_type="application/javascript", body="/* blocked in verify */")
            if u.startswith("http://127.0.0.1"):
                return route.continue_()
            return route.abort()
        pg.route(re.compile(r"^https?://"), net_guard)
        pg.goto(url, wait_until="networkidle")
        pg.wait_for_timeout(700)
        m = pg.evaluate(MEASURE_JS)
        res.update({
            "consoleErrors": console_errors, "pageErrors": page_errors, "requestFailed": failed, "badResponses": bad_resp,
            "smallTextCount": len(m["small"]), "smallText": m["small"][:10],
            "touchUnder44Count": len(m["touch"]), "touchUnder44": m["touch"][:10],
            "overflowPx": m["overflow"], "wideEls": m["wideEls"][:8],
            "brokenImages": [i for i in m["imgs"] if i["complete"] and i["naturalWidth"] == 0],
            "deferredImages": [i for i in m["imgs"] if not i["complete"] and i["hiddenPanel"]],
            "imageCount": m["imgCount"],
            "pills": len(m["pills"]), "pillSamples": m["pills"][:12],
            "boxedCards": len(m["boxed"]), "boxedSamples": m["boxed"][:14],
            "glassSurfaces": len(m["glass"]), "glassSamples": m["glass"],
            "linkCount": len(m["linkHrefs"]), "sectionCount": m["sectionCount"],
            "twitterDesc": m["twitterDesc"],
            "textHash": __import__("hashlib").sha256(m["textHashInput"].encode()).hexdigest(),
            "linkHrefs": m["linkHrefs"],
            "ld": ld_report(m["ld"]),
        })
        if shots_dir and tag:
            os.makedirs(shots_dir, exist_ok=True)
            pg.evaluate("async () => { for (let y = 0; y < document.body.scrollHeight; y += 500) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 70)); } window.scrollTo(0, 0); await new Promise(r => setTimeout(r, 500)); }")
            pg.wait_for_timeout(400)
            pg.screenshot(path=os.path.join(shots_dir, f"{tag}-{width}-full.png"), full_page=True)
            pg.screenshot(path=os.path.join(shots_dir, f"{tag}-{width}-hero.png"))
        ctx.close()
        b.close()
    finally:
        httpd.shutdown()
    return res

def functional(pw, root):
    httpd, port = serve(root)
    url = f"http://127.0.0.1:{port}/b2b-beta.html"
    out, payloads = {}, []
    try:
        b = pw.chromium.launch(args=CHROME_ARGS)
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        def net_guard(route):
            u = route.request.url
            if "supabase.co" in u:
                try:
                    payloads.append(json.loads(route.request.post_data or "{}"))
                except Exception:
                    payloads.append({})
                return route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "id": "abcd1234efgh"}))
            if "googletagmanager.com" in u:
                return route.fulfill(status=200, content_type="application/javascript", body="")
            if u.startswith("http://127.0.0.1"):
                return route.continue_()
            return route.abort()
        pg.route(re.compile(r"^https?://"), net_guard)
        pg.goto(url, wait_until="networkidle")
        pg.wait_for_timeout(400)

        # 탭: 클릭 + 키보드
        t = {}
        t["officeDefault"] = pg.evaluate("() => !document.getElementById('bb-pan-office').hidden && document.getElementById('bb-pan-school').hidden")
        pg.click("#bb-tab-school")
        pg.wait_for_timeout(120)
        t["clickSchool"] = pg.evaluate("() => document.getElementById('bb-pan-school').hidden === false && document.getElementById('bb-pan-office').hidden === true && document.getElementById('bb-tab-school').getAttribute('aria-selected') === 'true'")
        pg.focus("#bb-tab-school"); pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(120)
        t["keyRightClinic"] = pg.evaluate("() => document.getElementById('bb-pan-clinic').hidden === false && document.getElementById('bb-tab-clinic').getAttribute('aria-selected') === 'true'")
        pg.keyboard.press("Home"); pg.wait_for_timeout(120)
        t["keyHomeOffice"] = pg.evaluate("() => document.getElementById('bb-pan-office').hidden === false")
        out["tabs"] = t

        # FAQ
        f = {}
        f["firstOpenDefault"] = pg.evaluate("() => document.querySelector('.bb-faq details').open === true")
        pg.click(".bb-faq details:nth-of-type(2) summary")
        pg.wait_for_timeout(120)
        f["secondOpens"] = pg.evaluate("() => document.querySelectorAll('.bb-faq details')[1].open === true")
        f["answerVisible"] = pg.evaluate("() => { const d = document.querySelectorAll('.bb-faq details')[1]; const r = d.querySelector('.a').getBoundingClientRect(); return r.height > 20; }")
        f["summaryHeight"] = pg.evaluate("() => Math.round(document.querySelector('.bb-faq summary').getBoundingClientRect().height)")
        out["faq"] = f

        # 탭별 사진 로드 (숨은 패널은 열 때 지연 로드)
        tab_imgs = {}
        for tab, pan in (("office", "bb-pan-office"), ("school", "bb-pan-school"), ("clinic", "bb-pan-clinic")):
            pg.click(f"#bb-tab-{tab}"); pg.wait_for_timeout(700)
            tab_imgs[tab] = pg.evaluate("id => { const i = document.querySelector('#' + id + ' img'); return !!(i && i.complete && i.naturalWidth > 0); }", pan)
        out["tabImagesLoaded"] = tab_imgs
        pg.click("#bb-tab-office"); pg.wait_for_timeout(200)

        # 폼 검증 — 봇 방지 시간 가드(3s) 통과 뒤 첫 클릭
        v = {}
        pg.wait_for_timeout(3300)
        pg.click("#b2bSubmit"); pg.wait_for_timeout(150)
        v["emptyMsg"] = pg.evaluate("() => document.getElementById('b2bMsg').textContent")
        v["invalidMarked"] = pg.evaluate("() => !!document.querySelector('#b2bInquiry .is-invalid')")
        pg.fill("#b2bOrg", "○○고등학교")
        pg.fill("#b2bName", "홍길동")
        pg.fill("#b2bPhone", "01012345678")
        pg.fill("#b2bRegion", "서울 강남구")
        pg.select_option("#b2bCount", "2~3대")
        pg.fill("#b2bMemo", "실용음악과 연습실 2실")
        pg.check("#b2bAgree")
        pg.click("label:has(input[name='orgType'][value='학교·학원'])")
        pg.wait_for_timeout(100)
        pg.click("#b2bSubmit")
        pg.wait_for_timeout(900)
        v["doneVisible"] = pg.evaluate("() => document.getElementById('b2bDone').hidden === false")
        v["formHidden"] = pg.evaluate("() => document.getElementById('b2bInquiry').hidden === true")
        v["sideHidden"] = pg.evaluate("() => document.getElementById('b2bSide').hidden === true")
        v["doneNo"] = pg.evaluate("() => document.getElementById('b2bDoneNo').textContent")
        v["payloadCount"] = len(payloads)
        if payloads:
            p = (payloads[0].get("p") or {})
            v["payload"] = {k: p.get(k) for k in ("brand", "customer_name", "to_region", "booth_type", "from_region", "terms_version")}
            v["payloadMemo"] = p.get("memo")
            v["payloadAgreeAt"] = bool(p.get("agree_at"))
        pg.click("#b2bAgain"); pg.wait_for_timeout(400)
        v["againRestores"] = pg.evaluate("() => document.getElementById('b2bInquiry').hidden === false && document.getElementById('b2bDone').hidden === true && document.getElementById('b2bSide').hidden === false")
        out["form"] = v
        out["errors"] = errs
        ctx.close(); b.close()
    finally:
        httpd.shutdown()
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before")
    ap.add_argument("--after", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--widths", default="360,390,1440")
    ap.add_argument("--extra-widths", default="768,900,1024")
    a = ap.parse_args()
    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib
    from playwright.sync_api import sync_playwright

    shots = os.path.join(a.out, "shots")
    os.makedirs(shots, exist_ok=True)
    widths = [int(x) for x in a.widths.split(",")]
    extra = [int(x) for x in a.extra_widths.split(",")]
    report = {"generatedAt": __import__("datetime").datetime.now().isoformat(timespec="seconds"), "site": SITE, "widths": widths, "extraWidths": extra}

    with sync_playwright() as pw:
        after = {w: measure(pw, a.after, w, shots, "after") for w in widths}
        before = {w: measure(pw, a.before, w, shots, "before") for w in widths} if a.before else {}
        extra_after = {w: measure(pw, a.after, w) for w in extra}
        fn = functional(pw, a.after)

    failures = []
    for w, m in after.items():
        for key, label in (("smallTextCount", "<11px 활자"), ("touchUnder44Count", "터치<44px"), ("boxed_cards", "")):
            pass
        if m["smallTextCount"]: failures.append(f"{w}px: <11px 활자 {m['smallTextCount']}개")
        if m["touchUnder44Count"]: failures.append(f"{w}px: 터치 44px 미만 {m['touchUnder44Count']}개")
        if m["overflowPx"] > 0: failures.append(f"{w}px: 가로 넘침 {m['overflowPx']}px")
        if m["brokenImages"]: failures.append(f"{w}px: 깨진 이미지 {len(m['brokenImages'])}")
        if m["consoleErrors"]: failures.append(f"{w}px: 콘솔 에러 {m['consoleErrors'][:2]}")
        if m["pageErrors"]: failures.append(f"{w}px: 페이지 에러 {m['pageErrors'][:2]}")
        if m["requestFailed"]: failures.append(f"{w}px: requestfailed {m['requestFailed'][:2]}")
        if m["badResponses"]: failures.append(f"{w}px: 4xx/5xx {m['badResponses'][:2]}")
        ld = m["ld"]
        if ld["nodeCount"] != 6: failures.append(f"{w}px: JSON-LD 노드 {ld['nodeCount']} != 6")
        if ld["unresolved"]: failures.append(f"{w}px: 미해소 @id {ld['unresolved']}")
        if not m["twitterDesc"]: failures.append(f"{w}px: twitter:description 없음")
    for w, m in extra_after.items():
        if m["overflowPx"] > 0: failures.append(f"{w}px(추가): 가로 넘침 {m['overflowPx']}px")
        if m["smallTextCount"]: failures.append(f"{w}px(추가): <11px {m['smallTextCount']}개")

    # before==after 텍스트·메타·링크·이미지 보존
    preservation = {}
    if before:
        b0, a0 = before[widths[0]], after[widths[0]]
        preservation = {
            "textIdentical": b0["textHash"] == a0["textHash"],
            "twitterDescriptionIdentical": b0["twitterDesc"] == a0["twitterDesc"],
            "linkHrefsIdentical": b0["linkHrefs"] == a0["linkHrefs"],
            "imageCountBeforeAfter": [b0["imageCount"], a0["imageCount"]],
            "sectionCountBeforeAfter": [b0["sectionCount"], a0["sectionCount"]],
            "deferredImages": len(a0["deferredImages"]),
            "ldBeforeAfter": {"before": before[widths[0]]["ld"], "after": a0["ld"]},
        }
        if not preservation["textIdentical"]: failures.append("본문 텍스트 before != after")
        if not preservation["twitterDescriptionIdentical"]: failures.append("twitter:description 변경")
        if not preservation["linkHrefsIdentical"]: failures.append("링크 href 목록 변경")
        if b0["imageCount"] != a0["imageCount"]: failures.append("이미지 개수 변경")

    # S2B 3곳 원문 보존 (파일 원문에서 직접)
    raw_after = open(os.path.join(a.after, "b2b-beta.html"), encoding="utf-8").read()
    s2b_strings = [
        "학교장터(S2B)는 공급업체 등록을 마쳤고 수요기관 견적요청에 대응합니다.",
        "공급업체 등록을 마쳤습니다. 수요기관 견적요청서에 규격·수량·납품 장소를 적어 주시면 확인 후 회신드립니다.",
    ]
    s2b = {s: raw_after.count(s) for s in s2b_strings}
    s2b_total = sum(s2b.values())
    if s2b_total != 3: failures.append(f"S2B 문구 3곳 아님 ({s2b_total})")
    if a.before:
        raw_before = open(os.path.join(a.before, "b2b-beta.html"), encoding="utf-8").read()
        for s in s2b_strings:
            if raw_before.count(s) != raw_after.count(s): failures.append("S2B 문구 개수 변경")

    # 기능 결과
    ft = fn.get("tabs", {}); ff = fn.get("faq", {}); fv = fn.get("form", {})
    function_checks = {
        "tabs": all(bool(ft.get(k)) for k in ("officeDefault", "clickSchool", "keyRightClinic", "keyHomeOffice")),
        "faq": bool(ff.get("firstOpenDefault") and ff.get("secondOpens") and ff.get("answerVisible") and ff.get("summaryHeight", 0) >= 44),
        "formValidation": "기관 유형" in (fv.get("emptyMsg") or "") and bool(fv.get("invalidMarked")),
        "formSubmit": bool(fv.get("doneVisible") and fv.get("formHidden") and fv.get("sideHidden") and fv.get("payloadCount") == 1 and fv.get("doneNo") == "접수번호 ABCD1234"),
        "formPayload": bool((fv.get("payload") or {}).get("brand", "").startswith("[B2B] ") and fv.get("payloadAgreeAt")),
        "again": bool(fv.get("againRestores")),
        "tabImages": all(fn.get("tabImagesLoaded", {}).values()) and len(fn.get("tabImagesLoaded", {})) == 3,
        "noErrors": not fn.get("errors"),
    }
    for k, ok in function_checks.items():
        if not ok: failures.append(f"기능 실패: {k}")

    # 비교 이미지 (before/after 나란히)
    compares = []
    try:
        from PIL import Image, ImageDraw
        for w in widths:
            for kind in ("hero", "full"):
                pb = os.path.join(shots, f"before-{w}-{kind}.png"); pa = os.path.join(shots, f"after-{w}-{kind}.png")
                if not (os.path.exists(pb) and os.path.exists(pa)): continue
                ib, ia = Image.open(pb).convert("RGB"), Image.open(pa).convert("RGB")
                if kind == "full":
                    scale = min(1.0, 1400 / max(ib.width, ia.width))
                    ib = ib.resize((int(ib.width * scale), int(ib.height * scale))); ia = ia.resize((int(ia.width * scale), int(ia.height * scale)))
                gap, top = 24, 44
                h = top + max(ib.height, ia.height)
                c = Image.new("RGB", (ib.width + ia.width + gap * 3, h), (236, 233, 228))
                d = ImageDraw.Draw(c)
                d.text((gap, 14), f"BEFORE  {w}px {kind}", fill=(30, 34, 36))
                d.text((gap * 2 + ib.width, 14), f"AFTER  {w}px {kind}", fill=(30, 34, 36))
                c.paste(ib, (gap, top)); c.paste(ia, (gap * 2 + ib.width, top))
                path = os.path.join(shots, f"compare-{w}-{kind}.png"); c.save(path); compares.append(path)
    except Exception as e:
        report["compareError"] = str(e)

    def slim(m):
        return {k: v for k, v in m.items() if k not in ("linkHrefs", "ld")} | {"ldNodes": m["ld"]["nodes"], "ldUnresolved": m["ld"]["unresolved"]}

    report["before"] = {str(w): slim(m) for w, m in before.items()}
    report["after"] = {str(w): slim(m) for w, m in after.items()}
    report["extraAfter"] = {str(w): slim(m) for w, m in extra_after.items()}
    report["preservation"] = preservation
    report["s2b"] = {"counts": s2b, "total": s2b_total}
    report["functional"] = fn
    report["functionChecks"] = function_checks
    report["compares"] = compares
    report["failures"] = failures
    report["result"] = "PASS" if not failures else "FAIL"

    with open(os.path.join(a.out, "verify.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("== b2b-beta 에디토리얼 검수 ==")
    for w in widths:
        b, m = before.get(w), after[w]
        line = f"{w}px  after: <11px {m['smallTextCount']} · touch<44 {m['touchUnder44Count']} · overflow {m['overflowPx']}px · brokenImg {len(m['brokenImages'])} · pills {m['pills']} · boxed {m['boxedCards']} · glass {m['glassSurfaces']} · ld {m['ld']['nodeCount']}"
        if b: line += f"   | before: pills {b['pills']} · boxed {b['boxedCards']} · glass {b['glassSurfaces']}"
        print(line)
    for w in extra:
        m = extra_after[w]
        print(f"{w}px(추가) overflow {m['overflowPx']}px · <11px {m['smallTextCount']} · touch<44 {m['touchUnder44Count']}")
    print("preservation:", {k: v for k, v in preservation.items() if k in ("textIdentical", "twitterDescriptionIdentical", "linkHrefsIdentical", "imageCountBeforeAfter")})
    print("s2b:", s2b, "total", s2b_total)
    print("functions:", function_checks)
    print("RESULT:", report["result"], "· failures:", failures)
    raise SystemExit(0 if not failures else 1)

if __name__ == "__main__":
    main()

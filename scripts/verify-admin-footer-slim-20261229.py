#!/usr/bin/env python3
"""✨ admin 견적서·계약서 모달 하단 액션 바 슬림화(2줄) 검증 (2026-12-29)

    python3 scripts/verify-admin-footer-slim-20261229.py --out /workspace/shots/admin-footer-slim-20261229

· 로컬 정적 서버 + Playwright(Chromium). Supabase RPC 는 route 에서 모의 응답(운영 DB 쓰기 0 · 외부 발송 0).
· 고객명·연락처·주소는 가명(고객A · 010-0000-0000 · ○○)만 쓴다.
· 검증 항목:
    V0  copy-guard --strict 0건
    V1  정적 — 버튼 5개 ID 1개씩 · 클릭 핸들러 매핑 유지 · innerHTML 복원 · aria-label/title 원문 · 9열 그리드 · safe-area
    V2  390×844 전/후 — 바 높이(183.1 → 117px) · 2행 · 5개 버튼 모두 보임·터치 44px 이상 · 겹침 0 · 가로 넘침 0
    V3  360×800 — 동일 기준(2행 · 넘침 0 · 라벨 잘림 0)
    V4  320×640 — ≤350px 미디어 쿼리에서도 2행 · 넘침 0 · 터치 44px 이상
    V5  1440×900 — 데스크톱 시트(560px)에서 원래 라벨(📤 이미지+문자 보내기 · 💬 문자만 보내기) · 2행
    V6  실제 클릭 5개 — 🔍 미리보기 · 📤 이미지+문자(만드는 중… → innerHTML 복원) · 💬 문자만(문구 복사 토스트) ·
        ☁️ 저장(문서 저장 + 라벨 복원) · 📅 일정 추가(저장 호출 + 라벨 복원)
    V7  모달 스크롤 하단 — 맨 아래까지 스크롤하면 마지막 블록 ‘저장한 문서’ 하단이 바에 가리지 않음(간격 = 본문 padding-bottom 24px)
        · 본문 보이는 높이 +66px
    V8  safe-area 시뮬 — padding-bottom 에 34px 더해도 2행 유지 · 넘침 0 · 바 높이 = 117 + 34
· 산출물: before-390.png · after-390.png · after-360.png · after-1440.png (+ *-bottom.png) · verify-result.json
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

_SYS = "/workspace/.libs/usr/lib/x86_64-linux-gnu"
if pathlib.Path(_SYS).is_dir():
    os.environ["LD_LIBRARY_PATH"] = _SYS + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
ADMIN = (ROOT / "admin.html").read_text(encoding="utf-8")
BASE = subprocess.run(["git", "-C", str(ROOT), "show", "origin/main:admin.html"],
                      capture_output=True, text=True, check=True).stdout

MARK = "})();\n</script>"
assert ADMIN.count(MARK) == 1 and BASE.count(MARK) == 1, "export 삽입 지점 불일치"

COMMON = ("qiOpen, qiSmsBody, qiTotals, qiDoc, qiCanvas, qiBlank, qiFromQuote, qiGuideText, qiContractMessage, "
          "contractData, customerData, bookingConfirmMessage, simpleQuoteMessage, qiApplyType, qiApplySaved, "
          "qdocStore, qdocPut, qdocPersist, qiNotesDefault, contractImage, getQI: function(){ return QI; }")
EXTRA = ", qiAirconMode, qiAirconAmt, qiAirconFromText"


def patched(src):
    extra = EXTRA if "qiAirconMode" in src else ""
    return src.replace(MARK, "\nwindow.__T = {" + COMMON + extra + "};\n" + MARK)


PATCHED = patched(ADMIN)
PATCHED_BASE = patched(BASE)

QREL = "22222222-2222-2222-2222-222222222222"
QUOTES = [
    {"id": QREL, "brand": "드림디자인", "customer_name": "고객A", "customer_phone": "01000000000",
     "to_region": "서울 성동구 ○○길 15", "to_floor": "2층", "to_elevator": "있음",
     "from_region": "경기 부천시 ○○로 100", "from_floor": "3층", "from_elevator": "있음",
     "width_mm": 2330, "depth_mm": 1810, "height_mm": 2100, "booth_type": "싱글",
     "memo": "[구분] 이전설치", "status": "contacted",
     "created_at": "2026-12-20T01:00:00+00:00", "desired_date": None, "date_flexible": True},
]
PIPE = {
    QREL: {"stage": "deposit", "installDate": "2026-12-30", "installTime": "09:00",
           "amtBase": "supply", "supply": 800000, "pay": "세금계산서"},
}

RPC_CALLS = []


def rpc_body(name):
    if name == "relocation_admin":
        return {"ok": True, "quotes": QUOTES}
    if name == "relocation_submit":
        return {"ok": True, "id": "dddd4444-5555-6666-7777-888899990000"}
    if name == "market_admin":
        return {"ok": True, "listings": [], "inquiries": []}
    if name == "price_admin":
        return {"ok": True, "items": []}
    return {"ok": True}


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
            return self._send(PATCHED)
        if p == "/admin-base.html":
            return self._send(PATCHED_BASE)
        return super().do_GET()


MEASURE_JS = r"""
() => {
  const R = (el) => { const b = el.getBoundingClientRect(); return { x: Math.round(b.x*10)/10, y: Math.round(b.y*10)/10, w: Math.round(b.width*10)/10, h: Math.round(b.height*10)/10, bottom: Math.round(b.bottom*10)/10 }; };
  const modal = document.getElementById('qi-modal');
  const body = document.getElementById('qi-body');
  const foot = modal.querySelector('.qi-foot');
  const btns = Array.from(foot.querySelectorAll('button')).map(b => {
    const cs = getComputedStyle(b);
    const r = R(b);
    const vis = (el) => { const s = getComputedStyle(el); return s.display !== 'none' && s.visibility !== 'hidden'; };
    const shortEl = b.querySelector('.qi-txt-short'), fullEl = b.querySelector('.qi-txt-full');
    return { id: b.id, cls: b.className, rect: r,
             text: (b.innerText || '').trim(), textContent: b.textContent.trim(),
             aria: b.getAttribute('aria-label'), title: b.getAttribute('title'),
             shortVisible: shortEl ? (vis(shortEl) && shortEl.innerText.trim()) : null,
             fullVisible: fullEl ? (vis(fullEl) && fullEl.innerText.trim()) : null,
             fs: cs.fontSize, minH: cs.minHeight,
             ovx: b.scrollWidth > b.clientWidth + 1, sw: b.scrollWidth, cw: b.clientWidth,
             vis: vis(b) && r.w > 0 && r.h > 0 };
  });
  const rows = [];
  btns.forEach(b => { let row = rows.find(r => Math.abs(r.y - b.rect.y) < 4); if (!row) { row = { y: b.rect.y, h: b.rect.h, ids: [] }; rows.push(row); } row.ids.push(b.id); });
  rows.sort((a, b) => a.y - b.y);
  // 겹침 검사 — 같은 줄 버튼끼리 x 범위, 다른 줄 버튼끼리 y 범위가 겹치지 않아야 한다
  let overlap = 0;
  for (let i = 0; i < btns.length; i++) for (let j = i + 1; j < btns.length; j++) {
    const a = btns[i].rect, b = btns[j].rect;
    const ix = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
    const iy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
    if (ix > 0.5 && iy > 0.5) overlap += 1;
  }
  const bodyCS = getComputedStyle(body);
  const visKids = Array.from(body.children).filter(el => el.getBoundingClientRect().height > 0);
  const lastChild = visKids[visKids.length - 1] || null;
  const beforeScroll = { scrollH: body.scrollHeight, clientH: body.clientHeight };
  body.scrollTop = body.scrollHeight;
  const lastR = lastChild ? lastChild.getBoundingClientRect() : null;
  const bodyR = body.getBoundingClientRect();
  const footR = foot.getBoundingClientRect();
  const gapToContent = lastR ? Math.round((bodyR.bottom - lastR.bottom) * 10) / 10 : null;
  body.scrollTop = 0;
  return {
    vw: window.innerWidth, vh: window.innerHeight,
    foot: R(foot), body: R(body), sheet: R(modal.querySelector('.qi-sheet')),
    footGap: getComputedStyle(foot).rowGap, footPadT: getComputedStyle(foot).paddingTop, footPadB: getComputedStyle(foot).paddingBottom,
    btns, rows, rowCount: rows.length, overlap,
    footOverflowX: foot.scrollWidth > foot.clientWidth + 1,
    docOverflowX: document.documentElement.scrollWidth > window.innerWidth + 1,
    bodyOverflowX: body.scrollWidth > body.clientWidth + 1,
    bodyPadB: bodyCS.paddingBottom, gapToContent,
    bodyClientH: beforeScroll.clientH, bodyScrollH: beforeScroll.scrollH,
    bodyBottom: Math.round(bodyR.bottom * 10) / 10, footTop: Math.round(footR.top * 10) / 10,
    lastCls: lastChild ? String(lastChild.className) : null,
    lastText: lastChild ? (lastChild.textContent || '').trim().slice(0, 24) : null,
    lastBottom: lastR ? Math.round(lastR.bottom * 10) / 10 : null,
  };
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/workspace/shots/admin-footer-slim-20261229")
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
            fails.append(label)
            print("  FAIL  " + label + ((" — " + str(extra)[:500]) if extra else ""))

    # ---------- V0 copy-guard --strict ----------
    print("\n== V0. copy-guard --strict ==")
    cg = subprocess.run([sys.executable, str(ROOT / "scripts" / "check-copy-guard.py"), "--strict"],
                        capture_output=True, text=True, cwd=str(ROOT))
    check(cg.returncode == 0, "V0 copy-guard --strict — 검출 0건 (exit 0)", (cg.stdout or "")[-400:])

    # ---------- V1 정적 ----------
    print("\n== V1. 정적 — 버튼 5개 · 핸들러 · aria-label/title · 9열 그리드 ==")
    for bid in ("qi-share", "qi-sms", "qi-savedoc", "qi-addsched", "qi-zoom"):
        check(ADMIN.count('id="%s"' % bid) == 1, "V1-1 버튼 ID `%s` 정확히 1개" % bid, ADMIN.count('id="%s"' % bid))
    foot_start = ADMIN.find('<div class="qi-foot">')
    foot_html = ADMIN[foot_start:ADMIN.find("</div>", foot_start)]
    order = [bid for bid in ("qi-share", "qi-sms", "qi-savedoc", "qi-addsched", "qi-zoom") if ('id="%s"' % bid) in foot_html]
    check(order == ["qi-share", "qi-sms", "qi-savedoc", "qi-addsched", "qi-zoom"], "V1-2 qi-foot 안 5개 버튼 순서 보존(삭제 0 · 숨김 0)", order)
    check("display:none" not in foot_html and " hidden" not in foot_html and "visibility:hidden" not in foot_html,
          "V1-3 qi-foot 버튼에 숨김(display:none/hidden) 0")
    check('[["qi-share", qiShareModalClick], ["qi-sms", qiSmsOnlyClick], ["qi-zoom", qiZoom], ["qi-savedoc", qiSaveDoc], ["qi-addsched", qiAddSched]]' in ADMIN,
          "V1-4 버튼 5개 클릭 핸들러 매핑 그대로 (qiShareModalClick · qiSmsOnlyClick · qiZoom · qiSaveDoc · qiAddSched)")
    check('aria-label="이미지+문자 보내기"' in foot_html and 'title="이미지+문자 보내기"' in foot_html,
          "V1-5 📤 버튼 aria-label·title = 이미지+문자 보내기")
    check('aria-label="문자만 보내기 (문구 복사 · 문자 앱 열기)"' in foot_html
          and 'title="문자만 보내기 (문구 복사 · 문자 앱 열기)"' in foot_html,
          "V1-6 💬 버튼 aria-label·title = 원문 ‘문자만 보내기 (문구 복사 · 문자 앱 열기)’")
    _i = ADMIN.find("function qiShareModalClick(){")
    _j = ADMIN.find("\nfunction ", _i + 10)
    _share_fn = ADMIN[_i:_j]
    check("var oldHtml = btn.innerHTML;" in _share_fn and _share_fn.count("btn.innerHTML = oldHtml;") == 2 and "oldTxt" not in _share_fn,
          "V1-7 📤 ‘만드는 중…’ 뒤 라벨을 innerHTML 로 복원(두 span 유지)")
    foot_css = [ln for ln in ADMIN.splitlines() if ln.strip().startswith(".qi-foot{display:grid")]
    check(len(foot_css) == 1 and "repeat(9,minmax(0,1fr))" in foot_css[0] and "env(safe-area-inset-bottom)" in foot_css[0],
          "V1-8 .qi-foot — 9열 그리드(1.25:1 · 3:3:3) + safe-area-inset-bottom 유지", foot_css[:1])

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    base = "http://127.0.0.1:%d" % srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def rpc(route, request):
        if request.method == "OPTIONS":
            return route.fulfill(status=204, headers={"access-control-allow-origin": "*"}, body="")
        name = request.url.rsplit("/rpc/", 1)[-1].split("?")[0]
        tag = name
        if request.method == "POST":
            try:
                body = json.loads(request.post_data or "{}")
                if isinstance(body, dict) and body.get("p_action"):
                    tag = name + ":" + str(body.get("p_action"))
            except Exception:
                pass
        RPC_CALLS.append(tag)
        hdr = {"access-control-allow-origin": "*", "content-type": "application/json"}
        return route.fulfill(status=200, headers=hdr, body=json.dumps(rpc_body(name)))

    def seed_js():
        return ("localStorage.setItem('beo_relocation_admin_key','test-key');"
                "localStorage.setItem('beo-pipeline-v1', %s);"
                "localStorage.setItem('beo_quote_docs_v1', '{}');"
                "localStorage.setItem('beo_ext_sched','[]');"
                % json.dumps(json.dumps(PIPE)))

    measures = {}
    errs = []
    with sync_playwright() as p:
        br = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])

        def open_modal(ctx, which):
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errs.append(which + ":" + str(e)))
            pg.add_init_script(seed_js())
            pg.goto(base + ("/admin-base.html" if which == "base" else "/admin.html"))
            pg.wait_for_timeout(900)
            pg.evaluate("() => document.fonts.ready.then(() => true)")
            pg.wait_for_timeout(200)
            pg.evaluate("(id) => window.__T.qiOpen(id)", QREL)
            pg.wait_for_timeout(600)
            return pg

        # ================= 390 × 844 =================
        print("\n== V2. 390×844 전/후 ==")
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.route("**/rest/v1/rpc/**", rpc)
        pgb = open_modal(ctx, "base")
        mb = pgb.evaluate(MEASURE_JS)
        pgb.locator("#qi-modal").screenshot(path=shot("before-390.png"))
        pgb.evaluate("() => { const b = document.getElementById('qi-body'); b.scrollTop = b.scrollHeight; }")
        pgb.wait_for_timeout(200)
        pgb.locator("#qi-modal").screenshot(path=shot("before-390-bottom.png"))
        pgb.close()

        pg = open_modal(ctx, "new")
        m390 = pg.evaluate(MEASURE_JS)
        measures["after-390"] = m390
        pg.locator("#qi-modal").screenshot(path=shot("after-390.png"))
        pg.evaluate("() => { const b = document.getElementById('qi-body'); b.scrollTop = b.scrollHeight; }")
        pg.wait_for_timeout(200)
        pg.locator("#qi-modal").screenshot(path=shot("after-390-bottom.png"))
        pg.evaluate("() => { const b = document.getElementById('qi-body'); b.scrollTop = 0; }")

        hb, ha = mb["foot"]["h"], m390["foot"]["h"]
        pct = round((hb - ha) / hb * 100, 1)
        print("   바 높이 before=%.1fpx → after=%.1fpx (−%.1f%%) · 본문 보이는 높이 %d → %d (+%dpx)"
              % (hb, ha, pct, mb["bodyClientH"], m390["bodyClientH"], m390["bodyClientH"] - mb["bodyClientH"]))
        check(mb["rowCount"] == 3 and m390["rowCount"] == 2, "V2-1 행 수 3줄 → 2줄", (mb["rowCount"], m390["rowCount"]))
        check(115 <= ha <= 125, "V2-2 하단 바 높이 115~125px 목표 안 (%.1fpx)" % ha, ha)
        check(pct >= 35, "V2-3 전/후 높이 절감 %.1f%% (≥35%% · brief 210 기준으로는 %.1f%%)" % (pct, (210 - ha) / 210 * 100))
        check([r["ids"] for r in m390["rows"]] == [["qi-share", "qi-sms"], ["qi-savedoc", "qi-addsched", "qi-zoom"]],
              "V2-4 1행 📤 이미지+문자 + 💬 문자만 / 2행 ☁️ 저장 · 📅 일정 추가 · 🔍 미리보기", [r["ids"] for r in m390["rows"]])
        bs = {b["id"]: b for b in m390["btns"]}
        check(len(m390["btns"]) == 5 and all(b["vis"] for b in m390["btns"]), "V2-5 버튼 5개 모두 보임(삭제·숨김 0)")
        check(all(b["rect"]["h"] >= 44 for b in m390["btns"]), "V2-6 버튼 최소 터치 높이 ≥44px", {k: b["rect"]["h"] for k, b in bs.items()})
        check(all(not b["ovx"] for b in m390["btns"]) and not m390["footOverflowX"] and not m390["docOverflowX"] and not m390["bodyOverflowX"],
              "V2-7 버튼·바·본문 가로 넘침 0", [b["id"] for b in m390["btns"] if b["ovx"]] + [m390["footOverflowX"], m390["docOverflowX"]])
        check(m390["overlap"] == 0, "V2-8 버튼 겹침 0")
        ratio = bs["qi-share"]["rect"]["w"] / bs["qi-sms"]["rect"]["w"]
        check(abs(ratio - 1.25) < 0.05, "V2-9 1행 좌우 비율 1.25 : 1 (실측 %.2f)" % ratio, ratio)
        check(bs["qi-share"]["shortVisible"] == "📤 이미지+문자" and bs["qi-sms"]["shortVisible"] == "💬 문자만"
              and bs["qi-share"]["fullVisible"] is False and bs["qi-sms"]["fullVisible"] is False,
              "V2-10 모바일 라벨 = 📤 이미지+문자 · 💬 문자만 (긴 라벨 숨김)",
              (bs["qi-share"]["shortVisible"], bs["qi-sms"]["shortVisible"], bs["qi-share"]["fullVisible"], bs["qi-sms"]["fullVisible"]))
        check(bs["qi-share"]["aria"] == "이미지+문자 보내기" and bs["qi-sms"]["aria"] == "문자만 보내기 (문구 복사 · 문자 앱 열기)"
              and bs["qi-sms"]["title"] == "문자만 보내기 (문구 복사 · 문자 앱 열기)",
              "V2-11 aria-label·title 에 원문 보존", (bs["qi-share"]["aria"], bs["qi-sms"]["aria"], bs["qi-sms"]["title"]))
        check(bs["qi-savedoc"]["text"] == "☁️ 저장" and bs["qi-addsched"]["text"] == "📅 일정 추가" and bs["qi-zoom"]["text"] == "🔍 미리보기",
              "V2-12 2행 라벨 그대로", [bs["qi-savedoc"]["text"], bs["qi-addsched"]["text"], bs["qi-zoom"]["text"]])

        # ================= V7 모달 스크롤 하단 =================
        print("\n== V7. 모달 스크롤 하단 가림 0 ==")
        check(m390["footTop"] == m390["bodyBottom"] or abs(m390["footTop"] - m390["bodyBottom"]) <= 1,
              "V7-1 바 상단 = 본문 스크롤 영역 하단(겹침 없음 · 그리드 3행 구조)", (m390["bodyBottom"], m390["footTop"]))
        check(abs(m390["gapToContent"] - float(str(m390["bodyPadB"]).replace("px", ""))) <= 1.5,
              "V7-2 맨 아래 스크롤 시 마지막 블록 ‘저장한 문서’ 하단 = 바 위 24px(본문 padding-bottom) — 가림 0",
              (m390["gapToContent"], m390["bodyPadB"], m390["lastText"]))
        check("qi-saved" in (m390["lastCls"] or ""), "V7-3 마지막 블록이 ‘저장한 문서’", m390["lastCls"])
        check(m390["bodyClientH"] - mb["bodyClientH"] >= 60,
              "V7-4 본문 보이는 높이 %d → %d (+%dpx)" % (mb["bodyClientH"], m390["bodyClientH"], m390["bodyClientH"] - mb["bodyClientH"]))

        # ================= V8 safe-area 시뮬 =================
        print("\n== V8. safe-area 34px 시뮬 ==")
        pg.evaluate("() => { const s = document.createElement('style'); s.id='sa-sim'; s.textContent = '.qi-foot{padding-bottom:calc(10px + 34px) !important}'; document.head.appendChild(s); }")
        pg.wait_for_timeout(150)
        msa = pg.evaluate(MEASURE_JS)
        check(abs(msa["foot"]["h"] - (ha + 34)) <= 1.5 and msa["rowCount"] == 2 and not msa["footOverflowX"],
              "V8-1 safe-area 34px 추가 시 바 %.1fpx(=%.1f+34) · 2행 유지 · 넘침 0" % (msa["foot"]["h"], ha), msa["foot"]["h"])
        pg.evaluate("() => { const s = document.getElementById('sa-sim'); if (s) s.remove(); }")

        # ================= V6 실제 클릭 5개 (새 페이지 — 워밍 타이머 전에 📤 클릭해 ‘만드는 중…’ 경로 확인) =================
        print("\n== V6. 실제 클릭 — 5개 버튼 기능 보존 ==")
        pg6 = ctx.new_page()
        pg6.on("pageerror", lambda e: errs.append("clicks:" + str(e)))
        pg6.add_init_script(seed_js())
        pg6.goto(base + "/admin.html")
        pg6.wait_for_timeout(900)
        pg6.evaluate("() => document.fonts.ready.then(() => true)")
        pg6.wait_for_timeout(200)
        pg6.evaluate(r"""(id) => {
          window.__T.qiOpen(id);
          const b = document.getElementById('qi-share');
          window.__shareStates = [];
          const obs = new MutationObserver(() => window.__shareStates.push(b.textContent.trim() + "|" + b.disabled));
          obs.observe(b, { childList: true, subtree: true, characterData: true });
          window.__shareObs = obs;
        }""", QREL)

        # ① 📤 이미지+문자 — ‘만드는 중…’ → innerHTML 복원(두 span 유지)
        pg6.click("#qi-share")
        pg6.wait_for_timeout(150)
        mid = pg6.evaluate("() => { const b = document.getElementById('qi-share'); return { txt: b.textContent.trim(), disabled: b.disabled, states: (window.__shareStates||[]).slice(0,4) }; }")
        pg6.wait_for_timeout(2500)
        fin = pg6.evaluate("""() => { const b = document.getElementById('qi-share');
          const sh = b.querySelector('.qi-txt-short'), fu = b.querySelector('.qi-txt-full');
          window.__shareObs && window.__shareObs.disconnect();
          return { txt: (b.innerText||'').trim(), hasShort: !!sh, hasFull: !!fu, shortVis: sh ? getComputedStyle(sh).display !== 'none' : false,
                   disabled: b.disabled, states: (window.__shareStates||[]).slice(-8) }; }""")
        check("만드는 중…|true" in mid["states"], "V6-1 📤 클릭 → ‘만드는 중…’ 표시(버튼 잠금) → 완료 후 복원", mid["states"])
        check(fin["hasShort"] and fin["hasFull"] and fin["shortVis"] and fin["txt"] == "📤 이미지+문자" and not fin["disabled"],
              "V6-2 📤 완료 후 라벨 innerHTML 복원 — span 2개 유지 · ‘📤 이미지+문자’ 다시 보임", fin)

        # ② 🔍 미리보기 → 미리보기 창
        pg6.click("#qi-zoom")
        pg6.wait_for_timeout(900)
        prev = pg6.evaluate("() => { const m = document.getElementById('ct-modal'); const img = document.getElementById('ct-img'); return { open: m && !m.hidden, src: (img && img.src || '').slice(0, 30) }; }")
        check(prev["open"] and prev["src"].startswith("data:image/png"), "V6-3 🔍 미리보기 클릭 → 문서 미리보기 창 열림(이미지 data URL)", prev)
        pg6.evaluate("() => { const b = document.getElementById('ct-close'); if (b) b.click(); }")
        pg6.wait_for_timeout(200)

        # ③ 💬 문자만 — 문구 복사 토스트(문자 앱 열기는 2.5초 뒤라 그 전에 확인)
        pg6.click("#qi-sms")
        pg6.wait_for_timeout(350)
        toast_sms = pg6.locator("#toast").inner_text().strip()
        check("문자 문구를 복사" in toast_sms or "문자" in toast_sms, "V6-4 💬 문자만 클릭 → 문구 복사 토스트", toast_sms)
        pg6.wait_for_timeout(2800)

        # ④ ☁️ 저장
        pg6.evaluate("() => { try { localStorage.setItem('beo_quote_docs_v1','{}'); } catch(e){} }")
        pg6.click("#qi-savedoc")
        pg6.wait_for_timeout(1200)
        sv = pg6.evaluate("""() => { const b = document.getElementById('qi-savedoc'); const d = JSON.parse(localStorage.getItem('beo_quote_docs_v1')||'{}');
          return { keys: Object.keys(d), txt: b.textContent.trim(), disabled: b.disabled }; }""")
        check(any(k.startswith("q:") for k in sv["keys"]) and sv["txt"] == "☁️ 저장" and not sv["disabled"],
              "V6-5 ☁️ 저장 클릭 → 문서 저장(beo_quote_docs_v1 q:<id>) · 라벨 ‘☁️ 저장’ 복원", sv)

        # ⑤ 📅 일정 추가
        n0 = len(RPC_CALLS)
        pg6.click("#qi-addsched")
        pg6.wait_for_timeout(1500)
        ad = pg6.evaluate("() => { const b = document.getElementById('qi-addsched'); return { txt: b.textContent.trim(), disabled: b.disabled }; }")
        check(ad["txt"] == "📅 일정 추가" and not ad["disabled"] and any("relocation_submit" in c for c in RPC_CALLS[n0:]),
              "V6-6 📅 일정 추가 클릭 → relocation_submit 호출 · 라벨 ‘📅 일정 추가’ 복원", (ad, RPC_CALLS[n0:]))
        check(not errs, "V6-7 390 페이지 오류 0건", errs)
        pg6.close()
        pg.close()
        ctx.close()

        # ================= 360 × 800 =================
        print("\n== V3. 360×800 ==")
        ctx3 = br.new_context(viewport={"width": 360, "height": 800}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx3.route("**/rest/v1/rpc/**", rpc)
        pg3 = open_modal(ctx3, "new")
        m360 = pg3.evaluate(MEASURE_JS)
        measures["after-360"] = m360
        pg3.locator("#qi-modal").screenshot(path=shot("after-360.png"))
        pg3.evaluate("() => { const b = document.getElementById('qi-body'); b.scrollTop = b.scrollHeight; }")
        pg3.wait_for_timeout(200)
        pg3.locator("#qi-modal").screenshot(path=shot("after-360-bottom.png"))
        b3 = {b["id"]: b for b in m360["btns"]}
        check(m360["rowCount"] == 2 and 115 <= m360["foot"]["h"] <= 125, "V3-1 2행 · 바 높이 %.1fpx" % m360["foot"]["h"], m360["foot"]["h"])
        check(all(b["rect"]["h"] >= 44 and b["vis"] and not b["ovx"] for b in m360["btns"]) and not m360["footOverflowX"] and not m360["docOverflowX"] and m360["overlap"] == 0,
              "V3-2 5개 버튼 보임 · 터치 ≥44px · 잘림/넘침/겹침 0", {k: (b["rect"]["h"], b["ovx"]) for k, b in b3.items()})
        check(b3["qi-share"]["shortVisible"] == "📤 이미지+문자" and b3["qi-sms"]["shortVisible"] == "💬 문자만",
              "V3-3 360px 라벨 = 📤 이미지+문자 · 💬 문자만")
        check(abs(m360["gapToContent"] - 24) <= 1.5 and "qi-saved" in (m360["lastCls"] or ""),
              "V3-4 맨 아래 ‘저장한 문서’ 가림 0 (바 위 24px)", (m360["gapToContent"], m360["lastText"]))
        pg3.close()
        ctx3.close()

        # ================= 320 × 640 (≤350px 미디어 쿼리) =================
        print("\n== V4. 320×640 ==")
        ctx4 = br.new_context(viewport={"width": 320, "height": 640}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx4.route("**/rest/v1/rpc/**", rpc)
        pg4 = open_modal(ctx4, "new")
        m320 = pg4.evaluate(MEASURE_JS)
        measures["after-320"] = m320
        pg4.locator("#qi-modal").screenshot(path=shot("after-320.png"))
        check(m320["rowCount"] == 2 and all(b["rect"]["h"] >= 44 and not b["ovx"] and b["vis"] for b in m320["btns"]),
              "V4-1 320px 2행 · 터치 ≥44px · 버튼 잘림 0", {b["id"]: (b["rect"]["h"], b["ovx"], b["sw"], b["cw"]) for b in m320["btns"]})
        check(not m320["footOverflowX"] and not m320["docOverflowX"] and m320["overlap"] == 0, "V4-2 320px 넘침/겹침 0")
        pg4.close()
        ctx4.close()

        # ================= 1440 × 900 =================
        print("\n== V5. 1440×900 데스크톱 ==")
        ctx5 = br.new_context(viewport={"width": 1440, "height": 900})
        ctx5.route("**/rest/v1/rpc/**", rpc)
        pg5 = open_modal(ctx5, "new")
        m1440 = pg5.evaluate(MEASURE_JS)
        measures["after-1440"] = m1440
        pg5.locator("#qi-modal").screenshot(path=shot("after-1440.png"))
        b5 = {b["id"]: b for b in m1440["btns"]}
        check(m1440["rowCount"] == 2 and 115 <= m1440["foot"]["h"] <= 125, "V5-1 1440px 2행 · 바 높이 %.1fpx" % m1440["foot"]["h"], m1440["foot"]["h"])
        check(b5["qi-share"]["fullVisible"] == "📤 이미지+문자 보내기" and b5["qi-sms"]["fullVisible"] == "💬 문자만 보내기"
              and b5["qi-share"]["shortVisible"] is False and b5["qi-sms"]["shortVisible"] is False,
              "V5-2 데스크톱 원래 라벨 = 📤 이미지+문자 보내기 · 💬 문자만 보내기",
              (b5["qi-share"]["fullVisible"], b5["qi-sms"]["fullVisible"], b5["qi-share"]["shortVisible"]))
        check(all(b["rect"]["h"] >= 44 and not b["ovx"] and b["vis"] for b in m1440["btns"]) and not m1440["footOverflowX"] and m1440["overlap"] == 0,
              "V5-3 1440px 터치 ≥44px · 잘림/넘침/겹침 0")
        pg5.close()
        ctx5.close()

        check(not errs, "V9 전체 pageerror 0건", errs[:3])
        br.close()
    srv.shutdown()

    summary = {"pass": ok, "fail": len(fails), "fails": fails,
               "height": {"before390": mb["foot"]["h"], "after390": measures["after-390"]["foot"]["h"],
                          "before390_incl_safe": round(mb["foot"]["h"] + 34, 1), "after390_incl_safe": round(measures["after-390"]["foot"]["h"] + 34, 1)},
               "foot_px": {k: v["foot"]["h"] for k, v in measures.items()},
               "body_client_h": {"before390": mb["bodyClientH"], "after390": measures["after-390"]["bodyClientH"]},
               "out": str(out)}
    (out / "verify-result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n== 결과: PASS %d · FAIL %d ==" % (ok, len(fails)))
    print("높이:", json.dumps(summary["foot_px"], ensure_ascii=False), "· 본문 보이는 높이:", summary["body_client_h"])
    print("산출물:", out)
    if fails:
        print("실패:", fails)
        sys.exit(1)


if __name__ == "__main__":
    main()

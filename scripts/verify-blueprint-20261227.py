#!/usr/bin/env python3
"""도면 제작(blueprint) 2026-12-27 수정 검증 — A-102 천장 분할 · 상담 고객 신규만 필터 · 상단 저장 버튼 · 문 폭 600/700/800

실행:
    python3 scripts/verify-blueprint-20261227.py
    python3 scripts/verify-blueprint-20261227.py --shots /workspace/qa-bp-1227/verify

검증 항목
  A) A-102 천장 마블폼 — 2,400 이하 한 판(975+325 세로 분할선 0개) · 2,400 초과만 50:50 대칭 분할
       · 1,300×2,000 → 600×1300 · 155×1300 (대표 스크린샷 규격)
       · 1,500×1,800 → 600×1500 · 570×1500
       · 2,400×3,000 → 자동 2,400 이하 한 판 / ctd=long 3,000 → 1,500 + 1,500
  B) #bpSync 상담 고객 — 기본 '신규만'(브랜드 [신규부스]) · '전체' 전환 · 390/820/1440 가로 넘침 0
  C) 상단 고정 바 💾 저장 — 관리자 기본 모드만 표시 · ?client=1/?embed=1 비노출
       · 고객 미선택 클릭 → 안내 · 고객 불러온 뒤 클릭 → [BP] 임시 저장(draft) · '저장됨 (HH:MM)' 표시
  D) 문 폭 — 입력·표시 600/700/800 · 시공 개구부 +2 (602/702/802) · ?dw=702·602 하위 호환 · [BP] dw=602 하위 호환

운영 DB 쓰기 없음 — Playwright fetch 스텁(메모리 mock)만 사용.
"""
import argparse, json, os, socket, sys, threading, functools
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sys.exit("playwright 가 필요합니다:  pip install playwright && playwright install chromium")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAILS = []


def check(cond, msg, detail=""):
    print(("  OK  " if cond else "  FAIL") + " " + msg + (("  [" + str(detail)[:160] + "]") if detail and not cond else ""))
    if not cond:
        FAILS.append(msg)


def mk_quotes():
    qs = []
    for i in range(200):
        qs.append({"id": "r%d" % i, "customer_name": "이전고객%d" % i, "customer_phone": "", "booth_type": "싱글",
                   "brand": "소리마루", "width_mm": 1500, "depth_mm": 1800, "height_mm": 2280,
                   "from_region": "송파구", "to_region": "파주시", "status": "new",
                   "created_at": "2026-12-%02dT01:00:00+00:00" % (1 + i % 26),
                   "memo": "[규격] 1500 × 1800\n이전설치"})
    for i in range(5):
        qs.append({"id": "n%d" % i, "customer_name": "신규고객%d" % i, "customer_phone": "", "booth_type": "싱글",
                   "brand": "[신규부스] 싱글", "width_mm": 1300, "depth_mm": 2000, "height_mm": 1800,
                   "from_region": "", "to_region": "파주시", "status": "new",
                   "created_at": "2026-12-27T0%d:00:00+00:00" % (i + 1),
                   "memo": "[규격] 1300 × 2000\n문 폭 600\n[문] 정면 · 우경첩"})
    # 예전 [BP] 저장값(내경 602 · 구형 키) — 하위 호환 확인용
    bp_old = {"v": 1, "w": 1200, "d": 2200, "h": 1900, "dw": 602, "dh": 1650, "ds": "front", "da": "center",
              "hg": "right", "gr": "single", "st": "final", "at": "2026-12-26T10:00:00+09:00", "by": "blueprint"}
    qs.append({"id": "b1", "customer_name": "구형BP고객", "customer_phone": "", "booth_type": "싱글",
               "brand": "[신규부스] 싱글", "width_mm": 1200, "depth_mm": 2200, "height_mm": 1900,
               "from_region": "", "to_region": "", "status": "new", "created_at": "2026-12-26T01:00:00+00:00",
               "memo": "[규격] 1200 × 2200\n문 폭 600\n[BP:" + json.dumps(bp_old, ensure_ascii=False, separators=(",", ":")) + "]"})
    return qs


STUB = """
(function(){
  try { localStorage.setItem('beo_relocation_admin_key', 'localtest'); } catch(e){}
  window.__mockQuotes = __MOCK__;
  window.__rpcCalls = [];
  window.fetch = function(url, opt){
    var body = null; try { body = JSON.parse((opt && opt.body) || '{}'); } catch(e){}
    if (String(url).indexOf('/rest/v1/rpc/relocation_admin') >= 0) {
      window.__rpcCalls.push({action: body.p_action || 'list', payload: body.p_payload || null});
      if ((body.p_action || 'list') === 'list') {
        return Promise.resolve({ ok:true, status:200, text:function(){ return Promise.resolve(JSON.stringify({ok:true, quotes: window.__mockQuotes})); } });
      }
      if (body.p_action === 'update') {
        var pl = body.p_payload || {}, rec = window.__mockQuotes.filter(function(q){return String(q.id)===String(pl.id);})[0];
        if (rec) Object.assign(rec, pl);
        return Promise.resolve({ ok:true, status:200, text:function(){ return Promise.resolve(JSON.stringify({ok:true, id: pl.id})); } });
      }
    }
    return Promise.resolve({ ok:true, status:200, text:function(){ return Promise.resolve('[]'); } });
  };
})();
"""

A102_JS = r"""
() => {
  const m = window.__bp;
  const svg = document.querySelector('.sheet-wrap[data-sheet="flr"] svg');
  const texts = svg ? [...svg.querySelectorAll('text')].map(t => (t.textContent||'').trim()) : [];
  /* 천장 그림 영역(왼쪽 절반 · y 480~870) 안의 선만 — 제목 밑줄·수량표 선은 제외 */
  const inCeil = l => {
    const x1=+l.getAttribute('x1'), x2=+l.getAttribute('x2'), y1=+l.getAttribute('y1'), y2=+l.getAttribute('y2');
    return Math.min(x1,x2) >= 20 && Math.max(x1,x2) <= 402 && Math.min(y1,y2) >= 480 && Math.max(y1,y2) <= 872;
  };
  const allLines = svg ? [...svg.querySelectorAll('line')].filter(inCeil) : [];
  /* SHEAM(#9A7B4F) = 예전 975 장 이음(가는 갈색) · INK 1.4+ = 판 이음(2,400 초과 50:50 굵은 먹선) */
  const sheam = allLines.filter(l => (l.getAttribute('stroke')||'').toLowerCase() === '#9a7b4f')
    .map(l => ({sw:l.getAttribute('stroke-width'), x1:+l.getAttribute('x1'), y1:+l.getAttribute('y1'), x2:+l.getAttribute('x2'), y2:+l.getAttribute('y2')}));
  const inkSeams = allLines.filter(l => {
    const st=(l.getAttribute('stroke')||'').toLowerCase(), sw=parseFloat(l.getAttribute('stroke-width')||'0');
    const dx=Math.abs(+l.getAttribute('x2')-+l.getAttribute('x1')), dy=Math.abs(+l.getAttribute('y2')-+l.getAttribute('y1'));
    return st === '#14171a' && sw >= 1.4 && (dx > 20 || dy > 20) && (dx < 1 || dy < 1);
  }).map(l => ({sw:l.getAttribute('stroke-width'), x1:+l.getAttribute('x1'), y1:+l.getAttribute('y1'), x2:+l.getAttribute('x2'), y2:+l.getAttribute('y2')}));
  const seams = sheam;
  return {W:m.W, D:m.D, cLen:m.ceil.len, span:m.ceil.span, axis:m.ceil.axis,
          lens:m.ceil.panelLens, sheets:m.ceil.sheets,
          pieces:m.ceil.pieces.map(p=>({w:p.w, l:p.l, lens:p.lens, sheets:p.sheets})),
          cells:(window.__bpPanelCells||[]).map(c=>c.lbl),
          rows:(window.__bpTableRows||[]).map(r=>(r.cells||[]).map(String)),
          texts, seams, sheam, inkSeams};
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=None)
    args = ap.parse_args()
    if args.shots:
        os.makedirs(args.shots, exist_ok=True)

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    BASE = "http://127.0.0.1:%d/" % port
    STUB_JS = STUB.replace("__MOCK__", json.dumps(mk_quotes(), ensure_ascii=False))

    def shot(page, name):
        if args.shots:
            page.screenshot(path=os.path.join(args.shots, name))

    with sync_playwright() as pw:
        br = pw.chromium.launch()

        def new_ctx(w, h, dsf=1):
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=dsf)
            ctx.add_init_script(STUB_JS)
            return ctx

        # ================= A) A-102 천장 분할 =================
        print("\n== A) A-102 천장 마블폼 길이 분할 ==")
        ctx = new_ctx(820, 1180, 2)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console.error: " + m.text) if m.type == "error" else None)

        def load(q):
            pg.goto(BASE + "blueprint.html?" + q, wait_until="load")
            pg.wait_for_function("() => window.__beo && window.__beo.model && window.__bp", timeout=15000)
            pg.wait_for_timeout(500)
            return pg.evaluate(A102_JS)

        # A1 1,300×2,000 (대표 스크린샷)
        d = load("w=1300&d=2000&h=1800&gr=single&ds=front&da=center&hg=right")
        check(d["cLen"] == 1300 and d["lens"] == [1300], "A1 1,300×2,000 천장판 길이 한 판(1300)", d["lens"])
        cells = [v for v in d["texts"] if ("×1300" in v)]
        check("600×1300" in cells and "155×1300" in cells, "A1 도면 라벨 600×1300 · 155×1300", cells)
        check(not any(v in ("600×975", "155×975", "600×325", "155×325") for v in d["texts"]), "A1 975 / 325 분할 라벨 0개")
        check(not d["sheam"] and not d["inkSeams"], "A1 975 갈색 분할선·판 이음선 0개", (len(d["sheam"]), len(d["inkSeams"])))
        check(len(d["pieces"]) == 4 and all(p["lens"] == [1300] for p in d["pieces"]), "A1 600 폭 모듈 4열 유지", [p["w"] for p in d["pieces"]])
        rows = [r for r in d["rows"] if r and len(r) > 3 and "45T" in r[0]]
        check(any(r[1] == "600×1300" and "6" in r[2] for r in rows) and any(r[1] == "155×1300" for r in rows),
              "A1 수량표 600×1300 6장 · 155×1300 2장", rows)
        check(not any("×975" in r[1] or "×325" in r[1] for r in rows), "A1 수량표에 975/325 행 없음", rows)
        check(any("975 + 325" in t and "참고" in t for t in d["texts"]), "A1 마블폼 장 575×975 재단(975 + 325) 참고 주석 유지")
        if args.shots:
            pg.evaluate("() => { const s=document.querySelector('.sheet-wrap[data-sheet=\"flr\"]'); window.scrollTo(0, s.getBoundingClientRect().top + window.scrollY - 70); }")
            pg.wait_for_timeout(200)
            shot(pg, "A1_1300x2000_ipad820.png")
            el = pg.query_selector('.sheet-wrap[data-sheet="flr"]')
            if el:
                el.screenshot(path=os.path.join(args.shots, "A1_1300x2000_A102.png"))

        # A2 1,500×1,800
        d = load("w=1500&d=1800&h=2280&gr=single&ds=front&da=center&hg=right")
        check(d["cLen"] == 1500 and d["lens"] == [1500], "A2 1,500×1,800 천장판 한 판(1500)", d["lens"])
        cells = [v for v in d["texts"] if ("×1500" in v)]
        check(any(v.startswith("600×1500") for v in cells) and any(v.startswith("570×1500") for v in cells), "A2 라벨 600×1500 · 570×1500", cells)
        check(not any(v in ("600×975", "570×975", "600×525", "570×525") for v in d["texts"]), "A2 975 / 525 분할 라벨 0개")
        check(not d["sheam"] and not d["inkSeams"], "A2 975 갈색 분할선·판 이음선 0개", (len(d["sheam"]), len(d["inkSeams"])))
        if args.shots:
            pg.evaluate("() => { const s=document.querySelector('.sheet-wrap[data-sheet=\"flr\"]'); window.scrollTo(0, s.getBoundingClientRect().top + window.scrollY - 70); }")
            pg.wait_for_timeout(200)
            shot(pg, "A2_1500x1800_ipad820.png")

        # A3 2,400×3,000 — 자동: cLen 2,400 (한 판) / ctd=long: cLen 3,000 → 1,500 + 1,500
        d = load("w=2400&d=3000&h=2280&gr=double&ds=front&da=center&hg=right")
        check(d["cLen"] == 2400 and d["lens"] == [2400], "A3 2,400×3,000 자동 → 천장판 2,400 한 판(이하)", d["lens"])
        check(not d["sheam"] and not d["inkSeams"], "A3 자동(2,400) 분할선 0개", (len(d["sheam"]), len(d["inkSeams"])))
        if args.shots:
            el = pg.query_selector('.sheet-wrap[data-sheet="flr"]')
            if el:
                el.screenshot(path=os.path.join(args.shots, "A3_2400x3000_auto_A102.png"))

        d = load("w=2400&d=3000&h=2280&gr=double&ds=front&da=center&hg=right&ctd=long")
        check(d["cLen"] == 3000 and d["lens"] == [1500, 1500], "A3 2,400×3,000 ctd=long → 3,000 → 1,500 + 1,500 (50:50)", d["lens"])
        check(any(v == "600×1500" for v in d["texts"]), "A3 3,000 분할 라벨 600×1500 존재")
        check(not d["sheam"] and len(d["inkSeams"]) >= 4, "A3 3,000 판 이음선(굵은 먹선) 그려짐 · 975 갈색선 0", (len(d["sheam"]), len(d["inkSeams"])))
        rows = [r for r in d["rows"] if r and len(r) > 3 and "45T" in r[0]]
        check(any(r[1] == "600×1500" and "12" in r[2] for r in rows), "A3 수량표 600×1500 12장 (2겹)", rows)
        if args.shots:
            pg.evaluate("() => { const s=document.querySelector('.sheet-wrap[data-sheet=\"flr\"]'); window.scrollTo(0, s.getBoundingClientRect().top + window.scrollY - 70); }")
            pg.wait_for_timeout(200)
            shot(pg, "A3_2400x3000_long_ipad820.png")
            el = pg.query_selector('.sheet-wrap[data-sheet="flr"]')
            if el:
                el.screenshot(path=os.path.join(args.shots, "A3_2400x3000_long_A102.png"))

        check(not errs, "A 콘솔·페이지 에러 0", errs[:3])
        ctx.close()

        # ================= B) #bpSync 신규만 필터 =================
        print("\n== B) 상담 고객 불러오기 — 신규만 기본 · 전체 전환 ==")
        for (w, h, dsf, lab) in [(390, 844, 2, "390"), (820, 1180, 2, "820"), (1440, 1000, 1, "1440")]:
            ctx = new_ctx(w, h, dsf)
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.goto(BASE + "blueprint.html?w=1300&d=2000&h=1800", wait_until="load")
            pg.wait_for_function("() => window.__bpSync && window.__bpSync.state.list.length > 0", timeout=15000)
            pg.wait_for_timeout(300)
            st = pg.evaluate("""() => ({
              opts: [...document.querySelectorAll('#bpSyncPick option')].map(o=>o.textContent),
              status: (document.querySelector('#bpSyncStatus')||{}).textContent,
              mode: window.__bpSync.state.mode,
              pressed: [...document.querySelectorAll('#bpSyncMode button')].map(b=>b.getAttribute('aria-pressed')),
              overX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
              bar: (()=>{const b=document.querySelector('#bpSync'); const r=b.getBoundingClientRect(); return {sw:b.scrollWidth, cw:b.clientWidth, h:Math.round(r.height)};})(),
              kidsOver: (()=>{const b=document.querySelector('#bpSync'); const br=b.getBoundingClientRect(); return [...b.children].filter(k=>!k.hidden && k.offsetParent).filter(k=>{const r=k.getBoundingClientRect(); return r.right > br.right+0.5 || r.left < br.left-0.5;}).map(k=>k.id||k.className);})()
            })""")
            check(st["mode"] == "new" and st["pressed"] == ["true", "false"], "B[%s] 기본 모드 = 신규만 (%s)" % (lab, st["pressed"]))
            check(len(st["opts"]) == 7, "B[%s] 기본 목록 — 신규 6명(+예전BP 1) + 안내 1줄" % lab, len(st["opts"]))
            check(all("신규고객" in o or "구형BP" in o or o.startswith("—") for o in st["opts"]), "B[%s] 이전고객 200명 숨김" % lab, st["opts"][:3])
            check("신규" in (st["status"] or "") and "이전설치" in (st["status"] or ""), "B[%s] 개수 표시 — 신규 N명 · 이전설치 200명 숨김" % lab, st["status"])
            check(st["overX"] == 0 and st["bar"]["sw"] <= st["bar"]["cw"] + 1 and not st["kidsOver"], "B[%s] 가로 넘침 0" % lab, (st["overX"], st["bar"], st["kidsOver"]))
            if args.shots:
                shot(pg, "B_%s_new.png" % lab)
            # 전체 토글
            pg.click("#bpSyncMode button[data-mode='all']")
            pg.wait_for_timeout(200)
            st2 = pg.evaluate("""() => ({
              n: document.querySelectorAll('#bpSyncPick option').length,
              status: (document.querySelector('#bpSyncStatus')||{}).textContent,
              pressed: [...document.querySelectorAll('#bpSyncMode button')].map(b=>b.getAttribute('aria-pressed')),
              overX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
              firstR: [...document.querySelectorAll('#bpSyncPick option')].slice(1,4).map(o=>o.textContent)
            })""")
            check(st2["n"] == 1 + 206 and st2["pressed"] == ["false", "true"], "B[%s] 전체 전환 → 206명 + 안내 1줄" % lab, st2["n"])
            check("전체 206명" in (st2["status"] or "") and "이전설치 200" in (st2["status"] or ""), "B[%s] 전체 개수 표시" % lab, st2["status"])
            check(st2["overX"] == 0, "B[%s] 전체 전환 후 가로 넘침 0" % lab, st2["overX"])
            if args.shots:
                shot(pg, "B_%s_all.png" % lab)
            pg.click("#bpSyncMode button[data-mode='new']")
            pg.wait_for_timeout(200)
            n3 = pg.evaluate("() => document.querySelectorAll('#bpSyncPick option').length")
            check(n3 == 7, "B[%s] 신규만 복귀" % lab, n3)
            check(not errs, "B[%s] 콘솔·페이지 에러 0" % lab, errs[:2])
            ctx.close()

        # ================= C) 상단 저장 버튼 =================
        print("\n== C) 상단 고정 바 💾 저장 ==")
        ctx = new_ctx(820, 1180, 2)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto(BASE + "blueprint.html?w=1300&d=2000&h=1800", wait_until="load")
        pg.wait_for_function("() => window.__bpSync && window.__bpSync.state.list.length > 0", timeout=15000)
        pg.wait_for_timeout(300)
        vis = pg.evaluate("""() => { const b=document.querySelector('#bpTopSave'); const r=b.getBoundingClientRect();
            return {hidden:b.hidden, w:r.width, h:r.height, top:r.top, tbTop:document.querySelector('header.topbar').getBoundingClientRect().top}; }""")
        check(not vis["hidden"] and vis["w"] > 0 and vis["h"] >= 38 and vis["tbTop"] == 0 and 0 <= vis["top"] <= 20, "C1 상단 고정 바 💾 저장 노출 (sticky top 0)", vis)
        check(abs(vis["h"] - 38) < 6 or vis["h"] >= 38, "C1 저장 버튼 높이 38px 이상", vis)
        # 스크롤을 내려 A-102 를 보는 상태에서도 보이는가 (대표 아이패드 IMG_0790)
        pg.evaluate("() => { const s=document.querySelector('.sheet-wrap[data-sheet=\"flr\"]'); if(s) window.scrollTo(0, s.getBoundingClientRect().top + window.scrollY - 70); }")
        pg.wait_for_timeout(200)
        vis2 = pg.evaluate("""() => { const b=document.querySelector('#bpTopSave'); const r=b.getBoundingClientRect();
            return {top: Math.round(r.top), bottom: Math.round(r.bottom), inView: r.top >= 0 && r.bottom <= innerHeight, scrollY: Math.round(scrollY)}; }""")
        check(vis2["inView"] and vis2["top"] <= 20, "C2 A-102 로 스크롤 후에도 💾 저장 상단 고정", vis2)
        if args.shots:
            shot(pg, "C2_save_sticky_scrolled_ipad820.png")
        # 고객 미선택 클릭 → 안내만, RPC update 0
        pg.click("#bpTopSave")
        pg.wait_for_timeout(500)
        no = pg.evaluate("""() => ({status:(document.querySelector('#bpSyncStatus')||{}).textContent,
            state:(document.querySelector('#bpTopSaveState')||{}).textContent,
            stateHidden:(document.querySelector('#bpTopSaveState')||{}).hidden,
            updates: window.__rpcCalls.filter(c=>c.action==='update').length})""")
        check("고객을 먼저 선택하면" in (no["status"] or ""), "C3 미선택 클릭 → 안내 문구(status)", no["status"])
        check("고객을 먼저 선택하면" in (no["state"] or "") and not no["stateHidden"], "C3 미선택 클릭 → 상단 상태에도 안내", no["state"])
        check(no["updates"] == 0, "C3 미선택 클릭 → 저장 RPC 0")
        if args.shots:
            shot(pg, "C3_save_no_customer_ipad820.png")
        # 고객 선택 → 불러오기 → 상단 저장
        pg.select_option("#bpSyncPick", value="n4")
        pg.wait_for_timeout(100)
        pg.click("#bpSyncLoad")
        pg.wait_for_timeout(500)
        check(pg.evaluate("() => window.__bpSync.state.cur && window.__bpSync.state.cur.id") == "n4", "C4 신규 고객(n4) 불러오기")
        dlgs = []
        pg.on("dialog", lambda dd: (dlgs.append(dd.message), dd.accept()))
        pg.click("#bpTopSave")
        pg.wait_for_timeout(900)
        sv = pg.evaluate("""() => {
            const u = window.__rpcCalls.filter(c=>c.action==='update')[0] || null;
            return {updates: window.__rpcCalls.filter(c=>c.action==='update').length,
                    status: (document.querySelector('#bpSyncStatus')||{}).textContent,
                    state: (document.querySelector('#bpTopSaveState')||{}).textContent,
                    stateHidden: (document.querySelector('#bpTopSaveState')||{}).hidden,
                    memo: u ? String(u.payload.memo) : ''};
        }""")
        check(sv["updates"] == 1 and len(dlgs) == 1 and "고객 계약 반영" in dlgs[0], "C5 상단 💾 저장 클릭 → 확인 후 update 1회", (sv["updates"], dlgs[:1]))
        check("[BP:" in sv["memo"] and '"st":"draft"' in sv["memo"], "C5 저장 memo 에 [BP:…] 임시(draft) 태그", sv["memo"][-120:])
        check("저장됨" in (sv["state"] or "") and "(" in (sv["state"] or "") and ")" in (sv["state"] or ""), "C6 저장 후 상단 '저장됨 (HH:MM)' 표시", sv["state"])
        check("저장됨" in (sv["status"] or ""), "C6 #bpSync 상태줄에도 저장됨 시각", sv["status"])
        if args.shots:
            shot(pg, "C6_saved_ipad820.png")
        # 고객 클린 모드 비노출
        for qq, lab in [("client=1&", "?client=1"), ("embed=1&", "?embed=1")]:
            pg2 = ctx.new_page()
            pg2.goto(BASE + "blueprint.html?" + qq + "w=1300&d=2000&h=1800&gr=single", wait_until="load")
            pg2.wait_for_function("() => window.__beo && window.__beo.model", timeout=15000)
            pg2.wait_for_timeout(300)
            c = pg2.evaluate("""() => ({cls: document.documentElement.className,
               saveVis: (()=>{const b=document.querySelector('#bpTopSave'); return !!(b && b.offsetWidth && b.offsetHeight);})(),
               barVis: (()=>{const b=document.querySelector('#bpSync'); return !!(b && b.offsetWidth && b.offsetHeight && !b.hidden);})(),
               stateVis: (()=>{const b=document.querySelector('#bpTopSaveState'); return !!(b && b.offsetWidth && b.offsetHeight);})(),
               hasSync: typeof window.__bpSync})""")
            check(("client-mode" in c["cls"] or "embed-mode" in c["cls"]) and not c["saveVis"] and not c["barVis"] and not c["stateVis"] and c["hasSync"] == "undefined",
                  "C7 고객 클린 모드 %s — 저장 버튼·고객 바·상태 모두 비노출 · 동기화 스크립트 미동작" % lab, c)
            pg2.close()
        check(not errs, "C 콘솔·페이지 에러 0", errs[:3])
        ctx.close()

        # ================= D) 문 폭 600/700/800 =================
        print("\n== D) 문 폭 기본 사이즈 600/700/800 (+2 시공 개구부) ==")
        ctx = new_ctx(1440, 1000, 1)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)

        def door_state(q):
            pg.goto(BASE + "blueprint.html?" + q, wait_until="load")
            pg.wait_for_function("() => window.__beo && window.__beo.model", timeout=15000)
            pg.wait_for_timeout(300)
            return pg.evaluate("""() => ({inp: document.querySelector('#doorW').value,
               open: (document.querySelector('#doorOpenW')||{}).textContent,
               pressed: [...document.querySelectorAll('#doorWSel button')].map(b=>b.dataset.dw+':'+b.getAttribute('aria-pressed')),
               modelDw: window.__beo.model.dw,
               dwTag: [...document.querySelectorAll('#sheets text')].map(t=>t.textContent).join(' ').includes('문 개구부 ' + window.__beo.model.dw)})""")

        s = door_state("w=1300&d=2000&h=1800")
        check(s["inp"] == "700" and s["modelDw"] == 702 and s["open"] == "702", "D1 기본 — 표시 700 · 시공 개구부 702", s)
        check(s["pressed"] == ["600:false", "700:true", "800:false"], "D1 버튼 600/700/800 · 기본 700 선택", s["pressed"])
        s = door_state("w=1300&d=2000&h=1800&dw=600")
        check(s["inp"] == "600" and s["modelDw"] == 602 and s["open"] == "602", "D2 dw=600 → 표시 600 · 개구부 602", s)
        s = door_state("w=1300&d=2000&h=1800&dw=702")
        check(s["inp"] == "700" and s["modelDw"] == 702, "D3 예전 링크 dw=702 → 표시 700 · 개구부 702 (하위 호환)", s)
        s = door_state("w=1300&d=2000&h=1800&dw=802")
        check(s["inp"] == "800" and s["modelDw"] == 802 and s["pressed"][2] == "800:true", "D3 예전 링크 dw=802 → 표시 800 · 개구부 802 (하위 호환)", s)
        s = door_state("w=1300&d=2000&h=1800&dw=300")
        check(s["inp"] == "700" and s["modelDw"] == 702, "D4 범위 밖 dw=300 무시 → 기본 700", s)
        # 버튼 클릭
        pg.goto(BASE + "blueprint.html?w=1300&d=2000&h=1800", wait_until="load")
        pg.wait_for_function("() => window.__beo && window.__beo.model", timeout=15000)
        pg.click("#doorWSel button[data-dw='800']")
        pg.wait_for_timeout(300)
        s = pg.evaluate("""() => ({inp: document.querySelector('#doorW').value, open: document.querySelector('#doorOpenW').textContent,
             modelDw: window.__beo.model.dw, pressed: [...document.querySelectorAll('#doorWSel button')].map(b=>b.dataset.dw+':'+b.getAttribute('aria-pressed')), url: location.search})""")
        check(s["inp"] == "800" and s["modelDw"] == 802 and s["open"] == "802" and s["pressed"][2] == "800:true", "D5 800 버튼 → 표시 800 · 개구부 802", s)
        # 예전 내경 값 직접 입력(602) → 600 으로 되돌림
        pg.fill("#doorW", "602")
        pg.dispatch_event("#doorW", "change")
        pg.wait_for_timeout(300)
        s = pg.evaluate("""() => ({inp: document.querySelector('#doorW').value, modelDw: window.__beo.model.dw})""")
        check(s["inp"] == "600" and s["modelDw"] == 602, "D6 예전 값 602 직접 입력 → 600 으로 정규화 · 개구부 602", s)
        if args.shots:
            pg.locator("#doorW").scroll_into_view_if_needed()
            pg.wait_for_timeout(150)
            shot(pg, "D_door_800_1440.png")

        # [BP] dw=602 (예전 저장값) 불러오기 → 화면 600 · memo 에는 문 폭 600
        pg.goto(BASE + "blueprint.html?w=1300&d=2000&h=1800", wait_until="load")
        pg.wait_for_function("() => window.__bpSync && window.__bpSync.state.list.length > 0", timeout=15000)
        pg.wait_for_timeout(200)
        pg.select_option("#bpSyncPick", value="b1")
        pg.click("#bpSyncLoad")
        pg.wait_for_timeout(500)
        s = pg.evaluate("""() => ({inp: document.querySelector('#doorW').value, modelDw: window.__beo.model.dw,
            open: (document.querySelector('#doorOpenW')||{}).textContent,
            pressed: [...document.querySelectorAll('#doorWSel button')].map(b=>b.dataset.dw+':'+b.getAttribute('aria-pressed')),
            cur: window.__bpSync.state.cur && window.__bpSync.state.cur.id, topState: (document.querySelector('#bpTopSaveState')||{}).textContent})""")
        check(s["cur"] == "b1" and s["inp"] == "600" and s["modelDw"] == 602 and s["pressed"][0] == "600:true",
              "D7 예전 [BP] dw=602 불러오기 → 표시 600 · 개구부 602 (하위 호환)", s)
        check("확정 반영됨" in (s["topState"] or ""), "D7 [BP] 확정본 불러오면 상단 상태에 확정 반영 시각", s["topState"])
        # 새 [BP] 저장 → dw 는 기본값(700)이면 생략
        dlgs.clear()
        pg.on("dialog", lambda dd: (dlgs.append(dd.message), dd.accept()))
        pg.click("#bpTopSave")
        pg.wait_for_timeout(800)
        memo = pg.evaluate("() => { const u=window.__rpcCalls.filter(c=>c.action==='update').slice(-1)[0]; return u ? String(u.payload.memo) : ''; }")
        check("[BP:" in memo and "문 폭 600" in memo, "D8 저장 memo — 문 폭 600 · [BP] 태그", memo[-160:])
        check(not errs, "D 콘솔·페이지 에러 0", errs[:3])
        ctx.close()
        br.close()

    srv.shutdown()
    print("\n== FAIL %d건 ==" % len(FAILS))
    for f in FAILS:
        print("  - " + f)
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()

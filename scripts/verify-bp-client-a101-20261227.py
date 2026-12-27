#!/usr/bin/env python3
"""고객용 도면(?client=1) A-101 통일 · 외고(H) 기준 높이 자동 절단 · 천장 마블 옵션 · [BP] 연동 검수 (2026-12-27)

  A) blueprint.html?client=1 — 전용우님 실제 파라미터, 390/820/1440
     · 우리 A-101 원본 도면(SVG) 1장 · 내부 제작/발주 문구 제거 · 콘솔 에러 0 · 가로 넘침 0
     · ← 돌아가기(.client-back) 유지 · 390 좌우 스크롤(가운데 정렬 · 힌트) · 820/1440 비율 794:1123
  B) 외고(H) 기준 높이 자동 계산 — H=1750 45T×2 / 60T×1 / 45T×1 · 2195 · 2280 · 1800
     · 벽체(wallTop) · 아트보드(artH) · 문 자동 추천(dhRec) · 상단 여유 · 문위틀 생략 · 세움 띠 높이(bandH)
     · 천장 마블 두께 선택 버튼(기본 45T×2 유지 · 60T×1/45T×1 선택 시에만 변경) · URL cm
  C) admin.html [BP:{…}] — 메모에 원문 JSON 안 새고, 보낼 도면 링크에 저장값 그대로 반영
  D) care-admin.html [BP:{…}] — 같은 매핑으로 도면 링크 반영
운영 DB 쓰기 0 — Supabase RPC 는 전부 모의 응답.
"""
import argparse
import http.server
import json
import os
import socketserver
import threading
from urllib.parse import urlparse, parse_qs

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_BPQA_PORT", "8897"))
SHOTS_DEFAULT = "/workspace/shots/bp-client-a101-1227"

Q_BP = "dddd4444-5555-6666-7777-888899990000"

# 전용우 님 실제 파라미터 (대표 지시 2026-12-27)
JEON_PARAMS = ("w=1300&d=2000&h=1750&gr=single&dw=600&ds=front&da=left&hg=right&lf=back&lm=cob"
               "&ws=none&bb=%EC%97%B0%EB%B2%A0%EC%9D%B4%EC%A7%80&sl=%EB%A9%94%EC%9D%B4%ED%94%8C"
               "&fl=%EB%A9%9C%EB%A1%9C%EC%9A%B0%20%EC%98%A4%ED%81%AC&client=1&cu=%EC%A0%84%EC%9A%A9%EC%9A%B0&dt=2026-12-27")

# 도면에서 저장한 [BP] 스냅샷 — 컬럼(옛 값 1400/1900/2200)과 다른 값 + 이름이 다른 키(cdd·ct·ba2) + 충돌 키 ba(배송지)
BP_SNAP = {
    "v": 1, "w": 1300, "d": 2000, "h": 1750, "dw": 600, "dh": 1550,
    "ds": "front", "da": "left", "hg": "right", "gr": "single",
    "ws": "none", "lf": "back", "lm": "cob",
    "bb": "연베이지", "sl": "메이플", "fl": "멜로우 오크",
    "cp": "back-left", "cw": 450, "cdd": 680, "ct": "short", "cm": "45x1",
    "xf": ["front", "left"], "ba": "서울시 아트보드 배송지", "ba2": "door",
    "ro": True, "rw": 3000, "rd": 3500, "mod": 600, "jt": 15,
    "st": "draft", "at": "2026-12-27T22:00:00+09:00", "by": "blueprint",
}

MOCK_QUOTES = [
    {
        "id": Q_BP, "customer_name": "고객A", "customer_phone": "010-0000-0000",
        "booth_type": "싱글", "brand": "[신규부스] 슈퍼싱글",
        "width_mm": 1400, "depth_mm": 1900, "height_mm": 2200,   # 옛 컬럼값 — [BP] 가 우선해야 한다
        "from_region": "신규설치", "from_floor": "", "from_elevator": "",
        "to_region": "테스트구", "to_floor": "2", "to_elevator": "없음",
        "status": "contacted", "created_at": "2026-12-27T09:15:00+00:00",
        "updated_at": "2026-12-27T09:15:00+00:00",
        "memo": ("[진행] 상담중\n"
                 "[문] 정면 · 우경첩 · 가운데\n"
                 "[BP:" + json.dumps(BP_SNAP, ensure_ascii=False, separators=(",", ":")) + "]\n"
                 "실측 메모 · 외고 1,750 · 문 폭 600"),
        "photos": [],
    },
]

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
            payload = {}
            try:
                payload = json.loads(request.post_data or "{}")
            except Exception:
                pass
            last = urlparse(u).path.rsplit("/", 1)[-1]
            act = payload.get("p_action")
            if last == "relocation_admin":
                data = {"ok": True, "quotes": MOCK_QUOTES} if act == "list" else {"ok": True, "id": (payload.get("p_payload") or {}).get("id", "")}
            elif last == "market_admin":
                data = {"ok": True, "listings": [], "inquiries": []}
            elif last == "market_admin_v2":
                data = {"ok": True, "listings": []}
            elif last == "market_chat_admin_rooms":
                data = {"ok": True, "rooms": [], "unread": 0}
            elif last == "price_admin":
                data = {"ok": True, "base": {}}
            elif last == "care_admin":
                if act == "state":
                    data = {"ok": True, "orders": []}   # 케어 접힘 없이 카드 그대로 보이게
                elif act == "inquiries":
                    data = {"ok": True, "inquiries": []}
                else:
                    data = {"ok": True}
            else:
                data = {"ok": True}
            rec["supabase"].append(last + ":" + str(act))
            route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
            return
        rec["blocked"].append(u[:120])
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


INIT_JS = """
try {
  localStorage.setItem('beo_relocation_admin_key', 'test-admin-key');
  localStorage.setItem('beo_market_admin_key', 'test-admin-key');
} catch (e) {}
"""

CLIENT_FORBID = ["15T 원판", "95T 날개", "액자틀", "45T 마블", "발주표에서 제외", "내부 아트보드 9T 포함",
                 "9T×2 = 18 차감", "실사용 내경 (", "재단", "자투리", "산출표", "A-102", "A-103", "A-104",
                 "피스", "부재", "DXF", "NOTE"]
CLIENT_MUST = ["A-101", "벽체 평면도", "고객용 설계도", "1,300", "2,000", "1,750", "1,062 × 1,762 ㎜",
               "문 602", "우경첩", "COB 매립등 2구", "중앙등", "라인타공 1면", "전용우", "beosoundproof.com", "1 : "]


def new_page(browser, rec, vw=1440, vh=1000):
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                              timezone_id="Asia/Seoul", locale="ko-KR")
    pg = ctx.new_page()
    pg.add_init_script(INIT_JS)
    pg.on("console", lambda m: rec["console"].append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)))
    return ctx, pg


PART_B_JS = r"""
() => {
  const base = JSON.parse(JSON.stringify(window.__bp.inp));
  const res = {};
  for (const [k, H, cm, dh] of [['1750_45x2',1750,'45x2',null],['1750_60x1',1750,'60x1',null],['1750_45x1',1750,'45x1',null],
                                ['1800_45x2',1800,'45x2',null],['2195',2195,'45x2',null],['2280',2280,'45x2',null]]) {
    const inp = Object.assign({}, base, {H, ceilMarble: cm, doorH: 1800});
    const m0 = window.__beo.buildModel(inp);
    inp.doorH = dh == null ? m0.dhRec : dh;
    const m = window.__beo.buildModel(inp);
    res[k] = {H:m.H, delta:m.delta, wallTop:m.wallTop, artH:m.artH, pillarH:m.pillarH, dh:m.dh, dhRec:m.dhRec,
      topGap:m.doorTopGap, fillH:m.fillH, hasFill:m.hasFill, fillShort:m.fillShort, doorTight:m.doorTight,
      ceilFrame:m.ceilFrame, extStd:m.extStd, bandH:m.ceilBandH, cmTxt:m.ceilMarbleTxt,
      wallStack:m.wallStack, artStack:m.artStack,
      bands:(m.ceilBands||[]).map(b=>[b.w,b.l,b.h]),
      ceilCut:m.cut.filter(c=>c.group==='천장 마블폼 45T').map(c=>[c.w,c.l,c.qty]),
      bomCeil:(m.bom.find(b=>/마블폼 — 천장/.test(b.mat))||{}).mat,
      bomBand:(m.bom.find(b=>/세움 띠/.test(b.mat))||{}).note};
  }
  return res;
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=SHOTS_DEFAULT)
    ap.add_argument("--no-shots", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.shots, exist_ok=True)
    os.chdir(ROOT)
    srv = Server(("127.0.0.1", PORT), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"

    with sync_playwright() as p:
        br = p.chromium.launch(args=["--no-sandbox"])

        # ── A) 고객용 ?client=1 — 390 / 820 / 1440 ───────────────────────────
        print("\n[A] blueprint.html?client=1 — 전용우님 파라미터 390/820/1440")
        for vw, vh in [(390, 844), (820, 1180), (1440, 1000)]:
            rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
            ctx, pg = new_page(br, rec, vw, vh)
            pg.route("**/*", make_route(rec))
            pg.goto(base + "blueprint.html?" + JEON_PARAMS, wait_until="load")
            pg.wait_for_selector("svg[data-bp-client-sheet]", timeout=15000)
            pg.wait_for_timeout(600)
            d = pg.evaluate("""() => {
              const s = document.querySelector('svg[data-bp-client-sheet]');
              const cs = document.querySelector('.client-sheet');
              const back = document.querySelector('.client-back');
              const hint = document.querySelector('.client-swipe-hint');
              const r = s.getBoundingClientRect();
              const backCs = back ? getComputedStyle(back) : null;
              return {txt: document.body.innerText + ' ' + s.textContent,
                      svgW: r.width, svgH: r.height, ratio: r.width ? r.height / r.width : 0,
                      vw: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                      sheets: document.querySelectorAll('#sheets .sheet-wrap').length,
                      csScrollW: cs ? cs.scrollWidth : 0, csClientW: cs ? cs.clientWidth : 0, csLeft: cs ? cs.scrollLeft : 0,
                      backVis: !!(back && backCs && backCs.display !== 'none' && back.getBoundingClientRect().width > 0),
                      hintVis: !!(hint && getComputedStyle(hint).display !== 'none'),
                      aria: s.getAttribute('aria-label') || '', role: s.getAttribute('role') || ''};
            }""")
            tag = f"{vw}"
            check(f"A-{tag} 콘솔 에러 0", not rec["console"] and not rec["pageerror"], str(rec["console"] + rec["pageerror"])[:200])
            check(f"A-{tag} A-101 SVG 1장 · data-bp-client-sheet", d["sheets"] == 1 and d["role"] == "img" and "고객용 A-101" in d["aria"])
            check(f"A-{tag} 가로 넘침 0", d["vw"] == 0, f"scrollWidth-clientWidth={d['vw']}")
            miss = [t for t in CLIENT_MUST if t not in d["txt"]]
            bad = [t for t in CLIENT_FORBID if t in d["txt"]]
            check(f"A-{tag} 남겨야 할 도면 요소", not miss, "누락=" + str(miss))
            check(f"A-{tag} 내부 제작·발주 문구 제거", not bad, "남음=" + str(bad))
            check(f"A-{tag} ← 돌아가기(.client-back) 유지", d["backVis"])
            if vw == 390:
                check("A-390 좁은 화면 가로 스크롤(시트 안에서만)", d["csScrollW"] > d["csClientW"] and d["csLeft"] > 0,
                      f"scrollW={d['csScrollW']} clientW={d['csClientW']} left={d['csLeft']}")
                check("A-390 스와이프 힌트 표시", d["hintVis"])
            else:
                check(f"A-{tag} 시트 폭 ≤760 · 비율 794:1123 유지", d["svgW"] <= 760.5 and abs(d["ratio"] - 1123 / 794) < 0.01,
                      f"w={round(d['svgW'])} h={round(d['svgH'])} ratio={round(d['ratio'], 4)}")
                check(f"A-{tag} 스와이프 힌트 숨김", not d["hintVis"])
            if not a.no_shots:
                pg.screenshot(path=os.path.join(a.shots, f"client_{vw}.png"), full_page=True)
            ctx.close()

        # ── B) 외고(H) 기준 높이 자동 계산 ─────────────────────────────────
        print("\n[B] 외고(H) 기준 높이 자동 절단 · 천장 마블 옵션 · 세움 띠 높이")
        rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
        ctx, pg = new_page(br, rec, 1440, 1000)
        pg.route("**/*", make_route(rec))
        pg.goto(base + "blueprint.html?w=1300&d=2000&h=1750&gr=single&dw=600&ds=front&da=left&hg=right&lf=back&lm=cob&ws=none&from=admin",
                wait_until="load")
        pg.wait_for_function("() => window.__bp && document.querySelector('#heightWarn')", timeout=15000)
        pg.wait_for_timeout(500)
        r = pg.evaluate(PART_B_JS)
        c = r["1750_45x2"]
        check("B 외고 1,750 · 45T×2 → Δ445 · 벽체 1,555 · 아트보드 1,535",
              (c["delta"], c["wallTop"], c["artH"], c["pillarH"]) == (445, 1555, 1535, 1460), str(c)[:160])
        check("B 외고 1,750 · 45T×2 → 문 자동 1,550 · 상단 여유 5 · 문위틀 생략",
              (c["dhRec"], c["topGap"], c["hasFill"], c["fillShort"], c["doorTight"]) == (1550, 5, False, True, True))
        check("B 외고 1,750 · 45T×2 → 벽판 1000+555 · 아트보드 1000+535",
              c["wallStack"] == [1000, 555] and c["artStack"] == [1000, 535], str(c["wallStack"]) + " " + str(c["artStack"]))
        check("B 천장 45T×2 기본 → 골조 105 · 표준 외고 2,195 · 세움 띠 15×110",
              (c["ceilFrame"], c["extStd"], c["bandH"]) == (105, 2195, 110) and all(b[2] == 110 for b in c["bands"]))
        c6 = r["1750_60x1"]
        check("B 천장 60T×1 → 표준 외고 2,165 · Δ415 · 벽체 1,585 · 아트보드 1,565",
              (c6["extStd"], c6["delta"], c6["wallTop"], c6["artH"]) == (2165, 415, 1585, 1565), str(c6)[:160])
        check("B 천장 60T×1 → 문 자동 1,550 · 상단 여유 35 · 문위틀 생략 · 세움 띠 15×75",
              (c6["dhRec"], c6["topGap"], c6["hasFill"]) == (1550, 35, False) and c6["bandH"] == 75 and all(b[2] == 75 for b in c6["bands"]))
        c4 = r["1750_45x1"]
        check("B 천장 45T×1 → 표준 외고 2,150 · Δ400 · 벽체 1,600 · 아트보드 1,580",
              (c4["extStd"], c4["delta"], c4["wallTop"], c4["artH"]) == (2150, 400, 1600, 1580), str(c4)[:160])
        check("B 천장 45T×1 → 문 자동 1,550 · 상단 여유 50 · 문위틀 48 · 세움 띠 15×60 · 천장 수량 ×1겹",
              (c4["dhRec"], c4["topGap"], c4["hasFill"], c4["fillH"]) == (1550, 50, True, 48)
              and c4["bandH"] == 60 and all(b[2] == 60 for b in c4["bands"])
              and sum(q for _, _, q in c4["ceilCut"]) < sum(q for _, _, q in c["ceilCut"]),
              f"bandH={c4['bandH']} ceilCut={c4['ceilCut']} vs {c['ceilCut']}")
        s2195, s2280, s1800 = r["2195"], r["2280"], r["1800_45x2"]
        check("B 표준(2,195/2,280) Δ0 무회귀 — 벽체 2,000 · 아트보드 1,980 · 문 1,800 · 문위틀 198",
              all((x["delta"], x["wallTop"], x["artH"], x["dhRec"], x["hasFill"], x["fillH"]) == (0, 2000, 1980, 1800, True, 198)
                  for x in (s2195, s2280)))
        check("B 외고 1,800 → Δ395 · 벽체 1,605 · 문 자동 1,600 · 상단 여유 5",
              (s1800["delta"], s1800["wallTop"], s1800["dhRec"], s1800["topGap"]) == (395, 1605, 1600, 5), str(s1800)[:140])
        check("B BOM 천장 마블 라벨 옵션별", c["bomCeil"] == "마블폼 — 천장 (45T 2겹)" and c6["bomCeil"] == "마블폼 — 천장 (60T 1겹)"
              and c4["bomCeil"] == "마블폼 — 천장 (45T 1겹)")
        check("B BOM 세움 띠 노트 옵션별", "15×110" in c["bomBand"] and "15×75" in c6["bomBand"] and "15×60" in c4["bomBand"],
              c["bomBand"] + " / " + c6["bomBand"] + " / " + c4["bomBand"])

        # 화면 문구 · 버튼
        hw = pg.evaluate("() => ({hw: document.querySelector('#heightWarn').innerText, cls: document.querySelector('#heightWarn').className, dhr: document.querySelector('#doorHRec').innerText, H: document.querySelector('#H').value})")
        check("B 높이 경고 박스 — 외고 1,750 자동 절단 안내", "외고 1,750" in hw["hw"] and "Δ445" in hw["hw"] and "1,555" in hw["hw"] and "h-warn" == hw["cls"])
        check("B 문 높이 자동 추천 — 문위틀 생략 · 상단 여유 5㎜ 공차 안내", "문위틀 생략 · 상단 여유 5㎜" in hw["dhr"] and "1,550" in hw["dhr"])
        seg = pg.evaluate("() => Array.from(document.querySelectorAll('#ceilMarble button')).map(b => [b.dataset.v, b.getAttribute('aria-pressed'), b.textContent])")
        check("B 천장 마블 버튼 3종 · 기본 45T×2겹 선택", [s[:2] for s in seg] == [["45x2", "true"], ["60x1", "false"], ["45x1", "false"]], str(seg))
        check("B 천장 마블 라벨 '특수 현장용 · 선택 시만 적용'", "특수 현장용" in pg.inner_text("label:has(+ #ceilMarble)") and "일반 현장" in pg.inner_text("#ceilMarbleNote"))
        flr_txt = pg.evaluate("() => document.querySelector('[data-sheet=flr]').textContent")
        check("B A-102 수량표 · 세움 띠 15×110 (기본)", "세움 15×110" in flr_txt and "천장 마블폼 45T×2" in flr_txt)
        tbl_txt = pg.evaluate("() => document.querySelector('[data-sheet=tbl]').textContent")
        check("B A-104 높이 한 줄 — 외고 1,750 자동 절단", "외고(전체 높이) → Δ445" in tbl_txt and "벽체 1555" in tbl_txt)
        # 60T×1겹 버튼 클릭 → 모델 · URL cm=60x1
        pg.click("#ceilMarble button[data-v='60x1']")
        pg.wait_for_timeout(500)
        after = pg.evaluate("() => ({wallTop:__bp.wallTop, artH:__bp.artH, dh:__bp.dh, bandH:__bp.ceilBandH, cm:__bp.ceilMarbleTxt, q:location.search, dhr:document.querySelector('#doorHRec').innerText, flr:document.querySelector('[data-sheet=flr]').textContent})")
        check("B 60T×1겹 선택 → 벽체 1,585 · 아트보드 1,565 · 문 1,550 · 세움 15×75 · URL cm=60x1",
              (after["wallTop"], after["artH"], after["dh"], after["bandH"], after["cm"]) == (1585, 1565, 1550, 75, "60T×1")
              and "cm=60x1" in after["q"] and "세움 15×75" in after["flr"], str(after)[:200])
        pg.click("#ceilMarble button[data-v='45x2']")
        pg.wait_for_timeout(500)
        back = pg.evaluate("() => ({wallTop:__bp.wallTop, bandH:__bp.ceilBandH, q:location.search})")
        check("B 45T×2겹 되돌림 → 벽체 1,555 · 세움 110 · URL 에서 cm 제거",
              (back["wallTop"], back["bandH"]) == (1555, 110) and "cm=" not in back["q"], str(back))
        ctx.close()

        # 표준 2,280 — 경고 박스 ok(초록) · 문 1,800
        rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
        ctx, pg = new_page(br, rec, 1440, 1000)
        pg.route("**/*", make_route(rec))
        pg.goto(base + "blueprint.html?w=1500&d=1800&h=2280&from=admin", wait_until="load")
        pg.wait_for_function("() => window.__bp && document.querySelector('#heightWarn')", timeout=15000)
        pg.wait_for_timeout(400)
        st = pg.evaluate("() => ({cls: document.querySelector('#heightWarn').className, hw: document.querySelector('#heightWarn').innerText, dh: __bp.dh, artH: __bp.artH, wallTop: __bp.wallTop})")
        check("B 표준 2,280 → 안내 초록(ok) · 문 1,800 · 벽체 2,000 · 아트보드 1,980",
              st["cls"] == "h-warn ok" and st["dh"] == 1800 and st["wallTop"] == 2000 and st["artH"] == 1980, str(st)[:160])
        ctx.close()

        # ── C) admin.html [BP] 연동 ─────────────────────────────────────────
        print("\n[C] admin.html [BP:{…}] — 메모 분리 · 도면 링크 반영")
        rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
        ctx, pg = new_page(br, rec, 390, 900)
        pg.route("**/*", make_route(rec))
        pg.goto(base + "admin.html", wait_until="load")
        pg.wait_for_selector("#bottom-nav:not([hidden])", timeout=15000)
        pg.click('[data-nav="newbooth"]')
        pg.wait_for_selector(f'article.qsheet[data-cid="{Q_BP}"]', timeout=15000)
        pg.wait_for_timeout(600)
        href = pg.get_attribute(f'article.qsheet[data-cid="{Q_BP}"] [data-bp-link]', "href")
        qs = parse_qs(urlparse(href).query)
        g = lambda k: (qs.get(k) or [""])[0]
        check("C [BP] 규격 · 문 · 등급 반영 (컬럼 옛값 1400/1900/2200 대신)",
              (g("w"), g("d"), g("h")) == ("1300", "2000", "1750"), href[:160])
        check("C [BP] 문 폭 600 · 문 높이 1550 · 문 위치 ds·da·hg = front·left·right (옛 [문] 태그보다 [BP] 우선)",
              (g("dw"), g("dh"), g("ds"), g("da"), g("hg")) == ("600", "1550", "front", "left", "right"),
              f"dw={g('dw')} dh={g('dh')} ds={g('ds')} da={g('da')} hg={g('hg')}")
        check("C [BP] 마감 · 라인타공 · 조명 · 등급", (g("gr"), g("bb"), g("sl"), g("fl"), g("lf"), g("lm")) == ("single", "연베이지", "메이플", "멜로우 오크", "back", "cob"))
        check("C [BP] 이름이 다른 키 — cdd→cd 680 · ct→ctd short · ba2→ba door",
              (g("cd"), g("ctd"), g("ba")) == ("680", "short", "door"), f"cd={g('cd')} ctd={g('ctd')} ba={g('ba')}")
        check("C [BP] 충돌 키 ba(아트보드 배송지 주소)는 URL 에 넘기지 않음", "배송지" not in href.replace("%20", " ") and g("ba") == "door")
        check("C [BP] 천장 마블 cm=45x1 · 외부 마감 xf=front,left · 방 배치 ro·rw·rd",
              g("cm") == "45x1" and g("xf") == "front,left" and g("ro") == "1" and (g("rw"), g("rd")) == ("3000", "3500"), href[-200:])
        check("C from=admin · [BP] 원문 JSON 이 링크에 없음", g("from") == "admin" and "BP%3A" not in href and "%22v%22" not in href)
        memo_txt = pg.evaluate("() => { const m = document.querySelector('.memo-box'); return m ? m.textContent : ''; }")
        check("C 관리자 메모 박스에 [BP] 원문 JSON 안 새어나옴", memo_txt != "" and "BP:{" not in memo_txt and '"v":1' not in memo_txt and "cdd" not in memo_txt)
        check("C 일반 메모는 그대로 보임 (실측 메모)", "실측 메모" in memo_txt)
        check("C 메모 박스에 [BP] 줄이 빠지고 나머지만", memo_txt.replace('📝 고객 추가 메모', '').strip() == "실측 메모 · 외고 1,750 · 문 폭 600", repr(memo_txt[:80]))
        check("C 콘솔 에러 0", not rec["console"] and not rec["pageerror"], str(rec["console"] + rec["pageerror"])[:200])
        ctx.close()

        # ── D) care-admin.html [BP] 연동 ────────────────────────────────────
        print("\n[D] care-admin.html [BP:{…}] — 도면 링크 반영")
        rec = {"console": [], "pageerror": [], "supabase": [], "blocked": []}
        ctx, pg = new_page(br, rec, 390, 900)
        pg.route("**/*", make_route(rec))
        pg.goto(base + "care-admin.html?id=" + Q_BP, wait_until="load")
        pg.wait_for_selector('text=상세', timeout=15000)
        pg.click('text=상세')
        pg.wait_for_selector('a.tlink[href*="blueprint.html"]', timeout=15000)
        pg.wait_for_timeout(500)
        hrefs = pg.evaluate("() => Array.from(document.querySelectorAll('a.tlink[href*=\"blueprint.html\"]')).map(a => a.getAttribute('href'))")
        durl = hrefs[0]
        dq = parse_qs(urlparse(durl).query)
        dg = lambda k: (dq.get(k) or [""])[0]
        check("D care-admin 도면 링크 — [BP] 규격·문·마감 반영",
              (dg("w"), dg("d"), dg("h"), dg("dw"), dg("dh"), dg("ds"), dg("da"), dg("hg"), dg("bb")) == ("1300", "2000", "1750", "600", "1550", "front", "left", "right", "연베이지"),
              durl[:220])
        check("D care-admin 이름 다른 키 cd·ctd·ba · cm=45x1 · from=care",
              (dg("cd"), dg("ctd"), dg("ba"), dg("cm"), dg("from")) == ("680", "short", "door", "45x1", "care"))
        d_memo = pg.evaluate("() => Array.from(document.querySelectorAll('.memo-line')).map(e => e.textContent).join(' | ')")
        d_raw = pg.evaluate("() => { const p = document.querySelector('.memo-raw pre'); return p ? p.textContent : ''; }")
        check("D care-admin 메모 칸 · 원문 보기에도 [BP] JSON 안 남음", "BP:" not in d_memo and "BP:" not in d_raw and "cdd" not in d_raw and "실측 메모" in d_raw, (d_memo[:60] + " / " + d_raw[:80]))
        check("D 콘솔 에러 0", not rec["console"] and not rec["pageerror"], str(rec["console"] + rec["pageerror"])[:200])
        ctx.close()

        br.close()
    srv.shutdown()

    print(f"\n== PASS {len(PASS)} · FAIL {len(FAIL)} ==")
    if FAIL:
        print("FAILED:", FAIL)
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())

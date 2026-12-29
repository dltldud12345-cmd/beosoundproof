#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Slot 2 — 2026-12-30 대표 확정 4건 검증.

  ① 02 투톤 반반(50:50) — 표준 벽체 2,000 → 1,000/1,000 · 저층 외고 1,800 → 800/800
     (03 시그니처 800/1,200 · 저층 1,000/600 은 그대로 유지)
  ② 02 투톤 기본 조합 low: 'beige_d' (연베이지 상단 + 진베이지 하단)
  ③ 베오 추천 조합 12종 (01 스탠다드 4 · 02 투톤 4 · 03 시그니처 4)
  ④ 한경희마루 RG-LT3203 재고 3색(001·003·008) / 주문재 5색(002·004·005·006·007) 표시

실행:
    LD_LIBRARY_PATH=/workspace/sysroot/usr/lib/x86_64-linux-gnu \
      python3 scripts/verify-slot2-twotone-20261230.py --shots /workspace/deliverables/2026-12-30-slot2-twotone-presets-stock
"""
import argparse
import base64
import functools
import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import threading
import time
from urllib.parse import quote

for _lib in ("/workspace/sysroot/usr/lib/x86_64-linux-gnu",):
    if os.path.isdir(_lib):
        os.environ["LD_LIBRARY_PATH"] = _lib + ":" + os.environ.get("LD_LIBRARY_PATH", "")

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8921
SITE = quote("테스트현장")
TOKEN = "a" * 32

STUB_JS = """
(function(){
  try { localStorage.setItem('beo_relocation_admin_key', 'localtest'); } catch(e){}
  window.fetch = function(url, opt){
    return Promise.resolve({ ok: true, status: 200, text: function(){
      return Promise.resolve('{"ok":true,"quotes":[]}'); } });
  };
})();
"""

PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print("PASS  " + name + ("  — " + str(detail)[:260] if detail else ""))
    else:
        FAIL.append(name)
        print("FAIL  " + name + ("  — " + str(detail)[:420] if detail else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def b64u(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def contract_obj(w=2000, d=2000, h=2195, amt=3000000):
    return {"v": 1, "t": "c", "id": "20261230-TEST", "n": "고객A", "g": "single", "w": w, "d": d, "h": h,
            "dw": 700, "amt": amt, "dep": 1, "dd": "2026-12-29", "dp": amt // 2, "bl": amt - amt // 2,
            "ds": "front", "da": "right", "hg": "right", "df": 1, "m": "",
            "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""}}


# ---------- care-admin / care-doc 모의 고객 (가명) ----------
CASES = [
    {"key": "art_std", "id": "11111111-2222-3333-4444-555566667001", "name": "고객가",
     "grade": "싱글", "brand": "[신규부스] 슈퍼싱글", "w": 2000, "d": 2000, "h": 2195, "amt": 3600000,
     "opt": {"fin": "art", "ab": "beige", "low": "beige_d", "sl": "oak"}, "doc_slat": "001 내추럴 오크"},
    {"key": "art_low", "id": "11111111-2222-3333-4444-555566667002", "name": "고객나",
     "grade": "싱글", "brand": "[신규부스] 슈퍼싱글", "w": 2000, "d": 2000, "h": 1800, "amt": 3600000,
     "opt": {"fin": "art", "ab": "beige", "low": "beige_d", "sl": "dark"}, "doc_slat": "008 다크 월넛"},
    {"key": "slat_std", "id": "11111111-2222-3333-4444-555566667003", "name": "고객다",
     "grade": "싱글", "brand": "[신규부스] 슈퍼싱글", "w": 2000, "d": 2000, "h": 2195, "amt": 3600000,
     "opt": {"fin": "slat", "ab": "white", "sl": "walnut"}, "doc_slat": "002 미디엄 월넛"},
    {"key": "off_std", "id": "11111111-2222-3333-4444-555566667004", "name": "고객라",
     "grade": "싱글", "brand": "[신규부스] 슈퍼싱글", "w": 2000, "d": 2000, "h": 2195, "amt": 3600000,
     "opt": {"fin": "off", "ab": "white", "sl": "white"}, "doc_slat": "003 화이트"},
]


def quote_row(c):
    memo = ("[등급] 슈퍼싱글\n"
            "[규격] " + format(c["w"], ",") + " × " + format(c["d"], ",") + " · 외고 " + format(c["h"], ",") + " · 문 폭 600\n"
            "[진행]예약확정\n"
            "[문] 정면 · 우경첩 · 우측 구석\n"
            "[금액]공급가액 " + format(int(c["amt"] / 1.1), ",") + " / 부가세 " + format(int(c["amt"] - int(c["amt"] / 1.1)), ",") +
            " / 합계 " + format(c["amt"], ",") + " / 계약금 " + format(int(c["amt"] / 2), ",") + "\n"
            "[결제·증빙] 카드결제\n[라인타공 1면] " + c.get("doc_slat", "001 내추럴 오크") + "\n[케어1] 2026-12-28 10:20")
    return {"id": c["id"], "customer_name": c["name"], "customer_phone": "010-0000-0000",
            "booth_type": c["grade"], "brand": c["brand"],
            "width_mm": c["w"], "depth_mm": c["d"], "height_mm": c["h"],
            "from_region": "신규설치", "from_floor": "", "from_elevator": None,
            "to_region": "서울시 모의구 샘플동", "to_floor": "", "to_elevator": "있음",
            "status": "contacted", "photos": [], "desired_date": None, "date_flexible": True,
            "created_at": "2026-12-27T09:15:15.736705+00:00",
            "updated_at": "2026-12-28T13:25:08.079909+00:00", "memo": memo}


def make_route(state):
    def handler(route, request):
        u = request.url
        if "127.0.0.1" in u or "localhost" in u:
            route.continue_()
            return
        if "supabase.co" in u:
            try:
                payload = json.loads(request.post_data or "{}")
            except Exception:
                payload = {}
            name = u.rsplit("/", 1)[-1].split("?")[0]
            if name == "relocation_admin":
                act = payload.get("p_action")
                data = {"ok": True, "quotes": state["quotes"]} if act == "list" else {"ok": True}
            elif name == "care_admin":
                act = payload.get("p_action")
                if act == "state":
                    data = {"ok": True, "orders": [{"id": c["id"], "token": TOKEN} for c in CASES]}
                else:
                    data = {"ok": True, "inquiries": []}
            else:
                data = {"ok": True}
            route.fulfill(status=200, content_type="application/json", body=json.dumps(data, ensure_ascii=False))
            return
        route.fulfill(status=200, content_type="text/plain", body="")
    return handler


def opt_code_js(c):
    """페이지 안에서 옵션 결과 코드(?r=) 생성 — low 포함."""
    sel = c.get("opt") or {}
    js_sel = {k: sel[k] for k in ("win", "wp", "s2", "sf2", "fin", "ab", "low", "sl", "fv") if k in sel}
    contract = contract_obj(c["w"], c["d"], c["h"], c["amt"])
    contract["n"] = c["name"]
    return ("(function(){ var c = BEOOption.normalizeContract(%s); var s = BEOOption.defaultSel(c); "
            "s = Object.assign(s, %s); return BEOOption.encodeResult(c, s); })()"
            % (json.dumps(contract, ensure_ascii=False), json.dumps(js_sel, ensure_ascii=False)))


def wait_for(fn, timeout=25, step=0.15):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(step)
    return False


def syntax_ok(fn):
    """인라인 <script> · assets/*.js 를 esprima 로 구문 검사."""
    try:
        import esprima
    except Exception:
        return None, "esprima 없음"
    path = os.path.join(ROOT, fn)
    src = open(path, encoding="utf-8").read()
    if fn.endswith(".js"):
        blocks = [src]
    else:
        blocks = re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*application/ld\+json)[^>]*>(.*?)</script>", src, re.S)
    for i, b in enumerate(blocks):
        if not b.strip():
            continue
        try:
            esprima.parseScript(b)
        except Exception as e:
            return False, "%s block %d: %s" % (fn, i, str(e)[:200])
    return True, "ok"


EXPECT_PRESETS = {
    "off": [
        ("basic", "연베이지 × 메이플", {"fin": "off", "ab": "beige", "sl": "maple", "fl": "oak"}, "BEST"),
        ("white-oak", "화이트 × 내추럴 오크", {"fin": "off", "ab": "white", "sl": "oak", "fl": "oak"}, None),
        ("gray-ash", "연그레이 × 애쉬 오크", {"fin": "off", "ab": "gray_l", "sl": "ash", "fl": "oak"}, None),
        ("gray-dark", "진그레이 × 다크 월넛", {"fin": "off", "ab": "gray_d", "sl": "dark", "fl": "oak"}, None),
    ],
    "art": [
        ("twotone-beige-d", "연베이지 × 진베이지", {"fin": "art", "ab": "beige", "low": "beige_d", "sl": "oak", "fl": "oak"}, "BEST"),
        ("twotone-white-beige", "화이트 × 연베이지", {"fin": "art", "ab": "white", "low": "beige", "sl": "oak", "fl": "oak"}, None),
        ("twotone-white-gray", "화이트 × 연그레이", {"fin": "art", "ab": "white", "low": "gray_l", "sl": "white", "fl": "oak"}, None),
        ("twotone-gray-black", "연그레이 × 블랙", {"fin": "art", "ab": "gray_l", "low": "black", "sl": "dark", "fl": "oak"}, None),
    ],
    "slat": [
        ("slat", "연베이지 × 내추럴 오크", {"fin": "slat", "ab": "beige", "sl": "oak", "fl": "oak"}, "추천"),
        ("slat-white-whitewash", "화이트 × 화이트워시", {"fin": "slat", "ab": "white", "sl": "whitewash", "fl": "oak"}, None),
        ("slat-beige-walnut", "진베이지 × 미디엄 월넛", {"fin": "slat", "ab": "beige_d", "sl": "walnut", "fl": "oak"}, None),
        ("slat-black-ash", "블랙 × 애쉬 오크", {"fin": "slat", "ab": "black", "sl": "ash", "fl": "oak"}, None),
    ],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/deliverables/2026-12-30-slot2-twotone-presets-stock")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    os.chdir(ROOT)

    # ---------- 0) 정적 검사 ----------
    print("\n[0] 정적 검사 — copy-guard · 구문")
    cg = subprocess.run([sys.executable, "scripts/check-copy-guard.py", "--strict"],
                        cwd=ROOT, capture_output=True, text=True)
    check("0-1 copy-guard --strict 검출 0건 (exit 0)", cg.returncode == 0 and "검출 0건" in (cg.stdout + cg.stderr),
          (cg.stdout + cg.stderr).strip().splitlines()[-1] if (cg.stdout + cg.stderr).strip() else "")
    for fn in ("assets/option-select.js", "options.html", "blueprint.html", "care-doc.html", "care-admin.html", "admin.html"):
        ok, detail = syntax_ok(fn)
        if ok is None:
            print("SKIP  0-2 구문 검사 — " + detail)
        else:
            check("0-2 구문 %s" % fn, ok, detail)

    srv = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/" % srv.server_address[1]

    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])

        # ---------- B) BEOOption 로직 ----------
        print("\n[B] option-select.js 로직")
        ctx = br.new_context(viewport={"width": 390, "height": 844})
        pg = ctx.new_page()
        pg.goto(base + "options.html", wait_until="load")
        pg.wait_for_function("() => !!window.BEOOption")
        L = pg.evaluate("""() => {
          const O = window.BEOOption;
          return {
            n: O.PRESETS.length,
            presets: O.PRESETS.map(p => ({ id: p.id, name: p.name, trim: p.trim, badge: p.badge || null, set: p.set })),
            artStd: O.artSplitOf(2195), art2000: O.artSplitOf(2000), art1800: O.artSplitOf(1800), art1600: O.artSplitOf(1600),
            toneStd: O.toneSplitOf(2195), tone1800: O.toneSplitOf(1800),
            defSelLow: O.defaultSel(null).low,
            normLow: O.normalizeSel({ fin: 'art' }, null).low,
            stock: O.SLAT.map(s => [s.code, s.label, !!s.stock]),
            stockLabel: O.SLAT.map(s => O.slatStockLabel(s.v)),
            presetOn: O.PRESETS.map(p => O.presetOn(p, O.normalizeSel(Object.assign({}, p.set), null))),
            badSlat: O.PRESETS.filter(p => p.set.fin === 'slat' && O.TONE_SLAT.indexOf(p.set.sl) < 0).map(p => p.id),
            artText: O.artSplitText({ h: 2195 }), artTextLow: O.artSplitText({ h: 1800 }),
            toneText: O.toneSplitText({ h: 2195 }), toneTextLow: O.toneSplitText({ h: 1800 })
          };
        }""")
        ctx.close()
        check("B1 추천 조합 12종 (스탠다드 4 · 투톤 4 · 시그니처 4)", L["n"] == 12
              and all(sum(1 for p in L["presets"] if p["set"]["fin"] == f) == 4 for f in ("off", "art", "slat")),
              "%d종" % L["n"])
        for fin, exp in EXPECT_PRESETS.items():
            got = [p for p in L["presets"] if p["set"]["fin"] == fin]
            ok = len(got) == len(exp) and all(
                got[i]["id"] == exp[i][0] and got[i]["name"] == exp[i][1] and got[i]["set"] == exp[i][2]
                and got[i]["badge"] == exp[i][3] for i in range(len(exp)))
            check("B2-%s 추천 조합 내용 (id·이름·set·badge)" % fin, ok,
                  [(g["id"], g["name"], g["badge"]) for g in got] if not ok else "")
        check("B3 02 투톤 반반 — 표준 외고 2,195 → 벽체 2,000 → 1,000/1,000 (외고 2,000 → 벽체 1,800 → 900/900)",
              L["artStd"]["low"] == 1000 and L["artStd"]["high"] == 1000 and L["artStd"]["wall"] == 2000
              and L["art2000"]["low"] == 900 and L["art2000"]["high"] == 900 and L["art2000"]["wall"] == 1800,
              (L["artStd"], L["art2000"]))
        check("B4 02 투톤 반반 — 저층 외고 1,800 → 벽체 1,600 → 800/800 (외고 1,600 → 벽체 1,400 → 700/700)",
              L["art1800"]["low"] == 800 and L["art1800"]["high"] == 800 and L["art1800"]["wall"] == 1600
              and L["art1600"]["low"] == 700 and L["art1600"]["high"] == 700, (L["art1800"], L["art1600"]))
        check("B5 03 시그니처 유지 — 표준 800/1,200 · 저층 1,000/600 (toneSplit 그대로)",
              L["toneStd"]["low"] == 800 and L["toneStd"]["high"] == 1200
              and L["tone1800"]["low"] == 1000 and L["tone1800"]["high"] == 600, (L["toneStd"], L["tone1800"]))
        check("B6 안내 문구 — artSplitText 표준 '하단 1,000 · 상단 1,000' · 저층 '하단 800 · 상단 800' / toneSplitText 그대로",
              L["artText"] == "하단 1,000 · 상단 1,000" and L["artTextLow"] == "하단 800 · 상단 800"
              and L["toneText"] == "하단 800 · 상단 1,200" and L["toneTextLow"] == "하단 1,000 · 상단 600",
              (L["artText"], L["artTextLow"], L["toneText"], L["toneTextLow"]))
        check("B7 02 투톤 기본값 low='beige_d' (defaultSel · normalizeSel fallback)",
              L["defSelLow"] == "beige_d" and L["normLow"] == "beige_d", (L["defSelLow"], L["normLow"]))
        check("B8 12종 모두 선택 상태 인식 (presetOn true)",
              all(L["presetOn"]) and len(L["presetOn"]) == 12, L["presetOn"])
        check("B9 03 시그니처 4종 하단 세로결 — TONE_SLAT(001·002·004·007) 안의 키만", len(L["badSlat"]) == 0, L["badSlat"])
        exp_stock = [("001", "내추럴 오크", True), ("002", "미디엄 월넛", False), ("003", "화이트", True),
                     ("004", "화이트워시", False), ("005", "메이플", False), ("006", "티크", False),
                     ("007", "애쉬 오크", False), ("008", "다크 월넛", True)]
        check("B10 재고 3색(001·003·008) / 주문재 5색 플래그", L["stock"] == [list(x) for x in exp_stock], L["stock"])
        check("B11 slatStockLabel — 재고/주문재 라벨",
              L["stockLabel"] == ["재고", "주문재", "재고", "주문재", "주문재", "주문재", "주문재", "재고"], L["stockLabel"])

        # ---------- C) options.html UI ----------
        print("\n[C] options.html UI (390 · 820 · 1440)")
        code = b64u(contract_obj(2000, 2000, 2195))
        for vw, vh in ((390, 844), (820, 1180), (1440, 900)):
            rec = {"console": [], "pageerror": []}
            ctx = br.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2,
                                 timezone_id="Asia/Seoul", locale="ko-KR")
            pg = ctx.new_page()
            pg.on("console", lambda m: rec["console"].append(m.text[:200]) if m.type == "error" else None)
            pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:200]))
            pg.goto(base + "options.html?c=" + code, wait_until="load")
            wait_for(lambda: pg.evaluate("!!document.querySelector('.fin')"), 15)
            time.sleep(0.5)

            # default — 01 스탠다드 · 재고/주문재 스와치
            sw = pg.evaluate("""() => Array.from(document.querySelectorAll('[data-act="sl"]')).map(b => [b.dataset.v, b.dataset.stock, b.innerText.replace(/\\n/g,'|')])""")
            check("C1[%d] 01 스탠다드 — 라인타공 8색 · 재고 3 / 주문재 5 배지" % vw,
                  len(sw) == 8 and sum(1 for s in sw if s[1] == "1") == 3 and sum(1 for s in sw if s[1] == "0") == 5
                  and [s[0] for s in sw if s[1] == "1"] == ["oak", "white", "dark"]
                  and sw[0][2].endswith("재고") and sw[1][2].endswith("주문재"), sw)
            check("C1[%d] 390/820/1440 가로 넘침 0" % vw,
                  pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)

            # 02 투톤
            pg.click('[data-act="fin"][data-v="art"]')
            time.sleep(0.4)
            art = pg.evaluate("""() => {
              const T = e => e ? e.innerText.replace(/\\n/g,'|') : '';
              const svg = document.querySelector('#previewSvg');
              const rects = svg ? Array.from(svg.querySelectorAll('rect')).filter(r => r.getAttribute('width')==='168' && +r.getAttribute('y') < 220)
                                  .map(r => [+r.getAttribute('y'), +r.getAttribute('height')]) : [];
              return {
                finTxt: T(document.querySelector('.fin[data-v="art"]')),
                presets: Array.from(document.querySelectorAll('.preset')).map(b => [b.dataset.v, b.getAttribute('aria-pressed'), T(b)]),
                hints: Array.from(document.querySelectorAll('.subhead .hint')).map(e => e.innerText),
                notes: Array.from(document.querySelectorAll('.sec-note')).map(e => e.innerText),
                svg: svg ? {fin: svg.dataset.fin, ab: svg.dataset.ab, low: svg.dataset.low, sl: svg.dataset.sl} : null,
                rects
              };
            }""")
            check("C2[%d] 02 투톤 카드 — '상·하 반반 아트보드'" % vw, "상·하 반반 아트보드" in art["finTxt"], art["finTxt"])
            exp_art_names = ["연베이지 × 진베이지", "화이트 × 연베이지", "화이트 × 연그레이", "연그레이 × 블랙"]
            check("C2[%d] 02 투톤 추천 4종 — 이름 · 기본 연베이지×진베이지 BEST 선택" % vw,
                  [p[1] for p in art["presets"]] == ["true", "false", "false", "false"]
                  and all(exp_art_names[i] in art["presets"][i][2] for i in range(4))
                  and "BEST" in art["presets"][0][2], [p[2] for p in art["presets"]])
            check("C2[%d] 02 투톤 기본값 — 상단 연베이지 + 하단 진베이지(beige_d)" % vw,
                  art["svg"] and art["svg"]["fin"] == "art" and art["svg"]["ab"] == "beige" and art["svg"]["low"] == "beige_d", art["svg"])
            check("C2[%d] 02 투톤 분할 안내 — 상단 1,000mm · 반반 / 하단 1,000mm · 반반" % vw,
                  "상단 1,000mm · 반반" in art["hints"] and "하단 1,000mm · 반반" in art["hints"], art["hints"][:8])
            check("C2[%d] 02 투톤 설명 — '하단 1,000 · 상단 1,000'" % vw,
                  any("하단 1,000 · 상단 1,000" in n and "반반" in n for n in art["notes"]), art["notes"])
            top_h = art["rects"][0][1] if len(art["rects"]) >= 2 else 0
            low_h = art["rects"][1][1] if len(art["rects"]) >= 2 else -1
            check("C2[%d] 02 투톤 2D 미리보기 — 분할선 정확히 반반 (상단 %s · 하단 %s)" % (vw, top_h, low_h),
                  top_h == low_h and top_h > 0, art["rects"][:3])
            pg.locator("#moodSection").scroll_into_view_if_needed()
            time.sleep(0.3)
            pg.locator("#moodSection").screenshot(path=os.path.join(args.shots, "options_%d_art_mood.png" % vw))
            pg.locator("#detailSection").screenshot(path=os.path.join(args.shots, "options_%d_art_detail.png" % vw))

            # 02 투톤 3번째 추천 조합 — 화이트 × 연그레이 (sl = 003 화이트)
            pg.click('.preset[data-v="twotone-white-gray"]')
            time.sleep(0.35)
            st3 = pg.evaluate("() => { const s=document.querySelector('#previewSvg').dataset; return {ab:s.ab, low:s.low, sl:s.sl, fin:s.fin, pressed: document.querySelector('.preset[data-v=\"twotone-white-gray\"]').getAttribute('aria-pressed')}; }")
            check("C3[%d] 추천 '화이트 × 연그레이' → 상단 화이트 · 하단 연그레이 · 라인타공 003 화이트" % vw,
                  st3 == {"ab": "white", "low": "gray_l", "sl": "white", "fin": "art", "pressed": "true"}, st3)
            pg.click('.preset[data-v="twotone-gray-black"]')
            time.sleep(0.35)
            st4 = pg.evaluate("() => { const s=document.querySelector('#previewSvg').dataset; return {ab:s.ab, low:s.low, sl:s.sl, fin:s.fin, pressed: document.querySelector('.preset[data-v=\"twotone-gray-black\"]').getAttribute('aria-pressed')}; }")
            check("C3[%d] 추천 '연그레이 × 블랙' → 상단 연그레이 · 하단 블랙 · 라인타공 008 다크 월넛" % vw,
                  st4 == {"ab": "gray_l", "low": "black", "sl": "dark", "fin": "art", "pressed": "true"}, st4)

            # 03 시그니처 — 800/1,200 유지
            pg.click('[data-act="fin"][data-v="slat"]')
            time.sleep(0.4)
            slt = pg.evaluate("""() => {
              const T = e => e ? e.innerText.replace(/\\n/g,'|') : '';
              return {
                finTxt: T(document.querySelector('.fin[data-v="slat"]')),
                presets: Array.from(document.querySelectorAll('.preset')).map(b => [b.dataset.v, b.getAttribute('aria-pressed'), T(b)]),
                hints: Array.from(document.querySelectorAll('.subhead .hint')).map(e => e.innerText),
                notes: Array.from(document.querySelectorAll('.sec-note')).map(e => e.innerText),
                sw: Array.from(document.querySelectorAll('[data-act="sl"]')).map(b => [b.dataset.v, b.dataset.stock, b.innerText.replace(/\\n/g,'|')]),
                svg: (() => { const s=document.querySelector('#previewSvg').dataset; return {fin:s.fin, ab:s.ab, sl:s.sl}; })()
              };
            }""")
            exp_slat_names = ["연베이지 × 내추럴 오크", "화이트 × 화이트워시", "진베이지 × 미디엄 월넛", "블랙 × 애쉬 오크"]
            check("C4[%d] 03 시그니처 카드 — 하단 세로결 800 + 상단 아트보드 1,200 유지" % vw,
                  "하단 세로결 800" in slt["finTxt"] and "상단 아트보드 1,200" in slt["finTxt"], slt["finTxt"])
            check("C4[%d] 03 시그니처 추천 4종 — 새 조합 · 첫 '추천' 배지 · 부제 800/1,200" % vw,
                  all(exp_slat_names[i] in slt["presets"][i][2] for i in range(4))
                  and "추천" in slt["presets"][0][2]
                  and all("하단 세로결 800 + 상단 아트보드 1,200" in p[2] for p in slt["presets"]),
                  [p[2] for p in slt["presets"]])
            check("C4[%d] 03 시그니처 세로결 색 4종 — 001 재고 · 002·004·007 주문재" % vw,
                  [s[0] for s in slt["sw"]] == ["oak", "walnut", "whitewash", "ash"]
                  and [s[1] for s in slt["sw"]] == ["1", "0", "0", "0"], slt["sw"])
            check("C4[%d] 03 시그니처 설명 — '하단 800 · 상단 1,200' · 라인타공판 600×2,400 기준 · 로스 0mm" % vw,
                  any("하단 800 · 상단 1,200" in n and "로스 0mm" in n for n in slt["notes"]), slt["notes"])
            pg.locator("#moodSection").scroll_into_view_if_needed()
            time.sleep(0.3)
            pg.locator("#moodSection").screenshot(path=os.path.join(args.shots, "options_%d_slat_mood.png" % vw))
            pg.locator("#detailSection").screenshot(path=os.path.join(args.shots, "options_%d_slat_detail.png" % vw))
            pg.click('.preset[data-v="slat-black-ash"]')
            time.sleep(0.35)
            st5 = pg.evaluate("() => { const s=document.querySelector('#previewSvg').dataset; return {fin:s.fin, ab:s.ab, sl:s.sl, pressed: document.querySelector('.preset[data-v=\"slat-black-ash\"]').getAttribute('aria-pressed')}; }")
            check("C5[%d] 시그니처 '블랙 × 애쉬 오크' 선택 → 상단 블랙 · 하단 세로결 007 애쉬 오크" % vw,
                  st5 == {"fin": "slat", "ab": "black", "sl": "ash", "pressed": "true"}, st5)
            check("C6[%d] 콘솔 오류 0 · 페이지 예외 0" % vw, not rec["console"] and not rec["pageerror"],
                  rec["console"][:2] + rec["pageerror"][:2])
            ctx.close()

        # ---------- C7) 저층 외고 1,800 — 02 투톤 800/800 · 03 시그니처 1,000/600 ----------
        print("\n[C7] 저층 외고 1,800 — 02 투톤 800/800 · 03 시그니처 1,000/600")
        ctx = br.new_context(viewport={"width": 390, "height": 844})
        pg = ctx.new_page()
        code_low = b64u(contract_obj(2000, 2000, 1800))
        pg.goto(base + "options.html?c=" + code_low, wait_until="load")
        wait_for(lambda: pg.evaluate("!!document.querySelector('.fin')"), 15)
        time.sleep(0.4)
        pg.click('[data-act="fin"][data-v="art"]')
        time.sleep(0.4)
        low_art = pg.evaluate("""() => {
          const svg = document.querySelector('#previewSvg');
          const rects = Array.from(svg.querySelectorAll('rect')).filter(r => r.getAttribute('width')==='168' && +r.getAttribute('y') < 220).map(r => +r.getAttribute('height'));
          return { hints: Array.from(document.querySelectorAll('.subhead .hint')).map(e => e.innerText),
                   notes: Array.from(document.querySelectorAll('.sec-note')).map(e => e.innerText), rects,
                   svgLow: svg.dataset.low, svgAb: svg.dataset.ab };
        }""")
        check("C7-1 저층 02 투톤 — 상단 800mm · 반반 / 하단 800mm · 반반",
              "상단 800mm · 반반" in low_art["hints"] and "하단 800mm · 반반" in low_art["hints"], low_art["hints"][:8])
        check("C7-2 저층 02 투톤 설명 — '하단 800 · 상단 800' · 2D 분할 반반(상단·하단 높이 같음)",
              any("하단 800 · 상단 800" in n for n in low_art["notes"])
              and len(low_art["rects"]) >= 2 and low_art["rects"][0] == low_art["rects"][1], low_art)
        check("C7-3 저층 02 투톤 기본값 여전히 진베이지(beige_d)", low_art["svgLow"] == "beige_d" and low_art["svgAb"] == "beige", (low_art["svgAb"], low_art["svgLow"]))
        pg.locator("#detailSection").screenshot(path=os.path.join(args.shots, "options_390_low1800_art_detail.png"))
        pg.click('[data-act="fin"][data-v="slat"]')
        time.sleep(0.4)
        low_slat = pg.evaluate("() => ({ notes: Array.from(document.querySelectorAll('.sec-note')).map(e => e.innerText), hints: Array.from(document.querySelectorAll('.subhead .hint')).map(e => e.innerText) })")
        check("C7-4 저층 03 시그니처 — '하단 1,000 · 상단 600' 유지 (변화 없음)",
              any("하단 1,000 · 상단 600" in n for n in low_slat["notes"]), low_slat["notes"])
        ctx.close()

        # ---------- D) blueprint.html ----------
        print("\n[D] blueprint.html — 02 투톤 반반 발주 분할 · 03 시그니처 유지")
        def bp_probe(h, fin, low=None):
            rec = {"console": [], "pageerror": []}
            ctx = br.new_context(viewport={"width": 1440, "height": 1000}, timezone_id="Asia/Seoul", locale="ko-KR")
            pg = ctx.new_page()
            pg.add_init_script(STUB_JS)
            pg.on("console", lambda m: rec["console"].append(m.text[:200]) if m.type == "error" else None)
            pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:200]))
            qs = "w=2000&d=2000&h=%d&dw=700&gr=single&ds=front&da=center&hg=right&lf=back&site=%s&fin=%s" % (h, SITE, fin)
            if low:
                qs += "&low=" + quote(low)
            pg.goto(base + "blueprint.html?" + qs, wait_until="load")
            wait_for(lambda: pg.evaluate("!!(window.__beo && window.__beo.model)"), 20)
            time.sleep(0.6)
            r = pg.evaluate("""() => { const m = window.__beo.model; const b = window.__beo.bnbOrder(m, m.inp); const sp = window.__beo.slatPlan(m, m.inp);
              return { fin: m.inp.fin, wallTop: m.wallTop, artH: m.artH, lowH: b.lowH, upH: b.upH, lowColor: b.lowColor,
                       groups: b.groups.map(g => g.header), tnote: (document.querySelector('#trimNote')||{}).innerText || '',
                       lowHint: (document.querySelector('#bbLowHint')||{}).textContent || '',
                       lowSel: document.querySelector('#bbLow') ? document.querySelector('#bbLow').value : null,
                       slatLower: sp.lowerH, slatUpper: sp.upperH }; }""")
            return pg, ctx, rec, r

        pg, ctx, rec, r = bp_probe(2195, "art", "진베이지")
        check("D1 02 투톤 표준(2,000) — 하단 1,000 / 상단 980 (벽체 2,000 ÷ 2 반반 · 아트보드 1,980)",
              r["wallTop"] == 2000 and r["artH"] == 1980 and r["lowH"] == 1000 and r["upH"] == 980
              and "1000쪽 면치기 (하단 1,000) · 진베이지" in r["groups"]
              and any(g.startswith("980쪽 면치기 (상단") and g.endswith("· 연베이지") for g in r["groups"]),
              {"lowH": r["lowH"], "upH": r["upH"], "groups": r["groups"]})
        check("D2 02 투톤 trimNote — '상단 연베이지 980 · 하단 진베이지 1,000 반반' · lowHint '아래쪽 1,000 · 반반 · 6색'",
              "상단 연베이지 980" in r["tnote"] and "하단 진베이지 1,000" in r["tnote"] and "반반" in r["tnote"]
              and r["lowHint"] == "아래쪽 1,000 · 반반 · 6색", (r["tnote"][:120], r["lowHint"]))
        check("D3 02 투톤 콘솔 오류 0", not rec["console"] and not rec["pageerror"], rec["console"][:2] + rec["pageerror"][:2])
        pg.screenshot(path=os.path.join(args.shots, "blueprint_1440_art_2195.png"), full_page=False)
        ctx.close()

        pg, ctx, rec, r = bp_probe(1800, "art", "진베이지")
        check("D4 02 투톤 저층(외고 1,800 → 벽체 1,600) — 하단 800 / 상단 780 (반반)",
              r["wallTop"] == 1600 and r["artH"] == 1580 and r["lowH"] == 800 and r["upH"] == 780
              and "800쪽 면치기 (하단 800) · 진베이지" in r["groups"]
              and any(g.startswith("780쪽 면치기 (상단") for g in r["groups"])
              and "하단 진베이지 800" in r["tnote"] and r["lowHint"] == "아래쪽 800 · 반반 · 6색",
              {"lowH": r["lowH"], "upH": r["upH"], "groups": r["groups"], "lowHint": r["lowHint"]})
        check("D5 02 투톤 저층 콘솔 오류 0", not rec["console"] and not rec["pageerror"], rec["console"][:2] + rec["pageerror"][:2])
        ctx.close()

        pg, ctx, rec, r = bp_probe(2195, "slat")
        check("D6 03 시그니처 표준 유지 — 하단 세로결 800 + 상단 아트보드 1,180 (1,980 − 800)",
              r["slatLower"] == 800 and r["slatUpper"] == 1180 and r["upH"] == 1180
              and "하단 세로결 800" in r["tnote"] and "내경 1980 − 800" in " ".join(r["groups"]),
              {"slatLower": r["slatLower"], "slatUpper": r["slatUpper"], "groups": r["groups"]})
        check("D7 03 시그니처 표준 콘솔 오류 0", not rec["console"] and not rec["pageerror"], rec["console"][:2] + rec["pageerror"][:2])
        ctx.close()

        pg, ctx, rec, r = bp_probe(1800, "slat")
        check("D8 03 시그니처 저층 유지 — 하단 세로결 800 + 상단 아트보드 780 (1,580 − 800)",
              r["slatLower"] == 800 and r["slatUpper"] == 780 and r["upH"] == 780, (r["slatLower"], r["slatUpper"]))
        ctx.close()

        pg, ctx, rec, r = bp_probe(2195, "art")
        check("D9 blueprint 02 투톤 하단 기본 색 = 진베이지 (low 파라미터 없을 때)",
              r["lowSel"] == "진베이지" and r["lowColor"] == "진베이지", r["lowSel"])
        ctx.close()

        # ---------- E) care-admin · care-doc (모의 Supabase) ----------
        print("\n[E] care-admin 발주표 · care-doc 문서 — 02 투톤 반반 · 재고/주문재")
        state = {"quotes": [quote_row(c) for c in CASES], "updates": []}

        # E1) care-admin — 02 투톤 발주표 확정 분할
        rec = {"console": [], "pageerror": []}
        ctx = br.new_context(viewport={"width": 1280, "height": 900}, timezone_id="Asia/Seoul", locale="ko-KR")
        ctx.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','test-admin-key');}catch(e){}")
        pg = ctx.new_page()
        pg.on("console", lambda m: rec["console"].append(m.text[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:200]))
        pg.route("**/*", make_route(state))
        pg.goto(base + "care-admin.html", wait_until="load")
        check("E0 care-admin 로드", wait_for(lambda: pg.evaluate("!!document.querySelector('[data-cid=\"%s\"]')" % CASES[0]["id"]), 25))
        time.sleep(0.5)
        for c in CASES:
            qid = c["id"]
            pg.evaluate("""(qid) => { const b = document.querySelector('[data-cid="'+qid+'"]'); if(!b) return; const f = b.querySelector('[data-fold]'); if (f && f.getAttribute('aria-expanded') !== 'true') f.click(); }""", qid)
            time.sleep(0.3)
            code_r = pg.evaluate(opt_code_js(c))
            pg.evaluate("""([qid, url]) => { const b = document.querySelector('[data-cid="'+qid+'"]'); const d = b.querySelector('details.opt-res'); if (d) d.open = true;
                const ta = b.querySelector('[data-optimport]'); if (ta) ta.value = url; const lb = b.querySelector('[data-optload]'); if (lb) lb.click(); }""",
                        [qid, "https://beosoundproof.com/care-beta.html?token=" + TOKEN + "&r=" + code_r])
            wait_for(lambda: pg.evaluate("!!document.querySelector('[data-cid=\"%s\"] [data-optresult]')" % qid), 10)
            time.sleep(0.4)
            pg.evaluate("(qid) => { const b = document.querySelector('[data-ordsup=\"'+qid+'\"]'); if (b) b.click(); }", qid)
            ok_pk = wait_for(lambda: pg.evaluate("!!document.querySelector('.pk-page') && document.querySelector('.pk-page').innerText.indexOf('한경희') >= 0"), 30)
            time.sleep(0.4)
            pk = pg.evaluate("""() => { const p = document.querySelector('.pk-page'); if (!p) return null;
                return { txt: p.innerText.replace(/\\s+/g, ' ').trim(), stk: Array.from(p.querySelectorAll('.pk-stk')).map(e => e.innerText) }; }""")
            if not ok_pk or not pk:
                check("E1[%s] 한경희·비앤비 발주표 모달 열림" % c["key"], False, rec["console"][:2] + rec["pageerror"][:2])
            else:
                t = pk["txt"]
                if c["key"] == "art_std":
                    check("E1[art_std] 02 투톤 표준 — '하단 1,000 / 상단 980' · 상·하 반반 문구",
                          "02 투톤 재단: 하단 1,000 / 상단 980" in t and "반반(50:50)" in t, t[t.find("02 투톤 재단"):t.find("02 투톤 재단") + 110])
                    check("E1[art_std] 발주표 머리 — 1000쪽 면치기 (하단 1,000) · 진베이지 / 980쪽 … · 연베이지",
                          "1000쪽 면치기 (하단 1,000) · 진베이지" in t and "980쪽 면치기" in t and "연베이지" in t, t[:200])
                    check("E1[art_std] 라인타공 재고 배지 — 내추럴 오크(001) 재고", "재고" in pk["stk"], pk["stk"])
                if c["key"] == "art_low":
                    check("E1[art_low] 02 투톤 저층 — '하단 800 / 상단 780' · 반반",
                          "02 투톤 재단: 하단 800 / 상단 780" in t and "벽체 1,600 ÷ 2 = 800" in t, t[t.find("02 투톤 재단"):t.find("02 투톤 재단") + 120])
                    check("E1[art_low] 발주표 머리 — 800쪽 면치기 (하단 800) · 진베이지 / 780쪽 … · 연베이지",
                          "800쪽 면치기 (하단 800) · 진베이지" in t and "780쪽 면치기" in t, t[:260])
                    check("E1[art_low] 라인타공 재고 배지 — 다크 월넛(008) 재고", "재고" in pk["stk"], pk["stk"])
                if c["key"] == "slat_std":
                    check("E1[slat_std] 03 시그니처 — '하단 800 / 상단 1,180' 유지 (분할 변경 없음)",
                          "03 시그니처 확정 분할: 하단 800 / 상단 1,180" in t or "하단 800" in t and "1,180" in t,
                          t[t.find("03 시그니처 확정 분할"):t.find("03 시그니처 확정 분할") + 90])
                    check("E1[slat_std] 라인타공 주문재 배지 — 미디엄 월넛(002) 주문재", "주문재" in pk["stk"], pk["stk"])
                if c["key"] == "off_std":
                    check("E1[off_std] 01 스탠다드 — 재고 배지 화이트(003)",
                          "재고" in pk["stk"], pk["stk"])
                check("E1[%s] 발주표에 금액·단가 노출 0" % c["key"],
                      not re.search(r"\d[\d,]*원", t) and "원가·단가는 담지 않았습니다" in t, t.count("원"))
            pg.keyboard.press("Escape")
            time.sleep(0.3)
        check("E2 care-admin 콘솔 오류 0 · 페이지 예외 0", not rec["console"] and not rec["pageerror"], rec["console"][:2] + rec["pageerror"][:2])
        ctx.close()

        # E3) care-doc — 최종 확인서(02페이지) 내부 마감 줄 · SLAT 칩
        for c in CASES[:3]:
            rec = {"console": [], "pageerror": []}
            ctx = br.new_context(viewport={"width": 820, "height": 1180}, timezone_id="Asia/Seoul", locale="ko-KR")
            ctx.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','test-admin-key');}catch(e){}")
            pg = ctx.new_page()
            pg.on("console", lambda m: rec["console"].append(m.text[:200]) if m.type == "error" else None)
            pg.on("pageerror", lambda e: rec["pageerror"].append(str(e)[:200]))
            pg.route("**/*", make_route(state))
            pg.goto(base + "care-doc.html?id=" + c["id"] + "&stage=2", wait_until="load")
            wait_for(lambda: pg.evaluate("!!window.BEOOption"), 15)
            # 같은 브라우저의 옵션 결과 저장소(beo-care-option-result-v1) — care-admin 이 불러온 것과 같은 값
            code_r = pg.evaluate(opt_code_js(c))
            pg.evaluate("""([qid, code]) => { const k = 'beo-care-option-result-v1'; let m = {}; try { m = JSON.parse(localStorage.getItem(k) || '{}') || {}; } catch(e){ m = {}; }
                m[qid] = { code: code, at: Date.now() }; localStorage.setItem(k, JSON.stringify(m)); }""", [c["id"], code_r])
            pg.reload(wait_until="load")
            ok = wait_for(lambda: pg.evaluate("!!document.querySelector('.page') && document.body.innerText.indexOf('최종 확인 항목') >= 0"), 25)
            time.sleep(0.4)
            if not ok:
                check("E3[%s] care-doc 최종 확인서 렌더" % c["key"], False, rec["console"][:2] + rec["pageerror"][:2])
            else:
                txt = pg.evaluate("() => document.body.innerText.replace(/\\s+/g, ' ')")
                if c["key"] == "art_std":
                    check("E3[art_std] care-doc — '라인타공 내추럴 오크 (재고)' · SLAT 칩 재고 배지",
                          "내추럴 오크 (재고)" in txt and "재고" in txt and pg.evaluate("() => Array.from(document.querySelectorAll('.chip .stk')).map(e=>e.innerText)") == ["재고"],
                          pg.evaluate("() => Array.from(document.querySelectorAll('.chip .stk')).map(e=>e.innerText)"))
                    pg.screenshot(path=os.path.join(args.shots, "care_doc_820_art_std.png"), full_page=False)
                if c["key"] == "art_low":
                    check("E3[art_low] care-doc — '다크 월넛 (재고)'", "다크 월넛 (재고)" in txt)
                if c["key"] == "slat_std":
                    check("E3[slat_std] care-doc — '미디엄 월넛 (주문재)'",
                          "미디엄 월넛 (주문재)" in txt and pg.evaluate("() => Array.from(document.querySelectorAll('.chip .stk')).map(e=>e.innerText)") == ["주문재"],
                          pg.evaluate("() => Array.from(document.querySelectorAll('.chip .stk')).map(e=>e.innerText)"))
                check("E3[%s] care-doc 콘솔 오류 0" % c["key"], not rec["console"] and not rec["pageerror"], rec["console"][:2] + rec["pageerror"][:2])
            ctx.close()

        br.close()
    srv.shutdown()

    print("\n== PASS %d · FAIL %d ==" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAIL 목록:")
        for x in FAIL:
            print("  -", x)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

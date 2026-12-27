#!/usr/bin/env python3
"""PR #355 선별 이식 검수 — 계약 문 폭·문 위치 도면·3D 자동 연동 + 좁은 부스 레일등 잠금 (2026-12-28).

PR #355 (`feat/door-width-sync-20261227`) 를 최신 `origin/main`(PR #374) 위로 리베이스하며
`main` 에서 #359~#374 로 더 낫게 구현된 것은 보존하고, 아직 `main` 에 없던 것만 이식한 뒤 검증한다.

  A) option-select.js 단위 — railAllowed(짧은 변 2,000) · normalizeSel rail/rail_u → cob4000 ·
     저층 slim1 보존 · simUrl `&dw=` · simShareCode arr[12]·arr[13] · blueprintUrl dw·da·hg·lm ·
     bpWarnings 문구
  B) options.html 390×844 · 1280×599 — 좁은 부스(1,300×2,000×2,050 · 문 폭 600 · 좌측 구석 · 좌경첩)
     확정 사양 카드·상단 요약 문 위치 표시 · 레일등·레일등 ㄷ자 카드 모두 잠금(선택 불가) ·
     COB 매립등 2구 기본 · 안내 문구 · LIVE PREVIEW 3D `&dw=600`·doorPos·hinge 반영
  C) options.html 390×844 — 표준 2,000×2,000×2,280: 레일등·ㄷ자 선택 가능 · 레일등 ㄷ자 +100,000원 ·
     문 폭 702 하위 호환 표시(700) · 3D `&dw=702`
  D) options.html 390×844 — 저층 공간(외고 1,750): 원형 직부등 1구 고정 · COB·레일등 3장 모두 선택 불가(보존)
  E) blueprint.html 1280×599 · 390×844 — `?dw=600` · `syncURL` dw·lm 유지 · 새로고침 뒤에도 수동 조명 유지 ·
     A-102 표제 머리말이 조명 방식(COB ↔ 레일등)에 맞게 바뀜 · dw 없는 링크 기본 700/702 유지
  F) configurator-beta.html 1280×599 · 390×844 — `&dw=` 동적 문 개구부 폭(500~1,200 클램프 · 내경 폭 클램프 ·
     잘못된 값 860) · `&dw=` 없는 링크 기존 860 · `?embed=1` postMessage `doorPos`·`dw` 반영
  G) 정적 — 캐시 버전(option-select 20261227f · configurator-beta 20261228c(2026-12-28 PR #374 QA 통합에서 b→c) · care-allin 20261227d) ·
     care-allin `&dw=`·`doorPos`·`dw` 전달 · option-admin 스텁 유지 · care-admin ds·da·hg·df 정본 유지

실제 DB 쓰기 0건 — blueprint 관리자 키 검증 RPC 는 route 에서 200 으로 가로챈다.
고객명·금액은 전부 가명 `고객A` · 예시값(3,200,000원).

사용:
    python3 scripts/verify-pr355-door-width-sync-20261228.py \
      --shots /workspace/deliverables/2026-12-28-pr355-door-width-finish/shots
"""
import argparse
import base64
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import time

LIB_CANDIDATES = [
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.libs/lib/x86_64-linux-gnu",
]
for _lib in LIB_CANDIDATES:
    if os.path.isdir(_lib) and _lib not in os.environ.get("LD_LIBRARY_PATH", "").split(":"):
        os.environ["LD_LIBRARY_PATH"] = _lib + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
if os.path.isdir("/workspace/.cache/ms-playwright"):
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.cache/ms-playwright")
elif os.path.isdir("/workspace/.pw-browsers"):
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/workspace/.pw-browsers")

from playwright.sync_api import sync_playwright  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PORT = int(os.environ.get("BEO_PR355_PORT", "8941"))
SHOTS_DEFAULT = "/workspace/shots/pr355-door-width-sync-20261228"
CASE_NAME = "고객A"
SAMPLE_AMT = 3200000

PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print(f"PASS  {name}" + (f"  — {detail}" if detail else ""))
    else:
        FAIL.append(name)
        print(f"FAIL  {name}  — {detail}")


def b64u(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def make_contract(**kw):
    c = {
        "v": 1, "t": "c", "id": "20261228-AAAA11", "n": CASE_NAME, "g": "single",
        "w": 1300, "d": 2000, "h": 2050, "dw": 600,
        "ds": "front", "da": "left", "hg": "left", "df": 1,
        "amt": SAMPLE_AMT, "dp": 1600000, "bl": 1600000, "dep": 1, "dd": "2026-12-28",
        "m": "", "i": {"win": "none", "pr": "none", "fm": 0, "s2": 0, "fv": 0, "li": ""},
    }
    c.update(kw)
    return b64u(c)


def decode_share(code):
    return json.loads(base64.urlsafe_b64decode(code + "=" * (-len(code) % 4)))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


def new_page(ctx):
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    return pg, errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--shots", default=SHOTS_DEFAULT)
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)

    def shot(name):
        return os.path.join(args.shots, name)

    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=args.root))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/"

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])

        # =====================================================================
        # A) option-select.js 단위 (1280×599 · options.html 빈 페이지에서 평가)
        # =====================================================================
        ctx = browser.new_context(viewport={"width": 1280, "height": 599})
        pg, errs = new_page(ctx)
        pg.goto(base + "options.html", wait_until="load")
        pg.wait_for_function("() => window.BEOOption", timeout=15000)
        unit = pg.evaluate("""() => {
          const O = window.BEOOption;
          const narrow = {v:1,t:'c',id:'X',n:'A',g:'single',w:1300,d:2000,h:2050,dw:600,amt:100,i:{win:'none',pr:'none',fm:0,s2:0,fv:0,li:''}};
          const std = {v:1,t:'c',id:'X',n:'A',g:'single',w:2000,d:2000,h:2280,dw:702,amt:100,i:{win:'none',pr:'none',fm:0,s2:0,fv:0,li:''}};
          const inc = Object.assign({}, narrow, {i:Object.assign({}, narrow.i, {li:'rail'})});
          const low = Object.assign({}, narrow, {h:1750});
          const mk = (o) => { const c = Object.assign({}, o, {ds:'front', df:1}, o.da ? {da:o.da} : {}, o.hg ? {hg:o.hg} : {}); return c; };
          const cA = mk(Object.assign({}, narrow, {da:'left', hg:'left'}));
          const cB = mk(Object.assign({}, narrow, {da:'center', hg:'right'}));
          const cC = mk(Object.assign({}, narrow, {da:'right', hg:'left'}));
          const selA = O.defaultSel(O.normalizeContract(cA));
          const selStd = O.defaultSel(O.normalizeContract(std));
          return {
            railNarrow: O.railAllowed(narrow), railStd: O.railAllowed(std), rail2000x2200: O.railAllowed({w:2000,d:2200,g:'single'}),
            selRailNarrow: O.normalizeSel({li:'rail'}, narrow).li,
            selRailUNarrow: O.normalizeSel({li:'rail_u'}, narrow).li,
            selRailInc: O.normalizeSel({li:'rail'}, inc).li,
            selRailUStd: O.normalizeSel({li:'rail_u'}, std).li,
            selLow: O.normalizeSel({li:'rail'}, low).li,
            simUrl: O.simUrl(cA, selA), simUrlStd: O.simUrl(std, selStd),
            shareA: O.simShareCode(cA, selA), shareB: O.simShareCode(cB, O.defaultSel(O.normalizeContract(cB))),
            shareC: O.simShareCode(cC, O.defaultSel(O.normalizeContract(cC))),
            bpUrl: O.blueprintUrl(cA, selA, true),
            warn: O.bpWarnings(narrow, O.defaultSel(narrow)),
            warnStd: O.bpWarnings(std, selStd),
            api: typeof O.railAllowed + '/' + typeof O.railUAllowed
          };
        }""")
        arrA, arrB, arrC = decode_share(unit["shareA"]), decode_share(unit["shareB"]), decode_share(unit["shareC"])
        check("A1 railAllowed — 좁은 부스(1,300×2,000) 잠금 · 2,000×2,000·2,000×2,200 허용",
              unit["railNarrow"] is False and unit["railStd"] is True and unit["rail2000x2200"] is True,
              f"{unit['railNarrow']} / {unit['railStd']} / {unit['rail2000x2200']}")
        check("A2 normalizeSel — 좁은 부스 rail·rail_u → cob4000 · 계약 포함 i.li 는 유지 · 표준 2,000×2,000 rail_u 유지",
              unit["selRailNarrow"] == "cob4000" and unit["selRailUNarrow"] == "cob4000" and unit["selRailInc"] == "rail" and unit["selRailUStd"] == "rail_u",
              json.dumps(unit, ensure_ascii=False)[:160])
        check("A3 저층 공간(외고 1,750·1,850 이하) → 원형 직부등 1구 slim1 고정 유지",
              unit["selLow"] == "slim1", unit["selLow"])
        check("A4 simUrl — ?s= 공유 코드 + 별도 &dw=600 (+2050 &h=&view=exterior) · 기본 702 → &dw=702",
              "configurator-beta.html?s=" in unit["simUrl"] and "&dw=600" in unit["simUrl"] and "&h=2050&view=exterior" in unit["simUrl"]
              and "&dw=702" in unit["simUrlStd"],
              unit["simUrl"][-64:])
        check("A5 simShareCode — arr[0]=3 · 길이 44 · arr[12]=문 위치(0/1/2)·arr[13]=경첩(우0/좌1)",
              arrA[0] == 3 and len(arrA) == 44 and arrA[12] == 0 and arrA[13] == 1
              and arrB[12] == 1 and arrB[13] == 0 and arrC[12] == 2 and arrC[13] == 1,
              f"A=({arrA[12]},{arrA[13]}) B=({arrB[12]},{arrB[13]}) C=({arrC[12]},{arrC[13]}) len={len(arrA)}")
        check("A6 blueprintUrl — dw=600 · ds=front · da=left · hg=left · lm=cob (문 위치·경첩·조명 연동)",
              all(x in unit["bpUrl"] for x in ["dw=600", "ds=front", "da=left", "hg=left", "lm=cob"]), unit["bpUrl"][:150])
        warn_txt = " / ".join(unit["warn"])
        check("A7 bpWarnings — 좁은 부스 '레일등·레일등 ㄷ자(3면)' 잠금 + COB 매립등 2구 기본 · 문 폭 경고 없음 · 표준은 경고 없음",
              "레일등·레일등 ㄷ자(3면)" in warn_txt and "COB 매립등 2구가 기본" in warn_txt and "문 폭" not in warn_txt and len(unit["warnStd"]) == 0,
              warn_txt[:150])
        check("A8 API 공개 — railAllowed · railUAllowed", unit["api"] == "function/function", unit["api"])
        ctx.close()

        # =====================================================================
        # B) options.html 390×844 · 1280×599 — 좁은 부스(1,300×2,000×2,050 · dw 600 · 좌측 구석 · 좌경첩)
        # =====================================================================
        c_narrow = make_contract()
        for label, vw, vh, shot_name in [
            ("390", 390, 844, "options-narrow-390.png"),
            ("1280x599", 1280, 599, "options-narrow-1280x599.png"),
        ]:
            ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2 if vw == 390 else 1)
            pg, errs = new_page(ctx)
            pg.goto(base + "options.html?c=" + c_narrow, wait_until="load")
            pg.wait_for_selector(".hero-spec", timeout=15000)
            time.sleep(0.7)
            info = pg.evaluate("""() => {
              const hero = document.querySelector('.hero-spec');
              const sec = document.querySelector('#detailSection');
              const opts = Array.from(document.querySelectorAll('#detailSection .opt'))
                .filter(b => /매립등|레일등/.test(b.innerText))
                .map(b => ({ t: b.innerText.replace(/\\s+/g,' ').trim().slice(0,70), dis: b.getAttribute('aria-disabled'), pr: b.getAttribute('aria-pressed'), act: b.getAttribute('data-act'), v: b.getAttribute('data-v') }));
              const li = document.querySelector('#previewSvg') ? document.querySelector('#previewSvg').getAttribute('data-li') : null;
              return {
                heroTxt: hero ? hero.innerText.replace(/\\s+/g,' ').trim() : '',
                topTxt: document.querySelector('#topSpec') ? document.querySelector('#topSpec').textContent : '',
                secTxt: sec ? sec.innerText : '',
                note: document.querySelector('#railLockNote') ? document.querySelector('#railLockNote').innerText : '',
                opts, li
              };
            }""")
            check(f"B-{label} 콘솔 오류 0 · 가로 넘침 0", not errs and overflow(pg) == 0, f"errs={errs[:2]} ovf={overflow(pg)}")
            check(f"B-{label} 확정 사양 카드 — 문 폭 600 mm · 문 위치 좌측 구석",
                  "문 폭 600" in info["heroTxt"].replace("\u00a0", " ") and "문 위치 좌측 구석" in info["heroTxt"],
                  (info["heroTxt"][:120] + " | " + info["topTxt"]))
            rail_cards = [o for o in info["opts"] if o["t"].startswith("레일등")]
            cob_cards = [o for o in info["opts"] if o["v"] == "cob4000"]
            check(f"B-{label} 조명 카드 3장 — COB 매립등 2구 선택 · 레일등·레일등 ㄷ자 둘 다 '선택 불가' + aria-disabled",
                  len(rail_cards) == 2 and all(o["dis"] == "true" and "선택 불가" in o["t"] and o["act"] is None for o in rail_cards)
                  and len(cob_cards) == 1 and cob_cards[0]["pr"] == "true" and info["li"] == "cob4000"
                  and all("짧은 변 2,000mm 미만은 COB 매립등 기본" in o["t"] for o in rail_cards),
                  json.dumps(rail_cards, ensure_ascii=False)[:200])
            check(f"B-{label} 좁은 부스 안내 문구 — 레일등·레일등 ㄷ자(3면) 선택 불가 · COB 매립등 2구 기본",
                  "짧은 변이 2,000mm 미만인 좁은 부스는 레일등·레일등 ㄷ자(3면)를 고를 수 없어" in info["note"]
                  and "COB 매립등 2구" in info["note"],
                  info["note"][:90])
            pg.screenshot(path=shot(shot_name), full_page=False)

            if label == "390":
                # 확인 시트 — 문 위치·문 폭·조명 문구
                pg.click('#btnDone')
                time.sleep(0.45)
                sheet_txt = pg.inner_text('#sheetIn').replace("\u00a0", " ")
                check("B-390 확인 시트 — 문 위치 정면 · 좌측 구석 · 좌경첩 · 문 폭 600 ㎜ · 조명 COB 매립등 2구",
                      all(x in sheet_txt for x in ["문 위치", "좌측 구석", "좌경첩", "문 폭 600", "COB 매립등 2구"]),
                      sheet_txt.replace("\n", " | ")[:160])
                pg.keyboard.press("Escape")
                time.sleep(0.3)
                # 잠긴 카드 강제 클릭 → 선택 유지
                pg.evaluate("""() => { const b = Array.from(document.querySelectorAll('#detailSection .opt')).find(x => x.innerText.includes('레일등') && x.innerText.includes('선택 불가')); if (b) b.click(); }""")
                time.sleep(0.2)
                after_click = pg.evaluate("() => document.querySelector('#previewSvg').getAttribute('data-li')")
                check("B-390 잠긴 레일등 카드 클릭해도 선택 유지(COB 매립등 2구)", after_click == "cob4000", str(after_click))
                # LIVE PREVIEW 3D
                pg.click('[data-pv="3d"]')
                pg.wait_for_function("() => { const f=document.querySelector('.pv3d-frame'); return f && f.contentWindow && f.contentWindow.__beo; }", timeout=40000)
                time.sleep(1.5)
                src = pg.get_attribute(".pv3d-frame", "src") or ""
                fr = pg.query_selector(".pv3d-frame").content_frame()
                st = fr.evaluate("() => ({dw: window.__beo.doorWidthMm, door: window.__beo.state.door, hinge: window.__beo.state.hinge, w: window.__beo.state.w, d: window.__beo.state.d})")
                check("B-390 LIVE PREVIEW 3D iframe — &dw=600 · 3D 문 폭 600mm · 문 위치 좌측 · 좌경첩 · 1,300×2,000",
                      "&dw=600" in src and st["dw"] == 600 and st["door"] == "left" and st["hinge"] == "left" and st["w"] == 1300 and st["d"] == 2000,
                      f"src_ok={'&dw=600' in src} state={st}")
                check("B-390 3D 임베드 중 콘솔 오류 0", not errs, str(errs[:3]))
            else:
                pg.click('[data-pv="3d"]')
                pg.wait_for_function("() => { const f=document.querySelector('.pv3d-frame'); return f && f.contentWindow && f.contentWindow.__beo; }", timeout=40000)
                time.sleep(1.5)
                src = pg.get_attribute(".pv3d-frame", "src") or ""
                fr = pg.query_selector(".pv3d-frame").content_frame()
                st = fr.evaluate("() => ({dw: window.__beo.doorWidthMm, door: window.__beo.state.door, hinge: window.__beo.state.hinge})")
                check("B-1280x599 LIVE PREVIEW 3D — &dw=600 · 문 폭 600mm · 문 위치 좌측 · 좌경첩",
                      "&dw=600" in src and st["dw"] == 600 and st["door"] == "left" and st["hinge"] == "left", f"state={st}")
                pg.screenshot(path=shot("options-narrow-1280x599-3d.png"), full_page=False)
            ctx.close()

        # =====================================================================
        # C) options.html 390 — 표준 2,000×2,000×2,280 · dw 702(표시 700)
        # =====================================================================
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg, errs = new_page(ctx)
        c_std = make_contract(w=2000, d=2000, h=2280, dw=702)
        pg.goto(base + "options.html?c=" + c_std, wait_until="load")
        pg.wait_for_selector(".hero-spec", timeout=15000)
        time.sleep(0.7)
        info = pg.evaluate("""() => {
          const opts = Array.from(document.querySelectorAll('#detailSection .opt')).filter(b => /매립등|레일등/.test(b.innerText));
          return {
            heroTxt: document.querySelector('.hero-spec').innerText.replace(/\\s+/g,' ').trim(),
            note: document.querySelector('#railLockNote'),
            cards: opts.map(b => ({ t: b.innerText.replace(/\\s+/g,' ').trim().slice(0,50), act: b.getAttribute('data-act'), v: b.getAttribute('data-v'), dis: b.getAttribute('aria-disabled') }))
          };
        }""")
        check("C1 표준 2,000×2,000×2,280 — 레일등·레일등 ㄷ자·COB 3장 모두 선택 가능 · 잠금 안내 없음",
              info["note"] is None and len(info["cards"]) == 3 and all(c["act"] == "li" and c["dis"] != "true" for c in info["cards"]),
              json.dumps(info["cards"], ensure_ascii=False)[:200])
        check("C2 문 폭 702 하위 호환 표시 — 700 mm · 3D &dw=702",
              "문 폭 700" in info["heroTxt"].replace("\u00a0", " "), info["heroTxt"][:120])
        pg.click('[data-act="li"][data-v="rail_u"]')
        time.sleep(0.3)
        c2 = pg.evaluate("""() => ({ li: document.querySelector('#previewSvg').getAttribute('data-li'),
          bar: document.querySelector('#barL1') ? document.querySelector('#barL1').innerText.replace(/\\s+/g,' ') : '',
          pressed: document.querySelector('[data-act="li"][data-v="rail_u"]') ? document.querySelector('[data-act="li"][data-v="rail_u"]').getAttribute('aria-pressed') : null })""")
        check("C3 표준 규격 레일등 ㄷ자 선택 → rail_u · +100,000원 반영",
              c2["li"] == "rail_u" and c2["pressed"] == "true" and "+100,000" in c2["bar"].replace(" ", ""), json.dumps(c2, ensure_ascii=False)[:160])
        pg.screenshot(path=shot("options-standard-390.png"), full_page=False)
        pg.click('[data-pv="3d"]')
        pg.wait_for_function("() => { const f=document.querySelector('.pv3d-frame'); return f && f.contentWindow && f.contentWindow.__beo; }", timeout=40000)
        time.sleep(1.5)
        src = pg.get_attribute(".pv3d-frame", "src") or ""
        fr = pg.query_selector(".pv3d-frame").content_frame()
        st = fr.evaluate("() => ({dw: window.__beo.doorWidthMm, light: window.__beo.state.light})")
        check("C4 표준 3D 임베드 — &dw=702 · 문 폭 702mm · 레일등 ㄷ자(rail_u) 반영 · 콘솔 오류 0",
              "&dw=702" in src and st["dw"] == 702 and st["light"] == "rail_u" and not errs, f"state={st} errs={errs[:2]}")
        ctx.close()

        # =====================================================================
        # D) options.html 390 — 저층 공간(외고 1,750): 원형 직부등 1구 고정 보존
        # =====================================================================
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg, errs = new_page(ctx)
        c_low = make_contract(w=1300, d=2000, h=1750, dw=600)
        pg.goto(base + "options.html?c=" + c_low, wait_until="load")
        pg.wait_for_selector(".hero-spec", timeout=15000)
        time.sleep(0.7)
        info = pg.evaluate("""() => {
          const opts = Array.from(document.querySelectorAll('#detailSection .opt')).filter(b => /매립등|레일등|중앙등|직부등/.test(b.innerText));
          return { li: document.querySelector('#previewSvg').getAttribute('data-li'),
            note: document.querySelector('#lowLightNote') ? document.querySelector('#lowLightNote').innerText : '',
            cards: opts.map(b => ({ t: b.innerText.replace(/\\s+/g,' ').trim().slice(0,46), pr: b.getAttribute('aria-pressed'), dis: b.getAttribute('aria-disabled') })) };
        }""")
        check("D1 저층 공간(1,750) — 원형 직부등 1구 자동 선택 고정 · COB·레일등 3장 모두 선택 불가(보존)",
              info["li"] == "slim1" and len(info["cards"]) == 4
              and any("원형 직부등" in c["t"] and c["pr"] == "true" for c in info["cards"])
              and all(c["dis"] == "true" and "선택 불가" in c["t"] for c in info["cards"] if "원형 직부등" not in c["t"])
              and "외고 1,850" in info["note"],
              json.dumps(info, ensure_ascii=False)[:220])
        check("D2 저층 옵션 화면 콘솔 오류 0 · 가로 넘침 0", not errs and overflow(pg) == 0, f"{errs[:2]} / {overflow(pg)}")
        ctx.close()

        # =====================================================================
        # E) blueprint.html 1280×599 · 390×844 (관리자 모드 · RPC 모의)
        # =====================================================================
        for label, vw, vh, shot_name in [("1280x599", 1280, 599, "blueprint-1280x599.png"), ("390", 390, 844, "blueprint-390.png")]:
            ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=2 if vw == 390 else 1)
            ctx.add_init_script("try{localStorage.setItem('beo_relocation_admin_key','test-key')}catch(e){}")
            ctx.route("**/rest/v1/rpc/relocation_admin*", lambda r: r.fulfill(status=200, content_type="application/json", body="[]"))
            pg, errs = new_page(ctx)
            q = "w=1300&d=2000&h=2050&gr=single&dw=600&ds=front&da=left&hg=left&lm=cob&lf=back&from=admin"
            pg.goto(base + "blueprint.html?" + q, wait_until="load")
            pg.wait_for_function("() => window.__bp", timeout=25000)
            time.sleep(0.8)
            bp = pg.evaluate("""() => {
              const press = (sel) => { const b = document.querySelector(sel + ' button[aria-pressed="true"]'); return b ? b.dataset.v : null; };
              const flr = document.querySelector('[data-sheet="flr"]');
              return { doorW: document.querySelector('#doorW').value, modelDw: window.__bp.dw, mode: window.__bp.lightMode,
                lm: window.__beo.state.lightManual, da: press('#doorAlign'), hg: press('#doorHinge'),
                url: location.search, a102: flr ? flr.textContent.replace(/\\s+/g,' ').slice(0, 260) : '' };
            }""")
            check(f"E-{label} blueprint ?dw=600 — 문 폭 입력 600 · 모델 문 개구부 602 · 문 위치 좌측 · 좌경첩",
                  bp["doorW"] == "600" and bp["modelDw"] == 602 and bp["da"] == "left" and bp["hg"] == "left",
                  f"input={bp['doorW']} model={bp['modelDw']} da={bp['da']} hg={bp['hg']}")
            check(f"E-{label} syncURL — dw=600 · lm=cob · da=left · hg=left 주소 유지",
                  all(x in bp["url"] for x in ["dw=600", "lm=cob", "da=left", "hg=left"]), bp["url"][:170])
            check(f"E-{label} A-102 표제 머리말 — 조명이 COB 이면 'COB 매립등 2구' 표기 · '레일등' 없음",
                  "COB 매립등 2구" in bp["a102"] and "중앙등" in bp["a102"] and "레일등" not in bp["a102"], bp["a102"][:150])
            check(f"E-{label} blueprint 콘솔 오류 0 · 가로 넘침 0", not errs and overflow(pg) == 0, f"errs={errs[:2]} ovf={overflow(pg)}")
            pg.screenshot(path=shot(shot_name), full_page=False)

            if label == "1280x599":
                pg.click('#lightMode button[data-v="rail"]')
                time.sleep(0.6)
                r1 = pg.evaluate("() => ({mode: window.__beo.state.lightMode, lm: window.__beo.state.lightManual, url: location.search, a102: (document.querySelector('[data-sheet=\\\"flr\\\"]').textContent || '').replace(/\\s+/g,' ').slice(0,260)})")
                check("E-1280x599 레일등 직접 선택 → 주소 lm=rail · A-102 머리말 '레일등' (COB 표기 아님)",
                      r1["mode"] == "rail" and "lm=rail" in r1["url"] and "레일등" in r1["a102"] and "COB 매립등 2구" not in r1["a102"],
                      f"url={r1['url'][:90]} a102={r1['a102'][:80]}")
                pg.reload(wait_until="load")
                pg.wait_for_function("() => window.__bp", timeout=25000)
                time.sleep(0.8)
                r2 = pg.evaluate("() => ({mode: window.__bp.lightMode, lm: window.__beo.state.lightManual, url: location.search, doorW: document.querySelector('#doorW').value})")
                check("E-1280x599 새로고침 뒤에도 수동 조명(rail)·문 폭 600 유지 (기기 저장값으로 되돌아가지 않음)",
                      r2["mode"] == "rail" and r2["lm"] == "rail" and "lm=rail" in r2["url"] and r2["doorW"] == "600",
                      json.dumps(r2, ensure_ascii=False)[:180])
                # dw 없는 기본 링크
                pg2, errs2 = new_page(ctx)
                pg2.goto(base + "blueprint.html?w=1300&d=2000&h=2050&gr=single&from=admin", wait_until="load")
                pg2.wait_for_function("() => window.__bp", timeout=25000)
                time.sleep(0.8)
                d0 = pg2.evaluate("() => ({doorW: document.querySelector('#doorW').value, modelDw: window.__bp.dw, url: location.search})")
                check("E-1280x599 dw 없는 기존 링크 — 문 폭 입력 700 · 모델 개구부 702 · 주소에 dw 없음(회귀 0)",
                      d0["doorW"] == "700" and d0["modelDw"] == 702 and "dw=" not in d0["url"], json.dumps(d0, ensure_ascii=False)[:120])
                # 저층 공간(외고 1,750) — #376 원형 직부등 1구 통일 보존
                pg3, errs3 = new_page(ctx)
                pg3.goto(base + "blueprint.html?w=1300&d=2000&h=1750&gr=single&dw=600&ds=front&da=left&hg=left&lm=cob&from=admin", wait_until="load")
                pg3.wait_for_function("() => window.__bp", timeout=25000)
                time.sleep(0.8)
                dlow = pg3.evaluate("() => ({low: window.__bp.lowLight, mode: window.__bp.lightMode, a102: (document.querySelector('[data-sheet=\"flr\"]').textContent || '').replace(/\\s+/g,' ').slice(0,260), doorW: document.querySelector('#doorW').value})")
                check("E-1280x599 저층(1,750) — #376 원형 직부등 1구 통일 보존 · 문 폭 600 유지 · COB/레일등 표기 없음",
                      dlow["low"] is True and dlow["mode"] == "slim" and "원형 직부등 1구" in dlow["a102"]
                      and "레일등" not in dlow["a102"] and "COB 매립등 2구" not in dlow["a102"] and dlow["doorW"] == "600" and not errs3,
                      json.dumps({k: dlow[k] for k in ("low", "mode", "doorW")}, ensure_ascii=False) + f" errs={errs3[:1]}")
            ctx.close()

        # =====================================================================
        # F) configurator-beta.html — &dw= 동적 문 개구부 폭 · embed postMessage
        # =====================================================================
        ctx = browser.new_context(viewport={"width": 1280, "height": 599})
        pg, _ = new_page(ctx)
        pg.goto(base + "options.html", wait_until="load")
        pg.wait_for_function("() => window.BEOOption", timeout=15000)
        shares = pg.evaluate("""() => {
          const O = window.BEOOption;
          const mk = (w, d, h, da, hg, df) => ({v:1,t:'c',id:'X',n:'A',g:'single',w:w,d:d,h:h,dw:600,amt:100,
            ds:'front', da:da, hg:hg, df:df, i:{win:'none',pr:'none',fm:0,s2:0,fv:0,li:''}});
          const c1 = O.normalizeContract(mk(2000,2000,2280,'right','right',0));
          const c2 = O.normalizeContract(mk(1300,2000,2050,'left','left',1));
          return { std: O.simShareCode(c1, O.defaultSel(c1)), narrow: O.simShareCode(c2, O.defaultSel(c2)) };
        }""")
        ctx.close()

        ctx = browser.new_context(viewport={"width": 1280, "height": 599})
        cases = [
            ("F1 표준 2,000×2,000 &dw=600 → 문 폭 600mm", shares["std"], "&dw=600", 600, None),
            ("F2 &dw 없는 기존 링크 → 기본 860mm", shares["std"], "", 860, None),
            ("F3 &dw=abc 잘못된 값 → 기본 860mm", shares["std"], "&dw=abc", 860, None),
            ("F4 &dw=400 → 하한 500mm 클램프", shares["std"], "&dw=400", 500, None),
            ("F5 &dw=1200 → 1,200mm 허용", shares["std"], "&dw=1200", 1200, None),
            ("F6 1,300 부스 &dw=1200 → 안쪽 가로 폭 820mm 클램프", shares["narrow"], "&dw=1200", 820, None),
            ("F7 1,300×2,000 공유 코드 문 위치 좌측(0)·좌경첩(1) &dw=600 → left·left·600", shares["narrow"], "&dw=600", 600, ("left", "left")),
        ]
        for name, code, extra, exp_dw, exp_dh in cases:
            pg, errs = new_page(ctx)
            pg.goto(base + "configurator-beta.html?s=" + code + extra, wait_until="load")
            pg.wait_for_function("() => window.__beo && window.__beo.state", timeout=45000)
            time.sleep(0.9)
            st = pg.evaluate("() => ({dw: window.__beo.doorWidthMm, door: window.__beo.state.door, hinge: window.__beo.state.hinge, hasSet: typeof window.__beo.setDoorWidth})")
            ok = st["dw"] == exp_dw and st["hasSet"] == "function" and not errs
            if exp_dh:
                ok = ok and st["door"] == exp_dh[0] and st["hinge"] == exp_dh[1]
            check(name, ok, f"state={st} errs={errs[:1]}")
            if name.startswith("F1"):
                pg.screenshot(path=shot("configurator-1280x599.png"), full_page=False)
            pg.close()
        ctx.close()

        # F8 embed postMessage doorPos · dw
        ctx = browser.new_context(viewport={"width": 1280, "height": 599})
        pg, errs = new_page(ctx)
        pg.goto(base + "configurator-beta.html?embed=1&exact=1&view=cut&s=" + shares["narrow"] + "&dw=600", wait_until="load")
        pg.wait_for_function("() => window.__beo && window.__beo.state && window.__beo.setDoorWidth", timeout=45000)
        time.sleep(1.0)
        pg.evaluate("() => window.postMessage({type:'beo:apply-option', payload:{doorPos:'right', dw:600, hinge:'right'}}, location.origin)")
        time.sleep(0.6)
        s1 = pg.evaluate("() => ({door: window.__beo.state.door, hinge: window.__beo.state.hinge, dw: window.__beo.doorWidthMm})")
        pg.evaluate("() => window.postMessage({type:'beo:apply-option', payload:{doorPos:'left', dw:750, hinge:'left'}}, location.origin)")
        time.sleep(0.6)
        s2 = pg.evaluate("() => ({door: window.__beo.state.door, hinge: window.__beo.state.hinge, dw: window.__beo.doorWidthMm})")
        check("F8 ?embed=1 postMessage — doorPos·dw 반영(우측 600 → 좌측 750 · 경첩) · 콘솔 오류 0",
              s1 == {"door": "right", "hinge": "right", "dw": 600} and s2 == {"door": "left", "hinge": "left", "dw": 750} and not errs,
              f"{s1} → {s2} errs={errs[:1]}")
        ctx.close()

        # F9 390×844
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg, errs = new_page(ctx)
        pg.goto(base + "configurator-beta.html?s=" + shares["narrow"] + "&dw=600", wait_until="load")
        pg.wait_for_function("() => window.__beo && window.__beo.state", timeout=45000)
        time.sleep(0.9)
        st = pg.evaluate("() => ({dw: window.__beo.doorWidthMm, door: window.__beo.state.door, hinge: window.__beo.state.hinge})")
        check("F9 390×844 — &dw=600 · 문 위치 좌측 · 좌경첩 · 가로 넘침 0 · 콘솔 오류 0",
              st["dw"] == 600 and st["door"] == "left" and st["hinge"] == "left" and overflow(pg) == 0 and not errs,
              f"state={st} ovf={overflow(pg)} errs={errs[:1]}")
        pg.screenshot(path=shot("configurator-390.png"), full_page=False)
        ctx.close()

        # =====================================================================
        # G) 정적 — 캐시 버전 · 연동 소스 · 보존 파일
        # =====================================================================
        def read(rel):
            with open(os.path.join(args.root, rel), encoding="utf-8") as f:
                return f.read()

        opt_sel, cfg_html, cfg_js = read("options.html"), read("configurator-beta.html"), read("assets/configurator-beta.js")
        care_admin, care_beta, care_allin, opt_admin = read("care-admin.html"), read("care-beta.html"), read("assets/care-allin.js"), read("option-admin.html")
        check("G1 option-select.js 캐시 버전 20261228a — options.html · care-admin.html · care-beta.html 모두",
              all('assets/option-select.js?v=20261228a' in x for x in [opt_sel, care_admin, care_beta]))
        import re as _re
        _cv = _re.search(r'assets/configurator-beta\.js\?v=(20261228[b-z])', cfg_html)
        check("G2 configurator-beta.js 캐시 버전 20261228b 이상 — configurator-beta.html (PR #374 QA 통합 c · 후속 d)",
              bool(_cv) and 'assets/configurator-beta.css?v=20261228b' in cfg_html)
        check("G3 care-allin.js — &dw= iframe URL · doorPos·dw payload · 캐시 버전 20261228b · 좁은 부스 레일등 잠금 문구",
              "'&dw=' + encodeURIComponent(contract.dw)" in care_allin and "doorPos: dr.da, hinge: dr.hg, dw: contract.dw" in care_allin
              and "assets/care-allin.js?v=20261228b" in care_beta and "O.railAllowed(contract)" in care_allin
              and "레일등·레일등 ㄷ자(3면)" in care_allin and "ㅂ자" not in care_allin)
        check("G4 option-admin.html 스텁 유지 — care-admin.html 리다이렉트 · 구 option-admin 입력 폼 복원 0",
              "care-admin.html" in opt_admin and "option-admin" not in opt_admin.replace("고객 옵션 선택 관리", "")
              and "fDw" not in opt_admin and "fDp" not in opt_admin)
        check("G5 care-admin.html 문 위치 정본(ds·da·hg·df) 유지 — doorContractOf · sim.door",
              "function doorContractOf" in care_admin and "ds: dc.ds, da: dc.da, hg: dc.hg, df: dc.df" in care_admin)
        check("G6 configurator-beta.js &dw= 처리 — setDoorWidthMm · doorWidthM · &dw= 없는 기존 링크 860 유지",
              "function setDoorWidthMm" in cfg_js and "function doorWidthM" in cfg_js and "if (q.has('dw')) setDoorWidthMm(q.get('dw'))" in cfg_js
              and "const DOOR_W_BASE = 0.86" in cfg_js and "setDoorWidth: setDoorWidthMm" in cfg_js)
        check("G7 보존 확인 — #374 3트림(03 시그니처)·저층 중앙등·option-select lowCeiling 그대로",
              "SIG_TRIM_BASE" in cfg_js and "lowCeilOn" in cfg_js and "function lowCeiling" in read("assets/option-select.js"))

        browser.close()

    srv.shutdown()
    print("\n" + "=" * 60)
    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    if FAIL:
        print("FAIL 목록:", ", ".join(FAIL))
    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"pass": PASS, "fail": FAIL, "shots": args.shots, "root": args.root}, f, ensure_ascii=False, indent=1)
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""공홈 3D(configurator-beta) 견적 상담 동선 검증 — 2026-12-28

검증 항목
  A. 390×844 · 360×780 · 1440×900 — 계약 특주 치수(01 스텝 상담 필요 항목)를 골라도
     · 01 스텝에 '별도 상담' 배지가 보이고 뒤쪽 스텝(02 스타일 → 03 옵션 → 04 견적)으로 정상 진입
     · 02 스타일의 트림·아트보드·라인타공·마루, 03 옵션의 창호·프로젝트창·방염·조명이 그대로 선택 가능
     · 하단 고정 바: 중간 스텝 = 주 버튼 '다음 단계' + 작은 '상담만 먼저' 링크,
       마지막 04 견적 = 주 버튼 '이 사양으로 견적 상담' + '상담만 먼저' 숨김
     · 03 스텝에서 룸 어쿠스틱(스튜디오) · 드럼 배치를 고르면 각 항목에 '별도 상담' 배지
     · 마지막 04 견적에서 상담 신청 창을 열면 모든 옵션 + 별도 상담 항목이 요약·사양 텍스트·접수 메모에 전달
     · JS 오류 0 · 가로 넘침 0 · 하단 바 겹침 0
  B. 저층 공간(?h=1750) — 기존 원형 직부등 1구 고정 옵션 100% 보존 + 특주 높이 별도 상담 배지
  C. 기본 사양 — 3,100,000원 정가 그대로 · 상담 필요 항목 없음 → '별도 상담' 배지 없음
  D. ?embed=1 뷰어 — 기존 임베드 동작 그대로 (하단 바·패널 숨김, 오류 0)
  E. 대형 규격·고액 구성(1,500만 원 이상) — 01 스텝·04 스텝 '별도 상담' 배지 + bigNote 노출

사용:
    python3 scripts/verify-consult-flow-20261228.py --root /workspace/work/configurator-consult-flow-20261228 \\
        --shots /workspace/shots/consult-flow-20261228
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import threading

LIB_CANDIDATES = ["/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu"]
CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"]

STATE_JS = r"""() => {
  const txt = s => { const e = document.querySelector(s); return e ? e.textContent.replace(/\s+/g, ' ').trim() : null; };
  const vis = s => { const e = document.querySelector(s); if (!e) return false; const r = e.getBoundingClientRect();
    const st = getComputedStyle(e); return r.width > 0 && r.height > 0 && st.visibility !== 'hidden' && st.display !== 'none'; };
  const rect = s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect();
    return { l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) }; };
  const step = (() => { const e = document.querySelector('.step:not([hidden])'); return e ? e.id : null; })();
  const badges = [...document.querySelectorAll('.consult-badge')].filter(e => {
    const r = e.getBoundingClientRect(); const st = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && st.visibility !== 'hidden' && st.display !== 'none';
  }).length;
  const reminders = {};
  document.querySelectorAll('[data-consult-reminder]').forEach(e => {
    const r = e.getBoundingClientRect(); const st = getComputedStyle(e);
    const on = r.width > 0 && r.height > 0 && st.display !== 'none';
    if (on) reminders[e.dataset.consultReminder] = e.textContent.replace(/\s+/g, ' ').trim().slice(0, 220);
  });
  const st = window.__beo && window.__beo.state;
  return {
    step, badges, reminders,
    cta: txt('#ctaMain'), firstVisible: vis('#ctaConsultFirst'), first: txt('#ctaConsultFirst'),
    price: txt('#footPrice'), quotePick: txt('#quotePick'), quoteLine: txt('#quoteLine'),
    bigNoteVisible: vis('#bigNote'), bigNote: txt('#bigNote'),
    xsecAcVal: txt('#xsecAcVal'), xsecSpaceVal: txt('#xsecSpaceVal'),
    hChip: vis('#hPreviewChip') ? txt('#hPreviewChip') : null,
    modalOn: document.querySelector('#specModal').classList.contains('on'),
    scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth,
    panelScrollW: (() => { const p = document.querySelector('#panelBody'); return p ? p.scrollWidth : null; })(),
    panelClientW: (() => { const p = document.querySelector('#panelBody'); return p ? p.clientWidth : null; })(),
    foot: { box: rect('.panel-foot'), price: rect('.panel-foot .pf-price'), first: rect('#ctaConsultFirst'), cta: rect('#ctaMain') },
    state: st ? { model: st.model, w: st.w, d: st.d, tone: st.tone, artboard: st.artboard, slat: st.slat, floor: st.floor,
                  flame: !!st.flame, window: st.window, project: st.project, light: st.light, ledTemp: st.ledTemp,
                  acoustic: st.acoustic } : null,
    labInst: window.__beo && window.__beo.lab ? window.__beo.lab.inst : null,
    consult: window.__beo && window.__beo.consultItems ? window.__beo.consultItems() : null,
    embed: document.documentElement.classList.contains('beo-embed'),
    embedFlag: window.__BEO_EMBED === true,
    footShown: vis('.panel-foot'), panelShown: vis('.panel'),
    slatPosDisabled: [...document.querySelectorAll('[data-group="slatPos"]')].filter(b => b.disabled).length,
    strimsDisabled: [...document.querySelectorAll('[data-strim]')].filter(b => b.disabled).length,
    artDisabled: [...document.querySelectorAll('[data-group="artboard"]')].filter(b => b.disabled).length,
    floorDisabled: [...document.querySelectorAll('[data-group="floor"]')].filter(b => b.disabled).length,
    lightDisabled: [...document.querySelectorAll('[data-group="light"]')].filter(b => b.disabled && !b.hidden).map(b => b.dataset.value),
    lightDisabledAll: [...document.querySelectorAll('[data-group="light"]')].filter(b => b.disabled).map(b => b.dataset.value),
    lightHidden: [...document.querySelectorAll('[data-group="light"]')].filter(b => b.hidden).map(b => b.dataset.value),
    lightPressed: [...document.querySelectorAll('[data-group="light"]')].filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.dataset.value),
    flameDisabled: (() => { const b = document.querySelector('[data-opt-toggle="flame"]'); return b ? !!b.disabled : null; })(),
    ledTempDisabled: [...document.querySelectorAll('[data-group="ledTemp"]')].filter(b => b.disabled).map(b => b.dataset.value),
    msum: txt('#msum'), specText: (() => { const e = document.querySelector('#specText'); return e ? e.value : ''; })(),
  };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/workspace/work/configurator-consult-flow-20261228")
    ap.add_argument("--base", default="")
    ap.add_argument("--shots", default="/workspace/shots/consult-flow-20261228")
    ap.add_argument("--out", default="")
    ap.add_argument("--port", type=int, default=8951)
    ap.add_argument("--viewport", action="append", default=[], help="특정 뷰포트 폭만 실행 (예: --viewport 390 --viewport 360)")
    args = ap.parse_args()

    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib
    os.makedirs(args.shots, exist_ok=True)

    base = args.base
    httpd = None
    if not base:
        httpd = Server(("127.0.0.1", args.port), functools.partial(Quiet, directory=args.root))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{args.port}/"
    if not base.endswith("/"):
        base += "/"

    from playwright.sync_api import sync_playwright

    out = {"base": base, "checks": [], "viewports": [], "console": [], "pageerrors": [], "viewport_logs": {}}
    fails = []

    def check(name, ok, detail=""):
        out["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:500]})
        if not ok:
            fails.append(f"{name} :: {detail}")
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:260]) if not ok else ""), flush=True)
        return ok

    def shot(pg, name):
        for attempt in range(3):
            try:
                pg.wait_for_timeout(220)
                pg.screenshot(path=os.path.join(args.shots, name + ".png"))
                return
            except Exception as e:
                if attempt == 2:
                    print("shot fail", name, e)
                pg.wait_for_timeout(500)

    def goto(pg, url):
        pg.goto(url, wait_until="load")
        pg.wait_for_function("() => !!(window.__beo && window.__beo.booth)", timeout=120000)
        pg.wait_for_timeout(2200)

    def click(pg, sel):
        pg.evaluate("(s) => { const e = document.querySelector(s); if (e) e.click(); }", sel)
        pg.wait_for_timeout(280)

    def focus_pillars(pg, vw):
        if vw < 768:
            # sticky 인 .pillars 가 아니라 지금 스텝(.step:not([hidden]))의 맨 위로 — 탭 높이만큼 빼고
            pg.evaluate("() => { const st = document.querySelector('.step:not([hidden])'); const pil = document.querySelector('.pillars');"
                        " if (!st) return; const off = pil ? pil.getBoundingClientRect().height : 0;"
                        " window.scrollTo(0, Math.max(0, st.getBoundingClientRect().top + window.scrollY - off - 2)); }")
            pg.wait_for_timeout(260)

    def js_errors(logs):
        # 헤드리스 SwiftShader(소프트웨어 GL)에서 큰 3D 씬을 한 브라우저 세션에 여러 번 지을 때만 나는
        # THREE.WebGLProgram 셰이더 컴파일 오류는 환경 아티팩트(새 브라우저 단독 로드 시 0건 · 기준 main 도 동일)라
        # JS·페이지 오류와 분리합니다. 원본 로그는 out['viewport_logs'] 에 그대로 남깁니다.
        return [l for l in logs if not (l[0] == "error" and "THREE.WebGLProgram" in l[1])]

    def no_overflow(st):
        ok_w = st["scrollW"] <= st["innerW"] + 1
        ok_p = (st["panelScrollW"] is None or st["panelClientW"] is None or st["panelScrollW"] <= st["panelClientW"] + 1)
        return ok_w and ok_p

    def footer_ok(st, need_first):
        f = st["foot"]
        if not f["box"] or not f["cta"]:
            return False, "footer rect missing"
        ok = f["cta"]["r"] <= st["innerW"] + 1 and f["cta"]["l"] >= 0 and f["cta"]["h"] >= 40
        if need_first:
            ok = ok and st["firstVisible"] and f["first"] and f["first"]["r"] <= f["cta"]["l"] + 1 and f["first"]["l"] >= f["price"]["r"] - 1
        else:
            ok = ok and (not st["firstVisible"])
        return ok, json.dumps(f, ensure_ascii=False)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=CHROME_ARGS)
        want_vp = set(str(x) for x in args.viewport)
        for (vw, vh) in [(390, 844), (360, 780), (1440, 900)]:
            if want_vp and str(vw) not in want_vp:
                continue
            tag = str(vw)
            print(f"\n===== VIEWPORT {vw}x{vh} =====", flush=True)
            ctx = browser.new_context(viewport={"width": vw, "height": vh})
            pg = ctx.new_page()
            logs = []
            pg.on("console", lambda m, logs=logs: logs.append([m.type, m.text[:200]]) if m.type == "error" else None)
            pg.on("pageerror", lambda e, logs=logs: logs.append(["pageerror", str(e)[:300]]))

            # ---------- A. 상담 동선 전체 흐름 (01 특주 치수 → 02 → 03 → 04 견적) ----------
            goto(pg, base + "configurator-beta.html?w=1300&d=2000&gr=ss")
            focus_pillars(pg, vw)
            s = pg.evaluate(STATE_JS)
            check(f"A1 [{tag}] 01 스텝 · 계약 특주 치수 별도 상담 배지",
                  s["step"] == "pillar1" and "1" in s["reminders"] and "별도 상담" in s["reminders"]["1"] and "계약 특주 치수" in s["reminders"]["1"],
                  json.dumps({"step": s["step"], "rem": s["reminders"], "consult": s["consult"]}, ensure_ascii=False))
            check(f"A2 [{tag}] 01 중간 스텝 하단 바 · 다음 단계 + 상담만 먼저",
                  s["cta"] == "다음 단계" and s["firstVisible"] and s["first"] == "상담만 먼저", json.dumps({"cta": s["cta"], "first": s["first"], "vis": s["firstVisible"]}, ensure_ascii=False))
            check(f"A2b [{tag}] 01 하단 바 배치 · 넘침 0", footer_ok(s, True)[0] and no_overflow(s), footer_ok(s, True)[1] + f" scrollW={s['scrollW']}/{s['innerW']}")
            shot(pg, f"step1-{tag}")

            click(pg, "#ctaConsultFirst")
            pg.wait_for_timeout(320)
            s = pg.evaluate(STATE_JS)
            check(f"A3 [{tag}] '상담만 먼저' → 상담 신청 창 열림 (01 스텝 유지)",
                  s["modalOn"] and s["step"] == "pillar1", json.dumps({"modal": s["modalOn"], "step": s["step"]}))
            click(pg, "#modalClose")
            pg.wait_for_timeout(180)

            click(pg, "#ctaMain")   # 01 → 02
            s = pg.evaluate(STATE_JS)
            check(f"A4 [{tag}] '다음 단계' → 02 스타일 진입 · 상담 배지 유지 · 버튼 열림",
                  s["step"] == "pillar2" and "2" in s["reminders"] and "별도 상담" in s["reminders"]["2"]
                  and s["strimsDisabled"] == 0 and s["artDisabled"] == 0 and s["floorDisabled"] == 0
                  and s["cta"] == "다음 단계" and s["firstVisible"],
                  json.dumps({"step": s["step"], "rem": s["reminders"].get("2"), "cta": s["cta"], "strimsDisabled": s["strimsDisabled"],
                              "artDisabled": s["artDisabled"], "floorDisabled": s["floorDisabled"]}, ensure_ascii=False))
            # 02 스타일 선택 (뒤쪽 옵션이 잠기지 않는지 실제 선택)
            pg.evaluate("() => { const d = document.querySelector('#styleMore'); if (d) d.open = true; }")
            click(pg, '[data-strim="signature"]')
            click(pg, '[data-group="artboard"][data-value="white"]')
            click(pg, '[data-group="floor"][data-value="pine"]')
            s = pg.evaluate(STATE_JS)
            check(f"A5 [{tag}] 02 스타일 트림·아트보드·마루 선택 반영",
                  s["state"]["tone"] == "slat" and s["state"]["artboard"] == "white" and s["state"]["floor"] == "pine",
                  json.dumps(s["state"], ensure_ascii=False))
            check(f"A5b [{tag}] 02 하단 바 · 넘침 0", footer_ok(s, True)[0] and no_overflow(s), footer_ok(s, True)[1] + f" scrollW={s['scrollW']}/{s['innerW']}")
            pg.wait_for_timeout(1250)   # 스타일 적용 토스트가 사라진 뒤 깔끔한 스텝 02 캡처
            focus_pillars(pg, vw)
            shot(pg, f"step2-{tag}")

            click(pg, "#ctaMain")   # 02 → 03
            s = pg.evaluate(STATE_JS)
            check(f"A6 [{tag}] '다음 단계' → 03 옵션 진입 · 창호·조명 버튼 열림",
                  s["step"] == "pillar3" and s["cta"] == "다음 단계" and s["lightDisabled"] == []
                  and s["flameDisabled"] is False and s["ledTempDisabled"] == [],
                  json.dumps({"step": s["step"], "cta": s["cta"], "lightDisabled": s["lightDisabled"], "flameDisabled": s["flameDisabled"], "ledTempDisabled": s["ledTempDisabled"]}, ensure_ascii=False))
            # 03 옵션 선택: 방염 · 창호 · 프로젝트창
            pg.evaluate("() => { const d = document.querySelector('#optMore'); if (d) d.open = true; }")
            click(pg, '[data-opt-toggle="flame"]')
            click(pg, '[data-group="window"][data-value="600x800"]')
            click(pg, '[data-group="project"][data-value="in"]')
            # 룸 어쿠스틱 + 드럼 배치
            click(pg, '[data-xsec="space"] .xsec-h')
            click(pg, '[data-lab-inst="drum"]')
            pg.wait_for_timeout(1400)
            click(pg, '[data-xsec="ac"] .xsec-h')
            click(pg, '[data-ac-use="midi"]')
            pg.wait_for_timeout(500)
            click(pg, '[data-ac-pkg="studio"]')
            pg.wait_for_timeout(700)
            s = pg.evaluate(STATE_JS)
            labels = [i["label"] for i in (s["consult"] or [])]
            check(f"A7 [{tag}] 03 룸 어쿠스틱·드럼 배치 별도 상담 배지",
                  all(x in labels for x in ["계약 특주 치수", "룸 어쿠스틱", "드럼 배치"])
                  and "별도 상담" in (s["xsecAcVal"] or "") and "별도 상담" in (s["xsecSpaceVal"] or ""),
                  json.dumps({"labels": labels, "ac": s["xsecAcVal"], "space": s["xsecSpaceVal"]}, ensure_ascii=False))
            check(f"A7b [{tag}] 상담 항목 선택 후에도 옵션 잠김 없음",
                  s["state"]["flame"] is True and s["state"]["window"] == "600x800" and s["state"]["project"] == "in"
                  and s["state"]["acoustic"]["pkg"] == "studio" and s["labInst"] == "drum"
                  and s["lightDisabled"] == [] and s["flameDisabled"] is False,
                  json.dumps({"state": s["state"], "labInst": s["labInst"], "lightDisabled": s["lightDisabled"]}, ensure_ascii=False))

            click(pg, "#ctaMain")   # 03 → 04
            pg.wait_for_timeout(400)
            focus_pillars(pg, vw)
            s = pg.evaluate(STATE_JS)
            check(f"A8 [{tag}] 04 견적 · 주 버튼 '이 사양으로 견적 상담' + 상담만 먼저 숨김",
                  s["step"] == "pillar4" and s["cta"] == "이 사양으로 견적 상담" and not s["firstVisible"],
                  json.dumps({"step": s["step"], "cta": s["cta"], "firstVisible": s["firstVisible"]}, ensure_ascii=False))
            check(f"A8b [{tag}] 04 견적 · 별도 상담 요약 + 넘침 0 + 하단 바"
                  , ("4" in s["reminders"] and "별도 상담" in s["reminders"]["4"] and "룸 어쿠스틱" in s["reminders"]["4"]
                     and "별도 상담" in (s["quotePick"] or "") and "룸 어쿠스틱" in (s["quotePick"] or "")
                     and footer_ok(s, False)[0] and no_overflow(s)),
                  json.dumps({"rem4": s["reminders"].get("4"), "pick": s["quotePick"], "foot": footer_ok(s, False)[1],
                              "scrollW": s["scrollW"], "innerW": s["innerW"]}, ensure_ascii=False))
            shot(pg, f"last-step-{tag}")

            click(pg, "#ctaMain")
            pg.wait_for_timeout(600)
            s = pg.evaluate(STATE_JS)
            memo = pg.evaluate("() => window.__beo.leadMemoText('', new Date().toISOString())")
            st_txt = s["specText"] or ""
            msum = s["msum"] or ""
            check(f"A9 [{tag}] 마지막 주 버튼 → 상담 신청 창 + 전체 옵션·별도 상담 전달",
                  s["modalOn"] and "별도 상담" in msum and all(x in msum for x in ["계약 특주 치수", "룸 어쿠스틱", "드럼 배치"])
                  and "시그니처" in msum and "화이트" in msum and "플레인" not in msum,
                  json.dumps({"modal": s["modalOn"], "msum": msum[:420]}, ensure_ascii=False))
            check(f"A9b [{tag}] 사양 텍스트에 전체 옵션 + 별도 상담 줄",
                  all(x in st_txt for x in ["아트보드(3면): 화이트", "시그니처", "방염", "시창: 600×800", "프로젝트창", "바닥 마루: 화이트 파인", "룸 어쿠스틱", "별도 상담:", "계약 특주 치수", "드럼 배치"]),
                  st_txt[:700])
            check(f"A9c [{tag}] 접수 메모(leadMemoText)에 전체 옵션 + [별도 상담] + [악기 배치]",
                  all(x in memo for x in ["[SIM_SPEC]", "[창문] 시창 600×800", "[추가 옵션] 프로젝트창", "[방염 자재]", "[운송]", "[별도 상담]",
                                          "계약 특주 치수", "룸 어쿠스틱 —", "드럼 배치", "[악기 배치] 전자드럼", "아트보드: 화이트", "바닥: 화이트 파인", "시그니처 트림"]),
                  memo[:900])
            shot(pg, f"modal-{tag}")
            check(f"A10 [{tag}] JS·페이지 오류 0", len(js_errors(logs)) == 0, json.dumps(js_errors(logs), ensure_ascii=False))
            click(pg, "#modalClose")
            pg.wait_for_timeout(150)

            # ---------- B. 저층 공간(?h=1750) 보존 + 특주 높이 별도 상담 ----------
            logs.clear()
            goto(pg, base + "configurator-beta.html?h=1750")
            focus_pillars(pg, vw)
            s = pg.evaluate(STATE_JS)
            labels = [i["label"] for i in (s["consult"] or [])]
            check(f"B1 [{tag}] 저층 공간 · 특주 높이 별도 상담 배지",
                  "특주 높이" in labels and "1" in s["reminders"] and "별도 상담" in s["reminders"]["1"],
                  json.dumps({"labels": labels, "rem": s["reminders"].get("1")}, ensure_ascii=False))
            check(f"B2 [{tag}] 저층 공간 조명 잠금 보존 (원형 직부등 1구 고정)",
                  s["state"]["light"] == "slim1" and s["lightPressed"] == ["slim1"] and "cob4000" in s["lightDisabledAll"]
                  and all(x in s["lightHidden"] for x in ["cob4000", "rail", "rail_u"])
                  and s["hChip"] is not None and "1,750" in s["hChip"] and s["cta"] == "다음 단계" and s["firstVisible"],
                  json.dumps({"light": s["state"]["light"], "pressed": s["lightPressed"], "disAll": s["lightDisabledAll"], "hidden": s["lightHidden"], "chip": s["hChip"]}, ensure_ascii=False))
            check(f"B2b [{tag}] 저층 공간 · 01 하단 바·넘침", footer_ok(s, True)[0] and no_overflow(s), footer_ok(s, True)[1])
            focus_pillars(pg, vw)
            shot(pg, f"lowceil-step1-{tag}")
            click(pg, "#ctaMain"); click(pg, "#ctaMain"); click(pg, "#ctaMain")
            s = pg.evaluate(STATE_JS)
            check(f"B3 [{tag}] 저층 공간 · 04 견적 라벨 + 원형 직부등 유지",
                  s["step"] == "pillar4" and s["cta"] == "이 사양으로 견적 상담" and not s["firstVisible"]
                  and s["state"]["light"] == "slim1" and "4" in s["reminders"] and "특주 높이" in s["reminders"]["4"],
                  json.dumps({"step": s["step"], "cta": s["cta"], "state": s["state"]["light"], "rem4": s["reminders"].get("4")}, ensure_ascii=False))
            click(pg, "#ctaMain")
            pg.wait_for_timeout(500)
            s = pg.evaluate(STATE_JS)
            check(f"B4 [{tag}] 저층 공간 · 상담 창에 특주 높이·원형 직부등 전달",
                  s["modalOn"] and "특주 높이" in (s["specText"] or "") and "1,750" in (s["specText"] or "")
                  and "원형 직부등 1구" in (s["specText"] or "") and "별도 상담: 특주 높이" in (s["specText"] or "")
                  and "별도 상담" in (s["msum"] or ""),
                  (s["specText"] or "")[:700])
            check(f"B5 [{tag}] 저층 공간 JS·페이지 오류 0", len(js_errors(logs)) == 0, json.dumps(js_errors(logs), ensure_ascii=False))
            click(pg, "#modalClose")

            # ---------- C. 기본 사양 — 정가 보존 · 상담 배지 없음 ----------
            logs.clear()
            goto(pg, base + "configurator-beta.html")
            s = pg.evaluate(STATE_JS)
            check(f"C1 [{tag}] 기본 사양 · 정가 3,100,000원 유지",
                  s["price"] == "3,100,000원" and s["consult"] == [] and "1" not in s["reminders"],
                  json.dumps({"price": s["price"], "consult": s["consult"], "rem": s["reminders"]}, ensure_ascii=False))
            check(f"C2 [{tag}] 기본 사양 · 중간 스텝 '다음 단계' + '상담만 먼저'",
                  s["step"] == "pillar1" and s["cta"] == "다음 단계" and s["firstVisible"] and s["first"] == "상담만 먼저",
                  json.dumps({"cta": s["cta"], "first": s["first"]}, ensure_ascii=False))
            click(pg, "#ctaMain"); click(pg, "#ctaMain"); click(pg, "#ctaMain")
            s = pg.evaluate(STATE_JS)
            check(f"C3 [{tag}] 기본 사양 · 04 견적 '이 사양으로 견적 상담' + 상담만 먼저 숨김",
                  s["step"] == "pillar4" and s["cta"] == "이 사양으로 견적 상담" and not s["firstVisible"] and "4" not in s["reminders"],
                  json.dumps({"step": s["step"], "cta": s["cta"], "firstVisible": s["firstVisible"]}, ensure_ascii=False))
            click(pg, "#ctaMain")
            pg.wait_for_timeout(500)
            s = pg.evaluate(STATE_JS)
            memo = pg.evaluate("() => window.__beo.leadMemoText('', new Date().toISOString())")
            check(f"C4 [{tag}] 기본 사양 · 상담 창 열림 + 별도 상담 없음",
                  s["modalOn"] and "별도 상담" not in (s["msum"] or "") and "[별도 상담]" not in memo and "3,100,000원" in (s["msum"] or ""),
                  (s["msum"] or "")[:400])
            check(f"C5 [{tag}] 기본 사양 JS·페이지 오류 0", len(js_errors(logs)) == 0, json.dumps(js_errors(logs), ensure_ascii=False))
            click(pg, "#modalClose")

            # ---------- D. embed=1 뷰어 무손상 ----------
            logs.clear()
            goto(pg, base + "configurator-beta.html?embed=1&exact=1&w=1300&d=2000&gr=ss")
            s = pg.evaluate(STATE_JS)
            check(f"D1 [{tag}] ?embed=1 뷰어 — 패널·하단 바 숨김 · 일반 모드 영향 없음",
                  s["embed"] and s["embedFlag"] and not s["panelShown"] and not s["footShown"] and len(js_errors(logs)) == 0,
                  json.dumps({"embed": s["embed"], "panelShown": s["panelShown"], "footShown": s["footShown"], "logs": js_errors(logs)}, ensure_ascii=False))

            # ---------- E. 대형 규격·고액 구성(1,500만 이상) — 390 만 추가 확인 ----------
            if vw == 390:
                logs.clear()
                goto(pg, base + "configurator-beta.html?w=4000&d=4000&gr=db&ws=double1200&pj=in&fm=1&fv=1&lm=rail_u")
                focus_pillars(pg, vw)
                s = pg.evaluate(STATE_JS)
                labels = [i["label"] for i in (s["consult"] or [])]
                check("E1 [390] 대형 규격·고액 구성 — 01 스텝 별도 상담 배지",
                      "대형 규격·고액 구성" in labels and "1" in s["reminders"] and "별도 상담" in s["reminders"]["1"],
                      json.dumps({"labels": labels, "rem": s["reminders"].get("1"), "price": s["price"]}, ensure_ascii=False))
                check("E1b [390] 대형 규격 · 01 하단 바·넘침(최대 금액)", footer_ok(s, True)[0] and no_overflow(s), footer_ok(s, True)[1] + f" price={s['price']}")
                shot(pg, "big-step1-390")
                # 04 견적까지 이동해 bigNote 배지 확인
                click(pg, "#ctaMain"); click(pg, "#ctaMain"); click(pg, "#ctaMain")
                focus_pillars(pg, vw)
                s = pg.evaluate(STATE_JS)
                check("E2 [390] 대형 규격 — 04 견적 bigNote + '이 사양으로 견적 상담'",
                      s["step"] == "pillar4" and s["bigNoteVisible"] and "별도 상담" in (s["bigNote"] or "")
                      and s["cta"] == "이 사양으로 견적 상담" and not s["firstVisible"] and no_overflow(s),
                      json.dumps({"step": s["step"], "bigNote": s["bigNote"], "cta": s["cta"], "foot": s["foot"]}, ensure_ascii=False))
                shot(pg, "big-last-step-390")
                check("E3 [390] 대형 규격 JS·페이지 오류 0", len(js_errors(logs)) == 0, json.dumps(js_errors(logs), ensure_ascii=False))

            out["viewports"].append({"viewport": f"{vw}x{vh}", "console": list(logs)})
            out["viewport_logs"][f"{vw}x{vh}"] = list(logs)
            ctx.close()
        browser.close()
    if httpd:
        httpd.shutdown()

    out["summary"] = {"total": len(out["checks"]), "failed": len(fails)}
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    print("\n=== SUMMARY ===")
    print(f"checks={len(out['checks'])} failed={len(fails)}")
    if fails:
        for x in fails[:20]:
            print("FAILED:", x[:300])
        raise SystemExit(1)


if __name__ == "__main__":
    main()

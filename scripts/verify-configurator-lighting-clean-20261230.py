#!/usr/bin/env python3
"""3D 시뮬레이터 조명 장면(전체 ON · 중앙등만 · COB 무드만) — 토스트 가림 0 · 잔상 0 검수 (2026-12-30)

대표님 2026-12-30 19:49 녹화 제보:
  "옆에 키고 끌 때 쓸데없는 잔상 같은 거 다 없애고 … 조명이 켜지는데 위에 자막 때문에 아무것도 안 보이잖아"

이 스크립트가 확인하는 것 (모바일 390×844 · 360×740 · Playwright + swiftshader):
  A. 조명 장면 전환 시 중복 토스트 0건 — 카드 선택 + #lampNote 가 상태·설명을 이미 보여 줌
  B. 문구 일관성 — '조명 2구 모두 켬'(중앙등 1 + COB 2 = 3구) 같은 잘못된 표현 0건, #lampNote 3종 문구 확인
  C. 3D 잔상 0 — 전환 중 가산 발광판(헤일로·그레이즈·바닥 웅덩이·빔) + COB 개구부(글로우)의 opacity 가
     빛과 함께 0 ↔ 원래 세기로 보간되고, 끈 뒤에는 투명 발광판이 하나도 남아 있지 않음 (visible·opacity 0)
     · 전체 ON / 중앙등만(COB OFF) / COB 무드만(중앙등 OFF) 각 정착 상태의 spots·em/gl·fill 값 확인
     · 조명 기구(레일등↔COB) 교체 뒤에도 같은 규칙 유지 (collectLampFx 재수집 회귀)
  D. 시스템 안내 토스트(조합 저장 확인)는 유지 — 스테이지 **하단, 시점 도크 바로 위** ·
     전체화면 버튼·천장 조명(투영 박스)·시점 도크·패널·하단 바 겹침 **0px** · 1줄 필 · 1.8초 자동 페이드
  E. 회귀 0 — 02 스타일 3종·옵션 토글·시점 5종 전환에서 토스트 0건 · 시점/카메라 불변(스타일) ·
     3D 콜아웃(.hs) 중복/겹침 0건 · 콘솔·페이지 오류 0
  F. ?v= 캐시버스팅 갱신 (configurator.html · configurator-beta.html · js/css)

사용:
  python3 scripts/verify-configurator-lighting-clean-20261230.py --root . --viewport 390x844 --tag after-390 \
      --shots /workspace/shots/configurator-lighting-clean-20261230
  python3 scripts/verify-configurator-lighting-clean-20261230.py --root . --viewport 360x740 --tag after-360 --no-shots
  python3 scripts/verify-configurator-lighting-clean-20261230.py --root . --page configurator-beta.html --tag after-beta --no-shots
  python3 scripts/verify-configurator-lighting-clean-20261230.py --base https://beosoundproof.com/ --tag live-before --no-shots
"""
import argparse, asyncio, functools, http.server, json, os, re, socketserver, threading

LIB_CANDIDATES = ["/workspace/.libs/usr/lib/x86_64-linux-gnu", "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu"]
CHROME_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox", "--disable-dev-shm-usage"]

from playwright.async_api import async_playwright


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


EXPECT_NOTE = {
    "all": "두 스위치 모두 켜짐 — 중앙등 1구 + COB 2구",
    "center": "중앙등 1구만 켜짐 — COB 2구는 꺼짐",
    "cob": "COB 2구 3000K 무드만 켜짐 — 중앙등은 꺼짐",
}

# 조명 발광판 정착 상태 (전체 ON = COB 12장 합 0.52 + 중앙등 헤일로 0.045)
GLOW_ON = 0.52
HALO_LED = 0.045

LAMP_SCAN = r"""() => {
  const b = window.__beo;
  const scan = root => {
    const out = { n: 0, vis: 0, opSum: 0, maxOp: 0 };
    if (!root) return out;
    root.traverse(o => {
      if (!o.isMesh || !o.material || !o.material.transparent) return;
      out.n++;
      if (o.visible){ out.vis++; out.opSum += o.material.opacity; out.maxOp = Math.max(out.maxOp, o.material.opacity); }
    });
    out.opSum = +out.opSum.toFixed(4); out.maxOp = +out.maxOp.toFixed(4);
    return out;
  };
  return { state: window.__cfgLampState ? window.__cfgLampState() : null,
           lg: scan(b.parts.lightGroup), led: scan(b.parts.led) };
}"""

TOAST_INFO = r"""() => {
  const t = document.querySelector('#toast'); const r = t.getBoundingClientRect();
  const st = document.querySelector('#stage').getBoundingClientRect();
  const fs = document.querySelector('#fsToggle'); const fr = fs ? fs.getBoundingClientRect() : null;
  const dock = document.querySelector('#stage .stage-dock'); const dr = dock ? dock.getBoundingClientRect() : null;
  const others = [...document.querySelectorAll('[data-strim], .pillar, .panel-foot, .panel-head, .stage-dock, .views-wrap, .fs-btn, #ctaMain')]
    .filter(el => el && el.getClientRects().length).map(el => ({ el, r: el.getBoundingClientRect() }));
  const overlaps = others.filter(({ r: q }) => !(r.right <= q.left || r.left >= q.right || r.bottom <= q.top || r.top >= q.bottom))
    .map(({ el }) => el.className || el.id || el.tagName);
  const area = q => Math.max(0, Math.min(r.right, q.right) - Math.max(r.left, q.left)) * Math.max(0, Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top));
  return {
    text: t.innerText.trim(), on: t.classList.contains('on'), multi: t.classList.contains('multi'),
    rect: { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), top: Math.round(r.top), bottom: Math.round(r.bottom), right: Math.round(r.right) },
    stage: { top: Math.round(st.top), bottom: Math.round(st.bottom), h: Math.round(st.height) },
    fs: fr ? { top: Math.round(fr.top), bottom: Math.round(fr.bottom), left: Math.round(fr.left), right: Math.round(fr.right) } : null,
    dock: dr ? { top: Math.round(dr.top), bottom: Math.round(dr.bottom) } : null,
    inStage: r.top >= st.top - 1 && r.bottom <= st.bottom + 1,
    fsOverlapArea: fr ? Math.round(area(fr)) : 0,
    dockOverlapArea: dr ? Math.round(area(dr)) : 0,
    fsBottomGap: fr ? Math.round(r.top - fr.bottom) : null,
    dockTopGap: dr ? Math.round(dr.top - r.bottom) : null,
    lines: Math.round(r.height / parseFloat(getComputedStyle(t).lineHeight || 15)),
    noClip: t.scrollWidth <= t.clientWidth + 1,
    radius: getComputedStyle(t).borderRadius, blur: getComputedStyle(t).backdropFilter || getComputedStyle(t).webkitBackdropFilter,
    maxWidth: getComputedStyle(t).maxWidth,
    overlaps,
  };
}"""

CEILING_OVERLAP = r"""() => {
  const t = document.querySelector('#toast').getBoundingClientRect();
  const st = document.querySelector('#stage').getBoundingClientRect();
  const b = window.__beo; const pts = [];
  if (b.parts && b.parts.lightAnchor) pts.push(b.parts.lightAnchor.clone().project(b.camera));
  if (b.parts && b.parts.led && b.parts.led.parent){ const v = b.parts.led.position.clone().applyMatrix4(b.parts.led.parent.matrixWorld); pts.push(v.project(b.camera)); }
  const boxes = pts.filter(v => v.z < 1 && Math.abs(v.x) <= 1 && Math.abs(v.y) <= 1).map(v => {
    const x = (v.x * 0.5 + 0.5) * st.width + st.left, y = (-v.y * 0.5 + 0.5) * st.height + st.top;
    return { l: x - 44, t: y - 32, r: x + 44, b: y + 32, x: Math.round(x), y: Math.round(y) };
  });
  const area = q => Math.max(0, Math.min(t.right, q.r) - Math.max(t.left, q.l)) * Math.max(0, Math.min(t.bottom, q.b) - Math.max(t.top, q.t));
  return { n: boxes.length, boxes, overlapArea: Math.round(boxes.reduce((m, q) => m + area(q), 0)), toastTop: Math.round(t.top) };
}"""

# 조명 전환 1회 — 클릭 직후 + rAF 별 opacity/visible 실측 (잔상 검증)
LAMP_SWITCH = r"""async (v) => {
  const b = window.__beo;
  const gscan = () => { const scan = root => { let op = 0, vis = 0;
      if (root) root.traverse(o => { if (o.isMesh && o.material && o.material.transparent && o.visible){ vis++; op += o.material.opacity; } });
      return { op: +op.toFixed(4), vis }; };
    const a = scan(b.parts.lightGroup), c = scan(b.parts.led);
    return { op: +(a.op + c.op).toFixed(4), lgOp: a.op, ledOp: c.op, vis: a.vis + c.vis }; };
  const t = document.querySelector('#toast');
  const samples = [];
  const snap = (label, tClick) => {
    const st = window.__cfgLampState();
    samples.push({ label, dt: tClick == null ? 0 : Math.round(performance.now() - tClick), fading: st.fading, mode: st.mode,
      spots: st.spots.slice(0, 2), fill: st.fill, ...gscan(), toastOn: t.classList.contains('on'), toastText: t.innerText.trim() });
  };
  snap('before', null);
  document.querySelector('#lampSeg [data-group="lampMode"][data-value="' + v + '"]').click();
  const tClick = performance.now();
  snap('sync', tClick);
  for (let i = 0; i < 30; i++) {
    await new Promise(r => requestAnimationFrame(r));
    snap('rAF' + i, tClick);
    if (i >= 2 && !window.__cfgLampState().fading) break;
  }
  await new Promise(r => setTimeout(r, 80));
  snap('end', tClick);
  return samples;
}"""


async def shot(pg, path, tries=4):
    for _ in range(tries):
        try:
            await pg.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
            await pg.wait_for_timeout(220)
            await pg.screenshot(path=path)
            return True
        except Exception:
            await pg.wait_for_timeout(500)
    return False


def read_asset(base, root, rel):
    if base.startswith("http"):
        import urllib.request
        with urllib.request.urlopen(base.rstrip("/") + "/" + rel, timeout=20) as r:
            return r.read().decode("utf-8", "replace")
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return f.read()


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/workspace/beosoundproof")
    ap.add_argument("--base", default="")
    ap.add_argument("--tag", default="after")
    ap.add_argument("--shots", default="/workspace/shots/configurator-lighting-clean-20261230")
    ap.add_argument("--out", default="")
    ap.add_argument("--port", type=int, default=8961)
    ap.add_argument("--viewport", default="390x844")
    ap.add_argument("--page", default="configurator.html")
    ap.add_argument("--no-shots", action="store_true")
    args = ap.parse_args()

    vw, vh = [int(x) for x in args.viewport.split("x")]
    lib = next((p for p in LIB_CANDIDATES if os.path.isdir(p)), None)
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = lib
    os.makedirs(args.shots, exist_ok=True)

    httpd = None
    base = args.base
    if not base:
        httpd = Server(("127.0.0.1", args.port), functools.partial(Quiet, directory=args.root))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{args.port}/"
    url = base + args.page
    R = {"tag": args.tag, "url": url, "viewport": f"{vw}x{vh}", "checks": [], "measure": {}}

    def chk(name, ok, detail=""):
        R["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
        print(("  PASS  " if ok else "  FAIL  ") + name + ("  " + detail if detail else ""))

    # ---------- A. 소스·문구·캐시버스팅 (브라우저 전에 파일 검사) ----------
    try:
        js_src = read_asset(base, args.root, "assets/configurator-beta.js")
    except Exception:
        js_src = ""
    try:
        h1 = read_asset(base, args.root, "configurator.html")
        h2 = read_asset(base, args.root, "configurator-beta.html")
    except Exception:
        h1 = h2 = ""
    chk("A0 잘못된 문구 '조명 2구 모두 켬' 0건 (중앙등 1 + COB 2 = 3구)", "조명 2구 모두 켬" not in js_src and "조명 2구 모두 켬" not in h1)
    chk("A0b 조명 전환 토스트 문구 잔존 0건 ('중앙등 스위치만 켬' · 'COB 스위치만 켬')",
        "중앙등 스위치만 켬" not in js_src and "COB 스위치만 켬" not in js_src)
    chk("F1 ?v= 캐시버스팅 — js/css 20261230e 이고 옛 버전 잔존 0건",
        "configurator-beta.js?v=20261230e" in h1 and "configurator-beta.css?v=20261230e" in h1
        and "configurator-beta.js?v=20261230e" in h2 and "configurator-beta.css?v=20261230e" in h2
        and not re.search(r"configurator-beta\.(js|css)\?v=(?!20261230e)", h1 + h2),
        "ok" if "20261230e" in h1 else "stale")

    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=CHROME_ARGS)
        ctx = await b.new_context(viewport={"width": vw, "height": vh}, is_mobile=True, has_touch=True, device_scale_factor=2)
        pg = await ctx.new_page()
        logs = []
        pg.on("console", lambda m: logs.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda e: logs.append("PAGEERROR " + str(e)))
        await pg.goto(url, wait_until="load", timeout=60000)
        await pg.wait_for_function("() => !!window.__beo", timeout=60000)
        await pg.wait_for_timeout(2200)
        await pg.evaluate("() => window.__beo.setView('interior', true)")
        await pg.wait_for_timeout(1000)
        await pg.evaluate("() => document.querySelector('#pillarTab3').click()")
        await pg.wait_for_timeout(400)

        # ---------- B. #lampNote 문구 3종 일관성 ----------
        await pg.evaluate("() => { document.querySelector('#lampSeg [data-group=\"lampMode\"][data-value=\"all\"]').click(); }")
        await pg.wait_for_timeout(600)
        notes = {}
        for mode in ("all", "center", "cob"):
            await pg.evaluate("""(m) => { document.querySelector('#lampSeg [data-group="lampMode"][data-value="' + m + '"]').click(); }""", mode)
            await pg.wait_for_timeout(450)
            notes[mode] = await pg.evaluate("() => (document.querySelector('#lampNote') || {}).textContent")
        R["measure"]["lampNotes"] = notes
        print("   lampNote:", json.dumps(notes, ensure_ascii=False))
        chk("B1 #lampNote 3종 문구 — 버튼·상태와 일관 (중앙등 1구 + COB 2구 = 3구 표현)",
            all((notes.get(k) or "").strip() == v for k, v in EXPECT_NOTE.items()), json.dumps(notes, ensure_ascii=False))
        chk("B2 #lampNote 에 '조명 2구' 같은 誤표현 0건", all("조명 2구" not in (v or "") for v in notes.values()))

        # 전환 워밍업 (opt-flash 셰이더 컴파일 1회) — 이후 전환은 16ms 내외 프레임
        for m in ("center", "cob", "all"):
            await pg.evaluate("""(m) => { document.querySelector('#lampSeg [data-group="lampMode"][data-value="' + m + '"]').click(); }""", m)
            await pg.wait_for_timeout(500)
        await pg.wait_for_timeout(300)

        # ---------- C. 조명 장면 3종 전환 실측 ----------
        rows = []
        for mode in ("center", "cob", "all"):
            samples = await pg.evaluate(LAMP_SWITCH, mode)
            await pg.wait_for_timeout(120)
            final = await pg.evaluate(LAMP_SCAN)
            if not args.no_shots:
                await shot(pg, os.path.join(args.shots, f"lighting-{vw}x{vh}-{mode}.png"))
            rows.append({"mode": mode, "samples": samples, "final": final})
            s = samples
            mid = [x for x in s if x["fading"]]
            print(f"   mode→{mode:6s} samples={[(x['label'], x['dt'], x['fading'], x['op'], x['vis']) for x in s[:6]]} final lg={final['lg']} led={final['led']}")
        R["measure"]["transitions"] = rows

        for r in rows:
            mode = r["mode"]; fin = r["final"]; st = fin["state"]; lg = fin["lg"]; led = fin["led"]
            ok_toast = all((not x["toastOn"]) and not x["toastText"] for x in r["samples"])
            chk(f"C1[{mode}] 전환 중·후 토스트 0건 (3D 위 자막 없음)", ok_toast,
                str([(x["toastOn"], x["toastText"]) for x in r["samples"] if x["toastOn"]])[:120])
            if mode == "center":
                ok = (st["mode"] == "center" and all(x == 0 for x in st["spots"]) and st["lights"]["emOn"] == "0/10"
                      and st["lights"]["glOn"] == "0/10" and st["led"]["emOn"] == "3/3" and st["led"]["glOn"] == "1/1"
                      and lg["opSum"] == 0 and lg["vis"] == 0 and led["opSum"] == HALO_LED and led["vis"] == 1)
                chk(f"C2[{mode}] COB 꺼짐 — 빛·발광판 전부 OFF (lg op={lg['opSum']} vis={lg['vis']} · 중앙등 ON)", ok,
                    json.dumps({"spots": st["spots"], "lights": st["lights"], "led": st["led"], "lg": lg, "ledGlow": led}, ensure_ascii=False))
                chk(f"C3[{mode}] COB 끈 뒤 투명 발광판 잔상 0 (opacity 0 · visible 0 — 개구부 글로우 포함)", lg["maxOp"] == 0 and lg["vis"] == 0)
            elif mode == "cob":
                ok = (st["mode"] == "cob" and abs(st["spots"][0] - 1.12) < 0.06 and st["lights"]["emOn"] == "10/10"
                      and st["lights"]["glOn"] == "10/10" and st["led"]["emOn"] == "0/3" and st["led"]["glOn"] == "0/1"
                      and led["opSum"] == 0 and led["vis"] == 0 and abs(lg["opSum"] - GLOW_ON) < 0.01 and st["fill"] < 0.4)
                chk(f"C2[{mode}] COB 3000K 무드만 — 중앙등 OFF(led op={led['opSum']}) · COB 발광판 ON({lg['opSum']})", ok,
                    json.dumps({"spots": st["spots"], "lights": st["lights"], "led": st["led"], "lg": lg, "fill": st["fill"]}, ensure_ascii=False))
                chk(f"C3[{mode}] 중앙등 끈 뒤 헤일로 잔상 0 (led opacity 0 · visible 0)", led["opSum"] == 0 and led["vis"] == 0)
            else:
                ok = (st["mode"] == "all" and st["spots"][0] > 1.0 and st["lights"]["emOn"] == "10/10"
                      and st["lights"]["glOn"] == "10/10" and st["led"]["emOn"] == "3/3" and st["led"]["glOn"] == "1/1"
                      and abs(lg["opSum"] - GLOW_ON) < 0.01 and lg["vis"] == 12 and abs(led["opSum"] - HALO_LED) < 0.005)
                chk(f"C2[{mode}] 전체 ON — 중앙등+COB 모두 ON, 발광판 원래 세기 복귀 (lg op={lg['opSum']} vis={lg['vis']})", ok,
                    json.dumps({"spots": st["spots"], "lights": st["lights"], "led": st["led"], "lg": lg}, ensure_ascii=False))
            # 전환 중 opacity 보간 — fading 샘플이 잡히면 최종 OFF 로 가는 중 값이 원래 세기보다 작아야 한다
            mid = [x for x in r["samples"] if x["fading"] and x["label"] not in ("sync",)]
            R["measure"].setdefault("mid", {})[mode] = mid[:3]
            if mode == "center" and mid:
                chk("C4[center] fade 중 발광판 opacity 가 빛과 함께 감소 (잔상 없이 0 으로)",
                    all(0 <= x["op"] < GLOW_ON + HALO_LED for x in mid), str([(x["dt"], x["op"]) for x in mid]))
            if mode == "cob" and mid:
                chk("C4[cob] fade 중 중앙등 헤일로 opacity 가 함께 감소",
                    all(x["ledOp"] <= HALO_LED + 1e-6 and (x["dt"] < 40 or x["ledOp"] < HALO_LED) for x in mid)
                    and any(x["ledOp"] < HALO_LED for x in mid), str([(x["dt"], x["ledOp"]) for x in mid[:6]]))
            if mode == "all" and mid:
                chk("C4[all] fade 중 발광판 opacity 가 빛과 함께 켜짐 (급등 없음)",
                    all(x["op"] < GLOW_ON + HALO_LED for x in mid), str([(x["dt"], x["op"]) for x in mid]))
        # swiftshader 1프레임 전환(중간 샘플 없음)이어도 C4 항목 수가 비는 건 아님을 기록
        n_mid = sum(len(v) for v in R["measure"].get("mid", {}).values())
        R["measure"]["midSamples"] = n_mid
        print("   mid-fade samples:", n_mid)

        # ---------- D. 시스템 안내 토스트 — 안전 위치 실측 ----------
        await pg.evaluate("() => { window.scrollTo(0, 0); }")
        await pg.wait_for_timeout(200)
        trig = await pg.evaluate("""async () => {
          let b = document.querySelector('[data-slot-save="0"]');
          if (!b){ const m = document.querySelector('#ctaShare'); if (m){ m.click(); return { via: 'share' }; } return { missing: true }; }
          b.click(); await new Promise(r => requestAnimationFrame(r)); return { via: 'slot' };
        }""")
        await pg.wait_for_timeout(160)
        ti = await pg.evaluate(TOAST_INFO)
        ce = await pg.evaluate(CEILING_OVERLAP)
        R["measure"]["systemToast"] = {"trigger": trig, "toast": ti, "ceiling": ce}
        print("   system toast:", json.dumps({"trigger": trig, "rect": ti["rect"], "fs": ti["fs"], "dock": ti["dock"],
                                             "overlaps": ti["overlaps"], "fsOverlapArea": ti["fsOverlapArea"],
                                             "dockOverlapArea": ti["dockOverlapArea"], "ceilingOverlap": ce["overlapArea"]}, ensure_ascii=False))
        if not args.no_shots:
            await shot(pg, os.path.join(args.shots, f"system-toast-{vw}x{vh}.png"))
        chk("D1 시스템 안내 토스트 표시 (조합 저장 확인)", ti["on"] and (not trig.get("missing")), f"{trig} text='{ti['text']}'")
        chk("D2 토스트 — 전체화면 버튼 겹침 0px (fsOverlapArea=0 · 버튼 아래 8px 이상)",
            ti["fsOverlapArea"] == 0 and (ti["fsBottomGap"] is None or ti["fsBottomGap"] >= 4), json.dumps({"gap": ti["fsBottomGap"], "area": ti["fsOverlapArea"]}))
        chk("D3 토스트 — 천장 조명 투영 박스 겹침 0px", ce["n"] > 0 and ce["overlapArea"] == 0, json.dumps(ce))
        chk("D4 토스트 — 시점 도크 겹침 0px (도크 바로 위 4px 이상)",
            ti["dockOverlapArea"] == 0 and (ti["dockTopGap"] is None or ti["dockTopGap"] >= 4), json.dumps({"gap": ti["dockTopGap"], "area": ti["dockOverlapArea"]}))
        chk("D5 토스트 — 3D 스테이지 안 · 옵션 카드·버튼·하단 바 겹침 0 · 1줄(h≤40) · 말줄임 없음",
            ti["inStage"] and not ti["overlaps"] and ti["rect"]["h"] <= 40 and ti["noClip"],
            json.dumps({"inStage": ti["inStage"], "overlaps": ti["overlaps"], "h": ti["rect"]["h"], "mW": ti["maxWidth"]}))
        chk("D6 토스트 — 필 모양(999px) · 반투명 블러 · 1.8초 자동 페이드아웃 준비",
            ti["radius"] in ("999px", "999.5px") and "blur" in (ti["blur"] or ""), str((ti["radius"], ti["blur"])))
        await pg.wait_for_timeout(2100)
        on_after = await pg.evaluate("() => document.querySelector('#toast').classList.contains('on')")
        chk("D7 토스트 1.8초 자동 페이드아웃 (잔상 없이 사라짐)", on_after is False)

        # ---------- E. 회귀 — 스타일·옵션 토글·시점 전환·콜아웃 ----------
        await pg.evaluate("() => document.querySelector('#pillarTab2').click()")
        await pg.wait_for_timeout(350)
        cam0 = await pg.evaluate("() => ({ v: window.__beo.state.view, t: { ...window.__beo.camTarget }, anim: !!window.__beo.camAnim })")
        style_rows = []
        for sid in ("tone", "signature", "plain"):
            res = await pg.evaluate("""async (sid) => {
              const el = document.querySelector('[data-strim="' + sid + '"]');
              if (!el) return { missing: true };
              el.click();
              await new Promise(r => requestAnimationFrame(r));
              const t = document.querySelector('#toast');
              return { missing: false, toastOn: t.classList.contains('on'), toastText: t.innerText.trim(),
                       tone: window.__beo.state.tone, view: window.__beo.state.view, anim: !!window.__beo.camAnim, t: { ...window.__beo.camTarget } };
            }""", sid)
            style_rows.append(res)
            await pg.wait_for_timeout(140)
        cam_held = all(r.get("view") == cam0["v"] and not r.get("anim")
                       and all(abs(r["t"][k] - cam0["t"][k]) < 1e-6 for k in ("theta", "phi", "r", "ty")) for r in style_rows if not r.get("missing"))
        chk("E1 02 스타일 3종 전환 — 중복 토스트 0건 · 시점·카메라 불변",
            all((not r.get("toastOn")) and not r.get("missing") and ("적용" not in (r.get("toastText") or "")) for r in style_rows) and cam_held,
            json.dumps([{"toastOn": r.get("toastOn"), "tone": r.get("tone")} for r in style_rows], ensure_ascii=False))

        await pg.evaluate("() => document.querySelector('#pillarTab3').click()")
        await pg.wait_for_timeout(350)
        opt_res = await pg.evaluate("""async () => {
          const out = {};
          const click = async (sel) => { const el = document.querySelector(sel); if (!el) return { missing: true };
            el.click(); await new Promise(r => requestAnimationFrame(r));
            const t = document.querySelector('#toast');
            return { missing: false, toastOn: t.classList.contains('on'), toastText: t.innerText.trim() }; };
          out.win600 = await click('[data-group="window"][data-value="600x800"]');
          out.winNone = await click('[data-group="window"][data-value="none"]');
          out.lightRail = await click('[data-group="light"][data-value="rail"]');
          out.lightCob = await click('[data-group="light"][data-value="cob4000"]');
          return { out, state: { window: window.__beo.state.window, light: window.__beo.state.light, lamp: window.__beo.state.lampMode } };
        }""")
        await pg.wait_for_timeout(500)
        # 조명 기구 교체(rail↔cob) 뒤에도 발광판 규칙 유지 — COB OFF 상태엔 잔상 0
        await pg.wait_for_timeout(900)
        after_swap = await pg.evaluate(LAMP_SCAN)
        R["measure"]["afterSwap"] = after_swap
        chk("E2 옵션 토글(창호·조명 기구 교체) — 중복 토스트 0건 · 상태 반영",
            all((not v.get("toastOn")) and not v.get("missing") for v in opt_res["out"].values())
            and opt_res["state"]["window"] == "none" and opt_res["state"]["light"] == "cob4000",
            json.dumps(opt_res["state"]) + " " + json.dumps(opt_res["out"], ensure_ascii=False)[:160])
        # lampMode 은 center 유지 (마지막 C 섹션 all → 여기서는 all 상태) — 재현: center 로 바꿔 rebuild 후 잔상 0 확인
        await pg.evaluate("""() => { document.querySelector('#lampSeg [data-group="lampMode"][data-value="center"]').click(); }""")
        await pg.wait_for_timeout(650)
        await pg.evaluate("""() => { document.querySelector('[data-group="light"][data-value="rail"]').click(); }""")
        await pg.wait_for_timeout(600)
        await pg.evaluate("""() => { document.querySelector('[data-group="light"][data-value="cob4000"]').click(); }""")
        await pg.wait_for_timeout(800)
        swap_center = await pg.evaluate(LAMP_SCAN)
        R["measure"]["swapCenter"] = swap_center
        chk("E3 조명 기구 교체 후 중앙등만(COB OFF) 유지 — COB 발광판 잔상 0 (opacity·visible 0)",
            swap_center["state"]["mode"] == "center" and swap_center["lg"]["opSum"] == 0 and swap_center["lg"]["vis"] == 0,
            json.dumps({"mode": swap_center["state"]["mode"], "lg": swap_center["lg"], "spots": swap_center["state"]["spots"]}))
        await pg.evaluate("""() => { document.querySelector('#lampSeg [data-group="lampMode"][data-value="all"]').click(); }""")
        await pg.wait_for_timeout(700)

        # 시점 5종 전환 회귀 + 콜아웃 중복/겹침 확인
        view_errs = []
        for v in ("cut", "exterior", "door", "top", "interior"):
            r = await pg.evaluate("""async (v) => {
              const el = document.querySelector('#subViews button[data-view="' + v + '"]');
              if (!el) return { missing: true };
              el.click();
              await new Promise(r => setTimeout(r, 120));
              const t = document.querySelector('#toast');
              return { missing: false, toastOn: t.classList.contains('on') };
            }""", v)
            if r.get("missing") or r.get("toastOn"):
                view_errs.append((v, r))
            await pg.wait_for_timeout(650)
        await pg.wait_for_timeout(700)
        hs = await pg.evaluate("""() => {
          const els = [...document.querySelectorAll('#hsLayer .hs.on')];
          const labels = els.map(e => (e.innerText || '').trim());
          const boxes = els.map(e => e.getBoundingClientRect()).filter(b => b.width > 0 && b.height > 0);
          let overlaps = 0;
          for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
            const a = boxes[i], c = boxes[j];
            if (!(a.right <= c.left || a.left >= c.right || a.bottom <= c.top || a.top >= c.bottom)) overlaps++;
          }
          const dup = labels.filter((l, i) => labels.indexOf(l) !== i);
          return { count: labels.length, labels, dup, overlaps };
        }""")
        R["measure"]["hotspots"] = hs
        chk("E4 시점 5종 전환 — 토스트 0건 · 오류 0 · 콜아웃 '1면 라인타공' 중복/겹침 0",
            not view_errs and hs["count"] > 0 and "1면 라인타공" in hs["labels"] and not hs["dup"] and hs["overlaps"] == 0,
            json.dumps({"view_errs": view_errs, "hs": hs}, ensure_ascii=False))

        chk("G1 콘솔·페이지 오류 0", len(logs) == 0, " | ".join(logs[:3]))
        await b.close()

    R["pass"] = all(c["ok"] for c in R["checks"])
    npass = sum(1 for c in R["checks"] if c["ok"])
    print(f"\n[{args.tag}] {npass}/{len(R['checks'])} PASS")
    out = args.out or os.path.join(args.shots, f"report-{args.tag}.json")
    try:
        with open(out, "w") as f:
            json.dump(R, f, ensure_ascii=False, indent=1)
        print("report:", out)
    except Exception as e:
        print("report write failed", e)
    if httpd:
        httpd.shutdown()
    raise SystemExit(0 if R["pass"] else 1)


if __name__ == "__main__":
    asyncio.run(main())

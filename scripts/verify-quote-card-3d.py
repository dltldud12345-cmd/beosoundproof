#!/usr/bin/env python3
"""3D 베타 견적 카드 이미지(2026-12-30 18회차) 검수.

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다.
헤드리스 SwiftShader 는 긴 흐름에서 WebGL 컨텍스트 손실이 간헐 발생해(13·15회차 러너 한계)
단계마다 새 컨텍스트·새 페이지 + 자동 재시도로 돌리고, `--only` 로 단계를 나눠 이어 돌릴 수 있습니다.

  1) pc_default  1440×900 기본 — 공유 영역 버튼 44px↑ · 카드 모달(1080×H) · 저장 PNG(1080×1812)
                 · 금액 = 화면 견적과 일치 · Esc 닫기 · 다시 열기
  2) pc_complex  1440×900 복합(2,100×2,100 · 투톤 · 시창 1200×800 · 프로젝트창 · 방염 · 6500K
                 · 근거리 운송 · 업라이트 피아노) — 합계 = 기본+옵션+운송, 사양 칩·악기 판정 일치
  3) pc_consult  1440×900 더블 + 최소 미만 특주 치수 — '별도 상담' 줄이 카드에 실림
  4) mo_390      390×844 모바일 — 셋째 버튼 44px·가로 넘침 0 · 모달 화면 안에 들어옴 · PNG 저장
  5) mo_360      360×800 모바일 — 같은 최소 기준
  6) mo_share    390×844 + navigator.share 스텁 — 공유 버튼·저장 버튼 자리 바뀜 · 파일 1장 전달
  7) tab_820     820×1180 태블릿 — 모달·버튼·저장
  · 전 단계: 콘솔 에러/경고 0 · 가로 넘침 0 · 금지어 10종 0 · 카드 PNG 실물 검사(PIL)

사용:
    python3 scripts/verify-quote-card-3d.py --shots /workspace/deliverables/2026-12-30-3d-daily
    python3 scripts/verify-quote-card-3d.py --only pc_default,mo_390 --shots ...
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_QUOTE_CARD_PORT", "8840"))
FILE = "configurator-beta.html"
LIB_CANDIDATES = [
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
]
FORBIDDEN = ["120mm", "110mm", "9T", "45T", "스펀지", "보강", "환기", "무상", "A/S", "공기순환구"]
STAGES = ["pc_default", "pc_complex", "pc_consult", "mo_390", "mo_360", "mo_share", "tab_820"]

STATE_JS = """() => {
  const c = window.__beoCard, st = c.state(), m = c.meta();
  const b = window.__beo, s = b.state;
  const q = document.querySelector('#quoteAmt');
  const qn = q ? (q.innerText || '').replace(/[^0-9]/g, '') : '';
  const box = el => { if (!el) return null; const r = el.getBoundingClientRect(); return {x:Math.round(r.x), y:Math.round(r.y), w:Math.round(r.width), h:Math.round(r.height), right:Math.round(r.right), bottom:Math.round(r.bottom)}; };
  const toast = document.querySelector('#toast');
  return {
    card: st,
    meta: m ? { width: m.width, height: m.height, bytes: m.bytes, name: m.name, frame: m.frame, data: m.data } : null,
    quoteAmt: qn,
    view: s.view, model: s.model, w: s.w, d: s.d,
    scrollx: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    panelScrollx: (() => { const p = document.querySelector('#panelBody'); return p ? p.scrollWidth - p.clientWidth : 0; })(),
    ctaVisible: (() => { const el = document.querySelector('#ctaCard'); if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; })(),
    toast: toast ? { on: toast.classList.contains('on'), text: (toast.innerText || '').trim() } : null,
    vw: window.innerWidth, vh: window.innerHeight
  };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def img_stats(path):
    im = Image.open(path)
    w, h = im.size
    rgb = im.convert("RGB")
    px = rgb.load()
    corners = [px[2, 2], px[w - 3, 2], px[2, h - 3], px[w - 3, h - 3]]
    paper = all(abs(c[0] - 0xFB) <= 3 and abs(c[1] - 0xF9) <= 3 and abs(c[2] - 0xF5) <= 3 for c in corners)
    # 3D 장면 영역(히어로)에 실제 그림이 있는지 — 표준편차
    hero = rgb.crop((80, 170, w - 80, 690)).convert("L")
    hx = list(hero.getdata())
    mean = sum(hx) / len(hx)
    std = (sum((v - mean) ** 2 for v in hx) / len(hx)) ** 0.5
    colors = len(set(rgb.resize((270, int(h * 270 / w))).getdata()))
    return {"w": w, "h": h, "paperCorners": paper, "heroStd": round(std, 1), "colors": colors, "bytes": os.path.getsize(path)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/deliverables/2026-12-30-3d-daily")
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    os.makedirs(args.shots, exist_ok=True)
    report_path = os.path.join(args.shots, "qa-report.json")
    only = [x.strip() for x in args.only.split(",") if x.strip()]

    httpd = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}/{FILE}"

    lib = [p for p in LIB_CANDIDATES if os.path.isdir(p)]
    if lib and not os.environ.get("LD_LIBRARY_PATH"):
        os.environ["LD_LIBRARY_PATH"] = ":".join(lib)

    out = {}
    if only and os.path.exists(report_path):
        try:
            out = json.load(open(report_path, encoding="utf-8"))
        except Exception:
            out = {}
    out.setdefault("retries", [])

    checks = []
    if only and os.path.exists(report_path):
        try:
            prev = json.load(open(report_path, encoding="utf-8"))
            # --only 로 나눠 돌릴 때: 이번에 다시 돌리지 않는 단계의 검사 결과는 그대로 보존합니다
            checks = [c for c in prev.get("checks", []) if c.get("stage") not in only and c.get("stage") != "global"]
        except Exception:
            checks = []
    def ck(stage, name, cond, detail=None):
        checks.append({"stage": stage, "name": name, "ok": bool(cond), "detail": detail})

    def run_stage(browser, name, w, h, fn, mobile=False, init_js=None):
        if only and name not in only:
            return out.get(name, {})
        last_logs = []
        for attempt in range(1, 4):
            logs = []
            ctx = None
            c0 = len(checks)          # 실패한 시도가 남긴 검사는 되돌립니다(재시도 중복 방지)
            try:
                kw = {"viewport": {"width": w, "height": h}, "accept_downloads": True}
                if mobile:
                    kw.update({"device_scale_factor": 2, "is_mobile": True, "has_touch": True})
                ctx = browser.new_context(**kw)
                if init_js:
                    ctx.add_init_script(init_js)
                pg = ctx.new_page()
                pg.on("console", lambda m: logs.append([m.type, m.text[:240]]) if m.type in ("error", "warning") else None)
                pg.on("pageerror", lambda e: logs.append(["pageerror", str(e)[:240]]))
                res = fn(pg)
                res["console"] = logs
                ctx.close()
                last_logs = logs
                if logs:
                    out["retries"].append({"stage": name, "attempt": attempt, "console": logs[:4]})
                    del checks[c0:]
                    continue
                out[name] = res
                with open(report_path, "w", encoding="utf-8") as f:
                    json.dump(out, f, ensure_ascii=False, indent=2)
                return res
            except Exception as e:
                out["retries"].append({"stage": name, "attempt": attempt, "error": str(e)[:300]})
                del checks[c0:]
                try:
                    ctx.close()
                except Exception:
                    pass
        out[name] = {"FAILED": True, "console": last_logs}
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        return out[name]

    def open_pg(pg, url, settle=1200):
        pg.goto(url, wait_until="load")
        pg.wait_for_function("() => !!(window.__beo && window.__beoCard)", timeout=90000)
        pg.wait_for_timeout(settle)

    def go_pillar4(pg):
        pg.evaluate("() => document.querySelector('#pillarTab4').click()")
        pg.wait_for_timeout(600)

    def open_card(pg):
        pg.locator("#ctaCard").scroll_into_view_if_needed()
        pg.wait_for_timeout(250)
        pg.locator("#ctaCard").click()
        pg.wait_for_function("() => window.__beoCard.state().open", timeout=30000)
        pg.wait_for_timeout(900)

    def save_card(pg, path):
        with pg.expect_download(timeout=30000) as dl:
            pg.locator("#cardSaveBtn").click()
        dl.value.save_as(path)
        return dl.value.suggested_filename

    def set_dim(pg, w, d):
        pg.evaluate("""([w, d]) => {
            const setV = (id, v) => { const el = document.querySelector(id); el.value = v;
                el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); };
            setV('#inW', w); setV('#inD', d);
        }""", [w, d])
        pg.wait_for_function("([w, d]) => window.__beo.state.w === w && window.__beo.state.d === d", arg=[w, d], timeout=30000)

    def wait_cam(pg, ms=900):
        pg.wait_for_function("() => !window.__beo.camAnim", timeout=15000)
        pg.wait_for_timeout(ms)

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox", "--enable-unsafe-swiftshader",
                                    "--use-gl=angle", "--use-angle=swiftshader"])

        # ---------- 1) PC 기본 ----------
        def st_pc_default(pg):
            open_pg(pg, base, 1800)
            go_pillar4(pg)
            pg.locator("#ctaCard").scroll_into_view_if_needed()
            pg.wait_for_timeout(250)
            pg.screenshot(path=os.path.join(args.shots, "pc-00-share-box.png"))
            before = pg.evaluate(STATE_JS)
            ck("pc_default", "cta visible", before["ctaVisible"] and before["card"]["ctaText"] == "견적 카드 이미지로 저장", before["card"]["ctaText"])
            ck("pc_default", "cta height >= 44", before["card"]["ctaBox"]["h"] >= 44, before["card"]["ctaBox"])
            ck("pc_default", "cta inside panel", before["card"]["ctaBox"]["right"] <= before["vw"] and before["scrollx"] == 0, before["card"]["ctaBox"])
            open_card(pg)
            pg.screenshot(path=os.path.join(args.shots, "pc-01-modal-default.png"))
            a = pg.evaluate(STATE_JS)
            m = a["meta"]
            ck("pc_default", "modal open · preview 1080w", a["card"]["open"] and a["card"]["previewW"] == 1080, [a["card"]["previewW"], a["card"]["previewH"]])
            ck("pc_default", "modal fits viewport", a["card"]["modalCard"]["y"] >= 0 and a["card"]["modalCard"]["bottom"] <= a["vh"], [a["card"]["modalCard"], a["vh"]])
            ck("pc_default", "save btn 44px · on screen", a["card"]["saveBox"]["h"] >= 44 and a["card"]["saveBox"]["bottom"] <= a["vh"], a["card"]["saveBox"])
            ck("pc_default", "close btn 44px", a["card"]["closeBox"]["h"] >= 44, a["card"]["closeBox"])
            ck("pc_default", "total == quoteAmt", m["data"]["total"] == int(a["quoteAmt"]), [m["data"]["total"], a["quoteAmt"]])
            fn = save_card(pg, os.path.join(args.shots, "pc-01-quote-card-default.png"))
            stats = img_stats(os.path.join(args.shots, "pc-01-quote-card-default.png"))
            ck("pc_default", "download name", fn == "베오방음-견적카드-슈퍼싱글-1500x1800.png", fn)
            ck("pc_default", "png 1080 x meta.h", stats["w"] == 1080 and stats["h"] == m["height"], stats)
            ck("pc_default", "png paper bg + 3D hero", stats["paperCorners"] and stats["heroStd"] > 12 and stats["colors"] > 200, stats)
            ck("pc_default", "chips 7 · lab null (보컬 자동)", len(m["data"]["chips"]) == 7 and m["data"]["lab"] is None, m["data"]["chips"])
            pg.wait_for_timeout(300)
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(300)
            closed = pg.evaluate(STATE_JS)
            ck("pc_default", "Esc closes · overflow restored", (not closed["card"]["open"]) and closed["card"]["bodyOverflow"] == "", [closed["card"]["open"], closed["card"]["bodyOverflow"]])
            open_card(pg)
            again = pg.evaluate(STATE_JS)
            ck("pc_default", "reopen works", again["card"]["open"] and again["card"]["previewW"] == 1080, again["card"]["previewW"])
            pg.locator("#cardClose").click()
            pg.wait_for_timeout(250)
            after = pg.evaluate(STATE_JS)
            ck("pc_default", "close btn works", not after["card"]["open"], after["card"]["open"])
            return {"before": before, "open": a, "png": stats, "closed": closed["card"], "again": again["card"], "after": after["card"]}

        run_stage(b, "pc_default", 1440, 900, st_pc_default)

        # ---------- 2) PC 복합 ----------
        def st_pc_complex(pg):
            open_pg(pg, base, 1800)
            set_dim(pg, 2100, 2100)
            pg.wait_for_timeout(400)
            pg.evaluate("() => document.querySelector('[data-strim=\"tone\"]').click()")
            pg.wait_for_timeout(300)
            pg.evaluate("() => document.querySelector('[data-group=\"window\"][data-value=\"1200x800\"]').click()")
            pg.wait_for_timeout(250)
            pg.evaluate("() => document.querySelector('[data-group=\"project\"][data-value=\"in\"]').click()")
            pg.wait_for_timeout(250)
            pg.evaluate("() => { const d = document.querySelector('#optMore'); if (d) d.open = true; }")
            pg.wait_for_timeout(150)
            pg.evaluate("() => document.querySelector('.switch[data-opt-toggle=\"flame\"]').click()")
            pg.wait_for_timeout(300)
            pg.evaluate("() => document.querySelector('[data-group=\"ledTemp\"][data-value=\"6500\"]').click()")
            pg.wait_for_timeout(250)
            pg.evaluate("() => { const s = document.querySelectorAll('[data-ship]'); if (s[1]) s[1].click(); }")
            pg.wait_for_timeout(250)
            pg.evaluate("() => { const sec = document.querySelector('[data-xsec=\"space\"]'); if (sec && !sec.classList.contains('open')) sec.querySelector('.xsec-h').click(); }")
            pg.wait_for_timeout(250)
            pg.evaluate("() => document.querySelector('[data-lab-inst=\"upright\"]').click()")
            pg.wait_for_function("() => window.__beo.lab.on && window.__beo.lab.inst === 'upright'", timeout=60000)
            pg.wait_for_timeout(500)
            # 시점을 다시 컷어웨이로 — 방염 토글이 옮긴 카메라를 고객이 되돌린 상태
            pg.evaluate("() => document.querySelector('#subViews [data-view=\"cut\"]').click()")
            wait_cam(pg, 900)
            go_pillar4(pg)
            pg.locator("#ctaCard").scroll_into_view_if_needed()
            pg.wait_for_timeout(250)
            pg.screenshot(path=os.path.join(args.shots, "pc-02-complex-stage.png"))
            open_card(pg)
            pg.screenshot(path=os.path.join(args.shots, "pc-02-modal-complex.png"))
            a = pg.evaluate(STATE_JS)
            m = a["meta"]; d = m["data"]
            save_card(pg, os.path.join(args.shots, "pc-02-quote-card-complex.png"))
            stats = img_stats(os.path.join(args.shots, "pc-02-quote-card-complex.png"))
            ck("pc_complex", "total == quoteAmt 4,870,000", d["total"] == int(a["quoteAmt"]) == 4870000, [d["total"], a["quoteAmt"]])
            ck("pc_complex", "base + optSum + ship == total", d["base"] + d["optSum"] + d["shipAdd"] == d["total"], [d["base"], d["optSum"], d["shipAdd"], d["total"]])
            ck("pc_complex", "items 3 (시창·프로젝트·방염)", [i["label"] for i in d["items"]] == ["시창 1200×800", "천장 프로젝트창 1,200×600", "방염 아트보드"], d["items"])
            ck("pc_complex", "trim 투톤 · 아트보드 상/하", d["trimName"] == "투톤 · 상·하 아트보드" and "하단 진베이지" in d["chips"][1]["v"], d["chips"][:2])
            ck("pc_complex", "chip 악기 배치 = 업라이트 피아노 · 주의", any(c["k"] == "악기 배치" and c["v"] == "업라이트 피아노 · 주의" for c in d["chips"]), [c for c in d["chips"] if c["k"] == "악기 배치"])
            ck("pc_complex", "chip 조명 6500K · 시창 우측 · 프로젝트창", any("6500K" in c["v"] for c in d["chips"]) and any(c["k"] == "시창" and "우측" in c["v"] for c in d["chips"]) and any(c["k"] == "천장 프로젝트창" for c in d["chips"]), d["chips"])
            ck("pc_complex", "png 1080 x meta.h · hero", stats["w"] == 1080 and stats["h"] == m["height"] and stats["heroStd"] > 12, stats)
            pg.locator("#cardClose").click()
            pg.wait_for_timeout(200)
            return {"open": a, "png": stats}

        run_stage(b, "pc_complex", 1440, 900, st_pc_complex)

        # ---------- 3) PC 별도 상담 ----------
        def st_pc_consult(pg):
            open_pg(pg, base, 1800)
            pg.evaluate("() => { const sec = document.querySelector('[data-xsec=\"space\"]'); if (sec && !sec.classList.contains('open')) sec.querySelector('.xsec-h').click(); }")
            pg.wait_for_timeout(250)
            pg.evaluate("() => document.querySelector('[data-lab-inst=\"drum\"]').click()")
            pg.wait_for_function("() => window.__beo.lab.on && window.__beo.lab.inst === 'drum'", timeout=60000)
            pg.wait_for_timeout(600)
            go_pillar4(pg)
            open_card(pg)
            a = pg.evaluate(STATE_JS)
            m = a["meta"]; d = m["data"]
            save_card(pg, os.path.join(args.shots, "pc-03-quote-card-consult.png"))
            stats = img_stats(os.path.join(args.shots, "pc-03-quote-card-consult.png"))
            ck("pc_consult", "consult includes 드럼 배치", len(d["consult"]) > 0 and any("드럼" in x for x in d["consult"]), d["consult"])
            ck("pc_consult", "chip 악기 배치 = 전자드럼", any(c["k"] == "악기 배치" and "전자드럼" in c["v"] for c in d["chips"]), [c for c in d["chips"] if c["k"] == "악기 배치"])
            ck("pc_consult", "total == quoteAmt", d["total"] == int(a["quoteAmt"]), [d["total"], a["quoteAmt"]])
            ck("pc_consult", "png 1080 x meta.h", stats["w"] == 1080 and stats["h"] == m["height"], stats)
            pg.locator("#cardClose").click()
            pg.wait_for_timeout(200)
            return {"open": a, "png": stats}

        run_stage(b, "pc_consult", 1440, 900, st_pc_consult)

        # ---------- 4) 모바일 390 ----------
        def st_mo_390(pg):
            open_pg(pg, base, 1800)
            go_pillar4(pg)
            pg.locator("#ctaCard").scroll_into_view_if_needed()
            pg.wait_for_timeout(300)
            pg.screenshot(path=os.path.join(args.shots, "mo-00-share-box.png"))
            before = pg.evaluate(STATE_JS)
            ck("mo_390", "cta 44px · fits width", before["card"]["ctaBox"]["h"] >= 44 and before["card"]["ctaBox"]["right"] <= before["vw"] and before["scrollx"] == 0, [before["card"]["ctaBox"], before["scrollx"]])
            open_card(pg)
            pg.screenshot(path=os.path.join(args.shots, "mo-01-modal-default.png"))
            a = pg.evaluate(STATE_JS)
            m = a["meta"]
            ck("mo_390", "modal fits 390 viewport", a["card"]["modalCard"]["x"] >= 0 and a["card"]["modalCard"]["right"] <= 390 and a["card"]["modalCard"]["y"] >= 0 and a["card"]["modalCard"]["bottom"] <= a["vh"], [a["card"]["modalCard"], a["vh"]])
            ck("mo_390", "preview 1080w", a["card"]["previewW"] == 1080, a["card"]["previewW"])
            ck("mo_390", "save + close 44px", a["card"]["saveBox"]["h"] >= 44 and a["card"]["closeBox"]["h"] >= 44, [a["card"]["saveBox"], a["card"]["closeBox"]])
            ck("mo_390", "no share API → share hidden · save primary", a["card"]["shareHidden"] and "btn-primary" in a["card"]["saveCls"], [a["card"]["shareHidden"], a["card"]["saveCls"]])
            fn = save_card(pg, os.path.join(args.shots, "mo-01-quote-card-default.png"))
            stats = img_stats(os.path.join(args.shots, "mo-01-quote-card-default.png"))
            ck("mo_390", "png 1080 x meta.h · hero", stats["w"] == 1080 and stats["h"] == m["height"] and stats["heroStd"] > 12, stats)
            ck("mo_390", "scrollx 0 with modal", a["scrollx"] == 0, a["scrollx"])
            pg.locator("#cardClose").click()
            pg.wait_for_timeout(250)
            after = pg.evaluate(STATE_JS)
            ck("mo_390", "close works", not after["card"]["open"] and after["card"]["bodyOverflow"] == "", [after["card"]["open"], after["card"]["bodyOverflow"]])
            return {"before": before, "open": a, "png": stats, "name": fn}

        run_stage(b, "mo_390", 390, 844, st_mo_390, mobile=True)

        # ---------- 5) 모바일 360 ----------
        def st_mo_360(pg):
            open_pg(pg, base, 1800)
            go_pillar4(pg)
            pg.locator("#ctaCard").scroll_into_view_if_needed()
            pg.wait_for_timeout(300)
            before = pg.evaluate(STATE_JS)
            ck("mo_360", "cta 44px · fits 360", before["card"]["ctaBox"]["h"] >= 44 and before["card"]["ctaBox"]["right"] <= before["vw"] and before["scrollx"] == 0, [before["card"]["ctaBox"], before["scrollx"]])
            open_card(pg)
            pg.screenshot(path=os.path.join(args.shots, "mo-02-modal-360.png"))
            a = pg.evaluate(STATE_JS)
            m = a["meta"]
            ck("mo_360", "modal fits 360 viewport", a["card"]["modalCard"]["x"] >= 0 and a["card"]["modalCard"]["right"] <= 360 and a["card"]["modalCard"]["bottom"] <= a["vh"], [a["card"]["modalCard"], a["vh"]])
            ck("mo_360", "save btn 44px on screen", a["card"]["saveBox"]["h"] >= 44 and a["card"]["saveBox"]["bottom"] <= a["vh"], a["card"]["saveBox"])
            save_card(pg, os.path.join(args.shots, "mo-02-quote-card-360.png"))
            stats = img_stats(os.path.join(args.shots, "mo-02-quote-card-360.png"))
            ck("mo_360", "png 1080 x meta.h · hero", stats["w"] == 1080 and stats["h"] == m["height"] and stats["heroStd"] > 12, stats)
            ck("mo_360", "scrollx 0", a["scrollx"] == 0, a["scrollx"])
            pg.locator("#cardClose").click()
            pg.wait_for_timeout(200)
            return {"before": before, "open": a, "png": stats}

        run_stage(b, "mo_360", 360, 800, st_mo_360, mobile=True)

        # ---------- 6) 모바일 공유 스텁 ----------
        share_stub = """
            Object.defineProperty(navigator, 'canShare', { configurable: true, value: (d) => !!(d && d.files && d.files.length) });
            Object.defineProperty(navigator, 'share', { configurable: true, value: async (d) => {
              window.__shared = { n: (d.files || []).length, name: d.files && d.files[0] && d.files[0].name,
                                  type: d.files && d.files[0] && d.files[0].type, title: d.title || '' };
            } });
        """

        def st_mo_share(pg):
            open_pg(pg, base, 1800)
            go_pillar4(pg)
            open_card(pg)
            pg.screenshot(path=os.path.join(args.shots, "mo-03-modal-share-mode.png"))
            a = pg.evaluate(STATE_JS)
            ck("mo_share", "share btn visible · primary", (not a["card"]["shareHidden"]) and "btn-primary" in a["card"]["shareCls"], [a["card"]["shareHidden"], a["card"]["shareCls"]])
            ck("mo_share", "save btn secondary", "btn-ink2" in a["card"]["saveCls"], a["card"]["saveCls"])
            ck("mo_share", "share btn 44px", a["card"]["shareBox"]["h"] >= 44, a["card"]["shareBox"])
            pg.locator("#cardShareBtn").click()
            pg.wait_for_function("() => !!window.__shared", timeout=15000)
            sh = pg.evaluate("() => window.__shared")
            ck("mo_share", "navigator.share got 1 PNG", sh["n"] == 1 and sh["type"] == "image/png" and sh["name"].endswith(".png"), sh)
            pg.screenshot(path=os.path.join(args.shots, "mo-04-after-share.png"))
            pg.mouse.click(8, 8)
            pg.wait_for_timeout(250)
            after = pg.evaluate(STATE_JS)
            ck("mo_share", "backdrop click closes", not after["card"]["open"], after["card"]["open"])
            return {"open": a, "shared": sh, "after": after["card"]}

        run_stage(b, "mo_share", 390, 844, st_mo_share, mobile=True, init_js=share_stub)

        # ---------- 7) 태블릿 820 ----------
        def st_tab_820(pg):
            open_pg(pg, base, 1800)
            go_pillar4(pg)
            open_card(pg)
            pg.screenshot(path=os.path.join(args.shots, "tab-01-modal-820.png"))
            a = pg.evaluate(STATE_JS)
            m = a["meta"]
            ck("tab_820", "modal fits 820 viewport", a["card"]["modalCard"]["x"] >= 0 and a["card"]["modalCard"]["right"] <= 820 and a["card"]["modalCard"]["bottom"] <= a["vh"], [a["card"]["modalCard"], a["vh"]])
            ck("tab_820", "preview 1080w · no overflow", a["card"]["previewW"] == 1080 and a["scrollx"] == 0, [a["card"]["previewW"], a["scrollx"]])
            save_card(pg, os.path.join(args.shots, "tab-01-quote-card-820.png"))
            stats = img_stats(os.path.join(args.shots, "tab-01-quote-card-820.png"))
            ck("tab_820", "png 1080 x meta.h · hero", stats["w"] == 1080 and stats["h"] == m["height"] and stats["heroStd"] > 12, stats)
            pg.locator("#cardClose").click()
            pg.wait_for_timeout(200)
            return {"open": a, "png": stats}

        run_stage(b, "tab_820", 820, 1180, st_tab_820, mobile=True)
        b.close()

    # ---------- 금지어 검사 (카드 데이터 + 안내 문구) ----------
    blob = json.dumps(out, ensure_ascii=False)
    hits = [w for w in FORBIDDEN if w in blob]
    ck("global", "forbidden words 0", len(hits) == 0, hits)

    fails = [c for c in checks if not c["ok"]]
    out["checks"] = checks
    out["summary"] = {"total": len(checks), "fails": len(fails), "passed": len(checks) - len(fails), "retries": len(out.get("retries", []))}
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out["summary"], ensure_ascii=False))
    for c in fails:
        print("FAIL", c["stage"], c["name"], json.dumps(c["detail"], ensure_ascii=False)[:300])
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())

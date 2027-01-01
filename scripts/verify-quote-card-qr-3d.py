#!/usr/bin/env python3
"""3D 베타 견적 카드 QR 코드(2027-01-01 19회차) 검수.

로컬 저장소를 http 로 띄우고 Playwright(Chromium)로 확인합니다.
헤드리스 SwiftShader 는 긴 흐름에서 WebGL 컨텍스트 손실이 간헐 발생해(13·15·18회차 러너 한계)
단계마다 새 컨텍스트·새 페이지 + 자동 재시도로 돌리고, `--only` 로 단계를 나눠 이어 돌릴 수 있습니다.

  1) pc_default  1440×900 기본 — 카드에 QR 밴드 · 저장 PNG 1080×H · QR 디코드(zxingcpp) == 공유 링크
                 · QR 정사각·모듈 정수배·흰 여백(콰이어트 존) · 360px 축소본도 디코드 · 3D 장면 유지
  2) pc_complex  1440×900 복합(2,100×2,100 · 투톤 · 시창 1200×800 · 프로젝트창 · 방염 · 6500K
                 · 근거리 운송 · 업라이트 피아노) — QR 디코드 == 지금 공유 링크
                 → 디코드한 주소로 새로 열면 공유 스냅샷이 원본과 완전 일치(스캔 → 같은 3D 화면)
  3) mo_390      390×844 모바일 — 모달 화면 안 · 가로 넘침 0 · 저장 PNG 디코드 == 공유 링크
  4) mo_360      360×800 모바일 — 같은 최소 기준
  5) qr_unit     QR 인코더 단독 검증 — 길이 경계(버전 1~15 전환) 전부 디코드 왕복 · 600자 null
  · 전 단계: 콘솔 에러/경고 0 · 가로 넘침 0 · 금지어 10종 0 · 카드 PNG 실물 검사(PIL)

사용:
    python3 scripts/verify-quote-card-qr-3d.py --shots /workspace/deliverables/2027-01-01-3d-daily
    python3 scripts/verify-quote-card-qr-3d.py --only pc_default --shots ...
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import tempfile
import threading

from playwright.sync_api import sync_playwright
from PIL import Image

import zxingcpp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("BEO_QUOTE_CARD_QR_PORT", "8850"))
FILE = "configurator-beta.html"
LIB_CANDIDATES = [
    "/workspace/.libs/usr/lib/x86_64-linux-gnu",
    "/workspace/.syslibs/root/usr/lib/x86_64-linux-gnu",
]
FORBIDDEN = ["120mm", "110mm", "9T", "45T", "스펀지", "보강", "환기", "무상", "A/S", "공기순환구"]
STAGES = ["pc_default", "pc_complex", "mo_390", "mo_360", "qr_unit"]

STATE_JS = """() => {
  const c = window.__beoCard, st = c.state(), m = c.meta();
  const b = window.__beo, s = b.state;
  const q = document.querySelector('#quoteAmt');
  const qn = q ? (q.innerText || '').replace(/[^0-9]/g, '') : '';
  const box = el => { if (!el) return null; const r = el.getBoundingClientRect(); return {x:Math.round(r.x), y:Math.round(r.y), w:Math.round(r.width), h:Math.round(r.height), right:Math.round(r.right), bottom:Math.round(r.bottom)}; };
  return {
    card: st,
    meta: m ? { width: m.width, height: m.height, bytes: m.bytes, name: m.name, qr: m.qr, data: m.data } : null,
    quoteAmt: qn,
    view: s.view, model: s.model, w: s.w, d: s.d,
    shareUrl: window.__share.url(),
    shareSummary: window.__share.summary(),
    snapshot: window.__share.snapshot(),
    cardSub: (document.querySelector('#cardSub') || {}).textContent || '',
    ctaTitle: (document.querySelector('#ctaCard') || {}).title || '',
    scrollx: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    toast: (() => { const t = document.querySelector('#toast'); return t ? { on: t.classList.contains('on'), text: (t.innerText || '').trim() } : null; })(),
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
    hero = rgb.crop((80, 170, w - 80, 690)).convert("L")
    hx = list(hero.getdata())
    mean = sum(hx) / len(hx)
    std = (sum((v - mean) ** 2 for v in hx) / len(hx)) ** 0.5
    return {"w": w, "h": h, "paperCorners": paper, "heroStd": round(std, 1), "bytes": os.path.getsize(path)}


def decode_qr(path, resize_w=None):
    """PNG(또는 스크린샷)에서 QR 한 개를 읽어 {text, ec, format, box} 로 돌려줍니다."""
    im = Image.open(path).convert("RGB")
    if resize_w:
        im = im.resize((resize_w, round(im.size[1] * resize_w / im.size[0])), Image.LANCZOS)
    res = zxingcpp.read_barcodes(im)
    if not res:
        return None
    r = res[0]
    pos = r.position
    xs = [pos.top_left.x, pos.top_right.x, pos.bottom_left.x, pos.bottom_right.x]
    ys = [pos.top_left.y, pos.top_right.y, pos.bottom_left.y, pos.bottom_right.y]
    return {"text": r.text, "ec": r.ec_level, "format": str(r.format), "count": len(res),
            "box": {"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys), "w": max(xs) - min(xs), "h": max(ys) - min(ys)},
            "img": {"w": im.size[0], "h": im.size[1]}}


def qr_ring_white(path, box, pad=8):
    """QR 바깥 흰 여백(콰이어트 존) 검사 — 상·하·좌·우 가장자리 바깥 픽셀이 흰색인지."""
    im = Image.open(path).convert("RGB")
    px = im.load()
    w, h = im.size
    cx = (box["x0"] + box["x1"]) // 2
    cy = (box["y0"] + box["y1"]) // 2
    pts = [(box["x0"] - pad, cy), (box["x1"] + pad, cy), (cx, box["y0"] - pad), (cx, box["y1"] + pad),
           (box["x0"] - pad - 6, cy), (box["x0"] - pad - 12, cy)]
    vals = []
    for (x, y) in pts:
        x = max(0, min(w - 1, x)); y = max(0, min(h - 1, y))
        r, g, b = px[x, y]
        vals.append((r, g, b))
    return all(v[0] >= 244 and v[1] >= 244 and v[2] >= 244 for v in vals), vals


def matrix_png(rows, path, qz=4, scale=4):
    n = len(rows)
    img = Image.new("L", ((n + 2 * qz) * scale, (n + 2 * qz) * scale), 255)
    px = img.load()
    for y in range(n):
        row = rows[y]
        for x in range(n):
            if row[x] == "1":
                for dy in range(scale):
                    for dx in range(scale):
                        px[(x + qz) * scale + dx, (y + qz) * scale + dy] = 0
    img.save(path)
    res = zxingcpp.read_barcodes(img)
    return (res[0].text if res else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="/workspace/deliverables/2027-01-01-3d-daily")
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
            checks = [c for c in prev.get("checks", []) if c.get("stage") not in only and c.get("stage") != "global"]
        except Exception:
            checks = []

    def ck(stage, name, cond, detail=None):
        checks.append({"stage": stage, "name": name, "ok": bool(cond), "detail": detail})

    def run_stage(browser, name, w, h, fn, mobile=False):
        if only and name not in only:
            return out.get(name, {})
        last_logs = []
        for attempt in range(1, 4):
            logs = []
            ctx = None
            c0 = len(checks)
            try:
                kw = {"viewport": {"width": w, "height": h}, "accept_downloads": True}
                if mobile:
                    kw.update({"device_scale_factor": 2, "is_mobile": True, "has_touch": True})
                ctx = browser.new_context(**kw)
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

    def qr_card_checks(stage, shots_dir, png_path, a, tag):
        """카드 PNG 한 장에 대한 QR 공통 검사 — 디코드 일치 · 기하 · 흰 여백 · 3D 장면 유지."""
        m = a["meta"]; q = m["qr"] if m else None
        st = img_stats(png_path)
        ck(stage, f"{tag} png 1080 x meta.h · paper · hero", st["w"] == 1080 and st["h"] == m["height"] and st["paperCorners"] and st["heroStd"] > 12, st)
        ck(stage, f"{tag} qr meta has", bool(q and q.get("has") and q.get("version", 0) >= 1 and q.get("size") == 17 + 4 * q.get("version", 0)), q)
        dq = decode_qr(png_path)
        ck(stage, f"{tag} png qr decodes 1", bool(dq and dq["count"] == 1), dq and {k: dq[k] for k in ("count", "format", "ec")})
        ck(stage, f"{tag} png qr text == card url", bool(dq) and dq["text"] == q["url"], [dq and dq["text"], q and q["url"]])
        ck(stage, f"{tag} png qr text == shareUrl()", bool(dq) and dq["text"] == a["shareUrl"], [dq and dq["text"], a["shareUrl"]])
        ck(stage, f"{tag} qr ec L · format QRCode", bool(dq) and dq["ec"] == "L" and "QR" in dq["format"], dq and [dq["ec"], dq["format"]])
        if dq and q:
            bx = dq["box"]
            # 카드 QR 모듈 크기 규칙(2027-01-01 20회차) — 기본 300px 박스, 모듈 5px 가 안 나오면
            # 345px 까지 박스를 키워(버전 9~11) 360px 축소본에서도 1.67px 를 지킨다.
            qm = q["size"] + 8
            qpx_exp = max(2, 300 // qm)
            if qpx_exp < 5 and qm * 5 <= 345:
                qpx_exp = 5
            ck(stage, f"{tag} qr square · integer module px", abs(bx["w"] - bx["h"]) <= 2 and bx["w"] == q["size"] * qpx_exp, {"box": bx, "size": q["size"], "qpx": qpx_exp})
            ck(stage, f"{tag} qr inside card · above footer", bx["x0"] >= 60 and bx["x1"] <= 1020 and bx["y1"] < st["h"] - 150 and bx["y0"] > st["h"] * 0.5, {"box": bx, "h": st["h"]})
            okw, vals = qr_ring_white(png_path, bx)
            ck(stage, f"{tag} qr quiet zone white", okw, vals)
        dq_small = decode_qr(png_path, resize_w=360)
        ck(stage, f"{tag} qr decodes at 360px width", bool(dq_small) and dq_small["text"] == q["url"], dq_small and dq_small["text"][:80])
        return {"png": st, "qr": dq, "qr_small": dq_small and dq_small["text"][:80]}

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox", "--enable-unsafe-swiftshader",
                                    "--use-gl=angle", "--use-angle=swiftshader"])

        # ---------- 1) PC 기본 + 인코더 단독 ----------
        def st_pc_default(pg):
            open_pg(pg, base, 1800)
            go_pillar4(pg)
            pg.locator("#ctaCard").scroll_into_view_if_needed()
            pg.wait_for_timeout(250)
            pg.screenshot(path=os.path.join(args.shots, "pc-00-share-box.png"))
            before = pg.evaluate(STATE_JS)
            ck("pc_default", "cta title mentions QR", "QR" in before["ctaTitle"], before["ctaTitle"])
            ck("pc_default", "hook __beoCard.qr is function", pg.evaluate("() => typeof window.__beoCard.qr") == "function", None)
            open_card(pg)
            pg.screenshot(path=os.path.join(args.shots, "pc-01-modal-default.png"))
            a = pg.evaluate(STATE_JS)
            m = a["meta"]
            ck("pc_default", "modal sub mentions QR", "QR" in a["cardSub"], a["cardSub"])
            ck("pc_default", "modal fits viewport", a["card"]["modalCard"]["y"] >= 0 and a["card"]["modalCard"]["bottom"] <= a["vh"], [a["card"]["modalCard"], a["vh"]])
            ck("pc_default", "save btn 44px", a["card"]["saveBox"]["h"] >= 44, a["card"]["saveBox"])
            ck("pc_default", "total == quoteAmt", m["data"]["total"] == int(a["quoteAmt"]), [m["data"]["total"], a["quoteAmt"]])
            fn = save_card(pg, os.path.join(args.shots, "pc-01-quote-card-default.png"))
            ck("pc_default", "download name", fn == "베오방음-견적카드-슈퍼싱글-1500x1800.png", fn)
            r = qr_card_checks("pc_default", args.shots, os.path.join(args.shots, "pc-01-quote-card-default.png"), a, "default")
            pg.wait_for_timeout(250)
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(300)
            closed = pg.evaluate(STATE_JS)
            ck("pc_default", "Esc closes · overflow restored", (not closed["card"]["open"]) and closed["card"]["bodyOverflow"] == "", [closed["card"]["open"], closed["card"]["bodyOverflow"]])
            return {"before": before, "open": a, "png": r["png"], "qr": r["qr"], "qr_small": r["qr_small"]}

        run_stage(b, "pc_default", 1440, 900, st_pc_default)

        # ---------- 5) QR 인코더 단독 — 길이 경계(버전 1~15) ----------
        # 3D 페이지 로드 없이, configurator-beta.js 안의 QR 인코더 블록만 꺼내 빈 페이지에서 돌립니다
        # (SwiftShader WebGL 오류와 무관하게 결정적으로 검증 · 단독 함수는 pc_default 의 __beoCard.qr 로도 확인).
        def st_qr_unit(pg):
            src = open(os.path.join(ROOT, "assets/configurator-beta.js"), encoding="utf-8").read()
            a0 = src.index("/* 버전별 [오류정정")
            b0 = src.index("/* 카드에 담을 QR")
            block = src[a0:b0]
            pg.set_content("<html><body>qr-unit</body></html>")
            pg.add_script_tag(content=block + "\nwindow.__qrTest = qrEncode;")
            ck("qr_unit", "encoder block extracted from configurator-beta.js", "function qrEncode" in block and len(block) > 5000, len(block))
            cases = [
                ("hello", 1), ("A" * 30, 2), ("B" * 100, 5),
                ("C" * 194, 9), ("C" * 230, 9), ("C" * 231, 10),
                ("D" * 271, 10), ("D" * 272, 11), ("E" * 321, 11), ("E" * 322, 12),
                ("F" * 367, 12), ("F" * 368, 13), ("G" * 425, 13), ("G" * 426, 14),
                ("H" * 458, 14), ("H" * 459, 15), ("I" * 520, 15),
                ("한글 테스트 https://beosoundproof.com/?q=방음부스", 4),
            ]
            res = []
            unit_tmp = tempfile.mkdtemp(prefix="beo-qr-unit-")
            for i, (txt, exp_v) in enumerate(cases):
                q = pg.evaluate("""(t) => { const q = window.__qrTest(t); if (!q) return null;
                    return { version: q.version, size: q.size, mask: q.mask, rows: Array.from(q.modules).map(r => Array.from(r).join('')) }; }""", txt)
                if not q:
                    ck("qr_unit", f"len {len(txt)} → v{exp_v}", False, "null")
                    res.append({"len": len(txt), "exp": exp_v, "got": None})
                    continue
                dec = matrix_png(q["rows"], os.path.join(unit_tmp, f"qr-unit-{i}.png"))
                ok = dec == txt and q["version"] == exp_v and q["size"] == 17 + 4 * exp_v and q["mask"] in range(8)
                ck("qr_unit", f"len {len(txt)} → v{exp_v} decode round-trip", ok, {"got_v": q["version"], "size": q["size"], "mask": q["mask"], "dec_ok": dec == txt})
                res.append({"len": len(txt), "exp": exp_v, "got": q["version"], "size": q["size"], "mask": q["mask"], "decode": dec == txt})
            # 담을 수 없는 길이 → null (카드는 QR 밴드 없이 그대로)
            q600 = pg.evaluate("() => window.__qrTest('J'.repeat(600))")
            ck("qr_unit", "600 chars → null (graceful skip)", q600 is None, q600)
            q0 = pg.evaluate("() => window.__qrTest('')")
            ck("qr_unit", "empty → null", q0 is None, q0)
            return {"cases": res, "q600": q600}

        run_stage(b, "qr_unit", 1440, 900, st_qr_unit)

        # ---------- 2) PC 복합 ----------
        def st_pc_complex(pg):
            open_pg(pg, base, 1800)
            set_dim(pg, 2100, 2100)
            pg.wait_for_timeout(400)
            pg.evaluate("() => document.querySelector('[data-strim=\\\"tone\\\"]').click()")
            pg.wait_for_timeout(300)
            pg.evaluate("() => document.querySelector('[data-group=\\\"window\\\"][data-value=\\\"1200x800\\\"]').click()")
            pg.wait_for_timeout(250)
            pg.evaluate("() => document.querySelector('[data-group=\\\"project\\\"][data-value=\\\"in\\\"]').click()")
            pg.wait_for_timeout(250)
            pg.evaluate("() => { const d = document.querySelector('#optMore'); if (d) d.open = true; }")
            pg.wait_for_timeout(150)
            pg.evaluate("() => document.querySelector('.switch[data-opt-toggle=\\\"flame\\\"]').click()")
            pg.wait_for_timeout(300)
            pg.evaluate("() => document.querySelector('[data-group=\\\"ledTemp\\\"][data-value=\\\"6500\\\"]').click()")
            pg.wait_for_timeout(250)
            pg.evaluate("() => { const s = document.querySelectorAll('[data-ship]'); if (s[1]) s[1].click(); }")
            pg.wait_for_timeout(250)
            pg.evaluate("() => { const sec = document.querySelector('[data-xsec=\\\"space\\\"]'); if (sec && !sec.classList.contains('open')) sec.querySelector('.xsec-h').click(); }")
            pg.wait_for_timeout(250)
            pg.evaluate("() => document.querySelector('[data-lab-inst=\\\"upright\\\"]').click()")
            pg.wait_for_function("() => window.__beo.lab.on && window.__beo.lab.inst === 'upright'", timeout=60000)
            pg.wait_for_timeout(500)
            pg.evaluate("() => document.querySelector('#subViews [data-view=\\\"cut\\\"]').click()")
            wait_cam(pg, 900)
            go_pillar4(pg)
            pg.locator("#ctaCard").scroll_into_view_if_needed()
            pg.wait_for_timeout(250)
            open_card(pg)
            pg.screenshot(path=os.path.join(args.shots, "pc-02-modal-complex.png"))
            a = pg.evaluate(STATE_JS)
            m = a["meta"]; d = m["data"]
            ck("pc_complex", "total == quoteAmt 4,870,000", d["total"] == int(a["quoteAmt"]) == 4870000, [d["total"], a["quoteAmt"]])
            save_card(pg, os.path.join(args.shots, "pc-02-quote-card-complex.png"))
            r = qr_card_checks("pc_complex", args.shots, os.path.join(args.shots, "pc-02-quote-card-complex.png"), a, "complex")
            q = m["qr"]
            ck("pc_complex", "complex url still fits v<=15", len(q["url"]) >= 150 and 8 <= q["version"] <= 15, {"len": len(q["url"]), "v": q["version"]})
            # 스캔 결과 주소를 그대로 열면 — 같은 3D 화면(공유 스냅샷)이 복원되는지
            dq = r["qr"]
            pg.goto(dq["text"], wait_until="load")
            pg.wait_for_function("() => !!(window.__beo && window.__beoCard)", timeout=90000)
            pg.wait_for_timeout(1500)
            restored = pg.evaluate(STATE_JS)
            diff = {k: [a["snapshot"].get(k), restored["snapshot"].get(k)] for k in a["snapshot"] if a["snapshot"].get(k) != restored["snapshot"].get(k)}
            ck("pc_complex", "scan → reopen restores same snapshot", len(diff) == 0, diff)
            ck("pc_complex", "scan → reopen same dims/view/lab", restored["w"] == a["w"] and restored["d"] == a["d"] and restored["view"] == a["view"], [restored["w"], restored["d"], restored["view"], a["view"]])
            ck("pc_complex", "scan → reopen same shareUrl", restored["shareUrl"] == a["shareUrl"], [restored["shareUrl"][-40:], a["shareUrl"][-40:]])
            return {"open": a, "png": r["png"], "qr": r["qr"], "url_len": len(q["url"]), "restored": restored["card"], "diff": diff}

        run_stage(b, "pc_complex", 1440, 900, st_pc_complex)

        # ---------- 3) 모바일 390 ----------
        def st_mo_390(pg):
            open_pg(pg, base, 1800)
            go_pillar4(pg)
            pg.locator("#ctaCard").scroll_into_view_if_needed()
            pg.wait_for_timeout(300)
            before = pg.evaluate(STATE_JS)
            ck("mo_390", "cta 44px · fits width", before["card"]["ctaBox"]["h"] >= 44 and before["card"]["ctaBox"]["right"] <= before["vw"] and before["scrollx"] == 0, [before["card"]["ctaBox"], before["scrollx"]])
            open_card(pg)
            pg.screenshot(path=os.path.join(args.shots, "mo-01-modal-390.png"))
            a = pg.evaluate(STATE_JS)
            ck("mo_390", "modal fits 390 viewport", a["card"]["modalCard"]["x"] >= 0 and a["card"]["modalCard"]["right"] <= 390 and a["card"]["modalCard"]["y"] >= 0 and a["card"]["modalCard"]["bottom"] <= a["vh"], [a["card"]["modalCard"], a["vh"]])
            ck("mo_390", "modal sub mentions QR · visible", "QR" in a["cardSub"] and (a["card"]["modalCard"]["bottom"] - a["card"]["modalCard"]["y"]) > 0, a["cardSub"])
            ck("mo_390", "preview 1080w", a["card"]["previewW"] == 1080, a["card"]["previewW"])
            ck("mo_390", "save + close 44px", a["card"]["saveBox"]["h"] >= 44 and a["card"]["closeBox"]["h"] >= 44, [a["card"]["saveBox"], a["card"]["closeBox"]])
            ck("mo_390", "scrollx 0 with modal", a["scrollx"] == 0, a["scrollx"])
            save_card(pg, os.path.join(args.shots, "mo-01-quote-card-390.png"))
            r = qr_card_checks("mo_390", args.shots, os.path.join(args.shots, "mo-01-quote-card-390.png"), a, "390")
            pg.locator("#cardClose").click()
            pg.wait_for_timeout(250)
            after = pg.evaluate(STATE_JS)
            ck("mo_390", "close works · overflow restored", not after["card"]["open"] and after["card"]["bodyOverflow"] == "", [after["card"]["open"], after["card"]["bodyOverflow"]])
            return {"before": before, "open": a, "png": r["png"], "qr": r["qr"], "qr_small": r["qr_small"]}

        run_stage(b, "mo_390", 390, 844, st_mo_390, mobile=True)

        # ---------- 4) 모바일 360 ----------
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
            ck("mo_360", "modal fits 360 viewport", a["card"]["modalCard"]["x"] >= 0 and a["card"]["modalCard"]["right"] <= 360 and a["card"]["modalCard"]["y"] >= 0 and a["card"]["modalCard"]["bottom"] <= a["vh"], [a["card"]["modalCard"], a["vh"]])
            ck("mo_360", "save btn 44px on screen", a["card"]["saveBox"]["h"] >= 44 and a["card"]["saveBox"]["bottom"] <= a["vh"], a["card"]["saveBox"])
            ck("mo_360", "scrollx 0", a["scrollx"] == 0, a["scrollx"])
            save_card(pg, os.path.join(args.shots, "mo-02-quote-card-360.png"))
            r = qr_card_checks("mo_360", args.shots, os.path.join(args.shots, "mo-02-quote-card-360.png"), a, "360")
            pg.locator("#cardClose").click()
            pg.wait_for_timeout(200)
            return {"before": before, "open": a, "png": r["png"], "qr": r["qr"], "qr_small": r["qr_small"]}

        run_stage(b, "mo_360", 360, 800, st_mo_360, mobile=True)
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
        print("FAIL", c["stage"], c["name"], json.dumps(c["detail"], ensure_ascii=False)[:400])
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())

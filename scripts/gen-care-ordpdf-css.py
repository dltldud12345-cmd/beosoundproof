#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""care-admin.html 의 인쇄(@media print) 규칙을 'PDF 캔버스 캡처용' 화면 규칙으로 변환한다 — 2026-12-29.

왜 필요한가:
  · PDF 저장·공유는 html2canvas 로 .pk-page 를 캔버스에 굽는다. html2canvas 는 화면(screen) 미디어로
    문서를 복제해 그리므로 @media print 규칙이 적용되지 않는다. 그대로 찍으면 모바일 화면용 1열
    조판이 찍혀 A4 3장과 다른 결과가 나온다.
  · 그래서 인쇄 규칙(html.ord-print …)을 그대로 복제해 `html.ordpdf …` 범위로 옮긴다. 캡처하는
    동안에만 <html class="ordpdf"> 를 붙이므로 평소 화면에는 영향이 없다.
  · 인쇄 규칙을 고치면 이 파일을 다시 생성한다(검증 스크립트가 두 규칙의 동기 여부를 확인한다).

사용:
    python3 scripts/gen-care-ordpdf-css.py            # assets/care/ord-pdf.css 생성
    python3 scripts/gen-care-ordpdf-css.py --check    # 생성 결과가 현재 파일과 다르면 exit 1
"""
from __future__ import annotations

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HTML = os.path.join(ROOT, "care-admin.html")
OUT = os.path.join(ROOT, "assets", "care", "ord-pdf.css")

HEAD = """/* care-admin.html 인쇄(@media print) 규칙의 PDF 캡처용 복제 — 자동 생성 파일.
   원본: care-admin.html <style> 안의 @media print 두 블록 (html.ord-print …)
   생성: python3 scripts/gen-care-ordpdf-css.py   (직접 고치지 말 것 · scripts/verify-care-admin-pdf-share-20261229.py 가 동기 확인)
   html2canvas 는 screen 미디어로 문서를 복제하므로, 캡처하는 동안 <html class="ordpdf"> 로 같은 조판을 만든다. */

"""


def _strip_comments(text: str) -> str:
    """인쇄 규칙 앞에 붙은 /* … */ 주석이 선택자에 섞여 변환(html.ord-print → .ordpdf)을 막지 않게 걷어낸다."""
    return re.sub(r"/\*.*?\*/", " ", text, flags=re.S)


def _blocks(src: str, at: str) -> list[str]:
    """src 안의 `at{…}` 블록 본문들을 중괄호 짝으로 잘라 돌려준다."""
    out = []
    for m in re.finditer(re.escape(at) + r"\s*\{", src):
        i = m.end()
        depth = 1
        while i < len(src) and depth:
            if src[i] == "{":
                depth += 1
            elif src[i] == "}":
                depth -= 1
            i += 1
        out.append(src[m.end():i - 1])
    return out


def _rules(body: str) -> list[tuple[str, str]]:
    """블록 본문을 (선택자, 선언부) 로 나눈다. @page 같은 at-rule 은 버린다."""
    rules = []
    i, n = 0, len(body)
    while i < n:
        j = body.find("{", i)
        if j < 0:
            break
        sel = _strip_comments(body[i:j]).strip()
        if sel.startswith("@"):
            # at-rule(@page 등) — 본문을 건너뛴다
            depth, k = 1, j + 1
            while k < n and depth:
                if body[k] == "{":
                    depth += 1
                elif body[k] == "}":
                    depth -= 1
                k += 1
            i = k
            continue
        depth, k = 1, j + 1
        while k < n and depth:
            if body[k] == "{":
                depth += 1
            elif body[k] == "}":
                depth -= 1
            k += 1
        decl = _strip_comments(body[j + 1:k - 1]).strip()
        i = k
        if not sel:
            continue
        rules.append((" ".join(sel.split()), " ".join(decl.split())))
    return rules


# 인쇄에서 '문서 전체 구조'를 바꾸는 규칙은 화면 캡처에서 다르게 다뤄야 한다.
#   · html/body/veil 을 static 으로 눕히는 규칙은 화면을 깨뜨리므로, 같은 뜻을 캡처용으로 새로 쓴다(BASE).
#   · ordbar·ordload·body>* 숨김은 캡처에 필요 없다(캡처 대상은 .pk-page 뿐).
STRUCT_SKIP = re.compile(
    r"^(?:"
    r"\.ordpdf(?:,\s*\.ordpdf body)?$"          # html.ord-print, html.ord-print body
    r"|\.ordpdf body\b"                          # body > *:not(#ordveil)
    r"|\.ordpdf #ordveil\b"                      # veil static / ordbar / ordscroll
    r"|\.ordpdf \.ordload\b"
    r")"
)

BASE = """
/* ---- 캡처용 구조 (인쇄의 '문서를 인쇄 조판으로 눕히기'를 화면에서 흉내낸다) ----
   190mm = A4 가로 210mm − 좌우 여백 10mm · 276.6mm = A4 세로 297mm − 위아래 여백 10mm 근사(인쇄 규칙과 같은 값). */
html.ordpdf,html.ordpdf body{overflow:visible !important;width:auto !important;height:auto !important;max-height:none !important;background:#fff !important}
html.ordpdf #ordveil{position:static !important;inset:auto !important;display:block !important;width:auto !important;height:auto !important;max-height:none !important;overflow:visible !important;background:#fff !important;z-index:auto !important;-webkit-backdrop-filter:none !important;backdrop-filter:none !important}
html.ordpdf #ordveil .ordscroll{display:block !important;overflow:visible !important;height:auto !important;min-height:0 !important;padding:0 !important}
html.ordpdf #ordveil .ordsheet{display:block !important;width:718.11px !important;max-width:none !important;margin:0 !important;background:#fff !important}
html.ordpdf #ordveil .ordbar{display:none !important}
/* 캡처 대상 폭 — 인쇄는 @page margin 10mm 로 190mm 를 조판한다. 화면에서도 같은 폭을 준다. */
html.ordpdf .pk-page{width:718.11px !important}
/* 머리말 — baseline 정렬이면 html2canvas 가 작은 글꼴(메타)을 조금 아래로 그려 밑줄과 겹친다. 위 정렬 + 여유 */
html.ordpdf .pk-park .pk-phead{align-items:flex-start !important;padding-bottom:9px !important}
/* 발주표 머리 — 큰 제목(30px) 바로 아래 밑줄이면 html2canvas 가 제목을 조금 아래로 그려 선과 겹친다.
   (제목·메타가 190mm 폭을 넘어 오른쪽이 잘리는 인쇄 쪽 문제는 건드리지 않고, 캡처에서만 줄바꿈을 허용한다) */
html.ordpdf .pk-page .pk-top{padding-bottom:16px !important;flex-wrap:wrap !important;gap:6px !important}
html.ordpdf .pk-page .pk-top > div{min-width:0 !important}
html.ordpdf .pk-page .pk-top .pk-title{white-space:normal !important}
html.ordpdf .pk-page .pk-top .pk-meta{white-space:normal !important}
/* 장 사이 여백 — 캡처 크롭이 상자 아래로 조금 넉넉할 때 다음 장이 섞이지 않게 */
html.ordpdf .ordsheet .pk-page + .pk-page{margin-top:320px !important}
/* 도면 범례 견본 — html2canvas 는 repeating-linear-gradient 를 그리지 못해 빈 칸이 된다. 단색으로 대신한다. */
html.ordpdf .pk-lg-wall{background:#C3C9CE !important}
html.ordpdf .pk-lg-slat{background:#0F6B4E !important}
html.ordpdf .pk-lg-win{background:#2E6FA3 !important}
"""


PX_PER_MM = 96.0 / 25.4
PX_PER_PT = 96.0 / 72.0


def to_px(decl: str) -> str:
    """mm·pt 길이를 px 로 바꾼다.

    html2canvas 1.4.1 은 글자 크기에 mm/pt 단위를 쓰지 못해(숫자만 'px' 로 읽어 2.8px 처럼 작게 그린다)
    인쇄 규칙의 mm/pt 를 그대로 복제하면 글자가 뭉개진다. 브라우저에서 mm 는 96dpi 기준 px 로
    환산되므로, px 로 바꿔 써도 화면 조판은 같고 캔버스에서도 같은 크기로 그려진다.
    """
    def mm(m):
        return ("%.3f" % (float(m.group(1)) * PX_PER_MM)).rstrip("0").rstrip(".") + "px"
    def pt(m):
        return ("%.3f" % (float(m.group(1)) * PX_PER_PT)).rstrip("0").rstrip(".") + "px"
    decl = re.sub(r"(?<![\w.-])(\d*\.?\d+)mm\b", mm, decl)
    decl = re.sub(r"(?<![\w.-])(\d*\.?\d+)pt\b", pt, decl)
    return decl


def build(src: str) -> str:
    body_all = []
    for blk in _blocks(src, "@media print"):
        body_all.extend(_rules(blk))
    seen = set()
    out = []
    for sel, decl in body_all:
        parts = []
        keep = True
        for one in sel.split(","):
            one = one.strip()
            new = re.sub(r"^html\.ord-print\b", ".ordpdf", one)
            if STRUCT_SKIP.match(new):
                keep = False
                break
            parts.append(new)
        if not keep:
            continue
        ns = ", ".join(parts)
        key = (ns, decl)
        if key in seen:
            continue
        seen.add(key)
        out.append(ns + "{" + to_px(decl) + "}")
    return HEAD + BASE + "\n@media screen{\n" + "\n".join(out) + "\n}\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    src = open(HTML, encoding="utf-8").read()
    css = build(src)
    if args.check:
        cur = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
        if cur != css:
            print("FAIL  assets/care/ord-pdf.css 가 care-admin.html 인쇄 규칙과 다릅니다 — 재생성 필요")
            return 1
        print("PASS  assets/care/ord-pdf.css 동기 (규칙 %d개)" % css.count("{"))
        return 0
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(css)
    print("wrote %s (%d bytes, 규칙 %d개)" % (OUT, len(css), css.count("{")))
    return 0


if __name__ == "__main__":
    sys.exit(main())

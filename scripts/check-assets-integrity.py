#!/usr/bin/env python3
"""에셋 무결성 전수 검사 — 0바이트 파일 · 깨진 이미지 참조 · 누락된 내부 링크.

배경
----
`index.html` 시공사례 카드의 srcset 후보 `assets/case-incheon-move-booth-700.webp` 가
0바이트로 커밋돼(D·해상도에 따라) 카드 사진이 깨져 보였다. 파일 단위 점검 없이
이미지 파생본을 대량 생성한 결과였으므로, 같은 사고가 다시 묻지 않도록
저장소 전체를 한 번에 확인하는 검사를 둔다.

검사 항목
---------
1. 0바이트 파일 — `.nojekyll`(Jekyll 마커)만 허용
2. HTML 의 `src` · `href` · `srcset` · `imagesrcset` · `data-src` · `data-srcset` ·
   CSS `url(...)` 가 가리키는 로컬 파일 존재 여부 (쿼리·앵커 제거, 템플릿 식 무시)
3. `assets/` 아래 래스터 이미지(webp·jpg·jpeg·png·gif) 전부 실제 디코드 가능 여부
4. HTML 안의 이미지 `src` 중 `assets/` 문자열이 빈 파일인지 (0바이트 재확인)
5. 한 HTML 문서 안에서 같은 자산(.js·.css)을 가리키는 `?v=` 캐시버스팅 토큰이 서로 다른지
   — `<link href>`·`<script src>` 태그뿐 아니라 JS 문자열 상수(예: `ORD_PDF_CSS`)의 참조까지 같은 규칙으로 본다.
   (2026-12-30 `care-admin.html`: `<link>` 는 `?v=20261230a`, JS 상수 `ORD_PDF_CSS` 는 `?v=20261229b` 로
    남아 PDF 캔버스 캡처가 옛 인쇄 CSS 를 쓰던 스테일 — #479→#491 에서 수정. 재발 방지 가드)

사용
----
    python3 scripts/check-assets-integrity.py            # 저장소 루트 자동
    python3 scripts/check-assets-integrity.py --root .

종료 코드: 0 = 통과, 1 = 문제 발견
"""
import argparse
import glob
import os
import re
import sys
from urllib.parse import unquote

from PIL import Image

ALLOW_ZERO = {".nojekyll"}
IMG_EXT = {".webp", ".jpg", ".jpeg", ".png", ".gif"}
SKIP_DIRS = {".git", "node_modules", "__pycache__"}

# 속성 값만 뽑는다 (src= / href= / poster= / data-src= / data-srcset= / srcset= / imagesrcset=)
ATTR_RE = re.compile(r"""(?<![\w-])(src|href|poster|data-src|data-srcset|srcset|imagesrcset)\s*=\s*["']([^"']+)["']""", re.I)
URL_RE = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)\s"']+))\s*\)""", re.I)
SKIP_PREFIX = ("http://", "https://", "//", "mailto:", "tel:", "javascript:", "data:", "blob:", "#", "sms:")
BAD_VALUE = re.compile(r"[${}\s→·]")
# `assets/….(js|css)?v=토큰` — 태그·JS 문자열 상수 모두에서 찾는다 (문서 전체 텍스트를 훑는다)
CACHE_REF_RE = re.compile(r"assets/[A-Za-z0-9_./-]+\.(?:js|css)(\?v=[0-9A-Za-z._-]+)")


def walk_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            yield os.path.relpath(os.path.join(dirpath, fn), root)


def check_zero_byte(root, problems):
    allowed, bad = [], []
    for rel in walk_files(root):
        full = os.path.join(root, rel)
        try:
            size = os.path.getsize(full)
        except OSError:
            continue
        if size == 0:
            if os.path.basename(rel) in ALLOW_ZERO:
                allowed.append(rel)
            else:
                bad.append(rel)
    for rel in bad:
        problems.append(f"0바이트 파일: {rel}")
    return allowed, bad


def local_targets(val, is_srcset):
    if is_srcset:
        parts = [p.strip() for p in val.split(",") if p.strip()]
        urls = [p.split()[0] for p in parts]
    else:
        urls = [val.strip()]
    out = []
    for u in urls:
        u = u.strip()
        if not u or u.lower().startswith(SKIP_PREFIX) or BAD_VALUE.search(u):
            continue
        path = unquote(u.split("#")[0].split("?")[0])
        if not path or path.endswith("/"):
            continue
        out.append(path.lstrip("./") if path.startswith("./") else path.lstrip("/"))
    return out


def check_html_refs(root, problems):
    checked = 0
    missing = []
    htmls = sorted(glob.glob(os.path.join(root, "*.html")))
    script_re = re.compile(r"<script\b[^>]*>.*?</script>", re.I | re.S)
    for full in htmls:
        rel = os.path.basename(full)
        with open(full, encoding="utf-8", errors="ignore") as f:
            text = f.read()
        for m in ATTR_RE.finditer(text):
            attr, val = m.group(1).lower(), m.group(2)
            for target in local_targets(val, "srcset" in attr):
                checked += 1
                if not os.path.exists(os.path.join(root, target)):
                    missing.append((rel, attr, target))
        # CSS url() 는 <style> 블록에서만 본다 (JS 템플릿의 url() 은 런타임 값이라 제외)
        css_text = script_re.sub("", text)
        for m in URL_RE.finditer(css_text):
            for target in local_targets(m.group(1) or m.group(2) or m.group(3) or "", False):
                checked += 1
                if not os.path.exists(os.path.join(root, target)):
                    missing.append((rel, "url()", target))
    # 공용 CSS 파일의 url() 도 확인 (vendor 제외)
    for full in sorted(glob.glob(os.path.join(root, "assets", "*.css"))):
        rel = os.path.basename(full)
        with open(full, encoding="utf-8", errors="ignore") as f:
            css = f.read()
        for m in URL_RE.finditer(css):
            for target in local_targets(m.group(1) or m.group(2) or m.group(3) or "", False):
                checked += 1
                if not os.path.exists(os.path.join(root, target)):
                    missing.append((rel, "url()", target))
    for rel, attr, target in missing:
        problems.append(f"누락 참조: {rel} [{attr}] {target}")
    return len(htmls), checked, missing


def check_images(root, problems):
    total = 0
    bad = []
    for rel in walk_files(root):
        if not rel.startswith("assets" + os.sep):
            continue
        ext = os.path.splitext(rel)[1].lower()
        if ext in (".svg",):
            continue
        if ext not in IMG_EXT:
            continue
        full = os.path.join(root, rel)
        total += 1
        try:
            with Image.open(full) as im:
                w, h = im.size
                im.verify()
            if w <= 0 or h <= 0:
                bad.append((rel, "크기 0"))
        except Exception as e:  # noqa: BLE001
            bad.append((rel, str(e)[:80]))
    for rel, why in bad:
        problems.append(f"이미지 디코드 실패: {rel} ({why})")
    return total, bad


def check_cache_versions(root, problems):
    """한 HTML 문서 안에서 같은 자산의 `?v=` 토큰이 두 가지 이상이면 문제로 기록한다.

    캐시버스팅 토큰은 자산이 바뀔 때 올린다. 태그는 올렸는데 JS 상수(예: 복제 CSS 를 만드는
    ORD_PDF_CSS)가 옛 토큰으로 남으면, 그 경로만 브라우저 캐시의 옛 자산을 쓴다.
    문서 안에서는 자산당 토큰이 하나여야 한다.
    """
    htmls = sorted(glob.glob(os.path.join(root, "*.html")))
    checked = 0
    bad = []
    for full in htmls:
        rel = os.path.basename(full)
        with open(full, encoding="utf-8", errors="ignore") as f:
            text = f.read()
        seen = {}
        for m in CACHE_REF_RE.finditer(text):
            checked += 1
            asset = m.group(0).split("?", 1)[0]
            token = m.group(1)
            line = text.count("\n", 0, m.start()) + 1
            seen.setdefault(asset, {}).setdefault(token, []).append(line)
        for asset, toks in seen.items():
            if len(toks) > 1:
                desc = " · ".join(f"{t}({','.join('L%d' % ln for ln in sorted(set(lines))) })" for t, lines in sorted(toks.items()))
                bad.append((rel, asset, desc))
    for rel, asset, desc in bad:
        problems.append(f"캐시버스팅 ?v= 불일치: {rel} — {asset}: {desc}")
    return checked, bad


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)
    problems = []

    allowed_zero, zero_bad = check_zero_byte(root, problems)
    n_html, n_refs, missing = check_html_refs(root, problems)
    n_img, img_bad = check_images(root, problems)
    n_cache, cache_bad = check_cache_versions(root, problems)

    print(f"0바이트 파일: {len(zero_bad)}건 (허용: {', '.join(allowed_zero) or '없음'})")
    print(f"HTML {n_html}개 · 로컬 참조 {n_refs}건 · 누락 {len(missing)}건")
    print(f"이미지 {n_img}개 디코드 실패 {len(img_bad)}건")
    print(f"캐시버스팅 ?v= 참조 {n_cache}건 · 문서 내 토큰 불일치 {len(cache_bad)}건")

    if problems:
        print("\n문제 발견:")
        for p in problems[:100]:
            print(f"  - {p}")
        print(f"\nRESULT: FAIL — 문제 {len(problems)}건")
        return 1
    print("\nRESULT: PASS — 0바이트 0건 · 깨진/누락 참조 0건 · 이미지 디코드 실패 0건 · 캐시버스팅 ?v= 불일치 0건")
    return 0


if __name__ == "__main__":
    sys.exit(main())

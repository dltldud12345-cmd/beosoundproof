#!/usr/bin/env python3
"""공개 HTML의 JSON-LD 구조화 데이터 검사 — Search Console 경고 재발 방지.

배경
----
2026-12-10 Google Search Console이 beosoundproof.com에
'판매자 목록'·'제품 스니펫' 구조화된 데이터 문제(각 4건)를 알렸고,
심각 문제는 모두 `offers` 경로의 price/priceSpecification 누락이었다.
원인은 가격을 뺀 Product/Offer 마크업이었다(`1f7a78c`).
홈페이지는 금액을 노출하지 않는 것이 확정 원칙이므로 price를 채울 수 없고,
대신 Product·Offer 계열 마크업 자체를 두지 않는 것이 표준 해법이다
(홈 `a1be159`, 견적 `d9f37c6`에서 반영).

이 스크립트는 그 상태가 다시 깨지지 않게 저장소 전체를 검사한다.
기존 `scripts/check-geo-jsonld.py`는 4개 파일의 가격 키만 보아
이번 Product/Offer 문제를 통과시켰다.

검사 항목
---------
1. `<script type="application/ld+json">` 블록이 json.loads로 파싱되는지
2. @context가 schema.org인지, 노드마다 @type이 있는지
3. Product·Offer·AggregateOffer·OfferCatalog 타입, 그리고
   offers·price·priceCurrency·priceSpecification·lowPrice·highPrice·
   hasOfferCatalog 키가 없는지 (Search Console 경고 계열)
4. 원화 금액(예: 3,600,000원)이 없는지 — 공개 무금액 원칙
5. 금지어와 개인번호가 없는지

사용
----
    python3 scripts/check-seo-jsonld.py              # 저장소의 모든 *.html
    python3 scripts/check-seo-jsonld.py index.html quote.html

종료 코드: 0 = 통과, 1 = 문제 발견
"""

import glob
import json
import os
import re
import sys

# 저장소 루트(이 파일 기준 ../)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCRIPT_RE = re.compile(
    r'<script\b[^>]*type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.S | re.I,
)

# Search Console 경고를 만드는 Product/Offer 계열 — 있으면 실패
FORBIDDEN_TYPES = {
    "Product", "ProductGroup", "Offer", "AggregateOffer", "OfferCatalog",
}
FORBIDDEN_KEYS = {
    "offers",
    "price",
    "priceCurrency",
    "priceSpecification",
    "lowPrice",
    "highPrice",
    "hasOfferCatalog",
    # 2026-12-10 GSC 비심각(권장) 경고 계열 — 다시 들어오면 잡는다 (2026-12-19)
    "aggregateRating",
    "review",
    "shippingDetails",
    "hasMerchantReturnPolicy",
    "priceValidUntil",
    "itemCondition",
    "availability",
    "hasShippingService",
}

# 공개 페이지에 쓰지 않는 금지어(개인번호 포함)
BANNED_WORDS = [
    "A/S", "환기", "무상", "120mm", "110mm", "9T", "45T", "스펀지", "보강",
    "-".join(("010", "5706", "5906")), "11년",
]

WON_RE = re.compile(r"\d[\d,]{2,}\s*원")


def walk(node, path="$"):
    """JSON 트리를 돌며 (경로, 키/값)을 하나씩 넘긴다."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield path, k, v
            yield from walk(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, f"{path}[{i}]")


def check_block(label, raw, problems):
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        problems.append(f"{label}: JSON 파싱 오류 — {e}")
        return

    text = json.dumps(data, ensure_ascii=False)

    if "schema.org" not in json.dumps(data.get("@context", ""), ensure_ascii=False):
        problems.append(f"{label}: @context가 schema.org가 아님")

    nodes = data.get("@graph", [data])
    if not isinstance(nodes, list):
        problems.append(f"{label}: @graph가 배열이 아님")
        return

    for i, node in enumerate(nodes):
        if not isinstance(node, dict) or "@type" not in node:
            problems.append(f"{label}: @graph[{i}]에 @type 없음")

    for path, key, value in walk(data):
        if key == "@type":
            types = value if isinstance(value, list) else [value]
            for t in types:
                if t in FORBIDDEN_TYPES:
                    problems.append(f"{label}: 금지 타입 {t} ({path})")
        if key in FORBIDDEN_KEYS:
            problems.append(f"{label}: 금지 키 {key} ({path})")

    for m in WON_RE.finditer(text):
        problems.append(f"{label}: 금액 노출 '{m.group(0)}'")

    for w in BANNED_WORDS:
        if w in text:
            problems.append(f"{label}: 금지어 '{w}'")


def main(argv):
    if argv:
        files = argv
        missing = [f for f in files if not os.path.isfile(os.path.join(ROOT, f))]
        if missing:
            print(f"파일 없음: {', '.join(missing)}")
            return 1
    else:
        files = sorted(
            os.path.relpath(p, ROOT)
            for p in glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True)
            if "/.git/" not in p.replace(os.sep, "/")
        )

    problems = []
    total_blocks = 0
    checked = []

    for rel in files:
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            src = f.read()
        blocks = SCRIPT_RE.findall(src)
        if not blocks:
            continue
        checked.append((rel, len(blocks)))
        for i, raw in enumerate(blocks):
            total_blocks += 1
            check_block(f"{rel} block{i}", raw, problems)

    for rel, n in checked:
        print(f"{rel}: JSON-LD {n}블록")
    print(f"검사한 HTML {len(checked)}개 · JSON-LD 블록 {total_blocks}개")

    if problems:
        print("\n문제 발견:")
        for p in problems:
            print(f"  - {p}")
        print("RESULT: FAIL")
        return 1

    print("RESULT: PASS — Product/Offer·가격 키·금액·금지어 0건")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""예전 GEO JSON-LD 검사 — 이제 `check-seo-jsonld.py`로 넘긴다.

이 파일은 2026-12-04 `1f7a78c`에서 4개 파일의 가격 키만 확인하려고 만들어졌다.
그 검사로는 가격 없는 Product/Offer(2026-12-10 Search Console 경고 원인)를
잡지 못했으므로, 실제 검사는 저장소 전 페이지를 보는
`scripts/check-seo-jsonld.py`가 맡는다. 이 파일은 옛 명령을 그대로 써도
같은 결과가 나오도록 넘겨주기만 한다.
"""

import os
import subprocess
import sys

TARGET = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check-seo-jsonld.py")

if __name__ == "__main__":
    print("[안내] scripts/check-geo-jsonld.py → check-seo-jsonld.py 로 검사합니다.")
    sys.exit(subprocess.call([sys.executable, TARGET, *sys.argv[1:]]))

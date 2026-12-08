#!/usr/bin/env python3
"""10cm 분할 단가 전수 검증 실행기 — assets/ps-pricing.js + scripts/check-ps-pricing.js

이 저장소에는 node 가 없어 Chromium(Playwright)에서 그대로 돌린다.

    LD_LIBRARY_PATH=/workspace/sysroot/usr/lib/x86_64-linux-gnu \
      python3 scripts/check-ps-pricing.py [--json 결과파일]
"""
import json
import os
import pathlib
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    args = sys.argv[1:]
    json_out = None
    if '--json' in args:
        json_out = args[args.index('--json') + 1]
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.goto('about:blank')
        pg.add_script_tag(path=str(ROOT / 'assets' / 'ps-pricing.js'))
        pg.add_script_tag(path=str(ROOT / 'scripts' / 'check-ps-pricing.js'))
        res = pg.evaluate('window.__psCheck')
        b.close()
    print('\n'.join(res['lines']))
    if json_out:
        pathlib.Path(json_out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    sys.exit(1 if res['fail'] else 0)


if __name__ == '__main__':
    main()

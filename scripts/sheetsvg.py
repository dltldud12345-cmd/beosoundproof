#!/usr/bin/env python3
"""시트 SVG 를 단독 HTML 로 뽑아 PNG 저장 — 페이지 레이아웃과 무관하게 도면만 본다."""
import os, sys, tempfile
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'blueprint.html')

def main():
    q, outdir, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
    sheets = sys.argv[4].split(',') if len(sys.argv) > 4 else ['plan', 'flr', 'ele', 'tbl', 'bom', 'fld']
    os.makedirs(outdir, exist_ok=True)
    html = open(SRC, encoding='utf-8').read().replace('gateStart();', 'unlock();')
    t = tempfile.mkdtemp(prefix='bpsvg')
    p = os.path.join(t, 'bp.html')
    open(p, 'w', encoding='utf-8').write(html)
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(viewport={'width': 1200, 'height': 900})
        pg = ctx.new_page()
        pg.goto('file://' + p + '?' + q)
        pg.wait_for_timeout(1200)
        for sh in sheets:
            svg = pg.evaluate("(id)=>{const w=document.querySelector('.sheet-wrap[data-sheet=\"'+id+'\"] svg'); return w? w.outerHTML : null;}", sh)
            if not svg:
                print('NO', sh); continue
            f = os.path.join(t, sh + '.html')
            open(f, 'w', encoding='utf-8').write(
                '<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#fff}svg{width:794px;height:1123px;display:block}</style>' + svg)
            p2 = ctx.new_page()
            p2.set_viewport_size({'width': 794, 'height': 1123})
            p2.goto('file://' + f)
            p2.wait_for_timeout(400)
            out = os.path.join(outdir, '%s_%s.png' % (prefix, sh))
            p2.screenshot(path=out, clip={'x': 0, 'y': 0, 'width': 794, 'height': 1123})
            p2.close()
            print(out)
        br.close()

if __name__ == '__main__':
    main()

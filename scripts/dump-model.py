#!/usr/bin/env python3
"""도면 모델 덤프 — 특정 조합의 계산값(면별 pad·내벽 구간·재단표·자재표)을 JSON 으로 뽑는다.

사용:
    python3 scripts/dump-model.py "w=2000&d=2000&h=2280&gr=double..."
"""
import json, os, sys, tempfile
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.environ.get('BP_SRC') or os.path.join(ROOT, 'blueprint.html')

JS = r"""
() => {
  const m = window.__bp;
  const pick = (s) => ({k:s.k, len:s.len, off:s.off, ins0:s.ins0, ins1:s.ins1, span:s.span,
                        bandSide:s.bandSide, at:s.at,
                        dbl:s.dbl, pad0:s.pad0, pad1:s.pad1, inA0:s.inA0, inA1:s.inA1,
                        inDB0:s.inDB0, inDB1:s.inDB1,
                        pieces:(s.pieces||[]).map(p=>[p.w,p.kind,p.at])});
  return {
    W:m.W, D:m.D, grade:m.grade, doorSide:m.doorSide, dPad:m.dPad,
    fin:{l:m.finLeft,r:m.finRight,b:m.finBack,f:m.finFront},
    clearW:m.clearW, clearD:m.clearD,
    sides:m.sides.map(pick), steps:(m.steps||[]).map(pick),
    innerInfo:m.innerInfo,
    dblAreaHint:m.dblArea,
    win: m.winCount? {side:m.winSideKey, reg:m.winRegion, padA:m.winPadA, padB:m.winPadB,
                      fillL:m.winFillL, fillR:m.winFillR, pos:m.winPositions} : null,
    cut:m.cut.map(c=>[c.group,c.w,c.l,c.qty,c.note]),
    bom:m.bom.map(b=>[b.mat,b.spec,b.amount,b.unit,b.boards,b.note])
  };
}
"""

def main():
    q = sys.argv[1]
    html = open(SRC, encoding='utf-8').read()
    if 'gateStart();' in html:
        html = html.replace('gateStart();', 'unlock();')
    tmpdir = tempfile.mkdtemp(prefix='bpdump')
    test = os.path.join(tmpdir, 'bp.html')
    open(test, 'w', encoding='utf-8').write(html)
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        page = br.new_page(viewport={'width': 1600, 'height': 1200})
        page.goto('file://' + test + '?' + q)
        page.wait_for_timeout(900)
        d = page.evaluate(JS)
        br.close()
    print(json.dumps(d, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()

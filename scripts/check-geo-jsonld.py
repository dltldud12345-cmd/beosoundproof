import re, json

files = ['index.html','quote.html','relocation.html','configurator.html']
ok = True
for f in files:
    s = open(f, encoding='utf-8').read()
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)
    for i, b in enumerate(blocks):
        try:
            d = json.loads(b)
        except Exception as e:
            print(f'{f} block{i}: JSON ERROR {e}'); ok = False; continue
        nodes = d.get('@graph', [d])
        types = []
        for n in nodes:
            t = n.get('@type')
            types.append(t if isinstance(t, str) else '+'.join(t))
        print(f'{f} block{i}: OK nodes={len(nodes)} types={sorted(set(map(str, types)))}')
        txt = json.dumps(nodes, ensure_ascii=False)
        for bad in ['"price"', '"priceRange"', '"lowPrice"', '"highPrice"', '"priceCurrency"']:
            if bad in txt:
                print('  !! price key found:', bad); ok = False
        for m in re.findall(r'\d[\d,]{2,}\s*원', txt):
            print('  !! currency in LD:', m); ok = False
print('RESULT', 'PASS' if ok else 'FAIL')

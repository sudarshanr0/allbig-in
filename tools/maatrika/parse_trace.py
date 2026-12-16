#!/usr/bin/env python3
"""Parse `mutool trace` output of the Panchaashat Peetha Rahasyam PDF into glyph records.

Usage: mutool trace book.pdf > trace.xml ; python3 parse_trace.py trace.xml glyphs.json

Each record: page, font family (reg/bold/tunga/cal), gid, the ToUnicode string the PDF
claims for that glyph (often lossy for Kannada), x, y, font size, advance.
"""
import re, sys, json

FAM = {
    'BCDEEE+Calibri': 'cal',
    'BCDFEE+NirmalaUI': 'reg', 'BCDIEE+NirmalaUI': 'reg',
    'BCDGEE+NirmalaUI-Bold': 'bold', 'BCDHEE+NirmalaUI-Bold': 'bold',
    'BCDJEE+Tunga': 'tunga',
}

def unesc(s):
    return re.sub(r'&#x([0-9a-fA-F]+);', lambda m: chr(int(m.group(1), 16)), s) \
        .replace('&quot;', '"').replace('&lt;', '<').replace('&gt;', '>').replace('&apos;', "'").replace('&amp;', '&')

def main(src, dst):
    recs, page, fam, size = [], 0, None, 0.0
    pg = re.compile(r'<page number="(\d+)"')
    sp = re.compile(r'<span font="([^"]*)".*?trm="([-\d.]+)')
    gl = re.compile(r'<g unicode="([^"]*)"(?: glyph="(\d+)")? x="([-\d.]+)" y="([-\d.]+)" adv="([-\d.]+)"')
    for line in open(src, encoding='utf-8'):
        m = pg.search(line)
        if m:
            page = int(m.group(1)); continue
        m = sp.search(line)
        if m:
            fam = FAM.get(m.group(1), m.group(1)); size = float(m.group(2)); continue
        m = gl.search(line)
        if m:
            u, g, x, y, adv = m.groups()
            u = unesc(u)
            if g is None:            # continuation of the previous glyph's ToUnicode string
                if recs: recs[-1]['u'] += u
                continue
            recs.append(dict(p=page, f=fam, g=int(g), u=u, x=float(x), y=float(y), s=size, a=float(adv)))
    json.dump(recs, open(dst, 'w', encoding='utf-8'), ensure_ascii=False)
    print(len(recs), 'glyph records')

if __name__ == '__main__':
    main(*sys.argv[1:3])

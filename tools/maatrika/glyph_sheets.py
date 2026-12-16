#!/usr/bin/env python3
"""Render labelled contact sheets of every Kannada glyph used in the PDF, for building
glyph_map.json by eye.

Usage: python3 glyph_sheets.py glyphs.json fonts_dir out_dir
  fonts_dir must hold reg.ttf, bold.ttf (the embedded Nirmala UI subsets).
Writes out_dir/inventory.json and out_dir/sheet_<fam>_<n>.png
Each cell: glyph drawn from the font, gid, the PDF's ToUnicode claim, and cmap-named components.
"""
import sys, json, collections, os
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
from PIL import Image, ImageDraw, ImageFont, ImageChops

class Flat(BasePen):
    def __init__(self, gs):
        super().__init__(gs); self.contours = []; self.cur = []
    def _moveTo(self, p): self.cur = [p]
    def _lineTo(self, p): self.cur.append(p)
    def _curveToOne(self, a, b, c):
        p0 = self.cur[-1]
        for i in range(1, 9):
            t = i / 8; mt = 1 - t
            self.cur.append(tuple(mt**3*p0[k] + 3*mt*mt*t*a[k] + 3*mt*t*t*b[k] + t**3*c[k] for k in (0, 1)))
    def _qCurveToOne(self, a, b):
        p0 = self.cur[-1]
        for i in range(1, 7):
            t = i / 6; mt = 1 - t
            self.cur.append(tuple(mt*mt*p0[k] + 2*mt*t*a[k] + t*t*b[k] for k in (0, 1)))
    def _closePath(self):
        if len(self.cur) > 2: self.contours.append(self.cur)
        self.cur = []
    _endPath = _closePath

def render(font, gid, px=110):
    gs = font.getGlyphSet(); name = font.getGlyphOrder()[gid]
    pen = Flat(gs); gs[name].draw(pen)
    upm = font['head'].unitsPerEm; sc = px / upm
    W = int(max(gs[name].width, upm * 0.3) * sc) + 40; H = int(px * 1.9)
    mask = Image.new('1', (W, H), 0)
    for c in pen.contours:
        m = Image.new('1', (W, H), 0)
        ImageDraw.Draw(m).polygon([(20 + x * sc, H * 0.68 - y * sc) for x, y in c], fill=1)
        mask = ImageChops.logical_xor(mask, m)
    img = Image.new('L', (W, H), 255); img.paste(0, mask=mask)
    d = ImageDraw.Draw(img); d.line([(20, H * 0.68), (W - 20, H * 0.68)], fill=200)
    return img

def comps(font, gid):
    gl = font['glyf']; rc = {v: k for k, v in font.getBestCmap().items()}; out = []
    def walk(n):
        if n in rc: out.append(chr(rc[n])); return
        g = gl[n]
        if g.isComposite():
            for c in g.components: walk(c.glyphName)
        else: out.append('·')
    walk(font.getGlyphOrder()[gid])
    return ''.join(out)

def main(gj, fdir, odir):
    os.makedirs(odir, exist_ok=True)
    R = json.load(open(gj, encoding='utf-8'))
    fonts = {'reg': TTFont(os.path.join(fdir, 'reg.ttf')), 'bold': TTFont(os.path.join(fdir, 'bold.ttf'))}
    inv = collections.OrderedDict()
    for r in R:
        if r['f'] not in fonts or r['u'].strip() == '' and r['g'] == 3: continue
        k = f"{r['f']}:{r['g']}"
        if k not in inv: inv[k] = dict(f=r['f'], g=r['g'], u=r['u'], n=0, first=r['p'])
        inv[k]['n'] += 1
    for k, v in inv.items():
        v['comps'] = comps(fonts[v['f']], v['g'])
        v['named'] = fonts[v['f']].getGlyphOrder()[v['g']].startswith('uni')
    json.dump(inv, open(os.path.join(odir, 'inventory.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    lab = ImageFont.truetype('/usr/share/fonts/truetype/noto/NotoSansKannada-Regular.ttf', 22)
    small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 15)
    for fam in fonts:
        keys = sorted([k for k, v in inv.items() if v['f'] == fam], key=lambda k: inv[k]['g'])
        per = 40; cols = 8; cw, ch = 240, 290
        for s in range(0, len(keys), per):
            sheet = Image.new('L', (cols * cw, ((min(per, len(keys) - s) + cols - 1) // cols) * ch), 255)
            d = ImageDraw.Draw(sheet)
            for i, k in enumerate(keys[s:s + per]):
                v = inv[k]; x0, y0 = (i % cols) * cw, (i // cols) * ch
                g = render(fonts[fam], v['g'])
                g.thumbnail((cw - 10, 200)); sheet.paste(g, (x0 + 5, y0 + 5))
                d.text((x0 + 5, y0 + 205), f"{v['g']}  n={v['n']}", font=small, fill=0)
                d.text((x0 + 5, y0 + 225), 'pdf:' + v['u'], font=lab, fill=0)
                d.text((x0 + 125, y0 + 225), v['comps'][:6], font=lab, fill=90)
                d.rectangle([x0, y0, x0 + cw - 1, y0 + ch - 1], outline=180)
            sheet.save(os.path.join(odir, f'sheet_{fam}_{s // per:02d}.png'))
    print({f: sum(1 for v in inv.values() if v['f'] == f) for f in fonts},
          'named-simple:', sum(1 for v in inv.values() if v['named']))

if __name__ == '__main__':
    main(*sys.argv[1:4])

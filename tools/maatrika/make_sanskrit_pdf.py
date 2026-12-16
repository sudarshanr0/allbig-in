#!/usr/bin/env python3
"""Typeset our editions of Pañcāśat Pīṭha Rahasyam as PDFs: Devanagari (Saṃskṛta) and Kannada.

Usage (repo root):
    python3 tools/maatrika/make_sanskrit_pdf.py "/path/to/original kannada book.pdf" [dev|kn]

Reads site/data/maatrika.json (already decoded + corrected by extract_maatrika.py), converts the
Kannada text letter for letter to Devanagari, lays it out like the Kannada book (same 7.25 × 10.5 in
page, ornamental border, one section per letter with its dhyāna drawing) and prints it with headless
Google Chrome. Two passes: the second fills in the contents page numbers found in the first.
Writes site/downloads/panchaashat-peetha-rahasyam-devanagari.pdf (dev, default) or
site/downloads/panchaashat-peetha-rahasyam-kannada.pdf (kn), plus a section -> page map for each.
"""
import os, re, sys, html, json, shutil, subprocess, tempfile, unicodedata
from PIL import Image

DATA = 'site/data/maatrika.json'
IMG = os.path.abspath('site/maatrika/img')
CHROME = shutil.which('google-chrome') or shutil.which('google-chrome-stable') or shutil.which('chromium')
esc = html.escape
EDITIONS = {
    'dev': dict(out='site/downloads/panchaashat-peetha-rahasyam-devanagari.pdf',
                pages='site/data/maatrika_devanagari_pages.json', front='devanagari_front.json',
                font='Noto Serif Devanagari', counter='devanagari', digits='०१२३४५६७८९', lang='sa-Deva'),
    'kn': dict(out='site/downloads/panchaashat-peetha-rahasyam-kannada.pdf',
               pages='site/data/maatrika_kannada_pages.json', front='kannada_front.json',
               font='Noto Serif Kannada', counter='kannada', digits='೦೧೨೩೪೫೬೭೮೯', lang='sa-Knda'),
}
ED = EDITIONS['dev']
dnum = lambda n: ''.join(ED['digits'][int(c)] for c in str(n))

def to_deva(s):
    out = []
    for ch in s or '':
        o = ord(ch)
        if ch == 'ೆ': out.append('े')
        elif ch == 'ೊ': out.append('ो')
        elif 0x0C80 <= o <= 0x0CFF: out.append(chr(o - 0x380))
        else: out.append(ch)
    return unicodedata.normalize('NFC', ''.join(out))

def conv(s):
    """The edition's script: Devanagari (letter-for-letter from the Kannada) or the Kannada itself."""
    return to_deva(s) if ED['lang'] == 'sa-Deva' else unicodedata.normalize('NFC', s or '')

CREDITS = None   # front matter of the chosen edition, loaded in main()

CSS = r"""
@page { size: 7.25in 10.5in; margin: 0.42in 0.4in 0.5in 0.4in;
  @bottom-center { content: counter(page, COUNTER); font-family: 'FONT'; font-size: 10pt; color: #555; } }
@page cover { @bottom-center { content: none; } }
@page blank { @bottom-center { content: none; } }
html { font-family: 'FONT', serif; color: #1a1a1a; }
body { margin: 0; font-size: 13pt; line-height: 1.75; }
.frame { position: fixed; inset: 1pt; border: 2.2pt solid #7a5a1c;
  outline: 0.6pt solid #7a5a1c; outline-offset: -5pt; pointer-events: none; }
.wrap { padding: 0.42in 0.45in 0.3in; box-decoration-break: clone; -webkit-box-decoration-break: clone; }
.frame i { position: absolute; width: 16pt; height: 16pt; background: #fff; display: none; color: #7a5a1c; font-style: normal;
  font-size: 15pt; line-height: 16pt; text-align: center; }
.frame .tl { top: -9pt; left: -9pt; } .frame .tr { top: -9pt; right: -9pt; }
.frame .bl { bottom: -9pt; left: -9pt; } .frame .br { bottom: -9pt; right: -9pt; }
.cover { page: cover; text-align: center; height: 8.7in; display: flex; flex-direction: column; justify-content: space-between; }
.cover h1 { font-size: 34pt; color: #6b3fa0; margin: 0.25in 0 0; line-height: 1.35; font-weight: 700; }
.cover .art { display: flex; align-items: center; justify-content: center; gap: 0.35in; }
.cover .art img.om { width: 2.3in; } .cover .art img.dev { width: 1.9in; border-radius: 4pt; }
.cover .by { font-size: 14pt; font-weight: 600; font-style: italic; color: #333; }
.cover .ed { font-size: 10.5pt; color: #666; margin-top: 4pt; }
.page { break-before: page; }
.center { text-align: center; }
h2 { text-align: center; font-size: 17pt; margin: 0 0 14pt; font-weight: 700; color: #3b2a10; }
.invoc { text-align: center; font-size: 13pt; margin-bottom: 14pt; }
.preface p { margin: 0; text-align: center; font-size: 12.5pt; line-height: 1.9; }
.credits { text-align: center; font-size: 11pt; line-height: 1.55; }
.credits .blk { margin: 0 0 11pt; }
.credits b { font-size: 11.5pt; }
.credits img { height: 1.05in; border-radius: 3pt; margin: 2pt 0; }
.toc { columns: 2; column-gap: 0.4in; font-size: 11pt; line-height: 1.6; }
.toc div { display: flex; break-inside: avoid; }
.toc .t { flex: 1; } .toc .dots { flex: 1; border-bottom: 0.6pt dotted #999; margin: 0 4pt 6pt; }
.sec { break-before: page; }
.sec .hd { text-align: center; font-size: 19pt; font-weight: 700; color: #3b2a10; margin: 0 0 2pt; }
.sec .rp { text-align: center; font-size: 12.5pt; color: #444; margin: 0; }
.sec .nm { text-align: center; font-size: 15pt; font-weight: 600; margin: 0 0 4pt; }
.sec .bija { text-align: center; font-size: 20pt; font-weight: 700; color: #6b3fa0; margin: 2pt 0 6pt; }
.sec figure { margin: 0 auto 12pt; text-align: center; break-inside: avoid; }
.sec figure img { max-width: 4.1in; max-height: 4.6in; }
.verses { width: fit-content; max-width: 100%; margin: 0 auto; }
.sl { margin: 0 0 9pt; break-inside: avoid; }
.sl .l { display: block; }
.sl .l + .l { padding-left: 1.4em; }
.sl .vn { color: #7a5a1c; white-space: nowrap; }
.mantra { text-align: center; font-weight: 600; color: #6b3fa0; margin: 0 0 10pt; }
.mantra span { display: block; }
.colophon { break-before: page; text-align: center; font-size: 22pt; line-height: 2; padding-top: 2.6in; font-weight: 600; }
.note { font-size: 9.5pt; color: #555; text-align: center; line-height: 1.5; margin-top: 18pt; }
"""

COLOPHON_START = 'ಇತಿ ಶ್ರೀ ಪ'   # ಇತಿ ಶ್ರೀ ಪಞ್ಚಾಶತ್ ಪೀಠ ರಹಸ್ಯಮ್ ಸಮಾಪ್ತಮ್

def section_html(x):
    intro = x['intro']
    bija = intro[-1].rstrip('.') if len(intro[-1].replace(' ', '').rstrip('.')) <= 4 else ''
    tail, parts = [], []
    for v in x['verses']:
        if v['kind'] == 'colophon':          # printed on its own page at the end of the book
            tail = list(v['lines'])
            if len(tail) >= 2 and tail[-1] == 'ಅಸ್ತು':   # "ಜಗದಮ್ಬಾರ್ಪಣಮ್ ಅಸ್ತು" reads as one line
                tail = tail[:-2] + [tail[-2] + ' ' + tail[-1]]
            continue
        if v['kind'] == 'mantra':
            parts.append('<div class="mantra">' + ''.join(f'<span>{esc(conv(l))}</span>' for l in v['lines']) + '</div>')
            continue
        lines = [re.sub(r'\s*[।॥]+\s*$', '', conv(l)) for l in v['lines']]
        spans = ''.join(f'<span class="l">{esc(l)}' + ('&nbsp;।' if i < len(lines) - 1 else
                        f'&nbsp;<span class="vn">॥&nbsp;{dnum(v["n"])}&nbsp;॥</span>') + '</span>'
                        for i, l in enumerate(lines))
        parts.append(f'<div class="sl">{spans}</div>')
    sts = '<div class="verses">' + ''.join(parts) + '</div>'
    h = (f'<section class="sec" id="s{x["n"]}">'
         f'<div class="hd">{esc(conv(x["heading"]))}</div>'
         f'<p class="rp">{esc(conv("ಮಾತೃಕಾಪೀಠ ರೂಪಿಣೀ"))}</p>'
         f'<p class="nm">{esc(conv(x["names"]))}</p>'
         + (f'<div class="bija">{esc(conv(bija))}</div>' if bija else '') +
         f'<figure><img src="file://{IMG}/{x["img"]}"></figure>{sts}</section>')
    return h, tail

def build_html(d, pages=None, art=None):
    front = d['front']
    secs, colophon = [], []
    for x in d['devatas']:
        h, tail = section_html(x)
        secs.append(h)
        if tail: colophon = tail
    toc = ''.join(
        f'<div><span class="t">{esc(conv(x["heading"]))}</span><span class="dots"></span>'
        f'<span>{dnum(pages[x["n"]]) if pages else dnum(0)}</span></div>' for x in d['devatas'])
    pre = ''.join(f'<p>{esc(conv(l))}</p>' for l in front['preface'][2:])   # [0]=invocation, [1]=heading
    C = CREDITS
    def blk(b):
        img = f'<img src="file://{art[b["photo"]]}"><br>' if b.get('photo') and art and art.get(b['photo']) else ''
        lines = '<br>'.join((f'<b>{esc(l)}</b>' if i in b.get('bold', []) else esc(l)) for i, l in enumerate(b['lines']))
        return f'<div class="blk">{img}{lines}</div>'
    credits = ''.join(blk(b) for b in C['credits'])
    om = f'<img class="om" src="file://{art["om"]}">' if art and art.get('om') else ''
    cover_img = f'<img class="dev" src="file://{IMG}/cover.jpg">'
    css = CSS.replace('FONT', ED['font']).replace('COUNTER', ED['counter'])
    return f"""<!DOCTYPE html><html lang="{ED['lang']}"><head><meta charset="utf-8"><title>{esc(C['title'])}</title>
<style>{css}</style></head><body>
<div class="wrap">
<div class="frame"><i class="tl">✻</i><i class="tr">✻</i><i class="bl">✻</i><i class="br">✻</i></div>
<div class="cover">
  <h1>{esc(C['title'])}</h1>
  <div class="art">{om}{cover_img}</div>
  <div><div class="by">{esc(C['authors'])}</div><div class="ed">{esc(C['edition'])}</div></div>
</div>
<div class="page preface"><div class="invoc">{esc(conv(front['preface'][0]))}</div>
  <h2>{esc(conv(front['preface'][1]))}</h2>{pre}</div>
<div class="page credits">{credits}</div>
<div class="page"><h2>{esc(C['toc_title'])}</h2><div class="toc">{toc}</div>
  <div class="note">{esc(C['note'])}</div></div>
{''.join(secs)}
<div class="colophon">{'<br>'.join(esc(conv(l)) for l in colophon)}</div>
</div></body></html>"""

def chrome_pdf(html_path, pdf_path):
    subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-sandbox', '--allow-file-access-from-files',
                    '--no-pdf-header-footer', f'--print-to-pdf={pdf_path}', 'file://' + html_path],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def find_pages(pdf_path, d):
    """Page on which each section heading lands (1-based PDF page)."""
    txt = subprocess.run(['pdftotext', '-layout', pdf_path, '-'], capture_output=True, text=True).stdout
    pages = txt.split('\f')
    found = {}
    toc = next(i for i, pg in enumerate(pages, 1) if CREDITS['toc_title'].replace(' ', '') in pg.replace(' ', ''))
    for x in d['devatas']:
        head = conv(x['heading']).replace(' ', '')
        for i, pg in enumerate(pages, 1):
            if i <= toc: continue
            if head in pg.replace(' ', ''):
                found[x['n']] = i; break
    return found

def crop(pdf, page, box, out, dpi=200):
    tmp = out + '.full'
    subprocess.run(['pdftoppm', '-r', str(dpi), '-png', '-singlefile', '-f', str(page), '-l', str(page), pdf, tmp], check=True)
    im = Image.open(tmp + '.png').convert('RGB'); k = dpi / 72
    im.crop(tuple(int(v * k) for v in box)).save(out); os.remove(tmp + '.png')
    return out

def main(src_pdf, edition='dev'):
    global ED, CREDITS
    ED = EDITIONS[edition]
    CREDITS = json.load(open(os.path.join(os.path.dirname(__file__), ED['front']), encoding='utf-8'))
    OUT = ED['out']
    d = json.load(open(DATA, encoding='utf-8'))
    work = tempfile.mkdtemp(prefix='mp-deva-')
    try:
        # front-matter art from the original book (boxes in points, top-left origin; see trace of pp. 1, 3, 4)
        art = {'om': crop(src_pdf, 1, (43.5, 313.75, 268.5, 538.75), os.path.join(work, 'om.png'))}
        for key, (pg, box) in CREDITS.get('photo_boxes', {}).items():
            art[key] = crop(src_pdf, pg, tuple(box), os.path.join(work, f'{key}.png'))
        h = os.path.join(work, 'book.html'); p1 = os.path.join(work, 'pass1.pdf')
        open(h, 'w', encoding='utf-8').write(build_html(d, None, art)); chrome_pdf(h, p1)
        pages = find_pages(p1, d)
        missing = [x['n'] for x in d['devatas'] if x['n'] not in pages]
        if missing: print('WARNING: headings not found for', missing)
        open(h, 'w', encoding='utf-8').write(build_html(d, pages, art))
        chrome_pdf(h, os.path.abspath(OUT))
        final = find_pages(os.path.abspath(OUT), d)
        json.dump({str(k): v for k, v in sorted(final.items())}, open(ED['pages'], 'w'), indent=0)
        n = subprocess.run(['pdfinfo', OUT], capture_output=True, text=True).stdout
        print('wrote', OUT, re.search(r'Pages:\s+(\d+)', n).group(1), 'pages,', f'{os.path.getsize(OUT)/1048576:.1f} MB')
    finally:
        shutil.rmtree(work, ignore_errors=True)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'dev')

#!/usr/bin/env python3
"""Extract Panchaashat Peetha Rahasyam (the 51 mātṛkā / akṣara-devatā book) from its PDF
into site/data/maatrika.json + site/maatrika/img/*.jpg, for build.py.

Usage (from the repo root):
    python3 tools/maatrika/extract_maatrika.py "/path/to/book.pdf"

Needs: mutool, pdftoppm (poppler), python3 with fontTools + Pillow.
Pipeline: mutool trace -> glyph records (parse_trace.py) -> correct Unicode from glyph IDs
(decode.py; the PDF's own text layer is lossy) -> split into the 51 sections -> crop each
devatā drawing from a 200-dpi page render (some drawings are stored rotated).
"""
import os, re, sys, json, shutil, subprocess, tempfile, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import parse_trace, decode
from fontTools.ttLib import TTFont
from PIL import Image

OUT_JSON = 'site/data/maatrika.json'
OUT_IMG = 'site/maatrika/img'
PAGE_H = 756.0
DPI = 200

# 51 akṣaras in book order: (kannada letter, url slug, IAST)
AKSHARAS = [
    ('ಅ', 'a', 'a'), ('ಆ', 'aa', 'ā'), ('ಇ', 'i', 'i'), ('ಈ', 'ii', 'ī'), ('ಉ', 'u', 'u'), ('ಊ', 'uu', 'ū'),
    ('ಋ', 'ri', 'ṛ'), ('ೠ', 'rii', 'ṝ'), ('ಲೃ', 'lri', 'ḷ'), ('ೡ', 'lrii', 'ḹ'), ('ಏ', 'e', 'e'), ('ಐ', 'ai', 'ai'),
    ('ಓ', 'o', 'o'), ('ಔ', 'au', 'au'), ('ಅಂ', 'am', 'aṃ'), ('ಅಃ', 'ah', 'aḥ'),
    ('ಕ', 'ka', 'ka'), ('ಖ', 'kha', 'kha'), ('ಗ', 'ga', 'ga'), ('ಘ', 'gha', 'gha'), ('ಙ', 'nga', 'ṅa'),
    ('ಚ', 'ca', 'ca'), ('ಛ', 'cha', 'cha'), ('ಜ', 'ja', 'ja'), ('ಝ', 'jha', 'jha'), ('ಞ', 'nya', 'ña'),
    ('ಟ', 'tta', 'ṭa'), ('ಠ', 'ttha', 'ṭha'), ('ಡ', 'dda', 'ḍa'), ('ಢ', 'ddha', 'ḍha'), ('ಣ', 'nna', 'ṇa'),
    ('ತ', 'ta', 'ta'), ('ಥ', 'tha', 'tha'), ('ದ', 'da', 'da'), ('ಧ', 'dha', 'dha'), ('ನ', 'na', 'na'),
    ('ಪ', 'pa', 'pa'), ('ಫ', 'pha', 'pha'), ('ಬ', 'ba', 'ba'), ('ಭ', 'bha', 'bha'), ('ಮ', 'ma', 'ma'),
    ('ಯ', 'ya', 'ya'), ('ರ', 'ra', 'ra'), ('ಲ', 'la', 'la'), ('ವ', 'va', 'va'),
    ('ಶ', 'sha', 'śa'), ('ಷ', 'ssa', 'ṣa'), ('ಸ', 'sa', 'sa'), ('ಹ', 'ha', 'ha'), ('ಳ', 'lla', 'ḷa'),
    ('ಕ್ಷ', 'ksha', 'kṣa'),
]
KN_DIGITS = '೦೧೨೩೪೫೬೭೮೯'
kn_num = lambda n: ''.join(KN_DIGITS[int(d)] for d in str(n))

# ------------------------------------------------------------------ Kannada -> IAST
_V = {'ಅ': 'a', 'ಆ': 'ā', 'ಇ': 'i', 'ಈ': 'ī', 'ಉ': 'u', 'ಊ': 'ū', 'ಋ': 'ṛ', 'ೠ': 'ṝ', 'ಌ': 'ḷ', 'ೡ': 'ḹ',
      'ಎ': 'e', 'ಏ': 'e', 'ಐ': 'ai', 'ಒ': 'o', 'ಓ': 'o', 'ಔ': 'au'}
_M = {'ಾ': 'ā', 'ಿ': 'i', 'ೀ': 'ī', 'ು': 'u', 'ೂ': 'ū', 'ೃ': 'ṛ', 'ೄ': 'ṝ', 'ೆ': 'e', 'ೇ': 'e', 'ೈ': 'ai',
      'ೊ': 'o', 'ೋ': 'o', 'ೌ': 'au'}
_C = dict(zip('ಕಖಗಘಙಚಛಜಝಞಟಠಡಢಣತಥದಧನಪಫಬಭಮಯರಲವಶಷಸಹಳ',
              'k kh g gh ṅ c ch j jh ñ ṭ ṭh ḍ ḍh ṇ t th d dh n p ph b bh m y r l v ś ṣ s h ḷ'.split()))

def iast(s):
    out, i = [], 0
    while i < len(s):
        ch = s[i]; nx = s[i + 1] if i + 1 < len(s) else ''
        if ch in _C:
            out.append(_C[ch])
            if nx == '್': i += 1
            elif nx in _M: out.append(_M[nx]); i += 1
            elif nx == 'ೃ': out.append('ṛ'); i += 1
            else: out.append('a')
            # Sanskrit ಲೃ is the vowel ḷ in this book's spelling
            if ch == 'ಲ' and nx == 'ೃ': out[-2:] = ['ḷ']
        elif ch in _V: out.append(_V[ch])
        elif ch == 'ಂ': out.append('ṃ')
        elif ch == 'ಃ': out.append('ḥ')
        elif ch == 'ಽ': out.append("'")
        elif ch == '‐': out.append('-')
        elif ch in '಼ಁ': out.append('' if ch == '಼' else 'm̐')
        elif ch in KN_DIGITS: out.append(str(KN_DIGITS.index(ch)))
        else: out.append(ch)
        i += 1
    return ''.join(out)

# ------------------------------------------------------------------ text clean-up (display only)
def clean(t):
    t = re.sub(r'(?<=[ಀ-೿])[Oo](?=$|[\sಀ-೿।,.])', 'ಂ', t)    # Latin O typed for anusvāra
    t = re.sub(r'(?<=[ಕ-ಹಾ-ೌ]):(?=[ಀ-೿\s]|$)', 'ಃ', t)  # colon typed for visarga
    t = t.replace('।।', '॥')
    return ' '.join(t.split())

def to_knda(s):
    """Devanagari -> Kannada (inverse of the site's letter-for-letter mapping)."""
    return ''.join(chr(ord(c) + 0x380) if 0x0900 <= ord(c) <= 0x097F and c not in '।॥' else c for c in s)

def apply_corrections(devatas, preface):
    """Apply author-approved corrections (tools/maatrika/corrections.json, written in Devanagari).
    Each entry: {"id": "17.1.2", "wrong": "...", "proposed": "..."}; id = section.stanza.line or section.iN."""
    path = os.path.join(HERE, 'corrections.json')
    if not os.path.exists(path): return
    by_n = {d['n']: d for d in devatas}
    n_done = 0
    for c in json.load(open(path, encoding='utf-8')):
        if c.get('apply') is False: continue
        parts = c['id'].split('.')
        if parts[0] == 'P':
            arr, k = preface, int(parts[1]) - 1
            wrong, new = to_knda(c['wrong']), to_knda(c['proposed'])
            assert wrong in arr[k], f"correction {c['id']}: '{c['wrong']}' not found in line"
            arr[k] = arr[k].replace(wrong, new, 1); n_done += 1
            continue
        d = by_n[int(parts[0])]
        if parts[1].startswith('i'):
            arr, k = d['intro'], int(parts[1][1:]) - 1
        else:
            arr, k = d['stanzas'][int(parts[1]) - 1], int(parts[2]) - 1
        wrong, new = to_knda(c['wrong']), to_knda(c['proposed'])
        assert wrong in arr[k], f"correction {c['id']}: '{c['wrong']}' not found in line"
        arr[k] = arr[k].replace(wrong, new, 1); n_done += 1
    print('applied', n_done, 'corrections')

# ------------------------------------------------------------------ Saṃskṛta nasal orthography
_CLASS_NASAL = {c: n for grp, n in (('ಕಖಗಘಙ', 'ಙ'), ('ಚಛಜಝಞ', 'ಞ'), ('ಟಠಡಢಣ', 'ಣ'), ('ತಥದಧನ', 'ನ'), ('ಪಫಬಭಮ', 'ಮ'))
                for c in grp}

def _syllables(w):
    return sum(1 for i, c in enumerate(w) if ('\u0c95' <= c <= '\u0cb9' or '\u0c85' <= c <= '\u0c94' or c in 'ೠೡ')
               and not (i + 1 < len(w) and w[i + 1] == '್'))

def class_nasals(t, next_line=''):
    """Author's rule (2026-12-16): inside a word, anusvāra before a stop is written as that stop's
    own class nasal (ಪಂಚಾಶತ್ → ಪಞ್ಚಾಶತ್, ಜಗದಂಬಾ → ಜಗದಮ್ಬಾ); a word-final anusvāra before a vowel is
    written ಮ್ (ಜಗದಮ್ಬಾರ್ಪಣಮ್ ಅಸ್ತು). Untouched: one-syllable bījas (ಅಂ ಓಂ ಹ್ರೀಂ ಕಂ …), anusvāra before
    ಯ ರ ಲ ವ ಶ ಷ ಸ ಹ, anusvāra across a space before a consonant, and ಅಂಕಾರ (the name of the letter aṃ)."""
    t = re.sub(r'(?<!ಅ)ಂ(?=([ಕ-ನಪ-ಮ]))', lambda m: _CLASS_NASAL[m.group(1)] + '್', t)
    t = re.sub(r'ಅಂ(?=([ಕ-ನಪ-ಮ]))(?!ಕಾರ)', lambda m: 'ಅ' + _CLASS_NASAL[m.group(1)] + '್', t)
    fin = lambda w: w[:-1] + 'ಮ್' if _syllables(w) >= 2 else w
    t = re.sub(r'(\S+ಂ)(\s+)(?=[ಅ-ಔೠೡ])', lambda m: fin(m.group(1)) + m.group(2), t)
    if t.endswith('ಂ') and re.match(r'[ಅ-ಔೠೡ]', next_line or ''):
        head, _, last = t.rpartition(' ')
        t = (head + ' ' if head else '') + fin(last)
    return t

def tidy_verse(t):
    """Typography of verse lines (not the name lines): the book's line-break hyphen "X‐ Y" joins a
    word or compound split across lines (ಬ್ರಹ್ಮ‐ ವಿದ್ಯಾ → ಬ್ರಹ್ಮವಿದ್ಯಾ); a spaced " ‐ " in letter
    notation closes up (ನ ‐ ಕಾರ → ನ‐ಕಾರ); a stray full stop after a daṇḍa is dropped."""
    t = re.sub(r'(?<=\S)‐ (?=\S)', '', t)
    t = re.sub(r'\s+‐\s+', '‐', t)
    t = re.sub(r'([।॥])\.', r'\1', t)
    return t

def apply_verse_typography(devatas):
    n = 0
    for d in devatas:
        for st in d['stanzas']:
            for k, l in enumerate(st):
                new = tidy_verse(l)
                if new != l: st[k] = new; n += 1
    print('verse typography: changed', n, 'lines')

def apply_class_nasals(devatas, preface):
    n = 0
    def fix(arr):
        nonlocal n
        for k in range(len(arr)):
            new = class_nasals(arr[k], arr[k + 1] if k + 1 < len(arr) else '')
            if new != arr[k]: arr[k] = new; n += 1
    for d in devatas:
        fix(d['intro'])
        flat = [(si, li) for si, st in enumerate(d['stanzas']) for li in range(len(st))]
        for j, (si, li) in enumerate(flat):        # the next line may begin the next stanza
            nxt = d['stanzas'][flat[j + 1][0]][flat[j + 1][1]] if j + 1 < len(flat) else ''
            new = class_nasals(d['stanzas'][si][li], nxt)
            if new != d['stanzas'][si][li]: d['stanzas'][si][li] = new; n += 1
    fix(preface)
    print('class nasals: changed', n, 'lines')

def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)

def main(pdf):
    work = tempfile.mkdtemp(prefix='maatrika-')
    try:
        trace = os.path.join(work, 'trace.xml')
        with open(trace, 'w') as fh:
            run(['mutool', 'trace', pdf], stdout=fh, stderr=subprocess.DEVNULL)
        gj = os.path.join(work, 'glyphs.json')
        parse_trace.main(trace, gj)
        # embedded fonts -> reg.ttf / bold.ttf
        fdir = os.path.join(work, 'fonts'); os.makedirs(fdir)
        run(['mutool', 'extract', pdf], cwd=fdir, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for f in os.listdir(fdir):
            if not f.endswith('.ttf'): continue
            name = TTFont(os.path.join(fdir, f))['name'].getDebugName(4) or ''
            if name == 'Nirmala UI': shutil.copy(os.path.join(fdir, f), os.path.join(fdir, 'reg.ttf'))
            if name == 'Nirmala UI Bold': shutil.copy(os.path.join(fdir, f), os.path.join(fdir, 'bold.ttf'))
        lj = os.path.join(work, 'lines.json')
        decode.main(gj, fdir, lj)
        lines = json.load(open(lj, encoding='utf-8'))
        images = image_boxes(trace)
        data = build(lines, images, pdf, work)
        os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
        json.dump(data, open(OUT_JSON, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote', OUT_JSON, len(data['devatas']), 'devatas')
        import verses   # group half-verse lines into numbered ślokas (see verses.py)
        verses.main(OUT_JSON, os.path.join(HERE, 'sources', 'tantrabhidhana_1983_ocr.txt'))
    finally:
        shutil.rmtree(work, ignore_errors=True)

def image_boxes(trace):
    """Return {page: [(x0, top, x1, bottom), ...]} in PDF points, top-left origin."""
    boxes, page = {}, 0
    for line in open(trace, encoding='utf-8'):
        m = re.search(r'<page number="(\d+)"', line)
        if m: page = int(m.group(1)); continue
        m = re.search(r'<fill_image .*?transform="([^"]+)"', line)
        if m:
            a, b, c, d, e, f = map(float, m.group(1).split())
            xs = [e, e + a, e + c, e + a + c]; ys = [f, f + b, f + d, f + b + d]
            if (max(xs) - min(xs)) > 100:          # skip small ornaments
                boxes.setdefault(page, []).append((min(xs), min(ys), max(xs), max(ys)))
    return boxes

def crop_image(pdf, page, box, out, work, colour=False):
    png = os.path.join(work, f'p{page}')
    if not os.path.exists(png + '.png'):
        run(['pdftoppm', '-r', str(DPI), '-png', '-singlefile', '-f', str(page), '-l', str(page), pdf, png])
    im = Image.open(png + '.png').convert('RGB' if colour else 'L')
    k = DPI / 72.0
    x0, y0, x1, y1 = box
    im = im.crop((int(x0 * k), int(y0 * k), int(x1 * k + .5), int(y1 * k + .5)))
    if im.width > 760: im = im.resize((760, round(im.height * 760 / im.width)), Image.LANCZOS)
    im.save(out, 'JPEG', quality=78, optimize=True, progressive=True)
    return im.size

def build(lines, images, pdf, work):
    os.makedirs(OUT_IMG, exist_ok=True)
    # drop blank lines and the printed page numbers (Calibri digits near the bottom)
    L = [l for l in lines if l['text'].strip() and not (l['font'] == ['cal'] and re.fullmatch(r'\d+', l['text']))]
    for l in L: l['top'] = PAGE_H - l['y'] - l['size']
    # ---- front matter (pp. 2-4): preface, credits
    front = {
        'preface': [clean(l['text']) for l in L if l['p'] == 2],
        'credits': [clean(l['text']) for l in L if l['p'] == 3],
    }
    # ---- sections
    items = [dict(kind='line', **l) for l in L if l['p'] >= 8]
    for p, bs in images.items():
        if p >= 8:
            for b in bs: items.append(dict(kind='img', p=p, top=b[1], box=b))
    items.sort(key=lambda it: (it['p'], it['top']))
    secs = []
    for it in items:
        if it['kind'] == 'line' and it['bold'] and re.match(r'^[೦-೯]+\.', it['text']):
            secs.append([it])
        elif secs:
            secs[-1].append(it)
    assert len(secs) == len(AKSHARAS), f'expected 51 sections, found {len(secs)}'
    devatas = []
    for n, (sec, (ak, slug, ia)) in enumerate(zip(secs, AKSHARAS), 1):
        head, rest = sec[0], sec[1:]
        img = next(it for it in rest if it['kind'] == 'img')
        lines_ = [it for it in rest if it['kind'] == 'line']
        # intro = "ಮಾತೃಕಾಪೀಠ ರೂಪಿಣೀ <names>" (sometimes split over two lines) + an optional bīja line
        intro = [clean(lines_[0]['text'])]; k = 1
        assert 'ಮಾತೃಕಾಪೀಠ' in intro[0], (n, intro)
        if re.fullmatch(r'ಮಾತೃಕಾಪೀಠ\s*ರೂಪಿಣೀ', intro[0]):
            intro.append(clean(lines_[1]['text'])); k = 2
        if len(lines_[k]['text'].replace(' ', '').rstrip('.')) <= 4:
            intro.append(clean(lines_[k]['text'])); k += 1
        body = lines_[k:]
        w, h = crop_image(pdf, img['p'], img['box'], os.path.join(OUT_IMG, f'{n:02d}.jpg'), work)
        # stanzas: a vertical gap of > 1.5 line-heights starts a new group
        stanzas, prev = [], None
        for it in body:
            gap = None if prev is None or prev['p'] != it['p'] else it['top'] - prev['top']
            new = prev is None or (gap is not None and gap > 24) or \
                  (gap is None and len(stanzas[-1]) >= 4)
            if new: stanzas.append([])
            stanzas[-1].append(clean(it['text'])); prev = it
        # devatā names: the intro with the fixed formula and bīja syllables removed
        names = ' '.join(intro)
        names = re.sub(r'ಮಾತೃಕಾಪೀಠ\s*ರೂಪಿಣೀ', ' ', names)
        toks = [t for t in names.split() if not re.fullmatch(r'%s[ಂಃ]?\.?' % re.escape(ak), t)
                and not (len(t) <= 3 and t.endswith('ಂ'))]
        names = ' '.join(toks).replace(' ‐ ', ' – ').replace('‐', ' – ').replace('–', ' – ')
        names = ' '.join(names.split())
        devatas.append(dict(
            n=n, akshara=ak, slug=slug, iast=ia,
            heading=re.sub(r'^[೦-೯]+\.\s*ಶ್ರೀ\s*', f'{kn_num(n)}. ಶ್ರೀ ', clean(head['text'])),
            names=names, names_iast=iast(names),
            intro=intro, stanzas=stanzas,
            img=f'{n:02d}.jpg', img_w=w, img_h=h,
            page=head['p'],
        ))
    apply_corrections(devatas, front['preface'])
    apply_class_nasals(devatas, front['preface'])
    apply_verse_typography(devatas)
    for d in devatas:   # names follow the (possibly corrected) intro
        names = re.sub(r'ಮಾತೃಕಾಪೀಠ\s*ರೂಪಿಣೀ', ' ', ' '.join(d['intro']))
        toks = [t for t in names.split() if not re.fullmatch(r'%s[ಂಃ]?\.?' % re.escape(d['akshara']), t)
                and not (len(t) <= 3 and t.endswith('ಂ'))]
        names = ' '.join(' '.join(toks).replace(' ‐ ', ' – ').replace('‐', ' – ').replace('–', ' – ').split())
        if '–' not in names:               # two names printed without a separator: add one
            w = names.split()
            if 'ದೇವೀ' in w[:-1]:
                k = w.index('ದೇವೀ') + 1
                names = ' '.join(w[:k] + ['–'] + w[k:])
            elif len(w) == 2 and w[1] != 'ದೇವೀ':
                names = f'{w[0]} – {w[1]}'
        names = re.sub(r'(?<=\S)ದೇವೀ', ' ದೇವೀ', names)   # author's style: ಚಣ್ಡಾ ದೇವೀ, not ಚಣ್ಡಾದೇವೀ
        d['names'], d['names_iast'] = names, iast(names)
    # cover art: the (portrait) goddess image on page 1, kept in colour
    if 1 in images:
        b = max(images[1], key=lambda b: (b[3] - b[1]) / max(1, b[2] - b[0]))
        crop_image(pdf, 1, b, os.path.join(OUT_IMG, 'cover.jpg'), work, colour=True)
    result = {'title': 'ಪಞ್ಚಾಶತ್ ಪೀಠ ರಹಸ್ಯಮ್', 'title_iast': 'Pañcāśat Pīṭha Rahasyam',
              'front': front, 'devatas': devatas}
    return result

if __name__ == '__main__':
    main(sys.argv[1])

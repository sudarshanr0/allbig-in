#!/usr/bin/env python3
"""Rebuild correct Unicode Kannada from the glyph IDs of the Panchaashat Peetha Rahasyam PDF.

The PDF (exported from MS Word with Nirmala UI) carries a lossy ToUnicode table: e.g. the
length-mark glyph is always reported as ೀ, so ಯೋ/ಯೇ come out as ಯೀ, and the arkāvattu is
reported as ಯ. The glyph IDs themselves are unambiguous, and Nirmala UI lays its Kannada
glyphs out systematically, so we map glyph IDs back to Unicode and reorder:

  * cmap-named glyphs (independent vowels, consonants, digits, ಂ ಃ ಽ ೃ ೕ ೖ ್ …) → their code point
  * 3160 ಕ್ಷ, 4735 ಜ್ಞ (base ligatures), 4773 । (danda)
  * 3161 + i            → subjoined (ottu) form of consonant i   (3196 = ottu ಕ್ಷ, 4312 = small ottu ರ)
  * 3197 + 15*i + slot  → consonant i fused with a vowel sign; slot 0 ಾ 1 ಿ 3 ು 4 ೂ 5 ೃ 6 ೆ 9 ೊ 11 ೌ 14 ್
  * 4305                → arkāvattu (reph, ರ್), drawn after the syllable it logically precedes
  * 3144 ೕ / 3145 ೖ    → length marks that complete ಿ→ೀ, ೆ→ೇ, ೊ→ೋ, ೆ→ೈ

Every mapping above was verified by eye against glyph renderings of the embedded font.

Usage: python3 decode.py glyphs.json fonts_dir decoded_lines.json   (fonts_dir holds reg.ttf, bold.ttf)
"""
import sys, json, re, unicodedata
from fontTools.ttLib import TTFont

CONS = list('ಕಖಗಘಙಚಛಜಝಞಟಠಡಢಣತಥದಧನಪಫಬಭಮಯರಱಲಳವಶಷಸಹ')
SLOT = {0: 'ಾ', 1: 'ಿ', 3: 'ು', 4: 'ೂ', 5: 'ೃ', 6: 'ೆ', 9: 'ೊ', 11: 'ೌ', 14: '್'}
VIR = '್'

def build_map(font):
    go = font.getGlyphOrder(); cmap = {v: k for k, v in font.getBestCmap().items()}
    def label(g):
        """Return (kind, text). kinds: base, ottu, vowel, mark, reph, other"""
        if g == 4305: return ('reph', 'ರ' + VIR)
        if g == 4312: return ('ottu', VIR + 'ರ')
        if g == 3160: return ('base', 'ಕ' + VIR + 'ಷ')
        if g == 4735: return ('base', 'ಜ' + VIR + 'ಞ')
        if g == 4773: return ('other', '।')
        if g == 3196: return ('ottu', VIR + 'ಕ' + VIR + 'ಷ')
        if 3161 <= g <= 3195: return ('ottu', VIR + CONS[g - 3161])
        if 3197 <= g < 3197 + 15 * len(CONS):
            i, s = divmod(g - 3197, 15)
            if s not in SLOT: raise KeyError(f'unverified vowel slot {s} for glyph {g}')
            return ('base', CONS[i] + SLOT[s])
        n = go[g]
        if n not in cmap: raise KeyError(f'unmapped glyph {g} ({n})')
        c = chr(cmap[n])
        if c in 'ೕೖ': return ('mark', c)
        if c in 'ಂಃ': return ('mark', c)
        if c == VIR: return ('mark', VIR)
        if c in 'ಾಿುೂೃೆೊೌ': return ('vowel', c)
        if 0x0C85 <= ord(c) <= 0x0CB9 or c in 'ೠೡಽ': return ('base', c)
        if c == 'ँ': return ('mark', 'ಁ')   # Devanagari candrabindu used in Kannada text
        if c == '़': return ('mark', '಼')   # nukta
        return ('other', c)
    return label

def compose(sylls):
    out = []
    for s in sylls:
        if s['kind'] != 'syl':
            out.append(s['text']); continue
        base = s['base']
        # split fused vowel sign off the base glyph text
        v = ''
        if base and base[-1] in 'ಾಿುೂೃೆೊೌ್' and len(base) > 1 and not base.endswith('ಕ್ಷ'):
            v, base = base[-1], base[:-1]
        if v == VIR:                      # halant drawn on the base glyph belongs after any ottu
            s['marks'] = s['marks'] + [VIR]; v = ''
        vowels = [v] + s['vowels']
        marks = s['marks']
        # combine length marks
        vs = ''.join(x for x in vowels if x)
        for m in [m for m in marks if m in 'ೕೖ']:
            if m == 'ೕ':
                vs = {'ಿ': 'ೀ', 'ೆ': 'ೇ', 'ೊ': 'ೋ', '': 'ೕ'}.get(vs, vs + 'ೕ')
            else:
                vs = {'ೆ': 'ೈ', '': 'ೖ'}.get(vs, vs + 'ೖ')
        tail = ''.join(m for m in marks if m not in 'ೕೖ' and m != VIR)
        vir = VIR if VIR in marks else ''
        txt = ('ರ್' if s['reph'] else '') + base + ''.join(s['ottu']) + vir + vs + tail
        out.append(txt)
    return unicodedata.normalize('NFC', ''.join(out))

_SPLIT = re.compile('([\u0c95-\u0cb9])\u0ccd([\u0cbe-\u0ccc])((?:[\u0c95-\u0cb9]\u0ccd)*[\u0c95-\u0cb9])([\u0cd5\u0cd6]?)')
_JOIN = {('ಿ', 'ೕ'): 'ೀ', ('ೆ', 'ೕ'): 'ೇ', ('ೊ', 'ೕ'): 'ೋ', ('ೆ', 'ೖ'): 'ೈ'}

def fix_split_vowels(t):
    """Word occasionally drew a dead consonant + ligature (ಞ್ + ಜ್ಞ) with the vowel sign on the
    first glyph, e.g. ಸಞ್ೊಜ್ಞೕ — the printed page shows the same glitch. Move the vowel to the
    end of the cluster: ಸಞ್ಜ್ಞೋ. (Only 2 occurrences in the book: pp. 40, 45.)"""
    return _SPLIT.sub(lambda m: m.group(1) + '\u0ccd' + m.group(3) +
                      _JOIN.get((m.group(2), m.group(4)), m.group(2) + m.group(4)), t)

def decode_run(glyphs, label):
    """glyphs: list of records in content-stream order for one line."""
    sylls = []
    for r in glyphs:
        if r['f'] == 'cal' or r['f'] == 'tunga' or r['g'] == 3:
            sylls.append({'kind': 'raw', 'text': r['u']}); continue
        kind, t = label[r['f']](r['g'])
        cur = sylls[-1] if sylls and sylls[-1]['kind'] == 'syl' else None
        if kind == 'base':
            sylls.append({'kind': 'syl', 'base': t, 'ottu': [], 'vowels': [], 'marks': [], 'reph': False})
        elif kind == 'reph':
            if cur: cur['reph'] = True
            else: sylls.append({'kind': 'raw', 'text': 'ರ್'})
        elif kind == 'ottu' and cur: cur['ottu'].append(t)
        elif kind == 'vowel' and cur: cur['vowels'].append(t)
        elif kind == 'mark' and cur: cur['marks'].append(t)
        else:
            sylls.append({'kind': 'raw', 'text': t})
    return fix_split_vowels(compose(sylls))

def main(gj, fontdir, dst):
    R = json.load(open(gj, encoding='utf-8'))
    label = {f: build_map(TTFont(f'{fontdir}/{f}.ttf')) for f in ('reg', 'bold')}
    # group into lines: page + baseline y (within 2pt), keep stream order
    lines = []
    for r in R:
        if lines and lines[-1]['p'] == r['p'] and abs(lines[-1]['y'] - r['y']) < 2.5:
            lines[-1]['g'].append(r)
        else:
            lines.append({'p': r['p'], 'y': r['y'], 'g': [r]})
    # merge non-adjacent fragments of the same line (same page & y)
    merged = {}
    order = []
    for L in lines:
        k = (L['p'], round(L['y']))
        if k not in merged: merged[k] = L; order.append(k)
        else: merged[k]['g'] += L['g']
    out = []
    for k in order:
        L = merged[k]
        gs = L['g']
        text = decode_run(gs, label)
        fams = {g['f'] for g in gs if g['g'] != 3}
        size = max(g['s'] for g in gs)
        out.append({'p': L['p'], 'y': round(L['y'], 1), 'x': round(min(g['x'] for g in gs), 1),
                    'bold': fams == {'bold'}, 'font': sorted(fams), 'size': size, 'text': ' '.join(text.split())})
    # reading order: by page, then top-to-bottom (y is from the bottom in PDF space)
    out.sort(key=lambda L: (L['p'], -L['y']))
    json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(len(out), 'lines')

if __name__ == '__main__':
    main(*sys.argv[1:4])

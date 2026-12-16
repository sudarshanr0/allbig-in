#!/usr/bin/env python3
"""Group each letter's half-verse lines into numbered ślokas.

Every printed line of the book is one half-śloka (808 of 833 lines have exactly 16 syllables);
the book's own blank-line spacing does not follow verse boundaries. Most of the letter-name
material comes verbatim from the Tantrābhidhāna lexicons, whose printed text marks the end of a
first half with "।" and of a second half with "॥ n ॥". We fuzzy-match each book line against the
OCR text of the Tantrābhidhāna to learn, where possible, whether it is a first or a second half,
and then choose the pairing (pairs, with an occasional lone half-verse) that best agrees with
those anchors.

Usage: python3 verses.py maatrika.json tantrabhidhana_djvu.txt  -> writes 'verses' into the JSON
  (archive.org id tantriktexts01tantraabhidhanajohnwoodroffepanchananabhattacharya1983_202003_863_T)
"""
import sys, re, json, difflib, unicodedata, collections

def to_deva(s):
    return unicodedata.normalize('NFC', ''.join(chr(ord(c) - 0x380) if 0x0C80 <= ord(c) <= 0x0CFF else c for c in s))

def norm(s):
    """Skeleton for fuzzy matching: Devanagari letters only, nasals unified, no punctuation/spaces."""
    s = re.sub(r'\(.*?\)', '', s)
    s = re.sub(r'[ङञणनम]्(?=[क-ह])', 'ं', s)
    s = s.replace('ऽ', '')
    return ''.join(c for c in s if 'ऀ' <= c <= 'ॿ' and c not in '।॥०१२३४५६७८९')

def grams(s, n=3):
    return {s[i:i + n] for i in range(len(s) - n + 1)}

def load_source(path):
    lines = []
    for raw in open(path, encoding='utf-8'):
        t = raw.strip()
        if not re.search(r'[ऀ-ॿ]', t): continue
        half = 2 if '॥' in t else (1 if re.search(r'।\s*$', t) else 0)
        k = norm(t)
        if len(k) < 12: continue
        lines.append({'n': len(lines), 'half': half, 'k': k, 'g': grams(k)})
    idx = collections.defaultdict(set)
    for L in lines:
        for g in L['g']: idx[g].add(L['n'])
    return lines, idx

def match(line, src, idx):
    k = norm(to_deva(line))
    if len(k) < 12: return None
    g = grams(k)
    votes = collections.Counter()
    for x in g:
        for n in idx.get(x, ()): votes[n] += 1
    best = None
    for n, _ in votes.most_common(8):
        r = difflib.SequenceMatcher(None, k, src[n]['k']).ratio()
        if best is None or r > best[0]: best = (r, n)
    if best and best[0] >= 0.72:
        return {'src': best[1], 'half': src[best[1]]['half'], 'score': round(best[0], 2)}
    return None

def pair(lines, anchors):
    """DP over a section: each verse is 1 or 2 lines; prefer pairs; respect half anchors."""
    n = len(lines)
    INF = 1e9
    cost = [INF] * (n + 1); back = [0] * (n + 1); cost[0] = 0
    def h(i): return anchors[i]['half'] if anchors[i] else 0
    for i in range(1, n + 1):
        # lone half-verse ending at i-1
        c1 = cost[i - 1] + 1.5
        if c1 < cost[i]: cost[i], back[i] = c1, 1
        if i >= 2:
            a, b = i - 2, i - 1
            c2 = cost[i - 2]
            if h(a) == 2: c2 += 3          # a first line that the source ends with ॥
            if h(b) == 1: c2 += 3          # a second line that the source ends with ।
            if anchors[a] and anchors[b] and anchors[b]['src'] == anchors[a]['src'] + 1 \
                    and h(a) == 1 and h(b) == 2:
                c2 -= 1                    # consecutive halves of one source verse
            if c2 < cost[i]: cost[i], back[i] = c2, 2
    out, i = [], n
    while i > 0:
        k = back[i]; out.append(list(range(i - k, i))); i -= k
    return out[::-1]

def main(data_path, src_path):
    d = json.load(open(data_path, encoding='utf-8'))
    src, idx = load_source(src_path)
    stats = collections.Counter()
    for x in d['devatas']:
        flat = [l for st in x['stanzas'] for l in st]
        lead, tail = [], []
        if x['n'] == 1 and flat and len(flat[0].split()) == 5 and flat[0].startswith('ಅಂ'):
            lead, flat = [flat[0]], flat[1:]                  # bīja mantra line
        if x['n'] == 51:
            k = next((i for i, l in enumerate(flat) if l.startswith('ಇತಿ ಶ್ರೀ ಪ')), None)
            if k is not None: flat, tail = flat[:k], flat[k:]  # colophon
        anchors = [match(l, src, idx) for l in flat]
        stats['lines'] += len(flat); stats['anchored'] += sum(1 for a in anchors if a and a['half'])
        groups = pair(flat, anchors)
        verses = []
        if lead: verses.append({'kind': 'mantra', 'lines': lead})
        for num, g in enumerate(groups, 1):
            verses.append({'kind': 'verse', 'n': num, 'lines': [flat[i] for i in g]})
            stats['pairs' if len(g) == 2 else 'halves'] += 1
        if tail: verses.append({'kind': 'colophon', 'lines': tail})
        x['verses'] = verses
    json.dump(d, open(data_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(dict(stats))

if __name__ == '__main__':
    main(*sys.argv[1:3])

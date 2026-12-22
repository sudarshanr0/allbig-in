"""
Saṃskṛta in Kannada script, for the Kannada mode of the Bhagavad Gītā pages of allbig.in.

build.py writes the ślokas in Devanagari, and the word-by-word list in IAST with a Kannada-script twin made here
by gloss_kn(). After the English -> Kannada layer (kn_i18n.py) has run, apply_script() goes through each built
Gītā page once more:

  * Devanagari text outside the two language layers becomes
        <span class="l-en">धर्मक्षेत्रे</span><span class="l-kn" lang="sa-Knda">ಧರ್ಮಕ್ಷೇತ್ರೇ</span>
    so English mode shows the Devanagari as before and Kannada mode the same text in Kannada script
    (the mūla, the Vaamshii splits, speakers, verse numbers, first lines in lists, letters, names);
  * Devanagari inside the Kannada layer (.l-kn, from ui.json) is turned into Kannada script in place;
  * left alone: the English layer (.l-en), Hindi (lang="hi"), the ॐ of the logo (.om), anything marked
    .no-ks, scripts, styles and the <head>.

Devanagari -> Kannada is letter for letter: for Saṃskṛta the two Unicode blocks line up (Kannada = Devanagari +
0x380). The exceptions are handled below: ॐ is written ಓಂ; the dandas । ॥ belong to both scripts and stay; a
nukta (not a Saṃskṛta sign; a slip in the source) is dropped, except that ृ + nukta, the source's way of writing
ॄ (ṝ, as in पितॄन्), becomes ೄ.

IAST -> Kannada follows the spelling of the word lists (the gita/gita dataset): ch = च, chh = छ, śh = श, ṣh = ष,
ṛi = ऋ, ṁ = anusvāra; also plain IAST (c, ś, ṣ, ṛ) and w = व. Slips of that dataset are mended by rule: n before
ś ṣ s h is the anusvāra ("sanśhaya" = saṁśaya), n before a palatal, velar or retroflex is ञ ङ ण ("sanjaya"),
ś/ṣ + t is ष्ट ("dhṛitarāśhtra"), "ṝī" is ṝ. Wrong words were corrected in the data itself
(tools/kn/fix_text_slips.py). gloss_kn() also writes a nasal the way the verse above it does (अहंकार / अहङ्कार).

Written by Claude (Anthropic) with the author, December 2026.
"""
import re
import unicodedata

from kn_i18n import parse, SKIP_TAGS

# ---- Devanagari -> Kannada -----------------------------------------------------------------------------
_D2K = {}
for _a, _b in [(0x0901, 0x0903), (0x0905, 0x090C), (0x090E, 0x0910), (0x0912, 0x0928), (0x092A, 0x0933),
               (0x0935, 0x0939), (0x093D, 0x0944), (0x0946, 0x0948), (0x094A, 0x094D), (0x0960, 0x0963),
               (0x0966, 0x096F)]:
    for _c in range(_a, _b + 1):
        _D2K[chr(_c)] = chr(_c + 0x380)
_D2K.update({
    "\u0950": "\u0C93\u0C82",   # ॐ -> ಓಂ
    "\u0964": "\u0964",         # । danda: shared by all Indic scripts
    "\u0965": "\u0965",         # ॥
    "\u0951": "\u0951",         # Vedic svara marks: shared
    "\u0952": "\u0952",
    "\u093C": "",               # nukta: not a Saṃskṛta sign (a slip in the source)
    "\u0934": "\u0CDE",         # ऴ -> ೞ
})
for _q, _base in {"\u0958": "\u0915", "\u0959": "\u0916", "\u095A": "\u0917", "\u095B": "\u091C",
                  "\u095C": "\u0921", "\u095D": "\u0922", "\u095E": "\u092B", "\u095F": "\u092F"}.items():
    _D2K[_q] = _D2K[_base]      # the eight letters with a nukta (U+0958-095F): the letter without it
for _k, _v in _D2K.items():     # every target must be a real Kannada (or shared) character
    for _ch in _v:
        unicodedata.name(_ch)

DEV = re.compile("[\u0900-\u097F]")
# a run of Devanagari, with the spaces, ZWNJ/ZWJ and Vaamshii marks (# % - ( ) ! .) between its letters
DEV_RUN = re.compile("[\u0900-\u097F](?:[\u0900-\u097F\u200C\u200D \t\n#%()!.,\\-]*[\u0900-\u097F\u200C\u200D])?")
LETTERS = re.compile("[\u0900-\u0963\u0966-\u097F]")       # anything but the dandas
UNKNOWN = set()


def deva_to_kn(s):
    s = (s or "").replace("\u0943\u093C", "\u0944")      # ृ + nukta = ॄ (pitṝn)
    out = []
    for ch in s:
        if "\u0900" <= ch <= "\u097F":
            k = _D2K.get(ch)
            if k is None:
                UNKNOWN.add(ch)
                k = ch
            out.append(k)
        else:
            out.append(ch)
    return "".join(out)


# ---- IAST (as in the word lists) -> Kannada --------------------------------------------------------------
_V_IND = {"a": "ಅ", "ā": "ಆ", "i": "ಇ", "ī": "ಈ", "u": "ಉ", "ū": "ಊ", "ṛi": "ಋ", "ṛ": "ಋ", "ṝ": "ೠ",
          "ḷi": "ಌ", "ḷ": "ಌ", "e": "ಏ", "ai": "ಐ", "o": "ಓ", "au": "ಔ"}
_V_SIGN = {"a": "", "ā": "ಾ", "i": "ಿ", "ī": "ೀ", "u": "ು", "ū": "ೂ", "ṛi": "ೃ", "ṛ": "ೃ", "ṝ": "ೄ",
           "ḷi": "ೢ", "ḷ": "ೢ", "e": "ೇ", "ai": "ೈ", "o": "ೋ", "au": "ೌ"}
_CONS = {"k": "ಕ", "kh": "ಖ", "g": "ಗ", "gh": "ಘ", "ṅ": "ಙ", "ch": "ಚ", "chh": "ಛ", "c": "ಚ", "j": "ಜ",
         "jh": "ಝ", "ñ": "ಞ", "ṭ": "ಟ", "ṭh": "ಠ", "ḍ": "ಡ", "ḍh": "ಢ", "ṇ": "ಣ", "t": "ತ", "th": "ಥ",
         "d": "ದ", "dh": "ಧ", "n": "ನ", "p": "ಪ", "ph": "ಫ", "b": "ಬ", "bh": "ಭ", "m": "ಮ", "y": "ಯ",
         "r": "ರ", "l": "ಲ", "v": "ವ", "w": "ವ", "śh": "ಶ", "ś": "ಶ", "ṣh": "ಷ", "ṣ": "ಷ", "s": "ಸ", "h": "ಹ",
         "ḻ": "ಳ"}
_VOWELS = sorted(_V_IND, key=len, reverse=True)
_CONSONANTS = sorted(_CONS, key=len, reverse=True)
VIRAMA, ANUSVARA, VISARGA, AVAGRAHA = "್", "ಂ", "ಃ", "ಽ"


def iast_to_kn(s):
    s = unicodedata.normalize("NFC", (s or "").strip()).lower().replace(chr(0x323), "")   # a stray dot below
    s = s.replace("ṝī", "ṝ")                   # "pitṝīn" = pitṝn
    s = re.sub(r"(?:śh|ṣh|ś|ṣ)t(h?)", r"ṣhṭ\1", s)      # श्त never occurs: ष्ट ("dhṛitarāśhtra")
    s = re.sub(r"n(?=ch|c|jh|j)", "ñ", s)               # n before a palatal is ञ ("sanjaya")
    s = re.sub(r"n(?=kh|k|gh|g)", "ṅ", s)               # before a velar ङ
    s = re.sub(r"n(?=ṭh|ṭ|ḍh|ḍ)", "ṇ", s)               # before a retroflex ण
    out, pend, i, n = [], False, 0, len(s)
    while i < n:
        if s.startswith("cch", i):                       # plain IAST cch = च्छ
            if pend:
                out.append(VIRAMA)
            out += ["ಚ", VIRAMA, "ಛ"]
            pend, i = True, i + 3
            continue
        if s[i] == "n" and i + 1 < n and s[i + 1] in "śṣsh" and i > 0 and s[i - 1] in "aāiīuūeoṝ":
            out.append(ANUSVARA)                         # "sanśhaya", "hinsā": anusvāra
            i += 1
            continue
        v = next((x for x in _VOWELS if s.startswith(x, i)), None)
        if v:
            out.append(_V_SIGN[v] if pend else _V_IND[v])
            pend, i = False, i + len(v)
            continue
        c = next((x for x in _CONSONANTS if s.startswith(x, i)), None)
        if c:
            if pend:
                out.append(VIRAMA)
            out.append(_CONS[c])
            pend, i = True, i + len(c)
            continue
        ch = s[i]
        if pend:
            out.append(VIRAMA)
            pend = False
        if ch in "ṁṃ":
            out.append(ANUSVARA)
        elif ch == "ḥ":
            out.append(VISARGA)
        elif ch in "'’‘":
            out.append(AVAGRAHA)
        else:
            out.append(ch)                               # space, hyphen
        i += 1
    if pend:
        out.append(VIRAMA)
    return "".join(out)


# ---- a word of a word list, spelt as its verse spells it --------------------------------------------------
AK = re.compile(r"(?:[\u0C95-\u0CB9\u0CDE]\u0CCD)*[\u0C95-\u0CB9\u0CDE](?:[\u0CBE-\u0CCC\u0CE2\u0CE3]|\u0CCD)?[\u0C81-\u0C83]*"
                r"|[\u0C85-\u0C94\u0CE0\u0CE1][\u0C81-\u0C83]*|.")     # one akṣara
_NASAL = re.compile(r"[ಙಞಣನಮ]್(?=[\u0C95-\u0CB9])")


def flat(s):
    """Kannada letters and signs only (no spaces, hyphens, dandas, avagraha, digits): for comparing."""
    return re.sub(r"[^\u0C81-\u0CBC\u0CBE-\u0CCD\u0CE0-\u0CE3]", "", s)


def match_level(word_kn, verse_flat):
    """How well a word is found in its verse: 3 whole, 2 without its last akṣara (sandhi at the end),
    1 without its first and last (sandhi at both ends), 0 not at all."""
    f = flat(word_kn)
    aks = AK.findall(f)
    if f and f in verse_flat:
        return 3
    if len(aks) >= 2 and "".join(aks[:-1]) in verse_flat:
        return 2
    if len(aks) > 2 and "".join(aks[1:-1]) in verse_flat:
        return 1
    return 0


def gloss_kn(word, devanagari=""):
    """A word of the word-by-word list (IAST) in Kannada script, spelt as its verse spells it: where the list
    writes a nasal letter and the verse the anusvāra ("ahankāra" / अहंकार, "sanyāsa" / संन्यास), the verse wins."""
    text = flat(deva_to_kn(devanagari))
    out = []
    for part in re.split(r"([\s\-]+)", word or ""):
        k = iast_to_kn(part) if part.strip(" -") else part
        occ = list(_NASAL.finditer(k)) if part.strip(" -") else []
        if occ and match_level(k, text) < 3:
            tries = [k]
            for m in occ:
                tries.append(k[:m.start()] + "ಂ" + k[m.end():])      # ನ್ಯ -> ಂಯ  (sanyamya = संयम्य)
                tries.append(k[:m.start()] + "ಂ" + k[m.start():])    # ನ್ಯ -> ಂನ್ಯ (sanyāsa = संन्यास)
            if len(occ) > 1:
                tries.append(_NASAL.sub("ಂ", k))
            k = max(tries, key=lambda t: match_level(t, text))      # the first of the best: the list's own if tied
        out.append(k)
    return "".join(out)


# ---- the HTML pass ---------------------------------------------------------------------------------------
SKIP_CLASSES = {"om", "hi-text", "no-ks", "l-en"}


def _twin(en_html, kn_html):
    # Kannada letters are wider than Devanagari: let a long sandhi chain wrap after an avagraha, a word boundary
    # (ಅವ್ಯಕ್ತೋಽ|ಯಮಚಿನ್ತ್ಯೋಽ|ಯಮ… in 2.25), so it does not spill out of a phone screen
    kn_html = re.sub(r"ಽ(?=[\u0C80-\u0CFF])", "ಽ<wbr>", kn_html)
    return f'<span class="l-en">{en_html}</span><span class="l-kn" lang="sa-Knda">{kn_html}</span>'


def _walk(node, mode, src, edits):
    for k in node.kids:
        if isinstance(k, tuple):
            if mode == "skip":
                continue
            raw = src[k[0]:k[1]]
            if not DEV.search(raw):
                continue
            parts, pos = [], 0
            for m in DEV_RUN.finditer(raw):
                run = m.group(0)
                if not LETTERS.search(run):                       # dandas only
                    continue
                parts.append(raw[pos:m.start()])
                parts.append(deva_to_kn(run) if mode == "kn" else _twin(run, deva_to_kn(run)))
                pos = m.end()
            parts.append(raw[pos:])
            new = "".join(parts)
            if new != raw:
                edits.append((k[0], k[1], new))
            continue
        m = mode
        cls = set((k.attrs.get("class") or "").split())
        lang = (k.attrs.get("lang") or "").lower()
        if k.tag in SKIP_TAGS or lang.startswith("hi") or cls & SKIP_CLASSES:
            m = "skip"
        elif "l-kn" in cls:
            m = "kn"
        _walk(k, m, src, edits)


def apply_script(src):
    """The page with Kannada-script twins added; and how many pieces of text were changed."""
    edits = []
    _walk(parse(src), "dual", src, edits)
    if not edits:
        return src, 0
    edits.sort()
    out, pos = [], 0
    for a, b, new in edits:
        out.append(src[pos:a])
        out.append(new)
        pos = b
    out.append(src[pos:])
    return "".join(out), len(edits)


def apply_dir(dist):
    """Run apply_script over every built Gītā page (after kn_i18n.apply_dir). Returns (pages, pieces of text)."""
    from kn_i18n import gita_pages
    files = pieces = 0
    for f in gita_pages(dist):
        src = open(f, encoding="utf-8").read()
        new, n = apply_script(src)
        if n:
            open(f, "w", encoding="utf-8").write(new)
            files += 1
            pieces += n
    if UNKNOWN:
        print("kn_script: Devanagari letters with no Kannada mapping, left as they are:", sorted(UNKNOWN))
    return files, pieces

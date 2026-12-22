"""
Saṃskṛta written in roman letters (IAST) inside the Kannada text of allbig.in -> Kannada script.

The author's rule until 22 Dec 2026 was to leave such words (Kṛṣṇa, guṇa, Sāṅkhya Yogaḥ ...) in roman letters
inside the Kannada; on 22 Dec 2026 the author asked for all of them in Kannada script, in natural Kannada forms.
This module is the toolkit for that:

  roman_words(kannada_html) -> the roman words in a Kannada passage that are Saṃskṛta and still need converting
                               (English words, titles, brands, addresses and symbol letters are skipped; see KEEP)
  iast_word_to_kn(word)      -> a letter-for-letter Kannada spelling of one IAST word, with the nasal before a
                               consonant of its own group written as the anusvāra, as Kannada does (ಶಂಕರ, ಆನಂದ)
  label_to_kn(text)          -> a short label (a chapter, theme or meter name) in Kannada script

The natural forms inside Kannada sentences (Gītā -> ಗೀತೆ, Kṛṣṇaನನ್ನು -> ಕೃಷ್ಣನನ್ನು, Māyāಳ -> ಮಾಯೆಯ) need a
reader's judgement; they were made passage by passage following tools/kn/STYLE.md and checked with
tools/kn/check_iast.py.

Written by Claude (Anthropic) with the author, December 2026.
"""
import re
import unicodedata

from kn_script import iast_to_kn as dataset_iast_to_kn

LAT = "A-Za-zĀāĪīŪūṚṛṜṝḶḷḸḹṄṅÑñṬṭḌḍṆṇŚśṢṣṂṃṀṁḤḥ"
DIA = re.compile("[ĀāĪīŪūṚṛṜṝḶḷḸḹṄṅÑñṬṭḌḍṆṇŚśṢṣṂṃṀṁḤḥ]")
WORD = re.compile(rf"[{LAT}](?:[{LAT}’']|-(?=[{LAT}]))*")

# Stays in roman letters inside the Kannada: English titles and names, brands, fonts, addresses, Latin.
KEEP_PHRASES = [
    "Q&amp;A with KnA", "Q&A with KnA", "The Thematic Companion to the Bhagavad Gītā", "Thematic Companion",
    "Lalleshwari Vaaks", "Musings of a Musical Mind", "Samskrta Nandini", "Clever Fox Publishing", "ZiffyBees",
    "Noto Serif Devanagari", "Noto Serif Kannada", "Noto Sans Kannada", "Gentium Book Plus", "SIL Open Font License",
    "SIL International", "Google Fonts", "Cloudflare Pages", "Rasmus Andersson", "Ficus religiosa", "ad hominem",
    "IIT Kanpur", "Gita Press", "All-BG", "all-BG", "Big", "BG",
]
KEEP_WORDS = {
    "PDF", "IAST", "YouTube", "LinkedIn", "Claude", "Anthropic", "AI", "Google", "Amazon", "Kindle", "ISBN", "SSLC",
    "CBSE", "IISc", "Inter", "Cloudflare", "English", "Kannada", "Devanagari", "Enter", "amp", "quot", "com", "io",
    "in", "github", "gmail", "blogspot", "mentalmusings", "sudarshanr", "samskrta", "nandini", "allbig", "nv", "www",
    "https", "http", "static", "tracking", "Daapa", "Daapas", "Chandojnanam", "ashtadhyayi", "gita", "Kanpur",
    "Unicode", "HTML", "JSON", "OK", "FAQ", "Fox", "Clever", "Publishing", "Musings", "Musical", "Mind", "Vaaks",
    "Lalleshwari", "Nandini", "Samskrta", "religiosa", "Ficus", "hominem", "ad", "telepathy", "religion",
    "aptitude", "transitive", "law", "of", "the", "with", "and", "a", "an", "to", "by", "on", "for", "is", "or",
    "The", "A", "An", "KnA", "Q", "Book", "Plus", "Open", "Font", "License", "Fonts", "Pages", "Serif", "Noto",
    "Gentium", "SIL", "International", "Rasmus", "Andersson", "IIT", "Press", "Gita", "Shlokas", "Arranged",
    "Theme", "Discussions", "aid", "accurate", "pronunciation", "individual", "action", "fruit", "cosmic", "divine",
    "field", "Absolute", "Supreme", "Self", "one", "one’s", "own", "used", "at", "who", "has", "realised", "all",
    "its", "as", "three", "from", "order", "without", "Companion", "Thematic", "Shivananda", "Soundarya",
}
SYMBOL = re.compile(r"^(?:[A-Za-z]|ph|kh|hkh)$")   # one letter (the meter codes I u s, a sound p k), or ph kh


def _protect(text):
    for p in sorted(KEEP_PHRASES, key=len, reverse=True):
        text = text.replace(p, " " * len(p))
    text = re.sub(r"[\w.+-]+@[\w.-]+|https?://\S+|\b[\w-]+\.(?:in|com|io|org)\b[/\w.-]*", lambda m: " " * len(m.group(0)), text)
    return text


def roman_words(kannada_html):
    """Roman words in a Kannada passage that are Saṃskṛta and still need Kannada script (tags, Devanagari spans,
    English words, titles and symbol letters left out)."""
    t = re.sub(r"<span lang=\"sa[^\"]*\">.*?</span>", lambda m: " " * len(m.group(0)), kannada_html)
    t = re.sub(r"<[^>]+>", lambda m: " " * len(m.group(0)), t)
    t = re.sub(r"&[#\w]+;", lambda m: " " * len(m.group(0)), t)
    t = _protect(t)
    out = []
    for m in WORD.finditer(t):
        w = m.group(0).strip("-’'")
        if not w or w in KEEP_WORDS or SYMBOL.match(w):
            continue
        out.append(w)
    return out


# ---- standard IAST (the site's own text) -> Kannada ----------------------------------------------------------------
_V_IND = {"a": "ಅ", "ā": "ಆ", "i": "ಇ", "ī": "ಈ", "u": "ಉ", "ū": "ಊ", "ṛ": "ಋ", "ṝ": "ೠ", "ḷ": "ಌ",
          "e": "ಏ", "ai": "ಐ", "o": "ಓ", "au": "ಔ"}
_V_SIGN = {"a": "", "ā": "ಾ", "i": "ಿ", "ī": "ೀ", "u": "ು", "ū": "ೂ", "ṛ": "ೃ", "ṝ": "ೄ", "ḷ": "ೢ",
           "e": "ೇ", "ai": "ೈ", "o": "ೋ", "au": "ೌ"}
_CONS = {"k": "ಕ", "kh": "ಖ", "g": "ಗ", "gh": "ಘ", "ṅ": "ಙ", "c": "ಚ", "ch": "ಛ", "j": "ಜ", "jh": "ಝ",
         "ñ": "ಞ", "ṭ": "ಟ", "ṭh": "ಠ", "ḍ": "ಡ", "ḍh": "ಢ", "ṇ": "ಣ", "t": "ತ", "th": "ಥ", "d": "ದ", "dh": "ಧ",
         "n": "ನ", "p": "ಪ", "ph": "ಫ", "b": "ಬ", "bh": "ಭ", "m": "ಮ", "y": "ಯ", "r": "ರ", "l": "ಲ", "v": "ವ",
         "w": "ವ", "ś": "ಶ", "ṣ": "ಷ", "s": "ಸ", "h": "ಹ"}
_VOW = sorted(_V_IND, key=len, reverse=True)
_CON = sorted(_CONS, key=len, reverse=True)
_GROUPS = {"ಙ": "ಕಖಗಘ", "ಞ": "ಚಛಜಝ", "ಣ": "ಟಠಡಢ", "ನ": "ತಥದಧ", "ಮ": "ಪಫಬಭ"}


def _plain_iast(s):
    out, pend, i, n = [], False, 0, len(s)
    while i < n:
        v = next((x for x in _VOW if s.startswith(x, i)), None)
        if v:
            out.append(_V_SIGN[v] if pend else _V_IND[v])
            pend, i = False, i + len(v)
            continue
        c = next((x for x in _CON if s.startswith(x, i)), None)
        if c:
            if pend:
                out.append("್")
            out.append(_CONS[c])
            pend, i = True, i + len(c)
            continue
        if pend:
            out.append("್")
            pend = False
        ch = s[i]
        out.append({"ṁ": "ಂ", "ṃ": "ಂ", "ḥ": "ಃ", "’": "ಽ", "'": "ಽ"}.get(ch, ch))
        i += 1
    if pend:
        out.append("್")
    return "".join(out)


def kannada_nasals(k):
    """A nasal + virama before a consonant of its own group -> the anusvāra (ಶಙ್ಕರ -> ಶಂಕರ); ನ್ನ್ಯ -> ಂನ್ಯ."""
    for nas, grp in _GROUPS.items():
        k = re.sub(nas + "್(?=[" + grp + "])", "ಂ", k)
    return k.replace("ನ್ನ್ಯ", "ಂನ್ಯ")


def iast_word_to_kn(word):
    """One IAST word (or hyphenated compound) -> Kannada script, letter for letter; compound hyphens are dropped
    where the next member begins with a consonant."""
    w = unicodedata.normalize("NFC", word).lower().replace("m̐", "ṁ")
    if re.search("śh|ṣh|ṛi|chh", w):                     # the gita/gita spelling (ch = च)
        k = dataset_iast_to_kn(w)
    else:
        k = _plain_iast(w)
    k = re.sub(r"-(?=[ಕ-ಹ])", "", k)
    return kannada_nasals(k)


def label_to_kn(text):
    """A short label in IAST (Adhyāya 2 — Sāṅkhya Yogaḥ, Triṣṭubh (u u I s)) -> Kannada script; numbers,
    punctuation and the meter codes in brackets are kept."""
    def conv(m):
        w = m.group(0)
        if w in KEEP_WORDS or SYMBOL.match(w):
            return w
        return NATURAL.get(w) or iast_word_to_kn(w)
    head, sep, tail = text.partition(" (")
    return WORD.sub(conv, head) + (sep + tail if sep else "")


# Words whose natural Kannada form differs from a letter-for-letter spelling (used for labels and as guidance).
NATURAL = {
    "Gītā": "ಗೀತೆ", "Māyā": "ಮಾಯೆ", "Brahman": "ಬ್ರಹ್ಮ", "Karman": "ಕರ್ಮ", "Ātman": "ಆತ್ಮ", "ātman": "ಆತ್ಮ",
    "Adhikārin": "ಅಧಿಕಾರಿ", "Yogin": "ಯೋಗಿ", "Vaamshii": "ವಾಂಶೀ", "Adhyāya": "ಅಧ್ಯಾಯ", "Itare": "ಇತರೇ",
    "Swami": "ಸ್ವಾಮಿ", "Om": "ಓಂ",
}

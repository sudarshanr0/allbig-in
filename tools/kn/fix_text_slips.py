"""One-off fix (22 Dec 2026): slips in site/data/verses.json found while putting the ślokas into Kannada script
(tools/kn/check_script.py compares every word of the word lists with the Devanagari of its verse).

  * Devanagari: in 26 places the vowel sign ि stood after a virama, typed in the order it is drawn (निश्िचतं,
    भक्ितं); it belongs after the whole cluster (निश्चितं, भक्तिं). Browsers showed a broken letter there.
  * Misspellings: श्रृ for शृ (13 forms of śru: शृणु, शृणोति ...), 1.34 श्चशुराः, 2.33 चैत्, 11.54 दृष्टुं.
  * 5.8: श्रृणवन् -> शृण्वन् (as in Vaamshii). Its IAST and word list also carried all of 5.9 (the dataset
    prints 5.8-9 together); they are cut back to 5.8, and so are the Kannada word meanings. The meaning of the
    verse stays: 5.8-9 are one sentence, and Gambhīrānanda's English (and the Kannada) render them together.
  * 10.33: the IAST began with a stray Devanagari line. 11.19: the IAST was a Devanagari half-line; it is written.
  * Word lists (IAST): wrong words, each checked against the verse.
  * Vaamshii: अनॆक (11.10) and करॊमी (5.8) had a short e / short o sign; the author confirmed अनेक, करोमी.

Run once: python3 tools/kn/fix_text_slips.py   (it checks before each change, so a second run changes nothing).
Written by Claude (Anthropic)."""
import json
import re

VP, KP = "site/data/verses.json", "site/data/kn/verses.json"
V = json.load(open(VP, encoding="utf-8"))
idx = {v["id"]: v for v in V}
K = json.load(open(KP, encoding="utf-8"))
log = []

# 1. ि after a virama -> after the cluster
MIS = re.compile(r"([\u0915-\u0939])\u094D\u093F((?:[\u0915-\u0939]\u094D)*[\u0915-\u0939])")   # consonant, virama, ि, cluster
for v in V:
    new, n = MIS.subn(lambda m: m.group(1) + "\u094D" + m.group(2) + "\u093F", v["devanagari"] or "")
    if n:
        v["devanagari"] = new
        log.append(f"{v['id']}: {n} misplaced ि")

# 2. misspellings in the Devanagari (Gita Press reads the second form)
for v in V:
    if "श्रृ" in v["devanagari"]:                    # शृणु, शृणोति, शृण्वतः (from śru): never श्रृ
        log.append(f"{v['id']}: श्रृ -> शृ")
        v["devanagari"] = v["devanagari"].replace("श्रृ", "शृ")
for vid, old, new in [("1.34", "श्चशुराः", "श्वशुराः"), ("2.33", "अथ चैत्त्वमिमं", "अथ चेत्त्वमिमं"),
                      ("11.54", "दृष्टुं", "द्रष्टुं")]:
    if old in idx[vid]["devanagari"]:
        idx[vid]["devanagari"] = idx[vid]["devanagari"].replace(old, new)
        log.append(f"{vid}: {old} -> {new}")

v = idx["5.8"]
if "श्रृणवन्" in v["devanagari"]:
    v["devanagari"] = v["devanagari"].replace("श्रृणवन्", "शृण्वन्")
    log.append("5.8: शृण्वन्")
if len(v["gloss"]) == 27 and v["gloss"][16][0] == "pralapan":
    v["gloss"] = v["gloss"][:16]
    K["5.8"]["pada"] = K["5.8"]["pada"][:16]
    v["iast"] = "\n".join(v["iast"].split("\n")[:2])
    log.append("5.8: IAST, word list and Kannada word meanings cut back to 5.8")

# 3. IAST lines
v = idx["10.33"]
first = v["iast"].split("\n")[0]
if re.search(r"[ऀ-ॿ]", first):
    v["iast"] = "\n".join(v["iast"].split("\n")[1:])
    log.append("10.33: stray Devanagari line dropped from the IAST")
v = idx["11.19"]
if re.search(r"[ऀ-ॿ]", v["iast"] or ""):
    v["iast"] = ("anādi-madhyāntam ananta-vīryam\nananta-bāhuṁ śhaśhi-sūrya-netram\n"
                 "paśhyāmi tvāṁ dīpta-hutāśha-vaktraṁ\nsva-tejasā viśhvam idaṁ tapantam")
    log.append("11.19: IAST written")

# 4. words of the word lists
WORDS = [("1.19", "abhyanunādayan", "vyanunādayan"),       # तुमुलो व्यनुनादयन्
         ("2.43", "kāmaātmānaḥ", "kāma-ātmānaḥ"),
         ("4.35", "aśheṣhāṇi", "aśheṣheṇa"),              # भूतान्यशेषेण
         ("5.26", "vimuktānām", "viyuktānām"),            # कामक्रोधवियुक्तानां
         ("8.24", "uttara-ayanam", "uttara-ayaṇam"),      # उत्तरायणम्
         ("10.3", "verseyaḥ", "yaḥ"),                     # यो मामजम्
         ("10.5", "pṛthakvidhāḥ", "pṛthak-vidhāḥ"),
         ("10.7", "avikalpena", "avikampena"),            # सोऽविकम्पेन
         ("10.18", "janaārdana", "janārdana"),
         ("12.4", "sama-buddayaḥ", "sama-buddhayaḥ"),
         ("1.26", "pitṝīn", "pitṝn"), ("1.26", "bhrātṝīn", "bhrātṝn"), ("9.25", "pitṝīn", "pitṝn"),
         ("10.29", "pitṝīṇām", "pitṝṇām"),
         ("1.1", "dhṛitarāśhtraḥ uvācha", "dhṛitarāṣhṭraḥ uvācha"),
         ("11.26", "dhṛitarāśhtrasya", "dhṛitarāṣhṭrasya"),
         ("1.20", "kapi-dwajaḥ", "kapi-dhwajaḥ"), ("2.22", "jirṇāni", "jīrṇāni"),
         ("17.11", "vidhi-driṣhṭaḥ", "vidhi-dṛiṣhṭaḥ")]
for vid, old, new in WORDS:
    for g in idx[vid]["gloss"]:
        if g[0] == old:
            g[0] = new
            log.append(f"{vid}: {old} -> {new}")

# 5. Vaamshii: a short e / short o sign where the long one is meant (the author confirmed, 22 Dec 2026)
for vid, old, new in [("11.10", "अन" + chr(0x946) + "क", "अनेक"), ("5.8", "कर" + chr(0x94A) + "मी", "करोमी")]:
    lines = idx[vid]["vaamshii"]["splitLines"]
    if any(old in l for l in lines):
        idx[vid]["vaamshii"]["splitLines"] = [l.replace(old, new) for l in lines]
        log.append(f"{vid}: Vaamshii {new}")

open(VP, "w", encoding="utf-8").write(json.dumps(V, ensure_ascii=False))          # the files' own layout
open(KP, "w", encoding="utf-8").write(json.dumps(K, ensure_ascii=False, indent=1))
print("\n".join(log) or "nothing to change")

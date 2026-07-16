#!/usr/bin/env python3
"""
allbig.in — data extraction pipeline
Parses three source works into JSON data files for the static website:
  1. Theme tags + summaries  <- BG_PROJECT_HANDOFF.md
  2. Vaamshii pronunciation  <- BG_vamshi_5X8_fonted.docx (UTF-8 text despite extension)
  3. Logical BG Q&A          <- Logical_BG_Complete.docx  (UTF-8 text despite extension)
  4. Sanskrit + IAST         <- verse.json (github.com/gita/gita, Ch13 offset corrected)

Output: site/data/verses.json, themes.json, qna.json, chapters.json
"""
import json, re, sys, os

SRC = os.environ.get("SRC_DIR", "/mnt/project")
OUT = os.environ.get("OUT_DIR", "site/data")
os.makedirs(OUT, exist_ok=True)

EXPECTED = {1:47,2:72,3:43,4:42,5:29,6:47,7:30,8:28,9:34,10:42,
            11:55,12:20,13:34,14:27,15:20,16:24,17:28,18:78}

CHAPTER_TITLES = {
 1:("Arjuna Viṣāda Yogaḥ","The Yoga Triggered by Arjuna's Depression"),
 2:("Sāṅkhya Yogaḥ","The Concise, Well-Defined Yoga"),
 3:("Karma Yogaḥ","The Yoga Attained by Action"),
 4:("Jñāna-Karma-Sannyāsa Yogaḥ","The Yoga by Knowledge"),
 5:("Karma-Sannyāsa Yogaḥ","The Yoga by Renouncing Action"),
 6:("Ātma-Saṁyama Yogaḥ","The Yoga by Meditation on the Self"),
 7:("Jñāna-Vijñāna Yogaḥ","The Yoga by Knowledge and Experience"),
 8:("Akṣara-Brahma Yogaḥ","The Yoga of the Immutable Brahman"),
 9:("Rāja-Vidyā-Rāja-Guhya Yogaḥ","The Royal Wisdom and the Royal Secret"),
 10:("Vibhūti Yogaḥ","The Yoga of Divine Glories"),
 11:("Viśvarūpa-Darśana Yogaḥ","The Vision of the Universal Form"),
 12:("Bhakti Yogaḥ","The Yoga of Devotion"),
 13:("Kṣetra-Kṣetrajña-Vibhāga Yogaḥ","The Field and the Knower of the Field"),
 14:("Guṇatraya-Vibhāga Yogaḥ","The Three Guṇas of Nature"),
 15:("Puruṣottama Yogaḥ","The Yoga of the Supreme Person"),
 16:("Daivāsura-Sampad-Vibhāga Yogaḥ","The Divine and Demonic Endowments"),
 17:("Śraddhātraya-Vibhāga Yogaḥ","The Three Kinds of Faith"),
 18:("Mokṣa-Sannyāsa Yogaḥ","The Yoga of Liberation by Renunciation"),
}

THEME_NAMES = {
 "a":"Ātma-Tattva","w":"Adhikārin","m":"Aham (māṁ-verses)","x":"Appendix",
 "q":"Arjuna's Questions","b":"Bhakti","h":"Brahman","c":"Cosmology",
 "r":"Darśana","D":"Dharma","d":"Dhyāna","u":"Ego",
 "e":"Emulative Qualities","f":"Fools","g":"Guṇa","R":"Īśvara",
 "i":"Itare","j":"Jñāna","k":"Karman","l":"Law of Karman",
 "o":"Mokṣa","s":"Sādhana","n":"Samanvaya","S":"Samatva",
 "p":"Sāṅkhya","t":"Sannyāsa-Tyāga","W":"Svabhāva","v":"Vibhūti",
 "y":"Yajña","z":"Yuddha",
}
# document order = the soul's inward pilgrimage (from the Thematic Companion)
THEME_ORDER = ["q","f","z","u","W","D","w","k","l","y","t","S","s","d","g",
               "p","b","j","a","e","m","R","v","r","c","h","o","n","i","x"]

DEV_DIGITS = {c:i for i,c in enumerate("०१२३४५६७८९")}

def dev_to_int(s):
    n = 0
    for ch in s:
        if ch in DEV_DIGITS: n = n*10 + DEV_DIGITS[ch]
    return n

# ---------------------------------------------------------------- 1. THEMES
def parse_themes():
    txt = open(f"{SRC}/BG_PROJECT_HANDOFF.md", encoding="utf-8").read()
    tags = {}
    for m in re.finditer(r"^Ch(\d+)\|(.+)$", txt, re.M):
        ch = int(m.group(1))
        for pair in m.group(2).split(","):
            v, letters = pair.split(":")
            tags[f"{ch}.{int(v)}"] = list(letters.strip())
    # theme summaries live in a fenced JSON block after the summaries heading
    sm = re.search(r"## Complete Theme Summaries.*?```json\s*(\{.*?\})\s*```",
                   txt, re.S)
    summaries = json.loads(sm.group(1)) if sm else {}
    return tags, summaries

# ---------------------------------------------------------------- 2. VAAMSHII
SPEAKER_RE = re.compile(r"(उवाच\s*$)|(^श्री\s*भ\s*उ\s*$)|(^अ\s+उ\s*$)|(^स\s+उ\s*$)")
CHANDAS_RE = re.compile(r"^\*?\s*\((.+?)\)\s*$")
FOOTER_RE  = re.compile(r"सदिति.*गीतासु")   # full colophon line, not verse 17.23
NUM_TAIL   = re.compile(r"(?:\|\|\s*)?([०-९]+)\s*\.?\s*(?:\(!!\))?\s*$")

CHANDAS_LEGEND = {"I":"Indravajrā","i":"Indravajrā","u":"Upendravajrā",
                  "U":"Upendravajrā","s":"Śālinī","?":"?"}

def expand_chandas(code):
    parts = [p for p in re.split(r"\s+", code.strip()) if p]
    if len(parts) == 1 and len(parts[0]) > 1:      # e.g. "iiii"
        parts = list(parts[0])
    names = [CHANDAS_LEGEND.get(p, p) for p in parts]
    return "Triṣṭubh (" + " ".join(parts) + ")", names

def parse_vaamshii():
    txt = open(f"{SRC}/BG_vamshi_5X8_fonted.docx", encoding="utf-8").read()
    chapters = re.split(r"^#\s+\d+(?:st|nd|rd|th)\s+adhyaya\s*$", txt, flags=re.M)
    heads = re.findall(r"^#\s+(\d+)(?:st|nd|rd|th)\s+adhyaya\s*$", txt, flags=re.M)
    out = {}
    for hd, body in zip(heads, chapters[1:]):
        ch = int(hd)
        lines = [l.strip() for l in body.split("\n")]
        lines = [l for l in lines if l]
        buf, speaker, chandas = [], None, None
        seen_first = False
        for ln in lines:
            if FOOTER_RE.search(ln): break
            if ln.startswith("# "): break          # next section header safety
            cm = CHANDAS_RE.match(ln)
            if cm and not NUM_TAIL.search(ln):
                chandas = cm.group(1); buf=[]; continue
            if SPEAKER_RE.search(ln):
                speaker = ln; continue   # keep buf: speaker can sit mid-verse (1.21, 1.28)
            m = NUM_TAIL.search(ln)
            if m:
                vnum = dev_to_int(m.group(1))
                if ch == 4 and vnum == 43: vnum = 42   # source typo: last verse of ch4
                tail_flag = "(!!)" in ln
                verse_lines = buf[-3:] + [NUM_TAIL.sub("", ln).strip()]
                verse_lines = [re.sub(r"(?<![A-Za-z])s(?![A-Za-z])", "ऽ",
                               l.replace("$", "ऽ")) for l in verse_lines]
                vid = f"{ch}.{vnum}"
                meter, note = ("Anuṣṭubh", None)
                if chandas:
                    meter, names = expand_chandas(chandas)
                    note = "Pāda meters: " + ", ".join(names)
                irregular = tail_flag or any("(!!)" in l for l in verse_lines)
                out[vid] = {
                    "splitLines": verse_lines,
                    "speaker": speaker,
                    "chandas": meter,
                    "chandasNote": note,
                    "prosodyFlag": irregular,
                }
                buf, speaker, chandas = [], None, None
                seen_first = True
            else:
                if not seen_first and ("ॐ" in ln or ln.endswith("ध्यायः")
                                       or ln.endswith("योगः")):
                    continue                       # opening refrain
                buf.append(ln)
    return out

# ---------------------------------------------------------------- 3. LOGICAL BG Q&A
def expand_refs(raw):
    """'1.38–1.44' / '5.8, 5.9' / '16.1–16.3 and 16.4' -> list of verse ids"""
    ids = []
    raw = raw.replace("–", "-").replace("—", "-").replace(" and ", ",")
    for part in raw.split(","):
        part = part.strip()
        if not part: continue
        if "-" in part:
            a, b = [p.strip() for p in part.split("-", 1)]
            c1, v1 = a.split("."); c2, v2 = b.split(".")
            if c1 == c2:
                ids += [f"{int(c1)}.{v}" for v in range(int(v1), int(v2)+1)]
            else:
                ids += [a, b]
        else:
            if "." in part:
                c, v = part.split(".")
                if int(v) == 0: v = 1            # '13.0' hidden verse -> show on X.1
                ids.append(f"{int(c)}.{int(v)}")
    seen, uniq = set(), []
    for i in ids:
        if i not in seen: seen.add(i); uniq.append(i)
    return uniq

def parse_qna():
    txt = open(f"{SRC}/Logical_BG_Complete.docx", encoding="utf-8").read()
    cantos = re.split(r"^#\s+\*\*Canto\s+(\d+)[^\n]*\*\*\s*$", txt, flags=re.M)
    entries, overviews = [], {}
    qid = 0
    for i in range(1, len(cantos), 2):
        ch = int(cantos[i]); body = cantos[i+1]
        ov = re.search(r"##\s+\*\*Overview\*\*\s*\n+(.+?)(?=\n##|\n#|\Z)", body, re.S)
        if ov: overviews[ch] = ov.group(1).strip()
        qa = re.search(r"##\s+\*\*Questions and Solutions\*\*\s*\n(.+?)(?=\n#\s|\Z)",
                       body, re.S)
        if not qa: continue
        block = qa.group(1)
        pat = re.compile(r"^\*\*([\d][\d.,\u2013\u2014\- and&]*?)\s*\*{2,4}(.+?)\*\*\s*$",
                         re.M)
        matches = list(pat.finditer(block))
        for j, m in enumerate(matches):
            start = m.end()
            end = matches[j+1].start() if j+1 < len(matches) else len(block)
            ans = block[start:end].strip()
            ans = re.sub(r"\*Om Śrī[^\n]*\*\s*$", "", ans).strip()
            qid += 1
            entries.append({
                "id": f"q{qid}",
                "canto": ch,
                "refRaw": m.group(1).strip(),
                "verseIds": expand_refs(m.group(1)),
                "question": m.group(2).strip(),
                "answer": ans,
            })
    return entries, overviews

# ---------------------------------------------------------------- 4. SANSKRIT TEXT
def parse_translations():
    """Gambirananda (EN, follows Sankara-bhasya) + Tejomayananda (HI)."""
    data = json.load(open("translation.json", encoding="utf-8"))
    vd = json.load(open("verse.json", encoding="utf-8"))
    idmap = {}
    for v in vd:
        ch, vn = v["chapter_number"], v["verse_number"]
        if ch == 13:
            if vn == 1: continue
            vn -= 1
        idmap[v["id"]] = f"{ch}.{vn}"
    out = {}
    for t in data:
        vid = idmap.get(t["verseNumber"])
        if not vid: continue
        txt = t["description"]
        txt = re.sub(r"^\s*।।[\d.\s]+।।\s*", "", txt)        # leading verse markers (incl. '1.28 1.29')
        txt = re.sub(r"^\s*-\s+", "", txt)                       # leading range dash
        txt = re.sub(r"\[(?:The\s+)?Ast\.?,?[^\]]*\]", "", txt) # editorial notes
        txt = re.sub(r"\s*-Tr\.\]?", "", txt)
        # 9.32: unclosed scholarly-apparatus bracket in source; keep the clean reading
        txt = re.sub(r"\[S\.'s construction.*?(even they reach[^\n]*)", r"\1", txt, flags=re.S)
        txt = re.sub(r"\s{2,}", " ", txt).strip()
        rec = out.setdefault(vid, {})
        if t["authorName"] == "Swami Gambirananda": rec["en"] = txt
        elif t["authorName"] == "Swami Tejomayananda": rec["hi"] = txt
    return out

def parse_sanskrit():
    data = json.load(open("verse.json", encoding="utf-8"))
    out = {}
    for v in data:
        ch, vn = v["chapter_number"], v["verse_number"]
        if ch == 13:
            if vn == 1: continue                   # phantom 'Arjuna uvācha'
            vn -= 1
        text = v["text"].strip()
        text = re.sub(r"।।\s*[\d.]+\s*।।\s*$", "", text).strip()
        # split speaker attributions onto own lines
        # pattern: (name/pronoun + speaker-verb) at start, followed by verse text
        # handles: "श्री भगवानुवाच" and "श्री भगवानुवाचमय्यावेश्य..."
        speakers = r"(श्री\s*भगवान|अर्जुन|धृतराष्ट्र|सञ्जय|भीम|अर्जुन)\s*(उवाच|आह|अवाचम्|अब्रवीत्|ऊचे?)"
        text = re.sub(speakers + r"(?=\S)", r"\1 \2\n", text)   # speaker + (non-space) → split (keep the verb — \2 was previously dropped)
        # भगवान् + उवाच sandhis to भगवानुवाच (न+उ→नु): the sign ु replaces the
        # independent उ the pattern above needs, so it never matches here — split separately.
        text = re.sub(r"(श्री\s*भगवानुवाच)(?=\S)", r"\1\n", text)
        text = re.sub(r"।(?![।\s])", "।\n", text)                     # danda mid-text -> line break
        text = re.sub(r"\n\s*\n+", "\n", text)              # collapse blank lines
        translit = v.get("transliteration", "").strip()
        translit = re.sub(r"\n\s*\n+", "\n", translit).strip()
        gloss = []
        for chunk in (v.get("word_meanings") or "").strip().split(";"):
            chunk = chunk.strip()
            if not chunk: continue
            if "\u2014" in chunk:
                w, meaning = chunk.split("\u2014", 1)
                gloss.append([w.strip(), meaning.strip()])
        if ch == 17 and vn == 23:   # dataset omits the opening OM present in Gita Press
            if not text.startswith("ॐ"): text = "ॐ " + text
            if translit and not translit.lower().startswith("o"): translit = "oṁ " + translit
        out[f"{ch}.{vn}"] = {"devanagari": text, "iast": translit, "gloss": gloss}
    return out

# ---------------------------------------------------------------- MERGE
def main():
    tags, summaries = parse_themes()
    vaamshii = parse_vaamshii()
    qna, overviews = parse_qna()
    sanskrit = parse_sanskrit()
    translations = parse_translations()
    drafted = {}
    if os.path.exists("drafted_questions.json"):
        drafted = json.load(open("drafted_questions.json", encoding="utf-8"))

    # --- validation
    errs = []
    for ch, n in EXPECTED.items():
        for v in range(1, n+1):
            vid = f"{ch}.{v}"
            if vid not in tags:     errs.append(f"no theme tag: {vid}")
            if vid not in sanskrit: errs.append(f"no sanskrit:  {vid}")
            if vid not in vaamshii: errs.append(f"no vaamshii:  {vid}")
    extra_v = [k for k in vaamshii if k not in sanskrit]
    if extra_v: errs.append(f"vaamshii extra ids: {extra_v[:20]}")
    for e in qna:
        for vid in e["verseIds"]:
            if vid not in sanskrit: errs.append(f"qna bad ref {e['refRaw']} -> {vid}")
    if errs:
        print(f"VALIDATION: {len(errs)} issues"); print("\n".join(errs[:40]))
    else:
        print("VALIDATION: clean — all 700 verses covered by all three layers")

    qna_by_verse = {}
    for e in qna:
        for vid in e["verseIds"]:
            qna_by_verse.setdefault(vid, []).append(e["id"])

    verses = []
    for ch in range(1, 19):
        for v in range(1, EXPECTED[ch]+1):
            vid = f"{ch}.{v}"
            sk = sanskrit.get(vid, {})
            vm = vaamshii.get(vid, {})
            verses.append({
                "id": vid, "chapter": ch, "verse": v,
                "devanagari": sk.get("devanagari",""),
                "iast": sk.get("iast",""),
                "gloss": sk.get("gloss", []),
                "translation": translations.get(vid, {}),
                "draftQ": drafted.get(vid),
                "themes": tags.get(vid, []),
                "vaamshii": {
                    "splitLines": vm.get("splitLines", []),
                    "speaker": vm.get("speaker"),
                    "chandas": vm.get("chandas","Anuṣṭubh"),
                    "chandasNote": vm.get("chandasNote"),
                    "prosodyFlag": vm.get("prosodyFlag", False),
                },
                "qnaIds": qna_by_verse.get(vid, []),
            })

    themes = []
    for code in THEME_ORDER:
        vids = [v["id"] for v in verses if code in v["themes"]]
        themes.append({"code": code, "name": THEME_NAMES[code],
                       "essay": summaries.get(code,""), "verseIds": vids})

    chapters = [{"n": ch, "sanskrit": CHAPTER_TITLES[ch][0],
                 "english": CHAPTER_TITLES[ch][1], "verses": EXPECTED[ch],
                 "overview": overviews.get(ch,"")} for ch in range(1,19)]

    json.dump(verses,  open(f"{OUT}/verses.json","w"),  ensure_ascii=False)
    json.dump(themes,  open(f"{OUT}/themes.json","w"),  ensure_ascii=False)
    json.dump(qna,     open(f"{OUT}/qna.json","w"),     ensure_ascii=False)
    json.dump(chapters,open(f"{OUT}/chapters.json","w"),ensure_ascii=False)
    print(f"verses: {len(verses)}  themes: {len(themes)}  "
          f"qna: {len(qna)}  chapters: {len(chapters)}")
    print(f"qna coverage: {len(qna_by_verse)} verses have commentary")

if __name__ == "__main__":
    main()

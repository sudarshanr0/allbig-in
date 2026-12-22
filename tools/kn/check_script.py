"""
Check the Kannada-script word lists against the ślokas themselves.

For every verse, each word of its word-by-word list (IAST, turned into Kannada by kn_script.iast_to_kn) should be
found in the verse's own Devanagari (turned into Kannada by kn_script.deva_to_kn). Sandhi changes the edges of a
word (samavetāḥ -> समवेता, eva -> चैव) and joins the members of a compound (pāṇḍava-anīkam -> पाण्डवानीकं), so
each member is checked on its own, and it passes when its inside (all but its first and last akṣara) is found.
With --strict, a member that begins with a consonant must be found up to its last akṣara (a first consonant
changes in sandhi only rarely: śreyaḥ -> च्छ्रेयः). What is left is printed: a wrong word in the word list (fix it in
site/data/verses.json, as tools/kn/fix_text_slips.py did), or a word the verse really writes differently.

    python3 tools/kn/check_script.py            # the words that fail
    python3 tools/kn/check_script.py --strict   # words that begin with a consonant must match up to their end
    python3 tools/kn/check_script.py --all      # also every verse's Kannada, to read through

Written by Claude (Anthropic) with the author, December 2026.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kn_script import deva_to_kn, gloss_kn, flat, match_level, AK, UNKNOWN  # noqa: E402

def main():
    verses = json.load(open("site/data/verses.json", encoding="utf-8"))
    bad = 0
    strict = "--strict" in sys.argv
    for v in verses:
        text = flat(deva_to_kn(v["devanagari"] or ""))
        if "--all" in sys.argv:
            print(v["id"], deva_to_kn(v["devanagari"] or "").replace("\n", " / "))
        for w, _m in v.get("gloss") or []:
            for part in re.split(r"[\s\-]+", gloss_kn(w, v["devanagari"] or "")):
                lv = match_level(part, text)
                need = 2 if strict and re.match(r"[\u0C95-\u0CB9]", part) else 1
                if lv >= need or len(AK.findall(flat(part))) <= 2:
                    continue
                bad += 1
                print(f"{v['id']:6} {w:28} {part:18} | {deva_to_kn(v['devanagari'] or '').replace(chr(10), ' / ')[:140]}")
    print(f"{bad} words not found in their verse", file=sys.stderr)
    if UNKNOWN:
        print("Devanagari letters with no Kannada mapping:", sorted(UNKNOWN), file=sys.stderr)


if __name__ == "__main__":
    main()

"""
Check (and apply) one batch of "roman Saṃskṛta -> Kannada script" edits to the Kannada text in site/data/kn/ui.json.

A batch (tools/kn/work/ia_batches/bNN.json) is a list of passages: {"id", "kn": the Kannada passage, "words": the
roman words left in it, "suggest": a letter-for-letter Kannada spelling of each}. The edits for it
(tools/kn/work/ia_out/bNN.json) are, for each id, {"r": [[old, new], ...], "keep": [...], "drop": [...]}:
every `old` is a piece of the passage holding a roman word (with any Kannada letters glued to it that have to
change with it), `new` is what replaces it, in Kannada script; "keep" lists words left roman on purpose; "drop"
lists brackets to delete because, once in Kannada script, they would only repeat the word before them
(" (<em>kāma</em>)" after ಕಾಮ).

    python3 tools/kn/check_iast.py BATCH OUT            # check; prints problems, exit 1 if any
    python3 tools/kn/check_iast.py BATCH OUT --apply    # also write the edited passages into site/data/kn/ui.json

Checked: every passage has an entry; each `old` is in the passage, holds a roman letter, has no HTML tag,
placeholder or entity and at most 24 Kannada letters; each `new` has no roman letters (bar English words such
as PDF); each "drop" is a bracket holding only roman words; afterwards no roman Saṃskṛta is left except the words
listed in "keep"; tags, placeholders and entities are exactly as before (bar those inside a dropped bracket).

Written by Claude (Anthropic) with the author, December 2026.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kn_iast import roman_words, KEEP_WORDS, LAT  # noqa: E402

UI = "site/data/kn/ui.json"
STRUCT = re.compile(r"<[^>]+>|\[\[\d+\]\]|&[#\w]+;")
LATIN = re.compile(f"[{LAT}]+")
KN = re.compile("[ಀ-೿]")


DROP = re.compile(rf"^ ?\((?:<em>)?[{LAT}’'\- ,]+(?:</em>)?\)$")


def apply_edits(kn, edits, drops=()):
    for d in drops:
        kn = kn.replace(d, "")
    for old, new in sorted(edits, key=lambda p: -len(p[0])):
        kn = kn.replace(old, new)
    return kn


def check(batch, out):
    problems, results = [], {}
    for item in batch:
        i, kn = str(item["id"]), item["kn"]
        e = out.get(i)
        if e is None:
            problems.append(f"{i}: no entry")
            continue
        edits, keep, drops = e.get("r", []), set(e.get("keep", [])), e.get("drop", [])
        bad = False
        for d in drops:
            if not isinstance(d, str) or d not in kn or not DROP.match(d):
                problems.append(f"{i}: a drop must be a bracket of roman words found in the passage: {d!r}")
                bad = True
        for pair in edits:
            if not (isinstance(pair, list) and len(pair) == 2 and all(isinstance(x, str) for x in pair)):
                problems.append(f"{i}: malformed pair {pair!r}")
                bad = True
                continue
            old, new = pair
            if not old or old not in kn:
                problems.append(f"{i}: old not found: {old!r}")
                bad = True
            if not LATIN.search(old):
                problems.append(f"{i}: old has no roman letter: {old!r}")
                bad = True
            if re.search(r"[<>]|\[\[|\]\]|&", old + new):
                problems.append(f"{i}: tag/placeholder/entity in a pair: {old!r} -> {new!r}")
                bad = True
            if len(KN.findall(old)) > 24:
                problems.append(f"{i}: old holds too much Kannada: {old!r}")
                bad = True
            for w in LATIN.findall(new):
                if w not in KEEP_WORDS:
                    problems.append(f"{i}: roman letters in new: {new!r}")
                    bad = True
                    break
        if bad:
            continue
        new_kn = apply_edits(kn, edits, drops)
        left = [w for w in roman_words(new_kn) if w not in keep]
        if left:
            problems.append(f"{i}: still roman: {sorted(set(left))}")
        if STRUCT.findall(new_kn) != STRUCT.findall(apply_edits(kn, [], drops)):
            problems.append(f"{i}: tags/placeholders/entities changed")
        results[i] = new_kn
    return problems, results


def main():
    bpath, opath = sys.argv[1], sys.argv[2]
    batch = json.load(open(bpath, encoding="utf-8"))
    out = json.load(open(opath, encoding="utf-8"))
    problems, results = check(batch, out)
    kept = sorted({w for e in out.values() for w in e.get("keep", [])})
    print(f"{len(batch)} passages, {sum(len(e.get('r', [])) for e in out.values())} edits, "
          f"{sum(len(e.get('drop', [])) for e in out.values())} brackets dropped; kept roman: {kept}")
    for p in problems:
        print("PROBLEM", p)
    if problems:
        sys.exit(1)
    if "--apply" in sys.argv:
        keys = json.load(open(bpath.replace(".json", ".keys.json"), encoding="utf-8"))
        raw = open(UI, encoding="utf-8").read()
        table = json.loads(raw)
        n = 0
        for item in batch:
            k = keys[str(item["id"])]
            if table.get(k) == item["kn"] and results[str(item["id"])] != item["kn"]:
                table[k] = results[str(item["id"])]
                n += 1
        open(UI, "w", encoding="utf-8").write(json.dumps(table, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
        print(f"applied {n} passages to {UI}")
    print("OK")


if __name__ == "__main__":
    main()

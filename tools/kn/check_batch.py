"""Check a batch of Kannada translations against its English batch.
Usage: python3 tools/kn/check_batch.py BATCH.json OUT.json
BATCH.json: [{"key": English, "page": ...}, ...]   OUT.json: {English: Kannada, ...}
Reports: missing keys, extra keys, HTML tags that differ, [[n]] placeholders that differ, Kannada with no Kannada letters.
Exit code 0 when everything passes. Written by Claude (Anthropic), December 2026."""
import json, re, sys
from collections import Counter

TAG = re.compile(r"<\s*(/?)\s*([a-zA-Z0-9]+)([^>]*)>")
HREF = re.compile(r'href="([^"]*)"')
PH = re.compile(r"\[\[\d+\]\]")
KN = re.compile(r"[ಀ-೿]")


def tags(s):
    return Counter((m.group(1), m.group(2).lower()) for m in TAG.finditer(s))


def main(batch_path, out_path):
    batch = [x["key"] for x in json.load(open(batch_path, encoding="utf-8"))]
    out = json.load(open(out_path, encoding="utf-8"))
    problems = []
    for k in batch:
        if k not in out:
            problems.append(("missing", k[:80]))
            continue
        v = out[k]
        if not isinstance(v, str) or not v.strip():
            problems.append(("empty", k[:80]))
            continue
        if tags(k) != tags(v):
            problems.append(("tags differ", k[:80]))
        if sorted(HREF.findall(k)) != sorted(HREF.findall(v)):
            problems.append(("links differ", k[:80]))
        if sorted(PH.findall(k)) != sorted(PH.findall(v)):
            problems.append(("placeholders differ", k[:80]))
        if v != k and not KN.search(v):
            problems.append(("no Kannada letters", k[:80]))
    extra = set(out) - set(batch)
    for k in extra:
        problems.append(("extra key (not in batch)", k[:80]))
    for p in problems:
        print(f"{p[0]}: {p[1]}")
    print(f"{len(batch)} keys, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))

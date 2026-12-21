"""Check a batch of Kannada verse meanings.  Usage: python3 tools/kn/check_verses.py BATCH.json OUT.json
BATCH: [{"id","devanagari","iast","words":[...]}]   OUT: {"id": {"artha": str, "pada": [str, ...]}}
Checks: every id present; artha has Kannada; pada has one non-empty Kannada item per word. Written by Claude, Dec 2026."""
import json, re, sys
KN = re.compile(r"[ಀ-೿]")
batch = json.load(open(sys.argv[1], encoding="utf-8"))
out = json.load(open(sys.argv[2], encoding="utf-8"))
probs = []
for v in batch:
    e = out.get(v["id"])
    if not isinstance(e, dict):
        probs.append(f'{v["id"]}: missing'); continue
    if not isinstance(e.get("artha"), str) or not KN.search(e["artha"]):
        probs.append(f'{v["id"]}: artha missing or not Kannada')
    p = e.get("pada")
    if not isinstance(p, list) or len(p) != len(v["words"]):
        probs.append(f'{v["id"]}: pada has {len(p) if isinstance(p, list) else "no"} items, words = {len(v["words"])}')
    elif any(not isinstance(x, str) or not KN.search(x) for x in p):
        probs.append(f'{v["id"]}: a pada item is empty or not Kannada')
for k in set(out) - {v["id"] for v in batch}:
    probs.append(f"{k}: extra id")
print("\n".join(probs)); print(f"{len(batch)} verses, {len(probs)} problems")
sys.exit(1 if probs else 0)

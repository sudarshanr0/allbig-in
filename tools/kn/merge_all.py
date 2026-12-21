"""Merge translated batches into site/data/kn/ui.json. Entries already in ui.json win (they are the fixed labels or
the author's own corrections); only new keys are added.  Usage: python3 tools/kn/merge_all.py OUT_DIR/b*.json"""
import json, sys
path = "site/data/kn/ui.json"
ui = json.load(open(path, encoding="utf-8"))
added = 0
for f in sys.argv[1:]:
    for k, v in json.load(open(f, encoding="utf-8")).items():
        if k not in ui and isinstance(v, str) and v.strip():
            ui[k] = v
            added += 1
json.dump(dict(sorted(ui.items(), key=lambda kv: kv[0].lower())), open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"added {added}; ui.json now has {len(ui)} entries")

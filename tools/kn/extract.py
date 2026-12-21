"""List the English units on the built Gita pages (dist/) that have no Kannada yet in site/data/kn/ui.json.
Run after `python3 build.py`:  python3 tools/kn/extract.py [--all] > units.json
Prints a JSON object {key: {"count": pages it appears on, "example": a page}}. Written by Claude, Dec 2026."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from kn_i18n import units_of, gita_pages, load_table
table = {} if "--all" in sys.argv else load_table("site/data/kn/ui.json")
seen = {}
for f in sorted(gita_pages("dist")):
    src = open(f, encoding="utf-8").read()
    for a, b, k, nums in units_of(src):
        if k in table:
            continue
        e = seen.setdefault(k, {"count": 0, "example": os.path.relpath(f, "dist")})
        e["count"] += 1
json.dump(seen, sys.stdout, ensure_ascii=False, indent=1)

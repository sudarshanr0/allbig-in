"""Merge part files OUT.p1.json, OUT.p2.json ... into OUT.json.  Usage: python3 tools/kn/merge_parts.py OUT.json"""
import glob, json, sys
out = sys.argv[1]
merged = {}
for p in sorted(glob.glob(out[:-5] + ".p*.json"), key=lambda s: int(s.rsplit(".p", 1)[1][:-5])):
    merged.update(json.load(open(p, encoding="utf-8")))
json.dump(merged, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(merged), "entries ->", out)

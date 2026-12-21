"""One-off fix (Dec 2026): in a few verses the romanised text (iast) and word list (gloss) from the open gita/gita
dataset carry half-lines of the neighbouring verse. The Devanagari (Gita Press) is right; this realigns iast and gloss
to it, and does the same to the Kannada word meanings in site/data/kn/verses.json (keyed the same way).
Run once: python3 tools/kn/fix_verse_spills.py   (refuses to run twice). Written by Claude (Anthropic)."""
import json, sys
VP, KP = "site/data/verses.json", "site/data/kn/verses.json"
raw = open(VP, encoding="utf-8").read()
V = json.loads(raw); idx = {a["id"]: a for a in V}
K = json.load(open(KP, encoding="utf-8"))
if len(idx["1.5"]["gloss"]) == 11:
    sys.exit("already fixed")
L = lambda i: idx[i]["iast"].split("\n")
def setl(i, lines): idx[i]["iast"] = "\n".join(l.strip() for l in lines if l.strip())

def move(a, b, k, lines_a, at):
    """Move gloss/pada items a[k:] and iast lines a[lines_a:] into b at position `at`."""
    g, p = idx[a]["gloss"][k:], K[a]["pada"][k:]
    idx[a]["gloss"] = idx[a]["gloss"][:k]; K[a]["pada"] = K[a]["pada"][:k]
    idx[b]["gloss"][at:at] = g; K[b]["pada"][at:at] = p
    la, lb = L(a), L(b)
    setl(a, la[:lines_a]); setl(b, lb[:at] + la[lines_a:] + lb[at:])

def drop(a, k, lines_a, b=None):
    """a[k:] duplicates b: drop it from a; give b the clean iast lines from a."""
    la = L(a)
    idx[a]["gloss"] = idx[a]["gloss"][:k]; K[a]["pada"] = K[a]["pada"][:k]
    setl(a, la[:lines_a])
    if b: setl(b, la[lines_a:])

move("1.27", "1.28", 7, 1, 1)      # kṛpayā … abravīt belongs to 1.28 (after "arjuna uvāca", as in the Devanagari)
move("1.26", "1.27", 14, 2, 0)     # śvaśurān … api belongs to 1.27
move("1.20", "1.21", 10, 2, 1)     # hṛṣīkeśaṃ … mahīpate belongs to 1.21
move("1.5", "1.6", 11, 2, 0)       # yudhāmanyuś … vīryavān belongs to 1.6
for a, b, k in [("2.42", "2.43", 11), ("4.29", "4.30", 13), ("5.27", "5.28", 14), ("16.15", None, 14),
                ("18.36", "18.37", 13)]:
    drop(a, k, 2, b)
drop("11.26", 19, 4)
idx["11.27"]["iast"] = "vaktrāṇi te tvaramāṇā viśhanti\ndanṣhṭrā-karālāni bhayānakāni\nkechid vilagnā daśhanāntareṣhu\nsandṛiśhyante chūrṇitair uttamāṅgaiḥ"
# 12.3 carries all of 12.4; 12.4's own list lacks sanniyamya and te
g3, p3 = idx["12.3"]["gloss"], K["12.3"]["pada"]
idx["12.4"]["gloss"].insert(0, g3[12]); K["12.4"]["pada"].insert(0, p3[12])
idx["12.4"]["gloss"].insert(4, g3[16]); K["12.4"]["pada"].insert(4, p3[16])
drop("12.3", 12, 2, "12.4")

json.dump(K, open(KP, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
out = json.dumps(V, ensure_ascii=False)
open(VP, "w", encoding="utf-8").write(out)
print("fixed")

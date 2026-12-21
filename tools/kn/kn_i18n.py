"""
English -> Kannada layer for the Bhagavad Gita pages of allbig.in (not Matrka Pitha, which has its own switch,
and not nv.allbig.in).

How it works
  build.py writes every page in English as before. Afterwards, apply_dir() walks the built Gita pages, finds each
  "unit" of English (the inside of a paragraph, heading, list item, button, table cell ... or a run of inline text),
  and looks it up in site/data/kn/ui.json. When a Kannada version is there, the unit becomes
      <span class="l-en">English</span><span class="l-kn" lang="kn">Kannada</span>
  and the English | ಕನ್ನಡ switch in the header shows one or the other (CSS in style.css, html[data-lang="kn"]).

  The keys of ui.json are the English units themselves, with whitespace collapsed and every number replaced by
  a placeholder [[0]], [[1]] ... so "verse 12" on one page and "verse 47" on another share one entry. The
  Kannada must keep the same placeholders (and the same HTML tags and links).

  Left in English on purpose: Sanskrit and Hindi (anything with lang="sa..." or lang="hi"), Swami Gambhiranandas
  translation (.trans-en), the word-by-word glosses (.gloss), scripts and styles.

Used by build.py (apply_dir) and by tools/kn/extract.py (units_of, to list what still needs translating).
Written by Claude (Anthropic) with the author, December 2026.
"""
import html as _html
import json
import os
import re
from html.parser import HTMLParser

INLINE = {"a", "em", "strong", "i", "b", "br", "sup", "sub", "small", "abbr", "cite", "span", "code", "kbd",
          "img", "mark", "u", "s", "q", "time", "wbr", "bdi", "bdo", "label"}
VOID = {"br", "img", "hr", "meta", "link", "input", "wbr", "source", "area", "base", "col", "embed", "param", "track"}
SKIP_TAGS = {"script", "style", "head", "title", "svg", "noscript", "pre", "textarea", "select", "option", "template"}
CONTAINERS = {"nav"}  # never one unit as a whole: each link (and each bit of text) inside is its own unit
CONTAINER_CLASSES = {"chips", "crumbs", "vnav", "footlinks"}
SKIP_CLASSES = {"trans-en", "gloss", "iast", "devanagari-full", "paadas", "verse-num-dev", "vbox", "wordmark",
                "l-en", "l-kn", "hi-text", "no-kn"}
NUM = re.compile(r"(?<![\w#])\d+(?:[.:]\d+)*")
LATIN = re.compile(r"[A-Za-z]")


class Node:
    __slots__ = ("tag", "attrs", "s0", "s1", "e0", "e1", "kids", "parent")

    def __init__(self, tag, attrs, s0, s1, parent):
        self.tag, self.attrs, self.s0, self.s1, self.parent = tag, dict(attrs), s0, s1, parent
        self.e0 = self.e1 = None
        self.kids = []  # Node or (text_start, text_end)


class _P(HTMLParser):
    def __init__(self, src):
        super().__init__(convert_charrefs=False)
        self.src = src
        self.lines = [0]
        for m in re.finditer("\n", src):
            self.lines.append(m.end())
        self.root = Node("#root", [], 0, 0, None)
        self.stack = [self.root]

    def off(self):
        l, c = self.getpos()
        return self.lines[l - 1] + c

    def handle_starttag(self, tag, attrs):
        s0 = self.off()
        s1 = s0 + len(self.get_starttag_text())
        n = Node(tag, attrs, s0, s1, self.stack[-1])
        self.stack[-1].kids.append(n)
        if tag in VOID:
            n.e0 = n.e1 = s1
        else:
            self.stack.append(n)

    def handle_startendtag(self, tag, attrs):
        s0 = self.off()
        s1 = s0 + len(self.get_starttag_text())
        n = Node(tag, attrs, s0, s1, self.stack[-1])
        n.e0 = n.e1 = s1
        self.stack[-1].kids.append(n)

    def handle_endtag(self, tag):
        e0 = self.off()
        e1 = self.src.index(">", e0) + 1
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                for n in self.stack[i:]:
                    n.e0, n.e1 = (e0, e1) if n is self.stack[i] else (e0, e0)
                del self.stack[i:]
                return

    def _text(self, n):
        s = self.off()
        kids = self.stack[-1].kids
        if kids and isinstance(kids[-1], tuple) and kids[-1][1] == s:   # join text split at an entity (&#x27; ...)
            kids[-1] = (kids[-1][0], s + n)
        else:
            kids.append((s, s + n))

    def handle_data(self, d): self._text(len(d))
    def handle_entityref(self, name): self._text(len(name) + 2)
    def handle_charref(self, name): self._text(len(name) + 3)


def parse(src):
    p = _P(src)
    p.feed(src)
    p.close()
    for n in p.stack[1:]:
        n.e0 = n.e1 = len(src)
    return p.root


def _skipped(n):
    if n.tag in SKIP_TAGS:
        return True
    lang = (n.attrs.get("lang") or "").lower()
    if lang.startswith("sa") or lang.startswith("hi"):
        return True
    cls = set((n.attrs.get("class") or "").split())
    return bool(cls & SKIP_CLASSES)


def _container(n):
    return n.tag in CONTAINERS or bool(set((n.attrs.get("class") or "").split()) & CONTAINER_CLASSES)


def _is_block(n):
    if isinstance(n, tuple):
        return False
    if n.tag not in INLINE:
        return True
    return any(_is_block(k) for k in n.kids)


def _eng(items, src):
    """True when the items (nodes or text spans) contain English words outside Sanskrit/Hindi/skipped parts."""
    for k in items:
        if isinstance(k, tuple):
            if LATIN.search(_html.unescape(src[k[0]:k[1]])):
                return True
        elif not _skipped(k) and _eng(k.kids, src):
            return True
    return False


def _units(n, out, src):
    """Collect (start, end) spans of translatable units under node n."""
    if isinstance(n, tuple) or _skipped(n):
        return
    blocks = [k for k in n.kids if _is_block(k)]
    cont = _container(n)
    if n.tag != "#root" and not cont and not blocks and n.tag not in INLINE:
        if _eng(n.kids, src):
            out.append((n.s1, n.e0))
        return
    run = []

    def flush():
        if run and _eng(run, src):
            if cont:
                for k in run:
                    if isinstance(k, tuple):
                        if _eng([k], src):
                            out.append(k)
                    elif not _skipped(k) and _eng(k.kids, src):
                        out.append((k.s1, k.e0))
            else:
                a = run[0][0] if isinstance(run[0], tuple) else run[0].s0
                b = run[-1][1] if isinstance(run[-1], tuple) else run[-1].e1
                out.append((a, b))
        run.clear()

    for k in n.kids:
        if _is_block(k):
            flush()
            _units(k, out, src)
        else:
            run.append(k)
    flush()


def _clean(s):
    return re.sub(r"\s+", " ", s).strip()


def key_of(fragment):
    """English fragment -> (key, numbers). Numbers become [[0]], [[1]] ..."""
    nums = []

    def rep(m):
        nums.append(m.group(0))
        return f"[[{len(nums) - 1}]]"
    return NUM.sub(rep, _clean(fragment)), nums


def _plain(fragment):
    return _html.unescape(re.sub(r"<[^>]+>", " ", fragment))


def units_of(src):
    """[(start, end, key, numbers)] for every unit with English words in it."""
    root = parse(src)
    spans = []
    _units(root, spans, src)
    res = []
    for a, b in spans:
        frag = src[a:b]
        k, nums = key_of(frag)
        if k:
            res.append((a, b, k, nums))
    return res


def fill(kn, nums):
    return re.sub(r"\[\[(\d+)\]\]", lambda m: nums[int(m.group(1))] if int(m.group(1)) < len(nums) else m.group(0), kn)


def apply(src, table):
    out, pos, n = [], 0, 0
    for a, b, k, nums in units_of(src):
        kn = table.get(k)
        if not kn or kn == k:
            continue
        frag = src[a:b]
        lead = frag[:len(frag) - len(frag.lstrip())]
        trail = frag[len(frag.rstrip()):]
        out.append(src[pos:a])
        out.append(f'{lead}<span class="l-en">{frag.strip()}</span><span class="l-kn" lang="kn">{fill(kn, nums)}</span>{trail}')
        pos = b
        n += 1
    out.append(src[pos:])
    return "".join(out), n


def gita_pages(dist):
    for d, _, fs in os.walk(dist):
        rel = os.path.relpath(d, dist)
        if rel.startswith("maatrika-peetha") or rel.startswith("downloads"):
            continue
        for f in fs:
            if f.endswith(".html"):
                yield os.path.join(d, f)


def load_table(path):
    if not os.path.exists(path):
        return {}
    t = json.load(open(path, encoding="utf-8"))
    return {k: v for k, v in t.items() if isinstance(v, str) and v.strip()}


def apply_dir(dist, table_path):
    table = load_table(table_path)
    files = units = 0
    for f in gita_pages(dist):
        src = open(f, encoding="utf-8").read()
        new, n = apply(src, table)
        if n:
            open(f, "w", encoding="utf-8").write(new)
            files += 1
            units += n
    return files, units

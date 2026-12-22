#!/usr/bin/env python3
"""
allbig.in — static site generator (phase 1.5)
Reads site/data/*.json and writes a fully pre-rendered site to dist/:
  /                          home
  /verse/2.47/               one real page per verse (700)
  /chapter/2/                18 chapter pages
  /chapters/  /themes/  /theme/j/  /qna/  /pronunciation/  /about/
  /search/                   client-side search (loads /search-index.json)
  /sitemap.xml  /robots.txt  /404.html
Every page has title, meta description, canonical URL, Open Graph tags,
and JSON-LD structured data. No dependencies — pure Python 3.

Usage:  python3 build.py            (outputs to dist/)
        SITE_URL=https://allbig.in python3 build.py
"""
import json, os, re, shutil, html, hashlib, unicodedata, sys
sys.path.insert(0, "tools/kn")
from kn_script import gloss_kn   # a word of the word-by-word list in Kannada script (Kannada mode)
from kn_iast import label_to_kn  # a Saṃskṛta label (a meter name) in Kannada script (Kannada mode)

DATA = "site/data"
DIST = os.environ.get("DIST_DIR", "dist")
SITE = os.environ.get("SITE_URL", "https://allbig.in").rstrip("/")
# sister site: Nava Vaibhavam (~/Documents/navavaibhavam), the author's book of uncommon Saṃskṛta words
NAVA_URL = os.environ.get("NAVA_URL", "https://nv.allbig.in").rstrip("/")
# content hash for cache-busting: /css/style.css is cached for 7 days (see
# _headers below), so without a version query the CDN and browsers can keep
# serving a stale copy for up to a week after a CSS change ships.
CSS_VER = hashlib.md5(open("site/css/style.css", "rb").read()).hexdigest()[:8]

verses   = json.load(open(f"{DATA}/verses.json"))
themes   = json.load(open(f"{DATA}/themes.json"))
getreal  = json.load(open(f"{DATA}/getreal.json"))
qna      = json.load(open(f"{DATA}/qna.json"))
chapters = json.load(open(f"{DATA}/chapters.json"))
vmap = {v["id"]: v for v in verses}
tmap = {t["code"]: t for t in themes}
gmap = {b["code"]: b for b in getreal}
qmap = {q["id"]: q for q in qna}

# reverse map: verse id -> list of Get Real bucket codes it appears in
vgmap = {}
for _b in getreal:
    for _vid in _b["verseIds"]:
        vgmap.setdefault(_vid, []).append(_b["code"])
cmap = {c["n"]: c for c in chapters}
# fresh Kannada meanings of the verses (artha) and of each word (pada), drafted from the Sanskrit; see tools/kn/VERSE_STYLE.md
vkn = json.load(open(f"{DATA}/kn/verses.json", encoding="utf-8")) if os.path.exists(f"{DATA}/kn/verses.json") else {}
maatrika = json.load(open(f"{DATA}/maatrika.json", encoding="utf-8")) if os.path.exists(f"{DATA}/maatrika.json") else None
if maatrika and os.path.exists(f"{DATA}/maatrika_kannada_pages.json"):
    _kp = json.load(open(f"{DATA}/maatrika_kannada_pages.json"))
    for _d in maatrika["devatas"]: _d["pdf_kn_page"] = _kp.get(str(_d["n"]))
if maatrika and os.path.exists(f"{DATA}/maatrika_devanagari_pages.json"):
    _dp = json.load(open(f"{DATA}/maatrika_devanagari_pages.json"))
    for _d in maatrika["devatas"]: _d["pdf_dev_page"] = _dp.get(str(_d["n"]))

DEV = "०१२३४५६७८९"
todev = lambda n: "".join(DEV[int(d)] for d in str(n))
esc = html.escape

def md(s):
    s = esc(s or "")
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
    return "".join(f"<p>{p.strip()}</p>" for p in re.split(r"\n\n+", s) if p.strip())

SPEAKER_LINES = {"अर्जुन", "अर्जुन उवाच", "धृतराष्ट्र उवाच", "श्री भगवानुवाच",
                  "संजय उवाच", "सञ्जय", "सञ्जय उवाच"}

def snippet(v):
    first = next((l.strip() for l in (v["devanagari"] or "").split("\n")
                  if l.strip() and l.strip() not in SPEAKER_LINES), "")
    return first[:60] + ("…" if len(first) > 60 else "")

def qmd(s):
    """A Q&A question: escaped, with *word* shown in italics."""
    return re.sub(r"\*([^*]+?)\*", r"<em>\1</em>", esc(s or ""))

def meta_desc(text, limit=158):
    t = re.sub(r"\s+", " ", re.sub(r"[*#]", "", text or "")).strip()
    return esc(t[:limit].rsplit(" ", 1)[0] + "…" if len(t) > limit else t)

# ---------------------------------------------------------------- shell
NAV_KN = {"Adhyāyas": "ಅಧ್ಯಾಯಗಳು", "Themes": "ವಿಷಯಗಳು", "Get Real": "ಜೀವನದಲ್ಲಿ ಗೀತೆ", "Q&amp;A": "ಪ್ರಶ್ನೋತ್ತರ",
          "Index": "ಸೂಚಿ", "Chanting": "ಪಠಣ", "Mātṛkā Pīṭha": "ಮಾತೃಕಾ ಪೀಠ", "Books": "ಪುಸ್ತಕಗಳು",
          "Reading Room": "ವಾಚನಾಲಯ", "Help &amp; FAQ": "ಸಹಾಯ", "Help": "ಸಹಾಯ", "About": "ನಮ್ಮ ಬಗ್ಗೆ",
          "Special chandas": "ವಿಶೇಷ ಛಂದಸ್ಸುಗಳು", "Comments": "ಅಭಿಪ್ರಾಯಗಳು",
          "Nava Vaibhavam ↗": "ನವವೈಭವಮ್ ↗"}
FOOT_EN = ('<p>Three works, one text: <em>Vaamshii</em> (pronunciation) · <em>The Thematic Companion to the Bhagavad Gītā</em> · <em>Q&amp;A with KnA</em> — by Sudarshan Ravi.</p>',
           '<p class="footnote">🔇 Audio recitation is planned for phase two. Gītā verse numbering follows the Gita Press (Gorakhpur) edition. Everything on this site is free. On Gītā verse pages, use the ← → arrow keys to move between verses.</p>')
FOOT_KN = ('<p>ಮೂರು ಕೃತಿಗಳು, ಒಂದು ಗ್ರಂಥ: <em>ವಾಂಶೀ</em> (ಉಚ್ಚಾರಣೆ) · <em>The Thematic Companion to the Bhagavad Gītā</em> (ಭಗವದ್ಗೀತೆಯ ವಿಷಯಾನುಸಾರ ಸಂಕಲನ) · <em>Q&amp;A with KnA</em> (ಪ್ರಶ್ನೋತ್ತರ) — ಸುದರ್ಶನ ರವಿ.</p>',
           '<p class="footnote">🔇 ಧ್ವನಿ ಪಠಣ ಎರಡನೇ ಹಂತದಲ್ಲಿ ಬರಲಿದೆ. ಗೀತಾ ಶ್ಲೋಕಗಳ ಸಂಖ್ಯಾಕ್ರಮ ಗೀತಾ ಪ್ರೆಸ್ (ಗೋರಖಪುರ) ಆವೃತ್ತಿಯನ್ನು ಅನುಸರಿಸುತ್ತದೆ. ಈ ಜಾಲತಾಣದಲ್ಲಿ ಎಲ್ಲವೂ ಉಚಿತ. ಗೀತಾ ಶ್ಲೋಕ ಪುಟಗಳಲ್ಲಿ ← → ಬಾಣದ ಕೀಲಿಗಳಿಂದ ಹಿಂದಿನ/ಮುಂದಿನ ಶ್ಲೋಕಕ್ಕೆ ಹೋಗಬಹುದು.</p>')

def visit_box(api, site, label, label_kn=None):
    """Small box counter for the footer: this site's page views as digit tiles, and all three sites together.
    The same code is in allbig-in/build.py and navavaibhavam/build.py; the counts live at nv.allbig.in/api/hits."""
    return ('''<div class="vbox" id="vbox" hidden>
  <div class="vb-l">''' + (('<span class="l-en">Visits to ' + label + '</span><span class="l-kn" lang="kn">' + label_kn + '</span>') if label_kn else ('Visits to ' + label)) + '''</div>
  <div class="vb-d" aria-live="polite"></div>
  <div class="vb-s"></div>
</div>
<style>
.vbox{display:inline-block;margin:6px 0 12px;padding:10px 14px 9px;border:1px solid rgba(128,128,128,.45);border-radius:10px;background:rgba(128,128,128,.08);text-align:center}
.vbox[hidden]{display:none}
.vb-l{font-size:12px;letter-spacing:.06em;text-transform:uppercase;opacity:.8;margin-bottom:6px}
.vb-d{display:flex;gap:3px;justify-content:center}
.vb-d span{display:inline-block;min-width:20px;padding:3px 0;border-radius:4px;background:#1b1b1b;color:#f4c66b;font:600 18px/1.2 ui-monospace,Menlo,Consolas,monospace;box-shadow:inset 0 -2px 0 rgba(255,255,255,.08)}
.vb-s{font-size:12px;opacity:.75;margin-top:6px}
</style>
<script>
fetch("''' + api + '''/api/hits?site=''' + site + '''",{method:"POST"}).then(function(r){return r.json();}).then(function(d){
  if(!d||!d.n)return;
  var b=document.getElementById("vbox"),s=String(d.n);while(s.length<6)s="0"+s;
  b.querySelector(".vb-d").innerHTML=s.split("").map(function(c){return "<span>"+c+"</span>";}).join("");
  b.querySelector(".vb-d").setAttribute("aria-label",d.n+" visits");
  if(d.all){var t=(d.all.gita||0)+(d.all.matrika||0)+(d.all.nava||0);
    var tt=t.toLocaleString("en-IN");
    b.querySelector(".vb-s").innerHTML=''' + ("'<span class=\"l-en\">All three sites together: '+tt+'</span><span class=\"l-kn\" lang=\"kn\">ಮೂರೂ ತಾಣಗಳು ಒಟ್ಟು: '+tt+'</span>'" if label_kn else "'All three sites together: '+tt") + ''';}
  b.hidden=false;
}).catch(function(){});
</script>''')


# English | ಕನ್ನಡ switch for the Gītā pages (Mātṛkā Pīṭha keeps its own switch, remembered separately).
# The Kannada text itself is added after the build by tools/kn/kn_i18n.py from site/data/kn/ui.json.
BG_LANG_HEAD = ('<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+Kannada:wght@400;600&amp;display=swap" rel="stylesheet">\n'
                '<script>try{if(localStorage.getItem("bgLang")==="kn"){var r=document.documentElement;'
                'r.setAttribute("data-lang","kn");r.lang="kn";}}catch(e){}</script>')
BG_LANG_TOGGLE = ('<div class="mp-lang bg-lang no-kn" role="group" aria-label="Language · ಭಾಷೆ">'
                  '<button type="button" data-l="en">English</button><button type="button" data-l="kn" lang="kn">ಕನ್ನಡ</button></div>')
BG_LANG_JS = """<script>(function(){
  var root=document.documentElement;
  var PH={"Search verse, word, theme…":"ಶ್ಲೋಕ, ಪದ, ವಿಷಯ ಹುಡುಕಿ…",
          "Search a verse (2.47), a word, or a theme…":"ಶ್ಲೋಕ (2.47), ಪದ ಅಥವಾ ವಿಷಯವನ್ನು ಹುಡುಕಿ…"};
  function sync(){
    var kn=root.getAttribute("data-lang")==="kn";
    document.querySelectorAll(".bg-lang button").forEach(function(b){b.setAttribute("aria-pressed",String((b.dataset.l==="kn")===kn));});
    root.lang=kn?"kn":"en";
    document.querySelectorAll("input[placeholder]").forEach(function(i){
      if(!i.dataset.phEn)i.dataset.phEn=i.placeholder;
      i.placeholder=kn&&PH[i.dataset.phEn]?PH[i.dataset.phEn]:i.dataset.phEn;});}
  document.querySelectorAll(".bg-lang button").forEach(function(b){
    b.addEventListener("click",function(){
      if(b.dataset.l==="kn")root.setAttribute("data-lang","kn");else root.removeAttribute("data-lang");
      try{localStorage.setItem("bgLang",b.dataset.l);}catch(e){}
      sync();});});
  sync();})();</script>"""

def page(*, path, title, desc, body, jsonld=None, active="", head_extra="", i18n=False):
    url = SITE + path
    L = (lambda en: T(en, NAV_KN.get(en, en))) if i18n else (lambda en: en)
    nav = lambda href, label, key: (
        f'<a href="{href}"{" style=color:var(--krishna)" if key==active else ""}>{L(label)}</a>')
    foot = ("".join(f'<div class="l-en">{e}</div><div class="l-kn" lang="kn">{k}</div>' for e, k in zip(FOOT_EN, FOOT_KN))
            if i18n else "".join(FOOT_EN))
    fl = lambda href, label: f'<a href="{href}">{L(label)}</a>'
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    # visit counter (nv.allbig.in/api/hits): the Mātṛkā Pīṭha pages are counted apart from the Gītā pages
    hit_site, hit_label = ("matrika", "Mātṛkā Pīṭha") if path.startswith("/maatrika-peetha/") else ("gita", "allbig.in")
    vbox = visit_box(NAVA_URL, hit_site, hit_label,
                     None if path.startswith("/maatrika-peetha/") else "allbig.in ಭೇಟಿಗಳು")
    gita = not path.startswith("/maatrika-peetha/")
    if gita:
        head_extra = BG_LANG_HEAD + "\n" + head_extra
    lang_toggle = BG_LANG_TOGGLE if gita else ""
    lang_js = BG_LANG_JS if gita else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="color-scheme" content="light dark">
<title>{esc(title)}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="allbig.in">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+Devanagari:wght@400;500;600&amp;family=Gentium+Book+Plus:ital,wght@0,400;0,700;1,400&amp;family=Inter:wght@400;500;600&amp;display=swap" rel="stylesheet">
<link rel="stylesheet" href="/css/style.{CSS_VER}.css">
<link rel="icon" type="image/png" sizes="32x32" href="/icons/favicon-32.png">
<link rel="icon" type="image/png" sizes="192x192" href="/icons/icon-192.png">
<link rel="apple-touch-icon" href="/icons/apple-touch-icon.png">
<meta name="theme-color" content="#FBFAF6" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#141311" media="(prefers-color-scheme: dark)">
{ld}
{head_extra}
</head>
<body>
<div id="loadbar" aria-hidden="true"></div>
<header class="topbar">
  <a href="/" class="wordmark"><span class="om">ॐ</span> allbig<span class="tld">.in</span></a>
  <nav class="nav">
    {nav("/chapters/","Adhyāyas","chapters")}
    {nav("/themes/","Themes","themes")}
    {nav("/get-real/","Get Real","getreal")}
    {nav("/qna/","Q&amp;A","qna")}
    {nav("/verses-index/","Index","index")}
    {nav("/pronunciation/","Chanting","pron")}
    {nav("/maatrika-peetha/","Mātṛkā Pīṭha","maatrika")}
    {nav(NAVA_URL + "/","Nava Vaibhavam ↗","nava")}
    {nav("/buy/","Books","buy")}
    {nav("/reading-room/","Reading Room","reading")}
    {nav("/help/","Help &amp; FAQ","help")}
    {nav("/about/","About","about")}
  </nav>
  {lang_toggle}
  <form class="navsearch" action="/search/" method="get">
    <input type="search" name="q" placeholder="Search verse, word, theme…" aria-label="Search">
  </form>
</header>
<main>
{body}
</main>
<footer class="footer">
  <div class="footer-inner">
    {foot}
    {vbox}
    <p class="footnote footlinks">{fl("/chapters/","Adhyāyas")} · {fl("/themes/","Themes")} · {fl("/get-real/","Get Real")} · {fl("/qna/","Q&amp;A")} · {fl("/pronunciation/","Chanting")} · {fl("/buy/","Books")} · {fl("/maatrika-peetha/","Mātṛkā Pīṭha")} · <a href="{NAVA_URL}/">Nava Vaibhavam ↗</a> · {fl("/chandas/","Special chandas")} · {fl("/reading-room/","Reading Room")} · {fl("/help/","Help")} · {fl("/comments/","Comments")} · {fl("/about/","About")}</p>
  </div>
</footer>
<script>
(function(){{
  var bar=document.getElementById("loadbar");
  document.addEventListener("click",function(e){{
    var a=e.target.closest("a");
    if(!a||a.target==="_blank"||a.href.indexOf("mailto:")===0)return;
    if(a.origin===location.origin)bar.classList.add("on");
  }});
  window.addEventListener("pageshow",function(){{bar.classList.remove("on");}});
}})();
</script>
{lang_js}
</body>
</html>"""

def write(path, content):
    full = os.path.join(DIST, path.lstrip("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, "w", encoding="utf-8").write(content)

# ---------------------------------------------------------------- pages
def _home_maatrika():
    """Home-page section introducing the Mātṛkā Pīṭha book (Pañcāśat Pīṭha Rahasyam)."""
    if not maatrika: return ""
    strip = "".join(f'<a href="/maatrika-peetha/{d["slug"]}/" title="{esc(d["names_iast"])}">{esc(to_deva(d["akshara"]))}</a>'
                    for d in maatrika["devatas"])
    return f"""
    <div class="panel home-mp">
      <a class="home-mp-img" href="/maatrika-peetha/"><img src="/maatrika-peetha/img/cover.jpg" width="401" height="496" loading="lazy" alt="Cover of Pañcāśat Pīṭha Rahasyam"></a>
      <div>
        <div class="panel-head"><h2>Beyond the Gītā: the goddesses of the alphabet</h2><span class="from">Pañcāśat Pīṭha Rahasyam</span></div>
        <p>Before a verse can be chanted well, its letters must be. <a href="/maatrika-peetha/"><em>Pañcāśat Pīṭha Rahasyam</em></a> gathers the prayers to the <strong>Mātṛkā goddesses</strong> — one presiding over each of the fifty-one Saṃskṛta letters, from अ to क्ष — the yoginīs who, in the yoga of the cakras, sit on the petals of the six lotuses along the spine. Each letter has its own page: the goddess's names and bīja, her dhyāna drawing, and the verses on her pīṭha — readable in Kannada or Devanagari, with both books free to download.</p>
        <nav class="home-mp-strip" aria-label="The 51 letters">{strip}</nav>
        <p class="home-mp-actions"><a class="mp-btn" href="/maatrika-peetha/">Explore the 51 letters →</a> <a class="mp-btn ghost" href="/maatrika-peetha/#why">Why recite them?</a></p>
      </div>
    </div>"""

def _home_nava():
    """Home-page panel for the sister site, Nava Vaibhavam (navavaibhavam.allbig.in)."""
    return f"""
    <div class="panel home-mp home-nv">
      <a class="home-mp-img" href="{NAVA_URL}/"><img src="/img/navavaibhavam-cover.jpg" width="317" height="528" loading="lazy" alt="Cover of Nava Vaibhavam"></a>
      <div>
        <div class="panel-head"><h2>Beyond the Gītā: Saṃskṛta for today</h2><span class="from">Nava Vaibhavam · sister site</span></div>
        <p>Saṃskṛta is not only for scripture. <a href="{NAVA_URL}/"><em>Nava Vaibhavam</em></a> (<span lang="sa">नववैभवम्</span>), by the same author, gathers 750 uncommon, unsung words in 150 <em>Daapas</em> — in each, a dhātu, a pratyaya, an avyaya or viśeṣaṇa, a nāmapada and a kriyāpada — used in sentences about the life we live today, with new words coined where Saṃskṛta has none. Its sister site has every Daapa free to read, an English → Saṃskṛta finder, a new word every morning, and all the dhātus of Pāṇini's Dhātupāṭha grouped by meaning, so that roots of like meaning can be found together.</p>
        <p class="home-mp-actions"><a class="mp-btn" href="{NAVA_URL}/">Visit Nava Vaibhavam ↗</a> <a class="mp-btn ghost" href="{NAVA_URL}/dhatu/">Dhātus by meaning ↗</a></p>
      </div>
    </div>"""

def build_home():
    lenses = f"""
  <div class="lenses">
    <a class="lens" href="/pronunciation/">
      <div class="lens-dev">वांशी</div>
      <h3>Pronunciation — Vaamshii</h3>
      <p>Every shloka split into chant-ready syllable groups, sandhis resolved, chandas identified. Master this and any anuṣṭubh grantha opens up.</p>
    </a>
    <a class="lens" href="/themes/">
      <div class="lens-dev">सूत्र</div>
      <h3>Themes — 30 threads</h3>
      <p>All 700 verses arranged along the soul's inward pilgrimage: from Arjuna's questions to mokṣa and the great synthesis.</p>
    </a>
    <a class="lens" href="/get-real/">
      <div class="lens-dev">जीवन</div>
      <h3>Get Real — {len(getreal)} of life's departments</h3>
      <p>The Gītā on money, work, death, family, sex, fear and the rest — its verses sorted into the plain compartments your actual life is divided into.</p>
    </a>
    <a class="lens" href="/qna/">
      <div class="lens-dev">अर्थ</div>
      <h3>Meaning — Q&A with KnA</h3>
      <p>{len(qna)} questions and solutions: apparent contradictions, grammatical puzzles and philosophical tensions, resolved by reasoning.</p>
    </a>
    <a class="lens lens-mp" href="/maatrika-peetha/">
      <div class="lens-dev">मातृका</div>
      <h3>Mātṛkā Pīṭha — the 51 letter-goddesses</h3>
      <p>The goddesses of every letter from अ to क्ष — names, bīja, dhyāna and verses, in Kannada or Devanagari, for clear pronunciation.</p>
    </a>
    <a class="lens lens-nv" href="{NAVA_URL}/">
      <div class="lens-dev">नववैभवम्</div>
      <h3>Nava Vaibhavam — uncommon Saṃskṛta words ↗</h3>
      <p>The sister site: 150 Daapas of rare and unsung words for the life we live today, an English → Saṃskṛta finder, and every dhātu grouped by meaning.</p>
    </a>
  </div>"""
    grid = "".join(
        f'<a class="chaptile" href="/chapter/{c["n"]}/"><div class="n">{c["n"]} · {todev(c["n"])}</div>'
        f'<div class="t">{esc(c["sanskrit"])}</div><div class="te">{esc(c["english"])}</div></a>' for c in chapters)
    body = f"""
    <div class="hero">
      <div class="invocation">ॐ श्री परमात्मने नमः</div>
      <h1>The Bhagavad Gītā — text, sound, and meaning</h1>
      <p class="sub">Read every shloka, learn to chant it, and follow the reasoning — 700 verses, three lenses, free.</p>
      <form class="bigsearch" action="/search/" method="get">
        <input type="search" name="q" placeholder="Search a verse (2.47), a word, or a theme…" aria-label="Search the Gītā">
        <button type="submit">Search</button>
      </form>
    </div>
    {lenses}
    <div class="panel purpose">
      <div class="panel-head"><h2>Why this site exists</h2></div>
      <p>People from every section of society — every class, background, language and upbringing — are thirsting to learn the Bhagavad Gītā. But Samskṛtam can get messy, with its sandhis, samāsas and chandas, and many refrain from even making the effort for fear of mispronouncing it. And once the sounds are mastered, a second wall appears: verses that seem to contradict one another, grammatical forms that look irregular, philosophical claims that invite counter-questions.</p>
      <p>This site is one author's answer to both walls, built from three books and offered free. <a href="/pronunciation/"><em>Vaamshii</em></a> dissolves the fear of mispronunciation — every shloka split into chant-ready groups, tested on students from ages 8 to 80, most of whom recited correctly at the very first try. <a href="/themes/">The <em>Thematic Companion</em></a> rearranges all 700 verses into thirty threads, so the Gītā's scattered teachings on any one subject can be read as a single continuous argument. And <a href="/qna/"><em>Q&amp;A with KnA</em></a> refuses to let a single difficulty pass unexamined — wherever a verse seemed to contradict another, the difficulty was written down rather than smoothed over, and an answer sought through grammar, etymology and reasoning.</p>
      <p>It is offered not as a commentary to compete with the great ācāryas, but as a companion — for the sceptic who cannot pray until he has first understood, and for the believer who wishes his faith to be able to withstand a question.</p>
    </div>
    {_home_maatrika()}
    {_home_nava()}
    <div class="section-label">Browse by adhyāya</div>
    <div class="chapgrid">{grid}</div>
    <script>
    (function(){{var h=location.hash;if(!h)return;
      var m=h.match(/^#\\/(verse|chapter|theme)\\/([\\w.]+)/);
      if(m)location.replace("/"+m[1]+"/"+m[2]+"/");
      else if(/^#\\/(themes|qna|pronunciation|about|chapters)/.test(h))
        location.replace("/"+h.slice(2).split("/")[0]+"/");
      else if(h.indexOf("#/search/")===0)
        location.replace("/search/?q="+h.slice(9));}})();
    </script>"""
    jsonld = {"@context":"https://schema.org","@type":"WebSite","name":"allbig.in",
              "url":SITE,"description":"The Bhagavad Gītā in three lenses: pronunciation, themes, meaning.",
              "potentialAction":{"@type":"SearchAction",
                "target":{"@type":"EntryPoint","urlTemplate":SITE+"/search/?q={search_term_string}"},
                "query-input":"required name=search_term_string"}}
    write("index.html", page(path="/", title="allbig.in — The Bhagavad Gītā: text, sound, and meaning",
        desc="All 700 verses of the Bhagavad Gītā in three lenses: Vaamshii pronunciation splits with chandas, 30 thematic threads, and the Q&A with KnA commentary. Free.",
        body=body, jsonld=jsonld))

def kn_label(s):
    """A Saṃskṛta label written in IAST (a meter name): IAST in English mode, Kannada script in Kannada mode."""
    return f'<span class="l-en">{esc(s)}</span><span class="l-kn" lang="sa-Knda">{esc(label_to_kn(s))}</span>'

def build_chapters_index():
    rows = "".join(
        f'<a class="chaptile" href="/chapter/{c["n"]}/"><div class="n">Adhyāya {c["n"]}</div>'
        f'<div class="t">{esc(c["sanskrit"])}<br>{esc(c["english"])} · {c["verses"]} verses</div></a>'
        for c in chapters)
    body = f'<div class="prose"><h1>The eighteen adhyāyas</h1></div><div class="chapgrid" style="grid-template-columns:repeat(auto-fill,minmax(240px,1fr))">{rows}</div>'
    write("chapters/index.html", page(path="/chapters/", title="The eighteen adhyāyas — allbig.in",
        desc="Browse all 18 chapters of the Bhagavad Gītā with Sanskrit titles, English titles and verse counts.",
        body=body, active="chapters"))

def build_chapter(c):
    n = c["n"]
    rows = []
    for v in (x for x in verses if x["chapter"] == n):
        badges = ""
        if v["qnaIds"]:
            badges += '<span class="dot q" title="has commentary"></span>'
        if v["vaamshii"]["chandas"] != "Anuṣṭubh":
            badges += f'<span class="chip meter" style="font-size:11px;padding:2px 8px">{kn_label(v["vaamshii"]["chandas"].split(" ")[0])}</span>'
        rows.append(f'<a class="chap-verse-row" href="/verse/{v["id"]}/"><span class="vid">{v["id"]}</span>'
                    f'<span class="dev-snippet">{esc(snippet(v))}</span><span class="row-badges">{badges}</span></a>')
    prev = f'<a href="/chapter/{n-1}/">← Adhyāya {n-1}</a>' if n > 1 else ""
    nxt  = f'<a href="/chapter/{n+1}/">Adhyāya {n+1} →</a>' if n < 18 else ""
    ov = f'<div class="panel" style="margin-top:18px"><div class="panel-head"><h2>Overview</h2><span class="from">from <em>Q&amp;A with KnA</em></span></div>{md(c["overview"])}</div>' if c["overview"] else ""
    body = f"""
    <div class="crumbs"><a href="/chapters/">Adhyāyas</a> / {n}
      <span class="spacer"></span><span class="vnav">{prev}{nxt}</span></div>
    <div class="prose">
      <h1>Adhyāya {n} — {esc(c["sanskrit"])}</h1>
      <p class="empty-note">{esc(c["english"])} · {c["verses"]} verses</p>
      {ov}
    </div>
    <div class="section-label">Verses</div>
    {''.join(rows)}"""
    desc = meta_desc(c["overview"] or f'{c["english"]} — all {c["verses"]} verses with pronunciation, themes and commentary.')
    write(f"chapter/{n}/index.html", page(path=f"/chapter/{n}/",
        title=f'Adhyāya {n} — {c["sanskrit"]} — allbig.in', desc=desc, body=body, active="chapters"))

def _dual_trans(en, kn):
    """Gambhīrānanda's English in English mode; the fresh Kannada meaning (from the Sanskrit) in Kannada mode."""
    p = f'<p class="trans-en">{esc(en)}</p>'
    return f'<div class="l-en">{p}</div><div class="l-kn" lang="kn"><p class="trans-kn">{esc(kn)}</p></div>' if kn else p

def build_verse(v):
    vid = v["id"]; c = cmap[v["chapter"]]
    idx = verses.index(v)
    prev = verses[idx-1] if idx > 0 else None
    nxt  = verses[idx+1] if idx < len(verses)-1 else None
    theme_chips = "".join(f'<a class="chip" href="/theme/{t}/">{esc(tmap[t]["name"])}</a>'
                          for t in v["themes"] if t in tmap)
    getreal_chips = "".join(f'<a class="chip" href="/real/{code}/">{esc(gmap[code]["name"])}</a>'
                            for code in vgmap.get(v["id"], []))
    paadas = "".join(
        '<div class="paada">' + esc(l).replace("(!!)",
        '<span class="flag" title="prosody or grammar transgression in the original text — not a Vaamshii error">(!!)</span>') + "</div>"
        for l in v["vaamshii"]["splitLines"])
    tr = v.get("translation") or {}
    kv = vkn.get(vid) or {}
    trans = ""
    if tr.get("en"):
        hi = (f'<details class="hi-details"><summary><span lang="hi">हिन्दी अनुवाद</span> — Swami Tejomayānanda</summary>'
              f'<p class="hi-text" lang="hi">{esc(tr["hi"])}</p></details>') if tr.get("hi") else ""
        trans = f"""
    <div class="panel">
      <div class="panel-head"><h2>Translation</h2><span class="from">Swami Gambhīrānanda · follows Śaṅkara-bhāṣya</span></div>
      {_dual_trans(tr["en"], kv.get("artha"))}
      {hi}
    </div>"""
    gloss = ""
    if v["gloss"]:
        kp = kv.get("pada") if len(kv.get("pada") or []) == len(v["gloss"]) else None
        rows = "".join(f'<div class="gloss-row"><span class="gw"><span class="l-en">{esc(w)}</span>'
                       f'<span class="l-kn" lang="sa-Knda">{esc(gloss_kn(w, v["devanagari"]))}</span></span><span class="gm">'
                       + (f'<span class="l-en">{esc(m)}</span><span class="l-kn" lang="kn">{esc(kp[i])}</span>' if kp else esc(m))
                       + '</span></div>' for i, (w, m) in enumerate(v["gloss"]))
        gloss = f"""
    <div class="panel">
      <div class="panel-head"><h2>Word by word</h2><span class="from">padārtha</span></div>
      <div class="gloss">{rows}</div>
    </div>"""
    if v["qnaIds"]:
        qhtml = "".join(
            f'<div class="qna-entry"><div class="qna-q"><span class="ref">{esc(qmap[q]["refRaw"])}</span>{qmd(qmap[q]["question"])}</div>'
            f'<div class="qna-a">{md(qmap[q]["answer"])}</div></div>' for q in v["qnaIds"])
    elif v.get("draftQ") and tr.get("en"):
        qhtml = (f'<div class="qna-entry"><div class="qna-q"><span class="ref">{v["id"]}</span>{esc(v["draftQ"])}</div>'
                 f'<div class="qna-a">{_dual_trans(tr["en"], kv.get("artha"))}</div>'
                 f'<div class="note">The verse itself, in Swami Gambhīrānanda\'s rendering, is the answer. For reasoned solutions to knotty verses, browse <a href="/qna/">the Q&amp;A index</a>.</div></div>')
    else:
        qhtml = (f'<p class="empty-note">Browse <a href="/qna/">the full Q&amp;A index</a> or read this adhyāya\'s <a href="/chapter/{v["chapter"]}/">overview</a>.</p>')
    meter = f'<span class="chip meter">{kn_label(v["vaamshii"]["chandas"])}</span>'
    flag = ('<span class="chip flagged" title="The original text itself transgresses prosody or Paninian grammar here">(!!) irregular in source</span>'
            if v["vaamshii"]["prosodyFlag"] else "")
    speaker = f'<div class="speaker">{esc(v["vaamshii"]["speaker"])}</div>' if v["vaamshii"]["speaker"] else ""
    cnote = f'<div class="note">{esc(v["vaamshii"]["chandasNote"])} — I = Indravajrā, u = Upendravajrā, s = Śālinī pāda</div>' if v["vaamshii"]["chandasNote"] else ""
    body = f"""
    <div class="crumbs">
      <a href="/chapters/">Adhyāyas</a> / <a href="/chapter/{v["chapter"]}/">{esc(c["sanskrit"])}</a> / verse {v["verse"]}
      <span class="spacer"></span>
      <span class="vnav">
        {f'<a href="/verse/{prev["id"]}/" rel="prev">← {prev["id"]}</a>' if prev else ''}
        {f'<a href="/verse/{nxt["id"]}/" rel="next">{nxt["id"]} →</a>' if nxt else ''}
      </span>
    </div>
    <div class="panel">
      <div class="panel-head"><h2>Mūla — the verse</h2><span class="from">Gita Press numbering</span></div>
      <div class="devanagari-full" lang="sa">{esc(v["devanagari"])}</div>
      {f'<div class="iast l-en" lang="sa-Latn">{esc(v["iast"])}</div>' if v["iast"] else ''}
      <div class="chips">{meter}{flag}</div>
    </div>
    {trans}
    <div class="panel">
      <div class="panel-head"><h2>Pronunciation — Vaamshii</h2><span class="from">from <em>Vaamshii</em></span></div>
      <div class="vaamshii-block"><div class="vaamshii-rule"></div>
        <div class="paadas" lang="sa">{speaker}{paadas}
          <div class="verse-num-dev">॥ {todev(v["verse"])} ॥</div>
        </div></div>
      {cnote}
      <div class="note">Read each split group as one breath-unit; hyphens join pādas kept whole for the meter or a compound word. Symbols: # upadhmānīya (visarga before p/ph), % jihvāmūlīya (visarga before k/kh), ऽ avagraha (an elided a). <a href="/pronunciation/">Full method →</a></div>
    </div>
    {gloss}
    <div class="panel">
      <div class="panel-head"><h2>Themes</h2><span class="from">from <em>The Thematic Companion to the Bhagavad Gītā</em></span></div>
      <div class="chips">{theme_chips or '<span class="empty-note">untagged</span>'}</div>
    </div>
    {f'''<div class="panel">
      <div class="panel-head"><h2>Get Real</h2><span class="from">where this verse touches your life</span></div>
      <div class="chips">{getreal_chips}</div>
    </div>''' if getreal_chips else ''}
    <div class="panel">
      <div class="panel-head"><h2>Meaning — Questions &amp; Solutions</h2><span class="from">from <em>Q&amp;A with KnA</em></span></div>
      {qhtml}
    </div>
    <script>
    document.addEventListener("keydown",function(e){{
      if(e.target.tagName==="INPUT"||e.metaKey||e.ctrlKey||e.altKey)return;
      if(e.key==="ArrowLeft"){{var a=document.querySelector('a[rel="prev"]');if(a)location.href=a.href;}}
      if(e.key==="ArrowRight"){{var a=document.querySelector('a[rel="next"]');if(a)location.href=a.href;}}
    }});
    </script>"""
    first_q = qmap[v["qnaIds"][0]]["question"] if v["qnaIds"] else ""
    desc = meta_desc(f'Bhagavad Gītā {vid}: {v["iast"].splitlines()[0] if v["iast"] else ""} — '
                     f'{v["vaamshii"]["chandas"]} meter, themes: {", ".join(tmap[t]["name"] for t in v["themes"] if t in tmap)}. {first_q}')
    jsonld = {"@context":"https://schema.org","@type":"Article",
              "headline":f"Bhagavad Gītā {vid}","inLanguage":["sa","en"],
              "isPartOf":{"@type":"Book","name":"Bhagavad Gītā"},
              "url":f"{SITE}/verse/{vid}/"}
    write(f"verse/{vid}/index.html", page(path=f"/verse/{vid}/",
        title=f"BG {vid} — {c['sanskrit']} — allbig.in", desc=desc, body=body, jsonld=jsonld))

def build_themes_index():
    cards = "".join(f'<a class="themecard" href="/theme/{t["code"]}/"><div class="tn">{esc(t["name"])}</div>'
                    f'<div class="tc">{len(t["verseIds"])} verses</div></a>' for t in themes)
    flow = f'<span class="pilgrimage-arrow" aria-hidden="true">→</span>'.join(
        f'<a href="/theme/{t["code"]}/">{esc(t["name"])}</a>' for t in themes)
    seq_paras = [
        "The sequence of the thirty themes is not alphabetical, nor is it based on the chapters of the Gītā. It follows, as closely as a linear sequence can, the soul's own inward pilgrimage as the Gītā describes it.",
        "The journey begins with Arjuna's Questions — the voice of the seeker in crisis, the doubting human heart that makes the teaching necessary. It moves through Fools (what the unawakened looks like, so we may recognize these qualities in ourselves), through Yuddha (the outer battle that is also the inner battle), through Ego (the root of the human problem), Svabhāva (the raw material of the path), Dharma (duty as the entry to the path), Adhikārin (who is fit to receive the teaching), Karman and Law of Karma (the mechanics of action and its consequences), Yajña (how action is transformed into offering), Sannyāsa–Tyāga (the inner renunciation that transforms action), Samatva (equanimity as the definition and fruit of yoga), Sādhana (the practical disciplines), Dhyāna (meditation as the central inward practice), Guṇa and Sāṅkhya (the analytical framework of nature's constitution).",
        "From this foundation in analysis and practice, the journey rises to the devotional (Bhakti), the knowledge dimension (Jñāna), the experience of the Self (Ātma-Tattva), the portrait of the one who has realized it (Emulative Qualities), the direct encounter with the Divine (the Māṁ-Verses), the Lord as personal sovereign (Īśvara), His glories in the world (Vibhūti), His overwhelming universal presence (Darśana).",
        "The final arc moves from the depths of cosmic structure (Cosmology) to the Absolute (Brahman) to the peace of Liberation (Mokṣa), and closes with Samanvaya — the great synthesis that reconciles all paths — and then Itare and Appendix, which hold the context, the narrative, and the frame within which all of this has been spoken.",
    ]
    seq_html = "".join(f"<p>{esc(p)}</p>" for p in seq_paras)
    body = f"""
    <div class="prose"><h1>Thirty threads through seven hundred verses</h1>
      <p class="empty-note">Ordered not alphabetically but along the soul's inward pilgrimage — from the seeker's crisis to the great synthesis. Many verses live in more than one thread.</p></div>
    <div class="themegrid" style="margin-top:22px">{cards}</div>
    <div class="panel pilgrimage" style="margin-top:32px">
      <div class="panel-head"><h2>The logic of the sequence</h2><span class="from">from <em>The Thematic Companion to the Bhagavad Gītā</em> — preface</span></div>
      <div class="pilgrimage-flow">{flow}</div>
      {seq_html}
    </div>"""
    write("themes/index.html", page(path="/themes/", title="Thirty themes of the Bhagavad Gītā — allbig.in",
        desc="All 700 verses of the Gītā arranged into 30 thematic threads following the soul's inward pilgrimage — from Arjuna's questions to mokṣa.",
        body=body, active="themes"))

def build_theme(t, i):
    prev = themes[i-1] if i > 0 else None
    nxt  = themes[i+1] if i < len(themes)-1 else None
    tiles = "".join(f'<a class="vtile" href="/verse/{vid}/">{vid}</a>' for vid in t["verseIds"])
    body = f"""
    <div class="crumbs"><a href="/themes/">Themes</a> / {esc(t["name"])}
      <span class="spacer"></span><span class="vnav">
      {f'<a href="/theme/{prev["code"]}/">← {esc(prev["name"])}</a>' if prev else ''}
      {f'<a href="/theme/{nxt["code"]}/">{esc(nxt["name"])} →</a>' if nxt else ''}</span></div>
    <div class="prose"><h1>{esc(t["name"])}</h1>
      <p class="empty-note">{len(t["verseIds"])} verses</p>
      <div class="panel essay" style="margin-top:18px">{md(t["essay"])}</div></div>
    <div class="section-label">Verses in this thread</div>
    <div class="verselist">{tiles}</div>"""
    write(f'theme/{t["code"]}/index.html', page(path=f'/theme/{t["code"]}/',
        title=f'{t["name"]} — theme — allbig.in', desc=meta_desc(t["essay"]),
        body=body, active="themes"))

def build_getreal_index():
    cards = "".join(
        f'<a class="themecard" href="/real/{b["code"]}/"><div class="tn">{esc(b["name"])}</div>'
        f'<div class="tc">{esc(b["tag"])}</div></a>' for b in getreal)
    body = f"""
    <div class="prose"><h1>Get Real — the Gītā, department by department</h1>
      <p class="empty-note">The same seven hundred verses, sorted this time not by philosophy but by the plain compartments your life is actually divided into — money, work, death, family, fear, the body. Pick the one that is pressing on you today. Many verses belong to more than one department, because life does not keep its problems apart either.</p></div>
    <div class="themegrid" style="margin-top:22px">{cards}</div>
    <div class="panel" style="margin-top:32px">
      <div class="panel-head"><h2>Why a second arrangement</h2></div>
      <p>The <a href="/themes/">thirty Themes</a> follow the soul's inward pilgrimage — the long ascent from Arjuna's crisis to the great synthesis. That is the Gītā read as a spiritual journey. But the Gītā is also, relentlessly, a practical book: it was spoken to a working man in the middle of the worst day of his job, and it has something exact to say about money, about your boss, about what to eat, about dying. <em>Get Real</em> is that second reading — the Gītā met exactly where you stand, in the ordinary departments of a life. Nothing here is watered down; each verse links back to its full text, pronunciation and commentary.</p>
      <p class="empty-note">The essays and the choice of verses in Get Real were drafted with Claude, an AI model made by Anthropic, and reviewed and approved by the author. See <a href="/about/#claude">About</a>.</p>
    </div>"""
    write("get-real/index.html", page(path="/get-real/",
        title="Get Real — the Bhagavad Gītā on money, work, death & daily life — allbig.in",
        desc="The Bhagavad Gītā sorted into the plain departments of everyday life — money, career, death, family, fear, the body, pleasure and purpose — verse by verse.",
        body=body, active="getreal"))

def build_getreal_bucket(b, i):
    prev = getreal[i-1] if i > 0 else None
    nxt  = getreal[i+1] if i < len(getreal)-1 else None
    tiles = "".join(f'<a class="vtile" href="/verse/{vid}/">{vid}</a>' for vid in b["verseIds"])
    body = f"""
    <div class="crumbs"><a href="/get-real/">Get Real</a> / {esc(b["name"])}
      <span class="spacer"></span><span class="vnav">
      {f'<a href="/real/{prev["code"]}/">← {esc(prev["name"])}</a>' if prev else ''}
      {f'<a href="/real/{nxt["code"]}/">{esc(nxt["name"])} →</a>' if nxt else ''}</span></div>
    <div class="prose"><h1>{esc(b["name"])}</h1>
      <p class="empty-note">{esc(b["tag"])} · {len(b["verseIds"])} verses</p>
      <div class="panel essay" style="margin-top:18px">{md(b["essay"])}</div></div>
    <div class="section-label">Verses for this part of life</div>
    <div class="verselist">{tiles}</div>"""
    write(f'real/{b["code"]}/index.html', page(path=f'/real/{b["code"]}/',
        title=f'{b["name"]} — the Gītā on {b["tag"]} — allbig.in', desc=meta_desc(b["essay"]),
        body=body, active="getreal"))

def build_qna_index():
    by = {}
    for q in qna: by.setdefault(q["canto"], []).append(q)
    sections = ""
    for ch in sorted(by):
        c = cmap[ch]
        items = "".join(f'<a class="chap-verse-row" href="/verse/{q["verseIds"][0]}/">'
                        f'<span class="vid">{esc(q["refRaw"])}</span>'
                        f'<span style="font-family:var(--lat)">{qmd(q["question"])}</span></a>' for q in by[ch])
        sections += f'<div class="section-label">Canto {ch} — {esc(c["english"])}</div>{items}'
    body = f"""
    <div class="prose"><h1>Questions and solutions</h1>
      <p class="empty-note">{len(qna)} questions across the eighteen cantos — apparent contradictions, grammatical irregularities and philosophical tensions, each resolved through reasoned analysis. Click any question to read the answer on its verse page. For spoken explorations, watch the <a href="https://youtube.com/playlist?list=PL0dc88ntkcreFtdwwYsj8cXLEXHCEBKOn" target="_blank" rel="noopener">Discussions on the BG</a> playlist.</p></div>
    {sections}"""
    write("qna/index.html", page(path="/qna/", title="Questions and solutions — Q&A with KnA — allbig.in",
        desc=f"{len(qna)} questions on the Bhagavad Gītā — contradictions, grammar puzzles and philosophical tensions, resolved through reasoned Advaita analysis.",
        body=body, active="qna"))

def build_static_pages():
    pron = """
    <div class="prose">
      <h1>Learning to chant with Vaamshii</h1>
      <p><em>Vaamshii</em> (Sudarshan Ravi, 2024) is an aid to accurate pronunciation of the Bhagavad Gītā. Every shloka is split — deliberately "unnaturally" — into groups optimized for reading aloud, with all sandhis carried out and the chandas identified. Master these 700 and you can chant any anuṣṭubh-metered grantha.</p>
      <h2>How to read the splits</h2>
      <ul>
        <li>Each verse appears as a quartet of pāda lines (the author's <em>maṇisraj</em> style) — recite each line independently, then join them into a congruent whole.</li>
        <li>A hyphen joins pādas that must be recited together, either to protect the chandas or because they form one compound word (samasta-pada).</li>
        <li><strong>#</strong> marks the upadhmānīya — a visarga before p/ph, pronounced like "f".</li>
        <li><strong>%</strong> marks the jihvāmūlīya — a visarga before k/kh, pronounced "hkh" (like the guttural in Persian or Arabic).</li>
        <li><strong>ऽ</strong> marks the avagraha — a placeholder for an elided "a". (The printed book renders it as $ or s owing to font constraints; the website uses the proper Devanagari sign.)</li>
        <li><strong>(!!)</strong> marks a place where the original text itself breaks a rule of prosody or Paninian grammar — these are not Vaamshii errors.</li>
      </ul>
      <h2>Chandas</h2>
      <p>About 650 of the 700 shlokas are in anuṣṭubh chandas and can all be sung to one tune. The remaining ~50 are triṣṭubh-family meters — Indravajrā (I), Upendravajrā (u), Upajāti, Śālinī (s) — noted per pāda on each verse page.</p>
      <h2>Video tutorials</h2>
      <p>The Samskrta Nandini playlists walk through the method adhyāya by adhyāya:</p>
      <ul class="yt-list">
        <li>▶ <a href="https://youtube.com/playlist?list=PL0dc88ntkcreg7MEpxvjZ9LsPPF14wp7-" target="_blank" rel="noopener">All adhyāyas</a></li>
        <li>▶ <a href="https://youtube.com/playlist?list=PL0dc88ntkcrdFomiMs-5lodJ6n39Xotpe" target="_blank" rel="noopener">Introduction</a></li>
        <li>▶ <a href="https://youtube.com/playlist?list=PL0dc88ntkcrfZm5RreuEZH421wuztpMXf" target="_blank" rel="noopener">Practice</a></li>
        <li>▶ <a href="https://youtube.com/playlist?list=PL0dc88ntkcreFtdwwYsj8cXLEXHCEBKOn" target="_blank" rel="noopener">Discussions on the Bhagavad Gītā</a> — beyond pronunciation, into the meaning</li>
      </ul>
      <p>Browse the <a href="/chandas/">special-chandas filter</a> — every non-anuṣṭubh verse, filterable by meter.</p>
      <h2>Beyond the Gītā: the alphabet goddesses</h2>
      <p>Clear pronunciation begins with the letters themselves. <a href="/maatrika-peetha/"><em>Pañcāśat Pīṭha Rahasyam</em></a> gives the prayers invoking the Mātṛkā goddesses who preside over each of the fifty-one Saṃskṛta letters — ಅ to ಕ್ಷ — transliterated into Kannada script, one letter per page.</p>\n      <p class="empty-note">🔇 Synced audio recitation on each verse page is planned for phase two.</p>
    </div>"""
    write("pronunciation/index.html", page(path="/pronunciation/",
        title="Learning to chant with Vaamshii — allbig.in",
        desc="How to read Vaamshii syllable splits: sandhi resolution, upadhmānīya, jihvāmūlīya, avagraha, and the chandas of the Gītā — with video tutorials.",
        body=pron, active="pron"))

    about = """
    <div class="prose">
      <h1>About allbig.in</h1>
      <p><strong>All-BG</strong> — the whole Bhagavad Gītā, in three lenses, on one page per verse. The name says the intention: nothing gated, nothing abridged, all seven hundred shlokas with their sound, their structure and their meaning together.</p>

      <h2>About the name "allbig"</h2>
      <p>allbig.in reads first as <strong>All-BG</strong> — all of the Bhagavad Gītā. But the name carries a second, deeper reading, and it is the one the site is really named for.</p>
      <p><em>Brahman</em>, the Sanskrit word for the Absolute, comes from the root <em>bṛh</em> — to grow, to expand, to become vast. Brahman is, quite literally, <strong>the Big</strong>, the Vast, that which has no boundary beyond which something else begins. The Upaniṣadic declaration <em>sarvaṃ khalvidaṃ brahma</em> — "all this, verily, is Brahman" (Chāndogya Upaniṣad 3.14.1) — is the Vedāntic seed of the name: not that Brahman is somewhere, containing the world, but that everything experienced <em>is</em> that one Vastness, seen through name and form.</p>
      <p>The Gītā says the same thing twice, in its own voice. In the seventh adhyāya, Śrī Kṛṣṇa describes the rare <em>mahātmā</em> who, after many births, finally understands and surrenders, declaring <em><a href="/verse/7.19/">vāsudevaḥ sarvam iti</a></em> — "Vāsudeva is all this" (7.19). And in the thirteenth, Brahman — the object of true knowledge — is described through its own all-pervading form: <em><a href="/verse/13.13/">sarvataḥ pāṇipādaṃ tat sarvato'kṣiśiromukham</a></em> — "with hands and feet everywhere, eyes and heads and faces everywhere, ears everywhere in the world, it stands pervading all" (13.13).</p>
      <p><strong>allbig</strong>, then, is a small pun carrying a large claim: all-BG and "all is Big" collapse into the same sentence — <em>sarvam brahma</em>, all is Brahman, all is God. The site's own name is a one-line Advaita; everything on it — the sound, the structure, the reasoning — is offered as commentary on that single line. (More on why the reasoning here works from within Advaita specifically: <a href="/help/">Help &amp; FAQ → Why Advaita?</a>)</p>

      <h2>The conviction behind it</h2>
      <p>The Bhagavad Gītā is one of the three foundations on which the philosophy of Sanātana Dharma stands — the other two being the Brahma-sūtras and the Upaniṣads. It is a Smṛti text derived in the spirit of the Vedas, worthy of securing into memory, magical in its sounds — a simple, eloquent text that marries spiritualism with materialism. Samskṛtam being a phonetic language, its correct pronunciation is held to carry a therapeutic strength of its own; the conviction of these works is that properly recited and properly understood, the Gītā can propel people out of their miseries and enhance their spiritual growth.</p>

      <h2>The three works</h2>
      <ul>
        <li><strong>Sound</strong> — <em>Vaamshii: An aid to accurate pronunciation of the Bhagavad Gita</em> (2024). Inspired by the Vedic style of recitation, every shloka is split into chant-ready groups with sandhis resolved and chandas identified. Tested on students aged 8 to 80, most recited correctly at the first attempt. The method generalises: master it here, and any anuṣṭubh-metered grantha opens up.</li>
        <li><strong>Structure</strong> — <em>The 700 Shlokas Arranged by Theme: A Thematic Companion to the Bhagavad Gītā</em>. Every verse tagged into 30 threads, ordered along the soul's inward pilgrimage — from Arjuna's crisis to the great synthesis.</li>
        <li><strong>Meaning</strong> — <em>Q&amp;A with KnA</em>. Born of a simple, stubborn habit: refusing to let a difficulty pass unexamined. A literal reading first, then a logical explanation supported by etymology and grammar — in an Advaita framework honouring Ādi Śaṅkarācārya, Jñāneśvara, Swami Chinmayānanda and Swami Tejomayānanda. No interpretation is final; each is at best an indicator to the Truth.</li>
      </ul>

      <h2>The author</h2>
      <p>Sudarshan Ravi is a Samskṛta and Veda scholar, educator and researcher — a teacher, YouTube content creator, blogger and volunteer at Samskrita Bharati. A postgraduate from IISc and a faculty for aptitude and critical thinking, he seeks to raise awareness of the salient features of Sanātana Dharma and reach as many people as possible.</p>
      <ul>
        <li>LinkedIn — <a href="https://www.linkedin.com/in/sudarshan-ravi" target="_blank" rel="noopener">linkedin.com/in/sudarshan-ravi</a></li>
        <li>Profile — <a href="https://sudarshanr0.github.io/" target="_blank" rel="noopener">sudarshanr0.github.io</a></li>
        <li>Blog (philosophy, spirituality, Samskṛta) — <a href="https://mentalmusings6.blogspot.com" target="_blank" rel="noopener">mentalmusings6.blogspot.com</a></li>
        <li>YouTube — <a href="https://www.youtube.com/@samskrtanandini2679" target="_blank" rel="noopener">Samskrta Nandini</a></li>
      </ul>

      <h2>Sources and conventions</h2>
      <p>Verse numbering follows the Gita Press (Gorakhpur) edition. Transliteration uses IAST. English translations on verse pages are Swami Gambhīrānanda's (following Śaṅkara's bhāṣya); Hindi translations are Swami Tejomayānanda's. On verses the Q&amp;A commentary has not yet taken up, a study question is posed by this site, with the translation standing as its answer — clearly marked as such.</p>
      <p>Everything on this site is free — it is an offering, not a product. All three books can be downloaded free <a href="/buy/">here</a>. No compilation of this kind can claim completeness: if you find an error, a mis-tagged verse, or a question the commentary should take up, the author warmly invites correspondence at <a href="mailto:samskrta.nandini10@gmail.com">samskrta.nandini10@gmail.com</a>.</p>
      <h2>A note on method</h2>
      <p>One assumption underlies the thematic arrangement, and it should be stated plainly: <strong>the verses of the Gītā are treated here as independent instructions and statements</strong>, each capable of standing on its own and of being sorted under one or more themes. The idea of a <em>prakaraṇa</em> — a story-arc that threads each shloka to the immediately next — is deliberately not relied upon.</p>
      <p>The reasoning: many proposed prakaraṇas fail to thread the sequence from one shloka to the next in a logically convincing way; the connective tissue is often supplied by the commentator rather than found in the text. A theme-wise classification — much as the vyākaraṇa sūtras are organised by topic rather than by narrative — proves more useful in practice, and ends up building the storyline and context better than a forced verse-to-verse chain. Readers who prefer the traditional sequential reading lose nothing: the <a href="/chapters/">Adhyāyas</a> pages present every chapter in canonical order.</p>
      <h2>Credits</h2>
      <p><strong>Author</strong> — Sudarshan Ravi: the Vaamshii style, the thematic arrangement, and the Q&amp;A commentary are his work across three books.</p>
      <p><strong>Website</strong> — designed and built with <strong>Claude</strong>, an AI model made by <a href="https://www.anthropic.com/" target="_blank" rel="noopener">Anthropic</a>; what Claude did is set out in full <a href="#claude">below</a>.</p>
      <p><strong>With gratitude</strong> — to Darshana Kamte, who guided and accompanied the Vaamshii project, meticulously typing many adhyāyas, proofreading, and providing expert critical remarks to uphold the integrity of the style; to Dr. Pushpalata, Samskṛta teacher, for allowing the fountain of knowledge to gracefully flow; to Veda Brahma Shri Sampige Srinivasa Murthy, Veda Guru, for the blessing of the Vedic style of recitation; to Deepika, sister and indispensable cheerleader; and above all to the author's dearest parents, Nalinakshi and Ravi, to whom the work is dedicated.</p>
      <p>This study stands on the shoulders of the long paramparā of teachers, seen and unseen — the great ācāryas, above all Śrī Ādi Śaṅkarācārya, and the modern masters Swami Chinmayānanda and Swami Tejomayānanda — through whom this understanding was received rather than invented. And to every fellow-seeker who pressed a doubt hard enough that it had to be properly answered: a good question, honestly pressed, is its own kind of teaching.</p>
      <p><strong>Standing on</strong> — Gita Press, Gorakhpur (the mūla text and numbering); <a href="https://ashtadhyayi.com/" target="_blank" rel="noopener">ashtadhyayi.com</a> (the design inspiration for this site); the open <a href="https://github.com/gita/gita" target="_blank" rel="noopener">gita/gita</a> dataset (Devanagari text, IAST, glosses and translations); <a href="https://sanskrit.iitk.ac.in/" target="_blank" rel="noopener">Chandojnanam, IIT Kanpur</a> (chandas verification).</p>
      <p><strong>Fonts</strong> — Noto Serif Devanagari and Noto Serif Kannada (Google), Gentium Book Plus (SIL International) and Inter (Rasmus Andersson), all under the SIL Open Font License, served by Google Fonts. <strong>Hosting</strong> — Cloudflare Pages.</p>

      <h2 id="dates">Dates: the books came first, the websites later</h2>
      <p>The books were written and published first; the websites came later, to put them online free of charge.</p>
      <div class="dates-wrap"><table class="dates">
        <tr><th>Work</th><th>Form</th><th>Published</th></tr>
        <tr><td><em>Pañcāśat Pīṭha Rahasyam</em></td><td>Paperback, the author's transliteration into Kannada script</td><td>2024</td></tr>
        <tr><td><em>Vaamshii</em></td><td>Kindle e-book (Amazon)</td><td>12 December 2024</td></tr>
        <tr><td><em>Lalleshwari Vaaks</em></td><td>Paperback, Clever Fox Publishing</td><td>26 December 2024</td></tr>
        <tr><td><em>Nava Vaibhavam</em></td><td>Paperback, Clever Fox Publishing (preface dated 8 January 2025)</td><td>29 January 2025</td></tr>
        <tr><td>Samskrta Nandini</td><td>YouTube channel</td><td>since 6 April 2020</td></tr>
        <tr><td>Musings of a Musical Mind</td><td>Blog, <a href="https://mentalmusings6.blogspot.com/" target="_blank" rel="noopener">mentalmusings6.blogspot.com</a></td><td>since 7 December 2024</td></tr>
        <tr><td>allbig.in</td><td>This website: <em>Vaamshii</em>, the <em>Thematic Companion</em> and <em>Q&amp;A with KnA</em></td><td>16 July 2026</td></tr>
        <tr><td>Get Real</td><td>Section of allbig.in</td><td>22 July 2026</td></tr>
        <tr><td>Mātṛkā Pīṭha</td><td>Section of allbig.in, with new Kannada and Devanagari PDF editions</td><td>16 December 2026</td></tr>
        <tr><td>nv.allbig.in</td><td>Website of <em>Nava Vaibhavam</em></td><td>18 December 2026</td></tr>
      </table></div>
      <p class="empty-note">Book dates are the release dates; website dates are the day each first went up.</p>

      <h2 id="claude">The part played by Claude (Anthropic AI)</h2>
      <p>This website was built with <strong>Claude</strong>, an AI model made by <a href="https://www.anthropic.com/" target="_blank" rel="noopener">Anthropic</a>, working under the author's direction in many sessions between July and December 2026. To be plain about who did what:</p>
      <ul>
        <li><strong>The author's own work:</strong> the books — <em>Vaamshii</em>, the <em>Thematic Companion</em>, <em>Q&amp;A with KnA</em> and <em>Pañcāśat Pīṭha Rahasyam</em> — and every decision about what the site should say and show.</li>
        <li><strong>Built by Claude:</strong> the design and all the code of the site — its pages, search, the English ⇄ Kannada switch, the books pages and the visit counter.</li>
        <li><strong>Prepared by Claude:</strong> the verse pages, from the open sources credited above; and, from the author's files, the Kannada text of <em>Pañcāśat Pīṭha Rahasyam</em>, recovered from its PDF and proofread, and its new Kannada and Devanagari PDF editions. The author settled every doubtful reading.</li>
        <li><strong>Drafted by Claude:</strong> the essays of <a href="/get-real/">Get Real</a> and the choice of verses under each, and the introductory texts — “Why Advaita?”, “About the name” and the Mātṛkā Pīṭha's “Why read”.</li>
        <li><strong>Reviewed:</strong> the author read and approved everything Claude drafted before it went live.</li>
        <li><strong>In Kannada (December 2026):</strong> the English | ಕನ್ನಡ switch, and all the Kannada text of these pages, were drafted by Claude at the author's request and are being reviewed by the author. The Kannada meaning of each verse and of each word is a fresh rendering made directly from the Sanskrit, following Śaṅkara's reading; it is not a translation of Swami Gambhīrānanda's English, which stays as it is in English mode. In Kannada mode the ślokas themselves — the mūla, the Vaamshii splits and the words of the word-by-word list — are shown in Kannada script, converted letter for letter from the Devanagari (and the IAST) by a small program Claude wrote and checked word by word against each verse; and every Saṃskṛta word inside the Kannada text is in Kannada script too (since 22 December 2026, at the author's request).</li>
      </ul>
      <p>If you find a mistake anywhere, please <a href="mailto:samskrta.nandini10@gmail.com">write in</a>; it will be corrected.</p>
      <p style="text-align:center;color:var(--muted)"><em>Śrī Kṛṣṇārpaṇam astu.</em></p>
      <p class="empty-note">Built as a static site — no accounts, no tracking, no paywall. Audio recitation is planned for phase two.</p>
    </div>"""
    write("about/index.html", page(path="/about/", title="About — allbig.in",
        desc="allbig.in presents the Bhagavad Gita through three works by Sudarshan Ravi: Vaamshii pronunciation, 30 thematic threads, and the Q&A with KnA commentary. Free, no accounts.",
        body=about, active="about"))

def build_buy():
    body = """
    <div class="prose">
      <h1>Books</h1>
      <p>All three works behind this site are free to download, in full, for anybody. Share them freely.</p>

      <div class="panel">
        <div class="panel-head"><h2>Free downloads</h2><span class="from">the three works behind this site</span></div>
        <ul>
          <li>📗 <a href="/downloads/vaamshii.pdf" download><strong>Vaamshii</strong> — an aid to accurate pronunciation of the Bhagavad Gita</a> (PDF)</li>
          <li>📕 <a href="/downloads/thematic-companion.pdf" download><strong>The Thematic Companion to the Bhagavad Gītā</strong> — the 700 shlokas arranged by theme</a> (PDF)</li>
          <li>📘 <a href="/downloads/qna-with-kna.pdf" download><strong>Q&amp;A with KnA</strong> — the Gītā through questions and solutions</a> (PDF)</li>
        </ul>
        <p class="empty-note">Prefer <em>Vaamshii</em> on a Kindle? It's on Amazon: <a href="https://amzn.in/d/7sano8X" target="_blank" rel="noopener">get the Kindle edition →</a></p>
      </div>

      <div class="panel">
        <div class="panel-head"><h2>Who are these books for?</h2></div>
        <ul>
          <li>Beginners of the Devanagari script and Sanskrit learners</li>
          <li>Hindi-speaking readers, and children memorising the BG</li>
          <li>Gītā learners at every stage — including advanced students refining their recitation in a Vedic style with proper intonations</li>
          <li>Any shloka-learner: the splitting method carries over to other Samskṛtam texts</li>
        </ul>
      </div>

      <h2 id="other-books" style="margin-top:28px">Other books by the author</h2>
      <div class="obooks">
        <article class="obook">
          <a href="{NAVA_URL}/"><img src="/img/navavaibhavam-cover.jpg" width="317" height="528" loading="lazy" alt="Front cover of Nava Vaibhavam"></a>
          <div>
            <h3>Nava Vaibhavam <span lang="sa">नववैभवम्</span> <span class="otag">Paperback · free online</span></h3>
            <p class="osub">A treasure trove of uncommon, unsung words of Saṃskṛta</p>
            <p>150 <em>Daapas</em>, each a bunch of five words (a dhātu, a pratyaya, an avyaya or viśeṣaṇa, a nāmapada and a kriyāpada), 750 words in all, with meanings in English, usages from everyday modern life, fun facts of etymology and improvised verses, and new words coined where Saṃskṛta has none. Its sister site has every Daapa free to read, an English → Saṃskṛta finder, a word every morning, and Pāṇini's dhātus grouped by meaning.</p>
            <p class="obuy"><a class="mp-btn" href="{NAVA_URL}/">Read free on nv.allbig.in ↗</a> <a class="mp-btn ghost" href="https://amzn.in/d/09DMq9Ze" target="_blank" rel="noopener">Buy on Amazon</a> <a class="mp-btn ghost" href="https://www.ziffybees.com/product/nava-vaibhavam-a-treasure-trove-of-uncommon-unsung-words-of-samskrta/" target="_blank" rel="noopener">Buy on ZiffyBees</a></p>
          </div>
        </article>
        <article class="obook">
          <a href="https://amzn.in/d/02sQc7gZ" target="_blank" rel="noopener"><img src="/img/lalleshwari-cover.jpg" width="320" height="512" loading="lazy" alt="Front cover of Lalleshwari Vaaks"></a>
          <div>
            <h3>Lalleshwari Vaaks <span class="otag">Paperback</span></h3>
            <p class="osub">Arcane poems of the mystic enchantress of Kaashmeera</p>
            <p>Lalleshwari (Lal Ded), foremost among the mystic yoginīs of Kashmir, left her wisdom in <em>vaaks</em>: pithy, enigmatic poems pregnant with many spiritual meanings. After a brief introduction to the mystic, a selection of her vaaks is unfolded in free verse, with a commentary grounded in the day-to-day experience of an honest seeker, without the jugglery of philosophical jargon.</p>
            <p class="obuy"><a class="mp-btn" href="https://amzn.in/d/02sQc7gZ" target="_blank" rel="noopener">Buy on Amazon</a> <a class="mp-btn ghost" href="https://www.ziffybees.com/products/lalleshwari-vaaks-arcane-poems-of-the-mystic-enchantress-of-kaashmeera" target="_blank" rel="noopener">Buy on ZiffyBees</a></p>
            <p class="empty-note">Clever Fox Publishing, 26 December 2024 · ISBN 9789367078488</p>
          </div>
        </article>
        <article class="obook">
          <a href="/maatrika-peetha/"><img src="/maatrika-peetha/img/cover.jpg" width="401" height="496" loading="lazy" alt="Cover image of Pañcāśat Pīṭha Rahasyam: the Goddess seated on a lotus"></a>
          <div>
            <h3>Pañcāśat Pīṭha Rahasyam <span class="otag">Free online · PDF</span></h3>
            <p class="osub">Mātṛkā Pīṭha: the 51 goddesses of the Saṃskṛta letters</p>
            <p>The prayers to the Mātṛkā goddesses, one presiding over each letter of the Saṃskṛta alphabet from <span lang="sa">अ</span> to <span lang="sa">क्ष</span>. Each letter has its own page on this site: the goddess's names and bīja, her dhyāna drawing and the verses on her pīṭha, readable in Kannada or Devanagari for clear pronunciation.</p>
            <p class="obuy"><a class="mp-btn" href="/maatrika-peetha/">Read the 51 letters →</a> <a class="mp-btn ghost" href="/downloads/panchaashat-peetha-rahasyam-kannada.pdf" download>Kannada PDF</a> <a class="mp-btn ghost" href="/downloads/panchaashat-peetha-rahasyam-devanagari.pdf" download>Devanagari PDF</a> <a class="mp-btn ghost" href="/downloads/panchaashat-peetha-rahasyam.pdf" download>Original edition (PDF)</a></p>
          </div>
        </article>
      </div>
      <h2 id="blog-channel" style="margin-top:28px">The author's blog and YouTube channel</h2>
      <div class="obooks">
        <article class="obook">
          <a href="https://mentalmusings6.blogspot.com/" target="_blank" rel="noopener"><img src="/img/blog-musings.jpg" width="320" height="420" loading="lazy" alt="Musings of a Musical Mind, the author's blog"></a>
          <div>
            <h3>Musings of a Musical Mind <span class="otag">Blog</span></h3>
            <p class="osub">Essays, translations and poems on the spiritual and the everyday</p>
            <p>Over 80 posts: Vedic hymns and stotras explained in English (the Nāsadīya and Hiraṇyagarbha sūktas, the Soundarya and Shivananda Laharīs), the Divine Mother and Tantra, Shiva and Rudra, saints and seers from Kabir and Rumi to Aṣṭāvakra and Śaṅkara, essays that question custom and belief, and original poems, many in Samskṛta. Start with the guided paths.</p>
            <p class="obuy"><a class="mp-btn" href="https://mentalmusings6.blogspot.com/p/start-here.html" target="_blank" rel="noopener">Start here</a> <a class="mp-btn ghost" href="https://mentalmusings6.blogspot.com/p/all-articles.html" target="_blank" rel="noopener">All posts, A–Z</a></p>
          </div>
        </article>
        <article class="obook">
          <a href="https://www.youtube.com/@samskrtanandini2679" target="_blank" rel="noopener"><img src="/img/youtube-samskrta-nandini.jpg" width="320" height="320" loading="lazy" alt="Samskrta Nandini, the author's YouTube channel"></a>
          <div>
            <h3>Samskrta Nandini <span class="otag">YouTube</span></h3>
            <p class="osub">Learn Samskṛta the easy way, in English and Kannada</p>
            <p>Karnataka SSLC (Nandini), CBSE (Shemushi) and 2nd PUC lessons explained chapter by chapter; grammar made easy (varṇamālā, sandhi, śabda-rūpas, numbers, dhātus and verbs); fun in Samskṛta with songs, plays and tongue twisters; and the Bhagavad Gītā, Upaniṣads and stotras with word-by-word meanings and correct pronunciation.</p>
            <p class="obuy"><a class="mp-btn" href="https://www.youtube.com/@samskrtanandini2679" target="_blank" rel="noopener">Watch on YouTube</a></p>
          </div>
        </article>
      </div>
      <p class="empty-note">More at <a href="https://sudarshanr0.github.io/books.html" target="_blank" rel="noopener">sudarshanr0.github.io</a>.</p>

      <div class="panel">
        <div class="panel-head"><h2>More from the author</h2></div>
        <ul>
          <li>LinkedIn — <a href="https://www.linkedin.com/in/sudarshan-ravi" target="_blank" rel="noopener">linkedin.com/in/sudarshan-ravi</a></li>
          <li>Profile — <a href="https://sudarshanr0.github.io/" target="_blank" rel="noopener">sudarshanr0.github.io</a></li>
          <li>Blog — <a href="https://mentalmusings6.blogspot.com" target="_blank" rel="noopener">mentalmusings6.blogspot.com</a></li>
          <li>YouTube — <a href="https://www.youtube.com/@samskrtanandini2679" target="_blank" rel="noopener">Samskrta Nandini</a></li>
        </ul>
      </div>
    </div>"""
    body = (body.replace('"/downloads/panchaashat-peetha-rahasyam.pdf"', '"' + _ver(MP_PDF) + '"')
                .replace('"/downloads/panchaashat-peetha-rahasyam-devanagari.pdf"', '"' + _ver(MP_PDF_DEV) + '"')
                .replace('"/downloads/panchaashat-peetha-rahasyam-kannada.pdf"', '"' + _ver(MP_PDF_KN) + '"'))
    body = body.replace("{NAVA_URL}", NAVA_URL)
    write("buy/index.html", page(path="/buy/", title="Books — free downloads — allbig.in",
        desc="Download all three books behind allbig.in free: Vaamshii, the Thematic Companion, and Q&A with KnA. Plus the author's other works on Amazon.",
        body=body, active="buy"))

def build_search():
    try:
        kn_ui = json.load(open(f"{DATA}/kn/ui.json", encoding="utf-8"))
    except (OSError, ValueError):
        kn_ui = {}
    knname = lambda n: kn_ui.get(n) or kn_ui.get(esc(n)) or ""
    # compact index the search page fetches — full text (not truncated), so a
    # word anywhere in a translation, gloss or essay is actually findable.
    idx = {
        "verses": [[v["id"], v["iast"] or "", (v.get("translation") or {}).get("en") or "",
                    " ".join(f"{w} — {m}" for w, m in (v.get("gloss") or []))] for v in verses],
        "qna": [[q["verseIds"][0], q["refRaw"], q["question"], q["answer"]] for q in qna],
        # the 5th field: the name in Kannada (from site/data/kn/ui.json), shown in Kannada mode and searchable
        "themes": [[t["code"], t["name"], len(t["verseIds"]), t["essay"], knname(t["name"])] for t in themes],
        "getreal": [[b["code"], b["name"], len(b["verseIds"]), b["tag"] + " " + b["essay"], knname(b["name"])] for b in getreal],
    }
    write("search-index.json", json.dumps(idx, ensure_ascii=False))
    body = """
    <div class="prose"><h1 id="s-title">Search</h1><p class="empty-note" id="s-note">Type above and press Enter — searching Sanskrit (IAST), English translations, word glosses, themes and commentary; diacritics optional. Multiple words find results containing all of them, in any order. A verse number like 2.47 jumps straight to it.</p></div>
    <div id="s-results"></div>
    <script>
    (async function(){
      var q=new URLSearchParams(location.search).get("q");if(!q)return;
      q=q.trim();
      var B=function(en,kn){return '<span class="l-en">'+en+'</span><span class="l-kn" lang="kn">'+kn+'</span>';};
      var E=function(s){return s.replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});};
      document.getElementById("s-title").innerHTML=B('Search: "'+E(q)+'"','ಹುಡುಕಾಟ: "'+E(q)+'"');
      if(/^\\d{1,2}\\.\\d{1,2}$/.test(q)){location.replace("/verse/"+q+"/");return;}
      var fold=function(s){return (s||"").toLowerCase().normalize("NFD").replace(/[\\u0300-\\u036f]/g,"").replace(/ṁ|ṃ/g,"m").replace(/ś|ṣ/g,"s").replace(/ṇ/g,"n").replace(/ṭ/g,"t").replace(/ḍ/g,"d").replace(/ḥ/g,"h").replace(/ṛ/g,"r");};
      var tokens=fold(q).split(/\\s+/).filter(Boolean);
      var matchAll=function(hay){var fh=fold(hay);return tokens.every(function(t){return fh.indexOf(t)>-1;});};
      var d=await fetch("/search-index.json").then(function(r){return r.json();});
      var out=[];
      var N=function(t){return t[4]?B(t[1],t[4]):t[1];};
      d.themes.forEach(function(t){if(matchAll(t[1]+" "+t[3]+" "+(t[4]||"")))out.push('<div class="result"><span class="where">'+B('Theme','ವಿಷಯ')+'</span><a class="hit" href="/theme/'+t[0]+'/"><strong>'+N(t)+'</strong> — '+B(t[2]+' verses',t[2]+' ಶ್ಲೋಕಗಳು')+'</a></div>');});
      (d.getreal||[]).forEach(function(t){if(matchAll(t[1]+" "+t[3]+" "+(t[4]||"")))out.push('<div class="result"><span class="where">'+B('Get Real','ಜೀವನದಲ್ಲಿ ಗೀತೆ')+'</span><a class="hit" href="/real/'+t[0]+'/"><strong>'+N(t)+'</strong> — '+B(t[2]+' verses',t[2]+' ಶ್ಲೋಕಗಳು')+'</a></div>');});
      var qh=0;d.qna.forEach(function(x){if(qh<40&&matchAll(x[2]+" "+x[3])){qh++;out.push('<div class="result"><span class="where">'+B('Q&amp;A','ಪ್ರಶ್ನೋತ್ತರ')+' · '+x[1]+'</span><a class="hit" href="/verse/'+x[0]+'/"><strong>'+x[2]+'</strong></a></div>');}});
      var vh=0;d.verses.forEach(function(v){if(vh<40&&matchAll(v[1]+" "+v[2]+" "+v[3])){vh++;
        var snippet=v[2]?(v[2].length>140?v[2].slice(0,140)+"…":v[2]):v[1].slice(0,80);
        out.push('<div class="result"><span class="where">'+B('Verse','ಶ್ಲೋಕ')+' '+v[0]+'</span><a class="hit" href="/verse/'+v[0]+'/">'+snippet+'</a></div>');}});
      document.getElementById("s-note").innerHTML=out.length?B(out.length+" results",out.length+" ಫಲಿತಾಂಶಗಳು"):B("Nothing found. Try fewer words, an IAST spelling without diacritics, or a verse number like 2.47.","ಏನೂ ಸಿಗಲಿಲ್ಲ. ಕಡಿಮೆ ಪದಗಳನ್ನು, ಅಥವಾ ಚಿಹ್ನೆಗಳಿಲ್ಲದ IAST ಕಾಗುಣಿತವನ್ನು, ಅಥವಾ 2.47 ಎಂಬಂತಹ ಶ್ಲೋಕ ಸಂಖ್ಯೆಯನ್ನು ಪ್ರಯತ್ನಿಸಿ. (ಹುಡುಕಾಟ ಇಂಗ್ಲಿಷ್ ಮತ್ತು IAST ಪಠ್ಯದಲ್ಲಿ ಮಾತ್ರ.)");
      document.getElementById("s-results").innerHTML=out.join("");
    })();
    </script>"""
    write("search/index.html", page(path="/search/", title="Search — allbig.in",
        desc="Search the Bhagavad Gita across Sanskrit (IAST), English translations, word glosses, 30 themes and the Q&A commentary — diacritics optional.",
        body=body))

def build_verse_index():
    def sort_text(v):
        import re
        lines = [l.strip() for l in (v["devanagari"] or "").split("\n") if l.strip()]
        # filter and trim speakers same as snippet()
        verse_lines = [l for l in lines if len(l) > 20 or ("।" in l and "उवाच" not in l and "आह" not in l)]
        if not verse_lines: verse_lines = lines
        first = verse_lines[0] if verse_lines else ""
        # trim speaker prefix from glued lines
        first = re.sub(r"^(श्री)?\s*(भगवान|अर्जुन|धृतराष्ट्र|सञ्जय)[^।]*?(?=(मय्य|कु|त|एवं|न|य|स|अ))", "", first)
        return first
    entries = sorted(verses, key=lambda v: sort_text(v))
    # ॐ-initial verses lead (auspicious), rest in varnamala order
    om = [v for v in entries if sort_text(v).startswith("ॐ")]
    rest = [v for v in entries if not sort_text(v).startswith("ॐ")]
    entries = om + rest
    groups, order = {}, []
    for v in entries:
        first = sort_text(v)[0]
        if first not in groups:
            groups[first] = []; order.append(first)
        groups[first].append(v)
    letterbar = "".join(f'<a href="#l-{esc(ch)}">{esc(ch)}</a>' for ch in order)
    rows = ""
    for ch in order:
        rows += f'<div class="section-label" id="l-{esc(ch)}">{esc(ch)}</div>'
        for v in groups[ch]:
            first_line = sort_text(v).split("।")[0].strip()[:52]
            rows += (f'<a class="chap-verse-row" href="/verse/{v["id"]}/">'
                     f'<span class="dev-snippet" style="flex:1">{esc(first_line)}</span>'
                     f'<span class="vid" style="min-width:auto">{v["id"]}</span></a>')
    body = f"""
    <div class="prose">
      <h1>Śloka-anukramaṇikā — all 700 verses, alphabetically</h1>
      <p class="empty-note">The traditional first-line index: every verse sorted by the first letters of the shloka itself — narrations like <em>arjuna uvācha</em> and <em>śrī-bhagavān uvācha</em> are excluded from the sort, as they are not part of the verse. Know a verse's opening words but not its number? Find it here. For canonical order, browse the <a href="/chapters/">Adhyāyas</a>.</p>
    </div>
    <div class="letterbar" aria-label="Jump to letter">{letterbar}</div>
    {rows}"""
    write("verses-index/index.html", page(path="/verses-index/",
        title="All 700 verses alphabetically — śloka-anukramaṇikā — allbig.in",
        desc="Alphabetical first-line index of all 700 Bhagavad Gita verses in Devanagari — find any shloka by its opening words, uvācha narrations excluded.",
        body=body, active="index"))

def build_chandas():
    special = [v for v in verses if v["vaamshii"]["chandas"] != "Anuṣṭubh" or v["vaamshii"]["prosodyFlag"]]
    def kinds(v):
        k = []
        note = (v["vaamshii"]["chandasNote"] or "")
        for name in ["Indravajrā","Upendravajrā","Śālinī"]:
            if name in note: k.append(name)
        if v["vaamshii"]["chandas"] != "Anuṣṭubh" and not k: k.append("Triṣṭubh")
        if v["vaamshii"]["prosodyFlag"]: k.append("flagged")
        return k
    rows = ""
    cur = 0
    for v in special:
        if v["chapter"] != cur:
            cur = v["chapter"]
            rows += f'<div class="section-label">Adhyāya {cur} — {esc(cmap[cur]["sanskrit"])}</div>'
        kk = kinds(v)
        chips = "".join(f'<span class="chip meter" style="font-size:11px;padding:2px 8px">{kn_label(v["vaamshii"]["chandas"])}</span>' if v["vaamshii"]["chandas"]!="Anuṣṭubh" else "" for _ in [0])
        flagchip = '<span class="chip flagged" style="font-size:11px;padding:2px 8px">(!!)</span>' if v["vaamshii"]["prosodyFlag"] else ""
        rows += (f'<a class="chap-verse-row" data-kinds="{esc(",".join(kk))}" href="/verse/{v["id"]}/">'
                 f'<span class="vid">{v["id"]}</span>'
                 f'<span class="dev-snippet">{esc(snippet(v))}</span>'
                 f'<span class="row-badges">{chips}{flagchip}</span></a>')
    n_meter = sum(1 for v in special if v["vaamshii"]["chandas"]!="Anuṣṭubh")
    n_flag = sum(1 for v in special if v["vaamshii"]["prosodyFlag"])
    body = f"""
    <div class="prose">
      <h1>Special chandas</h1>
      <p class="empty-note">About 650 of the 700 shlokas are in anuṣṭubh and can be sung to one tune. Listed here are the exceptions: {n_meter} verses in triṣṭubh-family meters (Indravajrā, Upendravajrā, Śālinī and their upajāti mixtures, noted pāda by pāda), and {n_flag} places marked (!!) where the original text itself transgresses prosody or Pāṇinian grammar.</p>
    </div>
    <div class="filterbar" role="group" aria-label="Filter by meter">
      <button class="fbtn active" data-f="all">All ({len(special)})</button>
      <button class="fbtn" data-f="Indravajrā">Indravajrā</button>
      <button class="fbtn" data-f="Upendravajrā">Upendravajrā</button>
      <button class="fbtn" data-f="Śālinī">Śālinī</button>
      <button class="fbtn" data-f="flagged">(!!) irregular</button>
    </div>
    <div id="chandas-list">{rows}</div>
    <script>
    document.querySelectorAll(".fbtn").forEach(function(b){{
      b.addEventListener("click",function(){{
        document.querySelectorAll(".fbtn").forEach(function(x){{x.classList.remove("active");}});
        b.classList.add("active");
        var f=b.dataset.f;
        document.querySelectorAll("#chandas-list .chap-verse-row").forEach(function(r){{
          r.style.display=(f==="all"||r.dataset.kinds.split(",").indexOf(f)>=0)?"":"none";
        }});
        document.querySelectorAll("#chandas-list .section-label").forEach(function(s){{
          var el=s.nextElementSibling, any=false;
          while(el&&!el.classList.contains("section-label")){{if(el.style.display!=="none")any=true;el=el.nextElementSibling;}}
          s.style.display=any?"":"none";
        }});
      }});
    }});
    </script>"""
    write("chandas/index.html", page(path="/chandas/", title="Special chandas — the non-anuṣṭubh verses — allbig.in",
        desc="Filterable list of the Bhagavad Gītā verses in triṣṭubh-family meters — Indravajrā, Upendravajrā, Śālinī — and places where the text itself transgresses prosody.",
        body=body))

def build_help():
    body = """
    <div class="prose">
      <h1>Help &amp; FAQ</h1>
      <h2>Finding a verse</h2>
      <ul>
        <li><strong>By number</strong> — type a verse number like <em>2.47</em> in any search box and press Enter; you will land straight on it.</li>
        <li><strong>By word</strong> — search any word in IAST, with or without diacritics: <em>krsna</em> finds kṛṣṇa, <em>samatva</em> finds every mention across verses, themes and the commentary.</li>
        <li><strong>By browsing</strong> — <a href="/chapters/">Adhyāyas</a> lists all 18 chapters; <a href="/themes/">Themes</a> arranges all 700 verses into 30 threads; <a href="/get-real/">Get Real</a> sorts them into the plain departments of everyday life; <a href="/qna/">Q&amp;A</a> indexes every question in the commentary.</li>
      </ul>
      <h2>Reading a verse page</h2>
      <ul>
        <li><strong>Mūla</strong> — the verse in Devanagari with IAST below, and its meter as a chip.</li>
        <li><strong>Translation</strong> — Swami Gambhīrānanda's English; tap the toggle beneath it for Swami Tejomayānanda's Hindi.</li>
        <li><strong>Pronunciation — Vaamshii</strong> — the chant-ready split. Read each group as one breath-unit. Symbols: <strong>#</strong> upadhmānīya, <strong>%</strong> jihvāmūlīya, <strong>ऽ</strong> avagraha, <strong>(!!)</strong> a transgression in the original text itself. Full method on the <a href="/pronunciation/">Chanting</a> page.</li>
        <li><strong>Word by word</strong> — every word glossed (padārtha).</li>
        <li><strong>Themes</strong> — tap any chip to see all verses in that thread.</li>
        <li><strong>Get Real</strong> — chips linking the verse to the parts of everyday life it speaks to.</li>
        <li><strong>Meaning</strong> — a question, and its answer: the author's reasoned solution where one exists, otherwise the verse's own translation standing as the reply.</li>
      </ul>
      <h2>Shortcuts and tools</h2>
      <ul>
        <li>On any verse page, the <strong>← and → arrow keys</strong> move to the previous and next verse — read an entire adhyāya without touching the mouse.</li>
        <li>The <a href="/chandas/">Special chandas</a> page filters the ~50 non-anuṣṭubh verses by meter.</li>
        <li><strong>Printing</strong> a verse page gives a clean chanting sheet — navigation is stripped and the Vaamshii split is enlarged automatically.</li>
      </ul>
      <h2>Why Advaita?</h2>
      <p class="empty-note">The reasoning on this site — in the Q&amp;A commentary especially — works from within one philosophical framework: Advaita Vedānta, the non-dual teaching of Śrī Ādi Śaṅkarācārya. That is a choice, not a neutral default, and it is worth explaining why it was made — and why it need not put off a reader who does not (yet) share it.</p>
      <h3>To the sceptic</h3>
      <p>Advaita does not ask for belief before inquiry; it asks the opposite. Its method is <em>vicāra</em> — self-examination — and its evidence is not a scripture to be taken on faith but the one fact no scepticism can dislodge: that <em>something</em> is aware, right now, of these words being read. Doubt everything else — the body, the world, even God as commonly pictured — and that bare awareness is what remains, doing the doubting. Advaita's argument starts there, not from an article of faith the sceptic must first swallow.</p>
      <h3>To the philosopher</h3>
      <p>Advaita is one of the most sustained exercises in negative reasoning (<em>neti neti</em> — "not this, not this") in the history of thought: every candidate for "what I truly am" — body, senses, mind, intellect, even the sense of individual agency — is examined and set aside as an object witnessed, not the witness itself. Its classical epistemology — the analysis of waking, dream and deep sleep in the Māṇḍūkya Upaniṣad, worked out further by Gauḍapāda and Śaṅkara — is a genuine argument, open to scrutiny, not a dogma exempted from it. That is why the Q&amp;A commentary treats every verse the same way: state the difficulty plainly, then reason it through.</p>
      <h3>To the agnostic</h3>
      <p>Advaita does not require a prior answer to "does God exist?" before it can begin. It asks a smaller, harder-to-dodge question first: what is doing the not-knowing? The agnostic's own "I don't know" presupposes an "I" aware of not knowing — and that awareness, Advaita says, is what the word Brahman ultimately points to, prior to and independent of the doctrinal furniture the agnostic is right to be wary of.</p>
      <h3>To the materialist</h3>
      <p>Advaita does not quarrel with the materialist's description of the world — matter, energy, causation, the brain — at the level where that description operates (<em>vyāvahārika</em>, the transactional level, in Advaita's own vocabulary). It asks one further question that description does not itself answer: in what does the world of matter and energy appear? Not as one more object in the room, but as the light in which every object — including the concept "matter" — is known at all. Advaita calls that light consciousness, and identifies it, finally, with Brahman: a move compatible with, not contradictory to, every empirical fact the materialist has established.</p>
      <h3>To the theist</h3>
      <p>Advaita does not dissolve the personal God; it grounds Him more deeply. Śrī Kṛṣṇa <em>as</em> Bhagavān — the object of the devotee's love, worship and surrender across the Gītā's <a href="/theme/R/">Īśvara</a> and <a href="/theme/b/">Bhakti</a> verses — is, in Advaita, Brahman <em>with</em> qualities (<em>saguṇa</em>), the same one Reality wearing a face turned lovingly toward the seeker. Nirguṇa Brahman, the Absolute without form discussed in the Gītā's later chapters, is not a rival to that God but His own innermost truth. The Gītā closes the distance in one line: <em>mayi sarvam idaṃ protaṃ sūtre maṇigaṇā iva</em> — "all this is strung on Me, as gems are strung on a thread" (<a href="/verse/7.7/">7.7</a>). The devotee loses nothing; the thread and the gems turn out, at last, to be the same.</p>
      <p>Each of these is a different door into the same room — which is exactly the logic behind <a href="/theme/n/">Samanvaya</a>, the thirtieth and closing theme of <em>The Thematic Companion</em>: not a forced agreement between schools, but the recognition that every honestly pursued path, followed far enough, arrives at the one Vastness this site's own name is quietly pointing to. See <a href="/about/">About → the name "allbig"</a>.</p>
      <h2>Frequently asked questions</h2>
      <details class="faq"><summary>Is this site really free? What's the catch?</summary>
        <p>Really free. No accounts, no paywall, no ads, no tracking beyond an anonymous visit counter. All three books are downloadable in full from the <a href="/buy/">Books</a> page. It is an offering, not a product.</p></details>
      <details class="faq"><summary>Which edition does the verse numbering follow?</summary>
        <p>The Gita Press (Gorakhpur) edition throughout. Editions differ slightly — most famously around the disputed opening verse of adhyāya 13, which some editions count and others omit; this site follows Gita Press, and the Q&amp;A commentary discusses the hidden verse on the <a href="/verse/13.1/">13.1 page</a>.</p></details>
      <details class="faq"><summary>What do the symbols #, %, ऽ and (!!) mean?</summary>
        <p><strong>#</strong> upadhmānīya — a visarga before p/ph, pronounced like "f". <strong>%</strong> jihvāmūlīya — a visarga before k/kh, pronounced "hkh". <strong>ऽ</strong> avagraha — an elided "a". <strong>(!!)</strong> marks a place where the original text itself transgresses prosody or Pāṇinian grammar — these are features of the received text, not errors of this site. Full method on the <a href="/pronunciation/">Chanting</a> page.</p></details>
      <details class="faq"><summary>Why is a verse listed under several themes at once?</summary>
        <p>Because the verses are treated as independent instructions, each sortable under every theme it genuinely touches — the way vyākaraṇa sūtras are organised by topic. The site deliberately does not lean on prakaraṇa story-arcs between consecutive verses; the reasoning is spelled out in <a href="/about/">About → A note on method</a>.</p></details>
      <details class="faq"><summary>Some verses show a question whose answer is just the translation. Why?</summary>
        <p>The authored commentary takes up 236 questions covering 356 verses — the knotty ones. For the remaining verses, a study question is posed so that every verse meets the reader as an answer to something; Swami Gambhīrānanda's rendering stands as that answer, and is credited as such on the page.</p></details>
      <details class="faq"><summary>How do I find a verse when I only remember its opening words?</summary>
        <p>Use the <a href="/verses-index/">Index</a> — the traditional śloka-anukramaṇikā. All 700 verses sorted by the first letters of the shloka itself, uvācha narrations excluded.</p></details>
      <details class="faq"><summary>Is there audio? Will there be?</summary>
        <p>Phase two. Until then, the <a href="/pronunciation/">Chanting</a> page links video playlists that walk through the Vaamshii method adhyāya by adhyāya.</p></details>
      <details class="faq"><summary>May I use this material in my class, satsang or study circle?</summary>
        <p>Yes — share freely, print freely, distribute the PDFs freely. A mention of the source (allbig.in / Sudarshan Ravi) is appreciated. For collaborations, write to <a href="mailto:samskrta.nandini10@gmail.com">samskrta.nandini10@gmail.com</a>.</p></details>
      <details class="faq"><summary>I found a mistake. What do I do?</summary>
        <p>Please say so — no compilation of this kind can claim completeness. Leave a note on the <a href="/comments/">Comments</a> page or email the author; corrections genuinely shape the next revision.</p></details>
      <h2>Something else?</h2>
      <p>Leave a note on the <a href="/comments/">Comments</a> page, or write to the author at <a href="mailto:samskrta.nandini10@gmail.com">samskrta.nandini10@gmail.com</a>.</p>
    </div>"""
    write("help/index.html", page(path="/help/", title="Help & FAQ — allbig.in",
        desc="How to search and read allbig.in: finding verses by number or word, reading the panels, keyboard shortcuts, chandas filter, and printing chanting sheets.",
        body=body, active="help"))

COMMENTS_FORM_EMBED = ""   # paste a Google Form embed URL here to show the form inline

def build_comments():
    formblock = (f'<iframe src="{COMMENTS_FORM_EMBED}" width="100%" height="900" frameborder="0" marginheight="0" marginwidth="0" title="Feedback form">Loading…</iframe>'
                 if COMMENTS_FORM_EMBED else """
      <div class="panel">
        <div class="panel-head"><h2>Write to the author</h2></div>
        <p>Every message is read. Send corrections, questions the commentary should take up, mis-tagged verses, pronunciation doubts, or simply what this text means to you:</p>
        <p style="font-size:19px"><a href="mailto:samskrta.nandini10@gmail.com?subject=allbig.in%20feedback">samskrta.nandini10@gmail.com</a></p>
        <p class="empty-note">A public comment wall is on its way. Until then, email reaches the author directly — and no compilation of this kind can claim completeness, so your corrections genuinely shape the next revision.</p>
      </div>""")
    body = f"""
    <div class="prose">
      <h1>Comments &amp; feedback</h1>
      <p>This site is an offering, and offerings improve through the hands they pass through. Anyone may write — no account needed.</p>
    </div>
    {formblock}"""
    write("comments/index.html", page(path="/comments/", title="Comments & feedback — allbig.in",
        desc="Leave feedback on allbig.in — corrections, questions, mis-tagged verses or pronunciation doubts. Anyone may write; every message is read.",
        body=body))

def build_reading_room():
    import re as _re, html as _html, json as _json
    rr = _json.load(open("reading_room_content.json", encoding="utf-8"))

    def p(s, limit=None):
        # split on double newlines (real paragraph breaks from source)
        paras = _re.split(r"\n\s*\n", s.strip())
        paras = [_re.sub(r"[ \t]+", " ", para).strip() for para in paras]
        paras = [para for para in paras if para and len(para) > 20]
        if not paras:
            return f"<p>{_html.escape(s.strip())}</p>"
        return "\n".join(f"<p>{_html.escape(para)}</p>" for para in paras)

    def gloss(raw):
        # one entry per "Term — meaning (refs)." (also those without verse references, which used to run on);
        # Kannada mode shows the term in Kannada script and the meaning in Kannada (site/data/kn/glossary.json)
        kn = {}
        if os.path.exists(f"{DATA}/kn/glossary.json"):
            kn = {k: v for k, v in json.load(open(f"{DATA}/kn/glossary.json", encoding="utf-8")).items() if not k.startswith("_")}
        rows = []
        entries = _re.split(r"(?<=\.) (?=[A-Z\u0100-\u017F\u1E00-\u1EFF][^.\u2014]{0,40} \u2014 )", raw)
        for e in entries:
            e = e.strip().rstrip(".")
            if " \u2014 " in e:
                term, rest = e.split(" \u2014 ", 1)
                term = term.strip()
                defn = _re.sub(r"\s*\([\d.,\s\u2013-]+\)\s*$","",rest).strip()
                k_term, k_defn = kn.get(term, (None, None))
                tw = (f'<span class="l-en" lang="sa-Latn">{_html.escape(term)}</span><span class="l-kn" lang="sa-Knda">{_html.escape(k_term)}</span>'
                      if k_term else _html.escape(term))
                tm = (f'<span class="l-en">{_html.escape(defn)}</span><span class="l-kn" lang="kn">{_html.escape(k_defn)}</span>'
                      if k_defn else _html.escape(defn))
                rows.append(f'<div class="gloss-row"><span class="gw">{tw}</span><span class="gm">{tm}</span></div>')
        return "\n".join(rows)

    body = f"""
    <div class="prose">
      <h1>Reading Room</h1>
      <p class="rr-intro">The thinking behind the books — prefaces, introductions, character studies, conclusions — gathered here in one place. Three voices, one text.</p>
    </div>

    <div class="rr-nav">
      <div class="rr-book-tab active" onclick="showBook(this,\'v\')">Vaamshii</div>
      <div class="rr-book-tab" onclick="showBook(this,\'tc\')">Thematic Companion</div>
      <div class="rr-book-tab" onclick="showBook(this,\'lb\')">Q&amp;A with KnA</div>
    </div>

    <div class="rr-book" id="rr-v">
      <div class="rr-section-head">Preface</div>
      <div class="rr-text">
        {p(rr["v_preface"])}
      </div>
      <div class="rr-section-head" style="margin-top:40px">How the Vaamshii method works</div>
      <div class="rr-text">
        <p>The splits follow six core principles, applied consistently across all 700 verses:</p>
        <ul class="rr-rules">
          <li><strong>Syllable groups</strong> — up to three syllables per group (rarely four). Each group is chanted as one breath-unit.</li>
          <li><strong>Sandhis resolved</strong> — parasavarṇa sandhi, visarga ścutva, satva and other sandhis are carried out wherever the original text permits.</li>
          <li><strong>Quartet (maṇisraj) style</strong> — each verse is presented as four pāda lines, except where chandas must be preserved or a compound must stay whole.</li>
          <li><strong>Compounds readable</strong> — samāsas are broken at their natural seams (brahmanirvāṇam → brahma nirvāṇam), not at arbitrary syllable counts.</li>
          <li><strong>Conjuncts taken by the preceding word</strong> — the following consonant cluster belongs to the word before it (asminn → asmin·n).</li>
          <li><strong>Upadhmānīya (#), jihvāmūlīya (%) and avagraha (ऽ)</strong> — three phonetic signs used where the standard Devanagari alphabet does not make the sound explicit.</li>
        </ul>
        <p>The Vaamshii is not a text to be read but a score to be sung. Once the method is absorbed, it transfers to any anuṣṭubh-metered Samskṛta text.</p>
      </div>
    </div>

    <div class="rr-book" id="rr-tc" style="display:none">
      <div class="rr-section-head">Preface</div>
      <div class="rr-text">
        {p(rr["tc_preface"], limit=999999)}
      </div>
    </div>

    <div class="rr-book" id="rr-lb" style="display:none">
      <div class="rr-invocation">
        <p>{esc(rr["lb_invocation"])}</p>
      </div>

      <div class="rr-section-head">Foreword</div>
      <div class="rr-text rr-pullquote-wrap">
        <blockquote class="rr-pullquote">"Refusing to let a difficulty in the Bhagavad Gītā pass unexamined."</blockquote>
        {p(rr["lb_foreword"])}
      </div>

      <div class="rr-section-head">Preface — framing the inquiry</div>
      <div class="rr-text">{p(rr["lb_preface"])}</div>

      <div class="rr-triptych">
        <div class="rr-card">
          <h3>On the language</h3>
          <p>{_html.escape(rr["lb_language"][:420])}…</p>
        </div>
        <div class="rr-card">
          <h3>The domain</h3>
          <p>{_html.escape(rr["lb_domain"][:420])}…</p>
        </div>
        <div class="rr-card">
          <h3>The matter</h3>
          <p>{_html.escape(rr["lb_matter"][:420])}…</p>
        </div>
      </div>

      <div class="rr-section-head">The benefits of the Gītā</div>
      <div class="rr-text">{p(rr["lb_benefits"])}</div>

      <div class="rr-portraits">
        <div class="rr-portrait">
          <h3>Arjuna</h3>
          <div class="rr-portrait-body">{p(rr["lb_arjuna"])}</div>
        </div>
        <div class="rr-portrait">
          <h3>Śrī Bhagavān</h3>
          <div class="rr-portrait-body">{p(rr["lb_krishna"])}</div>
        </div>
      </div>

      <div class="rr-section-head">Conclusion</div>
      <div class="rr-text">{p(rr["lb_conclusion"])}</div>

      <div class="rr-section-head">Closing remarks</div>
      <div class="rr-text rr-pullquote-wrap">
        <blockquote class="rr-pullquote">"What is the take-away? Nothing. Do not take away anything — include everything."</blockquote>
        {p(rr["lb_closing"])}
      </div>

      <div class="rr-section-head">Glossary of key terms</div>
      <div class="gloss" style="margin-top:12px">{gloss(rr["lb_glossary"])}</div>

      <div class="rr-section-head" style="margin-top:40px">A note on transliteration (IAST)</div>
      <div class="rr-text">{p(rr["lb_transliteration"])}</div>
    </div>

    <script>
    function showBook(tab, id) {{
      document.querySelectorAll(".rr-book").forEach(function(b){{b.style.display="none";}});
      document.querySelectorAll(".rr-book-tab").forEach(function(t){{t.classList.remove("active");}});
      document.getElementById("rr-"+id).style.display="block";
      tab.classList.add("active");
      window.scrollTo({{top:tab.closest(".rr-nav").offsetTop-72, behavior:"smooth"}});
    }}
    </script>"""
    write("reading-room/index.html", page(path="/reading-room/",
        title="Reading Room — the thinking behind the books — allbig.in",
        desc="Prefaces, introductions, character portraits and conclusions from all three books by Sudarshan Ravi: Vaamshii, The Thematic Companion, and Q&A with KnA.",
        body=body, active="reading"))

# ---------------------------------------------------------------- Mātṛkā Pīṭha (Pañcāśat Pīṭha Rahasyam)
MP_PDF = "/downloads/panchaashat-peetha-rahasyam.pdf"
MP_PDF_DEV = "/downloads/panchaashat-peetha-rahasyam-devanagari.pdf"
MP_PDF_KN = "/downloads/panchaashat-peetha-rahasyam-kannada.pdf"

def _ver(url):
    """Append a content hash so an updated PDF gets a fresh URL (downloads are cached for 30 days)."""
    f = "site" + url
    return f"{url}?v={hashlib.md5(open(f, 'rb').read()).hexdigest()[:8]}" if os.path.exists(f) else url
# Kannada font + set the reader's chosen script before first paint (no flash)
MP_HEAD = ('<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+Kannada:wght@400;600&amp;display=swap" '
           'rel="stylesheet">\n<script>try{var r=document.documentElement;'
           'if(localStorage.getItem("mpScript")==="dev")r.setAttribute("data-script","dev");'
           'if(localStorage.getItem("mpLang")==="kn"){r.setAttribute("data-lang","kn");r.lang="kn";}}catch(e){}</script>')
MP_TOGGLE_JS = """<script>(function(){
  var root=document.documentElement;
  function sync(){
    var dev=root.getAttribute("data-script")==="dev", kn=root.getAttribute("data-lang")==="kn";
    document.querySelectorAll(".mp-script button").forEach(function(b){
      b.setAttribute("aria-pressed", String((b.dataset.s==="dev")===dev));});
    document.querySelectorAll(".mp-lang button").forEach(function(b){
      b.setAttribute("aria-pressed", String((b.dataset.l==="kn")===kn));});
    root.lang = kn ? "kn" : "en";}
  document.querySelectorAll(".mp-script button").forEach(function(b){
    b.addEventListener("click",function(){
      if(b.dataset.s==="dev")root.setAttribute("data-script","dev");else root.removeAttribute("data-script");
      try{localStorage.setItem("mpScript",b.dataset.s);}catch(e){}
      sync();});});
  document.querySelectorAll(".mp-lang button").forEach(function(b){
    b.addEventListener("click",function(){
      if(b.dataset.l==="kn")root.setAttribute("data-lang","kn");else root.removeAttribute("data-lang");
      try{localStorage.setItem("mpLang",b.dataset.l);}catch(e){}
      sync();});});
  sync();})();</script>"""

def to_deva(s):
    """Kannada -> Devanagari. For Saṃskṛta the two Unicode blocks correspond letter for letter
    (Kannada = Devanagari + 0x380). The book's Sanskrit uses only long ಏ/ಓ/ೇ/ೋ, so no short-e/o
    ambiguity arises (checked: none occur in the verses)."""
    out = []
    for ch in s or "":
        o = ord(ch)
        if ch == 'ೆ': out.append('े')
        elif ch == 'ೊ': out.append('ो')
        elif ch == 'ಎ': out.append('ए')
        elif ch == 'ಒ': out.append('ओ')
        elif 0x0C80 <= o <= 0x0CFF: out.append(chr(o - 0x380))
        else: out.append(ch)
    return unicodedata.normalize("NFC", "".join(out))

def _dual(s, cls="", tag="span"):
    c = f" {cls}" if cls else ""
    return (f'<{tag} class="kn-t{c}" lang="sa-Knda">{esc(s)}</{tag}>'
            f'<{tag} class="dv-t{c}" lang="sa-Deva">{esc(to_deva(s))}</{tag}>')

def _mp_toggle():
    return ('<div class="mp-script" role="group" aria-label="Script for the Saṃskṛta text">'
            '<button type="button" data-s="kn" aria-pressed="true" lang="kn">ಕನ್ನಡ</button>'
            '<button type="button" data-s="dev" aria-pressed="false" lang="hi">देवनागरी</button></div>')

def _mp_pdf_size(path=None):
    f = "site" + (path or MP_PDF)
    return f"{os.path.getsize(f) / 1048576:.1f} MB" if os.path.exists(f) else "PDF"

def _mp_has_dev():
    return os.path.exists("site" + MP_PDF_DEV)

def _mp_cap(s):
    return " ".join(w[:1].upper() + w[1:] for w in (s or "").split(" "))

def _mp_bija(d):
    last = d["intro"][-1] if d["intro"] else ""
    return last.rstrip(".") if len(last.replace(" ", "").rstrip(".")) <= 4 else ""

def _mp_letterbar(cur=None):
    return "".join(
        f'<a href="/maatrika-peetha/{d["slug"]}/"{" aria-current=page" if d["slug"] == cur else ""} '
        f'title="{esc(_mp_cap(d["names_iast"]))}">{_dual(d["akshara"])}</a>' for d in maatrika["devatas"])

_KN_DIG = "೦೧೨೩೪೫೬೭೮೯"

def _mp_slokas(verses, deva=False):
    """Numbered ślokas: half-verse lines left-aligned in a centred column, first half ending ।,
    the verse ending ॥ n ॥ (digits in the reader's script). Mantra/colophon lines unnumbered."""
    conv = to_deva if deva else (lambda t: t)
    num = lambda n: conv("".join(_KN_DIG[int(c)] for c in str(n)))
    out = []
    for v in verses:
        lines = [re.sub(r"\s*[।॥]+\s*$", "", l) for l in v["lines"]]
        if v["kind"] != "verse":
            out.append(f'<div class="mp-extra mp-{v["kind"]}">' +
                       "".join(f"<span>{esc(conv(l))}</span>" for l in v["lines"]) + "</div>")
            continue
        spans = []
        for i, l in enumerate(lines):
            last = i == len(lines) - 1
            end = f' <span class="mp-vn">॥&nbsp;{num(v["n"])}&nbsp;॥</span>' if last else "&nbsp;।"
            spans.append(f'<span class="mp-l">{esc(conv(l))}{end}</span>')
        out.append(f'<div class="mp-sl">{"".join(spans)}</div>')
    return "".join(out)

def _mp_verses(stanzas):
    return "".join('<div class="mp-stanza">' + "".join(f'<span>{esc(l)}</span>' for l in st) + '</div>'
                   for st in stanzas)

# ---- English / Kannada bilingual helpers (Mātṛkā Pīṭha pages) ----------------------------
def T(en, kn):
    """Inline text in both languages; CSS shows one according to <html data-lang>."""
    return f'<span class="l-en">{en}</span><span class="l-kn" lang="kn">{kn}</span>'

def TB(tag, en, kn, cls=""):
    """Block element in both languages."""
    c = f" {cls}" if cls else ""
    return f'<{tag} class="l-en{c}">{en}</{tag}><{tag} class="l-kn{c}" lang="kn">{kn}</{tag}>'

def S(k):
    """A Saṃskṛta word/letter shown in the reader's chosen script (Kannada or Devanagari)."""
    return (f'<span lang="sa-Knda" class="kn-inline kn-t">{esc(k)}</span>'
            f'<span lang="sa-Deva" class="kn-inline dv-t">{esc(to_deva(k))}</span>')

def _mp_lang_toggle():
    return ('<div class="mp-lang" role="group" aria-label="Language of the explanations">'
            '<button type="button" data-l="en" aria-pressed="true" lang="en">English</button>'
            '<button type="button" data-l="kn" aria-pressed="false" lang="kn">ಕನ್ನಡ</button></div>')

def _mp_tools():
    """Both switches, labelled: language of the text, and script of the Saṃskṛta verses."""
    return (f'<div class="mp-tools"><span class="mp-tl">{T("Language", "ಭಾಷೆ")}</span>{_mp_lang_toggle()}'
            f'<span class="mp-tl">{T("Verses in", "ಶ್ಲೋಕಗಳ ಲಿಪಿ")}</span>{_mp_toggle()}</div>')

# ---- helpers for the "Why read" and "Sources" sections
def _knda(dev):
    """Devanagari -> Kannada (letter for letter), for showing quotations in the reader's chosen script."""
    return "".join(chr(ord(c) + 0x380) if 0x0900 <= ord(c) <= 0x097F and c not in "।॥" else c for c in dev)

def _q(dev, ref, gloss):
    """A Saṃskṛta quotation block, shown in the selected script, with its reference and translation."""
    return (f'<blockquote class="mp-q"><p class="kn-t" lang="sa-Knda">{esc(_knda(dev))}</p>'
            f'<p class="dv-t" lang="sa-Deva">{esc(dev)}</p><footer>{gloss} <cite>— {ref}</cite></footer></blockquote>')

_MP_CAKRAS = [  # (cakra, where, petals, yoginī, LS nāma, section numbers) — English / Kannada pairs
    (("Ājñā", "ಆಜ್ಞಾ"), ("between the brows", "ಭ್ರೂಮಧ್ಯ"), 2, ("Hākinī", "ಹಾಕಿನೀ"),
     ("haṃsavatī-mukhya-śakti-samanvitā (525)", "ಹಂಸವತೀಮುಖ್ಯಶಕ್ತಿಸಮನ್ವಿತಾ (525)"), [49, 51]),
    (("Viśuddhi", "ವಿಶುದ್ಧಿ"), ("throat", "ಕಂಠ"), 16, ("Ḍākinī", "ಡಾಕಿನೀ"),
     ("amṛtādi-mahāśakti-saṃvṛtā (483)", "ಅಮೃತಾದಿಮಹಾಶಕ್ತಿಸಂವೃತಾ (483)"), list(range(1, 17))),
    (("Anāhata", "ಅನಾಹತ"), ("heart", "ಹೃದಯ"), 12, ("Rākiṇī", "ರಾಕಿಣೀ"),
     ("kālarātryādi-śaktyaugha-vṛtā (491)", "ಕಾಲರಾತ್ರ್ಯಾದಿಶಕ್ತ್ಯೌಘವೃತಾ (491)"), list(range(17, 29))),
    (("Maṇipūra", "ಮಣಿಪೂರ"), ("navel", "ನಾಭಿ"), 10, ("Lākinī", "ಲಾಕಿನೀ"),
     ("ḍāmaryādibhir āvṛtā (498)", "ಡಾಮರ್ಯಾದಿಭಿರಾವೃತಾ (498)"), list(range(29, 39))),
    (("Svādhiṣṭhāna", "ಸ್ವಾಧಿಷ್ಠಾನ"), ("just above the base of the spine", "ಮೂಲಾಧಾರದ ಸ್ವಲ್ಪ ಮೇಲೆ"), 6, ("Kākinī", "ಕಾಕಿನೀ"),
     ("bandhinyādi-samanvitā (511)", "ಬನ್ಧಿನ್ಯಾದಿಸಮನ್ವಿತಾ (511)"), list(range(39, 45))),
    (("Mūlādhāra", "ಮೂಲಾಧಾರ"), ("base of the spine", "ಬೆನ್ನುಹುರಿಯ ತಳ"), 4, ("Sākinī", "ಸಾಕಿನೀ"),
     ("varadādi-niṣevitā (518)", "ವರದಾದಿನಿಷೇವಿತಾ (518)"), list(range(45, 49))),
]

def _mp_cakra_table():
    ds = {d["n"]: d for d in maatrika["devatas"]}
    rows = ""
    for name, where, k, yog, ls, ns in _MP_CAKRAS:
        letters = " ".join(f'<a href="/maatrika-peetha/{ds[n]["slug"]}/" title="{esc(_mp_cap(ds[n]["names_iast"]))}">{_dual(ds[n]["akshara"])}</a>' for n in ns)
        first, last = ds[ns[0]], ds[ns[-1]]
        nm = lambda d: _mp_cap(re.sub(r"devī$", "", d["names_iast"].split()[0]))
        nk = lambda d: re.sub(r"ದೇವೀ$", "", d["names"].split()[0])
        rows += (f'<tr><th>{T(*name)}<span class="sub">{T(*where)}</span></th><td class="num">{k}</td>'
                 f'<td class="mp-cl">{letters}</td><td>{T(esc(nm(first)), esc(nk(first)))} … {T(esc(nm(last)), esc(nk(last)))}'
                 f'<span class="sub">{T(yog[0], yog[1])} · <i>{T(ls[0], ls[1])}</i></span></td></tr>')
    return (f'<div class="mp-tablewrap"><table class="mp-cakras"><thead><tr><th>{T("Cakra", "ಚಕ್ರ")}</th>'
            f'<th class="num">{T("Petals", "ದಳಗಳು")}</th>'
            f'<th>{T("Letters (each links to its goddess)", "ಅಕ್ಷರಗಳು (ಪ್ರತಿಯೊಂದೂ ಅದರ ದೇವತೆಯ ಪುಟಕ್ಕೆ ಕೊಂಡಿ)")}</th>'
            f'<th>{T("Goddesses in this book · Lalitā Sahasranāma", "ಈ ಗ್ರಂಥದ ದೇವತೆಗಳು · ಲಲಿತಾ ಸಹಸ್ರನಾಮ")}</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')

def _mp_why():
    p = lambda en, kn: TB("p", en, kn)
    h3 = lambda en, kn: TB("h3", en, kn)
    return f"""
    <section class="mp-why" id="why">
      {TB("h2", "Why read and recite these verses", "ಈ ಶ್ಲೋಕಗಳನ್ನು ಏಕೆ ಓದಬೇಕು, ಏಕೆ ಪಠಿಸಬೇಕು")}

      {h3("The Mother and her guardian yoginīs", "ಜಗನ್ಮಾತೆ ಮತ್ತು ಅವಳ ರಕ್ಷಕ ಯೋಗಿನಿಯರು")}
      {p(f'This book brings together the goddesses of the letters — one for every letter of the Saṃskṛta alphabet, from {S("ಅ")} to {S("ಕ್ಷ")}. The great hymns of the Divine Mother picture her surrounded by just such powers. The <em>Lalitā Sahasranāma</em> calls her <em>mahācatuḥṣaṣṭikoṭiyoginīgaṇasevitā</em>, "served by the great hosts of sixty-four crore yoginīs" (nāma 237), and <em>mātṛkāvarṇarūpiṇī</em>, "she whose very form is the letters of the alphabet" (nāma 577). In the <em>Devī Māhātmya</em> the Mothers — Brahmāṇī, Māheśvarī, Kaumārī, Vaiṣṇavī, Vārāhī, Nārasiṃhī and Aindrī — come forth to fight at her side (8.13–21); several of the same Mothers guard the upapīṭhas described in this book. And Śaṅkara\'s <em>Annapūrṇā Stotram</em> hails her as',
         f'ಈ ಗ್ರಂಥವು ಅಕ್ಷರಗಳ ದೇವತೆಗಳನ್ನು ಒಂದೆಡೆ ತರುತ್ತದೆ — ಸಂಸ್ಕೃತ ವರ್ಣಮಾಲೆಯ {S("ಅ")} ಯಿಂದ {S("ಕ್ಷ")} ವರೆಗಿನ ಪ್ರತಿಯೊಂದು ಅಕ್ಷರಕ್ಕೂ ಒಬ್ಬ ದೇವತೆ. ಜಗನ್ಮಾತೆಯ ಮಹಾಸ್ತೋತ್ರಗಳು ಅವಳನ್ನು ಇಂತಹ ಶಕ್ತಿಗಳಿಂದ ಸುತ್ತುವರಿದವಳಾಗಿ ಚಿತ್ರಿಸುತ್ತವೆ. <em>ಲಲಿತಾ ಸಹಸ್ರನಾಮ</em> ಅವಳನ್ನು <em>ಮಹಾಚತುಃಷಷ್ಟಿಕೋಟಿಯೋಗಿನೀಗಣಸೇವಿತಾ</em> — "ಅರವತ್ತನಾಲ್ಕು ಕೋಟಿ ಯೋಗಿನಿಯರ ಮಹಾಗಣಗಳಿಂದ ಸೇವಿತಳು" (ನಾಮ 237) — ಎಂದೂ, <em>ಮಾತೃಕಾವರ್ಣರೂಪಿಣೀ</em> — "ಅಕ್ಷರಗಳೇ ತನ್ನ ರೂಪವಾಗಿರುವವಳು" (577) — ಎಂದೂ ಕರೆಯುತ್ತದೆ. <em>ದೇವೀ ಮಾಹಾತ್ಮ್ಯ</em>ದಲ್ಲಿ ಮಾತೃದೇವತೆಯರು — ಬ್ರಹ್ಮಾಣೀ, ಮಾಹೇಶ್ವರೀ, ಕೌಮಾರೀ, ವೈಷ್ಣವೀ, ವಾರಾಹೀ, ನಾರಸಿಂಹೀ ಮತ್ತು ಐಂದ್ರೀ — ಅವಳ ಜೊತೆ ಯುದ್ಧ ಮಾಡಲು ಪ್ರಕಟರಾಗುತ್ತಾರೆ (8.13–21); ಇವರಲ್ಲಿ ಹಲವರು ಈ ಗ್ರಂಥದಲ್ಲಿ ವರ್ಣಿಸಿರುವ ಉಪಪೀಠಗಳನ್ನು ಕಾಯುತ್ತಾರೆ. ಶಂಕರರ <em>ಅನ್ನಪೂರ್ಣಾ ಸ್ತೋತ್ರ</em> ಅವಳನ್ನು ಹೀಗೆ ಸ್ತುತಿಸುತ್ತದೆ:')}
      {_q("आदिक्षान्तसमस्तवर्णनकरी", T("Annapūrṇā Stotram", "ಅನ್ನಪೂರ್ಣಾ ಸ್ತೋತ್ರ"), T("“she who brings forth every letter, from a to kṣa.”", "“ಅಕಾರದಿಂದ ಕ್ಷಕಾರದವರೆಗಿನ ಸಮಸ್ತ ಅಕ್ಷರಗಳನ್ನು ಹೊರಹೊಮ್ಮಿಸುವವಳು.”"))}

      {h3("The letters on the lotuses of the body — Kuṇḍalinī", "ದೇಹದ ಕಮಲಗಳ ಮೇಲಿನ ಅಕ್ಷರಗಳು — ಕುಂಡಲಿನೀ")}
      {p('In the yoga of the cakras, the fifty letters sit on the petals of the six lotuses along the spine: four at the Mūlādhāra, six at the Svādhiṣṭhāna, ten at the Maṇipūra, twelve at the Anāhata, sixteen at the Viśuddhi and two at the Ājñā (<em>Ṣaṭcakranirūpaṇa</em> 4–32). Each petal has its guardian yoginī — and the goddesses of this book are exactly those petal-śaktis. The <em>Lalitā Sahasranāma</em> names them group by group (nāmas 475–527), and Umānandanātha\'s <em>Nityotsava</em> lists all fifty by name in its yoginī-nyāsa:',
         'ಚಕ್ರಯೋಗದಲ್ಲಿ ಐವತ್ತು ಅಕ್ಷರಗಳು ಬೆನ್ನುಹುರಿಯ ಉದ್ದಕ್ಕೂ ಇರುವ ಆರು ಕಮಲಗಳ ದಳಗಳ ಮೇಲೆ ನೆಲೆಸಿವೆ: ಮೂಲಾಧಾರದಲ್ಲಿ ನಾಲ್ಕು, ಸ್ವಾಧಿಷ್ಠಾನದಲ್ಲಿ ಆರು, ಮಣಿಪೂರದಲ್ಲಿ ಹತ್ತು, ಅನಾಹತದಲ್ಲಿ ಹನ್ನೆರಡು, ವಿಶುದ್ಧಿಯಲ್ಲಿ ಹದಿನಾರು ಮತ್ತು ಆಜ್ಞಾ ಚಕ್ರದಲ್ಲಿ ಎರಡು (<em>ಷಟ್ಚಕ್ರನಿರೂಪಣ</em> 4–32). ಪ್ರತಿ ದಳಕ್ಕೂ ಒಬ್ಬ ರಕ್ಷಕ ಯೋಗಿನೀ ಇದ್ದಾಳೆ — ಈ ಗ್ರಂಥದ ದೇವತೆಗಳು ನಿಖರವಾಗಿ ಅದೇ ದಳಶಕ್ತಿಗಳು. <em>ಲಲಿತಾ ಸಹಸ್ರನಾಮ</em> ಅವರನ್ನು ಗುಂಪುಗುಂಪಾಗಿ ಹೆಸರಿಸುತ್ತದೆ (ನಾಮ 475–527); ಉಮಾನಂದನಾಥರ <em>ನಿತ್ಯೋತ್ಸವ</em> ತನ್ನ ಯೋಗಿನೀನ್ಯಾಸದಲ್ಲಿ ಎಲ್ಲ ಐವತ್ತು ಹೆಸರುಗಳನ್ನೂ ನೀಡುತ್ತದೆ:')}
      {_mp_cakra_table()}
      {TB("p", f'Only {S("ಳ")} (Bandhamocinī), the letter that brings this book\'s count to fifty-one, stands outside the fifty petals.', f'ಈ ಗ್ರಂಥದ ಎಣಿಕೆಯನ್ನು ಐವತ್ತೊಂದಕ್ಕೆ ಏರಿಸುವ {S("ಳ")} (ಬನ್ಧಮೋಚಿನೀ) ಅಕ್ಷರ ಮಾತ್ರ ಐವತ್ತು ದಳಗಳ ಹೊರಗಿದೆ.', "mp-small")}
      {p(f'To recite these letters and their goddesses correctly is therefore to touch, petal by petal, the whole path that the Kuṇḍalinī travels from the base of the spine upward. Tradition holds that such recitation grants mastery of speech — eloquence and power in oratory — and helps to rouse that energy from below; and that the goddesses, when pleased, bestow blessings both material and spiritual. The book\'s own verses promise as much. Of the pīṭha of {S("ಕ್ಷ")} it says:',
         f'ಆದ್ದರಿಂದ ಈ ಅಕ್ಷರಗಳನ್ನೂ ಅವುಗಳ ದೇವತೆಗಳನ್ನೂ ಶುದ್ಧವಾಗಿ ಪಠಿಸುವುದೆಂದರೆ, ಕುಂಡಲಿನಿಯು ಬೆನ್ನುಹುರಿಯ ತಳದಿಂದ ಮೇಲಕ್ಕೆ ಸಾಗುವ ಸಂಪೂರ್ಣ ಮಾರ್ಗವನ್ನು ದಳದಳವಾಗಿ ಸ್ಪರ್ಶಿಸುವುದು. ಇಂತಹ ಪಠಣವು ವಾಕ್ಸಿದ್ಧಿಯನ್ನು — ವಾಗ್ಮಿತೆ ಮತ್ತು ಭಾಷಣಶಕ್ತಿಯನ್ನು — ನೀಡುತ್ತದೆ, ಆ ಕುಂಡಲಿನೀ ಶಕ್ತಿಯನ್ನು ಕೆಳಗಿನಿಂದ ಎಚ್ಚರಗೊಳಿಸಲು ನೆರವಾಗುತ್ತದೆ; ಪ್ರಸನ್ನರಾದ ದೇವತೆಗಳು ಐಹಿಕ ಹಾಗೂ ಆಧ್ಯಾತ್ಮಿಕ ಎರಡೂ ಅನುಗ್ರಹಗಳನ್ನು ಕರುಣಿಸುತ್ತಾರೆ ಎಂದು ಸಂಪ್ರದಾಯ ಹೇಳುತ್ತದೆ. ಗ್ರಂಥದ ಶ್ಲೋಕಗಳೂ ಇದೇ ಭರವಸೆಯನ್ನು ನೀಡುತ್ತವೆ. {S("ಕ್ಷ")} ಕಾರದ ಪೀಠದ ಕುರಿತು ಗ್ರಂಥ ಹೀಗೆ ಹೇಳುತ್ತದೆ:')}
      {_q("यत्र ते पतितो देवि तत्र सिद्धिरदूरतः", "§51", T("“Where [your hair] fell, O Devī, there siddhi is not far off.”", "“ದೇವಿ, ನಿನ್ನ [ಕೇಶಪಾಶ] ಎಲ್ಲಿ ಬಿದ್ದಿತೋ, ಅಲ್ಲಿ ಸಿದ್ಧಿ ದೂರವಿಲ್ಲ.”"))}
      {p(f'and around the pīṭha of {S("ಕ")} its upapīṭhas are said to grant the light of Brahma-vidyā (Brāhmī), victory (Kaumārī) and the crushing of enemies (Vārāhī) (<a href="/maatrika-peetha/ka/">§17</a>).',
         f'ಮತ್ತು {S("ಕ")} ಕಾರದ ಪೀಠದ ಸುತ್ತಲಿನ ಉಪಪೀಠಗಳು ಬ್ರಹ್ಮವಿದ್ಯೆಯ ಪ್ರಕಾಶ (ಬ್ರಾಹ್ಮೀ), ಜಯ (ಕೌಮಾರೀ) ಮತ್ತು ಶತ್ರುಮರ್ದನ (ವಾರಾಹೀ) — ಇವನ್ನು ನೀಡುತ್ತವೆ ಎನ್ನಲಾಗಿದೆ (<a href="/maatrika-peetha/ka/">§17</a>).')}

      {h3("Getting the sound right — what the Śikṣā teaches", "ಶುದ್ಧ ಉಚ್ಚಾರಣೆ — ಶಿಕ್ಷಾಶಾಸ್ತ್ರ ಏನು ಹೇಳುತ್ತದೆ")}
      {p('<em>Śikṣā</em>, the science of pronunciation, is the first of the six Vedāṅgas, the limbs of the Veda; the <em>Pāṇinīya Śikṣā</em> calls it the Veda\'s nose (<em>śikṣā ghrāṇaṃ tu vedasya</em>, v. 42). The <em>Taittirīya Upaniṣad</em> opens its teaching with it:',
         'ಉಚ್ಚಾರಣಶಾಸ್ತ್ರವಾದ <em>ಶಿಕ್ಷಾ</em> ವೇದದ ಅಂಗಗಳಾದ ಆರು ವೇದಾಂಗಗಳಲ್ಲಿ ಮೊದಲನೆಯದು; <em>ಪಾಣಿನೀಯ ಶಿಕ್ಷಾ</em> ಅದನ್ನು ವೇದದ ಮೂಗು ಎನ್ನುತ್ತದೆ (<em>ಶಿಕ್ಷಾ ಘ್ರಾಣಂ ತು ವೇದಸ್ಯ</em>, 42). <em>ತೈತ್ತಿರೀಯ ಉಪನಿಷತ್ತು</em> ತನ್ನ ಉಪದೇಶವನ್ನು ಅದರಿಂದಲೇ ಆರಂಭಿಸುತ್ತದೆ:')}
      {_q("शीक्षां व्याख्यास्यामः । वर्णः स्वरः । मात्रा बलम् । साम सन्तानः ।", T("Taittirīya Upaniṣad 1.2.1", "ತೈತ್ತಿರೀಯ ಉಪನಿಷತ್ 1.2.1"), T("“We shall explain pronunciation: the letter, the pitch, the length, the force, the evenness, the joining.”", "“ಉಚ್ಚಾರಣೆಯನ್ನು ವಿವರಿಸುತ್ತೇವೆ: ವರ್ಣ (ಅಕ್ಷರ), ಸ್ವರ, ಮಾತ್ರೆ (ಹ್ರಸ್ವ-ದೀರ್ಘ), ಬಲ (ಪ್ರಯತ್ನ), ಸಾಮ (ಸಮತೆ), ಸಂತಾನ (ಜೋಡಣೆ).”"))}
      {p('The <em>Pāṇinīya Śikṣā</em> warns what a careless utterance does:', 'ಅಜಾಗರೂಕ ಉಚ್ಚಾರಣೆ ಏನು ಮಾಡುತ್ತದೆ ಎಂದು <em>ಪಾಣಿನೀಯ ಶಿಕ್ಷಾ</em> ಎಚ್ಚರಿಸುತ್ತದೆ:')}
      {_q("मन्त्रो हीनः स्वरतो वर्णतो वा मिथ्याप्रयुक्तो न तमर्थमाह । स वाग्वज्रो यजमानं हिनस्ति यथेन्द्रशत्रुः स्वरतोऽपराधात् ॥", T("Pāṇinīya Śikṣā, v. 52", "ಪಾಣಿನೀಯ ಶಿಕ್ಷಾ, ಶ್ಲೋಕ 52"), T("“A mantra uttered wrongly — wanting in pitch or in letter — does not convey its meaning. It becomes a thunderbolt of speech that strikes the one who offers it, as ‘Indraśatru’ did through a fault of accent.”", "“ಸ್ವರದಲ್ಲಾಗಲಿ ವರ್ಣದಲ್ಲಾಗಲಿ ಕೊರತೆಯಿರುವ, ತಪ್ಪಾಗಿ ಪ್ರಯೋಗಿಸಿದ ಮಂತ್ರವು ತನ್ನ ಅರ್ಥವನ್ನು ತಿಳಿಸುವುದಿಲ್ಲ. ಸ್ವರದೋಷದಿಂದ ‘ಇಂದ್ರಶತ್ರು’ ಎಂಬ ಪದವು ಮಾಡಿದಂತೆ, ಅದು ವಾಗ್ವಜ್ರವಾಗಿ ಯಜಮಾನನ ಮೇಲೆಯೇ ಎರಗುತ್ತದೆ.”"))}
      {p('and it names the six virtues of a good reciter — <em>mādhuryam akṣaravyaktiḥ padacchedas tu susvaraḥ | dhairyaṃ layasamarthaṃ ca</em>: sweetness, distinct letters, clear division of words, good tone, composure and steady rhythm (v. 33). That is the purpose of this book: a script you can read with ease, so that every letter is spoken exactly as it should be.',
         'ಉತ್ತಮ ಪಾಠಕನ ಆರು ಗುಣಗಳನ್ನೂ ಅದು ಹೇಳುತ್ತದೆ — <em>ಮಾಧುರ್ಯಮಕ್ಷರವ್ಯಕ್ತಿಃ ಪದಚ್ಛೇದಸ್ತು ಸುಸ್ವರಃ । ಧೈರ್ಯಂ ಲಯಸಮರ್ಥಂ ಚ</em>: ಮಾಧುರ್ಯ, ಸ್ಪಷ್ಟ ಅಕ್ಷರಗಳು, ಸ್ಪಷ್ಟ ಪದವಿಭಾಗ, ಸುಸ್ವರ, ಧೈರ್ಯ ಮತ್ತು ಸ್ಥಿರ ಲಯ (33). ಈ ಗ್ರಂಥದ ಉದ್ದೇಶವೂ ಅದೇ: ಸುಲಭವಾಗಿ ಓದಬಹುದಾದ ಲಿಪಿಯಲ್ಲಿ, ಪ್ರತಿಯೊಂದು ಅಕ್ಷರವನ್ನೂ ಸರಿಯಾಗಿ ಉಚ್ಚರಿಸುವಂತೆ ಮಾಡುವುದು.')}

      {h3("Śabda-brahmopāsanā — worshipping Brahman as sound", "ಶಬ್ದಬ್ರಹ್ಮೋಪಾಸನೆ — ನಾದರೂಪದಲ್ಲಿ ಬ್ರಹ್ಮದ ಉಪಾಸನೆ")}
      {p('The word <em>akṣara</em> means both "letter" and "the imperishable". Bhartṛhari begins the <em>Vākyapadīya</em>:',
         '<em>ಅಕ್ಷರ</em> ಎಂಬ ಪದಕ್ಕೆ "ವರ್ಣ" ಮತ್ತು "ನಾಶವಿಲ್ಲದ್ದು" ಎಂಬ ಎರಡೂ ಅರ್ಥಗಳಿವೆ. ಭರ್ತೃಹರಿ <em>ವಾಕ್ಯಪದೀಯ</em>ವನ್ನು ಹೀಗೆ ಆರಂಭಿಸುತ್ತಾರೆ:')}
      {_q("अनादिनिधनं ब्रह्म शब्दतत्त्वं यदक्षरम् । विवर्ततेऽर्थभावेन प्रक्रिया जगतो यतः ॥", T("Vākyapadīya 1.1", "ವಾಕ್ಯಪದೀಯ 1.1"), T("“Brahman, without beginning or end, whose essence is the Word, the imperishable — it unfolds as the world of meanings, and from it the world proceeds.”", "“ಆದಿ-ಅಂತ್ಯಗಳಿಲ್ಲದ, ಶಬ್ದವೇ ತತ್ತ್ವವಾಗಿರುವ, ಅಕ್ಷರವಾದ ಬ್ರಹ್ಮ — ಅದು ಅರ್ಥಗಳ ಜಗತ್ತಾಗಿ ವಿವರ್ತಿಸುತ್ತದೆ; ಜಗತ್ತಿನ ಪ್ರಕ್ರಿಯೆ ಅದರಿಂದಲೇ.”"))}
      {_q("द्वे ब्रह्मणी वेदितव्ये शब्दब्रह्म परं च यत् । शब्दब्रह्मणि निष्णातः परं ब्रह्माधिगच्छति ॥", T("Maitrāyaṇī Upaniṣad 6.22; cf. Brahmabindu Upaniṣad 17", "ಮೈತ್ರಾಯಣೀ ಉಪನಿಷತ್ 6.22; ಹೋಲಿಸಿ: ಬ್ರಹ್ಮಬಿನ್ದು ಉಪನಿಷತ್ 17"), T("“Two Brahmans are to be known: Brahman as sound, and the Supreme. One who is steeped in the sound-Brahman attains the Supreme Brahman.”", "“ತಿಳಿಯಬೇಕಾದ ಬ್ರಹ್ಮಗಳು ಎರಡು: ಶಬ್ದಬ್ರಹ್ಮ ಮತ್ತು ಪರಬ್ರಹ್ಮ. ಶಬ್ದಬ್ರಹ್ಮದಲ್ಲಿ ನಿಷ್ಣಾತನಾದವನು ಪರಬ್ರಹ್ಮವನ್ನು ಪಡೆಯುತ್ತಾನೆ.”"))}
      {p('The <em>Śiva Sūtras</em> say simply <em>jñānādhiṣṭhānaṃ mātṛkā</em> — "the mātṛkā, the matrix of letters, is the ground of knowledge" (1.4). To recite the fifty letters as fifty goddesses, each sound given its full and correct form, is thus a way of worshipping Brahman in its form as sound: <em>śabda-brahmopāsanā</em>.',
         '<em>ಶಿವಸೂತ್ರ</em>ಗಳು ಸರಳವಾಗಿ <em>ಜ್ಞಾನಾಧಿಷ್ಠಾನಂ ಮಾತೃಕಾ</em> — "ಅಕ್ಷರಗಳ ಮೂಲವಾದ ಮಾತೃಕೆಯೇ ಜ್ಞಾನದ ಆಧಾರ" (1.4) — ಎನ್ನುತ್ತವೆ. ಐವತ್ತು ಅಕ್ಷರಗಳನ್ನು ಐವತ್ತು ದೇವತೆಗಳೆಂದು ಭಾವಿಸಿ, ಪ್ರತಿ ಧ್ವನಿಗೂ ಅದರ ಪೂರ್ಣ ಮತ್ತು ಶುದ್ಧ ರೂಪವನ್ನು ನೀಡಿ ಪಠಿಸುವುದು ನಾದರೂಪದ ಬ್ರಹ್ಮದ ಉಪಾಸನೆ: <em>ಶಬ್ದಬ್ರಹ್ಮೋಪಾಸನೆ</em>.')}
    </section>"""

def _mp_sources():
    A = lambda url, t: f'<a href="{url}" target="_blank" rel="noopener">{t}</a>'
    li = lambda en, kn: TB("li", en, kn)
    return f"""
    <div class="panel mp-sources" id="sources">
      <div class="panel-head">{TB("h2", "Sources of the verses — references", "ಶ್ಲೋಕಗಳ ಆಕರಗಳು — ಉಲ್ಲೇಖಗಳು")}</div>
      {TB("p", "<strong>What the book says.</strong> The foreword names no individual texts; it says only that the passages were gathered from mantra and tantra texts and from the Purāṇas (<em>mantra-tantra-grantha-gatān paurāṇikāṃś ca bhāgān</em>). As identified by the Kannada transliterator, Sudarshan Ravi, they come from tantras such as the <strong>Rudrayāmala</strong> and the <strong>Siddha-Śābara Tantra</strong>, and others of that class.",
             "<strong>ಗ್ರಂಥ ಏನು ಹೇಳುತ್ತದೆ.</strong> ಪ್ರಸ್ತಾವನೆ ಯಾವುದೇ ನಿರ್ದಿಷ್ಟ ಗ್ರಂಥವನ್ನು ಹೆಸರಿಸುವುದಿಲ್ಲ; ಭಾಗಗಳನ್ನು ಮಂತ್ರ-ತಂತ್ರ ಗ್ರಂಥಗಳಿಂದಲೂ ಪುರಾಣಗಳಿಂದಲೂ ಸಂಗ್ರಹಿಸಲಾಗಿದೆ ಎಂದು ಮಾತ್ರ ಹೇಳುತ್ತದೆ (<em>ಮನ್ತ್ರ-ತನ್ತ್ರ-ಗ್ರನ್ಥ-ಗತಾನ್ ಪೌರಾಣಿಕಾಂಶ್ಚ ಭಾಗಾನ್</em>). ಕನ್ನಡ ಲಿಪ್ಯಂತರಕಾರರಾದ ಸುದರ್ಶನ ರವಿ ಅವರ ಪ್ರಕಾರ, ಇವು <strong>ರುದ್ರಯಾಮಲ</strong>, <strong>ಸಿದ್ಧ-ಶಾಬರ ತನ್ತ್ರ</strong> ಮತ್ತು ಆ ವರ್ಗದ ಇತರ ತಂತ್ರಗಳಿಂದ ಬಂದವು.")}
      {TB("p", "<strong>What we have traced so far</strong> in printed editions (December 2026):", "<strong>ಇದುವರೆಗೆ ಮುದ್ರಿತ ಆವೃತ್ತಿಗಳಲ್ಲಿ ನಾವು ಪತ್ತೆಹಚ್ಚಿರುವುದು</strong> (ಡಿಸೆಂಬರ್ 2026):")}
      <ol class="mp-refs">
        {li("<strong>The lists of the letters' tantric names</strong> are drawn, often word for word, from three lexicons printed together in the <em>Tantrābhidhāna</em>: the <em>Mantrābhidhāna</em>, the <em>Prakārāntara-mantrābhidhāna</em> and Mahīdāsa's <em>Mātṛkānighaṇṭu</em>. For example, Mantrābhidhāna v. 1 — <em>a-kāraḥ keśavo viṣṇuḥ śrīkaṇṭho'pi svarādikaḥ | mastakañ ca lalāṭañ ca hastaś ca varavarṇini</em> — is the opening of <a href=\"/maatrika-peetha/a/\">§1</a>.",
            "<strong>ಅಕ್ಷರಗಳ ತಾಂತ್ರಿಕ ನಾಮಗಳ ಪಟ್ಟಿಗಳನ್ನು</strong> <em>ತನ್ತ್ರಾಭಿಧಾನ</em>ದಲ್ಲಿ ಒಟ್ಟಿಗೆ ಮುದ್ರಿತವಾದ ಮೂರು ನಿಘಂಟುಗಳಿಂದ, ಹಲವೆಡೆ ಪದಶಃ, ತೆಗೆದುಕೊಳ್ಳಲಾಗಿದೆ: <em>ಮನ್ತ್ರಾಭಿಧಾನ</em>, <em>ಪ್ರಕಾರಾನ್ತರ-ಮನ್ತ್ರಾಭಿಧಾನ</em> ಮತ್ತು ಮಹೀದಾಸರ <em>ಮಾತೃಕಾನಿಘಣ್ಟು</em>. ಉದಾಹರಣೆಗೆ ಮನ್ತ್ರಾಭಿಧಾನದ ಮೊದಲ ಶ್ಲೋಕ — <em>ಅ-ಕಾರಃ ಕೇಶವೋ ವಿಷ್ಣುಃ ಶ್ರೀಕಣ್ಠೋಽಪಿ ಸ್ವರಾದಿಕಃ । ಮಸ್ತಕಞ್ಚ ಲಲಾಟಞ್ಚ ಹಸ್ತಶ್ಚ ವರವರ್ಣಿನಿ</em> — <a href=\"/maatrika-peetha/a/\">§1</a> ರ ಆರಂಭ.")}
        {li("<strong>The fifty pīṭhas in alphabetical order</strong> — Kāmarūpa for <em>a</em>, Vārāṇasī for <em>ā</em>, Nepāla for <em>i</em> … Chāyācchatra for <em>kṣa</em> — follow the mātṛkā-pīṭha-nyāsa of the <em>Jñānārṇava Tantra</em> (14.111–124): <em>kāmarūpaṃ mahāpīṭhaṃ pīṭhaṃ vārāṇasī tataḥ … pañcāśat-pīṭha-vinyāsaṃ mātṛkāvan nyaset sadā</em>. The same scheme appears in the <em>Bṛhannīla Tantra</em> (paṭala 5) and Kṛṣṇānanda's <em>Tantrasāra</em>, as D. C. Sircar documents.",
            "<strong>ಅಕಾರಾದಿ ಕ್ರಮದ ಐವತ್ತು ಪೀಠಗಳು</strong> — ಅ-ಕಾರಕ್ಕೆ ಕಾಮರೂಪ, ಆ-ಕಾರಕ್ಕೆ ವಾರಾಣಸೀ, ಇ-ಕಾರಕ್ಕೆ ನೇಪಾಲ … ಕ್ಷ-ಕಾರಕ್ಕೆ ಛಾಯಾಚ್ಛತ್ರ — <em>ಜ್ಞಾನಾರ್ಣವ ತನ್ತ್ರ</em>ದ ಮಾತೃಕಾ-ಪೀಠ-ನ್ಯಾಸವನ್ನು ಅನುಸರಿಸುತ್ತವೆ (14.111–124): <em>ಕಾಮರೂಪಂ ಮಹಾಪೀಠಂ ಪೀಠಂ ವಾರಾಣಸೀ ತತಃ … ಪಞ್ಚಾಶತ್ಪೀಠವಿನ್ಯಾಸಂ ಮಾತೃಕಾವನ್ನ್ಯಸೇತ್ಸದಾ</em>. ಡಿ. ಸಿ. ಸರ್ಕಾರ್ ದಾಖಲಿಸಿರುವಂತೆ, ಇದೇ ಕ್ರಮ <em>ಬೃಹನ್ನೀಲ ತನ್ತ್ರ</em>ದಲ್ಲೂ (ಪಟಲ 5) ಕೃಷ್ಣಾನಂದರ <em>ತನ್ತ್ರಸಾರ</em>ದಲ್ಲೂ ಇದೆ.")}
        {li("<strong>Rudrayāmala.</strong> The <em>Uttaratantra</em> of the Rudrayāmala invokes, in a kavaca of paṭala 74, <em>kāmarūpākhya-pīṭhādi pañcāśat pīṭha-devatāḥ</em> — \"the fifty pīṭha-deities beginning with Kāmarūpa\" (v. 47); and, as Sircar notes, the Rudrayāmala places Kāmarūpa at the yoni, as this book does for <em>a</em>.",
            "<strong>ರುದ್ರಯಾಮಲ.</strong> ರುದ್ರಯಾಮಲದ <em>ಉತ್ತರತನ್ತ್ರ</em>ವು 74ನೇ ಪಟಲದ ಒಂದು ಕವಚದಲ್ಲಿ <em>ಕಾಮರೂಪಾಖ್ಯಪೀಠಾದಿ ಪಞ್ಚಾಶತ್ ಪೀಠದೇವತಾಃ</em> — \"ಕಾಮರೂಪದಿಂದ ಆರಂಭವಾಗುವ ಐವತ್ತು ಪೀಠದೇವತೆಗಳು\" (ಶ್ಲೋಕ 47) — ಎಂದು ಆವಾಹಿಸುತ್ತದೆ; ಸರ್ಕಾರ್ ಗಮನಿಸುವಂತೆ, ಈ ಗ್ರಂಥವು ಅ-ಕಾರದ ಪೀಠದ ಕುರಿತು ಹೇಳುವಂತೆಯೇ ರುದ್ರಯಾಮಲವೂ ಕಾಮರೂಪವನ್ನು ಯೋನಿಸ್ಥಾನವೆನ್ನುತ್ತದೆ.")}
        {li("<strong>The fifty letter-goddesses</strong> (Amṛtā … Kṣamāvatī) are the yoginīs of the Śrīvidyā tradition: listed in the <em>Brahmāṇḍa Purāṇa</em> (Lalitopākhyāna, ch. 44), named group by group in the <em>Lalitā Sahasranāma</em> (nāmas 475–527), and given in full in Umānandanātha's <em>Nityotsava</em>.",
            "<strong>ಐವತ್ತು ಅಕ್ಷರದೇವತೆಗಳು</strong> (ಅಮೃತಾ … ಕ್ಷಮಾವತೀ) ಶ್ರೀವಿದ್ಯಾ ಸಂಪ್ರದಾಯದ ಯೋಗಿನಿಯರು: <em>ಬ್ರಹ್ಮಾಣ್ಡ ಪುರಾಣ</em>ದ ಲಲಿತೋಪಾಖ್ಯಾನದಲ್ಲಿ (ಅಧ್ಯಾಯ 44) ಪಟ್ಟಿಯಾಗಿ, <em>ಲಲಿತಾ ಸಹಸ್ರನಾಮ</em>ದಲ್ಲಿ ಗುಂಪುಗುಂಪಾಗಿ (475–527), ಮತ್ತು ಉಮಾನಂದನಾಥರ <em>ನಿತ್ಯೋತ್ಸವ</em>ದಲ್ಲಿ ಸಂಪೂರ್ಣವಾಗಿ ಉಲ್ಲೇಖಗೊಂಡಿದ್ದಾರೆ.")}
        {li("<strong>Not yet traced in any printed edition:</strong> the dhyāna verses, the second names of the goddesses (Ajāmukhī, Atharviṇī …), and the verses on each pīṭha and its upapīṭhas. These most likely come from tantras that survive mainly in manuscripts or in living lineages — no critical edition of the Siddha-Śābara Tantra is accessible — or from the Tamil booklet on which the book is based. If you can identify a source, please <a href=\"/comments/\">tell us</a>.",
            "<strong>ಇನ್ನೂ ಯಾವುದೇ ಮುದ್ರಿತ ಆವೃತ್ತಿಯಲ್ಲಿ ಪತ್ತೆಯಾಗದವು:</strong> ಧ್ಯಾನಶ್ಲೋಕಗಳು, ದೇವತೆಗಳ ಎರಡನೆಯ ನಾಮಗಳು (ಅಜಾಮುಖೀ, ಅಥರ್ವಿಣೀ …), ಮತ್ತು ಪ್ರತಿ ಪೀಠದ ಹಾಗೂ ಅದರ ಉಪಪೀಠಗಳ ಶ್ಲೋಕಗಳು. ಇವು ಬಹುಶಃ ಮುಖ್ಯವಾಗಿ ಹಸ್ತಪ್ರತಿಗಳಲ್ಲಿ ಅಥವಾ ಜೀವಂತ ಗುರುಪರಂಪರೆಗಳಲ್ಲಿ ಉಳಿದಿರುವ ತಂತ್ರಗಳಿಂದ ಬಂದಿರಬೇಕು — ಸಿದ್ಧ-ಶಾಬರ ತನ್ತ್ರದ ಯಾವುದೇ ಪರಿಷ್ಕೃತ ಆವೃತ್ತಿ ಲಭ್ಯವಿಲ್ಲ — ಅಥವಾ ಈ ಗ್ರಂಥಕ್ಕೆ ಆಧಾರವಾದ ತಮಿಳು ಕಿರುಪುಸ್ತಕದಿಂದ. ನೀವು ಯಾವುದೇ ಆಕರವನ್ನು ಗುರುತಿಸಬಲ್ಲಿರಾದರೆ ದಯವಿಟ್ಟು <a href=\"/comments/\">ತಿಳಿಸಿ</a>.")}
      </ol>
      <details class="mp-bib"><summary>{T("Editions and works consulted", "ಪರಿಶೀಲಿಸಿದ ಆವೃತ್ತಿಗಳು ಮತ್ತು ಕೃತಿಗಳು")}</summary>
        <ul>
          <li><em>Tantrābhidhāna</em> (Mantrābhidhāna, Prakārāntara-mantrābhidhāna, Bījanighaṇṭu, Mātṛkānighaṇṭu of Mahīdāsa, Mudrānighaṇṭu), ed. Tārānātha Vidyāratna, Tantrik Texts vol. I, ed. Arthur Avalon. London: Luzac; Calcutta: Sanskrit Press Depository, 1913; 2nd ed. Pañcānana Bhaṭṭācārya, 1937. {A("https://archive.org/details/ksu.ai108.tantriktextsvol10000.vol-1", "archive.org")}</li>
          <li><em>Jñānārṇava Tantra</em>, Ānandāśrama Sanskrit Series 69, Poona: Ānandāśrama, 2nd ed. 1952; paṭala 14. {A("https://archive.org/details/jnanarnava-tantra", "archive.org")}</li>
          <li><em>Rudrayāmalam (Uttaratantram)</em>, ed. Rāmaprasāda Tripāṭhī, Vārāṇasī: Sampūrṇānanda Saṃskṛta Viśvavidyālaya, vol. 2; paṭala 74. {A("https://archive.org/details/rudrayamalauttaratantraramaprasadtriparthivol2sampoornanaduniversity_202003_330_N", "archive.org")}</li>
          <li><em>Bṛhannīlatantra</em>, ed. Madhusūdan Kaul, Srinagar 1941; paṭala 5.</li>
          <li>D. C. Sircar, <em>The Śākta Pīṭhas</em>, rev. ed., Delhi: Motilal Banarsidass, 1973 (first publ. JRASB Letters XIV, 1948), pp. 17–23. {A("https://archive.org/details/TheSaktaPithasDCSirkar", "archive.org")}</li>
          <li><em>Brahmāṇḍa Purāṇa</em>, Lalitopākhyāna ch. 44 (Veṅkaṭeśvara Press ed.). {A("https://gretil.sub.uni-goettingen.de/gretil/corpustei/transformations/plaintext/sa_brahmANDapurANa.txt", "GRETIL")}</li>
          <li><em>Lalitā Sahasranāma</em> with Bhāskararāya's <em>Saubhāgyabhāskara</em>; Umānandanātha, <em>Nityotsava</em>, Gaekwad's Oriental Series 23, Baroda 1948, pp. 81–82.</li>
          <li>Pūrṇānanda, <em>Ṣaṭcakranirūpaṇa</em>, in Arthur Avalon, <em>The Serpent Power</em>, London: Luzac, 1919.</li>
          <li><em>Pāṇinīya Śikṣā</em>, ed. Manomohan Ghosh, Calcutta 1938 (Ṛk recension, vv. 32–33, 41–42, 52); <em>Taittirīya Upaniṣad</em> 1.2; <em>Maitrāyaṇī Upaniṣad</em> 6.22; Bhartṛhari, <em>Vākyapadīya</em> 1.1; <em>Śiva Sūtra</em> 1.4; <em>Devī Māhātmya</em> 8.13–21; Śaṅkara (attr.), <em>Annapūrṇā Stotram</em>.</li>
        </ul>
      </details>
      {TB("p", "<em>This section, like the rest of the website, was prepared with Claude, an AI model made by Anthropic, and reviewed by the author. Who did what is set out on the <a href=\"/about/#claude\">About</a> page.</em>", "<em>ಈ ವಿಭಾಗವನ್ನೂ, ಜಾಲತಾಣದ ಉಳಿದ ಭಾಗದಂತೆ, Anthropic ಸಂಸ್ಥೆಯ AI ಮಾದರಿ Claude ನೆರವಿನಿಂದ ಸಿದ್ಧಪಡಿಸಲಾಗಿದೆ; ಲೇಖಕರು ಪರಿಶೀಲಿಸಿದ್ದಾರೆ. ಯಾರು ಏನು ಮಾಡಿದರು ಎಂಬುದು <a href=\"/about/#claude\">ಕುರಿತು</a> ಪುಟದಲ್ಲಿದೆ.</em>")}
    </div>"""


def build_maatrika_index():
    ds = maatrika["devatas"]
    card = lambda d: (f'<a class="mp-card" href="/maatrika-peetha/{d["slug"]}/">'
                      f'<span class="mp-n">{d["n"]}</span>{_dual(d["akshara"], "mp-ak")}'
                      f'{_dual(d["names"], "mp-nm")}'
                      f'<span class="mp-ia l-en">{esc(d["names_iast"])}</span></a>')
    vowels = "".join(card(d) for d in ds[:16])
    cons = "".join(card(d) for d in ds[16:])
    pre = maatrika["front"]["preface"]
    preface = (f'<p class="kn-t" lang="sa-Knda">{"<br>".join(esc(l) for l in pre)}</p>'
               f'<p class="dv-t" lang="sa-Deva">{"<br>".join(esc(to_deva(l)) for l in pre)}</p>')
    D = lambda s: _dual(s, "kn-inline")        # inline Saṃskṛta example in either script
    li = lambda en, kn: TB("li", en, kn)
    dev_pdf = (f'<a class="mp-btn ghost" href="{_ver(MP_PDF_DEV)}" download>⬇ <span lang="hi">देवनागरी</span> PDF — '
               f'{T("Saṃskṛta edition", "ಸಂಸ್ಕೃತ ಆವೃತ್ತಿ")} ({_mp_pdf_size(MP_PDF_DEV)})</a>') if _mp_has_dev() else ''
    body = f"""
    <div class="mp-hero">
      <img class="mp-cover" src="/maatrika-peetha/img/cover.jpg" width="401" height="496" alt="The Goddess seated on a lotus — cover image of Pañcāśat Pīṭha Rahasyam">
      <div>
        <div class="mp-title">{_dual("ಪಞ್ಚಾಶತ್ ಪೀಠ ರಹಸ್ಯಮ್")}</div>
        <h1>{T("Pañcāśat Pīṭha Rahasyam", "ಐವತ್ತು ಪೀಠಗಳ ರಹಸ್ಯ")}</h1>
        {TB("p", "<em>The Secret of the Fifty Seats.</em> The prayers that invoke the <strong>Mātṛkā goddesses</strong> — the akṣara-devatās who preside over each letter of the Saṃskṛta alphabet — transliterated into Kannada script for clearer pronunciation, and readable here in Devanagari too.",
                "ಸಂಸ್ಕೃತ ವರ್ಣಮಾಲೆಯ ಪ್ರತಿಯೊಂದು ಅಕ್ಷರಕ್ಕೂ ಅಧಿಷ್ಠಾತ್ರಿಯರಾದ ಅಕ್ಷರದೇವತೆಗಳೆಂಬ <strong>ಮಾತೃಕಾ ದೇವಿಯರನ್ನು</strong> ಆವಾಹಿಸುವ ಸ್ತುತಿಗಳು — ಶುದ್ಧ ಉಚ್ಚಾರಣೆಗಾಗಿ ಕನ್ನಡ ಲಿಪಿಗೆ ಲಿಪ್ಯಂತರಿಸಲಾಗಿದೆ; ಇಲ್ಲಿ ದೇವನಾಗರೀ ಲಿಪಿಯಲ್ಲೂ ಓದಬಹುದು.", "mp-lead")}
        {_mp_tools()}
        <p class="mp-actions"><a class="mp-btn" href="#letters">{T("Read letter by letter ↓", "ಅಕ್ಷರದಿಂದ ಅಕ್ಷರಕ್ಕೆ ಓದಿ ↓")}</a> <a class="mp-btn ghost" href="#why">{T("Why read this?", "ಏಕೆ ಓದಬೇಕು?")}</a> <a class="mp-btn ghost" href="#sources">{T("Sources", "ಆಕರಗಳು")}</a></p>
        <p class="mp-actions mp-dl"><a class="mp-btn ghost" href="{_ver(MP_PDF_KN)}" download>⬇ <span lang="kn">ಕನ್ನಡ</span> PDF — {T("revised edition", "ಪರಿಷ್ಕೃತ ಆವೃತ್ತಿ")} ({_mp_pdf_size(MP_PDF_KN)})</a>
          {dev_pdf}
          <a class="mp-btn ghost" href="{_ver(MP_PDF)}" download>⬇ {T("The original book, as printed", "ಮೂಲ ಮುದ್ರಿತ ಪುಸ್ತಕ")} ({_mp_pdf_size()})</a></p>
      </div>
    </div>

    <div class="prose mp-intro">
      {TB("h2", "The letters as mothers", "ಅಕ್ಷರಗಳೇ ಮಾತೃಕೆಗಳು")}
      {TB("p", "In the tantric traditions the letters of the alphabet are not mere signs. They are the <em>mātṛkās</em> — literally \"little mothers\" — because every mantra, every word and every meaning is born from them. Each letter has a goddess who presides over it, an <em>akṣara-devatā</em> or <em>yoginī</em>, and a <em>pīṭha</em>: a seat on earth where her power is held to be especially present. To pronounce a letter correctly is, in this view, to call on that goddess by her own sound.",
             "ತಾಂತ್ರಿಕ ಸಂಪ್ರದಾಯಗಳಲ್ಲಿ ವರ್ಣಮಾಲೆಯ ಅಕ್ಷರಗಳು ಕೇವಲ ಚಿಹ್ನೆಗಳಲ್ಲ. ಪ್ರತಿಯೊಂದು ಮಂತ್ರ, ಪ್ರತಿಯೊಂದು ಪದ, ಪ್ರತಿಯೊಂದು ಅರ್ಥ ಅವುಗಳಿಂದಲೇ ಹುಟ್ಟುವುದರಿಂದ ಅವು <em>ಮಾತೃಕೆಗಳು</em> — ಅಕ್ಷರಶಃ \"ಪುಟ್ಟ ತಾಯಂದಿರು\". ಪ್ರತಿ ಅಕ್ಷರಕ್ಕೂ ಅಧಿಷ್ಠಾತ್ರಿಯಾದ ಒಬ್ಬ <em>ಅಕ್ಷರದೇವತೆ</em> ಅಥವಾ <em>ಯೋಗಿನೀ</em> ಇದ್ದಾಳೆ; ಮತ್ತು ಅವಳ ಶಕ್ತಿ ವಿಶೇಷವಾಗಿ ನೆಲೆಸಿರುವ ಭೂಮಿಯ ಮೇಲಿನ ಒಂದು ಸ್ಥಾನ — <em>ಪೀಠ</em> — ಇದೆ. ಈ ದೃಷ್ಟಿಯಲ್ಲಿ ಒಂದು ಅಕ್ಷರವನ್ನು ಶುದ್ಧವಾಗಿ ಉಚ್ಚರಿಸುವುದೆಂದರೆ ಆ ದೇವತೆಯನ್ನು ಅವಳದೇ ನಾದದಿಂದ ಕರೆಯುವುದು.")}

      {TB("h2", "The fifty seats", "ಐವತ್ತು ಪೀಠಗಳು")}
      {TB("p", f"The pīṭhas come from the story of Satī. When she gave up her body at her father Dakṣa's sacrifice, Śiva wandered the worlds carrying it; Viṣṇu's discus cut the body apart, and wherever a part of it fell a pīṭha arose. The verses of this book tie the letters to these seats. {S('ಅ')} arises at Kāmarūpa, called the first pīṭha; {S('ಋ')} at Pūrṇagiri, where her nose fell; {S('ೠ')} at Arbudācala; {S('ಕ')} at Śrīpīṭha, where her head fell; and the last letter, {S('ಕ್ಷ')}, at Chatrapīṭha (Chāyācchatra), where her braided hair fell. The title speaks of <em>fifty</em> — pañcāśat, the traditional count of the mātṛkā letters; the book's sequence runs to fifty-one, from {S('ಅ')} to {S('ಕ್ಷ')}, and includes {S('ಳ')}.",
             f"ಪೀಠಗಳ ಮೂಲ ಸತೀದೇವಿಯ ಕಥೆಯಲ್ಲಿದೆ. ತಂದೆ ದಕ್ಷನ ಯಜ್ಞದಲ್ಲಿ ಅವಳು ದೇಹತ್ಯಾಗ ಮಾಡಿದಾಗ, ಶಿವನು ಆ ದೇಹವನ್ನು ಹೊತ್ತು ಲೋಕಗಳನ್ನೆಲ್ಲ ಅಲೆದನು; ವಿಷ್ಣುವಿನ ಚಕ್ರವು ಆ ದೇಹವನ್ನು ಛೇದಿಸಿತು, ಅದರ ಭಾಗಗಳು ಬಿದ್ದೆಡೆಯಲ್ಲೆಲ್ಲ ಒಂದೊಂದು ಪೀಠ ಉದಿಸಿತು. ಈ ಗ್ರಂಥದ ಶ್ಲೋಕಗಳು ಅಕ್ಷರಗಳನ್ನು ಈ ಪೀಠಗಳಿಗೆ ಜೋಡಿಸುತ್ತವೆ. {S('ಅ')} ಆದಿಪೀಠವೆನಿಸಿದ ಕಾಮರೂಪದಲ್ಲಿ ಉದಿಸುತ್ತದೆ; {S('ಋ')} ದೇವಿಯ ನಾಸಿಕ ಬಿದ್ದ ಪೂರ್ಣಗಿರಿಯಲ್ಲಿ; {S('ೠ')} ಅರ್ಬುದಾಚಲದಲ್ಲಿ; {S('ಕ')} ಶಿರಸ್ಸು ಬಿದ್ದ ಶ್ರೀಪೀಠದಲ್ಲಿ; ಕೊನೆಯ ಅಕ್ಷರ {S('ಕ್ಷ')} ಕೇಶಪಾಶ ಬಿದ್ದ ಛತ್ರಪೀಠದಲ್ಲಿ. ಶೀರ್ಷಿಕೆ <em>ಐವತ್ತು</em> (ಪಞ್ಚಾಶತ್) ಎನ್ನುತ್ತದೆ — ಇದು ಮಾತೃಕಾಕ್ಷರಗಳ ಸಾಂಪ್ರದಾಯಿಕ ಎಣಿಕೆ; ಗ್ರಂಥದ ಕ್ರಮದಲ್ಲಿ {S('ಅ')} ಯಿಂದ {S('ಕ್ಷ')} ವರೆಗೆ, {S('ಳ')} ಸಹಿತ, ಐವತ್ತೊಂದು ಅಕ್ಷರಗಳಿವೆ.")}
    </div>
    {_mp_why()}
    <div class="prose mp-intro">
      {TB("h2", "What each letter's page holds", "ಪ್ರತಿ ಅಕ್ಷರದ ಪುಟದಲ್ಲಿ ಏನಿದೆ")}
      <ol class="mp-what">
        {li(f"<strong>Her names and bīja.</strong> Every section opens with the formula <em>mātṛkā-pīṭha-rūpiṇī</em> — \"she who has the form of the letter's seat\" — then the goddess's names (often two, such as Amṛtā and Ajāmukhī for {S('ಅ')}) and her seed-syllable, the <em>bīja</em>: {S('ಅಂ, ಕಂ, ಹಂ')}…",
            f"<strong>ದೇವಿಯ ನಾಮಗಳು ಮತ್ತು ಬೀಜ.</strong> ಪ್ರತಿ ಭಾಗವೂ <em>ಮಾತೃಕಾಪೀಠರೂಪಿಣೀ</em> — \"ಅಕ್ಷರದ ಪೀಠವೇ ರೂಪವಾಗಿರುವವಳು\" — ಎಂಬ ಸೂತ್ರದಿಂದ ಆರಂಭವಾಗುತ್ತದೆ; ನಂತರ ದೇವಿಯ ನಾಮಗಳು (ಸಾಮಾನ್ಯವಾಗಿ ಎರಡು — ಉದಾಹರಣೆಗೆ {S('ಅ')} ಕಾರಕ್ಕೆ ಅಮೃತಾ ಮತ್ತು ಅಜಾಮುಖೀ) ಮತ್ತು ಅವಳ ಬೀಜಾಕ್ಷರ ಬರುತ್ತವೆ: {S('ಅಂ, ಕಂ, ಹಂ')}…")}
        {li("<strong>Her dhyāna.</strong> A line drawing of the goddess and the verse for meditating on her form: her colour, her mount, her faces and arms, and what she holds in her right and left hands. Ajāmukhī, for instance, is red, rides a swan and wears white, with bow and the boon-giving gesture on the right, arrow and the fear-dispelling gesture on the left.",
            "<strong>ಧ್ಯಾನ.</strong> ದೇವಿಯ ರೇಖಾಚಿತ್ರ ಮತ್ತು ಅವಳ ರೂಪವನ್ನು ಧ್ಯಾನಿಸಲು ಶ್ಲೋಕ: ಅವಳ ವರ್ಣ, ವಾಹನ, ಮುಖಗಳು ಮತ್ತು ಭುಜಗಳು, ಬಲ-ಎಡ ಕೈಗಳಲ್ಲಿ ಹಿಡಿದಿರುವ ಆಯುಧ-ಮುದ್ರೆಗಳು. ಉದಾಹರಣೆಗೆ ಅಜಾಮುಖೀ ರಕ್ತವರ್ಣೆ, ಹಂಸವಾಹನೆ, ಶ್ವೇತವಸ್ತ್ರಧಾರಿಣಿ; ಬಲದಲ್ಲಿ ಧನುಸ್ಸು ಮತ್ತು ವರಮುದ್ರೆ, ಎಡದಲ್ಲಿ ಬಾಣ ಮತ್ತು ಅಭಯಮುದ್ರೆ.")}
        {li(f"<strong>The letter's many names.</strong> Long verse-lists of the secret names by which the tantras refer to the letter — gods, powers, elements, and the places on the body where it is set in <em>nyāsa</em>. {S('ಅ')} alone is Keśava, Viṣṇu, Śrīkaṇṭha, Amṛta, Brahmā and \"the first of the praṇava\", among dozens more.",
            f"<strong>ಅಕ್ಷರದ ಅನೇಕ ನಾಮಗಳು.</strong> ತಂತ್ರಗಳು ಆ ಅಕ್ಷರವನ್ನು ಸೂಚಿಸಲು ಬಳಸುವ ರಹಸ್ಯ ನಾಮಗಳ ದೀರ್ಘ ಶ್ಲೋಕಪಟ್ಟಿಗಳು — ದೇವತೆಗಳು, ಶಕ್ತಿಗಳು, ತತ್ತ್ವಗಳು, ಮತ್ತು <em>ನ್ಯಾಸ</em>ದಲ್ಲಿ ಅದನ್ನು ಇಡುವ ದೇಹದ ಸ್ಥಾನಗಳು. {S('ಅ')} ಒಂದಕ್ಕೇ ಕೇಶವ, ವಿಷ್ಣು, ಶ್ರೀಕಂಠ, ಅಮೃತ, ಬ್ರಹ್ಮಾ ಮತ್ತು \"ಪ್ರಣವದ ಆದಿ\" ಮುಂತಾದ ಹತ್ತಾರು ನಾಮಗಳಿವೆ.")}
        {li("<strong>Its pīṭha and upapīṭhas.</strong> Which part of Satī fell there and what the place bestows — and, for thirteen of the letters, the lesser seats (<em>upapīṭhas</em>) around it where her ornaments fell, each held by one of the Mothers: Brāhmī, Māheśvarī, Kaumārī, Vaiṣṇavī, Vārāhī, Cāmuṇḍā, Mahālakṣmī.",
            "<strong>ಪೀಠ ಮತ್ತು ಉಪಪೀಠಗಳು.</strong> ಅಲ್ಲಿ ಸತೀದೇವಿಯ ಯಾವ ಅಂಗ ಬಿದ್ದಿತು, ಆ ಸ್ಥಳ ಏನನ್ನು ಕರುಣಿಸುತ್ತದೆ — ಮತ್ತು ಹದಿಮೂರು ಅಕ್ಷರಗಳಿಗೆ, ಅವಳ ಆಭರಣಗಳು ಬಿದ್ದ ಸುತ್ತಲಿನ <em>ಉಪಪೀಠ</em>ಗಳು; ಪ್ರತಿಯೊಂದನ್ನೂ ಒಬ್ಬ ಮಾತೃದೇವತೆ ಕಾಯುತ್ತಾಳೆ: ಬ್ರಾಹ್ಮೀ, ಮಾಹೇಶ್ವರೀ, ಕೌಮಾರೀ, ವೈಷ್ಣವೀ, ವಾರಾಹೀ, ಚಾಮುಂಡಾ, ಮಹಾಲಕ್ಷ್ಮೀ.")}
      </ol>

      {TB("h2", "How to use these pages", "ಈ ಪುಟಗಳನ್ನು ಹೇಗೆ ಬಳಸುವುದು")}
      <ul>
        {li("<strong>Choose your language and script.</strong> The <span lang=\"en\">English</span> / <span lang=\"kn\">ಕನ್ನಡ</span> buttons switch the language of these explanations; the <span lang=\"kn\">ಕನ್ನಡ</span> / <span lang=\"hi\">देवनागरी</span> buttons switch the script of the Saṃskṛta verses. Your choices are remembered on every page. The Kannada is the book's own text; the Devanagari is converted from it letter for letter — the two scripts correspond exactly for Saṃskṛta, so the readings are the same.",
            "<strong>ಭಾಷೆ ಮತ್ತು ಲಿಪಿಯನ್ನು ಆಯ್ಕೆಮಾಡಿ.</strong> <span lang=\"en\">English</span> / ಕನ್ನಡ ಬಟನ್‌ಗಳು ಈ ವಿವರಣೆಗಳ ಭಾಷೆಯನ್ನು ಬದಲಿಸುತ್ತವೆ; ಕನ್ನಡ / <span lang=\"hi\">देवनागरी</span> ಬಟನ್‌ಗಳು ಸಂಸ್ಕೃತ ಶ್ಲೋಕಗಳ ಲಿಪಿಯನ್ನು ಬದಲಿಸುತ್ತವೆ. ನಿಮ್ಮ ಆಯ್ಕೆ ಎಲ್ಲ ಪುಟಗಳಲ್ಲೂ ನೆನಪಿನಲ್ಲಿರುತ್ತದೆ. ಕನ್ನಡ ಲಿಪಿಯ ಪಾಠವು ಗ್ರಂಥದ್ದೇ; ದೇವನಾಗರೀ ಪಾಠವನ್ನು ಅದರಿಂದ ಅಕ್ಷರಕ್ಕೆ ಅಕ್ಷರವಾಗಿ ಲಿಪ್ಯಂತರಿಸಲಾಗಿದೆ — ಸಂಸ್ಕೃತಕ್ಕೆ ಎರಡೂ ಲಿಪಿಗಳು ಪರಸ್ಪರ ನಿಖರವಾಗಿ ಹೊಂದಿಕೆಯಾಗುವುದರಿಂದ ಪಾಠ ಒಂದೇ.")}
        {li("<strong>Begin with the sound.</strong> Say the letter and its bīja aloud, then the goddess's names, slowly and syllable by syllable, before moving on to the verses.",
            "<strong>ಧ್ವನಿಯಿಂದ ಆರಂಭಿಸಿ.</strong> ಅಕ್ಷರ ಮತ್ತು ಅದರ ಬೀಜವನ್ನು ಗಟ್ಟಿಯಾಗಿ ಉಚ್ಚರಿಸಿ, ನಂತರ ದೇವಿಯ ನಾಮಗಳನ್ನು ನಿಧಾನವಾಗಿ, ಅಕ್ಷರ ಅಕ್ಷರವಾಗಿ ಹೇಳಿ; ಆಮೇಲೆ ಶ್ಲೋಕಗಳಿಗೆ ಸಾಗಿ.")}
        {li("<strong>Move through the alphabet</strong> with the ← → buttons (or arrow keys), or jump to any letter from the strip at the foot of each page.",
            "<strong>ವರ್ಣಮಾಲೆಯಲ್ಲಿ ಸಂಚರಿಸಿ.</strong> ← → ಬಟನ್‌ಗಳಿಂದ (ಅಥವಾ ಬಾಣದ ಕೀಲಿಗಳಿಂದ) ಹಿಂದೆ-ಮುಂದೆ ಸಾಗಿ, ಅಥವಾ ಪ್ರತಿ ಪುಟದ ಕೆಳಗಿನ ಅಕ್ಷರಪಟ್ಟಿಯಿಂದ ಯಾವುದೇ ಅಕ್ಷರಕ್ಕೆ ನೇರವಾಗಿ ಹೋಗಿ.")}
        {li("<strong>For print or study offline</strong>, download the whole book as a PDF: our typeset Kannada and Devanagari editions — with the corrections and verse numbers shown here — or the original book exactly as printed. Each letter's page here links to its page in all three.",
            "<strong>ಮುದ್ರಣಕ್ಕೆ ಅಥವಾ ಆಫ್‌ಲೈನ್ ಅಧ್ಯಯನಕ್ಕೆ</strong> ಸಂಪೂರ್ಣ ಗ್ರಂಥವನ್ನು PDF ಆಗಿ ಡೌನ್‌ಲೋಡ್ ಮಾಡಿ: ಇಲ್ಲಿರುವ ತಿದ್ದುಪಡಿಗಳು ಮತ್ತು ಶ್ಲೋಕಸಂಖ್ಯೆಗಳೊಂದಿಗೆ ನಾವು ಅಚ್ಚುಹಾಕಿದ ಕನ್ನಡ ಮತ್ತು ದೇವನಾಗರೀ ಆವೃತ್ತಿಗಳು, ಅಥವಾ ಮುದ್ರಿತವಾದಂತೆಯೇ ಇರುವ ಮೂಲ ಪುಸ್ತಕ. ಇಲ್ಲಿನ ಪ್ರತಿ ಅಕ್ಷರದ ಪುಟವೂ ಮೂರರಲ್ಲೂ ಅನುಗುಣವಾದ ಪುಟಕ್ಕೆ ಕೊಂಡಿ ಹೊಂದಿದೆ.")}
      </ul>
    </div>

    <div class="mp-script-bar">{_mp_tools()}</div>
    <div class="section-label" id="letters">{T("Svaras — the sixteen vowels", "ಸ್ವರಗಳು — ಹದಿನಾರು")}</div>
    <div class="mp-grid">{vowels}</div>
    <div class="section-label">{T("Vyañjanas — the thirty-five consonants", "ವ್ಯಂಜನಗಳು — ಮೂವತ್ತೈದು")}</div>
    <div class="mp-grid">{cons}</div>

    <div class="panel" style="margin-top:34px">
      <div class="panel-head">{TB("h2", "Reading Saṃskṛta in either script", "ಎರಡರಲ್ಲಿ ಯಾವ ಲಿಪಿಯಲ್ಲಾದರೂ ಸಂಸ್ಕೃತ ಓದುವುದು")}</div>
      <ul class="mp-notes">
        {li("The verses are Saṃskṛta; only the script changes. Read every syllable exactly as written — nothing is silent, and every vowel has its full length.",
            "ಶ್ಲೋಕಗಳು ಸಂಸ್ಕೃತದಲ್ಲಿವೆ; ಲಿಪಿ ಮಾತ್ರ ಬದಲಾಗುತ್ತದೆ. ಪ್ರತಿ ಅಕ್ಷರವನ್ನೂ ಬರೆದಂತೆಯೇ ಓದಿ — ಯಾವ ಅಕ್ಷರವನ್ನೂ ಬಿಡಬೇಡಿ, ಪ್ರತಿ ಸ್ವರಕ್ಕೂ ಅದರ ಪೂರ್ಣ ಮಾತ್ರೆ ಕೊಡಿ.")}
        {li(f"{D('ಙ ಞ ಣ ನ ಮ')} are the five nasals. As Saṃskṛta orthography requires, a nasal before a stop is written here as that stop's own class nasal ({D('ಪಞ್ಚಾಶತ್')}, {D('ಶಙ್ಕರ')}, {D('ಜಗದಮ್ಬಾ')}), and a word-final {D('ಂ')} before a vowel as {D('ಮ್')} ({D('ಜಗದಮ್ಬಾರ್ಪಣಮ್ ಅಸ್ತು')}). The printed Kannada book often uses the anusvāra {D('ಂ')} in such places; bīja syllables such as {D('ಅಂ ಓಂ ಹ್ರೀಂ')} keep it.",
            f"{D('ಙ ಞ ಣ ನ ಮ')} ಇವು ಐದು ಅನುನಾಸಿಕಗಳು. ಸಂಸ್ಕೃತ ಲೇಖನಕ್ರಮದಂತೆ, ವರ್ಗೀಯ ವ್ಯಂಜನಕ್ಕೆ ಮೊದಲು ಬರುವ ಅನುನಾಸಿಕವನ್ನು ಇಲ್ಲಿ ಆ ವರ್ಗದ ಪಂಚಮಾಕ್ಷರವಾಗಿ ಬರೆಯಲಾಗಿದೆ ({D('ಪಞ್ಚಾಶತ್')}, {D('ಶಙ್ಕರ')}, {D('ಜಗದಮ್ಬಾ')}); ಸ್ವರಕ್ಕೆ ಮೊದಲು ಬರುವ ಪದಾಂತ್ಯ {D('ಂ')} ಅನ್ನು {D('ಮ್')} ಆಗಿ ({D('ಜಗದಮ್ಬಾರ್ಪಣಮ್ ಅಸ್ತು')}). ಮುದ್ರಿತ ಕನ್ನಡ ಪುಸ್ತಕ ಇಂತಹ ಕಡೆ ಹೆಚ್ಚಾಗಿ ಅನುಸ್ವಾರ {D('ಂ')} ಬಳಸುತ್ತದೆ; {D('ಅಂ ಓಂ ಹ್ರೀಂ')} ಮುಂತಾದ ಬೀಜಾಕ್ಷರಗಳು ಅನುಸ್ವಾರವನ್ನೇ ಉಳಿಸಿಕೊಳ್ಳುತ್ತವೆ.")}
        {li(f"{D('ಂ')} is the anusvāra, {D('ಃ')} the visarga (a soft breath echoing the vowel before it), and {D('ಽ')} the avagraha, marking an elided \"a\".",
            f"{D('ಂ')} ಅನುಸ್ವಾರ, {D('ಃ')} ವಿಸರ್ಗ (ಹಿಂದಿನ ಸ್ವರವನ್ನು ಪ್ರತಿಧ್ವನಿಸುವ ಮೃದು ಉಸಿರು), {D('ಽ')} ಅವಗ್ರಹ — ಲೋಪವಾದ \"ಅ\" ಕಾರದ ಸೂಚಕ.")}
        {li(f"{D('।')} ends a half-verse, {D('॥')} a full verse. The printed book does not number its verses; the numbers on these pages have been added for ease of reference.",
            f"{D('।')} ಅರ್ಧಶ್ಲೋಕದ ಅಂತ್ಯ, {D('॥')} ಪೂರ್ಣ ಶ್ಲೋಕದ ಅಂತ್ಯ. ಮುದ್ರಿತ ಗ್ರಂಥದಲ್ಲಿ ಶ್ಲೋಕಸಂಖ್ಯೆಗಳಿಲ್ಲ; ಈ ಪುಟಗಳಲ್ಲಿನ ಸಂಖ್ಯೆಗಳನ್ನು ಓದುಗರ ಅನುಕೂಲಕ್ಕಾಗಿ ಸೇರಿಸಲಾಗಿದೆ.")}
      </ul>
    </div>

    {_mp_sources()}
    <div class="panel">
      <div class="panel-head">{TB("h2", "About the book", "ಗ್ರಂಥದ ಬಗ್ಗೆ")}</div>
      {TB("p", "The book grew from a Tamil booklet on the Śrī Mātṛkā Pīṭhas published by the Śrī Kāñcī Kāmakoṭi Sevā Trust, Ahmedabad. The Śaṅkarācāryas of the Kāñcī Kāmakoṭi Pīṭha — Śrī Jayendra Sarasvatī and Śrī Śaṅkara Vijayendra Sarasvatī — asked that the passages on the fifty pīṭhas, scattered through the mantra and tantra texts and the Purāṇas, be gathered in one place and published.",
             "ಅಹಮದಾಬಾದಿನ ಶ್ರೀ ಕಾಂಚೀ ಕಾಮಕೋಟಿ ಸೇವಾ ಟ್ರಸ್ಟ್ ಪ್ರಕಟಿಸಿದ ಶ್ರೀ ಮಾತೃಕಾ ಪೀಠಗಳ ಕುರಿತ ತಮಿಳು ಕಿರುಪುಸ್ತಕದಿಂದ ಈ ಗ್ರಂಥ ರೂಪುಗೊಂಡಿತು. ಕಾಂಚೀ ಕಾಮಕೋಟಿ ಪೀಠದ ಶಂಕರಾಚಾರ್ಯರಾದ ಶ್ರೀ ಜಯೇಂದ್ರ ಸರಸ್ವತೀ ಮತ್ತು ಶ್ರೀ ಶಂಕರ ವಿಜಯೇಂದ್ರ ಸರಸ್ವತೀ ಶ್ರೀಚರಣರು, ಮಂತ್ರ-ತಂತ್ರ ಗ್ರಂಥಗಳಲ್ಲೂ ಪುರಾಣಗಳಲ್ಲೂ ಹರಡಿಕೊಂಡಿದ್ದ ಐವತ್ತು ಪೀಠಗಳ ಕುರಿತ ಭಾಗಗಳನ್ನು ಒಂದೆಡೆ ಸಂಗ್ರಹಿಸಿ ಪ್ರಕಟಿಸಲು ಆದೇಶಿಸಿದರು.")}
      {TB("p", "The subject is intricate: the pīṭhas presided over by the yoginīs who rule the letters; the auspicious dhyāna forms of those yoginīs; the pīṭhas and upapīṭhas hallowed where the limbs of Satī Devī, cut by Viṣṇu's discus, fell; and where those places are today. The compiler offers it to seekers and devotees as a honeycomb gathered from here and there — as much as could be found.",
             "ವಿಷಯ ಜಟಿಲವಾದದ್ದು: ಅಕ್ಷರಗಳನ್ನು ಆಳುವ ಯೋಗಿನಿಯರು ಅಧಿಷ್ಠಿಸಿರುವ ಪೀಠಗಳು; ಆ ಯೋಗಿನಿಯರ ಮಂಗಳಕರ ಧ್ಯಾನರೂಪಗಳು; ವಿಷ್ಣುಚಕ್ರದಿಂದ ಛೇದಿತವಾದ ಸತೀದೇವಿಯ ಅಂಗಗಳು ಬಿದ್ದು ಪವಿತ್ರವಾದ ಪೀಠ-ಉಪಪೀಠಗಳು; ಮತ್ತು ಇಂದು ಆ ಸ್ಥಳಗಳು ಎಲ್ಲಿವೆ ಎಂಬುದು. ಸಂಗ್ರಹಕಾರರು ಇದನ್ನು ಅಲ್ಲಿಂದ ಇಲ್ಲಿಂದ, ದೊರೆತಷ್ಟು ಸಂಗ್ರಹಿಸಿದ ಜೇನುಗೂಡಿನಂತೆ ಸಾಧಕರಿಗೂ ಭಕ್ತರಿಗೂ ಅರ್ಪಿಸುತ್ತಾರೆ.")}
      <ul class="mp-credits">
        {li("<strong>Saṃskṛta tantra texts — compilation and research:</strong> Śrī Rādhākṛṣṇa Śāstrī, Śrīraṅgam", "<strong>ಸಂಸ್ಕೃತ ತಂತ್ರಗ್ರಂಥ ಸಂಗ್ರಹ ಮತ್ತು ಸಂಶೋಧನೆ:</strong> ಶ್ರೀ ರಾಧಾಕೃಷ್ಣ ಶಾಸ್ತ್ರೀ, ಶ್ರೀರಂಗಂ")}
        {li("<strong>Editing, research and publication:</strong> Veda Brahma Śrī Sampige Śrīnivāsa Mūrti, Ubhaya Veda Viśārada — Śrī Śaṅkara Veda Pāṭhaśālā, Bengaluru", "<strong>ಸಂಪಾದನೆ, ಸಂಶೋಧನೆ ಮತ್ತು ಲೋಕಾರ್ಪಣೆ:</strong> ವೇದಬ್ರಹ್ಮ ಶ್ರೀ ಸಂಪಿಗೆ ಶ್ರೀನಿವಾಸ ಮೂರ್ತಿ, ಉಭಯವೇದ ವಿಶಾರದ — ಶ್ರೀ ಶಂಕರ ವೇದ ಪಾಠಶಾಲೆ, ಬೆಂಗಳೂರು")}
        {li("<strong>Kannada transliteration:</strong> Sudarshan Ravi", "<strong>ಕನ್ನಡ ಲಿಪ್ಯಂತರ:</strong> ಸುದರ್ಶನ ರವಿ")}
        {li("<strong>With the blessings of</strong> Śrī Śrī Svayaṃprakāśa Saccidānanda Sarasvatī Mahāsvāmigaḷu, Śāradā Nṛsiṃha Pīṭha, Hariharapura", "<strong>ಕೃಪಾಶೀರ್ವಾದ:</strong> ಶ್ರೀ ಶ್ರೀ ಸ್ವಯಂಪ್ರಕಾಶ ಸಚ್ಚಿದಾನಂದ ಸರಸ್ವತೀ ಮಹಾಸ್ವಾಮಿಗಳು, ಶಾರದಾ ನೃಸಿಂಹ ಪೀಠ, ಹರಿಹರಪುರ")}
      </ul>
      <details class="mp-preface"><summary>{T("Read the foreword in full", "ಪ್ರಸ್ತಾವನೆಯನ್ನು ಪೂರ್ಣವಾಗಿ ಓದಿ")} ({S("ಲೇಖಕ ಪ್ರಸ್ತಾವ")})</summary>
        {preface}</details>
    </div>
    {TB("p", "The text on these pages was rebuilt directly from the book's font data rather than copied from the PDF, whose own text layer garbles several Kannada vowel signs. Every line was then proofread against the printed pages and the Devanagari captions under the drawings, and 165 printing errors in the book (for example श्व printed for श्च, बाम for वाम) are corrected here and in our typeset Kannada and Devanagari editions; the PDF of the original book remains exactly as printed. If you find a reading that still looks wrong, please <a href=\"/comments/\">tell us</a>.",
            "ಈ ಪುಟಗಳ ಪಾಠವನ್ನು PDF ನಿಂದ ನಕಲಿಸದೆ, ಗ್ರಂಥದ ಅಕ್ಷರವಿನ್ಯಾಸದ (ಫಾಂಟ್) ದತ್ತಾಂಶದಿಂದ ನೇರವಾಗಿ ಪುನರ್ನಿರ್ಮಿಸಲಾಗಿದೆ — PDF ನ ಒಳಗಿನ ಪಠ್ಯಪದರವು ಹಲವು ಕನ್ನಡ ಸ್ವರಚಿಹ್ನೆಗಳನ್ನು ವಿರೂಪಗೊಳಿಸುತ್ತದೆ. ಬಳಿಕ ಪ್ರತಿ ಸಾಲನ್ನೂ ಮುದ್ರಿತ ಪುಟಗಳೊಂದಿಗೆ ಮತ್ತು ಚಿತ್ರಗಳ ಕೆಳಗಿನ ದೇವನಾಗರೀ ಶೀರ್ಷಿಕೆಗಳೊಂದಿಗೆ ಹೋಲಿಸಿ ಪರಿಶೀಲಿಸಲಾಗಿದೆ; ಗ್ರಂಥದ 165 ಮುದ್ರಣದೋಷಗಳನ್ನು (ಉದಾ. ಶ್ಚ ಬದಲು ಶ್ವ, ವಾಮ ಬದಲು ಬಾಮ) ಇಲ್ಲಿಯೂ ದೇವನಾಗರೀ ಆವೃತ್ತಿಯಲ್ಲಿಯೂ, ನಾವು ಅಚ್ಚುಹಾಕಿದ ಕನ್ನಡ ಆವೃತ್ತಿಯಲ್ಲಿಯೂ ಸರಿಪಡಿಸಲಾಗಿದೆ; ಮೂಲ ಪುಸ್ತಕದ PDF ಮುದ್ರಿತವಾದಂತೆಯೇ ಉಳಿದಿದೆ. ಇನ್ನೂ ತಪ್ಪೆನಿಸುವ ಪಾಠ ಕಂಡರೆ ದಯವಿಟ್ಟು <a href=\"/comments/\">ತಿಳಿಸಿ</a>.", "empty-note")}
    {MP_TOGGLE_JS}"""
    write("maatrika-peetha/index.html", page(path="/maatrika-peetha/",
        title="Pañcāśat Pīṭha Rahasyam — the 51 Mātṛkā (alphabet) goddesses, in Kannada & Devanagari — allbig.in",
        desc="The prayers invoking the Mātṛkā goddesses of the 51 Saṃskṛta letters, ಅ to ಕ್ಷ, in Kannada script (with a Devanagari toggle) for clear pronunciation: names, bīja, dhyāna, pīṭha and verses for each. Free PDF.",
        body=body, head_extra=MP_HEAD, active="maatrika", i18n=True,
        jsonld={"@context": "https://schema.org", "@type": "Book", "name": "Pañcāśat Pīṭha Rahasyam",
                "alternateName": ["ಪಞ್ಚಾಶತ್ ಪೀಠ ರಹಸ್ಯಮ್", "पञ्चाशत् पीठ रहस्यम्"], "inLanguage": "sa",
                "author": [{"@type": "Person", "name": "Śrī Rādhākṛṣṇa Śāstrī"},
                           {"@type": "Person", "name": "Sampige Śrīnivāsa Mūrti"},
                           {"@type": "Person", "name": "Sudarshan Ravi"}],
                "url": SITE + "/maatrika-peetha/", "isAccessibleForFree": True}))

def build_maatrika_devata(d, i):
    ds = maatrika["devatas"]
    prev = ds[i - 1] if i > 0 else None
    nxt = ds[i + 1] if i < len(ds) - 1 else None
    bija = _mp_bija(d)
    name_title = _mp_cap(d["names_iast"])
    kara = lambda x: T(f'{esc(_mp_cap(x["iast"]))}kāra', f'{esc(x["akshara"])}ಕಾರ')
    pdf_links = (f'{T("See this letter in the PDFs:", "ಈ ಅಕ್ಷರವನ್ನು PDF ಗಳಲ್ಲಿ ನೋಡಿ:")} '
                 + (f'<a href="{_ver(MP_PDF_KN)}#page={d["pdf_kn_page"]}">{T("Kannada edition, p.", "ಕನ್ನಡ ಆವೃತ್ತಿ, ಪುಟ")} {d["pdf_kn_page"]}</a> · ' if d.get("pdf_kn_page") else '')
                 + (f'<a href="{_ver(MP_PDF_DEV)}#page={d["pdf_dev_page"]}">{T("Devanagari edition, p.", "ದೇವನಾಗರೀ ಆವೃತ್ತಿ, ಪುಟ")} {d["pdf_dev_page"]}</a> · ' if d.get("pdf_dev_page") else '')
                 + f'<a href="{_ver(MP_PDF)}#page={d["page"]}">{T("original book, p.", "ಮೂಲ ಪುಸ್ತಕ, ಪುಟ")} {d["page"]}</a>'
                 + f' · <span class="dv-t">{T("Devanagari converted letter for letter from the book's Kannada text.", "ದೇವನಾಗರೀ ಪಾಠವನ್ನು ಗ್ರಂಥದ ಕನ್ನಡ ಪಾಠದಿಂದ ಅಕ್ಷರಕ್ಕೆ ಅಕ್ಷರವಾಗಿ ಲಿಪ್ಯಂತರಿಸಲಾಗಿದೆ.")}</span>')
    body = f"""
    <div class="crumbs"><a href="/maatrika-peetha/">{T("Mātṛkā Pīṭha", "ಮಾತೃಕಾ ಪೀಠ")}</a> / {T(f'{d["n"]} of 51', f'51 ರಲ್ಲಿ {d["n"]}')}
      <span class="spacer"></span><span class="vnav">
      {f'<a href="/maatrika-peetha/{prev["slug"]}/" rel="prev">← {_dual(prev["akshara"])}</a>' if prev else ''}
      {f'<a href="/maatrika-peetha/{nxt["slug"]}/" rel="next">{_dual(nxt["akshara"])} →</a>' if nxt else ''}</span></div>
    {_mp_tools()}
    <div class="mp-head">
      <div class="mp-bigak">{_dual(d["akshara"])}</div>
      <div>
        <div class="mp-heading">{_dual(d["heading"])}</div>
        <div class="mp-sub">{_dual("ಮಾತೃಕಾಪೀಠ ರೂಪಿಣೀ")}</div>
        <h1 class="mp-names">{_dual(d["names"])}</h1>
        <div class="mp-iast l-en">Śrī {esc(d["iast"])}kāra · {esc(name_title)}</div>
      </div>
    </div>
    <figure class="mp-figure">
      {f'<div class="mp-bija" title="bīja">{_dual(bija)}</div>' if bija else ''}
      <img src="/maatrika-peetha/img/{d["img"]}" width="{d["img_w"]}" height="{d["img_h"]}" alt="Dhyāna drawing of {esc(name_title)}, devatā of the letter {esc(d["iast"])}">
      <figcaption>{T(f'Dhyāna image, as printed in the book (page {d["page"]})', f'ಧ್ಯಾನ ಚಿತ್ರ, ಗ್ರಂಥದಲ್ಲಿ ಮುದ್ರಿತವಾದಂತೆ (ಪುಟ {d["page"]})')}</figcaption>
    </figure>
    <div class="mp-verses kn-t" lang="sa-Knda">{_mp_slokas(d["verses"])}</div>
    <div class="mp-verses dv-t" lang="sa-Deva">{_mp_slokas(d["verses"], deva=True)}</div>
    <p class="mp-actions" style="justify-content:center">
      {f'<a class="mp-btn ghost" href="/maatrika-peetha/{prev["slug"]}/">← {_dual(prev["akshara"])} · {kara(prev)}</a>' if prev else ''}
      {f'<a class="mp-btn" href="/maatrika-peetha/{nxt["slug"]}/">{_dual(nxt["akshara"])} · {kara(nxt)} →</a>' if nxt else f'<a class="mp-btn" href="/maatrika-peetha/">{T("Back to all 51 letters", "ಎಲ್ಲ 51 ಅಕ್ಷರಗಳಿಗೆ ಹಿಂತಿರುಗಿ")}</a>'}</p>
    <p class="empty-note" style="text-align:center">{pdf_links}</p>
    <div class="section-label">{T("All fifty-one letters", "ಎಲ್ಲ ಐವತ್ತೊಂದು ಅಕ್ಷರಗಳು")}</div>
    <nav class="mp-letterbar" aria-label="Letters">{_mp_letterbar(d["slug"])}</nav>
    {MP_TOGGLE_JS}
    <script>document.addEventListener("keydown",function(e){{if(e.target.closest("input,textarea"))return;
      {f'if(e.key==="ArrowLeft")location.href="/maatrika-peetha/{prev["slug"]}/";' if prev else ''}
      {f'if(e.key==="ArrowRight")location.href="/maatrika-peetha/{nxt["slug"]}/";' if nxt else ''}}});</script>"""
    write(f'maatrika-peetha/{d["slug"]}/index.html', page(path=f'/maatrika-peetha/{d["slug"]}/',
        title=f'{d["akshara"]} {to_deva(d["akshara"])} — Śrī {d["iast"]}kāra: {name_title} — Mātṛkā Pīṭha — allbig.in',
        desc=meta_desc(f'{d["n"]} of 51. The mātṛkā devatā of the letter {d["akshara"]} / {to_deva(d["akshara"])} ({d["iast"]}): '
                       f'{name_title}. Bīja, dhyāna image and verses in Kannada and Devanagari, from Pañcāśat Pīṭha Rahasyam.'),
        body=body, head_extra=MP_HEAD, active="maatrika", i18n=True,
        jsonld={"@context": "https://schema.org", "@type": "CreativeWork",
                "name": f'Śrī {d["iast"]}kāra — {name_title}', "inLanguage": "sa",
                "isPartOf": {"@type": "Book", "name": "Pañcāśat Pīṭha Rahasyam", "url": SITE + "/maatrika-peetha/"},
                "position": d["n"], "image": SITE + f'/maatrika-peetha/img/{d["img"]}'}))

def build_maatrika():
    if not maatrika: return
    if os.path.exists("site/maatrika/img"):
        shutil.copytree("site/maatrika/img", f"{DIST}/maatrika-peetha/img")
    build_maatrika_index()
    for i, d in enumerate(maatrika["devatas"]): build_maatrika_devata(d, i)

def build_extras():
    urls = ["/", "/chapters/", "/themes/", "/get-real/", "/qna/", "/pronunciation/", "/about/", "/buy/", "/reading-room/", "/chandas/", "/help/", "/comments/", "/verses-index/"]
    urls += [f"/chapter/{c['n']}/" for c in chapters]
    urls += [f"/theme/{t['code']}/" for t in themes]
    urls += [f"/real/{b['code']}/" for b in getreal]
    urls += [f"/verse/{v['id']}/" for v in verses]
    if maatrika:
        urls += ["/maatrika-peetha/"] + [f"/maatrika-peetha/{d['slug']}/" for d in maatrika["devatas"]]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sm += "".join(f"  <url><loc>{SITE}{u}</loc></url>\n" for u in urls)
    sm += "</urlset>\n"
    write("sitemap.xml", sm)
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    body = '<div class="prose"><h1>Page not found</h1><p>That page doesn\'t exist. Try the <a href="/">home page</a> or the search box above.</p></div>'
    write("404.html", page(path="/404.html", title="Not found — allbig.in",
        desc="Page not found.", body=body))

def main():
    if os.path.exists(DIST): shutil.rmtree(DIST)
    os.makedirs(DIST)
    shutil.copytree("site/css", f"{DIST}/css")
    # versioned copy: the version is in the file name, so the CDN can never serve an old file under the new name
    shutil.copy("site/css/style.css", f"{DIST}/css/style.{CSS_VER}.css")
    if os.path.exists("site/downloads"):
        shutil.copytree("site/downloads", f"{DIST}/downloads")
    if os.path.exists("site/icons"):
        shutil.copytree("site/icons", f"{DIST}/icons")
    if os.path.exists("site/img"):                      # e.g. the Nava Vaibhavam cover for the home page
        shutil.copytree("site/img", f"{DIST}/img")
    open(f"{DIST}/.nojekyll","w").write("")
    open(f"{DIST}/_headers","w").write(
"""/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
/css/*
  Cache-Control: public, max-age=604800
/icons/*
  Cache-Control: public, max-age=2592000, immutable
/downloads/*
  Cache-Control: public, max-age=2592000
/maatrika-peetha/img/*
  Cache-Control: public, max-age=2592000
/search-index.json
  Cache-Control: public, max-age=86400
/verse/*
  Cache-Control: public, max-age=3600
""")
    json.dump({"headers":[
      {"source":"/css/(.*)","headers":[{"key":"Cache-Control","value":"public, max-age=604800"}]},
      {"source":"/icons/(.*)","headers":[{"key":"Cache-Control","value":"public, max-age=2592000, immutable"}]},
      {"source":"/downloads/(.*)","headers":[{"key":"Cache-Control","value":"public, max-age=2592000"}]},
      {"source":"/search-index.json","headers":[{"key":"Cache-Control","value":"public, max-age=86400"}]}
    ]}, open(f"{DIST}/vercel.json","w"), indent=1)
    build_home(); build_chapters_index(); build_themes_index(); build_getreal_index()
    build_qna_index(); build_static_pages(); build_buy(); build_reading_room(); build_verse_index(); build_chandas(); build_help(); build_comments(); build_search(); build_maatrika(); build_extras()
    for c in chapters: build_chapter(c)
    for i, t in enumerate(themes): build_theme(t, i)
    for i, b in enumerate(getreal): build_getreal_bucket(b, i)
    for v in verses: build_verse(v)
    # Kannada for the Gītā pages: wrap each English passage that has a Kannada version in site/data/kn/ui.json
    from kn_i18n import apply_dir
    kf, ku = (0, 0) if os.environ.get("KN_OFF") else apply_dir(DIST, f"{DATA}/kn/ui.json")
    # ... then the Saṃskṛta in Kannada script: each Devanagari śloka, line or letter gets a Kannada-script twin
    import kn_script
    sf, su = (0, 0) if os.environ.get("KN_OFF") else kn_script.apply_dir(DIST)
    n = sum(len(fs) for _, _, fs in os.walk(DIST))
    print(f"built {n} files -> {DIST}/  (site url: {SITE}); Kannada added to {ku} passages on {kf} pages; "
          f"Kannada script to {su} Saṃskṛta passages on {sf} pages")

if __name__ == "__main__":
    main()

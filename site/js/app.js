/* allbig.in — zero-build SPA. Hash routing + client-side search over 700 verses. */
"use strict";

const app = document.getElementById("app");
let DB = null; // { verses, vmap, themes, tmap, qna, qmap, chapters }

/* ---------------- data ---------------- */
async function loadData() {
  const [verses, themes, qna, chapters] = await Promise.all(
    ["verses", "themes", "qna", "chapters"].map(n =>
      fetch(`data/${n}.json`).then(r => r.json()))
  );
  const vmap = Object.fromEntries(verses.map(v => [v.id, v]));
  const tmap = Object.fromEntries(themes.map(t => [t.code, t]));
  const qmap = Object.fromEntries(qna.map(q => [q.id, q]));
  // search index: diacritic-folded haystacks
  verses.forEach(v => { v._hay = fold(v.iast + " " + v.devanagari + " " + v.id); });
  qna.forEach(q => { q._hay = fold(q.question + " " + q.answer + " " + q.refRaw); });
  themes.forEach(t => { t._hay = fold(t.name); });
  DB = { verses, vmap, themes, tmap, qna, qmap, chapters };
}

function fold(s) {
  return (s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    .replace(/ṁ|ṃ/g, "m").replace(/ś|ṣ/g, "s").replace(/ṇ/g, "n")
    .replace(/ṭ/g, "t").replace(/ḍ/g, "d").replace(/ḥ/g, "h").replace(/ṛ/g, "r");
}

/* ---------------- helpers ---------------- */
const esc = s => (s || "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
function md(s) { // minimal: **bold**, *italic*, paragraphs
  return esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .split(/\n\n+/).map(p => `<p>${p.trim()}</p>`).join("");
}
const DEV_NUM = "०१२३४५६७८९";
const toDev = n => String(n).split("").map(d => DEV_NUM[+d]).join("");
function setTitle(t) { document.title = t ? `${t} — allbig.in` : "allbig.in — The Bhagavad Gītā"; }
function render(html, title) { app.innerHTML = html; setTitle(title); window.scrollTo(0, 0); }

function verseSnippet(v) {
  const first = (v.devanagari || "").split("\n").map(l => l.trim()).filter(Boolean)
    .find(l => !/उवाच/.test(l)) || "";
  return first.length > 60 ? first.slice(0, 60) + "…" : first;
}

/* ---------------- pages ---------------- */
function pageHome() {
  const lenses = `
  <div class="lenses">
    <a class="lens" href="#/pronunciation">
      <div class="lens-dev">वांशी</div>
      <h3>Pronunciation — Vaamshii</h3>
      <p>Every shloka split into chant-ready syllable groups, sandhis resolved, chandas identified. Master this and any anuṣṭubh grantha opens up.</p>
    </a>
    <a class="lens" href="#/themes">
      <div class="lens-dev">सूत्र</div>
      <h3>Themes — 30 threads</h3>
      <p>All 700 verses arranged along the soul's inward pilgrimage: from Arjuna's questions to mokṣa and the great synthesis.</p>
    </a>
    <a class="lens" href="#/qna">
      <div class="lens-dev">अर्थ</div>
      <h3>Meaning — Logical BG</h3>
      <p>${DB.qna.length} questions and solutions: apparent contradictions, grammatical puzzles and philosophical tensions, resolved by reasoning.</p>
    </a>
  </div>`;
  const grid = DB.chapters.map(c =>
    `<a class="chaptile" href="#/chapter/${c.n}">
       <div class="n">${c.n} · ${toDev(c.n)}</div>
       <div class="t">${esc(c.sanskrit)}</div>
     </a>`).join("");
  render(`
    <div class="hero">
      <div class="invocation">ॐ श्री परमात्मने नमः</div>
      <h1>The Bhagavad Gītā — text, sound, and meaning</h1>
      <p class="sub">Read every shloka, learn to chant it, and follow the reasoning — 700 verses, three lenses, free.</p>
      <form class="bigsearch" onsubmit="goSearch(event, this)">
        <input type="search" placeholder="Search a verse (2.47), a word, or a theme…" aria-label="Search the Gītā">
        <button type="submit">Search</button>
      </form>
    </div>
    ${lenses}
    <div class="section-label">Browse by adhyāya</div>
    <div class="chapgrid">${grid}</div>`, "");
}

function pageChapters() {
  const rows = DB.chapters.map(c =>
    `<a class="chaptile" href="#/chapter/${c.n}">
       <div class="n">Adhyāya ${c.n}</div>
       <div class="t">${esc(c.sanskrit)}<br>${esc(c.english)} · ${c.verses} verses</div>
     </a>`).join("");
  render(`<div class="prose"><h1>The eighteen adhyāyas</h1></div>
          <div class="chapgrid" style="grid-template-columns:repeat(auto-fill,minmax(240px,1fr))">${rows}</div>`,
    "Adhyāyas");
}

function pageChapter(n) {
  const c = DB.chapters.find(x => x.n === +n);
  if (!c) return pageNotFound();
  const verses = DB.verses.filter(v => v.chapter === +n);
  const rows = verses.map(v => {
    const badges = [
      v.qnaIds.length ? `<span class="dot q" title="has commentary"></span>` : "",
      v.vaamshii.chandas !== "Anuṣṭubh" ? `<span class="chip meter" style="font-size:11px;padding:2px 8px">${esc(v.vaamshii.chandas.split(" ")[0])}</span>` : "",
    ].join("");
    return `<a class="chap-verse-row" href="#/verse/${v.id}">
      <span class="vid">${v.id}</span>
      <span class="dev-snippet">${esc(verseSnippet(v))}</span>
      <span class="row-badges">${badges}</span>
    </a>`;
  }).join("");
  const prev = +n > 1 ? `<a href="#/chapter/${+n - 1}">← Adhyāya ${+n - 1}</a>` : "";
  const next = +n < 18 ? `<a href="#/chapter/${+n + 1}">Adhyāya ${+n + 1} →</a>` : "";
  render(`
    <div class="crumbs"><a href="#/chapters">Adhyāyas</a> / ${c.n}
      <span class="spacer"></span><span class="vnav">${prev}${next}</span></div>
    <div class="prose">
      <h1>Adhyāya ${c.n} — ${esc(c.sanskrit)}</h1>
      <p class="empty-note">${esc(c.english)} · ${c.verses} verses</p>
      ${c.overview ? `<div class="panel" style="margin-top:18px"><div class="panel-head"><h2>Overview</h2><span class="from">from Logical BG</span></div>${md(c.overview)}</div>` : ""}
    </div>
    <div class="section-label">Verses</div>
    ${rows}`, `Adhyāya ${c.n}`);
}

function pageVerse(id) {
  const v = DB.vmap[id];
  if (!v) return pageNotFound();
  const c = DB.chapters.find(x => x.n === v.chapter);
  const idx = DB.verses.indexOf(v);
  const prev = idx > 0 ? DB.verses[idx - 1] : null;
  const next = idx < DB.verses.length - 1 ? DB.verses[idx + 1] : null;

  const themeChips = v.themes.map(t => {
    const th = DB.tmap[t];
    return th ? `<a class="chip" href="#/theme/${t}">${esc(th.name)}</a>` : "";
  }).join("");

  const paadas = v.vaamshii.splitLines.map(l =>
    `<div class="paada">${esc(l).replace(/\(!!\)/g, `<span class="flag" title="prosody or grammar transgression in the original text — not a Vaamshii error">(!!)</span>`)}</div>`
  ).join("");

  const qnaHtml = v.qnaIds.length
    ? v.qnaIds.map(qid => {
        const q = DB.qmap[qid];
        return `<div class="qna-entry">
          <div class="qna-q"><span class="ref">${esc(q.refRaw)}</span>${esc(q.question)}</div>
          <div class="qna-a">${md(q.answer)}</div></div>`;
      }).join("")
    : `<p class="empty-note">No Q&amp;A entry touches this verse yet — the commentary addresses ${DB.qna.length} selected questions across all cantos. Browse <a href="#/qna">the full Q&amp;A index</a> or read this adhyāya's <a href="#/chapter/${v.chapter}">overview</a>.</p>`;

  const meterChip = `<span class="chip meter">${esc(v.vaamshii.chandas)}</span>`;
  const flagChip = v.vaamshii.prosodyFlag
    ? `<span class="chip flagged" title="The original text itself transgresses prosody or Paninian grammar here">(!!) irregular in source</span>` : "";

  render(`
    <div class="crumbs">
      <a href="#/chapters">Adhyāyas</a> / <a href="#/chapter/${v.chapter}">${esc(c.sanskrit)}</a> / verse ${v.verse}
      <span class="spacer"></span>
      <span class="vnav">
        ${prev ? `<a href="#/verse/${prev.id}" title="previous verse">← ${prev.id}</a>` : ""}
        ${next ? `<a href="#/verse/${next.id}" title="next verse">${next.id} →</a>` : ""}
      </span>
    </div>

    <div class="panel">
      <div class="panel-head"><h2>Mūla — the verse</h2><span class="from">Gita Press numbering</span></div>
      <div class="devanagari-full">${esc(v.devanagari)}</div>
      ${v.iast ? `<div class="iast">${esc(v.iast)}</div>` : ""}
      <div class="chips">${meterChip}${flagChip}</div>
    </div>

    <div class="panel">
      <div class="panel-head"><h2>Pronunciation — Vaamshii</h2><span class="from">from <em>Vaamshii</em></span></div>
      <div class="vaamshii-block">
        <div class="vaamshii-rule"></div>
        <div class="paadas">
          ${v.vaamshii.speaker ? `<div class="speaker">${esc(v.vaamshii.speaker)}</div>` : ""}
          ${paadas}
          <div class="verse-num-dev">॥ ${toDev(v.verse)} ॥</div>
        </div>
      </div>
      ${v.vaamshii.chandasNote ? `<div class="note">${esc(v.vaamshii.chandasNote)} — I = Indravajrā, u = Upendravajrā, s = Śālinī pāda</div>` : ""}
      <div class="note">Read each split group as one breath-unit; hyphens join pādas kept whole for the meter or a compound word. Symbols: # upadhmānīya (visarga before p/ph), % jihvāmūlīya (visarga before k/kh), $/s avagraha. <a href="#/pronunciation">Full method →</a></div>
    </div>

    <div class="panel">
      <div class="panel-head"><h2>Themes</h2><span class="from">from <em>The 700 Shlokas Arranged by Theme</em></span></div>
      <div class="chips">${themeChips || '<span class="empty-note">untagged</span>'}</div>
    </div>

    <div class="panel">
      <div class="panel-head"><h2>Meaning — Questions &amp; Solutions</h2><span class="from">from <em>Q&amp;A with KnA</em> (Logical BG)</span></div>
      ${qnaHtml}
    </div>`, `BG ${v.id}`);
}

function pageThemes() {
  const cards = DB.themes.map(t =>
    `<a class="themecard" href="#/theme/${t.code}">
       <div class="tn">${esc(t.name)}</div>
       <div class="tc">${t.verseIds.length} verses</div>
     </a>`).join("");
  render(`
    <div class="prose">
      <h1>Thirty threads through seven hundred verses</h1>
      <p class="empty-note">Ordered not alphabetically but along the soul's inward pilgrimage — from the seeker's crisis to the great synthesis. Many verses live in more than one thread.</p>
    </div>
    <div class="themegrid" style="margin-top:22px">${cards}</div>`, "Themes");
}

function pageTheme(code) {
  const t = DB.tmap[code];
  if (!t) return pageNotFound();
  const i = DB.themes.indexOf(t);
  const prev = i > 0 ? DB.themes[i - 1] : null;
  const next = i < DB.themes.length - 1 ? DB.themes[i + 1] : null;
  const tiles = t.verseIds.map(id => `<a class="vtile" href="#/verse/${id}">${id}</a>`).join("");
  render(`
    <div class="crumbs"><a href="#/themes">Themes</a> / ${esc(t.name)}
      <span class="spacer"></span>
      <span class="vnav">
        ${prev ? `<a href="#/theme/${prev.code}">← ${esc(prev.name)}</a>` : ""}
        ${next ? `<a href="#/theme/${next.code}">${esc(next.name)} →</a>` : ""}
      </span></div>
    <div class="prose">
      <h1>${esc(t.name)}</h1>
      <p class="empty-note">${t.verseIds.length} verses</p>
      <div class="panel essay" style="margin-top:18px">${md(t.essay)}</div>
    </div>
    <div class="section-label">Verses in this thread</div>
    <div class="verselist">${tiles}</div>`, t.name);
}

function pageQnaIndex() {
  const byCanto = {};
  DB.qna.forEach(q => (byCanto[q.canto] = byCanto[q.canto] || []).push(q));
  const sections = Object.keys(byCanto).sort((a, b) => a - b).map(ch => {
    const c = DB.chapters.find(x => x.n === +ch);
    const items = byCanto[ch].map(q =>
      `<a class="chap-verse-row" href="#/verse/${q.verseIds[0]}">
         <span class="vid">${esc(q.refRaw)}</span>
         <span style="font-family:var(--lat)">${esc(q.question)}</span>
       </a>`).join("");
    return `<div class="section-label">Canto ${ch} — ${esc(c.english)}</div>${items}`;
  }).join("");
  render(`
    <div class="prose">
      <h1>Questions and solutions</h1>
      <p class="empty-note">${DB.qna.length} questions across the eighteen cantos — apparent contradictions, grammatical irregularities and philosophical tensions, each resolved through reasoned analysis. Click any question to read the answer on its verse page.</p>
    </div>${sections}`, "Q&A index");
}

function pagePronunciation() {
  render(`
    <div class="prose">
      <h1>Learning to chant with Vaamshii</h1>
      <p><em>Vaamshii</em> (Sudarshan Ravi, 2024) is an aid to accurate pronunciation of the Bhagavad Gītā. Every shloka is split — deliberately "unnaturally" — into groups optimized for reading aloud, with all sandhis carried out and the chandas identified. Master these 700 and you can chant any anuṣṭubh-metered grantha.</p>
      <h2>How to read the splits</h2>
      <ul>
        <li>Each verse appears as a quartet of pāda lines (the author's <em>maṇisraj</em> style) — recite each line independently, then join them into a congruent whole.</li>
        <li>A hyphen joins pādas that must be recited together, either to protect the chandas or because they form one compound word (samasta-pada).</li>
        <li><strong>#</strong> marks the upadhmānīya — a visarga before p/ph, pronounced like "f".</li>
        <li><strong>%</strong> marks the jihvāmūlīya — a visarga before k/kh, pronounced "hkh" (like the guttural in Persian or Arabic).</li>
        <li><strong>$</strong> or <strong>s</strong> marks the avagraha — a placeholder for an elided "a".</li>
        <li><strong>(!!)</strong> marks a place where the original text itself breaks a rule of prosody or Paninian grammar — these are not Vaamshii errors.</li>
      </ul>
      <h2>Chandas</h2>
      <p>About 650 of the 700 shlokas are in anuṣṭubh chandas and can all be sung to one tune. The remaining ~50 are triṣṭubh-family meters — Indravajrā (I), Upendravajrā (u), Upajāti, Śālinī (s) — noted per pāda on each verse page.</p>
      <h2>Video tutorials</h2>
      <p>The Samskrta Nandini playlists walk through the method adhyāya by adhyāya:</p>
      <ul class="yt-list">
        <li>▶ <a href="https://youtube.com/playlist?list=PL0dc88ntkcreg7MEpxvjZ9LsPPF14wp7-" target="_blank" rel="noopener">Vaamshii tutorial playlist 1</a></li>
        <li>▶ <a href="https://youtube.com/playlist?list=PL0dc88ntkcrdFomiMs-5lodJ6n39Xotpe" target="_blank" rel="noopener">Vaamshii tutorial playlist 2</a></li>
        <li>▶ <a href="https://youtube.com/playlist?list=PL0dc88ntkcrfZm5RreuEZH421wuztpMXf" target="_blank" rel="noopener">Vaamshii tutorial playlist 3</a></li>
      </ul>
      <p class="empty-note">🔇 Synced audio recitation on each verse page is planned for phase two.</p>
    </div>`, "Chanting");
}

function pageAbout() {
  render(`
    <div class="prose">
      <h1>About allbig.in</h1>
      <p><strong>All-BG</strong> — the whole Bhagavad Gītā, in three lenses, on one page per verse:</p>
      <ul>
        <li><strong>Sound</strong> — <em>Vaamshii: An aid to accurate pronunciation of the Bhagavad Gita</em> (Sudarshan Ravi, 2024): syllable-split text, sandhis resolved, chandas identified.</li>
        <li><strong>Structure</strong> — <em>The 700 Shlokas Arranged by Theme: A Thematic Companion to the Bhagavad Gītā</em>: every verse tagged into 30 threads that follow the soul's inward pilgrimage.</li>
        <li><strong>Meaning</strong> — <em>Q&amp;A with KnA</em> ("Logical BG"): a logical, literal and grammatical commentary in question-and-answer form, in an Advaita framework drawing on Ādi Śaṅkarācārya, Jñāneśvara, Swami Chinmayānanda and Swami Tejomayānanda.</li>
      </ul>
      <p>Verse numbering follows the Gita Press (Gorakhpur) edition. Transliteration uses IAST. Everything on this site is free — it is an offering, not a product.</p>
      <p>No compilation of this kind can claim completeness. If you find an error, a mis-tagged verse, or a question the commentary should take up, the author warmly invites correspondence.</p>
      <p class="empty-note">Built as a static site — no accounts, no tracking, no paywall.</p>
    </div>`, "About");
}

/* ---------------- search ---------------- */
window.goSearch = function (ev, form) {
  ev.preventDefault();
  const q = form.querySelector("input").value.trim();
  if (q) location.hash = "#/search/" + encodeURIComponent(q);
};

function pageSearch(qRaw) {
  const q = decodeURIComponent(qRaw || "").trim();
  if (!q) return pageHome();
  const fq = fold(q);

  // direct verse id: "2.47"
  if (/^\d{1,2}\.\d{1,2}$/.test(q) && DB.vmap[q]) { location.hash = "#/verse/" + q; return; }

  const hi = txt => {
    const i = fold(txt).indexOf(fq);
    if (i < 0) return esc(txt.slice(0, 160));
    const s = Math.max(0, i - 50);
    const frag = txt.slice(s, i) + "\u0000" + txt.slice(i, i + q.length) + "\u0001" + txt.slice(i + q.length, i + q.length + 110);
    return (s > 0 ? "…" : "") + esc(frag).replace("\u0000", "<mark>").replace("\u0001", "</mark>") + "…";
  };

  const themeHits = DB.themes.filter(t => t._hay.includes(fq)).slice(0, 5)
    .map(t => `<div class="result"><span class="where">Theme</span>
      <a class="hit" href="#/theme/${t.code}"><strong>${esc(t.name)}</strong> — ${t.verseIds.length} verses</a></div>`);

  const verseHits = DB.verses.filter(v => v._hay.includes(fq)).slice(0, 30)
    .map(v => `<div class="result"><span class="where">Verse ${v.id}</span>
      <a class="hit" href="#/verse/${v.id}">${hi(v.iast || v.devanagari)}</a></div>`);

  const qnaHits = DB.qna.filter(x => x._hay.includes(fq)).slice(0, 30)
    .map(x => `<div class="result"><span class="where">Q&amp;A · ${esc(x.refRaw)}</span>
      <a class="hit" href="#/verse/${x.verseIds[0]}"><strong>${esc(x.question)}</strong><br>${hi(x.answer)}</a></div>`);

  const total = themeHits.length + verseHits.length + qnaHits.length;
  render(`
    <div class="prose"><h1>Search: "${esc(q)}"</h1>
    <p class="empty-note">${total ? total + " results (searching IAST, Devanagari, themes and commentary — diacritics optional)" : "Nothing found. Try a shorter word, an IAST spelling without diacritics, or a verse number like 2.47."}</p></div>
    ${themeHits.join("")}${qnaHits.join("")}${verseHits.join("")}`, `Search: ${q}`);
}

function pageNotFound() {
  render(`<div class="prose"><h1>Not found</h1><p>That page doesn't exist. Try the <a href="#/">home page</a> or search above.</p></div>`, "Not found");
}

/* ---------------- router ---------------- */
function route() {
  if (!DB) return;
  const h = location.hash.replace(/^#\/?/, "");
  const [page, arg] = h.split("/");
  switch (page) {
    case "": pageHome(); break;
    case "chapters": pageChapters(); break;
    case "chapter": pageChapter(arg); break;
    case "verse": pageVerse(arg); break;
    case "themes": pageThemes(); break;
    case "theme": pageTheme(arg); break;
    case "qna": pageQnaIndex(); break;
    case "pronunciation": pagePronunciation(); break;
    case "about": pageAbout(); break;
    case "search": pageSearch(h.slice(7)); break;
    default: pageNotFound();
  }
}

document.getElementById("navsearch").addEventListener("submit", function (e) {
  e.preventDefault();
  const q = document.getElementById("navsearch-input").value.trim();
  if (q) location.hash = "#/search/" + encodeURIComponent(q);
});

window.addEventListener("hashchange", route);
loadData().then(route).catch(err => {
  app.innerHTML = `<div class="prose"><h1>Could not load data</h1><p>${esc(String(err))}</p><p>If you opened index.html directly from disk, run a local server instead: <code>python3 -m http.server</code> in the site folder, then open http://localhost:8000</p></div>`;
});

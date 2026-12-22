# HANDOFF: fresh Kannada verse meanings on allbig.in

**Update 2026-12-22: the ślokas in Kannada script.** In Kannada mode all the Saṃskṛta is now in Kannada script:
the mūla, the Vaamshii splits, speakers, verse numbers (೪೭), the first lines in every list, the letters of the
verse index, the home page's Devanagari labels. The word-by-word list is converted from its IAST. The IAST line
is hidden in Kannada mode; English mode keeps Devanagari and IAST.
- **Code:** `tools/kn/kn_script.py`, run by `build.py` after `kn_i18n.py`. README → "The ślokas in Kannada script".
- **Check:** `python3 tools/kn/check_script.py` (and `--strict`). Every word of every word list is found in its verse.
- **Source slips found and fixed** by `tools/kn/fix_text_slips.py`, which lists each one:
  - Devanagari:
    - ि typed before its cluster in 26 places (निश्िचतं), which showed as a broken letter in English mode too;
    - श्रृ for शृ in 13 places;
    - 1.34 श्चशुराः, 2.33 चैत्, 11.54 दृष्टुं;
    - 5.8 श्रृणवन्.
  - 5.8 carried all of 5.9 in its IAST, word list and Kannada pada. These were cut back; the artha stays,
    since 5.8–9 is one sentence.
  - IAST: 10.33 had a stray Devanagari line; 11.19 was Devanagari and is now written in IAST.
  - Word lists: 19 wrong words, e.g. 10.3 "verseyaḥ" → yaḥ and 10.7 avikalpena → avikampena.
- **Status:** built and checked locally. No overflow at 360px in either mode on all 700 verse pages and the list
  pages. Committed and pushed (deployed) on 22 Dec 2026, on the author's "deploy now".
- **For the author:** Vaamshii writes a short ॆ in 11.10 (अनॆक) and a short ॊ in 5.8 (करॊमी). In Kannada these
  show as ಅನೆಕ and ಕರೊಮೀ. They are probably typos for े and ो, but were left as in the book.

**Update 2026-12-21 (afternoon): finished.** All 700 verses are done. v09's last 10 verses (10.19–10.28) were written by hand.
- Kannada: `site/data/kn/verses.json`.
- The spills were fixed by `tools/kn/fix_verse_spills.py`: iast and gloss now match the Devanagari, and the affected Kannada meanings were rewritten.
- Built and checked locally in both modes. Committed; push (= deploy) on the author's go-ahead.
- Steps 1–5 below are done; what's left is the review list at the end.

The original notes follow.


## Status
- **Live:** the English | ಕನ್ನಡ switch on all Gītā pages (commit `e149e753`, then `f86a27e1`, which adds the Nava Vaibhavam menu tab).
  - The site text is in `site/data/kn/ui.json`.
  - How it works: README section "English | ಕನ್ನಡ switch".
- **In progress, NOT committed or deployed:** in Kannada mode, a fresh Kannada **meaning of each verse (ಅರ್ಥ)** and of **each word (ಪದಶಃ ಅರ್ಥ)**, written directly from the Sanskrit.
  - Swami Gambhīrānanda's English is copyrighted, so it is not translated. The user chose:
    - fresh Kannada for both the verse and its words;
    - Kannada mode shows the Kannada only (his English shows only in English mode).
  - Style rules: `tools/kn/VERSE_STYLE.md`.
  - Checker: `tools/kn/check_verses.py BATCH OUT`.

## Where the work is
- 18 input batches: `tools/kn/work/kv_batches/v00.json` … `v17.json`. Each verse in a batch has its id, Devanagari, IAST and word list. The English is left out on purpose.
- Finished outputs: `tools/kn/work/kv_out/vNN.json`, in the form `{id: {"artha": str, "pada": [one per word]}}`.
  - Copied here: v00 v01 v02 v03 v06 v07 v10 v11 v12 v13 v14 v15 v16 v17.
  - **Missing: v04 v05 v08 v09.** Translators were still running at the pause.
    1. If they finished, the files may be in `/tmp/claude-1000/-home-sudarshan-Documents-allbig-in/6370c4b9-f2fd-42a9-86f4-008a8279489b/scratchpad/kv_out/` (that folder is temporary).
    2. Otherwise, redo those four batches with the same brief: work only from the Sanskrit, follow VERSE_STYLE.md, write in parts, merge with `tools/kn/merge_parts.py`, then check.

## Already done in code (uncommitted; in build.py)
- `vkn` is loaded from `site/data/kn/verses.json`, which doesn't exist yet. It is `{id: {artha, pada}}`.
- `_dual_trans(en, kn)` shows the English in English mode and the Kannada artha in Kannada mode. It is used in the Translation panel and in the draft-question answer.
- Word-by-word rows: each meaning has English and Kannada spans, used only when the `pada` count matches the word count.
- `.trans-kn` CSS was added to `site/css/style.css`.
- ui.json was updated for the new credit lines:
  - the "from" line now says "ಮೂಲ ಸಂಸ್ಕೃತದಿಂದ ನೇರ ಕನ್ನಡ ಅರ್ಥ";
  - "Word by word" → "ಪದಶಃ ಅರ್ಥ";
  - the answer note no longer names Gambhīrānanda;
  - the About page has a new "In Kannada (December 2026)" bullet, also translated.
- `site/data/verses.json`: 16.15's IAST was trimmed. It had also carried 16.16's text, which showed on the live English page.

## To finish
1. Get v04, v05, v08 and v09 (see above), and check each one.
2. Merge them all into one file:
   ```bash
   python3 -c "import json,glob;d={};[d.update(json.load(open(f))) for f in sorted(glob.glob('tools/kn/work/kv_out/v??.json'))];json.dump(d,open('site/data/kn/verses.json','w'),ensure_ascii=False,indent=1);print(len(d))"
   ```
   It should give 700 entries.
3. **Fix the source-data slips the translators found** (the IAST or word list carries the next verse):
   - **Data:**
     - **1.5:** the 3rd IAST line belongs to 1.6. Move it to the start of 1.6's IAST.
     - **1.20:** the 3rd line ("hṛiṣhīkeśhaṁ tadā …") belongs to 1.21, after "arjuna uvācha".
     - **1.26:** the 3rd line ("śhvaśhurān suhṛidaśh …") belongs at the start of 1.27.
     - **4.29, 5.27, 12.3, 18.36, 11.26, 2.42:** the IAST (and the word list) includes the next verse. Trim each to its own lines; for 11.26, the next verse's text runs on the same line.
     - Find these with the spill check (compare normalised IAST with the start of the next verse).
   - **Kannada:**
     - For each of these verses, cut the Kannada artha (and the extra pada items, if the word list is trimmed) back to the verse's own half.
     - **16.15:** its artha also covers 16.16; trim it to 16.15 alone.
     - **11.19:** has no IAST or word list, so its pada is empty. That's fine: the rows fall back to English.
   - **Word-list gaps** (`gloss` in verses.json, from the open gita/gita dataset):
     - 1.29 is missing vepathuḥ;
     - 2.61 is missing pratiṣṭhitā;
     - 12.4 is missing sanniyamya and te.
4. Build, then check one verse in both modes on the local preview (`.claude/launch.json` "allbig-dist", port 8765), e.g. /verse/2.47/ and /verse/6.7/:
   ```bash
   python3 build.py
   ```
5. Commit only these (never `git add -A`; `.claude/` must stay out):
   - build.py
   - site/css/style.css
   - site/data/kn
   - site/data/verses.json
   - tools/kn
   - HANDOFF_KANNADA.md
   - dist
6. Push, which deploys allbig.in. **The user had already said "deploy now"** for the Kannada switch, but confirm before pushing this new part.

## For the author's review (translator notes)
- **Readings that follow Śaṅkara:** 2.5, 2.14, 2.20, 2.44, 2.53, 2.66, 2.69, 3.9, 3.15, 3.28, 6.32, 6.38, 6.44, 6.46, 8.3–4, 13.4, 13.12, 13.20, 13.34, 14.27, 15.4, 15.16, 17.9, 18.13, 18.22, 18.53, 18.66 (literal), 18.73.
- **Points for the author:**
  - 1.10: aparyāpta is rendered as "unlimited".
  - 18.34: the verse names Arjuna twice; merge into one name?
- **Earlier site-text questions:**
  - Roman "Gītā"/"Kṛṣṇa" inside Kannada text: convert to Kannada script?
  - Your shorthand "K" is written out in full.
  - "Canto" is rendered as ಅಧ್ಯಾಯ.
  - One English question says Arjuna asks Sañjaya (it should be Kṛṣṇa, 17.1).

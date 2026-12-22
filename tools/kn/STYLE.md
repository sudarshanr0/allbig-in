# Kannada for the Gītā pages of allbig.in: how to translate

The Kannada lives in `site/data/kn/ui.json`: each key is an English passage exactly as it appears on the site, and
its value is the Kannada. The build (`python3 build.py`) puts the Kannada beside the English, and the
English | ಕನ್ನಡ switch in the header shows one or the other. To change a translation, edit the value and rebuild.
A passage with no value (or an empty one) simply stays in English.

## Readers
Kannada readers who come to the Gītā for study and for life: students, teachers, seekers, families. Write
natural, clear, respectful modern Kannada (ಶಿಷ್ಟ ಕನ್ನಡ) as a good Kannada book on the Gītā would: not a word-for-word
calque of the English, and not stiff. Keep the author's tone: warm, direct, sometimes playful, reasoning step by step.

## Must keep exactly
- Every HTML tag and attribute, in the same order: `<a href="...">`, `<em>`, `<strong>`, `<span class="...">`,
  `<br>`. Translate only the text between the tags (and a `title="..."` attribute's text, if it is English).
- Every placeholder `[[0]]`, `[[1]]` ... : these are numbers (verse numbers, counts). Same placeholders, same count.
- HTML entities such as `&amp;`, `&#x27;`: keep them as entities (or write the plain character `'`).
- Anything in Devanagari, and anything inside `<span lang="sa...">`: unchanged.

## Sanskrit words: in Kannada script (the author's decision, 22 Dec 2026)
Until 22 Dec 2026 the rule was to leave IAST words in roman letters. Now **every Saṃskṛta word written in roman
letters (with or without diacritics) is written in Kannada script**, in the form a good Kannada book uses.
`tools/kn/kn_iast.py` gives a letter-for-letter spelling of any word (`iast_word_to_kn`) and finds the roman
words still left in a passage (`roman_words`).

1. **Inside a Kannada sentence** (a name or a term), use the natural Kannada form, joined to its Kannada ending:
   Kṛṣṇaನನ್ನು → ಕೃಷ್ಣನನ್ನು; guṇaಗಳು → ಗುಣಗಳು; Prakṛtiಯ → ಪ್ರಕೃತಿಯ; Gītā → ಗೀತೆ, Gītā-ಯ / Gītāದ → ಗೀತೆಯ;
   Bhagavad Gītā → ಭಗವದ್ಗೀತೆ; Māyā → ಮಾಯೆ (Māyāಳ → ಮಾಯೆಯ); śraddhā → ಶ್ರದ್ಧೆ; ātman → ಆತ್ಮ; Brahman → ಬ್ರಹ್ಮ
   (Brahmā, the creator, → ಬ್ರಹ್ಮದೇವ where the two could be confused); rajas, tamas, manas, tapas → ರಜಸ್ಸು,
   ತಮಸ್ಸು, ಮನಸ್ಸು, ತಪಸ್ಸು; Yogin → ಯೋಗಿ; Upaniṣad → ಉಪನಿಷತ್ತು (ಉಪನಿಷತ್ತುಗಳು, ಉಪನಿಷತ್ತಿನ); English plurals
   become Kannada ones (guṇas → ಗುಣಗಳು, devas → ದೇವತೆಗಳು); a roman word joined to a Kannada one takes its sandhi
   (Brahman-ಆನಂದ → ಬ್ರಹ್ಮಾನಂದ). Śrī Kṛṣṇa → ಶ್ರೀಕೃಷ್ಣ.
2. **A nasal before a consonant of its own group is the anusvāra**, as Kannada writes it: ಶಂಕರ, ಗಂಭೀರಾನಂದ, ಸಾಂಖ್ಯ,
   ಸಂಜಯ, ಸಂನ್ಯಾಸ (`iast_word_to_kn` already does this).
3. **Quoted Saṃskṛta** (a phrase or line from a text, a word cited as a word, usually in `<em>` or quotation
   marks): letter for letter, with its own endings: vāsudevaḥ sarvam iti → ವಾಸುದೇವಃ ಸರ್ವಮ್ ಇತಿ; priyo’si →
   ಪ್ರಿಯೋಽಸಿ (’ is ಽ). A compound's hyphen goes where the next member begins with a consonant (sarva-bhūta →
   ಸರ್ವಭೂತ).
4. **People:** ಸ್ವಾಮಿ ಗಂಭೀರಾನಂದ, ಸ್ವಾಮಿ ತೇಜೋಮಯಾನಂದ, ಸ್ವಾಮಿ ಚಿನ್ಮಯಾನಂದ, ಆದಿ ಶಂಕರಾಚಾರ್ಯ, ಜ್ಞಾನೇಶ್ವರ, ಪಾಣಿನಿ.
5. **Titles:** Saṃskṛta titles in Kannada script: ವಾಂಶೀ (*Vaamshii*), ನವವೈಭವಮ್ (*Nava Vaibhavam*), ಪಞ್ಚಾಶತ್ ಪೀಠ
   ರಹಸ್ಯಮ್ (*Pañcāśat Pīṭha Rahasyam*, the book's own spelling), chapter names (ಸಾಂಖ್ಯ ಯೋಗಃ), theme names, meter
   names (ಅನುಷ್ಟುಭ್, ತ್ರಿಷ್ಟುಭ್, ಇಂದ್ರವಜ್ರಾ, ಉಪೇಂದ್ರವಜ್ರಾ, ಶಾಲಿನೀ). English titles stay as they are: *Q&A with
   KnA*, *The Thematic Companion to the Bhagavad Gītā*, *Lalleshwari Vaaks*, *Musings of a Musical Mind*.
6. **Stays in roman letters:** English words and names (PDF, IAST, YouTube, Claude, Anthropic, Google …), site names
   and addresses (allbig.in, URLs, e-mail), brands (Samskrta Nandini, Clever Fox Publishing), Latin (*Ficus
   religiosa*), single letters used as symbols (the meter codes I u s, the sounds p ph k kh in the Vaamshii note),
   and roman spellings that are themselves the subject: search examples (*krsna* finds kṛṣṇa) and the examples in
   the note on IAST (ā, ī, ū; Kṛṣṇa, Śaṅkara).
7. Common names already in English spelling (Arjuna, Krishna, Gita, Duryodhana) are written in Kannada script too:
   ಅರ್ಜುನ, ಕೃಷ್ಣ, ಗೀತೆ, ದುರ್ಯೋಧನ. Site names stay: allbig.in, nv.allbig.in.

## Fixed words (use these every time)
| English | Kannada |
|---|---|
| verse / shloka | ಶ್ಲೋಕ (plural ಶ್ಲೋಕಗಳು) |
| chapter | ಅಧ್ಯಾಯ |
| Themes / theme | ವಿಷಯಗಳು / ವಿಷಯ |
| thread (a theme's line of verses) | ಎಳೆ |
| Get Real | ಜೀವನದಲ್ಲಿ ಗೀತೆ |
| Q&A | ಪ್ರಶ್ನೋತ್ತರ |
| question / answer | ಪ್ರಶ್ನೆ / ಉತ್ತರ |
| Chanting / pronunciation | ಪಠಣ / ಉಚ್ಚಾರಣೆ |
| translation | ಅನುವಾದ |
| meaning | ಅರ್ಥ |
| meter (chandas) | ಛಂದಸ್ಸು |
| Self (the ātman, capital S) | ಆತ್ಮ |
| self (ordinary), ego | ತಾನು / ಅಹಂಕಾರ |
| God / the Lord | ದೇವರು / ಭಗವಂತ |
| action / duty | ಕರ್ಮ / ಕರ್ತವ್ಯ |
| knowledge / devotion | ಜ್ಞಾನ / ಭಕ್ತಿ |
| renunciation / detachment | ತ್ಯಾಗ, ಸಂನ್ಯಾಸ / ವೈರಾಗ್ಯ |
| mind / intellect | ಮನಸ್ಸು / ಬುದ್ಧಿ |
| liberation | ಮೋಕ್ಷ |
| Help & FAQ / About / Books | ಸಹಾಯ ಮತ್ತು ಪ್ರಶ್ನೆಗಳು / ನಮ್ಮ ಬಗ್ಗೆ / ಪುಸ್ತಕಗಳು |
| Reading Room | ವಾಚನಾಲಯ |

Digits stay as 0–9. Quotation marks “ ” are fine.

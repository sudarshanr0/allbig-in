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

## Sanskrit words
- Words written in IAST with diacritics (Kṛṣṇa, Arjuna's *viṣāda*, Sāṅkhya Yogaḥ, ātman, saṅkalpa, Adhyāya, Mātṛkā,
  Śaṅkara-bhāṣya): **leave them exactly as written, in roman letters with their diacritics.** This is the author's
  rule. Chapter names (… Yogaḥ) and theme names that are Sanskrit (Jñāna, Karman, Bhakti …) stay as they are.
- The same applies to names of people written with diacritics (Swami Gambhīrānanda, Ādi Śaṅkarācārya).
- Common names written in plain English spelling (Arjuna, Krishna, Gita, Bhagavad Gita, Duryodhana) are written in
  Kannada script: ಅರ್ಜುನ, ಕೃಷ್ಣ, ಗೀತೆ, ಭಗವದ್ಗೀತೆ, ದುರ್ಯೋಧನ.
- Book titles stay in English and italic: *Vaamshii*, *The Thematic Companion to the Bhagavad Gītā*, *Q&A with KnA*,
  *Nava Vaibhavam*. Site names stay: allbig.in, nv.allbig.in.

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

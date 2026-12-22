"""One-off tidy (22 Dec 2026) after the roman Saṃskṛta in site/data/kn/ui.json was put into Kannada script
(tools/kn/check_iast.py). The batch edits could not cross an HTML tag, so a few seams were left:

  * a hyphen between a closing tag and a Kannada ending (<em>ಗುಣ</em>-ಗಳನ್ನು -> <em>ಗುಣ</em>ಗಳನ್ನು);
  * glosses that, once both sides were Kannada, only repeated the word (ಸುಖ (ಸುಖ));
  * two question titles whose sense was carried by roman capitals and spellings (Brahman and brahman;
    the ātman, the aatman and the Aatman): glossed instead;
  * a quotation split after a y/v glide the IAST way (ಆತ್ಮನ್ಯ್ ಅವಸ್ಥಿತಮ್ -> ಆತ್ಮನ್ಯವಸ್ಥಿತಮ್);
  * a few endings and names made to match the site's own labels (theme names ಬ್ರಹ್ಮ, ಸೃಷ್ಟಿಶಾಸ್ತ್ರ).

Run once: python3 tools/kn/tidy_iast.py   (a second run changes nothing). Written by Claude (Anthropic)."""
import json
import re

UI = "site/data/kn/ui.json"
raw = open(UI, encoding="utf-8").read()
T = json.loads(raw)
log = []

FIX = [  # (old, new): each replaced wherever it occurs in a Kannada value
    ("<em>ತಪಸ್ಸು</em>-ಅನ್ನು", "<em>ತಪಸ್ಸನ್ನು</em>"),
    ("<em>ಬುದ್ಧಿ</em> (ಬುದ್ಧಿ/ವಿವೇಚನೆ), <em>ಧೃತಿ</em> (ಧೃತಿ/ದೃಢಸಂಕಲ್ಪ) ಮತ್ತು <em>ಸುಖ</em> (ಸುಖ)",
     "<em>ಬುದ್ಧಿ</em> (ವಿವೇಚನೆ), <em>ಧೃತಿ</em> (ದೃಢಸಂಕಲ್ಪ) ಮತ್ತು <em>ಸುಖ</em>"),
    ("ಹೀಗೆ ಆ ದರ್ಶನವು <em>ವಿಶ್ವರೂಪ</em> — ವಿಶ್ವರೂಪ;", "ಹೀಗೆ ಆ ದರ್ಶನವು <em>ವಿಶ್ವರೂಪ</em>;"),
    ("<em>ಸಂನ್ಯಾಸ</em> (ಸಂನ್ಯಾಸ) ಮತ್ತು <em>ತ್ಯಾಗ</em> (ತ್ಯಾಗ)", "<em>ಸಂನ್ಯಾಸ</em> ಮತ್ತು <em>ತ್ಯಾಗ</em>"),
    ("<em>ಮನಸ್</em> (ಮನಸ್ಸು/ಭಾವ) ಮತ್ತು <em>ಬುದ್ಧಿ</em> (ಬುದ್ಧಿ/ಸಂಕಲ್ಪ)", "<em>ಮನಸ್</em> (ಭಾವ) ಮತ್ತು <em>ಬುದ್ಧಿ</em> (ಸಂಕಲ್ಪ)"),
    ("ಎಂದರೆ <em>ಮೂಲಪ್ರಕೃತಿ</em> — ಮೂಲಪ್ರಕೃತಿ;", "ಎಂದರೆ <em>ಮೂಲಪ್ರಕೃತಿ</em>;"),
    ("ದೈವೀ ಸಂಪತ್ — ದೈವೀ ಸಂಪತ್ತು — ಅನ್ನು", "ದೈವೀ ಸಂಪತ್ತನ್ನು"),
    ("ಸ್ಥಿರಪ್ರಜ್ಞನ — ಸ್ಥಿತಪ್ರಜ್ಞನ — ಲಕ್ಷಣಗಳೇನು?", "ಸ್ಥಿತಪ್ರಜ್ಞನ ಲಕ್ಷಣಗಳೇನು?"),
    ("<em>ಸ್ವಧರ್ಮ</em> ಯ ಪುನರುಚ್ಚಾರ", "<em>ಸ್ವಧರ್ಮ</em>ದ ಪುನರುಚ್ಚಾರ"),
    ("<em>ಅಹಿಂಸಾ</em>ದ ಬೇರೂ", "<em>ಅಹಿಂಸೆ</em>ಯ ಬೇರೂ"),
    ("<em>ಆತ್ಮನ್ಯ್ ಅವಸ್ಥಿತಮ್</em>", "<em>ಆತ್ಮನ್ಯವಸ್ಥಿತಮ್</em>"),
    ("<em>ಆಸುರೀಷ್ವ್ ಏವ ಯೋನಿಷು</em>", "<em>ಆಸುರೀಷ್ವೇವ ಯೋನಿಷು</em>"),
    ("ಬ್ರಹ್ಮ ಮತ್ತು ಬ್ರಹ್ಮ.", "ಬ್ರಹ್ಮ (ಪರಮತತ್ತ್ವ) ಮತ್ತು ಬ್ರಹ್ಮ (ವೇದ)."),
    ("ಆತ್ಮ, ಆತ್ಮ, ಮತ್ತು ಆತ್ಮ.", "ಆತ್ಮ (ತಾನು), ಆತ್ಮ (ಜೀವ) ಮತ್ತು ಆತ್ಮ (ಪರಮಾತ್ಮ)."),
    ("ಆತ್ಮ, ಆತ್ಮ ಮತ್ತು ಆತ್ಮ.", "ಆತ್ಮ (ತಾನು), ಆತ್ಮ (ಜೀವ) ಮತ್ತು ಆತ್ಮ (ಪರಮಾತ್ಮ)."),
    ('<a href="/theme/h/">ಬ್ರಹ್ಮನ್ →</a>', '<a href="/theme/h/">ಬ್ರಹ್ಮ →</a>'),
    ("‘ಬ್ರಹ್ಮನ್‌ನಲ್ಲಿ ನೆಲೆಗೊಳ್ಳುವುದು’", "‘ಬ್ರಹ್ಮದಲ್ಲಿ ನೆಲೆಗೊಳ್ಳುವುದು’"),
    ('<a href="/theme/c/">ವಿಶ್ವರಚನೆ</a>', '<a href="/theme/c/">ಸೃಷ್ಟಿಶಾಸ್ತ್ರ</a>'),
    ("ವಿಶ್ವರಚನೆಯ ಆಳಗಳಿಂದ (ವಿಶ್ವರಚನೆ)", "ವಿಶ್ವರಚನೆಯ ಆಳಗಳಿಂದ (ಸೃಷ್ಟಿಶಾಸ್ತ್ರ)"),
]
SEAM = re.compile(r"</(em|strong|a|i)>-(?=[ಕ-ಹೞ])")   # tag, hyphen, a Kannada ending

for k, v in T.items():
    if v == k:
        continue
    new = v
    for old, rep in FIX:
        if old in new:
            new = new.replace(old, rep)
            log.append(f"{old[:40]} -> {rep[:40]}")
    new, n = SEAM.subn(r"</\1>", new)
    if n:
        log.append(f"{n} hyphen(s) after a tag: {k[:50]}")
    T[k] = new

open(UI, "w", encoding="utf-8").write(json.dumps(T, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
print("\n".join(log) or "nothing to change")
print(len(log), "changes")

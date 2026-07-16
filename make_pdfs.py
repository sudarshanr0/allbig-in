#!/usr/bin/env python3
"""Generate downloadable PDFs of the two free books from their manuscripts."""
import re, html, sys
from weasyprint import HTML

def md_to_html(txt):
    out, lines = [], txt.split("\n")
    buf = []
    def flush():
        if buf:
            p = " ".join(buf).strip()
            if p: out.append(f"<p>{inline(p)}</p>")
            buf.clear()
    def inline(s):
        s = html.escape(s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
        return s
    for ln in lines:
        l = ln.rstrip()
        if not l.strip():
            flush(); continue
        m = re.match(r"^(#{1,4})\s+(.*)$", l)
        if m:
            flush()
            lvl = len(m.group(1)) + 1   # h2..h5 (h1 reserved for title page)
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
            continue
        if re.match(r"^[-*_]{3,}\s*$", l):
            flush(); out.append("<hr>"); continue
        buf.append(l)
    flush()
    return "\n".join(out)

CSS = """
@page { size: A5; margin: 18mm 15mm 20mm 15mm;
  @bottom-center { content: counter(page); font-family: 'Noto Serif'; font-size: 9pt; color: #666; } }
@page :first { @bottom-center { content: none; } }
body { font-family: 'Noto Serif', 'Noto Serif Devanagari', serif;
  font-size: 10.5pt; line-height: 1.55; color: #1C1B18; }
h1 { font-size: 22pt; text-align: center; margin: 40mm 0 6mm; line-height: 1.3; }
h2 { font-size: 15pt; margin: 18pt 0 6pt; color: #23427A; page-break-after: avoid; }
h3 { font-size: 12.5pt; margin: 14pt 0 5pt; page-break-after: avoid; }
h4, h5 { font-size: 11pt; margin: 10pt 0 4pt; page-break-after: avoid; }
p { margin: 0 0 7pt; text-align: justify; }
hr { border: 0; border-top: 0.5pt solid #C9C4B4; margin: 12pt 20%; }
.titlepage { text-align: center; page-break-after: always; }
.titlepage .sub { font-style: italic; color: #444; margin-top: 4mm; }
.titlepage .om { font-size: 26pt; color: #A87E24; margin-top: 30mm; }
.titlepage .site { margin-top: 55mm; font-size: 9pt; color: #666; }
"""

def build_pdf(src_path, out_path, title, subtitle):
    txt = open(src_path, encoding="utf-8").read()
    body = md_to_html(txt)
    doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
    <div class="titlepage">
      <div class="om">ॐ</div>
      <h1>{html.escape(title)}</h1>
      <div class="sub">{html.escape(subtitle)}</div>
      <div class="site">Sudarshan Ravi · allbig.in · free distribution</div>
    </div>
    {body}
    </body></html>"""
    HTML(string=doc).write_pdf(out_path)
    print("wrote", out_path)

if __name__ == "__main__":
    import os
    os.makedirs("site/downloads", exist_ok=True)
    build_pdf("/mnt/project/BG_Thematic_Companion_Final.docx",
              "site/downloads/thematic-companion.pdf",
              "The 700 Shlokas Arranged by Theme",
              "A Thematic Companion to the Bhagavad Gītā")
    build_pdf("/mnt/project/BG_vamshi_5X8_fonted.docx",
              "site/downloads/vaamshii.pdf",
              "Vaamshii",
              "An aid to accurate pronunciation of the Bhagavad Gita")
    build_pdf("/mnt/project/Logical_BG_Complete.docx",
              "site/downloads/qna-with-kna.pdf",
              "Q&A with KnA",
              "The Bhagavad Gītā through Questions and Solutions")

#!/usr/bin/env python3
"""Build the English PDF from the page-by-page HTML fragments in parts/."""
import glob, os, sys
import pymupdf

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = "/usr/share/fonts/truetype/dejavu"

CSS = """
@font-face { font-family: bodyfont; src: url(DejaVuSerif.ttf); }
@font-face { font-family: bodyfont; src: url(DejaVuSerif-Bold.ttf); font-weight: bold; }
@font-face { font-family: bodyfont; src: url(DejaVuSerif.ttf); font-style: italic; }
@font-face { font-family: headfont; src: url(DejaVuSans-Bold.ttf); }
@font-face { font-family: symfont; src: url(DejaVuSans.ttf); }

body { font-family: bodyfont; font-size: 9.7pt; line-height: 1.45; color: #111; }
h1 { font-family: headfont; font-size: 16pt; text-align: center; color: #0d1b6b;
     border: 2pt solid #0d1b6b; border-radius: 5pt; padding: 8pt 6pt; margin: 2pt 0 11pt 0;
     background-color: #eef1fb; }
h2 { font-family: headfont; font-size: 10.4pt; color: #0d1b6b; background-color: #e7ebfa;
     border: 0.9pt solid #0d1b6b; border-radius: 3pt; padding: 3.5pt 7pt; margin: 10pt 0 6pt 0; }
h3 { font-family: headfont; font-size: 9.8pt; margin: 8pt 0 4pt 0; }
p { margin: 0 0 5pt 0; text-align: justify; }
ul { margin: 0 0 7pt 0; padding-left: 13pt; }
li { margin: 0 0 3.5pt 0; }
ul.star { list-style-type: none; padding-left: 2pt; }
ul.star > li:before { content: "\\2605  "; color: #0d1b6b; font-family: symfont; }
ul.arrow { list-style-type: none; padding-left: 2pt; }
ul.arrow > li:before { content: "\\21E8  "; color: #0d1b6b; font-family: symfont; }
ul.dot { list-style-type: none; padding-left: 2pt; }
ul.dot > li:before { content: "\\2022  "; color: #0d1b6b; }
table { border-collapse: collapse; width: 100%; margin: 3pt 0 9pt 0; font-size: 9.3pt; }
th { font-family: symfont; font-weight: bold; background-color: #e7ebfa; color: #0d1b6b;
     border: 0.9pt solid #444; padding: 4pt 5pt; text-align: center; }
td { border: 0.7pt solid #666; padding: 3.3pt 5pt; vertical-align: middle; }
td.c { text-align: center; }
.sym { font-family: symfont; }
.box { font-family: symfont; font-size: 8.7pt; border: 0.8pt solid #0d1b6b; border-radius: 3pt;
       padding: 2pt 5pt; background-color: #f2f4fd; }
.note { font-size: 8.8pt; }
.formula { font-family: symfont; text-align: center; font-size: 10.5pt; margin: 4pt 0 5pt 0; }
.cap { font-size: 8.3pt; font-style: italic; color: #333; text-align: center; margin: 1pt 0 7pt 0; }
table.prefixes td, table.prefixes th { text-align: center; }
table.prefixes td:first-child { text-align: left; }
.two { column-count: 2; column-gap: 14pt; }
.eqbox { border: 0.8pt solid #6474c8; border-radius: 4pt; background-color: #f7f8fe;
         padding: 7pt 9pt 3pt 9pt; margin: 4pt 0 9pt 0; }
table.prefixes th:nth-child(1) { width: 42%; }
table.prefixes th:nth-child(2) { width: 18%; }
"""

HEADER = "instagram --- @ssc.motivation.wala"
FOOTER = "For Study Notes of Government Jobs, message on WhatsApp 7742999459"


def rectfn(n):
    r = pymupdf.paper_rect("a4")
    return pymupdf.Rect(46, 52, r.width - 40, r.height - 46)


def section_for(fragment, arch, title_page=False):
    story = pymupdf.Story(html=fragment, user_css=CSS, archive=arch)
    tmp = os.path.join(HERE, ".build_tmp.pdf")
    writer = pymupdf.DocumentWriter(tmp)
    while True:
        dev = writer.begin_page(pymupdf.paper_rect("a4"))
        more, _ = story.place(rectfn(0))
        story.draw(dev)
        writer.end_page()
        if not more:
            break
    writer.close()
    doc = pymupdf.open(tmp)
    return doc


def build(out_pdf, parts=None):
    files = parts or sorted(glob.glob(os.path.join(HERE, "parts", "p*.html")))
    arch = pymupdf.Archive(FONT_DIR)
    out = pymupdf.open()

    cover = (
        '<div style="text-align:center;">'
        '<p style="font-size:9pt;color:#666;text-align:center;">SSC &mdash; Complete Study Notes</p>'
        '<h1 style="font-size:34pt;padding:26pt 10pt;margin-top:120pt;border-width:3pt;">PHYSICS</h1>'
        '<p style="font-size:11pt;text-align:center;">English Translation of the Hindi Edition</p>'
        '<p style="font-size:9pt;color:#444;text-align:center;">All 17 chapters &middot; formulas and tables preserved</p>'
        '</div>'
    )
    doc = section_for(cover, arch)
    out.insert_pdf(doc)
    doc.close()

    for f in files:
        doc = section_for(open(f, encoding="utf-8").read(), arch)
        out.insert_pdf(doc)
        doc.close()

    rect = pymupdf.paper_rect("a4")
    W, H = rect.width, rect.height
    m_l, m_r = 46, 40
    for i, page in enumerate(out):
        if i == 0:
            continue
        page.insert_text((W - m_r - 148, 30), HEADER, fontsize=7.6, fontname="helv",
                         color=(0.25, 0.25, 0.25))
        page.draw_line(pymupdf.Point(m_l, 35), pymupdf.Point(W - m_r, 35),
                       color=(0.15, 0.18, 0.45), width=0.6)
        page.draw_line(pymupdf.Point(m_l, H - 38), pymupdf.Point(W - m_r, H - 38),
                       color=(0.15, 0.18, 0.45), width=0.6)
        page.insert_text((m_l, H - 27), FOOTER, fontsize=7.4, fontname="helv",
                         color=(0.25, 0.25, 0.25))
        page.insert_text((W - m_r - 26, H - 27), str(i + 1), fontsize=7.4, fontname="helv",
                         color=(0.35, 0.35, 0.35))

    try:
        out.subset_fonts()
    except Exception as e:
        print("subset_fonts skipped:", e)
    out.set_metadata({"title": "Physics - SSC Complete Notes (English)",
                      "author": "Translated from the Hindi original"})
    out.save(out_pdf, garbage=4, deflate=True, clean=True)
    out.close()
    print("sections:", len(files), "->", out_pdf)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "physics_english.pdf")
    build(out)

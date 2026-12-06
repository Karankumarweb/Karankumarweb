#!/usr/bin/env python3
"""Build the English PDF from the page-by-page HTML fragments in parts/."""
import glob, json, os, sys
import pymupdf

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
FIG_DIR = os.path.join(HERE, "figs")
MANIFEST = os.path.join(FIG_DIR, "manifest.json")

CSS = """
@font-face { font-family: bodyfont; src: url(DejaVuSerif.ttf); }
@font-face { font-family: bodyfont; src: url(DejaVuSerif-Bold.ttf); font-weight: bold; }
@font-face { font-family: bodyfont; src: url(DejaVuSerif.ttf); font-style: italic; }
@font-face { font-family: headfont; src: url(DejaVuSans-Bold.ttf); }
@font-face { font-family: symfont; src: url(DejaVuSans.ttf); }

body { font-family: bodyfont; font-size: 9.3pt; line-height: 1.38; color: #111; }
h1 { font-family: headfont; font-size: 16pt; text-align: center; color: #0d1b6b;
     border: 2pt solid #0d1b6b; border-radius: 5pt; padding: 7pt 6pt; margin: 2pt 0 9pt 0;
     background-color: #eef1fb; }
h2 { font-family: headfont; font-size: 10.4pt; color: #0d1b6b; background-color: #e7ebfa;
     border: 0.9pt solid #0d1b6b; border-radius: 3pt; padding: 3pt 7pt; margin: 8pt 0 5pt 0; }
h3 { font-family: headfont; font-size: 9.8pt; margin: 8pt 0 4pt 0; }
p { margin: 0 0 5pt 0; text-align: justify; }
ul { margin: 0 0 7pt 0; padding-left: 13pt; }
li { margin: 0 0 2.8pt 0; }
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
table.figgrid { width: 100%; border-collapse: collapse; margin-top: 8pt; }
table.figgrid td { border: none; padding: 3pt 5pt; width: 50%; vertical-align: top; text-align: center; }
table.figgrid img { width: 100%; }
p.figcap { font-size: 7.8pt; font-style: italic; color: #555; text-align: center;
           margin: 6pt 0 0 0; }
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


def figure_html(page_no, figs, maxfigs=4, cell_w=246.0, max_h=118.0):
    if not figs:
        return ""
    figs = figs[:maxfigs]
    rows, cells = "", []
    from PIL import Image
    for name in figs:
        try:
            with Image.open(os.path.join(FIG_DIR, name)) as im:
                aspect = im.height / max(1, im.width)
        except Exception:
            aspect = 1.0
        pct = int(min(100, max_h * 100 / (cell_w * aspect)))
        cells.append(f'<td><img src="{name}" style="width:{pct}%"/></td>')
    for i in range(0, len(cells), 2):
        pair = cells[i:i + 2]
        if len(pair) == 1:
            pair.append('<td></td>')
        rows += "<tr>" + "".join(pair) + "</tr>"
    return ('<table class="figgrid">' + rows + "</table>"
            '<p class="figcap">Figures reproduced from the original Hindi page</p>')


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


def page_html(f, manifest):
    base = os.path.basename(f)
    page_no = int(base[1:3]) if base.startswith("p") else 0
    return open(f, encoding="utf-8").read() + figure_html(page_no, manifest.get(page_no, []))


def apply_index_numbers(offsets):
    """write the real start page of every chapter into the index fragment"""
    tmpl_path = os.path.join(HERE, "index_template.txt")
    if not os.path.exists(tmpl_path):
        return
    html = open(tmpl_path, encoding="utf-8").read()
    for src_page, real_page in offsets.items():
        html = html.replace("{{P%d}}" % src_page, str(real_page))
    open(os.path.join(HERE, "parts", "p02.html"), "w", encoding="utf-8").write(html)


def build(out_pdf, parts=None):
    files = parts or sorted(glob.glob(os.path.join(HERE, "parts", "p*.html")))
    arch = pymupdf.Archive()
    arch.add(FONT_DIR)
    arch.add(FIG_DIR)
    manifest = {}
    if os.path.exists(MANIFEST):
        manifest = {int(k): v for k, v in json.load(open(MANIFEST)).items()}
    out = pymupdf.open()

    # pass 1: work out which PDF page each chapter starts on
    offsets, cursor = {}, 2
    for f in files:
        doc = section_for(page_html(f, manifest), arch)
        offsets[int(os.path.basename(f)[1:3])] = cursor
        cursor += doc.page_count
        doc.close()
    apply_index_numbers(offsets)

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
        doc = section_for(page_html(f, manifest), arch)
        out.insert_pdf(doc)
        doc.close()

    rect = pymupdf.paper_rect("a4")
    W, H = rect.width, rect.height
    m_l, m_r = 46, 40
    for i, page in enumerate(out):
        if i == 0:
            continue
        # double decorative frame like the original notes
        page.draw_rect(pymupdf.Rect(15, 15, W - 15, H - 15), color=(0.13, 0.13, 0.35), width=1.1)
        page.draw_rect(pymupdf.Rect(20, 20, W - 20, H - 20), color=(0.13, 0.13, 0.35), width=0.5)
        for cx, cy in ((20, 20), (W - 20, 20), (20, H - 20), (W - 20, H - 20)):
            page.draw_circle(pymupdf.Point(cx, cy), 1.9, color=(0.13, 0.13, 0.35), fill=(0.13, 0.13, 0.35))
        page.insert_text((W - m_r - 148, 31), HEADER, fontsize=7.6, fontname="helv",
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

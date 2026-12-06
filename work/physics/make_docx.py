#!/usr/bin/env python3
"""Convert the same HTML fragments into an editable DOCX mirroring the PDF."""
import glob, json, os, re
from html.parser import HTMLParser

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
FIG_DIR = os.path.join(HERE, "figs")
BLUE = RGBColor(0x0D, 0x1B, 0x6B)
HEADER = "instagram --- @ssc.motivation.wala"
FOOTER = "For Study Notes of Government Jobs, message on WhatsApp 7742999459"

VOID = {"br", "img", "hr", "col", "meta", "link"}


class Node:
    def __init__(self, tag, attrs=None, parent=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.parent = parent
        self.children = []  # Node | str

    def text(self):
        out = []
        for c in self.children:
            out.append(c if isinstance(c, str) else c.text())
        return "".join(out)

    def find_all(self, tag):
        tags = (tag,) if isinstance(tag, str) else tuple(tag)
        res = []
        for c in self.children:
            if isinstance(c, Node):
                if c.tag in tags:
                    res.append(c)
                res.extend(c.find_all(tag))
        return res


class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.cur)
        self.cur.children.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        node = self.cur
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.cur = node.parent

    def handle_data(self, data):
        if data.strip() or (data and self.cur.children and isinstance(self.cur.children[-1], str)):
            self.cur.children.append(data)


def parse(html):
    t = Tree()
    t.feed(html)
    return t.root


INLINE_MAP = {"b": "bold", "strong": "bold", "i": "italic", "em": "italic",
              "sup": "superscript", "sub": "subscript"}


def add_runs(par, node, bold=False, italic=False, mono=False, size=None, color=None):
    for c in node.children:
        if isinstance(c, str):
            txt = re.sub(r"\s+", " ", c)
            if not txt:
                continue
            r = par.add_run(txt)
            r.bold = bold
            r.italic = italic
            if size:
                r.font.size = Pt(size)
            if color:
                r.font.color.rgb = color
        else:
            b, i = bold, italic
            if c.tag in INLINE_MAP:
                if INLINE_MAP[c.tag] == "bold":
                    b = True
                elif INLINE_MAP[c.tag] == "italic":
                    i = True
                add_runs(par, c, b, i, mono, size, color)
                continue
            cls = c.attrs.get("class", "")
            if "sym" in cls:
                b = b
            add_runs(par, c, b, i, mono, size, color)


def shade(cell, hexcolor):
    el = OxmlElement("w:shd")
    el.set(qn("w:val"), "clear")
    el.set(qn("w:fill"), hexcolor)
    cell._tc.get_or_add_tcPr().append(el)


def style_doc(doc):
    st = doc.styles["Normal"]
    st.font.name = "Cambria"
    st.font.size = Pt(10.5)
    st.paragraph_format.space_after = Pt(3)
    st.paragraph_format.line_spacing = 1.12


def add_header_footer(section):
    hdr = section.header.paragraphs[0]
    hdr.text = ""
    run = hdr.add_run(HEADER)
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor(0x44, 0x44, 0x44)
    hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    ftr = section.footer.paragraphs[0]
    ftr.text = ""
    run = ftr.add_run(FOOTER)
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor(0x44, 0x44, 0x44)


MARKERS = {"star": "\u2605 ", "arrow": "\u21E8 ", "dot": "\u2022 "}


def emit_ul(doc, ul, level):
    cls = ul.attrs.get("class", "").split()
    marker = MARKERS.get(cls[0], "\u2022 ") if cls else "\u2022 "
    if level:
        marker = "\u2013 "
    for li in [x for x in ul.children if isinstance(x, Node) and x.tag == "li"]:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.5 + 0.6 * level)
        p.paragraph_format.space_after = Pt(2)
        p.add_run(marker)
        holder = Node("span")
        holder.children = [ch for ch in li.children
                           if not (isinstance(ch, Node) and ch.tag == "ul")]
        add_runs(p, holder)
        for sub in [ch for ch in li.children if isinstance(ch, Node) and ch.tag == "ul"]:
            emit_ul(doc, sub, level + 1)


def emit_table(doc, node):
    rows = [tr for tr in node.find_all("tr")]
    if not rows:
        return
    ncol = max(len(tr.find_all(["th", "td"])) for tr in rows)
    table = doc.add_table(rows=len(rows), cols=ncol)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r_i, tr in enumerate(rows):
        cells = tr.find_all(["th", "td"])
        row = table.rows[r_i].cells
        for idx, cellnode in enumerate(cells):
            if idx >= ncol:
                break
            cell = row[idx]
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            is_head = cellnode.tag == "th"
            if "c" in cellnode.attrs.get("class", "") or is_head:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            txt = cellnode.text()
            r = p.add_run(re.sub(r"\s+", " ", txt).strip())
            r.font.size = Pt(9.5)
            if is_head:
                r.bold = True
                r.font.color.rgb = BLUE
                shade(cell, "E7EBFA")
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def walk(doc, node, list_style=None):
    for c in node.children:
        if isinstance(c, str):
            continue
        cls = c.attrs.get("class", "")
        if c.tag == "h1":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(10)
            r = p.add_run(re.sub(r"\s+", " ", c.text()).strip())
            r.bold = True
            r.font.size = Pt(17)
            r.font.color.rgb = BLUE
        elif c.tag == "h2":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(re.sub(r"\s+", " ", c.text()).strip())
            r.bold = True
            r.font.size = Pt(12)
            r.font.color.rgb = BLUE
        elif c.tag == "h3":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(7)
            p.paragraph_format.space_after = Pt(3)
            r = p.add_run(re.sub(r"\s+", " ", c.text()).strip())
            r.bold = True
            r.font.size = Pt(11)
        elif c.tag == "p":
            p = doc.add_paragraph()
            add_runs(p, c)
            if "note" in cls:
                for r in p.runs:
                    r.font.size = Pt(9)
            if "formula" in cls:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:
                    r.italic = True
                    r.font.size = Pt(11.5)
        elif c.tag == "ul":
            emit_ul(doc, c, 0)
        elif c.tag == "table":
            emit_table(doc, c)
        elif c.tag == "div":
            walk(doc, c, list_style)
        elif c.tag in ("section", "root"):
            walk(doc, c, list_style)
        elif c.tag == "br":
            continue


def add_figures(doc, names, per_row=2, width_cm=7.4):
    if not names:
        return
    rows = [names[i:i + per_row] for i in range(0, len(names), per_row)]
    table = doc.add_table(rows=len(rows), cols=per_row)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r_i, row in enumerate(rows):
        for c_i in range(per_row):
            cell = table.rows[r_i].cells[c_i]
            cell.text = ""
            par = cell.paragraphs[0]
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if c_i < len(row):
                run = par.add_run()
                run.add_picture(os.path.join(FIG_DIR, row[c_i]), width=Cm(width_cm))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = cap.add_run("Figures reproduced from the original Hindi page")
    r.italic = True
    r.font.size = Pt(8)
    r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)


def build(out_path):
    doc = Document()
    style_doc(doc)
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
    sec.left_margin = sec.right_margin = Cm(1.7)
    sec.top_margin = Cm(1.8)
    sec.bottom_margin = Cm(1.6)
    add_header_footer(sec)

    # cover
    for _ in range(6):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("PHYSICS")
    r.bold = True
    r.font.size = Pt(44)
    r.font.color.rgb = BLUE
    for txt, size in (("SSC \u2014 Complete Study Notes", 13),
                      ("English Translation of the Hindi Edition", 11),
                      ("All 17 chapters \u00b7 formulas and tables preserved", 10)):
        q = doc.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rr = q.add_run(txt)
        rr.font.size = Pt(size)
        rr.font.color.rgb = RGBColor(0x33, 0x33, 0x33)

    manifest = {}
    man_path = os.path.join(FIG_DIR, "manifest.json")
    if os.path.exists(man_path):
        manifest = {int(k): v for k, v in json.load(open(man_path)).items()}

    for f in sorted(glob.glob(os.path.join(HERE, "parts", "p*.html"))):
        doc.add_page_break()
        root = parse(open(f, encoding="utf-8").read())
        walk(doc, root)
        page_no = int(os.path.basename(f)[1:3])
        add_figures(doc, manifest.get(page_no, [])[:4])

    doc.core_properties.title = "Physics - SSC Complete Notes (English)"
    doc.core_properties.author = "Translated from the Hindi original"
    doc.save(out_path)
    print("saved", out_path)


if __name__ == "__main__":
    build(os.path.join(HERE, "physics_english.docx"))

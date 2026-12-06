#!/usr/bin/env python3
"""Detect and crop the drawings/figures from each scanned page of the source PDF.

Text glyphs are small compact blobs; drawing strokes are long thin components.
Components are classified, clustered, then validated geometrically.
"""
import os
import numpy as np
import pymupdf
from scipy import ndimage
from PIL import Image

HERE = "/home/user/Karankumarweb/work/physics"
SRC = os.path.join(HERE, "source.pdf")
OUT = os.path.join(HERE, "figs")
DPI = 150
MARG = 34
HEAD_BAND = 150
FOOT_BAND = 120


def page_arrays(idx):
    doc = pymupdf.open(SRC)
    pix = doc[idx].get_pixmap(dpi=DPI, colorspace=pymupdf.csRGB)
    doc.close()
    rgb = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3).copy()
    return rgb, rgb.mean(axis=2)


def ink_mask(gray):
    H, W = gray.shape
    dark = gray < 145
    keep = np.zeros_like(dark)
    keep[MARG:H - MARG, MARG:W - MARG] = True
    keep[:HEAD_BAND, :] = False
    keep[H - FOOT_BAND:, :] = False
    return dark & keep


def stroke_boxes(dark):
    """components long enough to be drawing strokes"""
    H, W = dark.shape
    lbl, n = ndimage.label(dark, np.ones((3, 3)))
    out = []
    for i, sl in enumerate(ndimage.find_objects(lbl)):
        if sl is None:
            continue
        ys, xs = sl
        h, w = ys.stop - ys.start, xs.stop - xs.start
        if max(h, w) < 70:
            continue
        area = int((lbl[sl] == i + 1).sum())
        if area > 0.55 * h * w:
            continue
        if w >= 0.90 * W or h >= 0.90 * H:
            continue
        out.append((xs.start, ys.start, xs.stop, ys.stop))
    return out


def cluster(boxes, dark, gap=9):
    H, W = dark.shape
    m = np.zeros_like(dark)
    for x0, y0, x1, y1 in boxes:
        m[y0:y1, x0:x1] = True
    grown = ndimage.binary_dilation(m, np.ones((3, 3)), iterations=gap)
    lbl, n = ndimage.label(grown, np.ones((3, 3)))
    groups = []
    for sl in ndimage.find_objects(lbl):
        if sl is None:
            continue
        ys, xs = sl
        groups.append((xs.start, ys.start, xs.stop, ys.stop))
    return groups


def ink_profile(box, dark, comp=None):
    """split the ink inside box into text-like and stroke-like amounts"""
    x0, y0, x1, y1 = box
    sub = dark[y0:y1, x0:x1]
    lbl, n = ndimage.label(sub, np.ones((3, 3)))
    if n == 0:
        return 0.0, 0.0, 0.0, 0
    text_ink = stroke_ink = solid_ink = 0
    h, w = sub.shape
    for i, sl in enumerate(ndimage.find_objects(lbl)):
        if sl is None:
            continue
        ys, xs = sl
        ch, cw = ys.stop - ys.start, xs.stop - xs.start
        area = int((lbl[sl] == i + 1).sum())
        if max(ch, cw) <= 72:
            text_ink += area
        elif area > 0.55 * ch * cw:
            solid_ink += area
        else:
            stroke_ink += area
    # ink lying on the box border = frame, not drawing
    b = 7
    frame = int(sub[:b, :].sum() + sub[-b:, :].sum() + sub[:, :b].sum() + sub[:, -b:].sum())
    total = int(sub.sum())
    return text_ink, stroke_ink, solid_ink, (frame / total if total else 0)


def table_like(box, dark):
    """a real table has several long horizontal rules"""
    x0, y0, x1, y1 = box
    sub = dark[y0:y1, x0:x1]
    if sub.size == 0:
        return False
    rows = np.where(sub.mean(axis=1) > 0.62)[0]
    if len(rows) < 3:
        return False
    # evenly spread long rules = table grid
    groups = np.split(rows, np.where(np.diff(rows) > 3)[0] + 1)
    if len(groups) < 4:
        return False
    centres = [g.mean() for g in groups]
    gaps = np.diff(centres)
    return bool(len(gaps) and gaps.min() > 26)


def looks_like_text(box, dark):
    t, s_, so, frame = ink_profile(box, dark)
    tot = t + s_ + so
    if tot == 0:
        return True
    if t / tot > 0.45:
        return True
    if frame > 0.80:
        return True
    return False


def valid(box, dark):
    """final geometric + density validation"""
    H, W = dark.shape
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if w < 130 or h < 130:
        return False
    if max(w / h, h / w) > 4.2:
        return False
    if y1 < 0.21 * H:                      # header / chapter ribbon band
        return False
    if w > 0.93 * W and h < 0.30 * H:      # wide table slab
        return False
    if h > 0.62 * H:
        return False
    ink = int(dark[y0:y1, x0:x1].sum())
    if ink < 900:
        return False
    if ink / (w * h) > 0.30:               # solid block, not a drawing
        return False
    return True


def merge(boxes, pad=6):
    boxes = [list(b) for b in boxes]
    changed = True
    while changed:
        changed = False
        out = []
        for b in boxes:
            for c in out:
                if not (b[2] + pad < c[0] or b[0] - pad > c[2] or
                        b[3] + pad < c[1] or b[1] - pad > c[3]):
                    c[0] = min(c[0], b[0]); c[1] = min(c[1], b[1])
                    c[2] = max(c[2], b[2]); c[3] = max(c[3], b[3])
                    changed = True
                    break
            else:
                out.append(b[:])
        boxes = out
    return boxes


def detect(idx, rgb, gray):
    dark = ink_mask(gray)
    strokes = stroke_boxes(dark)
    if not strokes:
        return []
    groups = cluster(strokes, dark)
    H, W = dark.shape
    cand = []
    for (x0, y0, x1, y1) in groups:
        b = [max(0, x0 - 4), max(0, y0 - 4), min(W, x1 + 4), min(H, y1 + 4)]
        if valid(b, dark):
            cand.append(b)
    cand = merge(cand)
    cand = [b for b in cand if valid(b, dark)]
    cand = [b for b in cand if not looks_like_text(b, dark)]
    cand = [b for b in cand if not table_like(b, dark)]
    cand.sort(key=lambda t: (t[1], t[0]))
    return [tuple(int(v) for v in b) for b in cand]


def crop(rgb, box, path, max_width=760):
    x0, y0, x1, y1 = [int(v) for v in box]
    sub = rgb[y0:y1, x0:x1]
    im = Image.fromarray(sub, mode="RGB")
    if im.width > max_width:
        im = im.resize((max_width, int(im.height * max_width / im.width)), Image.LANCZOS)
    im.save(path, optimize=True)
    return im.size


def run(pages=None, clean=False):
    os.makedirs(OUT, exist_ok=True)
    doc = pymupdf.open(SRC)
    total = doc.page_count
    doc.close()
    pages = list(pages if pages is not None else range(total))
    if clean:
        for f in os.listdir(OUT):
            if f.endswith(".png"):
                os.remove(os.path.join(OUT, f))
    manifest = {}
    for i in pages:
        rgb, gray = page_arrays(i)
        figs = detect(i, rgb, gray)
        saved = []
        for k, box in enumerate(figs, 1):
            path = os.path.join(OUT, f"p{i+1:02d}_{k}.png")
            size = crop(rgb, box, path)
            saved.append((path, size, box))
        manifest[i + 1] = saved
        print(f"page {i+1:02d}: {len(saved)} {[s[1] for s in saved]}")
    return manifest


if __name__ == "__main__":
    import sys
    args = [int(a) - 1 for a in sys.argv[1:]]
    run(args or None, clean=not args)

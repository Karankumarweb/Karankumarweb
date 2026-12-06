# Physics (SSC) — Hindi → English translation

Source: `Physics_FINAL C_compressed.pdf` (50 scanned pages, Hindi, @ssc.motivation.wala).
Every page was read and re-typeset in English, page-for-page.

## Outputs
- `translations/Physics-SSC-Notes-English.pdf` — print-ready (50 pages)
- `translations/Physics-SSC-Notes-English.docx` — editable Word version

## Rebuild
```bash
cd work/physics
python3 build.py physics_english.pdf    # needs pymupdf
python3 make_docx.py                    # needs python-docx
```
Content lives in `parts/pNN.html` (one file per source page, NN = source page number),
so any wording fix is a one-file edit followed by a rebuild.

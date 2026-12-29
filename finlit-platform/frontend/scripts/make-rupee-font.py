#!/usr/bin/env python3
"""The rupee sign's own font file (S6, task #666): src/fonts/inter-rupee-wght-normal.woff2, 1.4 KB, cut from Inter Variable's latin-ext file.

Inter's subsets put the rupee sign (U+20B9) in the latin-ext file, so every page that shows an amount fetched all 85 KB of it for that one
character. This keeps the same glyph, the same weights (100 to 900) and the same layout tables, so it draws exactly as before.
styles/rupee.css and lib/interAlias.ts name it. Inter is under the SIL Open Font License 1.1 (copyright 2016 The Inter Project Authors).

  pip install fonttools brotli && python3 scripts/make-rupee-font.py      (from frontend/, after npm ci; again when the Inter package changes)
"""
import subprocess
import sys

SRC = "node_modules/@fontsource-variable/inter/files/inter-latin-ext-wght-normal.woff2"
OUT = "src/fonts/inter-rupee-wght-normal.woff2"
subprocess.check_call([sys.executable, "-m", "fontTools.subset", SRC, "--unicodes=U+20B9", "--layout-features=*", "--flavor=woff2",
                       "--notdef-outline", "--name-IDs=*", f"--output-file={OUT}"])

#!/usr/bin/env python3
"""The letters and the logo of the share pictures the website draws itself (task #919): backend/finlit/assets/share/glyphs.bin.gz.

The website draws a page's share picture in plain Python (backend/finlit/share_pictures.py): it has no picture library loaded (Pillow is only there for
the PDFs, its open advisory is ignored on the promise that no FinLit code imports it, and it would cost the 500 MB website memory). So the letters are
drawn here, once, on a developer's machine: every character in each size as 16 steps of cover, with its width and kerning, from the site's own Inter.
The logo is the lockup for dark backgrounds, scaled with its own proportions and set on the picture's plain green.

  pip install pillow fonttools brotli && python3 scripts/make-share-glyphs.py      (from frontend/, after npm ci; again when the logo or Inter changes)
"""
import gzip
import io
import json
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageDraw, ImageFont, features

HERE = Path(__file__).resolve().parent.parent
FILES = HERE / "node_modules/@fontsource-variable/inter/files"
OUT = HERE.parent / "backend/finlit/assets/share/glyphs.bin.gz"
LOCKUP = HERE / "public/brand/finlit-lockup-dark@1x.png"
GREEN = (14, 51, 36)                                   # the blog's share pictures and the general one: --forest #0e3324
LOGO_H, LOGO_COLOURS = 84, 96
# name: (size, weight, optical size); the titles from the largest that fits
FACES = {"t1": (72, 640, 32), "t2": (60, 640, 32), "t3": (50, 640, 32), "t4": (42, 640, 32), "value": (46, 620, 32), "body": (33, 430, 28), "label": (25, 500, 20), "small": (24, 500, 20)}
CHARS = "".join(chr(c) for c in range(32, 127)) + "".join(chr(c) for c in range(0xA0, 0x100) if c != 0xAD) + "–—‘’“”•…−₹"


def instance(file: str, weight: int, opsz: int) -> TTFont:
    f = TTFont(FILES / file)
    axes = {a.axisTag for a in f["fvar"].axes}
    f = instancer.instantiateVariableFont(f, {k: v for k, v in (("wght", weight), ("opsz", opsz)) if k in axes})
    f.flavor = None
    return f


def as_font(f: TTFont, size: int) -> ImageFont.FreeTypeFont:
    b = io.BytesIO()
    f.save(b)
    b.seek(0)
    return ImageFont.truetype(b, size, layout_engine=ImageFont.Layout.RAQM)


def main() -> None:
    assert features.check("raqm"), "kerning needs Pillow with raqm"
    blob, faces = bytearray(), {}
    for name, (size, weight, opsz) in FACES.items():
        latin, ext = instance("inter-latin-opsz-normal.woff2", weight, opsz), instance("inter-latin-ext-opsz-normal.woff2", weight, opsz)
        have, more = set(latin.getBestCmap()), set(ext.getBestCmap())
        fl, fx = as_font(latin, size), as_font(ext, size)
        glyphs, kern = {}, {}
        for ch in CHARS:
            font = fl if ord(ch) in have else fx if ord(ch) in more else None
            if font is None:
                print(name, "no glyph for", repr(ch))
                continue
            x0, y0, x1, y1 = font.getbbox(ch, anchor="ls")
            w, h = max(0, x1 - x0), max(0, y1 - y0)
            adv = round(font.getlength(ch) * 64)
            at = len(blob)
            if w and h:
                im = Image.new("L", (w, h), 0)
                ImageDraw.Draw(im).text((-x0, -y0), ch, font=font, fill=255, anchor="ls")
                blob += bytes(round(v / 17) for v in im.tobytes())
            glyphs[ch] = [adv, x0, y0, w, h, at]
        plain = [c for c in CHARS if 33 <= ord(c) < 127]
        for a in plain:
            for b in plain:
                k = round((fl.getlength(a + b) - fl.getlength(a) - fl.getlength(b)) * 64)
                if abs(k) >= 16:                       # a quarter of a pixel or more
                    kern[a + b] = k
        faces[name] = {"size": size, "glyphs": glyphs, "kern": kern}
    art = Image.open(LOCKUP).convert("RGBA")
    art = art.resize((round(art.width * LOGO_H / art.height), LOGO_H), Image.LANCZOS)
    on = Image.new("RGBA", art.size, GREEN + (255,))
    on.alpha_composite(art)
    q = on.convert("RGB").quantize(LOGO_COLOURS, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    logo = {"w": q.width, "h": q.height, "at": len(blob), "colours": q.getpalette()[:LOGO_COLOURS * 3]}
    blob += q.tobytes()
    head = json.dumps({"green": GREEN, "faces": faces, "logo": logo}, ensure_ascii=True, separators=(",", ":")).encode()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(gzip.compress(len(head).to_bytes(4, "big") + head + bytes(blob), 9, mtime=0))
    print(f"{OUT.name}: {OUT.stat().st_size / 1024:.0f} KB, {len(blob) / 1024:.0f} KB unpacked, head {len(head) / 1024:.0f} KB")


if __name__ == "__main__":
    main()

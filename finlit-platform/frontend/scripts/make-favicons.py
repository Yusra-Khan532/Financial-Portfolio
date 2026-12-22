"""Tab icons and app icons from the FinLit mark. Task #900 (21 Dec 2026): the mark of the team's new logo PNGs (components/markPaths.ts, made by
scripts/make-logo-900.py), replacing the 6 Dec 2026 pack's mark (task #553), which replaced the 28 Nov 2026 logo with the walking figure.
  public/brand/favicon.svg   the SVG tab icon: the mark in the light PNG's colours, no background, in the pack's square frame (-4 -37 441 441)
  public/brand/favicon-32.png, apple-touch-icon-180.png, icon-512.png
                             the pack's three icons drawn again with the new mark at the same place and size as the pack's mark in them
                             (measured on the pack's files: PLACE below), on the same background (clear; the pack's cream square)
  favicon-theme.svg          the tab icon: public/brand/favicon.svg
  favicon-32.png             public/brand/favicon-32.png
  favicon-16/48/96.png       the same mark drawn from public/brand/favicon.svg at those sizes, on a clear background
  favicon.ico (16/32/48)     for browsers without SVG icons
  apple-touch-icon.png       public/brand/apple-touch-icon-180.png
  icon-512.png               public/brand/icon-512.png (the mark on the cream square)
  icon-192.png               icon-512.png scaled down
  icon-maskable-512.png      the same mark, smaller, so all of it sits inside the maskable safe zone (the middle circle, 80% of the width)
Nothing is cropped, stretched or recoloured. The faces are polygons and the arrow a path of lines and curves (curves are cut into short lines), drawn
with Pillow at 8x and scaled down, so no SVG renderer is needed. The share image and the AI-summary PDF logo are made by scripts/make-share-images.py.
Run from finlit-platform/frontend: python3 scripts/make-favicons.py"""
import math, re, shutil
import numpy as np
from PIL import Image, ImageDraw

BRAND = "public/brand"
CREAM = (247, 243, 234)                       # the pack's icon background (icon-512.png and apple-touch-icon-180.png, task #553)
# where the pack's mark sat in its three icons: px per unit and the px of unit (0, 0), from the mark's ink box (units 2..431 x 9..364) in each file
PLACE = {"icon-512.png": (512, 0.8953, 62.2, 91.9, CREAM), "apple-touch-icon-180.png": (180, 0.3165, 21.4, 32.2, CREAM),
         "favicon-32.png": (32, 0.0750, -0.15, 2.32, None)}


def mark_svg():
    """public/brand/finlit-mark-light.svg's shapes in the pack's favicon frame."""
    body = re.search(r"<svg[^>]*>(.*)</svg>", open(f"{BRAND}/finlit-mark-light.svg").read(), re.S).group(1)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-4 -37 441 441" width="64" height="64">{body}</svg>\n'


def flatten(d, steps=24):
    """An SVG path of absolute M, L, C and Z commands as a list of polygons (each curve cut into `steps` straight pieces)."""
    out, cur, pos = [], [], (0.0, 0.0)
    for cmd, args in re.findall(r"([MLCZ])([^MLCZ]*)", d):
        v = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", args)]
        if cmd == "M":
            if cur: out.append(cur)
            pos = (v[0], v[1]); cur = [pos]
        elif cmd == "L":
            for i in range(0, len(v), 2):
                pos = (v[i], v[i + 1]); cur.append(pos)
        elif cmd == "C":
            for i in range(0, len(v), 6):
                (x0, y0), (x1, y1), (x2, y2), (x3, y3) = pos, (v[i], v[i + 1]), (v[i + 2], v[i + 3]), (v[i + 4], v[i + 5])
                for k in range(1, steps + 1):
                    t = k / steps; u = 1 - t
                    cur.append((u**3 * x0 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t**3 * x3, u**3 * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t**3 * y3))
                pos = cur[-1]
        elif cmd == "Z" and cur:
            out.append(cur); cur = []
    if cur: out.append(cur)
    return out


def shapes(svg):
    """[(fill, [polygon, ...]), ...] in drawing order: the mark's three <polygon>s and its <path> (the arrow; its holes, if any, are drawn by even-odd
    filling through a mask)."""
    out = []
    for m in re.finditer(r'<(polygon|path) fill="(#[0-9A-Fa-f]{6})" (points|d)="([^"]+)"', svg):
        if m.group(1) == "polygon":
            nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", m.group(4))]
            out.append((m.group(2), [list(zip(nums[0::2], nums[1::2]))]))
        else:
            out.append((m.group(2), flatten(m.group(4))))
    assert len(out) == 4, "three faces and the gold arrow"
    return out


def draw(n, s, tx, ty, bg, svg):
    """The mark drawn n x n: unit (x, y) at px (tx + x s, ty + y s), at 8x then scaled down, on bg (None: clear)."""
    big = n * 8
    im = Image.new("RGBA", (big, big), (*bg, 255) if bg else (0, 0, 0, 0))
    for fill, polys in shapes(svg):
        mask = Image.new("L", (big, big), 0); md = ImageDraw.Draw(mask)
        for poly in polys:                                     # even-odd: each outline flips what is inside, so holes stay open
            one = Image.new("L", (big, big), 0); ImageDraw.Draw(one).polygon([((tx + x * s) * 8, (ty + y * s) * 8) for x, y in poly], fill=255)
            mask = Image.fromarray(np.bitwise_xor(np.asarray(mask), np.asarray(one)))
        im.paste(Image.new("RGBA", (big, big), fill), (0, 0), mask)
    return im.resize((n, n), Image.LANCZOS)


SVG = mark_svg()
open(f"{BRAND}/favicon.svg", "w").write(SVG)
for name, (n, s, tx, ty, bg) in PLACE.items():
    im = draw(n, s, tx, ty, bg, SVG)
    (im.convert("RGB") if bg else im).save(f"{BRAND}/{name}", optimize=True)


def mark(n, svg=SVG):
    """The favicon.svg drawn n x n on a clear background (its viewBox, as the browser shows it)."""
    vx, vy, vw, vh = (float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split())
    s = n / max(vw, vh)
    return draw(n, s, -vx * s, -vy * s, None, svg)


shutil.copyfile(f"{BRAND}/favicon.svg", "public/favicon-theme.svg")
shutil.copyfile(f"{BRAND}/favicon-32.png", "public/favicon-32.png")
for n in (16, 48, 96):
    mark(n).save(f"public/favicon-{n}.png", optimize=True)
ico = [Image.open("public/favicon-16.png"), Image.open("public/favicon-32.png"), Image.open("public/favicon-48.png")]
ico[2].save("public/favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)], append_images=ico[:2])

shutil.copyfile(f"{BRAND}/apple-touch-icon-180.png", "public/apple-touch-icon.png")
shutil.copyfile(f"{BRAND}/icon-512.png", "public/icon-512.png")
icon = Image.open(f"{BRAND}/icon-512.png").convert("RGB")
icon.resize((192, 192), Image.LANCZOS).save("public/icon-192.png", optimize=True)

# maskable: a launcher may cut the icon to any shape that keeps the middle circle (radius 40% of the width); the farthest painted pixel of the mark
# from the centre is measured and the whole icon scaled so it sits at 92% of that radius
far = max(math.hypot(x - 255.5, y - 255.5) for y in range(512) for x in range(512) if sum(abs(a - b) for a, b in zip(icon.getpixel((x, y)), CREAM)) > 24)
k = min(1.0, 0.92 * 0.4 * 512 / far)
w = round(512 * k)
mask = Image.new("RGB", (512, 512), CREAM)
mask.paste(icon.resize((w, w), Image.LANCZOS), ((512 - w) // 2, (512 - w) // 2))
mask.save("public/icon-maskable-512.png", optimize=True)
print(f"maskable: mark reached {far:.0f}px from the centre, scaled by {k:.3f}")

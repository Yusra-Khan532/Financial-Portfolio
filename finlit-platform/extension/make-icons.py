"""The extension's pictures from the FinLit logo in frontend/public/brand/ (since 21 Dec 2026 the logo of task #900, which replaced the 6 Dec pack's
lockup because its last letters were cut; task #677 moved the extension off the 28 Nov 2026 logo). Never stretched, recoloured or put on a box:
the mark and the lockup are used as given, only scaled (the same width and height factor) and centred on a clear background.

  icons/icon16.png, icon48.png       the toolbar icon: public/brand/favicon.svg (the mark, light colours, no background) drawn at that size, exactly as the
                                     site's own favicon-16/48.png (frontend/scripts/make-favicons.py)
  icons/icon32.png                   public/brand/favicon-32.png as given (byte for byte)
  icons/icon128.png                  the store and extensions-page icon: the mark (finlit-mark-light.svg) 96 px wide, centred on a clear 128 x 128 square,
                                     the 16 px margin the Chrome Web Store asks for (https://developer.chrome.com/docs/webstore/images#icons)
  icons/finlit-lockup-light.svg      the toolbar menu's heading on light (the site's lockup, byte for byte)
  icons/finlit-lockup-dark.svg       the same for dark mode (byte for byte)
  content.js, between LOGO-DATA:BEGIN and LOGO-DATA:END: the lockups (the card's heading) and the light mark (the small button by a selection, which is
                                     always white) as data, so the page script never opens an extension file to a page (the manifest has no
                                     web_accessible_resources: backend/tests/test_extension_package.py), with each picture's width-to-height ratio so it is
                                     never stretched.

The faces are polygons and the arrow a path of lines and curves (curves are cut into short lines), drawn with Pillow at 8x and scaled down, so no SVG
renderer is needed.
Run from finlit-platform: python3 extension/make-icons.py"""
import base64
import re
import shutil

from PIL import Image, ImageChops, ImageDraw

BRAND = "frontend/public/brand"
ICONS = "extension/icons"


def flatten(d, steps=24):
    """An SVG path of absolute M, L, C and Z commands as a list of polygons (each curve cut into `steps` straight pieces), as make-favicons.py does."""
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
    """[(fill, [polygon, ...]), ...] in drawing order: the mark's three faces (polygons) and its gold arrow (a path of lines and curves)."""
    out = []
    for m in re.finditer(r'<(polygon|path) fill="(#[0-9A-Fa-f]{6})" (points|d)="([^"]+)"', svg):
        if m.group(1) == "polygon":
            nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", m.group(4))]
            out.append((m.group(2), [list(zip(nums[0::2], nums[1::2]))]))
        else:
            assert re.fullmatch(r"[MLCZ\d.,\s-]+", m.group(4)), "the arrow's path uses only absolute M, L, C and Z"
            out.append((m.group(2), flatten(m.group(4))))
    assert len(out) == 4, "three faces and the gold arrow"
    return out


def viewbox(svg):
    return tuple(float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split())


def draw(svg, n, art):
    """The svg's shapes on a clear n x n square, scaled evenly so the viewBox's longer side is `art` px, centred."""
    vx, vy, vw, vh = viewbox(svg)
    k = 8; s = art * k / max(vw, vh)
    ox, oy = (n * k - vw * s) / 2, (n * k - vh * s) / 2
    im = Image.new("RGBA", (n * k, n * k), (0, 0, 0, 0))
    for fill, polys in shapes(svg):
        mask = Image.new("L", im.size, 0)
        for pts in polys:                                      # even-odd: each outline flips what is inside, so a hole stays open
            one = Image.new("L", im.size, 0)
            ImageDraw.Draw(one).polygon([(ox + (x - vx) * s, oy + (y - vy) * s) for x, y in pts], fill=255)
            mask = ImageChops.difference(mask, one)
        im.paste(Image.new("RGBA", im.size, fill), (0, 0), mask)
    return im.resize((n, n), Image.LANCZOS)


def data_uri(path):
    return "data:image/svg+xml;base64," + base64.b64encode(open(path, "rb").read()).decode()


def ratio(path):
    _, _, w, h = viewbox(open(path).read())
    return round(w / h, 4)


favicon = open(f"{BRAND}/favicon.svg").read()
mark = open(f"{BRAND}/finlit-mark-light.svg").read()
for n in (16, 48):
    draw(favicon, n, n).save(f"{ICONS}/icon{n}.png", optimize=True)          # favicon.svg's square viewBox already holds the pack's margin
shutil.copyfile(f"{BRAND}/favicon-32.png", f"{ICONS}/icon32.png")
draw(mark, 128, 96).save(f"{ICONS}/icon128.png", optimize=True)
for v in ("light", "dark"):
    shutil.copyfile(f"{BRAND}/finlit-lockup-{v}.svg", f"{ICONS}/finlit-lockup-{v}.svg")

lockup, mk = f"{BRAND}/finlit-lockup-light.svg", f"{BRAND}/finlit-mark-light.svg"
block = ("  // LOGO-DATA:BEGIN (written by extension/make-icons.py; do not edit by hand)\n"
         f'  const LOGO = {{ light: "{data_uri(lockup)}", dark: "{data_uri(f"{BRAND}/finlit-lockup-dark.svg")}", mark: "{data_uri(mk)}" }};\n'
         f"  const RATIO = {{ lockup: {ratio(lockup)}, mark: {ratio(mk)} }};\n"
         "  // LOGO-DATA:END\n")
js = open("extension/content.js").read()
js, count = re.subn(r"  // LOGO-DATA:BEGIN.*?// LOGO-DATA:END\n", lambda _m: block, js, flags=re.S)
assert count == 1, "the LOGO-DATA block was not found in content.js"
open("extension/content.js", "w").write(js)
print("extension icons made from frontend/public/brand; logo data written into content.js")

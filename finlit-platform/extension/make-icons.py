"""The extension's pictures from the FinLit logo of the team's developer pack of 6 Dec 2026 (task #553, served byte for byte from frontend/public/brand/;
it replaced the 28 Nov 2026 logo with the walking figure; task #677 moved the extension to it on 18 Dec 2026). Never stretched, recoloured or put on a box:
the mark and the lockup are used as given, only scaled (the same width and height factor) and centred on a clear background.

  icons/icon16.png, icon48.png       the toolbar icon: public/brand/favicon.svg (the mark, light colours, no background) drawn at that size, exactly as the
                                     site's own favicon-16/48.png (frontend/scripts/make-favicons.py)
  icons/icon32.png                   public/brand/favicon-32.png as given (byte for byte)
  icons/icon128.png                  the store and extensions-page icon: the mark (finlit-mark-light.svg) 96 px wide, centred on a clear 128 x 128 square,
                                     the 16 px margin the Chrome Web Store asks for (https://developer.chrome.com/docs/webstore/images#icons)
  icons/finlit-lockup-light.svg      the toolbar menu's heading on light (the pack's lockup, byte for byte)
  icons/finlit-lockup-dark.svg       the same for dark mode (byte for byte)
  content.js, between LOGO-DATA:BEGIN and LOGO-DATA:END: the lockups (the card's heading) and the light mark (the small button by a selection, which is
                                     always white) as data, so the page script never opens an extension file to a page (the manifest has no
                                     web_accessible_resources: backend/tests/test_extension_package.py), with each picture's width-to-height ratio so it is
                                     never stretched.

The mark's shapes are straight-edged polygons, so they are drawn here with Pillow (8x, then scaled down) and no SVG renderer is needed.
Run from finlit-platform: python3 extension/make-icons.py"""
import base64
import re
import shutil

from PIL import Image, ImageDraw

BRAND = "frontend/public/brand"
ICONS = "extension/icons"


def shapes(svg):
    """[(fill, [(x, y), ...]), ...] in drawing order: the mark's three faces and its gold arrow (straight lines only)."""
    out = []
    for m in re.finditer(r'<(polygon|path) fill="(#[0-9A-Fa-f]{6})" (points|d)="([^"]+)"', svg):
        if m.group(1) == "path":
            assert re.fullmatch(r"[MLZ\d.,\s-]+", m.group(4)), "the mark's path is straight lines only"
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", m.group(4))]
        out.append((m.group(2), list(zip(nums[0::2], nums[1::2]))))
    assert len(out) == 4, "three faces and the gold arrow"
    return out


def viewbox(svg):
    return tuple(float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split())


def draw(svg, n, art):
    """The svg's shapes on a clear n x n square, scaled evenly so the viewBox's longer side is `art` px, centred."""
    vx, vy, vw, vh = viewbox(svg)
    k = 8; s = art * k / max(vw, vh)
    ox, oy = (n * k - vw * s) / 2, (n * k - vh * s) / 2
    im = Image.new("RGBA", (n * k, n * k), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for fill, pts in shapes(svg):
        d.polygon([(ox + (x - vx) * s, oy + (y - vy) * s) for x, y in pts], fill=fill)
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
print("extension icons made from the 6 Dec 2026 pack; logo data written into content.js")

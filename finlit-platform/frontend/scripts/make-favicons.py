"""Tab icons and app icons from the FinLit mark (task #553: the team's developer pack of 6 Dec 2026, 01-logo/, copied byte for byte to
public/brand/; it replaces the 28 Nov 2026 logo with the walking figure).
  favicon-theme.svg          the tab icon: public/brand/favicon.svg as given (the mark, no background)
  favicon-32.png             public/brand/favicon-32.png as given
  favicon-16/48/96.png       the same mark drawn from public/brand/favicon.svg at those sizes, on a clear background
  favicon.ico (16/32/48)     for browsers without SVG icons
  apple-touch-icon.png       public/brand/apple-touch-icon-180.png as given
  icon-512.png               public/brand/icon-512.png as given (the mark on the pack's cream square)
  icon-192.png               icon-512.png scaled down
  icon-maskable-512.png      the same mark, smaller, so all of it sits inside the maskable safe zone (the middle circle, 80% of the width)
Nothing is cropped, stretched or recoloured. The mark's shapes are straight-edged polygons, so they are drawn here with Pillow (8x, then scaled down)
and no SVG renderer is needed. The share image and the AI-summary PDF logo are made by scripts/make-share-images.py.
Run from finlit-platform/frontend: python3 scripts/make-favicons.py"""
import math, re, shutil
from PIL import Image, ImageDraw

BRAND = "public/brand"
SVG = open(f"{BRAND}/favicon.svg").read()
CREAM = Image.open(f"{BRAND}/icon-512.png").convert("RGB").getpixel((0, 0))   # the pack's icon background


def shapes(svg):
    """[(fill, [(x, y), ...]), ...] in drawing order: the mark's <polygon>s and its one <path> (M/L/Z only)."""
    out = []
    for m in re.finditer(r'<(polygon|path) fill="(#[0-9A-Fa-f]{6})" (points|d)="([^"]+)"', svg):
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", m.group(4))]
        if m.group(1) == "path":
            assert re.fullmatch(r"[MLZ\d.,\s-]+", m.group(4)), "the mark's path is straight lines only"
        out.append((m.group(2), list(zip(nums[0::2], nums[1::2]))))
    assert len(out) == 4, "three faces and the gold arrow"
    return out


def mark(n, svg=SVG):
    """The favicon.svg drawn n x n on a clear background (its viewBox, as the browser shows it)."""
    vx, vy, vw, vh = (float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split())
    big = n * 8; s = big / max(vw, vh)
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for fill, pts in shapes(svg):
        d.polygon([((x - vx) * s, (y - vy) * s) for x, y in pts], fill=fill)
    return im.resize((n, n), Image.LANCZOS)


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

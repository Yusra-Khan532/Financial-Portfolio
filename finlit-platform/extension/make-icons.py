"""The extension's pictures from the FinLit Ventures logo with no background (owner, 28 Nov 2026: never on a green or black box, never without VENTURES,
never stretched), made the same way as the site's tab icons (frontend/scripts/make-favicons.py): the logo is only scaled and centred.
  icons/icon16/32/48/128.png   the toolbar and store icon: the light version (black Fin and VENTURES) on a clear background, like favicon-16..96.png
  icons/logo-light.png         the card's and the toolbar menu's heading, light pages (72 px tall, shown at 24)
  icons/logo-dark.png          the same in white, for dark mode
Run from finlit-platform: python3 extension/make-icons.py"""
from PIL import Image

LIGHT = Image.open("scripts/assets/finlit-ventures-logo-light.png").convert("RGBA")
DARK = Image.open("scripts/assets/finlit-ventures-logo-dark.png").convert("RGBA")


def square(logo, n, share=0.96):   # as make-favicons.py: drawn at 4x, then scaled down, so small sizes stay as clean as they can
    c = Image.new("RGBA", (n * 4, n * 4), (0, 0, 0, 0))
    w = round(n * 4 * share); h = round(w * logo.height / logo.width)
    c.alpha_composite(logo.resize((w, h), Image.LANCZOS), ((n * 4 - w) // 2, (n * 4 - h) // 2))
    return c.resize((n, n), Image.LANCZOS)


for n in (16, 32, 48, 128):
    square(LIGHT, n).save(f"extension/icons/icon{n}.png", optimize=True)
for name, logo in (("light", LIGHT), ("dark", DARK)):
    h = 72; w = round(h * logo.width / logo.height)
    logo.resize((w, h), Image.LANCZOS).save(f"extension/icons/logo-{name}.png", optimize=True)
print("extension icons made")

"""The share image and the AI-summary PDF's header logo, from the FinLit Ventures logo of 28 Nov 2026 (scripts/make-logo-versions.py).
Task #553 moved the tab and app icons to scripts/make-favicons.py (the new mark of 6 Dec 2026); these two were not in the pack's list (header,
footer, loading screen, favicon and app icons, e-mails), so they are unchanged and made here exactly as before.
  og-finlit-1200x630.png     the share image: the light version on white with the tagline
  brand/finlit-ventures-pdf-logo.jpg   the AI-summary PDF's header logo on white
Run from finlit-platform/frontend: python3 scripts/make-share-images.py <old og png>"""
import sys
from PIL import Image

LIGHT = Image.open("../scripts/assets/finlit-ventures-logo-light.png").convert("RGBA")
WHITE = (255, 255, 255, 255)

# the share image: the light version on white, and the tagline taken from the earlier share image (light text there, dark ink here)
og = Image.new("RGBA", (1200, 630), WHITE)
h = 430; w = round(h * LIGHT.width / LIGHT.height)
og.alpha_composite(LIGHT.resize((w, h), Image.LANCZOS), ((1200 - w) // 2, 50))
if len(sys.argv) > 1:
    old = Image.open(sys.argv[1]).convert("L").crop((296, 530, 904, 572))
    alpha = old.point(lambda v: 0 if v < 40 else min(255, (v - 40) * 255 // 180))
    og.paste(Image.new("RGBA", old.size, (28, 26, 21, 255)), (296, 525), alpha)
og.convert("RGB").save("public/og-finlit-1200x630.png", optimize=True)

pdf = Image.new("RGBA", (LIGHT.width, LIGHT.height), WHITE); pdf.alpha_composite(LIGHT)
pdf.convert("RGB").resize((round(200 * LIGHT.width / LIGHT.height), 200), Image.LANCZOS).save("public/brand/finlit-ventures-pdf-logo.jpg", quality=90)

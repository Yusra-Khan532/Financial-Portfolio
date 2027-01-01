"""The share image, the social banners and the AI-summary PDF's header logo.

Search pipeline stage S1 (workspace task #661, 13 Dec 2026) moved the share image and the banners to the 6 Dec 2026 logo pack (task #553): they are
made from the pack's own lockup, public/brand/finlit-lockup-dark@1x.png (1212 x 367), placed as given: scaled with its own proportions only, never
stretched, recoloured or put on a box, on a plain deep green like the blog's share pictures (content/blog/build.py og_image).
  brand/finlit-share-1200x630.png               the share picture (og:image, twitter:image) of every page that has no picture of its own. A new name,
                                                so WhatsApp, LinkedIn and X fetch it afresh instead of showing the copy they cached of the 28 Nov one.
  brand/social/linkedin-cover-1128x191.png      the LinkedIn company page cover
  brand/social/x-header-1500x500.png            the X header
  brand/social/youtube-banner-2560x1440.png     the YouTube banner: the logo inside the 1546 x 423 middle that every screen shows
  brand/social/facebook-cover-1640x624.png      the Facebook cover: the logo inside the middle 1110 pixels that phones show
The banner addresses are the ones browser prompt P5 uses (docs/search-growth/BROWSER-PROMPTS-2026-12.md).

Task #900 (21 Dec 2026): the team's new logo PNGs. finlit-lockup-dark@1x.png is now made from them (scripts/make-logo-900.py: the PNG itself,
cropped to the lockup's frame, background made clear), so every picture here carries the new logo:
  brand/finlit-share-900-1200x630.png           the share picture under a new name again (seo.py OG_IMAGE, index.html), so share previews fetch
                                                it afresh; brand/finlit-share-1200x630.png, no longer named anywhere, is written with it (the same
                                                picture), so a page head cached before #900 shows the new logo too
  brand/finlit-lockup-pdf.jpg                   the AI-summary PDF's header logo (lib/summaryPdf.ts): finlit-lockup-light@1x.png on white, 200 px
                                                high; a new name (the 28 Nov brand/finlit-ventures-pdf-logo.jpg is no longer named anywhere)
The 28 Nov share image (og-finlit-1200x630.png) is no longer made or named anywhere; the file stays in public/ for now, so a page head cached before
S1 never points at a missing picture.

Run from finlit-platform/frontend:
    python3 scripts/make-share-images.py              the share image, the four banners and the PDF header logo
The text uses Inter from /usr/share/fonts/opentype/inter (Debian/Ubuntu: apt-get install fonts-inter), as the blog's share pictures do."""
import os
import sys
from PIL import Image, ImageDraw, ImageFont

LOCKUP = "public/brand/finlit-lockup-dark@1x.png"   # the lockup for dark backgrounds (task #900's dark PNG): cream "FinLit", mint "Ventures"
FOREST, FOREST_DEEP = (14, 51, 36), (7, 26, 18)     # the blog's share pictures: --forest #0e3324 down to #071a12
FONTS = "/usr/share/fonts/opentype/inter/"


def lockup(height: int) -> Image.Image:
    """The pack's lockup at the given height, its width from its own proportions (never stretched)."""
    art = Image.open(LOCKUP).convert("RGBA")
    return art.resize((round(art.width * height / art.height), height), Image.LANCZOS)


def share_image() -> None:
    W, H = 1200, 630
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):                                 # the blog's gradient, top to bottom
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(FOREST, FOREST_DEEP)) + (255,))
    art = lockup(212)
    im.alpha_composite(art, ((W - art.width) // 2, 112))
    tag = "Research for Indian stocks and mutual funds"          # the site's own line (the footer, components/Layout.tsx)
    ft = ImageFont.truetype(FONTS + "InterDisplay-SemiBold.otf", 44)
    d.text(((W - d.textlength(tag, font=ft)) / 2, 382), tag, font=ft, fill="#fbfaf6")
    fu = ImageFont.truetype(FONTS + "Inter-Medium.otf", 24)
    d.line([(72, H - 84), (W - 72, H - 84)], fill="#1f4a37", width=2)
    d.text((72, H - 66), "finlitventures.com", font=fu, fill="#b9d9c6")
    note = "Information only, not advice"
    d.text((W - 72 - d.textlength(note, font=fu), H - 66), note, font=fu, fill="#d4b26a")
    for name in ("finlit-share-961-1200x630.png", "finlit-share-900-1200x630.png", "finlit-share-1200x630.png"):
        im.convert("RGB").save(f"public/brand/{name}", optimize=True)


# name, size, the lockup's height; the lockup sits in the middle, which every platform shows (their own profile picture covers a lower corner).
BANNERS = [
    ("linkedin-cover-1128x191.png", (1128, 191), 104),
    ("x-header-1500x500.png", (1500, 500), 196),
    ("youtube-banner-2560x1440.png", (2560, 1440), 320),    # 1057 x 320, inside the 1546 x 423 safe area
    ("facebook-cover-1640x624.png", (1640, 624), 224),      # 740 x 224, inside the middle 1110 pixels phones show
]


def banners() -> None:
    os.makedirs("public/brand/social", exist_ok=True)
    for name, (w, h), lh in BANNERS:
        im = Image.new("RGBA", (w, h), FOREST + (255,))   # a plain background
        art = lockup(lh)
        im.alpha_composite(art, ((w - art.width) // 2, (h - art.height) // 2))
        im.convert("RGB").save(f"public/brand/social/{name}", optimize=True)


def pdf_logo() -> None:
    """The light lockup (task #900's light PNG, as finlit-lockup-light@1x.png) on white, 200 px high: the PDF draws it 36 pt high."""
    light = Image.open("public/brand/finlit-lockup-light@1x.png").convert("RGBA")
    pdf = Image.new("RGBA", (light.width, light.height), (255, 255, 255, 255))
    pdf.alpha_composite(light)
    pdf.convert("RGB").resize((round(200 * light.width / light.height), 200), Image.LANCZOS).save("public/brand/finlit-lockup-pdf.jpg", quality=90)


if __name__ == "__main__":
    share_image()
    banners()
    pdf_logo()

"""Task #900 (21 Dec 2026): the FinLit Ventures logo from the team's new PNGs, made into the site's vector logo files.

The source of truth is the two PNGs attached to task #900, kept byte for byte in docs/design/logo-900/:
  source-light.png   "FinLit Ventures logo - Light mode - with background.png"  4000 x 1354, on white
  source-dark.png    "FinLit Ventures logo - Dark mode - with background.png"   4000 x 1354, on deep green
Nothing is redrawn: every shape is taken from the PNG's own pixels at its full 4000 px size.
  - The prism's three faces are flat triangles, so their six edges are fitted to the PNG's edge pixels and the corners are where the edges meet.
  - The gold arrow and the two words are traced from the PNG (potrace) at full size, then scaled down with the same factor in both directions.
  - Colours are the PNG's own flat colours (each the most common pixel of its part).
  - The frame (viewBox) is measured from the drawn shapes plus a small margin, so no part of the logo can poke out of it. The 6 Dec 2026 pack's
    lockup had a frame 1212 wide while the "s" of "Ventures" reached 1220.2 and the dots of the two "i"s reached -7.2: the browser cut the end of
    the "s" and the top of the dots everywhere the lockup was shown (the cause of the cut "s" the founder reported).
One unit is the PNG's pixels divided by SCALE, chosen so the new prism sits where the 6 Dec mark sat (the animations keep their coordinates).

Writes (run from finlit-platform/frontend: pip install potracer; python3 scripts/make-logo-900.py):
  public/brand/finlit-lockup-light.svg, finlit-lockup-dark.svg   the header, phone menu and footer logo
  public/brand/finlit-mark-light.svg, finlit-mark-dark.svg       the mark alone
  public/brand/finlit-lockup-light@1x.png, -dark@1x.png          the e-mail / search-data logo: the PNG itself, cropped to the same frame,
                                                                 background made clear, scaled to 367 px high
  src/components/markPaths.ts, src/landing/lockupPaths.ts        the same shapes for the loading animation, the splash and the opening animation
  src/components/brandLogo.ts                                    the files' addresses and the lockup's width : height
  index.html                                                     the first-load splash (the mark's shapes)
  docs/design/logo-900/trace.json                                the numbers of the trace; trace-check.json (scripts/check-logo-900.*) how closely the files match the PNGs
"""
import json, re
import numpy as np
import potrace
from PIL import Image

SRC = "../docs/design/logo-900"
BRAND = "public/brand"
VERSION = "900"            # the files keep their names; their addresses carry ?v=900 so browsers and Cloudflare fetch the new files at once
# The header and footer lockup SVGs carry ?v=901 (21 Dec 2026): a check made before the deploy asked Cloudflare for finlit-lockup-light.svg?v=900 while the
# old file was still served, and Cloudflare kept that old file under the new address for 4 hours (the header still showed the cut "s"). Never ask for a new
# ?v= address before the files are live; a new address is fetched afresh by Cloudflare and by every browser.
LOCKUP_VERSION = "901"
SPLIT_X = 1500             # PNG pixels: the mark is left of it, the words right of it
MARGIN = 3                 # units of clear space kept around the drawn shapes where a frame edge has to move

HEX = lambda c: "#%02X%02X%02X" % tuple(c)

light = np.asarray(Image.open(f"{SRC}/source-light.png").convert("RGB")).astype(np.float32)
dark = np.asarray(Image.open(f"{SRC}/source-dark.png").convert("RGB")).astype(np.float32)
H, W, _ = light.shape


def common(img, region, near, tol=24):
    """The most common colour of the pixels within tol of `near` inside region (the part's flat colour)."""
    px = img[region].reshape(-1, 3).astype(int)
    px = px[np.abs(px - np.array(near)).sum(1) < tol]
    vals, counts = np.unique(px, axis=0, return_counts=True)
    return tuple(int(v) for v in vals[counts.argmax()])


MARK = (slice(4, H - 4), slice(4, SPLIT_X))
WORD = (slice(4, H - 4), slice(SPLIT_X, W - 4))
TOP, LOW = (slice(4, 700), slice(SPLIT_X, W - 4)), (slice(760, H - 4), slice(SPLIT_X, W - 4))
COL = {
    "light": {"bg": common(light, MARK, (255, 255, 255)), "left": common(light, MARK, (142, 221, 180)), "right": common(light, MARK, (46, 139, 94)),
              "bottom": common(light, MARK, (82, 175, 128)), "gold": common(light, MARK, (201, 162, 78)),
              "finlit": common(light, TOP, (12, 42, 31)), "ventures": common(light, LOW, (46, 139, 94))},
    "dark": {"bg": common(dark, MARK, (12, 42, 31)), "left": common(dark, MARK, (142, 221, 180)), "right": common(dark, MARK, (46, 139, 94)),
             "bottom": common(dark, MARK, (82, 175, 128)), "gold": common(dark, MARK, (212, 178, 106)),
             "finlit": common(dark, TOP, (243, 239, 228)), "ventures": common(dark, LOW, (142, 221, 180))},
}


def labels(img, names, cols):
    """Each pixel's part, where an edge pixel is a mix of two flat colours: the pair and mix that explain the pixel best, and the pixel goes to the
    colour that covers more than half of it (so the traced edge sits where the PNG's own edge is, to a fraction of a pixel)."""
    P = img.reshape(-1, 3)
    C = np.array([cols[n] for n in names], dtype=np.float32)
    best = np.full(len(P), np.inf, dtype=np.float32); lab = np.zeros(len(P), dtype=np.int8)
    for i in range(len(C)):
        for j in range(len(C)):
            if j <= i:
                continue
            d = C[i] - C[j]; dd = float(d @ d) or 1.0
            a = np.clip(((P - C[j]) @ d) / dd, 0, 1)                    # share of colour i
            r = ((P - (C[j] + a[:, None] * d)) ** 2).sum(1)
            better = r < best
            best[better] = r[better]
            lab[better] = np.where(a[better] >= 0.5, i, j)
    return lab.reshape(img.shape[:2])


# --- parts of the light PNG (the dark PNG is checked to have the same shapes) ---
mark_names = ["bg", "left", "right", "bottom", "gold"]
word_names = ["bg", "finlit", "ventures"]
LM = labels(light[:, :SPLIT_X], mark_names, COL["light"]); LM[:4] = 0; LM[-4:] = 0; LM[:, :4] = 0
LW = labels(light[:, SPLIT_X:], word_names, COL["light"]); LW[:4] = 0; LW[-4:] = 0; LW[:, -4:] = 0
DM = labels(dark[:, :SPLIT_X], mark_names, COL["dark"]); DM[:4] = 0; DM[-4:] = 0; DM[:, :4] = 0
DW = labels(dark[:, SPLIT_X:], word_names, COL["dark"]); DW[:4] = 0; DW[-4:] = 0; DW[:, -4:] = 0
same = {"mark": float((LM == DM).mean()), "words": float((LW == DW).mean())}
print("light and dark PNGs, same part per pixel:", same)
assert same["mark"] > 0.999 and same["words"] > 0.999, "the light and dark PNGs should draw the same shapes"


# --- the prism: six straight edges fitted to the PNG's edge pixels ---
def edge_points(lab, a, b):
    """Midpoints between horizontally or vertically touching pixels labelled a and b (PNG pixel centres at +0.5)."""
    pts = []
    for dy, dx in ((0, 1), (1, 0)):
        p, q = lab[: lab.shape[0] - dy, : lab.shape[1] - dx], lab[dy:, dx:]
        ys, xs = np.where(((p == a) & (q == b)) | ((p == b) & (q == a)))
        pts.append(np.stack([xs + 0.5 + dx / 2, ys + 0.5 + dy / 2], 1))
    return np.concatenate(pts)


def fit_line(pts, seed=900):
    """A line through the edge pixels: the line most of them agree with (RANSAC, within 1.5 px), then a total-least-squares fit of those. Robust
    to the places where another part touches the edge (the arrow, or a mix of two faces' colours that reads as the third face's colour)."""
    rng = np.random.default_rng(seed); best = None
    for _ in range(400):
        a, b = pts[rng.choice(len(pts), 2, replace=False)]
        d = b - a; n = np.hypot(*d)
        if n < 50:
            continue
        nrm = np.array([-d[1], d[0]]) / n
        inl = np.abs((pts - a) @ nrm) < 1.5
        if best is None or inl.sum() > best.sum():
            best = inl
    q = pts[best]; c = q.mean(0); _, _, vt = np.linalg.svd(q - c, full_matrices=False)
    return c, vt[0], float(np.abs((q - c) @ vt[1]).mean()), int(best.sum())


def meet(l1, l2):
    (c1, d1), (c2, d2) = l1[:2], l2[:2]
    t = np.linalg.solve(np.stack([d1, -d2], 1), c2 - c1)
    return c1 + t[0] * d1


B, LF, RF, BF = 0, 1, 2, 3
E = {"apex-bl": fit_line(edge_points(LM, LF, B)), "apex-inner": fit_line(edge_points(LM, LF, RF)), "inner-bl": fit_line(edge_points(LM, LF, BF)),
     "apex-br": fit_line(edge_points(LM, RF, B)), "br-inner": fit_line(edge_points(LM, RF, BF)), "bl-br": fit_line(edge_points(LM, BF, B))}
print("edge fit, mean distance of the edge pixels from the fitted line (px):", {k: (round(v[2], 3), v[3]) for k, v in E.items()})
apex = (meet(E["apex-bl"], E["apex-br"]) + meet(E["apex-bl"], E["apex-inner"]) + meet(E["apex-br"], E["apex-inner"])) / 3
bl = (meet(E["apex-bl"], E["bl-br"]) + meet(E["apex-bl"], E["inner-bl"])) / 2
br = (meet(E["apex-br"], E["bl-br"]) + meet(E["apex-br"], E["br-inner"])) / 2
inner = (meet(E["apex-inner"], E["inner-bl"]) + meet(E["apex-inner"], E["br-inner"]) + meet(E["inner-bl"], E["br-inner"])) / 3

# --- units: one scale for both directions, chosen so the prism lands on the 6 Dec mark's corners (246,9) (55,336) (431,336) (279,248) ---
OLD = np.array([[246, 9], [55, 336], [431, 336], [279, 248]], dtype=float)
NEW = np.stack([apex, bl, br, inner])
nc, oc = NEW.mean(0), OLD.mean(0)
SCALE = float(np.sqrt(((NEW - nc) ** 2).sum() / ((OLD - oc) ** 2).sum()))     # PNG pixels per unit, the same across and down
OFF = nc / SCALE - oc                                                          # unit = px / SCALE - OFF
U = lambda p: (np.asarray(p, dtype=float) / SCALE) - OFF
R1 = lambda v: (f"{v:.1f}".rstrip("0").rstrip(".") if abs(v) >= 0.05 else "0")
pt = lambda p: f"{R1(U(p)[0])},{R1(U(p)[1])}"
print("PNG pixels per unit:", round(SCALE, 4), "corners (units):", [pt(p) for p in NEW])
POLY = {"left": f"{pt(apex)} {pt(inner)} {pt(bl)}", "right": f"{pt(apex)} {pt(br)} {pt(inner)}", "bottom": f"{pt(bl)} {pt(inner)} {pt(br)}"}


# --- the gold arrow and the words: traced at full size ---
def trace(mask, dx=0.0):
    """potrace outlines of a boolean mask as one SVG path in units (outer edges and holes turn opposite ways, so the default fill rule is right)."""
    curves = potrace.Bitmap(~mask).trace(            # potracer counts True as background, so the part is passed as False
        turdsize=8, turnpolicy=potrace.POTRACE_TURNPOLICY_MINORITY, alphamax=0.8, opticurve=True, opttolerance=0.2)
    P = lambda p: f"{R1(U((p.x + dx, p.y))[0])} {R1(U((p.x + dx, p.y))[1])}"
    out = []
    for c in curves:
        s = [f"M{P(c.start_point)}"]
        for seg in c.segments:
            if seg.is_corner:
                s.append(f"L{P(seg.c)}L{P(seg.end_point)}")
            else:
                s.append(f"C{P(seg.c1)} {P(seg.c2)} {P(seg.end_point)}")
        out.append("".join(s) + "Z")
    d = "".join(out)
    return re.sub(r"(?<=\d) (?=-)", "", d)


ARROW = trace(LM == 4)
FINLIT = trace(LW == 1, SPLIT_X)
VENTURES = trace(LW == 2, SPLIT_X)

# --- frames: measured from the drawn shapes in the PNG (every labelled pixel), plus the margin ---
def bbox_units(masks):
    xs0, ys0, xs1, ys1 = [], [], [], []
    for m, dx in masks:
        ys, xs = np.where(m)
        xs0.append(xs.min() + dx); xs1.append(xs.max() + 1 + dx); ys0.append(ys.min()); ys1.append(ys.max() + 1)
    a, b = U((min(xs0), min(ys0))), U((max(xs1), max(ys1)))
    return a, b


PACK_MARK, PACK_LOCKUP = (0, 0, 433, 367), (0, 0, 1212, 367)    # the 6 Dec 2026 pack's frames (task #553)


def frame(a, b, pack):
    """Each edge of the frame: the pack's edge where it holds every pixel of the shapes (so sizes and the animations' positions
    stay as they were), else the shapes' edge plus MARGIN, whichever is tighter. The pack's lockup failed this at the top ("i" dots at -6.7) and
    at the right (the new words reach 1264): those two edges move."""
    px0, py0, pw, ph = pack; px1, py1 = px0 + pw, py0 + ph
    e = [np.floor(a[0] - MARGIN), np.floor(a[1] - MARGIN), np.ceil(b[0] + MARGIN), np.ceil(b[1] + MARGIN)]
    x0 = max(px0, e[0]) if px0 <= a[0] else e[0]
    y0 = max(py0, e[1]) if py0 <= a[1] else e[1]
    x1 = min(px1, e[2]) if px1 >= b[0] else e[2]
    y1 = min(py1, e[3]) if py1 >= b[1] else e[3]
    if pack == PACK_MARK and (x0, y0, x1, y1) != (px0, py0, px1, py1) and all(
            (px0 <= a[0], py0 <= a[1], px1 >= b[0], py1 >= b[1])):
        x0, y0, x1, y1 = px0, py0, px1, py1                           # the mark alone keeps the pack's frame whenever it holds the mark
    return int(x0), int(y0), int(x1 - x0), int(y1 - y0)


mark_a, mark_b = bbox_units([(LM > 0, 0)])
all_a, all_b = bbox_units([(LM > 0, 0), (LW > 0, SPLIT_X)])
MVB, LVB = frame(mark_a, mark_b, PACK_MARK), frame(all_a, all_b, PACK_LOCKUP)
vb = lambda f: " ".join(str(v) for v in f)
print("mark frame:", vb(MVB), " lockup frame:", vb(LVB))


def svg(frame_, theme, words):
    c = COL[theme]
    body = (f'<polygon fill="{HEX(c["left"])}" points="{POLY["left"]}"/><polygon fill="{HEX(c["right"])}" points="{POLY["right"]}"/>'
            f'<polygon fill="{HEX(c["bottom"])}" points="{POLY["bottom"]}"/><path fill="{HEX(c["gold"])}" d="{ARROW}"/>')
    if words:
        body += f'<path fill="{HEX(c["finlit"])}" d="{FINLIT}"/><path fill="{HEX(c["ventures"])}" d="{VENTURES}"/>'
    x, y, w, h = frame_
    label = ' role="img" aria-label="FinLit Ventures"' if words else ""
    return f'<svg width="{w}" height="{h}" xmlns="http://www.w3.org/2000/svg" viewBox="{vb(frame_)}"{label}>{body}</svg>\n'


for t in ("light", "dark"):
    open(f"{BRAND}/finlit-lockup-{t}.svg", "w").write(svg(LVB, t, True))
    open(f"{BRAND}/finlit-mark-{t}.svg", "w").write(svg(MVB, t, False))


# --- the PNG lockups (e-mail, search data, share pictures): the source PNG itself, cropped to the lockup frame, its background made clear ---
def clear_png(img, theme, out):
    c = COL[theme]; names = ["bg", "left", "right", "bottom", "gold", "finlit", "ventures"]
    P = img.reshape(-1, 3); C = np.array([c[n] for n in names], dtype=np.float32); bg = C[0]
    # each pixel: the art colour that, mixed with the background, explains it best; its share is the pixel's opacity. Pixels inside the art
    # (no background in the mix) stay as they are, fully opaque.
    best = ((P - bg) ** 2).sum(1); alpha = np.zeros(len(P), dtype=np.float32); rgb = P.copy()
    for k in range(1, len(C)):
        d = C[k] - bg; dd = float(d @ d)
        a = np.clip(((P - bg) @ d) / dd, 0, 1)
        r = ((P - (bg + a[:, None] * d)) ** 2).sum(1)
        better = r < best
        best[better] = r[better]; alpha[better] = a[better]; rgb[better] = C[k]
    inside = best > 400                                          # not a mix with the background: a pixel inside the art (two art colours meeting)
    alpha[inside] = 1.0; rgb[inside] = P[inside]
    rgba = np.concatenate([rgb, alpha[:, None] * 255], 1).reshape(H, W, 4)
    rgba[:4] = 0; rgba[-4:] = 0; rgba[:, :4] = 0; rgba[:, -4:] = 0      # the PNG's one-pixel border lines are not part of the logo
    x, y, w, h = LVB
    box = [round((x + OFF[0]) * SCALE), round((y + OFF[1]) * SCALE), round((x + w + OFF[0]) * SCALE), round((y + h + OFF[1]) * SCALE)]
    im = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), "RGBA").crop(box)
    hh = 367; ww = round(im.width * hh / im.height)
    small = im.convert("RGBa").resize((ww, hh), Image.LANCZOS).convert("RGBA")
    # a 256-colour palette: 19 KB instead of 85 KB, the colours within 0.4 of 255 on average (only soft edge pixels move, at most 30)
    small.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(out, optimize=True)
    return ww, hh


png_size = {t: clear_png(light if t == "light" else dark, t, f"{BRAND}/finlit-lockup-{t}@1x.png") for t in ("light", "dark")}
print("PNG lockups:", png_size)

# --- the same shapes for the code ---
HEAD = "// Made by scripts/make-logo-900.py from the PNGs attached to task #900 (docs/design/logo-900/source-*.png); do not edit by hand.\n"
L, D = COL["light"], COL["dark"]
open("src/components/markPaths.ts", "w").write(
    HEAD +
    "// Task #900 (21 Dec 2026): the FinLit mark, three faces of a prism and the gold growth arrow, as public/brand/finlit-mark-{light,dark}.svg\n"
    "// draw it (the dark file has the same shapes in its own colours); LogoLoader.test.tsx and logo900.test.ts check they still match both files.\n"
    "// Used by the loading animation (LogoLoader), the first-load splash (index.html, lib/splash.tsx), the landing page's opening animation and\n"
    "// the launch page. It replaces the 6 Dec 2026 pack's mark (task #553) and, before it, the 28 Nov 2026 logo with the walking figure.\n"
    f'export const MARK_VIEWBOX = "{vb(MVB)}";\n'
    "/** The left face, the right face and the bottom face, as polygon points (apex, then round). */\n"
    f'export const MARK_LEFT = "{POLY["left"]}";\nexport const MARK_RIGHT = "{POLY["right"]}";\nexport const MARK_BOTTOM = "{POLY["bottom"]}";\n'
    "/** The prism's four corners: the apex, bottom left, bottom right and the inner corner where the three faces meet. */\n"
    f'export const MARK_CORNERS = {{ apex: "{pt(apex)}", bl: "{pt(bl)}", br: "{pt(br)}", inner: "{pt(inner)}" }} as const;\n'
    "/** The gold arrow that sweeps up across the prism. */\n"
    f'export const MARK_ARROW = "{ARROW}";\n'
    "/** Each theme's colours, from the PNGs: left, right and bottom face, then the arrow. */\n"
    f'export const MARK_COLOURS = {{ light: ["{HEX(L["left"])}", "{HEX(L["right"])}", "{HEX(L["bottom"])}", "{HEX(L["gold"])}"], '
    f'dark: ["{HEX(D["left"])}", "{HEX(D["right"])}", "{HEX(D["bottom"])}", "{HEX(D["gold"])}"] }} as const;\n')
open("src/landing/lockupPaths.ts", "w").write(
    HEAD +
    "// Task #900: the words of the FinLit lockup (public/brand/finlit-lockup-{light,dark}.svg) as outlines, so the opening animation lands on the\n"
    "// header's lockup shape for shape, whatever font has loaded. The mark's shapes are in components/markPaths.ts at the same coordinates.\n"
    f'export const LOCKUP_VIEWBOX = "{vb(LVB)}";\n'
    f'/** "FinLit" ({HEX(L["finlit"])} light, {HEX(D["finlit"])} dark). */\nexport const LOCKUP_FINLIT = "{FINLIT}";\n'
    f'/** "Ventures" ({HEX(L["ventures"])} light, {HEX(D["ventures"])} dark). */\nexport const LOCKUP_VENTURES = "{VENTURES}";\n')
open("src/components/brandLogo.ts", "w").write(
    HEAD +
    "// Task #900: where the logo files are and their shape, in one place for the header, the phone menu and the footer. The files keep their names;\n"
    "// the ?v= mark makes browsers and Cloudflare (both keep /brand/ files for 4 hours) fetch the new files at once.\n"
    "// ?v=901, not 900: Cloudflare had kept the old light file under ?v=900, asked for before the deploy (see LOCKUP_VERSION in the generator).\n"
    f'export const LOCKUP_LIGHT = "/brand/finlit-lockup-light.svg?v={LOCKUP_VERSION}";\n'
    f'export const LOCKUP_DARK = "/brand/finlit-lockup-dark.svg?v={LOCKUP_VERSION}";\n'
    f"/** The lockup's width : height (its frame, {LVB[2]} x {LVB[3]} units). */\n"
    f"export const LOCKUP_RATIO = {LVB[2]} / {LVB[3]};\n"
    "/** The lockup's width in px for a height in px, to 0.1 px. */\n"
    "export const lockupWidth = (h: number) => Math.round(LOCKUP_RATIO * h * 10) / 10;\n")

# --- the first-load splash in index.html: the same markup as <LogoMark play/> (LogoLoader.test.tsx compares them) ---
html = open("index.html").read()
g = (f'<g class="ll-all"><polygon class="ll-f1" points="{POLY["left"]}"></polygon><polygon class="ll-f3" points="{POLY["right"]}"></polygon>'
     f'<polygon class="ll-f2" points="{POLY["bottom"]}"></polygon><path class="ll-gold ll-arrow" d="{ARROW}"></path></g>')
html, n = re.subn(r'(<svg class="ll ll-play ll-xl" viewBox=")[^"]*(" aria-hidden="true" focusable="false">)<g class="ll-all">.*?</g>',
                  lambda m: m.group(1) + vb(MVB) + m.group(2) + g, html, count=1, flags=re.S)
assert n == 1, "the splash in index.html was not found"
open("index.html", "w").write(html)

json.dump({"source": {"light": "docs/design/logo-900/source-light.png", "dark": "docs/design/logo-900/source-dark.png"},
           "pxPerUnit": round(SCALE, 5), "offset": [round(float(OFF[0]), 4), round(float(OFF[1]), 4)],
           "markFrame": vb(MVB), "lockupFrame": vb(LVB), "colours": {t: {k: HEX(v) for k, v in COL[t].items()} for t in COL},
           "edgeFitPx": {k: round(v[2], 3) for k, v in E.items()}, "lightDarkSameShapes": same, "png1x": png_size},
          open(f"{SRC}/trace.json", "w"), indent=1)
print("done")

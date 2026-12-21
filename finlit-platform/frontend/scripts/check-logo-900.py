"""Task #900: compares the vector lockups with the PNGs they were made from, pixel by pixel, at the PNGs' full 4000 x 1354 size.
First draw them: node scripts/check-logo-900.mjs <dir>; then: python3 scripts/check-logo-900.py <dir>  (from finlit-platform/frontend).
Writes docs/design/logo-900/trace-check.json. A shape that was missing, cut or moved would show as a block of differing pixels; what is left after a
faithful trace is the one-pixel soft edge of each shape (each renderer smooths edges a little differently)."""
import json, sys
import numpy as np
from PIL import Image

d = sys.argv[1] if len(sys.argv) > 1 else "/tmp"
out = {}
for t in ("light", "dark"):
    a = np.asarray(Image.open(f"../docs/design/logo-900/source-{t}.png").convert("RGB")).astype(int)[4:-4, 4:-4]
    b = np.asarray(Image.open(f"{d}/render-{t}.png").convert("RGB")).astype(int)[4:-4, 4:-4]
    diff = np.abs(a - b).sum(2)
    bg = a[10, 10]
    ink = (np.abs(a - bg).sum(2) > 60) | (np.abs(b - bg).sum(2) > 60)
    big = diff > 120
    p = np.pad(big, 1)
    nb = sum(p[1 + dy: p.shape[0] - 1 + dy, 1 + dx: p.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1))
    out[t] = {"meanAbsDiffPerChannel": round(float(diff.mean()) / 3, 3), "inkPixels": int(ink.sum()), "stronglyDifferent": int(big.sum()),
              "stronglyDifferentPct": round(100 * float(big.sum()) / float(ink.sum()), 3),
              "largestBlockPx": int(nb.max()), "inBlocksOf5OrMore": int((big & (nb >= 5)).sum())}
    print(t, out[t])
    assert out[t]["meanAbsDiffPerChannel"] < 1 and out[t]["stronglyDifferentPct"] < 1.5, "the vector lockup no longer matches the PNG"
json.dump(out, open("../docs/design/logo-900/trace-check.json", "w"), indent=1)

#!/usr/bin/env python3
"""Task #849: puts the current header logo (task #900) into the landing page's existing clips, preview pictures and product tour, without recording them again.

Only the logo's own small area of the header changes; every figure, date and word in the recordings stays as recorded (10 Dec 2026). For each frame:
the header is found (it slides up when the market ticker scrolls away), the old logo's area is filled from the header's own background just left and right
of it, and the current lockup is laid where the site draws it (24, 13 and 129.5 x 38 px in a 1440 px wide window). In the tour's cross-fades between a page
with the ticker and one without, the two logos are changed by the same blend the fade used, so the ticker's figures are never covered. The tour's end card
is drawn from the current site (a still picture made offline), and its fade is made again from it.

  python3 scripts/patch-landing-logo.py clip   <in.mp4> <out.mp4> <lockup-light.png> <reference.mp4>
  python3 scripts/patch-landing-logo.py poster <in.jpg> <out.jpg> <lockup-light.png> <reference.mp4>
  python3 scripts/patch-landing-logo.py tour   <in.mp4> <out.mp4> <lockup.png> <end-card.png>

<reference.mp4> is any clip that opens on a page without the ticker, still with the old logo (alerts.mp4). <lockup.png> is brand/finlit-lockup-*.svg drawn by a browser at 2536 x 744 on nothing; <end-card.png> is record-home-tour.mjs's end card at 1440 x 810.
A frame whose logo cannot be found (covered or dimmed) stops the run and nothing is written: that recording is left as it was. Needs ffmpeg, numpy, Pillow."""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

LOGO = (24.0, 13.0, 129.515625, 38.0)   # where the site's header draws the lockup, 1440 px wide window
AREA = (12, 9, 157, 54)                 # the old and the new logo with a margin: what is filled
SIDE = 5                                # px of header background read on each side of it
FADES = [6.0, 9.8, 17.8, 24.0, 29.0, 36.8, 41.8]   # where the tour's sections meet (LEN in record-home-tour.mjs), 0.4 s each
FADE = 0.4
MIN_MATCH = 0.93


def luma(rgb):
    return 16 + (65.481 * rgb[..., 0] + 128.553 * rgb[..., 1] + 24.966 * rgb[..., 2]) / 255


def chroma(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return 128 + (-37.797 * r - 74.203 * g + 112.0 * b) / 255, 128 + (112.0 * r - 93.786 * g - 18.214 * b) / 255


class Lockup:
    """The lockup at any place and scale: premultiplied colour and coverage over a w x h grid."""

    def __init__(self, path):
        a = np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)
        self.k = a.shape[1] / LOGO[2]
        self.pad = int(60 * self.k)
        alpha = a[..., 3:] / 255
        a = np.pad(np.concatenate([a[..., :3] * alpha, alpha], 2), ((self.pad, self.pad), (self.pad, self.pad), (0, 0)))
        self.ch = [Image.fromarray(a[..., i]) for i in range(4)]

    def at(self, x0, y0, w, h, scale, dy, shift=0.0):
        """Grid cell (i, j) covers the window's px (x0+i)/scale.. ; dy is the header's own offset in window px."""
        def u(v, o):
            return (v - o) * self.k + self.pad
        box = (u((x0 + shift) / scale, LOGO[0]), u(y0 / scale, LOGO[1] + dy), u((x0 + w + shift) / scale, LOGO[0]), u((y0 + h) / scale, LOGO[1] + dy))
        out = [np.asarray(c.resize((w, h), Image.Resampling.LANCZOS, box=box)) for c in self.ch]
        return np.stack(out[:3], -1), np.clip(out[3], 0, 1)


def fill(p, x0, y0, x1, y1, side):
    """The header's background across the logo's area, from the columns beside it."""
    left, right = p[y0:y1, x0 - side:x0].mean(1), p[y0:y1, x1:x1 + side].mean(1)
    ker = np.array([1, 2, 3, 2, 1]) / 9
    left, right = (np.convolve(np.pad(v, 2, mode="edge"), ker, "valid") for v in (left, right))
    t = (np.arange(x1 - x0) + 0.5) / (x1 - x0)
    return left[:, None] * (1 - t) + right[:, None] * t


def paint(planes, lock, scale, dy):
    """Y, U, V (4:2:0) of one frame with the logo changed; the input is not touched."""
    out = [p.astype(np.float32) for p in planes]
    x0, x1 = (int(round(AREA[i] * scale / 2)) * 2 for i in (0, 2))
    y0, y1 = (max(0, int(round((AREA[i] + dy) * scale / 2)) * 2) for i in (1, 3))
    col, a = lock.at(x0, y0, x1 - x0, y1 - y0, scale, dy)
    bg = fill(planes[0], x0, y0, x1, y1, SIDE)
    out[0][y0:y1, x0:x1] = bg * (1 - a) + (luma(col) - 16) + 16 * a
    cx0, cx1, cy0, cy1 = x0 // 2, x1 // 2, y0 // 2, y1 // 2
    col, a = lock.at(cx0, cy0, cx1 - cx0, cy1 - cy0, scale / 2, dy, shift=-0.25)   # 4:2:0 colour sits on the left luma column
    for i, c in enumerate(chroma(col), 1):
        out[i][cy0:cy1, cx0:cx1] = fill(planes[i], cx0, cy0, cx1, cy1, 3) * (1 - a) + (c - 128) + 128 * a
    return out


class Finder:
    """The header's offset in a frame, by matching the old logo's own picture (read from a frame with the header at rest)."""

    def __init__(self, y, scale, dy=0.0):
        self.s = scale
        self.x0, self.x1 = int(22 * scale), int(152 * scale)
        self.h = int(40 * scale)
        self.top = int(round((11 + dy) * scale))
        self.dy = dy
        t = y[self.top:self.top + self.h, self.x0:self.x1].astype(np.float32)
        self.t = t - t.mean()

    def scores(self, y):
        out = []
        for top in range(0, int(56 * self.s)):
            c = y[top:top + self.h, self.x0:self.x1].astype(np.float32)
            c = c - c.mean()
            out.append(float((c * self.t).sum() / (np.sqrt((c * c).sum() * (self.t * self.t).sum()) + 1e-6)))
        return np.array(out)

    def find(self, y):
        s = self.scores(y)
        i = int(s.argmax())
        sub = 0.0
        if 0 < i < len(s) - 1:
            d = s[i - 1] - 2 * s[i] + s[i + 1]
            sub = 0.5 * (s[i - 1] - s[i + 1]) / d if d else 0.0
        sub = 0.0 if abs(sub) < 0.12 else sub
        return self.dy + (i + sub - self.top) / self.s, float(s[i])


def read(path):
    w, h = map(int, subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", path]).decode().split(","))
    raw = np.frombuffer(subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"]), np.uint8).reshape(-1, w * h * 3 // 2)
    n = w * h
    return w, h, [[f[:n].reshape(h, w), f[n:n + n // 4].reshape(h // 2, w // 2), f[n + n // 4:].reshape(h // 2, w // 2)] for f in raw]   # bytes; made floats one frame at a time


def write(path, w, h, fps, frames, x264):
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}", "-r", str(fps), "-color_range", "tv", "-colorspace", "bt470bg", "-i", "-", "-an",
                          "-c:v", "libx264", "-profile:v", "high", "-preset", "veryslow", "-tune", "stillimage", *x264, "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt470bg", "-movflags", "+faststart", path], stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(b"".join(np.clip(np.rint(c), 0, 255).astype(np.uint8).tobytes() for c in f))
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg failed")


def track(frames, scale, ref, skip=()):
    """Offsets of every frame, against `ref`: the brightness of a frame (or picture) of the same scale whose header is at the very top."""
    f0 = Finder(ref, scale)
    out = []
    for i, f in enumerate(frames):
        dy, m = f0.find(f[0])
        if i not in skip and m < MIN_MATCH:
            raise SystemExit(f"frame {i}: the logo is covered or changed (match {m:.2f}); left as it was")
        out.append(dy)
    return np.array(out)


def snap(dys, scale):
    """The header rests at whole places: jitter under a third of a pixel is measuring noise, not movement."""
    out, step = dys.copy(), 0.34 / scale
    for i in range(1, len(out)):
        if abs(out[i] - out[i - 1]) < step:
            out[i] = out[i - 1]
    return np.where(np.abs(out) < step, 0.0, out)


def clip(src, dst, lockup, ref):
    w, h, fr = read(src)
    scale = w / 1440
    dys = snap(track(fr, scale, read(ref)[2][0][0]), scale)
    lock = Lockup(lockup)
    write(dst, w, h, 15, (paint(f, lock, scale, d) for f, d in zip(fr, dys)), ["-crf", "30", "-maxrate", "1200k", "-bufsize", "2400k", "-g", "30"])
    print(f"{src}: {len(fr)} frames, header offset {dys.max():.1f} to {dys.min():.1f} px")


def poster(src, dst, lockup, ref):
    im = Image.open(src)
    rgb = np.asarray(im.convert("RGB")).astype(np.float32)
    scale = im.width / 1440
    dy = float(snap(track([[luma(rgb)]], scale, read(ref)[2][0][0]), scale)[0])
    x0, x1 = round(AREA[0] * scale), round(AREA[2] * scale)
    y0, y1 = round((AREA[1] + dy) * scale), round((AREA[3] + dy) * scale)
    col, a = Lockup(lockup).at(x0, y0, x1 - x0, y1 - y0, scale, dy)
    out = rgb.copy()
    for i in range(3):
        out[y0:y1, x0:x1, i] = fill(rgb[..., i], x0, y0, x1, y1, SIDE) * (1 - a) + col[..., i]
    raw, size = np.clip(np.rint(out), 0, 255).astype(np.uint8).tobytes(), os.path.getsize(src)
    tries = {q: subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{im.width}x{im.height}", "-i", "-", "-q:v", str(q), "-f", "mjpeg", "-"],
                               input=raw, capture_output=True, check=True).stdout for q in range(2, 9)}
    best = min(tries, key=lambda q: abs(len(tries[q]) - size))   # the quality it was saved at: the one that gives its weight
    with open(dst, "wb") as f:
        f.write(tries[best])
    print(f"{src}: header offset {dy:.1f} px")


def tour(src, dst, lockup, card):
    w, h, fr = read(src)
    scale, fps, n = w / 1440, 30, round(FADE * 30)
    lock = Lockup(lockup)
    starts = [round(t * fps) for t in FADES]
    fading = {s + k: (s, (k + 0.0) / n) for s in starts for k in range(n)}
    last = starts[-1]
    body = fr[:last]
    dys = snap(track(body, scale, body[0][0], skip=fading), scale)   # the tour opens on a page without the ticker
    rgb = Image.open(card).convert("RGB")
    end = [luma(np.asarray(rgb.resize((w, h), Image.Resampling.LANCZOS)).astype(np.float32)), *chroma(np.asarray(rgb.resize((w // 2, h // 2), Image.Resampling.LANCZOS)).astype(np.float32))]

    def frames():
        page, moving, finder = None, 0.0, Finder(body[0][0], scale)
        for i, f in enumerate(body):
            s, t = fading.get(i, (None, 0))
            a, b = (dys[i], dys[i]) if s is None else (dys[s - 1], dys[s + n])
            if s is None or max(a, b) < 0.5:   # one page, or a fade between two pages whose headers are both at the top
                page = paint(f, lock, scale, a)
            else:   # a ticker comes or goes: the outgoing page is worked out of the blend, so its header is followed while it still scrolls
                B = [p.astype(np.float32) for p in body[s + n]]
                A = [(c.astype(np.float32) - t * p) / (1 - t) for c, p in zip(f, B)]
                if i == s:
                    moving = a
                d, m = finder.find(A[0])
                if m > 0.8 and d <= moving + 0.5:   # the page only scrolls down, so its header only goes up
                    moving = 0.0 if d < 0.5 else d
                A2, B2 = paint(A, lock, scale, moving), paint(B, lock, scale, b)
                page = [c + (1 - t) * (a2 - a1) + t * (b2 - b1) for c, a1, a2, b1, b2 in zip(f, A, A2, B, B2)]
            yield page
        for k in range(len(fr) - last):
            t = min(1.0, k / n)
            yield [(1 - t) * p + t * e for p, e in zip(page, end)]

    write(dst, w, h, fps, frames(), ["-crf", "28", "-maxrate", "900k", "-bufsize", "1800k", "-g", "60"])
    print(f"{src}: {len(fr)} frames; offsets at the joins", [(round(float(dys[s - 1]), 1), round(float(dys[min(s + n, last - 1)]), 1)) for s in starts[:-1]])


if __name__ == "__main__":
    {"clip": clip, "poster": poster, "tour": tour}[sys.argv[1]](*sys.argv[2:])

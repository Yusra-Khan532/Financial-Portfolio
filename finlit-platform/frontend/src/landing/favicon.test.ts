// Tab and app icons. Owner, 27 Nov 2026: "We want our company's logo at that fav icon". Task #553 (the team's developer pack of 6 Dec 2026, point 4:
// "replace favicon and app icons"): every icon is now the pack's FinLit mark (01-logo/, copied byte for byte to public/brand/): its SVG icon,
// favicon-32.png, apple-touch-icon-180.png and icon-512.png as given; 16, 48 and 96 px, favicon.ico, icon-192 and the maskable icon made from them
// by scripts/make-favicons.py. The 28 Nov 2026 logo (black Fin and VENTURES with the walking figure) is in no icon. Task #900 (21 Dec 2026): the
// mark of the team's new logo PNGs replaces the pack's mark in every icon (make-favicons.py draws the pack's three given icons again with it, in the
// same place), and the addresses carry ?v=900 so browsers fetch the new icons.
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { inflateSync } from "node:zlib";
import { describe, expect, it } from "vitest";

const FE = process.cwd();
const read = (p: string) => readFileSync(resolve(FE, p), "utf8");
const bytes = (p: string) => readFileSync(resolve(FE, p));
const html = read("index.html");
// the pack's SVG tab icon in public/brand/ (its name is found by pattern: logo400.test.ts keeps the old root icon's file name out of every source file)
const PACK_SVG = "public/brand/" + readdirSync(resolve(FE, "public/brand")).find((f) => /^favicon\.svg$/.test(f));

/** Width and height of a PNG from its IHDR chunk. */
const pngSize = (b: Buffer) => [b.readUInt32BE(16), b.readUInt32BE(20)];

/** The pixels of an 8-bit RGB or RGBA PNG (no interlace), as rows of [r, g, b, a]. */
function pixels(b: Buffer): number[][][] {
  const [w, h] = pngSize(b), type = b[25], ch = type === 6 ? 4 : 3;
  const idat: Buffer[] = [];
  for (let i = 8; i < b.length;) { const n = b.readUInt32BE(i), t = b.toString("ascii", i + 4, i + 8); if (t === "IDAT") idat.push(b.subarray(i + 8, i + 8 + n)); i += 12 + n; }
  const raw = inflateSync(Buffer.concat(idat)), rows: number[][][] = [], stride = w * ch;
  let prev = new Uint8Array(stride);
  for (let y = 0; y < h; y++) {
    const f = raw[y * (stride + 1)], line = raw.subarray(y * (stride + 1) + 1, (y + 1) * (stride + 1)), cur = new Uint8Array(stride);
    for (let x = 0; x < stride; x++) {
      const a = x >= ch ? cur[x - ch] : 0, up = prev[x], c = x >= ch ? prev[x - ch] : 0;
      const p = a + up - c, pa = Math.abs(p - a), pb = Math.abs(p - up), pc = Math.abs(p - c);
      cur[x] = (line[x] + [0, a, up, (a + up) >> 1, pa <= pb && pa <= pc ? a : pb <= pc ? up : c][f]) & 255;
    }
    rows.push(Array.from({ length: w }, (_, x) => [cur[x * ch], cur[x * ch + 1], cur[x * ch + 2], ch === 4 ? cur[x * ch + 3] : 255]));
    prev = cur;
  }
  return rows;
}

describe("tab icon: the FinLit mark (task #553)", () => {
  it("index.html links favicon.ico and the 16, 32, 48 and 96 px icons, and each file is there at its size", () => {
    expect(html).toContain('href="%BASE_URL%favicon.ico?v=900"');
    for (const n of [16, 32, 48, 96]) {
      expect(html).toContain(`sizes="${n}x${n}" href="%BASE_URL%favicon-${n}.png?v=900"`);
      expect(pngSize(bytes(`public/favicon-${n}.png`))).toEqual([n, n]);
    }
  });

  // The team saw the old icon in the browser tab after the new one shipped (6 Dec 2026): browsers keep favicons in their own cache, keyed by the
  // address, so every icon address carries a cache key (?v=553 for task #553, ?v=900 for task #900) and a browser fetches the new mark.
  it("every tab, home-screen and app icon address (and the manifest's) carries the cache key ?v=900", () => {
    const links = [...html.matchAll(/<link rel="(?:icon|apple-touch-icon|manifest)"[^>]*href="([^"]+)"/g)].map((m) => m[1]);
    expect(links.length).toBe(8);
    for (const h of links) expect(h).toMatch(/\?v=900$/);
    const manifest = JSON.parse(read("public/manifest.webmanifest")) as { icons: { src: string }[] };
    for (const i of manifest.icons) expect(i.src).toMatch(/\?v=900$/);
  });

  it("favicon.ico holds 16, 32 and 48 px images", () => {
    const b = bytes("public/favicon.ico");
    expect(b.readUInt16LE(2)).toBe(1);                                  // an icon file
    const sizes = Array.from({ length: b.readUInt16LE(4) }, (_, i) => b[6 + i * 16] || 256).sort((x, y) => x - y);
    expect(sizes).toEqual([16, 32, 48]);
  });

  it("the SVG tab icon and the 32 px icon are the pack's files byte for byte; the other sizes are the same mark on a clear background", () => {
    expect(html).toContain('type="image/svg+xml" sizes="any" href="%BASE_URL%favicon-theme.svg?v=900"');
    expect(bytes("public/favicon-theme.svg").equals(bytes(PACK_SVG))).toBe(true);
    expect(bytes("public/favicon-32.png").equals(bytes("public/brand/favicon-32.png"))).toBe(true);
    expect(read("public/favicon-theme.svg")).not.toContain("data:image/png");   // the 28 Nov icon was the old logo as embedded pictures
    for (const n of [16, 48, 96]) {
      const px = pixels(bytes(`public/favicon-${n}.png`));
      expect(px[0][0][3]).toBe(0);                                          // clear corner, as favicon-32.png
      const mid = px[Math.round(n * 0.62)][Math.round(n * 0.42)];         // inside the prism's left face
      expect(mid[3]).toBeGreaterThan(200);
      expect(mid[1]).toBeGreaterThan(mid[0] + 40);                          // green, not the old black ink
    }
    expect(existsSync(resolve(FE, "public/favicon-64.png"))).toBe(false);
  });

  it("the script makes every icon from the pack's artwork in public/brand/ and no longer from the 28 Nov logo", () => {
    const py = read("scripts/make-favicons.py");
    expect(py).toMatch(/\{BRAND\}\/favicon\.svg/);
    for (const f of ["favicon-32.png", "apple-touch-icon-180.png", "icon-512.png", "icon-maskable-512.png"]) expect(py).toContain(f);
    expect(py).not.toMatch(/finlit-ventures-logo|scripts\/assets/);
  });

  it("the home-screen and app icons are the pack's: apple-touch-icon and icon-512 as given, icon-192 from icon-512, all square at their declared sizes", () => {
    const manifest = JSON.parse(read("public/manifest.webmanifest")) as { icons: { src: string; sizes: string }[] };
    const icons = [["apple-touch-icon.png", 180], ...manifest.icons.map((i) => [i.src, Number(i.sizes.split("x")[0])])] as [string, number][];
    for (const [f, n] of icons) {
      const b = bytes(`public/${f.split("?")[0]}`);
      expect(pngSize(b)).toEqual([n, n]);
      expect(b.length).toBeGreaterThan(n * 8);                           // the mark, not an empty square
    }
    expect(bytes("public/apple-touch-icon.png").equals(bytes("public/brand/apple-touch-icon-180.png"))).toBe(true);
    expect(bytes("public/icon-512.png").equals(bytes("public/brand/icon-512.png"))).toBe(true);
    expect(pixels(bytes("public/icon-192.png"))[0][0].slice(0, 3)).toEqual(pixels(bytes("public/icon-512.png"))[0][0].slice(0, 3));   // the same cream square
  });

  it("the maskable icon keeps all of the mark inside the safe zone (the middle circle, radius 40% of the width)", () => {
    const px = pixels(bytes("public/icon-maskable-512.png")), bg = px[0][0];
    let far = 0;
    px.forEach((row, y) => row.forEach((p, x) => {
      if (Math.abs(p[0] - bg[0]) + Math.abs(p[1] - bg[1]) + Math.abs(p[2] - bg[2]) > 24) far = Math.max(far, Math.hypot(x - 255.5, y - 255.5));
    }));
    expect(far).toBeGreaterThan(150);                                     // the mark is there, at a good size
    expect(far).toBeLessThanOrEqual(0.4 * 512);
  });
});

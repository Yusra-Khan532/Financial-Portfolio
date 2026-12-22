// Task #900 (21 Dec 2026): the team's new logo PNGs replace the logo everywhere, and the "s" of "Ventures" is never cut again.
// The cause of the cut "s" (the founder: "the s is cutting at the end everywhere"): the 6 Dec 2026 pack's lockup SVG had a frame (viewBox) 1212 units
// wide while the outline of "Ventures" reached 1220.2 (and the dots of the two "i"s reached -7.2 above a frame that started at 0), so every browser
// cut the end of the "s" and the tops of the dots wherever the lockup was shown, at any size. These tests measure every shape of every logo file
// exactly (the curves' own extremes, not their control points) and hold that it lies inside its frame; the pack's lockup, kept as a fixture, fails.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { LOCKUP_DARK, LOCKUP_LIGHT, LOCKUP_RATIO, lockupWidth } from "../components/brandLogo";
import { MARK_ARROW, MARK_BOTTOM, MARK_COLOURS, MARK_CORNERS, MARK_LEFT, MARK_RIGHT, MARK_VIEWBOX } from "../components/markPaths";
import { LOCKUP_FINLIT, LOCKUP_VENTURES, LOCKUP_VIEWBOX } from "./lockupPaths";
import { LOCKUP_H, LOCKUP_PX, LOCKUP_W } from "./OpeningAnimation";

const FE = process.cwd();
const read = (p: string) => readFileSync(resolve(FE, p), "utf8");
type Box = { x0: number; y0: number; x1: number; y1: number };

/** The exact box of an SVG path of absolute M, L, H, V, C and Z commands (the pack's files and ours use only these). */
function pathBox(d: string): Box {
  const b = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
  const add = (x: number, y: number) => { b.x0 = Math.min(b.x0, x); b.x1 = Math.max(b.x1, x); b.y0 = Math.min(b.y0, y); b.y1 = Math.max(b.y1, y); };
  // the extremes of one coordinate of a cubic: its ends, and where its derivative is 0 inside the curve
  const cubic = (p0: number, p1: number, p2: number, p3: number) => {
    const a = -p0 + 3 * p1 - 3 * p2 + p3, bb = 2 * (p0 - 2 * p1 + p2), c = p1 - p0, ts: number[] = [];
    if (Math.abs(a) < 1e-12) { if (Math.abs(bb) > 1e-12) ts.push(-c / bb); }
    else { const disc = bb * bb - 4 * a * c; if (disc >= 0) ts.push((-bb + Math.sqrt(disc)) / (2 * a), (-bb - Math.sqrt(disc)) / (2 * a)); }
    return ts.filter((t) => t > 0 && t < 1);
  };
  const at = (p0: number, p1: number, p2: number, p3: number, t: number) => (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3;
  let x = 0, y = 0;
  for (const [, cmd, args] of d.matchAll(/([MLHVCZ])([^MLHVCZ]*)/g)) {
    const v = [...args.matchAll(/-?\d*\.?\d+(?:e-?\d+)?/g)].map((m) => Number(m[0]));
    if (/[a-z]/.test(cmd)) throw new Error("relative commands are not expected");
    if (cmd === "M" || cmd === "L") for (let i = 0; i < v.length; i += 2) { x = v[i]; y = v[i + 1]; add(x, y); }
    else if (cmd === "H") for (const n of v) { x = n; add(x, y); }
    else if (cmd === "V") for (const n of v) { y = n; add(x, y); }
    else if (cmd === "C") for (let i = 0; i < v.length; i += 6) {
      const [x1, y1, x2, y2, x3, y3] = v.slice(i, i + 6);
      for (const t of cubic(x, x1, x2, x3)) add(at(x, x1, x2, x3, t), y);
      for (const t of cubic(y, y1, y2, y3)) add(x, at(y, y1, y2, y3, t));
      x = x3; y = y3; add(x, y);
    }
  }
  return b;
}
const polyBox = (pts: string): Box => {
  const n = pts.trim().split(/[\s,]+/).map(Number), xs = n.filter((_, i) => i % 2 === 0), ys = n.filter((_, i) => i % 2 === 1);
  return { x0: Math.min(...xs), y0: Math.min(...ys), x1: Math.max(...xs), y1: Math.max(...ys) };
};
/** Every shape of an SVG file: its fill, its exact box. */
function shapes(svg: string) {
  return [...svg.matchAll(/<(polygon|path) fill="(#[0-9A-F]{6})" (points|d)="([^"]+)"/gi)].map((m) => ({ fill: m[2], box: m[1] === "polygon" ? polyBox(m[4]) : pathBox(m[4]), raw: m[4] }));
}
const viewBox = (svg: string) => { const [x, y, w, h] = (svg.match(/viewBox="([^"]+)"/)?.[1] ?? "").split(" ").map(Number); return { x0: x, y0: y, x1: x + w, y1: y + h }; };
/** How far each shape reaches outside the frame (0 when inside). */
function outside(svg: string) {
  const vb = viewBox(svg);
  return Math.max(0, ...shapes(svg).flatMap(({ box: b }) => [vb.x0 - b.x0, vb.y0 - b.y0, b.x1 - vb.x1, b.y1 - vb.y1]));
}

const FILES = ["finlit-lockup-light.svg", "finlit-lockup-dark.svg", "finlit-mark-light.svg", "finlit-mark-dark.svg", "favicon.svg"];
const trace = JSON.parse(read("../docs/design/logo-900/trace.json")) as { colours: Record<"light" | "dark", Record<string, string>>; lockupFrame: string; markFrame: string };

describe("task #900: no part of the logo is cut by its frame", () => {
  it("the 6 Dec pack's lockup (the cause of the cut 's') is caught by this check: 'Ventures' reached 8.2 units past its 1212-unit frame", () => {
    const old = read("src/landing/__fixtures__/lockup-6dec-cut-s.svg");
    expect(viewBox(old)).toEqual({ x0: 0, y0: 0, x1: 1212, y1: 367 });
    const words = shapes(old).filter((s) => s.box.x0 > 500);
    expect(words[1].box.x1).toBeCloseTo(1220.2, 1);                         // the end of the "s"
    expect(words[0].box.y0).toBeCloseTo(-7.2, 1);                           // the tops of the dots of the "i"s
    expect(outside(old)).toBeGreaterThan(8);
  });

  it("every logo file holds every shape inside its frame, with room to spare at the end of the 's' and above the 'i' dots", () => {
    for (const f of FILES) expect(outside(read(`public/brand/${f}`)), f).toBe(0);
    for (const t of ["light", "dark"]) {
      const svg = read(`public/brand/finlit-lockup-${t}.svg`), vb = viewBox(svg), [, , , finlit, ventures] = shapes(svg);
      expect(vb.x1 - ventures.box.x1, t).toBeGreaterThanOrEqual(2);            // the "s" ends at least 2 units inside the frame
      expect(finlit.box.y0 - vb.y0, t).toBeGreaterThanOrEqual(2);              // so do the dots
    }
  });

  it("the shapes the code draws (loader, splash, opening animation) are the files' shapes, and their frames hold them too", () => {
    for (const t of ["light", "dark"]) {
      const mark = shapes(read(`public/brand/finlit-mark-${t}.svg`)).map((s) => s.raw), lock = shapes(read(`public/brand/finlit-lockup-${t}.svg`)).map((s) => s.raw);
      expect(mark).toEqual([MARK_LEFT, MARK_RIGHT, MARK_BOTTOM, MARK_ARROW]);
      expect(lock).toEqual([MARK_LEFT, MARK_RIGHT, MARK_BOTTOM, MARK_ARROW, LOCKUP_FINLIT, LOCKUP_VENTURES]);
      expect(read(`public/brand/finlit-mark-${t}.svg`)).toContain(`viewBox="${MARK_VIEWBOX}"`);
      expect(read(`public/brand/finlit-lockup-${t}.svg`)).toContain(`viewBox="${LOCKUP_VIEWBOX}"`);
    }
    expect(LOCKUP_VIEWBOX).toBe(trace.lockupFrame);
    expect(MARK_VIEWBOX).toBe(trace.markFrame);
    expect(MARK_VIEWBOX).toBe("0 0 433 367");                                 // the mark keeps the pack's frame: loader, splash and icons keep their size
    expect(read("index.html")).toContain(`<svg class="ll ll-play ll-xl" viewBox="${MARK_VIEWBOX}" aria-hidden="true" focusable="false"><g class="ll-all"><polygon class="ll-f1" points="${MARK_LEFT}">`);
    const [ax, ay] = MARK_CORNERS.apex.split(",").map(Number);
    expect(Math.abs(ax - 246) + Math.abs(ay - 9)).toBeLessThan(1.5);           // the new prism sits where the pack's did: the animations keep their positions
  });

  it("colours are the PNGs' own, in every file, the loader and the opening animation", () => {
    for (const t of ["light", "dark"] as const) {
      const c = trace.colours[t], fills = shapes(read(`public/brand/finlit-lockup-${t}.svg`)).map((s) => s.fill);
      expect(fills).toEqual([c.left, c.right, c.bottom, c.gold, c.finlit, c.ventures]);
      expect([...MARK_COLOURS[t]]).toEqual([c.left, c.right, c.bottom, c.gold]);
    }
    const ll = read("src/styles/logo-loader.css").replace(/\s+/g, " "), L = MARK_COLOURS.light, D = MARK_COLOURS.dark;
    expect(ll).toContain(`--ll-f1: ${L[0]}; --ll-f2: ${L[2]}; --ll-f3: ${L[1]}; --ll-gold: ${L[3]};`);
    expect(ll).toContain(`html[data-theme="dark"] .ll { --ll-f1: ${D[0]}; --ll-f2: ${D[2]}; --ll-f3: ${D[1]}; --ll-gold: ${D[3]}; }`);
    const tok = read("src/styles/ui-tokens.css"), lc = trace.colours.light, dc = trace.colours.dark;
    expect(tok).toContain(`--ui-fli-1-l: ${lc.left}; --ui-fli-2-l: ${lc.bottom}; --ui-fli-3-l: ${lc.right}; --ui-fli-a-l: ${lc.gold}; --ui-fli-t-l: ${lc.finlit}; --ui-fli-v-l: ${lc.ventures};`);
    expect(tok).toContain(`--ui-fli-1-d: ${dc.left}; --ui-fli-2-d: ${dc.bottom}; --ui-fli-3-d: ${dc.right}; --ui-fli-a-d: ${dc.gold}; --ui-fli-t-d: ${dc.finlit}; --ui-fli-v-d: ${dc.ventures};`);
  });

  it("the vector files match the PNGs they were made from, pixel by pixel at 4000 px (scripts/check-logo-900.*)", () => {
    const chk = JSON.parse(read("../docs/design/logo-900/trace-check.json")) as Record<string, { meanAbsDiffPerChannel: number; stronglyDifferentPct: number; largestBlockPx: number }>;
    for (const t of ["light", "dark"]) {
      expect(chk[t].meanAbsDiffPerChannel, t).toBeLessThan(1);                  // out of 255
      expect(chk[t].stronglyDifferentPct, t).toBeLessThan(1.5);                 // only the one-pixel soft edge of each shape
      expect(chk[t].largestBlockPx, t).toBeLessThanOrEqual(9);                  // no missing or moved part (it would show as a block)
    }
  });
});

describe("task #900: one place for the lockup's files and shape, used by the header, the phone menu and the footer", () => {
  it("brandLogo.ts gives the files (with ?v=901, a new address: Cloudflare had kept the old light file under ?v=900, asked for before the deploy) and the frame's width : height", () => {
    expect([LOCKUP_LIGHT, LOCKUP_DARK]).toEqual(["/brand/finlit-lockup-light.svg?v=901", "/brand/finlit-lockup-dark.svg?v=901"]);
    const vb = viewBox(read("public/brand/finlit-lockup-light.svg"));
    expect(LOCKUP_RATIO).toBeCloseTo((vb.x1 - vb.x0) / (vb.y1 - vb.y0), 6);
    expect(lockupWidth(38)).toBe(129.5);
    for (const f of ["src/components/header/SiteHeader.tsx", "src/components/header/PhoneMenu.tsx", "src/components/Layout.tsx"]) {
      const s = read(f);
      expect(s, f).toMatch(/from "\.{1,2}\/brandLogo"/);
      expect(s, f).not.toMatch(/1212|"\/brand\/finlit-lockup-(light|dark)\.svg"/);   // no copy of the old frame or of a file address
    }
  });

  it("the opening animation's boxes are the lockup's frame at its 0.2995 px a unit, and its reveal clip cuts nothing at the 's'", () => {
    expect(LOCKUP_PX).toBeCloseTo(363 / 1212, 8);
    const css = read("src/landing/opening-animation.css");
    expect(css).toContain(`.fli-shift { position: relative; width: ${LOCKUP_W.toFixed(1)}px; height: ${LOCKUP_H.toFixed(1)}px;`);
    expect(css).toContain(`.fli-l { position: absolute; inset: 0; width: ${LOCKUP_W.toFixed(1)}px; height: ${LOCKUP_H.toFixed(1)}px; overflow: visible; }`);
    const clip = css.match(/\.fli-tclip \{ clip-path: inset\(([^)]+)\)/)?.[1].split(" ") ?? [];
    expect(clip.slice(0, 3).every((v) => parseFloat(v) <= 0)).toBe(true);    // top, right and bottom open: the "s" and the dots stay whole as the words slide in
  });

  it("no page, style, script or mail names the 28 Nov logo files any more", () => {
    const OLD = /finlit-ventures-logo|finlit-ventures-pdf-logo/;
    for (const f of ["index.html", "src/styles/finlit.css", "src/lib/summaryPdf.ts", "src/pages/AccountFlows.tsx", "../scripts/record-home-tour.mjs", "../backend/finlit/mailer.py",
      "../content/blog/port_to_site.py", ...["rbi-repo-rate-hike-december-2026", "sip-stoppage-ratio-october-2026", "gold-silver-etf-inflows-2026", "what-is-repo-rate"].map((s) => `src/content/blog594/${s}.html`)]) {
      expect(read(f), f).not.toMatch(OLD);
    }
  });
});

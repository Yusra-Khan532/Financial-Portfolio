// Task #400 rework (27 Nov 2026): "The logo has still not changed on the landing page". The header, footer and icons had the FinLit Ventures logo,
// but the product tour (both themes), its posters, the tool pictures and the loading animation still showed the old FinLit logo. These tests keep the
// old logo out: no file name of it is referenced or served, the loader is traced from the new artwork, and both tours are the new recordings whose
// sections start where the landing page's chapter buttons and tool previews expect them.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";

const FE = process.cwd();
const read = (p: string) => readFileSync(resolve(FE, p), "utf8");
const OLD = /finlit-logo\.png|finlit-logo-on-(light|dark)\.png|favicon\.svg/;

function files(dir: string, ext: RegExp, out: string[] = []): string[] {
  for (const n of readdirSync(dir)) {
    const p = join(dir, n);
    if (statSync(p).isDirectory()) files(p, ext, out);
    else if (ext.test(n)) out.push(p);
  }
  return out;
}

/** The length of an MP4 in seconds, from its movie header (mvhd). */
function mp4Seconds(p: string): number {
  const b = readFileSync(p), i = b.indexOf("mvhd");
  const v = b[i + 4];
  return v === 1 ? Number(b.readBigUInt64BE(i + 4 + 4 + 16 + 4)) / b.readUInt32BE(i + 4 + 4 + 16) : b.readUInt32BE(i + 4 + 4 + 8 + 4) / b.readUInt32BE(i + 4 + 4 + 8);
}

describe("task #400: no old FinLit logo anywhere on the site", () => {
  it("no page, style, script or manifest names an old logo file, and none of them is served", () => {
    const src = [...files(resolve(FE, "src"), /\.(tsx?|jsx?|css)$/), resolve(FE, "index.html"), ...files(resolve(FE, "public"), /\.(html|js|css|json|webmanifest|svg)$/)]
      .filter((p) => !p.endsWith("logo400.test.ts") && !p.endsWith("logo900.test.ts"));   // the two guards name the old files to search for them
    const hits = src.filter((p) => OLD.test(readFileSync(p, "utf8")));
    expect(hits).toEqual([]);
    for (const f of ["public/brand/finlit-logo.png", "public/brand/finlit-logo-on-light.png", "public/brand/finlit-logo-on-dark.png", "public/favicon.svg"]) expect(existsSync(resolve(FE, f))).toBe(false);
    // owner, 28 Nov 2026: the logo is shown whole, with VENTURES, as the artwork; the cut-down wordmarks without VENTURES are gone
    for (const f of ["wordmark-on-light", "wordmark-on-dark"]) expect(existsSync(resolve(FE, `public/brand/finlit-ventures-${f}.png`))).toBe(false);
    expect(existsSync(resolve(FE, "public/brand/finlit-ventures-logo.webp"))).toBe(false);
    // task #900: the picture-box logo (.lg-mark, the account pages) is the new lockup, with no background, in each theme
    const css = read("src/styles/finlit.css");
    expect(css).toContain('url("/brand/finlit-lockup-light.svg?v=901")');
    expect(css).toMatch(/:root\[data-theme="dark"\] \.lg-mark, footer \.lg-mark \{ background-image: url\("\/brand\/finlit-lockup-dark\.svg\?v=901"\)/);
    expect(css).not.toMatch(/finlit-ventures-logo/);
  });

  // Task #553 (the team's developer pack of 6 Dec 2026: "the loading screen still shows the old logo today"): the loader and the first-load splash are
  // the pack's mark (finlit-mark-<theme>.svg); the 28 Nov 2026 logo traced into shapes (the walking figure, the stairs, Fin) must not come back.
  it("the loading animation is the new mark, and no file draws the 28 Nov logo with the walking figure", () => {
    expect(existsSync(resolve(FE, "src/components/logoPaths.ts"))).toBe(false);
    expect(existsSync(resolve(FE, "../scripts/trace-logo.py"))).toBe(false);   // it wrote the old shapes back into the loader
    const paths = read("src/components/markPaths.ts");
    expect(paths).toContain("public/brand/finlit-mark-{light,dark}.svg");       // task #900: made from the team's logo PNGs
    const vb = paths.match(/MARK_VIEWBOX = "([^"]+)"/)?.[1] ?? "";
    expect(vb).toBe("0 0 433 367");                                           // the viewBox of public/brand/finlit-mark-*.svg
    expect(read("index.html")).not.toContain('class="ll ');                   // task #961, fix 15: the page opens with its outline, not the logo on a full screen
    for (const f of ["src/components/LogoLoader.tsx", "src/styles/logo-loader.css", "index.html", "src/lib/splash.tsx"]) {
      expect(read(f), f).not.toMatch(/ll-person|ll-stairs|ll-walk|LOGO_PERSON|logoPaths|finlit-ventures-logo/);
    }
  });

  it("both tours are the owner's 50-second one (1 Jan 2027), and the chapter buttons and the tool previews sit on its sections", () => {
    const js = read("src/landing/golive.js"), starts = [0, 4, 12, 20, 25, 30, 36, 41], FILM = 44;      // where each page comes on, read off the film in both themes; from 44 s all pages together
    const CH = JSON.parse((js.match(/var CH=(\[\[[^;]+\]\]);/)?.[1] ?? "[]").replace(/'/g, '"')) as [string, number][];
    expect(CH.map((c) => c[1])).toEqual(starts);
    const REC = JSON.parse((js.match(/var REC=(\{[^;]+\});/)?.[1] ?? "{}").replace(/'/g, '"')) as Record<string, [number, number]>;
    const page: Record<string, string> = { "Advanced stock screener": "Screener", "FinLit Prism": "Company report", "Equity portfolio": "Portfolio" };
    for (const [tool, [s, e]] of Object.entries(REC)) {          // what plays (from 0.9 s after s, to e) lies inside that tool's own section
      const k = CH.findIndex((c) => c[0] === (page[tool] ?? tool)), end = starts[k + 1] ?? FILM;
      expect(k, tool).toBeGreaterThan(0); expect(s + 0.9, tool).toBeGreaterThan(starts[k]); expect(e, tool).toBeLessThan(end); expect(e - s - 0.9, tool).toBeGreaterThan(2);
    }
    for (const t of ["light", "dark"]) expect(mp4Seconds(resolve(FE, `public/landing/finlit-tour-${t}-720p.mp4`))).toBeCloseTo(50, 1);
    expect(read("../scripts/record-home-tour.mjs")).toContain("finlit-lockup-' + theme + '.svg?v=901");               // task #900: the end card shows the new lockup in either theme
  });
});

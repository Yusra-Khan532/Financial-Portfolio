import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

// Task #585 (team, 7 Dec 2026, the AUM watch boxes on a fund report, /funds/101762: "make this center aligned and highlight the box name"; the screenshot
// also shows the boxes covering the line above them and the chart caption below). Cause of the covering: the fund report's reset (mfreport546.css,
// `.msr p, .msr dl, .msr dd, .msr figure, .msr ul { margin: 0; padding: 0 }`, specificity 0-1-1, loaded after) outranked the panel's own spacing
// (`.mf-awr-row { margin: 12px 0 4px }`, 0-1-0), so the row of boxes touched the text around it (measured live: 0 px above, 0 px below; 12 and 12 now).
const dir = __dirname;
const strip = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const aw = strip(readFileSync(resolve(dir, "aumWatch.css"), "utf8"));
const report = strip(readFileSync(resolve(dir, "../styles/mfreport546.css"), "utf8"));
const rules = (css: string) => [...css.matchAll(/([^{}]*)\{([^{}]*)\}/g)].map((m) => ({ sels: m[1].split(",").map((x) => x.trim()), body: m[2] }));
const find = (css: string, sel: string) => rules(css).filter((r) => r.sels.includes(sel)).map((r) => r.body).join(";");
/** CSS specificity [ids, classes+attrs+pseudo-classes, types] of a simple selector chain. */
const spec = (sel: string): [number, number, number] => {
  const s = sel.replace(/::?[a-z-]+\(.*?\)|::[a-z-]+/g, "");
  return [(s.match(/#[\w-]+/g) || []).length, (s.match(/\.[\w-]+|\[[^\]]+\]|:[a-z-]+/g) || []).length, (s.replace(/[#.][\w-]+|\[[^\]]+\]|:[a-z-]+/g, " ").match(/\b[a-z][a-z0-9]*\b/g) || []).length];
};
const beats = (a: string, b: string) => { const x = spec(a), y = spec(b); for (let i = 0; i < 3; i++) if (x[i] !== y[i]) return x[i] > y[i]; return false; };

describe("task #585: the AUM watch boxes are centred, their names highlighted, and they no longer touch or cover the text around them", () => {
  it("the report's margin reset still exists, and every spacing rule of the panel outranks it (the bug: it did not)", () => {
    const reset = rules(report).find((r) => r.sels.includes(".msr dl") && /margin:\s*0/.test(r.body));
    expect(reset, "the reset this guards against").toBeTruthy();
    for (const [sel, against, want] of [
      [".mf-awr .mf-awr-row", ".msr dl", /margin:\s*12px 0 4px/], [".mf-awr .mf-awr-figs", ".msr dl", /margin:\s*14px 0 6px/],
      [".mf-awr .mf-awr-fig", ".msr figure", /margin:\s*12px 0 0/], [".mf-awr .mf-awr-note", ".msr p", /margin:\s*8px 0 0/],
      [".mf-awr .mf-awr-src", ".msr p", /margin:\s*8px 0 0/], [".mf-awr .mf-awr-how ul", ".msr ul", /padding-left:\s*18px/],
      ["section.mf-awr > h2", ".msr h2", /margin:\s*0 0 6px/],
    ] as const) {
      expect(find(aw, sel), sel).toMatch(want);
      expect(beats(sel, against), `${sel} must outrank ${against}`).toBe(true);
    }
    expect(beats(".mf-awr-row", ".msr dl")).toBe(false);   // the old selector, which lost
  });

  it("each box's name and figure are centred in it, names top-aligned across the row", () => {
    for (const box of [".mf-awr .mf-awr-row > div", ".mf-awr .mf-awr-figs > div"]) {
      const b = find(aw, box);
      expect(b).toMatch(/display:\s*flex/); expect(b).toMatch(/flex-direction:\s*column/); expect(b).toMatch(/align-items:\s*center/);
      expect(b).toMatch(/justify-content:\s*flex-start/); expect(b).toMatch(/text-align:\s*center/);
    }
  });

  it("each box's name is highlighted: a gold tag on the site's own gold tokens (light and dark), red for an unusual stretch", () => {
    for (const dt of [".mf-awr .mf-awr-row dt", ".mf-awr .mf-awr-figs dt"]) {
      const b = find(aw, dt);
      expect(b).toMatch(/color:\s*var\(--gold\)/); expect(b).toMatch(/background:\s*var\(--gold-soft\)/); expect(b).toMatch(/border-radius:\s*var\(--ui-r-pill\)/);
    }
    // task #660 J: still red, now the darker ink of the same red so the name reads at 4.5:1 or more
    expect(find(aw, ".mf-awr .mf-awr-row > div.u dt")).toMatch(/color:\s*var\(--band-lo-ink\)/);
    // the red figure of an unusual stretch is kept (the new dd rule sets no colour over it)
    expect(find(aw, ".mf-awr-row > div.u dd")).toMatch(/color:\s*var\(--band-lo\)/);
    expect(find(aw, ".mf-awr .mf-awr-row dd")).not.toMatch(/color/);
  });
});

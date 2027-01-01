// Task #733 (14 Dec 2026): "redesign the IPO page UI to visually match the existing Mutual Funds page UI". The IPO sheet now reads the /funds design
// values through the site's tokens (the surfaces, lines, text, accent, corners, type and hover colours /funds uses), keeps every hover and click rule the
// page had, and only the status colours keep the pack's own values. The /funds sheets themselves are not touched (scope716.test.tsx: no other file names
// .ipd; the pull request's diff names no /funds file). Would have caught: a pack hex surface coming back, a local corner override, a dropped hover rule.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "..");
const strip = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const css = strip(readFileSync(join(SRC, "ipoDashboard/ipo-dashboard.css"), "utf8"));
const sheet = (p: string) => strip(readFileSync(join(SRC, p), "utf8"));
/** the declarations of the first rule whose selector is exactly `sel` */
const rule = (text: string, sel: string) => {
  const i = text.indexOf(sel + " {");
  expect(i, sel).toBeGreaterThanOrEqual(0);
  return text.slice(i, text.indexOf("}", i));
};

describe("task #733: the IPO page reads the /funds design values", () => {
  it("surfaces, lines and text are the site tokens /funds paints with (s1 boxes, s2 nested strips, s3 table head, its row hover)", () => {
    const base = rule(css, ".ipd");
    for (const [k, v] of [["--ipd-panel", "var(--s1)"], ["--ipd-raise", "var(--s2)"], ["--ipd-thead", "var(--s3)"], ["--ipd-line", "var(--border)"], ["--ipd-line2", "var(--border-strong)"],
      ["--ipd-tx", "var(--text)"], ["--ipd-tx2", "var(--muted)"], ["--ipd-tx3", "var(--faint)"], ["--ipd-acc", "var(--btn-bg)"], ["--ipd-accTx", "var(--btn-fg)"],
      ["--ipd-hov", "color-mix(in srgb, var(--row-tint) 6%, var(--s1))"], ["--ipd-lineH", "var(--gold)"]]) expect(base, k).toContain(`${k}: ${v};`);
    // the same row hover and chip hover edge as the /funds table and quick screens
    expect(sheet("styles/mf341.css")).toContain("color-mix(in srgb, var(--row-tint) 6%, var(--s1))");
    expect(sheet("styles/mf341.css")).toMatch(/\.mf-list \.mf-freq-b:hover \{ border-color: var\(--gold\); \}/);
  });
  it("the theme blocks keep only the status colours: no surface, line or text is a hand-typed hex any more", () => {
    const blocks = [...css.matchAll(/:root[^{]*\.ipd \{([^}]*)\}/g)].map((m) => m[1]);
    expect(blocks.length).toBeGreaterThanOrEqual(3);
    const hexed = blocks.flatMap((b) => [...b.matchAll(/(--ipd-[\w-]+):\s*#/g)].map((m) => m[1]));
    expect(hexed.filter((k) => !/^--ipd-(pos|warn|neg|info|shine)/.test(k))).toEqual([]);
  });
  it("cards, the listings table and the head use the /funds card: 18px corners (--r-card), the frame line and the card shadow; no local corner override", () => {
    expect(sheet("styles/ui-tokens.css")).toMatch(/--r-card: 18px;/);
    expect(sheet("styles/ui-tokens.css")).toMatch(/--r-ctl: 12px;/);
    expect(rule(css, ".ipd .ipd-card")).toMatch(/background: var\(--ipd-card-bg\); border: 1px solid var\(--ipd-card-line\); border-radius: var\(--r-card\); box-shadow: var\(--ipd-card-sh\)/);
    expect(rule(css, ".ipd .ipd-tw")).toMatch(/border-radius: var\(--r-card\)/);
    expect(rule(css, ".ipd .ipd-main > .ipd-head")).toMatch(/padding: 14px 18px 16px; background: var\(--ipd-card-bg\)/);
    expect(css).not.toMatch(/--r-card:\s*\d/);   // the pack set 12, 11 and 9px card corners rule by rule
    expect([...css.matchAll(/--r-ctl:\s*(\d+)px/g)].map((m) => m[1]).every((n) => Number(n) <= 10)).toBe(true);   // only the thin bars keep their round ends
  });
  it("the bidding part is the /funds nested strip; the initials tile the /funds icon tile", () => {
    expect(rule(css, ".ipd .ipd-foot")).toMatch(/border: 1px solid var\(--ipd-line\);.*background: var\(--ipd-raise\); border-radius: var\(--r-ctl\)/);
    expect(rule(css, ".ipd .ipd-tile")).toContain("background: color-mix(in srgb, var(--gain) 16%, transparent); border: 1px solid color-mix(in srgb, var(--gain) 28%, transparent); color: var(--gain)");
    expect(sheet("styles/task468.css")).toMatch(/\.mf-ov468-ic \{[^}]*width: 36px; height: 36px; border-radius: var\(--r-ctl\)/);
  });
  it("the status tabs are the /funds switch (chosen = the text colour) at the bar's old 50px; quick filters the /funds chips (chosen = the action green)", () => {
    expect(rule(css, ".ipd .ipd-stabs")).toMatch(/gap: 0; padding: 0; overflow: hidden; border: 1px solid var\(--ipd-line2\); border-radius: var\(--r-ctl\)/);
    expect(rule(css, ".ipd .ipd-stab")).toMatch(/height: 48px;/);
    expect(rule(css, ".ipd .ipd-stab.is-on")).toMatch(/background: var\(--ui-on-bg\); color: var\(--ui-on-fg\)/);
    expect(rule(css, ".ipd .ipd-qc.is-on")).toMatch(/background: var\(--ipd-acc\)/);
    expect(sheet("styles/funds656.css")).toMatch(/\.mf-freq-b\[aria-pressed="true"\] \{ background: var\(--btn-bg\)/);
  });
  it("the search and drop-downs keep the /funds field look over the site's global dark field rule (s2 with the field line)", () => {
    expect(rule(css, ".ipd .ipd-flt__sel > .ipd-sel")).toContain("background-color: var(--ipd-panel); border-color: var(--ipd-line2);");
    expect(rule(css, ".ipd #ipd-q")).toContain("background-color: var(--ipd-panel); border-color: var(--ipd-line2);");
  });
  it("type: the /funds title (serif 32/500), section titles (serif, the h2 size), labels (12px capitals), figures (14/600, the bidding figure 20/700)", () => {
    expect(rule(css, ".ipd .ipd-h1")).toMatch(/font-family: var\(--font-serif\); font-size: var\(--fs-32\); font-weight: 500/);
    expect(rule(css, ".ipd .ipd-h2")).toMatch(/font-family: var\(--font-serif\); font-size: var\(--ui-fs-h2\); font-weight: 500/);
    expect(sheet("styles/task468.css")).toMatch(/\.mf-ov468-head h2 \{[^}]*var\(--ui-fs-h2\)[^}]*var\(--font-serif\)/);
    expect(rule(css, ".ipd .ipd-lbl")).toMatch(/font-size: var\(--fs-12\); font-weight: 700;.*text-transform: uppercase/);
    expect(rule(css, ".ipd .ipd-k")).toMatch(/font-size: var\(--fs-12\)/);
    expect(rule(css, ".ipd .ipd-v")).toMatch(/font-size: var\(--fs-14\); font-weight: 600/);
    expect(rule(css, ".ipd .ipd-foot__v")).toMatch(/font-size: var\(--fs-20\); font-weight: 700/);
  });
  it("every hover and click effect the page had is still there (only its colours follow /funds)", () => {
    expect(css).toMatch(/\.ipd \.ipd-ipc:hover, \.ipd \.ipd-ipc:has\(\.ipd-hit:focus-visible\) \{ transform: translateY\(-3px\)/);
    expect(css).toMatch(/\.ipd \.ipd-tip:hover \.ipd-tb, \.ipd \.ipd-tip:focus-within \.ipd-tb \{ display: block; \}/);
    expect(css).toMatch(/\.ipd \.ipd-qc:hover \{[^}]*transform: translateY\(-1px\)/);
    expect(css).toMatch(/\.ipd \.ipd-star:hover \{[^}]*transform: scale\(1\.1\)/);
    expect(css).toMatch(/\.ipd-tile \{ transform: rotate\(-6deg\) scale\(1\.06\)/);
    expect(css).toMatch(/\.ipd-go \{ opacity: 1; transform: none; \}/);
    expect(css).toMatch(/\.ipd \.ipd-lb:hover \.ipd-lb__tb, \.ipd \.ipd-lb:focus-visible \.ipd-lb__tb \{ display: block; \}/);
    expect(css).toMatch(/\.ipd \.ipd-t tbody tr:hover td, \.ipd \.ipd-t tbody tr\.is-hot td \{ background: var\(--ipd-hov\); \}/);
  });
});

// Task #735 (14 Dec 2026): "UI REDESIGN: CONCALL MONITOR PAGE — MATCH MUTUAL FUNDS DESIGN SYSTEM". Everything under the header island takes the /funds
// design values (set on .cdw-main and .cdw-modal only), while "The Concall Monitor header/navigation area is strictly off-limits ... must remain
// pixel-identical": the island keeps inheriting the pack's tokens from .cdw and every rule that draws it is byte for byte the rule of task #714 (the
// pull request proves the pixels: a diff of the header before and after in all four views). Would have caught: a token or rule change reaching the header,
// the /funds values set on .cdw itself (which the island inherits), a pack hex surface or corner coming back under the header, a dropped hover rule.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "..");
const strip = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const css = strip(readFileSync(join(SRC, "concallMonitor/deckwall.css"), "utf8"));
const sheet = (p: string) => strip(readFileSync(join(SRC, p), "utf8"));
const rule = (text: string, sel: string) => {
  const i = text.indexOf(sel + " {");
  expect(i, sel).toBeGreaterThanOrEqual(0);
  return text.slice(i, text.indexOf("}", i));
};

describe("task #735: the header island is untouched", () => {
  it("every rule that draws the header (the island, the three links, the call search) is byte for byte as before (task #714)", () => {
    const head = css.split("\n").filter((l) => /cdw-island|cdw-nav|cdw-search|cdw-input|#cdw-q/.test(l)).map((l) => l.trim()).join("\n");
    expect(head.split("\n").length).toBe(21);
    // the fingerprint of those 21 lines on main before this task; a change here must come with a new pixel diff of the header in all four views
    expect(createHash("sha1").update(head).digest("hex")).toBe("017401d32523c21934098d189ac6a03c83fb6507");
  });
  it("the island still inherits the pack's tokens and corners from .cdw; the /funds values sit on .cdw-main and .cdw-modal only", () => {
    expect(css).toMatch(/:root:not\(\[data-theme="light"\]\) \.cdw, :root\[data-theme="dark"\] \.cdw \{\s*--cdw-bg: #10251E;\s*--cdw-side: #0C1B16;/);
    expect(css).toMatch(/:root\[data-theme="light"\] \.cdw \{\s*--cdw-bg: #F3EFE4;\s*--cdw-side: #FFFDF8;/);
    expect(rule(css, "\n.cdw")).toMatch(/--r-card: 12px; --r-ctl: 8px;/);
    const mf = rule(css, ".cdw .cdw-main, .cdw .cdw-modal");
    for (const [k, v] of [["--cdw-panel", "var(--s1)"], ["--cdw-raise", "var(--s2)"], ["--cdw-line", "var(--border)"], ["--cdw-line2", "var(--border-strong)"], ["--cdw-tx", "var(--text)"],
      ["--cdw-tx2", "var(--muted)"], ["--cdw-acc", "var(--btn-bg)"], ["--cdw-hov", "color-mix(in srgb, var(--row-tint) 6%, var(--s1))"], ["--cdw-lineH", "var(--gold)"]]) expect(mf, k).toContain(`${k}: ${v};`);
    expect(mf).toMatch(/--r-card: 18px; --r-ctl: 12px;/);
    expect(mf).toContain("color: var(--cdw-tx);");   // the text colour is inherited as a computed value, so it is set again under the header
    // no rule outside those two blocks sets a /funds surface token on .cdw itself
    expect(css).not.toMatch(/(^|\n)\.cdw \{[^}]*var\(--s1\)/);
  });
  it("the page puts the island beside the content, not inside it, so the content's tokens cannot reach it", () => {
    const page = readFileSync(join(SRC, "concallMonitor/ConcallMonitorPage.tsx"), "utf8");
    const i = page.indexOf('<div className="cdw-island">'), m = page.indexOf('<div className="cdw-main">');
    expect(i).toBeGreaterThan(0);
    expect(m).toBeGreaterThan(i);
    expect(page.slice(i, m).match(/<div/g)?.length).toBe(page.slice(i, m).match(/<\/div>/g)?.length);   // the island is closed before the content opens
  });
});

describe("task #735: the content reads the /funds design values", () => {
  it("cards, the intro and the filter bar follow the /funds hierarchy (card, heading card, filter-bar box)", () => {
    expect(rule(css, ".cdw .cdw-card")).toMatch(/background: var\(--cdw-card-bg\); border: 1px solid var\(--cdw-card-line\); border-radius: var\(--r-card\); box-shadow: var\(--cdw-card-sh\)/);
    expect(rule(css, ".cdw .cdw-intro")).toMatch(/padding: 14px 18px 16px; background: var\(--cdw-card-bg\)/);
    expect(rule(css, ".cdw .cdw-filters")).toMatch(/padding: 14px 16px; background: var\(--cdw-panel\); border: 1px solid var\(--cdw-line\); border-radius: var\(--r-card\)/);
    expect(sheet("styles/filterbar656.css")).toMatch(/\.fbar \{[^}]*padding: 14px 16px; background: var\(--s1\); border: 1px solid var\(--border\); border-radius: var\(--r-card\)/);
  });
  it("controls: the pills are the /funds chips, Latest / Upcoming and the sort the /funds switch, the tile the /funds icon tile", () => {
    expect(rule(css, ".cdw .cdw-pill")).toMatch(/border: 1px solid var\(--cdw-line2\); background: var\(--cdw-panel\);.*font-size: var\(--fs-13\); font-weight: 600; color: var\(--cdw-tx\)/);
    expect(rule(css, ".cdw .cdw-pill.is-on")).toMatch(/background: var\(--cdw-acc\)/);
    expect(rule(css, ".cdw .cdw-seg button.is-on")).toMatch(/background: var\(--ui-on-bg\); color: var\(--ui-on-fg\)/);
    expect(rule(css, ".cdw .cdw-tile")).toContain("background: color-mix(in srgb, var(--gain) 16%, transparent)");
    expect(rule(css, ".cdw .cdw-badge")).toMatch(/height: 24px; padding: 0 10px;.*font-size: var\(--fs-12\); font-weight: 600/);
  });
  it("type: the /funds title (serif 32/500) and section titles (serif, the h2 size); company names 14/600; day labels the /funds label", () => {
    expect(css).toMatch(/\.cdw h1\.ui-title\.cdw-h1:not\(\.ui-title--read\):not\(\.ui-title--marketing\):not\(\.ui-title--x\) \{ font-family: var\(--font-serif\); font-size: var\(--fs-32\); font-weight: 500/);
    expect(rule(css, ".cdw .cdw-h2")).toMatch(/font-family: var\(--font-serif\); font-size: var\(--ui-fs-h2\); font-weight: 500/);
    expect(rule(css, ".cdw .cdw-name")).toMatch(/font-size: var\(--fs-14\); font-weight: 600/);
    expect(rule(css, ".cdw .cdw-day__label")).toMatch(/font-weight: 700; letter-spacing: \.06em; text-transform: uppercase; color: var\(--cdw-head\)/);
  });
  it("every hover and click effect of the cards, the day rows and the pills is still there (only its colours follow /funds)", () => {
    expect(css).toMatch(/\.cdw \.cdw-spot:hover, \.cdw \.cdw-spot:focus-visible \{ border-color: var\(--cdw-lineH\); transform: translateY\(-3px\)/);
    expect(css).toMatch(/\.cdw \.cdw-deck:hover, \.cdw \.cdw-deck:focus-visible \{ transform: translateY\(-3px\)/);
    expect(css).toMatch(/\.cdw \.cdw-deck:hover \.cdw-peek, \.cdw \.cdw-deck:focus-visible \.cdw-peek \{ transform: none; \}/);
    expect(css).toMatch(/\.cdw \.cdw-deck:hover \.cdw-slide__bar, \.cdw \.cdw-deck:focus-visible \.cdw-slide__bar \{ width: 8px; \}/);
    expect(css).toMatch(/\.cdw \.cdw-day:hover \.cdw-day__only, \.cdw \.cdw-day:focus-within \.cdw-day__only \{ opacity: 1; transform: none; \}/);
    expect(css).toMatch(/\.cdw \.cdw-pill:hover:not\(:disabled\) \{ color: var\(--cdw-tx\); border-color: var\(--cdw-lineH\); \}/);
    expect(css).toMatch(/\.cdw \.cdw-tip:hover \.cdw-tip__box, \.cdw \.cdw-tip:focus-within \.cdw-tip__box \{ display: block; \}/);
  });
});

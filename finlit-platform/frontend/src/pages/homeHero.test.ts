// Task #121 (13 Nov 2026): the landing hero as in the team's picture, and the "Quantify the market" line bigger than before (24px desktop, 16px phone).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

// Task #407 (26 Nov 2026): the landing page is now the go-live pack's markup (landing/GoLiveMarkup.tsx); its hero keeps #121's heading, paragraph
// and buttons, adds the short line for phones, and puts "Check a company you own" and "Updated after every market close · Information only,
// not investment advice." where the three ticks were.
const markup = readFileSync(join(__dirname, "..", "landing", "GoLiveMarkup.tsx"), "utf8");
const tsx = markup.slice(markup.indexOf('className="hh-top"'), markup.indexOf('id="platform"'));
const css = readFileSync(join(__dirname, "..", "styles", "human-home.css"), "utf8");
/** the font size the last rule for `.hh-strip` sets inside a media query that contains `media` (or outside any query when media is "") */
// task #310 F: the sizes are now the type tokens (var(--fs-28)), read as their px number
function stripSize(media: string): number {
  const re = media ? new RegExp(`@media \\([^)]*${media}[^)]*\\)\\s*\\{[^@]*?\\.hh-strip \\{[^}]*?font-size: (?:var\\(--fs-)?(\\d+)(?:px|\\))`, "g") : /^\.hh-strip \{[^}]*?font-size: (?:var\(--fs-)?(\d+)(?:px|\))/gm;
  const all = [...css.matchAll(re)].map((m) => Number(m[1]));
  return all[all.length - 1];
}

describe("landing hero (#121)", () => {
  it("has the picture's heading, paragraph, buttons and ticks", () => {
    expect(tsx).toContain("<h1 className=\"ui-title ui-title--marketing\" id=\"hh-title\">Research deeper<br /><em>Invest with clarity</em></h1>");   // 29 Nov pack, change 3
    expect(tsx).toContain("Explore statistical scoring models, customizable analytical tools, comprehensive company reports, sector insights and much more—all in one platform.");
    // 29 Nov pack, change 4: one Start free button. Task #542 item 15: its link and words come from `start`, which a visitor gets as
    // "Start free" and sign-up (a member gets "Go to dashboard"; rendered both ways in landing/golive542.test.tsx)
    expect(tsx).toMatch(/className="btn lg hh-go" href=\{start\.to\}>\{start\.label\} /);
    expect(markup).toContain('signedIn ? { to: "/dashboard", label: "Go to dashboard" } : { to: "/login?mode=signup", label: "Start free" }');
    expect(markup).toContain("signedIn = false }");
    expect(tsx).not.toContain("Explore the platform");
    expect(tsx).toContain("See a sample company report");
    for (const t of ["Check a company you own", "Updated after every market close"]) expect(tsx).toContain(t);
    expect(tsx).toContain("Updated after every market close · Information only · Not investment advice");   // task #599: no commas or full stops on the strip
  });
  it("drops the #118 pieces the picture does not have; the only 'free' is the 29 Nov pack's Start free button", () => {
    for (const gone of ["hh-feats", "hh-curve", "hh-swoosh", "Research with", "Explore every listed company"]) expect(tsx).not.toContain(gone);
    // "Start free" (29 Nov pack, change 1) is now the visitor label of `start` (task #542 item 15), so the hero itself writes no "free":
    // no "Free plan" or "free account" in the hero
    expect(tsx.match(/\bfree\b/gi) ?? []).toEqual([]);
    expect(markup.match(/label: "Start free"/g) ?? []).toHaveLength(1);
  });
  it("makes the Quantify line bigger than before on desktop and phone", () => {
    expect(stripSize("min-width: 1100px")).toBeGreaterThan(24);
    expect(stripSize("max-width: 760px")).toBeGreaterThan(16);
    expect(css).toMatch(/\.hh-strip em \{ font-style: normal;/);   // "Track what matters." upright, as in the picture
  });
  it("says in plain words what FinLit is, where a visitor and a search engine both read it (25 Dec 2026)", () => {
    expect(markup).toContain("FinLit, by FinLit Ventures, is an Indian stock and mutual fund research platform.");
  });
});

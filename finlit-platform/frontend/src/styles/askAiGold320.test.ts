import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

// Task #320 (22 Nov 2026): "make this box golden", the Ask FinLit AI button in the header bar; task #553 kept it golden in the one header. 26 Dec 2026 (the
// owner's rework of the menus: gold is left to the Gold plan's crown, the FinLit mark and the "new word" dot; and his rule of 22 Nov, "green for the main
// action button"): a member's Ask FinLit AI is the bar's one green button; a visitor's is a quiet outline beside the green Start free.
const css = readFileSync(join(__dirname, "flh.css"), "utf8");

describe("Ask FinLit AI in the header (task #320, then 26 Dec 2026)", () => {
  it("a member's is the bar's one filled button, in the menus' green; a visitor's is an outline, so Start free is the one filled button", () => {
    expect(css).toMatch(/\.flh \.flh-ai \{[^}]*border: 1px solid var\(--ailine\); background: none; color: var\(--ink\);/);
    expect(css).toContain(".flh .flh-ai.is-member { border: 0; background: var(--pri); color: var(--onpri); }");
    expect(css).toMatch(/\.flh a\.flh-free \{[^}]*background: var\(--pri\); color: var\(--onpri\);/);
    expect(css).not.toMatch(/--aibg|--aifill/);
    expect(readFileSync(join(__dirname, "ai-top.css"), "utf8")).not.toMatch(/\.ai-top \{/);   // the old button's rules went with the old header
    const ui = readFileSync(join(__dirname, "ui.css"), "utf8");
    expect(ui).toContain(".ui-btn--prism { background: linear-gradient(180deg, var(--gold-2), var(--gold-deep)); color: var(--ui-on-prism); }");   // Prism's own buttons stay gold
  });
});

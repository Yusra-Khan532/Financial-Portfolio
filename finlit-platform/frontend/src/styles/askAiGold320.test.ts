import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

// Task #320 (22 Nov 2026): "make this box golden", the Ask FinLit AI button in the header bar. Task #553 (HEADER-SPEC "Ask FinLit AI") restyles it in
// the one header (styles/flh.css): for a visitor a gold-tinted box with a gold edge and dark gold words; for a member the solid gold (dark: mint) fill.
const css = readFileSync(join(__dirname, "flh.css"), "utf8");

describe("Ask FinLit AI is golden (task #320)", () => {
  it("still golden in the one header (task #553): the visitor's gold tint and edge, the member's gold fill, in light and dark", () => {
    expect(css).toMatch(/\.flh \.flh-ai \{[^}]*border: 1px solid var\(--ailine\); background: var\(--aibg\); color: var\(--aiink\);/);
    expect(css).toContain(".flh .flh-ai.is-member { border: 0; background: var(--aifill); color: var(--aifillink); }");
    expect(css).toMatch(/--aibg: rgba\(201,162,78,\.14\); --ailine: rgba\(168,132,58,\.45\); --aiink: #6e5212; --aifill: #c9a24e;/);   // light: gold
    expect(css).toMatch(/--aibg: rgba\(212,178,106,\.12\); --ailine: rgba\(212,178,106,\.42\); --aiink: #ebd59f;/);                   // dark: gold
    expect(readFileSync(join(__dirname, "ai-top.css"), "utf8")).not.toMatch(/\.ai-top \{/);   // the old button's rules went with the old header
    const ui = readFileSync(join(__dirname, "ui.css"), "utf8");
    expect(ui).toContain(".ui-btn--prism { background: linear-gradient(180deg, var(--gold-2), var(--gold-deep)); color: var(--ui-on-prism); }");   // the same gold as Prism's buttons
  });
});

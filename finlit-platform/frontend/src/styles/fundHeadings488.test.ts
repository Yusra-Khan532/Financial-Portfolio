// Task #488 (team, Mutual funds page /funds: "darken these headings so they are visible as columns name and increase their size a bit").
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const read = (p: string) => readFileSync(join(process.cwd(), "src", p), "utf8");
const css = read("styles/task488.css").replace(/\/\*[\s\S]*?\*\//g, "");
const rule = (sel: string) => css.match(new RegExp(sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + " \\{([^}]*)\\}"))?.[1] ?? "";

describe("#488 the funds table's column names stand out", () => {
  it("the names are in the strongest text colour, semibold 12 px (task #542 R1; were faint or muted grey)", () => {
    const r = rule(":root .mf-list .mf-table thead th");
    expect(r).toMatch(/color: var\(--text\);/);
    expect(r).toMatch(/font-size: var\(--fs-12\);/);   // task #542 (R1): 12 px semibold, as every table heading
    expect(r).toMatch(/font-weight: 600;/);
  });
  it("the head is a band one step deeper than the rows, with a firm rule under it, the frozen Scheme heading and the gap between the rows included", () => {
    expect(rule(":root .mf-list .mf-table thead th")).toMatch(/background: var\(--s3\);[^]*border-bottom: 2px solid var\(--border-strong\);/);
    expect(rule(":root .mf-list .mf-table thead")).toMatch(/background: var\(--s3\);/);
    expect(rule(":root .mf-list .mf-table thead tr > th:first-child")).toMatch(/background: var\(--s3\);/);
  });
  it("the Returns and SIP returns group headings keep their own colours (the dark theme's grey th colour no longer wins), at the new size", () => {
    expect(rule(":root .mf-list .mf-table thead th.mf-retgrp")).toMatch(/color: var\(--gold\);/);
    expect(rule(":root .mf-list .mf-table thead th.mf-retgrp.mf-g-sip")).toMatch(/color: var\(--info, var\(--gold\)\);/);
  });
  it("every rule is scoped to the funds table (outranks :root:not([data-theme=light]) th) and the table loads the sheet; the fund screener is untouched", () => {
    for (const sel of css.match(/^[^{]+(?=\{)/gm) ?? []) expect(sel.trim().startsWith(":root .mf-list .mf-table"), sel).toBe(true);
    expect(read("mf/FundTable.tsx")).toContain('import "../styles/task488.css";');
    expect(css).not.toMatch(/mfs-/);
  });
});

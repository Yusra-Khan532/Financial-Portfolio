// @vitest-environment jsdom
// Task #501 (Query Builder redesign): the guide (what it is, five steps, an example, Hide / Show guide remembered), the structured "Add condition"
// builder (category, ratio, comparison incl. Between, value, live preview), condition counts on the example cards and baskets, and the Run button's states.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { CATEGORIES, conditionCount, conditionText, draftProblem, inCategory, type Ratio } from "../lib/query";
import { ConditionHelper, QbGuide } from "./QueryBuilder";

const r = (key: string, label: string, group: string, unit = "times"): Ratio => ({ key, label, group, groupLabel: group, unit, unitLabel: unit, better: "higher", names: [label], definition: `${label} means …`, example: `${label} > 15`, tier: "basic", locked: false } as unknown as Ratio);
const RATIOS = [r("pe", "P/E", "valuation"), r("roe", "ROE", "returns", "%"), r("mcap", "Market cap", "size", "Cr"), r("promoter", "Promoter holding", "ownership", "%")];
const page = readFileSync(join(process.cwd(), "src/pages/QueryBuilder.tsx"), "utf8");
afterEach(cleanup);
beforeEach(() => localStorage.clear());

describe("the guide: What Query builder does, and how to use it", () => {
  it("explains what it is, shows the five steps in order and the example, and Try this example hands the example to the page", () => {
    const onTry = vi.fn();
    render(<QbGuide onTry={onTry} />);
    fireEvent.click(screen.getByRole("button", { name: /Show guide/ }));
    expect(screen.getByRole("heading", { name: "What Query builder does, and how to use it" })).toBeTruthy();
    expect(document.body.textContent).toContain("Query builder allows you to find stocks by combining multiple financial conditions. Instead of manually checking hundreds of companies, define your requirements and let FinLit identify the matching companies.");
    const steps = [...document.querySelectorAll(".qb-steps li")].map((li) => li.querySelector("small")!.textContent);
    expect(steps).toEqual(["Start with an example or type a financial ratio.", "Add conditions such as Market Cap > 500 Cr, P/E < 15 or ROCE > 22%.", "Combine conditions using AND / OR.", "Click Run this query to see matching companies.", "Save your query as a basket to revisit it later."]);
    expect(document.querySelector(".qb-what-x code")!.textContent).toBe("Market cap > 500 Cr AND P/E < 15 AND ROCE > 22%");
    fireEvent.click(screen.getByRole("button", { name: "Try this example" }));
    expect(onTry).toHaveBeenCalledWith("Market cap > 500 Cr AND P/E < 15 AND ROCE > 22%");
  });
  it("is closed on a first visit (task #660, P12); Show guide opens it and the choice is remembered on the next visit", () => {
    render(<QbGuide onTry={vi.fn()} />);
    const t = screen.getByRole("button", { name: /Show guide/ });
    expect(t.getAttribute("aria-expanded")).toBe("false");
    expect(document.getElementById("qb-guide-b")!.hidden).toBe(true);
    fireEvent.click(t);
    expect(document.getElementById("qb-guide-b")!.hidden).toBe(false);
    cleanup();
    render(<QbGuide onTry={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: /Hide guide/ }));
    cleanup();
    render(<QbGuide onTry={vi.fn()} />);
    expect(screen.getByRole("button", { name: /Show guide/ })).toBeTruthy();
  });
});

describe("Add condition: a structured builder", () => {
  it("offers the five categories (and All ratios), filters the ratios by category, and adds the previewed line", () => {
    const onAdd = vi.fn();
    render(<ConditionHelper ratios={RATIOS} hasText onAdd={onAdd} onClose={vi.fn()} />);
    expect(CATEGORIES.map((c) => c.label)).toEqual(["Valuation", "Profitability", "Growth", "Financial health", "Ownership", "All ratios"]);
    const list = () => [...document.querySelectorAll("#qb-pick-list b")].map((b) => b.textContent);
    expect(list()).toEqual(["P/E"]);
    fireEvent.change(screen.getByRole("combobox", { name: "Category" }), { target: { value: "profitability" } });
    expect(list()).toEqual(["ROE"]);
    fireEvent.click(screen.getByRole("option", { name: /ROE/ }).querySelector("button")!);
    expect([...(screen.getByRole("combobox", { name: "How to compare" }) as HTMLSelectElement).options].map((o) => o.text)).toEqual(["Greater than", "At least", "Less than", "At most", "Equal to", "Not equal to", "Between"]);
    fireEvent.change(screen.getByRole("textbox", { name: "Value for ROE" }), { target: { value: "15" } });
    expect(document.querySelector(".qb-prev code")!.textContent).toBe("ROE > 15%");                     // the live preview
    fireEvent.click(screen.getByRole("button", { name: /Add condition/ }));
    expect(onAdd).toHaveBeenCalledWith("ROE > 15%", "AND");
  });
  it("Between writes the parser's BETWEEN … AND … form, and checks both numbers", () => {
    const onAdd = vi.fn();
    render(<ConditionHelper ratios={RATIOS} hasText={false} onAdd={onAdd} onClose={vi.fn()} />);
    fireEvent.click(screen.getByRole("option", { name: /P\/E/ }).querySelector("button")!);
    fireEvent.change(screen.getByRole("combobox", { name: "How to compare" }), { target: { value: "between" } });
    fireEvent.change(screen.getByRole("textbox", { name: "Lower value for P/E" }), { target: { value: "20" } });
    fireEvent.change(screen.getByRole("textbox", { name: "Upper value for P/E" }), { target: { value: "10" } });
    fireEvent.click(screen.getByRole("button", { name: /Add condition/ }));
    expect(onAdd).not.toHaveBeenCalled();
    expect(document.querySelector(".qb-prev")!.textContent).toBe("The second number must be at least the first (20).");
    fireEvent.change(screen.getByRole("textbox", { name: "Upper value for P/E" }), { target: { value: "30" } });
    fireEvent.click(screen.getByRole("button", { name: /Add condition/ }));
    expect(onAdd).toHaveBeenCalledWith("P/E BETWEEN 20 AND 30", "AND");
  });
  it("the helpers: Between text and problems, categories, and the count of conditions in a query", () => {
    const mcap = RATIOS[2];
    expect(conditionText({ ratio: mcap, op: "between", value: "500", value2: "2,000" })).toBe("Market cap BETWEEN 500 Cr AND 2000 Cr");
    expect(draftProblem({ ratio: mcap, op: "between", value: "500", value2: "" })).toBe("Type the upper number for Market cap.");
    expect(inCategory(RATIOS[3], "ownership")).toBe(true); expect(inCategory(RATIOS[2], "valuation")).toBe(false); expect(inCategory(RATIOS[2], "all")).toBe(true);
    expect(conditionCount("Size = large\nROE > 15")).toBe(2);
    expect(conditionCount("ROCE > 20\nSales growth 5 years > 12\nDebt to equity < 0.5")).toBe(3);
    expect(conditionCount("P/E < 15 AND (ROE >= 18 OR Dividend yield > 2)")).toBe(3);
    expect(conditionCount("ROE BETWEEN 15 AND 25\nP/B <= 3")).toBe(2);
  });
});

describe("the page: examples, Build your query, Run, save (source checks)", () => {
  it("examples: titled 'Start with an example' with its subtitle; each card fills the box (never runs it), shows its conditions and a selected state", () => {
    expect(page).toContain('<h2 id="qb-ex-h">Start with an example</h2><p className="qb-sub">Not sure what to search for? Choose a predefined strategy and customise it.</p>');
    expect(page).toMatch(/className=\{"qb-ex" \+ \(on \? " on" : ""\)\} aria-pressed=\{on\} onClick=\{\(\) => pickExample\(x\.query\)\}/);
    expect(page).toContain("{n} condition{n === 1 ? \"\" : \"s\"}");
    const pick = page.slice(page.indexOf("const loadExample"), page.indexOf("// ---- running"));
    expect(pick).not.toMatch(/run\(/);
  });
  it("Build your query: its title, subtitle and the two actions on the right; the character count sits inside the box at the bottom right", () => {
    expect(page).toContain('<label htmlFor="qb-text">Build your query</label>');
    expect(page).toContain("Define the financial conditions a company must meet.");
    expect(page).toMatch(/<Icon name="list" \/>Add condition<\/button>\s*<button className="btn" onClick=\{\(\) => openAll\(\)\}><Icon name="table" \/>Browse all ratios/);
    const box = page.slice(page.indexOf('<div className="qb-box">'), page.indexOf('<div className="qb-meta">'));
    expect(box).toContain('className="qb-count"');
  });
  it("Run this query says why it cannot run yet, and has busy and done states", () => {
    expect(page).toContain('"Add at least one condition to run."');
    expect(page).toMatch(/Fix the \$\{errors\.length === 1 \? "problem" : `\$\{errors\.length\} problems`\} above to run\./);
    expect(page).toContain('className={"qb-run" + (running ? " is-busy" : "") + (okFlash ? " is-ok" : "")}');
  });
  it("save: shown only after a run (or for an opened basket), with Basket name, Note (optional), Save as basket and View my baskets, and never a primary button", () => {
    const save = page.slice(page.indexOf("{(res || basket) && <section className=\"card qb-save\""), page.indexOf("<div ref={bksRef}"));
    expect(save.length).toBeGreaterThan(100);
    for (const t of ["Basket name", "Note (optional)", "Save as basket", "View my baskets"]) expect(save).toContain(t);
    expect(save).not.toContain("btn primary");
  });
});

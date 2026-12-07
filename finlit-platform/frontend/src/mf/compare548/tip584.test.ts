// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { TIP_LONG, quickTip, tipHtml } from "./ui";

// Task #584 (team, 7 Dec 2026, Compare mutual funds, the Quick take's "Highest health score" tip: "in the red box it is evident that bigger name mutual
// funds have issue kindly adjust the size of the box and make things uniform"). Before: each tip line was its own flex row with the figure kept on one
// line, in a box at most 300 px wide, so a long figure squeezed the fund name into a sliver ("ICICI Prudential Multi Asset Allocation" over 4 lines on
// "Smoothest ride"), and the ETF's "not counted" reason sat in the figure slot and ran about 550 px past the box. Measured live, 7 Dec 2026.

const WHY = "The score is not given for exchange-traded funds and index funds: they follow an index, so there is no manager's choice to score.";
const F = (short: string) => ({ short }) as never;
const SCORE = { title: "Highest health score", locked: false,
  order: [{ f: F("Parag Parikh Flexi Cap"), text: "62.7 of 100" }, { f: F("ICICI Prudential Multi Asset Allocation"), text: "61.0 of 100" }, { f: F("Parag Parikh Flexi Cap"), text: "58.9 of 100" }],
  missing: [{ f: F("SBI Nifty 50 ETF"), why: WHY }] };
const dom = (html: string) => { const d = document.createElement("div"); d.innerHTML = html; return d; };

describe("task #584: the compare page's hover tip keeps names whole and figures in one column", () => {
  it("the score card's tip: ranked schemes, then the scheme not counted on its own row, the reason on a full-width line (the bug: the reason was the figure)", () => {
    const lines = quickTip(SCORE)["data-tip"].split("\n");
    expect(lines).toEqual(["Highest health score", "1. Parag Parikh Flexi Cap\t62.7 of 100", "2. ICICI Prudential Multi Asset Allocation\t61.0 of 100",
      "3. Parag Parikh Flexi Cap\t58.9 of 100", "SBI Nifty 50 ETF\tnot counted", WHY]);
    expect(lines.some((l) => l.split("\t")[1] === WHY)).toBe(false);
  });

  it("a reason shared by schemes next to each other is said once; different reasons each follow their scheme; a locked card says so", () => {
    const two = quickTip({ ...SCORE, missing: [{ f: F("A ETF"), why: WHY }, { f: F("B Index"), why: WHY }, { f: F("C Fund"), why: "No score yet." }] })["data-tip"].split("\n").slice(4);
    expect(two).toEqual(["A ETF\tnot counted", "B Index\tnot counted", WHY, "C Fund\tnot counted", "No score yet."]);
    expect(quickTip({ ...SCORE, order: [], missing: [], locked: true })["data-tip"]).toBe("Highest health score\nThe Mutual Fund Score is part of the Gold plan");
  });

  it("all lines go in one grid: name and figure pairs, full-width notes, and a sentence-long value under its label, never in the figure column", () => {
    const d = dom(tipHtml(quickTip(SCORE)["data-tip"]));
    expect(d.querySelector("b.mfc-gt")?.textContent).toBe("Highest health score");
    const g = d.querySelectorAll(".mfc-tg");
    expect(g).toHaveLength(1);
    expect([...g[0].querySelectorAll(".mfc-tk:not(.mfc-tfull)")].map((e) => e.textContent)).toContain("2. ICICI Prudential Multi Asset Allocation");
    expect([...g[0].querySelectorAll(".mfc-tv")].map((e) => e.textContent)).toEqual(["62.7 of 100", "61.0 of 100", "58.9 of 100", "not counted"]);
    const note = g[0].querySelector(".mfc-tnote.mfc-tfull");
    expect(note?.textContent).toBe(WHY);
    expect(note?.previousElementSibling?.textContent).toBe("not counted");
    // any long value (not only this one) goes under its label
    const long = dom(tipHtml(`T\tLabel\t${"x".repeat(TIP_LONG + 1)}`.replace("T\t", "T\n")));
    expect(long.querySelector(".mfc-tv")).toBeNull();
    expect(long.querySelector(".mfc-tk.mfc-tfull")?.textContent).toBe("Label");
    expect(long.querySelector(".mfc-tlong.mfc-tfull")?.textContent).toBe("x".repeat(TIP_LONG + 1));
    // the longest figure on the page stays a figure
    expect(dom(tipHtml("T\n1. ICICI Prudential Multi Asset Allocation\t10.03% swing a year (3 years)")).querySelector(".mfc-tv")?.textContent).toBe("10.03% swing a year (3 years)");
    // text is escaped
    expect(dom(tipHtml("<i>x</i>\na<b\t1")).querySelector("i")).toBeNull();
    expect(tipHtml("Only a title")).toBe('<b class="mfc-gt">Only a title</b>');
  });

  it("the CSS: two columns (names take the rest, figures their own width, never wrapping), full-width lines, and a box that widens only for figures", () => {
    const css = readFileSync(resolve(__dirname, "../../styles/fundcompare548.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    const rule = (sel: string) => { for (const m of css.matchAll(/([^{}]*)\{([^{}]*)\}/g)) if (m[1].trim() === sel) return m[2]; return ""; };
    expect(rule(".mfc .mfc-gtip .mfc-tg")).toMatch(/display:\s*grid;\s*grid-template-columns:\s*minmax\(0,\s*1fr\)\s+max-content/);
    expect(rule(".mfc .mfc-gtip .mfc-tv")).toMatch(/white-space:\s*nowrap/);
    expect(rule(".mfc .mfc-gtip .mfc-tv")).toMatch(/text-align:\s*right/);
    expect(rule(".mfc .mfc-gtip .mfc-tk")).toMatch(/min-width:\s*0/);
    expect(rule(".mfc .mfc-gtip .mfc-tfull")).toMatch(/grid-column:\s*1\s*\/\s*-1/);
    const box = rule(".mfc .mfc-gtip");
    expect(box).toMatch(/width:\s*max-content/);
    expect(box).toMatch(/max-width:\s*min\(300px,\s*calc\(100vw - 16px\)\)/);   // never wider than a phone screen
    expect(rule(".mfc .mfc-gtip:has(.mfc-tv)")).toMatch(/max-width:\s*min\(460px,\s*calc\(100vw - 16px\)\)/);
    expect(rule(".mfc .mfc-gtip:has(.mfc-tv) .mfc-tg > .mfc-tnote")).toMatch(/contain:\s*inline-size/);   // a reason wraps; it never sets the width
  });
});

// Task #698 (Chinmay, 13 Dec 2026, /funds/compare): "give a dropdown for this so as to optimize space overall". Methodology and Common questions took
// two full columns under the comparison (336px on a desktop, 608px on a phone) on every visit. They now fold into one drop-down, closed on arrival, built
// as the Disclaimer drop-down under it (66px and 102px closed); opened, it shows the same two columns and every question as before.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const page = readFileSync(resolve(__dirname, "compare548/Page.tsx"), "utf8");
const css = readFileSync(resolve(__dirname, "../styles/fundcompare548.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const block = page.slice(page.indexOf('<details className="mfc-disc mfc-learnd">'), page.indexOf("</details>", page.indexOf('<details className="mfc-disc mfc-learnd">')));

describe("task #698: Methodology and Common questions in one drop-down", () => {
  it("is a drop-down, closed on arrival, with a title and a line saying what is inside", () => {
    expect(block).toContain('<details className="mfc-disc mfc-learnd">');
    expect(block).not.toMatch(/<details[^>]*\bopen\b/);                                  // closed on arrival
    expect(block).toContain("<b>Methodology and common questions</b>");
    expect(block).toContain("How the score, the data, the ₹100 chart and the ranks are worked out, and {FAQ.length} common questions answered.");
    expect(block).toContain("<Chev /></summary>");
  });
  it("holds the same two columns and every question, inside the drop-down only", () => {
    expect(block).toContain('<div className="mfc-hd"><h3>Methodology</h3></div>{METHOD.map(');
    expect(block).toContain('<div className="mfc-hd"><h3>Common questions</h3></div>{FAQ.map(');
    expect(page.match(/<h3>Methodology<\/h3>/g)).toHaveLength(1);                       // no second copy outside it
    expect(page).not.toContain('<div className="mfc-card mfc-learn">');
  });
  it("looks like the Disclaimer drop-down (same class), the columns lined up with its text, one column on a phone", () => {
    expect(page).toContain('<details className="mfc-disc" data-own-disc="">');            // the Disclaimer, unchanged
    expect(css).toContain(".mfc details.mfc-learnd { margin-top: 16px; }");
    expect(css).toContain(".mfc .mfc-learnd .mfc-learn { padding: 0 24px 16px calc(16px + 22px + 12px); }");
    expect(css).toMatch(/@media \(max-width: [^)]+\) \{[^@]*\.mfc \.mfc-learn, \.mfc \.mfc-dg \{ grid-template-columns: minmax\(0, 1fr\); \}\s*\.mfc \.mfc-learnd \.mfc-learn \{ padding: 0 12px 12px; \}/);
  });
});

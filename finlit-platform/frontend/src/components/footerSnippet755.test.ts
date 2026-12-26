// Task #755 (P5-B brand report, 17 Dec 2026): for the query "FinLit Ventures", Google showed the footer's legal line as the snippet of the home
// page and of its sitelinks (Plans, About, FinLit Learn), because it is the only text on those pages that starts with the query words. The line
// stays on every page; data-nosnippet only keeps it out of search snippets.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const layout = readFileSync(resolve(__dirname, "Layout.tsx"), "utf8");
const index = readFileSync(resolve(__dirname, "..", "..", "index.html"), "utf8");

describe("the footer's legal line and the home description", () => {
  it("shows the legal line in both footers and keeps it out of search snippets", () => {
    const lines = layout.match(/<span[^>]*>\{COMPANY\.disclaimer\} Market data may be delayed\./g) ?? [];
    expect(lines).toHaveLength(1);   // the full footer
    for (const l of lines) expect(l).toContain('data-nosnippet=""');
    // task #926: the landing page's footer has it as one small dropdown, all of it out of the snippets
    const drop = layout.match(/<details className="fx-dd"[^>]*>[\s\S]*?<\/details>/g) ?? [];
    expect(drop).toHaveLength(1);
    expect(drop[0]).toMatch(/^<details className="fx-dd" data-nosnippet="">/);
    for (const t of ["Information only · Not investment advice", "is not registered with SEBI or AMFI", "Market data may be delayed. Past performance does not indicate future results.", "subject to market risks"]) expect(drop[0]).toContain(t);
  });

  it("names FinLit Ventures first in the home description, within 160 characters", () => {
    const d = index.match(/<meta name="description" content="([^"]*)">/)![1];
    expect(d.startsWith("FinLit Ventures: financial statements")).toBe(true);
    expect(d.length).toBeLessThanOrEqual(160);
    expect(index).toContain(`<meta property="og:description" content="${d}">`);
  });
});

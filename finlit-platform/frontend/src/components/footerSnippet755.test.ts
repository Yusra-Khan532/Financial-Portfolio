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
    expect(lines).toHaveLength(2);
    for (const l of lines) expect(l).toContain('data-nosnippet=""');
  });

  it("names FinLit Ventures first in the home description, within 160 characters", () => {
    const d = index.match(/<meta name="description" content="([^"]*)">/)![1];
    expect(d.startsWith("FinLit Ventures: financial statements")).toBe(true);
    expect(d.length).toBeLessThanOrEqual(160);
    expect(index).toContain(`<meta property="og:description" content="${d}">`);
  });
});

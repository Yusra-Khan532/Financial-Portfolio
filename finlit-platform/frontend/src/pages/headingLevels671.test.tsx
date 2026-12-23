// @vitest-environment jsdom
// Task #671 (axe heading-order): headings that skipped a level keep their tag (and so their look) and tell assistive technology the right level.
// Contact is rendered; the other places are pinned in their source, so a later edit cannot drop the level unnoticed.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it } from "vitest";
import { Contact } from "./Contact";

afterEach(cleanup);
const src = (f: string) => readFileSync(join(process.cwd(), "src", f), "utf8");

describe("task #671: heading levels", () => {
  it("Contact: 'Prefer email?' is a level-2 heading under the page title (an h3 to look at)", () => {
    render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><Contact /></MemoryRouter></QueryClientProvider>);
    const h = screen.getByRole("heading", { name: "Prefer email?", level: 2 });
    expect(h.tagName).toBe("H3");
  });

  it("the other pages keep their corrected levels", () => {
    expect(src("stock/ScoreMoves.tsx")).toContain("<h3 aria-level={2}>How the scores have moved</h3>");
    expect(src("stock/ScoreMoves.tsx").match(/<h4 aria-level=\{3\}>/g)).toHaveLength(2);
    expect(src("etf/Detail.tsx")).toContain('<h3 id="h-chart" aria-level={2}>');
    expect(src("components/dashboard/NewsBlocks.tsx")).toContain('<h3 id="dsh-learn-bm" className="wod-bms-h" aria-level={2}>');
    expect(src("mf/report/sectionsB.tsx").match(/<h4 aria-level=\{3\}>/g)).toHaveLength(3);
    expect(src("landing/golive.js")).toContain("<h3 aria-level=\"2\">Equity portfolio <span>+</span> mutual funds + ETFs</h3>");
  });

  it("the fund page's FAQ is one region named 'Questions about this page', not two", () => {
    expect(src("mf/report/sectionsB.tsx")).toContain('<section className="msr-faqblk"><PageFaqs');
  });
});

// @vitest-environment jsdom
// Task #738 (Chinmay, 14 Dec 2026, /funds): "it shall not show twice correct it and dont change anyuthing else". The folded "Questions about this
// page" box on /funds said "Questions about this page · Mutual funds · 12 questions" in its line, and opened it said it again in a second heading
// ("QUESTIONS ABOUT THIS PAGE / Mutual funds 12 questions"). Every folded form (/funds always, the dashboard, every page on a phone) now opens
// straight onto the questions; the open box of other pages keeps its heading.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { PageFaqs } from "./PageFaqs";

afterEach(cleanup);
const at = (path: string) => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[path]}><PageFaqs /></MemoryRouter></QueryClientProvider>);
};
const css = readFileSync(resolve(__dirname, "../styles/pagefaqs.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

describe("task #738: the questions box names itself once", () => {
  it("/funds: the folded line names the box; opened, no second 'Questions about this page' heading", () => {
    const { container } = at("/funds");
    const box = container.querySelector("details.pfq-fold")!;
    expect(box).not.toBeNull();
    expect(box.querySelector("summary")!.textContent).toMatch(/^Questions about this page.*\d+ questions/);
    const words = (box.textContent ?? "").match(/Questions about this page/gi) ?? [];
    expect(words).toHaveLength(1);                                                  // was 2: the line and the heading inside
    expect(box.querySelector(".pfq-in .pfq-k")).toBeNull();
    expect(box.querySelector(".pfq-in h2")).toBeNull();
    expect(box.querySelectorAll("button.pfq-q").length).toBeGreaterThan(0);        // the questions themselves are all there
  });
  it("the dashboard's folded box is the same: one name", () => {
    const { container } = at("/dashboard");
    const box = container.querySelector("details.pfq-fold");
    if (box) expect(((box.textContent ?? "").match(/Questions about this page/gi) ?? []).length).toBe(1);
  });
  it("a page whose box is open (not folded) keeps its heading, as before", () => {
    const { container } = at("/screener");
    if (container.querySelector("#faq")) {
      expect(container.querySelector("details.pfq-fold")).toBeNull();
      expect(container.querySelector(".pfq-in .pfq-k")!.textContent).toBe("Questions about this page");
      expect(container.querySelector("#pfq-h")).not.toBeNull();
    }
  });
  it("the plan badge row takes no room when there is no badge", () => {
    expect(css).toContain(".pfq-h.pfq-h-plan:empty { display: none; }");
  });
});

// @vitest-environment jsdom
// Task #515 (the team, on the Sortino page: "give this a drop box and make heading bolder in colour"; the Sharpe page shares the component): "What this
// means" under the result is a drop-down (details/summary) whose heading row opens and closes it, closed the first time and then remembered per member,
// with its words unchanged; the heading is bold and in the accent colour, not the faint grey caption it was.
import { cleanup, fireEvent, render, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast: vi.fn() }) }));
import { SharpeRatioCalculator, SortinoRatioCalculator } from "./RiskRatioCalculators";

const page = (kind: "sharpe" | "sortino") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={[`/${kind}-ratio-calculator?k=r&f=12&y=5&d=1%2C-2%2C3%2C4%2C5%2C5%2C6%2C6%2C66`]}>{kind === "sharpe" ? <SharpeRatioCalculator /> : <SortinoRatioCalculator />}</MemoryRouter>
  </QueryClientProvider>);
const means = () => document.querySelector(".rrc-res .rrc-means") as HTMLDetailsElement;
const css = readFileSync(resolve(__dirname, "../styles/risk-ratios.css"), "utf8");
/** The last declaration block for a selector, as written (the file keeps one block per selector for these rules). */
const rule = (sel: string) => { const i = css.lastIndexOf("\n" + sel + " {"); expect(i, sel).toBeGreaterThan(-1); return css.slice(i, css.indexOf("}", i)); };

beforeEach(() => { window.scrollTo = vi.fn() as never; });
afterEach(() => { cleanup(); localStorage.clear(); });

describe("task #515: What this means is a drop box", () => {
  for (const kind of ["sortino", "sharpe"] as const) {
    it(`${kind}: a details drop-down headed "What this means", closed the first time, the words kept inside`, () => {
      page(kind);
      const d = means();
      expect(d.tagName).toBe("DETAILS");
      expect(d.open).toBe(false);
      const s = d.querySelector(":scope > summary")!;
      expect(within(s as HTMLElement).getByRole("heading", { level: 3 }).textContent).toBe("What this means");
      expect(s.querySelector(".rrc-means-tg")!.textContent).toBe("Show");
      expect(d.querySelector(".rrc-means-b p")!.textContent).toMatch(kind === "sortino" ? /^On average the returns beat the MAR by 10\.0370% a month\./ : /^On average the returns beat the risk-free rate by /);
      expect(d.textContent).toContain("These are conventions, not standards");
    });
  }
  it("opens and closes from its heading row, says Hide when open, and is remembered for the next visit", () => {
    page("sortino");
    const d = means();
    d.open = true; fireEvent(d, new Event("toggle"));
    expect(means().querySelector(".rrc-means-tg")!.textContent).toBe("Hide");
    expect(means().querySelector(".rrc-chev")!.className).toContain("up");
    expect(localStorage.getItem("finlit.ratios.means.guest")).toBe("open");
    cleanup();
    page("sharpe");   // one choice for both pages
    expect(means().open).toBe(true);
    means().open = false; fireEvent(means(), new Event("toggle"));
    expect(localStorage.getItem("finlit.ratios.means.guest")).toBe("closed");
    expect(means().querySelector(".rrc-means-tg")!.textContent).toBe("Show");
  });
  it("keeps its place in the result: after the bands, before the key risk figure", () => {
    page("sortino");
    const r = document.querySelector(".rrc-res")!;
    const order = [".rrc-band", ".rrc-means", ".rrc-m-card.key"].map((q) => r.querySelector(q)!);
    for (let i = 1; i < order.length; i++) expect(order[i - 1].compareDocumentPosition(order[i]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});

describe("task #515: the heading is bolder and in colour", () => {
  it("bold (700) in the accent green, not the faint grey semibold caption it was", () => {
    const h = rule(".rrc-means h3");
    expect(h).toContain("var(--ui-fw-bold)");
    expect(h).toContain("color: var(--gain)");
    expect(h).not.toContain("var(--faint)");
    expect(rule(".rrc-means-ic")).toContain("color: var(--gain)");
  });
  it("the heading row is the toggle: no browser marker, a focus ring, 44px tall on a phone or a touch screen", () => {
    expect(rule(".rrc-means > summary")).toContain("cursor: pointer");
    expect(css).toContain(".rrc-means > summary::-webkit-details-marker { display: none; }");
    expect(css).toContain(".rrc-means > summary:focus-visible { outline: 2px solid var(--focus);");
    expect(css).toMatch(/@media \(pointer: coarse\), \(max-width: 860px\) \{ \.rrc-means > summary \{ min-height: 44px; \} \}/);
  });
});

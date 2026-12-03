// @vitest-environment jsdom
// Task #485 (the team, 1 Dec 2026): "for this calcualator add a box at start what is it and how to use in". A box at the start of the Sharpe ratio
// calculator (and the Sortino page it shares its layout and tabs with) saying what the ratio is and how to use the calculator: before the calculator,
// open on the first visit, Hide remembered, in the ratio's own words, describing and never advising.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast: () => undefined }) }));
import { INTRO, SharpeRatioCalculator, SortinoRatioCalculator } from "./RiskRatioCalculators";

const page = (kind: "sharpe" | "sortino") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={[kind === "sharpe" ? "/sharpe-ratio-calculator?k=r&f=12&y=5&d=1%2C-2%2C3" : "/sortino-ratio-calculator"]}>
      {kind === "sharpe" ? <SharpeRatioCalculator /> : <SortinoRatioCalculator />}</MemoryRouter>
  </QueryClientProvider>);
const intro = () => screen.getByRole("region", { name: "What it is and how to use it" });

afterEach(() => { cleanup(); localStorage.clear(); });

describe("task #485: what it is and how to use it, at the start", () => {
  it("the Sharpe page opens with the box before the calculator: what the Sharpe ratio is, and five steps to use it", () => {
    page("sharpe");
    const box = intro();
    const calc = screen.getByRole("region", { name: "Calculator" });
    expect(box.compareDocumentPosition(calc) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();   // the box comes first
    expect(within(box).getByRole("heading", { name: "What is the Sharpe ratio?" })).toBeTruthy();
    expect(within(box).getByRole("heading", { name: "How to use it" })).toBeTruthy();
    const [what, how] = within(box).getAllByRole("list");
    expect(within(what).getAllByRole("listitem").map((li) => li.querySelector("b")!.textContent)).toEqual(["What it measures", "Every swing counts", "Reading the number", "A yearly figure", "Compare like with like"]);
    expect(within(how).getAllByRole("listitem").map((li) => li.querySelector("b")!.textContent)).toEqual(["Enter the returns", "Pick the frequency", "Set the risk-free rate", "Advanced options, if needed", "Calculate and read the result"]);
    expect(box.textContent).toContain("above the risk-free rate for each unit of volatility");
  });
  it("the Sortino page has the same box in its own words (MAR, downside, the divisor)", () => {
    page("sortino");
    const box = intro();
    expect(within(box).getByRole("heading", { name: "What is the Sortino ratio?" })).toBeTruthy();
    expect(box.textContent).toContain("minimum acceptable return (MAR)");
    expect(box.textContent).toContain("Only returns below the MAR count as risk");
    expect(box.textContent).toContain("Set the MAR");
    expect(box.textContent).toContain("only the periods below the MAR");
    expect(box.textContent).toContain("Calculate Sortino ratio");
  });
  it("is open the first time; Hide closes it and the page remembers, Show opens it again", () => {
    page("sharpe");
    const tg = within(intro()).getByRole("button", { name: "Hide" });
    expect(tg.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(tg);
    expect(within(intro()).queryByRole("heading", { name: "How to use it" })).toBeNull();
    expect(within(intro()).getByRole("button", { name: "Show" }).getAttribute("aria-expanded")).toBe("false");
    cleanup();
    page("sortino");                                                          // one choice for both ratio pages
    expect(within(intro()).getByRole("button", { name: "Show" })).toBeTruthy();
    fireEvent.click(within(intro()).getByRole("button", { name: "Show" }));
    expect(within(intro()).getByRole("heading", { name: "How to use it" })).toBeTruthy();
  });
  it("describes, never advises", () => {
    const words = JSON.stringify(INTRO).toLowerCase();
    for (const w of [" buy", " sell", " hold ", "target", " best", " avoid", "accumulate", " should "]) expect(words).not.toContain(w);
  });
});

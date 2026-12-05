// @vitest-environment jsdom
// The outlook page: choosing "Build your own growth model" puts the sliders first (right under the model cards), then the charts; "Our model" shows no sliders.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
vi.mock("../lib/ui", () => ({ useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }), TIER: { gold: { n: "Gold" }, silver: { n: "Silver" } } }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: { id: 1 } }) }));
vi.mock("../lib/demo", () => ({ DEMO: false }));
vi.mock("../components/Gate", () => ({ Gate: ({ children }: { children: React.ReactNode }) => <>{children}</>, TierChip: () => null, usePlanLocked: () => false }));
vi.mock("../components/OutlookPicker", () => ({ OutlookPicker: () => <section aria-label="picker" /> }));
vi.mock("../components/PageHeader", () => ({ PageHeader: () => <header /> }));
vi.mock("../charts/OutlookChart", () => ({ OutlookChart: () => <div data-testid="chart" />, buildSeries: () => [] }));
vi.mock("../lib/outlook", async (orig) => ({ ...(await orig<typeof import("../lib/outlook")>()), useOutlook: () => ({ data: undefined, isLoading: true, isFetching: true, error: null }) }));
import { OutlookPage } from "./Outlook";

afterEach(cleanup);
const open = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/outlook/RELIANCE"]}><Routes><Route path="/outlook/:symbol" element={<OutlookPage />} /></Routes></MemoryRouter></QueryClientProvider>);
const before = (a: Element, b: Element) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);

describe("outlook page, Build your own growth model", () => {
  // Task #147 (14 Nov 2026): "Build your own growth model" with the team's line, word for word, "in place of the content pre existing on the button".
  it("the second model card reads the team's title and line, the FinLit USP badge stays, and the old words are gone (task #147)", () => {
    open();
    const card = screen.getByRole("radio", { name: /Build your own growth model/ });
    expect(card.querySelector("b")!.textContent).toBe("Build your own growth modelFinLit USP");
    expect(card.querySelector("small")!.textContent).toBe("Take control of your growth assumptions. Customise company and sector CAGR inputs, experiment with margin trends, and evaluate how different assumptions impact future profit and revenue.");
    expect(document.body.textContent).not.toMatch(/Set your own model|Set the growth rate you expect for each input|Customise the weight of each input/);
  });
  it("shows no sliders with Our model", () => { open(); expect(screen.queryByRole("group", { name: /Expected growth rate of each input/ })).toBeNull(); expect(screen.queryByText(/Build your own growth model: assumptions/)).toBeNull(); });
  it("opens the assumptions full width right after the model cards and before the charts and the detail tabs (task #395)", () => {
    open();
    fireEvent.click(screen.getByRole("radio", { name: /Build your own growth model/ }));
    const assume = screen.getByRole("heading", { name: /Build your own growth model: assumptions/ }).closest("section")!;
    const cards = screen.getByRole("radiogroup", { name: /Estimation model/ });
    const charts = document.querySelector(".ol-charts")!, tabs = screen.getByRole("tablist", { name: /Details of the estimate/ });
    expect(before(cards, assume)).toBe(true); expect(before(assume, charts)).toBe(true); expect(before(assume, tabs)).toBe(true);
    expect(assume.contains(charts)).toBe(false); expect(document.querySelector(".ol-top, .ol-split")).toBeNull();   // no longer a column beside the charts
    expect(assume.querySelectorAll('input[type="range"]').length).toBe(0);                    // task #166: typed rates, no slider
    const groups = [...assume.querySelectorAll(".ol-asg")].map((g) => g.querySelector("h3")!.textContent);
    expect(groups).toEqual(["ARevenue assumptions", "BProfit assumptions"]);                 // A. Revenue, B. Profit
    expect(within(assume.querySelector(".ol-asg-revenue")! as HTMLElement).getAllByRole("textbox").length).toBe(6);
    expect(within(assume.querySelector(".ol-asg-profit")! as HTMLElement).getAllByRole("textbox").length).toBe(7);
    expect(assume.querySelectorAll(".ol-calc").length).toBe(2);                               // the combined yearly rate, marked as calculated
    expect(assume.textContent).toContain("Calculated · not editable");
  });
  it("folds the assumptions away and back without losing them", () => {
    open();
    fireEvent.click(screen.getByRole("radio", { name: /Build your own growth model/ }));
    const fold = screen.getByRole("button", { name: "Hide the assumptions" });
    expect(fold.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(fold);
    expect(document.getElementById("ol-as-body")!.hidden).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Show the assumptions" }));
    expect(document.getElementById("ol-as-body")!.hidden).toBe(false);
  });
  it("one model is selected at a time and the active one says so", () => {
    open();
    const [ours, own] = screen.getAllByRole("radio").filter((r) => /model/.test(r.textContent ?? ""));
    expect(ours.getAttribute("aria-checked")).toBe("true"); expect(own.getAttribute("aria-checked")).toBe("false");
    expect(ours.textContent).toContain("Active model"); expect(own.textContent).not.toContain("Active model");
    fireEvent.click(own);
    expect(ours.getAttribute("aria-checked")).toBe("false"); expect(own.getAttribute("aria-checked")).toBe("true");
    expect(own.textContent).toContain("Active model — your rates");
    expect(ours.textContent).toContain("Recommended");
  });
  it("numbers the steps: 1 Forecast period (three equal options) then 2 Estimation model", () => {
    open();
    const p = screen.getByRole("radiogroup", { name: /Forecast period/ }), m = screen.getByRole("radiogroup", { name: /Estimation model/ });
    expect(before(p, m)).toBe(true);
    expect(within(p).getAllByRole("radio").map((b) => b.textContent)).toEqual(["Short-term1 year", "Mid-term3 years", "Long-term5 years"]);
    expect(document.body.textContent).toContain("Estimating 1 year ahead");
    fireEvent.click(within(p).getByRole("radio", { name: /Long-term/ }));
    expect(document.body.textContent).toContain("Estimating 5 years ahead");
  });
  it("the two charts stand side by side in one row, Revenue first, with nothing to pick", () => {
    open();
    fireEvent.click(screen.getByRole("radio", { name: /Build your own growth model/ }));
    const charts = [...document.querySelectorAll(".ol-charts > section")].map((x) => x.querySelector("h2")?.textContent ?? "");
    expect(charts[0]).toMatch(/^Revenue: reported and estimate/); expect(charts[1]).toMatch(/^Profit: reported and estimate/);
    expect(screen.queryByRole("button", { name: /Adjust this chart with your rates/ })).toBeNull();
  });
  it("the methodology is three full-width panels and the old row of three is gone", () => {
    open();
    expect(document.querySelector(".ol-fold3")).toBeNull();
  });
});

// @vitest-environment jsdom
// Forecasting v2, part 4: the third choice "Statistical models (tested)" on /outlook/:symbol. The first two choices render as before; the third
// swaps both chart cards and the details tab for the tested estimate, with a Yearly | Quarterly switch per measure.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { FC_RELIANCE } from "../lib/__fixtures__/forecast2Reliance";

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
vi.mock("../lib/ui", () => ({ useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }), TIER: { gold: { n: "Gold" }, silver: { n: "Silver" } } }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: { id: 1 } }) }));
vi.mock("../lib/demo", () => ({ DEMO: false }));
vi.mock("../components/Gate", () => ({ Gate: ({ children }: { children: React.ReactNode }) => <>{children}</>, TierChip: () => null, usePlanLocked: () => false }));
vi.mock("../components/OutlookPicker", () => ({ OutlookPicker: () => <section aria-label="picker" /> }));
vi.mock("../components/PageHeader", () => ({ PageHeader: () => <header /> }));
vi.mock("../charts/OutlookChart", () => ({ OutlookChart: () => <div data-testid="chart" />, buildSeries: () => [] }));
vi.mock("../lib/outlook", async (orig) => ({ ...(await orig<typeof import("../lib/outlook")>()), useOutlook: () => ({ data: undefined, isLoading: true, isFetching: true, error: null }) }));
const asked: boolean[] = [];
vi.mock("../lib/forecast2", async (orig) => ({ ...(await orig<typeof import("../lib/forecast2")>()),
  useForecast: (_s: string, _st: unknown, enabled: boolean) => { asked.push(enabled); return enabled ? { data: FC_RELIANCE, isLoading: false, isFetching: false, error: null } : { data: undefined, isLoading: false, isFetching: false, error: null }; } }));
import { OutlookPage } from "./Outlook";

afterEach(cleanup);
const open = (url = "/outlook/RELIANCE") => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[url]}><Routes><Route path="/outlook/:symbol" element={<OutlookPage />} /></Routes></MemoryRouter></QueryClientProvider>);
const models = () => within(screen.getByRole("radiogroup", { name: /Estimation model/ })).getAllByRole("radio");

describe("Statistical models (tested): the third choice", () => {
  it("is a third card next to Our model and Build your own growth model, which read as before", () => {
    open();
    const [ours, own, st] = models();
    expect(models()).toHaveLength(3);
    expect(ours.querySelector("b")!.textContent).toBe("Our model"); expect(ours.textContent).toContain("Recommended"); expect(ours.textContent).toContain("Active model");
    expect(own.querySelector("b")!.textContent).toBe("Build your own growth modelFinLit USP");
    expect(st.querySelector("b")!.textContent).toBe("Statistical models (tested)");
    expect(st.getAttribute("aria-checked")).toBe("false");
    expect(st.closest(".ol-mcard")!.querySelector(".ol-mcard-i button")).not.toBeNull();   // its own (i) tip
    expect(document.querySelectorAll(".ol-charts > section.ol-chartcard:not(.ol-st-card)")).toHaveLength(2);   // Our model: the existing two chart cards
    expect(document.querySelector(".ol-st-card")).toBeNull();
    expect(asked.every((a) => a === false)).toBe(true);                                      // nothing asked of /api/forecast until it is chosen
  });
  it("swaps both chart cards for the tested estimate, revenue first, with a solid history and a dotted estimate", () => {
    open();
    fireEvent.click(screen.getByRole("radio", { name: /Statistical models \(tested\)/ }));
    expect(asked[asked.length - 1]).toBe(true);
    expect(document.querySelectorAll(".ol-charts > section.ol-chartcard:not(.ol-st-card)")).toHaveLength(0);
    const cards = [...document.querySelectorAll(".ol-charts > section.ol-st-card")];
    expect(cards).toHaveLength(2);
    expect(cards[0].querySelector("h2")!.textContent).toMatch(/^Revenue: reported and estimate/); expect(cards[1].querySelector("h2")!.textContent).toMatch(/^Profit: reported and estimate/);
    for (const c of cards) {
      expect(c.querySelector("path.ol-st-rep")!.getAttribute("stroke-dasharray")).toBeNull();
      expect(c.querySelector("path.ol-st-est")!.getAttribute("stroke-dasharray")).toBe("2 5");
      expect(c.querySelector("path.ol-st-est")!.getAttribute("stroke-linecap")).toBe("round");
    }
    expect(cards[1].textContent).toContain("so this estimate holds it flat");
    expect(document.body.textContent).toContain("Quarterly figures are estimated up to four quarters ahead");
  });
  it("follows the forecast period for yearly figures and switches a card to quarters", () => {
    open();
    fireEvent.click(screen.getByRole("radio", { name: /Statistical models \(tested\)/ }));
    const rev = () => document.querySelector(".ol-charts > section.ol-cc-revenue") as HTMLElement;
    expect(rev().querySelectorAll('circle[fill="var(--s1)"]').length).toBe(1 + 1);     // Short-term: FY27 only, plus the legend sample
    fireEvent.click(within(screen.getByRole("radiogroup", { name: /Forecast period/ })).getByRole("radio", { name: /Long-term/ }));
    expect(rev().querySelectorAll('circle[fill="var(--s1)"]').length).toBe(5 + 1);
    fireEvent.click(within(rev()).getByRole("radio", { name: "Quarterly" }));
    expect(rev().textContent).toContain("Forecast starts Dec 2026");
    expect(rev().querySelectorAll('circle[fill="var(--s1)"]').length).toBe(4 + 1);
    expect((document.querySelector(".ol-charts > section.ol-cc-profit") as HTMLElement).textContent).toContain("Forecast starts FY27");   // the other measure stays yearly
  });
  it("shows the details of the chosen measure in the tabs, sharing its switch", () => {
    open();
    fireEvent.click(screen.getByRole("radio", { name: /Statistical models \(tested\)/ }));
    const panel = document.getElementById("ol-panel")!;
    expect(panel.textContent).toContain("How accurate has this been");
    expect(panel.textContent).toContain("so this estimate holds it flat");
    fireEvent.click(within(panel).getByRole("radio", { name: "Quarterly" }));
    expect(panel.textContent).toContain("Profit, quarterly"); expect(panel.textContent).toContain("Ranges come from how estimates missed in FY25 to FY27 results.");
    expect((document.querySelector(".ol-charts > section.ol-cc-profit") as HTMLElement).textContent).toContain("Forecast starts Dec 2026");   // the card follows the tab
    fireEvent.click(screen.getByRole("tab", { name: /Revenue estimate/ }));
    expect(panel.textContent).toContain("Revenue, yearly");
    expect(panel.textContent).toContain("One year ahead: in past tests on 239 estimates from 82 large companies, half were within 6.5% of the reported figure");
  });
  it("goes back to the existing charts with Our model", () => {
    open();
    fireEvent.click(screen.getByRole("radio", { name: /Statistical models \(tested\)/ }));
    fireEvent.click(screen.getByRole("radio", { name: /Our model/ }));
    expect(document.querySelectorAll(".ol-charts > section.ol-chartcard:not(.ol-st-card)")).toHaveLength(2); expect(document.querySelector(".ol-st-card")).toBeNull();
    expect(document.body.textContent).toContain("The same yearly rate is applied to each forecast year.");
  });
});

describe("?model=stat (Forecast v2, part 6: the company report's \"Tested estimates\" link)", () => {
  it("opens on Statistical models (tested); any other value, or none, opens on Our model", () => {
    asked.length = 0;
    open("/outlook/RELIANCE?model=stat");
    expect(screen.getByRole("radio", { name: /Statistical models \(tested\)/ }).getAttribute("aria-checked")).toBe("true");
    expect(document.querySelectorAll(".ol-charts > section.ol-st-card")).toHaveLength(2);
    expect(asked.every((a) => a === true)).toBe(true);
    cleanup(); asked.length = 0;
    open("/outlook/RELIANCE?model=custom");
    expect(screen.getByRole("radio", { name: /Our model/ }).getAttribute("aria-checked")).toBe("true");
    expect(asked.every((a) => a === false)).toBe(true);
  });
});

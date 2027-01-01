// @vitest-environment jsdom
// Known issue "cz" (the owner's request of 15 Dec 2026): "the value are the same for all companies. Even changing the parameters, the value are remain
// the standard" and "profit and eps change nhi rha company wise and yearwise". Net profit was the latest year held flat, so profit and EPS were the same
// every year ahead (0% a year) for every company; and the parameters a reader can edit did not show on the estimate in the default mode. Now: yearly
// profit is the revenue estimate x the company's recent net margin (the server, finlit/forecast/models.py rev_margin), and editing a parameter switches
// "Estimate with" to where it shows, with a note. The fixture fcCZ-TCS.json is the backend's own build_response on TCS's public sections.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Forecast2 } from "../lib/forecast2";
import CZ from "./__fixtures__/fcCZ-TCS.json";
import OREV from "./__fixtures__/ol722-TCS-revenue-mid.json";
import OPROF from "./__fixtures__/ol722-TCS-profit-mid.json";
import { SWITCHED_ALL, SWITCHED_ALL_HERE, SWITCHED_OWN } from "./content";
import { buildStudio } from "./data";

const st = vi.hoisted(() => ({ fc: null as unknown }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
vi.mock("../lib/ui", () => ({ useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }), TIER: { gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: { id: 1 } }) }));
vi.mock("../lib/demo", () => ({ DEMO: false }));
vi.mock("../lib/features", () => ({ useFeature: () => false }));
vi.mock("../components/ScenarioPlanner", () => ({ ScenarioPlanner: ({ sym }: { sym: string }) => <section aria-label="Scenario planner">{sym}</section> }));
vi.mock("../components/CoLogo", () => ({ CoLogo: () => null }));
vi.mock("../lib/screener", () => ({ useUniverse: () => ({ data: { rows: [{ symbol: "TCS", name: "Tata Consultancy Services Ltd", cls_sector: "Information Technology", price: 3100, change_pct: 0.5, market_cap: 1100000, pe: 22.5, return_1y: -8 }] } }) }));
vi.mock("../components/SearchFilters", () => ({ useIndexFilter: () => ({ idx: { data: {} }, search: () => [] }) }));
vi.mock("../lib/forecast2", async (orig) => ({
  ...(await orig<typeof import("../lib/forecast2")>()),
  useForecast: (_sym: string, _s: unknown, enabled: boolean) => (enabled ? { data: st.fc, error: null, isLoading: false, isFetching: false } : { data: undefined, error: null, isLoading: false, isFetching: false }),
}));
vi.mock("../lib/outlook", async (orig) => ({
  ...(await orig<typeof import("../lib/outlook")>()),
  useOutlook: (_s: string, kind: string, _h: string, _v: unknown, enabled: boolean) => ({ data: enabled ? (kind === "revenue" ? OREV : OPROF) : undefined, isLoading: false, isFetching: false, error: null }),
}));
import { OutlookPage } from "../pages/Outlook";

const cz = CZ as unknown as Forecast2;
const open = (path = "/outlook/TCS") => render(
  <QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[path]}><Routes><Route path="/outlook/:symbol" element={<OutlookPage />} /></Routes></MemoryRouter></QueryClientProvider>);
const tile = (name: RegExp) => screen.getAllByRole("button").find((b) => b.classList.contains("fcs-mt") && name.test(b.textContent ?? ""))!;
const select = (label: string) => screen.getByLabelText(label) as HTMLSelectElement;
const mini = () => screen.getByRole("group", { name: "Your assumptions" });
beforeEach(() => { st.fc = structuredClone(CZ); });
afterEach(() => { cleanup(); });

describe("net profit and EPS move by year and by company (the server's revenue x margin)", () => {
  const s = buildStudio(cz);
  it("every year ahead has its own profit and EPS, rising with revenue, none equal to the latest year", () => {
    const np = s.est.map((r) => r.np!), eps = s.est.map((r) => r.eps!), latest = s.history[s.history.length - 1];
    expect(new Set(np).size).toBe(5); expect(new Set(eps).size).toBe(5);
    expect(np.every((v, i) => i === 0 || v > np[i - 1])).toBe(true);
    expect(np[0]).not.toBe(latest.np); expect(eps[0]).not.toBe(latest.eps);
    expect(s.est[0].np! / s.est[0].rev!).toBeCloseTo(s.est[4].np! / s.est[4].rev!, 6);     // one margin, on revenue's path
    expect(s.est.map((r) => r.mar!.toFixed(4))).toEqual(Array(5).fill(s.est[0].mar!.toFixed(4)));
  });
  it("net profit and EPS say what they follow, never a growth rate of their own (task #961, fix 11: three matching rates read as three forecasts)", () => {
    open(); fireEvent.change(select("Up to year"), { target: { value: "5" } });
    for (const t of [/^Net profit/, /^EPS/]) { expect(tile(t).textContent).not.toMatch(/% a year/); expect(tile(t).textContent).toMatch(/Follows the (revenue|net profit) forecast/); }
    expect(tile(/^Revenue/).textContent).toMatch(/\+\d+\.\d% a year over 5 years/);
    expect(tile(/^Net profit/).textContent).toContain("₹70,478 Cr"); expect(tile(/^EPS/).textContent).toContain("₹194.79");
  });
  it("the side panel says how net profit is made, and marks no single line as our estimate for it (revenue keeps its three)", () => {
    open(); fireEvent.click(tile(/^Net profit/));
    const panel = screen.getByRole("heading", { name: "How the estimate is built" }).closest(".fcs-panel") as HTMLElement;
    expect(panel.textContent).toContain("multiplies each year's revenue estimate by the company's median net margin over its latest three reported years");
    expect(panel.querySelectorAll(".fcs-in").length).toBe(0);
    expect(panel.textContent).toContain(cz.kinds.profit.annual.note!);
    fireEvent.click(tile(/^Revenue/));
    expect([...panel.querySelectorAll(".fcs-wrow")].filter((r) => r.querySelector(".fcs-in")).map((r) => r.querySelector(".fcs-wrow-l")!.childNodes[0].textContent)).toEqual(["Drift", "Damped trend", "Theta method"]);
  });
  it("a company without steady margins has no net profit forecast: the tile and the panel say why, and its assumptions start from the latest year's margin", () => {
    const why = "Not enough steady history to forecast this. The median net margin of the latest 3 reported years is -3.0% (zero or below), so revenue times that margin would give a loss for every year ahead.";
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const fc = structuredClone(CZ) as any;
    fc.kinds.profit.annual = { ...fc.kinds.profit.annual, available: false, reason: why, points: [], methods: undefined, pastError: null };
    fc.eps.annual = { ...fc.eps.annual, available: false, reason: `No EPS estimate, because there is no net profit estimate: ${why}`, points: [], methods: [], pastError: null };
    st.fc = fc; open();
    expect(tile(/^Net profit/).textContent).toContain(`No forecast: ${why}`); expect(tile(/^Net profit/).textContent).toContain("Not shown");
    fireEvent.click(tile(/^Net profit/));
    expect((screen.getByRole("heading", { name: "How the estimate is built" }).closest(".fcs-panel") as HTMLElement).textContent).toContain(why);
    expect(within(mini()).getAllByRole("spinbutton").length).toBe(3);
    expect(mini().textContent).toContain("Starts from the latest year");
  });
});

describe("editing a parameter shows its effect at once (the owner's decision: switch automatically)", () => {
  it("the assumption boxes are there in Our statistical model; typing one switches to Your assumptions with a note, and the tiles follow", () => {
    open(); fireEvent.change(select("Up to year"), { target: { value: "3" } });
    expect(select("Estimate with").value).toBe("model");
    expect(within(mini()).getAllByRole("spinbutton").length).toBe(3);
    fireEvent.change(within(mini()).getByLabelText("Revenue growth a year"), { target: { value: "10" } });
    expect(select("Estimate with").value).toBe("own");
    expect(screen.getByRole("status").textContent).toBe(SWITCHED_OWN);
    expect(tile(/^Revenue/).textContent).toContain(`₹${(267021 * 1.1 ** 3 / 100000).toFixed(2)} L Cr`);
    expect(screen.getByRole("heading", { name: /· your assumptions$/ })).toBeTruthy();
    fireEvent.change(select("Estimate with"), { target: { value: "model" } });              // choosing yourself clears the note
    expect(screen.queryByText(SWITCHED_OWN)).toBeNull();
  });
  it("picking a case from All five methods switches too", () => {
    open(); fireEvent.change(select("Estimate with"), { target: { value: "all" } });
    fireEvent.click(within(mini()).getByRole("button", { name: "Higher" }));
    expect(select("Estimate with").value).toBe("own"); expect(screen.getByText(SWITCHED_OWN)).toBeTruthy();
    expect(within(screen.getByRole("group", { name: "Case" })).getByRole("button", { name: "Higher" }).getAttribute("aria-pressed")).toBe("true");
  });
  it("typing key by key keeps what was typed: 1 then 12 is 12%, not 1.0% (the box used to write 1.0 back after the first key)", () => {
    open(); fireEvent.change(select("Estimate with"), { target: { value: "own" } });
    const g = screen.getByLabelText("Revenue growth a year") as HTMLInputElement;
    fireEvent.focus(g);
    fireEvent.change(g, { target: { value: "1" } }); expect(g.value).toBe("1");
    fireEvent.change(g, { target: { value: "12" } }); expect(g.value).toBe("12");
    fireEvent.change(select("Up to year"), { target: { value: "1" } });
    expect(tile(/^Revenue/).textContent).toContain("+12.0% a year");
    fireEvent.blur(g); expect((screen.getByLabelText("Revenue growth a year") as HTMLInputElement).value).toBe("12.0");
  });
  it("a rate typed in the FinLit growth model switches to All five methods, where its line is drawn, and says so there and at the top", () => {
    open();
    const box = screen.getAllByLabelText(/^Your rate for .*, percent a year$/)[0] as HTMLInputElement;
    fireEvent.focus(box); fireEvent.blur(box, { target: { value: "" } });                    // looking at a box without changing it switches nothing
    expect(select("Estimate with").value).toBe("model");
    fireEvent.change(box, { target: { value: "25" } }); fireEvent.blur(box, { target: { value: "25" } });
    expect(select("Estimate with").value).toBe("all");
    expect(screen.getByText(SWITCHED_ALL)).toBeTruthy();
    expect(screen.getByRole("status").textContent).toBe(SWITCHED_ALL_HERE);
    expect([...document.querySelectorAll(".fcs-lg")].map((b) => b.textContent)).toContain("FinLit growth model");   // its line is drawn (your rates after 0.4 s)
    expect(document.querySelectorAll(".fcs-ml").length).toBe(5);
  });
});

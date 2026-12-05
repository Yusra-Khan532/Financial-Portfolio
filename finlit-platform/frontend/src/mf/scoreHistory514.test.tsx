// @vitest-environment jsdom
// Task #514 ("in this the graph doesnt look nice we dont know what graph is it whrre are the grid lines when we hover over line it shall show some data"):
// the score-history chart under Fund Compare's score (and the older ScoreCompare card) is drawn by the NAV chart, with a title, grid lines on a fixed score
// scale, dates below, a hover / arrow-key read-out of each scheme's score and label, and each scheme's own colour and dash.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ routes: {} as Record<string, unknown> }));
vi.mock("../lib/api", async (orig) => ({
  ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async (path: string) => { const k = Object.keys(st.routes).find((r) => path.startsWith(r)); if (!k) throw new Error("no route " + path); return st.routes[k]; }),
}));
import { Lines } from "./ScoreCompare";
import { SERIES_STYLE } from "./FundChart";

const P = (date: string, final: number, label: string) => ({ date, final, label });
const HIST = { locked: false, series: {
  "mf:1": [P("2026-10-23", 62.1, "Average"), P("2026-10-30", 66.4, "Healthy"), P("2026-11-06", 65.6, "Healthy")],
  "mf:2": [P("2026-10-23", 59.8, "Average"), P("2026-10-30", 61.2, "Average"), P("2026-11-06", 59.6, "Average")],
  "mf:3": [] } };
const wrap = (ui: React.ReactNode) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
beforeEach(() => { st.routes = { "/api/mf/scores/history": HIST }; });
afterEach(cleanup);

describe("task #514: the score history says what it is, has grid lines and reads out on hover", () => {
  it("names the chart and says what it shows", async () => {
    wrap(<Lines codes={[1, 2, 3]} names={["Alpha", "Beta", "Gamma"]} />);
    expect(await screen.findByRole("heading", { level: 3, name: "Score over time" })).toBeTruthy();
    expect(screen.getByText(/Mutual Fund Score, 0 to 100, as stored every week/)).toBeTruthy();
    expect(screen.getByRole("img", { name: /^Score over time\./ })).toBeTruthy();
  });
  it("draws grid lines on a whole-step score scale (50 to 80 here) with dates below", async () => {
    const { container } = wrap(<Lines codes={[1, 2]} names={["Alpha", "Beta"]} />);
    await screen.findByText("Score over time");
    const labels = [...container.querySelectorAll("svg text")].map((t) => t.textContent);
    for (const v of ["50", "60", "70", "80"]) expect(labels).toContain(v);
    expect(container.querySelectorAll('svg line[stroke-dasharray="3 5"]').length).toBe(4);
    expect(labels.some((l) => /Oct|Nov/.test(l || ""))).toBe(true);
  });
  it("reads each scheme's score, label and date for the week under the pointer (here by the arrow keys)", async () => {
    wrap(<Lines codes={[1, 2]} names={["Alpha", "Beta"]} />);
    const g = await screen.findByRole("group", { name: /Score over time/ });
    fireEvent.keyDown(g, { key: "End" });
    expect(g.textContent).toContain("65.6 / 100 · Healthy");
    expect(g.textContent).toContain("59.6 / 100 · Average");
    fireEvent.keyDown(g, { key: "ArrowLeft" });
    expect(g.textContent).toContain("66.4 / 100 · Healthy");
    expect(g.textContent).toMatch(/30 Oct 2026/);
  });
  it("gives each scheme the page's colour and dash, keeps them when a scheme has no history, and names that scheme", async () => {
    const { container } = wrap(<Lines codes={[3, 1, 2]} names={["Gamma", "Alpha", "Beta"]} />);
    await screen.findByText("Score over time");
    const paths = [...container.querySelectorAll("svg path")];
    expect(paths.map((p) => p.getAttribute("stroke"))).toEqual([SERIES_STYLE[1].color, SERIES_STYLE[2].color]);
    expect(paths[1].getAttribute("stroke-dasharray")).toBe(SERIES_STYLE[2].dash);
    expect(screen.getByText("No score history yet: Gamma.")).toBeTruthy();
  });
  it("takes the colours a page passes in (the older compare card's)", async () => {
    const { container } = wrap(<Lines codes={[1, 2]} names={["Alpha", "Beta"]} heading="h4" styles={[{ color: "var(--gold)", dash: "" }, { color: "var(--k1)", dash: "" }]} />);
    expect(await screen.findByRole("heading", { level: 4, name: "Score over time" })).toBeTruthy();
    expect([...container.querySelectorAll("svg path")].map((p) => p.getAttribute("stroke"))).toEqual(["var(--gold)", "var(--k1)"]);
  });
  it("still says when there is not enough history", async () => {
    st.routes = { "/api/mf/scores/history": { locked: false, series: { "mf:1": [P("2026-10-23", 62.1, "Average")] } } };
    wrap(<Lines codes={[1]} names={["Alpha"]} />);
    expect(await screen.findByText(/not enough history yet/)).toBeTruthy();
  });
});

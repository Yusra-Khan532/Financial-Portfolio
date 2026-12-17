// @vitest-environment jsdom
// FinLit gauges page (/world/gauges; Global Desk Part 26, task #581, docs/WORLD.md D45-D48) and its reusable tile. Each gauge shows its label, figure,
// as-of date, "Computed by FinLit from <sources>", a link to its method and how it is computed with the latest day's inputs; a blank gauge shows a
// dash and the reason, never a figure; the gauges not built yet are listed with their reason; the tile's compact form (for Part 7) keeps only the
// figure, as-of, credit and method link. The figures here are made up for the test.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import type { ReactElement } from "react";
import { join } from "node:path";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { GaugeTile } from "../components/world/GaugeTile";
import { changeTone, gaugeChange, gaugeDate, gaugeValue, type Gauge, type GaugeBoard } from "../lib/gauges";
import { WorldGaugesPage } from "./WorldGauges";

const HEAD = { version: 1, cadence: "Every hour while New York trades", method: ["Each move is put in rupees.", "It describes what these prices did."],
  sources: [{ id: "yahoo-chart", name: "Yahoo Finance chart endpoint", attribution: "Source: Yahoo Finance.", url: "https://example.com/" }], sourceIds: ["yahoo-chart"] };
const G = (o: Partial<Gauge>): Gauge => ({ ...HEAD, id: "overnight_india", label: "Overnight India signal", line: "How India's shares traded in New York.",
  unit: "%", formula: "overnight_india@1", credit: "Computed by FinLit from Yahoo Finance chart endpoint", methodUrl: "/world/gauges#overnight_india",
  value: 0.39, asOf: "2026-12-04", change: null, prevDate: null, complete: true,
  explain: { rows: [["HDB (Financial services)", "US$ 28.20 → 28.63: +1.52% in rupees"]], sum: "0.3918 × (+1.06%) + 0.4839 × (−0.02%) = +0.39%",
    lines: ["US session of 4 Dec 2026"], value: 0.39, why: null }, ...o });
const BOARD: GaugeBoard = {
  gauges: [
    G({}),
    G({ id: "import_basket", label: "India import basket", unit: "index", formula: "import_basket@1", methodUrl: "/world/gauges#import_basket", value: 128.24,
      asOf: "2026-11-01", change: -2.5, prevDate: "2026-10-01", credit: "Computed by FinLit from World Bank Pink Sheet, UN Comtrade (public preview)" }),
    G({ id: "shipping_stress", label: "Shipping-lane stress", value: null, asOf: undefined, explain: undefined, methodUrl: "/world/gauges#shipping_stress",
      why: "No inputs stored yet: PortWatch did not answer." }),
  ],
  planned: [{ id: "policy_path", label: "Policy path", why: "Not built yet: its inputs have no reader in FinLit yet." }],
  disclaimer: "FinLit's gauges are worked out by FinLit. Information only, not investment advice.", ran: null, builtAt: "2026-12-07T02:00:00+00:00",
};
const data = vi.hoisted(() => ({ fail: false, urls: [] as string[] }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    data.urls.push(url);
    if (data.fail) throw new real.ApiError(503, { status: "updating" } as never);
    if (url === "/api/world/gauges") return BOARD;
    const day = url.includes("date=2026-12-03") ? "2026-12-03" : "2026-12-04";
    return { ...BOARD.gauges[0], history: [{ date: "2026-12-03", version: 1, value: -0.8 }, { date: "2026-12-04", version: 1, value: 0.39 }],
      day: { date: day, version: 1, value: day === "2026-12-03" ? -0.8 : 0.39, credit: "Computed by FinLit from Yahoo Finance chart endpoint", computedAt: "",
        sources: ["yahoo-chart"], explain: { rows: [["INDA", "−0.80% in rupees"]], sum: day === "2026-12-03" ? "1.0000 × (−0.80%) = −0.80%" : "= +0.39%", lines: [], value: 0, why: null } },
      disclaimer: BOARD.disclaimer };
  } };
});
afterEach(() => { cleanup(); data.fail = false; data.urls = []; });
Element.prototype.scrollIntoView = function () { /* jsdom has none */ };

const wrap = (el: ReactElement, path = "/world/gauges") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Routes><Route path="/world/gauges" element={el} /></Routes></MemoryRouter>
  </QueryClientProvider>);
// task #660 part R (24-i2): each gauge's name carries the shared i, so a heading's accessible name is "<name> i" (and its text "<name>i")
const named = (name: string) => (n: string) => [name, name + " i"].includes(n) || n === name.replace(/i$/, " i");
const tile = (name: string) => screen.getByRole("heading", { level: 3, name: named(name) }).closest("article")!;

describe("FinLit gauges page (task #581)", () => {
  it("is titled FinLit gauges and shows one tile per gauge with its figure, as-of date, credit line and method", async () => {
    wrap(<WorldGaugesPage />);
    expect(await screen.findByRole("heading", { level: 1, name: "FinLit gauges" })).toBeTruthy();
    const on = (await screen.findByRole("heading", { level: 3, name: named("Overnight India signal") })).closest("article")!;
    expect(within(on).getByText("+0.39%")).toBeTruthy();
    expect(within(on).getByText("4 Dec 2026")).toBeTruthy();
    expect(within(on).getByText("Computed by FinLit from Yahoo Finance chart endpoint")).toBeTruthy();
    expect(within(on).getByText("How it is computed")).toBeTruthy();
    expect(within(on).getByText("0.3918 × (+1.06%) + 0.4839 × (−0.02%) = +0.39%")).toBeTruthy();
    expect(on.id).toBe("overnight_india");   // the method link /world/gauges#overnight_india lands on it
    expect(screen.getByText(/2 of 3 have a figure now/)).toBeTruthy();
  });
  it("a monthly gauge is dated by its month and shows its change with an arrow and a word", async () => {
    wrap(<WorldGaugesPage />);
    const b = tile(await screen.findByText("India import basket").then((h) => h.textContent!));
    expect(within(b).getByText("128.24")).toBeTruthy();
    expect(within(b).getByText("Nov 2026")).toBeTruthy();
    expect(within(b).getByText("−2.50 since Oct 2026")).toBeTruthy();
    expect(within(b).getByText("Down:")).toBeTruthy();
  });
  it("a blank gauge shows a dash and the reason, never a figure", async () => {
    wrap(<WorldGaugesPage />);
    const s = tile(await screen.findByText("Shipping-lane stress").then((h) => h.textContent!));
    expect(within(s).getByText("—")).toBeTruthy();
    expect(within(s).getByText("No inputs stored yet: PortWatch did not answer.")).toBeTruthy();
    expect(within(s).getByText("No as-of date yet")).toBeTruthy();
  });
  it("lists the gauges not built yet with their reason, links the sources page and keeps the disclaimer", async () => {
    wrap(<WorldGaugesPage />);
    const c = (await screen.findByRole("heading", { level: 2, name: "Coming" })).closest("section")!;
    expect(within(c).getByText("Policy path")).toBeTruthy();
    expect(within(c).getByText(/no reader in FinLit yet/)).toBeTruthy();
    expect(screen.getAllByRole("link", { name: "Global Desk sources" }).some((a) => a.getAttribute("href") === "/world/sources")).toBe(true);
    expect(screen.getByText(/Information only, not investment advice/)).toBeTruthy();
  });
  it("opening the inputs loads the history, and a stored day can be worked out again", async () => {
    wrap(<WorldGaugesPage />);
    const on = tile(await screen.findByText("Overnight India signal").then((h) => h.textContent!));
    const det = on.querySelector("details")!;
    det.open = true;
    fireEvent(det, new Event("toggle"));
    const pick = await within(on).findByRole("combobox");
    expect(data.urls).toContain("/api/world/gauges/overnight_india");
    fireEvent.change(pick, { target: { value: "2026-12-03" } });
    expect(await within(on).findByText("1.0000 × (−0.80%) = −0.80%")).toBeTruthy();
    expect(data.urls).toContain("/api/world/gauges/overnight_india?date=2026-12-03");
    expect(within(on).getByRole("img").getAttribute("aria-label")).toContain("2 stored figures");
  });
  it("/world/gauges#<id> opens that gauge's inputs", async () => {
    wrap(<WorldGaugesPage />, "/world/gauges#overnight_india");
    const on = tile(await screen.findByText("Overnight India signal").then((h) => h.textContent!));
    expect(on.querySelector("details")!.open).toBe(true);
  });
  it("says so when the gauges cannot be loaded", async () => {
    data.fail = true;
    wrap(<WorldGaugesPage />);
    expect((await screen.findByRole("alert")).textContent).toContain("could not be loaded");
  });
});

describe("GaugeTile compact (reused by Part 7)", () => {
  it("keeps the figure, as-of, credit and a link to the method, and nothing else", () => {
    wrap(<GaugeTile g={G({})} compact level={3} />);
    const t = screen.getByRole("article");
    expect(within(t).getByText("+0.39%")).toBeTruthy();
    expect(within(t).getByText("Computed by FinLit from Yahoo Finance chart endpoint")).toBeTruthy();
    expect(within(t).getByRole("link", { name: "How it is computed" }).getAttribute("href")).toBe("/world/gauges#overnight_india");
    expect(t.querySelector("details")).toBeNull();
  });
});

describe("gauge wording (lib/gauges.ts)", () => {
  it("writes each figure in its own terms and dates a monthly gauge by its month", () => {
    const g = (id: string, unit: string) => ({ id, unit });
    expect(gaugeValue(g("overnight_india", "%"), 0.391)).toBe("+0.39%");
    expect(gaugeValue(g("adr_premium", "%"), -1.2)).toBe("−1.20%");
    expect(gaugeValue(g("dollar", "points"), 1.3)).toBe("+1.30 points");
    expect(gaugeValue(g("shipping_stress", "%"), 30.33)).toBe("30.3%");
    expect(gaugeValue(g("nifty_realised_vol", "% a year"), 16.78)).toBe("16.78% a year");
    expect(gaugeValue(g("import_basket", "index"), 1234.5)).toBe("1,234.50");
    expect(gaugeValue(g("import_basket", "index"), null)).toBe("—");
    expect(gaugeDate("2026-12-04")).toBe("4 Dec 2026");
    expect(gaugeDate("2026-11-01", true)).toBe("Nov 2026");
    expect(gaugeDate("bad")).toBe("");
    expect(gaugeChange(G({ id: "adr_premium", change: 0.59, prevDate: "2026-12-03" }))).toBe("+0.59 points since 3 Dec 2026");
    expect(gaugeChange(G({ change: null }))).toBeNull();
    expect([changeTone(0.1), changeTone(-0.1), changeTone(0), changeTone(null)]).toEqual(["up", "down", "flat", "flat"]);
  });
  it("the page, the tile and the styles say describe-only things and use the wd- prefix and the site's tokens", () => {
    const src = ["../components/world/GaugeTile.tsx", "./WorldGauges.tsx"].map((f) => readFileSync(join(__dirname, f), "utf8")).join("\n");
    expect(src).not.toMatch(/\b(buy|sell|accumulate|target price|multibagger|top pick)\b/i);
    const css = readFileSync(join(__dirname, "../styles/world.css"), "utf8");
    const part = css.slice(css.indexOf("/* Part 26"));
    expect(part.length).toBeGreaterThan(500);
    for (const m of part.matchAll(/^\.([\w-]+)/gm)) expect(m[1].startsWith("wd-")).toBe(true);
    expect(part).not.toMatch(/font-size:\s*\d/);
    expect(part).not.toMatch(/border-radius:\s*\d+px/);
  });
});

// Task #660 part R (24-i2): each gauge's title carries the shared i with one line on what it reads and what high and low mean.
describe("task #660 R: gauge i buttons", () => {
  it("every gauge title has the shared i", async () => {
    wrap(<WorldGaugesPage />);
    const h = await screen.findByRole("heading", { level: 3, name: named("Overnight India signal") });
    expect(within(h).getByRole("button", { name: "What is Overnight India signal?" })).toBeTruthy();
    expect(document.querySelectorAll(".wd-g-name").length).toBe(document.querySelectorAll(".wd-g-name button.info").length);
  });
});

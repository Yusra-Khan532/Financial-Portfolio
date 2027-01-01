// @vitest-environment jsdom
// Task #660 (G4): the main figures on the right of a title card: at 1280 px and wider only, a missing figure left out (never 0), a loading one keeps its room.
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { PageHeader } from "./PageHeader";
import { HeadFigures } from "./HeadFigures";
import { companiesFigures, count, dealFigures, etfFigures, flowFigures, macroFigures, prismFigures, screenerFigures, sipFigures, worldFigures, type Headline } from "../lib/headFigures";
import { statusFigures } from "../pages/Status";
import type { Flows } from "../lib/flows";

const width = (px: number) => vi.stubGlobal("matchMedia", (q: string) => ({ matches: px >= Number(/min-width: (\d+)px/.exec(q)?.[1] ?? 1e9), addEventListener() {}, removeEventListener() {} }));
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const vals = (f: { label: string; value: string | null | undefined }[]) => f.map((x) => `${x.label}: ${x.value}`);
const H: Headline = { listed: 5625, main: 4400, sme: 1180, prismFull: 4099, prismProvisional: 1396, prismAsOf: "2026-12-31" };

describe("the title card's figures (G4)", () => {
  it("are drawn from 1280 px, and nothing is added on a tablet or a phone", () => {
    const page = () => render(<MemoryRouter><PageHeader title="ETFs" figures={[{ label: "ETFs listed", value: "373" }]} /></MemoryRouter>);
    width(1279); page(); expect(screen.queryByTestId("head-figures")).toBeNull(); cleanup();
    width(1280); page(); expect(screen.getByTestId("head-figures").textContent).toBe("ETFs listed373");
  });
  it("leave a missing figure out, keep the room of one still loading, and draw nothing when there are none", () => {
    width(1440);
    render(<HeadFigures items={[{ label: "Gold", value: "26" }, { label: "Silver", value: null }, { label: "Equity", value: undefined }]} />);
    expect(screen.queryByText("Silver")).toBeNull();
    expect(screen.getByText("Equity").closest("div")!.getAttribute("aria-hidden")).toBe("true");
    cleanup(); render(<HeadFigures items={[{ label: "Gold", value: null }]} />); expect(screen.queryByTestId("head-figures")).toBeNull();
  });
  it("read the page's own data, each with its day or month", () => {
    const flows = { latest: { d: "2026-12-28", fii: { net: 1298.4 }, dii: { net: -442.1 }, combinedNet: 856.3 } } as unknown as Flows;
    expect(vals(flowFigures({ data: flows }))).toEqual(["FII, 28 Dec: +₹1,298 Cr", "DII, 28 Dec: −₹442 Cr", "Both together: +₹856 Cr"]);
    expect(flowFigures({ data: { latest: { ...flows.latest!, dii: null, combinedNet: null } } as Flows }).map((x) => x.value)).toEqual(["+₹1,298 Cr", null, null]);
    expect(vals(sipFigures({ data: { flows: { short: ["Oct", "Nov"], equity: [32993, 6929.26], equityAum: [1, 4099545.98], folios: [1, 289598432] } } }))).toEqual(["Into equity funds, Nov: ₹6,929 Cr", "Equity fund assets: ₹41.00 L Cr", "Folios, all funds: 28.96 Cr"]);
    expect(vals(macroFigures({ data: { cards: [{ key: "cpi", value: 6.17, unit: "%", period: "Nov 2026" }, { key: "gdp", value: 7.92, unit: "%", period: "Q2 FY27 (Jul-Sep 2026)" }, { key: "repo", value: null, unit: "%", period: "In force today" }] } })))
      .toEqual(["Inflation, Nov 2026: 6.17%", "GDP growth, Q2 FY27: 7.92%", "Repo rate, in force today: null"]);
    expect(vals(etfFigures({ data: { universe: 373, groups: [{ key: "gold", count: 26 }, { key: "equity", count: 272 }] } }))).toEqual(["ETFs listed: 373", "Gold: 26", "Silver: null", "Equity: 272"]);
    expect(vals(dealFigures({ data: { totals: { trades: 725, buyCr: 7144.74, sellCr: 7014.4 }, period: { days: 7 } } }))).toEqual(["Deals, last 7 days: 725", "Bought: ₹7,145 Cr", "Sold: ₹7,014 Cr"]);
    expect(vals(worldFigures({ data: { rows: [{ key: "sp500", last: 7331, d1: -0.84, asOf: "2026-12-30" }, { key: "nikkei", last: null, d1: null, asOf: null }] } }))).toEqual(["S&P 500, 30 Dec: −0.84%", "Shanghai: null", "Nikkei 225: null"]);
  });
  it("count companies and scores, and leave the boards out when they are not known", () => {
    expect(vals(screenerFigures({ data: H }))).toEqual(["Listed companies: 5,625", "Prism Fundamental, full: 4,099", "Prism Fundamental, provisional: 1,396"]);
    expect(vals(companiesFigures(5898, { data: { ...H, main: null, sme: null } }))).toEqual(["Companies listed: 5,898", "Main board: null", "SME: null"]);
    expect(vals(prismFigures({ data: H }))).toEqual(["Companies scored: 5,495", "Newest score: 31 Dec 2026"]);
    expect([count({}, () => 1), count({ isError: true }, () => 1), count({ data: 1 }, () => null), count({ data: 1 }, () => 0)]).toEqual([undefined, null, null, "0"]);
  });
  it("say how many services answer", () => {
    const c = (up: boolean | null) => ({ name: "x", up, goodPct: 100, checks: 100, checkedAt: "2026-12-31T23:42:00Z" });
    expect(statusFigures({ checks: [c(true), c(false), c(true)], allUp: false, note: null, asOf: "" }, false)[0].value).toBe("2 of 3");
    expect(statusFigures(undefined, true).map((x) => x.value)).toEqual([null, null]);
  });
});

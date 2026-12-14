// @vitest-environment jsdom
// Task #303 (developer file 15, the whole Discover section, version 3): one tab bar for the six ways (same links and paths), the names card only on the
// landing views, the Columns chooser kept per member, the Short-term trend column, Ready-made views / Sort / Columns as dropdowns on the count line, What to
// check as a dropdown on a theme page, the latest filings three then "Show all", the briefs and record sections closed until opened and kept open while
// the page redraws, the map's six steps, and the record's dates in local time (they read one day early in India).
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Board, BoardRow, Filing } from "../discovery/model";

const st = vi.hoisted(() => {
  process.env.TZ = "Asia/Kolkata";                    // the record's dates are checked in India's time zone (UTC+5:30), where the bug showed
  return { plan: "gold" };
});
const mk = (s: string, n: string, th: string, extra: Partial<BoardRow> = {}): BoardRow => ({ s, n, th, sec: [], st: "Operating", tone: 0.4, fc: 2, ev: {}, mac: "Industrials", sc: "Capital Goods",
  ind: "Aerospace & Defense", dd: "2026-11-05", pg: 30, grp: "aerospace-defense", ...extra });
const ROWS: BoardRow[] = [
  mk("BSHIELD", "Bharat Shield Ltd", "Defence & Aerospace", { ev: { order: 2 } }),
  mk("RADAR", "Radar Works Ltd", "Defence & Aerospace", { st: "Planned" }),
  mk("SOLARX", "Solar X Ltd", "Renewable Energy & Power", { mac: "Power", sc: "Power", ind: "Power", grp: null, ev: { capacity: 1 } }),
  mk("FORGE", "Forge Co Ltd", "Defence & Aerospace", { ind: "Electrical Equipment", grp: null, ev: { order: 1 } }),
];
const T = (name: string, n: number) => ({ name, label: name, short: name, broad: false, n, also: 0, news: { filings: 5, positive: 1, negative: 0 },
  verify: ["Look for order values and delivery dates.", "Check the share of defence revenue."], merged: [] as string[] });
const fil = (i: number): Filing => ({ s: "BSHIELD", n: "Bharat Shield Ltd", d: `2026-11-1${i}`, e: "order", el: "Order win", t: `Order number ${i}`, l: i === 1 ? "https://nsearchives.nseindia.com/o.pdf" : null });
const FEED = [1, 2, 3, 4, 5].map(fil);
const BOARD: Board = { updated: "2026-11-19T02:00:00", companies: 4, read: 4, days: 90, rows: ROWS, themes: [T("Defence & Aerospace", 3), T("Renewable Energy & Power", 1)],
  efil: { order: FEED }, thfil: { "Defence & Aerospace": FEED }, events: ["order"], eventsTracked: ["order"], caution: "A keyword mention by itself is not proof.", method: "How it is built." };
const UNI = { rows: [
  { symbol: "BSHIELD", name: "Bharat Shield Ltd", prism_final: 81, prism_label: "STRONG", prism_lt: "Uptrend", prism_st: "Uptrend", ret_3m: 5, market_cap: 40000 },
  { symbol: "RADAR", name: "Radar Works Ltd", prism_final: 52, prism_label: "AVERAGE", prism_lt: "Downtrend", prism_st: "Downtrend", ret_3m: -3, market_cap: 3000 },
  { symbol: "SOLARX", name: "Solar X Ltd", prism_final: null, prism_lt: null, prism_st: null, ret_3m: 1, market_cap: 120000 },
  { symbol: "FORGE", name: "Forge Co Ltd", prism_final: 70, prism_label: "HEALTHY", prism_lt: "Strong uptrend", prism_st: "Strong uptrend", ret_3m: 9, market_cap: 8000 }], as_of: "2026-11-19" };
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async (p: string) => {
    if (p === "/api/discovery/board") return JSON.parse(JSON.stringify(BOARD));
    if (p === "/api/screener/universe") return JSON.parse(JSON.stringify(UNI));
    if (p.startsWith("/api/discovery/feed")) return { days: 90, total: 5, filings: FEED };
    if (p.startsWith("/api/discovery/company?symbol=")) return { symbol: "BSHIELD", theme: "Defence & Aerospace", words: ["Radar"],
      passages: [{ t: "We won radar orders.", kind: "sentence", names: true, page: 7 }, { t: "Plants run full.", kind: "sentence", names: false, page: 9 }],
      document: { title: "IP", date: "2026-11-05", pages: 30, link: null, pagesKept: true }, filings: [] };
    if (p === "/api/rotation") return { date: "2026-11-14", rows: [{ name: "Aerospace & Defense", slug: "aerospace-defense", kind: "industry", corner: "ahead_gaining", corner_name: "Ahead and gaining", rank: 3, ranked: 37 }] };
    throw Object.assign(new Error("not stood in: " + p), { status: 503 });
  }) }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()),
  useUI: () => ({ plan: st.plan, has: (t: string) => (t === "gold" ? st.plan === "gold" : true), toast: () => undefined, upgrade: vi.fn() }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: { id: 7 } }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
import { DiscoveryPage } from "./Discovery";

let loc = "";
function Where() { const l = useLocation(); loc = l.pathname + l.search; return null; }
const show = async (path = "/discover") => {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Routes><Route path="/discover/*" element={<><DiscoveryPage /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>);
  await screen.findByRole("navigation", { name: "Discover views" });
};
const ddBtn = (name: RegExp | string) => screen.getAllByRole("button", { name }).find((b) => b.classList.contains("dbx-ddb"))!;
const dd = (name: RegExp | string) => { fireEvent.click(ddBtn(name)); return screen.getByRole("dialog"); };
beforeEach(() => { st.plan = "gold"; try { localStorage.clear(); } catch { /* none */ } });
afterEach(() => { cleanup(); });


describe("#303: theme and event pages", () => {
  it("What to check is a dropdown between 'Companies ↓' and 'Follow this theme', closed until opened, with the i note and the caution", async () => {
    await show("/discover/themes/defence-and-aerospace");
    const bar = document.querySelector(".dsc-dha")!;
    expect([...bar.querySelectorAll(":scope > button, :scope > .dbx-dd > button")].map((b) => b.textContent!.trim())).toEqual(["Companies ↓", "What to check", "☆ Follow this theme"]);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryByRole("heading", { name: /^What to check/ })).toBeNull();          // no longer a panel
    const d = dd(/^What to check/);
    expect(within(d).getAllByRole("listitem").map((li) => li.textContent)).toEqual(["Look for order values and delivery dates.", "Check the share of defence revenue."]);
    expect(d.textContent).toMatch(/Questions to answer from the company’s own documents before taking a theme mention at face value\./);
    expect(d.textContent).toMatch(/A theme word or a filing alone is not proof of real business\./);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(ddBtn(/^What to check/));
  });
  it("latest filings run full width: three lines (date · Kind · Company and headline · Open), then 'Show all N'; the same on an event page", async () => {
    for (const [p, h] of [["/discover/themes/defence-and-aerospace", "Latest filings in this theme"], ["/discover/changes/order", "Latest of these filings"]]) {
      cleanup(); await show(p);
      const box = screen.getByRole("heading", { name: h }).closest("section")!;
      expect(box.className).toMatch(/dw-feed/);
      const lis = box.querySelectorAll(":scope > ul.dw-fl > li");
      expect(lis).toHaveLength(3);
      expect([...lis[0].children].map((c) => c.className)).toEqual(["dw-fd", "dw-fe", "dw-ft", ""]);
      expect(lis[0].querySelector(".dw-ft")!.textContent).toBe("Bharat Shield Order number 1");
      expect(within(lis[0] as HTMLElement).getByRole("link", { name: /Open the filing/ }).getAttribute("href")).toBe("https://nsearchives.nseindia.com/o.pdf");
      expect(box.querySelector("details.dw-fmore summary")!.textContent).toMatch(/^Show all 5/);
      expect(box.querySelector(".dw-fn")!.textContent).toBe("5 newest");
    }
  });
  it("an open 'Show all' stays open while the list below is filtered", async () => {
    await show("/discover/themes/defence-and-aerospace");
    const det = document.querySelector<HTMLDetailsElement>("details.dw-fmore")!;
    det.open = true;
    fireEvent.click(within(dd(/^Stage/)).getByRole("option", { name: /^Operating/ }));
    expect(loc).toBe("/discover/themes/defence-and-aerospace?stage=Operating");
    expect(document.querySelector<HTMLDetailsElement>("details.dw-fmore")!.open).toBe(true);
  });
});

describe("#303: What changed", () => {
  it("the record table's and the stage table's first column are not shaded or pinned by the site-wide td:first-child rule", () => {
    const css = readFileSync(join(__dirname, "..", "discovery", "discover.css"), "utf8");
    expect(css).toMatch(/\.dsc-stg td:first-child, \.dsc-rec td:first-child \{ background: none; position: static; \}/);
  });
});


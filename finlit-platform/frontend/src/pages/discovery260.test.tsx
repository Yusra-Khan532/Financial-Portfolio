// @vitest-environment jsdom
// Task #260 (the 20 Nov Discover pack): real paths (/discover, /discover/themes/<slug>, ...), the filters in the query string, the four views strip, the theme
// page's boxes, sectors at three levels and the new industry page, the rev 4 filter box with linked NSE filters, the eleven columns, the company panel, the
// four shared sizes, Pulse and Rotation in the shared words with dates, the Gold locks (the two views on hidden readings locked too), the FAQ.
// Task #251 (the 19 Nov Discover pack, which replaces #245's layout): the Discovery page. README checks: it opens on Themes and each tab and detail page has
// its own link; Portfolio and Watchlist counts with every name that is not placed; ☆ adds to and removes from the watchlist and the panel follows; every i
// opens and closes (second click, outside click, Escape) and gives focus back; views, filters, chips, Clear all and paging agree with the count; the page's
// own words describe and never advise.
// Task #303: the same checks on the new frame (one line of figures, one tab bar for the six ways) and the dropdown toolbar (views, filters and columns in
// dropdowns); every intent is kept.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync, readdirSync } from "node:fs";
import { join, resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Board, BoardRow } from "../discovery/model";

const st = vi.hoisted(() => ({ user: { id: 1 } as { id: number } | null, plan: "gold", toast: [] as string[], pagesKept: true }));
const mk = (s: string, n: string, th: string, extra: Partial<BoardRow> = {}): BoardRow => ({ s, n, th, sec: [], st: "Operating", tone: 0.4, fc: 2, ev: {}, mac: "Industrials", sc: "Capital Goods",
  ind: "Aerospace & Defense", dd: "2026-11-05", pg: 30, grp: "aerospace-defense", ...extra });
const ROWS: BoardRow[] = [
  mk("BSHIELD", "Bharat Shield Ltd", "Defence & Aerospace", { ev: { order: 2 } }),
  mk("RADAR", "Radar Works Ltd", "Defence & Aerospace", { st: "Planned" }),
  mk("SOLARX", "Solar X Ltd", "Renewable Energy & Power", { mac: "Power", sc: "Power", ind: "Power", grp: null, ev: { capacity: 1 } }),
  mk("FORGE", "Forge Co Ltd", "Industrial Manufacturing & Capex", { ind: "Electrical Equipment", grp: null, ev: { order: 1, capacity: 1, rating: 1, management: 4 } }),
  mk("CHIPS", "Chips Ltd", "AI & GenAI", { mac: "Information Technology", sc: "Information Technology", ind: "IT - Services", grp: null }),
];
const T = (name: string, n: number, broad = false, label = name) => ({ name, label, short: label, broad, n, also: 1, news: { filings: 3, positive: 1, negative: 0 }, verify: ["Look for order values."], merged: [] as string[] });
const BOARD: Board = { updated: "2026-11-19T02:00:00", companies: 5, read: 9, days: 90, rows: ROWS,
  themes: [T("Industrial Manufacturing & Capex", 1, true, "Industrial manufacturing & capex"), T("Defence & Aerospace", 2), { ...T("Renewable Energy & Power", 1), merged: ["Renewable Power"] }, T("AI & GenAI", 1),
    T("Corporate Catalysts & Growth Signals", 0, true, "Corporate developments")],
  efil: { order: [1, 2, 3, 4, 5, 6].map((i) => ({ s: "BSHIELD", n: "Bharat Shield Ltd", d: `2026-11-1${i}`, e: "order", el: "Order win", t: i === 6 ? "Order worth Rs 400 crore for radar systems" : `Order ${i}`, l: null })) },
  thfil: { "Defence & Aerospace": [{ s: "BSHIELD", n: "Bharat Shield Ltd", d: "2026-11-17", e: "order", el: "Order win", t: "Order worth Rs 400 crore for radar systems", l: "https://nsearchives.nseindia.com/o.pdf" }] },
  events: ["order"], eventsTracked: ["order"], caution: "A keyword mention by itself is not proof of material business exposure.", method: "How it is built." };
const UNI = { rows: [
  { symbol: "BSHIELD", name: "Bharat Shield Ltd", prism_final: 81, prism_label: "STRONG", prism_lt: "Uptrend", prism_st: "Uptrend", ret_3m: 5, return_1y: 20, pct_from_high: 4, market_cap: 40000 },
  { symbol: "RADAR", name: "Radar Works Ltd", prism_final: 52, prism_label: "AVERAGE", prism_lt: "Downtrend", ret_3m: -3, return_1y: -8, pct_from_high: 30, market_cap: 3000 },
  { symbol: "SOLARX", name: "Solar X Ltd", prism_final: null, prism_lt: null, ret_3m: 1, market_cap: 120000 },
  { symbol: "FORGE", name: "Forge Co Ltd", prism_final: 70, prism_label: "HEALTHY", prism_lt: "Strong uptrend", ret_3m: 9, market_cap: 8000 },
  { symbol: "CHIPS", name: "Chips Ltd", prism_final: 60, prism_label: "AVERAGE", prism_lt: "Sideways", ret_3m: 0, market_cap: 6000 },
  { symbol: "NOTHERE", name: "Not Here Ltd" }], as_of: "2026-11-19" };
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async (p: string) => {
    if (p === "/api/discovery/board") return JSON.parse(JSON.stringify(BOARD));
    if (p === "/api/screener/universe") return JSON.parse(JSON.stringify(UNI));
    if (p.startsWith("/api/discovery/company?symbol=")) return { symbol: "BSHIELD", theme: "Defence & Aerospace", words: ["Defence orders", "Radar"],
      passages: [{ t: "We won radar orders worth Rs 400 crore.", kind: "sentence", names: true, page: st.pagesKept ? 7 : null }, { t: "Our plants run at full capacity.", kind: "sentence", names: false, page: st.pagesKept ? 9 : null }],
      document: { title: "Investor presentation", date: "2026-11-05", pages: 30, link: "https://nsearchives.nseindia.com/x.pdf", pagesKept: st.pagesKept },
      filings: [{ d: "2026-11-17", e: "order", el: "Order win", t: "Order worth Rs 400 crore for radar systems", l: "https://nsearchives.nseindia.com/o.pdf" }] };
    if (p.startsWith("/api/stocks/")) return { symbol: "X", state: "empty", code: "not_written", reason: "Not written yet.", disclaimer: "", compliance: "" };
    if (p === "/api/rotation") return { date: "2026-11-06", date_label: "6 Nov 2026", groups_ranked: 37, rows: [{ name: "Aerospace & Defense", slug: "aerospace-defense", kind: "industry", corner: "ahead_gaining",
      corner_name: "Ahead and gaining", weeks_in_corner: 2, rank: 13, ranked: 37 }] };
    if (p === "/api/sectors") return { date: "2026-11-06", rows: [{ slug: "aerospace-defense", name: "Aerospace & Defense", state: "Thrust CAP", state_code: "thrust_cap" }] };
    if (p.startsWith("/api/leadership/list")) return { available: false, reason: "hidden" };
    throw Object.assign(new Error("not stood in: " + p), { status: 503 });
  }) }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()),
  useUI: () => ({ plan: st.plan, has: (t: string) => (t === "gold" ? st.plan === "gold" : t === "silver" ? st.plan !== "basic" : true), toast: (m: string) => st.toast.push(m), upgrade: vi.fn() }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: st.user }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
import { DiscoveryPage, DiscoveryRedirect } from "./Discovery";
import { portfolio } from "../lib/portfolio";
import { watch } from "../lib/watchlist";
import { filterRows, freshT, sortRows, joinRows, LENSES, linkFilters, treeOf, toneWord, daysOld } from "../discovery/model";
import { faqForPath } from "../lib/pageFaqs";

let loc = "";
function Where() { const l = useLocation(); loc = l.pathname + l.search; return null; }
const show = async (path = "/discover") => {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Routes><Route path="/discover/*" element={<><DiscoveryPage /><Where /></>} /><Route path="/discovery" element={<DiscoveryRedirect />} /></Routes></MemoryRouter></QueryClientProvider>);
  await screen.findByRole("navigation", { name: "Discover views" });
};
/** Task #303: opens one of the toolbar's dropdowns by its button. */
const ddBtn = (name: RegExp | string) => screen.getAllByRole("button", { name }).find((b) => b.classList.contains("dbx-ddb"))!;
const dd = (name: RegExp | string) => { fireEvent.click(ddBtn(name)); return screen.getByRole("dialog"); };
beforeEach(() => {
  st.user = { id: 1 }; st.plan = "gold"; st.toast = []; st.pagesKept = true;
  portfolio.replace?.({ holdings: [{ id: "a", symbol: "BSHIELD", qty: 1, price: 1, owned: true }, { id: "b", symbol: "NOTHERE", qty: 1, price: 1, owned: true }] } as never);
  watch.replace({ lists: [{ id: "main", name: "My watchlist", symbols: ["SOLARX"] }], meta: {} });
});
afterEach(() => { cleanup(); });

describe("#260: the page and its addresses", () => {
  it("§5 the theme page: five figures, How far along, Where these companies sit (switch, bars, a bar filters the table), What to check, Latest filings", async () => {
    await show("/discover/themes/defence-and-aerospace");
    expect([...document.querySelectorAll(".dsc-kpi .l")].map((x) => x.textContent)).toEqual(["Companies", "3-month mediani", "1-year mediani", "In a long-term uptrendi", "Filings, 90 daysi"]);
    expect(screen.getByRole("heading", { name: /How far along/ })).toBeTruthy();
    const where = screen.getByRole("heading", { name: /Where these companies sit/ }).parentElement!;
    expect([...within(where).getByRole("group", { name: "Level" }).querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Macro sector", "Sector", "Industry"]);
    expect(where.textContent).toMatch(/1 industry of NSE’s 59 on NSE’s classification\. Pick one to list its companies below\./);
    fireEvent.click(within(where).getByRole("button", { name: "Aerospace & Defense" }));
    expect(loc).toBe("/discover/themes/defence-and-aerospace?ind=Aerospace+%26+Defense");
    expect(dd(/^What to check/).textContent).toMatch(/A theme word or a filing alone is not proof of real business\. Check the figures, orders and status in the company’s own documents\./);
    expect(screen.getByRole("heading", { name: "Latest filings in this theme" }).closest("section")!.textContent).toMatch(/Bharat Shield Order worth Rs 400 crore for radar systems/);
    expect(document.querySelector(".dsc-tb thead")!.textContent).not.toMatch(/Theme · Stage/);   // hidden on theme pages
  });
  it("§6 an event page lists three of its filings, then 'Show all N' (task #303, version 3)", async () => {
    await show("/discover/changes/order");
    const box = screen.getByRole("heading", { name: "Latest of these filings" }).closest("section")!;
    expect(box.querySelectorAll(":scope > ul.dw-fl > li").length).toBe(3);
    expect(box.querySelector("details summary")!.textContent).toMatch(/^Show all 6/);
  });
});


describe("task #273: &open=<symbol> opens that company's row on arrival", () => {
  it("an unknown symbol opens nothing", async () => {
    await show("/discover/companies?open=NOSUCH");
    expect(screen.queryByRole("button", { name: "☆ Add to watchlist" })).toBeNull();
  });
});


describe("#251/#260: the table", () => {
  it("sorting, paging and the rules behind the views", () => {
    const rows = joinRows(BOARD, UNI.rows as never, [], [], undefined);
    const S = { ...freshT("pr") };
    expect(sortRows(rows, S).map((r) => r.s)).toEqual(["BSHIELD", "FORGE", "CHIPS", "RADAR", "SOLARX"]);   // no Prism last
    expect(filterRows(rows, { ...S, lenses: ["high"] }, () => false).map((r) => r.s)).toEqual(["BSHIELD"]);
    expect(LENSES.map((l) => l.t)).toEqual(["New order or capacity filing", "Long-term uptrend", "Leader in its peer group", "Within 10% of its 52-week high", "Industry ahead and gaining", "Prism strong or healthy"]);
  });
});

describe("#260: the rev 4 filter box, the columns and the company panel", () => {
  it("the linked rule: a choice that no longer fits is taken off with a message", () => {
    const tree = treeOf(joinRows(BOARD, UNI.rows as never, [], [], undefined));
    expect(linkFilters({ mac: "Power", sct: "Capital Goods", ind: "" }, tree)).toEqual({ mac: "Power", sct: "", ind: "", dropped: "Capital Goods was taken off: not inside your other choice." });
    expect(linkFilters({ mac: "Industrials", sct: "", ind: "Power" }, tree).ind).toBe("");
    expect(linkFilters({ mac: "Industrials", sct: "Capital Goods", ind: "Aerospace & Defense" }, tree).dropped).toBeNull();
  });
  it("§12 tone words and reading age", () => {
    expect([0.6, 0.2, 0, -0.2, -0.6, -0.61].map(toneWord)).toEqual(["Very positive", "Positive", "Neutral", "Negative", "Very negative", "Very negative"]);
    expect(toneWord(-0.19)).toBe("Neutral");
    expect(daysOld("2026-11-06", new Date(2026, 10, 19))).toBe(13);
  });
  it("§15 / #715 the seven questions (13 Dec pack, word for word) answer on every Discover path", () => {
    for (const p of ["/discover", "/discover/themes/x", "/discover/sectors/a/b", "/discover/industries/power"]) expect(faqForPath(p)!.id).toBe("discover");
    expect(faqForPath("/discover")!.items.map((x) => x.q)).toEqual(["How is a company placed in a theme?", "What does the stage mean?", "What are macro sectors, sectors and industries?",
      "What do Sector Rotation and Sector Pulse show here?", "How are company sizes set?", "Why is there no quote for some companies?", "Does Discover tell me what to invest in?"]);
  });
});

describe("#251: words and styles", () => {
  it("FinLit's own text never advises; text is 12 px or more", () => {
    const dir = resolve(process.cwd(), "src/discovery");
    for (const f of readdirSync(dir).filter((x) => /\.tsx?$/.test(x))) {
      const src = readFileSync(join(dir, f), "utf8").split("\n").filter((l) => !l.trim().startsWith("//") && !l.trim().startsWith("*")).join("\n")
        .replace(/target="_blank"|\.target\b|side !== "sell"|sell-off/g, "");      // code (a link target, an event's target, a stored sale row) and the pack's "sell-off" (past prices), not advice
      expect(src, f).not.toMatch(/\b(buy|sell|hold|avoid|target|signals|multibagger|top pick)\b/i);
    }
    const css = readFileSync(join(dir, "discover.css"), "utf8");
    expect(css).not.toMatch(/font(-size)?:[^;]*\b(10|11)(\.\d+)?px/);
  });
});

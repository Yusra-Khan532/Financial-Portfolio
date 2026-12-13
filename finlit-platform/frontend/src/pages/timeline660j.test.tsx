// @vitest-environment jsdom
// Task #660 J (13 Dec pack, 15-d2, News sentiments): "lists of 44 items (3,947 px) and 16 items with no Show more". Every company's feed is listed a
// day at a time; a day now shows its first 10 items and "Show all N" for the rest, as the company view's documents list does ("Show all N").
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import raw from "../lib/__fixtures__/events-TDPOWERSYS-19nov.json";
import type { Events } from "../lib/api";
import { isoMinus, todayIST, type FeedItem } from "../lib/feed";

const st = vi.hoisted(() => ({ asked: [] as string[], items: [] as unknown[], docs: [] as unknown[], wl: [] as string[], held: [] as string[] }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title, plan }: { title: string; plan?: string }) => <header data-plan={plan}><h1>{title}</h1></header> }));
vi.mock("../components/CoLogo", () => ({ CoLogo: () => <span className="logo" /> }));
vi.mock("../lib/watchlist", () => ({ useWatchlist: () => ({ lists: [{ id: "a", name: "A", symbols: st.wl }], meta: {} }) }));
vi.mock("../lib/portfolio", () => ({ usePortfolio: () => ({ holdings: st.held.map((s, i) => ({ id: String(i), symbol: s, qty: 1, price: 1 })) }) }));

const EV = raw as unknown as Events;
const today = todayIST();
const item = (o: Partial<FeedItem>): FeedItem => ({ id: 1, kind: "news", title: "x", symbol: "ACME", company: "Acme Ltd", source: "Exchange filing", link: "https://nsearchives.nseindia.com/a.pdf",
  date: today, category: "General Updates", period: null, summary: null, auto: true, topic: "other", sentiment: null, ...o });

beforeEach(() => {
  st.asked = []; st.wl = []; st.held = [];
  st.items = [
    item({ id: 9, title: "Jupiter Wagons Limited has informed the Exchange that it secures an order worth INR 128 crore", symbol: "JWL", company: "JUPITER WAGONS LIMITED", topic: "orders", sentiment: { score: 0.62, band: "clearly_positive" } }),
    item({ id: 8, kind: "document", title: "Investor Presentation Q2 FY27", symbol: "TCS", company: "Tata Consultancy Services Ltd", category: "Investor Presentation", topic: "documents", sentiment: { score: 0.02, band: "neutral" }, date: isoMinus(today, 3) }),
    item({ id: 7, title: "Penalty levied by the tax authority", symbol: "ABC", company: "Abc Ltd", category: "Litigation", topic: "legal", sentiment: { score: -0.4, band: "negative" }, date: isoMinus(today, 20) }),
    item({ id: 6, title: "Trading window closure", symbol: "XYZ", company: "Xyz Ltd", category: "Trading Window", topic: "compliance", sentiment: { score: null, band: "routine" }, date: isoMinus(today, 45) }),
  ];
  st.docs = [item({ id: 50, kind: "document", title: "Annual Report 2025-26", symbol: "TDPOWERSYS", company: "TD Power Systems Ltd", category: "Annual Report", topic: "documents", date: isoMinus(today, 100) }),
    item({ id: 49, kind: "document", title: "Updates: schedule of analyst meet", symbol: "TDPOWERSYS", company: "TD Power Systems Ltd", category: "Analysts/Institutional Investor Meet/Con. Call Updates", topic: "documents", date: isoMinus(today, 101) })];
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const u = String(url);
    st.asked.push(u);
    if (u.includes("/api/stocks/search-index")) return new Response(JSON.stringify({ fields: [], rows: [["TDPOWERSYS", "TD Power Systems Ltd", null, 1], ["TCS", "Tata Consultancy Services Ltd", null, 1]] }));
    if (u.startsWith("/api/feed/counts")) { const t = new URL(u, "http://x").searchParams.get("topic") ?? ""; return new Response(JSON.stringify({ from: "", to: "", total: 0, topics: [], days: [], categories: COUNTS[t] ?? [] })); }
    if (u.includes("/api/feed/sentiment")) return new Response(JSON.stringify({ items: [] }));
    if (u.startsWith("/api/feed?kind=document")) return new Response(JSON.stringify({ items: st.docs }));
    if (u.startsWith("/api/feed?")) return new Response(JSON.stringify({ items: st.items }));
    if (u.includes("/api/stocks/TDPOWERSYS/events")) return new Response(JSON.stringify(EV));
    if (u.includes("/filing-scores")) return new Response(JSON.stringify({ symbol: "TDPOWERSYS", docs: {}, company: {} }), { status: 500 });
    if (/\/api\/stocks\/TDPOWERSYS(\?|$)/.test(u)) return new Response(JSON.stringify({ meta: { symbol: "TDPOWERSYS" }, profile: { name: "TD Power Systems Ltd" }, dataQuality: {} }));
    return new Response("{}");
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

async function page(at = "/timeline") {
  const { CompanyTimelinePage } = await import("./CompanyTimeline");
  return render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[at]}>
    <Routes><Route path="/timeline" element={<CompanyTimelinePage />} /><Route path="/timeline/:symbol" element={<CompanyTimelinePage />} /></Routes></MemoryRouter></QueryClientProvider>);
}
const COUNTS: Record<string, [string, number][]> = {
  results: [["Outcome of Board Meeting", 1700], ["Integrated Filing- Financial", 75], ["Clarification - Financial Results", 31]],
  orders: [["Bagging/Receiving of orders/contracts", 173], ["Awarding of order(s)/contract(s)", 25]],
  documents: [["Analysts/Institutional Investor Meet/Con. Call Updates", 3055], ["Investor Presentation", 577]],
};
describe("#660 J: a long day of the feed shows its first 10, then Show all", () => {
  it("44 items today: 10 rows and 'Show all 44'; the press opens all 44 and offers 'Show fewer'; a day of 3 has no button", async () => {
    st.items = [...Array.from({ length: 44 }, (_, k) => item({ id: 1000 + k, title: `Filing ${k + 1}`, symbol: "S" + k, company: `Company ${k + 1}` })),
      ...Array.from({ length: 3 }, (_, k) => item({ id: 2000 + k, title: `Older ${k + 1}`, symbol: "O" + k, company: `Older ${k + 1}`, date: isoMinus(today, 1) }))];
    const { container } = await page();
    const more = await screen.findByRole("button", { name: "Show all 44" });
    const days = () => [...container.querySelectorAll(".ctl-day")];
    expect(days()).toHaveLength(2);
    expect(days()[0].querySelectorAll(".ctl-list > li")).toHaveLength(10);
    expect(more.getAttribute("aria-expanded")).toBe("false");
    expect(days()[1].querySelectorAll(".ctl-list > li")).toHaveLength(3);
    expect(within(days()[1] as HTMLElement).queryByRole("button", { name: /Show all/ })).toBeNull();
    fireEvent.click(more);
    await waitFor(() => expect(days()[0].querySelectorAll(".ctl-list > li")).toHaveLength(44));
    const fewer = within(days()[0] as HTMLElement).getByRole("button", { name: "Show fewer" });
    expect(fewer.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(fewer);
    await waitFor(() => expect(days()[0].querySelectorAll(".ctl-list > li")).toHaveLength(10));
  });
});

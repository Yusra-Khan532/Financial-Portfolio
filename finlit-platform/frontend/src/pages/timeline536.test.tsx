// @vitest-environment jsdom
// Task #536 (4 Dec 2026, /timeline): "Update the Announcement Type dropdown to include all available announcement categories, as a few announcement
// types are currently missing. Also, implement a dependent dropdown structure where selecting an announcement type displays only its relevant subtypes.
// Do not show all subtypes together. For example, when a user selects "Results", only result-related subtypes should appear. Ensure the subtype list
// dynamically updates based on the selected announcement type. Maintain the existing UI design ... pull it from nse bse website".
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import raw from "../lib/__fixtures__/events-TDPOWERSYS-19nov.json";
import type { Events } from "../lib/api";
import { isoMinus, todayIST, type FeedItem } from "../lib/feed";
import { sortFilings } from "../lib/filings";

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
const filters = () => screen.getByRole("complementary", { name: "Filters" });
const typeSel = () => within(filters()).getByRole("combobox", { name: "Announcement type" }) as HTMLSelectElement;
const subSel = () => within(filters()).queryByRole("combobox", { name: "Announcement subtype" }) as HTMLSelectElement | null;
const opts = (s: HTMLSelectElement) => [...s.options].map((o) => o.textContent);

describe("#536 every company: the Announcement type and its Subtype", () => {
  it("every type of filing has a type: the documents type is named for what it holds (investor meets and call updates, presentations, reports)", async () => {
    await page();
    expect(opts(typeSel())).toContain("Investor meets, presentations & reports");
    expect(opts(typeSel())).not.toContain("Annual reports & presentations");
    fireEvent.change(typeSel(), { target: { value: "documents" } });
    await waitFor(() => expect(opts(subSel()!)).toContain("Analysts/Institutional Investor Meet/Con. Call Updates (3,055)"));
  });
  it("shows no subtype list until a type is picked (never every subtype together)", async () => {
    await page();
    expect(subSel()).toBeNull();
    expect(st.asked.some((u) => u.startsWith("/api/feed/counts"))).toBe(false);
  });
  it("Results lists only the results subtypes, the exchange's own categories with their counts, most filed first", async () => {
    await page();
    fireEvent.change(typeSel(), { target: { value: "results" } });
    await waitFor(() => expect(opts(subSel()!)).toEqual(["All subtypes (1,806)", "Outcome of Board Meeting (1,700)", "Integrated Filing- Financial (75)", "Clarification - Financial Results (31)"]));
    const asked = st.asked.find((u) => u.startsWith("/api/feed/counts"))!;
    expect(asked).toContain("topic=results");
    expect(asked).toMatch(/from_date=\d{4}-\d{2}-\d{2}&to_date=/);
    expect(within(filters()).getByText(/The exchange's own categories \(NSE, BSE\) within Results/)).toBeTruthy();
  });
  it("the list follows the type: Orders & contracts replaces the results subtypes, and the subtype picked before is cleared", async () => {
    await page();
    fireEvent.change(typeSel(), { target: { value: "results" } });
    await waitFor(() => expect(subSel()!.options.length).toBe(4));
    fireEvent.change(subSel()!, { target: { value: "Outcome of Board Meeting" } });
    fireEvent.change(typeSel(), { target: { value: "orders" } });
    await waitFor(() => expect(opts(subSel()!)).toEqual(["All subtypes (198)", "Bagging/Receiving of orders/contracts (173)", "Awarding of order(s)/contract(s) (25)"]));
    expect(subSel()!.value).toBe("");
  });
  it("a subtype narrows the timeline (the feed is asked for that category), the bar names it, and Reset clears both", async () => {
    await page();
    fireEvent.change(typeSel(), { target: { value: "results" } });
    await waitFor(() => expect(subSel()!.options.length).toBe(4));
    fireEvent.change(subSel()!, { target: { value: "Integrated Filing- Financial" } });
    await waitFor(() => expect(st.asked.some((u) => u.startsWith("/api/feed?") && u.includes("topic=results") && u.includes("category=Integrated%20Filing-%20Financial"))).toBe(true));
    expect(document.querySelector(".ctl-hint")!.textContent).toBe("Results · Integrated Filing- Financial · Newest first");
    expect(screen.getByRole("button", { name: /Filters \(2 on\)/ })).toBeTruthy();
    fireEvent.click(within(filters()).getByRole("button", { name: "Reset filters" }));
    expect(typeSel().value).toBe("");
    expect(subSel()).toBeNull();
  });
  it("Last 90 days counts the subtypes over the last 62 days (the server's longest window) and says so", async () => {
    await page();
    fireEvent.click(within(filters()).getByRole("radio", { name: "Last 90 days" }));
    fireEvent.change(typeSel(), { target: { value: "orders" } });
    await waitFor(() => expect(within(filters()).getByText(/counted over the last 62 days/)).toBeTruthy());
    expect(st.asked.find((u) => u.startsWith("/api/feed/counts"))).toContain(`from_date=${isoMinus(today, 62)}`);
  });
});

describe("task #542 item 23: one name for the page", () => {
  it("the side card and the list are named News sentiments, never Timeline", async () => {
    await page();
    expect(within(filters()).getByRole("heading", { level: 2 }).textContent).toBe("News sentiments");
    expect(screen.getByRole("main", { name: "News sentiments: every company" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Timeline" })).toBeNull();
  });
});

describe("#536 one company: its filing groups have their subtypes too", () => {
  it("Investor calls & presentations lists the company's own categories in that group; picking one narrows the filings list", async () => {
    await page("/timeline/TDPOWERSYS");
    await waitFor(() => expect(document.querySelector(".nf-n")).toBeTruthy());
    fireEvent.change(typeSel(), { target: { value: "inv" } });
    const want = new Map<string, number>();
    sortFilings(EV.announcements).forEach((f) => { if (f.group === "inv" && f.category) want.set(f.category, (want.get(f.category) ?? 0) + 1); });
    await waitFor(() => expect(subSel()!.options.length).toBe(want.size + 1));
    expect(opts(subSel()!).slice(1)).toEqual([...want.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([c, n]) => `${c} (${n})`));
    const pick = [...want.keys()].find((c) => c === "Investor Presentation")!;
    fireEvent.change(subSel()!, { target: { value: pick } });
    await waitFor(() => expect(document.querySelector(".nf-n")!.textContent).toBe(`${want.get(pick)} filing${want.get(pick) === 1 ? "" : "s"}`));
  });
});

describe("#536 the look stays the page's own", () => {
  it("the Subtype uses the same select style, sits close under the type, and the rule is scoped to the page", () => {
    const css = readFileSync(join(__dirname, "../styles/company-timeline.css"), "utf8");
    expect(css).toMatch(/\.ctl-sub \{ margin-top: -6px; \}/);
    const src = readFileSync(join(__dirname, "CompanyTimeline.tsx"), "utf8");
    expect(src).toMatch(/className="ctl-fs ctl-sel ctl-sub"/);
  });
});

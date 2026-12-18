// @vitest-environment jsdom
// Task #727: /news rebuilt to the team's News & filings pack, with the bulk & block deals moved here from the IPO section. Real data only: the
// filings (GET /api/feed, news and results filings, filings only, a day at a time, 50 then 50 more) and their counts (GET /api/feed/counts, the
// pulse from day_topics, or each day's counts from a server that does not send them yet); the desk switch with real counts in the address; the
// pack's rows (plain headline, Worth a look / Routine, the three tone labels, no score), routine hidden by default, quick look, the drawer
// (Escape closes it), save kept in this browser; the market news empty state; numbers that are still on their way show no 0; never advice.
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FeedItem } from "../lib/feed";

vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/watchlist", () => ({ useWatchlist: () => ({ lists: [{ id: "a", name: "A", symbols: ["JWL"] }], meta: {} }) }));
vi.mock("../lib/portfolio", () => ({ usePortfolio: () => ({ holdings: [] }) }));
vi.mock("./DealsDesk", async (orig) => ({ ...(await orig<typeof import("./DealsDesk")>()), DealsDesk: () => <div data-testid="deals-desk">deals desk</div> }));

const TODAY = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
const minus = (n: number) => new Date(Date.parse(TODAY + "T00:00:00Z") - n * 86_400_000).toISOString().slice(0, 10);
const it_ = (o: Partial<FeedItem>): FeedItem => ({ id: 1, kind: "news", title: "x", symbol: "ACME", company: "Acme Ltd", source: "Exchange filing", link: "https://nsearchives.nseindia.in/a.pdf",
  date: TODAY, category: "General Updates", period: null, summary: null, auto: true, topic: "other", sentiment: null, ...o });
const st = vi.hoisted(() => ({ asked: [] as string[], dayTopics: true, gate: null as null | Promise<void> }));
const ITEMS = () => [
  it_({ id: 30, title: "General Updates: Jupiter Wagons Limited has informed the Exchange that it secures repeat order worth INR 128 crore", symbol: "JWL", company: "JUPITER WAGONS LIMITED",
    category: "Bagging/Receiving of orders/contracts", topic: "orders", sentiment: { score: 0.4, band: "positive" } as FeedItem["sentiment"] }),
  it_({ id: 29, kind: "result", title: "Clarification - Financial Results: The Exchange has sought clarification from Pricol Limited", symbol: "PRICOLLTD", company: "Pricol Limited",
    category: "Clarification - Financial Results", topic: "results", sentiment: { score: 0, band: "neutral" } as FeedItem["sentiment"] }),
  it_({ id: 28, title: "Allotment of 24000 securities pursuant to ESOP", symbol: "ACME", company: "Acme Ltd", category: "ESOP/ESOS/ESPS", topic: "capital" }),
  it_({ id: 27, title: "Acme Limited has informed the Exchange about Credit Rating", symbol: "ACME", company: "Acme Ltd", category: "Credit Rating", topic: "rating", link: "-" }),
];
const COUNTS = () => ({ from: minus(6), to: TODAY, total: 4, topics: [["orders", "Orders & contracts", 1], ["results", "Results", 1], ["capital", "Shares & fund raising", 1], ["rating", "Credit rating", 1]],
  categories: [], days: [[TODAY, 4]], ...(st.dayTopics ? { day_topics: [[TODAY, "orders", 1], [TODAY, "results", 1], [TODAY, "capital", 1], [TODAY, "rating", 1]] } : {}) });

beforeEach(() => {
  st.asked = []; st.dayTopics = true; st.gate = null;
  try { localStorage.clear(); } catch { /* none */ }
  window.matchMedia = ((q: string) => ({ matches: /reduce/.test(q), media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false })) as unknown as typeof window.matchMedia;
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const u = String(url);
    st.asked.push(u);
    if (st.gate) await st.gate;
    if (u.includes("/api/feed/counts")) return new Response(JSON.stringify(COUNTS()));
    if (u.includes("/api/feed")) return new Response(JSON.stringify({ items: u.includes(`from_date=${TODAY}&to_date=${TODAY}`) && !u.includes("symbol=") ? ITEMS() : [] }));
    if (u.includes("/api/deals/summary")) return new Response(JSON.stringify({ largest: [], totals: { deals: 5, trades: 4, alsoListedAsBulk: 1, buyCr: 10, sellCr: 12, days: 1,
      byKind: { bulk: { trades: 3, buyCr: 5, sellCr: 6 }, block: { trades: 1, buyCr: 5, sellCr: 6 }, short: { deals: 2, qty: 900 } } }, period: { from: minus(6), to: TODAY, days: 7 },
      coverage: { first_day: minus(20), last_day: TODAY, exchanges: ["NSE"], byKind: {}, lastUpdated: TODAY + "T10:30:00Z", historyDone: true }, sources: {}, note: "", activeShares: [], activeClients: [] }));
    if (u.includes("/api/news-journal")) return new Response(JSON.stringify({ items: [], count: 0, total: 0, offset: 0, regions: [], disclaimer: "" }));
    return new Response("{}");
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

function Where() { const l = useLocation(); return <output data-testid="where">{l.pathname + l.search}</output>; }
async function page(url = "/news", wait = true) {
  const { NewsFilingsPage } = await import("./NewsFilingsPage");
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[url]}>
    <Routes><Route path="/news" element={<><NewsFilingsPage /><Where /></>} /><Route path="/markets/block-bulk-deals" element={<Where />} /></Routes></MemoryRouter></QueryClientProvider>);
  if (wait) await screen.findAllByText("It secures repeat order worth INR 128 crore");
}
const feedAsked = () => st.asked.filter((u) => u.startsWith("/api/feed?"));

describe("task #727 News & filings: real data only", () => {
  it("asks the filings a day at a time for the week (news and results, filings only, 50 a day) and the week's counts", async () => {
    await page();
    const days = feedAsked().filter((u) => !u.includes("cache") && u.includes("limit=50"));
    for (let i = 0; i < 7; i++) expect(days.some((u) => u.includes(`from_date=${minus(i)}&to_date=${minus(i)}`)), minus(i)).toBe(true);
    for (const u of days) { expect(u).toMatch(/kind=news,result/); expect(u).toMatch(/filed=true/); }
    expect(st.asked.some((u) => u === `/api/feed/counts?kind=news,result&filed=true&from_date=${minus(6)}&to_date=${TODAY}`)).toBe(true);
    expect(st.asked.some((u) => u.startsWith("/api/deals/summary?days=7"))).toBe(true);
  });

  it("the desk switch carries real counts and keeps the desk in the address; Bulk & block deals opens their Markets page (task #751 E1)", async () => {
    await page();
    const tabs = within(screen.getByRole("tablist", { name: "News desks" }));
    await waitFor(() => expect(tabs.getByRole("tab", { name: "Bulk & block deals 4" })).toBeTruthy());
    expect(tabs.getByRole("tab", { name: "Filings 4" }).getAttribute("aria-selected")).toBe("true");
    expect(tabs.getByRole("tab", { name: "Market news 0" })).toBeTruthy();
    fireEvent.click(tabs.getByRole("tab", { name: "Market news 0" }));
    expect(screen.getByTestId("where").textContent).toBe("/news?desk=news");
    fireEvent.click(tabs.getByRole("tab", { name: "Bulk & block deals 4" }));
    expect(screen.getByTestId("where").textContent).toBe("/markets/block-bulk-deals");
    expect(screen.queryByTestId("deals-desk")).toBeNull();   // the desk is not drawn on News & filings any more
  });

  it("the week's numbers and the pulse come from the counts (day_topics)", async () => {
    await page();
    const wk = screen.getByRole("region", { name: "This week" });
    await waitFor(() => expect(within(wk).getAllByText("4").length).toBeGreaterThan(0));
    expect(wk.textContent).toContain("Results filings1plus 0 on meetings and votes");
    expect(wk.textContent).toMatch(/Bulk & block deals4trades, NSE/);
    expect(screen.getByRole("grid", { name: "Filings by topic and day" })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Orders, deals & business: 1 filings/ })).toBeTruthy();
  });

  it("a server without day_topics: the pulse asks each day's counts instead (never a made-up grid)", async () => {
    st.dayTopics = false;
    await page();
    await waitFor(() => expect(screen.getByRole("grid", { name: "Filings by topic and day" })).toBeTruthy());
    for (let i = 0; i < 7; i++) expect(st.asked.some((u) => u.includes(`/api/feed/counts?kind=news,result&filed=true&from_date=${minus(i)}&to_date=${minus(i)}`))).toBe(true);
  });

  it("rows: the plain headline, worth a look, the three tone labels only, no score; routine hidden until shown", async () => {
    await page();
    const jwl = screen.getAllByText("It secures repeat order worth INR 128 crore").map((x) => x.closest(".fn-fx")).find(Boolean) as HTMLElement;
    expect(jwl.textContent).toContain("★ Worth a look");
    expect(jwl.textContent).toContain("Neutral–positive");
    expect(jwl.textContent).not.toMatch(/0\.4|\+0|score/i);
    const pricol = screen.getByText("Exchange asked the company to clarify its results filing").closest(".fn-fx") as HTMLElement;
    expect(pricol.textContent).toContain("Neutral");
    expect(pricol.textContent).not.toContain("Worth a look");
    expect(screen.queryByText("Allotment of 24000 securities pursuant to ESOP")).toBeNull();   // routine: hidden by default
    fireEvent.click(screen.getByRole("button", { name: /Hide routine/ }));
    expect(screen.getByText("Allotment of 24000 securities pursuant to ESOP").closest(".fn-fx")!.textContent).toContain("Routine");
    expect(document.body.textContent).not.toMatch(/\b(buy now|sell now|should|target price|top pick|multibagger|accumulate)\b/i);
  });

  it("quick look, save (kept in this browser), the drawer with the exchange's own headline; Escape closes it", async () => {
    await page();
    const row = screen.getAllByText("It secures repeat order worth INR 128 crore").map((x) => x.closest(".fn-fx")).find(Boolean) as HTMLElement;
    fireEvent.click(within(row).getByRole("button", { name: "Quick look" }));
    expect(row.textContent).toContain("In plain words: The company says it won a new order or contract.");
    fireEvent.click(within(row).getByRole("button", { name: "Save for later" }));
    expect(JSON.parse(localStorage.getItem("finlit-news-filings")!).saved).toEqual([30]);
    fireEvent.click(within(row).getByRole("button", { name: /Open details/ }));
    const dlg = await screen.findByRole("dialog");
    expect(dlg.textContent).toContain("Exchange headlineIt secures repeat order worth INR 128 crore");
    expect(dlg.textContent).toContain("Exchange categoryBagging/Receiving of orders/contracts");
    expect(dlg.textContent).toContain("FinLit sortingWorth a look · Orders, deals & business");
    expect(within(dlg).getByRole("button", { name: "In My names" }).getAttribute("aria-pressed")).toBe("true");   // JWL is on the watchlist
    act(() => { document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" })); });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(JSON.parse(localStorage.getItem("finlit-news-filings")!).read).toContain(30);
  });

  it("a filing the exchange gave no link for says so instead of a dead button", async () => {
    await page();
    fireEvent.click(screen.getByRole("button", { name: /Credit rating.*Open details/i }));
    const dlg = await screen.findByRole("dialog");
    const orig = within(dlg).getByRole("button", { name: "Original filing ↗" }) as HTMLButtonElement;
    expect(orig.disabled).toBe(true);
    expect(orig.title).toBe("The exchange gave no link for this filing");
  });

  it("the topic chips send the topic to the server; My names sends the member's names", async () => {
    await page();
    fireEvent.click(within(screen.getByRole("group", { name: "Topic" })).getByRole("button", { name: /Board & people/ }));
    await waitFor(() => expect(feedAsked().some((u) => u.includes("topic=people"))).toBe(true));
    fireEvent.click(screen.getByRole("button", { name: /My names only/ }));
    await waitFor(() => expect(feedAsked().some((u) => u.includes("symbol=JWL"))).toBe(true));
  });

  it("task #660 (28-i): one line under the topic chips says what the chosen topic holds; each chip carries it as its title", async () => {
    await page();
    const grp = screen.getByRole("group", { name: "Topic" });
    const line = document.getElementById(grp.getAttribute("aria-describedby")!)!;
    expect(line.textContent).toBe("All topics: Every filing and news item of the week, whatever its topic");
    const ppl = within(grp).getByRole("button", { name: /Board & people/ });
    expect(ppl.getAttribute("title")).toBe("Appointments, resignations and changes at the top");
    fireEvent.click(ppl);
    expect(line.textContent).toBe("Board & people: Appointments, resignations and changes at the top");
  });

  it("task #660 (28-ph1): on a phone the chips, day pills and switches are 40 px; small links and icon buttons get a larger tap area", () => {
    const css = readFileSync(join(__dirname, "news-filings.css"), "utf8");
    const phone = css.slice(css.indexOf("/* ---------- Task #660"));
    expect(phone).toMatch(/\.fn-root :is\(\.fn-gchip, \.fn-dpill, \.fn-sw, \.fn-desk\) \{ height: auto; min-height: 40px; \}/);
    expect(phone).toMatch(/\.fn-root \.fn-lnk::after \{ content: ""; position: absolute; inset: -12px -4px; \}/);
    expect(phone).toMatch(/\.fn-root \.fn-ib::after \{ content: ""; position: absolute; inset: -7px; \}/);
  });

  it("the market news desk: the journal's empty state, with a way to the filings", async () => {
    await page("/news?desk=news", false);
    expect(await screen.findByText("No market news posts yet")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Open the News Journal" }).getAttribute("href")).toBe("/news/journal");
  });

  it("before the counts arrive: no 0 on the desks, the chips or the week's numbers (task #542's rule)", async () => {
    let release: () => void = () => undefined;
    st.gate = new Promise<void>((r) => { release = r; });
    await page("/news", false);
    expect(within(screen.getByRole("tablist", { name: "News desks" })).getByRole("tab", { name: "Filings" })).toBeTruthy();
    expect(within(screen.getByRole("group", { name: "Topic" })).getByRole("button", { name: "All topics" })).toBeTruthy();
    expect(screen.getByRole("region", { name: "This week" }).textContent).not.toMatch(/\b0\b/);
    expect(document.body.textContent).toContain("Loading the filings…");
    release();
    expect((await screen.findAllByText("It secures repeat order worth INR 128 crore")).length).toBeGreaterThan(0);
  });

  it("the disclaimer stays", async () => {
    await page();
    expect(document.body.textContent).toContain("Information only, not investment advice.");
    expect(document.body.textContent).toContain("A sorting aid from the filing type, not advice.");
  });
});

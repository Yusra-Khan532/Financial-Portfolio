// @vitest-environment jsdom
// Task #709: the News sentiments page on the real feed. Duration, scope, search and type go to the server (exact counts from /api/feed/counts); the tone is
// read from the filings loaded (older pages load by themselves when a tone is picked) and those counts say so; /timeline/<SYMBOL> filters the page to
// the company and keeps its own filings section below; the reader's links; Play digest; the empty states; no advice words.
import { act, cleanup, fireEvent, render, renderHook, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import raw from "../lib/__fixtures__/events-TDPOWERSYS-19nov.json";
import { isoMinus, todayIST, type FeedItem } from "../lib/feed";
import { NewsSentimentsPage } from "./NewsSentimentsPage";
import { useDigest } from "./useDigest";

const st = vi.hoisted(() => ({ asked: [] as string[], page1: [] as unknown[], page2: [] as unknown[], wl: [] as string[], held: [] as string[], add: [] as string[], total: 8677 }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../components/CoLogo", () => ({ CoLogo: () => <span className="logo" /> }));
vi.mock("../lib/watchlist", () => ({ useWatchlist: () => ({ lists: [{ id: "a", name: "A", symbols: st.wl }], meta: {} }),
  watch: { add: (s: string) => { st.add.push(s); }, remove: () => undefined } }));
vi.mock("../lib/portfolio", () => ({ usePortfolio: () => ({ holdings: st.held.map((s, i) => ({ id: String(i), symbol: s, qty: 1, price: 1 })) }) }));

const today = todayIST();
let nid = 1000;
const item = (o: Partial<FeedItem>): FeedItem => ({ id: nid--, kind: "news", title: "General updates", symbol: "ACME", company: "Acme Ltd", source: "Exchange filing", link: "https://nsearchives.nseindia.com/a.pdf",
  date: today, category: "General Updates", period: null, summary: null, auto: true, topic: "other", sentiment: { score: 0, band: "neutral" }, ...o });
const COUNTS = () => ({ from: isoMinus(today, 30), to: today, total: st.total, topics: [["results", "Results", 637], ["orders", "Orders & contracts", 231], ["people", "Management & board", 677], ["other", "Other updates", 4915]],
  categories: [["Bagging/Receiving of orders/contracts", 200], ["Award of Order", 31]], days: [] });

beforeEach(() => {
  nid = 1000; st.asked = []; st.wl = []; st.held = []; st.add = []; st.total = 8677;
  st.page1 = [
    item({ title: "Jupiter Wagons Limited has informed the Exchange that it secures an order worth INR 128 crore", symbol: "JWL", company: "JUPITER WAGONS LIMITED", topic: "orders",
      category: "Bagging/Receiving of orders/contracts", sentiment: { score: 0.62, band: "clearly_positive" } }),
    ...Array.from({ length: 59 }, (_, i) => item({ symbol: "N" + i, company: "Neutral Co " + i, date: isoMinus(today, 1 + (i % 3)) })),
  ];
  st.page2 = [item({ title: "Penalty levied by the tax authority", symbol: "ABC", company: "Abc Ltd", topic: "legal", sentiment: { score: -0.4, band: "negative" }, date: isoMinus(today, 5) }),
    item({ title: "Order win", symbol: "XYZ", company: "Xyz Ltd", topic: "orders", sentiment: { score: 0.3, band: "positive" }, date: isoMinus(today, 6) })];
  try { sessionStorage.setItem("finlit:ns:filters-open", "1"); } catch { /* jsdom has it */ }
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const u = String(url);
    st.asked.push(u);
    const json = (b: unknown, s = 200) => new Response(JSON.stringify(b), { status: s });
    if (u.includes("/api/stocks/search-index")) return json({ fields: [], rows: [["TDPOWERSYS", "TD Power Systems Ltd", null, 1], ["TCS", "Tata Consultancy Services Ltd", null, 1]] });
    if (u.startsWith("/api/feed/counts")) return json(COUNTS());
    if (u.startsWith("/api/feed/sentiment")) return json({ items: [] });
    if (u.startsWith("/api/feed?kind=document")) return json({ items: [item({ kind: "document", title: "Annual Report 2025-26", symbol: "TDPOWERSYS", category: "Annual Report", topic: "documents" })] });
    if (u.startsWith("/api/feed?kind=news,result,document&limit=1&")) return json({ items: [item({ date: isoMinus(today, 1) })] });
    if (u.startsWith("/api/feed?")) {
      if (/symbol=TDPOWERSYS/.test(u)) return json({ items: [item({ title: "Outcome of board meeting", symbol: "TDPOWERSYS", company: "TD Power Systems Ltd", topic: "people" })] });
      if (/symbol=/.test(u) || /from_date=(\d{4}-\d\d-\d\d)&to_date=\1/.test(u)) return json({ items: [] });
      return json({ items: u.includes("before=") ? st.page2 : st.page1 });
    }
    if (u.includes("/api/stocks/TDPOWERSYS/events")) return json(raw);
    if (u.includes("/filing-scores")) return json({}, 500);
    if (/\/api\/stocks\/TDPOWERSYS(\?|$)/.test(u)) return json({ meta: { symbol: "TDPOWERSYS" }, profile: { name: "TD Power Systems Ltd" }, dataQuality: {} });
    return json({});
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); });

function Where() { return <i data-testid="where">{useLocation().pathname}</i>; }
async function page(at = "/timeline") {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const r = render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[at]}><Where />
    <Routes><Route path="/timeline" element={<NewsSentimentsPage />} /><Route path="/timeline/:symbol" element={<NewsSentimentsPage />} /></Routes></MemoryRouter></QueryClientProvider>);
  await waitFor(() => expect(r.container.querySelectorAll(".ns-table tbody tr").length).toBeGreaterThan(0));
  return r;
}
const feedAsks = () => st.asked.filter((u) => u.startsWith("/api/feed?kind=news,result,document&limit=60"));
const loadedNote = () => screen.getByTestId("ns-loaded").textContent;

describe("task #709: News sentiments on the real feed", () => {
  it("asks for filings only (news, results filings, documents), 60 at a time, in the 30-day window; the type counts come from the server", async () => {
    const { container } = await page();
    expect(feedAsks()[0]).toBe(`/api/feed?kind=news,result,document&limit=60&from_date=${isoMinus(today, 30)}&to_date=${today}&filed=true`);
    expect(st.asked.some((u) => u === `/api/feed/counts?kind=news,result,document&filed=true&from_date=${isoMinus(today, 30)}&to_date=${today}`)).toBe(true);
    await waitFor(() => expect(loadedNote()).toBe("Tone of the 60 newest filings loaded, of 8,677 filed in the last 30 days."));
    const counts = Object.fromEntries([...container.querySelectorAll(".ns-filters .ns-check--tight")].map((b) => [b.querySelector(".ns-check__text")!.textContent, b.querySelector(".ns-check__count")!.textContent]));
    expect(counts["Orders & contracts"]).toBe("231");
    expect(counts["Investor meets, presentations & reports"]).toBe("2,217");   // 8,677 less the 11 topics (637 + 231 + 677 + 4,915)
    expect(counts["Credit rating"]).toBe("0");
    expect(screen.getByText(/Counts: every filing of each type in the last 30 days, of any tone\./)).toBeTruthy();
    // the tone cards count the loaded filings, and the Leaning pill says it covers the loaded ones only
    expect([...container.querySelectorAll(".ns-summary__value")].map((v) => v.textContent)).toEqual(["0", "59", "1", "0"]);
    expect(screen.getByRole("button", { name: /Leaning one way/ }).textContent).toBe("Leaning one way1 of 60 loaded");
    expect(screen.getByRole("button", { name: /^Everything/ }).getAttribute("aria-pressed")).toBe("true");
    expect(container.querySelector(".ns-feed__count")!.textContent).toBe("60 filings loaded of 8,677 · newest first");
  });

  it("rows: tone label and score, symbol and company, headline and type · subtype, in a fixed 26 / 22 / 52 table; the first leaning filing opens in the reader", async () => {
    const { container } = await page();
    expect([...container.querySelectorAll(".ns-table th")].slice(0, 3).map((t) => [t.textContent, (t as HTMLElement).style.width])).toEqual([["Tone", "26%"], ["Company", "22%"], ["Filing", "52%"]]);
    const first = container.querySelector(".ns-table tbody tr")!.cloneNode(true) as HTMLElement;
    first.querySelectorAll('[role="tooltip"]').forEach((t) => t.remove());   // the tone's tooltip (checked in tone709)
    expect(first.textContent).toBe("Neutral–positive+0.62JWLJupiter WagonsIt secures an order worth INR 128 croreOrders & contracts · Bagging/Receiving of orders/contracts");
    const reader = container.querySelector(".ns-reader")!;
    expect(reader.querySelector(".ns-reader__headline")!.textContent).toBe("It secures an order worth INR 128 crore");
    expect(reader.querySelector(".ns-gauge__bubble")!.textContent).toBe("+0.62");
    expect(reader.querySelector('a[href="/stocks/JWL"]')!.textContent).toBe("Company report →");
    const pdf = within(reader as HTMLElement).getByRole("link", { name: /Exchange PDF/ });
    expect([pdf.getAttribute("href"), pdf.getAttribute("target"), pdf.getAttribute("rel")]).toEqual(["https://nsearchives.nseindia.com/a.pdf", "_blank", "noopener noreferrer"]);
    // Enter on a row opens it
    const row = container.querySelectorAll(".ns-table tbody tr")[1] as HTMLElement;
    fireEvent.keyDown(row, { key: "Enter" });
    expect(row.getAttribute("aria-selected")).toBe("true");
  });

  it("a tone card filters on the loaded filings and loads older pages by itself; the counts say what they cover", async () => {
    const { container } = await page();
    fireEvent.click(container.querySelectorAll(".ns-summary__card")[2]);   // Neutral–positive
    await waitFor(() => expect(feedAsks().some((u) => u.includes("before="))).toBe(true));
    await waitFor(() => expect(container.querySelector(".ns-feed__count")!.textContent).toBe("2 of the 62 filings loaded · newest first"));
    expect([...container.querySelectorAll(".ns-table tbody tr .ns-cell-strong")].map((c) => c.textContent)).toEqual(["JWL", "XYZ"]);
    expect([...container.querySelectorAll(".ns-summary__value")].map((v) => v.textContent)).toEqual(["1", "59", "2", "0"]);   // facet: the tone filter never counts itself out
    expect(screen.getByRole("button", { name: /Remove filter Neutral–positive/ })).toBeTruthy();
    expect(loadedNote()).toBe("Tone of all 62 filings filed in the last 30 days.");
    // the Leaning quick view replaces the tone filter and lights up
    fireEvent.click(screen.getByRole("button", { name: /Leaning one way/ }));
    expect(screen.getByRole("button", { name: /Leaning one way/ }).getAttribute("aria-pressed")).toBe("true");
    expect([...container.querySelectorAll(".ns-table tbody tr .ns-cell-strong")].map((c) => c.textContent)).toEqual(["JWL", "ABC", "XYZ"]);
  });

  it("type, duration and scope go to the server; the Subtype lists the exchange's categories within the types", async () => {
    const { container } = await page();
    fireEvent.click(within(container.querySelector(".ns-filters") as HTMLElement).getByRole("button", { name: /Orders & contracts/ }));
    await waitFor(() => expect(feedAsks().some((u) => u.endsWith("&filed=true&topic=orders"))).toBe(true));
    expect(container.querySelectorAll(".ns-quick .ns-pill")[2].getAttribute("aria-pressed")).toBe("true");   // the Orders & contracts quick view lights up
    await waitFor(() => expect((screen.getByLabelText("Announcement subtype") as HTMLSelectElement).options.length).toBe(3));
    fireEvent.change(screen.getByLabelText("Announcement subtype"), { target: { value: "Award of Order" } });
    await waitFor(() => expect(feedAsks().some((u) => u.includes("topic=orders&category=Award%20of%20Order"))).toBe(true));
    fireEvent.click(screen.getByRole("button", { name: "Last 7 days" }));
    await waitFor(() => expect(feedAsks().some((u) => u.includes(`from_date=${isoMinus(today, 7)}`))).toBe(true));
    // 90 days: no server window (two months at most); the page cuts at the first day and counts over the last 62 days
    fireEvent.click(screen.getByRole("button", { name: "Last 90 days" }));
    await waitFor(() => expect(feedAsks().some((u) => !u.includes("from_date") && u.includes("topic=orders"))).toBe(true));
    expect(st.asked.some((u) => u.startsWith("/api/feed/counts") && u.includes(`from_date=${isoMinus(today, 62)}`))).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Reset all filters" }));
    expect(screen.getByRole("button", { name: /^Everything/ }).getAttribute("aria-pressed")).toBe("true");
  });

  it("the search: a whole NSE symbol asks for that company, other words for names and titles", async () => {
    await page();
    const box = screen.getByPlaceholderText("Search filings by company or NSE symbol");
    fireEvent.change(box, { target: { value: "tcs" } });
    await waitFor(() => expect(feedAsks().some((u) => u.includes("&symbol=TCS&"))).toBe(true));
    fireEvent.change(box, { target: { value: "wagons" } });
    await waitFor(() => expect(feedAsks().some((u) => u.includes("&q=wagons&"))).toBe(true));
    expect(screen.getByRole("button", { name: "Remove filter “wagons”" })).toBeTruthy();
  });

  it("/timeline/<SYMBOL>: the page filtered to the company (its token), 90 days, and the company's own filings section below", async () => {
    const { container } = await page("/timeline/TDPOWERSYS");
    expect(feedAsks()[0]).toContain("&symbol=TDPOWERSYS&");
    expect(feedAsks()[0]).not.toContain("from_date");   // 90 days pages back without a window (the server's is two months at most)
    expect(screen.getByRole("button", { name: "Remove filter TDPOWERSYS" })).toBeTruthy();
    await waitFor(() => expect(container.querySelector("#ns-co-h")!.textContent).toBe("TD Power Systems Ltd: everything filed"));
    await waitFor(() => expect(container.querySelector(".ns-company .nf-card")).not.toBeNull());   // the report's own section (CompanyFilings)
    expect(container.querySelector(".ns-company")!.innerHTML).not.toMatch(/Clearly|>Positive<|>Negative</);
    await waitFor(() => expect(container.querySelector(".ns-doclist")!.textContent).toContain("Annual report 2025-26"));
    expect(container.querySelector('.ns-company a[href="/stocks/TDPOWERSYS"]')).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Remove filter TDPOWERSYS" }));
    await waitFor(() => expect(screen.getByTestId("where").textContent).toBe("/timeline"));
  });

  it("the reader's Show only SYMBOL opens the company's address; Watch adds it to the watchlist with a toast", async () => {
    await page();
    fireEvent.click(screen.getByRole("button", { name: "Watch" }));
    expect(st.add).toEqual(["JWL"]);
    expect(screen.getByRole("status").textContent).toBe("Added JWL to your watchlist");
    fireEvent.click(screen.getByRole("button", { name: "Show only JWL filings" }));
    await waitFor(() => expect(screen.getByTestId("where").textContent).toBe("/timeline/JWL"));
  });

  it("every blank says why: an empty watchlist, and nothing filed yet today", async () => {
    const { container } = await page();
    fireEvent.click(screen.getByRole("button", { name: /My watchlist/ }));
    await waitFor(() => expect(container.querySelector(".ns-empty__text")!.textContent).toBe("Your watchlist has no companies yet. Use Watch in the reader to follow a company's filings here."));
    fireEvent.click(screen.getByRole("button", { name: /Top stories/ }));
    fireEvent.click(screen.getByRole("button", { name: "Today" }));
    await waitFor(() => expect(container.querySelector(".ns-empty__text")?.textContent).toBe("Nothing filed yet today — the newest filings are from yesterday."));
    // My portfolio with no holdings: a toast, not an empty list
    fireEvent.click(screen.getByRole("button", { name: /My portfolio/ }));
    expect(screen.getByRole("status").textContent).toBe("Add holdings in My portfolio to see their filings here");
  });

  it("describes, never advises; keeps the disclaimer; Play digest turns into Pause digest", async () => {
    await page();
    fireEvent.click(screen.getByRole("button", { name: /Details/ }));
    const text = document.body.textContent!;
    expect(text).not.toMatch(/\b(buy|sell|hold|target|best|recommend|multibagger|accumulate)\b/i);
    expect(text).toContain("Information only, not investment advice.");
    expect(text).toContain("Describes what was filed; not a recommendation.");
    const play = screen.getByRole("button", { name: /Play digest/ });
    fireEvent.click(play);
    expect(play.getAttribute("aria-pressed")).toBe("true");
    expect(play.textContent).toBe("Pause digest");
  });
});

describe("task #709: Play digest", () => {
  it("advances every 4 seconds, the bar filling meanwhile, and stops at the last filing", () => {
    vi.useFakeTimers();
    let at = 0;
    const onEnd = vi.fn();
    const { result } = renderHook(() => useDigest({ seconds: 4, advance: () => (at < 2 ? (at++, true) : false), onEnd }));
    const tick = (ms: number) => { for (let t = 0; t < ms; t += 100) act(() => { vi.advanceTimersByTime(100); }); };   // the browser paints between the ticks
    act(() => result.current.toggle());
    expect(result.current.playing).toBe(true);
    tick(2000);
    expect(Math.round(result.current.progress)).toBe(50);
    tick(2100);
    expect(at).toBe(1);
    tick(4000);
    expect(at).toBe(2);
    expect(result.current.playing).toBe(true);
    tick(4000);
    expect(result.current.playing).toBe(false);
    expect(onEnd).toHaveBeenCalledTimes(1);
    expect(result.current.progress).toBe(0);
  });
});

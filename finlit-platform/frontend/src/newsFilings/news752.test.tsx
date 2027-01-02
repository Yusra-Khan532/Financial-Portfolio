// @vitest-environment jsdom
// Task #752: the News & filings page as the team's pack draws it, on the real API (GET /api/filings/desk for every count, GET /api/filings/items for
// the words of the rows on screen): the feed by day with routine hidden and counted, the reader with "In brief" (task #737) and the plain meaning,
// saved filings kept in this browser, and the old addresses: /news?desk=deals (task #751 E1: the Markets page), /news?desk=news, /timeline(/SYMBOL).
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FeedItem } from "../lib/feed";
import type { DeskData } from "./desk";

vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/watchlist", () => ({ useWatchlist: () => ({ lists: [{ id: "a", name: "A", symbols: ["JWL"] }], meta: {} }) }));
vi.mock("../lib/portfolio", () => ({ usePortfolio: () => ({ holdings: [] }) }));
vi.mock("../newsSentiments/CompanySection", () => ({ CompanySection: ({ symbol }: { symbol: string }) => <div data-testid="company-section">{symbol}</div> }));

const TODAY = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
const minus = (n: number) => new Date(Date.parse(TODAY + "T00:00:00Z") - n * 86_400_000).toISOString().slice(0, 10);
const item = (o: Partial<FeedItem>): FeedItem => ({ id: 1, kind: "news", title: "x", symbol: "ACME", company: "Acme Ltd", source: "Exchange filing", link: "https://nsearchives.nseindia.in/a.pdf",
  date: TODAY, category: "General Updates", period: null, summary: null, auto: true, topic: "other", sentiment: null, ...o });
const ITEMS: Record<number, FeedItem> = {
  30: item({ id: 30, title: "General Updates: Jupiter Wagons Limited has informed the Exchange that it secures repeat order worth INR 128 crore", symbol: "JWL", company: "JUPITER WAGONS LIMITED",
    category: "Bagging/Receiving of orders/contracts", topic: "orders", sentiment: { score: 0.4, band: "positive" } as FeedItem["sentiment"] }),
  29: item({ id: 29, kind: "result", title: "Financial Results for the quarter", symbol: "PRICOLLTD", company: "Pricol Limited", category: "Financial Results", topic: "results",
    sentiment: { score: 0, band: "neutral" } as FeedItem["sentiment"] }),
  28: item({ id: 28, title: "Allotment of 24000 securities pursuant to ESOP", symbol: "ACME", company: "Acme Ltd", category: "ESOP/ESOS/ESPS", topic: "capital",
    sentiment: { score: null, band: "routine" } as unknown as FeedItem["sentiment"] }),
  27: item({ id: 27, title: "Acme Limited has informed the Exchange about Credit Rating", symbol: "ACME", company: "Acme Ltd", category: "Credit Rating", topic: "rating", date: minus(1) }),
};
const DESK = (): DeskData => ({
  v: 1, from: minus(6), to: TODAY, range: 7, n: 4, topics: ["orders", "results", "capital", "rating"], syms: ["JWL", "PRICOLLTD", "ACME"],
  cos: ["JUPITER WAGONS LIMITED", "Pricol Limited", "Acme Ltd"], cats: ["Bagging/Receiving of orders/contracts", "Financial Results", "ESOP/ESOS/ESPS", "Credit Rating"],
  id: [30, 29, 28, 27], d: [0, 0, 0, 1], tp: [0, 1, 2, 3], lv: [0, 0, 2, 1], tn: [3, 2, 0, 0], s: [0, 1, 2, 2], res: [0, 1, 0, 0], c: [0, 1, 2, 3],
});
const st = vi.hoisted(() => ({ asked: [] as string[] }));

beforeEach(() => {
  st.asked = [];
  try { localStorage.clear(); } catch { /* none */ }
  window.matchMedia = ((q: string) => ({ matches: /reduce/.test(q), media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false })) as unknown as typeof window.matchMedia;
  window.scrollTo = (() => undefined) as typeof window.scrollTo;
  Element.prototype.scrollIntoView = function () { /* jsdom has none */ };
  vi.stubGlobal("IntersectionObserver", class { observe() {} unobserve() {} disconnect() {} });
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const u = String(url);
    st.asked.push(u);
    if (u.includes("/api/filings/desk")) return new Response(JSON.stringify(DESK()));
    if (u.includes("/api/filings/items")) {
      const ids = decodeURIComponent(u.split("ids=")[1] || "").split(",").map(Number);
      return new Response(JSON.stringify({ items: ids.map((i) => ITEMS[i]).filter(Boolean) }));
    }
    return new Response("{}");
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

function Where() { const l = useLocation(); return <output data-testid="where">{l.pathname + l.search}</output>; }
async function page(url = "/news") {
  const { NewsFilingsPage, TimelineRedirect } = await import("./NewsFilingsPage");
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[url]}>
    <Routes>
      <Route path="/news" element={<><NewsFilingsPage /><Where /></>} />
      <Route path="/timeline" element={<TimelineRedirect />} />
      <Route path="/timeline/:symbol" element={<TimelineRedirect />} />
      <Route path="*" element={<Where />} />
    </Routes></MemoryRouter></QueryClientProvider>);
}

describe("task #752: News & filings on the one list of facets", () => {
  it("asks once for the period's facets, then only for the words of the rows on screen", async () => {
    await page();
    await screen.findAllByText(/secures repeat order worth INR 128 crore/i);
    expect(st.asked.filter((u) => u.includes("/api/filings/desk"))).toEqual(["/api/filings/desk?range=7"].map((p) => expect.stringContaining(p)));
    const items = st.asked.filter((u) => u.includes("/api/filings/items"));
    expect(items.length).toBeGreaterThan(0);
    expect(items.every((u) => decodeURIComponent(u.split("ids=")[1]).split(",").length <= 60)).toBe(true);
    expect(st.asked.some((u) => u.includes("/api/feed?") || u.includes("/api/feed/counts"))).toBe(false);
  });

  it("company names as the site writes them (no Limited, not in capitals); routine hidden and counted with a way to show it", async () => {
    await page();
    await screen.findAllByText(/secures repeat order worth INR 128 crore/i);
    expect(screen.getAllByText("Jupiter Wagons").length).toBeGreaterThan(0);
    expect(screen.queryByText("JUPITER WAGONS LIMITED")).toBeNull();
    const feed = () => within(document.querySelector<HTMLElement>(".ws2")!);   // the feed and the reader (the quiz may quote any filing)
    expect(feed().queryByText(/24000 securities/i)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /1 routine hidden · show/ }));
    expect(await feed().findAllByText(/24000 securities/i)).not.toHaveLength(0);
  });

  it("a row opens the reader: its tone, In brief (a fixed template, not AI) and the plain meaning; Save is kept in this browser", async () => {
    await page();
    await screen.findAllByText(/secures repeat order worth INR 128 crore/i);
    fireEvent.click(screen.getByRole("button", { name: /^Jupiter Wagons: .*Open details/ }));
    const reader = screen.getAllByRole("complementary", { name: "Reader" })[0];
    await within(reader).findByText("In brief");
    expect(within(reader).getByText("Fixed template, not AI")).toBeTruthy();
    expect(within(reader).getByText(/In plain words/i)).toBeTruthy();
    fireEvent.click(within(reader).getByRole("button", { name: "Save for later" }));
    await waitFor(() => expect(JSON.parse(localStorage.getItem("finlit-news-filings") || "{}").saved).toEqual([30]));
  });

  it("the period is kept in the address and asks the server for that period", async () => {
    await page("/news?range=30");
    await screen.findAllByText(/secures repeat order worth INR 128 crore/i);
    expect(st.asked.some((u) => u.includes("/api/filings/desk?range=30"))).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "7D" }));
    await waitFor(() => expect(screen.getByTestId("where").textContent).toBe("/news"));
  });

  it("never advises: the disclaimer is on the page", async () => {
    await page();
    const { FOOT } = await import("./NewsFilingsPage");
    expect(await screen.findByText(FOOT)).toBeTruthy();
    expect(FOOT).toMatch(/not investment advice/);
  });

  it("Decode the filing always has its six questions (02 §9): the week's own filings first, then the pack's own filing of each missing kind, with its date", async () => {
    await page();
    await screen.findAllByText(/secures repeat order worth INR 128 crore/i);
    const card = within((await screen.findByRole("heading", { name: "Decode the filing" })).closest(".card") as HTMLElement);
    // the week's own ESOP allotment comes first, as "filed this week"
    expect(await card.findByText("1 of 6")).toBeTruthy();
    expect(card.getByText(/Allotment of 24000 securities pursuant to ESOP/)).toBeTruthy();
    expect(card.getByText(/Filed this week by Acme\. What does it mean\?/)).toBeTruthy();
    fireEvent.click(card.getByRole("button", { name: "Employees got shares from their stock options" }));
    fireEvent.click(card.getByRole("button", { name: "Next filing →" }));
    // no Regulation 29 filing this week: the pack's own (Kratikal Tech, 9 Dec 2026), never called "this week"
    expect(await card.findByText("2 of 6")).toBeTruthy();
    expect(card.getByText(/Disclosure under Regulation 29\(2\)/)).toBeTruthy();
    expect(card.getByText(/An example: filed by Kratikal Tech on 9 Dec 2026\. What does it mean\?/)).toBeTruthy();
    expect(card.queryByText(/this week by Kratikal/)).toBeNull();
  });
});

// The pack's own test cases (03 §13), on the live-like list above in place of the sample: two High filings today (Jupiter Wagons' order, Pricol's
// results), one routine ESOP allotment (hidden at the start), one Medium credit rating yesterday; Jupiter Wagons is in the watchlist.
describe("task #752: the pack's eight test cases (03 §13)", () => {
  const feed = () => within(document.querySelector<HTMLElement>(".ws2")!);
  const rows = () => [...document.querySelectorAll<HTMLElement>(".ws2 .fmain")].map((b) => b.getAttribute("aria-label")!.split(":")[0]);
  const chip = (name: RegExp) => screen.getAllByRole("button", { name }).find((b) => b.hasAttribute("aria-pressed"))!;

  it("load: More closed, 7D on, routine hidden, the first filing worth a look of the newest day in the reader", async () => {
    await page();
    await screen.findAllByText(/secures repeat order worth INR 128 crore/i);
    expect(screen.getByRole("button", { name: /^More/ }).getAttribute("aria-expanded")).toBe("false");
    expect(chip(/^7D$/).getAttribute("aria-pressed")).toBe("true");
    expect(rows()).toEqual(["Jupiter Wagons", "Pricol", "Acme"]);
    const reader = screen.getAllByRole("complementary", { name: "Reader" })[0];
    await waitFor(() => expect(within(reader).getAllByText(/secures repeat order worth INR 128 crore/i).length).toBeGreaterThan(0));
  });

  it("Impact → High: only High rows, the Tone counts follow, and a pill says so", async () => {
    await page();
    await screen.findAllByText(/secures repeat order worth INR 128 crore/i);
    expect(chip(/^Not scored\s*1$/)).toBeTruthy();
    fireEvent.click(chip(/^High\s*2$/));
    expect(rows()).toEqual(["Jupiter Wagons", "Pricol"]);
    expect(chip(/^Not scored\s*0$/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Remove filter High impact" })).toBeTruthy();
  });

  it("a tone shows only the filings worded that way (here Neutral–positive: one filing)", async () => {
    await page();
    await screen.findAllByText(/secures repeat order worth INR 128 crore/i);
    fireEvent.click(chip(/^Neutral–positive\s*1$/));
    expect(rows()).toEqual(["Jupiter Wagons"]);
  });

  it("30D: real filings for 30 days, so no sample-only note", async () => {
    await page();
    await screen.findAllByText(/secures repeat order worth INR 128 crore/i);
    fireEvent.click(chip(/^30D$/));
    await waitFor(() => expect(st.asked.some((u) => u.includes("/api/filings/desk?range=30"))).toBe(true));
    expect(screen.queryByText(/sample|no data for 30/i)).toBeNull();
  });

  it("a Filing pulse cell filters the feed to that group and day, and the pills show both", async () => {
    await page();
    await screen.findAllByText(/secures repeat order worth INR 128 crore/i);
    fireEvent.click(screen.getByRole("button", { name: /· Results & meetings: 1 filing$/ }));
    expect(rows()).toEqual(["Pricol"]);
    expect(screen.getByRole("button", { name: "Remove filter Results & meetings" })).toBeTruthy();
    expect(screen.getAllByRole("button", { name: /^Remove filter \w{3} \d+ \w{3}$/ })).toHaveLength(1);
  });

  it("the bookmark in a row: filled, Saved 1, toast \"Saved for later · {company}\"", async () => {
    await page();
    await screen.findAllByText(/secures repeat order worth INR 128 crore/i);
    const mark = feed().getAllByRole("button", { name: "Save for later" })[0];
    fireEvent.click(mark);
    expect(mark.getAttribute("aria-pressed")).toBe("true");
    expect(chip(/^Saved\s*1$/)).toBeTruthy();
    expect((await screen.findAllByRole("status")).some((n) => n.textContent === "Saved for later · Jupiter Wagons")).toBe(true);
  });

  it("More → My names only: only the watchlist's and portfolio's companies", async () => {
    await page();
    await screen.findAllByText(/secures repeat order worth INR 128 crore/i);
    fireEvent.click(screen.getByRole("button", { name: /^More/ }));
    fireEvent.click(chip(/^My names only$/));
    expect(rows()).toEqual(["Jupiter Wagons"]);
  });

  it("reduced motion in the OS: the pack's block stops the row and title animations", async () => {
    const { readFileSync } = await import("node:fs");
    const { resolve } = await import("node:path");
    const css = readFileSync(resolve(__dirname, "news-filings-752.css"), "utf8");
    const at = css.indexOf("@media (prefers-reduced-motion:reduce)");
    expect(at).toBeGreaterThan(-1);
    expect(css.slice(at, at + 200)).toMatch(/:is\(#content\.nf752,#nf752-layer\) \* \{\s*transition: none!important;\s*animation: none!important;/);
  });
});

describe("task #752: the old addresses", () => {
  it("/news?desk=deals opens the Block and Bulk Deals page with its filters (task #751 E1)", async () => {
    await page("/news?desk=deals&side=sell");
    await waitFor(() => expect(screen.getByTestId("where").textContent).toBe("/markets/block-bulk-deals?side=sell"));
  });
  it("/news?desk=news opens the News Journal", async () => {
    await page("/news?desk=news");
    await waitFor(() => expect(screen.getByTestId("where").textContent).toBe("/news/journal"));
  });
  it("/timeline/SYMBOL (News sentiments, merged here) opens /news for that company over 90 days, with its own filings section below", async () => {
    await page("/timeline/acme");
    await waitFor(() => expect(screen.getByTestId("where").textContent).toBe("/news?co=ACME&range=90"));
    expect(await screen.findByTestId("company-section")).toBeTruthy();
  });
  it("/timeline opens /news", async () => {
    await page("/timeline");
    await waitFor(() => expect(screen.getByTestId("where").textContent).toBe("/news"));
  });
});

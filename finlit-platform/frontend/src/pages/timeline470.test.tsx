// @vitest-environment jsdom
// Task #470 (28 Nov 2026): "we need to add this section analyse company these are the filters and news filings, presenations etc come to this and
// sentiment analysis will be done here; you can remove it from the company report but give a button there which redirects to here".
//   - the Company timeline is a page under Analyse a company, with the picture's filters: Category (Top stories, My watchlist, My portfolio),
//     Duration (Today, Last 7, 30 and 90 days), Sentiment (Positive, Neutral, Negative) and Announcement type;
//   - every company: exchange news, results filings and documents (presentations, annual reports) from /api/feed, each with its sentiment;
//   - one company: the report's own filings (every feature kept) narrowed by the same filters, the Sentiment analysis, and its documents;
//   - the report's section is a button to /timeline/<SYMBOL> (rework222.test.tsx), and the page is free, as the section was.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import raw from "../lib/__fixtures__/events-TDPOWERSYS-19nov.json";
import type { Events } from "../lib/api";
import { isoMinus, todayIST, type FeedItem } from "../lib/feed";
import { MENU } from "../lib/nav";
import { CompanyFilings } from "../stock/NewsSection";
import { fromOf, sentKey } from "./CompanyTimeline";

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
const filters = () => screen.getByRole("complementary", { name: "Filters" });

describe("#470 the Company timeline page", () => {
  it("sits under Analyse a company, after the Company report, and is a route of the app at /timeline and /timeline/:symbol", () => {
    const company = MENU.find((g) => g.id === "company")!;
    expect(company.title).toBe("Analyse a company");
    expect(company.items.map((x) => x.to).slice(0, 2)).toEqual(["/research", "/timeline"]);
    const app = readFileSync(join(__dirname, "..", "App.tsx"), "utf8");
    expect(app).toContain('<Route path="timeline" element={<CompanyTimelinePage />} />');
    expect(app).toContain('<Route path="timeline/:symbol" element={<CompanyTimelinePage />} />');
  });

  it("has the picture's filters: Category, Duration, Sentiment and Announcement type, with Top stories and Last 30 days on; the page is free", async () => {
    const { container } = await page();
    await screen.findByText(/secures an order worth INR 128 crore/);
    expect(container.querySelector("header")!.getAttribute("data-plan")).toBe("free");
    const f = filters();
    expect([...f.querySelectorAll("legend, .ctl-legend")].map((x) => x.textContent)).toEqual(["Company", "Category", "Duration", "Sentiment", "Announcement type"]);
    const box = (n: string) => within(f).getByRole(n.startsWith("Last") || n === "Today" ? "radio" : "checkbox", { name: new RegExp("^" + n) }) as HTMLInputElement;
    expect(["Top stories", "My watchlist", "My portfolio"].map((n) => box(n).checked)).toEqual([true, false, false]);
    expect(["Today", "Last 7 days", "Last 30 days", "Last 90 days"].map((n) => box(n).checked)).toEqual([false, false, true, false]);
    expect(["Positive", "Neutral", "Negative"].map((n) => box(n).checked)).toEqual([false, false, false]);
    const sel = within(f).getByRole("combobox", { name: "Announcement type" }) as HTMLSelectElement;
    expect([...sel.options].map((o) => o.textContent)).toEqual(["All types", "Results", "Orders & contracts", "Management & board", "Deals & tie-ups", "Shares & fund raising", "Credit rating",
      "Regulatory & legal", "Meetings & votes", "Business updates", "Compliance filings", "Other updates", "Investor meets, presentations & reports"]);   // task #536: named for what it holds
  });

  it("every company: news, results filings and documents from the feed, filings only, in a 30-day window; each row with its sentiment, kind and PDF", async () => {
    await page();
    await screen.findByText(/secures an order worth INR 128 crore/);
    const list = st.asked.find((u) => u.startsWith("/api/feed?kind=news,result,document"))!;
    expect(list).toContain("filed=true");
    expect(list).toContain(`from_date=${isoMinus(today, 30)}&to_date=${today}`);
    expect(list).not.toContain("symbol=");
    const rows = [...document.querySelectorAll(".ctl-r")];
    expect(rows.length).toBe(3);   // the 45-day-old filing is outside 30 days
    expect(rows[0].textContent).toContain("Jupiter Wagons");
    expect(rows[0].querySelector(".snt")!.textContent).toContain("Clearly positive");
    expect(rows[1].querySelector(".ctl-k")!.textContent).toBe("Investor presentation");   // a presentation is named as one
    expect(rows[0].querySelector("a.ctl-sym")!.getAttribute("href")).toBe("/timeline/JWL");
    expect(rows[0].querySelector("a.ctl-rep")!.getAttribute("href")).toBe("/stocks/JWL");
    expect(rows[0].querySelector("a.ctl-open")!.getAttribute("href")).toMatch(/^https:/);
  });

  it("Sentiment narrows the list: Positive keeps the positive bands, Negative adds the negative ones; Last 90 days shows the older filing", async () => {
    await page();
    await screen.findByText(/secures an order worth INR 128 crore/);
    const f = filters();
    fireEvent.click(within(f).getByRole("checkbox", { name: "Positive" }));
    expect([...document.querySelectorAll(".ctl-r")].map((r) => r.querySelector(".ctl-rb p")!.textContent)).toEqual([expect.stringContaining("secures an order")]);
    expect(document.querySelector(".ctl-bar")!.textContent).toContain("1 item of 3 loaded");
    fireEvent.click(within(f).getByRole("checkbox", { name: "Negative" }));
    expect(document.querySelectorAll(".ctl-r").length).toBe(2);
    fireEvent.click(within(f).getByRole("checkbox", { name: "Positive" }));
    fireEvent.click(within(f).getByRole("checkbox", { name: "Negative" }));
    fireEvent.click(within(f).getByRole("radio", { name: "Last 90 days" }));
    await waitFor(() => expect(document.querySelectorAll(".ctl-r").length).toBe(4));
    expect(st.asked.filter((u) => u.startsWith("/api/feed?kind=news,result,document")).pop()).not.toContain("from_date=");   // 90 days is longer than the server's window: cut on the page
  });

  it("Announcement type asks the feed for that topic; My watchlist asks for the watchlist's companies, and with none it says how to add them", async () => {
    st.wl = ["TCS", "INFY"];
    await page();
    await screen.findByText(/secures an order worth INR 128 crore/);
    const f = filters();
    fireEvent.change(within(f).getByRole("combobox", { name: "Announcement type" }), { target: { value: "documents" } });
    await waitFor(() => expect(st.asked.some((u) => u.includes("topic=documents"))).toBe(true));
    fireEvent.click(within(f).getByRole("checkbox", { name: /^My watchlist/ }));
    expect((within(f).getByRole("checkbox", { name: /^Top stories/ }) as HTMLInputElement).checked).toBe(false);
    await waitFor(() => expect(st.asked.some((u) => u.includes("symbol=TCS%2CINFY") || u.includes("symbol=TCS,INFY"))).toBe(true));
    fireEvent.click(within(f).getByRole("checkbox", { name: /^My watchlist/ }));
    fireEvent.click(within(f).getByRole("checkbox", { name: /^My portfolio/ }));
    expect(await screen.findByText("No companies here yet")).toBeTruthy();
  });

  it("one company: the report's filings with every feature, the Sentiment analysis card, its documents, and a link back to the report", async () => {
    const { container } = await page("/timeline/TDPOWERSYS");
    await screen.findByText("Show all 24");
    expect(container.querySelector(".ctl-co h2")!.textContent).toBe("TD Power Systems Ltd");
    expect(screen.getByRole("link", { name: /Company report/ }).getAttribute("href")).toBe("/stocks/TDPOWERSYS");
    expect(container.querySelector(".plain")!.textContent).toContain("TD Power Systems has made 24 filings with NSE");
    expect(container.querySelectorAll("a.nf-h").length).toBe(4);
    expect(container.querySelector("#filing-scores")).not.toBeNull();                         // the Sentiment analysis
    expect(container.querySelector("#fs-title")!.textContent).toBe("Sentiment analysis");
    // Category is for every company; Duration adds "Every filing held", the default here; the types are the report's filing groups
    const f = filters();
    expect(within(f).getByRole("checkbox", { name: /^Top stories/ }).matches(":disabled")).toBe(true);   // inside the disabled Category fieldset
    expect((within(f).getByRole("radio", { name: "Every filing held" }) as HTMLInputElement).checked).toBe(true);
    const sel = within(f).getByRole("combobox", { name: "Announcement type" }) as HTMLSelectElement;
    expect([...sel.options].map((o) => o.value)).toEqual(["", "res", "div", "inv", "ord", "shr", "oth"]);
    // the type drives the group chips
    fireEvent.change(sel, { target: { value: "shr" } });
    expect(container.querySelector(".nf-f .chip-b.on")!.textContent).toMatch(/^Shares & fund raising 9/);
    // the documents of the company, from the feed: the documents themselves, not the meeting notices the filings list already has
    await screen.findByText("Annual report 2025-26");   // task #542 item 23: filing titles in sentence case
    expect(screen.queryByText("Updates: schedule of analyst meet")).toBeNull();
    expect(container.querySelector(".ctl-docs .card-h .s")!.textContent).toBe("1 document");
  });
});

describe("#470 CompanyFilings with the timeline's filters", () => {
  const wrap = (el: React.ReactElement) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{el}</MemoryRouter></QueryClientProvider>);
  it("a first day keeps the filings from that day on; the simple words still describe every filing held", () => {
    const { container: c } = wrap(<CompanyFilings e={EV} name="TD Power Systems Ltd" filter={{ from: "2026-11-01" }} />);
    const months = [...c.querySelectorAll(".nf-mo:not(.nf-hid) .nf-m")].map((m) => m.textContent);
    expect(months).toEqual(["November 2026"]);
    expect(c.querySelector(".plain")!.textContent).toContain("24 filings");
    expect(c.querySelector(".nf-f .chip-b")!.textContent).not.toBe("All 24");
  });
  it("a sentiment that keeps nothing says so and how to widen it", () => {
    const { container: c } = wrap(<CompanyFilings e={EV} name="TD Power Systems Ltd" filter={{ keep: () => false }} />);
    expect(c.querySelector(".nf-none")!.textContent).toBe("No filing of this company matches these filters. Widen the dates, the sentiment or the type.");
    expect(c.querySelectorAll(".nf-r").length).toBe(0);
  });
  it("the sentiment boxes: five bands in three words, and routine or not scored as the fourth; the durations count back from today", () => {
    expect([sentKey({ score: 0.7, band: "clearly_positive" }), sentKey({ score: 0.2, band: "positive" }), sentKey({ score: 0, band: "neutral" }), sentKey({ score: -0.2, band: "negative" }),
      sentKey({ score: -0.8, band: "clearly_negative" }), sentKey({ score: null, band: "routine" }), sentKey(null)]).toEqual(["pos", "pos", "neu", "neg", "neg", "rt", "rt"]);
    expect([fromOf("0", "2026-11-28"), fromOf("7", "2026-11-28"), fromOf("90", "2026-11-28"), fromOf("all", "2026-11-28")]).toEqual(["2026-11-28", "2026-11-21", "2026-08-30", undefined]);
  });
});

describe("#480 the page is called News sentiments", () => {
  it("the menu entry under Analyse a company reads News sentiments (it read Company timeline); the address stays /timeline and the old name still finds it", async () => {
    const company = MENU.find((g) => g.id === "company")!;
    const it480 = company.items.find((x) => x.to === "/timeline")!;
    expect(it480.label ?? (it480 as unknown as { name: string }).name).toBe("News sentiments");
    expect(JSON.stringify(company)).not.toContain("Company timeline");
    const { ALIASES } = await import("../lib/nav");
    expect(ALIASES["/timeline"]).toContain("company timeline");
  });
  it("the page's heading and the browser tab say News sentiments", async () => {
    await page();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("News sentiments");
    expect(readFileSync(join(__dirname, "CompanyTimeline.tsx"), "utf8")).toMatch(/useDocTitle\(one \? `\$\{co\}: filings, news & sentiment` : "News sentiments",/);
  });
});

describe("#498 no count after a day heading of the Timeline", () => {
  it("each day heading is the date alone (it read \"Today · Tue, 1 Dec3\"); the bar above still says how many items are shown", async () => {
    st.items = [st.items[0], { ...(st.items[0] as FeedItem), id: 10, title: "Second filing today" }, st.items[1]];
    await page();
    await screen.findByText(/Second filing today/);
    const heads = [...document.querySelectorAll(".ctl-day h3")];
    const { dayLabel } = await import("../lib/feed");
    expect(heads.map((h) => h.textContent)).toEqual([dayLabel(today), dayLabel(isoMinus(today, 3))]);
    expect(document.querySelectorAll(".ctl-day h3 span, .ctl-day h3 b").length).toBe(0);
    expect(document.querySelector(".ctl-bar")!.textContent).toMatch(/^3 items shown/);
  });
  it("the page's stylesheet no longer styles a count in the day heading", () => {
    expect(readFileSync(join(__dirname, "..", "styles/company-timeline.css"), "utf8")).not.toContain(".ctl-day h3 span");
  });
});

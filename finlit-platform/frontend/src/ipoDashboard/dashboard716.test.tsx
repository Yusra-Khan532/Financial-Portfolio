// @vitest-environment jsdom
// Task #716 (Chinmay Jain, 13 Dec 2026: "make these ui changes in IPO …", with the team's "IPO dashboard" design pack): /ipo is the pack's page on the
// site's own data. Every rule here fails on the page before (pages/Ipo.tsx of task #329 had no status tabs, no card grid with the journey bar, no
// listing-day chart, no compare and no lot calculator): the status tabs and their counts, the address (?view=now|all|deals, tab and filters,
// ?open=<id>), the card grid and its blanks with reasons, the quick filters, the watchlist, compare, the details panel and its lot calculator, the
// Listed chart and table, the empty states, and no advice wording anywhere.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Ipo } from "../lib/ipo";

const st = vi.hoisted(() => ({ data: [] as unknown[], loading: false, error: false }));
const HIST = vi.hoisted(() => ({ items: [] as unknown[], asOf: "2026-12-14", updatedAt: null, note: "",
  sources: { issue: { name: "InvestorGain", url: "https://www.investorgain.com/", what: "" }, nse: { name: "NSE", url: null, what: "" }, prices: { name: "NSE", url: null, what: "" } } }));
// task #927: no offer document is held in these tests (the button has its own: components/ipo/ReadDrhp.test.tsx)
vi.mock("../lib/ipoDocs", async (orig) => ({ ...(await orig<typeof import("../lib/ipoDocs")>()), useIpoDocIndex: () => ({ data: { docs: {}, notPublic: [] }, isError: false }) }));
vi.mock("../lib/deals", async (orig) => ({ ...(await orig<typeof import("../lib/deals")>()), useIpoDeals: () => ({ data: undefined, isLoading: true, isError: false }) }));
vi.mock("../lib/ipo", async (orig) => ({ ...(await orig<typeof import("../lib/ipo")>()), useIpos: () => ({ data: st.loading ? undefined : st.data, isLoading: st.loading, isError: st.error, refetch: () => undefined }),
  useGmpRecord: () => ({ data: undefined, isLoading: false, isError: false }) }));
vi.mock("../lib/ipoHistory", async (orig) => ({ ...(await orig<typeof import("../lib/ipoHistory")>()), useIpoHistory: () => ({ data: HIST, isLoading: false, isError: false }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../components/ChartHelp", () => ({ ChartHelp: () => null }));
import { IpoPage } from "../pages/Ipo";

const mk = (o: Partial<Ipo>): Ipo => ({ id: 1, name: "Acme Ltd", symbol: null, kind: "mainboard", sector: null, status: "open", openDate: "2026-12-11", closeDate: "2026-12-15", listingDate: "2026-12-18",
  priceLow: 120, priceHigh: 127, lotSize: 118, issueSizeCr: 733, listingPrice: null, note: null, link: null, updatedAt: "2026-12-14T08:01:28+00:00", source: "FinEdge", ...o });
const atom = mk({ id: 11, name: "ATOMBERG TECHNOLOGIES LIMITED", symbol: "ATOMBERG", sector: "Consumer Electronics", recordId: 1929,
  details: { exchange: ["BSE"], subscription: { overall: 1.28, qib: 2.5, retail: 0.8 }, gmp: { rupees: 63, pct: 49.6, source: "InvestorGain" }, registrar: "MUFG Intime", leadManagers: ["Axis Capital"],
    allotmentDate: "2026-12-16", refundDate: "2026-12-17", creditDate: "2026-12-17", freshIssueCr: 425, ofsCr: 905, docs: { rhp: "https://example.org/rhp.pdf" } } });
const oravel = mk({ id: 12, name: "ORAVEL STAYS LIMITED", symbol: "PRISMOYO", priceLow: 12, priceHigh: 13, lotSize: null, listingDate: null, issueSizeCr: 1996.63, details: { exchange: ["BSE"], subscription: { overall: 0.33 } } });
const govin = mk({ id: 13, name: "Govindah Nutrition Limited", symbol: "GOVIN", kind: "sme", closeDate: "2026-12-14", priceLow: 169, priceHigh: 178, lotSize: 800, issueSizeCr: 72, details: { exchange: ["NSE"] } });
const alps = mk({ id: 14, name: "Alps Digital Devices Limited", symbol: "ADD", kind: "sme", status: "upcoming", openDate: "2026-12-15", closeDate: "2026-12-17", listingDate: "2026-12-22", priceLow: 112, priceHigh: 118, lotSize: 1200, details: { exchange: ["NSE"] } });
const veritas = mk({ id: 15, name: "Veritas Finance Limited", symbol: "VERITASFIN", status: "closed", openDate: "2026-12-09", closeDate: "2026-12-11", listingDate: "2026-12-16", details: { exchange: ["BSE"], subscription: { overall: 0.11 } } });
const yogi = mk({ id: 16, name: "Yogiraj Powertech Limited", symbol: "YOGIRAJ", kind: "sme", status: "listed", openDate: "2026-12-07", closeDate: "2026-12-09", listingDate: "2026-12-14", priceLow: 81, priceHigh: 81,
  listingPrice: 81, recordId: 2258, details: { exchange: ["NSE"], subscription: { overall: 1.75 }, gmp: { rupees: 1, pct: 1.23, source: "InvestorGain" } } });
const encube = mk({ id: 17, name: "Encube Ethicals Limited", status: "listed", openDate: "2026-12-03", closeDate: "2026-12-05", listingDate: "2026-12-10", priceHigh: 657, listingPrice: 950,
  details: { exchange: ["NSE", "BSE"], subscription: { overall: 1.62 }, gmp: { rupees: 213, pct: 32.4, source: "InvestorGain" } } });
const cloud = mk({ id: 18, name: "Cloud Interiors Limited", kind: "sme", status: "listed", openDate: "2026-12-08", closeDate: "2026-12-10", listingDate: "2026-12-14", priceHigh: 66, listingPrice: 63, details: { exchange: ["NSE"] } });
const notListed = mk({ id: 19, name: "Stuck Co Ltd", status: "not_listed", openDate: "2026-11-01", closeDate: "2026-11-03", listingDate: null });
const ALL = [atom, oravel, govin, alps, veritas, yogi, encube, cloud, notListed];

const Where = () => { const l = useLocation(); return <output data-testid="at">{l.pathname + l.search}</output>; };
const page = (url = "/ipo") => render(<MemoryRouter initialEntries={[url]}><Routes><Route path="/ipo" element={<><IpoPage /><Where /></>} /><Route path="/ipo/:id" element={<Where />} /><Route path="/login" element={<Where />} /></Routes></MemoryRouter>);
const at = () => screen.getByTestId("at").textContent!;
const tab = (n: RegExp) => screen.getByRole("tab", { name: n });
const cardNames = () => [...document.querySelectorAll(".ipd-ipc .ipd-nmx")].map((e) => e.textContent);
const ADVICE = /\b(buy|sell|hold|avoid|accumulate|target|best|recommend\w*|multibagger|top pick|subscribe now|apply now|you should)\b|(^|[.!?]\s+)Apply\b/i;

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-12-14T06:00:00Z"));   // 11:30 IST on 14 Dec
  st.data = ALL; st.loading = false; st.error = false;
  window.scrollTo = vi.fn() as unknown as typeof window.scrollTo;
  try { localStorage.clear(); } catch { /* none */ }
});
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("the page head and the status tabs (pack: Page head, Status tabs)", () => {
  it("breadcrumb, 'IPO dashboard', the search and the Type / Exchange / Sort selects with counts, the meta line; no second logo, theme button or Sign in", () => {
    page();
    expect(screen.getByRole("navigation", { name: "Breadcrumb" }).textContent).toBe("Home›IPO");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("IPO dashboard");
    expect(screen.getByPlaceholderText("Search for any IPO")).toBeTruthy();
    expect([...screen.getByLabelText("Type").querySelectorAll("option")].map((o) => o.textContent)).toEqual(["All types (8)", "Mainboard (4)", "SME (4)"]);
    expect([...screen.getByLabelText("Exchange").querySelectorAll("option")].map((o) => o.textContent)).toEqual(["All exchanges", "NSE (5)", "BSE (4)"]);
    expect([...screen.getByLabelText("Sort by").querySelectorAll("option")].map((o) => o.textContent)).toEqual(["Closing soonest", "Subscription", "Issue size"]);
    const meta = document.querySelector(".ipd-meta")!.textContent!;
    expect(meta).toContain("Last updated 14 Dec 2026"); expect(meta).toContain("Add IPO dates to Google Calendar"); expect(meta).toContain("About GMP");
    expect(screen.getByRole("link", { name: /Add IPO dates to Google Calendar/ }).getAttribute("href")).toBe("/login?next=%2Fipo");   // a visitor signs in first
    expect(screen.queryByRole("button", { name: /Sign in|Switch to (dark|light)|Search FinLit/ })).toBeNull();
  });
  it("four tabs with their counts; Open is the default; a Not listed issue is in none of them", () => {
    page();
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["Open3", "Upcoming1", "Closed1", "Listed3"]);
    expect(tab(/^Open/).getAttribute("aria-selected")).toBe("true");
    expect(screen.getByRole("heading", { level: 2, name: "Open IPO" })).toBeTruthy();
    expect(document.body.textContent).not.toContain("Stuck Co");
  });
  it("a tab changes the address (tab=…), keeps search and Type, and the Sort options follow the tab", () => {
    page("/ipo?view=now&q=a&type=sme");
    fireEvent.click(tab(/^Upcoming/));
    expect(at()).toBe("/ipo?q=a&type=sme&tab=upcoming");
    expect(screen.getByRole("heading", { level: 2, name: "Upcoming IPO" })).toBeTruthy();
    expect([...screen.getByLabelText("Sort by").querySelectorAll("option")].map((o) => o.textContent)).toEqual(["Opening soonest", "Issue size"]);
    fireEvent.click(tab(/^Listed/));
    expect([...screen.getByLabelText("Sort by").querySelectorAll("option")].map((o) => o.textContent)).toEqual(["Recently listed", "Listing gain", "GMP said", "Subscription", "Issue size", "Issue price", "Listing price"]);
  });
  it("?view=now keeps working, and search, Type, Exchange and Sort live in the address", () => {
    page("/ipo?view=now");
    expect(tab(/^Open/).getAttribute("aria-selected")).toBe("true");
    fireEvent.change(screen.getByLabelText("Type"), { target: { value: "mainboard" } });
    fireEvent.change(screen.getByLabelText("Exchange"), { target: { value: "BSE" } });
    fireEvent.change(screen.getByLabelText("Sort by"), { target: { value: "subs" } });
    expect(at()).toBe("/ipo?view=now&type=mainboard&ex=BSE&sort=subs");
    expect(cardNames()).toEqual(["Atomberg Technologies", "Oravel Stays"]);
    fireEvent.change(screen.getByPlaceholderText("Search for any IPO"), { target: { value: "atom" } });
    expect(cardNames()).toEqual(["Atomberg Technologies"]);
    expect(at()).toContain("q=atom");
  });
});

describe("the card grid (pack: IPO card)", () => {
  it("one card per issue with tile, name without 'Limited', Board and Exchange tags, the countdown pill, the journey bar and the facts", () => {
    page();
    expect(cardNames()).toEqual(["Govindah Nutrition", "Atomberg Technologies", "Oravel Stays"]);   // Closing soonest
    const card = document.querySelector('[data-ipo="11"]') as HTMLElement;
    expect(card.querySelector(".ipd-tile")!.textContent).toBe("AT");
    expect([...card.querySelectorAll(".ipd-qb")].map((e) => e.textContent)).toEqual(["Mainboard", "BSE"]);
    expect(card.querySelector(".ipd-chipw")!.textContent).toBe("Closes tomorrow");
    expect(card.querySelector(".ipd-jr")).toBeTruthy();
    for (const t of ["Open date11 Dec", "Close date15 Dec", "Listing date18 Dec", "Issue size₹733 Cr", "Price band₹120 – ₹127", "Lot size118"]) expect(card.textContent).toContain(t);
    expect(card.textContent).toContain("1 lot at upper band ₹14,986 · 118 shares");
    expect(card.querySelector(".ipd-foot__v")!.textContent).toBe("1.28x");
    expect(card.textContent).toContain("GMP (unofficial) ₹63 · +49.6%");
    expect(document.querySelector('[data-ipo="13"] .ipd-chipw')!.classList.contains("ipd-pulse")).toBe(true);   // closes today: the amber pulse
  });
  it("every blank says why: TBA listing, lot size not announced, GMP not recorded, bid count not recorded", () => {
    page();
    const ora = document.querySelector('[data-ipo="12"]') as HTMLElement;
    expect(ora.textContent).toContain("Listing dateTBA");
    expect(ora.textContent).toContain("Lot size not announced yet");
    expect(ora.textContent).toContain("GMP (unofficial) — not recorded");
    const gov = document.querySelector('[data-ipo="13"]') as HTMLElement;
    expect(gov.querySelector(".ipd-foot__v")!.textContent).toBe("—");
    expect(gov.textContent).toContain("Bid count not recorded yet");
  });
  it("no nested buttons: the card's open button, the star and Compare are siblings", () => {
    page();
    expect(document.querySelectorAll(".ipd-ipc button button")).toHaveLength(0);
    expect(screen.getByRole("button", { name: "Open Atomberg Technologies IPO details" })).toBeTruthy();
  });
  it("Upcoming cards show the opening day in the footer, and the seven-week timeline sits under them", () => {
    page("/ipo?tab=upcoming");
    const card = document.querySelector('[data-ipo="14"]') as HTMLElement;
    expect(card.querySelector(".ipd-foot__k")!.textContent).toBe("Bidding opens");
    expect(card.querySelector(".ipd-foot__v")!.textContent).toBe("Tue, 15 Dec");
    expect(card.querySelector(".ipd-chipw")!.textContent).toBe("Opens tomorrow");
    expect(screen.getByLabelText("Next seven weeks")).toBeTruthy();
  });
  it("Closed cards count down to the listing", () => {
    page("/ipo?tab=closed");
    expect(document.querySelector('[data-ipo="15"] .ipd-chipw')!.textContent).toBe("Lists in 2 days");
  });
});

describe("quick filters, watchlist and compare", () => {
  it("quick filters show their counts, combine with AND, and Clear resets them", () => {
    page();
    const chip = (n: RegExp) => screen.getByRole("button", { name: n });
    expect(chip(/^Closing within a day/).textContent).toBe("Closing within a day3");
    expect(chip(/^Fully bid/).textContent).toBe("Fully bid (1x+)1");
    expect(chip(/^Under ₹20,000/).textContent).toBe("Under ₹20,000 to apply1");
    fireEvent.click(chip(/^Fully bid/));
    expect(cardNames()).toEqual(["Atomberg Technologies"]);
    expect(chip(/^Fully bid/).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(cardNames()).toHaveLength(3);
  });
  it("the star keeps the IPO in this browser's watchlist; ★ Watchlist then shows only it", () => {
    page();
    fireEvent.click(screen.getByRole("button", { name: "Add to watchlist: Oravel Stays" }));
    expect(JSON.parse(localStorage.getItem("finlit-ipo-watchlist")!)).toEqual(["PRISMOYO"]);
    expect(document.querySelector(".ipd-toast")!.textContent).toContain("Watching Oravel Stays");
    fireEvent.click(screen.getByRole("button", { name: /^★ Watchlist/ }));
    expect(cardNames()).toEqual(["Oravel Stays"]);
  });
  it("Compare: the tray asks for one more, then compares 2–3 side by side in a real table; the lowest minimum and highest subscription are green; Esc closes", () => {
    page();
    fireEvent.click(screen.getByRole("button", { name: "Compare: Atomberg Technologies" }));
    const tray = screen.getByRole("region", { name: "Compare tray" });
    expect(tray.textContent).toContain("Pick one more");
    expect(within(tray).getByRole("button", { name: "Compare side by side" })).toHaveProperty("disabled", true);
    fireEvent.click(screen.getByRole("button", { name: "Compare: Govindah Nutrition" }));
    fireEvent.click(within(tray).getByRole("button", { name: "Compare side by side" }));
    const dlg = screen.getByRole("dialog", { name: "Compare IPO" });
    expect([...dlg.querySelectorAll("tbody th")].map((t) => t.textContent)).toEqual(["Status", "Board · exchange", "Price band", "Minimum amount", "Lot size", "Issue size", "Dates", "Subscribed", "GMP (unofficial)", "Sector", "Offer document"]);
    expect([...dlg.querySelectorAll("td.is-best")].map((t) => t.textContent)).toEqual(["₹14,986", "1.28x"]);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});

describe("the details panel and the lot calculator (pack: Details panel)", () => {
  it("opens from a card with focus on Close; the minimum amount written out; the calculator steps; ‹ › move and reset the lots; Esc closes", () => {
    page();
    fireEvent.click(screen.getByRole("button", { name: "Open Atomberg Technologies IPO details" }));
    const dr = screen.getByRole("dialog", { name: "Atomberg Technologies" });
    expect(document.activeElement).toBe(within(dr).getByRole("button", { name: "Close" }));
    expect(dr.textContent).toContain("IPO details · 2 of 3");
    expect(dr.textContent).toContain("118 shares (one lot) × ₹127 (upper end of the price band) = ₹14,986");
    fireEvent.click(within(dr).getByRole("button", { name: "One lot more" }));
    expect(dr.querySelector(".ipd-calc__amt")!.textContent).toContain("₹29,972");
    expect(dr.textContent).toContain("Within the ₹2 lakh limit for a retail application. Up to 13 lots fit.");
    for (const t of ["Qualified institutional buyers", "MUFG Intime", "Axis Capital", "Fresh issue", "Offer for sale", "Allotment", "Shares credited", "Latest GMP · unofficial"]) expect(dr.textContent).toContain(t);
    expect(within(dr).getByRole("link", { name: "Red herring prospectus" }).getAttribute("href")).toBe("https://example.org/rhp.pdf");
    expect(within(dr).getByRole("link", { name: "Full report →" }).getAttribute("href")).toBe("/ipo/1929");
    fireEvent.click(within(dr).getByRole("button", { name: "Next IPO" }));
    const d2 = screen.getByRole("dialog", { name: "Oravel Stays" });
    expect(d2.textContent).toContain("3 of 3");
    expect(d2.textContent).toContain("The lot size has not been announced yet, so the minimum amount is not known.");
    expect(within(d2).getByRole("button", { name: "Next IPO" })).toHaveProperty("disabled", true);
    expect(d2.textContent).toContain("No full report yet: this issue is not in FinLit's IPO record.");
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });
  it("SME: the offer-document note in place of the ₹2 lakh meter", () => {
    page();
    fireEvent.click(screen.getByRole("button", { name: "Open Govindah Nutrition IPO details" }));
    const dr = screen.getByRole("dialog");
    expect(dr.textContent).toContain("SME issues set their own minimum application in the offer document.");
    expect(dr.querySelector('.ipd-calc .ipd-meter[title="Share of the ₹2 lakh retail limit"]')).toBeNull();
  });
  it("?open=<id> opens that IPO's details (also a listed one) and the parameter goes; an unknown id leaves the page as it was", () => {
    page("/ipo?open=12");
    expect(screen.getByRole("dialog", { name: "Oravel Stays" })).toBeTruthy();
    expect(at()).toBe("/ipo");
    cleanup();
    page("/ipo?open=16");
    expect(screen.getByRole("dialog", { name: "Yogiraj Powertech" }).textContent).toContain("Listing-day performance");
    cleanup();
    page("/ipo?open=999");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(cardNames()).toHaveLength(3);
  });
});

describe("the Listed tab (pack: Listed tab)", () => {
  it("the diverging chart's summary, and the table: sticky company column, sortable headers with aria-sort, blanks with reasons", () => {
    page("/ipo?tab=listed");
    expect(screen.getByRole("heading", { level: 2, name: "Recently listed IPO" })).toBeTruthy();
    expect(document.querySelector(".ipd-chart__s")!.textContent).toBe("1 listed above issue price · 1 flat · 1 below · average +13.4%");
    expect(document.querySelectorAll(".ipd-lb")).toHaveLength(3);
    const heads = [...document.querySelectorAll(".ipd-t thead th")].map((t) => t.textContent);
    expect(heads).toEqual(["Company", "Listed ↓", "Issue price", "Listing price", "Listing gain", "GMP said", "Subscribed", "Issue size", "Offer document"]);
    const names = () => [...document.querySelectorAll(".ipd-t tbody .ipd-nm__n")].map((e) => e.textContent);
    expect(names()).toEqual(["Cloud Interiors", "Yogiraj Powertech", "Encube Ethicals"]);
    fireEvent.click(screen.getByRole("button", { name: /^Listing gain/ }));
    expect(names()).toEqual(["Encube Ethicals", "Yogiraj Powertech", "Cloud Interiors"]);
    expect(screen.getByRole("button", { name: /^Listing gain/ }).closest("th")!.getAttribute("aria-sort")).toBe("descending");
    fireEvent.click(screen.getByRole("button", { name: /^Listing gain/ }));
    expect(names()).toEqual(["Cloud Interiors", "Yogiraj Powertech", "Encube Ethicals"]);
    expect(screen.getByRole("button", { name: /^Listing gain/ }).closest("th")!.getAttribute("aria-sort")).toBe("ascending");
    expect(at()).toBe("/ipo?tab=listed&sort=gain&dir=asc");
    const cloudRow = [...document.querySelectorAll(".ipd-t tbody tr")].find((r) => r.textContent!.includes("Cloud"))!;
    expect(cloudRow.querySelectorAll("td")[5].getAttribute("title")).toBe("No GMP was recorded before listing");
  });
  it("hovering a bar lights its row; a company with a FinLit IPO report opens it, the others their details", () => {
    page("/ipo?tab=listed");
    fireEvent.mouseEnter(screen.getByRole("button", { name: "Encube Ethicals: +44.6%" }));
    expect(document.querySelectorAll(".ipd-t tbody tr.is-hot")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Cloud Interiors: details" }));
    expect(screen.getByRole("dialog", { name: "Cloud Interiors" }).textContent).toContain("−4.5%");
    fireEvent.keyDown(document, { key: "Escape" });
    fireEvent.click(screen.getByRole("button", { name: "Yogiraj Powertech: full IPO report" }));
    expect(at()).toBe("/ipo/2258");
  });
  it("Exchange works on the Listed tab (the API sends the exchange of past listings)", () => {
    page("/ipo?tab=listed&ex=BSE");
    expect([...document.querySelectorAll(".ipd-t tbody .ipd-nm__n")].map((e) => e.textContent)).toEqual(["Encube Ethicals"]);
  });
  it("every IPO since 2020: the second scope of Listed (?view=all), the old view unchanged inside", () => {
    page("/ipo?tab=listed");
    fireEvent.click(screen.getByRole("button", { name: /^Every IPO since 2020/ }));
    expect(at()).toBe("/ipo?view=all&status=listed");
    expect(tab(/^Listed/).getAttribute("aria-selected")).toBe("true");
    expect(screen.getByRole("button", { name: /^Every IPO since 2020/ }).getAttribute("aria-pressed")).toBe("true");
    expect(document.querySelector(".ipd-legacy")).toBeTruthy();
    expect(screen.queryByPlaceholderText("Search for any IPO")).toBeNull();   // the old view has its own search and filters
    fireEvent.click(screen.getByRole("button", { name: /^Last 30 days/ }));
    expect(at()).toBe("/ipo?tab=listed");
  });
});

describe("empty states and loading: every blank says why", () => {
  it("no open issue today: the reason and a link to Upcoming; with no data at all every tab says why", () => {
    st.data = [alps];
    page("/ipo?tab=open");
    expect(document.querySelector(".ipd-empty")!.textContent).toBe("No IPO is open for bidding today (India time). See the 1 upcoming");
    cleanup(); st.data = [];
    page("/ipo?tab=listed");
    expect(document.querySelector(".ipd-empty")!.textContent).toContain("No IPO has listed in the last 30 days.");
  });
  it("a filter that matches nothing offers Clear filters", () => {
    page("/ipo?q=zzz");
    expect(document.querySelector(".ipd-empty")!.textContent).toBe("No IPO matches these filters. Clear filters");
    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(cardNames()).toHaveLength(3);
  });
  it("with no tab in the address and nothing open, the first tab with issues opens", () => {
    st.data = [alps, yogi];
    page("/ipo");
    expect(tab(/^Upcoming/).getAttribute("aria-selected")).toBe("true");
  });
  it("loading and error states say so", () => {
    st.loading = true;
    page();
    expect(document.querySelector(".ipd-empty[role=status]")!.textContent).toBe("Loading the IPO calendar…");
    cleanup(); st.loading = false; st.error = true; st.data = undefined as unknown as unknown[];
    page();
    expect(screen.getByRole("alert").textContent).toContain("could not be loaded just now");
  });
});

describe("?view=deals: the bulk & block deals and the anchor lock-ins moved to News & filings (task #727), then to their Markets page (task #751 E1)", () => {
  it("the old address opens the Block and Bulk Deals page, its filters kept", () => {
    render(<MemoryRouter initialEntries={["/ipo?view=deals&q=MPHASIS&period=30d"]}><Routes><Route path="/ipo" element={<IpoPage />} /><Route path="/markets/block-bulk-deals" element={<Where />} /></Routes></MemoryRouter>);
    expect(screen.getByTestId("at").textContent).toBe("/markets/block-bulk-deals?q=MPHASIS&period=30d");
  });
  it("the dashboard links to it from the source card", () => {
    page();
    expect(screen.getByRole("link", { name: "Block and Bulk Deals →" }).getAttribute("href")).toBe("/markets/block-bulk-deals");
  });
});

describe("describe, never advise; GMP always unofficial; the disclaimer stays", () => {
  it("no advice word in any tab, the details panel, the compare window or the FAQ answers", () => {
    page();
    const texts: string[] = [];
    for (const t of [/^Open/, /^Upcoming/, /^Closed/, /^Listed/]) { fireEvent.click(tab(t)); texts.push(document.body.textContent!); }
    fireEvent.click(tab(/^Open/));
    for (const b of screen.getAllByRole("button", { name: /^Open .* IPO details$/ })) {
      fireEvent.click(b); texts.push(screen.getByRole("dialog").textContent!); fireEvent.keyDown(document, { key: "Escape" });
    }
    for (const q of screen.getAllByRole("button", { expanded: false }).filter((b) => b.classList.contains("ipd-acc"))) { fireEvent.click(q); texts.push(q.parentElement!.textContent!); }
    fireEvent.click(screen.getByRole("button", { name: "Source & disclaimer" }));
    texts.push(document.querySelector(".ipd-source")!.textContent!);
    for (const t of texts) expect(t).not.toMatch(ADVICE);
  });
  it("GMP is labelled unofficial with InvestorGain named (About GMP, the card, the source card), and the disclaimer is there", () => {
    page();
    const tip = screen.getByText("About GMP").closest(".ipd-tip")!;
    act(() => { fireEvent.focus(tip); });
    expect(tip.querySelector(".ipd-tb")!.textContent).toMatch(/as InvestorGain recorded it: an informal, unofficial price/);
    expect(document.querySelector('[data-ipo="11"]')!.textContent).toContain("GMP (unofficial)");
    const src = document.querySelector(".ipd-source")!;
    expect(within(src as HTMLElement).getByRole("link", { name: "InvestorGain" }).getAttribute("href")).toBe("https://www.investorgain.com/");
    expect(src.textContent).toContain("Information only, not investment advice.");
    expect(src.textContent).toContain("FinLit does not take IPO applications.");
  });
});

// Task #660 part R, IPO: 27-i2 (the shared i on a card's "Subscribed"), 27-2 (the Listed table pins its header: data-pin-head, lost in the #716
// rebuild), 27-5 / 27-ph1 (sort headers and "How close GMP came" are 40 px to tap; IPO names wrap, never cut with "…").
describe("task #660 R: the IPO dashboard", () => {
  it("27-i2: a card's Subscribed label carries the shared i with the row's words", () => {
    page();
    const k = [...document.querySelectorAll(".ipd-foot__k")].find((x) => x.textContent!.startsWith("Subscribed"))!;
    expect(k.querySelector("button.info")!.getAttribute("aria-label")).toBe("What is Subscribed (×)?");
  });
  it("27-2: the Listed table opts in to the site's pinned header", () => {
    page("/ipo?tab=listed");
    expect(document.querySelector("table#ipd-listed")!.hasAttribute("data-pin-head")).toBe(true);
  });
  it("27-5 / 27-ph1: names wrap (no ellipsis) and the small buttons are 40 px tall to tap", async () => {
    const { readFileSync } = await import("node:fs"); const { resolve } = await import("node:path");
    const css = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");
    const d = css("ipoDashboard/ipo-dashboard.css");
    const nm = [...d.matchAll(/\.ipd \.ipd-nm__n \{[^}]*\}/g)].map((m) => m[0]).join(" ");
    expect(nm).not.toMatch(/text-overflow: ellipsis/); expect(nm).toMatch(/white-space: normal/);
    expect(d).toMatch(/\.ipd \.ipd-t \.ipd-sorth \{ min-height: 40px; margin-block: -11px; \}/);
    expect(d).toMatch(/\.ipd button\.ipd-lnk\.ipd-mt4 \{[^}]*min-height: 40px;/);
    expect(css("styles/ipo-all.css")).toMatch(/\.ia-t thead th button \{[^}]*min-height: 40px;/);
  });
});

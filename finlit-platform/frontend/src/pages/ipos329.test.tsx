// @vitest-environment jsdom
// Task #329 (developer file 29, 23 Nov 2026): IPOs, one page in place of the IPO calendar and All IPOs. Rules 1 to 7 of the pack, one by one: the
// address (/ipo?view=now|all, the tab changes it without a reload), /ipo/all redirecting with its parameters, which view opens, "All N since 2020 →"
// opening the second view with Status = Listed, each view keeping its state, the one side-menu entry, Download CSV in the All view only; plus the
// restored links ("See the N →", "See the breakdown by GMP range →", "How close GMP came ↓") and the Listed table's sorting.
// Task #716 (the team's IPO dashboard pack): the views bar gave way to the pack's status tabs; ?view=now is the dashboard, ?view=all is the Listed
// tab's "Every IPO since 2020" scope (the old view, unchanged), ?view=deals the deals' own section. The rules below are kept on the new layout;
// the bar's own words ("3 views", "Showing: …") and the per-view scroll memory went with the bar.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Ipo } from "../lib/ipo";
import type { IpoRow } from "../lib/ipoHistory";

const st = vi.hoisted(() => ({ data: [] as unknown[], gmp: undefined as unknown }));
const HIST = vi.hoisted(() => ({ items: [] as unknown[], asOf: "2026-10-20", updatedAt: null, note: "",
  sources: { issue: { name: "InvestorGain", url: "https://www.investorgain.com/", what: "" }, nse: { name: "NSE", url: null, what: "" }, prices: { name: "NSE", url: null, what: "" } } }));
// task #927: no offer document is held in these tests (the button has its own: components/ipo/ReadDrhp.test.tsx)
vi.mock("../lib/ipoDocs", async (orig) => ({ ...(await orig<typeof import("../lib/ipoDocs")>()), useIpoDocIndex: () => ({ data: { docs: {}, notPublic: [] }, isError: false }) }));
vi.mock("../lib/deals", async (orig) => ({ ...(await orig<typeof import("../lib/deals")>()), useIpoDeals: () => ({ data: undefined, isLoading: true, isError: false }) }));
vi.mock("../lib/ipo", async (orig) => ({ ...(await orig<typeof import("../lib/ipo")>()), useIpos: () => ({ data: st.data, isLoading: false, isError: false }),
  useGmpRecord: () => ({ data: st.gmp, isLoading: false, isError: false }) }));
vi.mock("../lib/ipoHistory", async (orig) => ({ ...(await orig<typeof import("../lib/ipoHistory")>()), useIpoHistory: () => ({ data: HIST, isLoading: false, isError: false }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../components/ChartHelp", () => ({ ChartHelp: () => null }));
vi.mock("../components/CalendarSync", () => ({ CalendarSync: () => null }));
import { IpoPage } from "./Ipo";
import { IpoAllRedirect } from "./IpoHistory";
import { sortListed } from "../lib/ipoCalendar";
import { sortRows } from "../lib/ipoHistory";
import { HEADER_ITEMS } from "../lib/nav";

const mk = (o: Partial<Ipo>): Ipo => ({ id: 1, name: "Acme Ltd", symbol: null, kind: "mainboard", sector: null, status: "upcoming", openDate: "2026-11-03", closeDate: "2026-11-05", listingDate: null,
  priceLow: null, priceHigh: 100, lotSize: null, issueSizeCr: null, listingPrice: null, note: null, link: null, ...o });
const row = (o: Partial<IpoRow>): IpoRow => ({ id: 1, name: "A Ltd", symbol: "A", nse: "A", bse: null, board: "mainboard", sector: "Chemicals", exchanges: ["NSE"], kind: "Book built", status: "listed",
  openDate: "2026-10-01", closeDate: "2026-10-03", listingDate: "2026-10-08", priceLow: 95, priceHigh: 100, issuePrice: 100, lotSize: 100, minAmount: 10000, issueSizeCr: 100, freshCr: 100, ofsCr: null,
  subscription: 10, subQib: null, subNii: null, subRetail: null, gmp: 5, gmpPct: 5, listingPrice: 110, listingPct: 10, listingClose: null, listingClosePct: null, lastClose: null, lastDay: null,
  sinceIpoPct: null, adjustedBy: null, companyPage: false, verdict: "band", ...o } as IpoRow);
const pt = (name: string, gmpPct: number, listingPct: number) => ({ id: name.length, name, symbol: null, board: "mainboard", issuePrice: 100, gmp: gmpPct, gmpPct, listingPrice: 100 + listingPct,
  listingPct, listingDate: "2026-10-08", subscription: 10, issueSizeCr: 200, verdict: "band", url: "https://www.investorgain.com/gmp/" + name + "/1/" });
const GMP = { board: "all", source: { name: "InvestorGain", url: "https://www.investorgain.com/" }, updatedAt: null, note: "", items: [pt("alpha", 4, 6), pt("beta", 30, 20), pt("gamma", 30, 45)],
  summary: { count: 3, beat: 1, short: 1, band: 1, bandPts: 5, directionRight: 2, medianGap: 2, fit: null } };

const listedA = mk({ id: 3, name: "Alpha Listed Ltd", status: "listed", openDate: "2026-10-01", closeDate: "2026-10-03", listingDate: "2026-10-08", priceHigh: 100, listingPrice: 120, issueSizeCr: 50,
  details: { subscription: { overall: 3 }, gmp: { rupees: 4, pct: 4, source: "InvestorGain" } } });
const listedB = mk({ id: 4, name: "Beta Listed Ltd", status: "listed", openDate: "2026-10-05", closeDate: "2026-10-07", listingDate: "2026-10-12", priceHigh: 200, listingPrice: 190, issueSizeCr: null,
  details: { subscription: { overall: 30 } } });
const open = mk({ id: 2, name: "Open Co", status: "open", openDate: "2026-10-19", closeDate: "2026-10-22", details: { gmp: { rupees: 30, pct: 30, source: "InvestorGain" } } });

const Where = () => { const l = useLocation(); return <output data-testid="at">{l.pathname + l.search}</output>; };
const page = (url = "/ipo") => render(<MemoryRouter initialEntries={[url]}><Routes>
  <Route path="/ipo" element={<><IpoPage /><Where /></>} /><Route path="/ipo/all" element={<IpoAllRedirect />} /></Routes></MemoryRouter>);
const at = () => screen.getByTestId("at").textContent;
const tab = (n: RegExp) => screen.getByRole("tab", { name: n });
// task #716: every IPO since 2020 is the Listed tab's second scope (the pack's status tabs replaced the views bar); the old view is drawn as it was
const scope = (n: RegExp) => screen.getByRole("button", { name: n });
const allView = () => document.querySelector("#ipd-panel .ipd-legacy") as HTMLElement;

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-10-20T12:00:00"));
  window.scrollTo = vi.fn() as unknown as typeof window.scrollTo;
  st.data = [open, listedA, listedB]; st.gmp = GMP;
  HIST.items = [row({ id: 11, name: "Older One", gmpPct: 30, listingDate: "2025-01-10" }), row({ id: 12, name: "Older Two", gmpPct: 4 }), row({ id: 13, name: "Open Co", status: "open", listingDate: null, gmpPct: 30 }),
    ...Array.from({ length: 60 }, (_, i) => row({ id: 100 + i, name: `Filler ${i}`, gmpPct: null, listingDate: "2024-01-01" }))];
});
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("rules 1-3: the address, the redirect, which view opens", () => {
  it("one route for the page; /ipo/all is a redirect; issue pages unchanged", () => {
    const app = readFileSync(join(process.cwd(), "src/App.tsx"), "utf8");
    expect(app).toContain('<Route path="ipo" element={<IpoPage />} />');
    expect(app).toContain('<Route path="ipo/all" element={<IpoAllRedirect />} />');
    expect(app).toContain('<Route path="ipo/:id" element={<IpoReportPage />} />');
    expect(app).not.toContain("IpoHistoryPage");
  });
  it("/ipo/all lands on /ipo?view=all with its parameters, on every IPO since 2020", () => {
    page("/ipo/all?board=sme&year=2026");
    expect(at()).toBe("/ipo?view=all&board=sme&year=2026");
    expect(tab(/^Listed/).getAttribute("aria-selected")).toBe("true");
    expect(scope(/^Every IPO since 2020/).getAttribute("aria-pressed")).toBe("true");
    expect(within(allView()).getAllByRole("button", { name: /^Remove filter/ }).map((b) => b.textContent)).toEqual(["Board: SME", "Year: 2026"]);
  });
  it("no view in the address: the dashboard; view=now: the dashboard; view=all: Every IPO since 2020", () => {
    page("/ipo");
    expect(tab(/^Open/).getAttribute("aria-selected")).toBe("true");
    expect(allView()).toBeNull();
    cleanup(); page("/ipo?view=now");
    expect(tab(/^Open/).getAttribute("aria-selected")).toBe("true");
    cleanup(); page("/ipo?view=all");
    expect(allView()).toBeTruthy();
    expect(scope(/^Every IPO since 2020/).textContent).toBe("Every IPO since 202063");
  });
});

describe("rule 5: switching changes the address", () => {
  it("the scope buttons change the URL; the old view's sort stays in its address", () => {
    page("/ipo?tab=listed");
    fireEvent.click(scope(/^Every IPO since 2020/));
    expect(at()).toBe("/ipo?view=all&status=listed");
    fireEvent.click(within(allView()).getAllByRole("button", { name: /Issue price/ })[0]);
    expect(at()).toBe("/ipo?view=all&status=listed&sort=issuePrice");
    fireEvent.click(scope(/^Last 30 days/));
    expect(at()).toBe("/ipo?tab=listed");
    fireEvent.click(tab(/^Open/));
    expect(at()).toBe("/ipo");
  });
});

describe("the links between the views", () => {
  it("rule 4: 'Every IPO since 2020' beside the Listed heading opens the second view with Status = Listed", () => {
    page("/ipo?tab=listed");
    fireEvent.click(scope(/^Every IPO since 2020/));
    expect(within(allView()).getAllByRole("button", { name: /^Remove filter/ }).map((b) => b.textContent)).toEqual(["Status: Listed"]);
  });
  it("'See the N →' opens the second view with that GMP range selected", () => {
    page("/ipo?tab=listed");
    act(() => { const d = document.querySelector("#p4-gmp") as HTMLDetailsElement; d.open = true; d.dispatchEvent(new Event("toggle")); });
    const r = document.querySelector('.p4-grr[data-grow="r25"]') as HTMLElement;
    fireEvent.click(within(r).getByRole("button", { name: "See the 2 →" }));
    expect(at()).toBe("/ipo?view=all&status=listed&gmp=r25");
    expect(within(allView()).getAllByRole("button", { name: /^Remove filter/ }).map((b) => b.textContent)).toEqual(["Status: Listed", "GMP said: 25–50%"]);
    expect([...allView().querySelectorAll(".ia-t tbody th a")].map((a) => a.textContent)).toEqual(["Older One"]);
  });
  it("'How close GMP came' (now in the details) opens the block on By GMP range; 'See the breakdown by GMP range →' in the second view opens it under Listed", () => {
    page();
    fireEvent.click(screen.getByRole("button", { name: "Open Open Co IPO details" }));
    act(() => { fireEvent.click(screen.getByRole("button", { name: "How close GMP came for past listings →" })); });
    expect((document.querySelector("#p4-gmp") as HTMLDetailsElement).open).toBe(true);
    expect(document.querySelector(".p4-grr.hl")!.getAttribute("data-grow")).toBe("r25");
    act(() => { const d = document.querySelector("#p4-gmp") as HTMLDetailsElement; d.open = false; d.dispatchEvent(new Event("toggle")); });
    fireEvent.click(scope(/^Every IPO since 2020/));
    const strip = allView().querySelector(".mg-strip") as HTMLElement;
    expect(strip.textContent).toContain("What GMP said vs what actually listed. Of 3 issues, 1 (33%) listed within 5 points of what the GMP said");
    expect(strip.compareDocumentPosition(allView().querySelector(".ia-foot")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();   // then the footnote
    fireEvent.click(within(strip).getByRole("button", { name: "See the breakdown by GMP range →" }));
    expect(at()).toBe("/ipo?tab=listed");
    expect((document.querySelector("#p4-gmp") as HTMLDetailsElement).open).toBe(true);
    expect(within(document.querySelector("#p4-gmp") as HTMLElement).getByRole("button", { name: "By GMP range" }).getAttribute("aria-pressed")).toBe("true");
  });
  it("links to an issue page carry the view they were opened from (the issue page's back link)", () => {
    page("/ipo?view=all");
    expect(document.querySelector('a[href="/ipo/11"]')).toBeTruthy();
    cleanup();
    st.data = [{ ...listedA, recordId: 77 }];
    let state: unknown;
    const Probe = () => { state = useLocation().state; return null; };
    render(<MemoryRouter initialEntries={["/ipo?tab=listed"]}><Routes><Route path="/ipo" element={<IpoPage />} /><Route path="/ipo/:id" element={<Probe />} /></Routes></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: "Alpha Listed: full IPO report" }));
    expect(state).toEqual({ from: "/ipo?tab=listed" });
  });
});

describe("rule 7 and the header", () => {
  it("Download CSV is in the All view only; the title names IPO (task #544: never IPOs); no cross links to the old pages", () => {
    page("/ipo?tab=listed");
    expect(screen.queryByRole("button", { name: "Download CSV" })).toBeNull();
    cleanup(); page("/ipo?view=all");
    expect(within(allView()).getByRole("button", { name: "Download CSV", hidden: true })).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toMatch(/^IPO(?!s)/);
    expect(document.body.textContent).not.toMatch(/\bIPOs\b|← IPO calendar|in All IPOs →/);
    expect(document.querySelectorAll('a[href="/ipo/all"]')).toHaveLength(0);
  });
});

describe("sorting (developer files 28 and 29; the pack's columns since task #716)", () => {
  it("Listed in the last 30 days: every column sorts, highest or newest first, reversed on the second press, blanks last", () => {
    page("/ipo?tab=listed");
    const names = () => [...document.querySelectorAll(".ipd-t tbody .ipd-nm__n")].map((e) => e.textContent);
    expect([...document.querySelectorAll(".ipd-t thead th")].map((t) => t.textContent!.replace(/ [↓↑]$/, ""))).toEqual(["Company", "Listed", "Issue price", "Listing price", "Listing gain", "GMP said", "Subscribed", "Issue size", "Offer document"]);
    expect(names()).toEqual(["Beta Listed", "Alpha Listed"]);                                    // newest listing first
    fireEvent.click(screen.getByRole("button", { name: /^Issue size/ }));
    expect(names()).toEqual(["Alpha Listed", "Beta Listed"]);                                    // a blank goes last
    fireEvent.click(screen.getByRole("button", { name: /^Issue size/ }));
    expect(names()).toEqual(["Alpha Listed", "Beta Listed"]);                                    // ... whichever way
    fireEvent.click(screen.getByRole("button", { name: /^Subscribed/ }));
    expect(names()).toEqual(["Beta Listed", "Alpha Listed"]);
    fireEvent.click(screen.getByRole("button", { name: /^Listing gain/ }));
    expect(names()).toEqual(["Alpha Listed", "Beta Listed"]);
  });
  it("status rows (Upcoming, Open now, Closed) stay on top when sorted by Listed, either way (the shared sorts, unchanged)", () => {
    const rows = [listedA, listedB, mk({ id: 9, name: "Up Co", status: "upcoming", openDate: "2026-11-01", closeDate: "2026-11-03" }), mk({ id: 8, name: "Shut Co", status: "closed" })];
    expect(sortListed(rows, "date", "desc").map((r) => r.id).slice(0, 2).sort()).toEqual([8, 9]);
    expect(sortListed(rows, "date", "asc").map((r) => r.id)).toEqual([...sortListed(rows, "date", "asc").map((r) => r.id).slice(0, 2), 3, 4]);
    const all = [row({ id: 1, listingDate: "2026-10-01" }), row({ id: 2, status: "upcoming", listingDate: null, openDate: "2026-11-01" }), row({ id: 3, listingDate: "2026-10-09" }),
      row({ id: 4, status: "closed", listingDate: null, openDate: "2026-10-15" })];
    expect(sortRows(all, "date", "desc").map((r) => r.id)).toEqual([2, 4, 3, 1]);
    expect(sortRows(all, "date", "asc").map((r) => r.id).slice(0, 2).sort()).toEqual([2, 4]);
    expect(sortRows(all, "date", "asc").map((r) => r.id).slice(2)).toEqual([1, 3]);
  });
});

describe("found while checking: Not listed", () => {
  it("a calendar issue 15 days or more past its close with no listing date is in the All view as Not listed, with no report link; the counts follow", () => {
    st.data = [open, listedA, listedB, mk({ id: 50, name: "ACME UNIVERSAL SAFEZONE9 LIMITED", status: "not_listed", kind: "sme", openDate: "2026-09-26", closeDate: "2026-09-30", priceLow: 65, priceHigh: 71, issueSizeCr: 26 }),
      mk({ id: 51, name: "Matched Co", status: "not_listed", openDate: "2026-09-01", closeDate: "2026-09-03", recordId: 11 })];   // already in the IPO record: not added twice
    page("/ipo?view=all&status=not_listed");
    expect(scope(/^Every IPO since 2020/).textContent).toBe("Every IPO since 202064");
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["Open1", "Upcoming0", "Closed0", "Listed2"]);
    const rows = [...allView().querySelectorAll(".ia-t tbody tr")];
    expect(rows).toHaveLength(1);
    expect(rows[0].textContent).toContain("Acme Universal Safezone9"); expect(rows[0].textContent).toContain("Not listed"); expect(rows[0].textContent).toContain("₹65–71");
    expect(rows[0].querySelector("a")).toBeNull();
    expect(within(allView()).getAllByRole("button", { name: /^Remove filter/ }).map((b) => b.textContent)).toEqual(["Status: Not listed"]);
    cleanup(); page("/ipo");
    expect(document.body.textContent).not.toContain("Acme Universal");
  });
});

describe("rule 6: the side menu", () => {
  it("one entry, IPO, in place of IPO calendar and All IPOs; it stays lit on an issue page", () => {
    const items = HEADER_ITEMS;
    expect(items.filter((i) => i.to.startsWith("/ipo"))).toEqual([expect.objectContaining({ to: "/ipo", label: "IPO" })]);
    expect(items.find((i) => i.to === "/ipo")!.end).toBeFalsy();
    expect(items.some((i) => /IPO calendar|All IPOs/.test(i.label))).toBe(false);
  });
});

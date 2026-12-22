// @vitest-environment jsdom
// Task #616 (pack 03): Alerts. README: folds away, header "N new" and Hide/Show; opens by itself only on a new alert since the last look, otherwise folded
// to one line; Triggered (with date chips; "None set by you yet") and "N of your 30 industries changed state" (from → to, share of your shares) with a
// link to Sector Pulse; Automatic N, Set by you N, Create an alert; phone switch Triggered · Your industries.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Notice } from "../../../lib/alerts";
import { badge, counts, fired, isNew, stateRead, tagOf, whenWord } from "../../../lib/fdAlerts";
import { FD_OWN, normaliseFdLayout, fdPreset } from "../../../lib/fdLayout";
import type { YourGroup } from "../../../lib/yourSectors";
import type { GroupRow } from "../../../lib/sectors";
import { AlertsBody, AlertsTools, indsHead, type AlertsData, type Held, type Inds } from "./Alerts";
import { FdDrawerProvider } from "./Kit";

afterEach(cleanup);
/** Task #748 (18 Dec): the rows name companies from the price universe (the Dashboard's cached answer); here it is given, with no request. */
const qc = () => { const c = new QueryClient({ defaultOptions: { queries: { retry: false } } }); c.setQueryData(["universe"], { rows: [] }); return c; };
const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
const N = (id: number, o: Partial<Notice>): Notice => ({ id, alertId: null, symbol: null, kind: "alert", title: "", body: "", link: null, push: false, read: false, createdAt: "2026-12-10T05:00:00Z", ...o });
const NOTES = [
  N(1, { symbol: "RELIANCE", title: "Sector rotation: Petroleum Products", body: "Its industry, Petroleum Products, moved from Ahead and gaining to Ahead but slowing.", link: "/sectors/rotation", createdAt: "2026-11-20T10:00:00Z", read: true }),
  N(2, { symbol: "RELIANCE", title: "RELIANCE: profit grew much faster than revenue", body: "Profit grew much faster than revenue in the September quarter.", link: "/stocks/RELIANCE#quarter", createdAt: "2026-12-09T04:00:00Z" }),
  N(3, { alertId: "a1", symbol: "TCS", title: "TCS crossed ₹3,000", body: "TCS closed at ₹3,012, above your line of ₹3,000.", link: "/stocks/TCS", createdAt: "2026-12-11T04:00:00Z" }),
  N(4, { kind: "screen", title: "Your screen changed" }),
];
const row = (slug: string, name: string) => ({ slug, name, state_code: "neutral" } as unknown as GroupRow);
const G = (slug: string, name: string, was: YourGroup["was"], key: YourGroup["key"], value: number): YourGroup => ({ row: row(slug, name), was, key, shares: [], value });
const INDS: Inds = { state: "ok", n: 30, total: 1000, week: "2026-12-04", changed: [G("auto-components", "Auto Components", "bouncing", "sold_off", 48), G("finance", "Finance", "crash", "losing", 32),
  G("healthcare-services", "Healthcare Services", "crash", "rising", 32), G("capital-markets", "Capital Markets", "rising", "sold_off", 25), G("banks", "Banks", "rising", "losing", 20)] };
const list = fired(NOTES);
const DATA: AlertsData = { list, nNew: 2, own: 0, ready: true, inds: INDS };

describe("the alerts' words (lib/fdAlerts)", () => {
  it("tells FinLit's automatic alerts from the member's own, by kind", () => {
    expect(list.map((f) => [f.tag, f.auto])).toEqual([["Your alert", false], ["Results", true], ["Sector Rotation", true]]);
    expect(tagOf({ alertId: null, title: "Bulk deal in INFY", link: null })).toBe("Deals");
    expect(counts(list)).toEqual({ auto: 2, mine: 1 });
  });
  it("counts as new what came after the last look, or the unread ones when there was no look", () => {
    expect(list.filter((f) => isNew(f, "2026-12-08T00:00:00Z")).map((f) => f.id)).toEqual([3, 2]);
    expect(list.filter((f) => isNew(f, null)).map((f) => f.id)).toEqual([3, 2]);
    expect(badge(2)).toBe("2 new");
    expect(badge(0)).toBe("0 new");
  });
  it("dates each alert plainly (India time)", () => {
    const now = new Date("2026-12-11T09:00:00Z");
    expect(whenWord("2026-12-11T04:00:00Z", now)).toBe("Today");
    expect(whenWord("2026-12-10T04:00:00Z", now)).toBe("Yesterday");
    expect(whenWord("2026-12-09T04:00:00Z", now)).toBe("2 days ago");
    expect(whenWord("2026-11-20T10:00:00Z", now)).toBe("20 Nov");
  });
  it("heads the industries column with how many of the member's industries changed, and the week", () => {
    expect(indsHead(INDS)).toBe("5 of your 30 industries changed state · week to 4 Dec");
  });
});

describe("02 Alerts (task #748 P3: the Dashboard developer pack of 16 Dec, 01 spec §02)", () => {
  const H: Held = { value: new Map([["RELIANCE", 450_000], ["TCS", 50_000], ["SBIN", 150_000]]),
    names: new Map([["RELIANCE", { name: "Reliance Industries", ind: "Oil" }], ["TCS", { name: "Tata Consultancy Services", ind: "IT" }], ["526443", { name: "Ador Fontech", ind: "Welding" }]]) };
  const more = [N(5, { symbol: "INFY", title: "INFY – revenue and profit growth are 59 points apart", body: "Revenue +35% and net profit +94% against the same quarter last year.", link: "/stocks/INFY#quarter", createdAt: "2026-12-10T06:00:00Z" })];
  const D2: AlertsData = { ...DATA, list: fired([...NOTES, ...more]), own: 1 };
  const many = fired([...NOTES, ...more, ...["SBIN", "526443", "HDFCBANK", "ITC", "WIPRO"].map((sym, i) => N(10 + i, { symbol: sym, title: `${sym} – revenue and profit growth are 30 points apart`, body: `Revenue +${10 + i}% and net profit −${5 + i}% against the same quarter last year.`, createdAt: `2026-12-0${2 + i}T06:00:00Z` }))]);
  const body = (d: AlertsData = D2) => render(<QueryClientProvider client={qc()}><MemoryRouter><FdDrawerProvider><AlertsBody d={d} h={H} /></FdDrawerProvider></MemoryRouter></QueryClientProvider>);
  const rows = () => [...document.querySelectorAll(".fd-atb tbody tr")].map((r) => [...r.querySelectorAll("td")].map((td) => td.textContent).slice(0, 5).join("|"));
  beforeEach(() => { vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-12-16T09:00:00Z")); });
  afterEach(() => { vi.useRealTimers(); try { localStorage.clear(); } catch { /* none */ } });

  it("the header: Create an alert and All alerts → (01 §2 table), and the menu", () => {
    render(<MemoryRouter><AlertsTools menu={<a role="menuitem" href="/alerts">Open alerts</a>} /></MemoryRouter>);
    expect(screen.getByRole("link", { name: "Create an alert" }).getAttribute("href")).toBe("/alerts");
    expect(screen.getByRole("link", { name: "All alerts" }).getAttribute("href")).toBe("/alerts");
    fireEvent.click(screen.getByRole("button", { name: "More for Alerts" }));
    expect(screen.getByRole("menuitem", { name: "Open alerts" })).toBeTruthy();
  });
  it("C41: the summary bar: Results with profit up / down, Industry moves, Set by you, Newest", () => {
    body();
    const cells = [...document.querySelectorAll(".fd-asum .fd-sumc")].map((c) => c.textContent);
    expect(cells[0]).toBe("Results21 profit up · 0 down");
    expect(cells[1]).toBe("Industry moves1in industries you hold");   // #748 rework (17 Dec, point 11): the preview's words
    expect(cells[2]).toBe("Set by you11 triggered");
    expect(cells[3]).toMatch(/^Newest/);
    cleanup(); body({ ...D2, own: 0, list: D2.list.filter((a) => a.tag !== "Your alert") });   // none set, none triggered
    expect(screen.getAllByRole("link", { name: "Create one" })[0].getAttribute("href")).toBe("/alerts");
  });
  it("C42/C43: the filter counts groups; Biggest holding orders by value held, then newest; Newest by date, remembered", () => {
    body();
    expect(screen.getAllByRole("group", { name: "Which alerts" })[0].textContent).toBe("All · 4Results · 2Industry moves · 1Set by you · 1");
    expect(rows()).toEqual([
      "Results|Reliance IndustriesRELIANCE|Profit grew much faster than revenueSep quarter, year on year|₹4,50,000you hold|9 Dec",
      "Industry|Reliance IndustriesRELIANCE|Sector rotation: Petroleum ProductsIndustry|₹4,50,000you hold|20 Nov",
      "Set by you|Tata Consultancy ServicesTCS|TCS crossed ₹3,000Set by you|₹50,000you hold|5 days ago",
      "Results|INFY|Profit +94% · revenue +35%Sep quarter, year on year|Following|6 days ago"]);
    expect(document.querySelector(".fd-atb tbody tr:nth-child(4) .fd-aw .fd-up")!.textContent).toBe("Profit +94%");
    fireEvent.click(screen.getByRole("button", { name: "Newest" }));
    expect(rows().map((r) => r.split("|")[1])).toEqual(["Tata Consultancy ServicesTCS", "INFY", "Reliance IndustriesRELIANCE", "Reliance IndustriesRELIANCE"]);
    expect(localStorage.getItem("fd748-alert-order")).toBe("new");
    cleanup(); body();
    expect(screen.getByRole("button", { name: "Newest" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Results · 2" }));
    expect(rows()).toHaveLength(2);
  });
  it("C43: 5 rows (phone 4), then See all N alerts → and 'n more'; the panel groups by holding size, searches, and opens an alert with ← All alerts", () => {
    body({ ...D2, list: many });
    expect(rows()).toHaveLength(5);
    expect(document.querySelector(".fd-amore")!.textContent).toBe("4 more · search and filter in the panel");
    expect(read("components/dashboard/fd/fd.css")).toContain(".fd .fd-atb tbody tr:nth-child(n+5) { display: none !important; }");
    fireEvent.click(screen.getByRole("button", { name: "See all 9 alerts" }));
    const d = screen.getByRole("dialog", { name: "All alerts" });
    expect([...d.querySelectorAll("h4")].map((h) => h.textContent)).toEqual(["Holdings over ₹3 lakh 2", "Holdings ₹1–3 lakh 1", "Holdings under ₹1 lakh 1", "Stocks you follow 5"]);
    expect(within(d).getByText("Ador Fontech")).toBeTruthy();   // U-08: a BSE code is never the name
    fireEvent.change(within(d).getByPlaceholderText("Search alerts by stock or what happened"), { target: { value: "INFY" } });
    expect(d.querySelectorAll(".fd-arow")).toHaveLength(1);
    fireEvent.click(d.querySelector(".fd-arow")!);
    expect(within(d).getByText("Revenue +35% and net profit +94% against the same quarter last year.")).toBeTruthy();
    fireEvent.click(within(d).getByRole("button", { name: "All alerts" }));
    expect(d.querySelectorAll(".fd-arow").length).toBeGreaterThan(0);
  });
  it("C43: a row opens that alert's detail in the panel", () => {
    body();
    fireEvent.click(document.querySelector(".fd-atb tbody tr")!);
    const d = screen.getByRole("dialog", { name: "All alerts" });
    expect(within(d).getByText("Profit grew much faster than revenue in the September quarter.")).toBeTruthy();
    expect(within(d).getByRole("link", { name: "Company report" }).getAttribute("href")).toBe("/stocks/RELIANCE");
  });
  it("C44: the industries that changed state, sorted by your share: Industry | Your share | Last week → This week | Read; 4 rows and See all", () => {
    body();
    expect(screen.getByText("Your industries that changed state · week to 4 Dec")).toBeTruthy();
    expect(screen.getByText("5 of your 30 · % = share of your shares")).toBeTruthy();
    const tr = [...document.querySelectorAll(".fd-itb tbody tr")];
    expect(tr).toHaveLength(4);
    expect([...tr[0].querySelectorAll("td")].map((td) => td.textContent)).toEqual(["Auto ComponentsBouncing back → Below trend", "4.8%", "Bouncing back", "→", "Below trend", "▼ Weakened"]);
    expect(tr[2].querySelector("td:last-child")!.textContent).toBe("● Mixed");
    fireEvent.click(screen.getByRole("button", { name: "See all 5 industries" }));
    expect(screen.getByRole("dialog", { name: "Your industries that changed state" }).querySelectorAll("tbody tr")).toHaveLength(5);
    expect(stateRead("losing", "rising")).toBe("up");
    expect(stateRead("rising", "sold_off")).toBe("down");
    expect(stateRead(null, "rising")).toBe("mixed");
  });
  it("below Gold the industries part says it comes with Sector Pulse on Gold", () => {
    body({ ...D2, inds: { ...INDS, state: "locked", changed: [] } });
    expect(screen.getByText(/How your industries moved comes with FinLit Sector Pulse, on the Gold plan\./)).toBeTruthy();
    expect(screen.getByRole("link", { name: "See plans" }).getAttribute("href")).toBe("/plans");
  });
  it("C45: the footnote; never advice; the Dashboard passes Your money's holdings", () => {
    body();
    expect(screen.getByText("Alerts describe reported numbers and past price moves. They are information, not investment advice.")).toBeTruthy();
    const text = document.body.textContent!.toLowerCase() + read("components/dashboard/fd/Alerts.tsx").toLowerCase() + read("lib/fdAlerts.ts").toLowerCase();
    expect(text).not.toMatch(/\b(buy|sell|should|recommend|accumulate)\b/);
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toContain('{r.id === "alerts" && <AlertsBody d={al} h={alHeld} />}');
    expect(read("components/dashboard/fd/Alerts.tsx")).toMatch(/useLastVisit\("dash-alerts"\)/);
    expect(FD_OWN.alerts?.has("alerts")).toBe(true);
    expect(normaliseFdLayout({ ...fdPreset("long"), alertsOpen: true }).alertsOpen).toBe(true);   // the saved field stays readable
  });
});

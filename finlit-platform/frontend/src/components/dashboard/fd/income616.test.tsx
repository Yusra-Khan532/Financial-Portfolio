// @vitest-environment jsdom
// Task #616 (pack 05): Dividends. README: #fd-income on /dashboard; half card; two tiles: Received since 1 Apr (masked by Hide amounts) and Payouts
// ("N from X of your Y companies"); Payouts by month bars (Apr→now); Coming up: record dates once filed, with the amount per share, until then a plain
// line; link: Dividends on Equity portfolio; chip "FY27 · to 11 Dec".
// qa: hidden amounts masked; payouts count matches the events data; bars match the months.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { byMonth, comingUp, fromLine, heldBefore, paidSoFar, perShare, rupees0, yearChip, type DivAnswer } from "../../../lib/fdIncome";
import { FD_BY, FD_OWN } from "../../../lib/fdLayout";
import type { Holding } from "../../../lib/portfolio";

const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
const H = (symbol: string, qty: number, date?: string, side?: "sell"): Holding => ({ id: symbol + qty + (date ?? "") + (side ?? ""), symbol, qty, price: 100, date, owned: true, pf: "main", side });
const D = (date: string, amount: number, type: "interim_dividend" | "final_dividend" | "special_dividend" = "final_dividend") => ({ date, type, amount, adjusted: amount });
// The events data, as POST /api/me/dividends answers it on 11 Dec 2026.
const A: DivAnswer = { today: "2026-12-11", fyStart: "2026-04-01", fy: "FY27", ahead: 120, missing: ["NEWCO"], companies: {
  RELIANCE: { dividends: [D("2025-08-14", 5.5), D("2026-08-14", 5.5), D("2027-01-20", 3, "interim_dividend")] },   // last year's, this year's, one coming up
  TCS: { dividends: [D("2026-07-16", 11, "interim_dividend"), D("2026-10-16", 11, "interim_dividend")] },
  ITC: { dividends: [D("2026-06-04", 7.85)] },   // bought after its ex-date: not received
  SBIN: { dividends: [D("2026-05-22", 15.9)] },   // sold before it: not received
} };
const ROWS: Holding[] = [H("RELIANCE", 40, "2024-01-10"), H("TCS", 10), H("ITC", 100, "2026-09-01"), H("SBIN", 60, "2025-01-01"), H("SBIN", 60, "2026-05-01", "sell"), H("HDFCBANK", 25, "2025-02-02")];
const HELD = new Set(["RELIANCE", "TCS", "ITC", "HDFCBANK"]);
const RECORDS = [{ symbol: "HDFCBANK", company: "HDFC Bank", what: "Record date for interim dividend", on: "2026-12-19", filed: "2026-12-09", link: null },
  { symbol: "RELIANCE", company: "Reliance", what: "Record date for interim dividend", on: "2027-01-21", filed: "2026-12-09", link: null },   // the RELIANCE one above, already listed
  { symbol: "LT", company: "L&T", what: "Record date for dividend", on: "2026-12-20", filed: "2026-12-09", link: null }];   // not held

let answer: DivAnswer | Error = A;
const sent: unknown[] = [];
vi.mock("../../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../../lib/api")>();
  return { ...real, apiSend: async (_m: string, url: string, body: unknown) => {
    if (url !== "/api/me/dividends") throw new Error("unexpected " + url);
    sent.push(body); if (answer instanceof Error) throw answer; return answer;
  } };
});
const { IncomeBody, IncomeTools, useIncome } = await import("./Income");
const { FdDrawerProvider } = await import("./Kit");

function Card({ rows = ROWS, held = HELD }: { rows?: Holding[]; held?: Set<string> }) {
  const d = useIncome(rows, held, RECORDS);
  return <section id="fd-income"><IncomeTools d={d} menu={<a href="/holdings#dividends">Open</a>} /><IncomeBody d={d} /></section>;
}
const show = (p: { rows?: Holding[]; held?: Set<string> } = {}) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><FdDrawerProvider><Card {...p} /></FdDrawerProvider></MemoryRouter></QueryClientProvider>);

beforeEach(() => { answer = A; sent.length = 0; });
afterEach(cleanup);

describe("task #616 pack 05 · the helpers", () => {
  it("counts the shares held before each ex-date from the member's dated buys and sales", () => {
    expect(heldBefore(ROWS, "RELIANCE", "2026-08-14")).toBe(40);
    expect(heldBefore(ROWS, "ITC", "2026-06-04")).toBe(0);            // bought on 1 Sep, after the ex-date
    expect(heldBefore(ROWS, "SBIN", "2026-05-22")).toBe(0);           // sold on 1 May, before it
    expect(heldBefore(ROWS, "SBIN", "2026-04-22")).toBe(60);          // still held then
    expect(heldBefore(ROWS, "TCS", "2026-07-16")).toBe(10);           // no buy date: counted as held
    expect(heldBefore([H("X", 5, "2026-06-01")], "X", "2026-06-01")).toBe(0);   // bought on the ex-date itself: not entitled
  });
  it("Received and Payouts: this financial year to today only, the payouts count matches the events data", () => {
    const paid = paidSoFar(A, ROWS);
    expect(paid.map((p) => `${p.symbol} ${p.date} ${p.rupees}`)).toEqual(["TCS 2026-07-16 110", "RELIANCE 2026-08-14 220", "TCS 2026-10-16 110"]);
    expect(rupees0(paid.reduce((s, p) => s + p.rupees, 0))).toBe("₹440");
    expect(fromLine(paid, HELD.size)).toBe("from 2 of your 4 companies");
    expect(fromLine([], 1)).toBe("from 0 of your 1 company");
  });
  it("bars: one per month from April to this month, each the month's payouts", () => {
    const m = byMonth(paidSoFar(A, ROWS), A.fyStart, A.today);
    expect(m.map((x) => x.label)).toEqual(["Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]);
    expect(m.map((x) => x.n)).toEqual([0, 0, 0, 1, 1, 0, 1, 0, 0]);
    const jan = byMonth([], "2026-04-01", "2027-01-05");
    expect(jan.at(-1)).toMatchObject({ key: "2027-01", label: "Jan", year: 2027 });
    expect(byMonth([], "2026-04-01", "2026-04-02").map((x) => x.label)).toEqual(["Apr"]);
  });
  it("Coming up: held companies only, amounts per share first, a filed record date when no amount is listed, the same payout once", () => {
    const c = comingUp(A, HELD, RECORDS);
    expect(c.map((x) => `${x.symbol} ${x.date} ${x.perShare ?? "-"} ${x.filed}`)).toEqual(["HDFCBANK 2026-12-19 - true", "RELIANCE 2027-01-20 3 false"]);
    expect(comingUp({ ...A, companies: {} }, HELD, [])).toEqual([]);
    expect(perShare(11)).toBe("₹11 per share");
    expect(perShare(7.85)).toBe("₹7.85 per share");
  });
  it("the chip names the year and the day", () => {
    expect(yearChip(A)).toBe("FY27 · to 11 Dec");
  });
});

describe("task #616 pack 05 · the card", () => {
  it("draws both tiles, the bars, Coming up, the chip and the link", async () => {
    show();
    expect(await screen.findByText("FY27 · to 11 Dec")).toBeTruthy();
    expect(screen.getByText(/^Received since 1 Apr/)).toBeTruthy();
    expect(screen.getByRole("button", { name: /Received since 1 April/ })).toBeTruthy();   // task #748: the (i)
    expect(screen.getByText("before tax")).toBeTruthy();
    expect(screen.getByText("₹440")).toBeTruthy();
    expect(screen.getByText("from 2 of your 4 companies")).toBeTruthy();
    const bars = document.querySelectorAll(".fd-incs rect.fd-ic-b");   // #748 rework (17 Dec, point 8): an SVG chart with its y-axis and grid lines
    expect(bars.length).toBe(9);
    expect(document.querySelectorAll(".fd-incs rect.fd-ic-z").length).toBe(6);
    expect(document.querySelector(".fd-incs")!.getAttribute("aria-label")).toContain("Jul 1");
    expect(document.querySelectorAll(".fd-incs line.fd-ic-gl").length).toBeGreaterThan(1);
    expect([...document.querySelectorAll(".fd-incs text.fd-ic-ax")].map((x) => x.textContent)).toContain("0");
    expect(screen.getByText(/₹3 a share/)).toBeTruthy();   // task #748: "₹x a share", the date box and "≈ ₹ you receive"
    const rel = screen.getByText("₹3 a share").closest("li")!;
    expect(rel.querySelector(".fd-dbox")!.textContent).toBe("20 Jan");
    expect(rel.querySelector(".fd-nr small")!.textContent).toBe("≈ ₹120 you receive");
    expect(document.querySelector(".fd-inc-g > .fd-inc-side")).toBeTruthy();
    expect(document.querySelector(".fd-inc-g > .fd-inc-ch")).toBeTruthy();
    expect([...document.querySelectorAll(".fd-incs text.fd-ic-v")].map((b) => b.textContent)).toEqual(["1", "1", "1"]);   // value labels
    expect(screen.getByText(/the amount is in the filing/)).toBeTruthy();
    const link = screen.getByRole("link", { name: /Dividends on Equity portfolio/ });
    expect(link.getAttribute("href")).toBe("/holdings#dividends");
    expect(screen.getByText(/not stored yet for 1 of your companies/)).toBeTruthy();
    expect(screen.getByText(/From the dividends each company announced/).textContent).toContain("to 11 Dec");
    expect((sent[0] as { symbols: string[] }).symbols).toEqual(["HDFCBANK", "ITC", "RELIANCE", "SBIN", "TCS"]);   // every company bought, sold ones too
  });
  it("Hide amounts: the received tile sits in a data-p1-hide part, per-share amounts are kept", async () => {
    show();
    const got = await screen.findByText("₹440");
    expect(got.closest("[data-p1-hide]")).toBeTruthy();
    expect(screen.getByText("from 2 of your 4 companies").closest("[data-p1-hide]")).toBeNull();
    expect(screen.getByText("₹3 a share").closest("[data-p1-keep]")).toBeTruthy();
    expect(screen.getByText("≈ ₹120 you receive").closest("[data-p1-hide]")).toBeTruthy();
  });
  it("Coming up shows three, then See all opens every one in the side panel", async () => {
    const many: DivAnswer = { ...A, companies: { ...A.companies, ITC: { dividends: [D("2026-12-30", 6)] }, TCS: { dividends: [D("2027-01-10", 9, "interim_dividend")] } } };
    answer = many; show();
    const btn = await screen.findByRole("button", { name: "See all 4" });
    expect(document.querySelectorAll(".fd-inc-c li").length).toBe(3);
    fireEvent.click(btn);
    const d = await screen.findByTestId("fd-drawer");
    expect(d.querySelectorAll(".fd-inc-c li").length).toBe(4);
  });
  it("blanks say why: nothing coming up, no shares, a failed load, no buy dates", async () => {
    answer = { ...A, companies: { TCS: { dividends: [D("2026-07-16", 11)] } } };
    show({ rows: [H("TCS", 10)], held: new Set(["TCS"]) });
    expect(await screen.findByText(/No record dates announced for your companies yet/)).toBeTruthy();
    expect(screen.getByText(/have no buy dates/)).toBeTruthy();
    cleanup();
    show({ rows: [], held: new Set() });
    expect(screen.getByText(/Add your shares, with the day you bought them/)).toBeTruthy();
    expect(sent.length).toBe(1);   // nothing asked without shares
    cleanup();
    answer = new Error("500"); show();
    expect(await screen.findByText(/could not be loaded/, undefined, { timeout: 5000 })).toBeTruthy();   // after its one retry
  });
  it("no dividend yet this year reads plainly", async () => {
    answer = { ...A, companies: { HDFCBANK: { dividends: [] } } };
    show();
    expect(await screen.findByText("No dividend on your shares yet this year")).toBeTruthy();
    expect(screen.getByText("₹0")).toBeTruthy();
  });
});

describe("task #616 pack 05 · wiring and styles", () => {
  it("is a half section drawn by its own card, with the note and menu on the dashboard", () => {
    expect(FD_OWN.income).toBeTruthy();
    expect(FD_BY.income).toMatchObject({ title: "Dividends", half: false });   // task #748: a full section (08); only 09 and 10 are halves
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toContain('{r.id === "income" && <IncomeBody d={income} compact={L.density === "compact"} />}');
    expect(read("lib/fdLayout.ts")).toContain("What your shares paid this financial year, and what is coming up");   // task #748: the subtitles sit in FD_BLOCKS
    expect(dash).toMatch(/Open Dividends on Equity portfolio/);
  });
  it("its classes are scoped under .fd and new ones are fd- prefixed", () => {
    const css = read("components/dashboard/fd/fd.css"), block = css.slice(css.indexOf("(pack 05): Dividends"));
    const rules = block.split("\n").filter((l) => l.includes("{") && !l.startsWith("@media") && !l.startsWith("/*"));
    expect(rules.length).toBeGreaterThan(8);
    for (const r of rules) for (const sel of r.replace(/^@media[^{]*\{/, "").split("{")[0].split(",")) if (sel.trim()) expect(sel.trim().startsWith(".fd ")).toBe(true);
    const cls = new Set([...block.matchAll(/\.(fd-[a-z0-9-]+)/g)].map((m) => m[1]));
    for (const c of ["fd-inc-k", "fd-incs", "fd-inc-c"]) expect(cls.has(c)).toBe(true);
  });
});

// @vitest-environment jsdom
// Task #616 (pack 06): Your funds this week. README: #fd-funds on /dashboard; half card, balanced with Dividends; stacked sections: SIP debits this week
// (one line each: fund, plan, amount, date pill; note to keep money in the bank a day before), Fund manager changed, Slipped in its category (quartile
// move, link to compare); "Sample funds" chip until fund data is wired, generic fund names, never real scheme names in samples.
// qa: equal height with Dividends; nothing clipped at any width (the old `stk` clash).
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { addMonths, ordinal, planWords, quarterWord, SAMPLE_SIPS, sipOf, sipsThisWeek, slipsOf, weekChip, type FundsAnswer } from "../../../lib/fdFunds";
import { FD_BY, FD_OWN, fdRows, fdPreset } from "../../../lib/fdLayout";
import type { Holding as MfHolding, Line } from "../../../lib/mfPortfolio";

const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
const L = (boughtOn: string | null, invested: number | null, side: "buy" | "sell" = "buy"): Line => ({ id: `${boughtOn}${invested}${side}`, units: 10, invested, boughtOn, pf: "main", side });
const F = (code: number, name: string, lines: Line[]): MfHolding => ({ id: "h" + code, code, folio: "1", units: 10, lots: [], lines, name, amc: "AMC", plan: "Direct", option: "Growth",
  category: "Equity", categoryLabel: "Flexi Cap", active: true, nav: 10, navDate: "2026-12-10", navStale: false, navNote: null } as unknown as MfHolding);
const TODAY = "2026-12-11";
const HOLD: MfHolding[] = [
  F(101, "Alpha Flexi Cap Fund", [L("2026-10-13", 10000), L("2026-11-13", 9999.5)]),           // SIP on the 13th: debit 13 Dec
  F(102, "Beta Mid Cap Fund", [L("2026-09-16", 5000), L("2026-10-16", 5000)]),                  // November not added yet: 16 Dec still due
  F(103, "Gamma Index Fund", [L("2026-10-02", 3000), L("2026-11-02", 3000)]),                   // next on 2 Jan, not this week
  F(104, "Delta Liquid Fund", [L("2026-11-01", 50000), L("2026-11-20", 20000)]),                // lump sums
  F(105, "Epsilon Small Cap Fund", [L("2026-06-12", 2000), L("2026-07-12", 2000)]),             // stopped months ago
  F(106, "Zeta Large Cap Fund", [L(null, 9000)]),
];
const ANSWER: FundsAnswer = { today: TODAY, locked: false, plan: "gold", asOf: "2026-12-11", managers: { available: false, why: "Fund manager history is not stored yet: FinLit keeps each fund's current managers, without the day they changed." },
  funds: { "106": { now: { rank: 12, of: 40, q: 2, asOf: "2026-12-11" }, was: { rank: 8, of: 40, q: 1, asOf: "2026-12-04" }, slipped: true },
    "101": { now: { rank: 35, of: 40, q: 4, asOf: "2026-12-11" }, was: { rank: 12, of: 40, q: 2, asOf: "2026-12-04" }, slipped: true },
    "102": { now: { rank: 2, of: 40, q: 1, asOf: "2026-12-11" }, was: { rank: 2, of: 40, q: 1, asOf: "2026-12-04" }, slipped: false } } };

let mf: { status: number; body: unknown } = { status: 200, body: { holdings: HOLD } };
let week: FundsAnswer = ANSWER;
const sent: unknown[] = [];
vi.mock("../../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../../lib/api")>();
  return { ...real,
    apiGet: async (url: string) => { if (!url.startsWith("/api/me/mf-portfolio")) throw new Error("unexpected " + url); if (mf.status !== 200) throw new real.ApiError(mf.status, { detail: "no" }); return mf.body; },
    apiSend: async (_m: string, url: string, body: unknown) => { if (url !== "/api/me/funds-week") throw new Error("unexpected " + url); sent.push(body); return week; } };
});
const { FundsBody, FundsTools, useFunds } = await import("./Funds");

function Card({ on = true }: { on?: boolean }) {
  const d = useFunds(on, "all");
  return <section id="fd-funds"><FundsTools d={d} menu={<a href="/mf-portfolio">Open</a>} /><FundsBody d={d} /></section>;
}
const show = (on = true) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><Card on={on} /></MemoryRouter></QueryClientProvider>);

beforeEach(() => { mf = { status: 200, body: { holdings: HOLD } }; week = ANSWER; sent.length = 0; vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-12-11T06:00:00Z")); });
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("task #616 pack 06 · the helpers", () => {
  it("reads a monthly SIP from two buys a month apart, the same amount, about the same day", () => {
    expect(sipOf(HOLD[0])).toEqual({ amount: 9999.5, day: 13, last: "2026-11-13" });
    expect(sipOf(HOLD[3])).toBeNull();                                     // different amounts
    expect(sipOf(HOLD[5])).toBeNull();                                     // one undated buy
    expect(sipOf(F(1, "x", [L("2026-10-05", 1000), L("2026-11-12", 1000)]))).toBeNull();   // a week apart from the day
    expect(sipOf(F(1, "x", [L("2026-09-05", 1000), L("2026-11-05", 1000)]))).toBeNull();   // two months apart
    expect(sipOf(F(1, "x", [L("2026-10-05", 1000), L("2026-11-05", 1000), L("2026-11-20", 1000, "sell")]))).not.toBeNull();   // a sale is not a buy
  });
  it("SIP debits due today to six days on, soonest first; stopped ones left out", () => {
    const s = sipsThisWeek(HOLD, TODAY);
    expect(s.map((x) => `${x.name} ${x.date} ${x.amount} ${x.plan}`)).toEqual(["Alpha Flexi Cap Fund 2026-12-13 10000 Direct · growth", "Beta Mid Cap Fund 2026-12-16 5000 Direct · growth"]);
    expect(sipsThisWeek(HOLD, "2026-12-17").map((x) => x.code)).toEqual([]);
    expect(addMonths("2026-01-31", 1)).toBe("2026-02-28");
    expect(addMonths("2026-11-30", 1, 31)).toBe("2026-12-31");
    expect(ordinal(1) + ordinal(2) + ordinal(3) + ordinal(11) + ordinal(13) + ordinal(22)).toBe("1st2nd3rd11th13th22nd");
    expect(planWords({ plan: "Direct", option: "Growth" })).toBe("Direct · growth");
  });
  it("slips: funds whose quarter moved down, the biggest move first; none when locked", () => {
    expect(slipsOf(ANSWER, HOLD).map((s) => `${s.name} ${quarterWord(s.was)}→${quarterWord(s.now)} ${s.rank}/${s.of}`))
      .toEqual(["Alpha Flexi Cap Fund second quarter→bottom quarter 35/40", "Zeta Large Cap Fund top quarter→second quarter 12/40"]);
    expect(slipsOf({ ...ANSWER, locked: true }, HOLD)).toEqual([]);
    expect(slipsOf(undefined, HOLD)).toEqual([]);
  });
  it("chip names the seven days; samples use generic names only", () => {
    expect(weekChip(TODAY)).toBe("11 Dec to 17 Dec");
    for (const s of SAMPLE_SIPS) expect(s.name).toMatch(/^(Flexi|Mid|Small|Large) cap fund$/);
  });
});

describe("task #616 pack 06 · the card", () => {
  it("draws the three stacked parts from the member's funds", async () => {
    show();
    expect((await screen.findAllByText("Alpha Flexi Cap Fund")).length).toBe(2);   // its SIP and its slip
    expect(screen.getByText("11 Dec to 17 Dec")).toBeTruthy();
    expect(screen.getByText("SIP debits this week · keep the money in the bank a day before")).toBeTruthy();
    expect(screen.getByText("₹10,000").closest("[data-p1-hide]")).toBeTruthy();     // the member's own amount: masked by Hide amounts
    expect(screen.getByText("13 Dec")).toBeTruthy();
    expect(screen.getByText("Fund manager changed")).toBeTruthy();
    expect(screen.getByText(/Fund manager history is not stored yet/)).toBeTruthy();
    expect(screen.getByText(/moved from the second quarter to the bottom quarter of its category \(35 of 40\)/)).toBeTruthy();
    const cmp = screen.getAllByRole("link", { name: /Compare with its category/ });
    expect(cmp[0].getAttribute("href")).toBe("/funds/101/similar");
    expect(screen.getByText(/week to 11 Dec; against the week before/)).toBeTruthy();
    expect(screen.queryByText("Sample funds")).toBeNull();
    expect((sent[0] as { codes: number[] }).codes).toEqual([101, 102, 103, 104, 105, 106]);
  });
  it("Silver: SIPs still show, the category part says it comes with Gold", async () => {
    week = { ...ANSWER, locked: true, funds: {}, asOf: null };
    show();
    expect(await screen.findByText(/comes with the Mutual Fund Score, on the Gold plan/)).toBeTruthy();
    expect(screen.getAllByText("Alpha Flexi Cap Fund").length).toBe(1);
  });
  it("blanks say why: no SIP due, no slip", async () => {
    mf = { status: 200, body: { holdings: [HOLD[2]] } }; week = { ...ANSWER, funds: {} };
    show();
    expect(await screen.findByText(/No SIP debit due this week/)).toBeTruthy();
    expect(screen.getByText(/None of your funds slipped a quarter/)).toBeTruthy();
  });
  it("Sample funds: chip and generic samples while the member has no funds, or no plan for them", async () => {
    mf = { status: 200, body: { holdings: [] } };
    show();
    expect(await screen.findByText("Sample funds")).toBeTruthy();
    expect(screen.getByText("Flexi cap fund")).toBeTruthy();
    expect(screen.getByRole("link", { name: /Add your mutual funds/ })).toBeTruthy();
    expect(sent.length).toBe(0);
    cleanup();
    mf = { status: 403, body: null };
    show();
    expect(await screen.findByText("Sample funds")).toBeTruthy();
    expect(screen.getByText(/need a plan that includes the MF portfolio/)).toBeTruthy();
  });
});

describe("task #616 pack 06 · wiring and styles", () => {
  it("a half section drawn by its own card, beside Dividends in the default layout", () => {
    expect(FD_OWN.funds).toBeTruthy();
    expect(FD_BY.funds).toMatchObject({ title: "Your funds this week", half: true });   // the pack's title (part 00 had "Your mutual funds this week")
    const rows = fdRows(fdPreset("long"), () => true), i = rows.findIndex((r) => r.id === "income");
    expect(rows[i + 1]).toMatchObject({ id: "funds", w: "half" });
    expect(rows[i]).toMatchObject({ w: "half" });
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toContain('{r.id === "funds" && <FundsBody d={funds} />}');
    expect(dash).toContain("SIP debits, fund manager changes and funds that slipped in their category");
  });
  it("its rules sit under .fd and its classes are fd- prefixed", () => {
    const css = read("components/dashboard/fd/fd.css"), block = css.slice(css.indexOf("(pack 06): Your funds this week"));
    const rules = block.split("\n").filter((l) => l.includes("{") && !l.startsWith("@media") && !l.startsWith("/*"));
    expect(rules.length).toBeGreaterThan(10);
    for (const r of rules) for (const sel of r.split("{")[0].split(",")) if (sel.trim()) expect(sel.trim().startsWith(".fd ")).toBe(true);
    for (const c of ["fd-fstk", "fd-fr", "fd-fp", "fd-sipl", "fd-sipa", "fd-fsl", "fd-go"]) expect(block).toContain("." + c);
  });
});

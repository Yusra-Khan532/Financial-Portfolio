// @vitest-environment jsdom
// Task #530 (team, 5 Dec 2026): "remove xirr from mutual fund screener and it shall only be visibile in mf portfolio". Reopened 6 Dec: "Still present in
// screener and is not removed yet". The first fix took the SIP (XIRR) columns, filter and sorts off /funds/screener only; XIRR was still on the Mutual funds
// list the screener links to (its "SIP returns (XIRR)" columns, sort pill and "Median 3-year SIP" figure), on every fund page the screener opens (its
// "SIP returns (XIRR)" block) and in FinLit AI's fund answers. Now none of them shows it; the MF portfolio is the one place (its own tests are unchanged).
// Replaces task #484's sipColumn484.test.tsx, whose SIP column and fund-page block this task takes away again.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import bankRaw from "../content/mfQuestionBank.json";
import { SIP_ONLY, answerFundQ, isSipReturnQ, shape } from "../lib/askFunds";
import { FUND_TEXT as WRITTEN } from "../lib/askFundsText";
import { COLUMNS, COL_GROUPS, DEFAULT_COLS, parseQuery, readCols, type FundDetail } from "../lib/mf";
import { parseQuery as parseScreen, type ScreenRow } from "../lib/mfScreen";
import { SORT_PILLS, summarise } from "../lib/mfSummary";
import { ReturnsBlock } from "./Returns";
import { columnsFor, ResultTable } from "./screen/Results";

afterEach(cleanup);
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;
const src = (p: string) => readFileSync(join(__dirname, "..", p), "utf8");

const growth = { code: 122639, name: "Parag Parikh Flexi Cap Fund", amc: "PPFAS Mutual Fund", plan: "Direct", option: "Growth", optionClass: "Growth",
  category: "Equity Scheme - Flexi Cap Fund", active: true, nav: 96.5, navDate: "2026-12-02", r1y: 1.9, r3y: 12.8, r5y: 17.1, sip3y: 11.42, sip5y: 14.07, ter: 0.63, aum: 147064,
  growthReturns: null, noReturns: null } as unknown as ScreenRow;

describe("task #530: XIRR only in the MF portfolio", () => {
  beforeEach(() => localStorage.clear());

  it("the Mutual funds list (/funds): no SIP returns (XIRR) columns, heading group, default, sort pill or overview figure", () => {
    expect(COLUMNS.map((c) => c.id)).not.toEqual(expect.arrayContaining(["sip3y"]));
    expect(COLUMNS.map((c) => c.id)).not.toEqual(expect.arrayContaining(["sip5y"]));
    expect(COLUMNS.some((c) => /sip|xirr/i.test(`${c.id} ${c.label} ${c.hint}`))).toBe(false);
    expect(DEFAULT_COLS).toEqual(["category", "score", "nav", "r1y", "r3y", "r5y", "aum", "ter", "checklist"]);
    expect(COL_GROUPS).toEqual({ ret: "Returns" });
    expect(SORT_PILLS.map((p) => p.key)).not.toContain("sip3y");
    expect(SORT_PILLS.some((p) => /sip|xirr/i.test(p.label))).toBe(false);
    expect(Object.keys(summarise([growth as never]))).not.toEqual(expect.arrayContaining(["medianSip3y"]));
  });

  it("an old link that sorts by SIP return, or a column choice saved with the SIP columns, opens without them", () => {
    expect(parseQuery(new URLSearchParams("sort=sip3y&dir=desc")).sort).toBe("");
    expect(parseQuery(new URLSearchParams("sort=sip5y")).sort).toBe("");
    localStorage.setItem("finlit:ui:mf-cols", JSON.stringify({ v: 5, data: ["category", "r1y", "sip3y", "sip5y", "aum"] }));
    expect(readCols()).not.toEqual(expect.arrayContaining(["sip3y"]));
    expect(readCols()).not.toEqual(expect.arrayContaining(["sip5y"]));
  });

  it("the Mutual Fund Screener still has none (the first fix), even with the figures on the rows", () => {
    expect(columnsFor(parseScreen(new URLSearchParams())).map((c) => c.id)).not.toEqual(expect.arrayContaining(["sip3y", "sip5y"]));
    const { container } = render(<MemoryRouter><ResultTable rows={[growth]} q={parseScreen(new URLSearchParams())} onSort={() => {}} loading={false}
      score={{ gold: false, items: new Map(), loading: false }} pick={{ picked: [], onPick: () => {} }} /></MemoryRouter>);
    expect(container.textContent).not.toMatch(/XIRR|SIP/);
  });

  it("a fund's own page (the report the screener and the list open) shows no SIP returns (XIRR), even when the server sends the figures", () => {
    const d = { code: 122639, name: "Parag Parikh Flexi Cap Fund", optionClass: "Growth", option: "Growth", plan: "Direct", active: true,
      navDate: "2026-12-02", retDate: "2026-12-02", change: null, returnsNote: null, growthReturns: null, growthReturnsWhy: null,
      returns: { "1y": { value: 1.9, from: "2025-12-02", why: null }, "5y": { value: 17.1, from: "2021-12-02", why: null } },
      sip: { "3y": { value: 11.42, why: null }, "5y": { value: 14.07, why: null }, asOf: "2026-12-02" } } as unknown as FundDetail;
    const { container } = render(<MemoryRouter><ReturnsBlock d={d} /></MemoryRouter>);
    expect(container.querySelector("[data-testid=sip-returns]")).toBeNull();
    expect(container.textContent).not.toMatch(/XIRR|SIP return/);
    expect(container.textContent).not.toMatch(/11\.4\d?%|14\.0\d?%|14\.1%/);
    expect(container.textContent).toMatch(/17\.1/);                                  // the lump-sum returns stay
  });

  it("FinLit AI: every SIP-return question (best SIP return lists, a fund's SIP return, sorted by SIP return) says it is in the MF portfolio, with no figure", async () => {
    const bank = shape(bankRaw as never);
    const sipQs = bank.all.filter((q) => isSipReturnQ(q));
    expect(sipQs.map((q) => q.id)).toEqual(expect.arrayContaining(["Q0313", "Q0314", "Q0548", "Q0550", "Q0563", "Q0565", "Q0582", "Q0821", "Q0966"]));
    const fetchSpy = vi.fn(() => Promise.reject(new Error("no request expected")));
    vi.stubGlobal("fetch", fetchSpy);
    const ctx = { fund: { code: 122639, name: "Parag Parikh Flexi Cap Fund" }, fund2: { code: 118989, name: "HDFC Mid Cap Fund" } };
    // a question with its own written answer keeps it (Q0578 to Q0583, checked below), unless it names a fund and is answered from data (Q0582)
    const fromData = sipQs.filter((x) => !WRITTEN[x.id] || (x.slots.includes("fund") && !/^guardrail|^education|^not loaded/i.test(x.status)));
    expect(fromData.length).toBeGreaterThan(60);
    for (const q of fromData) {
      const a = await answerFundQ(q, ctx, WRITTEN);
      expect(a.text, q.id).toContain(SIP_ONLY[0]);
      expect(a.text, q.id).not.toMatch(/\d+(\.\d+)?% a year \(XIRR\)/);
      expect(a.link, q.id).toEqual({ to: "/mf-portfolio", label: "Open my MF portfolio" });
    }
    expect(fetchSpy).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });

  it("FinLit AI's written answers point to the MF portfolio for XIRR, and none says a fund page or the funds list shows a SIP return", () => {
    for (const id of ["Q0578", "Q0579", "Q0580", "Q0582", "Q0583"]) expect(WRITTEN[id].text, id).toMatch(/MF portfolio/);
    for (const [id, w] of Object.entries(WRITTEN)) {
      expect(w.text, id).not.toMatch(/SIP return, risk card|sort by \*\*5-year SIP return|plus SIP returns|years? SIP return\*\*\.?\\n• Open|5-year returns, SIP returns/);
      expect(w.text, id).not.toMatch(/fund page[^.]*SIP return|page you can see[^.]*SIP return/i);
    }
  });

  it("the funds page, its FAQ and the home page's Mutual funds card no longer talk about SIP returns (XIRR)", () => {
    const funds = src("pages/Funds.tsx");
    expect(funds).not.toMatch(/XIRR|SIP returns/);
    const faq = src("content/pageFaqs.ts");
    const mf = faq.slice(faq.indexOf('"id": "mutual-funds"'), faq.indexOf('"id":', faq.indexOf('"id": "mutual-funds"') + 10));
    expect(mf).not.toMatch(/XIRR|SIP return/);
    expect(src("landing/goliveData.js")).not.toMatch(/SIP returns/);
    expect(src("mf/Returns.tsx")).not.toMatch(/SipBlock|sip-returns/);
    expect(src("styles/mf.css") + src("styles/task488.css")).not.toContain("mf-g-sip");
  });
});

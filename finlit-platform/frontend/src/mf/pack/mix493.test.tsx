// @vitest-environment jsdom
// Task #493 (MF portfolio, Part C). C3: a fund with no units is left out of every reading (mix, overlap, "moves like N of M", score) and the page says how
// many, by name; equal weights only when no fund has units. C4: the plans, options and folios of one scheme are one row "HDFC Flexi Cap (3 holdings)",
// counted once; where plans stay apart (Risk) the name carries "· Direct · IDCW". The server's side is in backend/tests/test_mf_spread.py (test_task_493_*).
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
vi.mock("../../lib/auth", () => ({ useAuth: () => ({ user: null }) }));
import { MoveSection, SpreadSection, countLine } from "./MfMix";
import { shortLines } from "./MfShort";
import { themeCodes } from "./MfFunds";
import { basisLine, leftOutLine, mixName } from "../../lib/mfPack";
import { countedFunds, listBox, mfTiles, partsAverage } from "../../lib/mfTop";
import type { Holding, MfSpread } from "../../lib/mfPortfolio";

afterEach(() => { cleanup(); localStorage.clear(); });

// what /api/me/mf-portfolio/diversification answers for HDFC Flexi Cap Regular Growth, Direct Growth and Direct IDCW, Axis Small Cap, and Kotak Flexicap only followed
const SP = {
  count: 2, holdings: 4, basis: "value", basisWhy: null, knownShares: 0.9, overall: "Partly spread", disclaimer: "",
  leftOut: { count: 1, names: ["Kotak Flexicap"], codes: [119775] },
  readings: { together: { word: "Move partly together", independent: 1.6, of: 2, range: [0.42, 0.42] }, underneath: { word: "Concentrated", stocks: 2, inTwoOrMore: 1, inTwoOrMoreShare: 0.1 },
    overlap: { word: "Low", top: { a: 118955, b: 120503, pct: 2, n: 1 } }, theme: { word: "None", theme: null, funds: [] }, houses: { word: "Spread", top: "HDFC Mutual Fund", count: 1 },
    assets: { word: "Mostly equity", equityShare: 0.96 } },
  mix: { shares: 0.96, sharesUnknown: 0, debt: 0.04, other: 0 }, size: { Large: 1, Mid: 0, Small: 0, Micro: 0, Other: 0 }, industries: [], topStocks: [],
  together: { codes: [118955, 120503], C: [[1, 0.42], [0.42, 1]], weeks: 52, from: null, to: null },
  overlap: [{ a: 118955, b: 120503, pct: 2, n: 1 }], coverage: { funds: 2, disclosed: 2, missing: [], notMatched: 0 },
  funds: [
    { code: 118955, codes: [118955, 101762, 118954], label: "HDFC Flexi Cap (3 holdings)", holdingCount: 3, plans: ["Direct · Growth", "Regular · Growth", "Direct · IDCW"],
      name: "HDFC Flexi Cap Fund - Growth Option - Direct Plan", amc: "HDFC Mutual Fund", category: "Flexi Cap", weight: 86.6, holdingsAsOf: "2026-10-31", why: null },
    { code: 120503, codes: [120503], label: "Axis Small Cap", holdingCount: 1, plans: ["Direct · Growth"], name: "Axis Small Cap Fund - Direct Plan - Growth", amc: "Axis Mutual Fund",
      category: "Small Cap", weight: 13.4, holdingsAsOf: "2026-10-31", why: null },
  ],
} as unknown as MfSpread;

describe("C4: one row per scheme in Mix & overlap", () => {
  it("names the scheme once, with its holdings, in every row and column of How your funds move together", () => {
    render(<MemoryRouter><MoveSection sp={SP} /></MemoryRouter>);
    const grid = screen.getAllByRole("table")[0];
    const heads = within(grid).getAllByRole("columnheader").map((h) => h.textContent);
    expect(heads.filter((h) => h?.startsWith("HDFC Flexi Cap"))).toEqual(["HDFC Flexi Cap (3 holdings)"]);
    expect(within(grid).getAllByRole("rowheader").map((h) => h.textContent)).toEqual(["HDFC Flexi Cap (3 holdings)", "Axis Small Cap"]);
    expect(grid.textContent).not.toContain("1.00");                                          // no plan set against its own scheme
    expect(document.body.textContent).toContain("The plans and folios of one fund are one row. 1 fund with no units is left out: Kotak Flexicap.");
  });
  it("keeps the short name when the server sends no label, and counts the scheme once in the readings' line", () => {
    expect(mixName({ name: "HDFC Flexi Cap Fund - Growth Option - Direct Plan" })).toBe("HDFC Flexi Cap");
    expect(mixName(SP.funds[0])).toBe("HDFC Flexi Cap (3 holdings)");
    expect(countLine(SP)).toBe("Funds count by the value of your units. Your 4 holdings make 2 funds: the plans and folios of one fund count once. 1 fund with no units is left out: Kotak Flexicap.");
  });
  it("tags every plan of a scheme in the Your funds table when the scheme shares a theme (the readings name it by its largest plan)", () => {
    const sp = { ...SP, readings: { ...SP.readings, theme: { word: "Repeated", theme: "Flexi", funds: [118955, 120503] } } } as MfSpread;
    expect([...themeCodes(sp)].sort()).toEqual([101762, 118954, 118955, 120503]);
  });
});

describe("C3: a fund with no units is left out of every reading and the page says so", () => {
  it("says it under How spread are your funds and in the short summary", () => {
    render(<MemoryRouter><SpreadSection sp={SP} /></MemoryRouter>);
    expect(document.body.textContent).toContain("Six readings across your 2 funds");
    expect(document.body.textContent).toContain("1 fund with no units is left out: Kotak Flexicap.");
    expect(shortLines(SP, undefined)[0][1]).toContain("1 fund with no units is left out: Kotak Flexicap.");
  });
  it("words the weighting from the server: equal only when no fund has units, with its reason", () => {
    expect(basisLine("value")).toBe("Funds count by the value of your units.");
    expect(basisLine("equal", "No fund has units yet, so each fund counts the same.")).toBe("No fund has units yet, so each fund counts the same.");
    expect(leftOutLine({ count: 2, names: ["Kotak Flexicap", "HDFC Flexi Cap · Direct · IDCW"], codes: [1, 2] })).toBe("2 funds with no units are left out: Kotak Flexicap, HDFC Flexi Cap · Direct · IDCW.");
    expect(leftOutLine({ count: 0, names: [], codes: [] })).toBe("");
  });
  it("leaves a followed fund out of the list box, the score average and the four parts", () => {
    const sc = (final: number, label: string, p: number) => ({ locked: false, final, label, parts: { performance: p, risk: p, cost: p, quality: p } });
    const H = (code: number, units: number | null, current: number | null, s: ReturnType<typeof sc>) => ({ id: String(code), code, name: `Fund ${code}`, categoryLabel: "Flexi Cap", category: "Equity Scheme - Flexi Cap Fund",
      units, current, followed: units == null, score: s }) as unknown as Holding;
    const hs = [H(1, 10, 1000, sc(80, "Strong", 80)), H(2, 5, 500, sc(60, "Average", 60)), H(3, null, null, sc(20, "Poor", 20))];
    expect(countedFunds(hs)).toEqual({ hs: hs.slice(0, 2), left: 1 });
    expect(listBox(hs, SP)).toMatchObject({ valued: true, left: 1, weights: "Each fund counts by the value of your units. 1 fund with no units is left out." });
    expect(mfTiles(hs, SP, undefined)[0]).toMatchObject({ v: "Average · 70", sub: "1 strong · 1 average · 1 with no units left out · each fund counted equally" });
    expect(mfTiles(hs, SP, undefined)[1].v).toBe("Moves like 1.6 of 2");
    expect(partsAverage(hs)[0].v).toBe(70);
    const none = hs.map((h) => ({ ...h, units: null, current: null })) as Holding[];          // no fund has units: every fund counts, the same
    expect(countedFunds(none)).toEqual({ hs: none, left: 0 });
    expect(listBox(none, SP)).toMatchObject({ valued: false, left: 0, weights: "Every fund counts the same until you add units." });
  });
});

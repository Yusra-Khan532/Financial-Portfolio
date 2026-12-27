// Task #635 (team, 10 Dec 2026): "the screenshot shows the current scene of the page and the pdf attached shows how it is to be done". The other
// holdings of section 06 grouped as the PDF draws them, checked on PPFAS's real disclosure of 30 Nov 2026 for scheme 122639 (the page in the task):
// every count, group, issuer, kind and maturity mark is worked out from the lines, never typed.
import { describe, expect, it } from "vitest";
import type { Holding } from "../holdings/types";
import fx from "./__fixtures__/mf122639-portfolio-30nov.json";
import { holdingName, holdingsModel } from "./mfReport";
import { debtKind, debtPaper, nameMatches, otherHoldings, OH_KIND_NAME, sectorGroup, shortDate, todayIndia } from "./mfOtherHoldings";

const holdings = (fx.holdings as Partial<Holding>[]).map((h) => ({ qty: null, prevPct: null, change: null, ...h }) as Holding);
const m = holdingsModel({ holdings, summary: { count: holdings.length, top10Pct: null, assetSplit: { equity: null, debt: null, cash: null, other: null }, industries: [] } });
const o = otherHoldings(m.rest, "2026-12-10");

describe("the other holdings, grouped by type (the PDF's panel)", () => {
  it("are the 92 after the 10 largest, together 46.75% of the fund", () => {
    expect(m.count).toBe(100);   // 27 Dec 2026, a rule the coordinator changed: a cash line is not a holding (was 102, with the 2 cash lines)
    expect(o.n).toBe(92);
    expect(o.pct).toBe(46.75);
  });
  it("one button per type with its count, in the PDF's order and words", () => {
    expect(o.kinds.map((k) => `${OH_KIND_NAME[k.kind]} ${k.n}`)).toEqual(["Indian shares 42", "Shares listed abroad 4", "REITs, InvITs & fund units 4", "Debt 40", "Cash & receivables 2"]);
    expect(o.kinds.reduce((a, k) => a + k.n, 0)).toBe(92);
  });
  it("the three small types list their names largest first", () => {
    expect(o.abroad.map((r) => r.name)).toEqual(["Alphabet Inc A", "Netflix Inc", "Amazon Com Inc", "Microsoft Corp"]);
    expect(o.other.map((r) => r.name).slice(0, 3)).toEqual(["Embassy Office Parks REIT", "Knowledge Realty Trust", "Brookfield India Real Estate Trust"]);
    expect(o.other).toHaveLength(4);   // the PDF's card shows 3 under a button of 4: the fourth is the Parag Parikh Liquid Fund's units, shown
    expect(o.cash.map((r) => r.name)).toEqual(["Tri-party repo (TREPS)", "Net receivables / (payables)"]);
  });
});

describe("Indian shares, by sector", () => {
  it("NSE's sectors in the PDF's words; no sector is never a guess", () => {
    expect(sectorGroup("Financial Services")).toBe("Banks & finance");
    expect(sectorGroup("Oil, Gas & Consumable Fuels")).toBe("Energy, oil & gas");
    expect(sectorGroup("Oil Gas & Consumable Fuels")).toBe("Energy, oil & gas");
    expect(sectorGroup("Capital Goods")).toBe("Industrials & defence");
    expect(sectorGroup(null)).toBe("Sector not given");
  });
  it("cards by how many shares they hold, names largest first inside each", () => {
    expect(o.india.map((s) => `${s.name} ${s.rows.length}`)).toEqual([
      "Banks & finance 10", "Pharma & healthcare 6", "Energy, oil & gas 5", "IT & services 4", "Auto & components 4", "Consumer 4",
      "Industrials & defence 3", "Metals 3", "Telecom 2", "Materials & chemicals 1",
    ]);
    expect(o.india.reduce((a, s) => a + s.rows.length, 0)).toBe(42);
    const bank = o.india[0].rows;
    expect(bank[0].name).toBe("Axis Bank");
    for (let k = 1; k < bank.length; k++) expect(bank[k - 1].pct).toBeGreaterThanOrEqual(bank[k].pct);
  });
});

describe("debt: issuers, kinds and maturity dates", () => {
  it("reads what a paper is from its ISIN", () => {
    expect(debtKind("INE160A16WH1", "Punjab National Bank (24/02/2027)")).toBe("Bank CD");
    expect(debtKind("INE090AD6279", "ICICI Bank Limited (27/01/2027)")).toBe("Bank CD");
    expect(debtKind("INE242A14ZC6", "Indian Oil Corporation Limited (08/12/2026)")).toBe("Commercial paper");
    expect(debtKind("IN002026Y279", "182 Days Tbill (MD 08/04/2027)")).toBe("Treasury bill");
    expect(debtKind("IN0020230085", "7.18% GOI 2033")).toBe("Government bond");
    expect(debtKind(null, "Something odd")).toBe("Debt paper");
  });
  it("the issuer and the maturity from the line's own words", () => {
    expect(debtPaper("Punjab National Bank (02/12/2026)", "INE160A16VX0", holdingName("Punjab National Bank (02/12/2026)"))).toEqual({ issuer: "Punjab National Bank", kind: "Bank CD", maturity: "2026-12-02" });
    expect(debtPaper("National Bank For Agriculture and Rural Development (19/01/2027)", "INE261F16AE9", holdingName("National Bank For Agriculture and Rural Development (19/01/2027)")).issuer).toBe("NABARD");
    expect(debtPaper("364 Days Tbill (MD 15/01/2027)", "IN002025Z419", "364 Days Tbill (MD 15/01/2027)")).toEqual({ issuer: "Government T-bills", kind: "Treasury bill", maturity: "2027-01-15" });
    expect(debtPaper("Kotak Securities Limited (03/12/2026)", "INE028E14YC4", holdingName("Kotak Securities Limited (03/12/2026)")).issuer).toBe("Kotak Securities");
    expect(debtPaper("7.18% GOI 2033", "IN0020230085", "7.18% GOI 2033").maturity).toBeNull();
    expect(shortDate("2026-12-02")).toBe("2 Dec 26");
  });
  it("40 papers from 21 issuers, most papers first, dates in order", () => {
    expect(o.debt.papers).toBe(40);
    expect(o.debt.issuers).toBe(21);
    expect(o.debt.rows.slice(0, 4).map((x) => `${x.issuer}|${x.kind}|${x.papers.length}`)).toEqual([
      "NABARD|Bank CD|4", "Government T-bills|Treasury bill|4", "Punjab National Bank|Bank CD|4", "Bank of Baroda|Bank CD|4"]);
    expect(o.debt.rows.find((x) => x.issuer === "NABARD" && x.kind === "Commercial paper")!.papers).toHaveLength(1);   // NABARD's fifth paper is commercial paper (ISIN ..14..)
    for (const x of o.debt.rows) {
      const d = x.papers.map((p) => p.maturity!);
      expect([...d].sort()).toEqual(d);
    }
    for (let k = 1; k < o.debt.rows.length; k++) expect(o.debt.rows[k - 1].papers.length).toBeGreaterThanOrEqual(o.debt.rows[k].papers.length);
  });
  it("a date before today is marked already matured; today and later are not", () => {
    const pnb = o.debt.rows.find((x) => x.issuer === "Punjab National Bank")!;
    expect(pnb.papers[0]).toMatchObject({ maturity: "2026-12-02", matured: true });
    expect(pnb.papers.slice(1).every((p) => !p.matured && p.maturity! > "2026-12-10")).toBe(true);
    const exim = o.debt.rows.find((x) => x.issuer === "Export Import Bank of India")!;
    expect(exim.papers.map((p) => p.matured)).toEqual([false, false]);   // 10 Dec 2026 is today: not yet "already matured"
    expect(o.debt.matured).toBe(o.debt.rows.flatMap((x) => x.papers).filter((p) => p.maturity! < "2026-12-10").length);
    expect(otherHoldings(m.rest, "2026-11-30").debt.matured).toBe(0);
  });
});

describe("search and today's date", () => {
  it("matches a name as shown or as published, any case", () => {
    const kotak = m.rest.filter((r) => nameMatches(r, "kotak"));
    expect(kotak.length).toBeGreaterThan(0);
    expect(kotak.every((r) => /kotak/i.test(r.raw))).toBe(true);
    expect(nameMatches(m.rest[0], "  ")).toBe(true);
    expect(m.rest.some((r) => nameMatches(r, "TRP_011226"))).toBe(true);
  });
  it("today is India's date", () => {
    expect(todayIndia(new Date("2026-12-09T19:00:00Z"))).toBe("2026-12-10");
  });
});

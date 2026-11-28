// Task #473: how "Other plans and similar funds" chooses its rows: this fund's own plans (Same AMC), genuinely comparable funds of other houses
// (Different AMC), the closest in size first, five by default, and the words of the (i).
import { describe, expect, it } from "vitest";
import type { FundDetail } from "./mf";
import { assemble, basisText, familyRank, makeBasis, nameKey, noPeersText, peerParams, pickTop, sameTarget, sizeDistance, subNames, type SimItem, type SimRow } from "./mfSimilar";

const FLEXI = "Equity Scheme - Flexi Cap Fund";
const row = (o: Partial<SimRow>): SimRow => ({ code: 1, name: "X Fund", amc: "X Mutual Fund", category: FLEXI, plan: "Direct", option: "Growth", optionClass: "Growth", nav: 10, navDate: "2026-11-27",
  change: null, active: true, r1y: null, r5y: null, noReturns: null, ...o } as SimRow);
const PPFAS = {
  code: 122639, name: "Parag Parikh Flexi Cap Fund", amc: "PPFAS Mutual Fund", category: FLEXI, plan: "Direct", optionClass: "Growth", option: "Growth",
  family: [
    { code: 153964, name: "Parag Parikh Flexi Cap Fund", plan: "Direct", optionClass: "IDCW", option: "Monthly IDCW Payout", nav: 95.8566, navDate: "2026-11-27", active: true },
    { code: 122640, name: "Parag Parikh Flexi Cap Fund", plan: "Regular", optionClass: "Growth", option: "Growth", nav: 87.2154, navDate: "2026-11-27", active: true },
    { code: 153965, name: "Parag Parikh Flexi Cap Fund", plan: "Regular", optionClass: "IDCW", option: "Monthly IDCW Payout", nav: 87.2154, navDate: "2026-11-27", active: true },
  ],
} as unknown as FundDetail;
const OWN = [row({ code: 122639, name: "Parag Parikh Flexi Cap Fund", amc: "PPFAS Mutual Fund", aum: 147064, r3y: 13 }), row({ code: 122640, name: "Parag Parikh Flexi Cap Fund", amc: "PPFAS Mutual Fund", plan: "Regular", aum: 147064, r3y: 12.25 })];
const PEERS = [
  row({ code: 122639, name: "Parag Parikh Flexi Cap Fund", amc: "PPFAS Mutual Fund", aum: 147064 }),   // the fund itself comes back in the category list: never a peer
  row({ code: 118955, name: "HDFC Flexi Cap Fund", amc: "HDFC Mutual Fund", aum: 110925, nav: 2410.362 }),
  row({ code: 120564, name: "Aditya Birla Sun Life Flexi Cap Fund", amc: "Aditya Birla Sun Life Mutual Fund", aum: 28241 }),
  row({ code: 112090, name: "Kotak Flexicap Fund", amc: "Kotak Mahindra Mutual Fund", category: "Equity Schemes - Flexi Cap Fund", aum: 55000 }),
  row({ code: 999001, name: "Tiny Flexi Cap Fund", amc: "Tiny Mutual Fund", aum: null }),
  row({ code: 999002, name: "Old Flexi Cap Fund", amc: "Old Mutual Fund", aum: 140000, active: false }),
];

describe("which funds count as like this one", () => {
  it("reads the index or theme from the registered name, without the fund house's words or wrapper words", () => {
    expect(nameKey("SBI Nifty 50 ETF", "SBI Mutual Fund")).toBe("50 nifty");
    expect(nameKey("Nippon India ETF Nifty 50 BeES", "Nippon India Mutual Fund")).toBe("50 nifty");
    expect(nameKey("UTI Nifty50 Index Fund", "UTI Mutual Fund")).toBe("50 nifty");
    expect(nameKey("UTI - Banking and Financial Services Fund", "UTI Mutual Fund")).toBe("banking financial services");
    expect(nameKey("SBI BANKING & FINANCIAL SERVICES FUND", "SBI Mutual Fund")).toBe("banking financial services");
    expect(nameKey("LIC MF Banking and Financial Services Fund", "LIC Mutual Fund")).toBe("banking financial services");
    expect(nameKey("Bank of India Banking & Financial Services Fund", "Bank of India Mutual Fund")).toBe("banking financial services");
    // a variant index is a different index
    expect(nameKey("ICICI Prudential Nifty 50 Equal Weight Index Fund", "ICICI Prudential Mutual Fund")).not.toBe("50 nifty");
    expect(nameKey("Motilal Oswal Nifty 500 Index Fund", "Motilal Oswal Mutual Fund")).toBe("500 nifty");
  });
  it("uses the site's own sub-category: both AMFI generations of a name are one group", () => {
    expect(subNames([{ name: "Equity Schemes - Flexi Cap Fund" }, { name: FLEXI }, { name: "Equity Scheme - Mid Cap Fund" }] as never, FLEXI)).toEqual(["Equity Scheme - Flexi Cap Fund", "Equity Schemes - Flexi Cap Fund"]);
    expect(subNames(undefined, FLEXI)).toEqual([FLEXI]);   // the filters list failed: the fund's own category still works
  });
  it("matches the index for an ETF and the category alone for a Flexi Cap fund", () => {
    const etf = { ...PPFAS, code: 135106, name: "SBI Nifty 50 ETF", amc: "SBI Mutual Fund", category: "Other Scheme - Other ETFs", plan: "Unspecified", family: [] } as unknown as FundDetail;
    const b = makeBasis(etf, 1000, []);
    expect(b.rule).toBe("name");
    expect(b.anyPlan).toBe(true);
    expect(sameTarget(b, row({ name: "UTI Nifty 50 ETF", amc: "UTI Mutual Fund" }))).toBe(true);
    expect(sameTarget(b, row({ name: "UTI Nifty Next 50 ETF", amc: "UTI Mutual Fund" }))).toBe(false);
    expect(sameTarget(b, row({ name: "Nippon India ETF Gold BeES", amc: "Nippon India Mutual Fund" }))).toBe(false);
    expect(sameTarget(makeBasis(PPFAS, 1, []), row({ name: "Anything Flexi" }))).toBe(true);
  });
  it("a Sectoral fund also matches a fund with the same sector tags", () => {
    const sec = { ...PPFAS, name: "Invesco India Financial Services Fund", amc: "Invesco Mutual Fund", category: "Equity Scheme - Sectoral/ Thematic" } as unknown as FundDetail;
    const b = makeBasis(sec, 1, ["banking", "services"]);
    expect(sameTarget(b, row({ name: "SBI Banking & Financial Services Fund", amc: "SBI Mutual Fund", x: { tags: ["services", "banking"] } }))).toBe(true);
    expect(sameTarget(b, row({ name: "SBI Healthcare Opportunities Fund", amc: "SBI Mutual Fund", x: { tags: ["pharma"] } }))).toBe(false);
  });
});

describe("the order and the five rows", () => {
  it("this fund's plans: the other plan of the same option first, then the same plan's other option", () => {
    const order = [...PPFAS.family].sort((a, b) => { const x = familyRank(PPFAS, a), y = familyRank(PPFAS, b); for (let i = 0; i < 4; i++) if (x[i] !== y[i]) return x[i] - y[i]; return 0; }).map((f) => f.code);
    expect(order).toEqual([122640, 153964, 153965]);
  });
  it("other houses: still publishing, never this house, the closest size first, a fund with no size last", () => {
    const s = assemble(PPFAS, OWN, PEERS, "top");
    expect(s.basis.size).toBe(147064);
    expect(s.same.map((r) => r.code)).toEqual([122640, 153964, 153965]);
    expect(s.same.every((r) => r.rel === "same")).toBe(true);
    expect(s.diff.map((r) => r.code)).toEqual([118955, 112090, 120564, 999001]);
    expect(s.diff.every((r) => r.rel === "different")).toBe(true);
    expect(sizeDistance(110925, 147064)).toBeCloseTo(0.282, 3);
  });
  it("five rows: three of this fund's plans and two other houses; when one side has fewer, the other fills", () => {
    const s = assemble(PPFAS, OWN, PEERS, "top");
    const top = pickTop(s.same, s.diff);
    expect(top.map((r) => [r.code, r.rel])).toEqual([[122640, "same"], [153964, "same"], [153965, "same"], [118955, "different"], [112090, "different"]]);
    const one = (n: number, rel: "same" | "different") => Array.from({ length: n }, (_, i) => ({ code: i, rel }) as SimItem);
    expect(pickTop(one(1, "same"), one(9, "different")).map((r) => r.rel)).toEqual(["same", "different", "different", "different", "different"]);
    expect(pickTop(one(7, "same"), one(1, "different")).map((r) => r.rel)).toEqual(["same", "same", "same", "same", "different"]);
    expect(pickTop([], [])).toEqual([]);
  });
  it("with no size for this fund, the largest first, and the (i) says so", () => {
    const s = assemble(PPFAS, [], PEERS, "top");
    expect(s.diff.map((r) => r.code)).toEqual([118955, 112090, 120564, 999001]);
    expect(basisText(s.basis)).toContain("This fund's size is not on file, so the largest funds come first.");
  });
});

describe("the full list", () => {
  it("starts with this fund itself, then its plans; another house's plans sit together, this fund's plan and option first", () => {
    const hdfc = [row({ code: 3, name: "HDFC Flexi Cap Fund", amc: "HDFC Mutual Fund", plan: "Regular", optionClass: "IDCW", option: "IDCW", aum: 110925 }),
      row({ code: 2, name: "HDFC Flexi Cap Fund", amc: "HDFC Mutual Fund", plan: "Regular", aum: 110925 }),
      row({ code: 4, name: "HDFC Flexi Cap Fund", amc: "HDFC Mutual Fund", plan: "Direct", aum: 110925 })];
    const s = assemble({ ...PPFAS, nav: 95.8566, navDate: "2026-11-27", active: true } as FundDetail, OWN, hdfc, "all");
    expect(s.same.map((r) => [r.code, r.kind])).toEqual([[122639, "self"], [122640, "plan"], [153964, "plan"], [153965, "plan"]]);
    expect(s.same[0].r3y).toBe(13);
    expect(s.diff.map((r) => r.code)).toEqual([4, 2, 3]);
  });
});

describe("the words", () => {
  it("the (i) explains the rule and never ranks or advises", () => {
    const t = basisText(makeBasis(PPFAS, 147064, []));
    expect(t).toContain("same category (Flexi Cap)");
    expect(t).toContain("the same plan (Direct) and Growth option");
    expect(t).toContain("closest in fund size");
    expect(t).toContain("not a ranking or a recommendation");
    expect(t.toLowerCase()).not.toMatch(/\b(best|buy|sell|top pick|recommended)\b/);
  });
  it("an empty Different AMC side says why", () => {
    expect(noPeersText(makeBasis(PPFAS, 1, []))).toBe("No fund from another fund house in Flexi Cap has this plan and option and is still publishing a NAV.");
    const odd = { ...PPFAS, name: "XYZ Fund", amc: "XYZ Mutual Fund", category: "Other Scheme - FoF Domestic" } as unknown as FundDetail;
    expect(noPeersText(makeBasis(odd, 1, []))).toContain("does not say which index or theme it follows");
    expect(peerParams(makeBasis(odd, 1, []), ["Other Scheme - FoF Domestic"], "top")).toBeNull();
  });
  it("asks the existing scheme list for one row per fund in this plan and option, still publishing, largest first", () => {
    const p = peerParams(makeBasis(PPFAS, 1, []), [FLEXI, "Equity Schemes - Flexi Cap Fund"], "top")!;
    expect(p.getAll("categories")).toEqual([FLEXI, "Equity Schemes - Flexi Cap Fund"]);
    expect([p.get("plan"), p.get("option"), p.get("family"), p.get("status"), p.get("sort"), p.get("dir")]).toEqual(["Direct", "Growth", "1", "active", "aum", "desc"]);
    const all = peerParams(makeBasis(PPFAS, 1, []), [FLEXI], "all")!;
    expect([all.get("plan"), all.get("option"), all.get("family")]).toEqual([null, "All", null]);
  });
});

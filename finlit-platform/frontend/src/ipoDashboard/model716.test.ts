// Task #716: the IPO dashboard's data mapping and pure helpers (model.ts). The API's rows (GET /api/ipos) become the pack's Issue and Listed shapes with
// nothing invented: a field the API does not send stays null; the minimum is lot × upper band; the status is the backend's, never worked out from
// dates; the countdowns use India's calendar date. Plus the pack's helpers: countdowns, journey %, lot maths, quick filters, filters and sorting.
import { describe, expect, it } from "vitest";
import type { Ipo } from "../lib/ipo";
import { gmpText,
  crore, daysBetween, fmtDay, inr, initials, journey, lotMaths, matchesIssue, matchesListed, money, nextEvent, ONE_X, pct, price, priceLabel, QUICK,
  sortIssues, sortListed, subsNote, subsWidth, todayIST, toDetail, toIssue, toListed, type Filters, type Issue,
} from "./model";

const row = (o: Partial<Ipo>): Ipo => ({ id: 1, name: "ACME INDUSTRIES LIMITED", symbol: "ACME", kind: "mainboard", sector: "Chemicals", status: "open", openDate: "2026-12-11",
  closeDate: "2026-12-15", listingDate: "2026-12-18", priceLow: 120, priceHigh: 127, lotSize: 118, issueSizeCr: 733, listingPrice: null, note: null, link: null, ...o });
const F0: Filters = { q: "", board: "all", exchange: "all", sort: "close", dir: 1 };

describe("toIssue: the API row as the pack's Issue", () => {
  it("maps every field the pack's contract names, from the API's own fields", () => {
    const i = toIssue(row({ recordId: 42, details: { exchange: ["NSE", "BSE"], subscription: { overall: 1.28, qib: 2.1, retail: 0.9 }, gmp: { rupees: 63, pct: 49.6, source: "InvestorGain" },
      registrar: "MUFG Intime", leadManagers: ["Axis Capital"], allotmentDate: "2026-12-16", faceValue: 10, freshIssueCr: 425, ofsCr: 905, promoterPrePct: 27.55, promoterPostPct: 25.93,
      docs: { drhp: "https://x/drhp.pdf", rhp: "https://x/rhp.pdf" } } }))!;
    expect(i).toMatchObject({ id: "1", key: "ACME", recordId: 42, name: "Acme Industries", board: "mainboard", exchanges: ["NSE", "BSE"], status: "open", opensOn: "2026-12-11",
      closesOn: "2026-12-15", listsOn: "2026-12-18", priceLow: 120, priceHigh: 127, lotSize: 118, minInvestment: 14986, issueSizeCr: 733, subscribedX: 1.28, gmp: { premium: 63, pct: 49.6 } });
    expect(i.minInvestment).toBe(118 * 127);                                         // the contract: lotSize × priceHigh
    expect(i.split).toEqual({ qib: 2.1, nii: null, retail: 0.9, employees: null, shareholders: null });
    expect(i.facts).toMatchObject({ registrar: "MUFG Intime", allotmentOn: "2026-12-16", faceValue: 10, freshIssueCr: 425, ofsCr: 905, promoterBefore: 27.55, promoterAfter: 25.93, leadManagers: ["Axis Capital"] });
    expect(i.facts.documents.map((d) => d.label)).toEqual(["Draft red herring prospectus", "Red herring prospectus"]);
  });
  it("never invents a field: what the API does not send stays null (the page shows the pack's blank with its reason)", () => {
    const i = toIssue(row({ symbol: null, lotSize: null, listingDate: null, sector: null, issueSizeCr: null, details: undefined }))!;
    expect(i).toMatchObject({ key: "1", symbol: null, lotSize: null, minInvestment: null, listsOn: null, sector: null, issueSizeCr: null, subscribedX: null, gmp: null, split: null, exchanges: [] });
    expect(i.facts).toMatchObject({ registrar: null, allotmentOn: null, leadManagers: [], documents: [] });
  });
  it("keeps the backend's status (an extended issue stays open), and leaves listed and not-listed rows to their own shapes", () => {
    expect(toIssue(row({ status: "open", closeDate: "2026-12-01" }))!.status).toBe("open");
    expect(toIssue(row({ status: "listed" }))).toBeNull();
    expect(toIssue(row({ status: "not_listed" }))).toBeNull();
    expect(toDetail(row({ status: "not_listed" })).status).toBe("not_listed");
  });
});

describe("toListed: the last 30 days' rows", () => {
  it("listing gain is arithmetic on the listing price and the issue price; GMP said is the API's last GMP", () => {
    const l = toListed(row({ status: "listed", listingDate: "2026-12-10", priceHigh: 100, listingPrice: 112.5, details: { gmp: { rupees: 8, pct: 8, source: "InvestorGain" }, subscription: { overall: 3 }, exchange: ["BSE"] } }));
    expect(l).toMatchObject({ listedOn: "2026-12-10", issuePrice: 100, listingPrice: 112.5, listingGainPct: 12.5, gmpSaidPct: 8, subscribedX: 3, exchanges: ["BSE"] });
    expect(toListed(row({ status: "listed", details: { issuePrice: 95 }, listingPrice: 95 })).listingGainPct).toBe(0);
  });
  it("a listing with no listing price or no GMP on record has blanks, not zeros", () => {
    expect(toListed(row({ status: "listed", listingPrice: null }))).toMatchObject({ listingGainPct: null, gmpSaidPct: null, subscribedX: null });
  });
});

describe("dates: India's calendar day, countdowns, the journey bar", () => {
  it("todayIST is India's date whatever the visitor's zone (19:00 UTC on the 14th is already the 15th in India)", () => {
    expect(todayIST(new Date("2026-12-14T19:00:00Z"))).toBe("2026-12-15");
    expect(todayIST(new Date("2026-12-14T18:00:00Z"))).toBe("2026-12-14");
  });
  it("countdowns: today, tomorrow, in n days; a past date reads in the past tense", () => {
    expect(nextEvent("2026-12-14", { status: "open", opensOn: "2026-12-10", closesOn: "2026-12-14", listsOn: null })).toBe("Closes today");
    expect(nextEvent("2026-12-14", { status: "open", opensOn: "2026-12-10", closesOn: "2026-12-15", listsOn: null })).toBe("Closes tomorrow");
    expect(nextEvent("2026-12-13", { status: "upcoming", opensOn: "2026-12-15", closesOn: "2026-12-17", listsOn: null })).toBe("Opens in 2 days");
    expect(nextEvent("2026-12-14", { status: "closed", opensOn: "2026-12-09", closesOn: "2026-12-11", listsOn: "2026-12-16" })).toBe("Lists in 2 days");
    expect(nextEvent("2026-12-14", { status: "closed", opensOn: "2026-12-09", closesOn: "2026-12-11", listsOn: null })).toBe("Listing TBA");
    expect(nextEvent("2026-12-17", { status: "closed", opensOn: "2026-12-09", closesOn: "2026-12-11", listsOn: "2026-12-16" })).toBe("Listed 16 Dec");
    expect(daysBetween("2026-12-31", "2027-01-01")).toBe(1);
    expect(fmtDay("2026-12-15")).toBe("Tue, 15 Dec");
    expect(fmtDay(null)).toBe("Not announced");
  });
  it("journey: 0 before opening, 50 at the close, 100 on listing day; 50 while the listing is not announced", () => {
    const i = { opensOn: "2026-12-11", closesOn: "2026-12-15", listsOn: "2026-12-18" };
    expect(journey("2026-12-10", i)).toBe(0);
    expect(journey("2026-12-13", i)).toBe(25);
    expect(journey("2026-12-15", i)).toBe(50);
    expect(journey("2026-12-18", i)).toBe(100);
    expect(journey("2026-12-20", { ...i, listsOn: null })).toBe(50);
  });
});

describe("money, labels, meters, lot maths", () => {
  it("Indian grouping, crore, signed percent, price band or issue price", () => {
    expect(inr(142400)).toBe("₹1,42,400"); expect(inr(14986)).toBe("₹14,986"); expect(inr(null)).toBe("—");
    expect(crore(1996.63)).toBe("₹1,997 Cr"); expect(crore(72.08)).toBe("₹72.08 Cr"); expect(crore(null)).toBe("Not stated");
    expect(pct(49.6)).toBe("+49.6%"); expect(pct(-4.5)).toBe("−4.5%"); expect(pct(0)).toBe("0.0%");
    expect(money(685.1)).toBe("₹685.10"); expect(money(1200)).toBe("₹1,200");
    expect(price({ priceLow: 120, priceHigh: 127 })).toBe("₹120 – ₹127"); expect(priceLabel({ priceLow: 120, priceHigh: 127 })).toBe("Price band");
    expect(price({ priceLow: 81, priceHigh: 81 })).toBe("₹81"); expect(priceLabel({ priceLow: 81, priceHigh: 81 })).toBe("Issue price");
    expect(price({ priceLow: null, priceHigh: null })).toBe("Not announced");
    expect(initials("Atomberg Technologies")).toBe("AT"); expect(initials("TMC Transformers (India)")).toBe("TT");
  });
  it("the subscription meter is log scale with the 1x tick at about 20%; the note describes the bids", () => {
    expect(Math.round(ONE_X)).toBe(20); expect(subsWidth(30)).toBe(100); expect(subsWidth(null)).toBe(0);
    expect(subsNote({ subscribedX: 1.28, opensOn: "2026-12-11", status: "open" })).toBe("Bids cover the shares on offer 1.28 times");
    expect(subsNote({ subscribedX: 0.3, opensOn: "2026-12-11", status: "open" })).toBe("Bids cover 30% of the shares on offer so far");
    expect(subsNote({ subscribedX: null, opensOn: "2026-12-15", status: "upcoming" })).toBe("Bidding starts 15 Dec");
  });
  it("lot calculator: the ₹2 lakh retail limit for Mainboard only; SME gets the offer-document note; no lot size, no maths", () => {
    const mb = lotMaths({ lotSize: 118, priceHigh: 127, board: "mainboard" }, 1)!;
    expect(mb).toMatchObject({ amount: 14986, shares: 118, over: false, sme: false });
    expect(mb.note).toBe("Within the ₹2 lakh limit for a retail application. Up to 13 lots fit.");
    expect(lotMaths({ lotSize: 118, priceHigh: 127, board: "mainboard" }, 2)!.amount).toBe(29972);
    expect(lotMaths({ lotSize: 118, priceHigh: 127, board: "mainboard" }, 14)!.over).toBe(true);
    const sme = lotMaths({ lotSize: 800, priceHigh: 178, board: "sme" }, 2)!;
    expect(sme).toMatchObject({ sme: true, over: false, note: "SME issues set their own minimum application in the offer document." });
    expect(lotMaths({ lotSize: null, priceHigh: 13, board: "mainboard" }, 1)).toBeNull();
  });
});

describe("filters and sorting", () => {
  const mk = (o: Partial<Ipo>) => toIssue(row(o))!;
  const a = mk({ id: 1, name: "Alpha Ltd", symbol: "ALP", closeDate: "2026-12-15", issueSizeCr: 100, lotSize: 100, priceHigh: 150, details: { subscription: { overall: 2 }, exchange: ["NSE"] } });
  const b = mk({ id: 2, name: "Beta Ltd", symbol: "BET", kind: "sme", closeDate: "2026-12-14", issueSizeCr: null, lotSize: null, details: { exchange: ["BSE"] } });
  const c = mk({ id: 3, name: "Gamma Ltd", symbol: "GAM", closeDate: "2026-12-17", issueSizeCr: 900, lotSize: 1000, details: { subscription: { overall: 0.4 }, exchange: ["NSE", "BSE"] } });
  it("the quick filters test what the pack says, against India's date", () => {
    const ctx = { today: "2026-12-14", watch: ["GAM"] };
    expect([a, b, c].filter((i) => QUICK.soon.test(i, ctx)).map((i) => i.name)).toEqual(["Alpha", "Beta"]);
    expect([a, b, c].filter((i) => QUICK.full.test(i, ctx)).map((i) => i.name)).toEqual(["Alpha"]);
    expect([a, b, c].filter((i) => QUICK.small.test(i, ctx)).map((i) => i.name)).toEqual(["Alpha"]);   // 100 × 150 = ₹15,000; Beta has no lot size, Gamma is ₹1,27,000
    expect([a, b, c].filter((i) => QUICK.watch.test(i, ctx)).map((i) => i.name)).toEqual(["Gamma"]);
  });
  it("search, Type and Exchange (an issue on both exchanges matches either)", () => {
    expect([a, b, c].filter((i) => matchesIssue(i, { ...F0, q: "bet" })).map((i) => i.name)).toEqual(["Beta"]);
    expect([a, b, c].filter((i) => matchesIssue(i, { ...F0, board: "sme" })).map((i) => i.name)).toEqual(["Beta"]);
    expect([a, b, c].filter((i) => matchesIssue(i, { ...F0, exchange: "BSE" })).map((i) => i.name)).toEqual(["Beta", "Gamma"]);
  });
  it("the exchange filter works on the Listed tab too (the API sends the exchange of past listings)", () => {
    const l = toListed(row({ status: "listed", listingPrice: 130, details: { exchange: ["NSE"] } }));
    expect(matchesListed(l, { ...F0, exchange: "NSE" })).toBe(true);
    expect(matchesListed(l, { ...F0, exchange: "BSE" })).toBe(false);
  });
  it("issue sorts: closing soonest, subscription and issue size highest first, blanks last", () => {
    expect(sortIssues([a, b, c], "close").map((i) => i.name)).toEqual(["Beta", "Alpha", "Gamma"]);
    expect(sortIssues([a, b, c], "subs").map((i) => i.name)).toEqual(["Alpha", "Gamma", "Beta"]);
    expect(sortIssues([a, b, c], "size").map((i) => i.name)).toEqual(["Gamma", "Alpha", "Beta"]);
  });
  it("listed sorts: highest or newest first, reversed on the second press, blanks last both ways", () => {
    const L = [toListed(row({ id: 1, name: "One", status: "listed", listingDate: "2026-12-01", priceHigh: 100, listingPrice: 110 })),
      toListed(row({ id: 2, name: "Two", status: "listed", listingDate: "2026-12-05", priceHigh: 100, listingPrice: 95 })),
      toListed(row({ id: 3, name: "Three", status: "listed", listingDate: "2026-12-03", priceHigh: 100, listingPrice: null }))];
    expect(sortListed(L, "new").map((l) => l.name)).toEqual(["Two", "Three", "One"]);
    expect(sortListed(L, "gain", 1).map((l) => l.name)).toEqual(["One", "Two", "Three"]);
    expect(sortListed(L, "gain", -1).map((l) => l.name)).toEqual(["Two", "One", "Three"]);
  });
  it("Issue keeps the watchlist key on the symbol, or the id when the API sends no symbol", () => {
    expect((mk({ symbol: null, id: 77 }) as Issue).key).toBe("77");
  });
});

describe("gmpText: an old grey market figure carries its own date (task #931)", () => {
  const now = Date.parse("2026-12-26T06:00:00.000Z");
  it("says the day once the reading is more than two days old, in India's time", () => {
    expect(gmpText({ premium: 27, pct: 27.6, asOf: "2026-12-16T22:02:01.000Z" }, now)).toMatch(/^₹27 · \+27\.6% on 17 Dec$/);
    expect(gmpText({ premium: 8, pct: 7.5, asOf: "2026-12-26T04:32:00.000Z" }, now)).toBe("₹8 · +7.5%");
    expect(gmpText(null, now)).toBe("not recorded");
  });
});

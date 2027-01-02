// task #660 L (SW-15): one spelling for crore amounts across the site ("₹714 Cr", "₹17.35 L Cr"), and
// house dates (not ISO) inside the FII & DII reconciliation notes. Before this change the Dashboard IPO
// line read "₹714 cr", Prism history and SIP Pulse read "lakh Cr", and the FII & DII note read "2026-10-27: ...".
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { cr } from "./money";
import { ipoLine } from "./fdNews";
import { rupees } from "./epsFormat";
import { money } from "./mfInsights";
import { crores } from "./mfPortfolio";
import { axisUnit } from "./chartUnits";
import { datesInText } from "./format";
import { crore as discoveryCrore } from "../discovery/model";
import { crore as siCrore } from "../superinvestors/parts";

// an amount with the unit glued on: + " cr", + " lakh Cr", ...} cr` (unit keys such as case "cr" are not amounts)
const APPENDED = /\+ ?["'`] (cr|crore|lakh cr|lakh Cr|L cr)["'`]|\} (cr|crore|lakh cr|lakh Cr|L cr)`/;
// a figure written into on-screen text: "above ₹100 crore" (written prose in content/ keeps the word, as the glossary: "₹ Cr is ₹ crore")
const WRITTEN = /[>·] [^<"`]*₹\d[\d,]* crore\b/;
const BAD = /₹[−-]?[\d,.]+ ?(cr|crore|lakh cr|lakh Cr|L cr)\b/;

describe("crore amounts use the site's one spelling", () => {
  it("every formatter writes Cr and L Cr", () => {
    const out = [cr(714), cr(-4.1, true), ipoLine({ kind: "main", priceLow: 120, priceHigh: 127, issueSizeCr: 714 } as never),
      rupees(7.14e9), rupees(1.735e12), money(714), money(173500), crores(714), discoveryCrore(714), siCrore(714)];
    for (const s of out) expect(s).not.toMatch(BAD);
    expect(cr(714)).toBe("₹714 Cr");
    expect(ipoLine({ kind: "main", priceLow: 120, priceHigh: 127, issueSizeCr: 714 } as never)).toContain("₹714 Cr");
    expect(rupees(1.735e12)).toBe("₹1.74 L Cr");
    expect(money(173500)).toBe("₹1.74 L Cr");
    expect(axisUnit(250000).label).toBe("₹ L Cr");
    expect(discoveryCrore(null)).toBe("—");
  });

  it("no source file spells a rupee crore amount as cr, crore or lakh Cr", () => {
    const root = new URL("..", import.meta.url).pathname;
    const hits: string[] = [];
    const walk = (d: string) => { for (const e of readdirSync(d, { withFileTypes: true })) { const f = e.name, p = join(d, f); if (e.isDirectory()) { if (f !== "__fixtures__") walk(p); continue; }
      if (!/\.(tsx?|jsx?)$/.test(f) || /\.test\./.test(f)) continue;
      readFileSync(p, "utf8").split("\n").forEach((l, i) => { if (!/^\s*(\/\/|\/?\*)/.test(l) && (APPENDED.test(l) || WRITTEN.test(l)) && /₹/.test(l)) hits.push(`${p.slice(root.length)}:${i + 1}`); }); } };
    walk(root);
    expect(hits).toEqual([]);
  });
});

describe("FII & DII reconciliation notes", () => {
  it("show dates in the house style, not ISO", () => {
    const s = datesInText("2026-10-27: FII net differs from the exchange figure");
    expect(s).not.toMatch(/\d{4}-\d{2}-\d{2}/);
    expect(s).toMatch(/27 Oct 2026/);
  });
});

describe("company names have no Ltd or Limited (task #660, M14; the owner, 29 Dec 2026; it replaces SW-15)", () => {
  it("the one rule: only the ending goes, with a Private before it", async () => {
    const { withoutLtd } = await import("./companyNames");
    const { displayName } = await import("./displayName");
    const { titleCase } = await import("./dashboard");
    const ipo = await import("./ipoCalendar");
    expect(displayName("ATOMBERG TECHNOLOGIES LIMITED")).toBe("Atomberg Technologies");
    expect(titleCase("Lalbaba Engineering Limited")).toBe("Lalbaba Engineering");
    expect(ipo.titleCase("HGS (India) Limited")).toBe("HGS (India)");
    expect(withoutLtd("Reliance Industries Ltd.")).toBe("Reliance Industries");
    expect(withoutLtd("NSE Data & Analytics Private Limited")).toBe("NSE Data & Analytics");
    expect(withoutLtd("Vardhan (P) Pvt. Ltd")).toBe("Vardhan (P)");
    for (const kept of ["Limited Brands Inc", "Reliance Industries", "Unlimited", "Ltd", "Motilal Oswal LLP"]) expect(withoutLtd(kept)).toBe(kept);
  });
  it("an answer of the server: every company field, the plain rows of the company list, and nothing else", async () => {
    const { plainNames } = await import("./companyNames");
    expect(plainNames({ name: "TCS Ltd", rows: [["TCS", "Tata Consultancy Services Ltd", "532540", 1]], deals: [{ company: "Ujin Pharma Limited", client: "NK SECURITIES PRIVATE LIMITED", clientKey: "NK SECURITIES PVT LTD" }],
      companies: ["A Ltd", "B"], title: "Reliance Industries Ltd has informed the Exchange about Reliance Retail Ltd", text: "By X Ltd", n: null })).toEqual(
      { name: "TCS", rows: [["TCS", "Tata Consultancy Services", "532540", 1]], deals: [{ company: "Ujin Pharma", client: "NK SECURITIES PRIVATE LIMITED", clientKey: "NK SECURITIES PVT LTD" }],
        companies: ["A", "B"], title: "Reliance Industries Ltd has informed the Exchange about Reliance Retail Ltd", text: "By X Ltd", n: null });
    expect(plainNames(null)).toBe(null); expect(plainNames("X Ltd")).toBe("X Ltd");
  });
  it("a search that types the ending still finds the company", async () => {
    const { rankCompanies } = await import("./companySearch");
    const { parseQuery } = await import("./searchPanel");
    const rows = [["RELIANCE", "Reliance Industries", "500325", 1], ["RPOWER", "Reliance Power", "532939", 1]] as const;
    expect(rankCompanies(rows, "reliance industries ltd")[0].symbol).toBe("RELIANCE");
    expect(parseQuery("Reliance Industries Limited").toks).toEqual(["reliance", "industries"]);
  });
});

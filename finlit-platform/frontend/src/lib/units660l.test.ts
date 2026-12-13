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

describe("company names end in Ltd, as the exchange lists them (SW-15: 'Ltd' vs 'Limited')", () => {
  it("an IPO filing's or AMFI file's 'Limited' or 'Ltd.' reads Ltd; words inside a name are kept", async () => {
    const { displayName, ltdName } = await import("./displayName");
    const { titleCase } = await import("./dashboard");
    const ipo = await import("./ipoCalendar");
    expect(displayName("ATOMBERG TECHNOLOGIES LIMITED")).toBe("Atomberg Technologies Ltd");
    expect(titleCase("Lalbaba Engineering Limited")).toBe("Lalbaba Engineering Ltd");
    expect(ipo.titleCase("HGS (India) Limited")).toBe("HGS (India) Ltd");
    expect(ltdName("Reliance Industries Ltd.")).toBe("Reliance Industries Ltd");
    expect(ltdName("Limited Brands Inc")).toBe("Limited Brands Inc");
    expect(ltdName("Reliance Industries Ltd")).toBe("Reliance Industries Ltd");
  });
});

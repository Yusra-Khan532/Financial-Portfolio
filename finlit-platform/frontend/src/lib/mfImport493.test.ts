// Task #493 (developer file 42, 1 Dec 2026): the MF statement import, on the pack's four dummy statements (lib/__fixtures__/mf-import-42, exactly as tested
// on the live site): B1 the purchase-date columns are read; D1 column detection on all four layouts stays right; A3 the import's answer in words; C1/B4 rows
// held elsewhere start unticked.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { fieldOf, statementFromFile } from "./mfStatement";
import { commitItems, commitWords, initialDecisions, initialSkips, type ReviewRow } from "./mfPortfolio";

const DIR = join(__dirname, "__fixtures__", "mf-import-42");
const file = (name: string) => new File([readFileSync(join(DIR, name))], name, { type: "text/csv" });

describe("task #493 B1: purchase dates", () => {
  it.each(["Purchase Date", "First Purchase Date", "Date of Purchase", "Investment Date", "Transaction Date"])("%s is a date column", (h) => expect(fieldOf(h)).toBe("date"));
  it("still leaves NAV and valuation dates alone", () => {
    expect(fieldOf("NAV Date")).toBeNull();
    expect(fieldOf("Valuation Date")).toBeNull();
  });
  it("reads Kuvera's First Purchase Date (it was dropped before), with the BOM and ₹ amounts", async () => {
    const st = await statementFromFile(file("kuvera_holdings.csv"));
    expect(st.headers.date).toBe("First Purchase Date");
    const hdfc = st.rows.find((r) => r.folio === "1023456789" && /Flexi/.test(r.name ?? ""))!;
    expect(hdfc.date).toBe("15/03/2024");
    expect(hdfc.invested).toBe("₹18,500.00");                       // the server reads the Indian format (Part D)
  });
});

describe("task #493 D1: the four layouts are still read", () => {
  it.each([["zerodha_coin_holdings.csv", 4], ["groww_holdings.csv", 4], ["kuvera_holdings.csv", 6], ["cams_mfcentral_summary.csv", 4]])("%s: %i fund rows", async (name, n) => {
    const st = await statementFromFile(file(name));
    expect(st.rows).toHaveLength(n);
    expect(st.headers.units).toBeTruthy();
  });
});

const row = (i: number, p: Partial<ReviewRow>): ReviewRow => ({ i, row: i + 1, name: "Fund", isin: "", status: "matched", reason: "", warnings: [], candidates: [], units: 10, folio: "1",
  fund: { code: 100 + i, name: "Fund", amc: "AMC", plan: "Direct", option: "Growth", active: true, navDate: null }, ...p });

describe("task #493 C1 and B4: rows held elsewhere", () => {
  it("start unticked, and a ticked one can be moved here", () => {
    const rows = [row(0, {}), row(1, { elsewhere: [{ pf: "g", name: "Groww", units: 95.3, note: "Folio 45612378 is already in Groww." }] }),
      row(2, { folio: "", maybeSame: { folio: "88", pf: "g", name: "Groww", note: "This may be the same holding as folio 88 in Groww." } })];
    const skip = initialSkips(rows);
    expect([...skip]).toEqual([1, 2]);
    expect(commitItems(rows, initialDecisions(rows), skip).map((x) => x.code)).toEqual([100]);
    skip.delete(1);
    expect(commitItems(rows, initialDecisions(rows), skip, new Set([1]))[1]).toEqual({ code: 101, folio: "1", units: 10, invested: null, boughtOn: null, move: true });
  });
});

describe("task #493 A3: what the import changed, in words", () => {
  it("names the platform, and says removed lines only when above 0", () => {
    expect(commitWords({ status: "saved", added: 4, replaced: 0, skipped: 0, duplicates: 0, linesRemoved: 0 }, "TEST Zerodha Coin")).toBe("Imported: 4 funds added to TEST Zerodha Coin.");
    expect(commitWords({ status: "saved", added: 1, replaced: 2, skipped: 1, duplicates: 1, moved: 1, linesRemoved: 3 }, "CAMS"))
      .toBe("Imported: 1 fund added to CAMS, 2 replaced, 1 moved here from another platform, 1 already held (skipped), 1 repeated line counted once, 3 earlier lines removed.");
  });
});

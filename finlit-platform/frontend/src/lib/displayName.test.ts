// Task #542 (dev pack 5.4.2, item 12): one display helper turns fund and company names from data in capitals into title case, keeping the known short forms.
import { readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { ABBREV, displayName } from "./displayName";
import { holdingName } from "./holdingName";
import { tidyName } from "./mfKeyFigs";
import { titleCase as ipoTitle } from "./ipoCalendar";
import { titleCase as dashTitle } from "./dashboard";
import { shortFund } from "./mfPack";
import { subOf, titleOf } from "./companyLabel";

const SRC = resolve(__dirname, "..");
const code = (p: string) => readFileSync(join(SRC, p), "utf8").split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l)).join("\n");

describe("displayName", () => {
  it("reads the same as the server's own page (backend display_name.py, task #922)", () => {
    const pairs = JSON.parse(readFileSync(resolve(__dirname, "../../../backend/tests/fixtures/display_names_922.json"), "utf8")) as [string, string][];
    expect(pairs.length).toBeGreaterThan(40);
    for (const [raw, shown] of pairs) expect(displayName(raw)).toBe(shown);
  });
  it("the pack's examples: title case, the short forms kept", () => {
    expect(displayName("SBI HEALTHCARE OPPORTUNITIES FUND")).toBe("SBI Healthcare Opportunities Fund");
    expect(displayName("ICICI PRUDENTIAL SILVER ETF")).toBe("ICICI Prudential Silver ETF");
    expect(displayName("LINDE INDIA")).toBe("Linde India");
    expect(displayName("ADANI PORTS AND SPECIAL ECO")).toBe("Adani Ports and Special Eco");
    expect(displayName("SBI LIQUID FUND")).toBe("SBI Liquid Fund");
  });
  it("every short form the item lists, including the two in mixed case (FoF, BeES)", () => {
    for (const w of ["SBI", "ICICI", "HDFC", "UTI", "IDFC", "LIC", "DSP", "HSBC", "PGIM", "ETF", "PSU", "IT"]) expect(ABBREV.has(w), w).toBe(true);
    expect(displayName("HDFC NIFTY IT ETF")).toBe("HDFC Nifty IT ETF");
    expect(displayName("UTI NIFTY PSU BANK ETF")).toBe("UTI Nifty PSU Bank ETF");
    expect(displayName("IDFC DSP LIC HSBC PGIM")).toBe("IDFC DSP LIC HSBC PGIM");
    expect(displayName("MIRAE ASSET NYSE FANG+ ETF FOF")).toBe("Mirae Asset Nyse Fang+ ETF FoF");
    expect(displayName("NIPPON INDIA ETF NIFTY BEES")).toBe("Nippon India ETF Nifty BeES");
  });
  it("a name in mixed case is the company's own spelling and is kept (a short form written Itc or Hdfc goes back to capitals)", () => {
    expect(displayName("HGS (India) Limited")).toBe("HGS (India) Ltd");
    expect(displayName("Itc Limited")).toBe("ITC Ltd");
    expect(displayName("Bank Of Baroda")).toBe("Bank of Baroda");
    expect(displayName("Nippon India Etf Nifty Bees")).toBe("Nippon India ETF Nifty BeES");
    expect(displayName("It Is Fine")).toBe("It Is Fine");
    expect(displayName("")).toBe(""); expect(displayName(null)).toBe("");
  });
});

describe("one helper: the old ones delegate to it", () => {
  it("each gives displayName's answer for a name in capitals", () => {
    expect(holdingName("EQ - BHARTI AIRTEL LTD.")).toBe("Bharti Airtel Ltd");
    expect(tidyName("EQ - STATE BANK OF INDIA")).toBe(displayName("STATE BANK OF INDIA"));
    expect(ipoTitle("NATIONAL STOCK EXCHANGE OF INDIA LIMITED")).toBe("National Stock Exchange of India Ltd");
    expect(dashTitle("ANTALA INDUSTRIES LTD")).toBe("Antala Industries Ltd");
    expect(shortFund("SBI SMALL CAP FUND")).toBe("SBI Small Cap");
    expect(shortFund("ICICI PRUDENTIAL NIFTY IT ETF FOF")).toBe("ICICI Prudential Nifty IT ETF FoF");
  });
  it("no helper keeps its own list of short forms any more", () => {
    expect(code("lib/mfKeyFigs.ts")).not.toMatch(/const ABBR = /);
    expect(code("lib/mfPack.ts")).not.toMatch(/const ACRONYMS = /);
    expect(code("lib/holdingName.ts")).not.toMatch(/export const ABBREV = new Set/);
  });
});

describe("where names from data are shown", () => {
  it("the company line of every list (a code stays a code)", () => {
    expect(subOf({ symbol: "LINDEINDIA", name: "LINDE INDIA" })).toBe("Linde India");
    expect(titleOf({ symbol: "SILVERBEES", name: "NIPPON INDIA SILVER ETF" })).toBe("SILVERBEES");
    expect(titleOf({ symbol: "526775", name: "ADANI PORTS AND SPECIAL ECO" })).toBe("Adani Ports and Special Eco");
  });
  it("the fund and ETF lists, their pages, similar funds, the largest fund and Superinvestors use it", () => {
    for (const f of ["mf/FundTable.tsx", "etf/List.tsx", "etf/Detail.tsx", "mf/report/FundReport.tsx" /* task #546: the scheme page */, "mf/SimilarFunds.tsx", "mf/Summary.tsx", "superinvestors/parts.tsx"])
      expect(code(f), f).toContain("displayName(");
    expect(code("mf/FundTable.tsx")).toContain("{displayName(r.name)}</Link>");
    expect(code("etf/List.tsx")).toContain("{displayName(i.name)}</Link>");
  });
});

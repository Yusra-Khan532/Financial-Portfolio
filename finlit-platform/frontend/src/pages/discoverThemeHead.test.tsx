import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { Board, DRow, SrcData } from "../discovery/model";
import { sameList } from "../discovery/Views";
import { headOf } from "./Discovery";

const theme = (name: string, n: number, also: number) => ({ name, label: name, short: name, broad: false, n, also, news: { filings: 0, positive: 0, negative: 0 }, verify: [], merged: [] });
const BOARD = { themes: [theme("Defence & Aerospace", 31, 48), theme("Nuclear Energy", 1, 1), theme("Quantum & Frontier Computing", 0, 2)] } as unknown as Board;
const src = (p: string) => readFileSync(new URL(p, import.meta.url), "utf8");

describe("a theme page's own title and heading (Discover)", () => {
  it("names the theme and its counts, in the words the server sends", () => {
    expect(headOf("/discover/themes/defence-and-aerospace", BOARD)).toEqual(["Defence & Aerospace: Listed Indian Companies",
      "31 listed Indian companies have Defence & Aerospace as their main theme, and 48 more mention it. Placed by their own investor presentations. Information only."]);
    expect(headOf("/discover/themes/nuclear-energy/", BOARD)[1]).toMatch(/^1 listed Indian company has Nuclear Energy as its main theme, and 1 more mentions it\./);
    expect(headOf("/discover/themes/quantum-and-frontier-computing", BOARD)[1]).toMatch(/^No company on FinLit Discover has .* as its main theme now; 2 mention it\./);
  });
  it("keeps Discover's own title everywhere else, and until the board is in", () => {
    for (const p of ["/discover", "/discover/themes/not-a-theme", "/discover/themes"]) expect(headOf(p, BOARD)[0]).toBe("Discover");
    expect(headOf("/discover/themes/defence-and-aerospace", undefined)[0]).toBe("Discover");
  });
  it("has one h1 on a theme's page: the theme, not the box above it", () => {
    expect(src("../discovery/Views.tsx")).toContain('<h1 className="ui-title dsc-th1">{t.label}');
    expect(src("../components/discover/v715/Shell.tsx")).toContain('const Name = c.route.theme || c.route.macro || c.route.industry || c.route.event || c.route.bucket ? "p" : "h1"');
  });
});

describe("a macro sector's, a sector's and an industry's own title and heading", () => {
  const row = (s: string, mac: string | null, sc: string | null, ind: string | null) => ({ s, n: s, th: "Defence & Aerospace", sec: [], mac, sc, ind });
  const B = { ...BOARD, rows: [row("ZZ1", "Utilities", "Power", "Power"), row("ZZ2", "Utilities", "Utilities", "Other Utilities"), row("ZZ3", null, null, null)] } as unknown as Board;
  it("says the level and counts its companies, in the words the server sends", () => {
    expect(headOf("/discover/sectors/utilities", B)).toEqual(["Utilities (Macro Sector): Listed Indian Companies",
      "2 listed Indian companies on FinLit Discover are in NSE's Utilities macro sector. With the themes of their own investor presentations. Information only."]);
    expect(headOf("/discover/sectors/utilities/utilities/", B)).toEqual(["Utilities Sector: Listed Indian Companies",
      "1 listed Indian company on FinLit Discover is in NSE's Utilities sector. With the themes of their own investor presentations. Information only."]);
    expect(headOf("/discover/industries/other-utilities", B)[0]).toBe("Other Utilities Industry: Listed Indian Companies");
  });
  it("keeps Discover's own title for a made-up one, and until the board is in", () => {
    for (const p of ["/discover/sectors/energy", "/discover/sectors/energy/power", "/discover/industries/power/x"]) expect(headOf(p, B)[0]).toBe("Discover");
    expect(headOf("/discover/sectors/utilities", undefined)[0]).toBe("Discover");
  });
  it("links a level that repeats the one above to the page that is in search, as the server's text does", () => {
    const r = (mac: string, sct: string, ind: string) => ({ mac, sct, ind }) as DRow;
    const all = [r("Healthcare", "Healthcare", "Pharma"), r("Healthcare", "Healthcare", "Hospitals"), r("Utilities", "Power", "Power"), r("Utilities", "Utilities", "Water"), r("Energy", "Oil", "Gas")];
    const at = (f: (x: DRow) => boolean, mac: string, sct?: string) => sameList(all, all.filter(f), mac, sct)?.to ?? null;
    expect(at((x) => x.sct === "Healthcare", "Healthcare")).toBe("/discover/sectors/healthcare");
    expect(at((x) => x.ind === "Power", "Utilities", "Power")).toBe("/discover/sectors/utilities/power");
    expect(at((x) => x.ind === "Gas", "Energy", "Oil")).toBe("/discover/sectors/energy");
    expect(at((x) => x.ind === "Pharma", "Healthcare", "Healthcare")).toBeNull();
    expect(at((x) => x.sct === "Power", "Utilities")).toBeNull();
  });
  it("has one h1: the level's name", () => {
    const v = src("../discovery/Views.tsx");
    expect(v).toContain('<h1 className="ui-title dsc-th1">{name}</h1>');
    expect(v).toContain('<h1 className="ui-title dsc-th1">{ind}</h1>');
  });
});

describe("the list views, a filing group's and a call topic's own title", () => {
  const ev = (o: Record<string, number>) => ({ s: "ZZ", n: "ZZ", th: "x", sec: [], mac: "Energy", sc: "Oil", ind: "Gas", ev: o });
  const B = { ...BOARD, days: 90, rows: [ev({ order: 2 }), ev({ order: 1, legal: 1 }), ev({})] } as unknown as Board;
  const C = { companies: 1367, buckets: [{ name: "Call: Margins & Profitability", label: "Margins & Profitability", companies: 952 }, { name: "Call: Demand", label: "Demand", companies: 1 }] } as unknown as SrcData;
  it("uses the words the server sends", () => {
    expect(headOf("/discover/changes/order", B)).toEqual(["Order wins: Filings of the Last 90 Days", "2 listed Indian companies on FinLit Discover made at least one exchange filing in the last 90 days that FinLit sorts under Order wins. Information only."]);
    expect(headOf("/discover/changes/legal", B)[1]).toMatch(/^1 listed Indian company on FinLit Discover made at least one exchange filing in the last 90 days that FinLit sorts under Legal and regulatory\./);
    expect(headOf("/discover/changes/rating", B)[1]).toMatch(/^No company on FinLit Discover made an exchange filing in the last 90 days that FinLit sorts under Credit ratings\./);
    expect(headOf("/discover/changes", B)[0]).toBe("What Changed: Filings of Listed Indian Companies");
    expect(headOf("/discover/sectors", B)).toEqual(["NSE Sectors and Industries: Listed Indian Companies", "3 listed Indian companies on FinLit Discover by NSE macro sector, sector and industry. Information only."]);
    expect(headOf("/discover/calls", B, C)).toEqual(["Indian Earnings Calls by Topic", "The newest earnings calls of 1,367 listed Indian companies, sorted into 2 topics. Information only."]);
    expect(headOf("/discover/calls/margins-and-profitability", B, C)).toEqual(["Margins & Profitability: Indian Earnings Calls",
      "Margins & Profitability: 952 listed Indian companies name its keywords on their newest earnings call. Information only."]);
    expect(headOf("/discover/calls/demand", B, C)[1]).toContain("1 listed Indian company names its keywords on its newest earnings call");
    expect(headOf("/discover/changes/order-book", B)[0]).toBe("Order book (₹)");
    expect(headOf("/discover/companies", B)[0]).toBe("All companies on Discover");
  });
  it("keeps Discover's own title for a made-up one and until the figures are in", () => {
    for (const p of ["/discover/changes/zz", "/discover/calls/zz", "/discover/companies/x", "/discover/zz"]) expect(headOf(p, B, C)[0]).toBe("Discover");
    for (const p of ["/discover/changes/order", "/discover/changes", "/discover/sectors", "/discover/calls", "/discover/calls/demand"]) expect(headOf(p, undefined)[0]).toBe("Discover");
  });
  it("has one h1 on a page under a view: its own name", () => {
    expect(src("../discovery/Views.tsx")).toContain('<h1 className="ui-title dsc-th1">{e.t}</h1>');
    expect(src("../discovery/Sources.tsx")).toContain('<h1 className="ui-title dsc-th1">{b!.label}</h1>');
  });
});

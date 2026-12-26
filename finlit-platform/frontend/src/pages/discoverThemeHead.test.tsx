import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { Board, DRow } from "../discovery/model";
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
    expect(src("../components/discover/v715/Shell.tsx")).toContain('const Name = c.route.theme || c.route.macro || c.route.industry ? "p" : "h1"');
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
  it("keeps Discover's own title for a made-up one, the lists, and until the board is in", () => {
    for (const p of ["/discover/sectors", "/discover/sectors/energy", "/discover/sectors/energy/power", "/discover/industries", "/discover/industries/power/x"]) expect(headOf(p, B)[0]).toBe("Discover");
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

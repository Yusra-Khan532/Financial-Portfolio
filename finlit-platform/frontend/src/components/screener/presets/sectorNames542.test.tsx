// @vitest-environment jsdom
// Task #542 (dev pack 5.4.2), items 66 and 67: one list of sector names (NSE's, as Sector Pulse uses them) and "industries" where industries are counted;
// Sector Pulse's colour map for the screener's Sector reading chips, and one name for each Rotation box.
import { readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { COLOUR } from "../../../lib/pulsePack";
import { CORNER_WORD } from "../../../lib/rotation";
import { NSE_SECTORS } from "../../../lib/nseTaxonomy";
import { nseSectorOf, sectorBoard } from "../../../lib/markets";
import { glance } from "../../dashboard/Portfolio";
import type { Row } from "../../../lib/screener";
import { pulseInk } from "./ScreenView";
import { IndustryBoard } from "./ScreenParts";

const SRC = resolve(__dirname, "../../..");
const read = (p: string) => readFileSync(join(SRC, p), "utf8");
const code = (p: string) => read(p).split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l)).join("\n");
afterEach(cleanup);

describe("item 66: one list of sector names, NSE's", () => {
  const r = (symbol: string, o: Partial<Row>) => ({ symbol, name: symbol, price: 10, change_pct: 1, market_cap: 1000, ...o }) as Row;
  it("Sectors today groups by NSE's sectors (Information Technology, Realty, Fast Moving Consumer Goods), never the dashboard's own list", () => {
    const b = sectorBoard([r("A", { sector: "Computers - Software & Consulting", cls_sector: "Information Technology" }), r("B", { sector: "Residential, Commercial Projects", cls_industry: "Realty" }),
      r("C", { sector: "Diversified FMCG", nse_industry: "Diversified FMCG" })]);
    expect(b.map((x) => x.sector).sort()).toEqual(["Fast Moving Consumer Goods", "Information Technology", "Realty"]);
    for (const x of b) expect((NSE_SECTORS as readonly string[]).includes(x.sector)).toBe(true);
    expect(code("lib/markets.ts")).not.toMatch(/"IT & software"|"Real estate"|"FMCG & food"/);
    expect(nseSectorOf({ cls_sector: "Real estate" })).toBeNull();
  });
  it("the dashboard's holdings line counts NSE industries and calls them industries", () => {
    const rows = [r("A", { cls_industry: "Banks", sector: "Private Sector Bank" }), r("B", { cls_industry: "Banks", sector: "Public Sector Bank" }), r("C", { nse_industry: "IT - Software", sector: "Computers - Software & Consulting" })];
    const g = glance(["A", "B", "C"], rows);
    expect(g.industries).toBe(2);                                                    // the provider's names would have made it 3 "sectors"
    expect(g.largest).toEqual({ name: "Banks", count: 2 });
    const src = read("components/dashboard/Portfolio.tsx");
    expect(src).toContain('{g.industries} {g.industries === 1 ? "industry" : "industries"}');
    expect(src).not.toMatch(/"sector" : "sectors"/);
  });
});

describe("item 67: Sector Pulse's colour map in the screener, and one name per Rotation box", () => {
  it("the Pulse chip takes its colour from Sector Pulse's map: Below trend #E9B949, Losing steam #D9727C", () => {
    expect(pulseInk("washout")).toEqual({ "--pls": COLOUR.sold_off });
    expect(pulseInk("fading")).toEqual({ "--pls": COLOUR.losing });
    expect(COLOUR.sold_off).toBe("#E9B949"); expect(COLOUR.losing).toBe("#D9727C");
    expect(pulseInk("thrust_cap")).toEqual({ "--pls": COLOUR.crash });
    expect(pulseInk(null)).toBeUndefined();
    const css = read("styles/screens243.css");
    expect(css).not.toMatch(/\.psx3-pls\.is-(washout|fading|thrust_c|thrust_cap|confirmed)/);   // no second colour map
    expect(css).toMatch(/\.psx3-pls \{ --pls: var\(--faint\);[^}]*background: color-mix\(in srgb, var\(--pls\) 20%, transparent\);/);
  });
  it("the Rotation box is named from its code: a list stored as 'Behind and slipping' reads 'Behind and slowing'", () => {
    expect(CORNER_WORD.behind_slipping).toBe("Behind and slowing");
    expect(read("components/screener/presets/ScreenView.tsx")).toContain('{CORNER_WORD[String(r.sr_corner)] ?? v.split(" · ")[0]}');
    const { container } = render(<IndustryBoard board={[{ slug: "power", name: "Power", n: 3, corner: "behind_slipping", rotation: "Behind and slipping", pulse: "Below trend", pulseCode: "washout" }]} on={null} onPick={() => {}} />);
    const chip = container.querySelector("button.psx3-ind1")!;
    expect(chip.getAttribute("title")).toMatch(/^Behind and slowing · /);
    expect(chip.getAttribute("title")).not.toContain("slipping");
  });
});

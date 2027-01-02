// Task #710, the team's send-back of 17 Dec 2026 (8 points). Each test fails on the code before the fix.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { comparableGroups, coSub, coTitle } from "./v710b/logic710b";
import { RAIL, currentPage, railLabel, sectionOf } from "../../lib/navMenu";

const css = (f: string) => readFileSync(new URL(`../../styles/${f}`, import.meta.url), "utf8");
const rule = (sheet: string, sel: string) => sheet.split("\n").find((l) => l.startsWith(sel + " {")) ?? "";

describe("points 1, 2 and 3: names, company lines and the phone tiles wrap instead of being cut", () => {
  const a = css("results710.css"), b = css("results710b.css");
  it.each([
    [a, ".r7-nm"], [a, ".r7-l2"], [a, ".r7-sts"], [a, ".r7-ptile .r7-ts"], [a, ".r7-why"], [a, ".r7-v2"], [a, ".r7-gn2"], [a, ".r7-pc-kv span"], [a, ".r7-pc-kv p"],
    [b, ".r7b .b7-gnm"], [b, ".r7b .b7-l2"], [b, ".r7b .b7-nm"], [b, ".r7b .b7-ch"], [b, ".r7b .b7-bn small"], [b, ".r7b .b7-cob small"],
  ])("%#: %s has no ellipsis", (sheet, sel) => {
    const r = rule(sheet, sel);
    expect(r, sel).not.toBe("");
    expect(r).not.toMatch(/text-overflow: ellipsis/);
    expect(r).not.toMatch(/white-space: nowrap/);
  });
  it("the phone tile is wide enough for a figure and its unit, which may wrap", () => {
    expect(rule(a, ".r7-ptile")).toMatch(/width: 184px;/);
    expect(rule(a, ".r7-ptile .r7-tv")).toMatch(/flex-wrap: wrap/);
  });
  it("the calendar's 74 px day box is left as it is (an open question of #660)", () => {
    expect(rule(b, ".r7b .b7-cc")).toMatch(/text-overflow: ellipsis/);
    expect(rule(b, ".r7b .b7-cnm")).toMatch(/text-overflow: ellipsis/);
  });
});

describe("point 4: the tab and the heading count the same groups", () => {
  it("only groups with 5 or more companies declared with figures", () => {
    const inds = [{ name: "A", companies: 9, declared: 9, withNumbers: 9 }, { name: "B", companies: 6, declared: 6, withNumbers: 4 }, { name: "C", companies: 5, declared: 5 }, { name: "D", companies: 3, declared: 3 }];
    expect(comparableGroups(inds).map((g) => g.name)).toEqual(["A", "C"]);
    const page = readFileSync(new URL("../../pages/Results.tsx", import.meta.url), "utf8");
    expect(page).toMatch(/industries: kpi\?\.industries \? n0\(comparableGroups\(kpi\.industries\)\.length\)/);
    const view = readFileSync(new URL("./v710b/IndustriesView710.tsx", import.meta.url), "utf8");
    expect(view).toMatch(/const shown = useMemo\(\(\) => comparableGroups\(inds\), \[inds\]\);/);
  });
});

describe("point 5 (team's answer A): no Tools button on /results at phone width", () => {
  it("only this page hides it, under 861 px", () => {
    expect(css("results710.css")).toMatch(/@media \(max-width: 860px\) \{\n {2}html:has\(\.r7-page\) \.ma-fab, html:has\(\.r7-page\) \.ma-fabp \{ display: none !important; \}/);
    expect(css("mobile-app.css")).not.toMatch(/r7-page/);
  });
});

describe("point 6 (team's answer A): the rail entry names the page you are on", () => {
  const news = RAIL.find((s) => s.id === "news")!;
  it.each([["/results", "Results"], ["/results?view=industries", "Results"], ["/ipo", "IPO"], ["/news", "News"], ["/concalls", "News"], ["/news?co=TCS&range=90", "News"]])("%s → %s", (path, want) => {
    const p = path.split("?")[0];
    expect(sectionOf(p)).toBe("news");
    expect(railLabel(news, currentPage(p))).toBe(want);
  });
  it("away from the group, and in every other group, the usual short name", () => {
    expect(railLabel(news, null)).toBe("News");
    for (const s of RAIL.filter((x) => x.id !== "news")) expect(railLabel(s, "/results")).toBe(s.short);
  });
});

describe("point 8: the company name first in the calendar list and the industry panel", () => {
  it("name, then the code and industry", () => {
    expect(coTitle({ symbol: "CRYSTALCP", name: "Crystal Crop Protection Ltd" })).toBe("Crystal Crop Protection");
    expect(coSub({ symbol: "CRYSTALCP", name: "Crystal Crop Protection Ltd", industry: "Fertilizers & Agrochemicals" })).toBe("CRYSTALCP · Fertilizers & Agrochemicals");
    expect(coTitle({ symbol: "540696", name: "Khfm Hospitality & Facility Management Services Ltd" })).toBe("Khfm Hospitality & Facility Management Services");
    expect(coSub({ symbol: "540696", name: "Khfm Hospitality", industry: "Commercial Services & Supplies" })).toBe("BSE 540696 · Commercial Services & Supplies");
    expect(coTitle({ symbol: "MASON", name: null })).toBe("MASON");
    expect(coSub({ symbol: "MASON", name: null, industry: "Realty" })).toBe("Realty");
  });
});

describe("same-kind sweep: a chosen drop-down value is never cut", () => {
  it("the filter and sort lists have no fixed cap or ellipsis", () => {
    const s = css("results710.css");
    const rules = s.match(/\.r7-(fsel|tsel)[^{]*select[^{]*\{[^}]*\}/g) ?? [];
    expect(rules.length).toBeGreaterThan(2);
    for (const r of rules) { expect(r).not.toMatch(/text-overflow:\s*ellipsis/); expect(r).not.toMatch(/max-width:\s*\d+px/); }
  });
});

describe("team note of 17 Dec: names on Results drop a trailing Ltd / Limited; the full name stays on hover", () => {
  it("coName drops only the end of the name and keeps the rest as written", async () => {
    const { coName, coLines } = await import("./v710/format");
    expect(coName("Divi's Laboratories Limited")).toBe("Divi's Laboratories");
    expect(coName("Tata Chemicals Ltd.")).toBe("Tata Chemicals");
    expect(coName("Media, Entertainment & Publication Ltd")).toBe("Media, Entertainment & Publication");
    expect(coName("Limited Edition Holdings Ltd")).toBe("Limited Edition Holdings");
    expect(coName("ACME LTD")).toBe("Acme");   // names in capitals in the site's case, as before
    const { dayName } = await import("./v710/format");
    expect(dayName("INDIACEM")).toBe("INDIACEM");
    expect(dayName("Bharat Bijlee Limited")).toBe("Bharat Bijlee");
    const l = coLines({ symbol: "543210", name: "Small Co Limited", industry: "IT - Software", sector: null });
    expect(l).toMatchObject({ title: "Small Co", full: "Small Co", sub: "BSE 543210 · IT - Software" });
  });
  it("the calendar list and the industry panel show the short name and keep the full one for the hover", () => {
    expect(coTitle({ symbol: "TCS", name: "Tata Consultancy Services Limited" })).toBe("Tata Consultancy Services");
    const view = readFileSync(new URL("./v710b/IndustriesView710.tsx", import.meta.url), "utf8");
    const cal = readFileSync(new URL("./v710b/CalendarView710.tsx", import.meta.url), "utf8");
    const co = readFileSync(new URL("./v710/Companies.tsx", import.meta.url), "utf8");
    expect(view).toMatch(/title=\{coFull\(r\)\}/);
    expect(cal).toMatch(/title=\{coFull\(r\)\}/);
    expect(co).toMatch(/title=\{l\.full\}>\{l\.title\}/);
  });
  it("displayName for the rest of the site drops it too (task #660, M14: the owner, 29 Dec)", async () => {
    const { displayName } = await import("../../lib/displayName");
    expect(displayName("Tata Chemicals Limited")).toBe("Tata Chemicals");
  });
});

// Task #544 (6 Dec 2026): "wherever IPOs is written remove it and make it only IPO, and wherever in the platform we have mentioning of Funds
// mention Mutual Funds". Fails the moment "IPOs" comes back in a menu, a label, a page name or any visible text in the source, or a menu or
// section is named plain "Funds" again. Addresses (/ipo, /funds), API fields and code names are not words on the page and stay as they are.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { MENU, MORE, PRICING, SECTIONS, MARKETS_TODAY } from "./lib/nav";
import { RAIL, TOP_BAR, TOP_MORE, PAGES, SEARCHABLE } from "./lib/navMenu";
import { HUBS, MOST_USED, TOOLS, toolsList, TOOL_GROUPS } from "./lib/mobileNav";
import { resolveLink, pageNameFor } from "./lib/pageHeader";
import { WIDGETS as DASH_WIDGETS } from "./lib/prefs";
import { AREAS, PLANS, CLIPS } from "./landing/goliveData";
import { PAGE_FAQS } from "./content/pageFaqs";
import { MCP_TOOLS } from "./lib/mcpTools";
import glossary from "./content/glossary.json";

const IPOS = /\bIPOs\b/;
const words = (x: unknown): string[] => (typeof x === "string" ? [x] : Array.isArray(x) ? x.flatMap(words) : x && typeof x === "object" ? Object.values(x).flatMap(words) : []);

describe("task #544: IPO, never IPOs", () => {
  it("every menu: the side menu, the rail, the top bar, More, Find a page, the phone app's chips and tools", () => {
    const all = [MENU, SECTIONS, MORE, PRICING, MARKETS_TODAY, RAIL, TOP_BAR, TOP_MORE, PAGES, SEARCHABLE, HUBS, MOST_USED, TOOLS, TOOL_GROUPS,
      ["/", "/ipo", "/markets", "/results"].map((p) => toolsList(p))];
    for (const w of words(all)) expect(w).not.toMatch(IPOS);
    expect(MENU.find((g) => g.id === "news")!.title).toBe("Results, IPO & news");
    expect(PAGES.find((p) => p.to === "/ipo")!.label).toBe("IPO");
    expect(HUBS.markets.find((c) => c.to === "/ipo")!.label).toBe("IPO");
  });
  it("page names, quick links, the dashboard's widgets, the landing page, the plans table, the FAQs and the glossary", () => {
    expect(resolveLink("/ipo")!.label).toBe("IPO");
    expect(pageNameFor("/ipo")).toBe("IPO");
    for (const w of words([DASH_WIDGETS, AREAS, PLANS, Object.keys(CLIPS), PAGE_FAQS])) expect(w).not.toMatch(IPOS);
    const g = glossary as { topics: string[]; terms: Record<string, unknown>[] };
    for (const w of words([g.topics, g.terms.map(({ aliases: _search, ...shown }) => shown)])) expect(w).not.toMatch(IPOS);   // aliases are search words only
  });
  it("no visible text in the source says IPOs (comments, addresses and code names aside)", () => {
    const files: string[] = [];
    const walk = (d: string) => { for (const n of readdirSync(d)) { const p = join(d, n); if (statSync(p).isDirectory()) { if (n !== "__fixtures__") walk(p); } else if (/\.(tsx?|jsx?|json)$/.test(n) && !/\.test\./.test(n) && n !== "glossary.json") files.push(p); } };
    walk(new URL(".", import.meta.url).pathname);
    const hits = files.flatMap((f) => {
      const code = readFileSync(f, "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:"'`])\/\/.*$/gm, "$1");
      return code.split("\n").filter((l) => IPOS.test(l)).map((l) => `${f.split("/src/")[1]}: ${l.trim().slice(0, 120)}`);
    });
    expect(hits).toEqual([]);
  });
});

describe("task #544: Mutual funds, never plain Funds", () => {
  it("the top bar, the menus, the rail word, the phone app's chips and the footer column", () => {
    expect(TOP_BAR.find((t) => t.id === "funds")!.label).toBe("Mutual funds");
    expect(SECTIONS.find((s) => s.id === "funds")!.label).toBe("Mutual funds");
    expect(RAIL.find((s) => s.id === "funds")!.short).toBe("Mutual funds");
    expect(HUBS.folio.find((c) => c.to === "/mf-portfolio")!.label).toBe("Mutual funds");
    const labels = words([MENU, SECTIONS, MORE, RAIL.map((s) => [s.title, s.short]), TOP_BAR, TOP_MORE, HUBS, MOST_USED, TOOLS, TOOL_GROUPS]);
    expect(labels.filter((w) => /^Funds\b/.test(w))).toEqual([]);
    const layout = readFileSync(new URL("./components/Layout.tsx", import.meta.url), "utf8");
    expect(layout).toContain('{ title: "Mutual funds and Workspace"');
    expect(layout).not.toMatch(/title: "Funds|label: "Compare funds"|label: "Fund score screener"/);
  });
  it("page names and the sections of the FAQs page and Connect AI", () => {
    expect([pageNameFor("/funds/compare"), pageNameFor("/funds/insights"), pageNameFor("/fund-score-screener"), pageNameFor("/funds/119551")])
      .toEqual(["Mutual fund compare", "Mutual fund trends", "Mutual Fund Score screener", "Mutual fund page"]);
    expect(resolveLink("/fund-score-screener")!.label).toBe("Mutual Fund Score screener");
    expect([...new Set(PAGE_FAQS.map((f) => f.section))]).not.toContain("Funds");
    expect(PAGE_FAQS.filter((f) => f.section === "Mutual funds & ETFs").map((f) => f.title)).toEqual(["Mutual funds", "ETFs", "Mutual fund industry trends"]);
    expect([...new Set(MCP_TOOLS.map((t) => t.group))]).not.toContain("Funds");
  });
});

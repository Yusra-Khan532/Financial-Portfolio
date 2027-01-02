// Task #544 (6 Dec 2026): "wherever IPOs is written remove it and make it only IPO, and wherever in the platform we have mentioning of Funds
// mention Mutual Funds". Fails the moment "IPOs" comes back in a menu, a label, a page name or any visible text in the source, or a menu or
// section is named plain "Funds" again. Addresses (/ipo, /funds), API fields and code names are not words on the page and stay as they are.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { MENU, HEADER_MENUS, HEADER_ITEMS, PLANS_PAGE, FAQS, MF_SCORE, MARKETS_TODAY } from "./lib/nav";
import { RAIL, PAGES, SEARCHABLE } from "./lib/navMenu";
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
  it("every menu: the side menu, the rail, the header's seven menus (task #553), Find a page, the phone app's chips and tools", () => {
    const all = [MENU, HEADER_MENUS, HEADER_ITEMS, PLANS_PAGE, FAQS, MF_SCORE, MARKETS_TODAY, RAIL, PAGES, SEARCHABLE, HUBS, MOST_USED, TOOLS, TOOL_GROUPS,
      ["/", "/ipo", "/markets", "/results"].map((p) => toolsList(p))];
    for (const w of words(all)) expect(w).not.toMatch(IPOS);
    expect(MENU.find((g) => g.id === "news")!.title).toBe("Results, IPO & news");
    expect(PAGES.find((p) => p.to === "/ipo")!.label).toBe("IPO");
    expect(HEADER_ITEMS.find((p) => p.to === "/ipo")!.label).toBe("IPO");
    expect(MARKETS_TODAY.sub).toContain("IPO and results this week");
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
    const walk = (d: string) => { for (const n of readdirSync(d)) { const p = join(d, n); if (statSync(p).isDirectory()) { if (n !== "__fixtures__") walk(p); } else if (/\.(tsx?|jsx?|json)$/.test(n) && !/\.test\./.test(n) && !/\.pack\.json$/.test(n) && n !== "glossary.json") files.push(p); } };   // *.pack.json: a design pack kept as drawn, read by its own test only
    walk(new URL(".", import.meta.url).pathname);
    const hits = files.flatMap((f) => {
      const code = readFileSync(f, "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:"'`])\/\/.*$/gm, "$1");
      return code.split("\n").filter((l) => IPOS.test(l)).map((l) => `${f.split("/src/")[1]}: ${l.trim().slice(0, 120)}`);
    });
    expect(hits).toEqual([]);
  });
});

describe("task #544: Mutual funds, never plain Funds", () => {
  it("the header menus, the side menu, the rail word, the phone app's chips and the footer column", () => {
    // task #553's header (header-menus.json) names the fund menu "MF & ETF": never plain "Funds"
    expect(HEADER_MENUS.find((t) => t.id === "funds")!.label).toBe("MF & ETF");
    expect([RAIL.find((s) => s.id === "funds")!.title, RAIL.find((s) => s.id === "funds")!.short]).toEqual(["Mutual funds & ETFs", "MF & ETF"]);   // 26 Dec 2026: the folded menu (84 px) uses the top bar's short form
    expect(HUBS.folio.find((c) => c.to === "/mf-portfolio")!.label).toBe("Mutual funds");
    const labels = words([MENU, HEADER_MENUS, HEADER_ITEMS, RAIL.map((s) => [s.title, s.short]), HUBS, MOST_USED, TOOLS, TOOL_GROUPS]);
    expect(labels.filter((w) => /^Funds\b/.test(w))).toEqual([]);
    const layout = readFileSync(new URL("./components/Layout.tsx", import.meta.url), "utf8");
    expect(layout).toContain('{ title: "Mutual funds and Workspace"');
    expect(layout).not.toMatch(/title: "Funds|label: "Compare funds"|label: "Fund score screener"/);
  });
  it("page names and the sections of the FAQs page and Connect AI", () => {
    expect([pageNameFor("/funds/compare"), pageNameFor("/funds/insights"), pageNameFor("/fund-score-screener"), pageNameFor("/funds/119551")])
      .toEqual(["Mutual fund compare", "Mutual fund industry trends", "Mutual Fund Score screener", "Mutual fund page"]);
    expect(resolveLink("/fund-score-screener")!.label).toBe("Mutual Fund Score screener");
    expect([...new Set(PAGE_FAQS.map((f) => f.section))]).not.toContain("Funds");
    expect(PAGE_FAQS.filter((f) => f.section === "Mutual funds & ETFs").map((f) => f.title)).toEqual(["Mutual funds", "ETFs", "Mutual fund industry trends"]);
    expect([...new Set(MCP_TOOLS.map((t) => t.group))]).not.toContain("Funds");
  });
  it("the pages that arrived after the task (#546 fund report, #550 SIP Pulse, #551 AI summary links) follow the same words", () => {
    const src = (p: string) => readFileSync(new URL(p, import.meta.url), "utf8");
    const swot = src("./swot/api.ts"), sip = src("./sippulse/engine.js"), report = src("./mf/report/FundReport.tsx");
    expect(swot).toContain('label: "Mutual fund page"');
    expect(swot).toContain('funds: { to: "/funds", label: "Mutual funds" }');
    expect(swot).not.toMatch(/label: "Funds"|label: "Fund page"/);
    expect(sip).toContain('["n", "Mutual funds", 1]');
    expect(sip).not.toMatch(/\["n", "Funds"|\["Funds", /);
    // Task #660 (Fund page): the Compare button became a link to /funds/compare?ids=<code>, so the words close a Link now.
    expect(report).toContain(">Compare mutual funds</Link>");
    expect(report).not.toMatch(/>Compare funds<|under Mutual Funds,/);
  });
});

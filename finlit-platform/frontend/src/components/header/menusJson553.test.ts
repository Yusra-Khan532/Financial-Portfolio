// Task #553 (checklist: "match every label, line, address and badge to header-menus.json"): the header's menus (lib/nav HEADER_MENUS) against the pack's
// 02-header/header-menus.json, copied here byte for byte as header-menus.pack.json. Where the json and the site differ the site's real route wins, and each
// such difference is listed below (and in the pull request), so a new one fails this test.
// The menus of 26 Dec 2026 keep the json's menus, pages, lines, addresses and badges; what they set out differently is LAYOUT below: narrower panels, no
// title over a menu that is one group, Markets in two short columns, the Sectors group without its green box, and help beside the add-on under More.
import { describe, expect, it } from "vitest";
import pack from "./header-menus.pack.json";
import { HEADER_MENUS, isNew } from "../../lib/nav";

type JItem = { label: string; sub: string; href: string | null; finlitModel?: boolean; needsGold?: boolean; isNew?: boolean; plan?: string };
type JGroup = { title: string; highlight: boolean; badge?: string; items: JItem[] };
type JMenu = { id: string; label: string; line: string; panelWidth: number; cols: JGroup[][] };
/** Task #544 (6 Dec 2026, after the json: "wherever IPOs is written make it only IPO"): the json's words with that rename applied; the json itself
 *  stays as the team drew it (like nav-pages-43.json's T544). */
const T544 = <T>(x: T): T => JSON.parse(JSON.stringify(x).replace(/\bIPOs\b/g, "IPO"));
const J = T544((pack as { menus: JMenu[] }).menus);
const site = (id: string) => HEADER_MENUS.find((m) => m.id === (id === "pricing" ? "plans" : id))!;

/** Where the site's address differs from the json's on purpose. */
const ROUTE: Record<string, string> = {
  "Insights & blog": "/blog",   // no address in the json ("no page yet: give it a URL or drop it"): /blog, always listed (founder, 6 Dec 2026)
};
/** Pages added to the site after the json was written, each by its own task: they are in the menus but not in the json (checked on their own below). */
/** Task #709 (Chinmay Jain, 13 Dec 2026): News sentiments moved from Research's Analyse a company to Results & news (after News & filings); task #752
 *  merged it into News & filings, so it is off the menus (its address leads to /news). The json's
 *  rows are compared without it on both sides, and its new place is checked on its own below. */
const MOVED_709 = "News sentiments";
/** Task #751 D1 (Chinmay Jain, the change spec: "Remove F&O Academy from the Learn menu"): the json's F&O Academy row is off the menus on purpose; the
 *  page stays at its address and in search (lib/learnMenu751.test.ts checks that). */
const REMOVED_751 = "F&O Academy";
/** 21 Dec 2026 (the owner: "the MCP thing can be only accessed through the admin only ... it should not be open"): the json's Connect AI assistants
 *  row is off the menus on purpose while /mcp is for administrators only (pages/ConnectAI.tsx). */
const REMOVED_MCP = "Connect AI assistants";
/** 27 Dec 2026 (the owner, task #660 H: "Leave it out of the #937 menus too"): the json's Services row is off the menus until the legal adviser has read it. */
const REMOVED_SERVICES = "Services";
const AFTER_JSON = new Set(["Compare funds", "Block and Bulk Deals", "SIP Pulse", "World markets", "Global Desk sources", "FinLit gauges", "Sector and industry docs", "Economy docs", "Sector and economy docs"]);   // task #550 (6 Dec 2026); task #588 (7 Dec 2026); task #568 (7 Dec 2026); task #581 (7 Dec 2026); task #640 (10 Dec 2026)

/** 26 Dec 2026: each menu's panel width and its groups per column, where they differ from the json. */
const LAYOUT: Record<string, { width: number; groups: string[][] }> = {
  mine: { width: 316, groups: [[""]] },
  research: { width: 1236, groups: [["Find stocks"], ["Analyse a company"], ["Sectors", "Compare & chart"], ["Calculators"]] },
  markets: { width: 600, groups: [["Markets"], ["Economy"]] },
  news: { width: 316, groups: [[""]] },
  funds: { width: 316, groups: [[""]] },
  pricing: { width: 822, groups: [] },
  more: { width: 912, groups: [["Learn"], ["Help and add-ons"], ["About FinLit"]] },
};
/** Rows the 26 Dec menus add to More: the forms and the switch that used to be reachable from other places only. */
const ADDED_1226 = new Set(["Raise a Query", "Use the side menu"]);

describe("task #553: the header menus are header-menus.json's", () => {
  it("the same seven menus, in the same order, with the same names, one-liners and the panel widths of LAYOUT", () => {
    expect(HEADER_MENUS.map((m) => m.label)).toEqual(J.map((m) => m.label));
    expect(HEADER_MENUS.map((m) => m.label)).toEqual(["My portfolio", "Research", "Markets", "Results & news", "MF & ETF", "Plans", "More"]);
    for (const m of J) {
      expect(site(m.id).line, m.id).toBe(m.line);
      expect(site(m.id).width, m.id).toBe(LAYOUT[m.id].width);
    }
  });
  for (const m of J.filter((x) => x.id !== "pricing")) {
    it(`${m.label}: LAYOUT's columns and titles; every row of the json with its line, address and badges, in the json's order`, () => {
      const s = site(m.id);
      expect(s.cols.map((c) => c.map((g) => g.title || "")), "group titles per column").toEqual(LAYOUT[m.id].groups);
      for (const g of s.cols.flat()) expect([!!g.highlight, g.badge], g.title).toEqual([false, undefined]);   // no box behind Sectors, no "Moved here" label (task #660, SW-9)
      const off = new Set([MOVED_709, REMOVED_751, REMOVED_MCP, REMOVED_SERVICES]);
      const want = m.cols.flat().flatMap((g) => g.items).filter((it) => !off.has(it.label));
      const rows = s.cols.flat().flatMap((g) => g.items).filter((it) => !AFTER_JSON.has(it.label) && !ADDED_1226.has(it.label));
      expect(rows.map((it) => it.label).sort()).toEqual(want.map((it) => it.label).sort());
      if (m.id !== "more") expect(rows.map((it) => it.label)).toEqual(want.map((it) => it.label));   // More: Share feedback moved from About FinLit to help
      for (const it of want) {
        const x = rows.find((r) => r.label === it.label)!;
        expect(x.sub, it.label).toBe(it.sub);
        expect(x.to, it.label).toBe(ROUTE[it.label] ?? it.href);
        expect(!!x.gold, `${it.label}: Gold`).toBe(!!it.needsGold);
        expect(!!x.model, `${it.label}: FinLit's own model`).toBe(!!it.finlitModel);
      }
    });
  }
  it("26 Dec 2026: More holds the help rows: Raise a Query opens its form, Use the side menu moves the menu", () => {
    const help = site("more").cols[1][0].items;
    expect(help.map((it) => [it.label, it.action ?? it.to])).toEqual([["Browser extension", "/browser-extension"], ["Raise a Query", "query"], ["Share feedback", "/feedback"], ["Use the side menu", "side"]]);
  });
  it("task #752: News sentiments (task #709 put it after News & filings) is part of News & filings now: in neither menu, its address leads to /news", () => {
    const news = site("news").cols.flat().flatMap((g) => g.items);
    expect(news.map((it) => it.label)).toEqual(["Results", "Concall monitor", "IPO", "News & filings", "News Journal"]);
    expect(HEADER_MENUS.flatMap((m) => m.cols.flat().flatMap((g) => g.items)).some((x) => x.label === MOVED_709 || x.to === "/timeline")).toBe(false);
  });
  it("task #550's SIP Pulse, added after the json, sits in MF & ETF after ETFs (so in the phone menu too), at /sip-pulse, New for 14 days from 6 Dec", () => {
    const mf = site("funds").cols.flat().flatMap((g) => g.items);
    expect(mf.map((it) => it.label)).toEqual(["Mutual funds", "Mutual fund screener", "Mutual Fund Score", "Compare funds", "ETFs", "SIP Pulse"]);   // task #751 B1: Compare funds
    const sip = mf.find((it) => it.label === "SIP Pulse")!;
    expect(sip.to).toBe("/sip-pulse");
    expect(isNew(sip, Date.parse("2026-12-06T12:00:00+05:30"))).toBe(true);
    expect(isNew(sip, Date.parse("2026-12-21T12:00:00+05:30"))).toBe(false);
  });
  it("task #568's Global Desk sources, added after the json, ends the Economy column (so in the phone menu too), after task #581's FinLit gauges, New for 14 days from 7 Dec", () => {
    const mk = site("markets").cols.flat().flatMap((g) => g.items);
    expect(mk.map((it) => it.label)).toEqual(["Markets today", "Market events & index", "FII & DII flows", "Block and Bulk Deals", "World markets", "India economy", "Economy docs", "FinLit gauges", "Global Desk sources"]);   // task #581 adds the gauges after it; task #588 puts World markets before the sources; task #640 puts Economy docs after India economy
    const gd = mk.find((it) => it.label === "Global Desk sources")!;
    expect([gd.to, gd.icon, !!gd.gold]).toEqual(["/world/sources", "globe", false]);
    expect(gd.sub).toBe("Where FinLit's world news and market data come from, and how often each is read");
    expect(isNew(gd, Date.parse("2026-12-07T12:00:00+05:30"))).toBe(true);
    expect(isNew(gd, Date.parse("2026-12-22T12:00:00+05:30"))).toBe(false);
    const fg = mk.find((it) => it.label === "FinLit gauges")!;   // task #581 (Global Desk Part 26): the one line next to Global Desk sources
    expect([fg.to, fg.icon, !!fg.gold]).toEqual(["/world/gauges", "gauge", false]);
    expect(isNew(fg, Date.parse("2026-12-07T12:00:00+05:30"))).toBe(true);
    const wm = mk.find((it) => it.label === "World markets")!;   // task #588 (Global Desk Part 7): the whole world markets screen
    expect([wm.to, wm.icon, !!wm.gold]).toEqual(["/world/markets", "globe", false]);
    expect(isNew(wm, Date.parse("2026-12-07T12:00:00+05:30"))).toBe(true);
    expect(isNew(wm, Date.parse("2026-12-22T12:00:00+05:30"))).toBe(false);
  });
  it("New follows the site's 14-day rule (lib/nav isNew), not the json's flags: on the pack's date the json's New rows are new", () => {
    const packDay = Date.parse("2026-12-06T12:00:00+05:30");
    const jsonNew = J.flatMap((m) => m.cols.flat().flatMap((g) => g.items)).filter((it) => it.isNew && it.label !== REMOVED_751 && it.label !== REMOVED_MCP && it.label !== MOVED_709).map((it) => it.label);   // task #752: News sentiments is in /news
    const siteNew = HEADER_MENUS.flatMap((m) => m.cols.flat().flatMap((g) => g.items)).filter((it) => isNew(it, packDay)).map((it) => it.label);
    for (const l of jsonNew) expect(siteNew, l).toContain(l);
  });
  it("task #640 (FinLit Learn, spec 8 Menus): Sectors gets Sector and industry docs, Markets gets Economy docs, Learn starts with Sector and economy docs; New for 14 days from 10 Dec", () => {
    const rows = HEADER_MENUS.flatMap((m) => m.cols.flat().flatMap((g) => g.items.map((it) => ({ ...it, group: g.title }))));
    const pick = (l: string) => rows.find((it) => it.label === l)!;
    expect([pick("Sector and industry docs").to, pick("Sector and industry docs").group]).toEqual(["/learn#industries", "Sectors"]);
    expect([pick("Economy docs").to, pick("Economy docs").group]).toEqual(["/learn#economy", "Economy"]);
    const learn = site("more").cols.flat().find((g) => g.title === "Learn")!;
    expect(learn.items[0].label).toBe("Sector and economy docs");
    expect(learn.items[0].to).toBe("/learn");
    for (const l of ["Sector and industry docs", "Economy docs", "Sector and economy docs"]) {
      expect(isNew(pick(l), Date.parse("2026-12-10T12:00:00+05:30")), l).toBe(true);
      expect(isNew(pick(l), Date.parse("2026-12-25T12:00:00+05:30")), l).toBe(false);
    }
  });
});

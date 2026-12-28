// Task #553 (checklist: "match every label, line, address and badge to header-menus.json"): the header's menus (lib/nav HEADER_MENUS) against the pack's
// 02-header/header-menus.json, copied here byte for byte as header-menus.pack.json. Where the json and the site differ the site's real route wins, and each
// such difference is listed below (and in the pull request), so a new one fails this test.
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
/** Task #660 (P14, 28 Dec 2026): the News Journal is in no menu until it has a post. */
const EMPTY_JOURNAL = "News Journal";
const AFTER_JSON = new Set(["Compare funds", "Block and Bulk Deals", "SIP Pulse", "World markets", "Global Desk sources", "FinLit gauges", "Sector and industry docs", "Economy docs", "Sector and economy docs"]);   // task #550 (6 Dec 2026); task #588 (7 Dec 2026); task #568 (7 Dec 2026); task #581 (7 Dec 2026); task #640 (10 Dec 2026)

describe("task #553: the header menus are header-menus.json's", () => {
  it("the same seven menus, in the same order, with the same names, one-liners and panel widths", () => {
    expect(HEADER_MENUS.map((m) => m.label)).toEqual(J.map((m) => m.label));
    expect(HEADER_MENUS.map((m) => m.label)).toEqual(["My portfolio", "Research", "Markets", "Results & news", "MF & ETF", "Plans", "More"]);
    for (const m of J) {
      expect(site(m.id).line, m.id).toBe(m.line);
      expect(site(m.id).width, m.id).toBe(m.panelWidth);
    }
  });
  for (const m of J.filter((x) => x.id !== "pricing")) {
    it(`${m.label}: every column, group title, row, line, address and badge`, () => {
      const s = site(m.id);
      const flat = (cols: { title?: string; items: unknown[] }[][]) => cols.map((c) => c.map((g) => g.title || ""));
      expect(flat(s.cols), "group titles per column").toEqual(flat(m.cols));
      m.cols.forEach((col, ci) => col.forEach((g0, gi) => {
        const g = { ...g0, items: g0.items.filter((it) => it.label !== MOVED_709 && it.label !== REMOVED_751 && it.label !== REMOVED_MCP && it.label !== EMPTY_JOURNAL) };
        const sg = { ...s.cols[ci][gi], items: s.cols[ci][gi].items.filter((it) => !AFTER_JSON.has(it.label) && it.label !== MOVED_709) };
        expect(!!sg.highlight, g.title).toBe(g.highlight);
        // task #660 (SW-9, the 13 Dec v2 pack: "remove the 'moved' label"): the json's "Moved here from Markets" badge on Sectors is dropped on purpose
        expect(sg.badge, g.title).toBe(g.badge === "Moved here from Markets" ? undefined : g.badge);
        expect(sg.items.map((it) => it.label), g.title).toEqual(g.items.map((it) => it.label));
        g.items.forEach((it, ii) => {
          const x = sg.items[ii];
          expect(x.sub, it.label).toBe(it.sub);
          expect(x.to, it.label).toBe(ROUTE[it.label] ?? it.href);
          expect(!!x.gold, `${it.label}: Gold`).toBe(!!it.needsGold);
          expect(!!x.model, `${it.label}: FinLit's own model`).toBe(!!it.finlitModel);
        });
      }));
    });
  }
  it("task #752: News sentiments (task #709 put it after News & filings) is part of News & filings now: in neither menu, its address leads to /news", () => {
    const news = site("news").cols.flat().flatMap((g) => g.items);
    expect(news.map((it) => it.label)).toEqual(["Results", "Concall monitor", "IPO", "News & filings"]);   // task #660 (P14): no News Journal row until it has a post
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
  it("task #568's Global Desk sources, added after the json, ends the Markets group (so in the phone menu too) with task #581's FinLit gauges after it, New for 14 days from 7 Dec", () => {
    const mk = site("markets").cols.flat().flatMap((g) => g.items);
    expect(mk.map((it) => it.label)).toEqual(["Markets today", "Market events & index", "FII & DII flows", "Block and Bulk Deals", "India economy", "Economy docs", "World markets", "Global Desk sources", "FinLit gauges"]);   // task #581 adds the gauges after it; task #588 puts World markets before the sources; task #640 puts Economy docs after India economy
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
    const jsonNew = J.flatMap((m) => m.cols.flat().flatMap((g) => g.items)).filter((it) => it.isNew && it.label !== REMOVED_751 && it.label !== REMOVED_MCP && it.label !== EMPTY_JOURNAL && it.label !== MOVED_709).map((it) => it.label);   // task #752: News sentiments is in /news
    const siteNew = HEADER_MENUS.flatMap((m) => m.cols.flat().flatMap((g) => g.items)).filter((it) => isNew(it, packDay)).map((it) => it.label);
    for (const l of jsonNew) expect(siteNew, l).toContain(l);
  });
  it("task #640 (FinLit Learn, spec 8 Menus): Sectors gets Sector and industry docs, Markets gets Economy docs, Learn starts with Sector and economy docs; New for 14 days from 10 Dec", () => {
    const rows = HEADER_MENUS.flatMap((m) => m.cols.flat().flatMap((g) => g.items.map((it) => ({ ...it, group: g.title }))));
    const pick = (l: string) => rows.find((it) => it.label === l)!;
    expect([pick("Sector and industry docs").to, pick("Sector and industry docs").group]).toEqual(["/learn#industries", "Sectors"]);
    expect([pick("Economy docs").to, pick("Economy docs").group]).toEqual(["/learn#economy", "Markets & economy"]);
    const learn = site("more").cols.flat().find((g) => g.title === "Learn")!;
    expect(learn.items[0].label).toBe("Sector and economy docs");
    expect(learn.items[0].to).toBe("/learn");
    for (const l of ["Sector and industry docs", "Economy docs", "Sector and economy docs"]) {
      expect(isNew(pick(l), Date.parse("2026-12-10T12:00:00+05:30")), l).toBe(true);
      expect(isNew(pick(l), Date.parse("2026-12-25T12:00:00+05:30")), l).toBe(false);
    }
  });
});

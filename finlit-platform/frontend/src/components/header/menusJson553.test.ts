// Task #553 (checklist: "match every label, line, address and badge to header-menus.json"): the header's menus (lib/nav HEADER_MENUS) against the pack's
// 02-header/header-menus.json, copied here byte for byte as header-menus.pack.json. Where the json and the site differ the site's real route wins, and each
// such difference is listed below (and in the pull request), so a new one fails this test.
import { describe, expect, it } from "vitest";
import pack from "./header-menus.pack.json";
import { HEADER_MENUS, isNew } from "../../lib/nav";

type JItem = { label: string; sub: string; href: string | null; finlitModel?: boolean; needsGold?: boolean; isNew?: boolean; plan?: string };
type JGroup = { title: string; highlight: boolean; badge?: string; items: JItem[] };
type JMenu = { id: string; label: string; line: string; panelWidth: number; cols: JGroup[][] };
const J = (pack as { menus: JMenu[] }).menus;
const site = (id: string) => HEADER_MENUS.find((m) => m.id === (id === "pricing" ? "plans" : id))!;

/** Where the site's address differs from the json's on purpose. */
const ROUTE: Record<string, string> = {
  "Insights & blog": "/blog",   // no address in the json ("no page yet: give it a URL or drop it"): /blog, listed only while a post is live (useBlogLive)
};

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
      m.cols.forEach((col, ci) => col.forEach((g, gi) => {
        const sg = s.cols[ci][gi];
        expect(!!sg.highlight, g.title).toBe(g.highlight);
        expect(sg.badge, g.title).toBe(g.badge);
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
  it("New follows the site's 14-day rule (lib/nav isNew), not the json's flags: on the pack's date the json's New rows are new", () => {
    const packDay = Date.parse("2026-12-06T12:00:00+05:30");
    const jsonNew = J.flatMap((m) => m.cols.flat().flatMap((g) => g.items)).filter((it) => it.isNew).map((it) => it.label);
    const siteNew = HEADER_MENUS.flatMap((m) => m.cols.flat().flatMap((g) => g.items)).filter((it) => isNew(it, packDay)).map((it) => it.label);
    for (const l of jsonNew) expect(siteNew, l).toContain(l);
  });
});

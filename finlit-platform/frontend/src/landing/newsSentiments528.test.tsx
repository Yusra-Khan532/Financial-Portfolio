// @vitest-environment jsdom
// Task #528 (team, 4 Dec 2026): "in this we need to add section of news sentiments in company 360". The landing page's "Six areas" explorer and the
// plans table list News sentiments (the page at /timeline, free since task #470) under Company 360; the tool counts follow (43 tools with task #527's two calculators, 7 in Company 360).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, render } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, onTestFinished, vi } from "vitest";
import { LandingMarkup } from "./r926/Landing926";
import { initGoLive } from "./golive";
import { AREAS, PLANS } from "./goliveData";
import { MENU } from "../lib/nav";

const src = (p: string) => readFileSync(join(__dirname, p), "utf8");
const company = AREAS.find((a) => a.id === "company")!;
const tool = company.tools.find((t) => t[1] === "News sentiments")!;
const row = PLANS.G.find((g) => g.id === "company")!.rows.find((r) => r.n === "News sentiments")!;

beforeAll(() => {
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })) as unknown as typeof window.matchMedia;
  (globalThis as unknown as { IntersectionObserver: unknown }).IntersectionObserver = class { observe() {} disconnect() {} unobserve() {} };
  HTMLMediaElement.prototype.play = function () { return Promise.resolve(); };
  HTMLMediaElement.prototype.pause = function () {};
  window.scrollTo = (() => {}) as typeof window.scrollTo;
});
afterEach(() => cleanup());

describe("task #528: News sentiments in Company 360", () => {
  it("Company 360 lists News sentiments: free, opening News & filings (task #752: News sentiments merged into /news), after Annual reports & presentations", () => {
    expect(company.tools.map((t) => t[1])).toEqual(["Company report", "FinLit Prism", "Annual reports & presentations", "News sentiments", "Compare companies", "Chart builder", "Correlation charts"]);
    expect([tool[2], tool[6], tool[7], tool[8]]).toEqual(["Free", "/news", null, false]);   // task #752: the page it is part of; /news has no added day
    expect(src("../App.tsx")).toContain('<Route path="timeline" element={<TimelineRedirect />} />');   // task #752: the old address leads to /news
    expect(src("../lib/nav.ts")).toMatch(/"\/news": \["news sentiments"/);   // its name still finds the page in the site search
  });

  it("its words describe what the page shows and never advise", () => {
    const words = [tool[3], ...tool[4], tool[5], ...tool[9]!.flat(), row.line, row.k].join(" ");
    expect(words).toMatch(/positive, neutral or negative/);
    expect(words).not.toMatch(/\b(buy|sell|hold|target|best|recommend)/i);
  });

  it("the plans table has its row, free in every plan and the combined plan; the counts follow", () => {
    expect(row.v).toEqual(["Y", "Y", "Y", "Y", "Y", "Y"]);
    expect([row.ao, row.subs]).toEqual(["", []]);
    const rows = PLANS.G.flatMap((g) => g.rows);
    expect(PLANS.n).toBe(rows.length);
    expect(PLANS.n).toBe(AREAS.flatMap((a) => a.tools).length);
    // task #550 SIP Pulse and task #553 News Journal are free in every plan too; every count is worked out from the rows, never typed
    expect(PLANS.cnt).toEqual(PLANS.P.map((_, k) => rows.filter((r) => r.v[k] !== "N" && r.v[k] !== "A").length));
    expect(PLANS.cnt[4]).toBe(PLANS.n);   // Platinum has every tool
    expect(rows.map((r) => r.n)).toEqual(expect.arrayContaining(["News sentiments", "SIP Pulse", "News Journal"]));
    expect(src("r926/page.html")).toContain("{{AREAS}} areas. {{TOOLS_ROUND}} tools. <em>");   // task #550: counted, never typed
  });

  it("on the page: Company 360 says 7 tools, News sentiments has no New tag now, and its card opens /news (task #752)", () => {
    vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-11-30T12:00:00+05:30"));   // task #542: within its 14 days
    onTestFinished(() => { vi.useRealTimers(); });
    const navigate = vi.fn();
    const { container } = render(<LandingMarkup tour={{ src: "/landing/finlit-tour-dark-720p.mp4", poster: "/landing/golive/tour-dark-poster.jpg" }} />);
    let stop = () => {};
    act(() => { stop = initGoLive({ redesign: true, navigate, searchIndex: async () => ({ rows: [], sectors: [], sec: [], mc: [] }), quote: async () => null }); });
    try {
      act(() => { (container.querySelector('.lp-ex-a [data-area="1"]') as HTMLElement).click(); });
      expect(container.querySelector('.lp-ex-a [data-area="1"] i')!.textContent).toBe("7");
      expect(container.querySelector(".lp-ex-k")!.textContent).toContain("Company 360 · 7 tools");
      const btn = [...container.querySelectorAll(".lp-ex-t [data-tool]")].find((b) => b.textContent!.startsWith("News sentiments")) as HTMLElement;
      expect(btn.querySelector(".lp-new")).toBeNull();
      act(() => { btn.click(); });
      const go = [...container.querySelectorAll("a.lp-ex-go")].find((a) => a.textContent === "Open News sentiments →") as HTMLAnchorElement;
      expect(go.getAttribute("href")).toBe("/news");
      act(() => { go.click(); });
      expect(navigate).toHaveBeenCalledWith("/news");
    } finally { stop(); }
  });
});

// Task #542 (live check, line 32): the home page's New tags follow the site's one rule, 14 days from the day a page was added (lib/nav newSince),
// with the days lib/nav gives, so they drop by themselves instead of staying until someone flips a flag.
describe("task #542: the home page's New tags follow the 14-day rule", () => {
  const navAdded = new Map(MENU.flatMap((g) => g.items).filter((it) => it.added).map((it) => [it.to, it.added!]));
  const tools = AREAS.flatMap((a) => a.tools);

  it("every tool's added day is lib/nav's day for its page, and a tool without one has no day", () => {
    for (const t of tools) expect(t[7], t[1]).toBe(navAdded.get(t[6]) ?? null);
    expect(tool[7]).toBeNull();   // task #752: News sentiments opens /news, which has no added day
    for (const n of ["Sharpe ratio calculator", "Sortino ratio calculator"]) expect(tools.find((t) => t[1] === n)![7], n).toBe("2026-11-29");
  });

  it("each plan row carries the added day of the tool of the same name, never a fixed new flag", () => {
    const day = new Map(tools.map((t) => [t[1], t[7]]));
    for (const g of PLANS.G) for (const r of g.rows) {
      expect(r, r.n).not.toHaveProperty("new");
      if (day.has(r.n)) expect(r.added ?? null, r.n).toBe(day.get(r.n));
    }
    expect(row.added ?? null).toBeNull();
    expect(src("./golive.js")).not.toMatch(/r\.new\b|x\[7\]\?/);
    expect(src("./golive.js")).toMatch(/newSince\(x\[7\]\)/);
  });

  it("the tag shows on the day added and the 14 days after it, then drops by itself", () => {
    const tagged = (when: string) => {
      vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date(when));
      const { container, unmount } = render(<LandingMarkup tour={{ src: "/landing/finlit-tour-dark-720p.mp4", poster: "/landing/golive/tour-dark-poster.jpg" }} />);
      let stop = () => {};
      try {
        act(() => { stop = initGoLive({ redesign: true, navigate: vi.fn(), searchIndex: async () => ({ rows: [], sectors: [], sec: [], mc: [] }), quote: async () => null }); });
        act(() => { (container.querySelector('.lp-ex-a [data-area="2"]') as HTMLElement).click(); /* Quant Lab */ });
        const btn = [...container.querySelectorAll(".lp-ex-t [data-tool]")].find((b) => b.textContent!.startsWith("Sharpe ratio calculator"))!;   /* task #752: News sentiments has no day now */
        return !!btn.querySelector(".lp-new");
      } finally { stop(); unmount(); vi.useRealTimers(); }
    };
    expect(tagged("2026-11-29T09:00:00+05:30")).toBe(true);
    expect(tagged("2026-12-13T23:00:00+05:30")).toBe(true);    // the 14th day after
    expect(tagged("2026-12-14T09:00:00+05:30")).toBe(false);   // day 15: gone
    expect(tagged("2026-11-28T09:00:00+05:30")).toBe(false);   // before it was added
  });
});

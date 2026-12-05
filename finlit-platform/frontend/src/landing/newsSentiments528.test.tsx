// @vitest-environment jsdom
// Task #528 (team, 4 Dec 2026): "in this we need to add section of news sentiments in company 360". The landing page's "Six areas" explorer and the
// plans table list News sentiments (the page at /timeline, free since task #470) under Company 360; the tool counts follow (43 tools with task #527's two calculators, 7 in Company 360).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, render } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { GoLiveMarkup } from "./GoLiveMarkup";
import { initGoLive } from "./golive";
import { AREAS, PLANS } from "./goliveData";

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
  it("Company 360 lists News sentiments: free, marked new, opening the page at /timeline, after Annual reports & presentations", () => {
    expect(company.tools.map((t) => t[1])).toEqual(["Company report", "FinLit Prism", "Annual reports & presentations", "News sentiments", "Compare companies", "Chart builder", "Correlation charts"]);
    expect([tool[2], tool[6], tool[7], tool[8]]).toEqual(["Free", "/timeline", true, false]);
    expect(src("../App.tsx")).toContain('<Route path="timeline" element={<CompanyTimelinePage />} />');
    expect(src("../lib/nav.ts")).toMatch(/i\("\/timeline", "News sentiments"/);   // the same name the menu and the page use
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
    expect(PLANS.n).toBe(43);
    expect(PLANS.cnt).toEqual([17, 21, 24, 39, 43]);   // Gold 39 since 5 Dec 2026: Sector Pulse and Sector Rotation moved from Platinum to Gold (owner)
    expect(src("GoLiveMarkup.tsx")).toContain("Six areas. 43 tools. <em>");
  });

  it("on the page: Company 360 says 7 tools, News sentiments carries its New tag, and its card opens /timeline", () => {
    const navigate = vi.fn();
    const { container } = render(<GoLiveMarkup tour={{ src: "/landing/finlit-tour-dark-720p.mp4", poster: "/landing/golive/tour-dark-poster.jpg" }} />);
    let stop = () => {};
    act(() => { stop = initGoLive({ navigate, searchIndex: async () => ({ rows: [], sectors: [], sec: [], mc: [] }), quote: async () => null }); });
    try {
      act(() => { (container.querySelector('.lp-ex-a [data-area="1"]') as HTMLElement).click(); });
      expect(container.querySelector('.lp-ex-a [data-area="1"] i')!.textContent).toBe("7");
      expect(container.querySelector(".lp-ex-k")!.textContent).toContain("Company 360 · 7 tools");
      const btn = [...container.querySelectorAll(".lp-ex-t [data-tool]")].find((b) => b.textContent!.startsWith("News sentiments")) as HTMLElement;
      expect(btn.querySelector(".lp-new")!.textContent).toBe("New");
      act(() => { btn.click(); });
      const go = [...container.querySelectorAll("a.lp-ex-go")].find((a) => a.textContent === "Open News sentiments →") as HTMLAnchorElement;
      expect(go.getAttribute("href")).toBe("/timeline");
      act(() => { go.click(); });
      expect(navigate).toHaveBeenCalledWith("/timeline");
    } finally { stop(); }
  });
});

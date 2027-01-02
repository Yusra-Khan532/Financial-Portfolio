// @vitest-environment jsdom
// Task #527 (team, 4 Dec 2026): "here we need to add about SHARPE calcualtor, Sortino Calculator", marked on the landing page's "Six areas" explorer,
// Quant Lab area. Both calculators are listed there with a panel like the other tools, open from it, count in every tool total, and sit in the plan
// comparison (landing page and /plans read the same data) as free for every plan.
import { act, cleanup, fireEvent, render } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { LandingMarkup } from "./r926/Landing926";
import { initGoLive } from "./golive";
import { AREAS, PLANS, roundedCount } from "./goliveData";

beforeAll(() => {
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })) as unknown as typeof window.matchMedia;
  (globalThis as unknown as { IntersectionObserver: unknown }).IntersectionObserver = class { observe() {} disconnect() {} unobserve() {} };
  HTMLMediaElement.prototype.play = function () { return Promise.resolve(); };
  HTMLMediaElement.prototype.pause = function () {};
  window.scrollTo = (() => {}) as typeof window.scrollTo;
});
afterEach(() => cleanup());

const RATIOS = [["Sharpe ratio calculator", "/sharpe-ratio-calculator"], ["Sortino ratio calculator", "/sortino-ratio-calculator"]] as const;

describe("task #527: the Sharpe and Sortino ratio calculators in Quant Lab", () => {
  it("Quant Lab lists both, free, after the SIP calculator and before Stress Lab, each with three points and four tiles", () => {
    const q = AREAS.find((a) => a.id === "quant")!;
    expect(q.tools.map((t) => t[1])).toEqual(["DCF valuation calculator", "Reverse valuation", "Profit and revenue forecasting", "P/E, EPS & PEG calculator", "SIP calculator", "Sharpe ratio calculator", "Sortino ratio calculator", "Stress Lab"]);
    for (const [name, path] of RATIOS) {
      const t = q.tools.find((x) => x[1] === name)!;
      expect([t[2], t[5], t[6]], name).toEqual(["Free", "Free for everyone", path]);
      expect(t[4], name).toHaveLength(3);
      expect(t[9], name).toHaveLength(4);
      expect(`${t[3]} ${t[4].join(" ")}`, name).not.toMatch(/\b(buy|sell|hold|target price|best)\b/i);   // describe, never advise
    }
  });
  it("every tool total counts them (the total is worked out from the lists: SIP Pulse, task #550, and News Journal, task #553, came after), Quant Lab 8, and each plan's count matches its rows", () => {
    expect(AREAS.reduce((s, a) => s + a.tools.length, 0)).toBe(PLANS.G.flatMap((g) => g.rows).length);   // 45 with SIP Pulse and News Journal
    expect(PLANS.n).toBe(AREAS.reduce((s, a) => s + a.tools.length, 0));
    const rows = PLANS.G.flatMap((g) => g.rows);
    for (const [name] of RATIOS) expect(rows.find((r) => r.n === name)?.v, name).toEqual(["Y", "Y", "Y", "Y", "Y", "Y"]);
    for (let k = 0; k < 5; k++) expect(rows.filter((r) => r.v[k] !== "N" && r.v[k] !== "A").length).toBe(PLANS.cnt[k]);
    expect(PLANS.G.find((g) => g.id === "quant")!.rows).toHaveLength(8);
  });
  it("on the page: Quant Lab shows 8, the heading says the counted total, and each calculator's panel opens its own page", () => {
    const { container } = render(<LandingMarkup tour={{ src: "/landing/finlit-tour-dark-720p.mp4", poster: "/landing/golive/tour-dark-poster.jpg" }} />);
    let stop = () => {};
    act(() => { stop = initGoLive({ redesign: true, navigate: vi.fn(), searchIndex: async () => ({ rows: [], sectors: [], sec: [], mc: [] }), quote: vi.fn() }); });
    expect(container.querySelector("#xt-title")!.textContent).toBe(`Six areas. ${roundedCount(PLANS.n)} tools. One scoring model underneath.`);
    const quant = [...container.querySelectorAll<HTMLButtonElement>(".lp-ex-a button")].find((b) => /Quant Lab/.test(b.textContent!))!;
    expect(quant.textContent).toBe("Quant Lab8");
    act(() => { fireEvent.click(quant); });
    expect(container.querySelector(".lp-ex-k")!.textContent).toMatch(/^Quant Lab · 8 tools/);
    for (const [name, path] of RATIOS) {
      const btn = [...container.querySelectorAll<HTMLButtonElement>(".lp-ex-t > button[data-tool]")].find((b) => b.textContent!.trim().startsWith(name))!;
      expect(btn, name).toBeTruthy();
      act(() => { fireEvent.click(btn); });
      const d = container.querySelector(".lp-ex-d")!;
      expect(d.querySelector("h3")!.textContent).toBe(name);
      expect(d.querySelectorAll(".lp-tl")).toHaveLength(4);
      const go = d.querySelector<HTMLAnchorElement>("a.lp-ex-go")!;
      expect([go.getAttribute("href"), go.textContent]).toEqual([path, `Open ${name} →`]);
    }
    stop();
  });
});

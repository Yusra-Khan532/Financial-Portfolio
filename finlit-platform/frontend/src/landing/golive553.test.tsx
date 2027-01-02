// @vitest-environment jsdom
// Task #553, part "landing" (the team's pack of 6 Dec 2026: 03-landing/LANDING-SPEC.md, landing-overrides.css, landing-data.json; 06-tool-videos).
// Checklist points held here: 38 (overrides loaded after the landing CSS), 39-40 (hero and Scroll to explore), 42 (explorer timings), 43-45 (News
// Journal as tool 44, the counts, its plans row), 46 and 66-69 (a video for every tool and the player), 47-50 (persona cards), 51-55 (SHOW_PRICES,
// on the landing page and /plans and everywhere else a paid price showed), 56-59 (plans table layout), 60 (members), 61 (no "Pricing" in the
// landing's own copy), 63 (Copy the link). The look at 1440, 1280, 1100 and 390 px, light and dark, is checked in the browser (PR).
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";

// the site's one price switch, turned per test (lib/config's own value is checked from the file itself)
const flag = vi.hoisted(() => ({ on: false }));
vi.mock("../lib/config", () => ({ get SHOW_PRICES() { return flag.on; } }));

import { GoLiveCompare } from "./GoLiveMarkup";
import { LandingMarkup } from "./r926/Landing926";
import { startParts } from "./__fixtures__/parts926";
import { initGoLive } from "./golive";
import { AREAS, CLIPS, PLANS, TOOL_COUNT, inPlan, roundedCount } from "./goliveData";
import { offerPriceText, planOffers, rupees } from "../lib/planOffer";
import { plansDescription } from "../pages/Plans";
import { priceText } from "./__fixtures__/priceText553";
import { MENU } from "../lib/nav";
import { ICONS } from "../lib/icons";

const FE = join(__dirname, "../..");
const read = (p: string) => readFileSync(join(FE, p), "utf8");
/** a source file without its comments (they may name what was removed) */
const code = (p: string) => read(p).replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");
const TOUR = { src: "/landing/finlit-tour-dark-720p.mp4", poster: "/landing/golive/tour-dark-poster.jpg" };
const noop = { navigate: () => {}, searchIndex: async () => ({ rows: [] }), quote: async () => null };
const setWidth = (w: number) => Object.defineProperty(window, "innerWidth", { configurable: true, writable: true, value: w });
const mm = (q: string) => {
  const m = /min-width:\s*(\d+)px/.exec(q), x = /max-width:\s*(\d+)px/.exec(q);
  return (!m || window.innerWidth >= +m[1]) && (!x || window.innerWidth <= +x[1]);
};
const scrolled: [string, unknown][] = [];
beforeAll(() => {
  window.matchMedia = ((q: string) => ({ matches: mm(q), media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })) as unknown as typeof window.matchMedia;
  (globalThis as unknown as { IntersectionObserver: unknown }).IntersectionObserver = class { observe() {} disconnect() {} unobserve() {} };
  HTMLMediaElement.prototype.play = function () { return Promise.resolve(); };
  HTMLMediaElement.prototype.pause = function () {};
  HTMLMediaElement.prototype.load = function () {};
  window.scrollTo = (() => {}) as typeof window.scrollTo;
  Element.prototype.scrollIntoView = function (this: Element, o?: unknown) { scrolled.push([this.id || this.className, o]); };
});
// every page drawn is taken down after its test, even one that failed half way (its listeners would answer the next test's clicks)
const stops: (() => void)[] = [];
afterEach(() => { stops.splice(0).forEach((f) => f()); cleanup(); setWidth(1024); flag.on = false; scrolled.length = 0; vi.useRealTimers(); });
const once = (f: () => void) => { let done = false; const g = () => { if (!done) { done = true; f(); } }; stops.push(g); return g; };

function landing(width = 1440, opts: Record<string, unknown> = {}) {
  setWidth(width);
  const { container } = render(<main><LandingMarkup tour={TOUR} member={!!opts.signedIn ? "" : null} /></main>);
  let stop = () => {};
  act(() => { stop = initGoLive({ redesign: true, ...noop, ...opts }); });
  return { container, stop: once(() => stop()) };
}
function plansPage(width = 1440) {
  setWidth(width);
  const { container } = render(<main><GoLiveCompare /></main>);
  let stop = () => {};
  act(() => { stop = initGoLive({ ...noop, combinedCard: true }); });
  return { container, stop: once(() => stop()) };
}
/** a pointer event as a browser sends it (jsdom has no PointerEvent) */
function pointer(el: Element, type: string, pointerType: string, relatedTarget: Element | null = null) {
  const e = new MouseEvent(type, { bubbles: true, cancelable: true, relatedTarget });
  Object.defineProperty(e, "pointerType", { value: pointerType });
  act(() => { el.dispatchEvent(e); });
}
/** every rupee figure in the page's text, read node by node (a cell's ₹0 runs into the next cell's count in textContent) */
function paidRupees(root: Element) {
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), out: string[] = [];
  for (let n = w.nextNode(); n; n = w.nextNode()) out.push(...(n.textContent!.match(/₹\s?[\d,]+/g) ?? []));
  return out.filter((x) => x !== "₹0");
}

describe("task #553 points 51-55, 75: one price switch, SHOW_PRICES", () => {
  it("lib/config holds it, false, with the shared contract's exact text; golive.js reads only it (task #436's switch and pricesLive are gone)", () => {
    expect(read("src/lib/config.ts")).toBe(
      "// Task #553: one switch for every paid price on the site: the plans table, the phone plan card, the persona cards, the header Plans menu and the plan notes.\n"
      + "// false until paid plans launch: each paid price reads \"Launching soon\" and Free shows ₹0. Launch day: set it to true and today's prices and notes come back unchanged.\n"
      + "export const SHOW_PRICES: boolean = false;\n");
    const js = code("src/landing/golive.js");
    expect(js).toContain('import { SHOW_PRICES } from "../lib/config";');
    expect(js).toContain("var LIVE=SHOW_PRICES;");
    expect(js).not.toMatch(/FL_PRICES_LIVE|pricesLive/);
    for (const p of ["src/pages/Home.tsx", "src/pages/Plans.tsx", "src/landing/golive.d.ts"]) expect(read(p), p).not.toMatch(/pricesLive: true/);
  });

  it("off, the landing table: each paid price cell is the pack's pill, exactly; Free keeps ₹0; the lead line", () => {
    const { container, stop } = landing();
    const ps = [...container.querySelectorAll(".lq-head .lq-p")];
    expect(ps.map((p) => p.querySelector("b")!.textContent)).toEqual(["Free", "Gold", "Platinum", "Mutual Fund + ETF", "Equity Portfolio", "Combined"]);
    expect(ps[0].querySelector(".lq-pr")!.textContent).toBe("₹0");
    for (const p of ps.slice(1)) expect(p.querySelector(".lq-pr")!.outerHTML).toBe('<div class="lq-pr lq-pr-soon"><em>Launching soon</em></div>');
    expect(container.querySelector(".lq-ls")!.textContent).toBe("Prices are announced when paid plans launch.");
    expect(container.querySelector(".lq-soon")).toBeNull();   // task #436's "Coming soon" block is gone
    stop();
  });

  it("off, the three plan notes use the pack's no-price wording, word for word", () => {
    const { container, stop } = landing();
    expect(container.querySelector(".lq-foot")!.textContent).toBe("A one-area plan is added to your Free account, so its column shows everything you get, Free included. The combined plan has both one-area plans for less than the two bought apart, plus All my investments, the full dashboard, watchlists, the forum and FinLit AI. Gold includes everything in it, and more.");
    expect(container.querySelector(".lq-room")!.textContent).toBe("Do-it-yourself add-ons. A tool marked Add-on is not in that plan, but you can buy just that tool and add it to your plan. Any plan can also add more room: 25 more watchlist stocks, 25 more holdings, 25 more alerts a week, or 10 more baskets. If your add-ons would cost more than the next plan, we offer you the plan instead.");
    expect(container.querySelector(".lq-n2")!.textContent).toBe("Paid plans are launching soon, and their prices will be shown here when they do. Plans will be yearly. Until then, start on Free; the team confirms by email when a plan opens. Features and limits can change. FinLit gives readings, not tips: it never tells you to buy or sell. FinLit Ventures is a technology company and is not registered with SEBI or AMFI as an adviser or research analyst.");
    stop();
  });

  it("off, the phone plan card shows the same pill (right-aligned by the CSS) for every paid plan, ₹0 for Free", () => {
    const { container, stop } = landing(390);
    const tabs = () => [...container.querySelectorAll<HTMLElement>(".lp-pp-b")];
    expect(tabs().map((t) => t.textContent)).toEqual(["Free", "Gold", "Platinum", "MF + ETF", "Equity", "Combined"]);
    for (let i = 0; i < 6; i++) {
      act(() => { tabs()[i].click(); });
      const pr = container.querySelector(".lq-pv .lq-pr")!;
      if (i === 0) expect(pr.textContent).toBe("₹0");
      else expect(pr.outerHTML).toBe('<div class="lq-pr lq-pr-soon lq-pr-ph"><em>Launching soon</em></div>');
    }
    expect(read("src/landing/landing-overrides.css")).toContain(".lq-pv .lq-pr-soon{margin:0 0 0 auto;justify-content:flex-end;flex:0 0 auto}");
    stop();
  });

  it("off, no paid price anywhere on the landing page or /plans (every group, every add-on and the notes open); Free's ₹0 stays", () => {
    for (const [name, page] of [["landing", () => landing()], ["landing phone", () => landing(390)], ["/plans", () => plansPage()]] as const) {
      const { container, stop } = page();
      act(() => { (container.querySelector("[data-cq=groups]") as HTMLElement).click(); });
      const n = container.querySelector(".lq-notes") as HTMLDetailsElement; n.open = true;
      const plans = name === "/plans" ? container : container.querySelector("#compare")!;
      expect(paidRupees(plans), name).toEqual([]);
      // task #926: the landing page's pictures show rupee figures of labelled examples; none of them is a plan's price
      const priced = new Set(planOffers().filter((o) => o.yearly).flatMap((o) => [rupees(o.yearly), rupees(o.monthly)]));
      expect(paidRupees(container).filter((x) => priced.has(x)), name).toEqual([]);
      expect(container.textContent, name).toContain("₹0");
      expect(plans.textContent, name).not.toMatch(/\/month|billed yearly|\+ GST/);
      stop(); cleanup();
    }
  });

  it("off, the persona cards show no price and no empty element", () => {
    const { container, stop } = landing();
    for (const b of container.querySelectorAll("[data-goplan]")) {
      expect(b.querySelector(".lp-go-p em"), b.textContent!).toBeNull();
      for (const el of b.querySelectorAll(".lp-go-s *:not(i)")) expect(el.textContent!.trim(), el.outerHTML).not.toBe("");
    }
    stop();
  });

  it("off, /plans: no price in its combined card, its description, its title or its fine print; the account page's plan list reads Launching soon", () => {
    const { container, stop } = plansPage();
    expect(container.querySelector(".lq-bun-p .lq-pr")!.outerHTML).toBe('<div class="lq-pr lq-pr-soon lq-bun-pr"><em>Launching soon</em></div>');
    expect(container.querySelector(".lq-bun-save")!.textContent).toBe("Both plans in one");
    expect(container.querySelector(".lq-bun-up")!.textContent).toBe(`Need Discover, the chart builder, DCF or Results? Gold has ${PLANS.cnt[3]} of ${PLANS.n} tools.`);
    stop();
    expect(plansDescription()).not.toContain("₹");
    expect(plansDescription()).toBe("FinLit plans: Free to start. Mutual Fund + ETF, Equity Portfolio, Equity Portfolio + Mutual Fund + ETF, Gold, Platinum are launching soon; their prices are announced when paid plans launch. Information only, not investment advice.");
    const pl = read("src/pages/Plans.tsx");
    expect(pl).toContain('useDocTitle(SHOW_PRICES ? "Plans and prices" : "Plans", plansDescription());');
    expect(pl).toContain('"Plans will be yearly; their prices are announced when paid plans launch."');
    for (const o of planOffers()) expect(offerPriceText(o), o.name).toBe(o.yearly ? "Launching soon" : "Free, no card needed");
    expect(read("src/pages/Account.tsx")).toContain("{offerPriceText(o)}");
  });

  it("on, today's prices and notes come back unchanged: the landing table, add-ons, notes, persona cards, phone card and /plans match the page before task #553", () => {
    flag.on = true;
    const before = JSON.parse(read("src/landing/__fixtures__/prices553-before.json")) as Record<string, string>;
    const now = priceText(initGoLive as never, LandingMarkup, GoLiveCompare);
    expect(Object.keys(before).length).toBeGreaterThan(30);
    delete before["landing persona 2 price"];   // task #926: three persona cards; Equity Portfolio's price stays in the table
    expect(now).toEqual(before);
    // and the pages' own lines
    expect(plansDescription()).toBe(`FinLit plans: Free to start. ${planOffers().filter((o) => o.yearly).map((o) => `${o.name} ${rupees(o.yearly)} a year`).join(", ")}. Prices before GST. Payments are not live yet. Information only, not investment advice.`);
    expect(plansDescription()).toContain("Gold ₹5,500 a year");
    for (const o of planOffers()) if (o.yearly) expect(offerPriceText(o)).toBe(`${rupees(o.yearly)} a year · ${rupees(o.monthly)} a month`);
  });

  it("on, the lead line and the persona prices read as before", () => {
    flag.on = true;
    const { container, stop } = landing();
    expect(container.querySelector(".lq-ls")!.textContent).toBe("Yearly plans, shown per month. Prices before GST.");
    expect([...container.querySelectorAll("[data-goplan] .lp-go-p em")].map((e) => e.textContent)).toEqual(["₹458/month", "₹833/month", "₹142/month"]);
    stop();
  });
});

// Tool counts are never pinned here: main added SIP Pulse (task #550) beside News Journal, and the totals are whatever the lists give (45 when this merged).
const ALL = AREAS.flatMap((a) => a.tools.map((t) => t[1]));
const ROWS = PLANS.G.flatMap((g) => g.rows);
const CMB_N = ROWS.filter((r) => inPlan(r.v[5])).length;
describe("task #553 points 43-45: News Journal is a tool (44 in the pack; 45 with task #550's SIP Pulse)", () => {
  const market = AREAS.find((a) => a.name === "Follow the market")!;
  const nj = market.tools.find((t) => t[1] === "News Journal")!;
  it("under Follow the market, Free, /news/journal, added 5 Dec 2026 (its New tag, lib/nav's day), with the pack's description and four features", () => {
    expect(nj).toBeTruthy();
    expect([nj[2], nj[6], nj[7]]).toEqual(["Free", "/news/journal", "2026-12-05"]);
    expect(MENU.flatMap((g) => g.items).find((i) => i.to === "/news/journal")?.added).toBe("2026-12-05");
    expect(nj[3]).toBe("World and market news written by the FinLit team: what happened, where, and what it means for Indian markets, with every source and its date.");
    expect(nj[9]!.map((f) => [f[0], f[1]])).toEqual([["Written by FinLit", "Our own team · Not a feed"], ["Every source", "Named · With its date"], ["What it means", "For Indian markets"], ["Beside the filings", "Live from the exchanges"]]);
    expect(TOOL_COUNT).toBe(ALL.length);
    expect(ALL).toEqual(expect.arrayContaining(["News Journal", "SIP Pulse"]));
    expect(AREAS.flatMap((a) => a.tools.map((t) => t[1]))).not.toEqual(expect.arrayContaining([expect.stringMatching(/F&O|Academy/)]));   // F&O Academy stays off
  });
  it("every plan's count is one more for News Journal and comes from the rows (pack: Free 18 of 44 ... Combined 31; with SIP Pulse 19, 41, 45, 23, 26, 32 of 45)", () => {
    expect(PLANS.n).toBe(ALL.length);
    const without = PLANS.P.map((_, k) => ROWS.filter((r) => r.n !== "News Journal" && inPlan(r.v[k])).length);
    expect(PLANS.cnt).toEqual(without.map((x) => x + 1));   // News Journal counts in every plan
    expect(PLANS.cnt[4]).toBe(PLANS.n);   // Platinum has every tool
    expect(read("src/landing/goliveData.js")).not.toMatch(/"cnt": \[\d|"n": [1-9]/);   // no typed-in counts any more
    const { container, stop } = landing();
    const n = PLANS.n, c = PLANS.cnt;
    expect([...container.querySelectorAll(".lq-head .lq-p small")].map((s) => s.textContent)).toEqual([c[0], c[3], c[4], c[1], c[2], CMB_N].map((x) => `${x} of ${n} tools`));
    expect(container.querySelector("#xt-title")!.textContent).toBe(`Six areas. ${roundedCount(n)} tools. One scoring model underneath.`);   // task #596: 40+
    expect(container.querySelector(".lq-band-l")!.textContent).toBe(`Compare plans${n} tools in 6 areas`);
    act(() => { (container.querySelector('.lp-ex-a [data-area="4"]') as HTMLElement).click(); });
    expect(container.querySelector(".lp-ex-k")!.textContent).toMatch(/^Follow the market · 10 tools/);
    stop();
  });
  it("task #660 (37-i): every tool row says what it does, at 1440 and on a phone; the phone row's detail keeps the parts line", () => {
    const g = PLANS.G.find((x) => x.rows.some((r) => r.n === "Stress Lab"))!;
    const r = g.rows.find((x) => x.n === "Stress Lab")!;
    expect(PLANS.G.every((x) => x.rows.every((y) => !!y.line))).toBe(true);
    for (const w of [1440, 375]) {
      const { container, stop } = landing(w);
      act(() => { (container.querySelector(`[data-cqg="${g.id}"]`) as HTMLElement).click(); });
      const find = () => [...container.querySelectorAll(".lq-n")].find((x) => x.querySelector("b")!.textContent!.startsWith("Stress Lab"))!;
      expect(find().querySelector("small")!.textContent).toBe(r.line);
      if (w === 375) {
        act(() => { (find().closest("button") as HTMLElement).click(); });   // the list is drawn again on each press
        expect(find().closest("li")!.querySelector(".lq-pd p")!.textContent).toBe(r.k);
      }
      stop(); cleanup();
    }
  });
  it("the plans table's row under Market: News Journal · Written by the FinLit team · Every source dated, ticked in all six plans", () => {
    const g = PLANS.G.find((x) => x.id === "market")!;
    const r = g.rows.find((x) => x.n === "News Journal")!;
    expect([r.k, r.v]).toEqual(["Written by the FinLit team · Every source dated", ["Y", "Y", "Y", "Y", "Y", "Y"]]);
    const { container, stop } = landing();
    act(() => { (container.querySelector('[data-cqg="market"]') as HTMLElement).click(); });
    const row = [...container.querySelectorAll(".lq-row")].find((x) => x.querySelector(".lq-n b")!.textContent!.startsWith("News Journal"))!;
    // task #660 (37-i): the row says what the tool does (`line`); the parts line (`k`) is its title
    expect(row.querySelector(".lq-n small")!.textContent).toBe(r.line);
    expect(row.querySelector(".lq-n small")!.getAttribute("title")).toBe("Written by the FinLit team · Every source dated");
    expect(row.querySelectorAll(".lq-y")).toHaveLength(6);
    stop();
  });
  it("task #596: the platform heading says 40+ tools (the count rounded down to the ten); the plans table keeps the exact counts", () => {
    expect([roundedCount(9), roundedCount(10), roundedCount(45), roundedCount(49), roundedCount(50), roundedCount(61)]).toEqual(["9", "10+", "40+", "40+", "50+", "60+"]);
    expect(TOOL_COUNT).toBeGreaterThanOrEqual(40);
    const { container, stop } = landing();
    expect(container.querySelector("#xt-title")!.textContent).toBe(`Six areas. ${roundedCount(TOOL_COUNT)} tools. One scoring model underneath.`);
    if (TOOL_COUNT < 50) expect(container.querySelector("#xt-title")!.textContent).toBe("Six areas. 40+ tools. One scoring model underneath.");
    expect(container.querySelector(".lq-band-l")!.textContent).toBe(`Compare plans${PLANS.n} tools in 6 areas`);
    stop();
  });
  it("'43' no longer appears in the site's copy (the heading is counted from the data)", () => {
    expect(read("src/landing/r926/page.html")).toContain("{{AREAS}} areas. {{TOOLS_ROUND}} tools.");
    for (const p of ["src/landing/r926/page.html", "src/pages/Home.tsx", "public/llms.txt"]) expect(read(p), p).not.toMatch(/\b43 tools\b/);
  });
});

describe("task #553 points 46, 66-69, 78: a video for every tool, and the player", () => {
  const slug = (n: string) => n.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const REC = JSON.parse((read("src/landing/golive.js").match(/var REC=(\{[^;]+\});/)?.[1] ?? "{}").replace(/'/g, '"')) as Record<string, [number, number]>;
  it("the four new clips and posters are in public/landing/golive and in the clip list; every tool has a clip or a part of the tour, and a poster", () => {
    for (const n of ["News sentiments", "Sharpe ratio calculator", "Sortino ratio calculator", "News Journal"]) {
      expect(CLIPS[n], n).toBe(`/landing/golive/clips/${slug(n)}.mp4`);
      expect(existsSync(join(FE, "public", CLIPS[n])), n).toBe(true);
    }
    // the pack's clips-map: six tools play their part of the product tour, the rest a clip of their own
    expect(REC).toEqual({ "Advanced stock screener": [12, 19.9], "Company report": [4, 10.9], "FinLit Prism": [5.6, 10.9], "Sector Pulse": [20, 24.9], "Sector Rotation": [25, 29.2], "Mutual Fund Score": [40.3, 43.9] });
    const tools = AREAS.flatMap((a) => a.tools.map((t) => t[1]));
    expect(tools).toHaveLength(TOOL_COUNT);
    for (const n of tools) {
      expect(!!REC[n] !== !!CLIPS[n], n).toBe(true);
      if (CLIPS[n]) expect(existsSync(join(FE, "public", CLIPS[n])), n).toBe(true);
      expect(existsSync(join(FE, "public/landing/golive/posters", slug(n) + ".jpg")), n).toBe(true);
    }
  });
  it("every tool (all 45 with SIP Pulse) shows a Video badge in the explorer, on a computer and a phone; no (i) fallback is left", () => {
    for (const w of [1440, 390]) {
      const { container, stop } = landing(w);
      let n = 0;
      for (let k = 0; k < AREAS.length; k++) {
        act(() => { (container.querySelector(`.lp-ex-a [data-area="${k}"]`) as HTMLElement).click(); });
        for (const r of container.querySelectorAll(".lp-ex-t > button[data-tool]")) {
          const b = r.querySelector(".lp-i")!;
          expect(b.matches(".lp-i.has.lp-vb"), r.textContent!).toBe(true);
          expect(b.textContent).toBe("Video");
          n++;
        }
      }
      expect(n, String(w)).toBe(TOOL_COUNT);
      expect(container.querySelector(".lp-i:not(.has)")).toBeNull();
      stop(); cleanup();
    }
    expect(code("src/landing/golive.js")).not.toMatch(/Recording to be added|'About '\+esc\(n\)/);
  });
  it("the badge opens the player: name, clip (autoplay, muted, loop, inline, controls), the one-line description and the explorer's own button; the row is not picked", () => {
    const { container, stop } = landing();
    act(() => { (container.querySelector('.lp-ex-a [data-area="2"]') as HTMLElement).click(); });   // Quant Lab
    const rows = () => [...container.querySelectorAll<HTMLElement>(".lp-ex-t > button[data-tool]")];
    const row = rows().find((r) => r.textContent!.startsWith("Sharpe ratio calculator"))!;
    const before = rows().map((r) => r.getAttribute("aria-pressed"));
    const badge = row.querySelector<HTMLElement>("[data-rec]")!;
    expect(fireEvent.mouseDown(badge)).toBe(false);   // task #671: pressing it does not focus the row, which would pick the tool
    act(() => { badge.click(); });
    expect(rows().map((r) => r.getAttribute("aria-pressed"))).toEqual(before);   // the click stopped at the badge
    const vm = document.querySelector(".fl-vm")!;
    expect([vm.getAttribute("role"), vm.getAttribute("aria-modal")]).toEqual(["dialog", "true"]);
    expect(document.documentElement.getAttribute("data-fl-player")).toBe("open");
    expect(vm.querySelector("h3")!.textContent).toBe("Sharpe ratio calculator");
    const v = vm.querySelector("video")!;
    expect(["autoplay", "muted", "loop", "playsinline", "controls"].map((a) => v.hasAttribute(a))).toEqual([true, true, true, true, true]);
    expect(v.muted).toBe(true);
    expect([v.getAttribute("src"), v.getAttribute("poster")]).toEqual(["/landing/golive/clips/sharpe-ratio-calculator.mp4?v=849e", "/landing/golive/posters/sharpe-ratio-calculator.jpg?v=849e"]);
    const t = AREAS[2].tools.find((x) => x[1] === "Sharpe ratio calculator")!;
    expect(vm.querySelector(".fl-vm-b p")!.textContent).toBe(t[3]);
    act(() => { row.click(); });   // the explorer's own button for this tool, to compare
    const go = vm.querySelector(".fl-vm-go")!, ex = container.querySelector(".lp-ex-go")!;
    expect([go.textContent, go.getAttribute("href")]).toEqual([ex.textContent, ex.getAttribute("href")]);
    expect(go.textContent).toBe("Open Sharpe ratio calculator →");
    expect(document.activeElement).toBe(vm.querySelector(".fl-vm-x"));
    stop();
    expect(document.querySelector(".fl-vm")).toBeNull();   // leaving the page takes it away
    expect(document.documentElement.hasAttribute("data-fl-player")).toBe(false);
  });
  it("a paid tool's player button is the explorer's 'See what Gold includes'; a tour part plays the tour from its own second, without loop", () => {
    const { container, stop } = landing();
    act(() => { (container.querySelector('.lp-ex-a [data-area="0"]') as HTMLElement).click(); });
    act(() => { (container.querySelector('[data-rec="Advanced stock screener"]') as HTMLElement).click(); });
    const vm = document.querySelector(".fl-vm")!;
    expect(vm.querySelector(".fl-vm-k")!.textContent).toBe("From the FinLit tour");
    expect([vm.querySelector(".fl-vm-go")!.textContent, vm.querySelector(".fl-vm-go")!.getAttribute("href")]).toEqual(["See what Gold includes →", "/#pricing"]);   // task #926: the plans view of this page
    const v = vm.querySelector("video")!;
    expect([v.getAttribute("src"), v.hasAttribute("loop"), v.hasAttribute("controls")]).toEqual(["/landing/finlit-tour-dark-720p.mp4?v=849e", false, true]);   // the page is light here: the dark recording, as the hero's tour (task #926)
    act(() => { v.dispatchEvent(new Event("loadedmetadata")); });
    expect(v.currentTime).toBeCloseTo(12.9);   // the segment's start, past the change of page
    stop();
  });
  it("closes with x, Esc and a click outside the card; each time focus returns to the badge and data-fl-player clears", () => {
    const { container, stop } = landing(390);
    const badge = () => container.querySelector<HTMLElement>('.lp-vk[data-rec="Company report"]')!;   // task #671: the badge's own button, after the row
    const open = () => { act(() => { container.querySelector<HTMLElement>('.lp-vb[data-rec="Company report"]')!.click(); }); expect(document.documentElement.getAttribute("data-fl-player")).toBe("open"); };
    const shut = () => { expect(document.querySelector(".fl-vm")).toBeNull(); expect(document.documentElement.hasAttribute("data-fl-player")).toBe(false); expect(document.activeElement).toBe(badge()); };
    const rowExpanded = () => [...container.querySelectorAll(".lp-ex-t > button[data-tool]")].map((r) => r.getAttribute("aria-expanded"));
    const was = rowExpanded();
    open(); expect(rowExpanded()).toEqual(was);   // a tap on the badge does not open the row's details on a phone
    act(() => { (document.querySelector(".fl-vm-x") as HTMLElement).click(); }); shut();
    open(); act(() => { document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); }); shut();
    open(); act(() => { (document.querySelector(".fl-vm") as HTMLElement).click(); }); shut();
    open(); act(() => { (document.querySelector(".fl-vm-b p") as HTMLElement).click(); });   // a click inside the card keeps it open
    expect(document.querySelector(".fl-vm")).not.toBeNull();
    stop();
  });
  it("the player's styles: a centred card on a computer, a bottom sheet on a phone, no motion when reduced; the page under it does not scroll", () => {
    const css = read("src/landing/landing-overrides.css");
    expect(css).toMatch(/\n\s*position:fixed;inset:0;z-index:1200;display:flex;align-items:center;justify-content:center;/);
    expect(css).toMatch(/@media \(max-width:760px\)\{\n  \.fl-vm\{padding:12px;align-items:flex-end\}/);
    expect(css).toContain("@media (prefers-reduced-motion:reduce){.fl-vm,.fl-vm-c{animation:none}}");
    expect(css).toContain(":root[data-fl-player=open]{overflow:hidden}");
  });
});

describe("task #553 points 39-40, 74: the hero fills the first screen; Scroll to explore", () => {
  it("the cue is the pack's button, at the end of the hero's .wrap; a click scrolls smoothly to the next section (#problem since task #926)", () => {
    const { container, stop } = landing();
    const wrap = container.querySelector(".hh-top > .wrap")!;
    const cue = wrap.lastElementChild as HTMLButtonElement;
    // task #626 (icons v2): the arrow is the shared set's chevronDown at 16 px (lib/icons), hidden from screen readers
    expect(cue.outerHTML).toBe('<button type="button" class="fl-cue"><span>Scroll to explore</span><svg class="ico flic flic-16" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + ICONS.chevronDown.replace(/\/>/g, "></path>") + '</svg></button>');
    act(() => { cue.click(); });
    expect(scrolled).toEqual([["problem", { behavior: "smooth", block: "start" }]]);
    stop();
  });
  it("task #595: after a short scroll the cue fades out by itself; since task #926 it stays away", async () => {
    const { container, stop } = landing();
    const cue = container.querySelector<HTMLElement>(".hh-top .fl-cue")!;
    const parts = await startParts();
    const at = (y: number) => { Object.defineProperty(window, "scrollY", { value: y, configurable: true }); act(() => { window.dispatchEvent(new Event("scroll")); }); return cue.classList.contains("rd-gone"); };
    try {
      expect(cue.classList.contains("rd-gone")).toBe(false);   // at the top it shows
      expect([at(4), at(9), at(400), at(0)]).toEqual([false, true, true, true]);
    } finally { Object.defineProperty(window, "scrollY", { value: 0, configurable: true }); parts.stop(); stop(); }
  });
  it("the hero gets the space under the header (--hero-h from the header's height); its own sheet uses it from 761px, and a phone keeps the natural height (task #926)", () => {
    const hdr = document.createElement("header"); hdr.className = "top"; Object.defineProperty(hdr, "offsetHeight", { value: 65 }); document.body.prepend(hdr);
    try {
      for (const [w, on] of [[1440, true], [1100, true], [761, true], [760, true], [390, true]] as [number, boolean][]) {
        const { container, stop } = landing(w);
        const hero = container.querySelector<HTMLElement>(".hh-top")!;
        expect([hero.classList.contains("lp-fill"), hero.style.getPropertyValue("--hero-h")], String(w)).toEqual(on ? [true, "calc(100svh - 65px)"] : [false, ""]);
        stop(); cleanup();
      }
    } finally { hdr.remove(); }
  });
  it("the CSS: one screen tall from 761px, strip and columns centred as one block, the cue hidden on phones and still with reduced motion", () => {
    const css = read("src/landing/landing-overrides.css");
    expect(css).toContain("main .hh .hh-top.lp-fill{min-height:var(--hero-h,calc(100svh - 65px))!important;padding-bottom:18px!important}");
    expect(css).toContain("main .hh .hh-top.lp-fill .hh-strip{margin-top:auto!important}");
    expect(css).toContain("main .hh .hh-top.lp-fill .hh-top-cols{margin-bottom:auto}");
    expect(css).toContain("@media (max-width:760px){.hh-top .fl-cue{display:none}}");
    expect(css).toContain("@media (prefers-reduced-motion:reduce){.hh-top .fl-cue svg{animation:none}}");
  });
});

describe("task #553 point 38: the pack's CSS is loaded after the live landing CSS, on the site's tokens", () => {
  it("Home and /plans import landing-overrides.css right after golive.css", () => {
    for (const p of ["src/pages/Home.tsx", "src/pages/Plans.tsx"]) expect(read(p), p).toMatch(/import "\.\.\/landing\/golive\.css";\nimport "\.\.\/landing\/landing-overrides\.css";/);
  });
  it("no raw colour, font size or radius outside custom properties; every selector is the landing page's or the player's", async () => {
    const { checkText } = await import("../../scripts/check-ui.mjs");
    const css = read("src/landing/landing-overrides.css");
    expect(checkText(css, { css: true })).toEqual([]);
    const sels = [...css.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/(?:^|[}\n])\s*([^@{}\n][^{}\n]*)\{/g)].map((m) => m[1].trim()).filter((s) => !/^(from|to|\d)/.test(s));
    expect(sels.filter((s) => !/\.(lp|lq)-|\.hh\b|\.hh-|\.fl-(cue|vm)|data-fl-player|#platform|#compare/.test(s))).toEqual([]);
  });
});

describe("task #553 point 42: the explorer's hover timings", () => {
  it("an area tab opens 140 ms after a mouse rests on it, at once on click; touch and pen ignore hover", () => {
    vi.useFakeTimers();
    const { container, stop } = landing();
    const tab = (k: number) => container.querySelector<HTMLElement>(`.lp-ex-a [data-area="${k}"]`)!;
    const sel = () => container.querySelector(".lp-ex-a [aria-selected=true]")!.getAttribute("data-area");
    expect(sel()).toBe("1");
    pointer(tab(3), "pointerover", "mouse");
    act(() => { vi.advanceTimersByTime(139); }); expect(sel()).toBe("1");
    act(() => { vi.advanceTimersByTime(1); }); expect(sel()).toBe("3");
    pointer(tab(4), "pointerover", "mouse"); pointer(tab(4), "pointerout", "mouse", container.querySelector(".lp-ex-d"));   // a quick pass does not switch
    act(() => { vi.advanceTimersByTime(300); }); expect(sel()).toBe("3");
    for (const pt of ["touch", "pen"]) { pointer(tab(5), "pointerover", pt); act(() => { vi.advanceTimersByTime(300); }); expect(sel(), pt).toBe("3"); }
    act(() => { tab(0).click(); }); expect(sel()).toBe("0");
    stop();
  });
  it("closing the player under a still mouse is not a hover: for 400 ms the tab under the pointer does not switch the area (it took the focus from the badge)", () => {
    vi.useFakeTimers();
    const { container, stop } = landing(390);
    const sel = () => container.querySelector(".lp-ex-a [aria-selected=true]")!.getAttribute("data-area");
    const badge = container.querySelector<HTMLElement>(".lp-vk")!;   // task #671: the badge's own button takes the focus
    badge.focus(); act(() => { badge.click(); });
    act(() => { (document.querySelector(".fl-vm-x") as HTMLElement).click(); });
    expect(document.activeElement).toBe(badge);
    const tab = container.querySelector<HTMLElement>('.lp-ex-a [data-area="3"]')!;
    pointer(tab, "pointerover", "mouse");
    act(() => { vi.advanceTimersByTime(300); });
    expect(sel()).toBe("1");
    expect(document.activeElement).toBe(badge);
    act(() => { vi.advanceTimersByTime(200); });
    pointer(container.querySelector<HTMLElement>('.lp-ex-a [data-area="4"]')!, "pointerover", "mouse");   // a real move later still works
    act(() => { vi.advanceTimersByTime(140); });
    expect(sel()).toBe("4");
    stop();
  });
  it("a tool is picked 90 ms after a mouse rests on it, at once on click; touch and pen ignore hover", () => {
    vi.useFakeTimers();
    const { container, stop } = landing();
    const tool = (i: number) => container.querySelector<HTMLElement>(`.lp-ex-t > button[data-tool="${i}"]`)!;
    const picked = () => container.querySelector(".lp-ex-t > button[aria-pressed=true]")!.getAttribute("data-tool");
    const shown = () => container.querySelector(".lp-ex-d h3")!.textContent;
    pointer(tool(2), "pointerover", "mouse");
    act(() => { vi.advanceTimersByTime(89); }); expect(picked()).toBe("0");
    act(() => { vi.advanceTimersByTime(1); }); expect(picked()).toBe("2");
    expect(shown()).toBe(AREAS[1].tools[2][1]);
    pointer(tool(4), "pointerover", "mouse"); pointer(tool(4), "pointerout", "mouse", container.querySelector(".lp-ex-d"));
    act(() => { vi.advanceTimersByTime(200); }); expect(picked()).toBe("2");
    for (const pt of ["touch", "pen"]) { pointer(tool(5), "pointerover", pt); act(() => { vi.advanceTimersByTime(200); }); expect(picked(), pt).toBe("2"); }
    act(() => { tool(6).click(); }); expect(picked()).toBe("6");
    stop();
  });
});

describe("task #553 points 47-49, 76: Where to begin", () => {
  it("the cards run Gold, Platinum, Mutual Fund + ETF (three since task #926), in the plan colours, each with its hover label", () => {
    const { container, stop } = landing();
    const cards = [...container.querySelectorAll<HTMLElement>("#begin [data-goplan]")];
    expect(cards.map((b) => [b.querySelector("b")!.textContent, b.querySelector(".lp-go-p span")!.textContent, b.style.getPropertyValue("--pc"), b.querySelector(".lp-go-q")!.textContent, b.title])).toEqual([
      ["Small & mid portfolios", "Gold", "#b8892b", "See the Gold plan", "See the Gold plan"],
      ["Researchers, institutions & large portfolios", "Platinum", "#3e4a5c", "See the Platinum plan", "See the Platinum plan"],
      ["Mutual funds, ETFs & SIPs", "Mutual Fund + ETF", "#1f7a6b", "See the MF + ETF plan", "See the MF + ETF plan"],
    ]);
    stop();
  });
  it("a mouse on a card sets data-hl on the table (.lq-t); leaving clears it 90 ms later; touch and pen do nothing", () => {
    vi.useFakeTimers();
    const { container, stop } = landing();
    const card = (k: number) => container.querySelector<HTMLElement>(`#begin [data-goplan="${k}"]`)!;
    const hl = () => container.querySelector(".lq-t")!.getAttribute("data-hl");
    pointer(card(3), "pointerenter", "mouse"); expect(hl()).toBe("3");
    pointer(card(3), "pointerleave", "mouse");
    act(() => { vi.advanceTimersByTime(89); }); expect(hl()).toBe("3");
    act(() => { vi.advanceTimersByTime(1); }); expect(hl()).toBeNull();
    pointer(card(3), "pointerenter", "mouse"); pointer(card(3), "pointerleave", "mouse"); pointer(card(4), "pointerenter", "mouse");   // card to card: no flicker
    act(() => { vi.advanceTimersByTime(200); }); expect(hl()).toBe("4");
    pointer(card(4), "pointerleave", "mouse"); act(() => { vi.advanceTimersByTime(90); });
    for (const pt of ["touch", "pen"]) { pointer(card(1), "pointerenter", pt); expect(hl(), pt).toBeNull(); }
    stop();
  });
  it("a click marks the plan Fits you in the table, picks it in the phone's plan tabs and scrolls smoothly to #compare", () => {
    for (const w of [1440, 390]) {
      const { container, stop } = landing(w);
      act(() => { container.querySelector<HTMLElement>('#begin [data-goplan="1"]')!.click(); });
      if (w > 760) {
        const fit = container.querySelector(".lq-head .lq-fit")!;
        expect([fit.textContent, fit.closest(".lq-p")!.querySelector("b")!.textContent]).toEqual(["Fits you", "Mutual Fund + ETF"]);
        expect(container.querySelector(".lq-t")!.getAttribute("data-hl")).toBe("1");
      } else {
        expect(container.querySelector(".lp-pp-b[aria-selected=true]")!.textContent).toBe("MF + ETF");
        expect(container.querySelector(".lq-pv .lq-fit")!.textContent).toBe("Fits you");
      }
      expect(scrolled.at(-1), String(w)).toEqual(["compare", { behavior: "smooth", block: "start" }]);
      expect(container.querySelector('#begin [data-goplan="1"]')!.getAttribute("aria-pressed")).toBe("true");
      stop(); cleanup(); scrolled.length = 0;
    }
  });
});

describe("task #553 points 56-59, 77: the plans table's layout", () => {
  it("the landing table gets the 16px gap column after Platinum and the .lq-gut element; the one-need band starts after it; /plans keeps five columns", () => {
    const { container, stop } = landing();
    const t = container.querySelector(".lq-t")!;
    expect(t.firstElementChild!.outerHTML).toBe('<i class="lq-gut" aria-hidden="true"></i>');
    const tpl = (t.querySelector(".lq-head") as HTMLElement).style.gridTemplateColumns;
    expect(tpl).toBe("minmax(360px,3fr) minmax(0,1fr) minmax(0,1fr) minmax(0,1fr) 16px minmax(0,1fr) minmax(0,1fr) minmax(0,1fr)");
    for (const r of t.querySelectorAll<HTMLElement>(".lq-r")) expect(r.style.gridTemplateColumns, r.className).toBe(tpl);
    expect((t.querySelector(".lq-band-a") as HTMLElement).style.gridColumn.replace(/\s/g, "")).toBe("2/5");
    expect((t.querySelector(".lq-band-b") as HTMLElement).style.gridColumn.replace(/\s/g, "")).toBe("6/9");
    stop(); cleanup();
    setWidth(900);
    const mid = landing(900);
    expect((mid.container.querySelector(".lq-head") as HTMLElement).style.gridTemplateColumns).toBe("minmax(220px,2.2fr) minmax(78px,1fr) minmax(78px,1fr) minmax(78px,1fr) 16px minmax(78px,1fr) minmax(78px,1fr) minmax(78px,1fr)");
    // the narrower minimums fit the table from 761px: 220 + 16 + 6 x 78 = 704px, under the 721px it has at 761 (240 + 16 + 6 x 90 = 796 did not)
    expect(read("src/landing/landing-overrides.css")).toContain("@media (max-width:1099px){.lq-gut{left:max(calc((100% - 16px) * 5.2 / 8.2),calc(110px + (100% - 16px) / 2))}}");
    mid.stop(); cleanup();
    const pl = plansPage();
    expect(pl.container.querySelector(".lq-gut")).toBeNull();
    expect((pl.container.querySelector(".lq-head") as HTMLElement).style.gridTemplateColumns.split(" 16px")).toHaveLength(1);
    pl.stop();
  });
  it("the CSS: names top-aligned at 50px, the count at the bottom, Combined's badge in the flow, the gap and its corners, the group underline at 30 %, the 761-1099px stack", () => {
    const css = read("src/landing/landing-overrides.css");
    for (const rule of [
      ".lq-head .lq-p>b{justify-content:flex-start!important;gap:7px;min-height:50px!important;",
      ".lq-head .lq-p>small{margin-top:auto;",
      ".lq-head .lq-p.k5 .lq-sub{position:static!important;transform:none!important;margin:8px 0 0!important}",
      ".lq-t:has(>.lq-gut) .lq-r>.k1{grid-column-start:6}",
      ".lq-gut{position:absolute;z-index:3;top:-1px;bottom:-1px;width:16px;left:max(calc((100% - 16px) * 2 / 3),calc(180px + (100% - 16px) / 2));box-sizing:border-box;background:var(--bg);border-left:1px solid var(--border-strong);border-right:1px solid var(--border-strong);pointer-events:none}",
      "background:color-mix(in srgb,var(--text) 30%,transparent)}",
      "@media (min-width:761px) and (max-width:1099px){.lq-head .lq-pr .lq-pm{flex-direction:column;align-items:center;gap:3px}",
      // the pill wraps in a column that is narrower than it (it ran over the column lines at 900px)
      "@media (min-width:761px) and (max-width:1099px){.lq-head .lq-pr-soon em,.lq-head .lq-p .lq-sub em{white-space:normal;text-align:center;",
      "@media (min-width:761px) and (max-width:860px){.lq-head .lq-p>b{min-height:68px!important}}",
    ]) expect(css, rule).toContain(rule);
  });
});

describe("task #660 (37-g1): the home page never sends a phone visitor to a laptop", () => {
  it("no 'Best on a laptop' line, no 'See it properly on a laptop' block (its Copy the link went with it), and no 'laptop' anywhere on the page", () => {
    const { container, stop } = landing(390);
    expect(container.querySelector(".lp-lap, .lp-lap-s, #on-laptop, [data-copy]")).toBeNull();
    expect(container.textContent).not.toMatch(/laptop/i);
    expect(container.innerHTML).not.toMatch(/laptop/i);   // nor in a WhatsApp message's text
    stop();
  });
});

describe("task #553 points 60-61: members, and the landing's own words", () => {
  it("a member's hero, Free column and phone plan card read Go to dashboard; a visitor's Start free", () => {
    for (const signedIn of [true, false]) {
      const { container, stop } = landing(1440, { signedIn });
      const want = signedIn ? ["Go to dashboard", "/dashboard"] : ["Start free", "/login?mode=signup"];
      const go = [...container.querySelectorAll<HTMLAnchorElement>("a.hh-go")].filter((a) => !a.closest(".lp-co"));
      expect(go.length).toBe(2);   // hero, the Free column's button (task #926: the closing button opens the ways to start)
      for (const a of go) expect([a.textContent!.trim(), a.getAttribute("href")]).toEqual(want);
      stop(); cleanup();
      const ph = landing(390, { signedIn });
      expect(ph.container.querySelector(".lq-pv .btn")!.textContent).toBe(want[0]);
      ph.stop(); cleanup();
    }
  });
  it("no 'Pricing' in the landing page's or the plans table's words, but where the approved redesign says it (task #926)", () => {
    const { container, stop } = landing();
    act(() => { (container.querySelector("[data-cq=groups]") as HTMLElement).click(); });
    // its own words: "Plans and pricing" (the way to the view, its title and its place in the page path) and "Custom pricing" (Business & Enterprise)
    expect(container.textContent!.match(/plans and pricing|custom pricing|pricing/gi)!.map((x) => x.toLowerCase())).toEqual(["plans and pricing", "plans and pricing", "plans and pricing", "custom pricing", "custom pricing"]);
    stop();
  });
});

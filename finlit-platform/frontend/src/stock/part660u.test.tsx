// @vitest-environment jsdom
// Task #660 part U (13 Dec v2 pack, the company report /stocks/<symbol>): one check per row fixed, each one that would have failed before the change.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

const fm = vi.hoisted(() => ({ me: { signedIn: true, canPost: false, banned: false } as unknown }));
vi.mock("../lib/forum", async (orig) => ({ ...(await orig<typeof import("../lib/forum")>()), useForumMe: () => ({ data: fm.me }) }));
import { Writer, joinWhy } from "../components/forum/ForumParts";
import { ChartHelp, ChartHelpBrief } from "../components/ChartHelp";
import { CHART_HELP, chartBrief } from "../lib/chartHelp";
import { PrismBadge, prismBadgeParts } from "../components/ScoreBadge";
import { FundamentalSection } from "./PrismCardView";
import { partsOf } from "./PrismCompare";
import type { PrismLatest } from "./PrismCard";
import { Chart } from "./MacroOutlook";
import type { HistoryPoint } from "../lib/macroOutlook";
import { KEEP, PeriodCut } from "./PeriodCut";
import { TIP_52W, TIP_CAP, TIP_CLASS, TIP_FLAGS } from "./reportTips";
import { SIZE_RULE_TEXT } from "../lib/capBuckets";

afterEach(cleanup);
const src = (f: string) => readFileSync(join(__dirname, "..", f), "utf8");
const CSS = src("styles/report660u.css");
const ADVICE = /\b(buy|sell|hold|target|best|accumulate|avoid)\b/i;

describe("13-2: the Against peers box while the peers load", () => {
  it("shows two skeleton lines, never an empty box", () => {
    expect(src("stock/Leadership.tsx")).toContain('<div className="ld-line ld-wait" aria-hidden="true"><span className="skeleton ld-sk" /><span className="skeleton ld-sk ld-sk2" /></div>');
    expect(CSS).toMatch(/\.co-report \.ld-wait \{[^}]*flex-direction: column/);
    expect(CSS).toMatch(/\.co-report \.ld-wait \.ld-sk \{[^}]*height: 10px/);
  });
});

describe("13-i1, 13-i2, 13-i3, 13-i5: the shared i where there was only a hover title or nothing", () => {
  it("each figure has its i, with a short plain explanation that describes and never advises", () => {
    expect(src("stock/Sections.tsx")).toContain('{k}{k.startsWith("52W") && <Info g={TIP_52W} />}');
    expect(src("stock/Hero.tsx")).toContain('<span className="hx-k">Market cap<Info g={TIP_CAP} /></span>');
    expect(src("stock/Hero.tsx").match(/<Info g=\{TIP_CLASS\} \/>/g)).toHaveLength(1);   // the classification row (25 Dec 2026: the path line that repeated it is gone)
    expect(src("stock/PlFlagsLayer.tsx")).toContain('<span className="plf-chip">Flags · {items.length}</span><Info g={TIP_FLAGS} />');
    expect(src("stock/PlFlagsLayer.tsx")).not.toMatch(/plf-chip"[^>]*title=/);       // the hover-only title is gone
    expect(TIP_CAP.what).toContain(SIZE_RULE_TEXT);
    for (const t of [TIP_52W, TIP_CAP, TIP_CLASS, TIP_FLAGS]) { expect((t.what ?? "").length).toBeGreaterThan(20); expect((t.what ?? "").length).toBeLessThan(260); expect(t.what).not.toMatch(ADVICE); }
    expect(CSS).toMatch(/\.co-report \.hx-d \.hx-cls \.hc-i \{[^}]*align-items: center/);
  });
});

describe("13-i4: an i on each FinLit Prism component card in the company report, not in the Prism report", () => {
  const r: PrismLatest["rating"] = { final: 59.1, label: "AVERAGE", status: "RATED", parts: { fundamental: 55, valuation: 42, quality: 79, risk: 88 }, confidence: 1 };
  it("the company report's cards each have the shared i; the Prism report's call is unchanged", () => {
    const on = renderToStaticMarkup(<FundamentalSection r={r} parts={partsOf(r).parts} infos />), off = renderToStaticMarkup(<FundamentalSection r={r} parts={partsOf(r).parts} />);
    expect(on.match(/aria-label="What is [^"]+\?"/g)).toHaveLength(4);
    expect(off).not.toMatch(/What is /);
    expect(src("stock/PrismBox.tsx")).toMatch(/<PartCard [^>]*\binfo\b/);
    expect(src("stock/PrismCompare.tsx").match(/<FundamentalSection [^>]*\binfos\b/g)).toHaveLength(1);   // task #961 fix 5: the locked card shows the parts by name only
  });
});

describe("13-4: the header's FinLit Prism figure matches the gauge (one decimal, the word of that number)", () => {
  it("58.44 reads 58.4 in the header and the badge, where it read 58", () => {
    expect(prismBadgeParts(58.44, "Average", true)).toMatchObject({ n: 58.4, one: true });
    const h = renderToStaticMarkup(<PrismBadge score={58.44} label="Average" one />);
    expect(h).toContain(">58.4<");
    expect(renderToStaticMarkup(<PrismBadge score={58.44} label="Average" />)).toContain(">58<");   // elsewhere unchanged
    expect(src("stock/HeaderScore.tsx")).toMatch(/<PrismBadge [^>]*\bone\b/);
  });
});

describe("13-d3: a chart's i opens to a short note in the company report, the rest behind More", () => {
  const ids = [...new Set([...readFileSync(join(__dirname, "Sections2.tsx"), "utf8").matchAll(/ChartHelp id="([^"]+)"/g)].map((m) => m[1]))];
  it("every chart's short note is 300 characters or fewer with its title", () => {
    for (const id of Object.keys(CHART_HELP)) {
      const e = CHART_HELP[id]; if (!e) continue;
      if (e.short || (e.title + " " + chartBrief(e)).length <= 300 || ids.includes(id)) expect((e.title + " " + chartBrief(e)).length, id).toBeLessThanOrEqual(300);
    }
    expect(chartBrief(CHART_HELP["profit-reality"]!).length).toBeLessThan(220);
  });
  it("opens short under the Provider, and More shows the full sections", () => {
    render(<ChartHelpBrief.Provider value={true}><ChartHelp id="profit-reality" /></ChartHelpBrief.Provider>);
    fireEvent.click(screen.getByRole("button", { name: "About this chart" }));
    const pop = document.body.querySelector(".chh-p")!;
    expect(pop.querySelector(".chh-brief")).toBeTruthy();
    expect(pop.textContent).not.toContain("Why it matters");
    fireEvent.click(screen.getByRole("button", { name: "More about this chart" }));
    expect(pop.querySelector(".chh-brief")).toBeNull();
    expect(pop.textContent).toContain("What it shows");
    expect(src("stock/StockPage.tsx")).toContain("<ChartHelpBrief.Provider value={true}>");
  });
  it("elsewhere (no Provider) it opens in full as before", () => {
    render(<ChartHelp id="profit-reality" />);
    fireEvent.click(screen.getByRole("button", { name: "About this chart" }));
    expect(document.body.querySelector(".chh-p .chh-brief")).toBeNull();
  });
});

describe("13-cr3: the macro chart's labels never overlap, also at a phone's width", () => {
  const pts: HistoryPoint[] = Array.from({ length: 31 }, (_, i) => ({ date: `2026-10-${String(i + 1).padStart(2, "0")}`, score: 50 + 12 * Math.sin(i / 2), label: "Neutral", status: "ok", basis: "live" }) as unknown as HistoryPoint);
  const boxes = (sel: string, kx: number) => [...document.querySelectorAll(`svg.mo-chart text.${sel}`)].map((t) => {
    const w = (t.textContent ?? "").length * 6.8 * kx, x = +t.getAttribute("x")!, a = t.getAttribute("text-anchor");
    return { l: a === "start" ? x : a === "end" ? x - w : x - w / 2, r: a === "start" ? x + w : a === "end" ? x : x + w / 2, y: +t.getAttribute("y")! };
  });
  const overlaps = (b: ReturnType<typeof boxes>, kx: number) => b.filter((p, i) => b.some((q, j) => j > i && Math.abs(p.y - q.y) < 12 * kx && p.l < q.r && q.l < p.r)).length;
  for (const width of [313, 1000]) it(`at ${width} px`, () => {
    const spy = vi.spyOn(Element.prototype, "clientWidth", "get").mockReturnValue(width);
    try {
      act(() => { render(<Chart points={pts} />); });
      const kx = 520 / width;
      const v = boxes("pv", kx), d = boxes("ax", kx);
      expect(overlaps(v, kx)).toBe(0); expect(overlaps(d, kx)).toBe(0);
      expect(document.querySelector("svg.mo-chart text.pv.last")).toBeTruthy(); expect(document.querySelector("svg.mo-chart text.ax.last")).toBeTruthy();
      expect(v.length).toBeGreaterThanOrEqual(width < 400 ? 3 : 8);
    } finally { spy.mockRestore(); }
  });
});

describe("13-ph3: on a phone the year-by-year tables show the latest periods, with Show all", () => {
  it("cuts only with more than KEEP periods; the button toggles and is named for what it does", () => {
    expect(renderToStaticMarkup(<PeriodCut periods={KEEP}><table /></PeriodCut>)).toBe("<table></table>");
    const { container } = render(<PeriodCut periods={8} tail={2}><table /></PeriodCut>);
    const b = screen.getByRole("button", { name: "Show all 8 periods" });
    expect(container.querySelector(".pcut.pcut-t2:not(.pcut-all)")).toBeTruthy();
    fireEvent.click(b);
    expect(b.getAttribute("aria-pressed")).toBe("true"); expect(b.textContent).toBe("Show the latest 4 only");
    expect(container.querySelector(".pcut.pcut-all")).toBeTruthy();
  });
  it("every report table of periods is wrapped, and only a phone hides the earlier columns, with a scroll hint where a table is still wider", () => {
    for (const f of ["Statements.tsx", "Sections3.tsx", "ProfitabilityRatios.tsx", "DecodeRoe.tsx", "DuPont.tsx"]) expect(src("stock/" + f), f).toContain("<PeriodCut periods=");
    expect(src("stock/ProfitReality.tsx").match(/<PeriodCut periods=\{ys\.length\}/g)!.length).toBe(4);
    const phone = CSS.slice(CSS.indexOf("@media (max-width: 480px)"));
    for (const [t, n] of [[0, 5], [1, 6], [2, 7], [3, 8]]) expect(phone).toContain(`.co-report .pcut.pcut-t${t}:not(.pcut-all) table tr > :nth-child(n+2):nth-last-child(n+${n})`);
    expect(CSS).toMatch(/\.co-report \.pcut-b \{[^}]*display: none/);
    expect(CSS).toContain('content: "Scroll sideways for more →"');
  });
});

describe("13-ph4, 13-ph8, 13-n2, 13-d6: phone tap room, one-row filter, no tiny text, the price card fills its row", () => {
  it("the scoped rules are there", () => {
    expect(CSS).toMatch(/\.co-report :is\(\.info-term, [^{]*a:not\(\[class\]\)\)::after \{[^}]*inset: -4px -2px/);
    expect(CSS).toMatch(/\.co-report \.rr-filter \{[^}]*flex-wrap: nowrap;[^}]*overflow-x: auto/);
    expect(CSS).toMatch(/\.co-report \.qtt-sub \.qtt-subh \{[^}]*font-size: var\(--fs-12\)/);
    expect(CSS).toMatch(/\.co-report \.grid\.g3 > \.card\.acc-key\.span2 \{[^}]*flex-direction: column/);
    expect(CSS).not.toMatch(/(^|\})\s*\.(?!co-report)[\w-]+[^{]*\{/);   // every rule is under the page's class
  });
});

describe("13-g3 (signed-in view, checked with fixtures): a disabled Join says why", () => {
  it("joinWhy names what is missing", () => {
    expect(joinWhy("", false)).toBe("To join, pick a public name and tick the guidelines box.");
    expect(joinWhy("1x", true)).toBe("To join, use a name of 3 to 20 letters, numbers or _ that starts with a letter.");
    expect(joinWhy("asha_k", false)).toBe("To join, tick the guidelines box.");
    expect(joinWhy("asha_k", true)).toBeNull();
  });
  it("the form shows the reason beside the disabled button and drops it once it can be pressed", () => {
    fm.me = { signedIn: true, canPost: false, banned: false };
    render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><Writer>x</Writer></MemoryRouter></QueryClientProvider>);
    const b = screen.getByRole("button", { name: "Join the discussion" }) as HTMLButtonElement;
    expect(b.disabled).toBe(true);
    expect(document.getElementById(b.getAttribute("aria-describedby")!)!.textContent).toBe("To join, pick a public name and tick the guidelines box.");
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "asha_k" } });
    fireEvent.click(screen.getByRole("checkbox"));
    expect(b.disabled).toBe(false); expect(b.getAttribute("aria-describedby")).toBeNull();
  });
});

describe("13-ab7: the AI counters say what they count", () => {
  it("the card-summary counter and the FinLit AI meter each say the other is counted apart", () => {
    expect(src("stock/PrismAiSummary.tsx")).toContain("card summaries left this month, apart from your FinLit AI questions");
    expect(src("components/Assistant.tsx")).toContain("AI summaries of a FinLit Prism card are counted apart: {qd.summary.left} of {qd.summary.limit} left this month.");
  });
});

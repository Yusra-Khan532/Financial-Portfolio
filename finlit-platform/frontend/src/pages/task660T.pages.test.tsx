// @vitest-environment jsdom
// Task #660 T: the rows on the Stock screener (group explanations, phone sizes), News sentiments (contrast, the tone (i), phone tap sizes), Stress Lab (a
// worked line in each shock's (i)), Annual reports / Stress Lab search (one scrolling row of chips, a shorter placeholder), Compare companies (the
// shared (i) on measures, tabs and Prism parts; phone rows that scroll) and the two chart pages (short chart help, the measure (i), a reason under
// a greyed-out button, phone tap sizes).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { GROUP_SAYS } from "../components/screener/RuleTopics";
import { TONE_SAYS } from "../newsSentiments/Masthead";
import { helpFor, drawWhy } from "./AdvancedCharts";
import { indexWhy } from "./GraphStudio";
import fixture from "../../public/demo/stress-page.json";
import { draw } from "../stress/harness";

afterEach(() => { cleanup(); document.body.innerHTML = ""; });
const css = (f: string) => readFileSync(join(__dirname, "../styles", f), "utf8");
const src = (f: string) => readFileSync(join(__dirname, "..", f), "utf8");
const ADVICE = /\b(buy|sell|hold|target|best)\b/i;
/** the text of the block that starts at `at` (a selector or an @media line), braces matched */
const block = (s: string, at: string, from = 0) => {
  const i = s.indexOf(at, from);
  expect(i, `${at} is in the stylesheet`).toBeGreaterThan(-1);
  let depth = 0;
  for (let j = s.indexOf("{", i); j < s.length; j++) {
    if (s[j] === "{") depth++;
    if (s[j] === "}" && --depth === 0) return s.slice(i, j + 1);
  }
  return "";
};

describe("Stock screener", () => {
  it("08-i: every filter group a member sees has a one-line (i), in plain words and never advice", () => {
    const ids = ["size", "returns", "valuation", "profitability", "growth", "quarterly", "health", "liquidity", "solvency", "efficiency", "ownership", "events", "flags", "banks", "trading", "checks", "prism"];
    for (const id of ids) {
      expect(GROUP_SAYS[id], id).toBeTruthy();
      expect(GROUP_SAYS[id].length, id).toBeLessThanOrEqual(160);
      expect(GROUP_SAYS[id], id).not.toMatch(ADVICE);
    }
    expect(src("components/screener/RuleTopics.tsx")).toContain('<Info g={{ key: "srt-g." + g.id, label: g.label, what: GROUP_SAYS[g.id] }} />');
    expect(css("task364.css")).toMatch(/\.wrap\.ssw \.srt-ahw \{[^}]*display: flex/);
  });
  it("08-d3 / 08-ph1 / 08-g2: headers on one line, names on two, 44 px taps, and room for the green + button", () => {
    const s = css("stockscreener.css");
    expect(s).toMatch(/thead tr\.ssw-hd th button \{ white-space: nowrap; max-width: none; \}/);
    const fab = block(s, "@media (max-width: 860px)", s.indexOf("task #660 T"));
    expect(fab).toMatch(/padding-right: 48px/);
    expect(fab).toMatch(/\.ssw-res \{[^}]*margin-bottom: 72px/);
    const ph = block(s, "@media (max-width: 700px)", s.indexOf("task #660 T"));
    expect(ph).toMatch(/-webkit-line-clamp: 2/);
    expect(ph).toMatch(/\.ssw-pager \.btn \{ min-height: var\(--ui-ctl-h\); \}/);
    expect(ph).toMatch(/th button::after \{[^}]*inset: -10px -4px/);
  });
});

describe("News sentiments", () => {
  it("15-i1: the tone cards have one (i) saying what the tone is, and that it is not a recommendation", () => {
    expect(TONE_SAYS).toContain("read from its own wording");
    expect(TONE_SAYS).toContain("not a recommendation");
    expect(src("newsSentiments/Masthead.tsx")).toContain('<Info g={{ key: "ns-tone", label: "Tone", what: TONE_SAYS }} />');
  });
  it("15-d2: small grey and tone text reach 4.5:1 on the raised surfaces in both themes; the count chips are not faded", () => {
    const s = css("news-sentiments.css");
    expect(s).toContain("--ns-tx3: #93A99B");
    expect(s).toContain("--ns-pos: #176F46");
    expect(s).toContain("--ns-neu: #56635B");
    expect(block(s, ".ns-pill__count {")).not.toMatch(/opacity/);
  });
  it("15-ph1: on a phone the ticker items are 44 px tall", () => {
    const s = css("news-sentiments.css");
    expect(s).toMatch(/\.ns-ticker__item \{[^}]*min-height: 44px/);
  });
});

describe("Stress Lab and Annual reports", () => {
  it("15-i3: each shock's (i) ends with an illustrative worked line from the engine; Investor caution says profit is unchanged", () => {
    const p = JSON.parse(JSON.stringify(fixture)); p.plan = "gold";
    const { root } = draw(p);
    root.querySelector<HTMLElement>("#adj")!.click();                       // Adjust these shocks: the sliders open
    const tip = (k: string) => (root.querySelector(`label[for="s-${k}"] .tip`)?.textContent || "").replace(/\s+/g, " ");
    for (const k of ["crude", "rupee", "cpi", "rate_bp", "demand"]) {
      expect(tip(k), k).toMatch(/Illustrative: .+ on its own, everything else unchanged, changes next year’s earnings per share by about [+−-]?\d/);
      expect(tip(k), k).not.toMatch(ADVICE);
    }
    expect(tip("crude")).toContain("Crude 10% higher");
    if (root.querySelector('label[for="s-erp_bp"]')) expect(tip("erp_bp")).toContain("Illustrative: it leaves next year’s profit unchanged");
    expect(tip("crude")).toMatch(/^Crude reaches costs .+\. Illustrative: /);       // the line follows the slider's own text
  });
  it("15-ph2: the search placeholder is short enough for a phone; the document type chips are one scrolling row", () => {
    expect(src("components/OutlookPicker.tsx")).toContain(': "Company or NSE symbol"}');
    const a = css("account.css");
    const ph = block(a, "@media (max-width: 720px)", a.indexOf("task #660 T"));
    expect(ph).toMatch(/\.ipo-bar2 > \.fchips \{[^}]*flex-wrap: nowrap[^}]*overflow-x: auto/);
  });
});

describe("Compare companies", () => {
  const s = src("pages/Compare.tsx");
  it("17-i1 / 17-i2 / 17-i3: measures take the company report's texts; one (i) on the tab bar; one on each Prism part and trend", () => {
    expect(s).toContain('useSection<Ratios>(gsym, "ratios"');
    expect(s).toMatch(/const term = \(k: NumKey, label: string\): Glossary => \{ const g = gq\.data\?\.glossary\?\.\[k\]/);
    expect(s).toContain("<Info g={TABS_HELP(TABS)} />");
    expect(s).toContain("PART_LINE[PART_KEY[x.col]]");
    expect(s).toContain("what: TREND_SAYS[t.col]");
  });
  it("17-ph1: on a phone the tabs, the example pairs and the measure chips are each one scrolling row", () => {
    const t = css("tools.css");
    const ph = block(t, "@media (max-width: 720px)", t.indexOf("task #660 T"));
    for (const sel of [".cmp-tabs", ".cb-pop", ".cmp-pick"]) expect(ph, sel).toContain(sel);
    expect(ph).toMatch(/flex-wrap: nowrap/);
    expect(ph).toMatch(/overflow-x: auto/);
  });
});

describe("Chart builder and Correlation charts", () => {
  it("18-1 / 18-d2: a chart's help is short (what the dots are, how to read them), with no 'provider'", () => {
    const h = helpFor({ x: "pe", y: "roe", ok: true } as never);
    const all = [h.title, h.what, h.read, h.why].filter(Boolean).join(" ");
    expect(all.length).toBeLessThanOrEqual(300);
    expect(all).not.toMatch(/provider/i);
    expect(h.what).toContain("Each dot is a company");
    expect(h.why).toBe("");
    expect(src("components/ChartHelp.tsx")).toMatch(/entry\.why &&/);   // an empty "Why it matters" is not shown
  });
  it("18-g1: a greyed-out Draw or Index to 100 says why, in view", () => {
    expect(drawWhy("", "")).toBe("Pick both measures to draw.");
    expect(drawWhy("pe", "")).toBe("Pick the measure up (Y) to draw.");
    expect(drawWhy("", "roe")).toBe("Pick the measure across (X) to draw.");
    expect(drawWhy("pe", "pe")).toBe("Pick two different measures.");
    expect(drawWhy("pe", "roe")).toBeNull();
    expect(indexWhy("line", true)).toBe("Index to 100 needs amounts, not ratios.");
    expect(indexWhy("scatter", false)).toMatch(/^Index to 100 is for lines over time, not a /);
    expect(indexWhy("line", false)).toBeNull();
  });
  it("18-i1 / 18-i2: each measure in the chart builder has the company report's (i); one (i) after Values / Period change / Index to 100", () => {
    const g = src("pages/GraphStudio.tsx");
    expect(g).toMatch(/const helpOf = \(m: Metric\): Glossary \| null => \{ const g = gq\.data\?\.glossary/);
    expect(g).toContain("<Info g={TF_HELP} />");
    expect(g).toContain("Index to 100 starts every line at 100 so you can compare moves.");
  });
  it("18-ph1 / 18-ph2: phone tap sizes on the chart builder's buttons and the correlation page's two summaries", () => {
    const gc = css("graphs.css");
    const ph = block(gc, "@media (max-width: 720px)", gc.indexOf("task #660 T"));
    expect(ph).toMatch(/\.gx-seg button \{[^}]*min-height: var\(--ui-ctl-h\)/);
    const ac = css("advcharts.css");
    expect(block(ac, "@media (max-width: 720px)", ac.indexOf("task #660 T"))).toMatch(/summary \{[^}]*min-height: 44px/);
  });
});


describe("Calculators: one button standard (19-3) and the Reverse valuation phone width (upgrade)", () => {
  it("19-3: the buttons that were pills or 28 to 52 px take the control corner and the 44 px control height, in each calculator's own sheet", () => {
    expect(css("eps.css")).toContain(".eps-howto { border-radius: var(--r-ctl); min-height: var(--ui-ctl-h); }");
    expect(css("dcf.css")).toContain(".dcf-hide { border-radius: var(--r-ctl); min-height: var(--ui-ctl-h); }");
    expect(css("dcf-redesign.css")).toContain(".dcx .dcx-acts .dcx-btn, .dcx .dcx-ih .dcx-reset { min-height: var(--ui-ctl-h); }");
    expect(css("sip.css")).toContain(".sip-wrap .sip-more { border-radius: var(--r-ctl); min-height: var(--ui-ctl-h); }");
    expect(css("xirr.css")).toContain(".xir-wrap :is(.xir-acts, .xir-more-rows) button { min-height: var(--ui-ctl-h); }");
    expect(css("risk-ratios.css")).toContain(".rrc-page .rrc-go :is(.rrc-calc, .rrc-clear) { min-height: var(--ui-ctl-h); }");
    expect(css("reverse.css")).toContain(".rv .rv-modes button, .rv .rv-info button { min-height: var(--ui-ctl-h); }");
  });
  it("upgrade: the sensitivity grid's screen-reader words no longer push the phone page 1 px wide", () => {
    expect(css("reverse.css")).toContain(".rv .tw .sr-only { left: 0; top: 0; }");
  });
});

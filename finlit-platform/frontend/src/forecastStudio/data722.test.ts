// Task #722: the Forecast studio's figures come from the site's own answers only (GET /api/forecast and POST /api/outlook), never from the design pack's
// demo model; EPS is in them; every blank says why; the words describe and never advise; the page's CSS cannot reach another page.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { Forecast2 } from "../lib/forecast2";
import type { Outlook } from "../lib/outlook";
import { PAGE_FAQS } from "../content/pageFaqs";
import { chartGeometry } from "./chart";
import { GATE_POINTS, LEAD, MODES, SHORT_DISCLAIMER, TITLE } from "./content";
import { EXTRA_METHODS, METHOD_INFO, buildStudio, finlitLine, methodValue, ownCases, ownRows, ownWhy, shareDrift, studioCsv } from "./data";
import { cagr, cr, fyShort, fySpan, metricsFor, pc, rupee } from "./format";
import { guessOptions } from "./Panels";
import TCS from "./__fixtures__/fc722-TCS.json";
import BANK from "./__fixtures__/fc722-HDFCBANK.json";
import OREV from "./__fixtures__/ol722-TCS-revenue-mid.json";
import OPROF from "./__fixtures__/ol722-TCS-profit-mid.json";

const tcs = TCS as unknown as Forecast2, bank = BANK as unknown as Forecast2;
const ADVICE = /\b(buy|sell|hold (it|the stock|shares)|target price|price target|best|top pick|multibagger|accumulate|recommend\w*|should invest|will grow)\b/i;
const DIR = join(process.cwd(), "src/forecastStudio");

describe("the studio reads the site's real forecast answer (GET /api/forecast/{symbol})", () => {
  const s = buildStudio(tcs);
  it("reported years are the API's history: revenue, net profit and the filed diluted EPS with its share count", () => {
    const rh = tcs.kinds.revenue.annual.history!, ph = tcs.kinds.profit.annual.history!, eh = tcs.eps!.annual.history!;
    expect(s.history.map((r) => r.y)).toEqual(rh.map((h) => h.period));
    expect(s.history.map((r) => r.rev)).toEqual(rh.map((h) => h.value));
    expect(s.history.map((r) => r.np)).toEqual(ph.map((h) => h.value));
    expect(s.history.map((r) => r.eps)).toEqual(eh.map((h) => h.value));
    expect(s.history.map((r) => r.sh)).toEqual(eh.map((h) => h.shares));
    expect(s.latestFY).toBe("FY26"); expect(s.fyEnd).toBe(3); expect(s.name).toBe("Tata Consultancy Services Ltd");
  });
  it("estimates are the API's points for 1 to 5 years ahead, with EPS in every year and the measured ranges where given", () => {
    const rp = tcs.kinds.revenue.annual.points!, pp = tcs.kinds.profit.annual.points!, ep = tcs.eps!.annual.points!;
    expect(s.est.map((r) => r.y)).toEqual(["FY27", "FY28", "FY29", "FY30", "FY31"]);
    s.est.forEach((r, i) => {
      expect(r.rev).toBe(rp[i].value); expect(r.np).toBe(pp[i].value); expect(r.eps).toBe(ep[i].value);
      expect(r.eps).not.toBeNull();
      expect(r.epsLo).toBe(ep[i].lo); expect(r.epsHi).toBe(ep[i].hi); expect(r.revLo).toBe(rp[i].lo);
      if (ep[i].lo == null) expect(r.epsWhy).toBe(ep[i].rangeReason);
      expect(r.sh).toBe(tcs.eps!.annual.shares!.value);
      expect(r.eps!).toBeCloseTo(pp[i].value! / tcs.eps!.annual.shares!.value, 1);   // EPS = the profit estimate / the latest diluted shares
    });
    expect(s.why).toEqual({ rev: null, np: null, eps: null });
  });
  it("is not the pack's demo model: no sample company, no pack-only method names, no hard-coded figures", () => {
    const code = readdirSync(DIR).filter((f) => /\.(ts|tsx)$/.test(f) && !f.includes(".test.")).map((f) => readFileSync(join(DIR, f), "utf8")).join("\n");
    expect(code).not.toMatch(/sample-company|Sample company|createModel|WEIGHTS\s*=|ARIMA|Sector pull|Bayesian shrinkage|sectorGrowth|ownersShare\b|63\.65|75\.91|93,?095/);
    expect(code).toMatch(/useForecast\(sym/); expect(code).toMatch(/useOutlook\(sym/);
  });
  it("a bank or lender: revenue is total income, and the page says so", () => {
    const b = buildStudio(bank);
    expect(b.isLender).toBe(true);
    expect(metricsFor(true).rev.what).toMatch(/Total income/);
    expect(b.est.length).toBe(5); expect(b.est[0].eps).toBe(bank.eps!.annual.points![0].value);
  });
});

describe("the five methods side by side are the site's own", () => {
  const s = buildStudio(tcs);
  it("the four tested yearly methods give their own API estimates, and the ones inside the shown estimate are marked", () => {
    expect(s.methods.map((m) => m.key)).toEqual(["naive", "drift", "damped_trend", "theta"]);
    const api = tcs.kinds.revenue.annual.methods!;
    for (const m of s.methods) expect(m.values.rev).toEqual(api.find((x) => x.key === m.key)!.values);
    expect(s.methods.map((m) => m.inEstimate.rev)).toEqual([false, true, true, true]);
    expect(s.methods.map((m) => m.inEstimate.np)).toEqual([false, false, false, false]);   // net profit is revenue x margin: none of the four lines on its own
    expect(methodValue(s.methods[1], "eps", 1)).toBe(tcs.eps!.annual.methods![1].values![0]);
  });
  it("the fifth is the FinLit growth model from /api/outlook, its EPS from the same share count", () => {
    const f = finlitLine(s, OREV as unknown as Outlook, OPROF as unknown as Outlook, 3, false);
    const ry = (OREV as unknown as Outlook).forecast.years, py = (OPROF as unknown as Outlook).forecast.years;
    expect(f.key).toBe("finlit"); expect(f.label).toBe("FinLit growth model");
    expect(f.values.rev).toEqual(ry.map((y) => y.valueCr));
    expect(f.values.np).toEqual(py.map((y) => y.valueCr));
    expect(f.values.eps[0]!).toBeCloseTo(py[0].valueCr / tcs.eps!.annual.shares!.value, 6);
    expect(finlitLine(s, null, null, 3, false).reason).toMatch(/not loaded/);
    expect(finlitLine(s, OREV as unknown as Outlook, OPROF as unknown as Outlook, 3, true).label).toBe("FinLit growth model (your rates)");
  });
  it("names the eight background methods (five lines and three more parts, with the net profit rule of known issue cz)", () => {
    expect(Object.keys(METHOD_INFO).length + EXTRA_METHODS.length).toBe(8);
    expect(EXTRA_METHODS[0].full).toBe("Revenue estimate x recent net margin");
  });
});

describe("your assumptions, line by line", () => {
  const s = buildStudio(tcs);
  it("Middle starts from the tested first year and the company's own share change; Lower and Higher move as the scenario planner's cases", () => {
    const c = ownCases(s)!, last = s.history[s.history.length - 1], e = s.est[0];
    expect(c.mid.g).toBeCloseTo(e.rev! / last.rev! - 1, 10); expect(c.mid.m).toBeCloseTo(e.np! / e.rev!, 10);
    expect(c.mid.s).toBeCloseTo(shareDrift(s)!, 10);
    expect(c.low.g).toBeCloseTo(c.mid.g - 0.05, 10); expect(c.high.m).toBeCloseTo(c.mid.m + 0.01, 10);
    expect(ownWhy(s)).toBeNull();
  });
  it("works every year from the latest reported one: revenue x (1 + g), profit = revenue x margin, EPS = profit / shares; no range", () => {
    const last = s.history[s.history.length - 1];
    const r = ownRows(s, { g: 0.1, m: 0.2, s: -0.01 }, 2);
    expect(r[1].rev!).toBeCloseTo(last.rev! * 1.1 * 1.1, 6); expect(r[1].np!).toBeCloseTo(r[1].rev! * 0.2, 6);
    expect(r[1].sh!).toBeCloseTo(last.sh! * 0.99 * 0.99, 6); expect(r[1].eps!).toBeCloseTo(r[1].np! / r[1].sh!, 6);
    expect(r[0].epsLo).toBeNull(); expect(r[0].epsWhy).toMatch(/No range for your own assumptions/);
  });
});

describe("every blank says why", () => {
  it("an answer without EPS (an older server) or without a profit estimate names the reason", () => {
    const old = structuredClone(tcs); delete (old as { eps?: unknown }).eps;
    expect(buildStudio(old).why.eps).toBe("EPS estimates are not in this answer yet.");
    const np = structuredClone(tcs); np.kinds.profit.annual = { available: false, reason: "Needs at least 4 years reported one after another." };
    np.eps!.annual = { available: false, reason: "No EPS estimate, because there is no net profit estimate: Needs at least 4 years reported one after another." };
    const s = buildStudio(np);
    expect(s.why.np).toMatch(/Needs at least 4 years/); expect(s.why.eps).toMatch(/^No EPS estimate/);
    expect(s.est.every((r) => r.np == null && r.eps == null)).toBe(true);
  });
  it("Your assumptions say why they cannot start", () => {
    const s = buildStudio(tcs); s.history[s.history.length - 1].rev = null;
    expect(ownCases(s)).toBeNull(); expect(ownWhy(s)).toMatch(/latest reported revenue/);
  });
});

describe("the chart keeps the site's range rules", () => {
  const s = buildStudio(tcs);
  const g = chartGeometry({ history: s.history, rows: s.est, metric: "eps", short: metricsFor(false).eps.short, methods: s.methods, showAll: false, hoverMethod: null });
  it("the band covers only the estimates that have a range, and stops at the first without one", () => {
    const withRange = s.est.findIndex((r) => r.epsLo == null);
    const pts = g.band ? g.band.split(" ").length : 0;
    expect(pts).toBe(withRange < 0 ? 1 + 2 * s.est.length : withRange === 0 ? 0 : 1 + 2 * withRange);
  });
  it("the axis is set by the figures, never by a wide range: a clipped range is named for the note under the chart", () => {
    const top = Math.max(...[...s.history, ...s.est].map((r) => r.eps ?? 0));
    const spread = top - Math.min(...[...s.history, ...s.est].map((r) => r.eps ?? Infinity));
    const max = Number(g.grid[4].label.replace(/[₹,]/g, ""));
    expect(max).toBeLessThanOrEqual(top + spread * 0.35 * 1.08 + spread * 0.2 + 1);
    const wide = structuredClone(s.est); wide[0].epsHi = 50 * (wide[0].eps as number);
    const g2 = chartGeometry({ history: s.history, rows: wide, metric: "eps", short: (v) => String(v), methods: [], showAll: false, hoverMethod: null });
    expect(g2.clipped).toContain("FY27");
  });
  it("draws all five method lines in the side-by-side view and one line for a hovered method", () => {
    const m = [...s.methods, finlitLine(s, OREV as unknown as Outlook, OPROF as unknown as Outlook, 5, false)];
    expect(chartGeometry({ history: s.history, rows: s.est.slice(0, 3), metric: "rev", short: String, methods: m, showAll: true, hoverMethod: null }).lines.length).toBe(5);
    expect(chartGeometry({ history: s.history, rows: s.est.slice(0, 3), metric: "rev", short: String, methods: m, showAll: false, hoverMethod: "drift" }).single).toBeTruthy();
  });
});

describe("formats", () => {
  it("financial-year spans follow the company's year end (March by default)", () => {
    expect(fySpan("FY29")).toBe("Apr 2028 – Mar 2029"); expect(fyShort("FY29")).toBe("Apr ’28–Mar ’29");
    expect(fySpan("FY29", 12)).toBe("Jan 2029 – Dec 2029"); expect(fySpan("FY29", 6)).toBe("Jul 2028 – Jun 2029");
  });
  it("rupees keep a loss's sign, a missing figure is a dash, and no yearly rate is made across a loss", () => {
    expect(cr(-1234.4)).toBe("−₹1,234 Cr"); expect(rupee(null)).toBe("—"); expect(pc(0.087)).toBe("+8.7%");
    expect(cagr(-5, 10, 2)).toBeNull(); expect(cagr(100, 121, 2)).toBeCloseTo(0.1, 10);
  });
  it("the guess list scales its step to the company's EPS (about 30 options)", () => {
    const a = guessOptions(63.65, 75.91, 68.35, 84.31), b = guessOptions(2500, 2600, 2300, 3100);
    expect(a.step).toBe(2.5); expect(b.step).toBeGreaterThanOrEqual(25);
    for (const o of [a, b]) expect(o.values.length).toBeLessThanOrEqual(31);
  });
  it("the CSV carries every year, EPS and the reason for a missing range", () => {
    const s = buildStudio(tcs), csv = studioCsv(s, s.est, "FinLit's tested statistical model");
    expect(csv.split("\n").length).toBe(2 + s.history.length + s.est.length);
    expect(csv).toContain("EPS (Rs)"); expect(csv).toContain("not a prediction or advice");
  });
});

describe("words: describe, never advise; the disclaimer stays", () => {
  it("no advice words in the studio's copy, the FAQ or the method notes", () => {
    const faq = PAGE_FAQS.find((f) => f.id === "profit-and-revenue-outlook")!;
    const text = [TITLE, LEAD, SHORT_DISCLAIMER, ...GATE_POINTS, ...MODES.map((m) => m[1]), ...Object.values(METHOD_INFO).flatMap((m) => [m.label, m.full, m.desc]),
      ...EXTRA_METHODS.flatMap((m) => [m.full, m.desc]), ...faq.items.flatMap((i) => [i.q, i.a]), tcs.eps!.annual.note!, tcs.disclaimer].join(" ");
    expect(text).not.toMatch(ADVICE);
    expect(SHORT_DISCLAIMER).toBe("Estimates from past results, not a prediction or advice. Information only, not investment advice.");
  });
  it("the source files carry no advice words either", () => {
    for (const f of readdirSync(DIR).filter((x) => /\.(tsx?)$/.test(x) && !x.includes(".test."))) {
      const t = readFileSync(join(DIR, f), "utf8").replace(/\/\/.*$/gm, "");
      expect(t.match(ADVICE)?.[0] ?? null, f).toBeNull();
    }
  });
});

describe("the page's CSS reaches no other page", () => {
  const css = readFileSync(join(DIR, "studio.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  it("every rule sits under .fcs (or a theme root followed by .fcs), and every keyframe is fcs-", () => {
    const sels = [...css.matchAll(/([^{}@]+)\{[^{}]*\}/g)].map((m) => m[1].trim()).filter((s) => s && !/^(from|to|\d+%)/.test(s));
    for (const sel of sels) for (const part of sel.split(",").map((x) => x.trim())) expect(part, part).toMatch(/^(:root(:not\(\[data-theme="light"\]\)|\[data-theme="(light|dark)"\])\s+\.fcs|\.fcs\b|:where\(\.fcs\))/);
    for (const k of css.matchAll(/@keyframes\s+([\w-]+)/g)) expect(k[1]).toMatch(/^fcs-/);
  });
  it("the chart's warning and loss colours are set for the site's default and its dark theme, and for its light theme (task #734: the surfaces are the site's own tokens, studio734.test.ts)", () => {
    expect(css).toMatch(/:root:not\(\[data-theme="light"\]\) \.fcs, :root\[data-theme="dark"\] \.fcs \{[^}]*--fcs-warn: #E8B65C;/);
    expect(css).toMatch(/:root\[data-theme="light"\] \.fcs \{[^}]*--fcs-warn: #8F5B07;/);
  });
  it("no other file uses the fcs- prefix, and the page's class names all carry it", () => {
    const tsx = readdirSync(DIR).filter((f) => f.endsWith(".tsx") && !f.includes(".test.")).map((f) => readFileSync(join(DIR, f), "utf8")).join("\n");
    // every word inside a className: a plain string, or the quoted and template parts of an expression (what ${...} adds is itself quoted there)
    const attrs = [...tsx.matchAll(/className=(?:"([^"]*)"|\{((?:[^{}]|\{[^{}]*\})*)\})/g)].map((m) => (m[1] ?? m[2]).replace(/[!=]==\s*"[^"]*"/g, " "));
    const classes = attrs.flatMap((a) => [...a.replace(/\$\{[^}]*\}/g, " ").matchAll(/["'`]([^"'`]*)["'`]|^([^"'`{}]*)$/g)].map((x) => x[1] ?? x[2] ?? ""))
      .flatMap((t) => t.split(/\s+/)).filter((c) => /^[a-z][a-z0-9-]*$/.test(c));
    const shared = new Set(["fcs", "ui-title", "on", "open", "est", "rt", "tl1", "is-hi", "is-bad", "is-na", "cur", "olv", "gate"]);
    expect(classes.filter((c) => !c.startsWith("fcs-") && !shared.has(c))).toEqual([]);
    const others: string[] = [];
    const walk = (d: string) => { for (const e of readdirSync(d, { withFileTypes: true })) { const p = join(d, e.name); if (e.isDirectory()) { if (e.name !== "forecastStudio") walk(p); } else if (/\.(css|tsx?)$/.test(e.name) && !/\.test\./.test(e.name) && /["'. ]fcs-|\.fcs\b/.test(readFileSync(p, "utf8"))) others.push(p); } };
    walk(join(process.cwd(), "src"));
    expect(others).toEqual([]);
  });
  it("respects reduced motion", () => {
    expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\) \{\s*\.fcs \*, \.fcs \*::before, \.fcs \*::after \{ transition: none !important; animation: none !important; \}/);
  });
});

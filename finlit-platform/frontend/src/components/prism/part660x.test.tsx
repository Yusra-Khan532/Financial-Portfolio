// @vitest-environment jsdom
// Task #660 part X (the 13 Dec v2 pack, rows 14-3, 14-i1, 14-i2, 14-i3, 14-if, 14-ph2 and 14-ph4, on the Prism report /prism/<symbol>). The report is
// drawn from the repo's RELIANCE report fixture with the large-cap technical fixture (as task726.test.tsx does); what only a browser can measure
// (rows of chips, table widths) was measured with Playwright and is in the part's report, and the CSS that does it is locked here.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import rel from "../../lib/__fixtures__/prismReliance.json";
import built from "../../lib/__fixtures__/prismTechnicalBuilt.json";
import type { PrismReport } from "../../lib/prism";
import { publicPrism } from "../../lib/prismPublic";
import { parseTechnical } from "../../lib/prismTechnical";
import { BENCH_TIP, SIGNAL_KEYS, cagrTip, signalCount, signalName, signalTip } from "../../lib/prismTips";
import { InfoProvider } from "../Info";

vi.mock("../../lib/auth", async (orig) => {
  const m = await orig<typeof import("../../lib/auth")>();
  const a = () => ({ user: { id: "u", email: "x@example.com", name: "X", role: "investor" }, isAdmin: false, seesAll: true, ready: true, showcase: ["RELIANCE"], plan: "gold", planKey: "platinum", prismReportsPerDay: null, features: [] });
  return { ...m, useAuth: a, useAuthMaybe: a };
});
vi.mock("../../lib/premium", () => ({ useGold: () => true, useSlashFocus: () => undefined, pushRecent: () => undefined, readRecent: () => [] }));
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), useSearchIndex: () => ({ data: undefined }), useQuotesFor: () => ({ data: undefined }) }));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ has: () => true, upgrade: () => undefined }), TIER: { gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));

import { PrismReportView } from "./ReportView";
import { HistoryTables, QUARTERS_SHOWN } from "./pzr/History";

afterEach(cleanup);
const css = readFileSync(join(__dirname, "../../styles/prism660x.css"), "utf8");
const TECH = (built as Record<string, unknown>).largecap_stage4;
// 25 Dec 2026: the report as readers get it, cut to the listed measures and signals (8 and 8), as lib/prism.ts hands it to the page
const R = publicPrism({ ...(rel as unknown as PrismReport), technicalAssessment: TECH } as unknown as PrismReport);
const report = () => render(<MemoryRouter><InfoProvider><PrismReportView report={R} actions={{ onRecalculate: () => undefined }} /></InfoProvider></MemoryRouter>);
const sec = (c: HTMLElement) => c.querySelector("#pzr-technical") as HTMLElement;
const showAll = (s: HTMLElement) => { for (const b of [...s.querySelectorAll<HTMLButtonElement>(".pzt-more")]) fireEvent.click(b); };
/** The abbreviations and model words a reader meets in the old signal names. */
const JARGON = /\b(EMA|SMA|MACD|RSI|OBV|ATR|ADX|SFP)\b|squeeze|structure|persistence|migration|rating/i;

describe("14-3: the signals in plain words, with no scoring rules", () => {
  it("every signal of the report is named in plain words by its key (no EMA, MACD, RSI, squeeze, stage...)", () => {
    const { container } = report();
    const s = sec(container); showAll(s);
    const names = [...s.querySelectorAll(".pzt-sg-n b")].map((b) => b.firstChild?.textContent ?? "");
    expect(names).toHaveLength(16);
    for (const n of names) expect(n).not.toMatch(JARGON);
    expect(names).toContain("Short-term averages lined up"); expect(names).toContain("Daily momentum"); expect(names).toContain("Weekly gains against losses");
    expect(names).toContain("Stage of the price cycle");
    for (const old of ["EMA alignment", "Daily MACD", "Daily RSI", "Weekly RSI", "Market stage", "52-week price structure"]) expect(names).not.toContain(old);
  });
  it("every signal the report lists has a plain name in both horizons, and an unknown key falls back to the report's own label", () => {
    const a = parseTechnical(R.technicalAssessment)!;
    for (const f of a.shortTerm.factors) expect(signalName(f.key, "st"), f.key).toBeTruthy();
    for (const f of a.longTerm.factors) expect(signalName(f.key, "lt"), f.key).toBeTruthy();
    for (const h of ["st", "lt"] as const) for (const k of SIGNAL_KEYS[h]) expect(signalName(k, h)!).not.toMatch(JARGON);
    expect(signalName("a_new_signal", "st")).toBeNull();
  });
  it("the page says whether every signal was worked out, never how many there are; the tab chip counts the signals listed (25 Dec 2026)", () => {
    const { container } = report();
    const s = sec(container);
    expect([...s.querySelectorAll(".pzt-col h5 small")].map((e) => e.textContent)).toEqual(["All available", "All available"]);
    expect([...s.querySelectorAll(".pcx-sg")].map((e) => e.textContent)).toEqual(["All signals available", "All signals available"]);
    const tab = [...s.querySelectorAll("[role=tab]")].find((t) => t.textContent!.includes("Main signals"))!;
    expect(tab.querySelector(".ct-sc")!.textContent).toBe("16");
    showAll(s); expect(s.querySelectorAll(".pzt-sg")).toHaveLength(16);
    expect(signalCount({ availableCount: 12, requiredCount: 14 })).toBe("Some signals missing");
  });
  it("no threshold, weight, point or setting is shown: each signal says what it means in plain words (25 Dec 2026)", () => {
    const { container } = report();
    const s = sec(container); showAll(s);
    const t = s.textContent!;
    expect(t).not.toMatch(/\d(\.\d+)? times their/); expect(t).not.toContain("RSI (14)"); expect(t).not.toMatch(/\bweights?\b|\d+ points?\b/i);
    for (const n of [...s.querySelectorAll(".pzt-sg-n small")]) expect(n.textContent, n.textContent!).not.toMatch(/\b(EMA|SMA|MACD|RSI|OBV|ATR|ADX)\b|\bsessions\b/);
    expect(s.querySelectorAll(".pzr-lock")).toHaveLength(2);      // one under each horizon: more is counted than listed
  });
});

describe("14-i1: one plain i on every technical signal", () => {
  it("each of the signal rows has the shared i, named after the signal, opening one short line with no threshold", () => {
    const { container } = report();
    const s = sec(container); showAll(s);
    const rows = [...s.querySelectorAll(".pzt-sg")];
    expect(rows.length).toBe(16);
    for (const r of rows) {
      const i = r.querySelector("button.info")!;
      expect(i, r.textContent!).toBeTruthy();
      expect(i.getAttribute("aria-label")).toBe(`What is ${r.querySelector(".pzt-sg-n b")!.firstChild!.textContent}?`);
    }
    fireEvent.click(rows[0].querySelector("button.info")!);
    expect(document.querySelector(".pop")!.textContent).toContain("short-term average prices are stacked in order");
  });
  it("every line is short and has no number (no thresholds), and describes without advice", () => {
    for (const h of ["st", "lt"] as const) for (const k of SIGNAL_KEYS[h]) {
      const g = signalTip(k, h)!;
      expect(g.what!.length, k).toBeLessThanOrEqual(160);
      expect(g.what!.replace(/52 weeks/g, ""), k).not.toMatch(/\d/);   // "52 weeks" is the range's name, not a cut-off
      expect(g.what, k).not.toMatch(/\b(buy|sell|hold|target|best)\b/i);
    }
    expect(signalTip("rs_rating", "lt")!.what).toContain("How the share has done against its Nifty index over the past year");
  });
});

describe("14-i2: the five-year growth rates have an i", () => {
  it("Revenue CAGR (5-year) and Profit CAGR (5-year) carry the shared i: 'Average yearly growth over five years.'", () => {
    const { container } = report();
    const rows = [...container.querySelectorAll(".pzr-fr")].filter((r) => /CAGR/.test(r.querySelector(".pzr-fr-n b")!.textContent!));
    expect(rows).toHaveLength(2);
    for (const r of rows) expect(r.querySelector("button.info")!.getAttribute("aria-label")).toMatch(/^What is (Revenue|Profit) CAGR \(5-year\)\?$/);
    fireEvent.click(rows[0].querySelector("button.info")!);
    expect(document.querySelector(".pop")!.textContent).toContain("Average yearly growth over five years.");
    expect(cagrTip("Profit CAGR (3-year)").what).toBe("Average yearly growth over three years.");
    expect(container.querySelectorAll(".pzr-fr button.info")).toHaveLength(2);   // only those two factor rows
  });
});

describe("14-i3: the sector benchmark has an i", () => {
  it("the 'Sector benchmark' heading of the valuation multiples carries the shared i: the middle value for companies in the same sector", () => {
    const { container } = report();
    const th = [...container.querySelectorAll(".pzr-kr-v th")].find((e) => e.textContent!.startsWith("Sector benchmark"))!;
    expect(th.querySelector("button.info")!.getAttribute("aria-label")).toBe("What is Sector benchmark?");
    fireEvent.click(th.querySelector("button.info")!);
    expect(document.querySelector(".pop")!.textContent).toContain("The middle value for companies in the same sector, to compare against.");
    expect(BENCH_TIP.peers.what).toContain("middle value");
  });
});

describe("14-if: Trend alignment has one i on the page", () => {
  it("the score card keeps its Trend alignment i; 02's repeat of the card shows the card without it", () => {
    const { container } = report();
    const labels = [...container.querySelectorAll(".pcx-ak")];
    expect(labels).toHaveLength(2);
    expect(labels.filter((l) => l.querySelector("button.info"))).toHaveLength(1);
    expect(container.querySelector("#prism .pcx-ak button.info")).toBeTruthy();
    expect(container.querySelector(".pzt-clone .pcx-ak button.info")).toBeNull();
    expect(container.querySelector(".pzt-clone .pcx-ak")!.textContent).toBe("Trend alignment");
  });
});

describe("14-ph2: the signal filter chips on a phone", () => {
  it("one row that slides sideways (no wrapping), scoped to the report's signal filter", () => {
    const m = /@media \(max-width: 860px\) \{([\s\S]*?)\n\}/.exec(css)![1];
    expect(m).toMatch(/\.pzr-rep \.pzt-sigs \.pzr-chipsrow \{ flex-wrap: nowrap; overflow-x: auto;/);
    expect(m).toMatch(/\.pzr-rep \.pzt-sigs \.pzr-chipsrow > \* \{ flex: none; \}/);
    for (const rule of css.match(/^[^@/\s}][^{]*\{/gm) ?? []) expect(rule.trim()).toMatch(/^\.pzr-rep /);
    const { container } = report();
    expect(container.querySelectorAll(".pzt-sigs .pzr-chipsrow > button")).toHaveLength(5);
  });
});

describe("14-ph4: Quarterly results on a phone", () => {
  const H = (rel as unknown as PrismReport).financialHistory!;
  it(`shows the latest ${QUARTERS_SHOWN} quarters first, with "Show all 14 quarters"; the earlier ones are hidden by CSS only, at 480 px and narrower`, () => {
    const { container } = render(<HistoryTables part="quarterly" history={H} income="Sales" />);
    const box = container.querySelector(".pzr-htab")!;
    expect(box.className).toContain("pzx-cut"); expect(box.className).not.toContain("pzx-all");
    const t = box.querySelector("table")!;
    for (const tr of [...t.rows]) {
      expect(tr.querySelectorAll(".pzx-old")).toHaveLength(14 - QUARTERS_SHOWN);
      expect([...tr.cells].slice(-QUARTERS_SHOWN).every((c) => !c.classList.contains("pzx-old"))).toBe(true);
    }
    const b = within(box as HTMLElement).getByRole("button", { name: "Show all 14 quarters" });
    expect(b.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(b);
    expect(box.className).toContain("pzx-all"); expect(b.getAttribute("aria-expanded")).toBe("true"); expect(b.textContent).toBe(`Show the latest ${QUARTERS_SHOWN} only`);
    const phone = /@media \(max-width: 480px\) \{([\s\S]*?)\n\}/.exec(css)![1];
    expect(phone).toContain(".pzr-rep .pzx-cut:not(.pzx-all) .pzx-old { display: none; }");
    expect(phone).toMatch(/\.pzr-rep \.pzx-qall \{ display: inline-flex;[^}]*min-height: var\(--ui-ctl-h\)/);
    expect(css).toMatch(/^\.pzr-rep \.pzx-qall \{ display: none; \}/m);   // a wider screen shows every quarter and no button
  });
  it("the annual table (6 years) is not cut", () => {
    const { container } = render(<HistoryTables part="annual" history={H} income="Sales" />);
    expect(container.querySelector(".pzx-cut, .pzx-old, .pzx-qall")).toBeNull();
  });
  it("a table that slides sideways says so: 'Scroll sideways for more →' and a faded right edge, gone at the end of the scroll", () => {
    const sw = Object.getOwnPropertyDescriptor(HTMLElement.prototype, "scrollWidth"), cw = Object.getOwnPropertyDescriptor(HTMLElement.prototype, "clientWidth");
    Object.defineProperty(HTMLElement.prototype, "scrollWidth", { configurable: true, get() { return this.classList?.contains("pzr-tw") ? 1347 : 0; } });
    Object.defineProperty(HTMLElement.prototype, "clientWidth", { configurable: true, get() { return this.classList?.contains("pzr-tw") ? 347 : 0; } });
    // a real scroller stops at its end; jsdom takes any number
    try {
      const { container } = render(<HistoryTables part="quarterly" history={H} income="Sales" />);
      const tw = container.querySelector(".pzr-tw") as HTMLElement;
      // 25 Dec 2026: the columns run oldest to newest, so it opens at the newest figures and says the older ones are to the left
      expect(tw.scrollLeft).toBe(1347); expect(tw.className).not.toContain("pzx-more");
      expect(container.querySelector(".pzx-hint")!.textContent).toBe("← Scroll sideways for the older ones");
      act(() => { tw.scrollLeft = 0; fireEvent.scroll(tw); });
      expect(tw.className).toContain("pzx-more");
      expect(container.querySelector(".pzx-hint")!.textContent).toBe("Scroll sideways for more →");
      act(() => { tw.scrollLeft = 1000; fireEvent.scroll(tw); });
      expect(tw.className).not.toContain("pzx-more"); expect(container.querySelector(".pzx-hint")!.textContent).toMatch(/older ones/);
      expect(css).toMatch(/\.pzr-rep \.pzr-tw\.pzx-more \{[^}]*mask-image: linear-gradient\(to right/);
    } finally {
      if (sw) Object.defineProperty(HTMLElement.prototype, "scrollWidth", sw);
      if (cw) Object.defineProperty(HTMLElement.prototype, "clientWidth", cw);
    }
  });
});

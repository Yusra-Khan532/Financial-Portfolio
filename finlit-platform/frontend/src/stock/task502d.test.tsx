// @vitest-environment jsdom
// Task #502, the team's dev pack 44 of 2 Dec 2026, Part D (design review), the D-style items: one primary button style on dark (R7), plan labels only
// where something is locked and one upsell per section as a one-line link (R8), one page-level Consolidated/Quarterly setting for 05 and 06 (R9), plain tabs
// (R10, B5), neutral status cards with a pill and a 3px edge (R16), gold for one key card per section (R17, B4), meanings on the ratio name (R18), and the
// edges, dividers and corners (B1, B2, B3, B6, B7). Each test would have failed on the page before the change.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { HowToRead, InfoProvider, InfoTerm } from "../components/Info";
import { LockTier, OpenAccess } from "../components/Gate";
import { resetReportView, useReportBasis, useReportPeriod } from "../lib/reportView";

const src = (f: string) => readFileSync(join(__dirname, "..", f), "utf8");
const css = src("styles/task502d.css");
const tokens = src("styles/ui-tokens.css");
// every rule (selector list and body) of the sheet, comments removed
const bare = css.replace(/\/\*[\s\S]*?\*\//g, "");
const rules = [...bare.matchAll(/([^{}]+)\{([^}]*)\}/g)].map((m) => ({ sel: m[1].trim(), body: m[2] }));
// a selector list split at its top-level commas (not the commas inside :is(...) or :not(...))
const parts = (sel: string) => { const out: string[] = []; let d = 0, cur = ""; for (const ch of sel) { if (ch === "(") d++; if (ch === ")") d--; if (ch === "," && d === 0) { out.push(cur.trim()); cur = ""; } else cur += ch; } out.push(cur.trim()); return out.filter(Boolean); };
const rule = (needle: string) => rules.find((r) => r.sel.includes(needle))?.body ?? "";

afterEach(() => { cleanup(); resetReportView(); });

describe("the sheet stays on the company report", () => {
  it("every rule that restyles an existing part is under .co-report; only the four new parts (their own new classes) are not", () => {
    const own = /^(\.up-line|\.info-term|\.how-read|#aiq \.aiq-lock1)/;
    for (const r of rules) for (const s of parts(r.sel)) {
      if (own.test(s)) continue;
      expect(s, s).toMatch(/\.co-report/);
    }
  });
  it("colours, the status edge and the control corner are tokens (raw values only in ui-tokens.css)", () => {
    expect(bare).not.toMatch(/#[0-9a-f]{3,8}\b|rgba?\(/i);
    expect(tokens).toMatch(/--ui-ds-edge:\s*3px/);
    expect(tokens).toMatch(/--ui-ds-r-ctl:\s*8px/);
    expect(tokens).toMatch(/\[data-theme="light"\]\s*\{\s*--ui-ds-box:\s*#CEC1A4/);
    expect(src("stock/StockPage.tsx")).toContain('import "../styles/task502d.css";');
  });
});

describe("R7 · One primary button style on dark: gold", () => {
  it("the report's primary button colour is gold in dark (16 Open filings, 17 Join the discussion took the mint --btn-bg)", () => {
    const b = rules.find((r) => r.sel === ':root[data-theme="dark"] .co-report' && r.body.includes("--btn-bg"))?.body ?? "";
    expect(b).toMatch(/--btn-bg:\s*var\(--gold\)/);
    expect(b).toMatch(/--btn-fg:\s*var\(--s1\)/);
  });
});

describe("R8 · Plan labels only where something is locked; one upsell per section, as a one-line link", () => {
  const chip = (open: boolean) => render(<OpenAccess.Provider value={open}><LockTier tier="gold" /></OpenAccess.Provider>).container;
  it("the free example company (everything open) shows no plan label; a visitor elsewhere sees it", () => {
    expect(chip(true).querySelector(".tier")).toBeNull();
    cleanup();
    expect(chip(false).querySelector(".tier.gold")?.textContent).toBe("Gold");
  });
  it("every plan label in the report's sections goes through LockTier", () => {
    for (const f of ["stock/Sections.tsx", "stock/Sections3.tsx", "stock/RevenueCash.tsx", "stock/EarningsCash.tsx"]) expect(src(f), f).not.toMatch(/<TierChip /);
  });
  it("03: 'More indicators' is a one-line link, not a Gold pill; 04: the industry lock is one line with its link, not a full-row box", () => {
    const s3 = src("stock/Sections.tsx");
    expect(s3).not.toContain('className="tier gold" style={{ cursor: "pointer" }}');
    expect(s3).toContain('className="up-line"');
    const ic = src("stock/IndustryCard.tsx");
    expect(ic).not.toContain("<LockedBlock");
    expect(ic).toContain('className="aiq-lock1"');
    expect(rule(".up-line {").length + css.indexOf(".up-line {")).toBeGreaterThan(0);
  });
});

describe("R9 · One Consolidated/Standalone and Quarterly/Yearly setting that 05 and 06 both follow", () => {
  it("a change from one section is the other's: one store, per company for the accounts", () => {
    const a = renderHook(() => ({ p: useReportPeriod(), b: useReportBasis("ABB") }));
    const b = renderHook(() => ({ p: useReportPeriod(), b: useReportBasis("abb"), other: useReportBasis("TCS") }));
    expect(a.result.current.p[0]).toBe("a");   // yearly until the reader picks
    act(() => a.result.current.p[1]("q"));
    expect(b.result.current.p[0]).toBe("q");
    act(() => b.result.current.b[1]("standalone"));
    expect(a.result.current.b[0]).toBe("standalone");
    expect(b.result.current.other[0]).toBeNull();   // another company keeps its own accounts
  });
  it("05 Financials and 06 Trends both read and set the shared store, not a state of their own", () => {
    const fin = src("stock/Sections.tsx"), tr = src("stock/Sections4.tsx");
    for (const s of [fin, tr]) { expect(s).toContain("useReportBasis(sym)"); expect(s).toContain("useReportPeriod()"); }
    expect(fin).not.toMatch(/useState<\{ sym: string; b: Basis \} \| null>/);
    expect(tr).not.toMatch(/useState<\{ sym: string; b: Basis \} \| null>/);
    expect(tr).not.toContain("MODE_KEY");
  });
});

describe("R10 / B5 · Plain tabs", () => {
  it("no 5px left bar, no '⇆ N views · See N more', no numbers; the chosen tab has its fill and a 2px gold underline", () => {
    expect(rule(".co-report :is(.ctabs, .ctabs.ct-highlighted, .own-yr2)")).toMatch(/border-left-width:\s*1\.5px/);
    expect(rule(".co-report .ctabs :is(.ctabs-ic, .ctabs-hint, .ct-more, .ct-n)")).toMatch(/display:\s*none/);
    expect(rule(".co-report .ctabs:not(.ct-key) .ctabs-h")).toMatch(/display:\s*none/);
    const sel = rule('.co-report .ct-list button[aria-selected="true"]');
    expect(sel).toMatch(/background:\s*var\(--s2\)/);
    expect(sel).toMatch(/box-shadow:\s*inset 0 -2px 0 var\(--gold\)/);
  });
});

describe("R16 · Neutral card, a status pill and a 3px coloured left edge", () => {
  it("Prism component cards, Six checks rows and 10's flag rows: no colour fill, a 3px edge in the status colour", () => {
    for (const [k, v] of [[".pcx-card:not(.band-na)", "--pc"], [".ec-checks > li > details", "--ic"], [".ec .ins.ec-c", "--ic"]]) {
      const b = rule(`.co-report ${k}`);
      expect(b, k).toMatch(new RegExp(`border-left:\\s*var\\(--ui-ds-edge\\) solid var\\(${v}\\)`));
      expect(b, k).not.toMatch(/gradient/);
    }
    expect(rule(".co-report .ec .ins.ec-c .ins-tag")).toMatch(/border-radius:\s*var\(--ui-r-pill\)/);
  });
});

describe("R17 / B4 · Gold for one key card per section", () => {
  it("only cards marked acc-key keep the gold top line; one key card per section", () => {
    expect(rule(".co-report .card.acc:not(.acc-key)")).toMatch(/border-top:\s*1px solid var\(--ui-ds-card-edge\)/);
    const all = ["stock/Sections.tsx", "stock/Sections2.tsx", "stock/Sections3.tsx", "stock/Sections4.tsx", "stock/KeyFindings.tsx", "stock/Leadership.tsx", "stock/NewsSection.tsx"].map(src).join("\n");
    // 01, 02, 03, 04, 05 (its loading and its shown state), 07, 08, 11, 14, 16
    expect(all.match(/acc acc-key/g)?.length).toBe(12);
    expect(src("stock/Sections3.tsx")).not.toContain("card acc acc-key hover-lift rg");   // the ratio group cards are not key cards
  });
});

describe("R18 · Meaning on hover or tap of the ratio name", () => {
  const g = { label: "Return on equity", what: "Profit for each ₹100 of shareholders' money." } as never;
  it("the name is a button that opens the same explanation on hover and on keyboard focus", () => {
    render(<InfoProvider><p>The <InfoTerm g={g}>ROE</InfoTerm> moved.</p></InfoProvider>);
    const b = screen.getByRole("button", { name: "ROE: what it means" });
    fireEvent.mouseEnter(b);
    expect(document.querySelector(".pop")!.textContent).toContain("Profit for each ₹100");
    fireEvent.focus(b);
    expect((document.querySelector(".pop") as HTMLElement).hidden).toBe(false);
  });
  it("a name without an explanation stays plain text", () => {
    render(<InfoProvider><InfoTerm g={null}>Revenue</InfoTerm></InfoProvider>);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByText("Revenue")).toBeTruthy();
  });
  it("05's rows and 08's ratios carry no i buttons; their names explain; each section says so once", () => {
    const s5 = src("stock/Sections.tsx") + src("stock/Statements.tsx"), s8 = src("stock/Sections3.tsx");
    expect(s5).toContain("<InfoTerm g={INFO[kind][k]}>");
    expect(s5).not.toContain("<Info g={INFO");
    expect(s8).not.toMatch(/<Info g=/);
    expect(s8).toContain("Point at or tap a ratio's name for what it means");
    expect(s5).toContain("Point at or tap a row's name for what it means");
    // task #725 (change 22): "How to read this" is the heading's link at the end of the description line (the `how` prop), once in each section
    expect(s5.match(/ how=\{/g)).toHaveLength(1);
    expect(s8.match(/ how=\{/g)).toHaveLength(1);
  });
  it("one How to read this: a native disclosure the keyboard and a screen reader reach, closed until opened", () => {
    render(<HowToRead><p>Each row is a line from the filings.</p></HowToRead>);
    const d = document.querySelector("details.how-read") as HTMLDetailsElement;
    const sum = d.querySelector("summary")!;
    expect(sum.textContent).toBe("How to read this");
    expect(d.open).toBe(false);
    fireEvent.click(sum);
    expect(d.open).toBe(true);
    expect(screen.getByText("Each row is a line from the filings.")).toBeTruthy();
  });
});

describe("B1, B2, B3, B6, B7 · Edges, dividers and corners", () => {
  it("B1/B2 light: boxes on the page take #CEC1A4 (the near-black --frame too); tiles inside keep --border", () => {
    expect(rule(':root[data-theme="light"] .co-report')).toMatch(/--frame:\s*var\(--ui-ds-box\)/);
    const b1 = rules.find((r) => r.sel.startsWith(':root:root[data-theme="light"] .co-report :is(.card'))!;
    expect(b1.body).toMatch(/border-color:\s*var\(--ui-ds-box\)/);
    expect(b1.sel).toContain(".qt:not(.hl)");
    expect(b1.sel).toContain(":not(.card *, .dp-deep *, .payouts *, svg *)");
  });
  it("B3: every status edge is 3px on the left (the 6px top of the earnings tiles and 04's rows becomes a 3px left edge)", () => {
    expect(rule(".co-report :is(.ins, .fcst")).toMatch(/border-left-width:\s*var\(--ui-ds-edge\)/);
    expect(rule(".co-report .ec-tile.s")).toMatch(/border-left:\s*var\(--ui-ds-edge\) solid/);
    expect(rule(".co-report .kq2 details")).toMatch(/border-left:\s*var\(--ui-ds-edge\) solid var\(--ac\)/);
    expect(rule(".co-report .mtr::before")).toMatch(/width:\s*var\(--ui-ds-edge\)/);
  });
  it("B6: one divider colour per theme for the card header lines", () => {
    expect(rule(".co-report .card-h")).toMatch(/border-bottom-color:\s*var\(--border\)/);
  });
  it("B7: 8px controls (01's fact tile went with task #532, dev-44c P6)", () => {
    expect(rule(".co-report :is(.ui-btn, .btn, .seg")).toMatch(/--r-ctl:\s*var\(--ui-ds-r-ctl\);\s*border-radius:\s*var\(--r-ctl\)/);
  });
});

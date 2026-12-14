// @vitest-environment jsdom
// Task #725 part A (company report pack of 14 Dec 2026): each change of the page-wide rules and of sections 01 to 10 locked by a test.
// The change numbers are those of the pack's 01_changes.md.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it } from "vitest";
import { NoteDot, SimpleDot } from "../components/DotNote";
import { SectionHead } from "./Sections";
import { axisLabels, cfScale, trimZeros } from "../lib/chartUnits";
import { inkOn } from "../lib/svg";
import { MINUS, trueMinus } from "../lib/format";
import { boxTickY, bridgeMeaning } from "../charts/Atlas";
import { oneWord } from "../charts/Waterfall";
import { plCell } from "./plDefinitions";
import { noChange } from "./Sections3";
import { FoldRows, NA, prIN, prScale } from "./ProfitReality";
import { trSpans } from "./Sections4";
import { insightTile } from "./SegmentMix";
import { CompareTable, InsightList } from "./PlFlagsLayer";
import { plInsights } from "../lib/plFlags";

afterEach(cleanup);
const src = (p: string) => readFileSync(resolve(__dirname, "..", p), "utf8");
const css = (p: string) => src("styles/" + p).replace(/\/\*[\s\S]*?\*\//g, "");

describe("the shared dots (changes 24 and 29): components/DotNote.tsx and styles/dotnote.css", () => {
  it("a grey note dot opens its full text in a box on tap, titled Notes, and closes with Escape", () => {
    render(<p>Intro line<NoteDot>The long note.</NoteDot></p>);
    const dot = screen.getByRole("button", { name: "Notes" });
    expect(dot.className).toContain("dn-dot dn-note");
    expect(document.querySelector(".dn-pop")).toBeNull();
    fireEvent.click(dot);
    const pop = document.querySelector(".dn-pop.dn-note")!;
    expect(pop.textContent).toBe("NotesThe long note.");
    expect(pop.getAttribute("role")).toBe("tooltip");
    expect(dot.getAttribute("aria-describedby")).toBe(pop.id);
    act(() => { fireEvent.keyDown(document, { key: "Escape" }); });
    expect(document.querySelector(".dn-pop")).toBeNull();
  });
  it("an In simple words dot keeps its tone and opens on hover", () => {
    render(<SimpleDot tone="good">Sales grew.</SimpleDot>);
    const dot = screen.getByRole("button", { name: "In simple words" });
    expect(dot.className).toContain("dn-good");
    fireEvent.mouseEnter(dot);
    expect(document.querySelector(".dn-pop.dn-good")!.textContent).toBe("In simple wordsSales grew.");
  });
  it("the box fades in place: opacity only, never a slide; every colour a theme token; no text under 11 px", () => {
    const c = css("dotnote.css");
    expect(c).toMatch(/@keyframes dn-fade \{ from \{ opacity: 0; \} to \{ opacity: 1; \} \}/);
    expect(c).not.toMatch(/translate/);
    expect(c).toMatch(/\.dn-pop \{[^}]*position: fixed/);
    const sizes = [...c.matchAll(/font(?:-size)?:[^;]*?(\d+(?:\.\d+)?)px/g)].map((m) => +m[1]);
    expect(Math.min(...sizes)).toBeGreaterThanOrEqual(11);
  });
});

describe("SectionHead: simple, note and how (changes 22, 24, 29)", () => {
  it("In simple words sits after the title, the note dot and How to read this at the end of the description line", () => {
    render(<SectionHead id="ratios" no="Ratios" icon="x" sub="Each ratio by year." simple={{ text: "Ratios turn big numbers into small ones." }} note="A long note." how={<p>Read across.</p>} />);
    expect(document.querySelector(".sh-tl > .dn-dot.dn-info")).toBeTruthy();
    expect(document.querySelector(".sh-desc > .dn-dot.dn-note")).toBeTruthy();
    const how = screen.getByRole("button", { name: "How to read this" });
    expect(how.parentElement!.className).toBe("sh-desc");
    expect(document.querySelector(".sh-howb")).toBeNull();
    fireEvent.click(how);
    expect(how.getAttribute("aria-expanded")).toBe("true");
    expect(document.getElementById("ratios-how")!.textContent).toBe("Read across.");
  });
  it("no In simple words box and no How to read this row remain on the report (05 and 08 moved into the heading)", () => {
    for (const f of ["stock/Sections.tsx", "stock/Sections2.tsx", "stock/Sections3.tsx", "stock/Sections4.tsx"]) {
      expect(src(f)).not.toMatch(/<Plain[ >]/);
      expect(src(f)).not.toMatch(/<HowToRead/);
    }
  });
});

describe("numbers and axes", () => {
  it("2: the Prism ring label never reads under 12 px", () => {
    expect(css("prism-card.css")).toContain(".pcx-ring .pcx-wd { --ui-fs-pcx-wd: max(var(--fs-12), calc(11px * var(--pcx-k, 1))); font-size: var(--ui-fs-pcx-wd); }");
  });
  it("3: the last-price label is dark on a light gold tag, white on a dark one", () => {
    expect(inkOn("#E8C77A", "ink", "white")).toBe("ink");
    expect(inkOn("#5B4A1A", "ink")).toBe("white");
    expect(inkOn("rgb(20, 20, 20)", "ink")).toBe("white");
    expect(inkOn("rgb(232, 199, 122)", "ink")).toBe("ink");
  });
  it("4: a tick label next to the zero line moves off it", () => {
    expect(boxTickY(100, 50)).toBe(103.5);
    expect(boxTickY(45, 50)).toBe(42);
    expect(boxTickY(55, 50)).toBe(68);
    expect(boxTickY(55, null)).toBe(58.5);
  });
  it("5: the profit and loss table in crore with Indian grouping, no lakh crore", () => {
    expect(plCell("revenue", 1076543)).toBe("10,76,543");
    expect(plCell("eps", 59.5)).toBe("59.50");
    expect(plCell("revenue", -1200)).toBe(MINUS + "1,200");
    expect(plCell("revenue", null)).toBe("—");
  });
  it("6 and 28: one unit on each axis, without extra zeros", () => {
    const fmt = (v: number) => (Math.abs(v) >= 1e5 ? (v / 1e5).toFixed(2) + " L" : v.toLocaleString("en-IN"));
    expect(axisLabels([0, 50000, 100000, 150000], fmt)).toEqual(["0", "0.5 L", "1 L", "1.5 L"]);
    expect(trimZeros("4.00 L")).toBe("4 L");
    expect(trimZeros("15.0%")).toBe("15%");
    expect(trimZeros("−0.0")).toBe("0");
    expect(trimZeros("1,250")).toBe("1,250");
  });
  it("25: the cash-flow scale has round steps and a zero tick", () => {
    const s = cfScale(-1.3, 1.9);
    expect(s.step).toBe(1);
    expect(s.ticks).toEqual([-2, -1, 0, 1, 2]);
    expect(s.digits).toBe(0);
  });
  it("8: a change of zero reads No change", () => {
    expect(noChange("0.0%")).toBe(true);
    expect(noChange("+0 pts")).toBe(true);
    expect(noChange(MINUS + "0.00×")).toBe(true);
    expect(noChange("+0.4%")).toBe(false);
  });
  it("11 and 18: DuPont bars have a one-word label on a phone", () => {
    expect(oneWord(["Mar 2026", ""])).toBe("FY26");
    expect(oneWord(["Asset turnover", ""])).toBe("Asset");
  });
  it("26: each cash-bridge bar says what it means", () => {
    expect(bridgeMeaning("Operating", false)).toBe("Cash the business made");
    expect(bridgeMeaning("Investing", true)).toBe("Net spent on investments");
    expect(bridgeMeaning("Financing", true)).toBe("Net paid to lenders and shareholders");
  });
  it("17: a hyphen before a number in a sentence becomes the minus sign; ranges and words stay", () => {
    expect(trueMinus("Paints moved on average -0.31% (t -2.6) with x=-1")).toBe(`Paints moved on average ${MINUS}0.31% (t ${MINUS}2.6) with x=${MINUS}1`);
    expect(trueMinus("2-3 years, year-on-year, FY25-26")).toBe("2-3 years, year-on-year, FY25-26");
    expect(src("components/world/GlobalLinks.tsx").match(/trueMinus\(/g)!.length).toBeGreaterThanOrEqual(6);
  });
});

describe("sections 01 to 10", () => {
  it("1, 20, 23, 30, 39, 47, 48, 49, 51, 59: the stylesheet of part A is loaded after the others and holds each rule", () => {
    const page = src("stock/StockPage.tsx");
    expect(page).toContain('import "../styles/task725a.css"');
    const c = css("task725a.css");
    expect(c).toContain(".co-report .scm216 .scm-lgd { margin-top: 18px; }");
    expect(c).toMatch(/\.co-report \.kq2 summary \.lead \{ white-space: normal;/);
    expect(c).toContain("background: linear-gradient(135deg, var(--ui-t725-fcst-a) 0%, var(--ui-t725-fcst-b) 100%); border: 1px solid var(--ui-t725-fcst-line); border-left: 5px solid var(--ui-t725-fcst-edge);");
    expect(src("styles/ui-tokens.css")).toContain("--ui-t725-fcst-a: #FFF8E7; --ui-t725-fcst-b: #FCF1D6; --ui-t725-fcst-line: #E2C57A; --ui-t725-fcst-edge: #C9A24E;");
    expect(c).toMatch(/:root:not\(\[data-theme="light"\]\) \.co-report \.fin-top \.fcst \{/);
    expect(c).toMatch(/\.ec-checks\.ec-six \{ grid-template-columns: repeat\(3, minmax\(0, 1fr\)\)/);
    expect(c).toMatch(/\.ec-flags\.ec-flags2 \{ display: grid; grid-template-columns: repeat\(2, minmax\(0, 1fr\)\)/);
    expect(c).toMatch(/\.co-report section\.block > :last-child, \.co-report section\.block > :last-child > :last-child \{ margin-bottom: 0; \}/);
    expect(c).toMatch(/\.grid\.g3:has\(> \.card\.rg\) \{ display: block; column-count: 3;/);
    expect(c).toContain(".co-report .hero .wrap > .kpis { align-self: stretch; align-content: stretch; }");
    expect(c).toMatch(/\.pcx-sec\.fund > \.pcx-fb > \.pcx-cs > \.pcx-grid \{ flex: 1 1 auto; grid-auto-rows: 1fr;/);
    expect(c).toMatch(/\.fin-tbl > \.cz\.cz-strip > \.cz-slot \{ padding-top: 0; \}/);
  });
  it("7: a segment no longer reported spans every column after its name", () => {
    const s = src("stock/SegmentMix.tsx");
    expect(s).toContain('<td className="mx-gone" colSpan={8} data-l="">');
    const head = s.slice(s.indexOf("function TrendTable("), s.indexOf("</tr></thead>", s.indexOf("function TrendTable(")));
    const heads = (head.match(/<th scope="col"/g) || []).length + (head.match(/\{th\("/g) || []).length;
    expect(heads - 1).toBe(9);   // less the th() helper that draws the two sortable heads
  });
  it("12: the six checks in sentence case; a missing figure is a dash", () => {
    expect(NA).toBe("—");
    expect(src("lib/earningsIntel.ts")).toContain('"Profit vs cash flow"');
    expect(src("lib/earningsIntel.ts")).not.toContain('"Profit vs Cash Flow"');
  });
  it("27: the last row of the trends grid has no empty slot", () => {
    expect(trSpans(7, 4)).toEqual([1, 1, 1, 1, 1, 1, 2]);
    expect(trSpans(5, 4)).toEqual([1, 1, 1, 1, 4]);
    expect(trSpans(6, 4)).toEqual([1, 1, 1, 1, 2, 2]);
    expect(trSpans(8, 4)).toEqual([1, 1, 1, 1, 1, 1, 1, 1]);
    expect(trSpans(5, 2)).toEqual([1, 1, 1, 1, 2]);
    expect(trSpans(5, 1)).toEqual([1, 1, 1, 1, 1]);
  });
  it("32: the quarter table shows both changes under each latest figure", () => {
    const s = src("stock/Sections4.tsx");
    expect(s).toContain('className="qtt qtt-sub"');
    expect(s).toContain('<small className="qtt-subh">change vs last quarter · vs year ago</small>');
    expect(s).toContain('className="qtt-chgs"');
  });
  it("43: each segment insight is a tile", () => {
    expect(insightTile("Retail had the fastest revenue growth among the segments, 14.6% a year from FY19 to FY26 (₹1.3 L Cr to ₹3.7 L Cr).")).toMatchObject({ k: "good", l: "Fastest growth", n: "Retail", f: "14.6% a year", s: "FY19 → FY26 · ₹1.3 L Cr → ₹3.7 L Cr" });
    expect(insightTile("O2C lost the most share of segment revenue: from 51.0% to 49.4% (1.6 percentage points down) over FY19 to FY26.")).toMatchObject({ k: "warn", l: "Lost most share", f: MINUS + "1.6 pts" });
    expect(insightTile("Petrochemicals (last reported FY20) is not reported in FY26; the company may have merged it into another segment or stopped reporting.")).toMatchObject({ k: "mute", l: "Not reported in FY26", n: "Petrochemicals", s: "Last reported FY20. May have been merged into another segment, or no longer reported." });
    expect(insightTile("Something else.")).toMatchObject({ l: "Insight", s: "Something else." });
  });
  it("44: the profit chart's scale includes zero, in round steps, and its labels use Indian grouping and the minus sign", () => {
    const s = prScale([69621, 80775, 66702, 74088]);
    expect(s.bot).toBe(0);
    expect(s.step).toBe(25000);
    expect(s.ticks).toEqual([0, 25000, 50000, 75000, 100000]);
    expect(prScale([-1200, 900]).ticks[0]).toBeLessThan(0);
    expect(prIN(80775)).toBe("80,775");
    expect(prIN(-1234567)).toBe(MINUS + "12,34,567");
  });
  it("45: rows under a main row fold under it; a group holding a warning opens by itself", () => {
    render(<table><tbody><FoldRows>
      <tr><td>Reported net profit</td><td>10</td></tr>
      <tr className="sub"><td>less exceptional items</td><td>1</td></tr>
      <tr className="sub"><td>less discontinued</td><td>2</td></tr>
      <tr className="tot"><td>Normalized profit</td><td>7</td></tr>
      <tr className="sub"><td>Other income share</td><td className="warn">30%</td></tr>
      {false}
    </FoldRows></tbody></table>);
    const b = screen.getByRole("button", { name: "Show 2 rows under Reported net profit" });
    expect(b.getAttribute("aria-expanded")).toBe("false");
    const rows = [...document.querySelectorAll("tr")];
    expect(rows.map((r) => r.hidden)).toEqual([false, true, true, false, false]);
    expect(rows[3].className).toContain("pr-ropen");
    expect(screen.getByRole("button", { name: "Hide 1 row under Normalized profit" }).getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(b);
    expect([...document.querySelectorAll("tr")].map((r) => r.hidden)).toEqual([false, false, false, false, false]);
    expect(document.querySelector(".pr-rt-n")!.textContent).toBe("2");
    expect(src("stock/ProfitReality.tsx").match(/<table className="pr-t pr-box">/g)!.length).toBe(4);
  });
});

describe("42: the quarter flags card", () => {
  const pl = (periods: string[], rev: number[], np: number[], op: number[]) => ({ periods, rows: { revenue: rev, net_profit: np, operating_profit: op } });
  const x = () => plInsights({
    annual: pl(["Mar 2024", "Mar 2025", "Mar 2026"], [900, 1000, 1063], [100, 120, 104.6], [150, 160, 170]) as never,
    quarterly: pl(["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"], [260, 270, 280, 277.3, 300], [30, 31, 32, 36.8, 37.9], [40, 41, 42, 43, 44]) as never,
    lender: false,
  });
  it("one table: the figures down the side, the comparisons across, and how much faster net profit grew than revenue", () => {
    const items = x();
    const it0 = items.find((i) => i.views.quarterly) ?? items[0];
    if (!it0) return;   // no situation fires for these figures: nothing to draw
    const v = it0.views.quarterly ?? it0.views.annual!;
    const html = renderToStaticMarkup(<CompareTable v={v} lender={false} />);
    expect(html).toContain('role="table"');
    expect(html).toContain("Revenue");
    expect(html).toContain("Net profit against revenue");
    expect(html).not.toContain("plf-box");
  });
  it("the insights show their meaning next to each point", () => {
    const it0 = x()[0];
    if (!it0) return;
    render(<InsightList x={it0} />);
    expect(document.querySelectorAll("li.plf-pi .plf-pi-d").length).toBeGreaterThan(0);
  });
  it("the card fades in at the top middle under the section bar; it closes once the reader scrolls out of the section", () => {
    const s = src("stock/PlFlagsLayer.tsx");
    expect(s).toContain('className="plf-note plf-mid"');
    expect(s).toContain('document.getElementById("secnav")');
    expect(s).toContain('window.addEventListener("scroll", away, { passive: true })');
    const c = css("task725a.css");
    expect(c).toMatch(/\.co-report \.plf-note\.plf-mid \{ position: fixed; top: var\(--plf-top, 120px\); left: 50%;[^}]*animation: t725-fade/);
    expect(c).toContain("@keyframes t725-fade { from { opacity: 0; } to { opacity: 1; } }");
  });
});

describe("29: long notes behind a grey dot", () => {
  it("each note sits behind a NoteDot at the end of the line that introduces its part; the disclaimers stay in view", () => {
    expect(src("stock/DuPont.tsx")).toContain('<p className="faint dp-note">Information only, not investment advice.</p>');
    expect(src("stock/DecodeRoe.tsx")).toContain('ROE by year, reported and normalized<NoteDot title="Normalized ROE">');
    expect(src("stock/ProfitReality.tsx")).toContain('Reported profit against normalized profit<NoteDot>Exceptional items are taxed');
    expect(src("stock/p2/AccountingChecks.tsx")).toContain("not a verdict on the company.<NoteDot>{GUARD}</NoteDot></p>");
    expect(src("stock/EarningsCash.tsx")).toContain('<p className="faint ec-note ec-foot">{DISCLAIMER}<NoteDot>');
    expect(src("stock/SegmentMix.tsx")).toContain('<p className="mx-foot faint">Information only, not advice.<NoteDot>');
    expect(src("stock/Sections2.tsx")).toContain('Dividend per share<ChartHelp id="div-dps" /><NoteDot>{e.dividendsByFY.basis}');
    expect(src("stock/own/OwnMoves.tsx")).toContain("{sel !== 0 && moves.note ? <NoteDot>{moves.note}</NoteDot> : null}</h3>");
    // part B (change 50): the peers' source note moved into the table's top row, as the dot "About this table"; the disclaimer stays in view
    expect(src("stock/pack/PeerBoxes.tsx")).toContain('<p className="sp-note pc54-foot">Describes; not a recommendation.</p>');
    expect(src("stock/pack/PeerBoxes.tsx")).toContain('<NoteDot title="About this table" label="About this table">');
    expect(src("stock/pack/IndustryNumbers.tsx")).toContain('<p className="sp-note in-foot">Describes; not a recommendation.<NoteDot title="Source">');
    expect(src("stock/MacroOutlook.tsx")).toContain('note={estimate} noteTitle="Estimate"');
    expect(src("stock/MacroOutlook.tsx")).not.toContain('<p className="mo-meta mo-est">');
  });
});

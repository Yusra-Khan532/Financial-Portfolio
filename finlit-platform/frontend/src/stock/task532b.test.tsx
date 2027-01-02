// @vitest-environment jsdom
// Task #532 PR B (dev pack 44c): the company report's top area in two layouts. L1, L2 the Layout control and the reader's choice; S1 to S4 the score in
// both layouts; B5, B6 the side-by-side FinLit Prism box and "Show the Prism card"; D5 the box's own gradient id; D6 the pillars' spoken labels;
// T1 and D1 the ratio tiles (CSS). Every rule is scoped to .co-report and written with the design tokens.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { useRef, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import tech from "../lib/__fixtures__/prismTechnical.json";
import type { PrismCardState, PrismLatest } from "./PrismCard";

const st = vi.hoisted(() => ({ gold: true, state: undefined as unknown }));
vi.mock("../lib/premium", async (orig) => ({ ...(await orig<typeof import("../lib/premium")>()), useGold: () => st.gold }));
vi.mock("./PrismCard", async (orig) => ({ ...(await orig<typeof import("./PrismCard")>()), usePrismLatest: () => ({ data: st.state, isError: false, isLoading: false }) }));
vi.mock("./PrismAiSummary", () => ({ PrismAiSummary: () => <div className="pai2" data-testid="ai">AI summary of this card</div> }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ has: () => st.gold, upgrade: () => {}, toast: () => {} }) }));

import { LAYOUT_KEY, readLayout, useReportLayout } from "../lib/reportLayout";
import { LayoutPick } from "./Hero";
import { OpenCard, PrismBox } from "./PrismBox";
import { FundamentalSection, SCALE_TICKS, SCALE_ZONES, ScoreScale, SegRing, scaleZone } from "./PrismCardView";
import { partsOf } from "./PrismCompare";
import { PRISM_NOTE } from "./prismWords";

const css = readFileSync(join(__dirname, "../styles/task532b.css"), "utf8");
const tokens = readFileSync(join(__dirname, "../styles/ui-tokens.css"), "utf8");
const noComments = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");

/** matchMedia for a window `wide` (1,180 px or more) or narrower. */
function setWide(wide: boolean) {
  window.matchMedia = ((q: string) => ({ matches: q.includes("1180") ? wide : false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })) as unknown as typeof window.matchMedia;
}
beforeEach(() => { localStorage.clear(); setWide(true); st.gold = true; st.state = undefined; });
afterEach(cleanup);

/** The same wiring as Hero: the hook writes on the nearest .co-report; the control and the card button read it. */
function Harness() {
  const ref = useRef<HTMLElement>(null);
  const lay = useReportLayout(ref);
  return (
    <div className="co-report" data-testid="root">
      <section ref={ref} data-shown={lay.shown}>
        <LayoutPick value={lay.layout} onPick={lay.setLayout} hidden={!lay.wide} />
        <OpenCard open={lay.cardOpen} onToggle={() => lay.setCardOpen(!lay.cardOpen)} />
      </section>
    </div>
  );
}
const root = () => screen.getByTestId("root");
const pick = (name: RegExp) => screen.getByRole("button", { name });

describe("L1, L2: the Layout control and the reader's choice", () => {
  it("starts on Full view, the first button, with the group named and each button saying what it shows", () => {
    render(<Harness />);
    const g = screen.getByRole("group", { name: "Layout of the top of the report" });
    expect(within(g).getAllByRole("button").map((b) => b.textContent)).toEqual(["Full view", "Side by side"]);
    expect(pick(/Full view/).getAttribute("aria-pressed")).toBe("true");
    expect(pick(/Side by side/).getAttribute("aria-pressed")).toBe("false");
    expect(pick(/Full view/).title).toBe("The company box, then the full FinLit Prism card and the score history");
    expect(pick(/Side by side/).title).toBe("The company box and the Prism Fundamental scores side by side; the full card opens on request");
    expect(root().getAttribute("data-layout")).toBe("full");
    expect(readLayout()).toBe("full");
  });
  it("saves Side by side in localStorage and applies it on the next company page", () => {
    const a = render(<Harness />);
    fireEvent.click(pick(/Side by side/));
    expect(localStorage.getItem(LAYOUT_KEY)).toBe("side");
    expect(root().getAttribute("data-layout")).toBe("side");
    expect(pick(/Side by side/).getAttribute("aria-pressed")).toBe("true");
    a.unmount();
    render(<Harness />);
    expect(root().getAttribute("data-layout")).toBe("side");
  });
  it("follows a change made in another tab (the storage event)", () => {
    render(<Harness />);
    act(() => { localStorage.setItem(LAYOUT_KEY, "side"); window.dispatchEvent(new StorageEvent("storage", { key: LAYOUT_KEY, newValue: "side" })); });
    expect(root().getAttribute("data-layout")).toBe("side");
    act(() => { localStorage.setItem(LAYOUT_KEY, "full"); window.dispatchEvent(new StorageEvent("storage", { key: LAYOUT_KEY, newValue: "full" })); });
    expect(root().getAttribute("data-layout")).toBe("full");
  });
  it("an unknown or blocked value is Full view", () => {
    localStorage.setItem(LAYOUT_KEY, "columns");
    expect(readLayout()).toBe("full");
    const get = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked"); });
    expect(readLayout()).toBe("full");
    get.mockRestore();
  });
  it("below 1,180 px: Full view is shown and the control hidden, but the saved choice is kept", () => {
    localStorage.setItem(LAYOUT_KEY, "side");
    setWide(false);
    render(<Harness />);
    const lp = root().querySelector(".lay-pick")!; expect(lp.getAttribute("aria-label")).toBe("Layout of the top of the report"); expect(lp.hasAttribute("hidden")).toBe(true);
    expect(screen.getByTestId("root").querySelector("section")!.getAttribute("data-shown")).toBe("full");
    expect(localStorage.getItem(LAYOUT_KEY)).toBe("side");
    expect(root().getAttribute("data-layout")).toBe("full");   // 25 Dec 2026: the page carries the layout it shows, so no style of the other one can apply; the CSS too shows Full view below 1,180 px (task532b.css §5)
    expect(noComments(css)).toMatch(/@media \(max-width: 1179px\) \{ \.co-report \.lay-pick \{ display: none; \}/);
    expect(noComments(css)).toMatch(/@media \(max-width: 1179px\) \{ \.co-report :is\(\.tbs, \.pzs, \.sbp\) \{ display: none !important; \} \}/);
  });
});

describe("B6: Show the Prism card", () => {
  it("opens the full card under the columns (aria-expanded, its label), and a change of layout closes it", () => {
    localStorage.setItem(LAYOUT_KEY, "side");
    render(<Harness />);
    const b = screen.getByRole("button", { name: /Show the Prism card/ });
    expect(b.getAttribute("aria-controls")).toBe("prism");
    expect(b.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(b);
    expect(b.getAttribute("aria-expanded")).toBe("true");
    expect(b.textContent).toBe("Hide the Prism card");
    expect(root().getAttribute("data-prism-card")).toBe("open");
    fireEvent.click(pick(/Full view/));
    expect(root().hasAttribute("data-prism-card")).toBe(false);
    fireEvent.click(pick(/Side by side/));
    expect(b.getAttribute("aria-expanded")).toBe("false");
    expect(b.textContent).toBe("Show the Prism card");
  });
  it("is not remembered: a new page starts with the card folded", () => {
    localStorage.setItem(LAYOUT_KEY, "side");
    const a = render(<Harness />);
    fireEvent.click(screen.getByRole("button", { name: /Show the Prism card/ }));
    a.unmount();
    render(<Harness />);
    expect(screen.getByRole("button", { name: /Show the Prism card/ }).getAttribute("aria-expanded")).toBe("false");
    expect(root().hasAttribute("data-prism-card")).toBe(false);
    expect(Object.keys(localStorage)).toEqual([LAYOUT_KEY]);
  });
});

describe("S2: the score scale", () => {
  const scale = (score: number | null) => { const d = document.createElement("div"); d.innerHTML = renderToStaticMarkup(<ScoreScale score={score} band="mid" />); return d.firstElementChild as HTMLElement; };
  it("five zones at the widths of the five words, ticks where the word changes, labels under it, hidden from screen readers", () => {
    const s = scale(57.3);
    expect(s.getAttribute("aria-hidden")).toBe("true");
    expect(s.className).toBe("pzb");
    expect([...s.querySelectorAll(".pcx-zones > i")].map((i) => (i as HTMLElement).style.width)).toEqual(["35%", "15%", "15%", "15%", "20%"]);
    expect(SCALE_ZONES.reduce((a, b) => a + b, 0)).toBe(100);
    expect([...s.querySelectorAll(".pcx-sc > u")].map((u) => (u as HTMLElement).style.left)).toEqual(SCALE_TICKS.map((t) => `${t}%`));
    expect(SCALE_TICKS).toEqual([35, 50, 65, 80]);
    expect([...s.querySelectorAll(".pzb-sl > span")].map((x) => x.textContent)).toEqual(["Poor", "Average · 50", "Strong"]);
    expect(s.querySelector(".pzb-w")!.textContent).toBe("Average · ");
    expect(s.querySelector(".pcx-sc")!.classList.contains("pzb-sc")).toBe(true);
    expect(s.querySelector(".pcx-tfill, .pcx-bar-fill")).toBeNull();   // no fill from 0
  });
  it("lights the score's zone, the boundaries 35, 50, 65 and 80 included, and puts the knob at the score", () => {
    for (const [v, z] of [[0, 1], [34.9, 1], [35, 2], [49.9, 2], [50, 3], [57.3, 3], [64.9, 3], [65, 4], [79.9, 4], [80, 5], [100, 5]] as const) {
      expect(scaleZone(v), String(v)).toBe(z);
      const s = scale(v);
      expect([...s.querySelectorAll(".pcx-zones > i.on")].map((i) => i.className), String(v)).toEqual([`z${z} on`]);
      expect((s.querySelector(".pcx-sc > em") as HTMLElement).style.left).toBe(`${v}%`);
    }
    expect(scaleZone(null)).toBeNull();
    const none = scale(null);
    expect(none.querySelector("i.on")).toBeNull(); expect(none.querySelector("em")).toBeNull();
  });
  it("a scale under 240 px names its middle '50' alone (a container query), and the zone colours come from the band colours", () => {
    const c = noComments(css);
    expect(c).toMatch(/\.co-report \.pzb \{[^}]*container: pzb \/ inline-size;/);
    expect(c).toMatch(/@container pzb \(max-width: 239px\) \{ \.co-report \.pzb-w \{ display: none; \} \}/);
    for (const z of [1, 2, 3, 4, 5]) expect(c).toMatch(new RegExp(`\\.co-report \\.pzb \\.pcx-zones \\.z${z}\\.on \\{ background: color-mix\\(`));
    expect(c).toMatch(/\.z1 \{ background: color-mix\(in srgb, var\(--band-lo\) 58%/);
    expect(c).toMatch(/\.z5 \{ background: color-mix\(in srgb, var\(--band-hi\) 62%/);
  });
});

const rating = (o: Partial<PrismLatest["rating"]> = {}): PrismLatest["rating"] => ({ final: 57.3, label: "AVERAGE", status: "RATED", parts: { fundamental: 58.1, valuation: 33.9, quality: 76.6, risk: 85.4 }, confidence: 1, ...o });
const html = (n: ReactNode) => { const d = document.createElement("div"); d.innerHTML = renderToStaticMarkup(<MemoryRouter>{n}</MemoryRouter>); return d; };

describe("S1, S3, S4 in the report's card; the Prism page keeps its own drawing", () => {
  it("S1: the ring shows 57.3 and AVERAGE without '/ 100', the number at y 89 and the word at y 106", () => {
    const d = html(<SegRing parts={partsOf(rating()).parts} score={57.3} word="Average" tone="mid" hot={null} onHot={() => {}} plain />);
    expect([...d.querySelectorAll("text")].map((t) => [t.getAttribute("class"), t.textContent, t.getAttribute("y")])).toEqual([["pcx-num band-mid", "57.3", "89"], ["pcx-wd band-mid", "AVERAGE", "106"]]);
    expect(d.textContent).not.toContain("/ 100");
    expect(d.querySelector(".pcx-of")).toBeNull();
  });
  it("S3, S4: caption, note and scale in one column beside the ring; 'Made of four pillars · Each is one arc of the ring' over the cards", () => {
    const d = html(<FundamentalSection r={rating()} parts={partsOf(rating()).parts} report />);
    const rt = d.querySelector(".pcx-rc > .pcx-rt")!;
    expect([...rt.children].map((c) => c.className)).toEqual(["pcx-cap", "pcx-bo", "pzb"]);
    expect(rt.querySelector(".pcx-cap")!.textContent).toMatch(/^Prism Fundamental/);   // task #750 W-01
    expect(d.querySelector("p.pcx-pk")!.innerHTML).toBe("<b>Made of four pillars</b><span>each is one arc of the ring</span>");
    expect(d.textContent).not.toContain("Fundamental components");
    expect(d.textContent).not.toContain("/ 100");
    expect(d.querySelector(".pzb .on")!.className).toBe("z3 on");
  });
  it("the Prism page's own card (no `report`) is unchanged: '/ 100', 'Fundamental components', no scale", () => {
    const d = html(<FundamentalSection r={rating()} parts={partsOf(rating()).parts} />);
    expect(d.textContent).toContain("/ 100"); expect(d.textContent).toContain("Fundamental components");
    expect(d.querySelector(".pzb, .pcx-rt, .pcx-pk")).toBeNull();
  });
  it("the locked example keeps its EXAMPLE marker", () => {
    expect(html(<FundamentalSection r={rating()} parts={partsOf(rating()).parts} example report />).textContent).toContain("EXAMPLE");
  });
});

const report = (o: Partial<PrismLatest> = {}): PrismLatest => ({ id: "r", createdAt: "2026-12-01T10:00:00Z", completedAt: "2026-12-01T10:00:00Z", statementType: "consolidated", company: { symbol: "RELIANCE", name: "Reliance Industries Ltd" },
  rating: rating(), technicalAssessment: { ...(tech as Record<string, Record<string, unknown>>).mixed, asOf: "2026-11-30" }, technical: { asOf: "2026-11-30", calculatedAt: null, stale: true, refreshing: false }, ...o });
const box = (open = false) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><PrismBox symbol="RELIANCE" name="Reliance Industries Ltd" statement="consolidated" open={open} onToggle={() => {}} /><div id="prism" className="report dk-card"><SegRing parts={partsOf(rating()).parts} score={57.3} word="Average" tone="mid" hot={null} onHot={() => {}} plain /></div></MemoryRouter></QueryClientProvider>);

describe("B5: the FinLit Prism box, built from the card's own parts", () => {
  beforeEach(() => { st.state = { kind: "report", report: report() } satisfies PrismCardState; });
  it("carries the card's classes (D5) and every part: header, AI summary, Fundamental, Technical, foot", () => {
    const { container } = box();
    const s = container.querySelector("section.pzs")!;
    expect(s.className).toBe("pzs report dk-card");
    expect(s.getAttribute("aria-label")).toBe("Prism Fundamental scores for Reliance Industries Ltd");
    expect([...s.querySelectorAll(".pzs-hd .dk-ht > span")].map((x) => x.textContent)).toEqual(st.gold ? ["FinLit Prism", "Consolidated"] : ["FinLit Prism", "Gold", "Consolidated"]);   // task #542 item 16: Gold only when locked
    expect(within(s.querySelector(".pzs-hd") as HTMLElement).getByRole("link", { name: "What the score means" }).getAttribute("href")).toBe("/glossary#finlit-prism");
    expect(within(s as HTMLElement).getByTestId("ai")).toBeTruthy();
    const fund = s.querySelector(".pzs-fund")!;
    expect(fund.querySelector(".pcx-ht")!.textContent).toMatch(/^Fundamental analysis0 to 100/);
    expect(fund.querySelector(".pcx-ht .pcx-i")!.getAttribute("aria-label")).toBe("Evaluates business and financial strength using key metrics across four areas.");
    expect(fund.querySelector(".pcx-fs .pz-status")!.textContent).toBe("Rated");
    expect(fund.querySelector(".pzs-fb")!.getAttribute("aria-label")).toBe("Prism Fundamental: Average, 57.3 out of 100, rated.");
    expect([...fund.querySelectorAll(".pzs-score > *")].map((x) => x.className)).toEqual(["pcx-ring", "pzb", "pzs-cap", "pzs-hint"]);
    expect(fund.querySelector(".pzs-hint")!.textContent).toBe("Higher is better");
    expect(fund.querySelector(".pzs-join path")!.getAttribute("d")).toBe("M22 2 C12 2 12 2 12 12 L12 44 C12 50 8 50 2 50 C8 50 12 50 12 56 L12 88 C12 98 12 98 22 98");
    expect(fund.querySelector(".pzs-pk")!.textContent).toBe("Made of four pillarseach is one arc of the ring");
    expect(fund.textContent).not.toContain("/ 100");   // S1
    const tech2 = s.querySelector(".pzs-tech")!;
    expect(tech2.querySelector(".pcx-ht p")!.textContent).toMatch(/^−100 to \+100 · As of 30 Nov 2026/);
    expect(tech2.querySelectorAll(".pzs-tw .pcx-tp > .pcx-hz")).toHaveLength(2);
    const al = tech2.querySelector(".pcx-al")!;
    expect(al.querySelector(".pcx-at small")).toBeNull();   // D4: one line; the sentence is in its i and its spoken label
    expect(al.getAttribute("aria-label")).toMatch(/^Trend alignment: .+\. .+/);
    const ft = s.querySelector(".pzs-ft")!;
    expect(within(ft as HTMLElement).getByRole("link", { name: /Open the full Prism report/ }).getAttribute("href")).toBe("/prism/RELIANCE");
    expect(ft.querySelector(".pzs-disc")!.textContent).toBe(`Prism report calculated 1 Dec 2026 · ${PRISM_NOTE}`);
    expect(s.textContent).not.toMatch(/\b(buy|sell|hold|accumulate|target|avoid)\b/i);
  });
  it("each pillar is the card's component card as one row; what it measures is in its hover note and its spoken label (D6)", () => {
    const { container } = box();
    const rows = [...container.querySelectorAll(".pzs .pzs-grid > .pcx-card")];
    expect(rows).toHaveLength(4);
    expect(rows[0].getAttribute("aria-label")).toBe("Growth & Profitability 58 of 100: Average. Higher is better: a higher score is a stronger result. Measures: Sales and profit growth, and margins.");
    expect(rows[3].getAttribute("aria-label")).toMatch(/^Safety index 85 of 100: Strong\..* Measures: Largest fall, trading activity, pledged shares\.$/);
    for (const r of rows) {
      expect([...r.children].map((c) => c.className.split(" ")[0])).toEqual(["pcx-ct", "", "dk-st", "pcx-hint", "pcx-bar", "pcx-tip"]);
      expect(r.querySelector(".pcx-tip")!.textContent).toContain("Measures: ");
      expect(r.querySelector(".pcx-d")).toBeNull();
    }
  });
  it("D5: the box's ring has its own gradient id, and its centre is painted with it", () => {
    const { container } = box();
    const ids = [...container.querySelectorAll("radialGradient")].map((g) => g.id);
    expect(ids).toHaveLength(2); expect(new Set(ids).size).toBe(2);
    for (const ring of container.querySelectorAll(".pcx-ring")) expect(ring.querySelector(".pcx-disc")!.getAttribute("fill")).toBe(`url(#${ring.querySelector("radialGradient")!.id})`);
  });
  it("a plan without Prism (a visitor) sees what the card shows today: the Gold lock over example numbers, no report link", () => {
    st.gold = false;
    const { container } = box();
    const s = container.querySelector("section.pzs")!;
    expect(s.querySelector(".gate.is-locked")).toBeTruthy();
    expect(within(s as HTMLElement).getByText("Unlock FinLit Prism")).toBeTruthy();
    expect([...s.querySelectorAll(".pzs-hd .dk-ht > span")].map((x) => x.textContent)).toEqual(["FinLit Prism", "Gold"]);
    expect([...s.querySelectorAll(".pcx-locked li")]).toHaveLength(4); expect(s.textContent).not.toMatch(/68\.4|Example numbers/);   // task #961 fix 5
    expect(s.querySelector(".pzs-full")).toBeNull();
    expect(s.querySelector(".pzs-disc")!.textContent).toBe(PRISM_NOTE);
    expect(s.querySelector(".pzs-open")).toBeTruthy();
  });
});

describe("the CSS (task532b.css): scoped, tokens only, the two layouts and the ratio tiles", () => {
  const c = noComments(css);
  it("every rule sits under .co-report, and sizes and corners use the design tokens", () => {
    for (const block of c.split("}").map((b) => b.split("{")).filter((p) => p.length > 1)) {
      const sel = block[block.length - 2].trim();
      if (!sel || sel.startsWith("@")) continue;
      expect(sel, sel).toMatch(/\.co-report/);
    }
    expect(c).not.toMatch(/#[0-9a-fA-F]{3,8}\b|rgba?\(/);
    expect(c).not.toMatch(/font-size:\s*\d/);
    expect(c).not.toMatch(/border-radius:\s*\d/);
    expect(noComments(tokens)).toMatch(/:root \{ --ui-fs-11: 11px; --ui-fs-11-5: 11\.5px; --ui-fs-12-5: 12\.5px; --ui-fs-15: 15px; --ui-fs-17: 17px; \}\s*$/);
  });
  it("B1: two columns when the top area is 1,150 px or wider, the score history under them, the full card between them when open", () => {
    expect(c).toMatch(/@container hero \(min-width: 1150px\) \{\s*\.co-report\[data-layout="side"\] section\.band\.hero > \.wrap \{ display: grid; grid-template-columns: minmax\(0, 1fr\) minmax\(0, 1fr\); grid-template-areas: "cr cr" "co pz" "pe pz" "kp pz" "card card" "hist hist";[^}]*gap: 16px;/);
    expect(c).toMatch(/\.co-report\[data-layout="side"\]:not\(\[data-prism-card="open"\]\) section\.band\.hero > \.wrap \{ grid-template-areas: "cr cr" "co pz" "pe pz" "kp pz" "hist hist";/);
    expect(c).toMatch(/\.co-report\[data-layout="side"\]:not\(\[data-prism-card="open"\]\) \.pz-pair \{ display: none !important; \}/);
    expect(c).toMatch(/\.co-report\[data-layout="side"\] \.hx\.hx-d:not\(\.tbs\) \{ display: none !important; \}/);
    expect(c).not.toMatch(/#scores-moved[^{]*\{[^}]*display: none/);   // the score history always shows
  });
  it("T1: from 1,100 px, four tiles to a row in Full view and two in the side-by-side column; a tile under 245 px drops its icon", () => {
    // the rework of 4 Dec 16:45: four (and two) to a row through a wrapping row that fills edge to edge (task532r.test.tsx)
    expect(c).toMatch(/@media \(min-width: 1100px\) \{\s*\.co-report \.kpis \.kpi \{ container: kpi \/ inline-size; display: grid; grid-template-columns: minmax\(0, 1fr\) auto; grid-template-areas: "kl v" "s s";/);
    expect(c).not.toMatch(/\.kl > button\.info \{ position:/);   // task #542 R4: the i sits after its name at every width (report216.css), nothing to undo here
    expect(c).toMatch(/section\.band\.hero > \.wrap > \.kpis \{ grid-area: kp; margin: 0; gap: 10px; \}/);
    expect(c).toMatch(/@container kpi \(max-width: 244px\) \{ \.co-report \.kpis \.kpi \.kl > svg \{ display: none; \} \}/);
  });
  it("D1: below 1,100 px every tile's label row is two lines tall, so the values line up", () => {
    expect(c).toMatch(/^\.co-report \.kpis \.kpi \.kl \{ min-height: 31px; align-items: flex-start; \}/m);
  });
  it("D2 to D4: chips 11 px with 6 px to the slider (116 px), technical labels 4 px apart, trend alignment on one line", () => {
    expect(c).toMatch(/\.pzs \.pcx-card \{[^}]*grid-template-areas: "ct h st" "ct hint bar"; gap: 6px 10px;/);
    expect(c).toMatch(/\.pzs \.pcx-card > \.pcx-chip \{[^}]*font-size: var\(--ui-fs-11\);/);
    expect(c).toMatch(/\.pzs \.pcx-card > \.pcx-bar \{[^}]*width: 116px;/);
    expect(c).toMatch(/\.pzs-score \{[^}]*width: 150px;/);
    expect(c).toMatch(/\.pzs \.pcx-tp \.pcx-sl \{ gap: 4px;/);
    expect(c).toMatch(/\.pzs \.pcx-al \{ display: flex; flex-wrap: nowrap;/);
    expect(c).toMatch(/\.pzs \.pcx-al \.pcx-ak \{[^}]*white-space: nowrap;/);
  });
  it("L1: the control at the right of the page trail, the chosen button filled", () => {
    expect(c).toMatch(/section\.band\.hero \.crumbs \{ position: relative; min-height: 22px; padding-right: 300px; \}/);
    expect(c).toMatch(/\.lay-pick button\[aria-pressed="true"\] \{ background: var\(--ui-on-bg, var\(--text\)\); border-color: var\(--ui-on-bg, var\(--text\)\); color: var\(--ui-on-fg, var\(--s1\)\); \}/);
  });
  it("B3: Against peers takes the company box's own edge and fill in both themes", () => {
    expect(c).toMatch(/:root:root\[data-theme="light"\] \.co-report \.sbp \{ border-color: var\(--ui-ds-box\); \}/);
    expect(c).toMatch(/:root:root\[data-theme="dark"\] \.co-report > #hero \.sbp \{ background: var\(--ui-cr-s1\); border-color: var\(--frame\); \}/);
  });
});

// @vitest-environment jsdom
// Task #748 rework (the team's update of 17 Dec 2026): the live /dashboard was not yet the approved preview. One test or more per point that has
// a rule of its own here; points 3, 5, 6 and the Sensex fix are in money748 / rework616 / week616 and backend/tests/test_indices_dhan.py.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { indMove, quarterOf, rankLine } from "../../../lib/fdAlerts";
import { isLive, niftyOf, type IndexFeed, type IndexRow } from "../../../lib/indices";
import { heatCols, heatMin, heatNeed } from "../../../lib/fdHeat";
import { nseName } from "../../../lib/groupNames";
import { fitFlowH, flowTicks, tickLabel, FLOW_H } from "./Flows";
import { payTicks } from "./Income";
import { PrismOne, prism1, scoreWord } from "./Money";
import { SetupChip } from "../Setup";

afterEach(() => { cleanup(); localStorage.clear(); });
const SRC = join(__dirname, "..", "..", "..");
const read = (f: string) => readFileSync(join(SRC, f), "utf8");
const css = read("components/dashboard/fd/fd.css");

describe("2 · an old close is never labelled live", () => {
  const row = (source: string): IndexRow => ({ code: "NIF50", name: "Nifty 50", source } as unknown as IndexRow);
  const feed = (open: boolean, r: IndexRow): IndexFeed => ({ items: [r], key: [], asOf: "2026-12-16", marketOpen: open });
  it("live only when the market is open and the row comes from the live feed", () => {
    expect(isLive(feed(true, row("dhan")), row("dhan"))).toBe(true);
    expect(isLive(feed(true, row("finedge")), row("finedge"))).toBe(false);   // the 16 Dec close while the live feed is still loading
    expect(isLive(feed(false, row("dhan")), row("dhan"))).toBe(false);
    expect(isLive(undefined, undefined)).toBe(false);
    expect(niftyOf(feed(true, row("dhan")))?.code).toBe("NIF50");
  });
  it("the KPI card, the market chip, the brief and the Total row all use it", () => {
    for (const f of ["components/dashboard/fd/Frame.tsx", "components/dashboard/fd/Market.tsx", "components/dashboard/fd/Brief.tsx", "components/dashboard/fd/Money.tsx", "pages/Dashboard.tsx"])
      expect(read(f)).toMatch(/isLive\(/);
  });
});

describe("7 · heatmap columns fit the tiles (the preview's fitHeat)", () => {
  it("Nifty 50 at 1440 is 10 a row of at least 98 px, with no half-empty last row", () => {
    const c = heatCols(1180, 50, heatMin(false, false), 6);
    expect(c).toBe(10);
    expect((1180 - (c - 1) * 6) / c).toBeGreaterThanOrEqual(98);
    expect(50 % c).toBe(0);
  });
  it("phone and Compact minimums", () => {
    expect([heatMin(true, false), heatMin(true, true), heatMin(false, true)]).toEqual([64, 58, 86]);
  });
});

describe("8 · dividends chart has a y-axis scale", () => {
  it("nice steps from 0 to above the largest month", () => {
    expect(payTicks(3)).toEqual([0, 1, 2, 3]);
    expect(payTicks(12)).toEqual([0, 5, 10, 15]);
    expect(payTicks(0)).toEqual([0, 1]);
  });
  it("labels are plain words, not capitals", () => {
    expect(css).toContain(".fd .fd-inc-k small { font-size: var(--fs-12); font-weight: 400;");
    expect(css).not.toMatch(/\.fd-incb/);
  });
});

describe("9 · phone-only copies stay hidden on desktop", () => {
  it("the hide rule outranks the table's own small lines; the phone rule shows them", () => {
    expect(css).toContain(".fd .fd-ss { display: none !important; }");
    expect(css).toMatch(/\.fd \.fd-ss \{ display: inline !important; \}/);
  });
});

describe("11 · Alerts read as in the preview", () => {
  const T = "RELIANCE – its industry, Petroleum Products, moved from Ahead and gaining to Ahead but slowing";
  const B = "Petroleum Products was Ahead and gaining and has been Ahead but slowing since this week's close, after two weekly closes there (rank 2 of 37).";
  it("an industry move: Now <state> · Rank n of N industries", () => {
    const m = indMove({ title: T, body: B })!;
    expect(m.line).toBe("Now Ahead but slowing");
    expect(rankLine(m)).toBe("Rank 2 of 37 industries");
    const c = indMove({ title: "INFY – its industry, IT - Software, climbed 4 places in 4 weeks", body: "… and is now rank 5 of 37." })!;
    expect([c.line, rankLine(c)]).toEqual(["Climbed 4 places in 4 weeks", "Rank 5 of 37 industries"]);
    expect(indMove({ title: "Sector rotation: Banks", body: "" })).toBeNull();
  });
  it("a results alert names its quarter", () => {
    expect(quarterOf("2026-11-03T10:00:00Z")).toBe("Sep quarter");
    expect(quarterOf("2026-08-10T10:00:00Z")).toBe("Jun quarter");
    expect(quarterOf("2027-01-20T10:00:00Z")).toBe("Dec quarter");
    expect(quarterOf("2026-05-25T10:00:00Z")).toBe("Mar quarter");
    expect(quarterOf("2026-09-30T20:00:00Z")).toBe("Sep quarter");   // 1 Oct in India
  });
  it("the summary says 'in industries you hold' and the industry table is centred", () => {
    const a = read("components/dashboard/fd/Alerts.tsx");
    expect(a).toContain('"in industries you hold"');
    expect(a).not.toContain("Sector Rotation alerts");
    expect(css).toContain(".fd .fd-itb :is(th, td):not(.l) { text-align: center !important; }");
  });
});

describe("12 · NSE names keep their commas", () => {
  it("Media, Entertainment & Publication", () => {
    expect(nseName("Media Entertainment & Publication")).toBe("Media, Entertainment & Publication");
    expect(read("components/dashboard/fd/Sectors.tsx")).toContain("{nseName(s.sector)}");
    expect(read("components/dashboard/fd/Alerts.tsx")).toContain("{nseName(g.row.name)}");
  });
});

describe("13 · FII / DII flows: a y-axis, and a chart that ends level with Global markets", () => {
  it("symmetric nice ticks in ₹ crore", () => {
    const t = flowTicks(14_300);
    expect(t.ticks).toEqual([-20000, -10000, 0, 10000, 20000]);
    expect(t.ticks.map(tickLabel)).toEqual(["−20k", "−10k", "0", "+10k", "+20k"]);
    expect(tickLabel(500)).toBe("+500");
    expect(tickLabel(-2500)).toBe("−2.5k");
  });
  it("the chart grows or shrinks by the gap to Global, from 140 (Compact 110) to 420 px", () => {
    expect(FLOW_H.detailed.start).toBe(200);
    expect(fitFlowH(200, -120, false)).toBe(140);
    expect(fitFlowH(200, -120, true)).toBe(110);
    expect(fitFlowH(200, 40, false)).toBe(240);
    expect(fitFlowH(400, 100, false)).toBe(420);
  });
  it("the half cards keep the chip on the title row; Global's link sits at the card's foot", () => {
    expect(css).toContain(".fd .fd-card.half .fd-hdt { flex-basis: 220px; }");
    expect(css).toContain(".fd .fd-gm > .fd-ft { margin-top: auto; }");
  });
});

describe("14 · the phone top box", () => {
  it("Setup 2/5 Continue ×, and × hides the chip until another step is done", () => {
    const steps = [true, true, false, false, false].map((done, i) => ({ done, t: `Step ${i}`, d: "", to: "/", cta: "Go" }));
    const { unmount } = render(<MemoryRouter><SetupChip steps={steps} n={2} /></MemoryRouter>);
    expect(screen.getByRole("button", { name: /Setup, 2 of 5 done/ }).textContent).toBe("Setup 2/5Continue");
    fireEvent.click(screen.getByRole("button", { name: "Hide the setup chip" }));
    expect(screen.queryByRole("button", { name: /Setup, 2 of 5/ })).toBeNull();
    unmount();
    render(<MemoryRouter><SetupChip steps={steps} n={2} /></MemoryRouter>);
    expect(screen.queryByRole("button", { name: /Setup, 2 of 5/ })).toBeNull();
    cleanup();
    render(<MemoryRouter><SetupChip steps={steps} n={3} /></MemoryRouter>);
    expect(screen.getByRole("button", { name: /Setup, 3 of 5/ })).toBeTruthy();
  });
  it("a phone shows the greeting alone, Customise as its icon, the tour on one line", () => {
    expect(read("components/dashboard/fd/Frame.tsx")).toContain('{name && <span className="fd-h-nm">, {name}</span>}');
    expect(css).toMatch(/@media \(max-width: 640px\) \{\n {2}\.fd \.fd-h-nm \{ display: none; \}/);
    expect(css).toContain(".fd .fd-cbtn > span { display: none; }");
    expect(css).toContain(".fd .fd-tourb { white-space: nowrap; }");
  });
});

describe("15, 16 · chips never overlap; movers cards are even", () => {
  it("a segmented button never shrinks under its words", () => {
    expect(css).toMatch(/\.fd \.fd-seg button \{ appearance: none; flex-shrink: 0;/);
  });
  it("cards the same height, the trend label kept with its reading, counts kept with their words", () => {
    expect(css).toContain("grid-auto-rows: 1fr");
    expect(css).toContain(".fd .fd-mvk .tr .fd-trp { display: inline-flex;");
    expect(css).toContain(".fd .fd-udt > span { white-space: nowrap; }");
    expect(read("components/dashboard/fd/Money.tsx")).toContain('<span className="fd-kn">{lab(h.sym, h.name)}</span>');   // the name without Ltd (task #748, 18 Dec: lab names first)
  });
});

describe("small · the sectors panel and the score word", () => {
  it("Your sectors opens at the panel's normal width", () => {
    expect(read("components/dashboard/fd/Sectors.tsx")).toMatch(/title: `Your \$\{tree\.length\} sectors`, body:/);
  });
  it("a score shown as 80 reads Strong; 79 reads Healthy", () => {
    expect(scoreWord({ score: 80, word: "Healthy" })).toBe("Strong");
    expect(scoreWord({ score: 79, word: "Healthy" })).toBe("Healthy");
    expect(scoreWord({ score: 65, word: "Average" })).toBe("Healthy");
    expect(scoreWord({ score: null, word: "Not rated" })).toBe("Not rated");
  });
  // the owner's answer of 18 Dec 2026 (the site rule of #659): one decimal, and the word of the shown number
  it("Prism shows one decimal and the word of that number: 79.6 Healthy, not 80 Strong", () => {
    expect(prism1(79.64)).toBe(79.6);
    expect(scoreWord({ score: 79.6, word: null })).toBe("Healthy");
    expect(scoreWord({ score: 79.96, word: null })).toBe("Strong");   // shown as 80.0
    expect(scoreWord({ score: 64.69, word: null })).toBe("Average");  // #659's ACUTAAS: 64.7 Average
    expect(scoreWord({ score: 34.2, word: null })).toBe("Poor");
    const { container, rerender } = render(<PrismOne score={79.64} />);
    const b = container.querySelector(".sbx")!;
    expect(b.querySelector(".sbx-n")!.textContent).toBe("79.6");
    expect(b.querySelector(".sbx-w")!.textContent).toBe("Healthy");
    expect(b.getAttribute("data-band")).toBe("hi");
    expect(b.getAttribute("aria-label")).toBe("Prism Fundamental 79.6 out of 100: Healthy");
    rerender(<PrismOne score={80} />);
    expect(container.querySelector(".sbx")!.textContent).toBe("80.0Strong");
    rerender(<PrismOne score={42.25} />);
    expect(container.querySelector(".sbx")!.getAttribute("data-band")).toBe("lo");
  });
  it("the shares tables, the watchlist strip and the shares' average use it (no whole-number Prism on the Dashboard)", () => {
    const m = read("components/dashboard/fd/Money.tsx");
    expect(m).not.toContain("<PrismBadge");
    expect(m.match(/<PrismOne /g)?.length).toBe(2);
    expect(m).toContain("prism1(p.final)");
    expect(m).toContain("prism1(scored.reduce(");
  });
});

describe("found in the 06 rerun", () => {
  it("'IPO closing today: 3' (not '3 IPO close'; the site says IPO, never IPOs, task #544), and the IPO name without 'Limited'", () => {
    const b = read("components/dashboard/fd/Brief.tsx");
    expect(b).toContain('{ipo.length === 1 ? "1 IPO closes" : `IPO closing today: ${ipo.length}`}');
    expect(b).toContain("${shortName(top.name)}");
  });
  it("the greeting never shrinks; the tools move under it when both do not fit", () => {
    expect(css).toContain(".fd .fd-h-title { display: flex; align-items: center; gap: 12px; min-width: 0; flex: 1 0 auto; max-width: 100%; }");
  });
  it("no ticker is cut: the tile is at least as wide as the widest name needs (Compact cut 30 of the Nifty 50 at 390 px)", () => {
    // measured on the built page: TATACONSUM is 85 px at 12 px bold; Compact phone tiles of 58 px left it 44 px
    expect(heatNeed([85, 40, 76], 7, 7)).toBe(99);
    expect(heatNeed([], 8, 8)).toBe(0);
    expect(heatCols(332, 50, Math.max(heatMin(true, true), heatNeed([85], 7, 7)), 5)).toBe(3);   // was 5 a row, names cut to "BHAR…"
    expect(heatCols(1162, 50, Math.max(heatMin(false, false), heatNeed([85], 8, 8)), 6)).toBe(10);   // 1440 Detailed stays 10 a row
    expect(heatCols(332, 50, 101, 4)).toBe(3);   // "one fewer" never leaves 2 a row when 3 fit
    const h = read("components/dashboard/fd/Heat.tsx");
    expect(h).toContain("Math.max(heatMin(window.innerWidth < 640, compact), nameNeed(el))");
    expect(h).toContain("r.selectNodeContents(b)");         // the text is measured, not its box
  });
  it("the heatmap measures its grid once the grid is drawn (it first shows Loading…)", () => {
    expect(read("components/dashboard/fd/Heat.tsx")).toContain("}, [el, n, compact, view, names]);");
  });
});

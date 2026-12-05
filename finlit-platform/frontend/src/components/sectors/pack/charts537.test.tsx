// @vitest-environment jsdom
// Task #537 part C (dev pack 47 v4.4): the charts and maps of Sector Pulse and Sector Rotation's Simple view. G1 (the momentum grid first, in three parts), I1
// (each cell in its own place), T13 (two time spans as two marks), H3 (the mood chart in the six state colours), J6 (charts drawn at their box's width, axes fitted,
// names placed without overlap or left off with a note), 4.3d (rank moves as from–to lines), T14 (short verdicts), the cycle and What happened next. Describes,
// never advises.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import board from "../../../lib/__fixtures__/pulse-board-6nov.json";
import rot from "../../../lib/__fixtures__/rotation-6nov.json";
import history from "../../../../public/demo/sector-history.json";
import type { Board } from "../../../lib/sectors";
import type { RotationMap } from "../../../lib/rotation";
import type { SectorHistory } from "../../../lib/sectorHistory";
import type { IndustryMap } from "../../../lib/sectorExtra";

vi.mock("../../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../../lib/api")>()), apiGet: vi.fn(() => new Promise(() => {})) }));
vi.mock("../../../lib/ui", () => ({ useUI: () => ({ plan: "gold" }) }));
vi.mock("../../../lib/auth", () => ({ useAuth: () => ({ user: { id: "u" } }) }));
vi.mock("../../../lib/watchlist", () => ({ useWatchlist: () => ({ lists: [], meta: {} }) }));
import { Cycle, MX_GROUPS, Momentum, mxPart } from "./PulseSimple";
import { MoodWeeks, SectorMap, moodLead, sectorMapLayout, type MapPt } from "./PulseMap";
import { readTogether } from "./PulseChecks";
import { LETTER, TwoMarks, hits, leftOff, placeNames } from "./Charts537";
import { ChangedRot, FourBoxes, MapRot, RankMovesRot, rankMoveRows, rotMapLayout, type RotPt } from "../../rotation/pack/RotationSimple";
import { READ_SHORT, READ_SENTENCE } from "../../../lib/rotation332";
import { BOX_MEANING, movedRows } from "../../../lib/rotationPack";
import { onPulse } from "../../../lib/rotation449";

const B = board as unknown as Board, M = rot as unknown as RotationMap, H = history as unknown as SectorHistory;
let boxW = 0;   // the width jsdom reports for every element: 0 (no layout) unless a test sets it
beforeEach(() => {
  boxW = 0;
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockImplementation(() => boxW);
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); });
const wrap = (n: ReactNode) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{n}</MemoryRouter></QueryClientProvider>);
const overlap = (a: { x: number; y: number; w: number; h: number }, b: { x: number; y: number; w: number; h: number }) => hits(a, [b]);
const labelBox = (l: { x: number; y: number; anchor: string }, w: number) => ({ x: l.anchor === "start" ? l.x : l.anchor === "end" ? l.x - w : l.x - w / 2, y: l.y - 11, w, h: 14 });

describe("G1 + I1 + T15: Against other sectors opens on the grid, in three parts, each cell in its own place", () => {
  it("Grid is the first view; rows grouped Turning up / Not rising / No clear signal; columns under Ahead and Behind bands; a divider between", () => {
    wrap(<Momentum b={B} mine={new Set()} />);
    const sw = screen.getByRole("group", { name: "Show as" });
    expect(within(sw).getAllByRole("button").map((b) => b.textContent)).toEqual(["Grid", "Strong, mixed, weak"]);
    expect(within(sw).getByRole("button", { name: "Grid" }).getAttribute("aria-pressed")).toBe("true");
    const grid = document.querySelector(".sp-mx.spx-mxseg")!;
    expect(grid).toBeTruthy();
    expect(document.querySelector(".spx-mx-v")!.textContent).toBe("Rows · Sector Pulse are its stocks turning up now?");
    expect([...grid.querySelectorAll(".spx-mx-band")].map((b) => b.textContent)).toEqual(["Ahead of other industries over 6 months", "Behind other industries over 6 months"]);
    const gl = [...grid.querySelectorAll(".spx-mx-gl b")].map((b) => b.textContent);
    expect(MX_GROUPS.map((g) => g.title)).toEqual(expect.arrayContaining(gl as string[]));
    expect(gl[0]).toBe("Turning up now");
    expect(grid.querySelector(".spx-mx-div")).toBeTruthy();
    // I1: every element has its own grid area, and no two cells share one
    const areas = [...grid.querySelectorAll<HTMLElement>(":scope > .sp-mx-c.sp-mx-cell")].map((c) => c.style.gridArea);
    expect(areas.length).toBeGreaterThan(0);
    expect(new Set(areas).size).toBe(areas.length);
    // T15: each cell is tinted by the part it belongs to (strong, mixed, weak), and the key says so
    for (const c of grid.querySelectorAll(".sp-mx-cell")) expect(c.className).toMatch(/spx-q spx-q-(strong|mixed|weak)/);
    expect(document.querySelector(".spx-q-key")!.textContent).toBe("Strong on both pages Mixed Weak on both pages");
    expect(mxPart("rising", "ahead_gaining")).toBe("strong");
    expect(mxPart("sold_off", "behind_slipping")).toBe("weak");
    expect(mxPart("rising", "behind_slipping")).toBe("mixed");
  });
  it("T13 on the three lists: each list's line is two marks, the sentence kept as their name", () => {
    wrap(<Momentum b={B} mine={new Set()} />);
    fireEvent.click(screen.getByRole("button", { name: "Strong, mixed, weak" }));
    const marks = [...document.querySelectorAll(".sx-mx3-line .spx-2w")];
    expect(marks).toHaveLength(3);
    for (const m of marks) { expect(m.getAttribute("aria-label")).toBeTruthy(); expect(m.getAttribute("title")).toBe(m.getAttribute("aria-label")); }
    expect(marks[0].querySelectorAll(".spx-2w-up")).toHaveLength(2);
    expect(marks[0].textContent).toBe("Now▲ rising6 months▲ ahead");
    expect(marks[1].querySelector(".spx-2w-mx")!.textContent).toBe("▲ on one, ▼ on the other");
    expect(marks[2].querySelectorAll(".spx-2w-dn")).toHaveLength(2);
  });
});

describe("T13 on Rotation's four boxes", () => {
  it("each box: two marks (6 months, last month) named by its sentence; the sentence and What to watch next move into the box's i", () => {
    wrap(<FourBoxes m={M} mine={new Set()} />);
    const boxes = [...document.querySelectorAll(".rp-fb")];
    expect(boxes).toHaveLength(4);
    expect(document.querySelectorAll(".rp-fb-w")).toHaveLength(0);
    for (const b of boxes) {
      const two = b.querySelector(".rp-fb-x.spx-fb-l .spx-2w")!;
      expect(Object.values(BOX_MEANING)).toContain(two.getAttribute("aria-label"));
      expect([...two.querySelectorAll("small")].map((s) => s.textContent)).toEqual(["6 months", "Last month"]);
    }
    const ag = boxes.find((b) => b.className.includes("rp-fb-good"))!;
    expect(ag.querySelector(".spx-2w")!.textContent).toBe("6 months▲ aheadLast month▲ gaining");
    const bs = boxes.find((b) => b.className.includes("rp-fb-bad"))!;
    expect(bs.querySelector(".spx-2w")!.textContent).toBe("6 months▼ behindLast month▼ losing");
    fireEvent.click(within(ag as HTMLElement).getByRole("button", { name: /^About/ }));
    expect(document.body.textContent).toContain("What to watch next:");
    expect(document.querySelector("#rp-four")?.closest("section")?.querySelector(".sp-note")).toBeFalsy();
  });
  it("TwoMarks renders a group with its sentence as accessible name", () => {
    render(<TwoMarks say="Ahead over 6 months and still gaining." marks={[{ k: "6 months", up: true, word: "▲ ahead" }, { k: "Last month", up: false, word: "▼ losing" }]} />);
    const g = screen.getByRole("group", { name: "Ahead over 6 months and still gaining." });
    expect(g.querySelector(".spx-2w-up")!.textContent).toBe("6 months▲ ahead");
    expect(g.querySelector(".spx-2w-dn")!.textContent).toBe("Last month▼ losing");
  });
});

describe("H3 + J6: the market's mood, week by week", () => {
  it("the lead in new words; columns drawn in the six state colours, at the box's real width", () => {
    expect(moodLead(4, 9, 6, 7, "sectors").b).toBe("More sectors are below trend than rising.");
    expect(moodLead(9, 4, null, null, "sectors")).toEqual({ b: "More sectors are rising than below trend.", rest: " This week 9 are turning up (rising or bouncing back) and 4 are not rising (losing steam or below trend)." });
    expect(moodLead(1, 1, 2, 0, "industries").rest).toContain("This week 1 is turning up");
    boxW = 720;
    wrap(<MoodWeeks h={H} />);
    const svg = document.querySelector(".spx-mood-box svg")!;
    expect(svg.getAttribute("viewBox")).toBe("0 0 720 " + svg.getAttribute("height"));
    expect(svg.getAttribute("width")).toBe("720");
    const segs = [...svg.querySelectorAll(".spx-mood-col path")].map((p) => p.getAttribute("class"));
    expect(segs.length).toBeGreaterThan(0);
    for (const c of segs) expect(c).toMatch(/^spx-s-[PCRFW]$/);   // No clear signal (N) is not drawn
    expect(document.querySelector(".spx-mood-kn")!.textContent).toBe("No clear signal: not drawn");
    expect(svg.querySelector(".spx-mood-u")!.textContent).toBe("industries");   // the unit at the top of the axis
  });
  it("falls back to 1000 px where there is no layout, then redraws at the box's width", () => {
    wrap(<MoodWeeks h={H} />);
    expect(document.querySelector(".spx-mood-box svg")!.getAttribute("width")).toBe("1000");
  });
});

describe("J6: the Pulse map, drawn at its width", () => {
  const pts: MapPt[] = B.rows.map((r, i) => ({ slug: r.slug, name: r.name, rising: (i * 37) % 100, below: -((i * 13) % 45) - 1, state: (["crash", "bouncing", "rising", "losing", "sold_off", "no_signal"] as const)[i % 6], mine: i === 2 }));
  for (const w of [1000, 600, 340]) {
    it(`at ${w} px: the axis fits the farthest dot; names never cover a dot, a zone label or one another; the rest are counted`, () => {
      const g = sectorMapLayout(pts, w, true);
      expect(g.w).toBe(w);
      expect(g.ymax).toBeGreaterThanOrEqual(Math.max(...pts.map((p) => -p.below)));
      expect(g.ymax % 5).toBe(0);
      for (const d of g.dots) { expect(d.cy).toBeLessThanOrEqual(g.T + g.ph + 0.01); expect(d.cx).toBeLessThanOrEqual(g.L + g.pw + 0.01); }
      const boxes = g.labels.map((l) => labelBox(l, l.text.length * (l.strong ? 7 : 6.6)));
      for (let i = 0; i < boxes.length; i++) {
        expect(boxes[i].x).toBeGreaterThanOrEqual(g.L);
        expect(boxes[i].x + boxes[i].w).toBeLessThanOrEqual(g.L + g.pw);
        for (let j = i + 1; j < boxes.length; j++) expect(overlap(boxes[i], boxes[j])).toBe(false);
        for (const d of g.dots) expect(overlap(boxes[i], { x: d.cx - g.r, y: d.cy - g.r, w: 2 * g.r, h: 2 * g.r })).toBe(false);
      }
      expect(g.labels.length + g.hidden).toBe(pts.length);
      expect(g.labels.findIndex((l) => l.strong)).toBeLessThanOrEqual(0);   // your industries are named first (when there is room)
    });
  }
  it("the map: a key of state buttons, the options apart, dots as links coloured by state, and the note when names are left off", () => {
    const m: IndustryMap = { words: {} as never, insights: [], rows: pts.map((p) => ({ name: p.name, slug: p.slug, state: p.state, state_word: "x", rising: p.rising, below_high: p.below, corner: null })) };
    boxW = 360;
    wrap(<SectorMap m={m} b={B} mine={new Set([pts[2].slug])} />);
    const svg = screen.getByTestId("map-chart");
    expect(svg.getAttribute("viewBox")).toMatch(/^0 0 360 \d+$/);
    const f = screen.getByRole("group", { name: "Show on the map" });
    expect(f.querySelector(".spx-mapopt")!.textContent).toBe("Show✓Only my industries✓Names");
    for (const d of svg.querySelectorAll("a.spx-md")) {
      const dot = d.querySelector("circle.spx-md-d")!;
      expect(dot.getAttribute("class")).toBe("spx-md-d spx-s-" + LETTER[dot.getAttribute("data-state") as keyof typeof LETTER]);
    }
    const g = sectorMapLayout(pts, 360, true);
    if (g.hidden) expect(document.querySelector(".spx-map9-note")!.textContent).toBe(leftOff(g.hidden));
    fireEvent.mouseEnter(svg.querySelector("a.spx-md")!);
    expect(screen.getByRole("tooltip").textContent).toMatch(/of every 100 stocks rising.*below its 1-year high/);
  });
  it("leftOff and placeNames: a name with no free place is left off, and counted", () => {
    expect(leftOff(0)).toBe("");
    expect(leftOff(1)).toBe("1 name is left off where dots sit close together. Point at a dot to see it.");
    const r = placeNames([{ id: "a", text: "Alpha", cx: 50, cy: 50 }, { id: "b", text: "Beta", cx: 52, cy: 50 }], 6, { left: 0, right: 100, top: 0, bottom: 100 }, [{ x: 0, y: 0, w: 100, h: 100 }]);
    expect(r).toEqual({ labels: [], hidden: 2 });
  });
});

describe("J6: Rotation's map, drawn at its width", () => {
  const pts: RotPt[] = M.rows.filter((r) => r.rank != null).map((r) => ({ slug: r.slug, name: r.name, x: r.strength_pts ?? 0, y: r.change_pts ?? 0, box: r.corner as RotPt["box"], rank: r.rank, of: r.ranked, mine: r.rank === 5, path: [] }));
  for (const w of [1100, 360]) {
    it(`at ${w} px: axes fitted both ways; quadrant names, then names beside the dots without overlap`, () => {
      const g = rotMapLayout(pts, w, true);
      expect(g.w).toBe(w);
      expect(g.H).toBe(Math.round(Math.max(w < 640 ? 320 : 380, Math.min(520, w * 0.42))));
      expect(g.xm).toBeGreaterThanOrEqual(Math.max(...pts.map((p) => Math.abs(p.x))));
      expect(g.ym).toBeGreaterThanOrEqual(Math.max(...pts.map((p) => Math.abs(p.y))));
      expect(g.xTicks[0]).toBe(-g.xm);
      expect(g.xTicks[g.xTicks.length - 1]).toBe(g.xm);
      expect(g.ql.map((q) => q.box)).toEqual(["behind_gaining", "ahead_gaining", "behind_slipping", "ahead_slowing"]);
      const boxes = g.labels.map((l) => labelBox(l, l.text.length * (l.strong ? 7 : 6.6)));
      for (let i = 0; i < boxes.length; i++) {
        for (let j = i + 1; j < boxes.length; j++) expect(overlap(boxes[i], boxes[j])).toBe(false);
        for (const d of g.dots) expect(overlap(boxes[i], { x: d.cx - g.r, y: d.cy - g.r, w: 2 * g.r, h: 2 * g.r })).toBe(false);
      }
      expect(g.labels.length + g.hidden).toBe(pts.length);
    });
  }
  it("the axes grow to hold the 8-week paths too", () => {
    const far = [{ ...pts[0], path: [[-48, 9.2], [pts[0].x, pts[0].y]] as [number, number][] }];
    const g = rotMapLayout(far, 900, false);
    expect(g.xm).toBe(50);
    expect(g.ym).toBe(10);
    expect(g.labels).toEqual([]);
  });
  it("the map draws at the box's width; the how-to-read box is one line under it; a dot's card gives box, rank and both figures", () => {
    boxW = 820;
    wrap(<MapRot m={M} mine={new Set([M.rows[0].slug])} cards={1} />);
    const svg = screen.getByTestId("rot-map");
    expect(svg.getAttribute("viewBox")).toMatch(/^0 0 820 \d+$/);
    expect(svg.querySelectorAll(".rp-q")).toHaveLength(4);
    expect(svg.querySelectorAll("text.spx-rql")).toHaveLength(4);
    expect(document.querySelector(".rp-howmap.spx-howmap-l")!.textContent).toBe("→ ahead of the average over 6 months ↑ gaining on it over the last month ↻ groups usually go round clockwise");
    expect(document.querySelector(".rp-mapwrap")!.className).toContain("spx-rmapw");
    const a = svg.querySelector("a.spx-md")!;
    fireEvent.focus(a);
    expect(screen.getByRole("tooltip").textContent).toMatch(/· rank \d+ of \d+.*against the average over 6 months.*over the last month/);
    fireEvent.click(screen.getByRole("button", { name: "Show 8-week paths" }));
    expect(svg.querySelectorAll("path.spx-rpath").length).toBeGreaterThan(0);
  });
});

describe("4.3d: Rotation's rank moves, from where to where", () => {
  it("each row: its rank 4 weeks ago and now on one scale (rank 1 on the right); both lists side by side; the key under them", () => {
    const up = rankMoveRows(M, true), dn = rankMoveRows(M, false);
    for (const r of up.rows) { expect(r.then - r.now).toBe(r.mv); expect(r.pos[1]).toBeGreaterThan(r.pos[0]); }
    for (const r of dn.rows) { expect(r.now - r.then).toBe(r.mv); expect(r.pos[1]).toBeLessThan(r.pos[0]); }
    wrap(<RankMovesRot m={M} mine={new Set()} cards={1} />);
    const cols = document.querySelectorAll(".spx-rmv-cols > .spx-rmv-col");
    expect([...cols].map((c) => c.className)).toEqual(["spx-rmv-col is-up", "spx-rmv-col is-dn"]);
    expect(cols[0].querySelector(".spx-rmv-cap")!.textContent).toBe("Climbed mostplaces gained");
    expect([...cols[0].querySelectorAll(".spx-rmv-ax span")].map((s) => s.textContent)).toEqual([String(up.of), "weaker", "stronger", "1"]);
    const row = cols[0].querySelector(".spx-rmv-r")!, r0 = up.rows[0];
    expect(row.getAttribute("aria-label")).toMatch(new RegExp(`: rank ${r0.then} to ${r0.now}, up ${r0.mv}$`));
    expect(row.querySelector(".spx-rmv-v")!.textContent).toBe(`▲${r0.mv}${r0.then} → ${r0.now}`);
    expect((row.querySelector(".spx-rmv-t i.to") as HTMLElement).style.left).toBe(r0.pos[1].toFixed(2) + "%");
    expect(document.querySelector(".spx-rmv-key")!.textContent).toMatch(/^ 4 weeks ago.*now \(.*\) · rank 1 is the strongest, on the right$/);
    expect(document.querySelector(".rp-moves.spx-rmv-host > .rp-mvcards")).toBeTruthy();   // the note card, full width below
    fireEvent.focus(row);
    expect(screen.getByRole("tooltip").textContent).toMatch(new RegExp(`Rank ${r0.then} → ${r0.now} of ${up.of}.*page →$`));
  });
});

describe("T14: short verdicts, the sentence on hover", () => {
  it("Pulse's Read together cell shows a few words; the sentence is its title", () => {
    const g = (v: string) => ({ name: "x", companies: 10, declared: 10, vsMarket: v }) as never;
    const cases: [Parameters<typeof readTogether>[0], string[], string][] = [["weak", ["Ahead", "Ahead", "Behind"], "Results ahead, price behind"], ["weak", ["Behind"], "Both behind"], ["strong", ["Ahead"], "Both ahead"], ["strong", ["Behind"], "Price ahead, results behind"], ["weak", ["In line"], "Results in line"]];
    for (const [side, vs, short] of cases) {
      const out = readTogether(side, vs.map(g))!;
      expect(out.short).toBe(short);
      expect(out.text.length).toBeGreaterThan(out.short.length);
    }
  });
  it("Rotation's Read together: a short verdict for every reading", () => {
    for (const k of Object.keys(READ_SENTENCE) as (keyof typeof READ_SENTENCE)[]) { expect(READ_SHORT[k]).toBeTruthy(); expect(READ_SHORT[k].split(" ").length).toBeLessThanOrEqual(5); }
  });
  it("On Sector Pulse: only the chip shows; the line it rests on is its title", () => {
    const pulse = new Map(B.rows.map((r) => [r.slug, r]));
    const mv = movedRows(M);
    expect(mv.length).toBeGreaterThan(0);
    wrap(<ChangedRot m={M} mine={new Set()} pulse={pulse} />);
    const cell = document.querySelector(".rp-agree")!;
    const a = onPulse(mv[0].from, mv[0].to, pulse.get(mv[0].r.slug))!;
    expect(a).toBeTruthy();
    expect(cell.textContent).toBe(a.chip);
    expect(cell.getAttribute("title")).toBe(`${a.chip}: ${a.line}`);
  });
});

describe("The cycle", () => {
  it("four stages with their counts; no 'what to watch' paragraphs on the page: each stage's i holds it", () => {
    wrap(<Cycle b={B} />);
    expect(document.querySelectorAll(".sp-cyc")).toHaveLength(4);
    expect(document.querySelector(".sp-cyc-next")).toBeNull();
    expect(document.querySelector("#sp-cycle")?.closest("section")?.querySelector(".sp-note")).toBeFalsy();
    const first = document.querySelector(".sp-cyc .sp-cyc-h")!;
    fireEvent.click(within(first as HTMLElement).getAllByRole("button")[0]);
    expect(document.body.textContent).toContain("What to watch next:");
  });
});

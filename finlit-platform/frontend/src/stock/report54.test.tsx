// @vitest-environment jsdom
// Developer file 54 (founder, 29 Nov 2026, 3:11 am): "1. remove the bubble on the company report and see how we can improve the boxes beside it (content
// wise). 2. the Sector Pulse and Rotation are leaving a lot of black/white space and don't feel impressive."
import { readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import ferrous from "../lib/__fixtures__/sectors/ferrous-metals.json";
import type { GroupRow, IndustryPage } from "../lib/sectors";
import type { RotationCard } from "../lib/rotation";
import type { Row } from "../lib/screener";
import { againstLine, othersRange, peerTable, rankWord, sizeWords, sortPeers } from "../lib/peerCompare";

vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async (p: string) => { throw Object.assign(new Error("not stood in: " + p), { status: 503 }); }) }));
import { PeerBoxes } from "./pack/PeerBoxes";
import { PulseView, RotationView, boxRuns, lastSix, orderNotes, tailGeometry } from "./pack/IndustryNow";

const read = (p: string) => readFileSync(join(resolve(__dirname, ".."), p), "utf8");
const row = (symbol: string, name: string, o: Partial<Row>): Row => ({ symbol, name, pe: null, roe: null, sales_cagr: null, debt_to_equity: null, return_1y: null, market_cap: null, ...o } as Row);
// the live screener figures of 26 Nov 2026 for Reliance and its five peers
const U: Row[] = [
  row("RELIANCE", "Reliance Industries Ltd", { market_cap: 1889413, pe: 22.6, roe: 8.7, sales_cagr: 17.2, debt_to_equity: 0.41, return_1y: -10.9 }),
  row("IOC", "Indian Oil Corporation Ltd", { market_cap: 204000, pe: 4.4, roe: 20.3, sales_cagr: 11.6, debt_to_equity: 0.6, return_1y: -13.4 }),
  row("BPCL", "Bharat Petroleum Corporation Ltd", { market_cap: 133000, pe: 8.5, roe: 15.6, sales_cagr: 11.4, debt_to_equity: 0.5, return_1y: -13.1 }),
  row("HINDPETRO", "Hindustan Petroleum Corporation Ltd", { market_cap: 82102, pe: 57.2, roe: 2.7, sales_cagr: 12.1, debt_to_equity: 1.31, return_1y: -17.2 }),
  row("MRPL", "Mangalore Refinery & Petrochemicals Ltd", { market_cap: 29251, pe: 6.6, roe: 25.9, sales_cagr: 15.6, debt_to_equity: 0.54, return_1y: 3.9 }),
  row("CHENNPETRO", "Chennai Petroleum Corporation Ltd", { market_cap: 20461, pe: 3.6, roe: 42.0, sales_cagr: 13.4, debt_to_equity: 0.16, return_1y: 53.3 }),
];
const seeds = U.map((r) => ({ symbol: r.symbol, name: r.name }));
afterEach(cleanup);

describe("13 · The peers' figures and words (lib/peerCompare)", () => {
  const cos = peerTable(U, seeds);
  it("ranks are counted from the nearer end, with the others' range", () => {
    expect(["market_cap", "pe", "roe", "sales_cagr", "debt_to_equity", "return_1y"].map((k) => rankWord(cos, k as never, "RELIANCE")))
      .toEqual(["Largest of 6", "2nd highest of 6", "2nd lowest of 6", "Fastest of 6", "2nd least debt of 6", "3rd highest of 6"]);
    expect(othersRange(cos, "pe", "RELIANCE")).toBe("others 3.6× to 57.2×");
    expect(othersRange(cos, "return_1y", "RELIANCE")).toBe("others −17.2% to +53.3%");
  });
  it("each peer's line: its size against the company, then the two measures where they sit furthest apart, both figures; never better or worse", () => {
    expect(againstLine(cos, "IOC", "RELIANCE", "Reliance", "IOC")).toBe("IOC is 11% of Reliance's market value, has grown its sales more slowly (11.6% against 17.2%) and is priced at fewer times its profit (4.4× against 22.6×).");
    expect(againstLine(cos, "CHENNPETRO", "RELIANCE", "Reliance", "CHENNPETRO")).toBe("CHENNPETRO is 1.1% of Reliance's market value, is priced at fewer times its profit (3.6× against 22.6×) and earns more on shareholders' money (42.0% against 8.7%).");
    expect(cos.slice(1).map((c) => againstLine(cos, c.symbol, "RELIANCE", "Reliance", c.symbol)).join(" ")).not.toMatch(/\b(better|worse|buy|sell|cheap|expensive)\b/i);
    expect(sizeWords(3000, 1000, "X")).toBe("3.0 times X's market value");
  });
  it("a loss has no P/E; without the screener's row, the peer list's own figures stand in", () => {
    const t = peerTable([row("A", "A Ltd", { pe: -4, market_cap: 10 })], [{ symbol: "A" }, { symbol: "B", name: "B Ltd", market_cap: 50, pe: 12, roe: 9 }]);
    expect(t[0].v.pe).toBeNull(); expect(t[0].loss).toBe(true); expect(rankWord(t, "pe", "A")).toBe("A loss, so no P/E");
    expect(t[1].v).toMatchObject({ market_cap: 50, pe: 12, roe: 9, sales_cagr: null });
    expect(sortPeers(peerTable(U, seeds), "roe").map((c) => c.symbol)[0]).toBe("CHENNPETRO");
  });
});

// Task #502 (dev pack 44, D1): the figures come with the peers answer (`figures`), not from the screener list.
const FIGS = Object.fromEntries(U.map((r) => [r.symbol, { market_cap: r.market_cap, pe: r.pe, roe: r.roe, sales_cagr: r.sales_cagr, debt_to_equity: r.debt_to_equity, return_1y: r.return_1y, as_of: "2026-11-26" }]));
const ui = (showScores: boolean, prism?: Record<string, { prism_final: number | null; prism_label: string | null }>) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>
  <PeerBoxes self="RELIANCE" selfName="Reliance Industries Ltd" short="Reliance" me={{ market_cap: 1889413, pe: 22.6, roe: 8.7 }} peers={U.slice(1).map((r) => ({ symbol: r.symbol, name: r.name, market_cap: r.market_cap, pe: r.pe, roe: r.roe }))}
    data={{ figures: FIGS, prism: prism ? Object.fromEntries(Object.entries(prism).map(([k, v]) => [k, { prism_status: "RATED", prism_st_score: null, prism_lt_score: null, prism_tech_at: null, scored_at: null, ...v }])) : prism }} showScores={showScores} />
</MemoryRouter></QueryClientProvider>);
describe("13 · Its closest peers: no bubble; the ranks and one box a company", () => {
  it("six rank tiles, then the company and its five peers, each peer with its line against the company behind ⌄; sorting reorders the peers", async () => {
    ui(false);
    await screen.findByText("Largest of 6");   // task #725 (change 50): the figures' date line moved into the table's dot, so the first rank stands for the figures having come
    const tiles = [...document.querySelectorAll(".pc54-t")];
    expect(tiles.map((t) => t.querySelector(".pc54-r")!.textContent)).toEqual(["Largest of 6", "2nd highest of 6", "2nd lowest of 6", "Fastest of 6", "2nd least debt of 6", "3rd highest of 6"]);
    const rows = [...document.querySelectorAll(".pc54-row")];
    expect(rows).toHaveLength(6);
    expect(rows[0].classList.contains("me")).toBe(true);
    expect([...document.querySelectorAll("a.pc54-go")].map((r) => r.getAttribute("href"))).toEqual(["/stocks/IOC", "/stocks/BPCL", "/stocks/HINDPETRO", "/stocks/MRPL", "/stocks/CHENNPETRO"]);
    expect([...document.querySelectorAll(".pc54-li:not(.me) .pc54-vs")].every((r) => /^Against Reliance.+ is .*\.$/.test(r.textContent ?? ""))).toBe(true);
    expect(document.querySelector(".pc54-head")!.textContent).not.toContain("Fundamental");
    fireEvent.change(screen.getByRole("combobox", { name: /Sort the peers by/ }), { target: { value: "roe" } });
    expect([...document.querySelectorAll("a.pc54-go")].map((r) => r.getAttribute("href"))[0]).toBe("/stocks/CHENNPETRO");
  });
  it("the Prism column only for a plan that has it, as the one score badge (task #542 item 54: a whole number)", async () => {
    ui(true, { RELIANCE: { prism_final: 57.3, prism_label: "AVERAGE" }, IOC: { prism_final: 86.4, prism_label: "STRONG" } });
    await screen.findByText("Largest of 6");   // task #725 (change 50): the figures' date line moved into the table's dot, so the first rank stands for the figures having come
    expect(document.querySelector(".pc54-head")!.textContent).toContain("Fundamental");
    expect(within(document.querySelector(".pc54-row.me") as HTMLElement).getByText("57")).toBeTruthy();
  });
  it("the section draws no bubble map; the class names are the section's own (a bare `sc` is a global class that laid the list out in a row)", () => {
    const s3 = read("stock/Sections3.tsx"), pb = read("stock/pack/PeerBoxes.tsx");
    expect(s3).not.toMatch(/orbit-card|Bubble size shows market value|radialGradient id="orb"/);
    expect(s3).toContain("const closest = <PeerBoxes ");
    expect(pb).not.toMatch(/["' ]sc["' ]/);
    const css = read("stock/pack/peers54.css");
    expect(css).toContain(".pc54-list { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; }");
  });
});

const P = ferrous as unknown as IndustryPage;
const card = (o: Partial<RotationCard> = {}): RotationCard => ({ corner: "ahead_slowing", corner_name: "Ahead but slowing", weeks_in_corner: 1, previous_corner_name: "Ahead and gaining", rank: 2, ranked: 37, rank_change_1w: 4,
  strength_pts: 16.3, change_pts: -2.5, breadth: "broad", breadth_above_50: 50, rank_best_26w: 1, rank_worst_26w: 26, corner_meaning: "Ahead over 6 months, but behind the average last month",
  tail: [[4.6, 1, "ahead_gaining"], [11.5, 5.3, "ahead_gaining"], [14.3, 2.7, "ahead_gaining"], [17.4, 6.9, "ahead_gaining"], [16.4, 4.1, "ahead_gaining"], [18.3, 0.3, "ahead_gaining"], [17.7, -0.8, "ahead_slowing"], [16.3, -2.5, "ahead_slowing"]]
    .map(([s, c, k], i) => ({ date: ["2026-10-01", "2026-10-09", "2026-10-16", "2026-10-23", "2026-10-30", "2026-11-06", "2026-11-13", "2026-11-20"][i], strength: s as number, change: c as number, corner: k as never })),
  rank_history: Array.from({ length: 26 }, (_, i) => ({ date: `2026-${String(5 + Math.floor(i / 4)).padStart(2, "0")}-${String(1 + (i % 4) * 7).padStart(2, "0")}`, rank: i < 10 ? 21 - i : 2 + (i % 3), corner: null })),
  ...o } as unknown as RotationCard);
const wrap = (el: React.ReactElement) => render(<MemoryRouter>{el}</MemoryRouter>);
describe("14 · The first two tabs fill the width: the reading and its picture", () => {
  it("Industry now: the state with its date, four tiles, six months drawn with the state strip, and where it is in the cycle", () => {
    wrap(<PulseView g={P as unknown as GroupRow} page={P} ind="Ferrous Metals" />);
    const v = document.getElementById("ws-now")!;
    expect(v.classList.contains("ws54")).toBe(true);
    expect(v.textContent).toContain("since 21 Sep 2026");
    expect(v.querySelectorAll(".ws54-tile")).toHaveLength(4);
    expect(v.querySelector(".ws54-chart")!.getAttribute("aria-label")).toBe("Ferrous Metals: stocks above their medium trend out of 100 each day for six months, 14 at the latest close; now Below trend");
    expect(v.querySelectorAll(".ws54-chart rect[fill]").length).toBe(lastSix(P).bands.length);
    expect([...v.querySelectorAll(".ws54-cycle li")].map((li) => li.textContent)).toEqual(["Below trendhere on 29 Oct", "Bouncing backcan come next", "Rising together ", "Losing steam "]);   // task #542 item 59b, c: the date of the reading; can come next
    expect(screen.getByRole("link", { name: "Open the Ferrous Metals page →" }).getAttribute("href")).toBe(`/sectors/${P.slug}`);
  });
  it("six months: the last 126 sessions, older bands cut to the first day", () => {
    const s = lastSix(P);
    expect(s.history.dates).toHaveLength(126); expect(s.history.dates[125]).toBe("2026-10-29");
    expect(s.bands.every((b) => b.from >= s.history.dates[0] && b.to >= s.history.dates[0])).toBe(true);
  });
  it("Against other industries: the box, what it means, four tiles, the path on the rotation map one dot a week, and the rank over 26 weeks", () => {
    wrap(<RotationView rot={card()} ind="Petroleum Products" />);
    const v = document.getElementById("ws-rot")!;
    expect(v.textContent).toContain("1 week in this box, after Ahead and gaining");
    expect(v.textContent).toContain("This boxAhead over 6 months, but behind the average last month.");
    expect([...v.querySelectorAll(".ws54-tile b")].map((b) => b.textContent)).toEqual(["2 of 37 ▲4", "+16.3 pts", "−2.5 pts", "Most"]);
    expect(v.querySelectorAll(".ws54-quad circle")).toHaveLength(8);
    expect(v.querySelector(".ws54-mapnote")!.textContent).toMatch(/^8 weeks, .* It moved from Ahead and gaining to Ahead but slowing\.$/);
    expect(v.querySelector(".ws54-rank")).toBeTruthy();
  });
  it("Against other industries, the upgrade: where the box sits in the usual order, what to watch next, and the weekly readings box by box", () => {
    wrap(<RotationView rot={card()} ind="Petroleum Products" />);
    const v = document.getElementById("ws-rot")!;
    expect([...v.querySelectorAll(".ws54-order li")].map((li) => li.textContent)).toEqual(["↑Behind but gaining\u00a0", "↗Ahead and gainingcame from here", "→Ahead but slowinghere now", "↘Behind and slowingcan come next"]);
    expect(v.querySelector(".ws54-order li.on")!.textContent).toContain("Ahead but slowing");
    expect(v.querySelector(".ws54-watch")!.textContent).toBe("What to watch nextDoes it start gaining again, or lose its lead?");
    expect([...v.querySelectorAll(".ws54-runs li")].map((li) => li.textContent)).toEqual(["↗Ahead and gaining1 Oct to 6 Nov · 6 weeks", "→Ahead but slowing13 Nov to 20 Nov · 2 weeks"]);
    // each enlarge arrow has a strip of its own, so it never sits on the newest point
    expect([...v.querySelectorAll(".cz")].every((z) => z.classList.contains("cz-r"))).toBe(true);
  });
  it("the runs and the order's notes", () => {
    expect(boxRuns([{ date: "a", corner: "ahead_gaining" }, { date: "b", corner: "middle" }, { date: "c", corner: "middle" }, { date: "d", corner: "ahead_gaining" }]))
      .toEqual([{ corner: "ahead_gaining", from: "a", to: "a", weeks: 1 }, { corner: "middle", from: "b", to: "c", weeks: 2 }, { corner: "ahead_gaining", from: "d", to: "d", weeks: 1 }]);
    expect(boxRuns([])).toEqual([]);
    // after Behind and slipping the order starts again; a box it came from that is also the usual next says where it came from
    expect(orderNotes("behind_slipping", null)).toEqual({ behind_gaining: "can come next", ahead_gaining: "", ahead_slowing: "", behind_slipping: "here now" });
    expect(orderNotes("ahead_gaining", "ahead_slowing")).toEqual({ behind_gaining: "", ahead_gaining: "here now", ahead_slowing: "came from here", behind_slipping: "" });
  });
  it("the map's axes have their own scales (at least ±6 and ±3 points), the average industry in the middle", () => {
    const g = tailGeometry([{ strength: 18.3, change: 0.3 }, { strength: 4.6, change: -2.5 }], 300, 30);
    expect(g.x(0)).toBe(150); expect(g.y(0)).toBe(150);
    expect(g.sx).toBeCloseTo(21.96); expect(g.sy).toBeCloseTo(3.9);
    expect(g.x(18.3)).toBeLessThan(300); expect(g.y(-2.5)).toBeGreaterThan(150);
  });
  it("without a reading: the note, and no picture", () => {
    wrap(<RotationView rot={undefined} ind="X" />);
    expect(document.getElementById("ws-rot")!.textContent).toContain("No rotation reading for this industry yet");
    expect(document.querySelector(".ws54-viz")).toBeNull();
  });
  it("styles: two halves on a wide screen, one column below 1000 px; WhereStands no longer caps a tab at 760 px", () => {
    const css = read("stock/pack/stands.css");
    expect(css).toContain(".ws54 { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr); gap: 16px; align-items: stretch; }");
    expect(css).toContain("@media (max-width: 1000px) { .ws54 { grid-template-columns: minmax(0, 1fr); } }");
    expect(read("stock/pack/WhereStands.tsx")).not.toContain("ws-wide");
    expect(read("stock/pack/WhereStands.tsx")).toContain("const now = <PulseView g={g} page={page} ind={ind} />;");
  });
});

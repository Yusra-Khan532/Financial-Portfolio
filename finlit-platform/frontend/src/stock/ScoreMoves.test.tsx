// @vitest-environment jsdom
// "How the scores have moved" (task #216, company report handover README 2.3; the chart rules of tasks #126 and #160 that stay): under the Prism card;
// 1 week on load, 2 weeks and 1 month redraw both charts, the legend and the lead line; the lead line names the biggest move and what did not move; two
// charts (business 0 to 100 with a dashed line at 50, technical −100 to +100 with a dashed line at 0); a legend row per line with the latest value and the
// change over the window; hover / arrow keys show the date and every line's value; solid and hollow dots; a footnote with the recording start.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const hist = vi.hoisted(() => ({ points: [] as unknown[] }));
vi.mock("../lib/premium", () => ({ useGold: () => true }));
vi.mock("../components/ChartZoom", () => ({ ChartZoom: ({ children }: { children: React.ReactNode }) => <>{children}</> }));
vi.mock("../lib/prismHistory", async (orig) => ({ ...(await orig<typeof import("../lib/prismHistory")>()), usePrismHistory: () => ({ data: { points: hist.points }, isLoading: false, isError: false }) }));
import { ScoreMoves, ScoreMovesCard } from "./ScoreMoves";
import type { HistPoint } from "../lib/prismHistory";
import { inRange, leadLine, windowMoves } from "../lib/scoreMoves";

afterEach(cleanup);
const day = (n: number) => new Date(Date.UTC(2026, 10, 1) + n * 86_400_000).toISOString().slice(0, 10);
const none = { fundamental: null, valuation: null, quality: null, risk: null };
// six days (1 to 6 Nov); the business scores are re-rated on the first, the fourth and the last day; the technical views are read every day
const pts: HistPoint[] = Array.from({ length: 6 }, (_, i) => ({ day: day(i), modelVersion: "1", final: 60, label: "HEALTHY", status: "RATED",
  parts: [0, 3, 5].includes(i) ? { fundamental: 76 - i * 2, valuation: 83, quality: 100, risk: 82 } : none, shortTerm: 10 + i * 6, longTerm: 18 + i }));
// 20 days (1 to 20 Nov): one week holds 14 to 20 Nov, two weeks 7 to 20 Nov, one month all of it; the long-term view moves most over the month
const long: HistPoint[] = Array.from({ length: 20 }, (_, i) => ({ day: day(i), modelVersion: "1", final: i < 10 ? 55 : 58.5, label: "AVERAGE", status: "RATED",
  parts: [0, 10, 19].includes(i) ? { fundamental: 58.1, valuation: i < 19 ? 38.9 : 36.2, quality: 78.9, risk: 85.6 } : none, shortTerm: 30 - (i % 3), longTerm: -60 + i }));
const open = (p = pts) => render(<ScoreMoves points={p} range="1m" />);

describe("the two charts (rules kept from tasks #126 and #160)", () => {
  it("draws a dot on every recorded day of every line; a day with no new rating shows the rating in force as a hollow dot", () => {
    const { container } = open();
    const panels = container.querySelectorAll(".scm-panel");
    expect(panels).toHaveLength(2);
    expect(panels[0].querySelectorAll(".scm-dot")).toHaveLength(6 * 5);
    expect(panels[0].querySelectorAll(".scm-dot.carried")).toHaveLength(3 * 4);
    expect(panels[1].querySelectorAll(".scm-dot")).toHaveLength(6 * 2);
    expect(panels[0].querySelectorAll(".scm-dot title")).toHaveLength(0);   // task #502 C3: no browser tooltip box over the lines
  });
  it("business scores are steps and the technical views a curve; dashed lines at 50 and at 0", () => {
    const { container } = open();
    const [biz, tech] = [...container.querySelectorAll(".scm-panel")];
    expect([...biz.querySelectorAll(".scm-line path")].every((p) => !/C/.test(p.getAttribute("d") ?? ""))).toBe(true);
    expect([...tech.querySelectorAll(".scm-line path")].some((p) => /C/.test(p.getAttribute("d") ?? ""))).toBe(true);
    expect(biz.querySelector("line.scm-mid")!.getAttribute("stroke-dasharray")).toBe("4 4");
    expect(tech.querySelector("line.scm-mid")!.getAttribute("stroke-dasharray")).toBe("4 4");
    expect(container.querySelectorAll(".scm-mark")).toHaveLength(0);   // the pack's charts carry no re-rating marks: the solid and hollow dots say it
  });
  it("hover or the arrow keys show the date and every line's value that day; a business score between ratings says when it was rated", () => {
    const { container } = open();
    const svg = container.querySelectorAll(".scm-panel svg")[0] as SVGSVGElement;
    fireEvent.focus(svg);
    expect(screen.getAllByRole("status")[0].textContent).toContain("6 Nov 2026");
    fireEvent.keyDown(svg, { key: "Home" }); fireEvent.keyDown(svg, { key: "ArrowRight" });
    const said = screen.getAllByRole("status")[0].textContent ?? "";
    expect(said).toContain("2 Nov 2026"); expect(said).toContain("Valuation 83"); expect(said).toContain("rated 1 Nov");
    for (const n of ["Growth & Profitability", "Quality", "Risk"]) expect(said).toContain(n);
    fireEvent.blur(svg);
    expect(screen.getAllByRole("status").every((s) => s.textContent === "")).toBe(true);
  });
});

// Task #502 C3 (dev pack finlit-dev-44, 2 Dec 2026): "Score history: the hover readout no longer covers the lines"
describe("task #502 C3: the hover readout sits above the plot and in the legend, never over the lines", () => {
  const hoverDay = (container: HTMLElement, k: number, panel = 0) => {
    const svg = container.querySelectorAll(".scm-panel svg")[panel] as SVGSVGElement;
    fireEvent.focus(svg); fireEvent.keyDown(svg, { key: "Home" });
    for (let i = 0; i < k; i++) fireEvent.keyDown(svg, { key: "ArrowRight" });
    return svg;
  };
  it("no floating box is drawn over the plot (the bug: .scm-tip sat on the lines) and no dot carries a <title>", () => {
    const { container } = open();
    hoverDay(container, 2);
    expect(container.querySelector(".scm-tip")).toBeNull();
    expect(container.querySelectorAll(".scm-dot title")).toHaveLength(0);
    for (const st of screen.getAllByRole("status")) expect(st.className).toBe("scm-sr");   // the day's figures are only for screen readers there
  });
  it("a dashed guide marks the hovered day and that day's dots grow from r 4 to 6.5", () => {
    const { container } = open();
    hoverDay(container, 1);
    for (const panel of container.querySelectorAll(".scm-panel")) {
      const g = panel.querySelector("line.scm-guide")!;
      expect(g).toBeTruthy();
      const on = [...panel.querySelectorAll("circle.scm-dot.is-on")];
      expect(on.length).toBeGreaterThan(0);
      for (const c of on) { expect(c.getAttribute("r")).toBe("6.5"); expect(c.getAttribute("cx")).toBe(g.getAttribute("x1")); }
    }
  });
  it("the date shows in a pill in BOTH chart headings, and both legends show that day's values with the period change hidden", () => {
    const { container } = open();
    hoverDay(container, 1, 1);   // hover the technical chart: the business chart follows the same day
    const pills = [...container.querySelectorAll(".scm-c h4 .scm-day")].map((p) => p.textContent);
    expect(pills).toEqual(["2 Nov 2026", "2 Nov 2026"]);
    const lgds = [...container.querySelectorAll(".scm-lgd")];
    expect(lgds.every((l) => l.classList.contains("is-day"))).toBe(true);
    const biz = [...lgds[0].querySelectorAll("li")].map((li) => li.textContent);
    expect(biz).toContain("Valuation83rated 1 Nov");   // 2 Nov: the rating from 1 Nov in force
    const tech = [...lgds[1].querySelectorAll("li")].map((li) => li.textContent);
    expect(tech).toEqual(["Short-term view+16", "Long-term view+19"]);   // 2 Nov readings: 10 + 6, 18 + 1
    expect(container.querySelectorAll(".scm-lgd em.up, .scm-lgd em.down, .scm-lgd em.zero")).toHaveLength(0);
  });
  it("the arrow keys step through the days and leaving or blurring the chart clears the readout", () => {
    const { container } = open();
    const svg = hoverDay(container, 0);
    fireEvent.keyDown(svg, { key: "ArrowRight" }); fireEvent.keyDown(svg, { key: "ArrowRight" });
    expect(container.querySelector(".scm-day")!.textContent).toBe("3 Nov 2026");
    fireEvent.keyDown(svg, { key: "ArrowLeft" });
    expect(container.querySelector(".scm-day")!.textContent).toBe("2 Nov 2026");
    fireEvent.pointerLeave(svg);
    expect(container.querySelector(".scm-day")).toBeNull(); expect(container.querySelector(".scm-guide")).toBeNull();
    hoverDay(container, 3); fireEvent.blur(svg);
    expect(container.querySelector(".scm-day")).toBeNull();
    expect(container.querySelectorAll(".scm-lgd.is-day")).toHaveLength(0);
    expect(container.querySelector(".scm-lgd em")).toBeTruthy();   // the period change is back
  });
  it("the styles: pill at the right end of the heading, gold legend values, guide dashed; light eyebrow at 6.1:1; old box rules gone", () => {
    const css = readFileSync(join(__dirname, "../styles/task502c3.css"), "utf8"), old = readFileSync(join(__dirname, "../styles/scoremoves.css"), "utf8");
    expect(css).toMatch(/\.scm216 \.scm-day \{ margin-left: auto;/);
    expect(css).toMatch(/\.scm216 \.scm-lgd\.is-day b \{ color: var\(--gold\); \}/);
    expect(css).toMatch(/\.scm216 \.scm-guide \{[^}]*stroke-dasharray: 3 3;/);
    expect(css).toMatch(/:root\[data-theme="light"\] \.scm216-card \.scm-eb \{ color: var\(--ui-c1-ink\); \}/);
    expect(readFileSync(join(__dirname, "../styles/ui-tokens.css"), "utf8")).toMatch(/--ui-c1-ink: #1f5fae;/);
    expect(old).not.toMatch(/scm-tip/);
  });
});

describe("README 2.3: range, lead line, legend", () => {
  it("1 week is selected on load; each button redraws both charts, the legend and the lead line", () => {
    hist.points = long;
    const { container } = render(<ScoreMovesCard symbol="X" statement="consolidated" />);
    const btn = (n: string) => screen.getByRole("button", { name: n });
    expect(btn("1 week").getAttribute("aria-pressed")).toBe("true");
    expect(container.querySelectorAll(".scm-panel")[1].querySelectorAll(".scm-rug")).toHaveLength(7);   // 14 to 20 Nov
    const lead1 = container.querySelector(".scm-lead")!.textContent, legend1 = container.querySelector(".scm-lgd")!.textContent;
    expect(container.querySelector(".scm-dl")!.textContent).toBe("14 Nov to 20 Nov 2026 · As of 20 Nov 2026");
    fireEvent.click(btn("2 weeks"));
    expect(container.querySelectorAll(".scm-panel")[1].querySelectorAll(".scm-rug")).toHaveLength(14);
    fireEvent.click(btn("1 month"));
    expect(btn("1 month").getAttribute("aria-pressed")).toBe("true");
    expect(container.querySelectorAll(".scm-panel")[1].querySelectorAll(".scm-rug")).toHaveLength(20);
    expect(container.querySelector(".scm-lead")!.textContent).not.toBe(lead1);
    expect(container.querySelector(".scm-lgd")!.textContent).not.toBe(legend1);
    expect(container.querySelector(".scm-dl")!.textContent).toBe("22 Oct to 20 Nov 2026 · As of 20 Nov 2026 · recording began 1 Nov 2026");
  });
  it("the lead line names the biggest move with its from and to, and lists what did not move", () => {
    const m = windowMoves(long, inRange(long, "1m").points);
    expect(leadLine(m)).toEqual({ biggest: "the Long-term view rose 19 pts, from −60 to −41.", unchanged: "Growth & Profitability, Quality, Risk." });
    expect(leadLine([])).toEqual({ biggest: null, unchanged: null });
  });
  it("a legend row per line: name, latest value, change over the window (▲ green, ▼ red, 0 grey)", () => {
    hist.points = long;
    const { container } = render(<ScoreMovesCard symbol="X" statement="consolidated" />);
    fireEvent.click(screen.getByRole("button", { name: "1 month" }));
    const rows = [...container.querySelectorAll(".scm-lgd li")].map((li) => li.textContent);
    expect(rows).toEqual(["Cumulative fundamental score58.5▲ 3.5", "Growth & Profitability58.10", "Valuation36.2▼ 2.7", "Quality78.90", "Risk85.60", "Short-term view+29▼ 1", "Long-term view−41▲ 19"]);
    expect(container.querySelector(".scm-lgd em.up")).toBeTruthy(); expect(container.querySelector(".scm-lgd em.down")).toBeTruthy(); expect(container.querySelector(".scm-lgd em.zero")).toBeTruthy();
  });
  it("the header, the eyebrow and the footnote with the dot key and the recording start; no Daily/Weekly, no 1M/3M/6M/1Y, no summary sentence", () => {
    hist.points = long;
    const { container } = render(<ScoreMovesCard symbol="X" statement="consolidated" />);
    expect(container.querySelector(".scm-eb")!.textContent).toBe("FinLit Prism · score history");
    expect(container.querySelector("h3")!.textContent).toBe("How the scores have moved");
    expect(container.querySelector(".scm-foot")!.textContent).toMatch(/new rating that day.*earlier rating still holds · Valuation: higher means cheaper · Risk: higher means lower risk$/);   // task #311: no recording date or forecast sentence in the foot
    for (const gone of ["Daily", "Weekly", "1M", "3M", "6M", "1Y", "Business only"]) expect(screen.queryByRole("button", { name: gone })).toBeNull();
    expect(container.textContent).not.toMatch(/Over the last \d/);
  });
  it("the two charts sit side by side and stack under 900 px; the card sits under the Prism card", () => {
    const css = readFileSync(join(__dirname, "../styles/scoremoves.css"), "utf8");
    expect(css).toMatch(/\.scm216 \.scm-two \{ display: grid; grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);/);
    expect(css).toMatch(/@media \(max-width: 899px\) \{ \.scm216 \.scm-two \{ grid-template-columns: minmax\(0, 1fr\); \} \}/);
    const hero = readFileSync(join(__dirname, "Hero.tsx"), "utf8");
    expect(hero.indexOf("<PrismCompare")).toBeLessThan(hero.indexOf("<ScoreMovesCard"));
  });
  it("describes and never advises", () => {
    hist.points = long;
    const { container } = render(<ScoreMovesCard symbol="X" statement="consolidated" />);
    expect((container.textContent ?? "").toLowerCase()).not.toMatch(/\b(buy|sell|hold|accumulate|target|avoid)\b/);
  });
});

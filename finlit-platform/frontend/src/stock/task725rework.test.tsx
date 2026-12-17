// @vitest-environment jsdom
// Task #725 rework (Pranjal Jain, 17 Dec 2026, phone 375 px on /stocks/TCS):
// 1. "How the scores have moved": the Business scores and Technical views charts kept a fixed 569 px width inside a 335 px card, so the y-axis values
//    and the latest days were cut off. Each chart is now drawn at its card's own width (no phone minimum, no sideways scroll), its text stays 12 px.
// 2. The company name in the header was cut ("Tata Consultancy Services Lt…"): it wraps to 2 lines on a phone, never cut with "…".
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("../components/ChartZoom", () => ({ ChartZoom: ({ children }: { children: React.ReactNode }) => <>{children}</> }));
import { ScoreMoves } from "./ScoreMoves";
import type { HistPoint } from "../lib/prismHistory";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
const css = (p: string) => readFileSync(resolve(__dirname, "../styles", p), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const day = (n: number) => new Date(Date.UTC(2026, 10, 17) + n * 86_400_000).toISOString().slice(0, 10);
const none = { fundamental: null, valuation: null, quality: null, risk: null };
const pts: HistPoint[] = Array.from({ length: 22 }, (_, i) => ({ day: day(i), modelVersion: "1", final: 61, label: "HEALTHY", status: "RATED",
  parts: i === 0 ? { fundamental: 78, valuation: 41.2, quality: 88, risk: 84 } : i === 16 ? { fundamental: 79, valuation: 71.7, quality: 88, risk: 85 } : none, shortTerm: -60 + i * 4, longTerm: -40 + i * 2 }));

/** Every element reports `w` px wide, as a 335 px phone card's chart box (317 px inside its padding) does. */
const boxesAre = (w: number) => vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: w, height: 250, top: 0, left: 0, right: w, bottom: 250, x: 0, y: 0, toJSON: () => ({}) } as DOMRect);

describe("point 1: the score charts follow the card's width", () => {
  it("the phone rule that kept each chart 560 px wide and scrolled it sideways is gone", () => {
    const c = css("scoremoves.css");
    expect(c).not.toMatch(/\.scm-panel svg\s*\{[^}]*min-width/);
    expect(c).not.toMatch(/\.scm-panel\s*\{[^}]*overflow-x:\s*auto/);
    expect(c).toMatch(/\.scm-panel svg \{ width: 100%; height: auto;/);
  });
  it("at 317 px each chart is drawn 317 wide: the axis values and the last day sit inside the card, the text keeps its size", () => {
    boxesAre(317);
    const { container } = render(<ScoreMoves points={pts} range="1m" />);
    const svgs = [...container.querySelectorAll(".scm-panel svg")];
    expect(svgs).toHaveLength(2);
    for (const s of svgs) {
      expect(s.getAttribute("viewBox")).toBe("0 0 317 250");
      expect(s.getAttribute("width")).toBe("317");
      // y-axis values drawn at x 36 (inside the card), and every line's last point inside the plot (317 - 16)
      const ax = [...s.querySelectorAll("text.scm-ax")].filter((t) => t.getAttribute("text-anchor") === "end" && /^[−\d]/.test(t.textContent || ""));
      expect(ax.length).toBeGreaterThanOrEqual(5);
      const ends = [...s.querySelectorAll("circle")].map((c) => +c.getAttribute("cx")!);
      expect(Math.max(...ends)).toBeLessThanOrEqual(317 - 16 + 0.01);
    }
    expect([...svgs[0].querySelectorAll("text.scm-ax")].map((t) => t.textContent)).toEqual(expect.arrayContaining(["0", "50", "100"]));
    expect([...svgs[1].querySelectorAll("text.scm-ax")].map((t) => t.textContent)).toEqual(expect.arrayContaining(["−100", "0", "100"]));
  });
  it("on a phone card only the dates that fit are printed (about one per 56 px), the last day always among them", () => {
    boxesAre(317);
    const { container } = render(<ScoreMoves points={pts} range="1m" />);
    const dates = [...container.querySelectorAll(".scm-panel svg")[0].querySelectorAll("text.scm-ax")].filter((t) => /[A-Z][a-z]{2}/.test(t.textContent || ""));
    expect(dates.length).toBeLessThanOrEqual(4);
    expect(dates.at(-1)?.textContent).toBe("8 Dec");
  });
  it("no two dates touch: a week with a weekend gap (11, 14, 15, 16, 17 Dec) at 317 px keeps only dates with 8 px between them, 17 Dec last", () => {
    boxesAre(317);
    const wk: HistPoint[] = ["2026-12-11", "2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17"].map((d, i) => ({ ...pts[i], day: d }));
    const { container } = render(<ScoreMoves points={wk} range="1w" />);
    for (const s of container.querySelectorAll(".scm-panel svg")) {
      const spans = [...s.querySelectorAll("text.scm-ax")].filter((t) => /[A-Z][a-z]{2}/.test(t.textContent || "")).map((t) => {
        const x = +t.getAttribute("x")!, w = (t.textContent || "").length * 6.8, a = t.getAttribute("text-anchor");
        return { t: t.textContent, a: a === "start" ? x : a === "end" ? x - w : x - w / 2, b: a === "start" ? x + w : a === "end" ? x : x + w / 2 };
      });
      expect(spans.at(-1)?.t).toBe("17 Dec");
      expect(spans.length).toBeGreaterThanOrEqual(3);
      for (let i = 1; i < spans.length; i++) expect(spans[i].a - spans[i - 1].b).toBeGreaterThanOrEqual(8);
      expect(spans[0].a).toBeGreaterThanOrEqual(0); expect(spans.at(-1)!.b).toBeLessThanOrEqual(317);
    }
  });
  it("on a desktop card the chart is drawn at that card's width too", () => {
    boxesAre(560);
    const { container } = render(<ScoreMoves points={pts} range="1m" />);
    expect(container.querySelector(".scm-panel svg")!.getAttribute("viewBox")).toBe("0 0 560 250");
  });
});

describe("point 2: the company name is never cut", () => {
  it("the header name wraps (balanced) and the slim company bar's name takes up to 2 lines on a phone", () => {
    const c = css("task725a.css");
    expect(c).toMatch(/\.co-report \.hx-d \.hx-name \{ white-space: normal; overflow: visible; text-overflow: clip; text-wrap: balance; \}/);
    expect(c).toMatch(/@media \(max-width: 760px\) \{\s*\.co-report \.mhbar-nm \{[^}]*white-space: normal;[^}]*-webkit-line-clamp: 2;/);
  });
});

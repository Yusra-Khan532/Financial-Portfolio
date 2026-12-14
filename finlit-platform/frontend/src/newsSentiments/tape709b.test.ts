// Task #709, live check of 14 Dec 2026: on the tone tape a day with few filings had a narrow column, and its foot was clipped ("SUN… 5 filin…",
// "M… 3 fi…"). Each day's foot now shortens by its own width (a container query): the count goes first, then the weekday; the whole line stays in its
// hover text and spoken name, so nothing is lost.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(resolve(__dirname, "../styles/news-sentiments.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const tsx = readFileSync(resolve(__dirname, "Masthead.tsx"), "utf8");

describe("task #709: the tone tape's day labels fit their column", () => {
  it("each day is its own size container; a narrow day drops the count, a narrower one the weekday", () => {
    expect(css).toContain(".ns-root .ns-tape__day { container-type: inline-size; }");
    expect(css).toContain(".ns-root .ns-tape__d-short { display: none; }");
    expect(css).toMatch(/@container \(max-width: 200px\) \{ \.ns-root \.ns-tape__count \{ display: none; \} \}/);
    expect(css).toMatch(/@container \(max-width: 104px\) \{ \.ns-root \.ns-tape__d-full \{ display: none; \} \.ns-root \.ns-tape__d-short \{ display: inline; \} \}/);
  });
  it("the short date is the full one without its weekday, and the whole line stays in the hover text and the spoken name", () => {
    expect(tsx).toContain('short = full.replace(/^[A-Za-z]{3} /, "")');
    expect("Sun 13 Dec".replace(/^[A-Za-z]{3} /, "")).toBe("13 Dec");
    expect(tsx).toContain('title={`${full} · ${n} · jump to this day`}');
    expect(tsx).toContain('aria-label={`${full}, ${n}: jump to this day in the feed`}');
    expect(tsx).toContain('<span className="ns-label ns-tape__d-short" aria-hidden="true">{short}</span>');
  });
});

// @vitest-environment jsdom
// Task #709 (V3 "Filing desk" pack, README §5 rules 1-3, DESIGN-SPEC §1): the tone scale in one place, its four words only, Neutral–negative in amber
// (never red), and the pack's colours at 4.5:1 or more on the card in both themes.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { CalmChip } from "./CompanySection";
import { ToneLabel, ToneMeter } from "./primitives";
import { CUT, TONES, TONE_ORDER, ZONES, formatScore, scoreLine, scoreToPercent, toneKey, toneTooltip, whyText } from "./tone";

afterEach(cleanup);
const DIR = join(process.cwd(), "src", "newsSentiments");
const SRC = readdirSync(DIR).filter((f) => /\.tsx?$/.test(f) && !/\.test\./.test(f)).map((f) => [f, readFileSync(join(DIR, f), "utf8")] as const);
const CSS = readFileSync(join(process.cwd(), "src", "styles", "news-sentiments.css"), "utf8");

describe("task #709: the tone scale", () => {
  it("the cut-off is ±0.25, written in one place only", () => {
    expect(CUT).toBe(0.25);
    const defs = SRC.filter(([, t]) => /\b(const|let)\s+CUT\s*=/.test(t)).map(([f]) => f);
    expect(defs).toEqual(["tone.ts"]);
    for (const [f, t] of SRC) expect(t, f).not.toMatch(/[<>]=?\s*-?0\.25\b/);   // nobody compares with the number itself
  });

  it("scores map to the three calm words; no score is Not scored", () => {
    expect([0.26, 0.25, 0, -0.25, -0.26, 1, -1].map(toneKey)).toEqual(["pos", "neu", "neu", "neu", "neg", "pos", "neg"]);
    expect([null, undefined, Number.NaN].map(toneKey)).toEqual(["none", "none", "none"]);
    expect(TONE_ORDER.map((k) => TONES[k].label)).toEqual(["Neutral–negative", "Neutral", "Neutral–positive", "Not scored"]);
  });

  it("only those four words: never Clearly, Strongly, or a plain Positive / Negative, in any source of the page", () => {
    for (const [f, t] of SRC) {
      const words = t.replace(/\/\/[^\n]*|\/\*[\s\S]*?\*\//g, "");
      expect(words, f).not.toMatch(/\b(Clearly|Strongly|clearly_|strongly)\b/);
      expect(words, f).not.toMatch(/(?<![–-])\b(Positive|Negative)\b/);
    }
  });

  it("Neutral–negative is amber in both themes, never the site's red", () => {
    const dark = CSS.match(/--ns-neg: (#[0-9A-Fa-f]{6})/g)!.map((x) => x.slice(-7).toUpperCase());
    expect(dark).toEqual(["#E8B65C", "#8F5B07"]);
    expect(CSS).not.toMatch(/#E46C6C/i);
    expect(TONES.neg.color).toBe("var(--ns-neg)");
  });

  it("scores read with a true minus sign; the gauge's zones follow the cut-off", () => {
    expect([0.574, -0.44, 0, -0.001, null].map(formatScore)).toEqual(["+0.57", "−0.44", "0.00", "0.00", ""]);
    expect([-1, 0, 1, 2, null].map(scoreToPercent)).toEqual([0, 50, 100, 100, 50]);
    expect([...ZONES]).toEqual([37.5, 25, 37.5]);
    expect(scoreLine({ score: null, routine: true })).toBe("Routine");
    expect(scoreLine({ score: null, routine: false })).toBe("Not read");
    expect(whyText({ tone: "none", score: null, routine: true })).toMatch(/^Routine filing: by nature it carries no news/);   // task #736: an answer without a reason
    expect(toneTooltip({ tone: "pos", score: 0.6, routine: false })).toBe("Neutral–positive · score +0.60 on −1 to +1. Wording leans positive (score above +0.25). Describes the wording, not the share.");
  });

  it("the meter lights only its tone's bar; Not scored lights none; the label is always written", () => {
    const { container } = render(<><ToneMeter tone="neg" /><ToneMeter tone="none" /><ToneLabel tone="pos" /></>);
    const meters = container.querySelectorAll(".ns-meter");
    expect([...meters[0].querySelectorAll("i")].map((i) => i.classList.contains("is-lit"))).toEqual([true, false, false]);
    expect(meters[1].querySelectorAll("i.is-lit")).toHaveLength(0);
    expect(container.querySelector(".ns-tone")!.textContent).toBe("Neutral–positive");
  });

  it("the company section's chips use the same calm words (the report's 'Clearly positive' never shows on this page)", () => {
    const { container } = render(<><CalmChip s={{ score: 0.62, band: "clearly_positive" }} /><CalmChip s={{ score: -0.6, band: "clearly_negative" }} /><CalmChip s={{ score: null, band: "routine" }} /></>);
    expect(container.textContent).toBe("+0.62Neutral–positive−0.60Neutral–negativeRoutine filing");
    expect(container.innerHTML).not.toMatch(/Clearly|clearly/);
  });

  it("every text colour of the pack passes 4.5:1 on its card, in dark and in light", () => {
    const hex = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    const lum = (h: string) => { const [r, g, b] = hex(h); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
    const ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
    const block = (sel: string) => CSS.slice(CSS.indexOf(sel), CSS.indexOf("}", CSS.indexOf(sel)));
    const val = (b: string, n: string) => b.match(new RegExp(`--ns-${n}: (#[0-9A-Fa-f]{6})`))![1];
    for (const b of [block(".ns-root {"), block(':root[data-theme="light"] .ns-root {')]) {
      for (const n of ["tx", "tx2", "tx3", "pos", "neu", "neg", "acc"]) expect(ratio(val(b, n), val(b, "panel")), n).toBeGreaterThanOrEqual(4.5);
    }
  });
});

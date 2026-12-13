// Task #660 (UI/UX pack of 13 Dec 2026), part E: the style rules behind two fixes, so they are not lost in a later clean-up.
// The page checks are e2e/width_guard.mjs (/dcf, the sector doc) and e2e/phone_bars.mjs; lib/stuckBars.test.tsx tests the phone bars.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const css = (f: string) => readFileSync(resolve(__dirname, "styles", f), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

describe("task #660 (35-ph1): Learn sector doc tables wrap, and the first column stays in view", () => {
  const s = css("learn640.css");
  it("text cells wrap (the site keeps every td on one line); numbers stay on one line", () => {
    expect(s).toMatch(/\.lk \.kd-t :is\(td, th\) \{ white-space: normal; overflow-wrap: break-word; \}/);
    expect(s).toMatch(/\.lk \.kd-t :is\(td, th\)\.kd-r, [^{]*\{ white-space: nowrap; \}/);
    expect(s).toMatch(/\.lk \.kd-t td:not\(\.kd-r\) \{ text-align: left; \}/);
  });
  it("a table of 3 columns or fewer has no minimum width (the 2-column 'What this business is' was 1,182 px)", () => {
    expect(s).toMatch(/\.lk \.kd-t\.kd-wide:not\(:has\(tr > :nth-child\(4\)\)\) \{ min-width: 0; \}/);
  });
  it("in a wider table the first column is frozen and narrow enough to leave room (it was 587 px in a 317 px box)", () => {
    expect(s).toMatch(/\.lk \.kd-t:has\(tr > :nth-child\(3\)\) tr > :first-child \{ position: sticky; left: 0;[^}]*max-width: 44vw;/);
  });
});

describe("task #660 (SW-5 / E40): the DCF result bar fits a phone", () => {
  it("its row wraps on a phone, so 'See the working' is not pushed past the edge", () => {
    expect(css("dcf-redesign.css")).toMatch(/@media \(max-width:860px\)\{\.dcx-mini\{flex-wrap:wrap;row-gap:6px\}\}/);
  });
});

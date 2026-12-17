// @vitest-environment jsdom
// Task #660 part P. Two shared phone faults found in the row-by-row recheck of 17 Dec:
//  13-ph9: an i whose own position is static (the phone Prism card, so its tip can span the card) had its 44 px tap area placed against the card instead,
//          so the whole Technical card became the i. A static i must keep its tap area on the icon.
//  16-ph5 / 13-d5 / 05-ph1 / 03-ph5 / 04-ph6: a tap focuses the i (that opens the tip) and then clicks it; the click flipped the tip shut, so nothing opened.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Tip } from "./sectors/pack/Common";
import { TAP_MS } from "../lib/floating";

const SRC = join(process.cwd(), "src");
const walk = (d: string, re: RegExp, out: string[] = []): string[] => {
  for (const n of readdirSync(d)) { const p = join(d, n); if (statSync(p).isDirectory()) walk(p, re, out); else if (re.test(n)) out.push(p); }
  return out;
};
const noComments = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const HOOKS = ["info", "sp-i", "chh-b", "dth-i", "pcx-i", "nv-i", "psx-i", "pai2-i", "rcx-i", "cinf-tip", "mf-na-i", "dsc-ib"];

afterEach(() => { cleanup(); vi.useRealTimers(); });
// jsdom has no PointerEvent (React reads pointerType from the native event): the same stand-in as header553.test.tsx
class PE extends MouseEvent { pointerType: string; constructor(t: string, i: PointerEventInit = {}) { super(t, i); this.pointerType = i.pointerType ?? "mouse"; } }
const press = (el: Element, pointerType: string) => fireEvent(el, new PE("pointerdown", { bubbles: true, pointerType }));

describe("13-ph9: an i's tap area stays on the icon", () => {
  it("every sheet that makes an i static also takes its tap area off the inset (so it is not placed against the card)", () => {
    const bad: string[] = [];
    for (const f of walk(join(SRC, "styles"), /\.css$/)) {
      const css = noComments(readFileSync(f, "utf8"));
      for (const m of css.matchAll(/([^{}]+)\{([^}]*)\}/g)) {
        if (!/position:\s*static/.test(m[2])) continue;
        for (const c of HOOKS) {
          if (!new RegExp(`\\.${c}(?![\\w-])(?!\\s*>|\\s+\\S)`).test(m[1].split(",").map((x) => x.trim()).join(","))) continue;
          const fixed = new RegExp(`\\.${c}(?![\\w-])[^{,]*::after\\s*\\{[^}]*inset:\\s*auto`).test(css);
          if (!fixed) bad.push(`${relative(SRC, f)}: ${m[1].trim()}`);
        }
      }
    }
    expect(bad).toEqual([]);
  });
  it("the phone Prism card keeps a 44 x 44 tap area on its i, stronger than the phone-wide inset", () => {
    const css = noComments(readFileSync(join(SRC, "styles/prism-card.css"), "utf8"));
    expect(css).toMatch(/:root \.info\.pcx-i::after \{ inset: auto; width: 44px; height: 44px; \}/);
  });
});

describe("a tap opens a tip and keeps it open", () => {
  it("focus then click (a tap on Android Chrome) leaves the tip open", () => {
    render(<Tip text="What the line shows" />);
    const b = screen.getByRole("button");
    fireEvent.focus(b); fireEvent.click(b);
    expect(document.querySelector(".sp-pop")?.textContent).toBe("What the line shows");   // placed on the next frame, so not yet "visible" to queryByRole
    expect(b.getAttribute("aria-expanded")).toBe("true");
  });
  it("hover then click (a desktop click) leaves it open; a click alone (iOS, no focus) opens it", () => {
    render(<><Tip text="A" label="a" /><Tip text="B" label="b" /></>);
    const a = screen.getByRole("button", { name: "a" }), b = screen.getByRole("button", { name: "b" });
    fireEvent.mouseEnter(a); fireEvent.click(a);
    expect(a.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(b);
    expect(b.getAttribute("aria-expanded")).toBe("true");
  });
  it("a later click on the open tip's i closes it", () => {
    vi.useFakeTimers();
    render(<Tip text="A" />);
    const b = screen.getByRole("button");
    fireEvent.focus(b); fireEvent.click(b);
    act(() => { vi.advanceTimersByTime(TAP_MS + 50); });
    fireEvent.click(b);
    expect(b.getAttribute("aria-expanded")).toBe("false");
  });
  it("no i opens on focus or hover and then flips shut on the same press's click", () => {
    const bad: string[] = [];
    for (const f of walk(SRC, /\.tsx$/)) {
      if (/\.test\.tsx$/.test(f)) continue;
      for (const m of readFileSync(f, "utf8").matchAll(/<InfoButton\b[^\n]*/g)) {
        const line = m[0];
        if (/on(Focus|MouseEnter)=/.test(line) && /onClick=\{\(\) => set\w+\(\((\w+)\) => !\1\)\}/.test(line)) bad.push(`${relative(SRC, f)}: ${line.slice(0, 90)}`);
      }
    }
    expect(bad).toEqual([]);
  });
});

describe("a tip a finger opened stays open", () => {
  it("the browser's mouse-left after a tap does not close it; a tap outside does", () => {
    vi.useFakeTimers();
    render(<Tip text="A" />);
    const b = screen.getByRole("button");
    press(b, "touch"); fireEvent.mouseEnter(b); fireEvent.focus(b); fireEvent.click(b); fireEvent.mouseLeave(b);
    act(() => { vi.advanceTimersByTime(400); });
    expect(b.getAttribute("aria-expanded")).toBe("true");
    fireEvent.mouseDown(document.body);
    expect(b.getAttribute("aria-expanded")).toBe("false");
  });
  it("with a mouse, leaving the i still closes the tip after the short wait", () => {
    vi.useFakeTimers();
    render(<Tip text="A" />);
    const b = screen.getByRole("button");
    press(b, "mouse"); fireEvent.mouseEnter(b); fireEvent.mouseLeave(b);
    act(() => { vi.advanceTimersByTime(400); });
    expect(b.getAttribute("aria-expanded")).toBe("false");
  });
});

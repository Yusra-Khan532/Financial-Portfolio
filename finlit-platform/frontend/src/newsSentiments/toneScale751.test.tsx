// @vitest-environment jsdom
// Task #751 E3 (Chinmay Jain, the change spec): "The tone scale" card is the first block under the News sentiments header, open on arrival, with a
// Hide button; Hide folds it to one line "The tone scale · Show ▾", Show opens it again; its rows, the line under them and Details are word for word
// as before; the questions stay at the foot without the tone scale.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { HelpSection, ToneScaleCard } from "./HelpSection";
import { DISCLAIMER, DISCLAIMER_SHORT } from "./content";
import { TONES, TONE_ORDER } from "./tone";

afterEach(cleanup);
const ADVICE = /\b(buy|sell|hold|reduce|avoid|accumulate|target|best|multibagger|top pick)\b/i;

describe("task #751 E3: the tone scale card", () => {
  it("opens on arrival with its heading, Hide, the four rows and the line under them, word for word", () => {
    const { container } = render(<ToneScaleCard />);
    expect(screen.getByRole("heading", { level: 2, name: "The tone scale" })).toBeTruthy();
    const hide = screen.getByRole("button", { name: "Hide ▴" });
    expect(hide.getAttribute("aria-expanded")).toBe("true");
    const rows = Array.from(container.querySelectorAll(".ns-scale__row"));
    expect(rows.map((r) => r.querySelector(".ns-scale__name")!.textContent)).toEqual(TONE_ORDER.map((k) => TONES[k].label));
    expect(rows.map((r) => r.querySelector(".ns-scale__desc")!.textContent)).toEqual(TONE_ORDER.map((k) => TONES[k].desc));
    expect(container.querySelector(".ns-disclaimer")!.textContent).toContain(DISCLAIMER_SHORT);
    expect(container.textContent).not.toMatch(ADVICE);
  });
  it("Hide folds it to one line, 'The tone scale · Show ▾', and Show opens it again", () => {
    const { container } = render(<ToneScaleCard />);
    fireEvent.click(screen.getByRole("button", { name: "Hide ▴" }));
    expect(container.querySelectorAll(".ns-scale__row").length).toBe(0);
    const bar = screen.getByRole("button", { name: /The tone scale\s*Show ▾/ });
    expect(bar.getAttribute("aria-expanded")).toBe("false");
    expect(container.querySelector(".ns-scale751.is-folded")).toBeTruthy();
    fireEvent.click(bar);
    expect(container.querySelectorAll(".ns-scale__row").length).toBe(4);
    expect(screen.getByRole("button", { name: "Hide ▴" })).toBeTruthy();
  });
  it("Details still opens the full disclaimer", () => {
    render(<ToneScaleCard />);
    fireEvent.click(screen.getByRole("button", { name: "Details" }));
    expect(screen.getByText(DISCLAIMER)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Less" })).toBeTruthy();
  });
  it("the questions stay at the foot, without the tone scale", () => {
    const { container } = render(<HelpSection />);
    expect(screen.getByRole("heading", { level: 2, name: "Questions about this page" })).toBeTruthy();
    expect(container.querySelector(".ns-scale, .ns-scale__row")).toBeNull();
    expect(container.textContent).not.toContain("The tone scale");
  });
  it("the page puts the card right after the header, before the quick views, and keeps the questions at the foot", () => {
    const src = readFileSync(join(__dirname, "NewsSentimentsPage.tsx"), "utf8");
    const m = src.indexOf("<Masthead "), t = src.indexOf("<ToneScaleCard />"), q = src.indexOf('className="ns-quick"'), h = src.indexOf("<HelpSection");
    expect(m).toBeGreaterThan(0);
    expect(t).toBeGreaterThan(m);
    expect(q).toBeGreaterThan(t);
    expect(h).toBeGreaterThan(q);
    expect(src.slice(m, t)).not.toMatch(/<(?!Masthead)[A-Z]\w*[\s/>]/); // nothing else between the header and the card
  });
});

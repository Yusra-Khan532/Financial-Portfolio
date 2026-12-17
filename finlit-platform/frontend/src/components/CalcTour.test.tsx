// @vitest-environment jsdom
// Task #732 (the team's calculators QA report, "Guided tour for the calculator pages"): the shared tour: the chip on a first visit, 4 to 6 steps with a
// counter, Next / Back / Skip, Escape and a click outside, focus on each lit area, remembered per calculator, and the analytics events.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
const sent = vi.hoisted(() => ({ ev: [] as unknown[][] }));
vi.mock("../lib/analytics", () => ({ trackEvent: (...a: unknown[]) => { sent.ev.push(a); } }));
import { CalcTour, TOURS, placeCard } from "./CalcTour";

// jsdom lays nothing out: every element reports one box, so it counts as on the page unless it sits in a hidden panel
beforeEach(() => { sent.ev = []; Element.prototype.getClientRects = function () { return [{}] as unknown as DOMRectList; }; Element.prototype.scrollIntoView = vi.fn(); });
afterEach(() => { cleanup(); localStorage.clear(); });

const STEPS = [{ sel: "#a", title: "The inputs", text: "A" }, { sel: "#b", title: "The answer", text: "B" }, { sel: "#h", title: "Hidden", text: "H" }, { sel: "#c", title: "Save or share", text: "C" }];
const mount = (id = "eps") => render(<><div id="a">inputs</div><div id="b">answer</div><div hidden><div id="h">another tab</div></div><div id="c">save</div><p id="out">outside</p>
  <CalcTour id={id} name="Test calculator" steps={STEPS} /></>);
const card = () => screen.queryByRole("dialog");

describe("task #732: the calculators' guided tour", () => {
  it("offers a 'Take a 30-second tour' chip on the first visit, then steps through the areas with a counter, focus and a lit area", () => {
    mount();
    fireEvent.click(screen.getByRole("button", { name: /Take a 30-second tour/ }));
    expect(card()!.textContent).toMatch(/^1 of 3 · Test calculatorThe inputs/);   // the hidden step (another tab) is left out
    expect(document.activeElement).toBe(document.getElementById("a"));
    expect(document.getElementById("a")!.classList.contains("ctour-on")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(card()!.textContent).toMatch(/^2 of 3/);
    expect(document.getElementById("a")!.classList.contains("ctour-on")).toBe(false);
    expect(document.activeElement).toBe(document.getElementById("b"));
    fireEvent.keyDown(window, { key: "ArrowLeft" });
    expect(card()!.textContent).toMatch(/^1 of 3/);
    fireEvent.keyDown(window, { key: "ArrowRight" }); fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(card()!.textContent).toMatch(/^3 of 3 · Test calculatorSave or share/);
    fireEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(card()).toBeNull();
    expect(localStorage.getItem("finlit.tour.eps")).toBe("done");
    expect(screen.getByRole("button", { name: /^Tour of the Test calculator$/ })).toBeTruthy();   // replay
    expect(sent.ev.map((e) => (e[1] as { action: string }).action)).toEqual(["start", "step", "step", "step", "finish"]);   // step 2 is seen twice (Back, then forward again)
  });

  it("Skip, Escape or a click outside closes it and remembers 'dismissed' for that calculator only", () => {
    mount("dcf");
    fireEvent.click(screen.getByRole("button", { name: /Take a 30-second tour/ }));
    fireEvent.keyDown(window, { key: "Escape" });
    expect(card()).toBeNull();
    expect(localStorage.getItem("finlit.tour.dcf")).toBe("dismissed");
    expect(localStorage.getItem("finlit.tour.eps")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^Tour/ }));
    act(() => { fireEvent.pointerDown(document.getElementById("out")!); });
    expect(card()).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^Tour/ }));
    fireEvent.click(screen.getByRole("button", { name: "Skip" }));
    expect(card()).toBeNull();
    expect(sent.ev.filter((e) => (e[1] as { action: string }).action === "skip")).toHaveLength(3);
  });

  it("places the card under the area, or above it when there is no room, inside the window, never over the area", () => {
    expect(placeCard({ top: 100, bottom: 200, left: 100, width: 400 }, { w: 340, h: 150 }, { w: 1440, h: 900 })).toEqual({ left: 130, top: 212, side: "below" });
    expect(placeCard({ top: 600, bottom: 800, left: 0, width: 300 }, { w: 340, h: 150 }, { w: 1440, h: 900 })).toEqual({ left: 12, top: 438, side: "above" });
    const p = placeCard({ top: 300, bottom: 600, left: 10, width: 370 }, { w: 340, h: 200 }, { w: 390, h: 844 });
    expect(p.top).toBeGreaterThanOrEqual(600); expect(p.left + 340).toBeLessThanOrEqual(390 - 12);
  });

  it("each calculator has 4 to 6 steps; P/E, DCF and reverse valuation start from a company; reverse valuation explains 'solve for' first; DCF has a terminal-growth step", () => {
    for (const [k, s] of Object.entries(TOURS)) { expect(s.length, k).toBeGreaterThanOrEqual(4); expect(s.length, k).toBeLessThanOrEqual(6); }
    expect(TOURS.eps[0].title).toBe("Start from a company");
    expect(TOURS.dcf[0].title).toBe("Start from a company");
    expect(TOURS.reverse[0].title).toBe("What to solve for");
    expect(TOURS.dcf.some((s) => s.title === "Terminal growth")).toBe(true);
    expect(TOURS.sip[0].title).toBe("Normal or Step-up");
    for (const s of Object.values(TOURS)) expect(s[s.length - 1].title).toBe("Save or share");
    expect(JSON.stringify(TOURS)).not.toMatch(/\b(buy|sell|hold|target price|best)\b/i);
  });
});

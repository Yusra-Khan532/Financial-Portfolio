// @vitest-environment jsdom
// Task #696 (Chinmay, 13 Dec 2026, the Mutual funds list): "when hovered then each pillars shall show the score properly of that pillar and pillar name
// professionally". The P R C Q box was drawn with CSS inside the table cell and, since task #624 (MF-13), opened beside the letters, in the NAV column,
// whose cell painted over it. Each letter now opens the site's shared explanation box: the part's name as its heading, what it looks at, its score out of
// 100 and its reading, and what a high figure means.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { InfoProvider } from "../components/Info";
import { partPop } from "../lib/mfScore";
import { ScoreCell } from "./ScoreCell";

afterEach(cleanup);
// Parag Parikh Flexi Cap Fund, Direct, Growth (122639): its parts as the live API sent them on 14 Dec 2026
const item = { code: 122639, symbol: null, plan: "Direct", group: "EQ-BROAD", final: 58.5, label: "Average", status: "RATED", reason: null, rank: null, rankOf: null, flags: [], confidence: 1,
  pillars: { performance: "Weak", risk: "Strong", cost: "Fair", quality: "Weak" }, pillarScores: { performance: 41.3, risk: 87.7, cost: 63.5, quality: 41.0 } } as never;
const pop = () => document.querySelector(".pop:not([hidden])") as HTMLElement | null;

describe("task #696: each part opens the shared box with its name and its score", () => {
  it("the box: name as heading, what the part looks at, score out of 100 (one decimal, as on the fund page), reading, what high means", () => {
    expect(partPop("performance", "Performance", "Weak", 41.3)).toEqual({
      key: "mfs-part-performance", label: "Performance", what: "Did the fund beat funds like it, over how long, and month after month?",
      lines: [{ k: "Score", t: "41.3 / 100" }, { k: "Reading", t: "Weak" }],
      read: "Higher is better: did better than similar funds. Read against funds of the same category.",
    });
    expect(partPop("risk", "Risk", "Strong", 87.66).lines).toEqual([{ k: "Score", t: "87.7 / 100" }, { k: "Reading", t: "Strong" }]);
  });
  it("never makes up a figure: no figure says so; a part not scored says that alone", () => {
    expect(partPop("cost", "Cost", "Fair", null).lines).toEqual([{ k: "Score", t: "Figure not available" }, { k: "Reading", t: "Fair" }]);
    expect(partPop("quality", "Quality", "Not scored", null).lines).toEqual([{ k: "Score", t: "Not scored" }]);
    expect(partPop("cost", "Cost", null, 12).lines).toEqual([{ k: "Score", t: "12.0 / 100" }, { k: "Reading", t: "Weak" }]);   // the word follows the figure
  });
  it("hover opens it for that part, leaving closes it; focus opens it too (keyboard); Escape closes it", async () => {
    render(<InfoProvider><ScoreCell locked={false} why="" item={item} /></InfoProvider>);
    const [p, r] = [...document.querySelectorAll(".mfs-cell .mfs-part")] as HTMLElement[];
    fireEvent.mouseEnter(p);
    expect(pop()!.textContent).toBe("PerformanceDid the fund beat funds like it, over how long, and month after month?Score 41.3 / 100Reading WeakHigher is better: did better than similar funds. Read against funds of the same category.");
    fireEvent.mouseEnter(r);
    expect(pop()!.querySelector("b")!.textContent).toBe("Risk");
    expect(pop()!.textContent).toContain("Score 87.7 / 100Reading Strong");
    fireEvent.mouseLeave(r);
    await new Promise((res) => setTimeout(res, 220));
    expect(pop()).toBeNull();
    fireEvent.focus(p);
    expect(pop()!.querySelector("b")!.textContent).toBe("Performance");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(pop()).toBeNull();
  });
  it("a tap keeps it open (a phone's made-up mouse leave does not close it)", async () => {
    render(<InfoProvider><ScoreCell locked={false} why="" item={item} /></InfoProvider>);
    const c = document.querySelectorAll(".mfs-cell .mfs-part")[2] as HTMLElement;
    const tap = new MouseEvent("pointerdown", { bubbles: true }); Object.defineProperty(tap, "pointerType", { value: "touch" });   // jsdom has no PointerEvent
    fireEvent(c, tap);
    fireEvent.click(c);
    fireEvent.mouseLeave(c);
    await new Promise((res) => setTimeout(res, 220));
    expect(pop()!.querySelector("b")!.textContent).toBe("Cost");
  });
  it("the box is no longer a CSS box inside the cell, and the letters keep their spoken text", () => {
    render(<InfoProvider><ScoreCell locked={false} why="" item={item} /></InfoProvider>);
    const chips = [...document.querySelectorAll(".mfs-cell .mfs-part")];
    expect(chips.every((c) => !c.hasAttribute("data-tip"))).toBe(true);
    expect(chips.map((c) => c.getAttribute("aria-label"))).toEqual(["Performance 41.3 / 100 · Weak", "Risk 87.7 / 100 · Strong", "Cost 63.5 / 100 · Fair", "Quality 41.0 / 100 · Weak"]);
    expect(screen.getByRole("group").className).toBe("mfs-parts");
  });
  it("below Gold: no letters, so no box and no figure in the page", () => {
    const { container } = render(<InfoProvider><ScoreCell locked={true} why="" item={item} /></InfoProvider>);
    expect(container.querySelector(".mfs-part")).toBeNull();
    expect(container.textContent).not.toMatch(/\d|Weak|Strong|Fair/);
  });
  it("describes, never advises", () => {
    const words = ["performance", "risk", "cost", "quality"].map((k) => JSON.stringify(partPop(k, k, "Fair", 60))).join(" ");
    expect(words).not.toMatch(/\b(buy|sell|hold|avoid|accumulate|target|best|top pick)\b/i);
  });
});

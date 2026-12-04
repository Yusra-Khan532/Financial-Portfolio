// @vitest-environment jsdom
// Task #500: the (i) in the Stock screener's Save screen box. Its words follow the plan's real limit (lib/auth LIMITS, the numbers the server
// enforces) and where the screen is kept; they describe, never advise.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { InfoProvider } from "../Info";
import { LIMITS, limitsFor } from "../../lib/auth";
import { SaveScreenInfo, saveScreenTip } from "./SaveScreenInfo";

afterEach(cleanup);
const all = (max: number, signedIn: boolean) => { const g = saveScreenTip(max, signedIn); return [g.what, ...(g.lines ?? []), g.note].join(" "); };

describe("task #500: what Save screen means", () => {
  it("says the filters are saved, and what else a saved screen keeps", () => {
    const t = all(3, false);
    expect(t).toMatch(/your filters are saved/);
    expect(t).toMatch(/the sort order and the columns shown/);
    expect(t).toMatch(/ready-made screens that are on/);
  });
  it("each plan reads its own limit, the number the server enforces (Free 3, the Silver tier 20, Gold and Platinum 100)", () => {
    expect([LIMITS.basic.screens, LIMITS.silver.screens, LIMITS.gold.screens]).toEqual([3, 20, 100]);
    for (const p of ["basic", "silver", "gold"] as const) expect(all(limitsFor(p).screens, true)).toMatch(new RegExp(`Your plan keeps up to ${LIMITS[p].screens} saved screens\\.`));
    expect(all(1, true)).toMatch(/up to 1 saved screen\./);
  });
  it("says where it is kept: the account when signed in, this browser otherwise", () => {
    expect(all(20, true)).toMatch(/with your account/); expect(all(20, true)).not.toMatch(/this browser/);
    expect(all(3, false)).toMatch(/in this browser only/); expect(all(3, false)).not.toMatch(/with your account/);
  });
  it("describes, never advises (rendered text and source)", () => {
    const src = readFileSync(join(__dirname, "SaveScreenInfo.tsx"), "utf8");
    for (const t of [all(3, false), all(100, true), src]) expect(t).not.toMatch(/\b(buy|sell|hold|target|best|top pick|recommend\w*|forecast|bullish|bearish)\b/i);
  });
  it("is the site's usual (i): hover or keyboard focus opens the explanation headed Save screen", () => {
    render(<InfoProvider><SaveScreenInfo max={20} signedIn /></InfoProvider>);
    const b = screen.getByRole("button", { name: "What is Save screen?" });
    expect(b.className).toBe("info");
    act(() => { fireEvent.focus(b); });
    const pop = document.querySelector(".pop[role=tooltip]") as HTMLElement;
    expect(pop.hidden).toBe(false);
    expect(pop.querySelector("b")?.textContent).toBe("Save screen");
    expect(pop.querySelectorAll(".pop-lines li")).toHaveLength(5);
  });
});

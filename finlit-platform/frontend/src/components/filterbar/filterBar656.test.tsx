// @vitest-environment jsdom
// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), "Filter layout: move filters to the top", the team's words:
// "Filters move from a left column into a full-width bar above the table"; "Hide filters collapses the bar to one line: 'Filters (2) ▾' plus the applied
// pills. Remember the choice per user."; "Sticky: on scroll, the collapsed one-line bar sticks under the site header"; "Mobile (under 768 px): the bar
// becomes a 'Filters (n)' button that opens a bottom sheet; quick screens stay as a horizontally scrolling row"; "Applied filters line. Each active filter
// as a removable pill ('ELSS ✕', 'Plan: Direct ✕') and the live match count"; "More filters panel. Opens under the bar as a grid, not a side drawer".
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { FbChoices, FbDrop, FilterBar } from "./FilterBar";
import { dataChip } from "../../lib/fundChip";

const css = readFileSync(join(__dirname, "../../styles/filterbar656.css"), "utf8");
let phone = false;
beforeEach(() => {
  localStorage.clear(); phone = false;
  vi.stubGlobal("matchMedia", (q: string) => ({ matches: phone && q.includes("767"), media: q, addEventListener() {}, removeEventListener() {} }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

function Bar({ onRemove = () => undefined, onReset = () => undefined }: { onRemove?: () => void; onReset?: () => void }) {
  return <FilterBar id="t" quick={<div role="group" aria-label="Quick screens"><button type="button">ELSS</button></div>} search={<input aria-label="Search" />}
    row={<FbDrop label="Fund type" value="Equity"><FbChoices name="Fund type" items={[{ value: "equity", label: "Equity", count: 268 }, { value: "debt", label: "Debt", count: 40 }]} picked={["equity"]} onPick={() => undefined} /></FbDrop>}
    more={<p>More grid</p>} moreOn={0}
    pills={[{ key: "a", label: "ELSS", onRemove }, { key: "b", label: "Plan: Direct", onRemove: () => undefined }]} count={<><b>142</b> schemes match</>} onReset={onReset} canReset />;
}

describe("task #656: the shared filter bar", () => {
  it("draws quick screens, the filter row with More filters, Reset and Hide filters, and the applied pills with the match count", () => {
    render(<Bar />);
    expect(screen.getByRole("group", { name: "Quick screens" })).toBeTruthy();
    expect(screen.getByLabelText("Search")).toBeTruthy();
    for (const b of [/More filters/, /^Reset$/, /Hide filters/]) expect(screen.getByRole("button", { name: b })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Remove ELSS" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Remove Plan: Direct" })).toBeTruthy();
    expect(screen.getByRole("status").textContent).toBe("142 schemes match");
  });

  it("a pill's ✕ removes that filter; Reset clears them", () => {
    const rm = vi.fn(), rs = vi.fn();
    render(<Bar onRemove={rm} onReset={rs} />);
    fireEvent.click(screen.getByRole("button", { name: "Remove ELSS" })); expect(rm).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Reset" })); expect(rs).toHaveBeenCalledTimes(1);
  });

  it("More filters opens a grid under the bar (not a drawer)", () => {
    render(<Bar />);
    expect(screen.queryByText("More grid")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /More filters/ }));
    const grid = screen.getByRole("group", { name: "More filters" });
    expect(grid.textContent).toBe("More grid");
    expect(grid.closest(".fbar")).toBeTruthy();
    expect(css).toMatch(/\.fb-more \{ display: grid;/);
  });

  it("a drop-down lists its choices with counts", () => {
    render(<Bar />);
    fireEvent.click(screen.getByRole("button", { name: /Fund type/ }));
    expect(screen.getByRole("radio", { name: /Equity/ }).closest("label")!.textContent).toBe("Equity268");
  });

  it("Hide filters collapses the bar to one line, Filters (2) ▾ with the pills; the choice is remembered; the line sticks under the site header", () => {
    const { unmount } = render(<Bar />);
    fireEvent.click(screen.getByRole("button", { name: "Hide filters" }));
    const show = screen.getByRole("button", { name: /Filters \(2\)/ });
    expect(show.textContent).toContain("▾");
    expect(screen.queryByLabelText("Search")).toBeNull();
    expect(screen.getByRole("button", { name: "Remove ELSS" })).toBeTruthy();
    expect(localStorage.getItem("finlit-fbar-t")).toBe("hidden");
    unmount(); render(<Bar />);
    expect(screen.getByRole("button", { name: /Filters \(2\)/ })).toBeTruthy();   // remembered
    expect(css).toMatch(/\.fbar\.fb-min \{ position: sticky; top: var\(--fb-top, 64px\);/);
    fireEvent.click(screen.getByRole("button", { name: /Filters \(2\)/ }));
    expect(screen.getByLabelText("Search")).toBeTruthy();
  });

  it("under 768 px: quick screens stay a row, the bar is a Filters (n) button opening a bottom sheet with every filter drawn open", () => {
    phone = true;
    render(<Bar />);
    expect(screen.getByRole("group", { name: "Quick screens" })).toBeTruthy();
    expect(screen.queryByLabelText("Search")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Filters (2)" }));
    const sheet = screen.getByRole("dialog", { name: "Filters" });
    expect(sheet.getAttribute("aria-modal")).toBe("true");
    expect(sheet.querySelector("fieldset legend")!.textContent).toBe("Fund type: Equity");   // the drop-down drawn open in the sheet
    expect(sheet.textContent).toContain("More grid");
    fireEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(css).toMatch(/\.fb-sheet \{ position: fixed; left: 0; right: 0; bottom: 0;/);
    expect(css).toMatch(/\.fb-phone \.fb-quick \{ overflow-x: auto;/);
  });
});

describe("task #656: the fund pages' data status chip", () => {
  it("names the NAV date, the live schemes it covers and the AUM month", () => {
    expect(dataChip({ dataDate: "2026-12-11", totals: { active: 8385 }, navLate: 0, aumAsOf: "2026-11-30", aumKind: "m" })).toBe("NAVs of 11 Dec 2026 for all 8,385 live schemes · AUM: Nov 2026 month-end");
    expect(dataChip({ dataDate: "2026-12-11", totals: { active: 8385 }, navLate: 41, aumAsOf: "2026-09-30", aumKind: "q" })).toBe("NAVs of 11 Dec 2026 for 8,344 of 8,385 live schemes · AUM: AMFI quarterly average to Sep 2026");
    expect(dataChip({ dataDate: null })).toBeNull();
  });
});

describe("task #656: the More filters choices keep small round buttons", () => {
  it("the from/to box size is for typed boxes only, so the Status radios in the same kind of box stay 16 px", () => {
    expect(css).toMatch(/\.fb-o input \{ flex: none; width: 16px; height: 16px;/);
    expect(css).toContain(".fb-range input:not([type=radio]):not([type=checkbox]) { width: 84px; height: 36px;");
    expect(css).not.toMatch(/\.fb-range input \{/);
  });
});

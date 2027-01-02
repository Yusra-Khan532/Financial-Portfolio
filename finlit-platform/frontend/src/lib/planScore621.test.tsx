// @vitest-environment jsdom
// Task #621 (rework), the reviewer's point 2: while the server was restarting, the Advanced screener's all-companies table said "Not rated yet" for every
// company, RELIANCE included (rated 59), and the score chip said "not rated yet" with "could not load" only in its tooltip. A score that could not be
// read now says "could not load" where it is seen; a real "not rated yet" and a rated company are unchanged.
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { PrismScore } from "../components/screener/cells";
import { COULD_NOT_LOAD_WHY, ScoreChip, rowView, scoreView } from "./planScore";
import { prismCell, prismReason } from "./scorePrism";
import type { Item } from "./scoreScreen";

afterEach(cleanup);

describe("the score chip (lib/planScore)", () => {
  it("a failed Prism request says 'could not load' in the chip itself, not only in its tooltip", () => {
    const v = scoreView("error");
    expect(v.failed).toBe(true);
    render(<ScoreChip v={v} />);
    const chip = screen.getByText("Prism: could not load");
    expect(chip.getAttribute("title")).toBe(COULD_NOT_LOAD_WHY);
    expect(chip.className).toContain("plan-chip-failed");
    expect(screen.queryByText(/not rated yet/)).toBeNull();
  });
  it("a company with no stored rating still says 'not rated yet'; a rated one shows its score", () => {
    render(<ScoreChip v={scoreView(null)} />);
    expect(screen.getByText("Prism: not rated yet").className).not.toContain("plan-chip-failed");
    cleanup();
    render(<ScoreChip v={scoreView({ rated: true, final: 59, label: "AVERAGE" } as never)} />);
    expect(screen.queryByText(/could not load|not rated yet/)).toBeNull();
    expect(document.body.textContent).toContain("59");
  });
  it("a screener row whose ratings could not be read is 'could not load'; an unrated one is 'not rated yet'", () => {
    expect(rowView({ prism_final: null, prism_state: "error" })).toMatchObject({ failed: true, why: COULD_NOT_LOAD_WHY, score: null });
    expect(rowView({ prism_final: null, prism_state: "none" })).toMatchObject({ why: "FinLit Prism has not rated this company yet." });
    expect(rowView({ prism_final: null, prism_state: "none" }).failed).toBeFalsy();
    expect(rowView({ prism_final: 59, prism_label: "AVERAGE", prism_state: "stored" }).score).toBe(59);
  });
});

describe("the Advanced screener's Prism cell", () => {
  const row = (x: Partial<Item>) => ({ symbol: "RELIANCE", name: "Reliance Industries", ...x }) as Item;
  const cell = (r: Item) => render(<MemoryRouter><table><tbody><tr><td><PrismScore r={r} gold /></td></tr></tbody></table></MemoryRouter>);
  it("says 'Could not load' (no Rate now) when the ratings could not be read", () => {
    const r = row({ prism_state: "error", prism_final: null });
    expect(prismCell(r, true)).toBe("error");
    expect(prismReason(r, true)).toMatch(/could not be loaded/);
    cell(r);
    expect(screen.getByText("Could not load")).toBeTruthy();
    expect(screen.queryByText("Not rated yet")).toBeNull();
    expect(screen.queryByRole("link", { name: /Rate RELIANCE/ })).toBeNull();
  });
  it("keeps 'Not rated yet' with Rate now for a company with no stored rating, and the score for a rated one", () => {
    cell(row({ prism_state: "none", prism_final: null }));
    expect(screen.getByText("Not rated yet")).toBeTruthy();
    expect(screen.getByRole("link", { name: /Rate RELIANCE/ })).toBeTruthy();
    cleanup();
    cell(row({ prism_state: "stored", prism_final: 59, prism_label: "AVERAGE", prism_status: "RATED" }));
    expect(screen.queryByText(/Not rated yet|Could not load/)).toBeNull();
    expect(document.body.textContent).toContain("59");
  });
});

describe("29 Dec, N1: the score beside the chart has one decimal and the word of the number shown", () => {
  it.each([[81.8, "81.8", "Strong"], [80.5, "80.5", "Strong"], [79.96, "80.0", "Strong"], [79.6, "79.6", "Healthy"]])("%s reads %s %s, whatever label is stored", (final, n, word) => {
    const { container } = render(<ScoreChip v={scoreView({ rated: true, final, label: "HEALTHY" } as never)} />);
    expect(container.textContent).toContain(n);
    expect(container.textContent).toContain(word);
    expect(container.querySelector("[title]")?.getAttribute("title")).toBe(`Prism Fundamental ${n} out of 100: ${word}. Higher is better.`);
  });
});

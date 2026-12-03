// @vitest-environment jsdom
// Task #493 (developer file 42, A1): removing a portfolio that holds funds says how many and asks whether to move them to another portfolio or delete them
// (the MF page passes onRemoveTo). A page that does not pass it keeps its one-step confirm.
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { TopMoney } from "./TopMoney";
import type { Money } from "../../lib/ledger";

const t: Money = { n: 3, withQty: 3, full: 3, invested: 300, now: 330, gain: 30, today: 0, prev: 0, booked: 0, bookedOk: true, nSales: 0, bad: 0, missing: [], covered: [], noPrice: [], rate: [], rateOn: null };
const list = [{ id: "groww", name: "Groww" }, { id: "coin", name: "TEST Zerodha Coin" }];
const figs = (id: string) => ({ n: id === "coin" ? 4 : id === "groww" ? 2 : 6, now: 100, withQty: 1, gainPct: null });
const show = (onRemoveTo?: (id: string, then: "move" | "delete", to?: string) => void, onRemove = vi.fn()) =>
  render(<TopMoney t={t} all={["A", "B", "C"]} noun={["fund", "funds"]} pick={{ list, cur: "coin", onPick: () => undefined, figs, noun: ["fund", "funds"] }}
    onAddQty={() => undefined} onAddPf={() => undefined} onRename={() => null} onRemove={onRemove} onRemoveTo={onRemoveTo} />);

afterEach(cleanup);

describe("task #493 A1: Remove portfolio", () => {
  it("says how many funds it holds and moves them to the portfolio picked", () => {
    const to = vi.fn();
    show(to);
    fireEvent.click(screen.getByRole("button", { name: "Remove portfolio" }));
    expect(screen.getByRole("alertdialog").textContent).toContain("TEST Zerodha Coin holds 4 funds. What should happen to them?");
    expect(screen.getByRole("combobox", { name: "Portfolio to move them to" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Move 4 funds and remove TEST Zerodha Coin" }));
    expect(to).toHaveBeenCalledWith("coin", "move", "groww");
  });
  it("or deletes them, when the member chooses that", () => {
    const to = vi.fn();
    show(to);
    fireEvent.click(screen.getByRole("button", { name: "Remove portfolio" }));
    fireEvent.click(screen.getByRole("button", { name: "Delete all 4 and remove TEST Zerodha Coin" }));
    expect(to).toHaveBeenCalledWith("coin", "delete", undefined);
  });
  it("a page without the choice keeps its one-step confirm", () => {
    const rm = vi.fn();
    show(undefined, rm);
    fireEvent.click(screen.getByRole("button", { name: "Remove portfolio" }));
    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    expect(rm).toHaveBeenCalledWith("coin");
  });
});

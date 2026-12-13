// @vitest-environment jsdom
// Task #660 (UI/UX pack of 13 Dec 2026, 03-g1, P1): "Add shares accepts quantity -5, 0, 1.5 and 999,999,999 and price -10 or empty - Save stays on, no
// message (nothing was saved in the test). Block negative/zero/fractional quantities and negative prices with a message under the box."
// The same rules now hold where a buy is edited and where a sale is recorded (the same cause: number boxes with min="0" step="any" and no check).
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import LIVE from "../lib/__fixtures__/search-index-20nov.json";
import type { CompanyRow } from "../lib/companySearch";
import { DEFAULT_PF, type Holding } from "../lib/portfolio";
import { AddSharesDialog, priceIssue, qtyIssue, rowIssues, type AddRow } from "./AddShares";
import { EditWindow, SellWindow } from "./EditSell";
import type { LotsProps } from "./HoldingCells";

afterEach(cleanup);
const L = LIVE as unknown as CompanyRow[];
const info = () => ({ size: "Large", close: 100 });
const pfs = [{ id: "default", name: "My portfolio" }];
const row = (qty: string, price: string): AddRow => ({ symbol: "TCS", name: "TCS", date: "2026-12-01", price, qty, pf: "default" });

describe("the rules", () => {
  it("the team's test values: quantity -5, 0, 1.5 and 999,999,999; price -10 or empty", () => {
    expect(qtyIssue("-5")).toBe("Enter a quantity above 0.");
    expect(qtyIssue("0")).toBe("Enter a quantity above 0.");
    expect(qtyIssue("1.5")).toBe("Shares come in whole numbers.");
    expect(qtyIssue("999999999")).toBe("That is more than 10 crore shares: check the number.");
    expect(priceIssue("-10")).toBe("Enter a price above 0.");
    expect(rowIssues(row("10", ""))).toEqual({ price: "Enter the price you paid." });
    expect(rowIssues(row("0", "100")).qty).toBe("Enter a quantity above 0, or leave it blank to follow the share by name.");
  });
  it("fine values pass; a blank quantity still follows the share by name; a row with no company is not judged", () => {
    expect(qtyIssue("25")).toBe(""); expect(priceIssue("812.40")).toBe(""); expect(priceIssue("140000")).toBe("");   // MRF-sized prices are fine
    expect(rowIssues(row("", "100"))).toEqual({});
    expect(rowIssues({ ...row("-5", "-10"), symbol: null })).toEqual({});
  });
});

describe("Add shares", () => {
  it("shows the message under the box and keeps Save off until the row is right", () => {
    const onSave = vi.fn();
    render(<AddSharesDialog tab="search" pre={{ symbol: "AARTIPHARM", name: "Aarti Pharmalabs Ltd", rank: 1000 }} index={L} held={new Set()} info={info} pfs={pfs} defaultPf="default"
      onClose={() => {}} onSave={onSave} onUpload={() => {}} uploadNote={null} />);
    const save = () => screen.getByRole("button", { name: "Save 1 share to portfolio" }) as HTMLButtonElement;
    const qty = screen.getByLabelText("Quantity, row 1") as HTMLInputElement, price = screen.getByLabelText("Price paid, row 1") as HTMLInputElement;
    for (const v of ["-5", "0", "1.5", "999999999"]) {
      fireEvent.change(qty, { target: { value: v } });
      expect(save().disabled, v).toBe(true);
      expect(qty.getAttribute("aria-invalid"), v).toBe("true");
      expect(document.getElementById(qty.getAttribute("aria-describedby")!)!.getAttribute("role")).toBe("alert");
    }
    fireEvent.change(qty, { target: { value: "20" } });
    fireEvent.change(price, { target: { value: "-10" } });
    expect(screen.getByRole("alert").textContent).toBe("Enter a price above 0.");
    expect(save().disabled).toBe(true);
    fireEvent.change(price, { target: { value: "" } });
    expect(screen.getByRole("alert").textContent).toBe("Enter the price you paid.");
    fireEvent.change(price, { target: { value: "812.40" } });
    expect(screen.queryByRole("alert")).toBeNull();
    fireEvent.click(save());
    expect(onSave).toHaveBeenCalledTimes(1);
    expect(qty.step).toBe("1"); expect(qty.min).toBe("1");
  });
});

const H: Holding[] = [{ id: "a", symbol: "TIPSMUSIC", qty: 12, price: 700, date: "2025-01-10", owned: true }];
const lotsOf = (hs: Holding[], over: Partial<LotsProps> = {}): LotsProps => ({ holdings: hs, cur: "all", pfName: () => "My portfolio", nPortfolios: 1, priceOf: () => 815.95,
  changeOf: () => 0, add: vi.fn(), edit: vi.fn(), remove: vi.fn(), goTo: DEFAULT_PF, open: new Set(), onOpen: vi.fn(), focus: null, ...over });

describe("Edit (saved as you type) and Record a sale", () => {
  it("Edit: a wrong quantity or price says why and is not saved; a right one is saved", () => {
    const edit = vi.fn();
    render(<EditWindow p={lotsOf(H, { edit })} symbol="TIPSMUSIC" title="TIPSMUSIC" name="Tips Music Ltd" onClose={() => {}} onRemove={() => {}} />);
    const qty = screen.getByLabelText("Quantity in buy 1 of TIPSMUSIC"), price = screen.getByLabelText("Buy price in buy 1 of TIPSMUSIC");
    fireEvent.change(qty, { target: { value: "1.5" } });
    expect(screen.getByRole("alert").textContent).toBe("Shares come in whole numbers. Not saved.");
    fireEvent.change(price, { target: { value: "-10" } });
    expect(screen.getAllByRole("alert").map((a) => a.textContent)).toContain("Enter a price above 0. Not saved.");
    expect(edit).not.toHaveBeenCalled();
    fireEvent.change(qty, { target: { value: "15" } });
    expect(edit).toHaveBeenCalledWith("a", { qty: 15 });
  });
  it("Record a sale: a fractional or negative quantity and a negative price say why, and Save stays off", () => {
    render(<SellWindow p={lotsOf(H)} symbol="TIPSMUSIC" title="TIPSMUSIC" name="Tips Music Ltd" onClose={() => {}} onSave={() => {}} />);
    const save = screen.getByRole("button", { name: "Save the sale" }) as HTMLButtonElement;
    const [qty, price] = [...document.querySelectorAll<HTMLInputElement>(".pfe-grid input[type=number]")];
    fireEvent.change(qty, { target: { value: "2.5" } });
    expect(screen.getByRole("alert").textContent).toBe("Shares come in whole numbers.");
    expect(save.disabled).toBe(true);
    fireEvent.change(qty, { target: { value: "5" } });
    fireEvent.change(price, { target: { value: "-10" } });
    expect(screen.getByRole("alert").textContent).toBe("Enter a price above 0.");
    expect(save.disabled).toBe(true);
    fireEvent.change(price, { target: { value: "820" } });
    expect(save.disabled).toBe(false);
  });
});

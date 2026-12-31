// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { IpoRows, ListedRows } from "./PhoneIpos";
import type { Issue, Listed } from "./model";

afterEach(cleanup);
const issue = { id: "a", name: "Oswal Cables", board: "mainboard", exchanges: ["NSE"], status: "closed", opensOn: "2026-12-28", closesOn: "2026-12-30", listsOn: "2027-01-04", priceLow: 100, priceHigh: 106, subscribedX: 6.09 } as unknown as Issue;
const listed = { id: "l", name: "Krishna Buildspace", board: "sme", listedOn: "2026-12-30", issuePrice: 136, listingPrice: 140, listingGainPct: 2.94 } as unknown as Listed;

describe("task #660 (F1): the IPOs as rows on a phone", () => {
  it("a row gives the name, the board and the bids, opens the details on a tap, and its tick box compares", () => {
    const open = vi.fn(), cmp = vi.fn();
    render(<IpoRows items={[issue]} today="2027-01-01" compare={[]} onCompare={cmp} onOpen={open} />);
    const b = screen.getByRole("button"); expect(b.textContent).toContain("Oswal Cables"); expect(b.textContent).toContain("Mainboard"); expect(b.textContent).toContain("Bids 6.09x");
    fireEvent.click(b); expect(open).toHaveBeenCalledWith("a", b);
    fireEvent.click(screen.getByRole("checkbox", { name: "Compare Oswal Cables" })); expect(cmp).toHaveBeenCalledWith("a");
  });
  it("a blank says why: bids not recorded; an upcoming IPO shows none; a fourth compare is closed", () => {
    const { rerender } = render(<IpoRows items={[{ ...issue, subscribedX: null }]} today="2027-01-01" compare={["x", "y", "z"]} onCompare={() => {}} onOpen={() => {}} />);
    expect(screen.getByRole("button").textContent).toContain("Bids not recorded yet"); expect((screen.getByRole("checkbox") as HTMLInputElement).disabled).toBe(true);
    rerender(<IpoRows items={[{ ...issue, status: "upcoming", subscribedX: null }]} today="2026-12-20" compare={[]} onCompare={() => {}} onOpen={() => {}} />);
    expect(screen.getByRole("button").textContent).not.toContain("Bids");
  });
  it("a listing gives its move, or says it is not recorded, never 0%", () => {
    const { rerender } = render(<ListedRows rows={[listed]} onOpen={() => {}} />);
    expect(screen.getByRole("button").textContent).toMatch(/Krishna Buildspace\+2\.9%SME/);
    rerender(<ListedRows rows={[{ ...listed, listingGainPct: null }]} onOpen={() => {}} />);
    expect(screen.getByRole("button").textContent).toContain("Not recorded");
  });
});

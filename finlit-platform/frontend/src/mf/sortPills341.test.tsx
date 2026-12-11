// @vitest-environment jsdom
// Task #341 PR C (the Mutual Funds refinement prompt, section 13): one list with every order. Task #624 MF-09: the screeners' Sort menu, without
// the three quick buttons that repeated it.
// The same eight orders and the same sorting as the eight pills before.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SORT_PILLS } from "../lib/mfSummary";
import type { ListQuery } from "../lib/mf";
import { SortPills } from "./Summary";

const q = (sort: string, dir: "asc" | "desc") => ({ sort, dir }) as unknown as ListQuery;

afterEach(cleanup);

describe("Order by (task #341 PR C; task #624 MF-09: the screeners' Sort menu, no repeated quick buttons)", () => {
  it("lists all eight orders in one menu, and no quick buttons repeat them", () => {
    render(<SortPills q={q("aum", "desc")} onSort={() => {}} />);
    expect(screen.queryByRole("combobox")).toBeNull();   // no native select
    fireEvent.click(screen.getByRole("button", { name: "Sort: Largest fund size" }));
    const items = within(screen.getByRole("menu", { name: "Sort by" })).getAllByRole("menuitemradio");
    expect(items.map((b) => b.textContent!.replace("\u2713", ""))).toEqual(SORT_PILLS.map((p) => p.label));
    expect(items[0].getAttribute("aria-checked")).toBe("true");
    expect(screen.queryByRole("group", { name: "Quick orders" })).toBeNull();
  });
  it("picking from the menu sorts the same way as before", () => {
    const onSort = vi.fn();
    render(<SortPills q={q("aum", "desc")} onSort={onSort} />);
    fireEvent.click(screen.getByRole("button", { name: /^Sort: / }));
    fireEvent.click(screen.getAllByRole("menuitemradio")[4]);   // task #530: the SIP pill before it is gone
    expect(onSort).toHaveBeenLastCalledWith("ter", "asc");
    fireEvent.click(screen.getByRole("button", { name: /^Sort: / }));
    fireEvent.click(screen.getByRole("menuitemradio", { name: "3Y return, highest first" }));
    expect(onSort).toHaveBeenLastCalledWith("r3y", "desc");
  });
  it("a column heading's own sort shows as such on the button", () => {
    render(<SortPills q={q("nav", "asc")} onSort={() => {}} />);
    expect(screen.getByRole("button", { name: "Sort: the column picked in the table" })).toBeTruthy();
  });
});

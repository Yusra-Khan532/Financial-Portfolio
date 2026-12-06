// @vitest-environment jsdom
// Task #542, item 45 (M45, 5 Dec 2026): "Advanced screener, Left the list. Make every column sortable like the site's other tables (button in each header,
// aria-sort, ↕ / ↓ / ↑); default: Left, newest first." Step 5 upgrade done here: a filter by reason. Before: plain headings, rows in the server's order.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { LeftDrop } from "./ScreenParts";
import type { LeftRow } from "../../../lib/presets";

afterEach(cleanup);
const rows: LeftRow[] = [
  { symbol: "MENONBE", added_on: "2026-11-13", left_on: "2026-11-17", sessions: 2, lists_on: 2, change_pct: -3.148, reason: "Momentum below the cut-off" },
  { symbol: "ABCAPITAL", added_on: "2026-10-30", left_on: "2026-12-04", sessions: 20, lists_on: 20, change_pct: 8.2, reason: "Price below its 50-day average" },
  { symbol: "ZENTEC", added_on: "2026-11-20", left_on: "2026-11-28", sessions: 5, lists_on: 5, change_pct: null, reason: "Momentum below the cut-off" },
  { symbol: "KPITTECH", added_on: null, left_on: "2026-12-01", sessions: null, change_pct: 1.5, reason: null },
];
const draw = () => render(<MemoryRouter><LeftDrop rows={rows} counts={{ on: 1, upto: 4, after: 0 }} asOn={null} latest="2026-12-04" first="2026-10-30" mode="upto" setMode={() => {}} /></MemoryRouter>);
const order = () => [...document.querySelectorAll(".psx3-lt tbody tr")].map((tr) => tr.querySelector("td")!.textContent);
const head = (name: string) => screen.getByRole("columnheader", { name: new RegExp(`^${name}`) });

describe("task #542 item 45: Left the list sorts like the site's other tables", () => {
  it("every heading is a button with aria-sort and the sort icon; it opens on Left, newest first", () => {
    draw();
    const ths = [...document.querySelectorAll(".psx3-lt thead th")];
    expect(ths.map((t) => t.textContent)).toEqual(["Company", "Joined", "Left", "Lists it was on", "From joining to leaving", "Why it left"]);
    for (const th of ths) { expect(th.querySelector("button.ts-b")).not.toBeNull(); expect(th.querySelector(".ts-i svg.ico")).not.toBeNull(); }
    expect(ths.map((t) => t.getAttribute("aria-sort"))).toEqual(["none", "none", "descending", "none", "none", "none"]);
    expect(order()).toEqual(["ABCAPITAL", "KPITTECH", "ZENTEC", "MENONBE"]);
  });
  it("a click sorts by that column (high to low or A to Z first, then the other way); a blank stays last; Left again gives oldest first", () => {
    draw();
    fireEvent.click(within(head("From joining to leaving")).getByRole("button"));
    expect(head("From joining to leaving").getAttribute("aria-sort")).toBe("descending");
    expect(head("Left").getAttribute("aria-sort")).toBe("none");
    expect(order()).toEqual(["ABCAPITAL", "KPITTECH", "MENONBE", "ZENTEC"]);            // ZENTEC has no change: last
    fireEvent.click(within(head("From joining to leaving")).getByRole("button"));
    expect(order()).toEqual(["MENONBE", "KPITTECH", "ABCAPITAL", "ZENTEC"]);
    fireEvent.click(within(head("Joined")).getByRole("button"));
    expect(order()).toEqual(["ZENTEC", "MENONBE", "ABCAPITAL", "KPITTECH"]);            // newest joining first; no date last
    fireEvent.click(within(head("Company")).getByRole("button"));
    expect(order()).toEqual(["ABCAPITAL", "KPITTECH", "MENONBE", "ZENTEC"]);
    fireEvent.click(within(head("Left")).getByRole("button"));
    fireEvent.click(within(head("Left")).getByRole("button"));
    expect(head("Left").getAttribute("aria-sort")).toBe("ascending");
    expect(order()).toEqual(["MENONBE", "ZENTEC", "KPITTECH", "ABCAPITAL"]);
  });
  it("Step 5: a filter by reason, with counts", () => {
    draw();
    const sel = screen.getByRole("combobox", { name: /Why it left/ }) as HTMLSelectElement;
    expect([...sel.options].map((o) => o.textContent)).toEqual(["Any reason (4)", "Momentum below the cut-off (2)", "Price below its 50-day average (1)"]);
    fireEvent.change(sel, { target: { value: "Momentum below the cut-off" } });
    expect(order()).toEqual(["ZENTEC", "MENONBE"]);
  });
});

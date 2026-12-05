// @vitest-environment jsdom
// Task #542, item 36 (M36, 5 Dec 2026): "MF portfolio. The "Money figures cover N of M funds" box lists, in one paragraph, the name of every fund that has
// no units yet. Say "N funds have no units yet · Add units" and put the names behind a "Show names" toggle." The ETF and other pages keep their sentence.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { TopMoney, coverCounts } from "./TopMoney";
import type { Money } from "../../lib/ledger";
import type { Pick } from "./ViewBar";

afterEach(cleanup);
const LONG = ["Aditya Birla Sun Life Flexi Cap Fund", "Parag Parikh Flexi Cap Fund", "HDFC Mid-Cap Opportunities Fund", "ICICI Prudential Bluechip Fund", "SBI Small Cap Fund", "Mirae Asset Large Cap Fund", "Kotak Emerging Equity Fund"];
const m = (o: Partial<Money>): Money => ({ n: 9, withQty: 2, full: 2, invested: 100000, now: 112000, gain: 12000, today: 0, prev: 0, booked: 0, bookedOk: true, nSales: 0, bad: 0, missing: [], covered: [], noPrice: [], rate: [], rateOn: null, ...o });
const pick: Pick = { list: [{ id: "p1", name: "Zerodha Coin" }] as Pick["list"], cur: "all", onPick: () => {}, figs: () => ({ n: 9, now: 112000, withQty: 2, gainPct: 12 }) as ReturnType<Pick["figs"]>, noun: ["fund", "funds"] };
const draw = (t: Money, namesFolded: boolean, onAddQty = vi.fn()) => render(<TopMoney t={t} all={[]} noun={["fund", "funds"]} pick={pick} onAddQty={onAddQty} onAddPf={() => {}}
  onRename={() => null} onRemove={() => {}} qtyWord="units" addLabel="Add units" todayKnown={false} namesFolded={namesFolded} />);

describe("task #542 item 36: the MF portfolio's money box counts the funds without units; the names are behind Show names", () => {
  it("says 'N funds have no units yet · Add units · Show names', and Show names opens the names", () => {
    const add = vi.fn();
    draw(m({ missing: LONG.map((symbol) => ({ symbol, what: "qty" as const })) }), true, add);
    const p = document.querySelector(".ptk-cov .ptk-cvf > p")!;
    expect(p.textContent).toBe("Money figures cover 2 of 9 funds. 7 funds have no units yet · Add units · Show names");
    const show = screen.getByRole("button", { name: "Show names" });
    const list = document.getElementById(show.getAttribute("aria-controls")!)!;
    expect(show.getAttribute("aria-expanded")).toBe("false"); expect(list.hidden).toBe(true);   // no names until asked
    for (const n of LONG) expect(p.textContent).not.toContain(n);
    fireEvent.click(show);
    expect(show.getAttribute("aria-expanded")).toBe("true"); expect(list.hidden).toBe(false); expect(show.textContent).toBe("Hide names");
    expect(list.textContent).toBe(`No units yet${[...LONG].sort((a, b) => a.localeCompare(b)).slice(0, -1).join(", ")} and ${[...LONG].sort((a, b) => a.localeCompare(b)).at(-1)}They count in every reading but not in the money.`);
    fireEvent.click(screen.getByRole("button", { name: "Add units" }));
    expect(add).toHaveBeenCalledTimes(1);
  });
  it("one fund, and funds without a buy price, are counted the same way", () => {
    expect(coverCounts(m({ missing: [{ symbol: "A fund", what: "qty" }] }), ["fund", "funds"], "units").line).toBe("1 fund has no units yet");
    expect(coverCounts(m({ missing: [{ symbol: "A", what: "qty" }, { symbol: "B", what: "qty" }, { symbol: "C", what: "price" }] }), ["fund", "funds"], "units").line)
      .toBe("2 funds have no units yet; 1 fund has no buy price yet");
  });
  it("every fund covered: the green line, no toggle; without namesFolded (ETF, equity) the sentence with the names stays", () => {
    draw(m({ full: 9, withQty: 9 }), true);
    expect(document.querySelector(".ptk-covok")!.textContent).toBe("✓Money figures cover all 9 funds. Every one has its buys and buy prices.");
    expect(screen.queryByRole("button", { name: "Show names" })).toBeNull();
    cleanup();
    draw(m({ missing: [{ symbol: "SBI Small Cap Fund", what: "qty" }] }), false);
    expect(document.querySelector(".ptk-cov p")!.textContent).toBe("Money figures cover 2 of 9 funds. SBI Small Cap Fund has no units yet; it counts in every reading but not in the money. Add units");
  });
  it("the MF portfolio asks for the folded line", () => {
    expect(readFileSync(resolve(process.cwd(), "src/pages/MfPortfolio.tsx"), "utf8")).toMatch(/qtyWord="units" addLabel="Add units" todayKnown=\{today\.known\} namesFolded/);
  });
});

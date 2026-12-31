// @vitest-environment jsdom
// Task #960: the strip does not call a level the close before the closing auction is over, and a move nobody knows is not 0.00%.
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
const feed = vi.hoisted(() => ({ data: undefined as unknown }));
vi.mock("../lib/indices", () => ({ useIndices: () => ({ data: feed.data }) }));
import { beforeClose, Tape } from "./Tape";

afterEach(() => { cleanup(); vi.useRealTimers(); });
const row = (code: string, name: string, close: number, changePct: number | null) => ({ code, name, close, changePct, source: "dhan", time: "2026-12-31T15:38:57+05:30" });
const show = (at: string, sensex: number | null = 0.86) => {
  vi.useFakeTimers({ now: new Date(at) });
  feed.data = { key: ["NIF50", "SNSXSENSEX"], asOf: "2026-12-31", marketOpen: false, live: true, items: [row("NIF50", "Nifty 50", 25260.4, 0.72), row("SNSXSENSEX", "BSE SENSEX", 82253.23, sensex)] };
  render(<Tape />);
  return document.querySelector(".tape-st")!.textContent;
};
it("last prices until 3:50 pm IST, then the close", () => {
  expect(show("2026-12-31T15:41:00+05:30")).toBe("Last prices · 31 Dec, 3:38 pm IST");
  cleanup();
  expect(show("2026-12-31T15:50:00+05:30")).toBe("Close · 31 Dec, 3:38 pm IST");
  expect(["2026-12-31T15:49:59+05:30", "2026-12-31T23:30:00+05:30", "2027-01-01T08:00:00+05:30", "2027-01-01T01:00:00+05:30"].map((t) => beforeClose("2026-12-31", new Date(t)))).toEqual([true, false, false, false]);
  expect(beforeClose(null)).toBe(false);
});
it("a missing move is a dash, as on the Indices page; a real zero stays 0.00%", () => {
  show("2026-12-31T20:00:00+05:30", null);
  expect(document.querySelector(".tape-track")!.textContent).toContain("SENSEX82,253.23 −");
  expect(screen.queryByText("0.00%")).toBeNull();
  cleanup();
  show("2026-12-31T20:00:00+05:30", 0);
  expect(screen.getAllByText("0.00%").length).toBeGreaterThan(0);
});

// @vitest-environment jsdom
// Task #522 (team, 4 Dec 2026): "build your query compiler is lagging". On the live page each key in "Build your query" cost a long main-thread task:
// the ratio suggestions re-split and fuzzy-matched 1,252 names (see lib/rankRatios522.test.ts), the box was laid out twice to grow it, the draft was
// written to storage, and after a run the whole results table (a logo per row) was rebuilt. These tests pin the page-side fixes.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { RunOk } from "../lib/query";

const logos = vi.hoisted(() => ({ n: 0 }));
const validate = vi.hoisted(() => vi.fn());
const run = vi.hoisted(() => vi.fn());
vi.mock("../components/CoLogo", () => ({ CoLogo: ({ symbol }: { symbol: string }) => { logos.n++; return <i data-logo={symbol} />; } }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: null }) }));
vi.mock("../lib/demo", () => ({ DEMO: false }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), upgrade: vi.fn() }), TIER: { basic: { n: "Free", ic: "sprout" }, silver: { n: "Silver", ic: "medal" }, gold: { n: "Gold", ic: "crown" } } }));
const RATIO = (key: string, label: string) => ({ key, label, names: [label.toLowerCase()], group: "x", groupLabel: "X", unit: "x", unitLabel: "times", better: "higher", definition: "", example: `${label} > 1`, tier: "basic", locked: false });
const RATIOS = { ratios: [RATIO("market_cap", "Market cap"), RATIO("pe", "P/E")], aliases: 2, examples: [], limits: { chars: 2000, export: false }, recentResults: { available: false } };
vi.mock("../lib/query", async (orig) => ({
  ...(await orig<typeof import("../lib/query")>()),
  useRatios: () => ({ data: RATIOS, isLoading: false, isError: false, refetch: vi.fn() }),
  useBaskets: () => ({ data: undefined, isLoading: false, isError: false, refetch: vi.fn() }),
  useBasket: () => ({ data: undefined }),
  useBasketActions: () => ({ create: { mutate: vi.fn(), isPending: false }, update: { mutate: vi.fn(), isPending: false }, duplicate: { mutate: vi.fn(), isPending: false }, remove: { mutate: vi.fn() } }),
  validateQuery: validate,
  runQuery: run,
}));
import { QueryBuilder } from "./QueryBuilder";

const ROWS = Array.from({ length: 50 }, (_, i) => ({ symbol: `CO${i}`, name: `Company ${i}`, cap: "Large", v: { market_cap: 1000 + i, pe: 10 + i } }));
const RESULT = { ok: true, total: 50, offset: 0, limit: 50, capped: false, columns: ["market_cap", "pe"], sort: { key: "market_cap", dir: "desc" }, rows: ROWS, warnings: [], reading: { type: "cond", text: "x" }, canonical: "", universe: 5000, withReport: 4000, leftOut: { total: 0, divisionByZero: 0, metrics: [] }, recent: null, updatedAt: "", took: 12 } as unknown as RunOk;
const page = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/query-builder"]}><QueryBuilder /></MemoryRouter></QueryClientProvider>);
const box = () => document.getElementById("qb-text") as HTMLTextAreaElement;
const type = (s: string) => { for (let i = 1; i <= s.length; i++) fireEvent.change(box(), { target: { value: s.slice(0, i), selectionStart: i } }); };

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  localStorage.clear(); logos.n = 0;
  validate.mockReset().mockResolvedValue({ ok: true, errors: [], warnings: [], conditions: 1, metrics: ["market_cap"], reading: null, canonical: null });
  run.mockReset().mockResolvedValue(RESULT);
  Element.prototype.scrollIntoView = vi.fn();
  globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;   // the table's side-scroll hint
});
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("typing in Build your query stays light (task #522)", () => {
  it("after a run, typing does not rebuild the 50-row results table", async () => {
    page();
    type("Market cap > 100");
    await act(async () => { vi.advanceTimersByTime(300); });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: /Run this query/ })); });
    expect(document.querySelectorAll(".qb-res tbody tr")).toHaveLength(50);
    const built = logos.n;
    expect(built).toBe(50);
    type("Market cap > 100\nP/E < 30");
    expect(logos.n).toBe(built);                                         // not one row drawn again for 9 keys
    expect(document.getElementById("qb-status")!.textContent).toMatch(/Checking/);  // the page itself did update
    expect(document.querySelector(".qb-stale")?.textContent).toMatch(/You changed the query after this was run/);
    fireEvent.click(screen.getByRole("button", { name: /^Company/ }));   // sorting still reaches the latest code: it runs the edited query
    await act(async () => { await Promise.resolve(); });
    expect(run).toHaveBeenLastCalledWith(expect.objectContaining({ query: "Market cap > 100\nP/E < 30", sort: { key: "name", dir: "asc" } }));
  });

  it("the query is checked once a moment after typing stops, not on every key", async () => {
    page();
    type("Market cap > 500 Cr");
    expect(validate).not.toHaveBeenCalled();
    await act(async () => { vi.advanceTimersByTime(300); });
    expect(validate).toHaveBeenCalledTimes(1);
    expect(validate).toHaveBeenCalledWith("Market cap > 500 Cr");
  });

  it("the draft is saved a moment after typing stops (not on every key), and when the page is left", () => {
    const set = vi.spyOn(Storage.prototype, "setItem");
    const { unmount } = page();
    set.mockClear();
    type("ROE > 15");
    expect(set.mock.calls.filter(([k]) => k === "finlit-qb-draft")).toHaveLength(0);
    act(() => { vi.advanceTimersByTime(450); });
    expect(set.mock.calls.filter(([k]) => k === "finlit-qb-draft").map(([, v]) => v)).toEqual(["ROE > 15"]);
    set.mockClear();
    type("ROE > 15\nP/E < 20");
    unmount();                                                            // left before the pause: the last text is still kept
    expect(localStorage.getItem("finlit-qb-draft")).toBe("ROE > 15\nP/E < 20");
    set.mockRestore();
  });
});

describe("the box grows without laying the page out twice per key (task #522)", () => {
  const src = readFileSync(join(process.cwd(), "src/pages/QueryBuilder.tsx"), "utf8");
  it("measured again only when the text no longer fits, got shorter or lost a line; the same sizing as before (116px to 360px)", () => {
    expect(src).toContain("if (!shrank && t.style.height && t.scrollHeight <= t.clientHeight) return;");
    expect(src).toContain('t.style.height = "auto"; t.style.height = Math.min(Math.max(t.scrollHeight, 116), 360) + "px";');
  });
  it("in the page: keys that still fit leave the height alone; overflowing grows it; deleting a line measures again", () => {
    page();
    const t = box();
    let fits = true;
    Object.defineProperty(t, "scrollHeight", { configurable: true, get: () => (fits ? 150 : 400) });
    Object.defineProperty(t, "clientHeight", { configurable: true, get: () => 153 });
    const mo = new MutationObserver(() => {}); mo.observe(t, { attributes: true, attributeFilter: ["style"] });
    const writes = () => mo.takeRecords().length;   // each height written ("auto", then the measured px) is one change of the style
    writes();
    expect(t.style.height).not.toBe("");          // measured once when the page opened
    type("ROE > 15");                              // 8 keys that still fit: nothing measured, nothing written
    expect(writes()).toBe(0);
    fits = false; type("ROE > 15\nP/E < 20");       // no longer fits: measured, capped at 360px
    expect(t.style.height).toBe("360px");
    fits = true; writes();
    fireEvent.change(t, { target: { value: "ROE > 15" } });   // a line removed: measured again, shrinks back
    expect(writes()).toBe(2); expect(t.style.height).toBe("150px");
    mo.disconnect();
  });
});

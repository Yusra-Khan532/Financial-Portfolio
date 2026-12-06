// @vitest-environment jsdom
// Task #554 (6 Dec 2026): the red wavy underline under a misspelled ratio name sat one line too high on multi-line queries, because the underline
// mirror kept 13px text while every textarea is 16px. The page now copies the textarea's computed metrics and scroll onto the mirror; these tests
// pin that the page wires it up: after typing, after the check marks a word, and when the box scrolls.
import { act, cleanup, fireEvent, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const validate = vi.hoisted(() => vi.fn());
vi.mock("../components/CoLogo", () => ({ CoLogo: () => <i /> }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: null }) }));
vi.mock("../lib/demo", () => ({ DEMO: false }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), upgrade: vi.fn() }), TIER: { basic: { n: "Free", ic: "sprout" }, silver: { n: "Silver", ic: "medal" }, gold: { n: "Gold", ic: "crown" } } }));
const RATIO = (key: string, label: string) => ({ key, label, names: [label.toLowerCase()], group: "x", groupLabel: "X", unit: "x", unitLabel: "times", better: "higher", definition: "", example: `${label} > 1`, tier: "basic", locked: false });
const RATIOS = { ratios: [RATIO("roe", "ROE"), RATIO("pe", "P/E")], aliases: 2, examples: [], limits: { chars: 2000, export: false }, recentResults: { available: false } };
vi.mock("../lib/query", async (orig) => ({
  ...(await orig<typeof import("../lib/query")>()),
  useRatios: () => ({ data: RATIOS, isLoading: false, isError: false, refetch: vi.fn() }),
  useBaskets: () => ({ data: undefined, isLoading: false, isError: false, refetch: vi.fn() }),
  useBasket: () => ({ data: undefined }),
  useBasketActions: () => ({ create: { mutate: vi.fn(), isPending: false }, update: { mutate: vi.fn(), isPending: false }, duplicate: { mutate: vi.fn(), isPending: false }, remove: { mutate: vi.fn() } }),
  validateQuery: validate,
  runQuery: vi.fn(),
}));
import { QueryBuilder } from "./QueryBuilder";

const page = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/query-builder"]}><QueryBuilder /></MemoryRouter></QueryClientProvider>);
const box = () => document.getElementById("qb-text") as HTMLTextAreaElement;
const mirror = () => document.querySelector(".qb-mirror") as HTMLDivElement;
const Q = "ROE > 15\nP/E < 30\nRetrun on equity > 1\nROE > 12\nMarkt Cap > 500";
const bad = (word: string) => { const start = Q.indexOf(word); return { code: "unknown_metric", severity: "error", message: `Unknown ratio “${word}”`, start, end: start + word.length, line: Q.slice(0, start).split("\n").length, col: 1, text: word, fixes: [] }; };

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  localStorage.clear();
  validate.mockReset().mockResolvedValue({ ok: false, errors: [bad("Retrun on equity"), bad("Markt Cap")], warnings: [], conditions: 5, metrics: [], reading: null, canonical: null });
  Element.prototype.scrollIntoView = vi.fn();
  globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;
});
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("Build your query: the underline mirror follows the textarea (task #554)", () => {
  it("after the check marks the misspelled names on lines 3 and 5, the mirror has the textarea's font size, line height and padding", async () => {
    page();
    box().style.fontSize = "16px"; box().style.lineHeight = "27.2px"; box().style.padding = "14px 14px 30px";   // what typescale.css + qbuilder.css give it
    fireEvent.change(box(), { target: { value: Q, selectionStart: Q.length } });
    await act(async () => { vi.advanceTimersByTime(300); });
    await act(async () => { await Promise.resolve(); });
    expect([...mirror().querySelectorAll("mark")].map((m) => m.textContent)).toEqual(["Retrun on equity", "Markt Cap"]);
    const a = getComputedStyle(box()), b = getComputedStyle(mirror());
    expect(b.fontSize).toBe(a.fontSize); expect(b.lineHeight).toBe(a.lineHeight);
    expect(b.paddingTop).toBe(a.paddingTop); expect(b.paddingLeft).toBe(a.paddingLeft); expect(b.paddingBottom).toBe(a.paddingBottom);
    expect(b.fontFamily).toBe(a.fontFamily); expect(b.letterSpacing).toBe(a.letterSpacing);
  });

  it("scrolling the box scrolls the underlines with it", () => {
    page();
    fireEvent.change(box(), { target: { value: Q, selectionStart: Q.length } });
    let top = 0, mtop = 0;
    Object.defineProperty(box(), "scrollTop", { configurable: true, get: () => top, set: (v) => { top = v; } });
    Object.defineProperty(mirror(), "scrollTop", { configurable: true, get: () => mtop, set: (v) => { mtop = v; } });
    top = 65; fireEvent.scroll(box());
    expect(mirror().scrollTop).toBe(65);
    top = 0; fireEvent.scroll(box());
    expect(mirror().scrollTop).toBe(0);
  });
});

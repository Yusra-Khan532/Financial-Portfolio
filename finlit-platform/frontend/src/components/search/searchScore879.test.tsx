// @vitest-environment jsdom
// Task #879: search said "Not rated yet" and "too little filed data" of a company whose own page shows its FinLit Prism score. The panel reads the
// scores from the screener's list; while that list was loading, or could not be read, every company looked unrated. And the example company, whose
// score is open to every signed-in member, was locked in search for a plan below Gold. Company names and figures here are made up.
import { act, cleanup, fireEvent, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const INDEX = { fields: ["symbol", "name", "bse", "ready", "nse"], rows: [["ALPHA", "Alpha Example Ltd", "1", 1], ["BETA", "Beta Example Ltd", "2", 1], ["GAMMA", "Gamma Example Ltd", "3", 1], ["DELTA", "Delta Example Ltd", "4", 1]],
  sectors: ["Energy"], sec: [0, 0, 0, 0], industries: ["Fuels"], ind: [0, 0, 0, 0], mc: [40, 30, 20, 10] };
const RATED = { prism_state: "stored", prism_final: 59.5, prism_label: "Average", prism_fundamental: 60, prism_valuation: 50, prism_quality: 70, prism_risk: 58, prism_st_score: 25, prism_lt_score: -30 };
const EMPTY = { prism_final: null, prism_label: null, prism_st_score: null, prism_lt_score: null };
const ROWS = [{ symbol: "ALPHA", price: 100, ...RATED }, { symbol: "BETA", price: 90, prism_state: "none", ...EMPTY }, { symbol: "GAMMA", price: 80, prism_state: "stored", ...EMPTY }, { symbol: "DELTA", price: 70, prism_state: "error", ...EMPTY }];
const st: { gold: boolean; user: boolean; uni: Record<string, unknown> } = { gold: true, user: true, uni: {} };

vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), useSearchIndex: () => ({ data: INDEX }), useSearchQuotes: () => ({ data: undefined }),
  useSummary: () => ({ data: undefined }), prefetchStock: () => undefined, apiGet: async () => ({ items: [], key: [], results: [] }) }));
vi.mock("../../lib/screener", () => ({ useUniverse: () => st.uni }));
vi.mock("../../lib/premium", () => ({ useGold: () => st.gold }));
vi.mock("../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../lib/auth")>()), useAuthMaybe: () => ({ user: st.user ? { id: 1 } : null, showcase: ["ALPHA"] }) }));
vi.mock("../../lib/mf", async (orig) => ({ ...(await orig<typeof import("../../lib/mf")>()), mfGet: async () => ({ items: [], total: 0 }) }));
vi.mock("../../lib/etf", async (orig) => ({ ...(await orig<typeof import("../../lib/etf")>()), etfGet: async () => ({ items: [], total: 0, categories: [] }) }));

import { SearchOverlay } from "./SearchOverlay";

Element.prototype.scrollIntoView = function () { /* jsdom has none */ };
beforeEach(() => { st.gold = true; st.user = true; st.uni = { data: { rows: ROWS, listed: 4 }, isError: false }; localStorage.clear(); });
afterEach(cleanup);
/** The row's score cell and the details card of one company. */
async function look(word: string) {
  const { container: c } = render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><SearchOverlay open onClose={() => undefined} startTab="all" /></MemoryRouter></QueryClientProvider>);
  fireEvent.change(c.querySelector(".gsp-q")!, { target: { value: word } });
  await act(async () => { await new Promise((r) => setTimeout(r, 220)); });
  const row = c.querySelector(".gsp-row.t-stock")!;
  return { cell: row.querySelector(".c-f")!.textContent!, card: c.querySelector(".pv-card")!.textContent!, all: c.textContent! };
}
const WRONG = /not rated yet|too little|not available yet/i;

describe("task #879: search never says a rated company is not rated", () => {
  it("while the list is loading, it says it is reading the score", async () => {
    st.uni = { data: undefined, isError: false };
    const r = await look("alpha");
    expect(r.all).not.toMatch(WRONG);
    expect(r.cell).toBe("…");
    expect(r.card).toContain("Reading the score…");
  });
  it("when the list, or its scores, could not be read, it says so and names the page that has the score", async () => {
    st.uni = { data: undefined, isError: true };
    for (const word of ["alpha", "delta"]) {
      if (word === "delta") st.uni = { data: { rows: ROWS, listed: 4 }, isError: false };
      const r = await look(word);
      expect(r.all).not.toMatch(WRONG);
      expect(r.cell).toBe("Could not load");
      expect(r.card).toContain("could not be loaded just now");
      cleanup();
    }
  });
  it("a list made for a plan without Prism (the fields sent empty) is not read as 'not rated' either", async () => {
    st.uni = { data: { rows: [{ symbol: "ALPHA", price: 100, prism_state: null, ...EMPTY }], listed: 1 }, isError: false };
    const r = await look("alpha");
    expect(r.all).not.toMatch(WRONG);
    expect(r.cell).toBe("Could not load");
  });
  it("rated: the page's score; no stored rating: 'Not rated yet'; looked at but not enough data: 'Not rated', and only then that reason", async () => {
    const a = await look("alpha");
    expect(a.cell).toContain("60"); expect(a.cell).toContain("Average"); cleanup();
    const b = await look("beta");
    expect(b.cell).toBe("Not rated yet"); expect(b.card).toContain("Not rated yet"); expect(b.card).not.toMatch(/not enough|too little/); cleanup();
    const g = await look("gamma");
    expect(g.cell).toBe("Not rated"); expect(g.card).toContain("not enough for a rating");
  });
});

describe("task #879: a plan without the score is told so", () => {
  it("a visitor and a plan below Gold read that it comes with Gold, whatever the list holds, never 'not rated'", async () => {
    st.gold = false;
    for (const user of [false, true]) for (const uni of [{ data: undefined }, { data: undefined, isError: true }, { data: { rows: ROWS, listed: 4 } }]) {
      st.user = user; st.uni = uni;
      const r = await look("beta");
      expect(r.all).not.toMatch(WRONG);
      expect(r.cell).toBe(user ? "Gold plan" : "Sign in to see");
      expect(r.card).toContain("come with the Gold plan");
      cleanup();
    }
  });
  it("the example company's score is open to every signed-in member, as on its own page; signed out, both ask to sign in", async () => {
    st.gold = false; st.user = true;
    const r = await look("alpha");
    expect(r.cell).toContain("60"); expect(r.card).toContain("Average"); expect(r.card).not.toContain("Gold plan"); cleanup();
    st.user = false;
    const v = await look("alpha");
    expect(v.cell).toBe("Sign in to see"); expect(v.card).not.toContain("Average"); expect(v.all).not.toMatch(WRONG);
  });
});

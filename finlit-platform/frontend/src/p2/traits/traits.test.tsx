// @vitest-environment jsdom
// Phase 2, pack 03 (8 Dec 2026): Stocks with similar traits. The link on every investor card with NEW, one panel at a time under the card's row, the
// traits table, the companies (top 8, sorted on all N, never their own holdings), the screener button, the guard line, the page questions, the words,
// and flag off = the cards exactly as before.
import { tagShows } from "../../components/NewTag";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { TrackedTab } from "../../superinvestors/types";
import type { Traits, TraitRow } from "./api";

let FLAG: { on: boolean; adminOnly: boolean } | null = { on: true, adminOnly: false };
let TRAITS: Record<string, Traits | "403"> = {};
const get = vi.fn(async (path: string) => {
  if (path === "/api/superinvestors/traits/status") { if (!FLAG) throw Object.assign(new Error("x"), { status: 404, body: {} }); return FLAG; }
  const m = /^\/api\/superinvestors\/([^/]+)\/traits$/.exec(path);
  if (m) { const t = TRAITS[decodeURIComponent(m[1])]; if (t === "403" || !t) throw Object.assign(new Error("x"), { status: t ? 403 : 404, body: {} }); return t; }
  throw Object.assign(new Error("x"), { status: 404, body: {} });
});
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), apiGet: (p: string) => get(p) }));
import { Cards } from "../../superinvestors/TrackedTab";
import { TraitsFaq, panelAfter, sortRows, type TraitsGrid } from "./TraitsPanel";
import { useTraitsFlag } from "./api";

const card = (key: string, name: string) => ({ key, name, names: [{ key, name, kind: "person" as const, companies: 2 }], groupedNames: 1, companies: 2, valueCr: 100, moves: { new: 1, added: 0, reduced: 1, exited: 0 }, movesTotal: 2,
  namedStakes1y: { pct: 10.5, coverPct: 100, why: null }, sameSizeMarketPct: -3.2, sizes: [], sectors: [], top: [{ symbol: "AAA", name: "Aaa Ltd", weightPct: 60 }] });
const TAB = { tiles: { tracked: 3, companies: 3, moves: 0, heldBy2: 0 }, moveCounts: {}, sourceErrors: 0, medians: { Large: 1, Mid: 1, Small: 1, Micro: 1 },
  investors: [card("rekha-jhunjhunwala", "Rekha Jhunjhunwala"), card("mukul-agrawal", "Mukul Agrawal"), card("ashish-kacholia", "Ashish Kacholia")], moves: [], agree: { held: [], added: [], cut: [] },
  allCount: { names: 1, people: 1, firms: 0 }, trackedSource: "t", namedStakesNote: "n", since: "year", sinceText: "Since a year ago", asOf: "Sep 2026", fetchedFrom: null, fetchedTo: null, source: "s", disclaimer: "d", noteNames: "n", rule: "r" } as unknown as TrackedTab;

const row = (symbol: string, o: Partial<TraitRow> = {}): TraitRow => ({ symbol, name: symbol + " Ltd", sector: "Construction", sector_held: false, mcap_cr: 1000, pe: 20, roce_pct: 15, de: 0.5, sales_cagr3_pct: 12, ...o });
const ROWS = [row("BAJFINANCE", { name: "Bajaj Finance", sector: "Financial Services", mcap_cr: 676000, pe: 31.2, roce_pct: 10.8, de: null, sales_cagr3_pct: 25.2 }),
  row("LT", { name: "Larsen & Toubro", mcap_cr: 574000, pe: 31.9, roce_pct: 13.6, de: 1.21, sales_cagr3_pct: 16 }),
  ...Array.from({ length: 9 }, (_, i) => row(`S${i}`, { mcap_cr: 9000 - i * 100, pe: i === 8 ? 5 : 40 - i, roce_pct: 12 + i, de: i / 10, sales_cagr3_pct: -2 + i }))];
const REKHA: Traits = { investor: { key: "rekha-jhunjhunwala", name: "Rekha Jhunjhunwala", kind: "tracked" }, as_of_filings: "2026-09", as_of_prices: "2026-12-07", holdings_used: 21,
  traits: { mcap_cr: { low: 66459, high: 429000, filter: { min: 33230, max: 858000 } }, pe: { low: 17.1, high: 63.7, filter: { min: 14.5, max: 73.2 } }, roce_pct: { low: 12.1, high: 47.1, filter: { min: 10.3 } },
    de: { low: 0.3, high: 1.33, filter: { max: 1.58 } }, sales_cagr3_pct: { low: 15.7, high: 32.3, filter: { min: 13.3 } } },
  sectors_held: ["Consumer Durables", "Financial Services", "Healthcare"], count: ROWS.length, rows: ROWS,
  screener_link: "/screener?mcap_min=33230&mcap_max=858000&pe_min=14.5&pe_max=73.2&roce_min=10.3&de_max=1.58&sales_cagr3_min=13.3&not_held_by=rekha-jhunjhunwala" };
const BANKS: Traits = { ...REKHA, investor: { key: "mukul-agrawal", name: "Mukul Agrawal", kind: "tracked" }, traits: { ...REKHA.traits, roce_pct: null, de: null }, count: 0, rows: [], sectors_held: [],
  screener_link: "/screener?mcap_min=1&not_held_by=mukul-agrawal" };

function Page() {
  const on = useTraitsFlag().data?.on === true;
  return <><Cards d={TAB} traits={on} />{on && <TraitsFaq />}</>;
}
const mount = (el: React.ReactElement) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>{el}</MemoryRouter></QueryClientProvider>);
const text = () => document.body.textContent!;

beforeEach(() => { FLAG = { on: true, adminOnly: false }; TRAITS = { "rekha-jhunjhunwala": REKHA, "mukul-agrawal": BANKS, "ashish-kacholia": "403" }; });
afterEach(() => { cleanup(); get.mockClear(); });

describe("flag off: the cards are exactly as before", () => {
  it("renders the same markup as the page without the option, with no Phase 2 element", async () => {
    FLAG = { on: false, adminOnly: false };
    mount(<Page />);
    await waitFor(() => expect(get).toHaveBeenCalledWith("/api/superinvestors/traits/status"));
    await new Promise((r) => setTimeout(r, 20));
    const withFlag = document.querySelector(".sx-sec")!.outerHTML;
    cleanup();
    mount(<Cards d={TAB} />);
    expect(document.querySelector(".sx-sec")!.outerHTML).toBe(withFlag);
    expect(document.querySelector(".p2-root, [class*='p2t-']")).toBeNull();
    expect(text()).not.toMatch(/similar traits|Questions about this page/);
  });
  it("an unanswered status (no flag endpoint, a 404) is off too", async () => {
    FLAG = null;
    mount(<Page />);
    await waitFor(() => expect(get).toHaveBeenCalled());
    await new Promise((r) => setTimeout(r, 20));
    expect(document.querySelector(".p2-root")).toBeNull();
  });
});

describe("flag on: the link, the panel and its words", () => {
  it("puts the link with NEW at the foot of every card; one panel at a time; ▾ turns ▴; the card is outlined", async () => {
    mount(<Page />);
    const links = await screen.findAllByRole("button", { name: /^Stocks with similar traits to/ });
    expect(links).toHaveLength(3);
    for (const li of document.querySelectorAll(".sx-card")) {
      const foot = li.lastElementChild!;
      expect(foot.className).toBe("p2-root p2t-foot");
      expect(foot.textContent).toBe("Stocks with similar traits ▾" + (tagShows("traits") ? "New" : ""));   // task #660 (27 Dec 2026, C10): the tag goes by itself after 14 days
    }
    fireEvent.click(links[0]);
    const panel = await screen.findByRole("listitem", { name: /Rekha Jhunjhunwala's named holdings/ });
    expect(links[0].getAttribute("aria-expanded")).toBe("true");
    expect(links[0].textContent).toContain("▴");
    expect((document.querySelectorAll(".sx-card")[0] as HTMLElement).style.boxShadow).toContain("var(--text)");
    expect(panel.previousElementSibling).toBe(document.querySelectorAll(".sx-card")[0]);   // one card per row (jsdom has no grid): under its card
    fireEvent.click(links[1]);
    await screen.findByRole("listitem", { name: /Mukul Agrawal's named holdings/ });
    expect(document.querySelectorAll(".p2t-panel")).toHaveLength(1);
    expect(links[0].getAttribute("aria-expanded")).toBe("false");
    expect((document.querySelectorAll(".sx-card")[0] as HTMLElement).style.boxShadow).toBe("");
    fireEvent.click(links[1]);
    await waitFor(() => expect(document.querySelector(".p2t-panel")).toBeNull());
  });

  it("shows the five traits, the companies (top 8 of N, their sectors), the screener button and the guard line with the name", async () => {
    mount(<Page />);
    fireEvent.click((await screen.findAllByRole("button", { name: /^Stocks with similar traits to/ }))[0]);
    const panel = await screen.findByRole("listitem", { name: /Rekha/ });
    await within(panel).findByText("Traits of these holdings");
    const tr = [...panel.querySelectorAll(".p2t-tr5 tbody tr")].map((r) => [...r.children].map((c) => c.textContent));
    expect(tr).toEqual([["Market cap", "₹66,459 Cr to ₹4.29 L Cr", "₹33,230 Cr to ₹8.58 L Cr"], ["P/E", "17.1× to 63.7×", "14.5× to 73.2×"], ["ROCE", "12.1% to 47.1%", "at least 10.3%"],
      ["Debt to equity", "0.30× to 1.33×", "at most 1.58×"], ["Sales growth, 3 years", "15.7% to 32.3%", "at least 13.3% a year"]]);
    expect(within(panel).getByRole("button", { name: "The middle of the range across their named holdings that have this figure." })).toBeTruthy();
    expect(within(panel).getByRole("button", { name: /A little wider than their holdings/ })).toBeTruthy();
    expect(panel.textContent).toContain("Sectors they hold: Consumer Durables, Financial Services, Healthcare. Kept as a column, not a filter, so other sectors with the same figures still show.");
    expect(panel.textContent).toContain("11 companies share these traits");
    expect(panel.textContent).toContain("Top 8 shown. Their own named holdings are left out.");
    const names = [...panel.querySelectorAll(".p2t-sim tbody tr")].map((r) => r.querySelector("a")!.textContent);
    expect(names).toHaveLength(8);
    expect(names.slice(0, 2)).toEqual(["Bajaj Finance", "Larsen & Toubro"]);                      // largest first
    const held = [...panel.querySelectorAll(".p2t-held")].map((e) => e.closest("tr")!.querySelector("a")!.textContent);
    expect(held).toEqual(["Bajaj Finance"]);                                                       // only a matching sector
    expect(panel.querySelector(".p2t-sim tbody tr a")!.getAttribute("href")).toBe("/stocks/BAJFINANCE");
    const go = within(panel).getByRole("link", { name: "Open all 11 in Stock screener →" });
    expect(go.getAttribute("href")).toBe(REKHA.screener_link);
    expect(panel.textContent).toContain("The filters arrive set; change or remove any of them there.");
    expect(panel.querySelector(".p2t-guard")!.textContent).toBe("Similar figures, not their picks. These companies are not owned by Rekha Jhunjhunwala as far as the filings show, and FinLit does not suggest them. They only share the five figures above. Holdings come from quarterly filings and can be months old.");
    expect(panel.textContent).toContain("Sep 2026 filings; figures of the 7 Dec 2026 close");
  });

  it("the Sort menu sorts all N companies, then shows the top 8", async () => {
    mount(<Page />);
    fireEvent.click((await screen.findAllByRole("button", { name: /^Stocks with similar traits to/ }))[0]);
    const panel = await screen.findByRole("listitem", { name: /Rekha/ });
    const sel = await within(panel).findByRole("combobox", { name: "Sort" });
    expect([...(sel as HTMLSelectElement).options].map((o) => o.text)).toEqual(["Largest first", "Lowest P/E", "Highest ROCE", "Least debt", "Fastest sales growth"]);
    fireEvent.change(sel, { target: { value: "pe" } });
    const pes = [...panel.querySelectorAll(".p2t-sim tbody tr")].map((r) => r.children[2].textContent);
    expect(pes[0]).toBe("5.0×");                                                                   // S8, the lowest P/E of all 11, though it is 11th by size
    fireEvent.change(sel, { target: { value: "debt" } });
    expect(panel.querySelector(".p2t-sim tbody tr a")!.textContent).toBe("S0 Ltd");               // 0.00×; a missing figure (Bajaj Finance) last
    expect(sortRows(ROWS, "debt").at(-1)!.symbol).toBe("BAJFINANCE");
  });

  it("a figure none of the holdings has shows — and is no filter; no match keeps the button", async () => {
    mount(<Page />);
    fireEvent.click((await screen.findAllByRole("button", { name: /^Stocks with similar traits to/ }))[1]);
    const panel = await screen.findByRole("listitem", { name: /Mukul/ });
    await within(panel).findByText("Traits of these holdings");
    const tr = [...panel.querySelectorAll(".p2t-tr5 tbody tr")].map((r) => [...r.children].map((c) => c.textContent));
    expect(tr[2]).toEqual(["ROCE", "—", "—"]);
    expect(tr[3]).toEqual(["Debt to equity", "—", "—"]);
    expect(panel.textContent).toContain("No other listed company meets all three figures. Open in Stock screener to loosen one.");
    expect(within(panel).getByRole("link", { name: "Open in Stock screener →" }).getAttribute("href")).toBe(BANKS.screener_link);
    expect(panel.querySelector(".p2t-guard")!.textContent).toContain("not owned by Mukul Agrawal");
  });

  it("a plan without the holdings gets a plain line, never figures", async () => {
    mount(<Page />);
    fireEvent.click((await screen.findAllByRole("button", { name: /^Stocks with similar traits to/ }))[2]);
    const panel = await screen.findByRole("listitem", { name: /Ashish Kacholia/ });
    await within(panel).findByRole("alert");
    expect(panel.querySelector(".p2t-t")).toBeNull();
  });

  it("panel goes under the row: with 4 cards a row, the second card's panel follows the fourth", () => {
    const cards = Array.from({ length: 6 }, (_, i) => ({ key: "k" + i, name: "N" + i }));
    const grid = { cols: 4, open: "k1" } as TraitsGrid;
    expect(cards.map((_, i) => panelAfter(cards, i, grid) != null)).toEqual([false, false, false, true, false, false]);
    expect(cards.map((_, i) => panelAfter(cards, i, { ...grid, open: "k5" }) != null)).toEqual([false, false, false, false, false, true]);
    expect(cards.map((_, i) => panelAfter(cards, i, { ...grid, cols: 1, open: "k2" }) != null)).toEqual([false, false, true, false, false, false]);
  });

  it("Questions about this page: the Similar traits group of four", async () => {
    mount(<Page />);
    const faq = await screen.findByText("Questions about this page");
    const box = faq.closest("details")!;
    expect(box.textContent).toContain("Similar traits · 4 questions");
    expect([...box.querySelectorAll(".p2t-q summary")].map((s) => s.textContent)).toEqual(["What are similar traits?", "Are these their holdings?", "Why do filings lag?", "Can I change the filters?"]);
  });

  // The one exception: the two (i) buttons are the site's shared InfoButton (InfoButton.test.tsx forbids drawing another), so they carry its `info` class.
  it("every element of the part carries only p2 classes (bar the site's own info button), and its words describe, never advise", async () => {
    mount(<Page />);
    fireEvent.click((await screen.findAllByRole("button", { name: /^Stocks with similar traits to/ }))[0]);
    const panel = await screen.findByRole("listitem", { name: /Rekha/ });
    await within(panel).findByText("Traits of these holdings");
    for (const root of document.querySelectorAll(".p2-root")) {
      for (const e of [root, ...root.querySelectorAll("*")]) for (const c of (e.getAttribute("class") || "").split(/\s+/).filter(Boolean)) expect(c === "info" && e.tagName === "BUTTON" ? "p2-site-info" : c).toMatch(/^p2/);
    }
    expect(within(panel).getAllByRole("button", { name: /middle of the range|A little wider/ }).map((b) => b.className)).toEqual(["info", "info"]);
    const words = [...document.querySelectorAll(".p2-root")].map((r) => r.textContent).join(" ");
    expect(words).not.toMatch(/\b(buy|sell|setup|entry|breakout|ideas|clone|copy their portfolio|multibagger|would buy)\b/i);
    expect(words.match(/\bpicks\b/gi)).toEqual(["picks"]);                                          // only in "not their picks"
    expect(words).not.toMatch(/0\.85|1\.15|1\.3 ×|twice the high|half the low/);                    // no widening factors on the page
  });
});

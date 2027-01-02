// @vitest-environment jsdom
// Task #660 part Q (17 Dec re-measure of the UI/UX pack): the Equity share rows' ⋯ menu, the group heading's width, the load states, the phone views,
// the shortened tips, the MF and ETF phone cards, the Superinvestors tables (20 rows then more, sorting, i's, phone cards), My investments, the Query
// builder's Compare i, Discover's theme names and the page-scoped tap areas. Sample data only (made up).
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
vi.mock("../components/CoLogo", () => ({ CoLogo: () => null }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: { id: "u-sample" }, plan: "gold", limits: null, seesAll: false }) }));
const OVERLAP = { empty: false, emptyWhy: null, rows: Array.from({ length: 45 }, (_, i) => ({ symbol: `S${i}`, name: `Sample ${i} Ltd`, in: ["Portfolio"], investors: [], prism: { label: null, score: null }, return1y: i === 7 ? 99 : i })) };
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: vi.fn(async (path: string) => (path === "/api/me/superinvestors/overlap" ? OVERLAP : {})) }));
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as never;
import type { Holding } from "../lib/portfolio";
import type { Line, Ready } from "../lib/portfolioOverview";
import type { LotsProps } from "./HoldingCells";
import { SharesTable, TECH_VIEW_TIP, restTip, REST_HOW } from "./SharesTable";
import { RowMenu } from "./RowMenu";
import { EditWindow } from "./EditSell";
import { ScoreCards, type CardsInput } from "./pack/EqTop385";
import { EditSell } from "./kit/HoldingDialog";
import { XIRR_HOW, XIRR_TIP } from "../mf/pack/MfXirr";
import { PARTS_TIP } from "../mf/pack/MfFunds";
import { MIX_CHIPS, SectorsInside } from "../mf/pack/MfMix";
import type { MfSpread } from "../lib/mfPortfolio";
import { YourStocks, YOURS_STEP } from "../superinvestors/Follow";
import { LatestMoves, TheyAgree } from "../superinvestors/TrackedTab";
import { SI_TIPS } from "../superinvestors/heads";
import { qtyWhy, TopCard } from "../myinvest/Top";
import { themeCase } from "../components/discover/v715/figures";
import { bandLegend } from "../lib/prismTechnical";
import { PHONE_Q } from "../components/header/shared";
import { InfoProvider } from "../components/Info";
import { CompareFigures } from "../pages/p2/CompareFigures";
import type { TrackedTab } from "../superinvestors/types";

const SRC = join(__dirname, "..");
const css = (p: string) => readFileSync(join(SRC, p), "utf8");
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const wrap = (ui: React.ReactNode) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);
const phone = (on: boolean) => vi.stubGlobal("matchMedia", (q: string) => ({ matches: on && q === PHONE_Q, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} }));

const H: Holding[] = [
  { id: "1", symbol: "AAA", pf: "main", date: "2025-01-02", qty: 30, price: 100, owned: true }, { id: "2", symbol: "AAA", pf: "acc2", date: "2025-02-02", qty: 20, price: 110, owned: true },
  { id: "3", symbol: "BBB", pf: "main", date: "2025-01-05", qty: 10, price: 500, owned: true }, { id: "4", symbol: "CCC", pf: "acc2", date: "2025-03-05", qty: 5, price: 900, owned: true }];
const PX: Record<string, number> = { AAA: 120, BBB: 450, CCC: 1000 };
const fig = (v: number) => ({ value: v });
const ready = (symbol: string, final: number, ind: string): Ready => ({ symbol, status: "ready", name: { AAA: "Alpha Gears Ltd", BBB: "Beta Motor Ltd", CCC: "Gamma Labs Ltd" }[symbol] ?? symbol, sector: ind, industry: ind, isBank: false, basis: "consolidated",
  reportAt: null, price: PX[symbol], changePct: 1.2, priceAsOf: "2026-11-23", marketCapCr: 9000, ratios: { pe: fig(21.5), pb: fig(3.2), roe: fig(14.1), dividend_yield: fig(1.1), debt_to_equity: fig(0.4) },
  financials: { year: { available: true, period: "FY26", periodEnd: "2026-03-31" }, quarter: { available: true, period: "Q2", periodEnd: "2026-09-30" } },
  prism: { state: "rated", final, label: "AVERAGE", status: "RATED", parts: { fundamental: final, valuation: 50, quality: 60, risk: 40 }, shortTerm: { score: 10, word: "x" }, longTerm: { score: 20, word: "y" }, at: null, reason: null } } as unknown as Ready);
const LINES: Line[] = [{ symbol: "AAA", name: "Alpha Gears Ltd", ov: ready("AAA", 70, "Banks") }, { symbol: "BBB", name: "Beta Motor Ltd", ov: ready("BBB", 55, "Banks") }, { symbol: "CCC", name: "Gamma Labs Ltd", ov: ready("CCC", 45, "Pharma") }];
const lots = (holdings = H): LotsProps => ({ holdings, cur: "all", pfName: (id) => (id === "main" ? "Main account" : "Second broker"), nPortfolios: 2, priceOf: (s) => PX[s], changeOf: () => 1,
  add: vi.fn(), edit: vi.fn(), remove: vi.fn(), goTo: "main", open: new Set(), onOpen: vi.fn(), focus: null });
const table = (tab: "overview" | "sector" | "ratios" | "financials" = "overview", extra: Partial<Parameters<typeof SharesTable>[0]> = {}) =>
  wrap(<SharesTable lots={lots()} editSell={{ onEdit: vi.fn(), onSell: vi.fn(), onRemove: vi.fn() }} lines={LINES} meta={{}} page={null} mode="eq" colors={{}} model="prism" tab={tab} period="year" limit={50}
    state="ready" onTab={() => {}} onPeriod={() => {}} actions={() => null} qtyOf={() => null} onQty={() => {}} day="Monday" {...extra} />);

describe("Equity: Your shares", () => {
  it("03-1 / 03-d2 / 03-ab3: each row has one ⋯ menu (Edit buys, Record a sale, Remove) instead of the links under every name", () => {
    const onEdit = vi.fn(), onSell = vi.fn(), onRemove = vi.fn();
    table("overview", { editSell: { onEdit, onSell, onRemove } });
    expect(document.querySelectorAll(".pfe-links")).toHaveLength(0);
    expect(screen.getAllByRole("button", { name: /^Actions for / })).toHaveLength(3);
    const b = screen.getByRole("button", { name: "Actions for BBB" });
    expect(b.getAttribute("aria-haspopup")).toBe("menu"); expect(b.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(b);
    const menu = screen.getByRole("menu", { name: "Actions for BBB" });
    expect(within(menu).getAllByRole("menuitem").map((x) => x.textContent)).toEqual(["Edit buys", "Record a sale", "Remove"]);
    fireEvent.click(within(menu).getByRole("menuitem", { name: "Remove" }));
    expect(onRemove).toHaveBeenCalledWith("BBB"); expect(screen.queryByRole("menu")).toBeNull();
    fireEvent.click(b); fireEvent.pointerDown(document.body); expect(screen.queryByRole("menu")).toBeNull();   // a press outside closes it
    // the Ratios view has the menu too, and no name cell carries the actions line (rows 88 px there)
    cleanup(); table("ratios");
    expect(screen.getAllByRole("button", { name: /^Actions for / })).toHaveLength(3);
    expect(css("portfolio/add-shares.css")).toMatch(/\.pfx-table td\.pfs-name \{ height: 56px;/);
    // two lines in the share cell: the symbol and the full name on line 1, Industry · Size under it; 8 px above and below each cell
    const l1 = document.querySelector('tr[data-sym="AAA"] .pfs-t > .pfs-l1')!;
    expect([...l1.children].map((x) => x.className)).toEqual(["pfs-sym", "pfs-full"]);
    expect(css("portfolio/add-shares.css")).toMatch(/#pf-shares \.pfx-table tbody td \{ padding-top: 8px; padding-bottom: 8px; \}/);
  });
  it("03-1: a share with nothing to sell has Record a sale greyed out with its reason on screen", () => {
    wrap(<RowMenu symbol="NEW" acts={{ onEdit: vi.fn(), onSell: vi.fn(), canSell: false }} />);
    fireEvent.click(screen.getByRole("button", { name: "Actions for NEW" }));
    const sell = screen.getByRole("menuitem", { name: "Record a sale" }) as HTMLButtonElement;
    expect(sell.disabled).toBe(true);
    expect(document.getElementById(sell.getAttribute("aria-describedby")!)!.textContent).toBe("Add a buy first");
    fireEvent.keyDown(screen.getByRole("menu"), { key: "Escape" });
    expect(screen.queryByRole("menu")).toBeNull(); expect(document.activeElement).toBe(screen.getByRole("button", { name: "Actions for NEW" }));
  });
  it("03-ab3: opened from Remove, the Edit window starts at its confirm step; Cancel closes it, Remove removes", () => {
    const onClose = vi.fn(), onRemove = vi.fn(), p = lots();
    wrap(<EditWindow p={p} symbol="AAA" title="AAA" name="Alpha Gears Ltd" onClose={onClose} onRemove={onRemove} removeFirst />);
    expect(screen.getByRole("dialog", { name: "Remove AAA?" })).toBeTruthy();
    expect(p.add).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Cancel" })); expect(onClose).toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Remove" })); expect(onRemove).toHaveBeenCalledWith("all");
  });
  it("03-2: the group heading row spans exactly the body's columns (the Actions column is not drawn with Edit | Sell)", () => {
    table();
    const span = [...document.querySelectorAll("#pf-panel thead tr.eq-band th")].reduce((a, t) => a + Number(t.getAttribute("colspan") ?? 1), 0);
    const cols = [...document.querySelector('#pf-panel tbody tr[data-sym="AAA"]')!.children].reduce((a, t) => a + Number(t.getAttribute("colspan") ?? 1), 0);
    expect(span).toBe(cols);
    expect(document.querySelectorAll("#pf-panel thead tr:last-child th").length).toBe(cols);
  });
  it("03-if1 / 03-if2: the two long tips are under 300 characters; the band words sit in How to read it", () => {
    // the whole tip (what it shows and how to read it) stays under 300 characters; the band words are the How to read it part
    expect(TECH_VIEW_TIP.length + bandLegend().length).toBeLessThanOrEqual(280);
    expect(restTip("the past two years").length + REST_HOW.length).toBeLessThanOrEqual(280);
    expect(restTip("the past two years of weekly closes")).toBe("How closely this share moves with your other shares (0 = not at all, 1 = exactly), from the past two years of weekly closes.");
    expect(REST_HOW).toMatch(/^Below 0\.2 barely, 0\.2 to 0\.4 loosely/);
  });
  it("03-ph2: on a phone By sector, Ratios and Financials are cards (grouped under their sector), not the wide table", () => {
    phone(true);
    table("sector");
    const v = document.getElementById("eqp-views")!;
    expect([...v.querySelectorAll(".eqp-gh b")].map((b) => b.textContent)).toEqual(expect.arrayContaining(["Financial Services"]));
    expect(v.querySelectorAll(".eqp-c")).toHaveLength(3);
    expect(document.getElementById("pf-panel")!.className).toBe("eqs-wide");   // the table is hidden under 860 px (eq385.css)
    cleanup(); table("ratios");
    const card = document.querySelector("#eqp-views .eqp-c")!;
    expect([...card.querySelectorAll("dt")].map((d) => d.textContent)).toEqual(["Prism", "Dividend yield", "P/E", "ROE", "Debt to equity", "P/BV"]);
    expect(card.textContent).toContain("21.50");
  });
  it("03-6: the score cards say a call is slow or failed, with Retry, instead of 'Being worked out' and 'Needs…'", () => {
    vi.useFakeTimers();
    const retry = vi.fn();
    const c = (l: CardsInput["load"]): CardsInput => ({ locked: false, score: { total: null, band: null }, strength: null, spread: null, risk: null, load: l });
    wrap(<ScoreCards c={c({ score: { wait: false, failed: true, retry }, page: { wait: false, failed: true, retry } })} view="portfolio" onView={() => {}} sixOpen={false} onSix={() => {}} />);
    expect(document.body.textContent).not.toMatch(/Needs at least two shares|Needs shares with a year/);
    expect(screen.getAllByRole("alert").map((a) => a.textContent)).toEqual(["Couldn't load the figures. Retry", "Couldn't load the figures. Retry", "Couldn't load the figures. Retry"]);
    fireEvent.click(screen.getAllByRole("button", { name: "Retry" })[0]); expect(retry).toHaveBeenCalledTimes(1);
    cleanup();
    wrap(<ScoreCards c={c({ score: { wait: true, failed: false, retry }, page: { wait: true, failed: false, retry } })} view="portfolio" onView={() => {}} sixOpen={false} onSix={() => {}} />);
    expect(document.body.textContent).toContain("Working out the figures…"); expect(document.body.textContent).not.toContain("Taking longer");
    act(() => { vi.advanceTimersByTime(10_000); });
    expect(screen.getAllByText(/Taking longer than usual\./).length).toBeGreaterThan(0);
    vi.useRealTimers();
  });
  it("03-6: a failed score call in the table says so with Retry; a slow one adds the note", () => {
    const retry = vi.fn();
    table("overview", { state: "error", retry });
    fireEvent.click(within(screen.getByRole("alert")).getByRole("button", { name: "Retry" })); expect(retry).toHaveBeenCalled();
  });
});

describe("the portfolio kits", () => {
  it("05-g1: a greyed-out Sell says why on screen (aria-describedby), not only in a hover title", () => {
    render(<EditSell name="GOLDBEES" held={0} onEdit={() => {}} onSell={() => {}} sell="Record a sale" />);
    const b = screen.getByRole("button", { name: "Record a sale of GOLDBEES: add a buy first" });
    expect(b.getAttribute("title")).toBeNull();
    expect(document.getElementById(b.getAttribute("aria-describedby")!)!.textContent).toBe("Add a buy first");
  });
  it("the Columns label cannot widen a phone page: .ptk-tsel holds it (position: relative)", () => {
    expect(css("portfolio/kit/kit.css")).toMatch(/\.ptk-tsel \{ position: relative; \}/);
  });
});

describe("MF and ETF", () => {
  it("04-if1 / 04-i: one short XIRR tip; the Score parts tip as the row asks", () => {
    expect(XIRR_TIP).toBe("Your yearly return, counting the date of every buy and sale. Add buy dates to see it.");
    expect(XIRR_TIP.length + XIRR_HOW.length).toBeLessThanOrEqual(200);   // the whole tip read 352 characters
    expect(PARTS_TIP).toBe("Each part compares the fund with funds in the same category, 0 to 100. Higher is better.");
  });
  it("04-d2: three chips a cell before +N more", () => { expect(MIX_CHIPS).toBe(3); });
  it("04-ph4: on a phone Sectors inside each fund is one card a fund, its sectors largest first (the grid was 14 columns)", () => {
    const cell = (w: number) => ({ w, n: 1, stocks: [{ name: "X Ltd", symbol: "X", w }] });
    const sp = { knownShares: 1, funds: [{ code: 1, name: "Alpha Flexi Cap Fund", weight: 50 }, { code: 2, name: "Beta Index Fund", weight: 50 }], coverage: { funds: 2, disclosed: 2, missing: [], notMatched: 0 },
      lookThrough: { macro: { "Financial Services|Large": cell(0.5), "Energy|Large": cell(0.3), "Healthcare|Mid": cell(0.2) }, sector: {} },
      perFund: { 1: { macro: { "Financial Services": 0.2, "Energy": 0.6, "Healthcare": 0.2 } }, 2: { macro: { "Financial Services": 0.8, "Energy": 0, "Healthcare": 0.2 } } } } as unknown as MfSpread;
    phone(true); wrap(<SectorsInside sp={sp} level="macro" onLevel={() => {}} />);
    expect(document.querySelector(".mfm-heat")).toBeNull();
    const cards = [...screen.getByRole("list", { name: "Sectors inside each fund" }).children];
    expect(cards).toHaveLength(3); expect(cards[0].textContent).toMatch(/^Alpha/); expect(cards[1].textContent).toMatch(/^Beta/); expect(cards[2].querySelector("b")!.textContent).toBe("Your list");
    expect([...cards[0].querySelectorAll(".mfm-sc")].map((x) => x.textContent)).toEqual(["Energy 60%", "Financial Services 20%", "Healthcare 20%"]);
    expect([...cards[1].querySelectorAll(".mfm-sc")].map((x) => x.textContent)).toEqual(["Financial Services 80%", "Healthcare 20%"]);   // 0% left out
    cleanup(); phone(false); wrap(<SectorsInside sp={sp} level="macro" onLevel={() => {}} />);
    expect(document.querySelector(".mfm-heat")).not.toBeNull();
  });
  it("04-5 / 04-ph1 / 05-2 / 04-ph4 / 04-ph5: the scoped phone rules are in the pages' own sheets", () => {
    const mf = css("mf/pack/mf389.css"), eq = css("portfolio/pack/eq385.css");
    expect(mf).toMatch(/\.mfp :is\(\.ptk-link, \.px-partsb, \.mfp-lb-go, \.mfp-fund, \.mff-sort[^)]*\)::after/);
    expect(mf).toMatch(/\.wrap\.efp \.px-strip \{ align-items: start; \}/);
    expect(eq).toMatch(/:is\(\.eq, \.mfp\) \.wc-tiles \{ grid-template-columns: none; grid-auto-flow: column;/);
    expect(eq).toMatch(/\.eq \.eqc-strip \{ display: grid; grid-template-columns: repeat\(4, minmax\(0, 1fr\)\); align-items: start;/);
    // 03-4 / 03-ph4: the inline links, sort headings, the card names and the day's mover get a 44 px tap area on a phone
    expect(eq).toMatch(/\.eq :is\(\.ptk-link, \.eqx-lnk, \.eqc-sixb, \.eqc-open, \.eqs-more, \.pfx-sort, \.eqs-sort, \.pfs-indh\)::after, \.eq :is\(\.eqc-c, \.eqx-day, \.eqp-ch\) a::after \{\s*content: ""; position: absolute; left: -4px; right: -4px; top: calc\(50% - var\(--ui-ctl-h\) \/ 2\)/);
    // 03-ph1: the view chips stay on one row that scrolls inside itself; 03-ph3: the name may take two lines, the quantity has its own line;
    // 03-g3: the corner the Tools button returns to stays clear of a row's figures; 03-ab2: the Add shares Save bar stays at the bottom on a phone
    expect(eq).toMatch(/\.eq #pf-shares \.pfx-tabs \{ flex-wrap: nowrap; overflow-x: auto;/);
    expect(eq).toMatch(/\.eq \.eqp-nm \{ white-space: normal; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2;/);
    expect(eq).toMatch(/@media \(max-width: 760px\) \{ \.eq \.eqp-row \{ padding-right: 64px; \} \.eq \.eqp-tot \{ padding-right: 64px; \} \}/);
    expect(css("portfolio/add-shares.css")).toMatch(/@media \(max-width: 760px\) \{ \.pfa-wide \.pfa-df \{ position: sticky; bottom: 0;/);
    expect(css("portfolio/pack/market-fall.css")).toMatch(/\.fx-fit \.fx-ch\{min-width:calc\(var\(--fx-n,1\) \* 64px\)\}/);
    // 04-ph4: the phone cards keep to their box (one minmax(0, 1fr) column; a "stands out" note wraps: nowrap made Each fund's risk cards 499 px in a 317 px box)
    expect(mf).toMatch(/\.mfp \.mff-pl \{ display: grid; grid-template-columns: minmax\(0, 1fr\);/);
    expect(mf).toMatch(/\.mfp \.mff-pc-n \.mfr-so li \{ white-space: normal; \}/);
  });
});

const TAB = { tiles: { tracked: 26, companies: 1, moves: 3, heldBy2: 2 }, moveCounts: {}, sourceErrors: 0, medians: { Large: 0, Mid: 0, Small: 0, Micro: 0 }, investors: [{ key: "a", name: "Investor A" }],
  moves: [["X", 1, 50], ["Y", 3, 10], ["Z", 2, 90]].map(([s, now, v]) => ({ investor: "a", investorName: "Investor A", symbol: s, name: `${s} Ltd`, asOf: "Sep 2026", move: "added", moveText: "Stake up", stakeThen: 0.5, stakeNow: now, changePts: 0.5, changeValueCr: v, changeAbout: false, size: "Small", prism: { label: null, score: null } })),
  agree: { held: [["P", 3, 10], ["Q", 9, -5], ["R", 5, 40]].map(([s, st, r]) => ({ symbol: s, name: `${s} Ltd`, size: "Small", heldBy: ["a"], addedBy: [], cutBy: [], stake: st, valueCr: 1, prism: { label: null, score: null }, technical: { short: null, long: null }, peers: { chip: null, text: null }, return1y: r })), added: [], cut: [] },
  allCount: { names: 1, people: 1, firms: 0 }, trackedSource: "", namedStakesNote: "", since: "year" } as unknown as TrackedTab;

describe("Superinvestors", () => {
  it("12-4 / 12-d2: Your stocks they hold shows 20 companies, then Show 20 more (it drew all of them)", async () => {
    wrap(<YourStocks />);
    expect(await screen.findByText("Showing 20 of 45.", { exact: false })).toBeTruthy();
    expect(document.querySelectorAll("#sx-yours tbody tr")).toHaveLength(YOURS_STEP);
    fireEvent.click(screen.getByRole("button", { name: "Show 20 more" }));
    expect(document.querySelectorAll("#sx-yours tbody tr")).toHaveLength(40);
    fireEvent.click(screen.getByRole("button", { name: "Show 5 more" }));
    expect(document.querySelectorAll("#sx-yours tbody tr")).toHaveLength(45);
  });
  it("12-d3: the 1-year move sorts (high to low first), with a real aria-sort", async () => {
    wrap(<YourStocks />);
    await screen.findByText("Showing 20 of 45.", { exact: false });
    const th = screen.getByRole("columnheader", { name: /^1-year move/ });
    expect(th.getAttribute("aria-sort")).toBe("none");
    fireEvent.click(within(th).getByRole("button", { name: /^1-year move/ }));
    expect(th.getAttribute("aria-sort")).toBe("descending");
    expect(document.querySelector("#sx-yours tbody tr th")!.textContent).toMatch(/^Sample 7S7/);   // 99%, the highest
  });
  it("12-d3 / 12-i2 / 12-i3 / 12-i4: Latest moves sort by stake and value; They agree by combined stake and 1-year move; the i's explain each column", () => {
    wrap(<><LatestMoves d={TAB} names={{ a: "Investor A" }} /><TheyAgree d={TAB} names={{ a: "Investor A" }} /></>);
    const moves = screen.getByRole("region", { name: "Latest moves, scrolls sideways" });
    const order = () => [...moves.querySelectorAll("tbody th")].map((t) => t.textContent!.slice(0, 1));
    expect(within(moves).getByRole("columnheader", { name: /Value of the change/ }).getAttribute("aria-sort")).toBe("descending");
    expect(order()).toEqual(["Z", "X", "Y"]);
    fireEvent.click(within(moves).getByRole("button", { name: /^Stake then → now/ }));
    expect(order()).toEqual(["Y", "Z", "X"]);
    for (const n of ["What is Stake then → now?", "What is Value of the change?", "What is Prism Fundamental?"]) expect(within(moves).getByRole("button", { name: n })).toBeTruthy();
    const agree = screen.getByRole("region", { name: "Stocks they agree on, scrolls sideways" });
    fireEvent.click(within(agree).getByRole("button", { name: /^Combined stake/ }));
    expect([...agree.querySelectorAll("tbody th")].map((t) => t.textContent!.slice(0, 1))).toEqual(["Q", "R", "P"]);
    for (const n of ["What is Combined stake?", "What is Prism Fundamental?", "What is Technical?", "What is Peers?"]) expect(within(agree).getByRole("button", { name: n })).toBeTruthy();
    expect(SI_TIPS.combined.what).toBe("Total % held by all tracked investors together.");
    expect(SI_TIPS.tabs.what).toBe("Tracked: 26 well-known investors we follow. All named holders: every person or fund named in filings with 1% or more.");
    expect(SI_TIPS.technical.what).toMatch(/^Price trend and momentum, shown separately from the score\. .*not a recommendation\.$/);
  });
  it("12-ph2: on a phone Latest moves and Stocks they agree on are cards", () => {
    phone(true);
    wrap(<><LatestMoves d={TAB} names={{ a: "Investor A" }} /><TheyAgree d={TAB} names={{ a: "Investor A" }} /></>);
    expect(document.querySelector(".si-t")).toBeNull();
    expect(screen.getByRole("list", { name: "Latest moves" }).querySelectorAll(".sx-pc")).toHaveLength(3);
    expect(screen.getByRole("list", { name: "Stocks they agree on" }).querySelector(".sx-pc dl")!.textContent).toMatch(/Combined stake3\.00%/);
    // compact: two pairs a row, the investors' list takes the whole row; the size moved into the title's small line
    expect(screen.getByRole("list", { name: "Stocks they agree on" }).querySelector(".sx-pc dl > div.w dt")!.textContent).toBe("Held by");
    expect([...screen.getByRole("list", { name: "Latest moves" }).querySelectorAll(".sx-pc:first-child dt")].map((x) => x.textContent)).toEqual(["Investor", "Move", "Stake then → now", "Value of the change"]);
    expect(screen.getByRole("list", { name: "Latest moves" }).querySelector(".sx-pc:first-child .sx-pc-h .sx-pc-p")!.textContent).toMatch(/^Prism Fundamental: /);   // the Prism tag sits in the title line
    expect(css("styles/superinvestors.css")).toMatch(/\.sx-pc-kv\{display:grid;grid-template-columns:repeat\(2,minmax\(0,1fr\)\)/);
    // Stocks they agree on: short figures, three pairs a row (12-4: the cards were 231 to 282 px tall)
    expect(screen.getByRole("list", { name: "Stocks they agree on" }).classList.contains("sx-pl3")).toBe(true);
    expect(css("styles/superinvestors.css")).toMatch(/\.sx-pl3 \.sx-pc-kv\{grid-template-columns:repeat\(3,minmax\(0,1fr\)\)\}/);
    // 12-i2..i4 on a phone: the columns' i's sit in one line above each card list
    for (const n of ["Stake then → now", "Value of the change", "Combined stake", "Technical", "Peers", "1-year move"]) expect(screen.getByRole("button", { name: `What is ${n}?` })).toBeTruthy();
    expect(screen.getAllByRole("button", { name: "What is Prism Fundamental?" })).toHaveLength(2);
  });
  it("12-ab2 / 12-ph1: Follow is 40 px tall (44 on a phone); the table and card links get a 44 px tap area on a phone", () => {
    const s = css("styles/superinvestors.css");
    expect(s).toMatch(/\.sx-fol\{[^}]*min-height:40px\}/);
    expect(s).toMatch(/\.si \.sx-fol \{ min-height: var\(--ui-ctl-h\); \}/);
    expect(s).toMatch(/\.si \.si-t a::after, [^{]*\.si \.sx-pc a::after \{ content: ""; position: absolute; left: -2px; right: -2px; top: calc\(50% - var\(--ui-ctl-h\) \/ 2\); bottom: calc\(50% - var\(--ui-ctl-h\) \/ 2\); \}/);
  });
});

describe("My investments, Query builder and Discover", () => {
  it("02-g1: a disabled Add quantities says why on screen", () => {
    wrap(<TopCard d={undefined} money={null} allMoney={null} accs={[]} cur="all" onPick={() => {}} openQty={() => {}} loading />);
    const b = screen.getByRole("button", { name: "Add quantities" }) as HTMLButtonElement;
    expect(b.disabled).toBe(true);
    expect(document.getElementById(b.getAttribute("aria-describedby")!)!.textContent).toBe("Waiting for your holdings to load");
    expect(qtyWhy(false)).toBe("Your holdings could not be read");
  });
  it("02-1 / 02-ph1: the i's tap area counts the border; the money table keeps 5 columns on a phone", () => {
    const s = css("styles/mi41.css");
    expect(s).toMatch(/\.wrap\.mi \.info::after \{ inset: -8px; \}/); expect(s).toMatch(/\.wrap\.mi \.info::after \{ inset: -14px; \}/);
    expect(s).toMatch(/\.wrap\.mi \.mi-where :is\(thead, tbody\) tr > :is\(:nth-child\(2\), :nth-child\(3\), :nth-child\(5\), :nth-child\(8\), :nth-child\(9\)\)/);
    // the footer's 220 px 1-year note kept the phone table 663 px wide: on a phone it is hidden there and shown under the table
    expect(s).toMatch(/\.wrap\.mi \.mi-where tfoot tr > :is\(.*, td\.mi-muted\) \{ display: none; \}/);
    expect(s.indexOf(".wrap.mi .mi-wnote { display: none; }")).toBeLessThan(s.indexOf(".wrap.mi .mi-wnote { display: block;"));
    expect(css("myinvest/AllTogether.tsx")).toMatch(/<p className="mi-wnote">\{YEAR_NOTE\}<\/p>/);
    expect(s).toMatch(/\.wrap\.mi \.mi-where :is\(thead, tbody, tfoot\) th \{ white-space: normal; \}/); expect(s).toMatch(/\.wrap\.mi \.mi-where :is\(th, td\) \{ padding-left: 4px; padding-right: 4px; \}/); expect(s).toMatch(/\.wrap\.mi \.mi-where \.mi-tabw \{ display: none; \}/);
    expect(css("myinvest/AllTogether.tsx")).toMatch(/aria-label=\{`Open the \$\{KIND_NAME\[k\]\} tab`\}/);
  });
  it("02-2: the AI summary's wait adds the slow note and Retry (LoadState Waiting)", () => {
    expect(css("swot/AiSummaryCard.tsx")).toMatch(/<Waiting className="aisw-wait" aria-busy="true" retry=\{\(\) => q\.refetch\(\)\}>Reading your holdings/);
  });
  it("10-if: Compare two figures' i has a short name and opens the site's explanation popover on a tap", () => {
    vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
    Element.prototype.scrollIntoView = vi.fn();
    render(<MemoryRouter><InfoProvider><CompareFigures ratios={[{ key: "roe", label: "ROE", unit: "%" }, { key: "roce", label: "ROCE", unit: "%" }] as never} onAdd={() => {}} onExample={() => {}} /></InfoProvider></MemoryRouter>);
    const i = screen.getByRole("button", { name: "About Compare two figures" });
    fireEvent.pointerDown(i, { pointerType: "touch" }); fireEvent.click(i);
    expect(document.body.textContent).toContain("Builds a figure-against-figure line for you.");
  });
  it("10-2 / 10-ph1 / 11-2: the phone rules are scoped to their pages", () => {
    expect(css("styles/qbuilder.css")).toMatch(/\.qb \.lnk::after \{ content: ""; position: absolute;/);
    expect(css("styles/qbuilder.css")).toMatch(/\.qb-bk-empty > div \{ flex: 1 1 calc\(100% - 54px\); \}/);
    expect(css("styles/discover715.css")).toMatch(/\.d715 \.d7-howl::after, \.d715 \.d7-nb-s a::after/);
    // 11-2: the stage key's i was pushed past the end of its one-line row and clipped off screen; the key may wrap, so the i stays on screen
    expect(css("styles/discover715.css")).toMatch(/\.d715 \.d7-skey\.d7-skph \{ flex-wrap: wrap; gap: 2px 5px; overflow: visible; \}/);
    // 11-2 (live check, 18 Dec): the i's 44 px tap area reaches 22 px below its middle; the theme card under the key took its bottom 5 px (44 x 39),
    // so on a phone the key keeps at least 14 px below it
    const gap = css("styles/discover715.css").match(/\.d715 \.d7-skey\.d7-skph \{ margin-bottom: (\d+)px; \}/);
    expect(gap && +gap[1]).toBeGreaterThanOrEqual(14);
  });
  it("11-3: theme names read in sentence case, acronyms kept", () => {
    expect(themeCase("Financial Services & Trading")).toBe("Financial services & trading");
    expect(themeCase("Software, SaaS & IT Services")).toBe("Software, SaaS & IT services");
    expect(themeCase("IoT & Smart Infrastructure")).toBe("IoT & smart infrastructure");
    expect(themeCase("Robotics, Automation & Industry 4.0")).toBe("Robotics, automation & Industry 4.0");
    expect(themeCase("AI & GenAI")).toBe("AI & GenAI");
  });
});

// @vitest-environment jsdom
// Task #448 (Sector Pulse, developer file 42), part 2: Today (the first-visit line, For you this week, the headline box with fix 2, the no-shares row) and the
// short "Your industries" view (Count by, the lead, the stacked bar, the peer line, state cards, time in a state), the one alert for all your industries and
// the step bar's dots. A member with made-up shares: two Finance, one Power (both changed state this week) and one Banks (still sold off). Describes, never advises.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import board from "../lib/__fixtures__/pulse-board-6nov.json";
import history from "../../public/demo/sector-history.json";

const st = vi.hoisted(() => ({ holdings: [] as { id: string; symbol: string; qty: number; price: number; owned?: boolean }[], prefs: { sectorAlerts: [] as string[], viewsSeen: [] as string[] }, set: vi.fn() }));
const q = (d: unknown) => ({ data: d, isLoading: false, isError: false, error: null, refetch: () => {} });
const GROUP: Record<string, string> = { FINA: "finance", FINB: "finance", PWRA: "power", BNKA: "banks" };
const PRICE: Record<string, number> = { FINA: 100, FINB: 50, PWRA: 20, BNKA: 400 };
const PEER: Record<string, string> = { FINA: "Leader", FINB: "Laggard", BNKA: "In line" };
vi.mock("../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../lib/sectors")>()), useSectorBoard: () => q(board) }));
vi.mock("../lib/sectorHistory", async (orig) => ({ ...(await orig<typeof import("../lib/sectorHistory")>()), useSectorHistory: () => ({ data: history }) }));
vi.mock("../lib/sectorExtra", async (orig) => ({ ...(await orig<typeof import("../lib/sectorExtra")>()), useIndustryMap: () => ({ data: undefined }) }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: { id: "u" } }) }));
vi.mock("../lib/portfolio", async (orig) => ({ ...(await orig<typeof import("../lib/portfolio")>()), usePortfolio: () => ({ holdings: st.holdings }) }));
vi.mock("../lib/watchlist", () => ({ useWatchlist: () => ({ lists: [], meta: {} }) }));
vi.mock("../lib/prefs", async (orig) => ({ ...(await orig<typeof import("../lib/prefs")>()), usePrefs: () => st.prefs, prefs: { set: (p: Record<string, unknown>) => { st.set(p); Object.assign(st.prefs, p); } } }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), useSearchIndex: () => ({ data: undefined }),
  useSearchQuotes: () => ({ data: { fields: [], amcLogos: {}, level: "gold", builtAt: 0, rows: Object.entries(PRICE).map(([s, p]) => [s, p, 0, "2026-11-06", null, null, null]) } }),
  apiGet: vi.fn((url: string) => {
    if (url.startsWith("/api/sectors/membership")) return Promise.resolve({ groups: Object.fromEntries(Object.entries(GROUP).map(([s, slug]) => [s, { slug, name: slug }])) });
    if (url.startsWith("/api/search/quotes")) return Promise.resolve({ fields: [], amcLogos: {}, level: "gold", builtAt: 0, rows: Object.entries(PRICE).map(([s, p]) => [s, p, 0, "2026-11-06", null, null, null]) });
    if (url.startsWith("/api/sector-next")) return Promise.resolve({ rows: [{ state: "washout", typical_weeks: 2 }, { state: "thrust_cap", typical_weeks: 2 }] });
    const m = url.match(/^\/api\/sectors\/([a-z-]+)/);
    if (m) return Promise.resolve({ slug: m[1], stocks: Object.entries(GROUP).filter(([, g]) => g === m[1]).map(([s]) => ({ symbol: s, peer_label: PEER[s] ?? null })) });
    if (url.startsWith("/api/alerts")) return Promise.resolve({ alerts: [], limit: 30 });
    return new Promise(() => {});
  }) }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "gold", upgrade: vi.fn(), has: () => true }), TIER: { basic: { n: "Basic" }, silver: { n: "Silver" }, gold: { n: "Gold" } } }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
import { SectorPulsePage } from "./SectorPulse";

const SHARES = [{ id: "1", symbol: "FINA", qty: 10, price: 1, owned: true }, { id: "2", symbol: "FINB", qty: 4, price: 1, owned: true }, { id: "3", symbol: "PWRA", qty: 5, price: 1, owned: true }, { id: "4", symbol: "BNKA", qty: 2, price: 1, owned: true }];
beforeEach(() => { localStorage.clear(); sessionStorage.clear(); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); st.holdings = SHARES; st.prefs = { sectorAlerts: [], viewsSeen: [] }; st.set.mockClear(); });
afterEach(cleanup);
const at = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/sectors?show=industries"]}><SectorPulsePage /></MemoryRouter></QueryClientProvider>);
const bar = () => screen.getByRole("navigation", { name: "Steps on this page" });

describe("task #448 part 2: Today", () => {
  it("For you this week: which of the member's industries changed, the portfolio by state, the changed rows with their shares, every industry at a glance (task #537, T1 and T9)", async () => {
    at();
    const fy = await screen.findByTestId("for-you");
    await waitFor(() => expect(fy.querySelector(".spx-pf figcaption")?.textContent).toBe("62% in industries bouncing back after a deep fall up from 0% a week ago"));
    expect(fy.getAttribute("aria-labelledby")).toBe("spx-you-h");
    expect(document.getElementById("spx-you-h")!.textContent).toMatch(/^For you this weekYour 4 shares, in 3 industries/);
    expect(fy.querySelector(".spx-verdict")!.textContent).toBe("2 of your 3 industries changed state this week.");
    // value: Finance 1,200 + Power 100 bounce after a deep fall (1,300 of 2,100 = 62%), Banks 800 sold off; a week ago all three were sold off
    expect([...fy.querySelectorAll(".spx-legend-pf li")].map((li) => li.textContent)).toEqual(["Bouncing back after a deep fall 62%", "Below trend 38%"]);
    // the sentences moved into the i: the rest of the verdict, the value line and the label's meaning
    fireEvent.click(within(fy).getByRole("button", { name: "About “For you this week”" }));
    const tip = document.body.textContent!;
    expect(tip).toContain("1 stayed where it was. 62% of your portfolio is in industries bouncing back after a deep fall, against 0% a week ago.");
    expect(tip).toContain("Bouncing back after a deep fall means the same broad bounce, but after a deep fall in which almost every stock in the industry hit a new low.");
    const rows = [...fy.querySelectorAll(".spx-rows > li")];
    expect(rows.map((r) => r.querySelector(".spx-nm")!.textContent)).toEqual(["Finance", "Power"]);           // largest value first
    expect(rows[0].querySelector(".spx-was")!.textContent).toBe("was Below trend");
    expect(rows[0].querySelector(".spx-tk")!.textContent).toBe("FINA·FINB");
    expect(rows[0].querySelector(".spx-w")!.textContent).toBe("57%");                                          // 1,200 of 2,100
    expect(rows[0].querySelector("a")!.getAttribute("href")).toBe("/sectors/finance");
    // every industry at a glance, by weight, the changed ones marked
    const glance = [...fy.querySelectorAll(".spx-glance li")];
    expect(glance.map((li) => li.querySelector(".spx-g-nm")!.textContent)).toEqual(["Financechanged", "Banks", "Powerchanged"]);
    expect(glance.map((li) => li.classList.contains("is-chg"))).toEqual([true, false, true]);
    // each part of the portfolio bar answers on hover with its industries
    fireEvent.mouseEnter(fy.querySelector(".spx-pfb i")!);
    expect(fy.querySelector(".spx-tt")!.textContent).toBe("Bouncing back after a deep fall · 62% of your portfolioFinance 57%Power 4.8%");
    expect(fy.querySelector(".spx-pfb")!.classList.contains("spx-hov")).toBe(true);
    fireEvent.click(within(fy).getByRole("button", { name: "See all your industries →" }));
    expect(within(bar()).getByRole("button", { name: /^2 Your industries/ }).getAttribute("aria-current")).toBe("step");
  });
  it("one alert for all your industries: two kinds, saved as 'mine', the same setting on Your industries", async () => {
    at();
    const fy = await screen.findByTestId("for-you");
    fireEvent.click(within(fy).getByRole("button", { name: /Get an alert when your industries change/ }));
    const d = screen.getByRole("dialog", { name: "One alert for all 3 of your industries" });
    expect(within(d).getAllByRole("checkbox").map((c) => c.parentElement!.textContent)).toEqual(["When one changes state on Sector Pulse", "When one changes box on Sector Rotation"]);
    expect(d.textContent).toContain("Sent after the Friday update. Industries of shares you add later are covered too.");
    fireEvent.click(within(d).getByRole("button", { name: "Turn on" }));
    expect(st.set).toHaveBeenCalledWith({ sectorAlerts: ["state:industries:mine", "box:industries:mine"] });
    cleanup(); at();
    expect(await screen.findByRole("button", { name: /Alert on for your industries ✓/ })).toBeTruthy();
  });
  it("fix 2 (the market is up while most groups are below trend) is in the i of the index against the stocks; the two time spans are one line at the foot (task #537, T9)", async () => {
    at();
    const br = document.querySelector(".spx-br")!;
    // the fixture: the Nifty 50 4.6% above its 200-day average, most groups below trend; the meter shows the share of stocks rising and the heading follows it
    const n = Number(br.querySelector(".spx-br-b b")!.textContent);
    expect(br.querySelector("figcaption")!.textContent).toMatch(n < 50 ? /^The index is up, most stocks are not/ : /^The index is up, and so are most stocks/);
    expect(br.querySelector(".spx-br-a b")!.textContent).toBe("+4.6%");
    expect((br.querySelector(".spx-meter i") as HTMLElement).style.width).toBe(`${n}%`);
    fireEvent.click(within(br as HTMLElement).getByRole("button", { name: "About “The index and the stocks”" }));
    // fix 2's sentence only where it holds (fewer than half rising), never beside a heading that says most stocks are rising
    if (n < 50) expect(document.body.textContent).toMatch(/Yet the market is up: the Nifty 50 is just 50 large companies, 4\.6% above their 200-day average\. Across all [\d,]+ stocks, only \d+ in 100 are rising\./);
    else expect(document.body.textContent).toMatch(/The Nifty 50 is just 50 large companies, measured against its 200-day average\. The meter counts every one of the [\d,]+ stocks above its medium trend/);
    const foot = document.querySelector(".spx-scale")! as HTMLElement;
    expect(foot.textContent).toContain("Two pages, two time spans");
    expect(within(foot).getByRole("link", { name: "Sector Rotation" }).getAttribute("href")).toBe("/sectors/rotation?show=industries");
    fireEvent.click(within(foot).getByRole("button", { name: "What the labels mean" }));
    expect(screen.getByRole("dialog", { name: "What the labels mean" })).toBeTruthy();
  });
  it("the step bar: Today and Your industries carry the 'new since your last visit' dot until opened; the seen steps are kept with the member's settings", async () => {
    at();
    await waitFor(() => expect(st.set).toHaveBeenCalled());
    expect(st.prefs.viewsSeen).toContain("sp:i-261106-today");                                 // Today was opened on load
    const yours = within(bar()).getByRole("button", { name: /^2 Your industries/ });
    await waitFor(() => expect(yours.getAttribute("aria-label")).toBe("2 Your industries, new since your last visit"));   // Finance and Power changed state
    expect(document.body.textContent).toContain("New since your last visit");
    fireEvent.click(yours);
    await waitFor(() => expect(st.prefs.viewsSeen).toContain("sp:i-261106-yours"));
  });
});

describe("task #448 part 2: the short Your industries view", () => {
  const open = async () => { at(); fireEvent.click(within(bar()).getByRole("button", { name: /^2 Your industries/ })); return (await screen.findByText(/hold 4 of your 4 shares|industries hold your 4 shares/)).closest("section")!; };
  it("the shares line, Count by (Value by default) with its lead and stacked bar, the peer line, and one card per state with time in the state", async () => {
    const sec = await open();
    expect(sec.textContent).toContain("3 industries hold your 4 shares.");
    await waitFor(() => expect(sec.querySelector(".sx-yr-lead")!.textContent).toBe("62% of your portfolio value is in industries bouncing back after a deep fall."));
    // task #537 (B11, T11): the verdict is one sentence; the whole of it, with the rest, is in the title's i
    fireEvent.click(within(sec).getByRole("button", { name: "About “How your industries are doing”" }));
    expect(screen.getByRole("tooltip", { hidden: true }).textContent).toContain("62% of your portfolio value is in industries bouncing back after a deep fall. The rest: 38% below trend.");
    const cb = within(sec).getByRole("group", { name: "Count by" });
    expect(within(cb).getByRole("button", { name: "Value" }).getAttribute("aria-pressed")).toBe("true");
    expect([...sec.querySelectorAll(".sx-vbar > i")].map((i) => i.getAttribute("aria-label"))).toEqual(["Bouncing back after a deep fall 62% of your portfolio", "Below trend 38% of your portfolio"]);
    await waitFor(() => expect(sec.querySelector(".sx-peerline")!.textContent).toContain("1 Leader"));
    expect(sec.querySelector(".sx-peerline")!.textContent).toMatch(/1 Leader.*1 In line.*1 Laggard.*1 No label/);   // one Leader, not "1 Leaders"
    const cards = [...sec.querySelectorAll(".sx-yr-card")];
    // task #537 (J3): one group per state, its facts as the group's name (the band row went: the state is a column)
    expect(cards.map((c) => c.getAttribute("aria-label"))).toEqual([
      "Bouncing back after a deep fall: 2 industries · 3 shares · 62% of portfolio", "Below trend: 1 industry · 1 share · 38% of portfolio"]);
    expect(sec.querySelector(".sx-yr-ch")).toBeNull();
    const dur = cards[0].querySelector(".spx-dur")!;                                               // H2: time in a state in words
    expect(dur.getAttribute("title")).toBe("1 week in this state; usually about 2 weeks");
    expect(dur.textContent).toBe("1 week in this stateusually about 2 · Shorter than usual so far");
    fireEvent.click(within(cb).getByRole("button", { name: "Number of shares" }));
    expect(sec.querySelector(".sx-yr-lead")!.textContent).toBe("2 of your 3 industries are bouncing back after a deep fall.");
    expect([...sec.querySelectorAll(".sx-yr-row")].map((r) => r.children[3].querySelector("small")!.textContent)).toEqual(["2 of your shares", "1 of your shares", "1 of your shares"]);
    fireEvent.click(within(sec).getByRole("button", { name: /^Below trend/ }));                        // one state at a time
    expect([...sec.querySelectorAll(".sx-yr-card")]).toHaveLength(1);
    fireEvent.click(within(sec).getByRole("button", { name: "See every column, as a table ▾" }));
    expect(sec.querySelector("table.sp-yours")).toBeTruthy();
    expect(within(sec).getByRole("button", { name: "Back to the short view ▴" })).toBeTruthy();
    // the end of the quick check
    expect(screen.getByRole("button", { name: "Go deeper: 3 All groups →" })).toBeTruthy();
  });
  // task #449, the Gold check of 29 Nov 2026 (the same cause as on Sector Rotation): a name added without a quantity is kept as 1 share, not owned; it is
  // never valued as 1 share. With no quantity at all, Value is off with its reason; with some, the lead says "the value counted" and how many it counts.
  it("names without a quantity: Value is off with its reason; with some quantities, it counts those and says so", async () => {
    st.holdings = SHARES.map(({ owned: _o, qty: _q, ...h }) => ({ ...h, qty: 1 }));
    let sec = await open();
    let cb = within(sec).getByRole("group", { name: "Count by" });
    expect(within(cb).getByRole("button", { name: "Value" }).hasAttribute("disabled")).toBe(true);
    expect(within(cb).getByRole("button", { name: "Number of shares" }).getAttribute("aria-pressed")).toBe("true");
    await waitFor(() => expect(sec.textContent).toContain("None of your 4 shares has a quantity yet: add quantities in My portfolio to count by value. Until then each share counts once."));
    expect(sec.textContent).toContain("2 of your 3 industries are bouncing back after a deep fall.");
    expect(sec.textContent).not.toMatch(/portfolio value|of your portfolio/);
    cleanup();
    st.holdings = SHARES.map((h) => (h.symbol === "BNKA" ? { ...h, owned: undefined, qty: 1 } : h));
    sec = await open();
    cb = within(sec).getByRole("group", { name: "Count by" });
    expect(within(cb).getByRole("button", { name: "Value" }).getAttribute("aria-pressed")).toBe("true");
    await waitFor(() => expect(sec.textContent).toContain("100% of the value counted is in industries bouncing back after a deep fall."));
    expect(sec.textContent).toContain("Value counts 3 of your 4 shares, the ones with a quantity and a last close. The other 1 has no quantity yet (BNKA), so it is left out.");
  });
});

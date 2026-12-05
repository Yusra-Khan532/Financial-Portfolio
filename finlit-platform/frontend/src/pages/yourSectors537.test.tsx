// @vitest-environment jsdom
// Task #537 (dev pack 47 v4.4): the Your sectors step, signed in, on Sector Pulse ("How your industries are doing") and Sector Rotation ("How your groups
// compare"). B11: the toolbar in the header, the verdict, the bar, the label line, the data groups and the ticker chips; H2: time in a state (box) in words,
// tinted at twice the usual or more, and "Both pages, read together" on every row; J3: the state (box) is a column under ONE column header, a darker hairline
// where the next group starts, the rows in the same order; J4: your own shares by ticker, the name on hover; D7: one column header on Rotation.
// A Gold member with seven made-up shares: Finance (2), Power, Banks, Pharma (2) and Aerospace. Figures come from the 6 Nov fixtures; nothing is invented.
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import board from "../lib/__fixtures__/pulse-board-6nov.json";
import rot from "../lib/__fixtures__/rotation-6nov.json";
import history from "../../public/demo/sector-history.json";
import { prefs } from "../lib/prefs";
import { bothPages, rankLine, stayWords } from "../lib/yourSectors";
import { boxStay } from "../lib/rotation449";
import type { RotationRow } from "../lib/rotation";

type H = { id: string; symbol: string; qty: number; price: number; owned?: boolean };
const st = vi.hoisted(() => ({ holdings: [] as H[] }));
const q = (d: unknown) => ({ data: d, isLoading: false, isError: false, error: null, refetch: () => {} });
const GROUP: Record<string, string> = { FINA: "finance", FINB: "finance", FINC: "finance", FIND: "finance", FINE: "finance", FINF: "finance", PWRA: "power", BNKA: "banks",
  SUNPHARMA: "pharmaceuticals-biotechnology", CIPLA: "pharmaceuticals-biotechnology", DIXON: "aerospace-defense" };
const PRICE: Record<string, number> = { FINA: 100, FINB: 50, FINC: 10, FIND: 10, FINE: 10, FINF: 10, PWRA: 20, BNKA: 400, SUNPHARMA: 100, CIPLA: 100, DIXON: 250 };
const PEER: Record<string, string> = { FINA: "Leader", FINB: "Laggard", FINC: "In line", FIND: "In line", FINE: "Laggard", FINF: "Leader", BNKA: "In line", SUNPHARMA: "Leader", CIPLA: "Laggard", DIXON: "Leader" };
const NAME: Record<string, string> = { FINA: "Fin A Limited", FINB: "FINB", PWRA: "Power A Ltd", BNKA: "Bank A Ltd", SUNPHARMA: "Sun Pharmaceutical Industries Ltd", CIPLA: "Cipla Ltd", DIXON: "Dixon Technologies (India) Ltd" };
const QROWS = Object.entries(PRICE).map(([s, p]) => [s, p, 0, "2026-11-06", null, null, null]);
vi.mock("../lib/rotation", async (orig) => ({ ...(await orig<typeof import("../lib/rotation")>()), useRotationMap: () => q(rot) }));
vi.mock("../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../lib/sectors")>()), useSectorBoard: () => q(board) }));
vi.mock("../lib/sectorHistory", async (orig) => ({ ...(await orig<typeof import("../lib/sectorHistory")>()), useSectorHistory: () => ({ data: history }) }));
vi.mock("../lib/sectorExtra", async (orig) => ({ ...(await orig<typeof import("../lib/sectorExtra")>()), useIndustryMap: () => ({ data: undefined }) }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: { id: "u1", email: "m@example.com", name: "M", role: "investor", plan: "gold" }, seesAll: false }) }));
vi.mock("../lib/portfolio", async (orig) => ({ ...(await orig<typeof import("../lib/portfolio")>()), usePortfolio: () => ({ holdings: st.holdings }) }));
vi.mock("../lib/watchlist", () => ({ useWatchlist: () => ({ lists: [], meta: {} }) }));
vi.mock("../lib/prismScores", async (orig) => ({ ...(await orig<typeof import("../lib/prismScores")>()), usePrismScores: () => ({}) }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), useSearchIndex: () => ({ data: undefined }),
  useSearchQuotes: () => ({ data: { fields: [], amcLogos: {}, level: "gold", builtAt: 0, rows: QROWS } }),
  useQuotesFor: () => ({ data: { fields: [], rows: Object.entries(PRICE) } }),
  apiGet: vi.fn((url: string) => {
    if (url.startsWith("/api/sectors/membership")) return Promise.resolve({ groups: Object.fromEntries(Object.entries(GROUP).map(([s, slug]) => [s, { slug, name: slug }])) });
    if (url.startsWith("/api/search/quotes")) return Promise.resolve({ fields: [], amcLogos: {}, level: "gold", builtAt: 0, rows: QROWS });
    if (url.startsWith("/api/sector-next")) return Promise.resolve({ rows: [{ state: "washout", typical_weeks: 2 }, { state: "thrust_cap", typical_weeks: 2 }] });
    const m = url.match(/^\/api\/sectors\/([a-z-]+)/);
    if (m) return Promise.resolve({ slug: m[1], name: m[1], not_counted: null,
      stocks: Object.entries(GROUP).filter(([, g]) => g === m[1]).map(([s]) => ({ symbol: s, name: NAME[s], peer_label: PEER[s] ?? null })) });
    if (url.startsWith("/api/alerts")) return Promise.resolve({ alerts: [], limit: 30 });
    return new Promise(() => {});
  }) }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "gold", upgrade: vi.fn(), has: () => true }), TIER: { basic: { n: "Basic" }, silver: { n: "Silver" }, gold: { n: "Gold" } } }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
import { SectorPulsePage } from "./SectorPulse";
import { SectorRotationPage } from "./SectorRotation";

const SEVEN = ["FINA", "FINB", "PWRA", "BNKA", "SUNPHARMA", "CIPLA", "DIXON"];
const own = (syms: string[]): H[] => syms.map((s, i) => ({ id: String(i), symbol: s, qty: 2 + i, price: 1, owned: true }));
beforeEach(() => {
  localStorage.clear(); sessionStorage.clear(); prefs.set({ viewsSeen: [], sectorAlerts: [] });
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  st.holdings = own(SEVEN);
});
afterEach(cleanup);

const pulse = async () => {
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/sectors?show=industries"]}><SectorPulsePage /></MemoryRouter></QueryClientProvider>);
  fireEvent.click(within(screen.getByRole("navigation", { name: "Steps on this page" })).getByRole("button", { name: /^2 Your industries/ }));
  const sec = (await screen.findByRole("heading", { name: /How your industries are doing/ })).closest("section") as HTMLElement;
  await waitFor(() => expect(sec.querySelectorAll(".sx-yr-row a.sx-pl[title*=' in its ']").length).toBeGreaterThan(0));   // the labels and names are in
  return sec;
};
const rotation = async () => {
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/sectors/rotation?show=industries"]}><SectorRotationPage /></MemoryRouter></QueryClientProvider>);
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });
  fireEvent.click(screen.getByRole("button", { name: /^2 Your groups/ }));
  const step = document.querySelector('[data-r49-step="yours"]') as HTMLElement;
  await waitFor(() => expect(step.querySelector('a.r49-peer[data-sym="SUNPHARMA"]')?.getAttribute("title")).toBe("Sun Pharmaceutical Industries · Leader in its sector"));
  return step;
};
/** a header cell's own words, without its i and its small second line */
const words = (el: Element) => { const c = el.cloneNode(true) as Element; c.querySelectorAll("button, small").forEach((x) => x.remove()); return c.textContent!.trim(); };
const head = (sec: HTMLElement) => sec.querySelector(".spx-h") as HTMLElement;

describe("task #537 B11: the toolbar is in the section header", () => {
  it("Sector Pulse: Alert me, Why it matters and things to know at the title's right; Industries of and Count by on the header's own row", async () => {
    const sec = await pulse();
    const side = head(sec).querySelector(".spx-h-side") as HTMLElement;
    const alert = within(side).getByRole("button", { name: "Get an alert when your industries change" });   // the short word, the whole sentence as its name
    expect(alert.textContent).toBe("Alert me");
    expect(within(side).getByRole("button", { name: /^Why it matters/ })).toBeTruthy();
    expect(within(side).getByRole("button", { name: /thing(s)? to know$/ })).toBeTruthy();
    const ctl = head(sec).querySelector(".spx-h-bar > .spx-ctl") as HTMLElement;
    expect(within(ctl).getByRole("group", { name: "Which shares" }).textContent).toMatch(/^Industries of.*My portfolio.*My watchlist.*Both$/);
    expect([...within(ctl).getByRole("group", { name: "Count by" }).querySelectorAll("button[aria-pressed]")].map((b) => b.textContent)).toEqual(["Value", "Number of shares"]);
    expect(sec.querySelectorAll('[role="group"][aria-label="Count by"]')).toHaveLength(1);                 // moved, not copied
    expect(sec.querySelector(".sx-yr [aria-label='Which shares']")).toBeNull();
  });
  it("Sector Rotation: the same tools (Alert me is new here) and the same row under the title", async () => {
    const step = await rotation();
    const side = head(step).querySelector(".spx-h-side") as HTMLElement;
    const alert = within(side).getByRole("button", { name: "Get an alert when your groups change" });
    expect(alert.textContent).toBe("Alert me");
    const why = within(side).getByRole("button", { name: /^Why it matters/ });                              // a button, as on Sector Pulse (no panel over Count by)
    const open = why.getAttribute("aria-expanded") === "true";
    expect(!!step.querySelector("#sx-yours-why")).toBe(open);
    fireEvent.click(why);
    expect(why.getAttribute("aria-expanded")).toBe(String(!open));
    expect(step.querySelector("#sx-yours-why")?.textContent ?? "").toBe(open ? "" : "A share in a leading group has the wind behind it; a share in a lagging one is swimming against the current. This shows which of your shares have which.");
    expect(step.querySelector(".spx-h details.sx-why")).toBeNull();
    expect(within(side).getByRole("button", { name: /things? to know$/ })).toBeTruthy();
    const ctl = head(step).querySelector(".spx-h-bar > .spx-ctl") as HTMLElement;
    expect(within(ctl).getByRole("group", { name: "Which shares" }).textContent).toMatch(/^Groups of/);
    expect(within(ctl).getByRole("group", { name: "Count by" })).toBeTruthy();
    expect(step.querySelectorAll('[role="group"][aria-label="Count by"]')).toHaveLength(1);
    // the alert is the one setting for all the member's groups (the same as Today's): it opens the two kinds
    fireEvent.click(alert);
    expect(screen.getByText(/One alert for all 5 of your groups/)).toBeTruthy();
  });
});

describe("task #537 B11: the verdict, the bar and the label line", () => {
  it("Sector Pulse: one bold sentence in the serif class; the bar's parts are named; the label line is words with dots, no pills", async () => {
    const sec = await pulse();
    const lead = sec.querySelector(".sx-yr-lead") as HTMLElement;
    expect(lead.classList.contains("spx-lead-l")).toBe(true);
    expect(lead.textContent).toBe("58% of your portfolio value is in industries below trend.");
    expect(lead.children).toHaveLength(1);
    const bar = within(sec).getByRole("group", { name: "Your portfolio by state" });
    expect(bar.classList.contains("spx-pbar")).toBe(true);
    expect([...bar.querySelectorAll("i")].map((i) => i.getAttribute("aria-label"))).toEqual([
      "Bouncing back after a deep fall 7.5% of your portfolio", "Bouncing back 35% of your portfolio", "Below trend 58% of your portfolio"]);
    expect([...bar.querySelectorAll("i")].map((i) => i.textContent)).toEqual(["", "35%", "58%"]);   // too thin a part carries no figure
    const pl = sec.querySelector(".sx-peerline") as HTMLElement;
    expect(pl.textContent).toMatch(/^Your shares vs their industryi 3 Leaders/);
    expect([...pl.querySelectorAll("span.sx-pl")].map((s) => s.textContent)).toEqual(["3 Leaders", "1 In line", "2 Laggards", "1 No label"]);
    expect([...pl.querySelectorAll("span.sx-pl")].every((s) => s.querySelector("i[aria-hidden='true']"))).toBe(true);   // the dot
    expect(pl.querySelector("a, button:not(.sp-i)")).toBeNull();
    expect(pl.querySelector(".spx-peerbar")).toBeTruthy();
  });
  it("Sector Rotation: the same three parts", async () => {
    const step = await rotation();
    const lead = step.querySelector(".r49-lead") as HTMLElement;
    expect(lead.classList.contains("spx-lead-l")).toBe(true);
    expect(lead.textContent).toBe("41% of your portfolio value is in groups that are behind and slowing.");
    const bar = within(step).getByRole("group", { name: "Your portfolio by box" });
    expect([...bar.querySelectorAll("i")].map((i) => i.getAttribute("aria-label"))).toEqual([
      "Ahead and gaining 23% of your portfolio", "Ahead but slowing 35% of your portfolio", "Behind but gaining 1.4% of your portfolio", "Behind and slowing 41% of your portfolio"]);
    const pl = step.querySelector(".r49-peerline") as HTMLElement;
    expect(pl.textContent).toMatch(/^Your shares vs their groupi 3 Leaders/);
    expect([...pl.querySelectorAll("span.r49-peer")].map((s) => s.textContent)).toEqual(["3 Leaders", "1 In line", "2 Laggards", "1 No label"]);
    expect(pl.querySelector("a")).toBeNull();
  });
});

describe("task #537 J3 and D7: one column header, the state (box) as a column, a group per state (box)", () => {
  it("Sector Pulse: one header of five columns, State among them; a group per state with no band row; rows in the same order", async () => {
    const sec = await pulse();
    const heads = sec.querySelectorAll(".spx-yr-head");
    expect(heads).toHaveLength(1);
    expect([...heads[0].children].map((c) => c.firstChild?.textContent)).toEqual(["Industry", "State", "On Sector Rotation", "Stocks rising now", "Your shares"]);
    expect(heads[0].querySelector(".spx-yr-sth small")?.textContent).toBe("Sector Pulse, this week");
    expect(within(heads[0] as HTMLElement).getAllByRole("button", { name: /^About/ }).map((b) => b.getAttribute("aria-label"))).toEqual([
      "About “Time in a state”", "About “On Sector Rotation”", "About “% of your portfolio”", "About “Share colours”"]);
    const cards = [...sec.querySelectorAll(".sx-yr-card")];
    expect(cards.map((c) => c.getAttribute("data-state"))).toEqual(["crash", "bouncing", "sold_off"]);
    expect(sec.querySelector(".sx-yr-ch")).toBeNull();
    expect([...sec.querySelectorAll(".sx-yr-row a.sp-ind")].map((a) => a.textContent)).toEqual(["Finance", "Power", "Aerospace & Defense", "Banks", "Pharmaceuticals & Biotechnology"]);
    // every row names its state in the State column, the same state as its group
    for (const c of cards) for (const r of c.querySelectorAll(".sx-yr-row")) expect(r.querySelector(".spx-yr-st .sp-chip")?.className).toBe(`sp-chip sp-st-${c.getAttribute("data-state")}`);
    // the filter is unchanged: one state at a time
    fireEvent.click(within(within(sec).getByRole("group", { name: "Your industries by state" })).getByRole("button", { name: /^Below trend/ }));
    expect([...sec.querySelectorAll(".sx-yr-card")].map((c) => c.getAttribute("data-state"))).toEqual(["sold_off"]);
    expect(sec.querySelectorAll(".spx-yr-head")).toHaveLength(1);
  });
  it("Sector Rotation: one table, one thead with a Box column, a tbody per box and a darker hairline where the next box starts", async () => {
    const step = await rotation();
    const tables = step.querySelectorAll("table.r49-yt");
    expect(tables).toHaveLength(1);
    expect(tables[0].querySelectorAll("thead")).toHaveLength(1);
    expect([...tables[0].querySelectorAll("thead th")].map(words)).toEqual(["Group", "Box", "Rank · 4-week move", "Last month vs average · % of your portfolio", "Your shares"]);
    expect(tables[0].querySelector("th.spx-th-box small")?.textContent).toBe("Sector Rotation, this week");
    const bodies = [...tables[0].querySelectorAll("tbody")];
    expect(bodies.map((b) => b.getAttribute("aria-label"))).toEqual(["Ahead and gaining: 1 group", "Ahead but slowing: 1 group", "Behind but gaining: 1 group", "Behind and slowing: 2 groups"]);
    expect(bodies.map((b) => b.querySelector("tr")!.classList.contains("spx-gfirst"))).toEqual([false, true, true, true]);
    expect(tables[0].querySelectorAll("tr.spx-gfirst")).toHaveLength(3);                                     // only the first row of a later box
    expect([...tables[0].querySelectorAll("td.spx-td-box .sp-chip")].map((c) => c.textContent)).toEqual(["↗Ahead and gaining", "→Ahead but slowing", "↑Behind but gaining", "↘Behind and slowing", "↘Behind and slowing"]);
    expect(step.querySelector(".r49-yc-h")).toBeNull();
  });
});

describe("task #537 B11 and J4: your shares as ticker chips", () => {
  it("Sector Pulse: outline chips with a label dot, the ticker only, the name on hover; '+N more' after four", async () => {
    st.holdings = own([...SEVEN, "FINC", "FIND", "FINE", "FINF"]);
    const sec = await pulse();
    const fin = [...sec.querySelectorAll(".sx-yr-row")].find((r) => r.querySelector("a.sp-ind")?.textContent === "Finance") as HTMLElement;
    const chips = [...fin.querySelectorAll("a.sx-pl")];
    expect(chips.map((a) => a.textContent)).toEqual(["FINA", "FINF", "FINC", "FIND"]);                     // Leaders, In line, then Laggards
    expect(chips.every((a) => a.querySelector("i[aria-hidden='true']"))).toBe(true);
    expect(chips[0].getAttribute("title")).toBe("Fin A · Leader in its industry");
    expect(chips[0].getAttribute("aria-label")).toBe("FINA, Leader");
    const more = within(fin).getByRole("button", { name: "Show 2 more of your shares in Finance" });
    expect(more.textContent).toBe("+2 more ▾");
    fireEvent.click(more);
    expect([...fin.querySelectorAll("a.sx-pl")].map((a) => a.textContent)).toEqual(["FINA", "FINF", "FINC", "FIND", "FINB", "FINE"]);
    expect(fin.querySelector('a.sx-pl[data-sym="FINB"]')?.getAttribute("title")).toBe("FINB · Laggard in its industry");   // a name that is the ticker is not repeated
  });
  it("Sector Rotation: the same chips, the name on hover", async () => {
    const step = await rotation();
    const pharma = step.querySelector('tbody[data-box="ahead_gaining"] tr') as HTMLElement;
    expect([...pharma.querySelectorAll("a.r49-peer")].map((a) => [a.textContent, a.getAttribute("title")])).toEqual([
      ["SUNPHARMA", "Sun Pharmaceutical Industries · Leader in its sector"], ["CIPLA", "CIPLA · Laggard in its sector"]]);
    expect(step.querySelector('a.r49-peer[data-sym="DIXON"]')?.getAttribute("title")).toBe("Dixon Technologies (India) · Leader in its sector");
  });
});

describe("task #537 H2: time in a state (box) in words; both pages, read together", () => {
  it("Sector Pulse: the stay and the usual in words; tinted only at twice the usual or more; a Both pages line on every row", async () => {
    const sec = await pulse();
    const row = (n: string) => [...sec.querySelectorAll(".sx-yr-row")].find((r) => r.querySelector("a.sp-ind")?.textContent === n) as HTMLElement;
    const banks = row("Banks").querySelector(".spx-dur") as HTMLElement;
    expect(banks.querySelector(".spx-dur-w")?.textContent).toBe("8 weeks in this state");
    expect(banks.querySelector(".spx-dur-u")?.textContent).toBe("usually about 2 · twice the usual or more");
    expect(banks.className).toBe("spx-dur is-long is-long2");
    const fin = row("Finance").querySelector(".spx-dur") as HTMLElement;
    expect(fin.textContent).toBe("1 week in this stateusually about 2 · shorter than usual so far");
    expect(fin.className).toBe("spx-dur");
    expect(row("Aerospace & Defense").querySelector(".spx-dur")?.textContent).toBe("1 week in this state");   // no usual stay known: no comparison
    const both = [...sec.querySelectorAll(".sx-yr-row")].map((r) => r.querySelector(".spx-both")?.textContent);
    expect(both).toEqual([
      "Mixed: turning up now, but still behind other industries over 6 months",
      "Mixed: turning up now, but still behind other industries over 6 months",
      "Strong on both pages: turning up now, and ahead of other industries over 6 months",
      "Weak on both pages: below trend now, and behind other industries over 6 months",
      "Mixed: ahead over 6 months, but below trend now"]);
    expect(row("Banks").querySelector(".spx-both")?.classList.contains("spx-both-bad")).toBe(true);
  });
  it("Sector Rotation: 'in this box'; the Pulse state and a Both pages line on every row", async () => {
    const step = await rotation();
    expect([...step.querySelectorAll("table.r49-yt tbody tr .spx-dur .spx-dur-w")].map((s) => s.textContent)).toEqual([
      "1 week in this box", "2 weeks in this box", "1 week in this box", "12 weeks in this box", expect.stringMatching(/^\d+\+? weeks? in this box$/)]);
    const rows = [...step.querySelectorAll("table.r49-yt tbody tr")];
    expect(rows.every((r) => r.querySelector(".spx-both"))).toBe(true);
    expect(rows[1].querySelector(".spx-both")?.textContent).toBe("Strong on both pages: turning up now, and ahead of other groups over 6 months");
    expect(rows[3].querySelector(".spx-both")?.textContent).toBe("Weak on both pages: below trend now, and behind other groups over 6 months");
    // the rank line says the same in words for screen readers
    expect(rows[0].querySelector(".spx-rk .spx-vh")?.textContent).toBe("rank 1 of 37 · ▲ 5 in 4 weeks");
  });
});

describe("task #537: the Gold checks of 29 Nov stay", () => {
  it("Sector Rotation: with no quantity Value is off with its reason; with some, 'of the value counted'", async () => {
    st.holdings = SEVEN.map((s, i) => ({ id: String(i), symbol: s, qty: 1, price: 1 }));
    let step = await rotation();
    let cb = within(head(step)).getByRole("group", { name: "Count by" });
    expect(within(cb).getByRole("button", { name: "Value" }).hasAttribute("disabled")).toBe(true);
    expect(within(cb).getByRole("button", { name: "Number of shares" }).getAttribute("aria-pressed")).toBe("true");
    expect(step.textContent).not.toMatch(/portfolio value|of your portfolio/);
    cleanup();
    st.holdings = own(SEVEN).map((h) => (h.symbol === "BNKA" ? { ...h, owned: undefined, qty: 1 } : h));
    step = await rotation();
    cb = within(head(step)).getByRole("group", { name: "Count by" });
    expect(within(cb).getByRole("button", { name: "Value" }).getAttribute("aria-pressed")).toBe("true");
    expect(step.querySelector(".r49-lead")?.textContent).toMatch(/ of the value counted /);
    expect(within(step).getByRole("group", { name: "The value counted, by box" })).toBeTruthy();
  });
  it("Sector Pulse: the same, in the header's Count by", async () => {
    st.holdings = SEVEN.map((s, i) => ({ id: String(i), symbol: s, qty: 1, price: 1 }));
    const sec = await pulse();
    const cb = within(head(sec)).getByRole("group", { name: "Count by" });
    expect(within(cb).getByRole("button", { name: "Value" }).hasAttribute("disabled")).toBe(true);
    expect(sec.textContent).toContain("None of your 7 shares has a quantity yet: add quantities in My portfolio to count by value.");
    expect(sec.querySelector(".sx-yr-lead")?.textContent).toBe("2 of your 5 industries are bouncing back after a deep fall.");
    expect(sec.textContent).not.toMatch(/portfolio value|of your portfolio/);
    expect([...sec.querySelectorAll(".sx-yr-row")].map((r) => r.children[3].querySelector("small")?.textContent)).toEqual([
      "2 of your shares", "1 of your shares", "1 of your shares", "1 of your shares", "2 of your shares"]);
  });
});

describe("task #537: the pure helpers", () => {
  it("stayWords: H2's words, the tint only at twice the usual or more, 'N+' runs counted as at least N + 1", () => {
    expect(stayWords({ weeks: 3, whole: false }, 2)).toEqual({ now: "3 weeks in this state", usual: "usually about 2 · longer than usual", vs: "longer", label: "3 weeks in this state; usually about 2 weeks", tint: false });
    expect(stayWords({ weeks: 2, whole: false }, 2)?.usual).toBe("usually about 2 · about the usual");
    expect(stayWords({ weeks: 1, whole: false }, 2)?.usual).toBe("usually about 2 · shorter than usual so far");
    expect(stayWords({ weeks: 4, whole: false }, 2)).toMatchObject({ vs: "twice", tint: true, usual: "usually about 2 · twice the usual or more" });
    expect(stayWords({ weeks: 3, whole: true }, 2, "box")).toMatchObject({ now: "3+ weeks in this box", vs: "twice", tint: true });
    expect(stayWords({ weeks: 1, whole: false }, undefined)).toEqual({ now: "1 week in this state", usual: null, vs: null, label: "1 week in this state", tint: false });
    expect(stayWords(null, 2)).toBeNull();
  });
  it("bothPages: strong, mixed, weak, no clear signal; no line for the middle or no box", () => {
    expect(bothPages("rising", "ahead_gaining", "group")).toEqual({ tone: "good", b: "Strong on both pages", text: "turning up now, and ahead of other groups over 6 months" });
    expect(bothPages("crash", "behind_slipping")).toEqual({ tone: "mixed", b: "Mixed", text: "turning up now, but still behind other sectors over 6 months" });
    expect(bothPages("losing", "ahead_slowing", "industry")?.text).toMatch(/^ahead over 6 months, but .+ now$/);
    expect(bothPages("sold_off", "behind_gaining", "industry")).toEqual({ tone: "bad", b: "Weak on both pages", text: "below trend now, and behind other industries over 6 months" });
    expect(bothPages("no_signal", "ahead_gaining")).toEqual({ tone: "mixed", b: "No clear signal now", text: "ahead over 6 months" });
    expect(bothPages("rising", "middle")).toBeNull();
    expect(bothPages("rising", null)).toBeNull();
    expect(bothPages(null, "ahead_gaining")).toBeNull();
  });
  it("rankLine: best rank at the right; the stretch from 4 weeks ago", () => {
    expect(rankLine(1, 37, 5)).toEqual({ now: 100, was: 86.1, left: 86.1, width: 13.9, dir: "up" });
    expect(rankLine(3, 37, -1)).toEqual({ now: 94.4, was: 97.2, left: 94.4, width: 2.8, dir: "dn" });
    expect(rankLine(10, 37, 0)?.dir).toBeNull();
    expect(rankLine(10, 37, null)).toMatchObject({ width: 0, dir: null });
    expect(rankLine(null, 37, 1)).toBeNull();
    expect(rankLine(1, 1, 0)).toBeNull();
  });
  it("boxStay: weeks in the box; a run as long as the history it is counted from is 'N+'", () => {
    const row = (corner: string, weeks: number, hist: string[]) => ({ corner, weeks_in_corner: weeks, rank_history: hist.map((c) => ({ corner: c })) }) as unknown as RotationRow;
    expect(boxStay(row("ahead_gaining", 2, ["middle", "ahead_gaining", "ahead_gaining"]))).toEqual({ weeks: 2, whole: false });
    expect(boxStay(row("ahead_gaining", 3, ["ahead_gaining", "ahead_gaining", "ahead_gaining"]))).toEqual({ weeks: 2, whole: true });
    expect(stayWords(boxStay(row("ahead_gaining", 3, ["ahead_gaining", "ahead_gaining", "ahead_gaining"])), undefined, "box")?.now).toBe("2+ weeks in this box");
  });
});

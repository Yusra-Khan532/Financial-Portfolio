// Task #748 (dashboard developer pack of 16 Dec 2026, 01 §2, §3 and §5): the dashboard's 11 numbered sections, in a fixed order with fixed numbers,
// the "Layout" presets (My own layout, Long-term investor, Mutual fund investor, Active trader) and the member's choices: sections switched off,
// sections that start folded, Compact or Detailed, the tour. Saved with the account (prefs.dashLayout; the server checks the same values in
// auth/routes.py DashLayout). Replaces task #616's 14 sections and six personas: the AI summary, the Watchlist and "Your funds this week" are no longer
// sections (01 §2: Watchlist and the weekly fund checks are in Your money), and Learn, Shortcuts and Your screens and baskets are not in the pack.
// Words describe; nothing here advises.

/** The 11 sections (01 §2): the number is the place in this list and never changes, even when a section is switched off. `sub` is the line under the
 *  title, word for word from the pack's preview (hidden in Compact). `pair` sections sit side by side on a wide screen (09 and 10, equal height). */
export const FD_BLOCKS = [
  { id: "money", title: "Your money", short: "Your money", sub: "Shares, funds, ETFs and your watchlist. Pick a portfolio, switch tabs or search any holding.", half: false },
  { id: "alerts", title: "Alerts", short: "Alerts", sub: "Newest alerts on what you hold, biggest holding first. See all to search and filter.", half: false },
  { id: "week", title: "Your week ahead", short: "Week ahead", sub: "Results, meetings and record dates for the stocks you hold and follow.", half: false },
  { id: "news", title: "News, results and IPO", short: "News & IPO", sub: "Results due, every IPO open now and the latest filings.", half: false },
  { id: "brief", title: "Market brief", short: "Market brief", sub: "What happened before the open, at the open and so far today, in plain words.", half: false },
  { id: "market", title: "The market", short: "The market", sub: "Today so far · the Nifty 50, every index and how many stocks are rising.", half: false },
  { id: "sectors", title: "Sectors and industries", short: "Sectors", sub: "Today's move by NSE sector, and Sector Pulse for the sectors you hold.", half: false },
  { id: "income", title: "Dividends", short: "Dividends", sub: "What your shares paid this financial year, and what is coming up.", half: false },
  { id: "flows", title: "FII / DII flows", short: "FII / DII", sub: "Net buying (+) or selling (−) in the cash market, ₹ crore.", half: true },
  { id: "global", title: "Global markets", short: "Global", sub: "Overseas indices, commodities and currencies, each with its own date.", half: true },
  { id: "heat", title: "Heatmap", short: "Heatmap", sub: "Colour is the day’s move. Pick any index, sector or industry.", half: false },
] as const;
export type FdId = (typeof FD_BLOCKS)[number]["id"];
export const FD_IDS = FD_BLOCKS.map((b) => b.id) as FdId[];
export const FD_BY = Object.fromEntries(FD_BLOCKS.map((b) => [b.id, b])) as Record<FdId, (typeof FD_BLOCKS)[number]>;
export const isFdId = (v: unknown): v is FdId => typeof v === "string" && (FD_IDS as string[]).includes(v);
/** A section's fixed number, "01" to "11". */
export const fdNo = (id: FdId) => String(FD_IDS.indexOf(id) + 1).padStart(2, "0");

/** The "Layout" presets (01 §5, the preview's LAYOUTS and PRESET). A preset opens and folds sections; it never switches one off. */
export const FD_PEOPLE = {
  long: { name: "Long-term investor", who: "Your money, sectors and dividends first; trading views folded", open: ["money", "alerts", "sectors", "income"], fold: ["flows", "global", "heat"], tab: "all" },
  funds: { name: "Mutual fund investor", who: "Funds and dividends open; stock trading views folded", open: ["money", "income", "brief"], fold: ["flows", "global", "heat", "sectors"], tab: "mf" },
  active: { name: "Active trader", who: "Market, brief, heatmap and flows open", open: ["market", "brief", "heat", "flows", "global", "sectors"], fold: ["income"], tab: "eq" },
} as const satisfies Record<string, { name: string; who: string; open: readonly FdId[]; fold: readonly FdId[]; tab: "all" | "eq" | "mf" }>;
export type FdPerson = keyof typeof FD_PEOPLE;
export const FD_PERSON_IDS = Object.keys(FD_PEOPLE) as FdPerson[];
export const FD_OWN_NAME = { name: "My own layout", who: "Your saved choices" } as const;
export const FD_TABS = ["all", "eq", "mf", "etf", "watch"] as const;
/** The layout version: 2 is this pack's (task #748). A layout saved before it is moved once (see normaliseFdLayout). */
export const FD_V = 2;

/** The member's layout. `hidden`: sections switched off in Customise; `collapsed`: sections folded (the preview's `collapsed2`), by the chevron, by
 *  "Fold all", by a preset or by "Starts folded" in Customise. `order` and `wide` are kept only so a layout saved before task #748 still reads; the
 *  order is fixed now (06: "Section order, numbers and titles exactly as 01 §2"). */
export type FdLayout = { v: number; person: FdPerson | "own"; order: FdId[]; hidden: FdId[]; collapsed: FdId[]; wide: FdId[]; density: "compact" | "detailed"; explain: boolean;
  tab: (typeof FD_TABS)[number]; tour: boolean; alertsOpen: boolean };

export const FD_DEFAULT: FdLayout = { v: FD_V, person: "own", order: [...FD_IDS], hidden: [], collapsed: [], wide: [], density: "detailed", explain: false, tab: "all", tour: false, alertsOpen: false };

/** A preset applied to a layout: its sections open, its others folded, everything else as it was (the preview's applyLayout). */
export function fdPreset(k: FdPerson, base: FdLayout = FD_DEFAULT): FdLayout {
  const p = FD_PEOPLE[k];
  const collapsed = [...new Set([...base.collapsed.filter((id) => !(p.open as readonly FdId[]).includes(id)), ...p.fold])];
  return { ...base, v: FD_V, person: k, collapsed: FD_IDS.filter((id) => collapsed.includes(id)), tab: p.tab };
}

/** A saved layout, cleaned: only known sections, each once. A layout from before task #748 (no `v`) is moved once: a persona that still exists
 *  gets its new preset; the other old personas ("Starting out", "Follows the market daily", "Researches stocks", "Invests for income") become
 *  "Active trader" for the daily one and "My own layout" for the rest, with nothing switched off (those old lists were the persona's, not the
 *  member's); a member's own layout keeps the sections they switched off. */
export function normaliseFdLayout(raw: unknown): FdLayout {
  if (!raw || typeof raw !== "object") return { ...FD_DEFAULT };
  const r = raw as Partial<Record<keyof FdLayout, unknown>>;
  const list = (v: unknown): FdId[] => FD_IDS.filter((id) => Array.isArray(v) && v.includes(id));
  const density = r.density === "compact" ? "compact" : "detailed";
  const tab = typeof r.tab === "string" && (FD_TABS as readonly string[]).includes(r.tab) ? (r.tab as FdLayout["tab"]) : "all";
  const base: FdLayout = { ...FD_DEFAULT, density, tab, tour: r.tour === true, alertsOpen: r.alertsOpen === true };
  if (r.v !== FD_V) {
    const old = typeof r.person === "string" ? r.person : "own";
    if (old === "long" || old === "funds") return fdPreset(old, base);
    if (old === "daily") return fdPreset("active", base);
    return { ...base, hidden: old === "own" ? list(r.hidden) : [] };
  }
  const person: FdLayout["person"] = typeof r.person === "string" && (FD_PERSON_IDS as string[]).includes(r.person) ? (r.person as FdPerson) : "own";
  return { ...base, person, hidden: list(r.hidden), collapsed: list(r.collapsed) };
}

/** The sections drawn, in the fixed order, each with its width and fixed number. 09 and 10 sit side by side when both are on; one alone takes the row. */
export function fdRows(l: FdLayout, has: (id: FdId) => boolean = () => true): { id: FdId; w: "full" | "half"; n: number }[] {
  const out = FD_IDS.map((id, i) => ({ id, n: i + 1, w: "full" as "full" | "half" })).filter((r) => !l.hidden.includes(r.id) && has(r.id));
  const fl = out.find((r) => r.id === "flows"), gl = out.find((r) => r.id === "global");
  if (fl && gl) { fl.w = "half"; gl.w = "half"; }
  return out;
}

/** Before the open: weekdays from 6:00 to 9:15 a.m. India time. */
export function fdPreOpen(now: Date = new Date()): boolean {
  const ist = new Date(now.getTime() + (330 + now.getTimezoneOffset()) * 60000);
  const wd = ist.getDay(), h = ist.getHours() + ist.getMinutes() / 60;
  return wd >= 1 && wd <= 5 && h >= 6 && h < 9.25;
}

/** The 30-second tour (the preview's TOUR): four steps, each naming the element it points at; a step whose element is not on the page is skipped. */
export const FD_TOUR = [
  { at: "#fd-five", title: "Today in five figures", text: "Your money, the Nifty, alerts, IPO and FII/DII flows at a glance. Tap any card to jump to its section." },
  { at: "#fd-money", title: "Your money", text: "Pick a portfolio at the top right. Tabs switch between all, equity, funds, ETFs and your watchlist; search and filter any holding." },
  { at: "#fd-brief", title: "Market brief", text: "Before the open, at the open and now, in plain words, with what it means for your money." },
  { at: "#fd-sbar", title: "Jump anywhere", text: "This bar stays at the top. Tap a section to go there; Customise picks what shows." },
] as const;

/** Where the older cards (lib/prefs WIDGETS ids) still sit inside a section while its own part of the pack is being rebuilt (task #748 phases). */
export const FD_SLOTS: Record<FdId, readonly string[]> = {
  money: ["mystocks", "say", "portfolio", "mfglance", "etfglance", "movers", "second", "buckets"], alerts: ["alerts"],
  news: ["resultstoday", "ipos", "filings", "results"], brief: ["worldbrief"], market: ["market", "marketread", "snapshot"], sectors: ["sectors"], flows: ["flows"],
  global: ["globalmarkets"], heat: ["heatmap"], week: [], income: [],
};
/** The older cards a section's own rebuilt part already draws (so they are not drawn twice). */
export const FD_OWN: Partial<Record<FdId, ReadonlySet<string>>> = { money: new Set(["mystocks", "portfolio", "mfglance", "etfglance", "say", "movers", "second", "buckets"]),   // task #748 P2: signals are chips and Watchlist is a tab in Your money
  week: new Set<string>(), alerts: new Set(["alerts"]),
  news: new Set(["resultstoday", "ipos", "filings", "results"]), income: new Set<string>(), market: new Set(["market", "snapshot", "marketread"]),   // task #748 P4: the six readings are the verdict bar and its panel
  sectors: new Set(["sectors"]),
  brief: new Set(["worldbrief"]),   // task #748 P4: the brief is built from FinLit's figures; the Global Desk's pre-open edition is linked from its menu
  flows: new Set(["flows"]), global: new Set(["globalmarkets"]), heat: new Set(["heatmap"]) };
/** Compact keeps each section's key card and leaves out the cards that add detail (01 §3: same data, explanatory notes hidden). */
export const COMPACT_DROP = new Set(["say", "marketread", "snapshot", "results", "second", "buckets"]);

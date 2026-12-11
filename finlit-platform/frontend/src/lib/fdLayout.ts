// Task #616 (dashboard packs of 8 Dec 2026, pack 00): the dashboard's 14 numbered sections, the six "Set up for" personas, and the member's layout
// (order, width, hidden sections, Compact / Detailed, "In plain words", the tour), saved with the account (prefs.dashLayout; the server checks the
// same values in auth/routes.py DashLayout). Words describe; nothing here advises. The pack's "IPOs" and plain "Funds" are written "IPO" and
// "Mutual funds", the site's rule since task #544.

export const FD_BLOCKS = [
  { id: "money", title: "Your money", short: "Your money", note: "Value, FinLit Prism, what moved it, and your watchlist", half: false },
  { id: "alerts", title: "Alerts", short: "Alerts", note: "Triggered alerts and changes in your industries", half: false },
  { id: "news", title: "News, results and IPO", short: "News & IPO", note: "Results, IPO and filings; your stocks or the whole market", half: false },
  { id: "market", title: "The market", short: "The market", note: "Nifty 50 or Sensex chart, indices, breadth and six readings", half: false },
  { id: "sectors", title: "Sectors and industries", short: "Sectors", note: "Today's sector moves and Sector Pulse states, with sub-industries", half: false },
  { id: "flows", title: "FII / DII flows", short: "FII / DII", note: "Latest day and the last 30 sessions", half: true },
  { id: "global", title: "Global markets", short: "Global", note: "US, Europe, Asia, commodities and currency", half: true },
  { id: "heat", title: "Index heatmap", short: "Heatmap", note: "14 indices, every stock coloured by today's move", half: false },
  { id: "week", title: "Your week ahead", short: "Week ahead", note: "Results, analyst meets and record dates for what you hold and follow", half: false },
  { id: "funds", title: "Your funds this week", short: "Mutual funds", note: "SIP debits, fund manager changes and category slips", half: true },
  { id: "income", title: "Dividends", short: "Dividends", note: "Received this financial year and coming up", half: true },
  { id: "screens", title: "Your screens and baskets", short: "Screens", note: "Joined and left in the lists you follow", half: false },
  { id: "learn", title: "Learn", short: "Learn", note: "Term of the day and the next thing to learn", half: true },
  { id: "tools", title: "Shortcuts", short: "Shortcuts", note: "Alerts, screener and calculators · off by default, all are in the top menu", half: false },
] as const;
export type FdId = (typeof FD_BLOCKS)[number]["id"];
export const FD_IDS = FD_BLOCKS.map((b) => b.id) as FdId[];
export const FD_BY = Object.fromEntries(FD_BLOCKS.map((b) => [b.id, b])) as Record<FdId, (typeof FD_BLOCKS)[number]>;
export const isFdId = (v: unknown): v is FdId => typeof v === "string" && (FD_IDS as string[]).includes(v);

export const FD_PEOPLE = {
  start: { name: "Starting out", who: "New to shares and funds", blurb: "Plain-language summaries, the next thing to learn, and help adding your first holding.",
    order: ["money", "week", "learn", "alerts", "funds", "income", "market", "news", "sectors", "heat", "screens", "tools", "flows", "global"], hide: ["flows", "global", "screens", "income"], density: "compact", explain: true, tab: "all" },
  long: { name: "Long-term investor", who: "Checks in weekly or monthly", blurb: "How your money is doing, what changed in your stocks and sectors, and results that matter to you.",
    order: ["money", "week", "alerts", "news", "income", "funds", "market", "sectors", "flows", "global", "heat", "screens", "tools", "learn"], hide: ["learn", "tools", "screens"], density: "detailed", explain: false, tab: "all" },
  daily: { name: "Follows the market daily", who: "Checks in every trading day", blurb: "Indices, breadth, flows, sectors and movers first; your holdings right under them.",
    order: ["market", "sectors", "flows", "global", "heat", "alerts", "money", "week", "news", "screens", "income", "funds", "tools", "learn"], hide: ["learn", "tools", "funds", "income", "screens"], density: "detailed", explain: false, tab: "eq" },
  funds: { name: "Mostly mutual funds", who: "Funds and SIPs, few shares", blurb: "Fund values and NAVs, and fund scores ahead of single stocks.",
    order: ["money", "funds", "week", "news", "market", "alerts", "income", "flows", "global", "tools", "sectors", "heat", "screens", "learn"], hide: ["sectors", "heat", "learn", "tools", "screens"], density: "compact", explain: false, tab: "mf" },
  research: { name: "Researches stocks", who: "Screens and baskets", blurb: "What changed in your screens and baskets, then the market, sectors and your holdings.",
    order: ["screens", "market", "sectors", "money", "alerts", "news", "week", "heat", "flows", "global", "income", "funds", "learn", "tools"], hide: ["funds", "learn", "tools"], density: "detailed", explain: false, tab: "all" },
  income: { name: "Invests for income", who: "Retired or living on dividends", blurb: "Dividends received and coming up, your week ahead, and how your money is doing.",
    order: ["money", "income", "week", "alerts", "news", "funds", "market", "global", "flows", "sectors", "heat", "screens", "learn", "tools"], hide: ["heat", "screens", "learn", "tools", "flows"], density: "compact", explain: true, tab: "all" },
} as const satisfies Record<string, { name: string; who: string; blurb: string; order: readonly FdId[]; hide: readonly FdId[]; density: "compact" | "detailed"; explain: boolean; tab: "all" | "eq" | "mf" }>;
export type FdPerson = keyof typeof FD_PEOPLE;
export const FD_PERSON_IDS = Object.keys(FD_PEOPLE) as FdPerson[];
export const FD_TABS = ["all", "eq", "mf", "etf", "watch"] as const;

/** The member's layout. `person` "own" once anything is changed by hand; `wide` lists the half sections made full width. */
export type FdLayout = { person: FdPerson | "own"; order: FdId[]; hidden: FdId[]; wide: FdId[]; density: "compact" | "detailed"; explain: boolean; tab: (typeof FD_TABS)[number]; tour: boolean; alertsOpen: boolean };

export function fdPreset(k: FdPerson, tour = false): FdLayout {
  const p = FD_PEOPLE[k];
  return { person: k, order: [...p.order], hidden: [...p.hide], wide: [], density: p.density, explain: p.explain, tab: p.tab, tour, alertsOpen: false };
}
export const FD_DEFAULT: FdLayout = fdPreset("long");

/** A saved layout, cleaned: only known sections, each once, every section present (a section added later joins at the end, hidden). */
export function normaliseFdLayout(raw: unknown): FdLayout {
  if (!raw || typeof raw !== "object") return fdPreset("long");
  const r = raw as Partial<Record<keyof FdLayout, unknown>>;
  const person: FdLayout["person"] = r.person === "own" || (typeof r.person === "string" && (FD_PERSON_IDS as string[]).includes(r.person)) ? (r.person as FdLayout["person"]) : "long";
  const base = fdPreset(person === "own" ? "long" : person);
  const list = (v: unknown): FdId[] => [...new Set((Array.isArray(v) ? v : []).filter(isFdId))];
  const order = list(r.order);
  const missing = FD_IDS.filter((id) => !order.includes(id));
  const hidden = Array.isArray(r.hidden) ? list(r.hidden) : base.hidden;
  return {
    person, order: order.length ? [...order, ...missing] : base.order,
    hidden: order.length ? [...new Set([...hidden, ...missing])] : hidden,
    wide: list(r.wide).filter((id) => FD_BY[id].half),
    density: r.density === "compact" || r.density === "detailed" ? r.density : base.density,
    explain: typeof r.explain === "boolean" ? r.explain : base.explain,
    tab: typeof r.tab === "string" && (FD_TABS as readonly string[]).includes(r.tab) ? (r.tab as FdLayout["tab"]) : base.tab,
    tour: r.tour === true,
    alertsOpen: r.alertsOpen === true,   // task #616 (pack 03): Alerts left open
  };
}

/** Full or half width of a section in this layout. */
export const fdWidth = (l: FdLayout, id: FdId): "full" | "half" => (FD_BY[id].half && !l.wide.includes(id) ? "half" : "full");

/** The sections drawn, in order, each with its width: a half section without a half partner next to it takes the full row. */
export function fdRows(l: FdLayout, has: (id: FdId) => boolean): { id: FdId; w: "full" | "half"; n: number }[] {
  const list = l.order.filter((id) => !l.hidden.includes(id) && has(id));
  const out: { id: FdId; w: "full" | "half"; n: number }[] = [];
  let pending: number | null = null;
  list.forEach((id, i) => {
    const w = fdWidth(l, id);
    out.push({ id, w, n: i + 1 });
    if (w === "full") { if (pending != null) out[pending].w = "full"; pending = null; }
    else if (pending != null) pending = null;
    else pending = out.length - 1;
  });
  if (pending != null) out[pending].w = "full";
  return out;
}

/** Move a section up (-1) or down (+1) among the shown sections; the layout becomes "My own layout". */
export function fdMove(l: FdLayout, id: FdId, dir: -1 | 1): FdLayout {
  const vis = l.order.filter((x) => !l.hidden.includes(x)), i = vis.indexOf(id), tgt = vis[i + dir];
  if (i < 0 || !tgt) return l;
  const order = [...l.order], a = order.indexOf(id), b = order.indexOf(tgt);
  [order[a], order[b]] = [order[b], order[a]];
  return { ...l, order, person: "own" };
}

/** Before the open: weekdays from 6:00 to 9:15 a.m. India time. */
export function fdPreOpen(now: Date = new Date()): boolean {
  const ist = new Date(now.getTime() + (330 + now.getTimezoneOffset()) * 60000);
  const wd = ist.getDay(), h = ist.getHours() + ist.getMinutes() / 60;
  return wd >= 1 && wd <= 5 && h >= 6 && h < 9.25;
}

/** "In plain words": one line per section (pack 00, EXPLAIN), shown when the member switches it on. */
export const FD_EXPLAIN: Record<FdId, string> = {
  week: "Dates that matter for the companies you hold and follow: results, analyst meets and record dates. Nothing here tells you what to do.",
  funds: "What happens to your funds this week: SIP debits, fund manager changes, and funds whose return slipped against similar funds.",
  income: "Dividends your shares paid since 1 April, and record dates coming up.",
  screens: "Companies that joined or left the screens and baskets you follow after the last close.",
  money: "Your total across shares, funds and ETFs, and how much it moved today. FinLit Prism scores your shares' health out of 100; S and L are the short and long term price trends.",
  alerts: "Alerts are short notes about your stocks. FinLit sends the automatic ones; you can add your own for a price, score or filing.",
  news: "Results are a company's quarterly numbers. Filings are official notices to the exchange. An IPO is a company selling shares to the public for the first time.",
  market: "The Nifty 50 tracks India's 50 biggest companies and the Sensex 30 of them. Breadth asks whether most stocks rose or only a few big ones.",
  sectors: "Companies grouped by business. A sector holds several industries. Below trend means prices sit under their usual path.",
  flows: "Foreign investors (FII) and Indian institutions like mutual funds (DII) putting money into shares or taking it out.",
  global: "How share markets abroad moved. They can set the mood for India the next morning.",
  heat: "Each box is a company in the index you pick. Green rose, red fell; darker means a bigger move.",
  learn: "One new word a day, in plain words.",
  tools: "Calculators and screens to try your own numbers.",
};

/** The first-visit tour: five steps (pack 00). Each names the element it points at. */
export const FD_TOUR = [
  { at: "#fd-brief", title: "Today in five figures", text: "The day in one glance. Tap a figure to jump to its section." },
  { at: "#fd-sbar", title: "Sections", text: "See everything in one flow, or tap a section to see it on its own. All sections brings the rest back." },
  { at: "#fd-money", title: "Your money", text: "What you hold and how it did. Open a card for its detail; the full pages are one tap away." },
  { at: "#fd-density", title: "Compact or Detailed", text: "Compact keeps every card short. Detailed shows more rows and bigger charts." },
  { at: "#fd-customise", title: "Make it yours", text: "Choose sections, their order and width. Switch on “In plain words” for a one-line explanation on every section." },
] as const;

/** Task #616: where today's cards sit until each section's own part is built (lib/prefs WIDGETS ids). Week ahead, Funds, Dividends and Screens have none yet. */
export const FD_SLOTS: Record<FdId, readonly string[]> = {
  money: ["mystocks", "say", "portfolio", "mfglance", "etfglance", "movers", "second", "buckets"], alerts: ["alerts"],
  news: ["resultstoday", "ipos", "filings", "results"], market: ["worldbrief", "market", "marketread", "snapshot"], sectors: ["sectors"], flows: ["flows"],
  global: ["globalmarkets"], heat: ["heatmap"], week: [], funds: [], income: [], screens: [], learn: ["learn"], tools: ["stress", "dcf", "commodities"],
};
/** Compact keeps each section's key card and leaves out the cards that add detail (Detailed shows them). */
/** Task #616 (pack 01): the cards a section's own rebuilt card now draws. Your money's tabs (All, Equity, Mutual funds, ETFs, Watchlist) replace
 *  "Your investments today" and the three glance cards; the section always shows (its tabs say when nothing is added yet). */
export const FD_OWN: Partial<Record<FdId, ReadonlySet<string>>> = { money: new Set(["mystocks", "portfolio", "mfglance", "etfglance"]), week: new Set<string>(), alerts: new Set(["alerts"]),
  /** pack 04: the three panels replace "Results today", "IPO open now", "Filings and news" and the old Results card */ news: new Set(["resultstoday", "ipos", "filings", "results"]),
  /** pack 05: Dividends, a half card of its own (no older card sat here) */ income: new Set<string>(),
  /** pack 06: Your funds this week, a half card of its own, beside Dividends */ funds: new Set<string>(),
  /** pack 07: the chart, indices table and breadth replace "Markets today" (index tiles and chart) and the Breadth snapshot; the six readings and the
   *  world brief stay under it */ market: new Set(["market", "snapshot"]),
  /** pack 08: today's move by sector and Sector Pulse for the member's sectors replace the old Sectors card */ sectors: new Set(["sectors"]),
  /** pack 09: the two nets, the 30-session bars with a readout and the totals replace the old FII / DII card */ flows: new Set(["flows"]),
  /** pack 10: region tiles, the region's table and the two boxes replace the old Global markets card (its globe stays on /world/markets) */ global: new Set(["globalmarkets"]),
  /** pack 11: the Grid · List heatmap with its pickers, fold and footer replaces the old Index heatmap card */ heat: new Set(["heatmap"]),
  /** pack 12: Your screens and baskets, a card of its own (no older card sat here); off by default except for "Researches stocks" */ screens: new Set<string>(),
  /** pack 13: Learn (term of the day, formula, where to find it, next to learn, the bookmarks) replaces the old Learn card; Shortcuts' six tiles replace the
   *  Stress Lab, DCF and commodities cards (commodities are in Global markets' boxes) */ learn: new Set(["learn"]), tools: new Set(["stress", "dcf", "commodities"]) };
export const COMPACT_DROP = new Set(["say", "marketread", "snapshot", "results", "second", "buckets"]);

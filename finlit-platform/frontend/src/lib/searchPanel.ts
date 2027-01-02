// Task #750 (Global search panel rework, the team's developer pack of 16 Dec 2026, 04_search_ranking_and_data_rules.md): the search panel's
// ranking, grouping and wording, with no React, so every rule is tested without the page. The panel (components/search/SearchOverlay.tsx)
// gathers the live data into the shapes below and draws what runSearch and the helpers here return.
//
// The rules, word for word from the pack's reference (reference/source/app.js), on FinLit's live lists:
//  · normalise: lower case, "&" -> " and ", punctuation dropped, single spaces; the query's words are its tokens.
//  · a company: exact NSE symbol or BSE code 1000, exact name 950, initials ("sbi", "lic", "m and m") 900, symbol or name start 640, initials start 560,
//    every word starts a word of the name 520 (the first word) or 420, the letters inside the name 260 (4 letters or more); then
//    + 10 × log10(market value + 1), + 5 when the visitor holds it.
//  · funds, ETFs, indices, pages, guides and news: every word starts a word of the text, + 120 when the text starts with the phrase, + 80 when it holds it.
//  · "etf" / "bees" puts ETFs first (ETFs 680, companies − 400); "fund", "mf", "mutual", "sip", "scheme" puts funds first (funds 600, companies − 300,
//    ETFs − 100). Those words, and "share", "stock", "price", "ltd", "india", are not matched against names.
//  · a query that names an industry or a sector ("bank", "cement") offers a Browse chip, industry first, unless a company is an exact hit.
//  · groups in the All tab follow their best score (the asked-for kind + 5000, news − 50); the first group shows 6 companies (4 of anything else),
//    then companies 5, indices 3, funds 3, ETFs 3, pages and guides 3, news 2.
// Information only: no word here advises.
import { withoutLtd } from "./companyNames";
import { trendAlignment, type TrendAlignment } from "./prismTechnical";

export type Kind = "stock" | "fund" | "etf" | "index" | "news" | "page" | "doc";
export type TabKey = "all" | "stock" | "fund" | "etf" | "index" | "news" | "learn";
export const TABS: [TabKey, string][] = [["all", "All"], ["stock", "Stocks"], ["fund", "Mutual funds"], ["etf", "ETFs"], ["index", "Indices"], ["news", "News"], ["learn", "Learn & pages"]];
export const GROUP_NAME: Record<Exclude<TabKey, "all">, string> = { stock: "Companies", index: "Indices", fund: "Mutual funds", etf: "ETFs", learn: "Learn & pages", news: "News" };
export const LIMITS: Record<Exclude<TabKey, "all">, number> = { stock: 5, index: 3, fund: 3, etf: 3, learn: 3, news: 2 };

/* ---------------------------------------------------------------- text */

export const norm = (s: string | null | undefined) => (s || "").toLowerCase().replace(/&/g, " and ").replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim();
export const STOP = new Set(["ltd", "limited", "the", "of", "india", "share", "shares", "stock", "stocks", "price"]);
export const ACR_STOP = new Set(["of", "and", "the", "ltd", "limited", "co"]);
export const ETF_WORDS = new Set(["etf", "etfs", "bees"]);
export const FUND_WORDS = new Set(["fund", "funds", "mf", "mutual", "sip", "scheme"]);

/** Every word of the query starts a word of the (normalised) text. */
export function wordsMatch(toks: readonly string[], text: string): boolean {
  const w = text.split(" ");
  return toks.every((t) => w.some((x) => x.startsWith(t)));
}

/** The words around a question: "what is pe ratio", "meaning of roe", "how to calculate xirr?" ask for "pe ratio", "roe", "xirr" (task #660, 27 Dec 2026, M).
 *  Only a whole question phrase at the start, or "meaning" at the end, is left out: a company whose name starts with one of these words is still found. */
const ASKS = /^(?:(?:what|whats|how|why|explain|define)(?: (?:is|are|does|do|to|s))?(?: (?:calculate|find|work out))?(?: (?:a|an|the))?|(?:meaning|definition) of(?: (?:a|an|the))?) (?=\S)/, MEANS = / (?:mean|means|meaning|definition)$/;
export const asked = (q: string): string | null => { const t = q.replace(ASKS, "").replace(MEANS, ""); return t !== q && t ? t : null; };

export type Query = { raw: string; q: string; toks: string[]; core: string[]; intent: { etf: boolean; fund: boolean }; fundWord: string | null; /** what a question asks about ("what is pe ratio": "pe ratio") */ term?: string | null };
export function parseQuery(raw: string): Query {
  const typed = norm(withoutLtd(raw)), term = asked(typed), q = term ?? typed;   // task #660 (M14): the names have no Ltd, so one typed is left out ("reliance industries ltd")
  const toks = q.split(" ").filter(Boolean);
  const core = toks.filter((t) => !ETF_WORDS.has(t) && !FUND_WORDS.has(t) && !STOP.has(t));
  return { raw, q, toks, core, intent: { etf: toks.some((t) => ETF_WORDS.has(t)), fund: toks.some((t) => FUND_WORDS.has(t)) }, fundWord: toks.find((t) => FUND_WORDS.has(t)) ?? null, term };
}

/* ---------------------------------------------------------------- the entries */

/** A company: one row of the search list (NSE and BSE), joined to its price and figures. */
export type StockE = {
  k: "stock"; id: string; sym: string; name: string;
  /** listed on BSE only: the "symbol" is BSE's numeric code */ bse: boolean; bseCode: string | null;
  sector: string; industry: string; mc: number; rank: number;
  price: number | null; chg: number | null; date: string | null; held: boolean; ready: boolean; logo: string | null;
  /** Prism (Gold): the fundamental score 0-100 and its word, its four parts, the two technical scores (-100..+100) */
  prism: number | null; label: string | null; parts: (number | null)[] | null; st: number | null; lt: number | null; score: ScoreState;
  /** task #932: its old symbols and BSE code, so a search for one finds the company */ olds?: string[];
  _n: string; _w: string[]; _sym: string; _acr: string; _acr2: string;
};
export type FundE = {
  k: "fund"; id: string; code: number; name: string; amc: string; cat: string; plan: string; nav: number | null; chg: number | null; date: string | null;
  r1y: number | null; r3y: number | null; r5y: number | null; aum: number | null; ter: number | null; logo: string | null;
  /** a Regular plan of the same fund exists ("(regular also)") */ alt: boolean; _n: string;
};
export type EtfE = {
  k: "etf"; id: string; sym: string; name: string; house: string; cat: string; catKey: string; price: number | null; chg: number | null; date: string | null;
  r1y: number | null; c3y: number | null; lo: number | null; hi: number | null; turn: number | null; rank: number; logo: string | null; _n: string;
};
export type IndexE = { k: "index"; id: string; code: string; name: string; val: number | null; chg: number | null; desc: string; date: string | null; main: boolean; _n: string };
export type NewsTone = "positive" | "negative" | "neutral" | "routine";
export type NewsE = { k: "news"; id: string; sym: string | null; company: string; name: string; date: string; cat: string; tone: NewsTone | null; href: string; external: boolean; _n: string };
export type PageE = { k: "page"; id: string; name: string; area: string; path: string; desc: string; gold: boolean; _n: string };
export type DocE = { k: "doc"; id: string; name: string; sub: string; path: string; _n: string };
export type Ent = StockE | FundE | EtfE | IndexE | NewsE | PageE | DocE;
export type LearnE = PageE | DocE;

/** The initials of a name, without "of", "and", "the", "ltd", "limited", "co": "State Bank of India" -> "sbi", "Mahindra & Mahindra" -> "mm". */
export const acronym = (n: string) => n.split(" ").filter((w) => w && !ACR_STOP.has(w)).map((w) => w[0]).join("");
/** The same without a closing "India" (the pack's "nse" and "lic": National Stock Exchange of India, Life Insurance Corporation of India). */
const acronymShort = (n: string) => acronym(n.replace(/ india( ltd| limited)?$/, ""));
/** The matching fields of a company. A BSE-only company has no NSE symbol to match (its code matches whole, as a code). */
export function prepStock(name: string, sym: string, bse: boolean): Pick<StockE, "_n" | "_w" | "_sym" | "_acr" | "_acr2"> {
  const n = norm(name);
  return { _n: n, _w: n.split(" "), _sym: bse ? "" : norm(sym).replace(/ /g, ""), _acr: acronym(n), _acr2: acronymShort(n) };
}

/** What the panel knows of a company besides the search list: its price (one source for the row and the preview) and its Prism figures. */
/** Task #879: why a company's score is there or not. "wait": the screener's list, where the stored scores come from, is still loading; "error": it or
 *  its scores could not be read; "none": no stored rating; "declined": Prism looked, and the filed data was not enough. Only the last two say anything
 *  about the company. */
export type ScoreState = "rated" | "wait" | "error" | "none" | "declined";
type ScoreRow = { prism_final?: number | null; prism_state?: string | null };
export function scoreState(list: { data?: unknown; isError?: boolean }, row: ScoreRow | undefined): ScoreState {
  if (row?.prism_final != null) return "rated";
  if (!list.data) return list.isError ? "error" : "wait";
  if (row?.prism_state === "stored") return "declined";
  // null: the list was made for a plan without Prism (the server sends its fields empty), so it says nothing about a rating
  return row && (row.prism_state === null || row.prism_state === "error") ? "error" : "none";
}
/** The row's words and the details' sentence for a score that is not there. */
export const NO_SCORE: Record<Exclude<ScoreState, "rated">, { cell: string; note: string }> = {
  wait: { cell: "…", note: "Reading the score…" },
  error: { cell: "Could not load", note: "The Prism Fundamental scores could not be loaded just now. The company’s full report says whether it has one." },
  none: { cell: "Not rated yet", note: "Not rated yet. Ratings are added every night, largest companies first." },
  declined: { cell: "Not rated", note: "Prism could not rate this company: its filed history or data is not enough for a rating." },
};
export type StockExtra = {
  score?: ScoreState;
  price?: number | null; chg?: number | null; date?: string | null; logo?: string | null; mc?: number | null;
  prism?: number | null; label?: string | null; parts?: (number | null)[] | null; st?: number | null; lt?: number | null;
};
type IndexLike = { rows: readonly (readonly [string, string, string | null, number, string?, string?])[]; sectors?: string[]; sec?: number[]; mc?: number[]; industries?: string[]; ind?: number[]; was?: Record<string, string> };
/**
 * Every listed company from the search list (/api/stocks/search-index), largest first, ranked by market value, joined to `extra` by symbol.
 * A row whose symbol is all digits is listed on BSE only (its BSE code). Index rows ("^NSEI") are not companies.
 */
export function stocksFromIndex(idx: IndexLike | undefined, extra: (sym: string) => StockExtra | undefined, held: ReadonlySet<string>): StockE[] {
  if (!idx?.rows?.length) return [];
  const out: StockE[] = [];
  const olds = new Map<string, string[]>();
  for (const [old, now] of Object.entries(idx.was ?? {})) olds.set(now, [...(olds.get(now) ?? []), old]);
  idx.rows.forEach((r, i) => {
    const sym = r[0];
    if (!sym || sym.startsWith("^") || idx.was?.[sym]) return;   // task #932: an old symbol's row is the same company once more
    const mine = olds.get(sym);
    const x = extra(sym) || {};
    const bse = /^\d+$/.test(sym);
    const sector = idx.sectors && idx.sec && idx.sec[i] >= 0 ? idx.sectors[idx.sec[i]] ?? "" : "";
    const industry = idx.industries && idx.ind && idx.ind[i] >= 0 ? idx.industries[idx.ind[i]] ?? "" : "";
    const mc = idx.mc?.[i] || x.mc || 0;
    out.push({
      k: "stock", id: "s:" + sym, sym, name: r[1] || sym, bse, bseCode: r[2] || null, sector, industry, mc, rank: 0,
      price: x.price ?? null, chg: x.chg ?? null, date: x.date ?? null, held: held.has(sym) || !!mine?.some((o) => held.has(o)), ready: !!r[3], logo: x.logo ?? null,
      prism: x.prism ?? null, label: x.label ?? null, parts: x.parts ?? null, st: x.st ?? null, lt: x.lt ?? null, score: x.score ?? "wait",
      ...prepStock(r[1] || sym, sym, bse), ...(mine ? { olds: mine } : {}),
    });
  });
  out.sort((a, b) => b.mc - a.mc);
  out.forEach((s, i) => { s.rank = i + 1; });
  return out;
}
/** Companies per sector and per industry, for the Browse chip and the filters' counts. */
export function countBy(stocks: readonly StockE[], key: "sector" | "industry"): Record<string, number> {
  const c: Record<string, number> = {};
  for (const s of stocks) if (s[key]) c[s[key]] = (c[s[key]] || 0) + 1;
  return c;
}

/* ---------------------------------------------------------------- scores */

export function scoreStock(s: Pick<StockE, "_n" | "_w" | "_sym" | "_acr" | "_acr2" | "bse" | "sym" | "bseCode" | "mc" | "held" | "olds">, q: string, toks: readonly string[]): number {
  if (!toks.length) return 0;
  let sc = 0;
  const qc = q.replace(/ /g, "");
  // initials typed with "&" ("l&t" -> "l and t"): the letters, without the "and", are the short form of a name that has an "&" ("lt": Larsen & Toubro)
  const amp = toks.length >= 3 && toks.every((t) => t.length === 1 || t === "and") ? toks.filter((t) => t !== "and").join("") : "";
  if ((s._sym && s._sym === qc) || (s.bse && s.sym === qc) || (!!s.bseCode && s.bseCode === qc)) sc = 1000;
  else if (s.olds?.some((o) => norm(o).replace(/ /g, "") === qc)) sc = 990;
  else if (s._n === q) sc = 950;
  else if ((qc.length >= 3 && (s._acr === qc || s._acr2 === qc)) || (amp.length >= 2 && s._n.includes(" and ") && (s._acr === amp || s._acr2 === amp))) sc = 900;
  else if (s._sym && qc.length >= 2 && s._sym.startsWith(qc)) sc = 640;
  else if (s._n.startsWith(q)) sc = 640;
  else if (qc.length >= 3 && toks.length === 1 && s._acr.length > qc.length && s._acr.startsWith(qc)) sc = 560;
  else if (wordsMatch(toks, s._n)) sc = s._w[0].startsWith(toks[0]) ? 520 : 420;
  else if (qc.length >= 4 && s._n.replace(/ /g, "").includes(qc)) sc = 260;
  else return 0;
  return sc + Math.log10((s.mc || 0) + 1) * 10 + (s.held ? 5 : 0);
}
export function scoreText(text: string, toks: readonly string[], base = 400): number {
  if (!toks.length || !wordsMatch(toks, text)) return 0;
  const ph = toks.join(" ");
  return base + (text.startsWith(ph) ? 120 : (" " + text + " ").includes(" " + ph + " ") ? 80 : 0);
}

/* ---------------------------------------------------------------- the search */

/** A question ("what is pe ratio") is answered by the Glossary: one row that opens it on those words (task #660, 27 Dec 2026, M). */
export const glossaryRow = (term: string): PageE => ({
  k: "page", id: "p:/glossary?q=" + term, name: `“${term}” in the Glossary`, area: "Learn", path: `/glossary?q=${encodeURIComponent(term)}`, desc: "What it means, why it matters and its formula", gold: false, _n: norm(term),
});
export type Scored<T> = { o: T; s: number };
export type Browse = { type: "industry" | "sector"; name: string; n: number };
export type Result = {
  query: Query;
  stock: Scored<StockE>[]; fund: Scored<FundE>[]; etf: Scored<EtfE>[]; index: Scored<IndexE>[]; learn: Scored<LearnE>[]; news: Scored<NewsE>[];
  browse: Browse | null;
};
export type Lists = {
  stocks: readonly StockE[]; funds: readonly FundE[]; etfs: readonly EtfE[]; indices: readonly IndexE[]; news: readonly NewsE[];
  pages: readonly PageE[]; docs: readonly DocE[];
  /** industry -> companies, sector -> companies (the Browse chip and the filters) */ industries: Record<string, number>; sectors: Record<string, number>;
};

const byScore = <T,>(a: Scored<T>, b: Scored<T>) => b.s - a.s;

/**
 * The search over the lists as the panel holds them. Funds, ETFs and news arrive from the server's own search for the same words; anything the server
 * found that the words do not start (an ISIN, a word inside another) stays, under the matched ones, so nothing found disappears.
 */
export function runSearch(L: Lists, raw: string): Result {
  const query = parseQuery(raw);
  const { toks, core, intent } = query;
  const R: Result = { query, stock: [], fund: [], etf: [], index: [], learn: [], news: [], browse: null };
  if (!toks.length) return R;
  const qq = core.join(" ");
  if (core.length) {
    R.stock = L.stocks.map((o) => ({ o, s: scoreStock(o, qq, core) })).filter((x) => x.s > 0).sort(byScore);
    R.index = L.indices.map((o) => ({ o, s: scoreText(o._n, core, 560) })).filter((x) => x.s > 0).sort(byScore);
  }
  const fT = core.length ? core : toks.filter((t) => !FUND_WORDS.has(t));
  R.fund = fT.length || intent.fund
    ? L.funds.map((o) => { const b = fT.length ? scoreText(o._n, fT, intent.fund ? 600 : 380) || 200 : 300; return { o, s: b + Math.log10((o.aum || 0) + 1) }; }).sort(byScore)
    : [];
  R.etf = L.etfs.map((o) => {
    const b = core.length ? scoreText(o._n, core, intent.etf ? 680 : 360) || 200 : intent.etf ? 500 - o.rank : 0;
    return { o, s: b ? b + (o.turn || 0) / 100 : 0 };
  }).filter((x) => x.s > 0).sort(byScore);
  const lT = core.length ? core : toks;
  // the page that holds every word typed comes before one that holds only the words left after "sip", "fund", "price"...: "sip calculator" opens the
  // SIP calculator, not another calculator (task #660, 27 Dec 2026, M)
  const whole = (n: string, name: string) => (toks.length > lT.length && wordsMatch(toks, n) ? (wordsMatch(toks, norm(name)) ? 200 : 100) : 0);
  R.learn = [...L.pages.map((o) => ({ o: o as LearnE, s: scoreText(o._n, lT, 430) && scoreText(o._n, lT, 430) + whole(o._n, o.name) })),
    ...L.docs.map((o) => ({ o: o as LearnE, s: (scoreText(o._n, lT, 380) || 200) + whole(o._n, o.name) })),
    ...(query.term ? [{ o: glossaryRow(query.term) as LearnE, s: 1200 }] : [])].filter((x) => x.s > 0).sort(byScore);
  R.news = L.news.map((o) => ({ o, s: scoreText(o._n, lT, 300) || 150 })).sort(byScore);
  // an ETF or fund query does not put unrelated companies first
  if (intent.etf) R.stock.forEach((x) => { x.s -= 400; });
  if (intent.fund) { R.stock.forEach((x) => { x.s -= 300; }); R.etf.forEach((x) => { x.s -= 100; }); }
  // a matching industry or sector: the Browse chip
  if (core.length && !intent.etf && !intent.fund && core.every((t) => t.length >= 3) && !(R.stock[0] && R.stock[0].s >= 900)) {
    const ind = Object.keys(L.industries).filter((n) => L.industries[n] > 0 && wordsMatch(core, norm(n))).sort((a, b) => L.industries[b] - L.industries[a]);
    if (ind.length) R.browse = { type: "industry", name: ind[0], n: L.industries[ind[0]] };
    else {
      const sec = Object.keys(L.sectors).find((n) => L.sectors[n] > 0 && wordsMatch(core, norm(n)));
      if (sec) R.browse = { type: "sector", name: sec, n: L.sectors[sec] };
    }
  }
  if (R.browse?.type === "industry") {
    const name = R.browse.name;
    R.stock.forEach((x) => { x.s = (x.s >= 900 ? 3000 : 0) + (x.o.industry === name ? 2000 : 1000) + Math.log10((x.o.mc || 0) + 1) * 30; });
    R.stock.sort(byScore);
  }
  // a guide with the same name as an index or a page is reached from that row
  const same = new Set([...R.index.map((x) => x.o.name.toLowerCase()), ...L.pages.map((p) => p.name.toLowerCase())]);
  R.learn = R.learn.filter((x) => !(x.o.k === "doc" && same.has(x.o.name.toLowerCase())));
  return R;
}

/** The All tab's groups, best first: each group's best score (the asked-for kind + 5000, news − 50), and how many rows each shows. */
export function groupsOf(R: Result, stocks: readonly StockE[]): { key: Exclude<TabKey, "all">; items: Ent[]; limit: number }[] {
  const g: [Exclude<TabKey, "all">, number, Ent[]][] = [
    ["stock", R.stock[0]?.s ?? 0, stocks as Ent[]],
    ["index", R.index[0]?.s ?? 0, R.index.map((x) => x.o)],
    ["fund", R.fund[0]?.s ?? 0, R.fund.map((x) => x.o)],
    ["etf", R.etf[0]?.s ?? 0, R.etf.map((x) => x.o)],
    ["learn", R.learn[0]?.s ?? 0, R.learn.map((x) => x.o)],
    ["news", (R.news[0]?.s ?? 0) - 50, R.news.map((x) => x.o)],
  ];
  return g.filter((x) => x[2].length)
    .map(([k, s, items]) => [k, s + ((R.query.intent.etf && k === "etf") || (R.query.intent.fund && k === "fund") ? 5000 : 0), items] as [Exclude<TabKey, "all">, number, Ent[]])
    .sort((a, b) => b[1] - a[1])
    .map(([key, , items], i) => ({ key, items, limit: i === 0 ? Math.max(LIMITS[key], key === "stock" ? 6 : 4) : LIMITS[key] }));
}

/* ---------------------------------------------------------------- filters */

export type CapBand = "Large" | "Mid" | "Small";
/** Size by rank of market value: the 100 largest are large, 101-250 mid, the rest small. */
export const capBand = (rank: number): CapBand => (rank <= 100 ? "Large" : rank <= 250 ? "Mid" : "Small");
export const CAP_OPTIONS: [CapBand, string][] = [["Large", "Large (top 100)"], ["Mid", "Mid (101–250)"], ["Small", "Small (251+)"]];
export type RatingKey = "S" | "H" | "A" | "W" | "P";
export const RATING_WORD: Record<RatingKey, string> = { S: "Strong", H: "Healthy", A: "Average", W: "Weak", P: "Poor" };
/** The Prism word of a score ("STRONG", "Healthy", ...) as its key; by the number when the word is missing (80 / 65 / 50 / 35, the pack's scoreVar). */
export function ratingKey(score: number | null | undefined, label?: string | null): RatingKey | null {
  const w = (label || "").trim().toLowerCase();
  const by: Record<string, RatingKey> = { strong: "S", healthy: "H", average: "A", weak: "W", poor: "P" };
  if (by[w]) return by[w];
  if (score == null || !Number.isFinite(score)) return null;
  return score >= 80 ? "S" : score >= 65 ? "H" : score >= 50 ? "A" : score >= 35 ? "W" : "P";
}
/** The trend alignment of a company (the Prism report's nine cells: rising on both, dip in an uptrend, ...), or null without both scores. */
export const alignOf = (s: Pick<StockE, "st" | "lt">): TrendAlignment | null => (s.st == null || s.lt == null ? null : trendAlignment(s.st, s.lt));
export type StockFilter = { sector: string; industry: string; cap: "" | CapBand; band: "" | RatingKey; trend: string; mine: boolean };
export const NO_STOCK_FILTER: StockFilter = { sector: "", industry: "", cap: "", band: "", trend: "", mine: false };
export const stockFilterCount = (f: StockFilter) => [f.sector, f.industry, f.cap, f.band, f.trend, f.mine].filter(Boolean).length;
export function passesStock(s: StockE, f: StockFilter): boolean {
  return (!f.sector || s.sector === f.sector) && (!f.industry || s.industry === f.industry) && (!f.cap || capBand(s.rank) === f.cap)
    && (!f.band || ratingKey(s.prism, s.label) === f.band) && (!f.trend || alignOf(s)?.code === f.trend) && (!f.mine || s.held);
}
export type StockSort = "mc" | "prism" | "chg" | "az";
export const SORTS: [StockSort, string][] = [["mc", "Size"], ["prism", "Fundamental"], ["chg", "Today"], ["az", "A–Z"]];
export function sortStocks(arr: StockE[], by: StockSort): StockE[] {
  const out = arr.slice();
  if (by === "prism") out.sort((a, b) => (b.prism ?? -1) - (a.prism ?? -1) || b.mc - a.mc);
  else if (by === "chg") out.sort((a, b) => (b.chg ?? -1e9) - (a.chg ?? -1e9));
  else if (by === "az") out.sort((a, b) => a.name.localeCompare(b.name));
  else out.sort((a, b) => b.mc - a.mc);
  return out;
}

/* ---------------------------------------------------------------- empty search, no results */

export const TRY = ["gold etf", "nifty 50", "hdfc", "bank", "flexi cap fund", "sector pulse"];
/** The Try chips: the pack's six less the ones already in recent searches; three beside recent searches, six alone. */
export const tries = (recent: readonly string[]) => {
  const rl = recent.slice(0, 5).map((r) => r.toLowerCase());
  return TRY.filter((t) => !rl.includes(t)).slice(0, recent.length ? 3 : 6);
};
/** Recent searches: newest first, no repeats (any case), at most 6. */
export const remember = (list: readonly string[], text: string): string[] =>
  !text.trim() ? list.slice() : [text.trim(), ...list.filter((r) => r.toLowerCase() !== text.trim().toLowerCase())].slice(0, 6);
/** The companies the visitor holds that moved most today (either way), and the largest 200 likewise. */
export const movingMost = (arr: readonly StockE[], n = 5) => arr.filter((s) => s.chg != null).slice().sort((a, b) => Math.abs(b.chg!) - Math.abs(a.chg!)).slice(0, n);
/** The last trading day the large companies' prices are from (the newest date among the 200 largest), "" when none has a date. The empty box's
 *  two movers lists read this day, not the calendar day: before the market opens, at the weekend and on a holiday they still show the last
 *  session, under a title that names it (task #750: they disappeared without a word whenever no price was dated today). */
export const lastSession = (arr: readonly StockE[]) => arr.reduce((m, s) => (s.rank <= 200 && s.date && s.date > m ? s.date : m), "");
/** "Large companies moving most today", or "… that moved most on Fri, 18 Dec" for an earlier session. */
export function moversTitle(who: "Your holdings" | "Large companies", day: string, today: string): string {
  if (!day || day === today) return `${who} moving most today`;
  const d = new Date(`${day}T12:00:00+05:30`).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", timeZone: "Asia/Kolkata" });
  return `${who} that moved most on ${d}`;
}

export function lev(a: string, b: string): number {
  const m = a.length, n = b.length;
  const d = Array.from({ length: m + 1 }, (_, i) => [i, ...new Array<number>(n).fill(0)]);
  for (let j = 1; j <= n; j++) d[0][j] = j;
  for (let i = 1; i <= m; i++) for (let j = 1; j <= n; j++) d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
  return d[m][n];
}
/** "Did you mean": companies whose name starts within one letter of the query (two when it has 6 letters or more), largest first, at most 4. */
export function didYouMean(stocks: readonly StockE[], q: string, n = 4): StockE[] {
  const b = norm(q).replace(/ /g, "");
  if (b.length < 3) return [];
  const most = b.length >= 6 ? 2 : 1;
  return stocks.filter((s) => lev(s._n.replace(/ /g, "").slice(0, b.length), b) <= most).slice().sort((x, y) => y.mc - x.mc).slice(0, n);
}

/* ---------------------------------------------------------------- words */

/** A tab's count: 1.2k above 999. */
export const fmtCount = (n: number) => (n > 999 ? (n / 1000).toFixed(1) + "k" : String(n));
const pl = (n: number, one: string, many: string) => `${n.toLocaleString("en-IN")} ${n === 1 ? one : many}`;
export type Counts = { stock: number; fund: number; etf: number; index: number; news: number; learn: number };
/** The footer line: "22 companies · 2 ETFs · 1 index · 2 pages and guides · 2 news items", or "No results". */
export function statusLine(c: Counts): string {
  const p: string[] = [];
  if (c.stock) p.push(pl(c.stock, "company", "companies"));
  if (c.fund) p.push(pl(c.fund, "fund", "funds"));
  if (c.etf) p.push(pl(c.etf, "ETF", "ETFs"));
  if (c.index) p.push(pl(c.index, "index", "indices"));
  if (c.learn) p.push(pl(c.learn, "page or guide", "pages and guides"));
  if (c.news) p.push(pl(c.news, "news item", "news items"));
  return p.length ? p.join(" · ") : "No results";
}
/** The footer line before anything is typed. */
export const emptyLine = (companies: number, indices: number) => `Search ${companies.toLocaleString("en-IN")} companies, 8,500+ funds, ${indices.toLocaleString("en-IN")} indices, ETFs and pages`;
/** How long ago something was opened: "Just now", "5 min ago", "2 h ago", "Yesterday", "3 days ago". */
export function ago(t: number | null | undefined, now = Date.now()): string {
  if (!t) return "";
  const m = (now - t) / 60000;
  if (m < 1) return "Just now";
  if (m < 60) return Math.round(m) + " min ago";
  const h = m / 60;
  if (h < 24) return Math.round(h) + " h ago";
  const d = h / 24;
  return d < 2 ? "Yesterday" : Math.round(d) + " days ago";
}
/** A news item's tone word (the sentiment band of its wording, never a view on the share). */
export const toneWord = (t: NewsTone | null) => (t === "positive" ? "Positive" : t === "negative" ? "Negative" : t === "routine" ? "Routine" : "Neutral");
/** The sentiment band as a tone: clearly positive and positive read Positive, the negatives Negative, neutral Neutral, routine filings Routine. */
export const toneOf = (band: string | null | undefined): NewsTone | null =>
  !band ? null : band === "routine" ? "routine" : band.endsWith("positive") ? "positive" : band.endsWith("negative") ? "negative" : "neutral";

/** Fund name without the plan and option words, so the Direct and Regular plans of one fund show once. */
export const fundStem = (n: string) => n.replace(/\s*[-–(]\s*(direct|regular)\b.*$/i, "").replace(/\s*-\s*growth.*$/i, "").trim();
/** One row per fund: the Direct plan (Growth first), noting that a Regular plan exists; with a plan asked for, that plan's rows only. */
export function onePerFund<T extends { name: string; plan: string; option?: string | null; alt?: boolean }>(rows: readonly T[], plan: "" | "Direct" | "Regular" = ""): T[] {
  const by = new Map<string, T[]>();
  for (const r of rows) { const k = fundStem(r.name).toLowerCase(); (by.get(k) ?? by.set(k, []).get(k)!).push(r); }
  const out: T[] = [];
  for (const list of by.values()) {
    const pick = (p: string) => list.filter((r) => r.plan === p).sort((a, b) => Number(/idcw|dividend|payout/i.test(a.option || "")) - Number(/idcw|dividend|payout/i.test(b.option || "")))[0];
    if (plan) { const x = pick(plan); if (x) out.push(x); continue; }
    const d = pick("Direct"), r = pick("Regular");
    if (d) out.push({ ...d, alt: !!r });
    else out.push(r ?? list[0]);
  }
  return out;
}

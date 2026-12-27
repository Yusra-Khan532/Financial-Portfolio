// Typed client for the FinLit API. Every stock section is a small precomputed JSON document,
// served with an ETag; React Query caches them per stock and section.
import { politeDelay } from "./retryRules";
import type { ProviderMark } from "./providerMark";   // task #923
import { takeEarly } from "./earlyStore";
import { viewAsHeader } from "./adminView";
import { useQuery, type UseQueryOptions } from "@tanstack/react-query";

export type Band = { key: "strong" | "healthy" | "mixed" | "watch" | "insufficient"; label: string };
export type Meta = { symbol: string; statement: "consolidated" | "standalone"; generatedAt: string; version: number; scoreModel: string; /** key numbers stored, the ownership / peers / segments / announcements blocks still being fetched */ partial?: boolean; pendingParts?: string[] };
export type Series = (number | null)[];
/** Task #907: a period shown blank because its figures were exactly an earlier period's (the later one is the copy); its column is null. */
export type BlankedPeriod = { period: string; periodEnd?: string | null; sameAs?: string | null; sameAsEnd?: string | null; rule?: string; reason: string };
export type Table = { unit: string; period: string; periods: string[]; periodEnds: string[]; rows: Record<string, Series>; blanked?: BlankedPeriod[] };

export type Profile = {
  symbol: string; name: string; nse: string | null; bse: string | null; sector: string | null; industry: string | null;
  subIndustry: string | null; macroSector: string | null; website: string | null; description: string | null;
  employees: number | null; marketCapCr: number | null; hasConsolidated: boolean;
  /** task #935: the words beside a market value whose share count was settled from the company's filing, or why there is none */
  marketCapNote?: string;
};
export type Quote = {
  price: number | null; changePct: number | null; change: number | null; previousClose: number | null; open: number | null;
  high: number | null; low: number | null; high52: number | null; low52: number | null; volume: number | null;
  marketCapCr: number | null; asOf: string | null;
  upperCircuit?: number | null; lowerCircuit?: number | null;   // the day's price band, only in a quote from Dhan (worker.refresh_quotes)
};
export type Note = { key: string; title: string; text: string; value: number | null };
export type KeyMetric = { key: string; value: number; unit: string | null; label: string; period: string; basis?: string };   // basis: task #874, the P/E's basis in words
export type Return = { period: string; price: number | null; dividend: number | null; total: number | null; annualised: number | null; withheld?: string };   // withheld: why the figure is not shown (it failed a data check)
export type QualityIssue = { key: string; severity: "critical" | "warning"; message: string; value?: number };
export type DataQuality = {
  missing: string[]; notes: string[]; provisionalLastBar: boolean; removedBadTicks: string[]; statement: string; isBank: boolean;
  priceAsOf: string | null; fundamentalsAsOf: string | null;
  secondarySource?: Record<string, string>;   // which parts came from the second source (Upstox), e.g. { profile: "upstox" }
  basis?: { chosen: "standalone"; requested: "consolidated"; reason: "stale_consolidated"; consolidatedLatestQuarter?: string | null; standaloneLatestQuarter?: string | null };
  coverage?: { state: "complete" | "partial" | "empty"; reasons: string[]; mismatches: string[] };   // what the data provider sent for this company, in words
  checks: { status: "ok" | "warnings" | "rejected"; passed: number; total: number; issues: QualityIssue[] };
};
export type PillarSummary = { key: string; label: string; score: number | null; band: Band; coverage: number; reason?: string };
export type Summary = {
  meta: Meta; profile: Profile; quote: Quote; range52: { high: number | null; low: number | null };
  sparkline: { t: string[]; c: number[] };
  /** Task #283 PR C: the retired overall score and its written read are no longer sent (absent); FinLit Prism is read from /api/prism. */
  score?: { overall: number | null; band: Band; model: string; pillars: PillarSummary[] };
  thesis?: string | null; strengths: Note[]; watchouts: Note[]; keyMetrics: KeyMetric[]; returns: Return[]; dataQuality: DataQuality;
};
export type Financials = { meta: Meta; unit: string; yearly: { pl: Table; bs: Table; cf: Table }; quarterly: { pl: Table }; provider?: ProviderMark };   // task #923: results due and missing after the feed ended
export type RatioEntry = { value: number; period: string; label: string; unit: string | null; better: "higher" | "lower" | null; group: string | null; note?: string; basis?: string };
export type Glossary = { key: string; label: string; unit?: string; better?: string | null; group?: string; term?: string; what?: string; why?: string; read?: string; formula?: string; note?: string; lines?: (string | { k: string; t: string })[] };   // task #509: a line may lead with a bold label (k)
/** One-off items inside a ratio (backend finlit/oneoff.py, #2754): "some" (15% to under 50% of the profit behind it) and "most" (50% or more,
 *  or a loss without them) carry the amounts and the page line; "unproven" (one-off items, but FinLit can't rebuild the figure shown) and
 *  "unknown" (the test can't be made) carry no amounts and no line. */
export type OneOff = { level: "some" | "most" | "unproven" | "unknown"; kind?: "gain" | "charge"; exceptionalCr?: number; period?: string; pbtWithoutCr?: number; line?: string };
export type PillarInput = { key: string; label: string; value: number | null; score: number | null; thresholds: number[]; lowerIsBetter: boolean };
export type Ratios = {
  meta: Meta; notes: string[]; latest: Record<string, RatioEntry>;
  groups: { id: string; label: string; pillar: string; keys: string[] }[];
  history: { periods: string[]; rows: Record<string, Series>; periodEnds?: (string | null)[] };   // periodEnds: #899, each year's end (absent on older reports)
  valuationHistory: { periods: string[]; rows: Record<"pe" | "pb" | "ps" | "average_price", Series> };
  /** Task #283 PR C: no longer sent (the retired overall score's pillar drawer). */
  score?: { model: string; overall: number | null; band: Band; pillars: (PillarSummary & { inputs: PillarInput[] })[] };
  /** #2754: one-off items inside the P/E and the ROCE shown; absent on reports built before it, null where checked and nothing found. */
  oneOff?: { pe?: OneOff | null; roce?: OneOff | null; peLeftOut?: { kind: "profit" | "loss"; amountCr: number; period: string; line?: string } | null;
    /** the other profit ratios (ROE, margins, payout, growth), each on its own base and period (backend oneoff.ratio_entries) */
    ratios?: Record<string, (OneOff & { base?: "net_profit" | "pbt" | "ebit" | "ebitda"; growth?: Record<string, OneOff> }) | null>;
    /** the list under the meters: one item per one-off and period, naming every ratio it is inside (backend oneoff.period_items) */
    items?: { keys: string[]; label: string | null; text: string }[] };   // peLeftOut: profit from a business sold or closed left out of the P/E
  glossary: Record<string, Glossary>;
  blanks?: Record<string, string>;   // why a valuation figure has no number (backend snapshot._valuation_blanks)
};
export type Ownership = {
  meta: Meta; periods: string[]; asOf: string | null; comparedWith: string | null; series: Record<string, Series>;
  latest: { key: string; label: string; value: number | null; change1yPts: number | null }[];
  provider?: ProviderMark;   // task #923: a shareholding filing due and missing after the feed ended
};
export type Action = { date: string; type: string; title: string; amount: number | null; adjustedAmount: number | null; ratio: string | null; paidInFY: string | null; forFY: string | null };
export type Announcement = { date: string; time: string | null; category: string; description: string; link: string | null };
export type Events = {
  meta: Meta; actions: Action[]; dividendYieldTtm: number | null; announcements: Announcement[];
  dividendsByFY: { periods: string[]; dps: number[]; dpsUnadjusted: number[]; basis: string; partial?: string[]; endedFY?: string };
  // #899: from 27 Dec 2026, splits and bonuses after FinEdge's end are not in the data; a fall no recorded action explains is named
  actionsNote?: string; unadjustedFalls?: { from: string; fromClose: number; day: string; close: number; fall: number }[];
};
export type Segment = { name: string; revenue: number | null; ebit: number | null; sharePct: number | null; growthPct: number | null; includes?: string[] };
export type SegmentTrend = "growing" | "declining" | "steady" | "new" | "discontinued" | "short";
/** One segment's trend over its comparable window (the longest unbroken run of positive-revenue years ending at the latest year). */
export type SegmentTrendRow = {
  name: string; trend: SegmentTrend; trendLabel: string; firstReported: string | null; lastReported: string | null;
  window: [string, string] | null; years: number; revenue: number | null; sharePct: number | null; shareStartPct: number | null; shareChangePp: number | null;
  cagrPct: number | null; yoyPct: number | null; marginPct: number | null; marginChangePp: number | null;
  definitionChanged: boolean; definitionYear: string | null; definitionNote: string | null; definitionKind?: "stopped" | "started" | "jump" | null;
  windowAffected: boolean; gap: boolean; note: string | null; lastRevenue?: number | null; lastSharePct?: number | null;
};
/** Server-computed history insights (backend/finlit/normalize/segment_trends.py). Absent on reports stored before it existed. */
export type SegmentInsights = {
  status: "ok" | "short" | "single" | "none"; statusText: string; latestPeriod: string | null; basis: string;
  thresholds?: Record<string, number>; rows: SegmentTrendRow[]; sentences: string[]; cautions: string[];
};
export type Segments = { meta: Meta; unit: string; periods: string[]; segments: Record<string, { revenue: Series; ebit: Series }>; latest: Segment[]; insights?: SegmentInsights };
export type PeerItem = { symbol: string; name: string | null; industry?: string | null; basic_industry?: string | null; overall?: number | null; band?: string | null; price?: number | null; market_cap?: number | null; pe?: number | null; roe?: number | null };
/** Task #502 (dev pack 44, Part C D1): the screener's six figures of the company and each peer, served with the peers (no 900 KB screener list). */
export type PeerFigures = { market_cap: number | null; pe: number | null; roe: number | null; sales_cagr: number | null; debt_to_equity: number | null; return_1y: number | null; as_of: string | null };
/** A company's FinLit Prism as the peers table shows it: the figure on its own page (one decimal), its word, the two technical views and when it was scored. */
export type PeerPrism = { prism_final: number | null; prism_label: string | null; prism_status: string | null; prism_st_score: number | null; prism_lt_score: number | null; prism_tech_at: string | null; scored_at: string | null };
/** `figures` / `prism` are keyed by symbol, the company first; a missing key (an older answer) is "not read yet", null is "none" (or, for Prism, locked
 *  to a plan: `prismLocked`). `scoresError` is set when the server could not read them. */
export type Peers = { meta: Meta; symbols: string[]; items?: PeerItem[]; figures?: Record<string, PeerFigures | null> | null; prism?: Record<string, PeerPrism | null> | null;
  prismLocked?: string | null; prismAsOf?: string | null; techAsOf?: string | null; scoresError?: string | null };
export type Technical = {
  price: number; ema20: number | null; ema50: number | null; ema200: number | null; vsEma20Pct: number | null; vsEma50Pct: number | null;
  vsEma200Pct: number | null; rsi14: number | null; rsiZone: "oversold" | "overbought" | "neutral" | null;
};
export type PriceRange = {
  meta: Meta; range: string; grain: "daily" | "weekly"; technical: Technical; complete: boolean; startsAt: string | null; provisionalLastBar: boolean;
  /** task #394 (file 37, W1/W2): a weekly answer (3Y, 5Y) says the server can also send this range as daily candles (?grain=daily); an older server sends none */
  dailyAvailable?: boolean;
  series: { t: string[]; o?: Series; h?: Series; l?: Series; c: number[]; v: Series; ema9?: Series; ema20?: Series; ema50: Series; ema200: Series };
};
/** Intraday candles from Dhan (1D 1-minute, 5D 5-minute, 1M hourly). Times are ISO with +05:30; `asOf` is when Dhan was asked. */
export type IntradayRange = "1D" | "5D" | "1M";
export type Intraday = {
  status: "ok" | "no_data"; available: boolean; symbol: string; range: IntradayRange; interval: number; exchange: "NSE" | "BSE"; source: string;
  asOf: string; session: string | null; sessions: string[]; lastBarAt: string | null; phase: "open" | "pre_open" | "closed"; today: string;
  stale?: boolean; detail?: string;
  series?: { t: string[]; o: number[]; h: number[]; l: number[]; c: number[]; v: (number | null)[] };
};
export type SearchRow = [symbol: string, name: string, bse: string | null, ready: number, nse?: string, bseId?: string];
/** /api/stocks/search-index. `sectors` is a lookup table; `sec[i]` is the row's index into it (-1: sector not known) and `mc[i]` its market value in
 *  rupees crore, rounded up (0: not known); `isin[i]` is the row's ISIN ("": not known); `bseId[i]` its BSE scrip ID when that is a name the row does not
 *  already hold ("SPICY" for BSE code 540084; "": none). The lists run parallel to `rows`; an older server sends none of them. */
export type SearchIndex = { fields: string[]; rows: SearchRow[]; sectors?: string[]; sec?: number[]; mc?: number[]; isin?: string[]; bseId?: string[];
  /** task #336: NSE industry names (most companies first) and, per row, its index into them (-1: not known) */ industries?: string[]; ind?: number[] };

/** The rows with each company's BSE scrip ID in place 6, for reading holdings files (a broker names a BSE-only company by it: "SPICY").
 *  Rows without one are the same arrays; an older server's list comes back as it is. */
export function rowsWithBseIds(idx: SearchIndex | undefined): SearchRow[] {
  if (!idx) return [];
  const ids = idx.bseId;
  if (!ids?.length) return idx.rows;
  return idx.rows.map((r, i) => (ids[i] ? [r[0], r[1], r[2], r[3], r[4], ids[i]] as SearchRow : r));
}

/** API origin. Empty in development (Vite proxies /api); in production set VITE_API_BASE=https://api.finlitventures.com. */
export const API_BASE: string = (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, "") || "";
export const apiUrl = (path: string) => (path.startsWith("/") ? API_BASE + path : path);

export class ApiError extends Error {
  constructor(public status: number, public body: { status?: string; detail?: string; reason?: string; retryAfter?: number; plan?: string; done?: number; total?: number; company?: { name?: string | null; sector?: string | null } }) {
    super(body.detail || body.status || `HTTP ${status}`);
  }
}

/** Task #466: what a member reads when the answer came from the network in front of FinLit (Cloudflare), not from FinLit's server. Cloudflare puts its
 *  own page or JSON in place of any 502/504 the server sends, and answers 520-527 itself when it cannot reach it, so its text ("The origin web server
 *  returned an invalid or incomplete response to Cloudflare...") was shown word for word on the Concall Monitor's AI Summary. */
export const GATEWAY_DETAIL = "FinLit's server did not answer this just now. Please try again in a few minutes.";
const GATEWAY_STATUSES = new Set([502, 504, 520, 521, 522, 523, 524, 525, 526, 527, 530]);
/** True for an error body Cloudflare wrote (its JSON error carries a ray ID and a type address on cloudflare.com); FinLit's own never does. */
export function isGatewayBody(raw: unknown): boolean {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return false;
  const r = raw as { ray_id?: unknown; rayId?: unknown; cloudflare_error?: unknown; type?: unknown };
  return typeof r.ray_id === "string" || typeof r.rayId === "string" || r.cloudflare_error === true || (typeof r.type === "string" && /cloudflare/i.test(r.type));
}
/** The error body for an answer that is not FinLit's own: Cloudflare's JSON, or an empty / non-JSON body with a gateway status. */
function gatewayOr(status: number, raw: unknown, body: ApiError["body"]): ApiError["body"] {
  if (isGatewayBody(raw) || (GATEWAY_STATUSES.has(status) && !body.status && !body.detail)) return { status: "gateway", detail: GATEWAY_DETAIL };
  return body;
}

/** FastAPI wraps errors as {detail: {status, detail}} (or a list for validation errors); flatten to one shape. */
export function errorBody(raw: unknown): ApiError["body"] {
  const r = raw as { detail?: unknown; status?: string } | null;
  if (!r) return {};
  if (isGatewayBody(r)) return { status: "gateway", detail: GATEWAY_DETAIL };
  if (r.detail && typeof r.detail === "object" && !Array.isArray(r.detail)) return r.detail as ApiError["body"];
  if (Array.isArray(r.detail)) return { status: "invalid", detail: "Please check what you entered and try again." };
  return r as ApiError["body"];
}

/** The signed-in session's CSRF token; set by the auth provider and sent on every state-changing request. */
let csrf: string | null = null;
export const setCsrf = (t: string | null) => { csrf = t; };
/** The current CSRF token, for the few requests that cannot go through apiSend (the streamed Ask FinLit AI answer). */
export const csrfToken = () => csrf;

/** Task #616 rework 2 (live check of 12 Dec 2026): a signed-in page sent its first POST (the week's filings, the money periods) before GET /api/auth/me
 *  had answered, so it went without the token and the server said 403 bad_csrf; the retry a second later worked. While the session is being read
 *  (the auth provider marks it, during its render, before any page effect can send), a state-changing request waits for it, at most SESSION_WAIT_MS. */
export const SESSION_WAIT_MS = 10_000;
let sessionWait: Promise<void> | null = null, sessionDone: (() => void) | null = null;
export function sessionReading(on: boolean): void {
  if (on && !sessionWait) sessionWait = new Promise<void>((r) => { sessionDone = r; });
  if (!on && sessionDone) { const done = sessionDone; sessionWait = null; sessionDone = null; done(); }
}
async function tokenFirst(): Promise<void> {
  if (csrf || !sessionWait) return;
  let timer: ReturnType<typeof setTimeout> | undefined;
  await Promise.race([sessionWait, new Promise<void>((r) => { timer = setTimeout(r, SESSION_WAIT_MS); })]);
  clearTimeout(timer);
}

/** POST/PUT/PATCH/DELETE with the session cookie and CSRF header. `opts.timeoutMs` (task #616 rework): give up after that long, so a page can say the
 *  answer did not come instead of waiting for ever; without it, no limit, as before. */
export async function apiSend<T = { status?: string }>(method: "POST" | "PUT" | "PATCH" | "DELETE", path: string, body?: unknown, opts?: { timeoutMs?: number }): Promise<T> {
  await tokenFirst();
  const headers: Record<string, string> = { Accept: "application/json", ...viewAsHeader() };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (csrf) headers["X-CSRF-Token"] = csrf;
  const res = await fetch(apiUrl(path), { method, headers, credentials: API_BASE ? "include" : "same-origin", body: body === undefined ? undefined : JSON.stringify(body),
    ...(opts?.timeoutMs ? { signal: AbortSignal.timeout(opts.timeoutMs) } : {}) });
  let data: unknown = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (!res.ok) {
    const b = gatewayOr(res.status, data, errorBody(data));
    b.retryAfter = Number(res.headers.get("Retry-After") || 0) || b.retryAfter;
    throw new ApiError(res.status, b);
  }
  return data as T;
}

export async function apiGet<T>(path: string, init?: RequestInit): Promise<T> {
  const early = init ? null : takeEarly(path);   // S6 (task #666): already asked for as the site started
  if (early) return early as Promise<T>;
  const res = await fetch(apiUrl(path), { credentials: API_BASE ? "include" : "same-origin", ...init, headers: { Accept: "application/json", ...viewAsHeader(), ...(init?.headers as Record<string, string> | undefined) } });
  if (res.status === 202 || !res.ok) {
    let body: ApiError["body"] = {};
    try { body = errorBody(await res.json()); } catch { /* not JSON */ }
    body = gatewayOr(res.status, null, body);
    body.retryAfter = Number(res.headers.get("Retry-After") || 0) || undefined;
    throw new ApiError(res.status, body);
  }
  return res.json() as Promise<T>;
}

import { useBasis, withBasis, type Basis } from "./basis";

const SECTION_STALE = 60_000;

/** A report that is being built is asked for again after 1 s (the first 5 times), then every 2 s, up to POLL_MAX_TRIES asks (about 45 s); then the page stops and offers "Try again". */
export const POLL_FAST_TRIES = 5;
export const POLL_MAX_TRIES = 25;
export const pollDelayMs = (attempt: number): number => (attempt < POLL_FAST_TRIES ? 1000 : 2000);
export const shouldRetry = (count: number, err: ApiError): boolean => (err.status === 202 ? count < POLL_MAX_TRIES : err.status === 429 ? count < 8 : err.status === 503 && (err.body.status === "build_failed" || err.body.status === "build_rejected") ? false : err.status >= 500 && count < 2);
export const retryDelayMs = (count: number, err: ApiError): number => (err.status === 202 ? pollDelayMs(count) : err.status === 429 ? Math.min(30, err.body.retryAfter || 10) * 1000 : politeDelay(count, err, () => 1500));

/** S6 (task #666): the report sections a company page asks for together go in one call, GET /api/batch/stocks/{symbol}/sections?names=a,b,c
 *  (backend/finlit/section_batch.py), each part answered exactly as its own address answers it. The company page asked for six of them one by one
 *  (13 calls in its first view came from here and its neighbours; Google's renderer failed 17 side calls on /stocks/TCS on 18 Dec 2026). Two
 *  groups, so an answer that is the same for everyone stays one that may be kept and shared: the public sections, and those that follow the
 *  reader's plan (backend finlit/auth/entitlements.py varies_by_plan, and peers, which carries plan-dependent scores). A part that is not a plain
 *  200 (a report being built, a 404, a busy server), a batch that fails, or a section asked alone, goes by its own address as before. */
export const BATCHED_SECTIONS = ["financials", "ownership", "events", "ratios", "segments", "peers"] as const;
export const PLAN_SECTIONS = new Set<string>(["ratios", "segments", "peers"]);
type BatchWait = { name: string; resolve: (v: unknown) => void; reject: (e: unknown) => void };
const batchQueue = new Map<string, BatchWait[]>();
function sectionByItself(symbol: string, name: string, basis: Basis): Promise<unknown> {
  return apiGet(`/api/stocks/${encodeURIComponent(symbol)}${withBasis(`/${name}`, basis)}`);
}
async function flushSections(key: string, symbol: string, basis: Basis): Promise<void> {
  const waits = batchQueue.get(key) ?? [];
  batchQueue.delete(key);
  const alone = (w: BatchWait) => { sectionByItself(symbol, w.name, basis).then(w.resolve, w.reject); };
  if (waits.length < 2) { waits.forEach(alone); return; }
  const names = [...new Set(waits.map((w) => w.name))].sort().join(",");   // sorted: the same set is the same address
  let parts: Record<string, { status: number; body: unknown }> | undefined;
  try {
    parts = (await apiGet<{ sections: Record<string, { status: number; body: unknown }> }>(withBasis(`/api/batch/stocks/${encodeURIComponent(symbol)}/sections?names=${names}`, basis))).sections;
  } catch {
    waits.forEach(alone);
    return;
  }
  for (const w of waits) { const p = parts?.[w.name]; if (p && p.status === 200) w.resolve(p.body); else alone(w); }
}
export function batchedSection<T>(symbol: string, name: string, basis: Basis): Promise<T> {
  const key = `${symbol}|${basis}|${PLAN_SECTIONS.has(name) ? "plan" : "open"}`;
  return new Promise<T>((resolve, reject) => {
    let waits = batchQueue.get(key);
    if (!waits) { waits = []; batchQueue.set(key, waits); setTimeout(() => { void flushSections(key, symbol, basis); }, 0); }   // everything asked in this moment
    waits.push({ name, resolve: resolve as (v: unknown) => void, reject });
  });
}
const batchable = (path: string) => (BATCHED_SECTIONS as readonly string[]).includes(path.slice(1));

function sectionQuery<T>(symbol: string, path: string, extra?: Partial<UseQueryOptions<T, ApiError>>, basis: Basis = "consolidated") {
  return {
    queryKey: ["stock", symbol, path, basis],
    queryFn: () => (batchable(path) ? batchedSection<T>(symbol, path.slice(1), basis) : apiGet<T>(`/api/stocks/${encodeURIComponent(symbol)}${withBasis(path, basis)}`)),
    staleTime: SECTION_STALE,
    // A stock that has never been opened is prepared on demand: the first request itself waits (server side) for its key numbers, so most open at once.
    // Past that wait the answer is 202 and the page keeps asking, 1 s then 2 s, for about 45 s (the server counts only the first request).
    // 429 means many reports are being prepared at once: wait as told and ask again (task #916: there is no per-visitor hourly limit). 503 build_failed (the provider did not answer) and build_rejected (our accuracy checks refused it) are final.
    retry: shouldRetry,
    retryDelay: retryDelayMs,
    ...extra,
  };
}

export const useSummary = (s: string, enabled = true) => { const b = useBasis(s); return useQuery<Summary, ApiError>({ ...sectionQuery<Summary>(s, "", undefined, b), placeholderData: (prev) => (prev?.meta.symbol === s.toUpperCase() ? prev : undefined), enabled: enabled && !!s }); };
export const useSection = <T,>(s: string, name: string, enabled = true, basis?: Basis) => { const own = useBasis(s), b = basis ?? own; return useQuery<T, ApiError>({ ...sectionQuery<T>(s, `/${name}`, undefined, b), placeholderData: (prev) => ((prev as { meta?: { symbol?: string } } | undefined)?.meta?.symbol === s.toUpperCase() ? prev : undefined), enabled }); };
/** The price answer for a range. While a new range of the SAME company loads, the one before stays on screen; another company's never does (task #394, F7:
 *  stepping with the arrows showed the previous company's candles under the new name while the next one loaded or was being prepared).
 *  `grain` "daily" asks for daily candles over a range the server keeps as weekly (3Y, 5Y), when its answer says dailyAvailable (W2). */
export const samePricePlaceholder = (symbol: string) => (prev: PriceRange | undefined): PriceRange | undefined => (prev?.meta?.symbol === symbol.toUpperCase() ? prev : undefined);
/** `keep` (task #621, pack 08, List + chart only): the answer is kept for the session, so pointing at a row again draws from the cache and never asks again. */
export const usePrice = (s: string, range: string, enabled = true, grain?: "daily", keep = false) => {
  const b = useBasis(s);
  return useQuery<PriceRange, ApiError>({ ...sectionQuery<PriceRange>(s, `/price?range=${range}${grain ? `&grain=${grain}` : ""}`, keep ? { staleTime: Infinity, gcTime: Infinity } : undefined, b), placeholderData: samePricePlaceholder(s), enabled });
};

/** While the market is open (or in pre-open) the server keeps a copy for a minute, so the chart asks again each minute. 401/403/404 are answers, not failures. */
export const useIntraday = (s: string, range: IntradayRange, enabled = true) =>
  useQuery<Intraday, ApiError>({
    ...sectionQuery<Intraday>(s, `/intraday?range=${range}`, { staleTime: 30_000 }), enabled, placeholderData: (prev) => (prev?.range === range ? prev : undefined),
    retry: (count: number, err: ApiError) => (err.status === 202 ? count < 10 : err.status === 503 || err.status === 429 ? count < 2 : false),
    refetchInterval: (q) => (q.state.data && q.state.data.phase !== "closed" ? 60_000 : false),
  });

/** `repeat`: the caller's own rules for asking again (the A to Z pages wait as long as the server says, task #922). */
export const useSearchIndex = (enabled: boolean, repeat?: Pick<UseQueryOptions<SearchIndex, ApiError>, "retry" | "retryDelay">) =>
  useQuery<SearchIndex, ApiError>({
    queryKey: ["search-index"], queryFn: () => apiGet("/api/stocks/search-index"), enabled, staleTime: 3_600_000, gcTime: Infinity, ...repeat,
  });
/** Price, day change, score (or "locked" below Silver) and logo per company, joined to the name list by symbol. Private: varies by plan. */
export const useSearchQuotes = (enabled: boolean) =>
  useQuery<import("./globalSearch").Quotes, ApiError>({
    queryKey: ["search-quotes"], queryFn: () => apiGet("/api/search/quotes"), enabled, staleTime: 60_000, gcTime: 600_000, retry: 1,
  });

/** Warm a report. One try, no polling (an unprepared stock answers 202 and would otherwise be re-asked for minutes per hover; the page itself polls).
 *  With `dwell`, only the last symbol pointed at is fetched, after the pointer rests on it: sweeping a list asks for nothing. */
let dwellTimer = 0;
export function prefetchStock(qc: import("@tanstack/react-query").QueryClient, symbol: string, dwell = 0) {
  const go = () => { qc.prefetchQuery({ ...sectionQuery<Summary>(symbol, ""), retry: false }); };
  if (dwell > 0) { window.clearTimeout(dwellTimer); dwellTimer = window.setTimeout(go, dwell); } else go();
}

export type ScorePoint = { day: string; overall: number | null; pillar_quality: number | null; pillar_growth: number | null; pillar_profitability: number | null; pillar_balance: number | null; pillar_technical: number | null };
/** Score over time. Quietly absent when the plan or the deployment does not offer it. */
export const useScoreHistory = (symbol: string, enabled = true) => {
  const b = useBasis(symbol);
  return useQuery<{ points: ScorePoint[] }, ApiError>({ queryKey: ["stock", symbol, "/score-history", b], queryFn: () => apiGet(`/api/stocks/${encodeURIComponent(symbol)}${withBasis("/score-history", b)}`), enabled, retry: false, staleTime: 300_000 });
};

/** Change against the reading about a quarter ago (or the oldest one at least a week old); null until there is history. */
export function scoreChange(points: ScorePoint[] | undefined): { delta: number; since: string } | null {
  if (!points || points.length < 2) return null;
  const last = points[points.length - 1];
  if (last.overall == null) return null;
  const day = (d: string) => new Date(d + "T00:00:00").getTime(), DAY = 86_400_000;
  const old = [...points].reverse().find((p) => p.overall != null && day(last.day) - day(p.day) >= 80 * DAY) ?? points.find((p) => p.overall != null && day(last.day) - day(p.day) >= 7 * DAY);
  return old && old.overall != null ? { delta: last.overall - old.overall, since: old.day } : null;
}

/** Price, day change and score of just these companies (the dashboard follows a handful, not the 5,000 of the search list). Private: varies by plan. */
export const useQuotesFor = (symbols: string[]) => {
  const key = [...new Set(symbols)].sort().join(",");
  return useQuery<import("./globalSearch").Quotes, ApiError>({
    queryKey: ["search-quotes", "for", key], queryFn: () => apiGet(`/api/search/quotes?symbols=${encodeURIComponent(key)}`), enabled: !!key, staleTime: 30_000, refetchInterval: 60_000, retry: 1,
  });
};

/** Task #235 (the 18 Nov pack, live bug E4): retry an answer the server gave while busy (503, 429) up to 3 times, waiting longer each time (1, 2, 4 s);
 *  any other error is shown at once. For pages that send several requests together. */
export const busyRetry = { retry: (n: number, e: ApiError) => (e?.status === 503 || e?.status === 429) && n < 3, retryDelay: (n: number) => Math.min(8000, 1000 * 2 ** n) };

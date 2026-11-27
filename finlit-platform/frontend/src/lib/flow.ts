// Trading Lab, Order Flow: the snapshot the engine (backend finlit/lab/flow.py) takes every 3 minutes in market hours. Types mirror its JSON;
// the formulas behind each figure are in that module's docstring and in docs/TRADING-LAB.md.
import { apiGet } from "./api";

export type Buildup = "long_buildup" | "short_buildup" | "short_covering" | "long_unwinding";
export type Zone = "above_r2" | "r1_r2" | "p_r1" | "s1_p" | "s2_s1" | "below_s2";
export type Pivots = { p: number; r1: number; r2: number; s1: number; s2: number };
export type FactKey = "newPositions" | "vwapSide" | "pastLevel" | "strongOi" | "rangeEnd";

export type FlowStock = {
  symbol: string; name: string; sector: string | null; industry: string | null; lot: number | null;
  price: number; previousClose: number | null; change: number | null; changePct: number | null;
  open: number | null; high: number | null; low: number | null; volume: number | null;
  vwap: number | null; vwapGapPct: number | null;
  oi: number | null; oiChange: number | null; oiChangePct: number | null; buildup: Buildup | null; direction: -1 | 0 | 1;
  pivots: Pivots | null; pivotsFrom: string | null; zone: Zone | null;
  agreement: { score: number; of: number; facts: Partial<Record<FactKey, boolean | null>> };
  asOf: string | null; notes: string[];
  // Global only (backend lab/global_flow.py and lab/world_flow.py): where the company trades and its market's own session
  region?: FlowRegion; country?: string; exchange?: string; exchangeName?: string; currency?: string; marketCap?: number | null;
  fxUsd?: number | null; fxAsOf?: string | null; turnoverUsd?: number | null; shares?: number | null; sharesAsOf?: string | null; session?: MarketSession;
};
/** A market's state by its own exchange hours: open, lunch break or closed (then the date of its last session). */
export type MarketSession = {
  code: string; exchange: string; city: string; state: "open" | "break" | "closed"; reason: string | null; sessionDate: string | null; label: string;
  hours: string; region: FlowRegion; companies?: number;
};
export type FlowSector = { sector: string; stocks: number; up: number; down: number; avgChangePct: number | null; buildups: Record<Buildup, number>; oiChange: number | null; symbols: string[] };
export type FlowBand = { from: number | null; to: number | null; count: number };
export type FlowSummary = { stocks: number; up: number; down: number; flat: number; medianChangePct: number | null; buildups: Record<Buildup, number>; distribution: FlowBand[]; sectors: FlowSector[] };
export type FlowLines = { times: string[]; change: Record<string, (number | null)[]> };
export type FlowSnapshot =
  | { ready: false; reason: string; region?: FlowRegion; regions?: Partial<Record<FlowRegion, number>> }
  | { ready: true; tradeDay: string; takenAt: string; summary: FlowSummary; stocks: FlowStock[]; notes: string[]; lines: FlowLines;
      region?: FlowRegion; regions?: Partial<Record<FlowRegion, number>>; live?: boolean; markets?: MarketSession[] };

/** India (NSE F&O, the default) or Global (the largest US companies; backend lab/global_flow.py). Set by the page before it draws, so prices,
 *  money and labels read in the market's own currency and words. */
export type FlowMarket = "india" | "global";
let MARKET: FlowMarket = "india";
export const setFlowMarket = (m: FlowMarket) => { MARKET = m; };
export const flowMarket = (): FlowMarket => MARKET;
export const isUS = () => MARKET === "global";
/** Global's region filter: the US 500, the world's largest companies outside the US by region, or all of them together. */
export type FlowRegion = "all" | "us" | "europe" | "asia" | "me" | "americas";
export const REGIONS: { id: FlowRegion; name: string; what: string }[] = [
  { id: "all", name: "All", what: "The US 500 and the largest companies outside the US together; a company listed both at home and in the US counts once, at home." },
  { id: "us", name: "US", what: "The 500 largest US-listed shares by market value, from Nasdaq's public screener (a few are foreign companies' US listings)." },
  { id: "europe", name: "Europe", what: "The largest European companies at their home exchanges: London, Frankfurt, Paris, Amsterdam, Zurich, Madrid, Milan, Copenhagen, Stockholm, Oslo, Brussels." },
  { id: "asia", name: "Asia-Pacific", what: "The largest companies of Japan, China and Hong Kong, Taiwan, Korea, India, Australia and Singapore at their home exchanges." },
  { id: "me", name: "Middle East", what: "The largest companies of Saudi Arabia and Qatar, whose markets trade Sunday to Thursday." },
  { id: "americas", name: "Canada", what: "The largest Canadian companies on the Toronto Stock Exchange." },
];
/** "us" while every company shown is from the US 500 (the words stay "US companies"), "world" once companies outside the US are in. */
let SCOPE: "us" | "world" = "us";
export const setFlowScope = (s: "us" | "world") => { SCOPE = s; };
export const flowScope = () => SCOPE;
/** "F&O stocks" in India, "US companies" in Global (or "companies" once the world's are in). */
export const universe = () => (MARKET === "global" ? (SCOPE === "world" ? "companies" : "US companies") : "F&O stocks");

export const flowSnapshot = (m: FlowMarket = "india", region: FlowRegion = "all") =>
  apiGet<FlowSnapshot>(m === "global" ? `/api/lab/flow/global${region !== "all" ? `?region=${region}` : ""}` : "/api/lab/flow");
/** A market's session in a few words: "Tokyo open", "Tokyo closed · last session Fri 27 Nov". */
export const sessionText = (s: FlowStock) => s.session?.label ?? "";
export const isClosed = (s: FlowStock) => !!s.session && s.session.state !== "open";

/** Plain names and one-line meanings of the four build-ups (what moved, never what to do). */
export const BUILDUP: Record<Buildup, { name: string; short: string; what: string; tone: "gain" | "loss" }> = {
  long_buildup: { name: "Long build-up", short: "Long build-up", what: "Price up and open interest up: new positions opened as the price rose.", tone: "gain" },
  short_covering: { name: "Short covering", short: "Short covering", what: "Price up and open interest down: positions closed as the price rose.", tone: "gain" },
  short_buildup: { name: "Short build-up", short: "Short build-up", what: "Price down and open interest up: new positions opened as the price fell.", tone: "loss" },
  long_unwinding: { name: "Long unwinding", short: "Long unwinding", what: "Price down and open interest down: positions closed as the price fell.", tone: "loss" },
};
export const BUILDUP_ORDER: Buildup[] = ["long_buildup", "short_covering", "short_buildup", "long_unwinding"];

export const ZONE: Record<Zone, string> = {
  above_r2: "Above R2", r1_r2: "Between R1 and R2", p_r1: "Between pivot and R1", s1_p: "Between S1 and pivot", s2_s1: "Between S2 and S1", below_s2: "Below S2",
};

export const FACTS: { key: FactKey; up: string; down: string }[] = [
  { key: "newPositions", up: "Open interest rose with the move (new positions)", down: "Open interest rose with the move (new positions)" },
  { key: "vwapSide", up: "Price above the day's VWAP", down: "Price below the day's VWAP" },
  { key: "pastLevel", up: "Price above R1", down: "Price below S1" },
  { key: "strongOi", up: "Open interest changed 5% or more", down: "Open interest changed 5% or more" },
  { key: "rangeEnd", up: "Price in the top quarter of the day's range", down: "Price in the bottom quarter of the day's range" },
];

/** True between 09:15 and 15:40 IST on a weekday (the engine's closing snapshot is at 15:40), for the page's refresh rhythm. */
/** The US session (09:30 to 16:00 New York time, weekdays), for the Global view's live label and refresh. */
export function usLive(now = new Date()): boolean {
  const parts = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", weekday: "short", hour: "2-digit", minute: "2-digit", hour12: false }).formatToParts(now);
  const get = (t: string) => parts.find((x) => x.type === t)?.value ?? "";
  const m = (Number(get("hour")) % 24) * 60 + Number(get("minute"));
  return !["Sat", "Sun"].includes(get("weekday")) && m >= 570 && m <= 960;
}

export function marketLive(now = new Date()): boolean {
  const ist = new Date(now.getTime() + (330 + now.getTimezoneOffset()) * 60_000);
  const d = ist.getDay(), m = ist.getHours() * 60 + ist.getMinutes();
  return d >= 1 && d <= 5 && m >= 555 && m <= 940;
}

export const pct = (v: number | null | undefined, digits = 2) => (v == null ? "—" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(digits)}%`);
const fmt2 = (v: number, loc: string) => v.toLocaleString(loc, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
/** A price in its market's own money: rupees (India), US dollars (Global), or a world company's own currency (yen, euro, pound ...). */
export const inr = (v: number | null | undefined, currency?: string | null) => {
  if (v == null) return "—";
  if (MARKET === "global" && currency && currency !== "USD") {
    try {
      return new Intl.NumberFormat("en-US", { style: "currency", currency, maximumFractionDigits: Math.abs(v) >= 1000 ? 0 : 2 }).format(v);
    } catch {
      return `${fmt2(v, "en-US")} ${currency}`;
    }
  }
  return MARKET === "global" ? "$" + fmt2(v, "en-US") : "₹" + fmt2(v, "en-IN");
};
/** US dollars in short: $4.42 tn, $182.4 bn, $256 mn. */
export const usdShort = (n: number | null | undefined) => (n == null ? "—" : n >= 1e12 ? `$${(n / 1e12).toFixed(2)} tn` : n >= 1e9 ? `$${(n / 1e9).toFixed(1)} bn` : `$${Math.max(0, n / 1e6).toFixed(0)} mn`);
export const tone = (v: number | null | undefined) => (v == null || v === 0 ? "" : v > 0 ? "gain" : "loss");

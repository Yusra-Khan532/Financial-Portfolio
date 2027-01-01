// Task #929: the figures engine.js draws the four portfolio pages from. Built by equity.ts, funds.ts, etfs.ts and everything.ts from the server's answers.
// Tuples keep the approved preview's positions; engine.js is the reader. A null shows as "–" or as the reason it is not there.
import type { Kind } from "./books";
import type { PageList } from "./save";
import type { State, WcRow } from "./shared";

export type PageKey = "all" | "equity" | "mf" | "etf";
export type Num = number | null;
/** One company. ra: market cap, dividend yield, P/E, ROE, debt to equity, P/BV. fi: basis, net sales, other income, operating profit, interest, tax ratio,
 *  net profit, EPS. ri: beta, part explained, swing, years when under three, worst fall, 1 year, below the 1-year high, 1 month, share of risk, safety.
 *  pil: growth and profitability, valuation, quality, safety. */
export type Co = {
  s: string; n: string; ind: string; sec: string; mac: string; size: string; th: string; p: Num; d: Num; pr: Num; st: Num; lt: Num; lab: string | null; rk: Num; of: Num; co: Num; pts: Num;
  vs: string; lat: "" | "g" | "w"; pend: string; prov: boolean; ra: Num[] | null; fi: (string | null | number)[] | null; ri: Num[] | null; pil: Num[] | null; bank?: boolean; prw?: string; q?: null; b?: null;
};
export type NewsItem = { id: string; k: string; on: string; h: string; m: string; y: string; st: [string, string]; a: { t: string; s?: string }; sh: string[]; li: { d: string; s: string; n: string; t: string }[] | null; p: number; read: boolean; count?: number };
/** Name, swing, worst fall, the index in its 10 worst weeks, the list in those weeks, the list's beta to it. */
export type Against = [string, Num, Num, Num, Num, Num];
export type RiskSide = { beta: Num; nifty: Num; swing: Num; fall: Num; years: Num; sz: Record<string, Num[]>; rs: Record<string, [Num, Num]>; vs: Record<string, Against> };
export type SpreadSide = { score: Num; sec: Num; ind: Num; n: Num; of: number; secN: Num };
export type Theme = { n: string; c: number; m: Num; u: Num; un: number; ur: number; url: string; sh: { s: string; mv: Num; g: string }[]; also: string[] };
export type Industry = { n: string; w: Num; us: Num; st: string | null; rk: Num; up: Num; of: Num; pv: string | null; sy: string[] };
/** What a fund list or an ETF list measures against its market. */
export type FundRisk = { bk: string; sw: Num; wf: Num; yrs: Num; bsw: Num; bwf: Num; w10: Num; bw10: Num; beta: Num; b500: Num; to: string | null; ind?: Num };
export type TopRow = { n: string; s: string; m: string; z: string; w: number; p: Num; by: string[] };
export type Gone = { n: string; w: Num; c?: Num };
export type MacroRow = [name: string, pct: number, large: string, mid: string, small: string, micro: string, /** by size, then the ones with no size */ counts: number[], unsized: string];

/** One fund or ETF inside the mix: its part of the money, its macro sectors, what it is in and its company sizes (each adds up to 100). */
export type MixRow = { n: string; w: number; mac: Record<string, number> | null; mix: [string, number][] | null; sz: [string, number][] | string | null; ty?: string; big?: string };
export type TrendCells = { n: number; rated: number; grid: Record<string, [number, number, [string, string][]]>; biz: [number, number, [string, string][]][]; mid: number; lt: string; st: string };
export type FundInside = {
  eq: boolean; /** percent of the money in shares that can be read */ read: number; n: number; asOf: string | null; gone: Gone[]; /** funds whose file names no ISIN, so their stocks cannot be matched */ unmatched: number[];
  macro: MacroRow[]; top: TopRow[]; funds: MixRow[]; all: { sh: number; ot: number; no: number }; size: [string, number][]; boxes: [string, string, string][]; names: string[]; codes: number[]; C: Num[][]; weeks: number;
  ov: { a: number; b: number; pct: number; n: number }[]; like: { n: number; of: number } | null; trend: TrendCells | null;
};
export type EtfInside = {
  eq: boolean; asOf: string | null; gone: Gone[]; macro: MacroRow[]; top: TopRow[]; abroad: [string, string, [string, number][]][]; mix: [string, number][]; rows: MixRow[]; ov: { a: string; b: string; pct: number; n: number }[]; cos: number; files: [number, number];
};

export type KindSide = { w: Num; beta: Num; risk: Num; swing: Num; fall: Num; yrs: Num };
/** All my investments: the three kinds added up. Every part is in percent of everything the member has. */
export type Everything = {
  beta: Num; why: string | null; byValue: boolean; files: string | null; kinds: Partial<Record<"Shares" | "Mutual funds" | "ETFs", KindSide>>; made: [string, number, number, number, number][];
  each: { n: string; w: number; mix: [string, number][] | null; sz: [string, number][] | string | null; top: string }[]; none: string[]; sect: [string, number, number][]; sizes: [string, number, number][]; from: [string, number][];
  comp: { n: string; s: string; mac: string; size: string; pr: Num; lab: string | null; d: number; m: number; e: number; via: string }[]; gap: { n: string; v: number } | null; worst: Num;
};

export type PressRow = { s: string; iso: string; d: string; t: string; /** the outlet and its page */ o: string; u: string };
export type Has = { eq: boolean; mf: boolean; etf: boolean; all: boolean };
export type PageData = {
  db: Record<string, Co>; div: Record<string, { d: string; a: number; k: string }[]>; list: { eq: PageList["PF"]["eq"]; mf: Record<string, unknown>[]; etf: Record<string, unknown>[]; sx: PageList["PF"]["sx"]; acc: PageList["ACC"] };
  today: string; corr: { syms: string[]; m: number[][] }; st: Record<string, State>; limits: { eq?: Num; mf?: Num; etf?: Num }; n500: { sw: number; wf: number } | null;
  busy: boolean; live: boolean; priceDate: string | null; navDate: string | null; to: string | null; finYear: string | null; rev: number; at: string; asOf: string; note: string;
  news: { items: NewsItem[] } | null; tell: string | null; ind: Industry[]; groups: number; indWeek: string | null; ai: Record<string, unknown>; /** the lists this member has and the plan opens, from the server; null until it is known */ has: Has | null; /** which of the member's lists this answer carries; a list that is not here is never shown as empty and never saved */ loaded: Record<Kind, boolean>;
  /** press headlines of the past week that name a share on the list, one a company */ press: PressRow[]; wc: WcRow[]; wcn: number; wcDays: number; nid: string[]; inw: WcRow[]; watch: string[]; watchRows: WcRow[]; prism: boolean; prismWhy: string; ys: number[];
  eqr: { to: string | null; counted: number; left: string[]; v: RiskSide | null; e: RiskSide } | null; sprd: { v: SpreadSide | null; e: SpreadSide | null } | null;
  scr: { total: Num; why: string | null; of: number; biz: Num; r: { v: Num; I: [string, Num, Num]; sw: Num; wf: Num } | null } | null;
  tilt: [string, Num, string, string][]; leaders: { s: string; lead: string; leadName: string; group: string; d: string[]; a: number[]; b: number[] }[]; themes: Theme[];
  mfi: FundInside | null; mfr: FundRisk | null; mfs: Num; mfy: { v: Num; why?: string } | null; eti: EtfInside | null; etr: FundRisk | null; eto: { names: string[]; C: Num[][]; out: string[] } | null;
  all: Everything | null; odd: number;
};

/** A page with nothing known yet: every part waits. */
export const emptyData = (today: string): PageData => ({
  db: {}, div: {}, list: { eq: [], mf: [], etf: [], sx: [], acc: [] }, today, corr: { syms: [], m: [] }, st: {}, limits: {}, n500: null, busy: false, live: false, priceDate: null, navDate: null, to: null,
  finYear: null, rev: 0, at: "", asOf: "", note: "", news: null, tell: null, ind: [], groups: 0, indWeek: null, ai: {}, has: null, loaded: { eq: false, mf: false, etf: false }, press: [], wc: [], wcn: 0, wcDays: 90, nid: [], inw: [], watch: [], watchRows: [], prism: true, prismWhy: "",
  ys: [3, 1, 0, 0], eqr: null, sprd: null, scr: null, tilt: [], leaders: [], themes: [], mfi: null, mfr: null, mfs: null, mfy: null, eti: null, etr: null, eto: null, all: null, odd: 0,
});

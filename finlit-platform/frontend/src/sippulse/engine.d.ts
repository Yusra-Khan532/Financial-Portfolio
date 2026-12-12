// Task #550: types for ./engine.js (SIP Pulse, ported from the team's design pack FinLit-SIP-Pulse). The answer's shape: backend/finlit/sip_pulse.py.
export type SipCat = { id: string; n: string; g: "eq" | "hy" | "ps" | "debt"; t: string; v: (number | null)[]; combined: boolean[] };
export type SipFlows = {
  status: "ok"; source: string; sourcePage: string; sourceUrl: string | null; month: string; monthName: string; prevMonth: string | null; prevName: string | null;
  released: string | null; labels: string[]; short: string[]; long: string[]; equity: (number | null)[]; hybrid: (number | null)[]; aum: (number | null)[];
  net: (number | null)[]; folios: (number | null)[]; equityFolios: (number | null)[]; equityAum: (number | null)[]; cats: SipCat[]; combinedWhy: string;
  metrics: Record<string, number | string | string[] | null>; sip: { available: boolean; why: string; measures: string[] };
};
/** [name, size (crore), 1-year, 3-year, cost, largest fall, launch, index fund 0/1] */
export type SipTopFund = [string, number | null, number | null, number | null, number | null, number | null, string | null, number];
export type SipGroup = {
  s: string; plain: string; drivers: string; n: number; pas: number; aum: number | null; aumPas: number; r1: number | null; r3: number | null; r5: number | null;
  s3: number | null; f3: number | null; ter: number | null; hi: number | null; lo: number | null; new26: number; new25: number; top: SipTopFund[];
  rpf: number | null; need: number | null; topSh: number | null; pasSh: number | null; spread: number | null;
};
export type SipSectors = {
  status: "ok"; source: string; groups: SipGroup[]; year: number; retDate: string | null; aumAsOf: string | null; aumLabel: string | null; aumKind?: "month" | "quarter" | null; aumOther?: number;
  totals: { aum: number; n: number; groups: number; new26: number; best: string | null; worst: string | null; spread: number | null }; rules: string;
};
export type SipEmpty = { status: "empty"; reason: string };
export type SipPulseData = {
  status: "ok" | "empty"; flows: SipFlows | SipEmpty; sectors: SipSectors | SipEmpty; disclaimer: string; links: { sectorPulse: string; rotation: string };
};
export type SipPulseOptions = { navigate?: (to: string) => void; /** false: never start the guided tour by itself */ tour?: boolean };
export const NOTES: Record<string, [string, string]>;
/** Draws the page into `host`; destroy() removes it and every listener. */
export function mountSipPulse(host: HTMLElement, data: SipPulseData, opts?: SipPulseOptions): { destroy: () => void; startTour: () => void };

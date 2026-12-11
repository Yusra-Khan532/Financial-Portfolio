// Phase 2 pack 02 (task #632): Company size and My stocks on the Sector Rotation map (step 3, Map view). The contract of the additions to GET /api/rotation
// (backend/finlit/rotation_sets.py), the hooks that read them and the pure helpers the map uses: the words of each set, the stock map's axes, the dot sizes of a
// portfolio and the insight card. Every figure is the server's (the rotation engine's); nothing here is a method or a cut-off. Describes past prices; never advice.
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "./api";
import type { RotationMap, RotationRow } from "./rotation";
import type { Card } from "./pulsePack";

/** What "On the map" shows: the header's Show state (sectors, industries) or one of the two new sets. */
export type MapSet = "sectors" | "industries" | "size" | "list";
/** A list for My stocks: the portfolio (all accounts), a watchlist or a saved basket, as the server takes it. */
export type ListPick = { kind: "portfolio"; id: "all" } | { kind: "watchlist"; id: string } | { kind: "basket"; id: string };
export type SetRow = RotationRow & { symbol?: string; n?: number; weight_pct?: number | null };
export type LeftOff = { symbol: string; name: string; reason: string };
export type SetMap = Omit<RotationMap, "rows"> & {
  available?: boolean; status?: string; reason?: string; show: "size" | "list"; as_of?: string; rows: SetRow[]; counted?: number | null; unsized?: number;
  list?: { kind: ListPick["kind"]; id: string; name: string; companies: number; drawn: number; shown: number; left_off: LeftOff[] };
};
type Hidden = { available: false; status: string; reason?: string; show?: string };

const retry = (n: number, e: unknown) => !(e instanceof ApiError && e.status < 500) && n < 1;
export const pickKey = (p: ListPick) => `${p.kind}:${p.id}`;
export const pickFrom = (key: string): ListPick => {
  const i = key.indexOf(":"), kind = key.slice(0, i), id = key.slice(i + 1);
  return kind === "watchlist" || kind === "basket" ? { kind, id } : { kind: "portfolio", id: "all" };
};
const listQuery = (p: ListPick) => (p.kind === "portfolio" ? "portfolio=all" : `${p.kind}=${encodeURIComponent(p.id)}`);

/** The size rows; also the switch's own check: the "On the map" row appears only when this answers with rows (the p2_rotation_sets switch is on). */
export const useSizeSet = (enabled: boolean) => useQuery<SetMap | Hidden, ApiError>({
  queryKey: ["rotation", "p2", "size"], queryFn: () => apiGet<SetMap | Hidden>("/api/rotation?show=size"), enabled, staleTime: 5 * 60_000, retry,
});
/** One of the person's lists, worked out by the server from the stored stock rows when the map is opened. */
export const useListSet = (p: ListPick, enabled: boolean) => useQuery<SetMap | Hidden, ApiError>({
  queryKey: ["rotation", "p2", "list", pickKey(p)], queryFn: () => apiGet<SetMap | Hidden>(`/api/rotation?show=list&${listQuery(p)}`), enabled, staleTime: 60_000, retry,
});
export const isSet = (d: SetMap | Hidden | undefined | null): d is SetMap => !!d && d.available !== false && Array.isArray((d as SetMap).rows);

// ------------------------------------------------------------------------------------------------ words
export type SetWords = { title: string; sub: string; noun: string; plural: string; help: string; aria: string; note: string; dataLine: string };
/** The words of the map for a new set (the pack's README, word for word). `portfolio`: the dots are the person's holdings. */
export function setWords(set: "size" | "list", portfolio: boolean): SetWords {
  if (set === "size") return {
    title: "The map: where each company size stands", sub: "Each dot is a size group. Choose which boxes to show.", noun: "size group", plural: "size groups",
    help: "The map. Each dot is a group of companies of one size: Large, Mid, Small and Micro caps, the stocks Sector Pulse counts, each counted equally. Across: how far the group is ahead of or behind the average group over 6 months. Up: whether it has been gaining on the average group over the last month. Point at a dot for its figures; the buttons above the map hide or show each box.",
    aria: "Each dot is a size group: across, how it did against the average group over 6 months; up, over the last month",
    note: "Describes past prices of NSE stocks grouped by company size against the average group", dataLine: "NSE daily data, equal-weighted size groups, the same counted stocks as Sector Pulse.",
  };
  return {
    title: portfolio ? "The map: where each stock you hold stands" : "The map: where each stock in your list stands",
    sub: portfolio ? "Each dot is a stock you hold; bigger dots are larger holdings. Choose which boxes to show." : "Each dot is a stock. Choose which boxes to show.",
    noun: "stock", plural: "stocks",
    help: "The map. Each dot is one company" + (portfolio ? " you hold; a bigger dot is a larger share of your portfolio" : " in your list") + ". Across: how far its price is ahead of or behind the average group over 6 months. Up: whether it has been gaining on the average group over the last month. Point at a dot for its figures; the buttons above the map hide or show each box.",
    aria: "Each dot is a stock: across, how it did against the average group over 6 months; up, over the last month",
    note: portfolio ? "Describes past prices of the stocks in your portfolio against the average group" : "Describes past prices of the stocks in your list against the average group",
    dataLine: "NSE daily data.",
  };
}
/** The page note at the foot of the page while a new set is on the map. */
export const pageNote = (w: SetWords, asOf: string) => `${w.note}; not a forecast and not a recommendation to buy, sell or hold any security. ${w.dataLine} Data as of ${asOf}, after the close.`;

// ------------------------------------------------------------------------------------------------ the dots
/** A holding's dot: radius 3.5 + 0.42 x its % of the portfolio (7% about 6.4 px, 18% about 11 px). */
export const dotRadius = (pct: number | null | undefined) => 3.5 + 0.42 * Math.max(0, pct ?? 0);
const pct1 = (v: number) => `${Math.round(v * 10) / 10}%`.replace(/\.0%$/, "%");
/** The line under a dot's name in its tooltip. */
export function dotSub(r: SetRow, set: "size" | "list", portfolio: boolean): string {
  if (set === "size") return `${(r.n ?? r.stocks_counted ?? 0).toLocaleString("en-IN")} counted stocks`;
  return portfolio && r.weight_pct != null ? `${r.symbol ?? ""} · ${pct1(r.weight_pct)} of your portfolio` : r.symbol ?? "";
}

// ------------------------------------------------------------------------------------------------ the stock map's axes
export type Axes = { xm: number; ym: number; xTicks: number[]; yTicks: number[] };
const fitTo = (v: number, steps: number[]) => steps.find((s) => v <= s) ?? Math.ceil(v / 10) * 10;
const span = (m: number, step: number) => { const out: number[] = []; for (let v = -m; v <= m + 1e-9; v += step) out.push(Math.round(v * 100) / 100); return out; };
/** Stocks spread wider than groups: the range comes from the latest week (and from the paths when they are shown), with 6-8% headroom; a dot outside it sits on
 *  the edge. Round steps only: across ±25 (the live ticks ±25, ±15, ±5), else ±30 or ±40 in steps of 10; up and down ±7.5 in steps of 2.5, else ±10, ±15 or
 *  ±20 in steps of 5, else steps of 10. */
export function stockAxes(xs: number[], ys: number[]): Axes {
  const mx = Math.max(0, ...xs.map(Math.abs).filter(Number.isFinite)), my = Math.max(0, ...ys.map(Math.abs).filter(Number.isFinite));
  const xm = fitTo(mx * 1.06, [25, 30, 40]), ym = fitTo(my * 1.08, [7.5, 10, 15, 20]);
  const xTicks = xm === 25 ? [-25, -15, -5, 5, 15, 25] : span(xm, xm > 60 ? 20 : 10);
  const yTicks = span(ym, ym === 7.5 ? 2.5 : ym <= 20 ? 5 : 10);
  return { xm, ym, xTicks, yTicks };
}

// ------------------------------------------------------------------------------------------------ the card under the map
const sgn = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(Math.round(v * 10) / 10)}%`;
/** "Large caps are furthest ahead" / "ICICI Bank is furthest ahead": the dot furthest right at the latest week. */
export function setInsight(rows: SetRow[], set: "size" | "list", name: (r: SetRow) => string): Card[] {
  const lead = rows.filter((r) => r.strength_pts != null).sort((a, b) => b.strength_pts! - a.strength_pts!)[0];
  if (!lead) return [];
  const s = lead.strength_pts!, c = lead.change_pts ?? 0, ag = lead.corner === "ahead_gaining";
  const kind: Card["kind"] = ag ? "good" : lead.corner === "ahead_slowing" ? "watch" : "insight";
  return [{ kind, title: `${name(lead)} ${set === "size" ? "are" : "is"} furthest ahead`,
    text: `${sgn(s)} against the average group over 6 months, ${c >= 0 ? "and still gaining." + (ag ? " The clearest leader on the map." : "") : "but slowing last month."}` }];
}

/** The notes under a list's map: "30 of 41 shown" and the names left off. */
export function listNotes(m: SetMap, portfolio: boolean): string[] {
  const l = m.list;
  if (!l) return [];
  const out: string[] = [];
  if (l.drawn > l.shown) out.push(`${l.shown} of ${l.drawn} shown: the largest by ${portfolio ? "value held" : "market value"}.`);
  const by = new Map<string, LeftOff[]>();
  for (const x of l.left_off) by.set(x.reason, [...(by.get(x.reason) ?? []), x]);
  for (const [reason, xs] of by) {
    const names = xs.slice(0, 6).map((x) => x.name).join(", ") + (xs.length > 6 ? ` and ${xs.length - 6} more` : "");
    out.push(`${xs.length} left off: ${reason} (${names}).`);
  }
  return out;
}

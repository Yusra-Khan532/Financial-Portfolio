// Task #616 (pack 09): FII / DII flows on the dashboard. Pure functions over GET /api/flows (lib/flows): the latest session's two nets and their runs of
// buying or selling, the last 30 sessions as bars, totals that add up to exactly the bars shown, the chip's source and day, and the things to know.
// Amounts are ₹ crore as published; a session without a figure is shown as such, never estimated. Describes past flows; never advice.
import type { FlowDay, Flows, Side, Src, Streak } from "./flows";
import { flowsCard } from "./dashPack";
import type { Card } from "./pulsePack";
import { inr } from "./flowsMath";

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const dm = (iso: string) => `${+iso.slice(8, 10)} ${MON[+iso.slice(5, 7) - 1]}`;
/** "−₹456 Cr", "+₹1,39,278 Cr" (the pack's figures). */
export const cr = (v: number | null | undefined): string => (v == null ? "no figure" : inr(v, { sign: true }));

/** "2 days of selling", "3 days of buying", "1 day of buying"; "No run" for a flat or missing streak. */
export function runWords(s: Streak | null | undefined): string {
  if (!s || s.side === "flat" || !s.days) return "No run of buying or selling";
  return `${s.days} ${s.days === 1 ? "day" : "days"} of ${s.side}`;
}

/** The last `n` sessions, oldest first. */
export const lastN = (days: readonly FlowDay[], n = 30): FlowDay[] => days.slice(-n);
/** Totals of exactly the bars shown: each side's sum and the sessions it has a figure for (so the line under the chart adds up to the chart). */
export function totals(bars: readonly FlowDay[]): { fii: number | null; dii: number | null; fiiDays: number; diiDays: number } {
  const f = bars.filter((d) => d.fii?.net != null), g = bars.filter((d) => d.dii?.net != null);
  const sum = (xs: FlowDay[], k: "fii" | "dii") => Math.round(xs.reduce((a, d) => a + ((k === "fii" ? d.fii.net : d.dii?.net) as number), 0) * 100) / 100;
  return { fii: f.length ? sum(f, "fii") : null, dii: g.length ? sum(g, "dii") : null, fiiDays: f.length, diiDays: g.length };
}
/** The bar scale: the largest absolute net among the bars (at least 1). */
export const scale = (bars: readonly FlowDay[]): number => Math.max(1, ...bars.flatMap((d) => [Math.abs(d.fii?.net ?? 0), Math.abs(d.dii?.net ?? 0)]));

const SRC: Record<Src, string> = { nse: "NSE provisional", nsdl: "NSDL", manual: "Entered by FinLit" };
/** The chip: "NSE provisional · 4 Dec" (the latest session's FII figure's source and its day). */
export function chip(f: Pick<Flows, "latest"> | undefined): string | null {
  const l = f?.latest;
  if (!l) return null;
  return `${SRC[(l.fii as Side).src ?? "nse"] ?? "NSE provisional"} · ${dm(l.d)}`;
}

/** The hover readout of one session: "4 Dec · FII −₹456 Cr · DII +₹743 Cr". */
export const readout = (d: FlowDay): string => `${dm(d.d)} · FII ${cr(d.fii?.net)} · DII ${d.dii ? cr(d.dii.net) : "no figure"}`;

/** The things to know (at most two): who was the buyer over the sessions shown, and the latest run when it goes against that. */
export function things(f: Flows | undefined): Card[] {
  if (!f || !f.days.length) return [];
  const bars = lastN(f.days), t = totals(bars), out: Card[] = [];
  if (t.fii != null && t.dii != null) {
    const from = dm(bars[0].d), to = dm(bars[bars.length - 1].d);
    const who = t.fii > 0 && t.dii < 0 ? "Foreign money has been the buyer" : t.fii < 0 && t.dii > 0 ? "Indian institutions have been the buyers" : t.fii > 0 ? "Both sides have been buying" : "Both sides have been selling";
    out.push({ kind: "insight", title: who, text: `From ${from} to ${to} (${bars.length} sessions) foreign investors ${t.fii >= 0 ? "bought" : "sold"} a net ${inr(Math.abs(t.fii))} and domestic institutions ${t.dii >= 0 ? "bought" : "sold"} ${inr(Math.abs(t.dii))}.` });
  }
  const s = f.streaks.fii, last = bars.filter((d) => d.fii?.net != null);
  if (s && s.side !== "flat" && s.days >= 1 && t.fii != null && (s.side === "selling") === (t.fii > 0) && last.length >= s.days) {
    const run = last.slice(-s.days), diiAll = run.every((d) => (d.dii?.net ?? 0) !== 0) && run.every((d) => ((d.dii?.net ?? 0) > 0) === (s.side === "selling"));
    const n = s.days === 1 ? "The last session" : s.days === 2 ? "The last two days" : `The last ${s.days} sessions`;
    out.push({ kind: s.side === "selling" ? "watch" : "good", title: `${n} turned to foreign ${s.side}`,
      text: `FIIs ${s.side === "selling" ? "sold" : "bought"} ${run.map((d) => `${inr(Math.abs(d.fii.net as number))} on ${dm(d.d)}`).join(" and ")}${diiAll ? `; DIIs ${s.side === "selling" ? "bought" : "sold"} on ${s.days === 1 ? "that day" : s.days === 2 ? "both days" : "each of them"}` : ""}.` });
  } else {
    const c = flowsCard(f);   // the site's own card on a run of three or more sessions (lib/dashPack), when it says something the first card does not
    if (c && !out.some((x) => x.title === c.title)) out.push(c);
  }
  return out.slice(0, 2);
}

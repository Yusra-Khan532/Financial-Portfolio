// Task #660 (G4, the owner's approval of 29 Dec 2026): what each page's title card shows on its right side. Every figure is one the page (or the site)
// already reads; pure functions, tested. A figure is `undefined` while it loads (its room is kept) and `null` when there is none (it is left out).
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";
import { grp, inr } from "./flowsMath";
import { dateIN } from "./format";
import type { Flows } from "./flows";
import type { HeadFigure } from "../components/HeadFigures";

/** GET /api/screener/headline (public): counts over the listed companies the site's lists show. */
export type Headline = { listed: number; main: number | null; sme: number | null; prismFull: number; prismProvisional: number; prismAsOf: string | null };
export const useHeadline = (enabled: boolean) => useQuery<Headline, ApiError>({ queryKey: ["screener-headline"], queryFn: () => apiGet<Headline>("/api/screener/headline"), staleTime: 3_600_000, retry: 1, enabled });

type Q<T> = { data?: T; isError?: boolean };
/** A count from a query: undefined while it loads, null when it failed or has no such figure. */
export const count = <T,>(q: Q<T>, pick: (d: T) => number | null | undefined): string | null | undefined => {
  if (!q.data) return q.isError ? null : undefined;
  const v = pick(q.data);
  return v == null || !Number.isFinite(v) ? null : grp(v, 0);
};
const updown = (v: number | null | undefined): HeadFigure["tone"] => (v == null || v === 0 ? undefined : v > 0 ? "up" : "down");
const dm = (iso: string) => dateIN(iso, { day: "numeric", month: "short" });

export function screenerFigures(q: Q<Headline>): HeadFigure[] {
  return [{ label: "Listed companies", value: count(q, (d) => d.listed) }, { label: "Prism Fundamental, full", value: count(q, (d) => d.prismFull) }, { label: "Prism Fundamental, provisional", value: count(q, (d) => d.prismProvisional) }];
}
/** One count of listed companies for the whole site (task #660, C7): the screener's, which leaves out a listing that no longer trades. */
export function companiesFigures(q: Q<Headline>): HeadFigure[] {
  return [{ label: "Companies listed", value: count(q, (d) => d.listed) }, { label: "Main board", value: count(q, (d) => d.main) }, { label: "SME", value: count(q, (d) => d.sme) }];
}
export function prismFigures(q: Q<Headline>): HeadFigure[] {
  return [{ label: "Companies scored", value: count(q, (d) => (d.prismFull + d.prismProvisional) || null) }, { label: "Newest score", value: q.data ? (q.data.prismAsOf ? dateIN(q.data.prismAsOf) : null) : q.isError ? null : undefined }];
}
export function flowFigures(q: Q<Flows>): HeadFigure[] {
  const l = q.data?.latest, none = q.data || q.isError ? null : undefined;
  const at = l ? `, ${dm(l.d)}` : "", v = (n: number | null | undefined) => (l && n != null ? inr(n, { sign: true }) : none);
  return [{ label: "FII" + at, value: v(l?.fii?.net), tone: updown(l?.fii?.net) }, { label: "DII" + at, value: v(l?.dii?.net), tone: updown(l?.dii?.net) },
    { label: "Both together", value: v(l?.combinedNet), tone: updown(l?.combinedNet) }];
}
type SipFlows = { status?: string; short?: string[]; equity?: (number | null)[]; equityAum?: (number | null)[]; folios?: (number | null)[] };
export function sipFigures(q: Q<{ flows?: unknown }>): HeadFigure[] {
  const f = q.data?.flows as SipFlows | undefined, none = q.data || q.isError ? null : undefined;
  const last = (a?: (number | null)[]) => (a?.length ? a[a.length - 1] : null) ?? null, mon = f?.short?.length ? f.short[f.short.length - 1] : "";
  const e = last(f?.equity), a = last(f?.equityAum), n = last(f?.folios);
  return [{ label: "Into equity funds" + (mon ? `, ${mon}` : ""), value: e == null ? none : inr(e) }, { label: "Equity fund assets", value: a == null ? none : `₹${grp(a / 1e5, 2)} L Cr` },
    { label: "Folios, all funds", value: n == null ? none : `${grp(n / 1e7, 2)} Cr` }];
}
type Card = { key: string; value: number | null; unit: string; period: string };
export function macroFigures(q: Q<{ cards: Card[] }>): HeadFigure[] {
  const c = (k: string) => q.data?.cards.find((x) => x.key === k), none = q.data || q.isError ? null : undefined;
  const one = (k: string, name: string): HeadFigure => {
    const x = c(k);
    return { label: x ? `${name}, ${k === "repo" ? x.period.toLowerCase() : x.period.replace(/ \(.*$/, "")}` : name, title: x ? x.period : undefined, value: x?.value == null ? none : `${x.value < 0 ? "−" : ""}${grp(x.value, 2)}%` };
  };
  return [one("cpi", "Inflation"), one("gdp", "GDP growth"), one("repo", "Repo rate")];
}
export function etfFigures(q: Q<{ universe: number; groups: { key: string; count: number }[] }>): HeadFigure[] {
  const g = (k: string) => count(q, (d) => d.groups.find((x) => x.key === k)?.count);
  return [{ label: "ETFs listed", value: count(q, (d) => d.universe) }, { label: "Gold", value: g("gold") }, { label: "Silver", value: g("silver") }, { label: "Equity", value: g("equity") }];
}
export function dealFigures(q: Q<{ totals: { trades: number; buyCr: number; sellCr: number }; period: { days: number } }>): HeadFigure[] {
  const t = q.data?.totals, none = q.data || q.isError ? null : undefined;
  return [{ label: q.data ? `Deals, last ${q.data.period.days} days` : "Deals, last 7 days", value: t ? grp(t.trades, 0) : none }, { label: "Bought", value: t ? inr(t.buyCr) : none }, { label: "Sold", value: t ? inr(t.sellCr) : none }];
}
/** The three largest share markets by value (the US, China and Japan), each by its main index: the day's move and its day. */
const WORLD: [string, string][] = [["sp500", "S&P 500"], ["shanghai", "Shanghai"], ["nikkei", "Nikkei 225"]];
export function worldFigures(q: Q<{ rows: { key: string; last: number | null; d1: number | null; asOf: string | null }[] }>): HeadFigure[] {
  return WORLD.map(([k, name]) => {
    const r = q.data?.rows.find((x) => x.key === k), ok = r?.last != null && r.d1 != null;
    return { label: r?.asOf ? `${name}, ${dm(r.asOf)}` : name, value: ok ? `${r.d1! > 0 ? "+" : r.d1! < 0 ? "−" : ""}${grp(r.d1!, 2)}%` : q.data || q.isError ? null : undefined, tone: updown(r?.d1) };
  });
}

import type { Financials, Ratios, Summary } from "../lib/api";
import { revenueForRatios, totalOnly } from "./sanityNotes789";   // task #789: a negative revenue gives no growth rate

export const PILLAR_COLOR: Record<string, string> = { quality: "--p-quality", growth: "--p-growth", profitability: "--p-profit", balance: "--p-balance", technical: "--p-tech" };
export const PILLAR_ICON: Record<string, string> = { quality: "quality", growth: "growth", profitability: "profit", balance: "balance", technical: "tech" };

export const metric = (s: Summary, key: string) => s.keyMetrics.find((m) => m.key === key);
export const ratio = (r: Ratios | undefined, key: string) => r?.latest[key];

/** Growth of the latest value over the one `lag` periods earlier (1 = the previous year for yearly data; quarters go by their dates: growthOn).
 *  Positions count, not values: a missing period is not skipped over. Not meaningful (null) when the earlier figure is zero or negative. */
export function yoy(series: (number | null)[], lag = 1): number | null {
  const a = series[series.length - 1], b = series[series.length - 1 - lag];
  if (a == null || b == null || b <= 0) return null;
  return (a / b - 1) * 100;
}

/** Growth of the latest value over the one in column `at` (lib/quarterBack.ts); null when there is no such column. */
export const growthOn = (series: (number | null)[], at: number): number | null => (at < 0 ? null : yoy(series, series.length - 1 - at));

export function finTiles(f: Financials) {
  const pl = f.yearly.pl, cf = f.yearly.cf, fy = pl.periods[pl.periods.length - 1];
  const rev = pl.rows.revenue || [], np = pl.rows.net_profit || [], op = cf.rows.operating || [];
  const margin = rev.map((r, i) => (r && r > 0 && np[i] != null ? ((np[i] as number) / r) * 100 : null));   // task #789: no margin over a negative revenue
  const last = <T,>(a: T[]) => a[a.length - 1];
  const ti = pl.rows.total_income || [], only = totalOnly(pl).has(fy);   // task #944: the latest year's total income under its own name
  return [
    { k: only ? "Total income" : "Revenue", fy, value: last(only ? ti : rev), unit: "cr" as const, delta: yoy(only ? ti : revenueForRatios(rev)), series: only ? ti : rev, color: "--c1", icon: "rupee", suffix: "%" },
    { k: "Net profit", fy, value: last(np), unit: "cr" as const, delta: yoy(np), series: np, color: "--c1", icon: "growth", suffix: "%" },
    { k: "Operating cash", fy: cf.periods[cf.periods.length - 1], value: last(op), unit: "cr" as const, delta: yoy(op), series: op, color: "--c1", icon: "wallet", suffix: "%" },
    { k: "Net margin", fy, value: last(margin), unit: "pct" as const, delta: margin.length > 1 && last(margin) != null && margin[margin.length - 2] != null ? (last(margin) as number) - (margin[margin.length - 2] as number) : null, series: margin, color: "--c1", icon: "percent", suffix: " pts" },
  ];
}

// buckets() (Size, Style, Income, Sector, Macro sector, Momentum) went with Gold insights, the section that drew them (developer file 41).

export function ownershipSlices(latest: { key: string; value: number | null }[]) {
  const col: Record<string, string> = { promoters: "--c1", fii: "--c2", dii: "--c3", public: "--c4", government: "--c5", others: "--faint" };
  return latest.filter((l) => l.value != null).map((l) => ({ v: l.value as number, color: col[l.key] || "--faint" }));
}
export const OWN_COLOR: Record<string, string> = { promoters: "--c1", fii: "--c2", dii: "--c3", public: "--c4", government: "--c5", others: "--faint" };

export function saveFile(name: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a"); a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}



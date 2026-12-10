// Global Desk Part 1 (docs/WORLD.md): the world-market rows of GET /api/global-markets, as every screen that shows them reads them (the Dashboard's
// Global markets card, Markets today's World markets tiles and the Live strip's fallback tiles). Each row with a figure names its source, its delay
// ("End of day", "Delayed 15 min") and the date of its figure; a row whose data is missing has no figure and says why.
// Small on purpose: Markets today imports it without the dashboard card's globe and map data. Describes; never advises.
import { MINUS, nf, dateFormat } from "./format";
import { afterDot } from "./dots";

export type WorldRow = {
  key: string; label: string; group: string; unit: string; last: number | null; asOf: string | null; d1: number | null;
  /** the source's short name ("Federal Reserve (H.15)", "FBIL"), its register id and full name; null on a row with no figure */
  source?: string | null; sourceId?: string | null; sourceName?: string | null;
  /** how late the figure is by design ("End of day", "Delayed 15 min") and the date (or time) it is for */
  delay?: string | null; as_of?: string | null;
  /** why the row has no figure; and where its figures show live (index levels: the Live strip on Markets today) */
  why?: string | null; live?: string | null;
};

const day = (iso: string | null | undefined) => iso ? dateFormat({ day: "numeric", month: "short" }).format(new Date(iso.slice(0, 10) + "T00:00:00")) : "";

/** "Federal Reserve (H.15) · End of day · as of 4 Dec"; empty on a row with no figure. */
export function sourceLine(r: Pick<WorldRow, "source" | "delay" | "as_of" | "asOf" | "last">): string {
  if (r.last == null || !r.source) return "";
  const when = r.as_of ?? r.asOf;
  return [r.source, r.delay, when ? `as of ${day(when)}` : ""].filter(Boolean).map(afterDot).join(" · ");
}

/** A row's figure in its unit: ₹93.04, 4.12%, $1.0842 (a dollar rate to 4 decimals), $63.10 (a price per barrel), 921.40p (a fund in pence), 120.35 (an index). */
export function level(r: Pick<WorldRow, "last" | "unit">): string {
  if (r.last == null) return MINUS;
  if (r.unit === "₹") return `₹${nf(r.last, 2)}`;
  if (r.unit === "%") return `${nf(r.last, 2)}%`;
  if (r.unit === "US$") return `$${nf(r.last, 4)}`;
  if (r.unit.startsWith("US$")) return `$${nf(r.last, 2)}`;
  if (r.unit === "GBX") return `${nf(r.last, 2)}p`;      // a fund that tracks the FTSE 100, priced in pence
  if (r.unit === "GBP") return `£${nf(r.last, 2)}`;
  return nf(r.last, 2);
}

/** The rows with a figure first (in the answer's order), then the rows without one, grouped by their reason (one line per reason, not per row). */
export function splitRows<R extends WorldRow>(rows: R[]): { shown: R[]; dashes: { why: string; rows: R[]; live: string | null }[] } {
  const shown = rows.filter((r) => r.last != null), out = new Map<string, R[]>();
  for (const r of rows) {
    if (r.last != null) continue;
    const why = r.why || "No figure from the source yet.";
    out.set(why, [...(out.get(why) ?? []), r]);
  }
  return { shown, dashes: [...out].map(([why, rs]) => ({ why, rows: rs, live: rs.find((r) => r.live)?.live ?? null })) };
}

/** "S&P 500, Nasdaq Composite and Dow Jones" */
export const names = (rows: { label: string }[]) => rows.map((r) => r.label).join(", ").replace(/, ([^,]*)$/, " and $1");

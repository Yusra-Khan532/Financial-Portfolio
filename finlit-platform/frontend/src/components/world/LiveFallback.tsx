// The widget layer's fallback tiles (Part 25, docs/WORLD.md): when a live widget is blocked, fails, is slow or is paused, LiveWidget shows one of
// these instead, built from FinLit's own data the page already reads, with its as-of date and the one-line reason.
//   MarketsFallback   the world-market rows of GET /api/global-markets (the register's fallback keys for that widget, or all of them)
//   CalendarFallback  India's latest official releases from GET /api/macro (CPI, WPI, GDP, IIP, unemployment, the repo rate) with their dates
// Describes; never advises.
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { apiGet } from "../../lib/api";
import { useMacro } from "../../lib/macro";
import { MINUS, fmtDate, nf } from "../../lib/format";
import { level, names, sourceLine, splitRows, type WorldRow } from "../../lib/worldRows";

type GmRow = WorldRow;   // Part 1: each row names its source, delay and as-of date (lib/worldRows.ts)
type Gm = { rows: GmRow[]; sources?: string; builtAt?: string };
/** The same query (and cache) as the page's own world-markets tiles. */
export const useGlobalMarkets = () => useQuery<Gm>({ queryKey: ["global-markets"], queryFn: () => apiGet<Gm>("/api/global-markets"), staleTime: 300_000, retry: 1 });

const sgn = (v: number | null | undefined, unit = "%") => (v == null ? "—" : (v > 0 ? "+" : v < 0 ? MINUS : "") + nf(Math.abs(v), 2) + unit);
const tone = (v: number | null | undefined) => (v == null || v === 0 ? "" : v > 0 ? " up" : " dn");
const newest = (ds: (string | null | undefined)[]) => ds.filter(Boolean).sort().pop() ?? null;
const Why = ({ why, asOf }: { why: string; asOf: string | null }) => (
  <p className="lw-why"><b>Live widget not shown:</b> {why}. FinLit's own figures are shown instead{asOf ? `, as of ${fmtDate(asOf, { year: false })}` : ""}.</p>
);

export function MarketsFallback({ why, keys = [], row = false }: { why: string; keys?: string[]; /** one sideways row (the Live strip's place), not a grid */ row?: boolean }) {
  const q = useGlobalMarkets();
  const all = q.data?.rows ?? [];
  const rows = keys.length ? keys.map((k) => all.find((r) => r.key === k)).filter((r): r is GmRow => !!r) : all;
  const asOf = newest(rows.map((r) => r.asOf));
  const { shown, dashes } = splitRows(rows);   // Part 1: tiles for the rows with a figure; one line per reason for the rest
  return (
    <div className="lw-fb" data-testid="lw-fallback">
      <Why why={why} asOf={asOf} />
      {q.isLoading ? <p className="lw-msg" role="status">Loading FinLit's world market figures…</p>
        : !rows.length ? <p className="lw-msg">FinLit's own world market figures are not available right now either.</p>
        : shown.length > 0 && <div className={"lw-tiles" + (row ? " lw-row" : "")} role="list" aria-label="World markets, FinLit's own figures">
            {shown.map((r) => <div role="listitem" key={r.key} className="lw-tile" data-key={r.key}>
              <small>{r.label}</small>
              <b className="num">{level(r)}</b>
              <span className={"num" + tone(r.d1)}>{r.unit === "%" ? sgn(r.d1, " pts") : sgn(r.d1)}</span>
              <small className="lw-src" title={r.sourceName ?? undefined}>{sourceLine(r)}</small>
            </div>)}
          </div>}
      {dashes.map((g) => <p key={g.why} className="lw-msg lw-dash" data-keys={g.rows.map((r) => r.key).join(" ")}><b>{MINUS} {names(g.rows)}:</b> {g.why}</p>)}
      {q.data?.sources && <p className="lw-note">Sources: {q.data.sources}. End-of-day figures, not live prices.</p>}
    </div>
  );
}

const KEYS = ["cpi", "wpi", "gdp", "iip", "unemployment", "repo"];
const val = (v: number, unit: string) => (unit === "%" ? `${nf(v, 2)}%` : unit === "₹" ? `₹${nf(v, 2)}` : `${nf(v, 2)} ${unit}`);
export function CalendarFallback({ why }: { why: string }) {
  const q = useMacro();
  const cards = KEYS.map((k) => q.data?.cards?.find((c) => c.key === k)).filter((c): c is NonNullable<typeof c> => !!c);
  const asOf = newest(cards.map((c) => c.date));
  return (
    <div className="lw-fb" data-testid="lw-fallback">
      <Why why={why} asOf={asOf} />
      {q.isLoading ? <p className="lw-msg" role="status">Loading India's latest releases…</p>
        : !cards.length ? <p className="lw-msg">India's latest releases are not available right now either. <Link to="/macro">India macro</Link></p>
        : <>
            <p className="lw-msg">India's latest official releases, from FinLit's India macro page:</p>
            <div className="lw-tiles" role="list" aria-label="India's latest releases">
              {cards.map((c) => <div role="listitem" key={c.key} className="lw-tile">
                <small>{c.label}</small><b className="num">{val(c.value, c.unit)}</b><small>{c.period}</small><small>{c.source}</small>
              </div>)}
            </div>
            <p className="lw-note"><Link to="/macro">Every series on India macro</Link></p>
          </>}
    </div>
  );
}

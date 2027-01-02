import { useState } from "react";
import { ProviderMark } from "../../components/ProviderMark";   // task #923
import type { Ownership } from "../../lib/api";
import { CMP_OPTIONS, movesFor, seriesFromOwnership, seriesFromTable, slicesAt, type OwnInsights, type OwnSeries } from "../../lib/ownView";
import { ownershipYears, parsePeriod, selectionInfo } from "../../lib/ownershipYears";
import { SectionHead } from "../Sections";
import { TabGroup } from "../../components/TabGroup";
import { OwnershipYearPicker } from "../OwnershipYearPicker";
import { OwnCharts } from "./OwnCharts";
import { OwnFacts } from "./OwnFacts";
import { OwnInsightCards } from "./OwnInsightCards";
import { OwnMoves } from "./OwnMoves";
import { OwnersToday } from "./OwnersToday";
import { OwnDeals } from "./OwnDeals";
import { OwnInsider } from "./OwnInsider";

const HEAD = { id: "ownership", no: "Ownership", icon: "pie", tier: "basic" as const };

/** The series the section draws: the stored shareholding (every filing the provider has, so every year is selectable), else the insights' own 21 filings. */
export function seriesOf(o?: Ownership, ins?: OwnInsights): OwnSeries | null {
  if (o?.latest?.length && o.periods.length) return seriesFromOwnership(o);
  if (ins?.available && ins.table?.length) return seriesFromTable(ins.table);
  return null;
}

/** Section 10. `ins` is the stored ownership insights (never the premium endpoint); `insWhy` is the reason when they cannot be had. `symbol` (the
 *  report's share) adds the tab "Bulk & block deals": NSE's deals in the share, dots on its price chart (the Block and Bulk Deals page, /markets/block-bulk-deals, has every share; tasks #727, #751). */
export function OwnershipSection({ o, ins, insWhy, symbol, name }: { o?: Ownership; ins?: OwnInsights; insWhy?: string | null; symbol?: string; name?: string }) {
  const [pick, setPick] = useState<number | null>(null);
  const [q, setQ] = useState(CMP_OPTIONS[1].q);
  const series = seriesOf(o, ins);
  if (!series) {
    if (!o) return <section className="block"><SectionHead {...HEAD} /><div className="skeleton" style={{ height: 260 }} /></section>;
    return <section className="block"><SectionHead {...HEAD} /><p className="faint">Shareholding data for this company has not been loaded yet.</p></section>;
  }
  const periods = series.periods, latest = periods.length - 1;
  const idx = pick != null && pick <= latest ? pick : latest;
  const years = ownershipYears(periods), info = selectionInfo(periods, idx);
  const moves = movesFor(series, idx, q, ins?.facts, latest);
  const when = periods[idx], isLatest = idx === latest;
  const stale = !!ins?.as_of && ins.as_of !== periods[latest];
  const cur = parsePeriod(when);
  return (
    <section className="block ow">
      <SectionHead {...HEAD} sub={`Shareholding pattern, ${periods[latest]}`} />
      <ProviderMark mark={o?.provider} />{/* task #923: a shareholding filing due and not in FinLit's data after the feed ended */}
      {years.length > 0 && (
        <OwnershipYearPicker years={years.map((y) => y.year)} selected={cur?.year ?? null} onPick={(y) => { const f = years.find((z) => z.year === y); if (f) setPick(f.index); }}
          cap={{ now: when, then: moves.from === when ? null : moves.from, basis: "chosen comparison", isLatest, year: info.year, isYearLatest: info.isYearLatest, yearLatest: info.yearLatest }} />
      )}
      {/* Task #216 (README 3.12): "Owners today" and "Who bought and who sold" come first, on their own; then one tab group: What changed · Pattern over
          time · Filing facts & top holders. */}
      <div className="ow-row">
        <OwnersToday slices={slicesAt(series, idx)} when={when} isLatest={isLatest} />
        <OwnMoves moves={moves} q={q} sel={idx} onQ={setQ} />
      </div>
      <TabGroup label="Ownership" views={[
        { key: "changed", label: "What changed", content: <OwnInsightCards ins={ins} why={insWhy} stale={stale} /> },
        { key: "pattern", label: "Pattern over time", content: <OwnCharts series={series} /> },
        { key: "facts", label: "Filing facts & top holders", content: <OwnFacts ins={stale ? undefined : ins} /> },
        ...(symbol ? [{ key: "deals", label: "Bulk & block deals", content: <OwnDeals symbol={symbol} name={name} /> }] : []),
        ...(symbol ? [{ key: "insider", label: "Insider & SAST trades", content: <OwnInsider symbol={symbol} name={name} /> }] : []),   // task #842 (FinLit AI A10)
      ]} />
      <p className="ow-foot">pts = percentage points of the company. From quarterly shareholding filings. Information only, not advice.</p>
    </section>
  );
}

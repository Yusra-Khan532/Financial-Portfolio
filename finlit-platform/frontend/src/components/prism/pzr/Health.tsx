// Peer and benchmark panel, and the notes at the end of the report: review notes, the data checks recorded while loading and how to read it.
import { useState, type ReactNode } from "react";
import { PzHead } from "./Shell";
import { dateIN, nf } from "../../../lib/format";
import { isRated, providerWords, type BenchmarkDetail, type PrismReport } from "../../../lib/prism";
import { peerRows, type PeerRow } from "../../../lib/prismReport";
import { ChartTable, ShowTable } from "../PrismCharts";
import { usePrismPrivate } from "../../../lib/prismPrivate";
import { useSeesPrivate } from "./NotListed";
import { NoteDot } from "../../DotNote";

/** A section that opens and closes; its content stays in the page so a printout always includes it. */
/** The engine's benchmark note in plain words for members (task #293, fix 8). The engine's status "No peer calculation required, or industry
 *  universe unavailable or exceeds the on-demand limit" is an internal state, not a sentence for members; the medians note is a sentence and stays;
 *  any other engine note is not shown. Exported for the tests. */
export function benchmarkNote(note: string | null | undefined): string | null {
  if (!note) return null;
  if (/no peer calculation required|industry universe unavailable|on-demand limit/i.test(note)) return "The sector benchmarks above come from the data provider; FinLit did not work out its own peer average for this company.";
  if (/^Medians use /.test(note)) return note.replace(/\bthe FinEdge\b/g, "the data provider's");   // task #726 (change 3): the provider named one way
  return null;
}

export function Collapse({ title, count, children, defaultOpen = false, id }: { title: string; count?: number; children: ReactNode; defaultOpen?: boolean; id: string }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className={"pzr-col" + (open ? " open" : "")}>
      <h3><button type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}><span>{title}{count != null && <small> ({count})</small>}</span><i className="pzr-chev" aria-hidden="true" /></button></h3>
      <div id={id} className="pzr-col-b" hidden={!open}>{children}</div>
    </div>
  );
}

/* ---- benchmark words (scope and provider disclosed) */
const RATIO: Record<string, string> = { pe: "P/E", pb: "P/B", ev_ebitda: "EV/EBITDA" };
export function benchmarkLine(key: string, b: BenchmarkDetail) {
  const ratio = RATIO[key.replace(/^(industry_median_|own_5y_median_)/, "")] || key;
  const scope = b.scope === "sector" ? "Sector" : b.scope === "own history" ? "Own five-year" : "Industry";
  const what = `${scope} ${ratio} ${b.method === "reported benchmark" ? "benchmark" : "median"}`;
  const value = b.value == null ? "not available" : `${nf(b.value, 2)}×`;
  const cover = b.positiveCount != null && b.universeCount != null ? ` From ${b.positiveCount} positive multiples; ${b.observedCount ?? "—"} of ${b.universeCount} peer records available${b.partial ? " (partial coverage, not a complete peer-group median)" : ""}.` : "";
  if (b.value == null && b.method === "set aside") return { what, value, src: `${PROVIDER}'s figure, set aside because it looks out of line.`, more: "" };   // 25 Dec 2026
  const extra = b.scope === "sector" ? " The data source does not state its statement basis, valuation date or aggregation method." : "";
  // task #726 (change 3): the provider is named the way the rest of the report names it, "the data provider"
  return { what, value, src: `${PROVIDER}${b.method ? `, ${b.method}` : ""}${b.asOf ? `, as of ${dateIN(b.asOf)}` : ""}.`, more: cover + extra };
}
/** How the report names the source of its benchmarks (task #726, change 3): never the vendor's own name. */
export const PROVIDER = "the data provider";
/** The pack's sentence when the three benchmarks share the provider's reported sector figures and FinLit did not work out its own peer average. */
export const SECTOR_SOURCE_ONCE = "The sector benchmarks above are the data provider's reported figures; the provider does not state their statement basis, valuation date or aggregation method. FinLit did not work out its own peer average for this company.";

/** Task #726 (change 5): the source note said once. When every benchmark card would repeat the same source note, it is left out of the cards and
 *  said once, under them (behind a grey dot, change 13); `common` is that one note, `perCard` false. Different notes stay on their own cards. */
export function benchmarkSources(rows: PeerRow[], note: string | null | undefined): { common: string | null; perCard: boolean } {
  const lines = rows.filter((r) => r.detail).map((r) => benchmarkLine(`industry_median_${r.key}`, r.detail!));
  const texts = lines.map((l) => `Source: ${l.src}${l.more}`);
  const bn = benchmarkNote(note);
  const same = texts.length > 1 && texts.every((t) => t === texts[0]);
  if (!same) return { common: bn, perCard: true };
  const sector = rows.every((r) => !r.detail || (r.detail.scope === "sector" && r.detail.method === "reported benchmark" && !r.detail.asOf));
  if (sector && bn && /did not work out its own peer average/.test(bn)) return { common: SECTOR_SOURCE_ONCE, perCard: false };
  return { common: `${texts[0].replace(/^Source: /, "Source of the benchmarks above: ")}${bn ? ` ${bn}` : ""}`, perCard: false };
}

function PeerBlock({ row, source = true }: { row: PeerRow; source?: boolean }) {
  const max = Math.max(row.company ?? 0, row.benchmark ?? 0, row.own ?? 0) * 1.12 || 1;
  const pos = (v: number) => `${Math.max(0, Math.min(100, (v / max) * 100))}%`;
  const diff = row.company != null && row.benchmark ? ((row.company - row.benchmark) / row.benchmark) * 100 : null;
  const l = row.detail ? benchmarkLine(`industry_median_${row.key}`, row.detail) : null;
  const sentence = row.company != null && row.benchmark != null
    ? `${row.label}: the company is at ${nf(row.company, 2)}× against a benchmark of ${nf(row.benchmark, 2)}×, ${nf(Math.abs(diff ?? 0), 0)}% ${diff != null && diff < 0 ? "below" : "above"} it.`
    : `${row.label}: ${row.company != null ? `the company is at ${nf(row.company, 2)}×; no benchmark is available.` : `benchmark ${nf(row.benchmark!, 2)}×; no company multiple is available.`}`;
  return (
    <li className="pzr-peer">
      <div className="pzr-peer-h"><b>{row.label}</b><span>{diff == null ? "" : `${nf(Math.abs(diff), 0)}% ${diff < 0 ? "below" : "above"} the benchmark`}</span></div>
      <div className="pzr-peer-bars" role="img" aria-label={sentence} style={{ "--bm": row.benchmark == null ? 0 : Math.min(1, row.benchmark / max) } as React.CSSProperties}>
        {([["Company", row.company, "co"], ["Benchmark", row.benchmark, "bm"], ["Own 5-year median", row.own, "own"]] as const).filter(([, v]) => v != null).map(([n, v, c]) => (
          <div key={n} className={"pzr-peer-r " + c}><span>{n}</span><i><b style={{ width: pos(v!) }} /></i><em>{nf(v!, 2)}×</em></div>
        ))}
        {row.benchmark != null && <u aria-hidden="true" />}
      </div>
      {l ? <p className="pzr-small"><b>{l.what} {l.value}.</b>{source ? <> Source: {l.src}{l.more}</> : null}</p> : <p className="pzr-small">No verified benchmark for this multiple; the model uses a group estimate where it needs one.</p>}
    </li>
  );
}

/** 04's own-history note, behind a grey dot after the title (task #726, change 13). */
export const OWN_HISTORY_NOTE = "Own-history comparisons use the company's own multiples over up to five years; the comparison behind each valuation factor is listed with the factor.";

/** 25 Dec 2026: the same ratio can carry two figures on the two reports (Reliance P/B 1.47 here, 1.76 there), so the reader is told why, once. */
export const TWO_FIGURES_NOTE = "Here P/E uses net profit as reported, one-off gains and losses included. P/B counts all of the group's equity, including the part of its subsidiaries that other shareholders own. EV/EBITDA leaves other income out. The company report sets large one-offs aside, uses only the equity that belongs to the company's own shareholders, and counts other income.";

export function Peers({ report }: { report: PrismReport }) {
  const rows = peerRows(report), [table, setTable] = useState(false);
  const extra = Object.entries(report.benchmark?.metrics || {}).filter(([k]) => !rows.some((r) => k === `industry_median_${r.key}`));
  const src = benchmarkSources(rows, report.benchmark?.note);
  // task #726 (changes 5 and 13): the source note once, and the two long grey notes as grey dots after the title; "Show as table" at the end of the
  // description line (it was stranded on a row of its own under the notes)
  return (
    <section className="pzr-sec pzs" id="valuation" aria-labelledby="pzr-h-peer">
      <PzHead no="04" id="pzr-h-peer" title="Valuation against the benchmark"
        after={<>{src.common && <NoteDot label="Notes: the benchmarks"><p>{src.common}</p></NoteDot>}<NoteDot label="Notes: own-history comparisons"><p>{OWN_HISTORY_NOTE}</p></NoteDot></>}
        desc={<>Price multiples of the company next to the benchmark used in the Valuation part. The line marks the benchmark.{rows.length > 0 && <> · <ShowTable on={table} set={setTable} /></>}</>} />
      {rows.length ? <ul className="pzr-peers">{rows.map((r) => <PeerBlock key={r.key} row={r} source={src.perCard} />)}</ul>
        : <p className="pzr-empty">No verified industry or sector valuation benchmarks were available; the valuation factors that need one use group estimates.</p>}
      {extra.length > 0 && <ul className="pzr-bm">{extra.map(([k, b]) => { const l = benchmarkLine(k, b); return <li key={k}><b>{l.what} {l.value}</b><span className="pzr-small">Source: {l.src}{l.more}</span></li>; })}</ul>}
      {rows.length > 0 && <p className="pzr-small pzd-two">The company report can show a slightly different P/E, P/B or EV/EBITDA. <NoteDot title="Why two figures" label="Why the two reports can differ"><p>{TWO_FIGURES_NOTE}</p></NoteDot></p>}
      {rows.length > 0 && table && <ChartTable caption="Company multiple, benchmark and own five-year median" head={["Multiple", "Company", "Benchmark", "Own 5-year median"]} rows={rows.map((r) => [r.label, r.company == null ? "—" : `${nf(r.company, 2)}×`, r.benchmark == null ? "—" : `${nf(r.benchmark, 2)}×`, r.own == null ? "—" : `${nf(r.own, 2)}×`])} />}
    </section>
  );
}

/** How to read the report, in words: what the score, the labels and the readings mean. The method itself stays on the server. */
export const HOW_TO_READ = [
  "The score runs from 0 to 100. Labels, best to worst: Strong, Healthy, Average, Weak, Poor.",
  "Each part reads its factors against the company's peer group (the data provider FinEdge's list of similar companies). Higher is better for all four; a high Safety index means lower risk.",
  "Each factor's reading runs from Very strong to Very weak.",
  "Not rated: too much of the data is missing, or there is too little income history. Provisional: part of the data is missing, and the label is held back.",
  "A missing input may be estimated from industry figures. Estimates are always marked and never shown as strengths or concerns.",
  "A recent loss, or weak growth or quality, can limit a part's score.",
];

/** The notes at the end of the report: what the review recorded, what the loader recorded, and how to read the report. Task #631 P1: the loader's own
 *  record ("Data checks recorded while loading") is an internal diagnostic, so only an admin who sees everything gets it (an admin previewing a plan
 *  sees the report as that plan's members do), as on the status page. */
type NotesProps = { report: PrismReport; notes: string[] };
/** 25 Dec 2026: members' answers no longer carry the loader's record; it comes with the administrators' own answer (NotListed.tsx). */
function AdminNotes(p: NotesProps) {
  const own = usePrismPrivate(p.report.id).data;
  return <NotesBody {...p} group={own?.group ?? null} warnings={own?.warnings ?? p.report.warnings} />;
}
export function Notes(p: NotesProps) { return useSeesPrivate() ? <AdminNotes {...p} /> : <NotesBody {...p} group={null} warnings={[]} />; }

function NotesBody({ report, notes, group, warnings }: NotesProps & { group: string | null; warnings: string[] }) {
  const checks = warnings.length > 0;
  return (
    <section className="pzr-sec pzs" id="notes" aria-labelledby="pzr-h-notes">
      <PzHead no="05" id="pzr-h-notes" title="Notes" desc={checks ? "Review notes, data checks and how to read this report." : "Review notes and how to read this report."} />
      {/* task #726 (change 18): the closed boxes side by side in one row (one under the other on a phone); each still opens on its own */}
      <div className="pzr-cols pzr-cols-row" style={{ "--n": (notes.length > 0 ? 1 : 0) + (checks ? 1 : 0) + 1 } as React.CSSProperties}>
        {notes.length > 0 && <Collapse id="pzr-notes" title="Review notes" count={notes.length}><ul className="pzr-notes">{notes.map((n, i) => <li key={i}>{providerWords(n)}</li>)}</ul></Collapse>}
        {checks && <Collapse id="pzr-warn" title="Data checks recorded while loading (admins only)" count={warnings.length}><p className="pzr-small">What the data loader recorded while preparing this calculation, as recorded.</p><ul className="pzr-notes">{group && <li>Industry group used for this company: {group}.</li>}{warnings.map((w, i) => <li key={i}>{w}</li>)}</ul></Collapse>}
        <Collapse id="pzr-how" title="How to read this report"><ul className="pzr-notes">{HOW_TO_READ.map((r) => <li key={r}>{r}</li>)}</ul>
          {!isRated(report.rating) && <p className="pzr-small">This company is not rated, so no part scores are shown.</p>}</Collapse>
      </div>
    </section>
  );
}

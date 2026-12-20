// Task #779 (FinLit AI plan D17): the charts under a FinLit AI answer. The server draws them only from the figures the answer's own tools returned
// (backend ask/charts.py), never from the model's words; here the `charts` event is checked before anything is drawn.
export type AskChartSeries = { name: string; values: (number | null)[] };
export type AskChart = { id: string; kind: "bar" | "line"; title: string; unit: string; x: string[]; series: AskChartSeries[]; source: string;
  asOf: string | null; link: string | null; note?: string };

const str = (x: unknown, n: number): string => (typeof x === "string" ? x.trim().slice(0, n) : "");
const val = (x: unknown): number | null => (typeof x === "number" && Number.isFinite(x) ? x : null);

/** The `charts` event, checked: at most two charts, at most three series of at most 200 points, every series as long as the periods, at least
 *  three figures each; the link one of this site's pages. A chart that fails any of these is not drawn (the answer stays as it is). */
export function safeCharts(e: unknown): AskChart[] {
  const list = (e as { charts?: unknown } | null)?.charts;
  const out: AskChart[] = [];
  for (const raw of Array.isArray(list) ? list : []) {
    const r = raw as Record<string, unknown> | null;
    if (!r || (r.kind !== "bar" && r.kind !== "line")) continue;
    const x = (Array.isArray(r.x) ? r.x : []).map((p) => str(p, 24));
    if (x.length < 3 || x.length > 200 || x.some((p) => !p)) continue;
    const series = (Array.isArray(r.series) ? r.series : []).slice(0, 3).map((s) => ({ name: str((s as { name?: unknown })?.name, 40),
      values: (Array.isArray((s as { values?: unknown })?.values) ? (s as { values: unknown[] }).values : []).map(val) }))
      .filter((s) => s.name && s.values.length === x.length && s.values.filter((v) => v != null).length >= 3);
    const title = str(r.title, 120), source = str(r.source, 200);
    if (!series.length || !title || !source) continue;
    const link = str(r.link, 60);
    out.push({ id: str(r.id, 60) || title, kind: r.kind, title, unit: str(r.unit, 16), x, series, source,
      asOf: /^\d{4}-\d{2}-\d{2}$/.test(str(r.asOf, 10)) ? str(r.asOf, 10) : null, link: /^\/stocks\/[A-Za-z0-9&.\-]{1,20}$/.test(link) ? link : null,
      ...(str(r.note, 200) ? { note: str(r.note, 200) } : {}) });
    if (out.length >= 2) break;
  }
  return out;
}

const nf = (v: number, max: number) => new Intl.NumberFormat("en-IN", { maximumFractionDigits: max }).format(v);
/** A figure in its unit: "₹65,799 Cr", "₹3,139.5", "51.2%", "71.77% of shares" (the unit given by the tool, never changed). */
export function fmtValue(v: number | null, unit: string): string {
  if (v == null) return "not available";
  const neg = v < 0 ? "−" : "", a = Math.abs(v);
  const digits = 2;                       // the figure as the tool gave it (at most two decimals), never rounded to look tidier
  if (unit === "₹ Cr") return `${neg}₹${nf(a, digits)} Cr`;
  if (unit === "₹") return `${neg}₹${nf(a, digits)}`;
  if (unit === "%" || unit === "% of shares") return `${neg}${nf(a, 2)}%`;
  return `${neg}${nf(a, digits)}${unit ? " " + unit : ""}`;
}

/** Three tidy steps for the value axis covering every figure (bars always from zero). */
export function axis(values: number[], fromZero: boolean): { min: number; max: number; ticks: number[] } {
  let lo = Math.min(...values), hi = Math.max(...values);
  if (fromZero) { lo = Math.min(0, lo); hi = Math.max(0, hi); }
  if (lo === hi) { lo -= Math.abs(lo) * 0.1 || 1; hi += Math.abs(hi) * 0.1 || 1; }
  const raw = (hi - lo) / 3, mag = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  const min = Math.floor(lo / step) * step, max = Math.ceil(hi / step) * step;
  const ticks: number[] = [];
  for (let t = min; t <= max + step / 2; t += step) ticks.push(Number(t.toPrecision(12)));
  return { min, max, ticks };
}

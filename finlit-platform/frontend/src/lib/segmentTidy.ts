// 25 Dec 2026: the provider writes a company's segments as each year's filing names them, so one segment can stand under two or three names ("-  Mobile
// Services India" then "Mobile Services India"; "Retail Banking:" for one year; "a) Healthcare Services"), and sales between segments stand as segments of
// their own ("Inter Segment Eliminations" −60,456). Read as they are, a renamed segment looked "discontinued", its history began at the new name, and Tata
// Steel India's share read 60% (of a sum the eliminations had made smaller) where it is 48% of the segments' revenue, the basis the page states.
// Here: marks are taken off the names, the same segment's years are joined, sales between segments are left out, and the shares, growth and sentences that
// change with that are worked out again by the server's own rules (backend/finlit/normalize/segment_trends.py). A report with clean names is returned as it is.
import type { SegmentInsights, SegmentTrend, SegmentTrendRow, Segments } from "./api";
import { nf } from "./format";

/** A segment's name without list marks, footnote stars and a stray colon. */
export const cleanName = (n: string): string => n.replace(/\s*\*+\s*$/, "").replace(/^\s*[-–•]\s+/, "").replace(/^\(?[a-z]\d?\)\s*/i, "").replace(/\s*:\s*$/, "").replace(/\s+/g, " ").trim().replace(/^[a-z]/, (c) => c.toUpperCase());
/** Sales between segments, taken off the total: not a segment. */
export const isElimination = (n: string): boolean => /eliminat|^less\b|^inter[- ]?(segment|company|division)/i.test(cleanName(n));
/** What is left over, not a business of its own: last in the list, and never named in an insight. */
const rest = (n: string) => /^(others?|unallocated)$/.test(key(n));
const key = (n: string) => cleanName(n).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
const LABEL: Partial<Record<SegmentTrend, string>> = { growing: "Growing", declining: "Declining", steady: "Steady", new: "New", discontinued: "Discontinued / merged", short: "Not enough history" };
type S = { revenue: (number | null)[]; ebit: (number | null)[] };
const list = (a: string[]) => (a.length < 2 ? a.join("") : `${a.slice(0, -1).join(", ")} and ${a[a.length - 1]}`);
const pc = (v: number) => nf(v, 1) + "%", cr = (v: number) => `₹${nf(v, 0)} Cr`;

export function tidySegments(seg: Segments | undefined): Segments | undefined {
  if (!seg?.segments) return seg;
  const names = Object.keys(seg.segments), groups = new Map<string, string[]>();
  for (const n of names) if (!isElimination(n)) groups.set(key(n), [...(groups.get(key(n)) ?? []), n]);
  const dropped = names.filter(isElimination), same = [...groups.values()].every((g) => g.length === 1 && cleanName(g[0]) === g[0]);
  if (!dropped.length && same) return seg;
  const P = seg.periods || [], last = P.length - 1, table: Record<string, S> = {}, joined = new Set<string>();
  const at = (v: unknown, i: number) => { const x = (v as (number | null)[] | undefined)?.[i]; return typeof x === "number" && Number.isFinite(x) ? x : null; };
  for (const g of groups.values()) {
    const by = [...g].reverse(), name = cleanName(by.find((n) => at(seg.segments[n]?.revenue, last) != null) ?? by[0]);   // the newest name
    const pick = (f: "revenue" | "ebit") => P.map((_, i) => by.map((n) => at(seg.segments[n]?.[f], i)).find((x) => x != null) ?? null);
    table[name] = { revenue: pick("revenue"), ebit: pick("ebit") };
    if (g.length > 1) joined.add(name);
  }
  const total = (i: number) => Object.values(table).reduce((a, s) => a + Math.max(0, s.revenue[i] ?? 0), 0);
  const share = (s: S, i: number) => (total(i) > 0 && s.revenue[i] != null ? ((s.revenue[i] as number) / total(i)) * 100 : null);
  const margin = (s: S, i: number) => (s.ebit[i] != null && (s.revenue[i] ?? 0) > 0 ? ((s.ebit[i] as number) / (s.revenue[i] as number)) * 100 : null);
  const latest = Object.entries(table).filter(([, s]) => (s.revenue[last] ?? 0) > 0).sort(([a, x], [b, y]) => Number(rest(a)) - Number(rest(b)) || (y.revenue[last] as number) - (x.revenue[last] as number))
    .map(([name, s]) => ({ name, revenue: s.revenue[last], ebit: s.ebit[last], sharePct: share(s, last), growthPct: last > 0 && (s.revenue[last - 1] ?? 0) > 0 ? ((s.revenue[last] as number) / (s.revenue[last - 1] as number) - 1) * 100 : null }));
  const next = { ...seg, segments: table, latest } as unknown as Segments;
  return seg.insights ? { ...next, insights: insights(seg.insights, P, table, { share, margin, joined }) } : next;
}

function insights(ins: SegmentInsights, P: string[], table: Record<string, S>, h: { share: (s: S, i: number) => number | null; margin: (s: S, i: number) => number | null; joined: Set<string> }): SegmentInsights {
  const last = P.length - 1, t = ins.thresholds ?? {}, old = new Map((ins.rows || []).map((r) => [cleanName(r.name), r]));
  const known = new Set(Object.keys(table).map(key));
  const note = (r: SegmentTrendRow | undefined, name: string) => {   // a note about a "change" that was only a new name goes; one that names a joined segment keeps its first half
    if (!r?.definitionChanged || !r.definitionNote || h.joined.has(name)) return null;
    const other = /, the year (.*?) (?:stopped being reported|started)/.exec(r.definitionNote)?.[1], c = r.definitionNote.replace(r.name, name);
    return other && (h.joined.has(cleanName(other)) || !known.has(key(other)) || isElimination(other)) ? c.replace(/, the year .*$/, ".") : c;
  };
  const rows = Object.entries(table).map(([name, s]): SegmentTrendRow => {
    const pos = (i: number) => (s.revenue[i] ?? 0) > 0, seen = P.map((_, i) => i).filter(pos), prev = old.get(name), nt = note(prev, name);
    const base = { ...(prev ?? {}), name, definitionYear: nt ? prev?.definitionYear ?? null : null, definitionNote: nt, definitionChanged: !!nt, windowAffected: false, note: null, firstReported: seen.length ? P[seen[0]] : null, lastReported: seen.length ? P[seen[seen.length - 1]] : null } as SegmentTrendRow;
    if (!pos(last)) return { ...base, trend: "discontinued", trendLabel: LABEL.discontinued!, window: null, years: 0, revenue: null, sharePct: null, shareStartPct: null, shareChangePp: null, cagrPct: null, yoyPct: null, marginPct: null, marginChangePp: null, gap: false,
      lastRevenue: seen.length ? s.revenue[seen[seen.length - 1]] : null };
    let a = last; while (a > 0 && pos(a - 1)) a -= 1;
    const n = last - a + 1, r0 = s.revenue[a] as number, r1 = s.revenue[last] as number, s0 = h.share(s, a), s1 = h.share(s, last), d = s0 != null && s1 != null && n > 1 ? s1 - s0 : null;
    const cagr = n >= (t.minYears ?? 3) ? ((r1 / r0) ** (1 / (n - 1)) - 1) * 100 : null, m0 = h.margin(s, a), m1 = h.margin(s, last), fresh = seen.length === n && last - a < (t.newWithinYears ?? 2) && last > 1;
    const trend: SegmentTrend = cagr != null ? (cagr <= (t.decliningCagrPct ?? -2) ? "declining" : cagr >= (t.growingCagrPct ?? 5) && (d ?? 0) >= -(t.growingMaxShareLossPp ?? 2) ? "growing" : "steady") : fresh ? "new" : "short";
    return { ...base, trend, trendLabel: LABEL[trend]!, window: [P[a], P[last]], years: n, revenue: r1, sharePct: s1, shareStartPct: s0, shareChangePp: d, cagrPct: cagr, yoyPct: n > 1 ? (r1 / (s.revenue[last - 1] as number) - 1) * 100 : null,
      marginPct: m1, marginChangePp: n > 1 && m0 != null && m1 != null && Math.abs(m0) <= 100 && Math.abs(m1) <= 100 ? m1 - m0 : null, gap: seen.length !== n, note: trend === "new" ? `First reported in ${P[a]}.` : cagr == null ? "Not enough years to work out a growth rate." : null };
  });
  // the sentences, in the server's own shapes (stock/SegmentMix insightTile reads them)
  const long = rows.filter((r) => r.cagrPct != null && r.window && !rest(r.name) && (r.sharePct ?? 0) >= 1), out: string[] = [], rev = (r: SegmentTrendRow, y: string) => table[r.name].revenue[P.indexOf(y)] as number;
  const span = (r: SegmentTrendRow) => `${r.window![0]} to ${r.window![1]}`;
  if (long.length > 1) {
    const f = [...long].sort((x, y) => (y.cagrPct as number) - (x.cagrPct as number))[0];
    if ((f.cagrPct as number) > 0) out.push(`${f.name} had the fastest revenue growth among the segments, ${pc(f.cagrPct as number)} a year from ${span(f)} (${cr(rev(f, f.window![0]))} to ${cr(rev(f, f.window![1]))}).`);
    const by = [...long].sort((x, y) => (y.shareChangePp ?? 0) - (x.shareChangePp ?? 0)), g = by[0], l = by[by.length - 1];
    const say = (r: SegmentTrendRow, verb: string, way: string) => `${r.name} ${verb} the most share of segment revenue: from ${pc(r.shareStartPct as number)} to ${pc(r.sharePct as number)} (${nf(Math.abs(r.shareChangePp as number), 1)} percentage points ${way}) over ${span(r)}.`;
    if ((g.shareChangePp ?? 0) >= 0.1) out.push(say(g, "gained", "up"));
    if ((l.shareChangePp ?? 0) <= -0.1) out.push(say(l, "lost", "down"));
  }
  const gone = rows.filter((r) => r.trend === "discontinued" && r.lastReported);
  if (gone.length && out.length) out.push(`${list(gone.slice(0, 3).map((r) => `${r.name} (last reported ${r.lastReported})`))} ${gone.length === 1 ? "is" : "are"} not reported in ${P[last]}; the company may have merged ${gone.length === 1 ? "it" : "them"} into another segment or stopped reporting.`);
  const top = [...long].sort((x, y) => (y.sharePct ?? 0) - (x.sharePct ?? 0))[0];
  if (top && top.shareStartPct != null && top.shareChangePp != null) out.push(Math.abs(top.shareChangePp) < 1 ? `The largest segment (${top.name}) stayed at about ${pc(top.sharePct as number)} of segment revenue between ${top.window![0]} and ${top.window![1]}.`
    : `The largest segment (${top.name}) went from ${pc(top.shareStartPct)} to ${pc(top.sharePct as number)} of segment revenue between ${top.window![0]} and ${top.window![1]}, so revenue became ${top.shareChangePp > 0 ? "more" : "less"} concentrated.`);
  const real = (s: string) => s.split(/, | and /).map((x) => cleanName(x)).filter((x) => x && !h.joined.has(x) && !isElimination(x) && known.has(key(x)));
  const cautions = (ins.cautions || []).map((c): string | null => {
    const m = /^(.* may not be comparable for )(.*) \((.*) first reported in (FY\d+)\)\.$/.exec(c);
    if (m) { const A = real(m[2]), B = real(m[3]); return A.length && B.length ? `${m[1]}${list(A)} (${list(B)} first reported in ${m[4]}).` : null; }
    const g = /^(.*?) (?:has|have) gaps in the reported years/.exec(c);
    if (g) { const A = real(g[1]).filter((n) => rows.find((r) => r.name === n)?.gap); return A.length ? `${list(A)} ${A.length === 1 ? "has" : "have"} gaps in the reported years, so the comparison starts after the last gap.` : null; }
    const f = /^(.*?) first reported in (FY\d+), so earlier/.exec(c);
    if (f) { const r = rows.find((x) => key(x.name) === key(f[1])); return r && r.firstReported === f[2] && r.trend !== "discontinued" ? c.replace(f[1], r.name) : null; }
    return c;
  }).filter((x): x is string => !!x);
  const ok = long.length > 0;
  return { ...ins, rows, sentences: out, cautions, status: Object.keys(table).length === 1 && ins.status === "single" ? "single" : ok ? "ok" : ins.status, statusText: ok ? "" : ins.statusText };
}

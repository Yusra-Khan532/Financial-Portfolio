// Task #842 (FinLit AI A9 part 2): "Official monthly figures" on the Learn documents they describe: the economy documents on their subject (GST
// collections, auto sales, digital payments, fund flows, the hub) and the industries (vehicle registrations on automobiles, fund flows on asset
// managers). Each figure with its month, its change on the month before and a year before, and its official source; a figure FinLit does not hold
// says why (UPI: the publishers refuse automated readers). Read from /api/alt-data/industry/{doc_id}. Describes; never forecasts or advises.
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../lib/api";
import { nf } from "../lib/format";

export type AltPoint = { month: string; value: number; link: string; published: string | null };
export type AltSeries = { key: string; label: string; unit: string; family: string; latest: AltPoint | null; mom: number | null; yoy: number | null };
export type AltFamily = { name: string; state: string; why: string | null; home: string };
export type AltResp = { docId: string; series: AltSeries[]; families: Record<string, AltFamily>; note: string };

export const DOC_RE = /^(A-[IB]-[a-z0-9-]{3,160}|B\d{2})$/;
const MONTH = new Intl.DateTimeFormat("en-IN", { month: "short", year: "numeric", timeZone: "UTC" });
export const monthOf = (m: string) => MONTH.format(new Date(m + "-01T00:00:00Z"));
export function amount(v: number, unit: string): string {
  if (unit === "Rs crore") return `₹${nf(v, v >= 100 ? 0 : 1)} Cr`;
  if (unit === "units") return nf(v, 0);
  return `${nf(v, 1)} ${unit}`;
}
const chg = (v: number | null) => (v == null ? "–" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${nf(Math.abs(v), 1)}%`);

export function OfficialData({ docId }: { docId: string }) {
  const ok = DOC_RE.test(docId);
  const q = useQuery<AltResp>({ queryKey: ["alt-data", docId], queryFn: () => apiGet(`/api/alt-data/industry/${encodeURIComponent(docId)}`),
    enabled: ok, staleTime: 30 * 60_000, retry: 1 });
  const d = q.data;
  if (!ok || !d || d.series.length === 0) return null;
  const held = d.series.filter((s) => s.latest), missing = d.series.filter((s) => !s.latest);
  const notHeld = [...new Set(missing.map((s) => s.family))].map((f) => d.families[f]).filter(Boolean);
  return (
    <aside className="lk-related lk-alt" aria-label="Official monthly figures">
      <h2>Official monthly figures</h2>
      {held.length > 0 && <div className="lk-alt-t"><table><caption className="sr-only">The latest official monthly figures this doc describes</caption>
        <thead><tr><th scope="col">Figure</th><th scope="col">Month</th><th scope="col" className="r">Value</th><th scope="col" className="r">On the month</th>
          <th scope="col" className="r">On the year</th><th scope="col">Source</th></tr></thead>
        <tbody>{held.map((s) => <tr key={s.key}><th scope="row">{s.label}</th><td>{monthOf(s.latest!.month)}</td>
          <td className="r">{amount(s.latest!.value, s.unit)}</td><td className="r">{chg(s.mom)}</td><td className="r">{chg(s.yoy)}</td>
          <td><a href={s.latest!.link} target="_blank" rel="noopener noreferrer">{d.families[s.family]?.name.split(",")[0] || "Source"}</a></td></tr>)}</tbody></table></div>}
      {notHeld.map((f) => <p key={f.name} className="lk-sm">{f.name}: not held{f.state === "refused" ? ", because the publishers refuse automated readers (FinLit does not work around a refusal)" : ""}.</p>)}
      <p className="lk-sm">Each release is checked by its own sums before FinLit keeps it. These figures describe the economy; they are not a recommendation.</p>
    </aside>
  );
}

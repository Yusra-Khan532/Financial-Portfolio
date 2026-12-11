// Console > World sources > "Not market-moving (last 48 h)" (task #646, docs/WORLD.md D109-D110). Administrators only. What the Global Desk's
// market gate (backend finlit/world/market_gate.py) kept and left out of the feed in the last 48 hours: counts by the source that leads each story
// and by reason, the newest stories left out with their reason, and the items the catch-all sources' own rules left out before storing them
// (finlit/world/narrow.py: PIB's non-economic ministries, the Commission's non-economic policy areas, filings and press releases of companies
// that are not mapped global peers). Read-only: the rules are code, changed by a pull request. Backend: GET /api/world/admin/gate.
// Styles: styles/world.css (wd- classes).
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../lib/api";
import { safeUrl } from "../../lib/safe";
import "../../styles/world.css";

export type GateItem = { id: number; title: string; outlet: string | null; url: string | null; source: string | null; lastSeen: string; when: string | null;
  outlets: number; official: boolean; notice: string | null; code: string; reason: string; rules: string | null };
export type GateView = {
  hours: number; stories: number; kept: number; dropped: number;
  bySource: { source: string; kept: number; dropped: number }[]; byReason: { code: string; label: string; n: number }[];
  items: GateItem[]; more: number; asOf: string;
  atSource?: { days: string[]; rows: { source: string; n: number; reasons: { code: string; label: string; n: number }[] }[] };
};

const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");

/** "312 of 702 stories kept (44.4%)". Pure: tested. */
export function keptLine(v: Pick<GateView, "kept" | "stories" | "hours">): string {
  if (!v.stories) return `No story was seen in the last ${v.hours} hours.`;
  return `${v.kept} of ${v.stories} stories kept on the desk (${((100 * v.kept) / v.stories).toFixed(1)}%), ${v.stories - v.kept} left out, last ${v.hours} hours.`;
}

/** The reason without its leading "dropped: ". Pure: tested. */
export const reasonOf = (r: string) => r.replace(/^dropped:\s*/, "");

export function WorldGateAdmin() {
  const [reason, setReason] = useState("");
  const q = useQuery<GateView, ApiError>({ queryKey: ["admin", "world-gate"], queryFn: () => apiGet<GateView>("/api/world/admin/gate?hours=48"), staleTime: 60_000 });
  const v = q.data;
  const items = (v?.items || []).filter((i) => !reason || (i.notice || i.code) === reason);
  return (
    <section className="card acct-c wd-adm-group wd-gate" aria-labelledby="wd-gate-h">
      <div className="wd-adm-head">
        <h3 id="wd-gate-h">Not market-moving (last 48 h)</h3>
        <span className="muted">The market gate keeps only world news that moves a market and reaches an Indian sector or listed share.</span>
      </div>
      {q.isLoading ? <div className="skeleton" style={{ height: 160 }} />
        : q.error ? <div className="formerr" role="alert">{msg(q.error)}</div>
        : v && (<>
          <p className="wd-gate-sum" role="status">{keptLine(v)}</p>
          <div className="wd-gate-grid">
            <div className="tw"><table className="qtt wd-adm-table" aria-label="By the source that leads each story">
              <thead><tr><th scope="col">Lead source</th><th scope="col">Kept</th><th scope="col">Left out</th></tr></thead>
              <tbody>{v.bySource.map((r) => <tr key={r.source}><td className="mono">{r.source}</td><td>{r.kept}</td><td>{r.dropped}</td></tr>)}</tbody>
            </table></div>
            <div className="tw"><table className="qtt wd-adm-table" aria-label="Left out, by reason">
              <thead><tr><th scope="col">Reason left out</th><th scope="col">Stories</th></tr></thead>
              <tbody>{v.byReason.map((r) => (
                <tr key={r.code}><td><button type="button" className="wd-gate-reason" aria-pressed={reason === r.code} onClick={() => setReason(reason === r.code ? "" : r.code)}>{r.label}</button></td>
                  <td>{r.n}</td></tr>))}</tbody>
            </table></div>
          </div>
          {v.atSource && v.atSource.rows.length > 0 && (
            <p className="wd-gate-src">Left out at the source before storing ({v.atSource.days.join(" and ")}, IST):{" "}
              {v.atSource.rows.map((r) => <span key={r.source} className="wd-adm-try" title={r.reasons.map((x) => `${x.label}: ${x.n}`).join("; ")}>{r.source}: {r.n}</span>)}</p>)}
          <h4 className="wd-gate-h4">Newest left out{reason ? ` · ${v.byReason.find((r) => r.code === reason)?.label ?? reason}` : ""}</h4>
          {!items.length ? <p className="muted">Nothing left out{reason ? " for this reason" : ""} in the last 48 hours.</p> : (
            <ol className="wd-gate-list">{items.map((i) => {
              const href = i.url ? safeUrl(i.url) : null;
              return (
                <li key={i.id}>
                  <p className="wd-gate-t">{href ? <a href={href} target="_blank" rel="noopener noreferrer nofollow">{i.title}</a> : i.title}</p>
                  <p className="muted">{[i.outlet, i.source, i.when, `${i.outlets} outlet${i.outlets === 1 ? "" : "s"}`, i.official ? "official" : ""].filter(Boolean).join(" · ")}</p>
                  <p className="wd-gate-why">{reasonOf(i.reason)}</p>
                </li>);
            })}</ol>)}
          {v.more > 0 && <p className="muted">{v.more} more left out are not listed.</p>}
          <p className="muted">Rules {v.items[0]?.rules ?? "—"}. The gate reads each story when the desk is built, so a rule change applies at the next read.</p>
        </>)}
    </section>
  );
}

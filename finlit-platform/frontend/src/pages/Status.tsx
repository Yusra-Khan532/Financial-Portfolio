// The public status page (/status): whether the website and its main data pages answer right now, from the uptime checker (Gatus) that runs
// every minute on the server. Only names, up or down and each check's recent record are shown (docs/MONITORING.md).
// Task #542 (item 1): members and visitors see the services they use; the internal checks (background jobs, the API's own health check, the
// security checks) are listed for admins only, below, from the admin monitoring answer (rows marked public: false).
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../lib/api";
import { adminMonitoring } from "../lib/account";
import { useAuthMaybe } from "../lib/auth";
import { useDocTitle } from "../lib/title";
import { Chip } from "../components/ui";
import { HeadFigures, type HeadFigure } from "../components/HeadFigures";
import { GOOD_PCT, healthTone, healthWord, isDegraded, recordLine, when } from "../lib/monitorText";

type Check = { name: string; up: boolean | null; goodPct: number | null; checks: number; spanMin?: number | null; checkedAt: string | null };
export type PublicStatus = { checks: Check[]; allUp: boolean; note: string | null; asOf: string };

function CheckList({ checks }: { checks: Check[] }) {
  return (
    <ul style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 10 }}>
      {checks.map((c) => (
        <li key={c.name} style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "4px 12px", justifyContent: "space-between", borderTop: "1px solid var(--border)", paddingTop: 10 }}>
          <b>{c.name}</b>
          <span style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <span className="muted">{recordLine(c.goodPct, c.checks, c.spanMin)} · Last checked {when(c.checkedAt)}</span>
            <Chip tone={healthTone(c.up, c.goodPct, c.checks)}>{healthWord(c.up, c.goodPct, c.checks)}</Chip>
          </span>
        </li>))}
    </ul>);
}

/** Admins only: the checks the public page leaves out (background jobs, the API's own health, security). Details are in Console > Monitoring. */
function InternalChecks() {
  const q = useQuery({ queryKey: ["admin-monitoring"], queryFn: adminMonitoring, refetchInterval: 60_000, retry: 1 });
  const internal = (q.data?.checks ?? []).filter((c) => c.public === false);
  if (q.isError) return <section className="card acct-c" style={{ marginTop: 16 }}><h2>Internal checks (admins only)</h2><p className="muted">The internal checks could not be read just now.</p></section>;
  if (!q.data || !internal.length) return null;
  return (
    <section className="card acct-c" aria-label="Internal checks, shown to admins only" style={{ marginTop: 16 }}>
      <h2>Internal checks (admins only)</h2>
      <p className="muted">Members and visitors do not see these. Errors and response times are in Console › Monitoring.</p>
      <CheckList checks={internal} />
    </section>);
}

/** The headline (task #631 SS1): "Everything is up" only when every service answers and at least 99% of its recent checks were good. */
export function headline(s: PublicStatus): string {
  if (s.note) return "Status not available right now";
  if (!s.allUp) return "Something is down";
  return s.checks.some((c) => isDegraded(c.up, c.goodPct, c.checks)) ? "Some services are degraded" : "Everything is up";
}

/** Task #660 (G4): how many services answer, and when they were last checked. */
export function statusFigures(s: PublicStatus | undefined, failed: boolean): HeadFigure[] {
  if (!s) return [{ label: "Services working", value: failed ? null : undefined }, { label: "Last check", value: failed ? null : undefined }];
  const known = s.checks.filter((c) => c.up != null), last = s.checks.map((c) => c.checkedAt ?? "").sort().at(-1);
  return [{ label: "Services working", value: known.length ? `${known.filter((c) => c.up).length} of ${s.checks.length}` : null }, { label: "Last check", value: last ? when(last) : null }];
}

export function StatusPage() {
  const auth = useAuthMaybe();
  const isAdmin = auth?.isAdmin === true && auth.seesAll;   // an admin previewing a plan sees the page as that plan's members do
  useDocTitle("FinLit status", "Whether FinLit's website and its main data pages are answering right now, checked every few minutes.");
  const q = useQuery({ queryKey: ["status-public"], queryFn: () => apiGet<PublicStatus>("/api/status/public"), refetchInterval: 60_000, retry: 1 });
  const s = q.data;
  return (
    <div className="wrap">
      <header className="dash-h"><div><div className="eyebrow">FinLit</div><h1 className="ui-title">Status</h1>
        <p className="muted">The website and its main data pages, checked from the server every one to five minutes. This page refreshes by itself.</p></div><HeadFigures items={statusFigures(s, q.isError)} /></header>
      {q.isError && <div className="formerr" role="alert">The status could not be read just now. If the site itself is slow, it may be under repair; try again in a minute.</div>}
      {!s && !q.isError && <div className="skeleton" style={{ height: 160 }} role="status" aria-label="Loading the status" />}
      {s && (
        <section className="card acct-c" aria-live="polite">
          <h2>{headline(s)}</h2>
          {!s.note && s.allUp && s.checks.some((c) => isDegraded(c.up, c.goodPct, c.checks)) &&
            <p className="muted">Degraded: the service answers now, but fewer than {GOOD_PCT}% of its recent checks were good.</p>}
          {s.note && <p className="muted">{s.note} The website itself may still be working normally.</p>}
          {s.checks.length > 0 && <CheckList checks={s.checks} />}
          <p className="muted" style={{ marginTop: 12 }}>Read {when(s.asOf)}.</p>
        </section>)}
      {isAdmin && <InternalChecks />}
    </div>
  );
}

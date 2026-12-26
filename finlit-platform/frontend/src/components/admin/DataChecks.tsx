// Task #675 (launch pipeline L9): the nightly data checks (backend finlit/datachecks.py), shown in Console > Data health under the integrity
// audit: twenty companies against a second source, splits and bonuses end to end, last-updated dates, and (task #935) every
// company's market value against the share count held, with links to the filing. Read-only results; nothing here changes data.
import { stamp } from "../../lib/etf";

export type DataCheck = { key: string; label: string; level: "green" | "amber" | "red"; checked: number; bad: number; message: string;
  findings: { symbol: string; field: string; level: "green" | "amber" | "red"; message: string; links?: { label: string; url: string }[] }[]; notChecked: string[]; examples: string[] };
export type DataChecksResult = { at: string; date: string; level: "green" | "amber" | "red"; checks: DataCheck[]; stoppedAtLimit: boolean;
  secondSource: string | null; seconds: number };

const WORD = { green: "Green", amber: "Amber", red: "Red" } as const;
const CLS = { green: "pos", amber: "muted", red: "neg" } as const;

export function DataChecks({ r }: { r: DataChecksResult | null | undefined }) {
  return (
    <div style={{ marginTop: 14 }} data-testid="data-checks">
      <h3 style={{ margin: "0 0 6px", fontFamily: "var(--sans)", fontSize: "var(--fs-16)", fontWeight: 600 }}>Data checks (L9) {r && <span className={CLS[r.level]}>● {r.level}</span>}</h3>
      {!r ? <p className="muted">The nightly data checks have not run yet. Each night they compare twenty date-seeded companies with a second source, follow every recent split and bonus through the price history, per-share figures and the company page, check that the dates pages show agree with the stored data, and compare every company's market value with the share count held. They only read.</p> : (
        <>
          <p className="muted">Last run {stamp(r.at)} (the draw of {r.date}, {r.seconds} s){r.stoppedAtLimit ? ", stopped at its time limit" : ""}. Quarterly results second source: {r.secondSource || "none (no Upstox token on the server), so the quarter lines say not checked"}.</p>
          <ul style={{ paddingLeft: 18 }}>{r.checks.map((c) => (
            <li key={c.key}><b className={CLS[c.level]}>{WORD[c.level]}</b> · {c.label}: {c.message}
              {c.findings.length > 0 && <details><summary>{c.findings.length} {c.findings.length === 1 ? "difference" : "differences"}</summary><ul>{c.findings.map((f, i) => <li key={i} className="mono"><b className={CLS[f.level]}>{WORD[f.level]}</b> {f.message}{(f.links || []).map((l) => <span key={l.url}> · <a href={l.url} target="_blank" rel="noopener noreferrer">{l.label}</a></span>)}</li>)}</ul></details>}
              {c.notChecked.length > 0 && <details><summary>{c.notChecked.length} not checked, and why</summary><ul>{c.notChecked.map((x, i) => <li key={i} className="muted">{x}</li>)}</ul></details>}
            </li>))}</ul>
        </>
      )}
    </div>
  );
}

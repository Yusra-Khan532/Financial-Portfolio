import { useMemo, useState } from "react";
import { Input } from "../components/ui";
import { displayName } from "../lib/displayName";
import { CoLogo } from "../components/CoLogo";
import { Link, Navigate, useParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { useSearchIndex } from "../lib/api";
import { useKeptText } from "../components/KeptText";
import { quickDelay, quickRetry } from "../lib/retryRules";
import { useDocTitle } from "../lib/title";
import "../styles/glossary.css";
import "../styles/companies.css";
import { capFirst } from "../lib/dots";
import { HeadFigures, useHeadWide } from "../components/HeadFigures";
import { companiesFigures, useHeadline } from "../lib/headFigures";

const REPEAT = { retry: quickRetry(3), retryDelay: quickDelay };
const KEYS = [..."abcdefghijklmnopqrstuvwxyz", "0-9"];
/** The directory page a name belongs on: its first letter or digit (the server uses the same rule). */
const letterOf = (name: string) => { for (const ch of name) { if (/[A-Za-z0-9]/.test(ch)) { const c = ch.toLowerCase(); return c >= "a" && c <= "z" ? c : "0-9"; } } return "0-9"; };

/** Task #660 (G4): the counts in the title card. */
function Counts() { return <HeadFigures items={companiesFigures(useHeadline(true))} />; }
/** Task #660 (C7): why the letters add up to more than the listed count. */
function OldNames({ total }: { total: number }) {
  const listed = useHeadline(true).data?.listed, more = listed ? total - listed : 0;
  return more > 0 ? <p className="faint">The list has {total.toLocaleString("en-IN")} names. {more.toLocaleString("en-IN")} of them no longer trade, or have no recent price; they stay so an old name or code still opens.</p> : null;
}

/** /companies and /companies/<letter>: every listed company, A to Z, each a link to its report. The server writes the same list into the page for search engines. */
export function CompaniesPage() {
  const { letter } = useParams();
  const idx = useSearchIndex(true, REPEAT);
  const kept = useKeptText(idx, "these companies");   // task #922: the server's own list until the data is in
  const groups = useMemo(() => {
    const g: Record<string, { symbol: string; name: string; sector: string }[]> = Object.fromEntries(KEYS.map((k) => [k, []]));
    (idx.data?.rows ?? []).forEach((r, i) => { if (/-RE\d*$/i.test(r[0])) return;   // task #917: a rights entitlement is not a company (screener/trading.py)
      if (idx.data?.was?.[r[0]]) return;   // task #932: a company under its current symbol only, as on the server
      const s = idx.data?.sec?.[i] ?? -1; g[letterOf(r[1])].push({ symbol: r[0], name: r[1], sector: s >= 0 ? idx.data?.sectors?.[s] ?? "" : "" }); });
    KEYS.forEach((k) => g[k].sort((a, b) => a.name.localeCompare(b.name)));
    return g;
  }, [idx.data]);
  const wide = useHeadWide();
  const total = KEYS.reduce((n, k) => n + groups[k].length, 0);
  const one = letter?.toLowerCase();
  const rows = one ? groups[one] ?? [] : [];
  // task #660 (38-d1, the 13 Dec v2 pack: "Companies M lists 390 names – add a search box at the top"): a box that narrows the letter's list on the page,
  // by name, code or sector (no new address, nothing asked of the server)
  const [q, setQ] = useState("");
  const needle = q.trim().toLowerCase();
  const shown = needle ? rows.filter((r) => (r.name + " " + r.symbol + " " + r.sector).toLowerCase().includes(needle)) : rows;
  useDocTitle(kept.title ?? (one ? `Indian companies starting with ${one.toUpperCase()}` : "All listed Indian companies, A to Z"),
    one ? `${rows.length} listed Indian companies whose names start with ${one.toUpperCase()}, with their sectors. Open any to see its statements, ratios, peers and ownership.`
      : `Browse listed Indian companies from A to Z with their sectors, and open any company's statements, ratios, peers and ownership.`);
  if (letter && !KEYS.includes(one ?? "")) return <Navigate to="/companies" replace />;
  if (kept.view) return kept.view;
  return (
    <>
      <PageHeader wrap title={one ? `Companies starting with ${one.toUpperCase()}` : "Listed companies, A to Z"} art="report" links={["/research", "/screener", "/glossary"]}
        figures={wide ? <Counts /> : undefined}
        description="Every listed Indian company, A to Z: pick a letter, then open a company's report."
        meta="Describes the company's financial health from its filings and prices; not a recommendation. Information only, not investment advice." />
      <div className="wrap gx">
        <nav className="gx-bar" aria-label="Letters">
          <div className="gx-az">
            <Link className={!one ? "on" : ""} to="/companies">All</Link>
            {KEYS.map((k) => groups[k].length ? <Link key={k} className={one === k ? "on" : ""} to={`/companies/${k}`}>{k.toUpperCase()}</Link> : <span key={k} className="cx-off">{k.toUpperCase()}</span>)}
          </div>
        </nav>
        {idx.isLoading && <p className="faint" role="status">Loading the company list…</p>}
        {idx.isError && <div className="state"><h2>The company list is unavailable right now</h2><p>Please try again in a moment, or <Link to="/research">search by name</Link>.</p></div>}
        {!one && !idx.isLoading && !idx.isError && (
          <ul className="cx-letters">{KEYS.filter((k) => groups[k].length).map((k) => <li key={k}><Link to={`/companies/${k}`}><b>{k.toUpperCase()}</b><span>{groups[k].length.toLocaleString("en-IN")} companies</span></Link></li>)}</ul>
        )}
        {!one && total > 0 && <OldNames total={total} />}
        {one && rows.length > 0 && <div className="cx-find">
          <Input type="search" enterKeyHint="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={`Find among ${rows.length.toLocaleString("en-IN")} companies`}
            aria-label={`Find a company starting with ${one.toUpperCase()}`} aria-controls="cx-list" />
          {needle && <span className="faint" role="status">{shown.length.toLocaleString("en-IN")} of {rows.length.toLocaleString("en-IN")}</span>}
        </div>}
        {one && <ul className="codir-list" id="cx-list">{shown.map((r) => <li key={r.symbol}><Link to={`/stocks/${encodeURIComponent(r.symbol)}`}><CoLogo symbol={r.symbol} name={r.name} size={20} inline />{displayName(r.name)} <span className="faint">({r.symbol})</span></Link>{r.sector && <span className="faint"> · {capFirst(r.sector)}</span>}</li>)}</ul>}
        {one && rows.length > 0 && needle && !shown.length && <p className="faint">No company starting with {one.toUpperCase()} matches “{q.trim()}”.</p>}
        {one && !rows.length && !idx.isLoading && !idx.isError && <div className="state"><h2>No companies start with {one.toUpperCase()}</h2><p><Link to="/companies">Back to all letters</Link></p></div>}
      </div>
    </>
  );
}

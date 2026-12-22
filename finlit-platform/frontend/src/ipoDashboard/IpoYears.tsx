// Task #921 (PR C): the years of IPOs under the dashboard, each a page listing that year's issues (pages/IpoYear.tsx). The server's HTML of /ipo has the same list.
import { useMemo } from "react";
import { Link } from "react-router";
import { byYear, type IpoRow } from "../lib/ipoHistory";

export function IpoYears({ rows }: { rows?: IpoRow[] }) {
  const years = useMemo(() => byYear(rows ?? []), [rows]);
  if (!years.length) return null;
  return (
    <section className="ipd-card ipd-pad24 ipd-yearbox" aria-labelledby="ipd-years">
      <h2 id="ipd-years" className="ipd-h2 ipd-mb8">IPOs by year</h2>
      <ul className="ipd-years">{years.map(([y, r]) => <li key={y}><Link className="ipd-lnk ipd-lnk--body" to={`/ipo/year/${y}`}>IPOs of {y}</Link> <span className="ipd-num">({r.length})</span></li>)}</ul>
    </section>
  );
}

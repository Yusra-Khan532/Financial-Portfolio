// Task #921 (PR C): /ipo/year/<year>, every IPO whose bidding opened that year, by month, newest first, each a link to its report. Names, boards and dates
// only: no price, premium or gain, so nothing ranks an issue. The server writes the same list into the page (backend finlit/seo.py render_ipo_year).
import { useMemo, type ReactNode } from "react";
import { Link, useLocation, useParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { useFold } from "../components/listpage/Fold";
import { RetryButton } from "../components/LoadState";
import { Input, RowSkeleton } from "../components/ui";
import { dateFormat } from "../lib/format";
import { byYear, useIpoHistory, type IpoRow } from "../lib/ipoHistory";
import { useDocTitle } from "../lib/title";
import { dateIn, windowOf } from "./IpoHistory";
import "../styles/fundhouse.css";
import { ReadDrhp } from "../components/ipo/ReadDrhp";
import { useBackState } from "../lib/backState";

const NOTE = "Describes each issue from the exchanges' and the offer documents' data; not a recommendation to apply. Information only, not investment advice.";
const monthOf = (r: IpoRow) => (r.openDate || r.listingDate || "").slice(0, 7);
const monthName = (m: string) => dateFormat({ month: "long", year: "numeric" }).format(new Date(m + "-01T00:00:00"));
const when = (r: IpoRow) => (r.status === "withdrawn" ? "withdrawn" : r.status === "listed" ? (r.listingDate ? `listed ${dateIn(r.listingDate)}` : "listed")
  : r.openDate ? `bidding ${r.closeDate ? "" : "from "}${windowOf(r.openDate, r.closeDate)}` : "dates not announced yet");
const board = (r: IpoRow) => (r.board === "sme" ? "SME" : "Mainboard");

/** One month's issues. On a phone the long ones are folded (task #660); a list the reader opened is still open when they come back from a document (task #927). */
function Month({ name, total, children }: { name: string; total: number; children: ReactNode }) {
  const f = useFold(total, "", false, useBackState("ipo-year-" + name, false));
  return <><ul className={("fh-funds fh-funds--doc " + f.cls).trim()}>{children}</ul>{f.more}</>;
}

export function IpoYearPage() {
  const { year = "" } = useParams();
  const loc = useLocation();
  const q = useIpoHistory();
  const [find, setFind] = useBackState("ipo-year-find", "");
  const years = useMemo(() => byYear(q.data?.items ?? []), [q.data]);
  const all = years.find(([y]) => y === year)?.[1];
  const missing = !!q.data && !all;
  const words = find.trim().toLowerCase();
  const months = useMemo(() => {
    const out = new Map<string, IpoRow[]>();
    for (const r of all ?? []) if (!words || `${r.name} ${r.symbol ?? ""} ${board(r)}`.toLowerCase().includes(words)) out.set(monthOf(r), [...(out.get(monthOf(r)) ?? []), r]);
    return [...out];
  }, [all, words]);
  const shown = months.reduce((n, [, v]) => n + v.length, 0);
  const sme = all?.filter((r) => r.board === "sme").length ?? 0;
  const kinds = all ? [[all.length - sme, "mainboard"], [sme, "SME"]].filter(([n]) => n).map(([n, w]) => `${n} ${w}`).join(" and ") : "";
  const first = !!all && years[years.length - 1][0] === year;
  useDocTitle(missing ? "No IPO on record for this year" : `IPO list ${year}`,
    all ? `FinLit's IPO record has ${all.length} ${all.length === 1 ? "issue" : "issues"} that opened for bids in ${year}: ${kinds}. Open any for its dates, price band, subscription and listing. Information only.` : undefined);
  return (
    <>
      <PageHeader wrap plan="free" art="calendar" back={<Link to="/ipo">← IPO</Link>} links={["/ipo", "/markets/block-bulk-deals", "/results"]}
        title={missing ? "No IPO on record for this year" : `IPO list ${year}`}
        description={all ? `${all.length} ${all.length === 1 ? "issue" : "issues"} opened for bids in ${year}: ${kinds}. Each name opens the issue's report.`
          : missing ? undefined : `The issues that opened for bids in ${year}, mainboard and SME. Each name opens the issue's report.` /* while the list loads: the header keeps its height */}
        meta={missing ? undefined : NOTE} />
      <div className={"wrap fh-page" + (q.isPending ? " fh-wait" : "")}>
        {q.isPending && <RowSkeleton label="Loading the year's issues…" rows={8} rowHeight={36} />}
        {q.isError && !q.data && <p className="formerr" role="alert">The IPO list could not be loaded. <RetryButton retry={() => q.refetch()} /></p>}
        {all && <>
          {all.length > 12 && <div className="fh-find">
            <Input type="search" enterKeyHint="search" value={find} onChange={(e) => setFind(e.target.value)} placeholder={`Find among ${all.length} issues`} aria-label={`Find an IPO of ${year}`} />
            {words && <span className="faint" role="status">{shown} of {all.length}</span>}</div>}
          {months.map(([m, v]) => (
            <section key={m} aria-label={monthName(m)}>
              <h2>{monthName(m)} <span className="faint">({v.length})</span></h2>
              <Month key={words ? "find" : "all"} name={m + (words ? "-find" : "")} total={v.length}>{v.map((r) => <li key={r.id}><span><Link to={`/ipo/${r.id}`} state={{ from: loc.pathname }}>{r.name}</Link> <span className="faint">{board(r)}, {when(r)}</span></span><ReadDrhp id={r.id} name={r.name} /></li>)}</Month>
            </section>))}
          {words && !shown && <p className="faint">No IPO of {year} matches “{find.trim()}”.</p>}
          <p className="faint">By the day bidding opened, newest first, not a ranking.{first ? ` The record begins in ${monthName(monthOf(all[all.length - 1]))}, so earlier issues are not in it.` : ""} <Link to={`/ipo?view=all&year=${year}`}>See {year} as a table with prices and subscription</Link></p>
        </>}
        {years.length > 0 && <section aria-labelledby="iy-h">
          <h2 id="iy-h">{missing ? "The years on record" : "Other years"}</h2>
          <ul className="fh-list">{years.filter(([y]) => y !== year).map(([y, v]) => <li key={y}><Link to={`/ipo/year/${y}`}>IPO list {y}</Link> <span className="faint">({v.length})</span></li>)}</ul>
        </section>}
      </div>
    </>
  );
}

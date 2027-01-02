// Task #921 (PR B): /funds/house/<slug>, one mutual fund house and its Direct plan Growth funds by type, A to Z, each a link to the fund's page.
// Names and types only: no return, rank or score. The server writes the same list into the page (backend finlit/seo.py render_fund_house).
import { useState } from "react";
import { Link, useParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { RetryButton } from "../components/LoadState";
import { Input, RowSkeleton } from "../components/ui";
import { displayName } from "../lib/displayName";
import { useFundHouse } from "../lib/fundHouses";
import { DISCLAIMER } from "../lib/mf";
import { useDocTitle } from "../lib/title";
import "../styles/fundhouse.css";

// said while the list loads too, so the header has its height from the start and the page does not jump
const ABOUT = "in the Direct plan with the Growth option. Each name opens the fund's page; the Regular plan and the payout options are linked from there.";

export function FundHousePage() {
  const { slug = "" } = useParams();
  const q = useFundHouse(slug), h = q.data;
  const [find, setFind] = useState("");
  const words = find.trim().toLowerCase();
  const missing = q.isError && q.error.status === 404;
  useDocTitle(h ? `${h.name}: all funds` : missing ? "Fund house not found" : "Fund house",
    h ? `The ${h.count} Direct plan Growth funds of ${h.name} on FinLit, by type. Open any for its NAV, returns, risk and cost. Information only.` : undefined);
  const others = h?.others?.length ? [{ label: "Funds without a Direct Growth plan", funds: h.others, extra: true }] : [];   // task #922: they had no link anywhere; not in the count
  const groups = [...(h?.groups ?? []).map((g) => ({ ...g, extra: false })), ...others].map((g) => ({ ...g, all: g.funds.length, funds: words ? g.funds.filter((f) => `${f.name} ${f.category}`.toLowerCase().includes(words)) : g.funds })).filter((g) => g.funds.length);
  const shown = groups.reduce((n, g) => n + (g.extra ? 0 : g.funds.length), 0);
  return (
    <>
      <PageHeader wrap plan="free" art="funds" back={<Link to="/funds">← Mutual funds</Link>} links={["/funds", "/funds/compare", "/etfs"]}
        title={h ? `${h.name}: all funds` : missing ? "No fund house at this address" : "Fund house: all funds"}
        description={h ? `${h.count} ${h.count === 1 ? "fund" : "funds"} ${ABOUT}` : missing ? undefined : `The funds ${ABOUT}`}
        meta={missing ? undefined : h?.disclaimer ?? DISCLAIMER} />
      <div className={"wrap fh-page" + (q.isPending ? " fh-wait" : "")}>
        {q.isPending && <RowSkeleton label="Loading the fund house's funds…" rows={8} rowHeight={36} />}
        {missing && <p>See <Link to="/funds">all mutual funds and their fund houses</Link>.</p>}
        {q.isError && !missing && <p className="formerr" role="alert">The fund house's list could not be loaded. <RetryButton retry={() => q.refetch()} /></p>}
        {h && <>
          {h.count > 12 && <div className="fh-find">
            <Input type="search" enterKeyHint="search" value={find} onChange={(e) => setFind(e.target.value)} placeholder={`Find among ${h.count} funds`} aria-label={`Find a fund of ${h.name}`} />
            {words && <span className="faint" role="status">{shown} of {h.count}</span>}</div>}
          {groups.map((g) => (
            <section key={g.label} aria-label={g.label}>
              <h2>{g.label} <span className="faint">({g.all})</span></h2>
              <ul className="fh-funds">{g.funds.map((f) => <li key={f.code}><Link to={`/funds/${f.code}`}>{displayName(f.name)}</Link> <span className="faint">{f.category}</span></li>)}</ul>
            </section>))}
          {words && !groups.length && <p className="faint">No fund of this house matches “{find.trim()}”.</p>}
          <p className="faint">A to Z within each type, not a ranking.</p>
        </>}
      </div>
    </>
  );
}

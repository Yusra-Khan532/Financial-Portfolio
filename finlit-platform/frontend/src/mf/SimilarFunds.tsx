// Task #473: "Other plans and similar funds" on a fund's page: five rows (this fund's other plans and options, Same AMC; comparable funds of other
// fund houses, Different AMC), each with its NAV, NAV date and a Compare button into the site's own compare (/funds/compare?ids=), and one wide button
// to the full list with filters (/funds/<code>/similar). How the rows are chosen is in lib/mfSimilar.ts and behind the (i).
import { useContext } from "react";
import { Link } from "react-router";
import { QueryClientContext, useQuery } from "@tanstack/react-query";
import { Icon } from "../lib/icons";
import type { ApiError } from "../lib/api";
import { amcLogo, type Quotes } from "../lib/globalSearch";
import { dateIN } from "../lib/format";
import { compareUrl, navFull, navText, type FundDetail } from "../lib/mf";
import { TOP_N, basisText, noPeersText, pickTop, useSimilar, type SimItem } from "../lib/mfSimilar";
import { Logo } from "../components/search/parts";
import { AMC_LOGOS } from "../components/CoLogo";
import { InfoTip } from "../stock/PrismCardView";
import { PlanChip } from "./Bits";
import "../styles/task473.css";
import { displayName } from "../lib/displayName";   // task #542 (item 12): names from data in capitals, for display

/** The fund house's logo from the search list's own logo map (no companies asked for: 2 KB; S6, task #666: the whole price list, 104 KB, was fetched for
 *  it on every fund page) (initials in a coloured tile when it has none). */
export function AmcMark({ amc }: { amc: string }) {
  const qc = useContext(QueryClientContext);
  // eslint-disable-next-line react-hooks/rules-of-hooks
  const logos = qc ? useQuery<Quotes, ApiError, Quotes["amcLogos"]>({ ...AMC_LOGOS, select: (q) => q?.amcLogos }).data : undefined;
  return <Logo src={amcLogo(amc, logos)} name={amc.replace(/\s*mutual fund\s*$/i, "")} kind="mf" size={30} />;
}

export const RelBadge = ({ rel }: { rel: SimItem["rel"] }) => <span className={"fsim-rel " + rel}>{rel === "same" ? "Same AMC" : "Different AMC"}</span>;

/** A NAV or its date, or a dash that says why it is missing. */
export const NavCell = ({ f }: { f: SimItem }) => f.nav == null ? <span className="mf-na" title="No NAV on file for this scheme" aria-label="No figure. No NAV on file for this scheme">—</span> : <span title={navFull(f.nav)}>{navText(f.nav)}</span>;
export const DateCell = ({ f }: { f: SimItem }) => f.navDate ? <>{dateIN(f.navDate)}</> : <span className="mf-na" title="No NAV date on file" aria-label="No figure. No NAV date on file">—</span>;

/** The fund cell shared by the section and the full list: logo, name (a link to its page), Same / Different AMC, plan and option. */
export function FundCell({ f, category }: { f: SimItem; category: string }) {
  return (
    <div className="fsim-fund">
      <AmcMark amc={f.amc} />
      <span className="fsim-nm">
        <span className="fsim-l1"><Link to={`/funds/${f.code}`}>{displayName(f.name)}</Link>{f.kind === "self" ? <span className="fsim-rel self">This fund</span> : <RelBadge rel={f.rel} />}</span>
        <small><PlanChip plan={f.plan} option={f.option} category={f.category || category} />{!f.active && <span className="chip ghost">Stopped publishing</span>}</small>
      </span>
    </div>
  );
}

export const CompareBtn = ({ d, f }: { d: Pick<FundDetail, "code" | "name">; f: SimItem }) => (
  <Link className="btn sm fsim-cmp" to={compareUrl([d.code, f.code])} aria-label={`Compare ${displayName(d.name)} with ${displayName(f.name)} (${f.plan}, ${f.option})`}><Icon name="compare" />Compare</Link>
);

export function SimilarFunds({ d }: { d: FundDetail }) {
  const s = useSimilar(d, "top");
  const rows = s.data ? pickTop(s.data.same, s.data.diff) : [];
  const noDiff = s.data && !s.loading && !s.failed && s.data.diff.length === 0;
  return (
    <div className="card mf-card fd-anchor fsim" id="fd-plans">
      <div className="card-h fsim-h">
        <div>
          <h3><span className="ci"><Icon name="layers" /></span>Other plans and similar funds
            {/* task #542 R3: no "Top 5" badge (it read as a ranking); the table under it says how many funds it shows */}
            {s.data && <InfoTip text={basisText(s.data.basis)} end />}</h3>
          <p className="fsim-sub">Other plans of this fund from the same AMC, and comparable funds from different AMCs.</p>
        </div>
      </div>
      {s.loading ? <div className="fsim-skel" aria-busy="true" aria-label="Loading other plans and similar funds">{Array.from({ length: TOP_N }, (_, i) => <div key={i} className="skeleton" />)}</div>
        : rows.length > 0 ? (
          <table className="fsim-t">
            <thead><tr><th scope="col">Fund / plan</th><th scope="col">AMC</th><th scope="col" className="num">NAV</th><th scope="col" className="num">NAV date</th><th scope="col"><span className="sr-only">Compare</span></th></tr></thead>
            <tbody>{rows.map((f) => (
              <tr key={f.code} className={f.rel}>
                <th scope="row"><FundCell f={f} category={d.category} /></th>
                <td className="fsim-amc"><span className="fsim-k">AMC </span>{f.amc}</td>
                <td className="num fsim-nav"><span className="fsim-k">NAV </span><NavCell f={f} /></td>
                <td className="num fsim-date"><span className="fsim-k">NAV date </span><DateCell f={f} /></td>
                <td className="fsim-act"><CompareBtn d={d} f={f} /></td>
              </tr>))}</tbody>
          </table>)
        : <p className="muted fsim-empty">{s.failed ? "Other plans and similar funds could not be loaded right now." : "This fund has no other plan or option on file, and no comparable fund was found."}</p>}
      {noDiff && <p className="faint fsim-note">{noPeersText(s.data!.basis)}</p>}
      {s.failed && <p className="faint fsim-note">Funds from other fund houses could not be loaded right now. <button type="button" className="mf-linkbtn" onClick={s.retry}>Try again</button></p>}
      {rows.some((r) => r.kind === "plan") && <p className="faint mf-fine">Plans of one fund hold the same investments but charge different costs, so their NAVs and returns differ. Compare Direct with Direct and Regular with Regular.</p>}
      <Link className="fsim-cta" to={`/funds/${d.code}/similar`}>
        <b>View all plans and similar funds <span aria-hidden="true">→</span></b>
        <small>See the complete list with filters (AMC, plan type, option and more).</small>
      </Link>
    </div>
  );
}

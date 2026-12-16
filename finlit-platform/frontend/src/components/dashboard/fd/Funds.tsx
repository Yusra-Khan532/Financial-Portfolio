// Task #616 (pack 06): 06 Your funds this week, a half card balanced with Dividends. Three stacked parts: SIP debits this week (fund, plan, amount, date
// pill; keep the money in the bank a day before), Fund manager changed, Slipped in its category (the quarter move, link to compare with its category).
// "Sample funds" chip, with generic names, only while the member has no funds of their own. Describes; never advice.
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiSend } from "../../../lib/api";
import { useMfPortfolio, type Holding as MfHolding } from "../../../lib/mfPortfolio";
import { Icon } from "../../../lib/icons";
import { dm } from "../../../lib/fdWeek";
import { ordinal, quarterWord, rupees0, SAMPLE_SIPS, sipsThisWeek, slipsOf, weekChip, type FundsAnswer } from "../../../lib/fdFunds";
import { Waiting, RetryButton } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry
import { FdInfo, useFdDrawer } from "./Kit";   // task #748: the (i) dots on the weekly strip

export type FundsData = { holdings: MfHolding[]; a?: FundsAnswer; loading: boolean; failed: boolean; noPlan: boolean; today: string; sample: boolean };

const todayIst = () => new Date(Date.now() + 5.5 * 3600e3).toISOString().slice(0, 10);

/** The member's funds (the same cached answer Your money reads) and their category quarters this week. */
export function useFunds(on: boolean, pf: string): FundsData {
  const mf = useMfPortfolio(on, pf);
  const holdings = useMemo(() => mf.data?.holdings ?? [], [mf.data]);
  const codes = useMemo(() => [...new Set(holdings.map((h) => h.code))].sort((x, y) => x - y), [holdings]);
  const q = useQuery({ queryKey: ["me-funds-week", codes.join(",")], enabled: codes.length > 0, staleTime: 30 * 60_000, retry: 1,
    queryFn: () => apiSend<FundsAnswer>("POST", "/api/me/funds-week", { codes: codes.slice(0, 300) }) });
  const noPlan = !on || mf.error?.status === 403;
  return { holdings, a: q.data, loading: on && (mf.isLoading || (codes.length > 0 && q.isLoading)), failed: !!mf.error && !noPlan, noPlan,
    today: q.data?.today ?? todayIst(), sample: noPlan || (!!mf.data && holdings.length === 0) };
}

/** The header's chip ("Sample funds" while the card shows samples, else the seven days it covers) and ⋯ menu. */
export function FundsTools({ d, menu }: { d: FundsData; menu: ReactNode }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [open]);
  return (
    <div className="fd-m-tools fd-w-tools">
      {d.sample ? <span className="fd-asof" title="Generic sample funds: add your own to see theirs">Sample funds</span>
        : !d.loading && <span className="fd-asof" title="Today and the six days after">{weekChip(d.today)}</span>}
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for Your funds this week" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="more" size={16} /></button>
        {open && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setOpen(false)}>{menu}</div>}
      </div>
    </div>
  );
}

const Part = ({ k, children }: { k: string; children: ReactNode }) => <div className="fd-fr"><p className="fd-wsh">{k}</p>{children}</div>;
const SIP_K = "SIP debits this week · keep the money in the bank a day before";

function Sample({ noPlan }: { noPlan: boolean }) {
  return (
    <div className="fd-fstk">
      <Part k={SIP_K}>
        <ul className="fd-sipl">{SAMPLE_SIPS.map((s) => <li key={s.name}><span className="fd-wn"><b>{s.name}</b><small>{s.plan}</small></span><span className="fd-sipa">{rupees0(s.amount)}</span><em className="fd-pill">{s.when}</em></li>)}</ul>
      </Part>
      <Part k="Fund manager changed"><p className="fd-fp"><b>Small cap fund</b> · a new co-manager from 1 Dec; the lead manager stays.</p></Part>
      <Part k="Slipped in its category"><p className="fd-fp"><b>Large cap fund</b> · 1-year return moved from the top quarter to the second quarter of its category.</p></Part>
      <p className="fd-wfine">{noPlan ? "Samples: your own funds need a plan that includes the MF portfolio." : "Samples: add your mutual funds, with the day of each buy, to see your own SIPs and changes here."}</p>
      <div className="fd-ft">{noPlan ? <Link to="/plans">See plans →</Link> : <Link to="/mf-portfolio">Add your mutual funds →</Link>}</div>
    </div>
  );
}

/** The card's body. */
export function FundsBody({ d }: { d: FundsData }) {
  if (d.loading) return <Waiting className="fd-wnone">Loading your funds…</Waiting>;
  if (d.sample) return <Sample noPlan={d.noPlan} />;
  if (d.failed) return <><p className="fd-wnone">Your funds could not be loaded. <RetryButton /></p><div className="fd-ft"><Link to="/mf-portfolio">Open MF portfolio →</Link></div></>;
  const sips = sipsThisWeek(d.holdings, d.today), slips = slipsOf(d.a, d.holdings), a = d.a;
  return (
    <div className="fd-fstk">
      <Part k={SIP_K}>
        {sips.length ? <ul className="fd-sipl">{sips.map((s) => (
          <li key={s.code}><Link to={`/funds/${s.code}`} title={`Read from your buys: about the ${ordinal(s.day)} of each month`}>
            <span className="fd-wn"><b>{s.name}</b><small>{s.plan}</small></span><span className="fd-sipa" data-p1-hide="">{rupees0(s.amount)}</span><em className="fd-pill fd-hot">{dm(s.date)}</em></Link></li>))}</ul>
          : <p className="fd-fp">No SIP debit due this week. A SIP shows here once two monthly buys of the same amount are added with their dates.</p>}
      </Part>
      <Part k="Fund manager changed">
        <p className="fd-fp">{a?.managers.why ?? "Fund manager history is not stored yet."} Each fund's page lists its current managers.</p>
      </Part>
      <Part k="Slipped in its category">
        {a?.locked ? <p className="fd-fp">How your funds moved in their category comes with the Mutual Fund Score, on the Gold plan. <Link className="fd-go" to="/plans">See plans →</Link></p>
          : !a ? <p className="fd-fp">Category ranks could not be loaded. <RetryButton /></p>
          : slips.length ? <ul className="fd-fsl">{slips.map((s) => (
            <li key={s.code}><b>{s.name}</b> · Mutual Fund Score rank moved from the {quarterWord(s.was)} to the {quarterWord(s.now)} of its category ({s.rank} of {s.of}).{" "}
              <Link className="fd-go" to={`/funds/${s.code}/similar`}>Compare with its category →</Link></li>))}</ul>
          : <p className="fd-fp">None of your funds slipped a quarter in its category this week.</p>}
        {a && !a.locked && <p className="fd-wfine">{a.asOf ? `Mutual Fund Score ranks in each category and plan, week to ${dm(a.asOf)}; against the week before.` : "No Mutual Fund Score rank for your funds this week."}</p>}
      </Part>
      <div className="fd-ft"><Link to="/mf-portfolio">Open MF portfolio →</Link></div>
    </div>
  );
}

/** Task #748 (pack 01 §5): the Mutual funds tab's top strip "THIS WEEK · 15 TO 21 DEC": SIP debits, manager changes and funds that slipped in their
 *  category, one cell each (the full weekly checks open in the side panel). */
export function FundsWeekStrip({ d }: { d: FundsData }) {
  const drw = useFdDrawer(), onOpen = () => drw.open({ title: "Your funds this week", body: <FundsBody d={d} /> });
  if (d.loading || d.sample) return null;
  if (d.failed) return <p className="fd-mfevs fd-mfevs-n" role="status">This week's fund checks could not be loaded. <RetryButton /></p>;
  const sips = sipsThisWeek(d.holdings, d.today), a = d.a, slips = a && !a.locked ? slipsOf(a, d.holdings) : [];
  const sip = sips.length ? `${sips.length} due · first ${dm(sips[0].date)}` : "None due";
  const mgr = a?.managers.available ? "None recorded" : "Not stored yet";
  const slip = a?.locked ? "With the Gold plan" : !a ? "Could not be loaded" : slips.length ? `${slips.length} ${slips.length === 1 ? "fund" : "funds"}` : "None";
  const cell = (icon: "calendar" | "users" | "tag", k: string, v: string, tip?: string) => (
    <div className="fd-mfev"><span className="fd-mfev-i" aria-hidden="true"><Icon name={icon} size={16} /></span>
      <div><span className="fd-mfev-k">{k}{tip && <> <FdInfo about={k} text={tip} /></>}</span><b>{v}</b></div></div>);
  return (
    <div className="fd-mfevs">
      <span className="fd-lbl">This week · {weekChip(d.today)}</span>
      {cell("calendar", "SIP debits", sip, "A SIP shows here once two monthly buys of the same amount are added with their dates on the MF portfolio.")}
      {cell("users", "Manager changes", mgr)}
      {cell("tag", "Slipped in category", slip, "A fund whose Mutual Fund Score rank fell a quarter this week, against its own category.")}
      <button type="button" className="fd-lk fd-mfev-go" onClick={onOpen}>The week's fund checks <span aria-hidden="true">→</span></button>
    </div>);
}

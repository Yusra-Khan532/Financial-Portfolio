// Task #716: the details panel (right drawer, 520 wide), the pack's src/components/IpoDrawer.jsx: ‹ › and ×, the header with ☆ Watch, the badges,
// the minimum amount written out, the lot calculator (₹2 lakh retail limit for Mainboard only; SME shows the offer-document note), key dates,
// demand, GMP (unofficial), issue facts and, where the API sends them, the issue breakdown, promoter holding, lead managers and documents.
// Kept from the page before (task #307): the subscription split by investor category, the objects of the issue, About, the listing-day arithmetic
// for a listed issue, the provider's own minimum when no lot size is sent, the as-of time and the source. Keyboard: Esc closes, Tab stays inside,
// focus starts on Close and returns to the card; the page behind does not scroll.
import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../lib/api";
import { useAuthMaybe } from "../lib/auth";
import type { CalFeed } from "../components/CalendarSync";
import { asOf } from "../pages/IpoDrawer";
import { GMP_BOX, STATUS } from "./content";
import { crore, daysBetween, fmtDate, fmtDay, gmpText, inr, initials, lotMaths, lots, money, nextEvent, pct, price, priceLabel, subsNote, subsWidth, times, type Detail } from "./model";
import { I, Icon, Meter, Tile } from "./parts";
import { Layer } from "./Compare";
import { ReadDrhp } from "../components/ipo/ReadDrhp";

const SPLIT: [keyof NonNullable<Detail["split"]>, string][] = [["qib", "Qualified institutional buyers"], ["nii", "Non-institutional investors"], ["retail", "Retail investors"], ["employees", "Employees"], ["shareholders", "Shareholders"]];
const statusOf = (s: Detail["status"]) => (s === "not_listed" ? { label: "Not listed", color: "var(--ipd-tx2)", tint: "var(--ipd-infoT)" } : STATUS[s]);
const when = (today: string, i: Detail) => (i.status === "listed" ? `Listed ${fmtDate(i.listsOn)}` : i.status === "not_listed" ? "No listing date 15 days after the close" : nextEvent(today, i as Parameters<typeof nextEvent>[1]));

/** "Add dates to calendar": the member's own FinLit calendar in Google Calendar; a visitor signs in first. */
function CalendarButton() {
  const auth = useAuthMaybe(), loc = useLocation();
  if (!auth?.user) return <Link className="ipd-btn ipd-btn--sm" to={`/login?next=${encodeURIComponent(loc.pathname + loc.search)}`} title="Sign in to add IPO dates to your Google Calendar">Add dates to calendar</Link>;
  return <MemberCalendarButton />;
}
function MemberCalendarButton() {
  const q = useQuery<CalFeed>({ queryKey: ["me", "calendar"], queryFn: () => apiGet("/api/me/calendar"), staleTime: 10 * 60_000, retry: 1 });
  if (!q.data) return <button type="button" className="ipd-btn ipd-btn--sm" disabled>{q.isError ? "Calendar link not available just now" : "Preparing your calendar link…"}</button>;
  return <a className="ipd-btn ipd-btn--sm" href={q.data.google} target="_blank" rel="noopener noreferrer" title="Every IPO date in your FinLit calendar, in Google Calendar">Add dates to calendar</a>;
}

export function IpoDetails({ ipo: i, today, position, total, onPrev, onNext, onClose, watched, onWatch, onGmp, from }: {
  ipo: Detail; today: string; position: number; total: number; onPrev: () => void; onNext: () => void; onClose: () => void;
  watched: boolean; onWatch: () => void; onGmp?: (i: Detail) => void; from: { from: string };
}) {
  const ref = useRef<HTMLElement>(null);
  const [n, setN] = useState(1);
  useEffect(() => { setN(1); }, [i.id]);
  useEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    ref.current?.querySelector<HTMLElement>("[data-autofocus]")?.focus();
    return () => { document.body.style.overflow = prev; };
  }, []);
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", k);
    return () => document.removeEventListener("keydown", k);
  }, [onClose]);
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key !== "Tab" || !ref.current) return;
    const f = [...ref.current.querySelectorAll<HTMLElement>("button:not(:disabled), a[href]")], first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  };
  const S = statusOf(i.status), F = i.facts, calc = lotMaths(i, n), at = asOf(i.updatedAt);
  const dates: [string, string | null][] = [["Issue opens", i.opensOn], ["Issue closes", i.closesOn], ...(F.allotmentOn ? [["Allotment", F.allotmentOn]] as [string, string][] : []),
    ...(F.refundsOn ? [["Refunds", F.refundsOn]] as [string, string][] : []), ...(F.creditOn ? [["Shares credited", F.creditOn]] as [string, string][] : []), ["Listing", i.listsOn]];
  const facts: [string, string][] = [["Board", i.board === "sme" ? "SME" : "Mainboard"], ["Exchange", i.exchanges.join(", ") || "Not stated"], ["Sector", i.sector || "Not stated"], ["Symbol", i.symbol || "Not stated"],
    [priceLabel(i), price(i)], ["Market lot", i.lotSize ? `${lots(i.lotSize)} shares` : "Not announced"], ["Issue size", crore(i.issueSizeCr)],
    ["Issue type", F.issueType || "Not stated"], ["Face value", F.faceValue != null ? money(F.faceValue) : "Not stated"], ["Registrar", F.registrar || "Not stated"]];
  const breakdown = ([["Fresh issue", F.freshIssueCr != null ? crore(F.freshIssueCr) : null], ["Offer for sale", F.ofsCr != null ? crore(F.ofsCr) : null],
    ["Promoter holding before", F.promoterBefore != null ? F.promoterBefore.toFixed(2) + "%" : null], ["Promoter holding after", F.promoterAfter != null ? F.promoterAfter.toFixed(2) + "%" : null]] as [string, string | null][])
    .filter((x): x is [string, string] => !!x[1]);
  const split = i.split ? SPLIT.filter(([k]) => i.split![k] != null) : [];
  const fuller = breakdown.length > 0 || F.leadManagers.length > 0 || F.documents.length > 0;
  const name = i.name;
  return (
    <Layer>
      <button type="button" className="ipd-ov" aria-label="Close details" tabIndex={-1} onClick={onClose} />
      <aside ref={ref} className="ipd-drawer" role="dialog" aria-modal="true" aria-labelledby="ipd-drawer-title" onKeyDown={onKey}>
        <div className="ipd-drawer__bar">
          <span className="ipd-lbl">IPO details · <span className="ipd-num">{position} of {total}</span></span>
          <button type="button" className="ipd-ic ipd-ic--sm" aria-label="Previous IPO" onClick={onPrev} disabled={position <= 1}><Icon d={I.left} size={14} /></button>
          <button type="button" className="ipd-ic ipd-ic--sm" aria-label="Next IPO" onClick={onNext} disabled={position >= total}><Icon d={I.right} size={14} /></button>
          <button type="button" className="ipd-ic ipd-ic--sm" aria-label="Close" onClick={onClose} data-autofocus><Icon d={I.close} size={14} /></button>
        </div>
        <div className="ipd-drawer__body ipd-scr">
          <div className="ipd-bh">
            <Tile size={44}>{initials(name)}</Tile>
            <div className="ipd-bh__t"><h2 id="ipd-drawer-title" className="ipd-bh__n">{name}</h2>
              <div className="ipd-nm__s ipd-num">{[i.sector, i.board === "sme" ? "SME" : "Mainboard", i.exchanges.join(" / "), i.symbol].filter(Boolean).join(" · ")}</div></div>
            <button type="button" className="ipd-btn ipd-btn--sm" aria-pressed={watched} onClick={onWatch}>{watched ? "★ Watching" : "☆ Watch"}</button>
          </div>
          <div className="ipd-row"><span className="ipd-badge" style={{ background: S.tint, color: S.color }}><i style={{ background: S.color }} />{S.label}</span>
            <span className="ipd-qb">{i.board === "sme" ? "SME" : "Mainboard"}</span><span className="ipd-muted-s">{when(today, i)}</span></div>

          {i.move && (
            <div className="ipd-onr ipd-box" aria-label="Listing-day performance">
              <div className="ipd-lbl">Listing-day performance</div>
              <div className="ipd-big ipd-num" style={{ color: i.move.pct > 0 ? "var(--ipd-pos)" : i.move.pct < 0 ? "var(--ipd-neg)" : "var(--ipd-tx)" }}>{pct(i.move.pct)}</div>
              <div className="ipd-sub">Listing price {money(i.move.listing)} compared with the {i.move.basis} {money(i.move.issue)}: {i.move.rupees >= 0 ? "+" : "−"}₹{Math.abs(i.move.rupees).toFixed(2)} per share. Listing price compared with the issue price; not a return on any investment.</div>
            </div>
          )}

          <div className="ipd-onr ipd-box"><div className="ipd-lbl">Minimum amount to apply</div>
            <div className="ipd-big ipd-num">{i.minInvestment != null ? inr(i.minInvestment) : i.minProvided != null ? inr(i.minProvided) : "—"}</div>
            <div className="ipd-sub">{calc && i.lotSize && i.priceHigh ? `${lots(i.lotSize)} shares (one lot) × ${money(i.priceHigh)} (upper end of the price band) = ${inr(i.minInvestment)}`
              : i.minProvided != null ? "As given by the data provider; the lot size has not been sent, so the sum cannot be shown."
                : i.lotSize ? "The price band has not been announced yet, so the minimum amount is not known." : "The lot size has not been announced yet, so the minimum amount is not known."}</div></div>

          {calc && (
            <div className="ipd-calc">
              <div className="ipd-calc__h"><span className="ipd-lbl">Lot calculator</span><span className="ipd-muted-s">at the upper end of the band</span></div>
              <div className="ipd-calc__r">
                <button type="button" className="ipd-ic" aria-label="One lot fewer" onClick={() => setN(Math.max(1, n - 1))} disabled={n <= 1}>−</button>
                <div className="ipd-calc__n"><div className="ipd-big ipd-num">{n}</div><div className="ipd-muted-s">{n === 1 ? "lot" : "lots"}</div></div>
                <button type="button" className="ipd-ic" aria-label="One lot more" onClick={() => setN(Math.min(99, n + 1))} disabled={n >= 99}>+</button>
                <div className="ipd-calc__amt"><div className="ipd-amt ipd-num">{inr(calc.amount)}</div><div className="ipd-muted-s ipd-num">{lots(calc.shares)} shares</div></div>
              </div>
              {!calc.sme && <span className="ipd-meter" title="Share of the ₹2 lakh retail limit"><span className="ipd-meter__fill" style={{ width: `${calc.fill}%`, background: calc.over ? "var(--ipd-warn)" : "var(--ipd-acc)" }} /></span>}
              <div className="ipd-muted-s" aria-live="polite">{calc.note}</div>
            </div>
          )}

          <div>
            <div className="ipd-lbl ipd-gap8">Key dates</div>
            <div className="ipd-tl">{dates.map(([k, d]) => { const x = d ? daysBetween(today, d) : 1; return <div key={k} className={`ipd-tlr ${x < 0 ? "is-done" : x === 0 ? "is-now" : ""}`}><span className="ipd-tld" /><span className="ipd-tl__k">{k}</span><span className="ipd-num ipd-tl__v">{fmtDay(d)}</span></div>; })}</div>
            {!(F.allotmentOn && F.refundsOn && F.creditOn) && <div className="ipd-muted-s ipd-mt8">{F.allotmentOn || F.refundsOn || F.creditOn ? "The other allotment, refund and credit dates have" : "Allotment, refund and credit dates have"} not been sent by the data provider yet.</div>}
          </div>

          <div>
            <div className="ipd-lbl ipd-gap8">Demand so far</div>
            <Meter width={subsWidth(i.subscribedX)} />
            <div className="ipd-dem"><span className="ipd-num ipd-dem__v">{i.subscribedX == null ? (i.status === "upcoming" ? "Not open yet" : "Not recorded") : times(i.subscribedX)}</span>
              <span className="ipd-muted-s">{subsNote({ ...i, status: i.status === "upcoming" ? "upcoming" : "open" })}</span></div>
            {split.length > 0 && <table className="ipd-split"><caption className="ipd-sr">Times subscribed by investor category</caption>
              <tbody>{split.map(([k, l]) => <tr key={k}><th scope="row">{l}</th><td className="ipd-num">{times(i.split![k])}</td></tr>)}</tbody></table>}
          </div>

          <div className="ipd-gmpbox"><div className="ipd-gmp__r"><span className="ipd-lbl">Latest GMP · unofficial</span><span className="ipd-num ipd-dem__v">{i.gmp ? gmpText(i.gmp) : "Not recorded"}</span></div>
            <div className="ipd-muted-s ipd-mt4">{GMP_BOX}{i.gmp ? "" : " InvestorGain has no figure on record for this issue."}</div>
            {i.gmp && onGmp && <button type="button" className="ipd-lnk ipd-mt4" onClick={() => onGmp(i)}>How close GMP came for past listings →</button>}</div>

          <div>
            <div className="ipd-lbl ipd-gap8">Issue facts</div>
            <div className="ipd-facts">{facts.map(([k, v]) => <div key={k} className="ipd-fact"><span>{k}</span><span className="ipd-num">{v}</span></div>)}</div>
          </div>

          {fuller ? (
            <div>
              {breakdown.length > 0 && <><div className="ipd-lbl ipd-gap8">Issue breakdown &amp; promoters</div>
                <div className="ipd-kv">{breakdown.map(([k, v]) => <div key={k} className="ipd-onr ipd-kvb"><div className="ipd-lbl">{k}</div><div className="ipd-num ipd-kv__v">{v}</div></div>)}</div></>}
              {F.leadManagers.length > 0 && <><div className={`ipd-lbl ipd-gap8 ${breakdown.length ? "ipd-mt16" : ""}`}>Lead managers</div>
                <div className="ipd-row">{F.leadManagers.map((l) => <span key={l} className="ipd-qb">{l}</span>)}</div></>}
              {F.documents.length > 0 && <><div className={`ipd-lbl ipd-gap8 ${breakdown.length || F.leadManagers.length ? "ipd-mt16" : ""}`}>Documents</div>
                <div className="ipd-row">{F.documents.map((d) => <a key={d.label} className="ipd-btn ipd-btn--sm" href={d.url} target="_blank" rel="noopener noreferrer">{d.label}</a>)}</div></>}
            </div>
          ) : <div className="ipd-dashed">Registrar, lead managers, issue breakdown, promoter holding and the prospectus have not been sent by the data provider for this issue yet.</div>}

          {F.objectives.length > 0 && <div><div className="ipd-lbl ipd-gap8">Objects of the issue</div><ul className="ipd-ul">{F.objectives.map((o) => <li key={o}>{o}</li>)}</ul></div>}
          {F.about && <div><div className="ipd-lbl ipd-gap8">About</div><p className="ipd-p">{F.about}</p></div>}
          {(i.note || at || i.source) && <div className="ipd-muted-s">{[i.note, at && `Data as of ${at}`, i.source && `Source: ${i.source}`].filter(Boolean).join(" · ")}</div>}
        </div>
        <div className="ipd-drawer__foot">
          {i.recordId ? <Link className="ipd-btn ipd-btn--p ipd-btn--sm" to={`/ipo/${i.recordId}`} state={from}>Full report →</Link>
            : <><button type="button" className="ipd-btn ipd-btn--p ipd-btn--sm" disabled aria-describedby="ipd-noreport">Full report →</button>
              <span className="ipd-muted-s ipd-foot-why" id="ipd-noreport">No full report yet: this issue is not in FinLit's IPO record.</span></>}
          <ReadDrhp id={i.recordId} name={i.name} className="ipd-btn ipd-btn--sm" />
          <CalendarButton />
        </div>
      </aside>
    </Layer>
  );
}

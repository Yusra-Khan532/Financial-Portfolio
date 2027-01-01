// The stock page's first dashboard: FinLit Prism, FinLit's only company score (task #283), full width (Hero.tsx).
// Compact by design: one row each for the header, the score (prism glyph + words), the parts (tiles) and a footer. Task #216: the "What supports and weighs on the rating" drop-down and "Show full breakdown" are gone, for every plan.
// Gold members (and everyone on a free example company) see the newest stored rating; others see a locked teaser.
// A company with no stored rating is calculated automatically when the page opens. Anything unexpected hides the half and the score fills the row.
import { useContext, useEffect, useRef } from "react";
import { Link } from "react-router";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Icon } from "../lib/icons";
import { inputsLine, notRatedLede } from "../lib/prism";
import { dateIN } from "../lib/format";
import { useGold } from "../lib/premium";
import { Gate, LockTier, OpenAccess } from "../components/Gate";
import { parseTechnical } from "../lib/prismTechnical";
import { PrismGlyph } from "../components/prism/shared/PrismGlyph";
import { STATUS, generateFailure, generatePrism, prismSummary, usePrismLatest, type PrismCardState, type PrismLatest } from "./PrismCard";
import { PRISM_NOTE, PRISM_PARTS, PRISM_POINTS } from "./prismWords";
import { CardSkeleton, FundamentalSection, TechnicalSection } from "./PrismCardView";
import { PrismAiSummary } from "./PrismAiSummary";   // task #228: the AI summary button under the two cards
import { type CardPart } from "./prismCardLogic";
import { PLAN_FOR_PRISM } from "../lib/planGates";
import { buttonClass } from "../components/ui";
import "../styles/prism-compare.css";
import "../styles/prism-card.css";
import { capFirst } from "../lib/dots";
import { OpenPrismLine } from "../components/OpenPrism";
import { useAuthMaybe } from "../lib/auth";

const STATUS_NOTE: Record<PrismLatest["rating"]["status"], string> = {
  RATED: "Enough of the data was available for a full rating.",
  PROVISIONAL: "Some data is missing or the record is short, so this is a first view and is shown at most as Healthy.",
  "NOT RATED": "The overall rating is withheld.",
};
/** The parts to draw, from the data: the four of the model, and a technical part the moment the model sends one. */
/** QA of 23 Nov (task #328): the card's date says what it is, the day this company's report was calculated; the technical view names its own
 *  price day, and the screener header shows the newest day across all companies, so the three can differ without any of them being wrong. */
export const prismCalcLabel = (at: string | null | undefined): string => (at ? `Prism report calculated ${dateIN(at)}` : "Prism report");

export function partsOf(r: PrismLatest["rating"]): { parts: CardPart[]; technicalSoon: boolean } {
  const rated = r.status !== "NOT RATED";   // the model withholds category scores for a company it did not rate; so do we
  const parts: CardPart[] = PRISM_PARTS.map(([k, name, color]) => ({ key: k, name, color, value: rated ? r.parts?.[k] ?? null : null }));
  const tech = rated ? r.parts?.technical : undefined;
  if (tech !== undefined) parts.push({ key: "technical", name: "Technical", color: "--p-tech", value: tech });
  return { parts, technicalSoon: !parts.some((p) => p.key === "technical") };
}

/** The rating's status words under the score: why it is provisional or not rated, and how complete the data is. Nothing for a full rating. */
export function StatusWords({ r, symbol }: { r: PrismLatest["rating"]; symbol: string }) {
  const inp = inputsLine(r);
  if (r.status === "RATED" && !inp) return null;
  return (
    <div className="dk-words">
      {r.status !== "RATED" && <p className={"dk-note" + (r.status === "NOT RATED" ? " why" : "")}>{r.status === "NOT RATED" ? notRatedLede(r) : STATUS_NOTE[r.status]}</p>}
      {inp && <p className={"dk-cov" + (inp.ok ? "" : " held")}><Icon name={inp.ok ? "check" : "info"} />{inp.text}{inp.note ? <span className="dk-cov-n"> · {capFirst(inp.note)}</span> : null} · <Link to="/glossary#coverage-prism">what this means</Link>{r.status === "NOT RATED" && <> · <Link to={`/prism/${encodeURIComponent(symbol)}`}>Why is this not rated?</Link></>}</p>}
      {!inp && r.status === "NOT RATED" && <p className="dk-cov held"><Icon name="info" /><Link to={`/prism/${encodeURIComponent(symbol)}`}>Why is this not rated?</Link></p>}
    </div>
  );
}

function Body({ state, symbol, statement, name }: { state: Exclude<PrismCardState, { kind: "locked" | "hidden" }>; symbol: string; statement: string; name: string }) {
  const qc = useQueryClient(), signedIn = !!useAuthMaybe()?.user, member = useGold() || signedIn;   // task #961: a visitor reads the stored report of an open company; ordering a calculation needs an account
  const run = useMutation({
    mutationFn: (refresh: boolean) => generatePrism(symbol, statement, refresh),
    onSuccess: (report) => { const next: PrismCardState = { kind: "report", report }; qc.setQueryData(["prism-latest", symbol, statement], next); qc.invalidateQueries({ queryKey: ["prism", "latest", symbol] }); },
  });
  const busy = run.isPending;
  // A company with no stored rating is calculated as soon as the page opens (once per company; a failure shows its message and a retry button).
  const started = useRef("");
  const key = `${symbol}|${statement}`;
  useEffect(() => {
    if (member && state.kind === "none" && started.current !== key && !run.isPending) { started.current = key; run.mutate(false); }
  }, [member, state.kind, key]);   // eslint-disable-line react-hooks/exhaustive-deps
  const status = busy ? <p className="pz-busy" role="status"><span className="pzs-spin" aria-hidden="true" />Calculating the rating from the latest filings and prices. This usually takes under half a minute; you can keep reading.</p>
    : run.isError ? <p className="pz-err" role="alert"><Icon name="alert" />{generateFailure(run.error)}</p> : null;
  if (state.kind === "none") return (
    <div className="dk-empty">
      <PrismGlyph parts={PRISM_PARTS.map(([k, n, c]) => ({ key: k, name: n, value: null, color: c }))} score={null} size={120} />
      <div className="dk-empty-t">
        <h3>{name} is not rated on FinLit Prism yet</h3>
        <p>Prism rates a company's financial health in four parts: Growth & Profitability, Valuation, Quality and Safety index. It reads the latest filings and prices, which usually takes under half a minute the first time. It is being calculated now and the result then stays stored here.</p>
        <div className="dk-empty-a">
          {member && <button className={buttonClass("prism", "sm", "dk-b")} disabled={busy} onClick={() => run.mutate(false)}>{busy ? "Calculating…" : run.isError ? "Try again" : "Calculate FinLit Prism"} <Icon name="arrow" /></button>}
          <Link className="pzs-link" to={`/prism/${encodeURIComponent(symbol)}`}>Open the Prism page for {symbol}</Link>
        </div>
        {status}
      </div>
    </div>
  );
  const rep = state.report, r = rep.rating;
  const { parts } = partsOf(r);
  return (
    <>
      {/* task #312 (developer file 20, change 3): the AI summary is the first thing in the card, not a row 996 px down after both panels */}
      <PrismAiSummary symbol={symbol} name={name} r={r} parts={parts} a={parseTechnical(rep.technicalAssessment)} scoredAt={rep.completedAt || rep.createdAt} review={rep.review} />
      <div className="pcx-body" role="group" aria-label={prismSummary(r)}>
        <FundamentalSection r={r} parts={parts} report infos>
          <StatusWords r={r} symbol={symbol} />
        </FundamentalSection>
        <TechnicalSection a={parseTechnical(rep.technicalAssessment)} report={rep} onRecalculate={member ? () => run.mutate(true) : undefined} busy={busy}
          foot={<div className="dk-cta"><span className="pcx-upd" title="The day this company's Prism report was calculated. The technical view above names the last trading day its prices run to; the screener's header shows the newest day of any company.">{prismCalcLabel(rep.completedAt || rep.createdAt)}</span><Link className={buttonClass("prism", "sm", "dk-b")} to={`/prism/${encodeURIComponent(symbol)}`}>Open the full Prism report <Icon name="arrow" /></Link></div>} />
      </div>
      {status}
    </>
  );
}

/** What stands behind the unlock panel: the names of the four parts, no figure (task #961 fix 5: a made-up score beside a real company's name reads as its own). */
export const LockedParts = () => <ul className="pcx-locked" aria-label="The four parts of Prism Fundamental">{PRISM_PARTS.map(([k, name]) => <li key={k}>{name}</li>)}</ul>;

export function PrismCompare({ symbol, name, statement }: { symbol: string; name: string; statement: string }) {
  const gold = useGold();
  const open = useContext(OpenAccess);
  const q = usePrismLatest(symbol, statement, gold || open);
  const state: PrismCardState | undefined = !gold && !open ? { kind: "locked" } : q.isError ? { kind: "hidden" } : q.data;
  // The server and this page disagree about the plan: say nothing rather than show a lock to a member.
  if (state?.kind === "hidden" || (state?.kind === "locked" && gold)) return null;
  // task #502 (dev-44 R21): the rating's status (Rated, Provisional rating, Not rated) sits in the card's header next to GOLD and Consolidated; it was a
  // lone pill centred under the fundamental gauge
  const head = (note?: string, st?: PrismLatest["rating"]["status"]) => <header className="dk-head"><div className="dk-ht"><span className="eyebrow">FinLit Prism</span><LockTier tier="gold" />{note && <span className="dk-chip">{note}</span>}{st && <span className={"dk-chip pz-status " + st.toLowerCase().replace(" ", "-")}>{STATUS[st]}</span>}</div><div className="dk-hm"><Link to="/glossary#finlit-prism">What the score means</Link></div></header>;
  return (
    <section className="report dk-card pz-right" id="prism" aria-label={`FinLit Prism for ${name}`}>
      {state?.kind === "locked" ? (
        <OpenAccess.Provider value={false}>
          <Gate tier={PLAN_FOR_PRISM} title="Unlock FinLit Prism" points={PRISM_POINTS} more={<OpenPrismLine />}>
            {head()}
            <div className="dk-body"><div className="pcx-body"><LockedParts /></div></div>
          </Gate>
        </OpenAccess.Provider>
      ) : (
        <>
          {head(state?.kind === "report" ? (state.report.statementType === "standalone" ? "Standalone" : "Consolidated") : undefined, state?.kind === "report" ? state.report.rating.status : undefined)}
          <div className="dk-body">
            {!state ? <CardSkeleton /> : <Body state={state} symbol={symbol} statement={statement} name={name} />}
          </div>
        </>
      )}
      <p className="dk-comp disc"><Icon name="info" /><span>{PRISM_NOTE}</span></p>
    </section>
  );
}


/** The Prism sub-section of "Pros and cons": what holds up and what weighs on each part, and what data was missing. Gold members, when a report is stored. */
export function PrismMethod({ symbol, statement }: { symbol: string; statement: string }) {
  const gold = useGold();
  const open = useContext(OpenAccess);
  const q = usePrismLatest(symbol, statement, gold || open);
  const rep = q.data?.kind === "report" ? q.data.report : null;
  const parts = rep?.review?.parts ?? [];
  if (!rep || !parts.length) return null;
  const miss = rep.review?.completeness;
  return (
    <div className="card acc pz-method" id="prism-method">
      <div className="card-h"><h3><span className="ci"><Icon name="layers" /></span>Prism Fundamental: pros and cons by part</h3><span className="s">{prismSummary(rep.rating)}</span></div>
      <div className="pz-mgrid">
        {parts.map((p) => (
          <div key={p.key} className="pcb">
            <h4>{p.name}</h4>
            {(p.pros?.length ?? 0) + (p.cons?.length ?? 0) === 0 && <p className="faint">Nothing stands out here.</p>}
            {!!p.pros?.length && <ul className="pz-l pro">{p.pros.map((i) => <li key={i.metric}><Icon name="check" /><span><b>{i.label}</b> <small>{i.summary}</small></span></li>)}</ul>}
            {!!p.cons?.length && <ul className="pz-l con">{p.cons.map((i) => <li key={i.metric}><Icon name="alert" /><span><b>{i.label}</b> <small>{i.summary}</small></span></li>)}</ul>}
          </div>))}
      </div>
      {miss && !miss.complete && miss.items.length > 0 && (
        <div className="pz-miss"><h4>Data that was missing</h4><ul>{miss.items.slice(0, 8).map((i) => <li key={i.label}><b>{i.label}</b> <small>{i.treatment || i.reason}</small></li>)}</ul></div>
      )}
      <p className="faint" style={{ fontSize: "var(--fs-13)", margin: "12px 0 0" }}>{PRISM_NOTE} <Link to={`/prism/${encodeURIComponent(symbol)}`}>Open the full Prism report</Link></p>
    </div>
  );
}

// Small shared pieces of the mutual fund pages: a glossary hint, a return figure with its reason, the source / disclaimer footer, the "not available yet" panel.
import { Icon } from "../lib/icons";
import { TERMS, type Term } from "../lib/glossary";
import { Info } from "../components/Info";
import { dateIN, dateFormat } from "../lib/format";
import { AMFI_RISK_LINE, DISCLAIMER, MIRROR_LABEL, pctText, tone, type Facts, type FundDetail } from "../lib/mf";
import "../styles/task373.css";   // task #377: the Disclaimer drop-down shares the screener's look (task #373)
import "../styles/task377.css";   // task #377: the folded footer box on the Mutual funds list
import { capFirst } from "../lib/dots";

const termById = (id: string): Term | undefined => TERMS.find((t) => t.id === id);

/** A word with an (i) button that explains it in plain English, from the site glossary. Renders just the word if the term is unknown. */
/** A word with its glossary "i". With `box` (a chip's classes), the word sits in that box and the "i" follows OUTSIDE it (task #288: an "i" inside a 24px
 *  chip filled its height and crowded its edge). */
export function GTerm({ id, children, box }: { id: string; children: React.ReactNode; box?: string }) {
  const t = termById(id);
  const word = box ? <span className={box}>{children}</span> : children;
  if (!t) return <>{word}</>;
  return <span className={"mf-term" + (box ? " mf-term-out" : "")}>{word}<Info g={{ key: t.id, label: t.term, what: t.meaning, read: t.how, formula: t.formula || undefined, note: t.finlit || undefined }} /></span>;
}

/** A percent figure coloured by sign, or a dash with the reason it is missing (readable on touch and by screen readers, not only on hover). */
export function Fig({ v, why, d = 2, plus = true, plain = false }: { v: number | null | undefined; why?: string | null; d?: number; plus?: boolean; plain?: boolean }) {
  if (v == null) return <span className="mf-na" title={why || undefined} aria-label={why ? `No figure. ${why}` : "No figure"}>—</span>;
  return <span className={plain ? "" : tone(v)}>{pctText(v, d, plus)}</span>;
}

/** Source, data date, last update and the standing disclaimer: on every page of the section. */
/** Task #377 (team, 24 Nov 2026): with `fold` (the Mutual funds list), the box is named "Disclaimer" and is a drop-down, closed at first, the same as
 *  the screener's (task #373, styles/task373.css): the statutory mutual fund line stays in view in the closed row, the rest opens below. */
/** Task #542 (M62): the data date is the date of the NAV in use: `nav` (a fund's own NAV date, on its pages) or the server's facts, which give the day most
 *  schemes' latest NAV is for (liquid funds' NAVs dated a day ahead no longer set it). */
export function Foot({ facts, history, fold = false, nav }: { facts?: Facts | null; history?: FundDetail["history"] | null; fold?: boolean; nav?: string | null }) {
  const dataDate = nav || facts?.dataDate;
  const rest = (<>
      <p><b>{DISCLAIMER}</b></p>
      <p>
        Source: {facts?.source || "AMFI (Association of Mutual Funds in India), official NAV files"}.
        {dataDate && <> Data date: {dateIN(dataDate)} (the NAV in use).</>}
        {facts?.updatedAt && <> Last updated: {dateFormat({ day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }).format(new Date(facts.updatedAt))}.</>}
        {history?.source === "mirror" && <> {MIRROR_LABEL}.</>}
      </p>
      {history?.earlier && <p className="mf-earlier">{history.earlier.note} Earlier NAVs: AMFI data via its public mirror (api.mfapi.in), scheme code {history.earlier.oldCode}.</p>}
      {facts?.excludedAmcs && facts.excludedAmcs.length > 0 && <p className="faint">Some fund houses are not listed here (list: {facts.excludedAmcs.join(", ")}).</p>}
  </>);
  if (fold) return (
    <footer className="mf-foot mf-foot-fold" aria-label="Source and disclaimer">
      <details className="mfs-disc" data-own-disc="">
        <summary><span className="mfs-disc-k">Disclaimer</span><b className="mfs-disc-l">{AMFI_RISK_LINE}</b>
          <span className="mfs-disc-more" aria-hidden="true">Details<i className="mfs-disc-chev" /></span></summary>
        {rest}
      </details>
    </footer>);
  return (
    <footer className="mf-foot" data-own-disc="" aria-label="Source and disclaimer">
      <p className="mf-amfi">{AMFI_RISK_LINE}</p>
      {rest}
    </footer>
  );
}

/** What this section does not have yet, in one compact panel, with the reason (nothing is shown rather than guessed). */
export function NotAvailable({ items, why }: { items: string[]; why: string }) {
  return (
    <section className="card mf-na-panel" aria-labelledby="mf-na-h">
      <h3 id="mf-na-h"><span className="ci"><Icon name="info" /></span>Not available yet</h3>
      <ul className="mf-chips">{items.map((x) => <li key={x}><span className="chip ghost">{x}</span></li>)}</ul>
      <p className="muted">{why}</p>
    </section>
  );
}

// Task #281: an ETF has no Direct or Regular plan (AMFI files it under a category naming ETFs; the same rule as the server's mf.is_etf_category),
// so its plan reads "ETF", not "Plan not stated".
const ETF_CATEGORY = /\bETFs?\b|exchange\s+traded/i;
export const isEtfCategory = (category?: string | null): boolean => ETF_CATEGORY.test(category ?? "");
export const planLabel = (plan: string, category?: string | null): string =>
  plan === "Unspecified" ? (isEtfCategory(category) ? "ETF" : "Plan not stated") : plan;
/** The plan and option words a row shows ("Regular · IDCW"); task #624 (MF-37) gives the same words to the row's compare and wishlist buttons. */
export const planWords = (plan: string, option: string, category?: string | null): string =>
  planLabel(plan, category) + (option && option !== "Not stated" ? ` · ${optionWords(option)}` : "");
/** Task #624 (the Mutual funds QA audit, MF-38): AMFI's long IDCW wording as short parts, the payout frequency kept: "Monthly IDCW Payout" reads
 *  "IDCW · Monthly · Payout", and "IDCW - Payout & Re-investment of Income Distribution cum capital withdrawal optio" (AMFI's own text, cut at 80
 *  letters) reads "IDCW · Payout & Reinvestment". Any other option reads as before, without a trailing "option". */
const FREQ = /\b(daily|weekly|fortnightly|monthly|quarterly|half[- ]?yearly|annual|annually|yearly)\b/i;
export function optionWords(option: string): string {
  if (!/idcw|idwc|income distribution|dividend/i.test(option)) return capFirst(option.replace(/\s*option$/i, ""));
  const f = option.match(FREQ)?.[1], pay = /payout/i.test(option), re = /re-?invest/i.test(option);
  return ["IDCW", f && capFirst(f.toLowerCase().replace(/^half[- ]?yearly$/, "half-yearly")), pay && re ? "Payout & Reinvestment" : pay ? "Payout" : re ? "Reinvestment" : null]
    .filter(Boolean).join(" · ");
}
/** Task #624 MF-12: the line under a scheme's name (fund house · plan · option …). Each piece is kept whole, and the dot in front of each piece is
 *  hidden when that piece starts a line (the row is moved left by a dot's width inside a clipping box), so no line ends or starts with a "·"
 *  ("PPFAS ·" stood alone on its line before). The words are the same as before. */
export function MetaLine({ house, plan, option, category, extra }: { house?: string | null; plan: string; option: string; category?: string | null; extra?: React.ReactNode }) {
  const parts = [house, ...planWords(plan, option, category).split(" · ")].filter(Boolean) as string[];
  return <small className="mf-meta"><span className="mf-meta-in">{parts.map((w, i) => <span key={i} className={"mf-mp" + (i === 0 && house ? " mf-mp-house" : " mf-plan")}>{w}</span>)}{extra && <span className="mf-mp mf-mp-x">{extra}</span>}</span></small>;
}
export const PlanChip = ({ plan, option, category }: { plan: string; option: string; category?: string | null }) => <span className="mf-plan">{planWords(plan, option, category)}</span>;

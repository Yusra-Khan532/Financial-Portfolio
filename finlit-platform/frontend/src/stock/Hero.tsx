import { tradeTime } from "../lib/liveQuote";
import { ReportAlert, ReportWatch } from "./ReportWatch";   // task #660 (06-ab2, 07-ab7)
import { DropChev } from "../components/DropChev";
import { LEVELS, LEVEL_LABEL } from "../lib/taxonomy";
import { badgeView, marketCapLine, marketCapText, type Plan, type PrismInput } from "../lib/scoreBands";
import { priceBand, useTrading } from "../lib/trading";
import { Link } from "react-router";
import { Icon } from "../lib/icons";
import { MINUS, fmtDate, fmtDateTime, fmtUnit, nf, signed } from "../lib/format";
import { useUI } from "../lib/ui";
import { ThemeChips } from "./DiscoverThemes";
import { Spark } from "../charts/Small";
import { PrismCompare } from "./PrismCompare";
import { ScoreMovesCard } from "./ScoreMoves";
import { Info } from "../components/Info";
import { TIP_CAP, TIP_CLASS } from "./reportTips";
import { LeadLine } from "./Leadership";
import { type Ratios, type Summary } from "../lib/api";
import { metric } from "./derive";
import { TradingFacts } from "./TradingFacts";
import { NameDots, PrismLock } from "./HeaderScore";
import { DocLine, DocLineRoom, useCompanyDoc } from "../learn/EntryPoints";   // task #640 (E1)
import { PrismBadge } from "../components/ScoreBadge";
import { OwnModelMark } from "../components/OwnModelMark";
import { PLAN_FOR_WATCHLIST } from "../lib/planGates";
import { useReportHeader } from "./useReportHeader";
import { useClassification } from "../lib/taxonomy";
import { fmtScore, ratingWord } from "../lib/prismTechnical";
import { CoLogo } from "../components/CoLogo";
import { Fragment, useEffect, useRef, useState, type ReactNode } from "react";
import { useReportLayout, type ReportLayout } from "../lib/reportLayout";
import { PrismBox } from "./PrismBox";
import { afterDot, capFirst } from "../lib/dots";

const KPI_SPEC: [key: string, label: string, icon: string, color: string][] = [
  ["market_cap", "Market cap", "cap", "--p-growth"], ["pe", "P/E", "tag", "--p-quality"], ["pb", "P/B", "id", "--p-quality"], ["ev_ebitda", "EV/EBITDA", "gauge", "--p-quality"],
  ["dividend_yield", "Div. yield", "coins", "--gold"], ["roe", "ROE", "percent", "--p-quality"], ["roce", "ROCE", "growth", "--p-profit"], ["debt_to_equity", "Debt/Equity", "balance", "--p-balance"],
];


/** Task #197: why a headline figure has no number. Debt/Equity and EV/EBITDA are not used for banks and lenders (their debt is their raw material, see
 *  backend snapshot.NOT_FOR_LENDERS); any other blank uses the reason the server gives with the ratios, else says the data provider sent none. */
const LENDER_NA = new Set(["debt_to_equity", "ev_ebitda"]);

/** A key-figure tile's name: it may wrap after a "/" (DEBT/ EQUITY), and its i rides on the last word (.kl-end), 6 px after it, on that word's line at every
 *  width; never pinned in the tile's corner (task #542 R4). */
function KpiLabel({ label, i }: { label: string; i: ReactNode }) {
  const parts = label.split("/");
  return <span className="kl-t">{parts.map((x, n) => <Fragment key={n}>{n > 0 && <>/<wbr /></>}{n < parts.length - 1 ? <span>{x}</span> : <span className="kl-end">{x}{i}</span>}</Fragment>)}</span>;
}
/** The market value and, for a company whose share count was settled from its filing (task #935), the words that say so or why there is none. */
export function CapValue({ p }: { p: { marketCapCr: number | null; marketCapNote?: string } }) {
  return <><b title={marketCapText(p.marketCapCr) ?? undefined}>{p.marketCapCr != null ? marketCapLine(p.marketCapCr)?.replace(/^Market cap /, "") : p.marketCapNote ? "Not available" : "Not reported"}</b>
    {p.marketCapNote && <span className="hx-capn">{p.marketCapNote}</span>}</>;
}

export function blankWhy(key: string, label: string, lender: boolean | undefined, blanks?: Record<string, string>): { short: string; long: string } {
  if (lender && LENDER_NA.has(key)) return { short: "Not used for lenders", long: blanks?.[key] ?? `${label} is not shown for banks and lenders: their debt is their raw material.` };
  if (blanks?.[key]) return { short: "Not available", long: blanks[key] };
  return { short: "Not reported", long: `${label}: the data provider sent no figure for this company.` };
}

/** Task #532 L1: the Layout control at the right of the page trail. Hidden below 1,100 px (there the page is always Full view; the choice is kept). */
export function LayoutPick({ value, onPick, hidden }: { value: ReportLayout; onPick: (v: ReportLayout) => void; hidden?: boolean }) {
  return (
    <div className="lay-pick" role="group" aria-label="Layout of the top of the report" hidden={hidden || undefined}>
      <span className="lay-k">Layout</span>
      <button type="button" data-layout-pick="full" aria-pressed={value === "full"} title="The company box, then the full FinLit Prism card and the score history" onClick={() => onPick("full")}>
        <Icon name="table" size={16} />Full view</button>
      <button type="button" data-layout-pick="side" aria-pressed={value === "side"} title="The company box and the FinLit Prism scores side by side; the full card opens on request" onClick={() => onPick("side")}>
        <Icon name="compare" size={16} />Side by side</button>
    </div>
  );
}

/** The price, its change and the last trade time (or why no price is shown). */
function PriceBlock({ s }: { s: Summary }) {
  const q = s.quote, good = (q.change ?? 0) >= 0, cov = s.dataQuality.coverage;
  const gone = useTrading(s.profile.symbol).data?.notTrading;   // task #789: a listing that no longer trades says so, with since when and why
  return (
    <div className="hxd-px">
      <span className="hx-price"><span className="hx-rs">₹</span>{q.price == null ? MINUS : nf(q.price)}</span>
      {q.change != null && <span className={"chip " + (good ? "up" : "down")}>{(q.change > 0 ? "+" : q.change < 0 ? MINUS : "") + nf(Math.abs(q.change))} · {capFirst(signed(q.changePct))}</span>}
      {q.change == null && q.changeNote && <span className="cov-note" role="note">{q.changeNote}</span>}
      {q.price != null && tradeTime(q.asOf) && <span className="hx-asof" title="Time of the last trade in this price (NSE). It updates every 30 seconds while the market is open.">Last trade {tradeTime(q.asOf)}</span>}
      {q.price == null && cov && cov.reasons.length > 0 && <span className="cov-note" role="note">No price shown: {cov.reasons[0]}.</span>}
      {gone && <span className="cov-note" role="note">Not trading since {fmtDate(gone.since || gone.missingSince)}: {gone.source}. Its last price and
        market value are left out of FinLit's counts, sums and screens.</span>}
    </div>
  );
}

// task #542 (copy, item 145): the date and time in the house style, as "Last trade" writes them ("4 Dec, 3:59 pm IST", not "4 Dec, 03:59 pm IST")
const tradingLabel = (asOf: Date | null) => `Trading details · ${asOf && !Number.isNaN(+asOf) ? `NSE · ${capFirst(fmtDateTime(asOf, { year: false }))}` : "NSE"}`;

/** Task #532 B2: the industry path on one line, "Energy › Oil, Gas & Consumable Fuels › …", each level's name ("Macro sector", "Sector", …) on hover. */
export function PathLine({ symbol, fallback }: { symbol: string; fallback?: string | null }) {
  const c = useClassification(symbol).data;
  if (c === undefined) return <p className="tbs-path" aria-busy="true" />;
  if (!c || !c.source) return <p className="tbs-path"><span title="Industry">{fallback?.trim() || "Not classified"}</span></p>;
  return (
    <p className="tbs-path" aria-label={"NSE classification: " + LEVELS.map((l) => `${LEVEL_LABEL[l]} ${c[l] ?? "not shown"}`).join(", ")}>
      <Info g={TIP_CLASS} />
      {LEVELS.map((l, i) => <span key={l} className="tbs-lv">{i > 0 && <i aria-hidden="true">›</i>}<span title={c[l] ? LEVEL_LABEL[l] : `${LEVEL_LABEL[l]}: ${c.note ?? "not shown"}`}>{c[l] ?? "Not shown"}</span></span>)}
    </p>
  );
}

/** Task #532 B2: the company box shaped for the left column of side by side (class "hx hx-d tbs": the company box's own look). `acts` is the company
 *  box's own row of four buttons (Set alert, Watchlist, Value (DCF), Share). */
function CompanyColumn({ s, jump, acts }: { s: Summary; jump: (id: string) => void; acts: React.ReactNode }) {
  const p = s.profile, asOf = s.quote.asOf ? new Date(s.quote.asOf) : null;
  const cap = p.marketCapCr != null ? marketCapLine(p.marketCapCr)?.replace(/^Market cap /, "") : p.marketCapNote ? "Market cap not available" : "Market cap not reported";
  return (
    <div className="hx hx-d tbs">
      <div className="tbs-top">
        <span className="hx-logo"><span className="badge"><CoLogo symbol={p.symbol} name={p.name} size={46} /></span></span>
        <div className="tbs-n"><h1 className="hx-name ui-title">{p.name}</h1>
          <p className="tbs-m"><span>{[p.nse || p.symbol, "NSE", p.bse ? `BSE ${p.bse}` : null, s.meta.formerly?.length ? `Formerly ${s.meta.formerly.join(", ")}` : null].filter(Boolean).map(afterDot).join(" · ")}</span><span title={marketCapText(p.marketCapCr) ?? undefined}>{cap}</span></p></div>
        <PriceBlock s={s} />
      </div>
      <div className="tbs-row">{acts}</div>
      <div className="tbs-foot">
        <PathLine symbol={p.symbol} fallback={p.industry} />
        <ThemeChips symbol={p.symbol} name={p.name} jump={jump} />
        <TradingFacts s={s} part="warn" />
        <details className="hxd-more xdd tbs-more"><summary>{tradingLabel(asOf)}<DropChev /></summary><TradingList s={s} /></details>
      </div>
    </div>
  );
}

/** How long the breadcrumb's code waits, unseen, for the sector before it. */
export const CRUMB_WAIT_MS = 2000;
/** The breadcrumb's last two parts: NSE's macro sector (task #192), not the provider's mixed field, and the company's code. Task #666: the code shows once its
 *  place is known, instead of jumping right when the sector comes. It never waits for a request that failed or is paused (no connection), nor past CRUMB_WAIT_MS. */
export function CrumbEnd({ symbol, code }: { symbol: string; code: string }) {
  const level = useClassification(symbol), macro = level.data?.macro_sector ?? null;
  const [late, setLate] = useState(false);
  useEffect(() => { setLate(false); const t = setTimeout(() => setLate(true), CRUMB_WAIT_MS); return () => clearTimeout(t); }, [symbol]);
  const coming = level.isLoading && level.failureCount === 0 && !late;
  return <>{macro && <><span title="Macro sector (NSE)">{macro}</span><span>›</span></>}<span style={{ color: "var(--text)", visibility: coming ? "hidden" : undefined }}>{code}</span></>;
}

export function Hero({ s, ratios, jump }: { s: Summary; ratios?: Ratios; jump: (id: string) => void }) {
  const { toast } = useUI();
  const { seesAll, effPlan, prismIn, watch, toggleWatch, canAdd, addTo, has } = useReportHeader(s);
  const p = s.profile;
  // the four buttons, drawn in the company box of either layout
  const acts = (
    <span className="hx-acts icons"><div className="actions">
      <ReportAlert symbol={s.profile.symbol} className="ui-btn ui-btn--secondary ui-btn--sm" label="Set alert" />
      <ReportWatch symbol={p.symbol} watch={watch} toggleWatch={toggleWatch} canAdd={canAdd} addTo={addTo} locked={!has(PLAN_FOR_WATCHLIST)} className="ui-btn ui-btn--secondary ui-btn--sm" />
      <Link className="ui-btn ui-btn--secondary ui-btn--sm" to={`/dcf-calculator?sym=${encodeURIComponent(s.profile.symbol)}&load=1`} title="Value this company with the DCF calculator (Gold)"><Icon name="rupee" /><span>Value (DCF)</span>{!has("gold") && <Icon name="lock" className="lk" />}</Link>
      <button className="ui-btn ui-btn--secondary ui-btn--sm" aria-label="Share: copy the link to this report" onClick={() => { navigator.clipboard?.writeText(location.href.split("#")[0]).then(() => toast("Link to this report copied."), () => toast(location.href)); }}><Icon name="arrow" /><span>Share</span></button>
    </div></span>
  );
  const asOf = s.quote.asOf ? new Date(s.quote.asOf) : null;
  const top = useRef<HTMLElement>(null);
  const lay = useReportLayout(top);   // task #532 L1, L2: Full view (default) or Side by side, written on .co-report
  const side = lay.shown === "side";

  return (
    <section className="band hero" id="hero" aria-label={`${p.name} research report`} ref={top}>
      <div className="wrap">
        <div className="crumbs"><Link to="/research">Research</Link><span>›</span><CrumbEnd symbol={p.symbol} code={p.nse || p.symbol} />
          <LayoutPick value={lay.layout} onPick={lay.setLayout} hidden={!lay.wide} /></div>
        {/* Task #216 (README 2.1, header option D): four rows. 1: logo, name, the dots, price with the day's change, four buttons with a label under each
            icon (no Download). 2: Rating · Against peers · Market cap · Listed as. 3: NSE's four levels, Macro sector › Sector › Industry › Basic industry.
            4: "Trading details" drop-down (price band, F&O, margin trading); an exchange-surveillance note stays visible above it. */}
        <div className="hx hx-d">
          <div className="hxd-top">
            <span className="hx-logo"><span className="badge"><CoLogo symbol={p.symbol} name={p.name} size={64} /></span></span>
            <div className="hxd-n"><h1 className="hx-name ui-title">{p.name}</h1><div className="hx-dots"><NameDots plan={effPlan} admin={seesAll} prism={prismIn} /></div></div>
            <PriceBlock s={s} />
            {acts}
          </div>
          <div className="hxd-strip">
            <div className="hx-rate"><span className="hx-k">FinLit Prism<OwnModelMark /></span><RatingCell s={s} effPlan={effPlan} seesAll={seesAll} prismIn={prismIn} /><TechRows effPlan={effPlan} seesAll={seesAll} prismIn={prismIn} /></div>
            <div className="hxpeer"><span className="hx-k">Against peers</span><LeadLine symbol={p.symbol} jump={jump} /></div>
            <div className="hx-cap"><span className="hx-k">Market cap<Info g={TIP_CAP} /></span><CapValue p={p} /></div>
            <div className="hx-list"><span className="hx-k">Listed as</span><div className="tags"><span className="tag tk">{p.nse || p.symbol}</span><span className="tag">NSE</span>{p.bse && <span className="tag mono">BSE {p.bse}</span>}{!!s.meta.formerly?.length && <span className="tag">Formerly {s.meta.formerly.join(", ")}</span>}</div></div>
          </div>
          <ClassPathDoc symbol={p.symbol} fallback={p.industry} levels={[p.macroSector, p.sector, p.industry, p.subIndustry]} />{/* task #640 (spec 8, E1): the sub-industry links its Learn doc */}
          <ThemeChips symbol={p.symbol} name={p.name} jump={jump} />{/* task #271 (report pack 20 Nov, change 20a): Discover's themes for this company */}
          <TradingFacts s={s} part="warn" />
          <details className="hxd-more xdd"><summary>{tradingLabel(asOf)}<DropChev /></summary>
            <TradingList s={s} /></details>
        </div>

        {/* task #532 B2, B3, B5: side by side (from 1,100 px, the reader's choice): the company box for a column, Against peers in a box of its own and the
            FinLit Prism box. The CSS places them in two columns (styles/task532b.css §5) and hides the full company box above; the full card waits behind
            "Show the Prism card". Not drawn in Full view. */}
        {side && <CompanyColumn s={s} jump={jump} acts={acts} />}
        {side && <div className="sbp"><p className="sbp-pk"><b>Against peers</b><span>12 months</span></p><LeadLine symbol={p.symbol} jump={jump} /></div>}

        {side && <PrismBox symbol={s.profile.symbol} name={p.name} statement={s.meta.statement} open={lay.cardOpen} onToggle={() => lay.setCardOpen(!lay.cardOpen)} />}

        {/* Task #283: FinLit Prism is FinLit's only company score. Every plan sees the Prism card full width: the rating on a plan with Prism (and on the
            open example company), a locked Prism teaser on others. */}
        <div className="pz-pair dk-pair">
        <PrismCompare symbol={s.profile.symbol} name={p.name} statement={s.meta.statement} />
        </div>
        {/* task #216: "How the scores have moved" sits under the Prism card (it was in live section 17, which is removed) */}
        <ScoreMovesCard symbol={s.meta.symbol} statement={s.meta.statement} />

        {/* task #502 (dev-44 R14): the market value was here a second time (₹18.08 L Cr, beside the header's ₹18,07,541 Cr); it is shown once, in the
            header's Market cap with its size word, so this row keeps the seven other figures */}
        <div className="kpis kpis-7">
          {KPI_SPEC.filter(([key]) => key !== "market_cap").map(([key, label, icon, color]) => {
            const m = metric(s, key), e = ratios?.latest[key], val = key === "market_cap" ? (s.profile.marketCapCr ?? m?.value ?? e?.value) : (m?.value ?? e?.value), unit = m?.unit ?? e?.unit, period = m?.period ?? e?.period;
            const why = val == null ? blankWhy(key, label, s.dataQuality.isBank, ratios?.blanks) : null;   // task #197: a blank tile says why
            // task #874: a P/E says its basis (consolidated or standalone, last four quarters, profit attributable to shareholders) in place of the bare period
            const basis = val != null ? m?.basis : undefined, basisLong = basis ? e?.note : undefined;
            return (
              <div className="kpi" key={key} style={{ "--kc": `var(${color})` } as React.CSSProperties} title={why?.long ?? basisLong}>
                <div className="kl"><Icon name={icon} /><KpiLabel label={label} i={<Info g={ratios?.glossary[key]} />} /></div>
                <div className="v">{key === "market_cap" && val != null ? <>₹{val >= 100000 ? nf(val / 100000) : nf(val, 0)}<span className="unit">{val >= 100000 ? "L Cr" : "Cr"}</span></> : fmtUnit(val, unit)}</div>
                {why ? <div className="s kpi-why">{why.short}<span className="sr-only">. {why.long}</span></div>
                  : <div className="s">{basis ?? (period === "latest" ? "Latest" : period || "")}{key === "roe" && val != null ? " · Reported, year-end equity" : ""}</div>}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

/** Row 2's first box, "FinLit Prism" (task #542, items 52, 54, 55): the one score badge with "/100" for a plan with Prism ("58 /100 Average", a whole
 *  number, as everywhere); for any other plan, and on the open example company whose score the server keeps back, the locked teaser (FinLit Prism · Gold,
 *  the five rating words, "See what it says"). While the score loads, a short line; never a bare "—". */
export function RatingCell({ s, effPlan, seesAll, prismIn }: { s: Summary; effPlan: Plan; seesAll: boolean; prismIn: PrismInput }) {
  const v = badgeView(effPlan, seesAll, prismIn);
  if (v.kind === "locked") return <PrismLock />;
  if (v.kind === "none") return <span className="hx-lock" aria-busy={prismIn.kind === "loading"}>{prismIn.kind === "loading" ? "Reading the score…" : "The score could not be read just now."}</span>;
  if (v.kind === "prism-none") return <span className="hx-lock">FinLit Prism: not rated yet · <Link to={`/prism/${encodeURIComponent(s.profile.symbol)}`}>About Prism</Link></span>;
  return <PrismBadge score={v.score} label={v.word} provisional={v.provisional} of100 one size="lg" />;
}

/** Task #222 (the owner, 18 Nov: "add both technical score where the prism score is at the top"; 19 Nov pack A): under the FinLit Prism score, a dashed line,
 *  "Technical", and the short and long term views, each with the same figure, arrow, word and band colour as the Prism card's technical side (the same
 *  data and helpers, never worked out again). Each row links to the Prism card. Shown only where the Prism card's technical side is shown. */
const TECH_ROW_TONE: Record<string, "pos" | "neg" | "mid"> = { strongpos: "pos", pos: "pos", neutral: "mid", neg: "neg", strongneg: "neg" };
const TECH_ROW_SHAPE: Record<string, string> = { strongpos: "▲▲", pos: "▲", neutral: "◆", neg: "▼", strongneg: "▼▼" };
const TECH_ROW_INK: Record<string, string> = { pos: "var(--band-hi-ink)", neg: "var(--band-lo-ink)", mid: "var(--band-mid-ink)" };
export function TechRows({ effPlan, seesAll, prismIn }: { effPlan: Plan; seesAll: boolean; prismIn: PrismInput }) {
  const v = badgeView(effPlan, seesAll, prismIn);
  if (v.kind !== "prism" || prismIn.kind !== "report") return null;
  const rows = ([["Short term", "5–20 sessions", prismIn.short], ["Long term", "6–18 months", prismIn.long]] as const)
    .map(([k, span, t]) => ({ k, span, t, w: t ? ratingWord(t.rating, t.score) : null }))
    .filter((r) => r.t && r.t.score != null && r.w && r.w.tone !== "na");
  if (!rows.length) return null;
  return (
    <div className="hx-tech"><span className="hx-k">Technical</span>
      <div className="hxt-l" role="list" aria-label="Technical scores">{rows.map(({ k, span, t, w }) => {
        const tone = TECH_ROW_TONE[w!.tone] ?? "mid", score = fmtScore(t!.score);
        return <a key={k} role="listitem" className={"hxt " + tone} href="#prism" aria-label={`Technical ${k.toLowerCase()} ${score}, ${w!.word}`}
          title={`Technical ${k.toLowerCase()}, ${span}. Shown separately; not part of the FinLit Prism score.`}>
          <b>{score}</b><span className="hxt-k">{k}</span><span className="hxt-w" style={{ "--tc": TECH_ROW_INK[tone] } as React.CSSProperties}><i aria-hidden="true">{TECH_ROW_SHAPE[w!.tone]}</i>{w!.word}</span></a>;
      })}</div>
    </div>
  );
}

/** Row 3: NSE's four levels as chips with arrows; the basic industry is filled. A blank level says why; a company not placed yet shows the industry only. */
/** Task #640 (E1): the classification line with the company's Learn doc: the basic industry links the doc with a "Doc" tag, and one line under it
 *  gives the doc's Pulse state, latest change and "Open the 2-minute view". Nothing changes while there is no published doc. */
export function ClassPathDoc({ symbol, fallback, levels }: { symbol: string; fallback?: string | null; levels?: Levels }) {
  const { doc, waiting } = useCompanyDoc(symbol);
  return <><ClassPath symbol={symbol} fallback={fallback} doc={doc?.doc.to} levels={levels} />{doc ? <DocLine e={doc} /> : waiting && levels?.[3]?.trim() ? <DocLineRoom /> : null}</>;
}

/** The four levels as the report's own first answer names them: what the row is about to say, near enough to keep its height. */
type Levels = readonly (string | null | undefined)[];

/** Task #915: the row's room while NSE's levels are read, so what is under it does not move when they come (it moved 50 px on a desktop, 158 px on a
 *  phone). The same chips, unseen, with the report's own names in them; a company without them gets the one chip and the reason it will show. */
function ClassPathRoom({ levels }: { levels: Levels }) {
  const [macro, , industry, sub] = levels.map((l) => l?.trim() || "");
  const known = macro && industry, second = levels[1]?.trim();
  const words = [macro, second && second !== sub ? second : macro, industry, sub || "Not shown"];   // the report's "sector" is often the basic industry again
  return (
    <div className="hx-cls hx-room" aria-busy="true" aria-hidden="true">
      {known ? <>
        <span className="hc-i"><span className="info" /></span>
        {LEVELS.map((l, i) => (
          <span key={l} className="hc-w">{i > 0 && <i className="hc-a" data-room="›" />}
            <span className={"hc-s s" + (i + 1)}><span data-room={LEVEL_LABEL[l]} /><b data-room={words[i]} /></span></span>))}
        {!sub && <span className="hc-why" data-room="Basic industry not shown: no basic industry is given for this company." />}
      </> : <><span className="hc-s s3"><span data-room="Industry" /><b data-room="Not classified" /></span><span className="hc-why" data-room="Its classification in the filings is not one of the names NSE uses." /></>}
    </div>
  );
}

export function ClassPath({ symbol, fallback, doc, levels }: { symbol: string; fallback?: string | null; doc?: string | null; levels?: Levels }) {
  const q = useClassification(symbol), c = q.data;
  if (c === undefined) return levels && !q.isError ? <ClassPathRoom levels={levels} /> : <div className="hx-cls" aria-busy="true" />;
  if (!c || !c.source) return <div className="hx-cls"><span className="hc-s s3"><span>Industry</span><b>{fallback?.trim() || "Not classified"}</b></span>{c?.note && <span className="hc-why">{c.note.replace(/^Not classified: /, "")}</span>}</div>;
  return (
    <nav className="hx-cls" aria-label="NSE classification">
      <span className="hc-i"><Info g={TIP_CLASS} /></span>
      {LEVELS.map((l, i) => (
        <span key={l} className="hc-w">{i > 0 && <i className="hc-a" aria-hidden="true">›</i>}
          <span className={"hc-s s" + (i + 1)} title={c[l] ? undefined : c.note ?? undefined}><span>{LEVEL_LABEL[l]}</span>{doc && c[l] && i === LEVELS.length - 1
            ? <Link to={doc} className="hc-doc"><b>{c[l]}</b><span className="lk-etag">Doc</span></Link> : <b>{c[l] ?? "Not shown"}</b>}</span></span>))}
      {c.note && LEVELS.some((l) => !c[l]) && <span className="hc-why">{c.note}</span>}
    </nav>
  );
}

/** Row 4's drop-down body: the trading facts (price band, F&O, margin trading); says so when there are none. */
function TradingList({ s }: { s: Summary }) {
  const t = useTrading(s.profile.symbol).data;
  return priceBand(s.quote) || t?.fno || t?.mtf ? <TradingFacts s={s} part="list" /> : <p className="hxd-none">No price band, F&amp;O or margin-trading facts on file for this company.</p>;
}

void Spark;

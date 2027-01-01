// Phase 2 pack 05 (switch p2_checks): "Three accounting checks", the fourth view of company report section 10 (Earnings quality and cash conversion).
// Piotroski F, Beneish M and Altman Z: the published studies' formulas applied to the reported figures (GET /api/stocks/{symbol}/checks). A score is a
// prompt to read the accounts, never a verdict. Every class is p2-/p2m-, inside <div class="p2-root" data-p2="checks">. With the switch off the endpoint
// answers 404, the hook gives null, and section 10 is today's (three views). Describes; never advises.
import { NoteDot } from "../../components/DotNote";
import { useQuery } from "@tanstack/react-query";
import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { apiGet } from "../../lib/api";
import { MINUS } from "../../lib/format";
import { InfoButton } from "../../components/InfoButton";
import "../../styles/p2-checks.css";
import { NewTag, tagShows } from "../../components/NewTag";

export type FPart = { score: number | null; points: number[] | null; standins: string[]; missing?: string[]; not_reported?: number[] };
export type MPart = { score: number | null; parts: Record<string, number> | null; standins: string[]; missing?: string[] };
export type ZPart = { score: number | null; parts: Record<string, number> | null; price_date: string | null; missing?: string[] };
export type Checks = { fy: string | null; vs: string | null; basis: string; f: FPart; m: MPart | null; z: ZPart | null; not_used: string[] };

export const M_LINE = -1.78, Z_LOW = 1.81, Z_HIGH = 2.99;   // the studies' own lines
export const FCHK = ["Made a profit", "Cash from operations above zero", "Return on assets higher than a year before", "Cash from operations above profit",
  "Borrowing a smaller share of assets than a year before", "Current ratio higher than a year before", "No new shares issued",
  "Operating margin higher than a year before", "Sales per rupee of assets higher than a year before"];
const FGRP: [number, number, string][] = [[0, 4, "Profit"], [4, 7, "Debt and funding"], [7, 9, "Efficiency"]];
export const MPARTS: [string, string, string, number][] = [["dsri", "Days sales owed", "Customers paying more slowly than a year before", 0.92],
  ["gmi", "Margin trend", "Operating margin a year before against now", 0.528], ["aqi", "Asset quality", "Assets other than plant and current assets, against last year", 0.404],
  ["sgi", "Sales growth", "Sales against a year before", 0.892], ["depi", "Depreciation", "Depreciation rate a year before against now", 0.115],
  ["sgai", "Overheads", "Not in FinLit’s data: set to neutral (1.00)", -0.172], ["lvgi", "Leverage", "Debt against assets, against a year before", -0.327],
  ["tata", "Accruals", "Profit not backed by operating cash, against assets", 4.679]];
export const ZPARTS: [string, string, number][] = [["wc_ta", "Working capital ÷ assets", 1.2], ["re_ta", "Reserves ÷ assets", 1.4], ["ebit_ta", "Operating profit ÷ assets", 3.3],
  ["mve_tl", "Market value ÷ liabilities", 0.6], ["s_ta", "Sales ÷ assets", 1.0]];
/** The ⓘ texts (the same in the card and on the screener's column headers). */
export const TIP = {
  f: "Nine yes-or-no checks on profit, debt and efficiency against the year before; 0 to 9.",
  m: "Whether the accounts look like those of companies that later restated profit. The study’s line is −1.78; higher looks more like them.",
  z: "How stretched the balance sheet is. In the study, below 1.81 often meant trouble within two years; above 2.99 rarely did.",
} as const;
export const NOT_USED = "Not used for banks, lenders and insurers";
export const GUARD = "Not part of FinLit Prism, and not a rating. Each formula comes from a published study of companies in other markets and years; read the notes to the accounts before drawing a view.";

/** −2.36 with the site's minus sign, two decimals. */
export const mn = (v: number | null | undefined, d = 2): string => (v == null || !isFinite(v) ? "–" : (v < 0 ? MINUS : "") + Math.abs(v).toFixed(d));
export const mSide = (m: number) => (m > M_LINE ? "above the study’s line" : "below the study’s line");
export const zZone = (z: number) => (z < Z_LOW ? "below 1.81" : z <= Z_HIGH ? "between 1.81 and 2.99" : "above 2.99");
const weight = (w: number) => (w > 0 ? "+" : MINUS) + Math.abs(w);
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "2026-12-07" → "7 Dec". */
export const closeDay = (iso: string | null | undefined): string | null => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? "");
  return m ? `${+m[3]} ${MON[+m[2] - 1]}` : null;
};

/** The company's checks, or null while the switch is off, the plan does not include them, or nothing is stored (the section then shows today's three views). */
export function useAccChecks(symbol: string, enabled: boolean): Checks | null {
  const q = useQuery({ queryKey: ["p2-checks", symbol], queryFn: () => apiGet<Checks>(`/api/stocks/${encodeURIComponent(symbol)}/checks`), enabled, staleTime: 5 * 60_000, retry: false });
  return enabled && q.data && q.data.f ? q.data : null;
}

/** The NEW tag the section's view switch carries on this view's tab. */
export const NewBadge = () => (tagShows("accountingChecks") ? <span className="p2-root" data-p2="checks-tab"><NewTag of="accountingChecks" className="p2-new" /></span> : null);

function Missing({ lines }: { lines?: string[] }) {
  return <p className="p2-read p2m-top"><b>Not enough figures.</b> {lines && lines.length ? <>The formula needs {lines.length === 1 ? "a line" : "lines"} this company’s statements do not have: {lines.join(", ")}.</> : "A line the formula needs is not reported."}</p>;
}

type TabKey = "f" | "m" | "z";

/** `alone`: drawn in a section with no view switch (a lender's), so it opens with a rule above it. */
export function AccountingChecks({ c, alone = false }: { c: Checks; alone?: boolean }) {
  const [tab, setTab] = useState<TabKey>("f");
  const [tip, setTip] = useState<TabKey | null>(null);
  const uid = "p2acc" + useId().replace(/[^a-zA-Z0-9]/g, "");
  const tabsRef = useRef<HTMLDivElement>(null);
  const fy = c.fy ?? "FY", vs = c.vs ?? "the year before";
  const finance = c.not_used.includes("m");
  const F = c.f.score, M = c.m?.score ?? null, Z = c.z?.score ?? null;
  const tiles: { k: TabKey; name: string; big: string; sub: string; none?: boolean }[] = [
    { k: "f", name: "Piotroski F-score", big: F != null ? `${F} of 9` : "Not enough figures", sub: F != null ? "checks met" : "The tab names the missing line", none: F == null },
    finance ? { k: "m", name: "Beneish M-score", big: "n/a", sub: NOT_USED, none: true }
      : { k: "m", name: "Beneish M-score", big: M != null ? mn(M) : "Not enough figures", sub: M != null ? mSide(M) : "The tab names the missing line", none: M == null },
    finance ? { k: "z", name: "Altman Z-score", big: "n/a", sub: NOT_USED, none: true }
      : { k: "z", name: "Altman Z-score", big: Z != null ? mn(Z) : "Not enough figures", sub: Z != null ? zZone(Z) : "The tab names the missing line", none: Z == null },
  ];
  const keys: TabKey[] = ["f", "m", "z"];
  const onKey = (e: KeyboardEvent<HTMLButtonElement>) => {
    const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!d) return;
    e.preventDefault();
    const k = keys[(keys.indexOf(tab) + d + 3) % 3];
    setTab(k);
    tabsRef.current?.querySelector<HTMLButtonElement>(`#${uid}-t-${k}`)?.focus();
  };

  let body: ReactNode;
  if (tab === "f") {
    const pts = c.f.points, nr = c.f.not_reported ?? [];
    body = <>
      <p className="p2-read p2m-top"><b>What it asks.</b> Nine yes-or-no questions about profit, debt and efficiency, each against the year before. One point for each yes.</p>
      {pts ? <div className="p2-fgrid">{FGRP.map(([a, b, name]) => (
        <div key={name}><h4 className="p2-h4">{name}</h4><ul className="p2-chk">{FCHK.slice(a, b).map((t, j) => {
          const i = a + j, y = pts[i] === 1;
          return <li key={i} className={y ? "p2m-y" : "p2m-n"}><span className="p2m-mk" aria-hidden="true">{y ? "✓" : "–"}</span><span className="p2m-q">{t}{i === 7 && <> <em className="p2m-em">(stand-in for gross margin)</em></>}{nr.includes(i) && <> <em className="p2m-em">(not reported by banks and finance companies)</em></>}<b className="p2-vh">: {y ? "yes" : "no"}</b></span></li>;
        })}</ul></div>))}</div> : <Missing lines={c.f.missing} />}
      {pts && nr.length > 0 && <p className="p2-xs p2-mut p2m-note">Banks and finance companies report no {nr.includes(5) ? "current assets or current liabilities" : ""}{nr.includes(5) && nr.includes(7) ? ", and some no " : ""}{nr.includes(7) ? "operating profit" : ""}, so {nr.length === 1 ? "that question scores" : "those questions score"} no point.</p>}
    </>;
  } else if (tab === "m") {
    if (finance) body = <p className="p2-read p2m-top"><b>{NOT_USED}.</b> M was built for companies that make goods or provide services; the balance sheet of a bank, lender or insurer works differently, so no score is shown.</p>;
    else if (M == null || !c.m?.parts) body = <><Missing lines={c.m?.missing} /><p className="p2-xs p2-mut p2m-note">{NOT_USED}.</p></>;
    else {
      const lo = -4, hi = 0, p = Math.max(0, Math.min(1, (M - lo) / (hi - lo))), l = (M_LINE - lo) / (hi - lo), parts = c.m.parts;
      body = <>
        <p className="p2-read p2m-top"><b>What it asks.</b> Whether the accounts look like those of companies that later restated their profit. Higher scores look more like them. The study’s authors drew a line at −1.78; {M > M_LINE ? "this company is above it." : "this company is below it."}</p>
        <div className="p2-meter2" role="img" aria-label={`M-score ${mn(M)} on a scale from −4 to 0; the study’s line is at −1.78`}>
          <span className="p2m-line" style={{ left: `${(l * 100).toFixed(1)}%` }}><small className="p2m-lt">study’s line −1.78</small></span><i className="p2m-dot" style={{ left: `${(p * 100).toFixed(1)}%` }} />
          <span className="p2m-ends"><span className="p2m-e">−4</span><span className="p2m-e">0</span></span></div>
        <div className="p2-tw"><table className="p2-t p2m-parts"><thead><tr><th>Part</th><th>What it compares</th><th className="p2m-r">{fy} value</th><th className="p2m-r">Weight in the formula</th></tr></thead>
          <tbody>{MPARTS.map(([k, name, what, w]) => <tr key={k}><td><b>{name}</b></td><td className="p2-mut">{what}</td><td className="p2m-r">{mn(parts[k])}</td><td className="p2m-r p2-mut">{weight(w)}</td></tr>)}</tbody></table></div>
        <p className="p2-xs p2-mut p2m-note">Formula: −4.84 plus each part times its weight. FinLit has no gross-profit or overheads line, so margin uses operating margin and overheads is held at 1.00. Not used for banks, lenders and insurers.</p>
      </>;
    }
  } else {
    if (finance) body = <p className="p2-read p2m-top"><b>{NOT_USED}.</b> Z was built for companies that make goods or provide services; the balance sheet of a bank, lender or insurer works differently, so no score is shown.</p>;
    else if (Z == null || !c.z?.parts) body = <><Missing lines={c.z?.missing} /><p className="p2-xs p2-mut p2m-note">{NOT_USED}.</p></>;
    else {
      const mx = 6, p = Math.min(1, Math.max(0, Z / mx)), parts = c.z.parts, day = closeDay(c.z.price_date);
      body = <>
        <p className="p2-read p2m-top"><b>What it asks.</b> How stretched the balance sheet is, from five ratios. In Altman’s study, companies below 1.81 often failed within two years and those above 2.99 rarely did. This company is {zZone(Z)}.</p>
        <div className="p2-meter2" role="img" aria-label={`Z-score ${mn(Z)}; study zones at 1.81 and 2.99`}>
          <span className="p2m-band" style={{ left: 0, width: `${(Z_LOW / mx * 100).toFixed(1)}%` }} /><span className="p2m-band p2m-b2" style={{ left: `${(Z_LOW / mx * 100).toFixed(1)}%`, width: `${((Z_HIGH - Z_LOW) / mx * 100).toFixed(1)}%` }} />
          <span className="p2m-line" style={{ left: `${(Z_LOW / mx * 100).toFixed(1)}%` }}><small className="p2m-lt">1.81</small></span><span className="p2m-line" style={{ left: `${(Z_HIGH / mx * 100).toFixed(1)}%` }}><small className="p2m-lt">2.99</small></span>
          <i className="p2m-dot" style={{ left: `${(p * 100).toFixed(1)}%` }} /><span className="p2m-ends"><span className="p2m-e">0</span><span className="p2m-e">6 and above</span></span></div>
        <div className="p2-tw"><table className="p2-t p2m-parts"><thead><tr><th>Part</th><th className="p2m-r">{fy}</th><th className="p2m-r">Weight</th><th className="p2m-r">Adds</th></tr></thead>
          <tbody>{ZPARTS.map(([k, name, w]) => <tr key={k}><td><b>{name}</b></td><td className="p2m-r">{mn(parts[k])}</td><td className="p2m-r p2-mut">× {w}</td><td className="p2m-r">{mn(parts[k] * w)}</td></tr>)}</tbody></table></div>
        <p className="p2-xs p2-mut p2m-note">Market value is taken at the {day ? `${day} close` : "latest close"}, so the score moves with the share price. Not used for banks, lenders and insurers.</p>
      </>;
    }
  }

  return (
    <div className="p2-root" data-p2="checks">
      <div className={"p2-acc" + (alone ? " p2m-alone" : "")} id="p2-acc" aria-label="Three accounting checks">
        <div className="p2-row p2m-head"><h3 className="p2-h3">Three accounting checks<NewTag of="accountingChecks" className="p2-new" /></h3><span className="p2-sp" /><span className="p2-sm p2-mut">{fy} against {vs} · {c.basis === "standalone" ? "standalone" : "consolidated"}</span></div>
        <p className="p2-sm p2-mut p2m-lead">Published formulas from three studies, applied to the reported figures. A score is a prompt to read the accounts, not a verdict on the company.<NoteDot>{GUARD}</NoteDot></p>
        <div className="p2-acct" role="tablist" aria-label="Three accounting checks" ref={tabsRef}>
          {tiles.map((t) => (
            <div key={t.k} className="p2-acctw" role="presentation">
              <button type="button" role="tab" id={`${uid}-t-${t.k}`} aria-selected={tab === t.k} aria-controls={`${uid}-p`} tabIndex={tab === t.k ? 0 : -1}
                className={"p2-tile" + (t.none ? " p2m-none" : "")} onClick={() => setTab(t.k)} onKeyDown={onKey}>
                <small className="p2m-k">{t.name}</small><b className="p2m-big">{t.big}</b><span className="p2m-sub">{t.sub}</span></button>
              <InfoButton className="p2-i" label={`About the ${t.name}: ${TIP[t.k]}`} title={TIP[t.k]} aria-expanded={tip === t.k} onClick={() => setTip(tip === t.k ? null : t.k)} />
            </div>))}
        </div>
        {tip && <p className="p2-xs p2-mut p2m-tip" role="note">{TIP[tip]}</p>}
        <div className="p2-accb" role="tabpanel" id={`${uid}-p`} aria-labelledby={`${uid}-t-${tab}`}>{body}</div>
        {/* Task #725 (change 29): the guard note is behind the grey dot at the end of the lead line */}
      </div>
    </div>
  );
}

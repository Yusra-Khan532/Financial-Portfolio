// Phase 2 pack 05 (switch p2_checks): the accounting checks in the Stock screener. Three chips (F-score 7 or more · M-score below −1.78 · Z-score
// above 2.99) that join the reader's other filters with AND, the "N of M" count, and the three columns (Piotroski F · Beneish M · Altman Z, each NEW with
// an ⓘ beside its sortable header). The columns are on by default only while a chip is on; otherwise they are in Columns. Shown only when the catalogue
// says the switch is on (`p2Checks`); without it the screener is today's. The chips are page state only: saved screens and links are unchanged.
// Every class is p2-/p2m-, inside a .p2-root. The lines are the studies' own (pack 05); describes, never advises.
import type { MetricInfo, ResultRow } from "../../lib/proscreen";
import { NOT_USED, TIP, mn } from "../../stock/p2/AccountingChecks";
import { nf } from "../../lib/format";
import { Info } from "../../components/Info";
import "../../styles/p2-checks.css";
import { NewTag } from "../../components/NewTag";

export const P2_KEYS = ["piotroski_f", "beneish_m", "altman_z"] as const;  // gitleaks:allow
export type P2Key = (typeof P2_KEYS)[number];
export const isP2 = (k: string): k is P2Key => (P2_KEYS as readonly string[]).includes(k);
export type ChipId = "f7" | "m" | "z";
/** The three quick filters. Scores are stored to two decimals, so "below −1.78" is at most −1.781 and "above 2.99" at least 2.991. */
export const CHIPS: { id: ChipId; label: string; key: P2Key; range: { min?: number; max?: number } }[] = [
  { id: "f7", label: "F-score 7 or more", key: "piotroski_f", range: { min: 7 } },
  { id: "m", label: "M-score below −1.78", key: "beneish_m", range: { max: -1.781 } },
  { id: "z", label: "Z-score above 2.99", key: "altman_z", range: { min: 2.991 } },
];
export const FOOT = "n/a: M and Z are not used for banks and finance companies.";
/** The small line under each header (the site's unit line). */
export const P2_UNIT: Record<P2Key, string> = { piotroski_f: "0 to 9", beneish_m: "index", altman_z: "index" };
const TIP_OF: Record<P2Key, string> = { piotroski_f: TIP.f, beneish_m: TIP.m, altman_z: TIP.z };

/** The query body with the chips that are on added to its filters (AND with everything else). */
export function withChecks<B extends { filters: Record<string, { min?: number; max?: number }> }>(body: B, on: ChipId[]): B {
  if (!on.length) return body;
  const filters = { ...body.filters };
  for (const c of CHIPS) if (on.includes(c.id)) filters[c.key] = c.range;
  return { ...body, filters };
}

/** A bank or finance company (no M or Z): the row's macro sector, or the lender figure when it was asked for. */
export const isFinanceRow = (r: Pick<ResultRow, "sector" | "v">) => r.sector === "Financial Services" || r.v.is_bank === 1;

export function ChecksBar({ on, toggle, n, of, locked }: { on: ChipId[]; toggle: (id: ChipId) => void; n: number | null; of: number | null; locked: boolean }) {
  return (
    <div className="p2-root" data-p2="checks-screener">
      <div className="p2-fsc" id="p2-fsc" role="group" aria-label="Accounting checks">
        <span className="p2m-lbl">Accounting checks<NewTag of="accountingChecks" className="p2-new" /></span>
        {CHIPS.map((c) => <button key={c.id} type="button" className="p2-chip" aria-pressed={on.includes(c.id)} title={locked ? "Part of every paid plan" : undefined} onClick={() => toggle(c.id)}>{c.label}</button>)}
        <span className="p2-sp" />
        {on.length > 0 && n != null && of != null && <span className="p2m-count" aria-live="polite"><b>{nf(n, 0)}</b> of {nf(of, 0)}</span>}
      </div>
    </div>
  );
}

/** NEW and ⓘ beside a check's sortable header. */
/** Task #660 T (08-d2): the (i) is the shared Info, so a click or a tap opens the check's explanation (the InfoButton here had it only in its title). */
const HEAD_NAME: Record<P2Key, string> = { piotroski_f: "Piotroski F-score", beneish_m: "Beneish M-score", altman_z: "Altman Z-score" };
export function HeadTag({ k }: { k: P2Key }) {
  return <span className="p2-root" data-p2="checks-th" onClick={(e) => e.stopPropagation()}><NewTag of="accountingChecks" className="p2-new" /><Info g={{ key: "p2-" + k, label: HEAD_NAME[k], what: TIP_OF[k] }} /></span>;
}

/** A check's cell: F as a small badge; M and Z to two decimals; "n/a" for a bank or finance company; "–" when the figures are not there. */
export function CheckCell({ k, v, row, m }: { k: P2Key; v: number | null | undefined; row: Pick<ResultRow, "sector" | "v">; m?: MetricInfo }) {
  if (v == null) {
    if (k !== "piotroski_f" && isFinanceRow(row)) return <span className="p2-root" data-p2="checks-td"><span className="p2m-na" title={NOT_USED}>n/a</span></span>;
    return <>–</>;
  }
  if (k === "piotroski_f") return <span className="p2-root" data-p2="checks-td"><span className="p2-fs">{Math.round(v)}</span></span>;
  return <>{mn(v, m?.digits ?? 2)}</>;
}

export function ChecksFoot() {
  return <div className="p2-root" data-p2="checks-foot"><span className="p2m-foot">{FOOT}</span></div>;
}

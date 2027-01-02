// Task #660 (part Q, rows 12-d3, 12-i1..i4, 12-4, 12-d2, 12-ph2): the Superinvestors tables' sortable headings, their i's and the phone cards.
// Sorting uses the site's one rule (portfolio/shared/sort: figures high to low on the first click, blanks last, aria-sort on the cell). The i's are the
// site's explanation popover (components/Info). The texts describe; they never advise. Styles: styles/superinvestors.css (sx-).
import { useState, type ReactNode } from "react";
import { Info } from "../components/Info";
import { useMedia, PHONE_Q } from "../components/header/shared";
import { nextSort, sortRows, type SortCol, type SortState } from "../portfolio/shared/sort";
import { fundSubtitle, TECH_SUBTITLE } from "../stock/prismCardLogic";
import { PRISM_NOTE } from "../stock/prismWords";
import { TECH_NOTE } from "../lib/prismTechnical";
import { PEERS_I } from "../lib/watchlistPack";
import type { Glossary } from "../lib/api";

const g = (key: string, label: string, what: string, read?: string): Glossary => ({ key: "si-" + key, label, what, read });

/** The i texts. Prism, Technical and Peers are the company report's own lines. */
export const SI_TIPS = {
  tabs: g("tabs", "Tracked investors and All named holders", "Tracked: 26 well-known investors we follow. All named holders: every person or fund named in filings with 1% or more."),
  stake: g("stake", "Stake then → now", "The investor's holding as a % of the company in the earlier and the latest quarterly filing, with the change in points under it."),
  value: g("value", "Value of the change", "The rupee value of the change in the stake, at today's price."),
  combined: g("combined", "Combined stake", "Total % held by all tracked investors together."),
  prism: g("prism", "Prism Fundamental", `${fundSubtitle(4)} ${PRISM_NOTE}`),
  technical: g("technical", "Technical", `${TECH_SUBTITLE} ${TECH_NOTE}`),
  peers: g("peers", "Peers", `${PEERS_I} Leader, In line or Laggard. It describes the past, not the future.`),
  ret: g("ret", "1-year move", "The share price's change over the last 12 months."),
} as const;

type SortApi = { click: (id: string) => void; aria: (id: string) => "ascending" | "descending" | "none"; arrow: (id: string) => string };

/** A plain heading with its i. */
export function TipTh({ label, tip, className }: { label: ReactNode; tip: Glossary; className?: string }) {
  return <th scope="col" className={className}>{label}<Info g={tip} /></th>;
}

/** Sorting for one table: `cols` by id; `initial` the order on load (null: the server's own order). */
export function useSiSort<T>(rows: T[], cols: Record<string, SortCol<T>>, initial: SortState = null) {
  const [s, set] = useState<SortState>(initial);
  const sorted = s ? sortRows(rows, cols[s.id], s.dir) : rows;
  return {
    sorted, state: s,
    click: (id: string) => set((cur) => nextSort(cur, id, cols[id]?.kind ?? "num")),
    aria: (id: string): "ascending" | "descending" | "none" => (s?.id === id ? (s.dir === 1 ? "ascending" : "descending") : "none"),
    arrow: (id: string) => (s?.id === id ? (s.dir === 1 ? " ▲" : " ▼") : ""),
  };
}

/** A sortable heading: the label is a button, aria-sort on the cell, the i after it. */
export function SortTh({ id, label, sort, tip, className }: { id: string; label: string; sort: SortApi; tip?: Glossary; className?: string }) {
  return <th scope="col" className={className} aria-sort={sort.aria(id)}>
    <button type="button" className="sx-sort" onClick={() => sort.click(id)}>{label}<i aria-hidden="true">{sort.arrow(id)}</i></button>{tip && <Info g={tip} />}</th>;
}

/** On a phone (760 px and narrower) the tables become cards. */
export const useSiPhone = () => useMedia(PHONE_Q);

/** One phone card: the title line (a link and its small line, then `sub` at its right), then label / value pairs, two to a row (a "wide" pair, such as a list of
 *  investors, takes the whole row), so a card is about half as tall as one pair a line. */
export type Pair = [string, ReactNode] | [string, ReactNode, "wide"];
export function PhoneCard({ title, sub, pairs, foot }: { title: ReactNode; sub?: ReactNode; pairs: Pair[]; foot?: ReactNode }) {
  return <li className="sx-pc"><div className="sx-pc-h">{title}{sub}</div>
    <dl className="sx-pc-kv">{pairs.map(([k, v, w]) => <div key={k} className={w ? "w" : undefined}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>{foot}</li>;
}

/** The sort buttons above a phone card list (the headings are not drawn there), then the columns' i's in one line, so a phone keeps them. */
export function PhoneSort({ ids, sort, label, tips }: { ids: [string, string][]; sort: SortApi; label: string; tips?: Glossary[] }) {
  return <><div className="sx-chips sx-psort" role="group" aria-label={label}>{ids.map(([id, w]) =>
    <button key={id} type="button" aria-pressed={sort.aria(id) !== "none"} onClick={() => sort.click(id)}>{w}{sort.arrow(id)}</button>)}</div>
    {tips && tips.length > 0 && <p className="sx-pkey">{tips.map((t) => <span key={t.key}>{t.label}<Info g={t} /></span>)}</p>}</>;
}

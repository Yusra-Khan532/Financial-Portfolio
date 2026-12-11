// My saved baskets on the Query builder page (founder, 25 Nov 2026: "merge query builder and my baskets page in one"; /baskets opens it here).
// Task #501: a section of its own below the query (no longer a drop-down): "Saved baskets: n / 100", then each basket with its number of conditions,
// last update and today's count, and Run again, Edit, Rename, Duplicate and Delete. With none saved, one short empty state (no empty cards).
import { useState } from "react";
import { Link } from "react-router";
import { Icon } from "../lib/icons";
import { nf, dateIN } from "../lib/format";
import { ApiError } from "../lib/api";
import { useAuth } from "../lib/auth";
import { DEMO } from "../lib/demo";
import { basketNameProblem, conditionCount, queryPreview, useBasketActions, useBaskets, type Basket } from "../lib/query";
import { Info } from "./Info";
import { TIER, useUI } from "../lib/ui";
import "../styles/qbuilder.css";
import { capFirst } from "../lib/dots";
import { BasketLog } from "../p1/baskets/BasketLog";

const statusText = (b: Basket): string =>
  b.status === "locked" ? "Uses a ratio your plan does not include" : b.status === "invalid" ? "This query needs fixing" : b.count == null ? "Counting…" : `${nf(b.count, 0)} match${b.count === 1 ? "" : "es"}${b.stale ? " (last count)" : ""}`;

function Card({ b, names, onOpen, onRun, current }: { b: Basket; names: string[]; onOpen: (b: Basket) => void; onRun: (b: Basket) => void; current: boolean }) {
  const { toast } = useUI();
  const act = useBasketActions();
  const [rename, setRename] = useState<string | null>(null), [confirm, setConfirm] = useState(false), [err, setErr] = useState("");
  const fail = (e: unknown) => setErr(e instanceof ApiError && e.body.detail ? e.body.detail : "That did not work. Please try again.");
  const nameBad = rename != null ? basketNameProblem(rename, names, b.name) : null;
  return (
    <li className={"card qb-bk" + (current ? " is-current" : "")}>
      <div className="qb-bkh">
        {rename == null ? <h3>{b.name}{current && <span className="qb-bk-in">In the query box</span>}</h3> : <form onSubmit={(e) => { e.preventDefault(); if (nameBad) return; setErr(""); act.update.mutate({ id: b.id, name: rename.trim() }, { onSuccess: () => { setRename(null); toast("Renamed."); }, onError: fail }); }}>
          <label className="sr-only" htmlFor={"rn-" + b.id}>New name</label>
          <input id={"rn-" + b.id} autoFocus value={rename} maxLength={80} onChange={(e) => setRename(e.target.value)} aria-invalid={!!nameBad} onKeyDown={(e) => e.key === "Escape" && setRename(null)} />
          <button className="btn primary" type="submit" disabled={!!nameBad || act.update.isPending}>Save</button><button className="btn" type="button" onClick={() => setRename(null)}>Cancel</button></form>}
        <span className={"qb-count-pill " + b.status} aria-live="polite"><b>{b.status === "ok" && b.count != null ? nf(b.count, 0) : "—"}</b><small>{statusText(b)}</small></span>
      </div>
      {nameBad && <p className="qb-err" role="alert">{nameBad}</p>}
      <code className="qb-bkq">{queryPreview(b.query, 200)}</code>
      {b.note && <p className="qb-sub">{b.note}</p>}
      {b.converted?.text && <p className="qb-sub qb-conv" role="note">{b.converted.text}</p>}
      <p className="qb-sub qb-bkm">{(() => { const n = conditionCount(b.query); return `${n} condition${n === 1 ? "" : "s"}`; })()} · Updated {dateIN(b.updatedAt)}{b.recent ? " · Only recent results" : ""}{b.leftOut ? ` · ${capFirst(nf(b.leftOut, 0))} companies left out for missing data` : ""}</p>
      <BasketLog b={b} onRun={onRun} />
      {err && <p className="qb-err" role="alert">{err}</p>}
      <div className="qb-bka">
        <button className="btn" onClick={() => onRun(b)} aria-label={`Run ${b.name} again`}><Icon name="play" />Run again</button>
        <button className="btn" onClick={() => onOpen(b)} aria-label={`Edit ${b.name} in the query box`}><Icon name="pencil" />Edit</button>
        <button className="btn" onClick={() => { setRename(b.name); setErr(""); }}>Rename</button>
        <button className="btn" disabled={act.duplicate.isPending} onClick={() => { setErr(""); act.duplicate.mutate({ id: b.id }, { onSuccess: (r) => toast(`Made “${r.basket.name}”.`), onError: fail }); }}><Icon name="layers" />Duplicate</button>
        {!confirm ? <button className="btn" onClick={() => setConfirm(true)}><Icon name="trash" />Delete</button>
          : <span className="qb-confirm" role="group" aria-label={`Delete ${b.name}?`}>Delete this basket?<button className="btn" onClick={() => act.remove.mutate(b.id, { onSuccess: () => toast("Basket deleted."), onError: fail })}>Yes, delete</button><button className="btn" onClick={() => setConfirm(false)}>Keep it</button></span>}
      </div>
    </li>
  );
}

/** The words on the drop-down's bar: how many baskets are kept, or what signing in gives. */
export function basketsLine(signedIn: boolean, data: { baskets: Basket[]; max: number } | undefined): string {
  if (DEMO) return "Part of the live site";
  if (!signedIn) return "Sign in to keep your queries";
  if (!data) return "";
  return `${nf(data.baskets.length, 0)} of ${nf(data.max, 0)} saved`;
}

/** My saved baskets (task #501): always shown below the query; three at first, "View all baskets" shows the rest. */
export function BasketsView({ onOpen, onRun, onExamples, current }: { onOpen: (b: Basket) => void; onRun: (b: Basket) => void; onExamples: () => void; current: string | null }) {
  const { user } = useAuth();
  const q = useBaskets(!!user && !DEMO);
  const [all, setAll] = useState(false);
  const list = q.data?.baskets ?? [], max = q.data?.max ?? 0;
  const shown = all ? list : list.slice(0, 3);
  return (
    <section id="qb-baskets" className="card qb-bks" aria-labelledby="qb-bks-h">
      <div className="qb-sec-h">
        <div><h2 id="qb-bks-h">My saved baskets <Info g={{ key: "qb-baskets", label: "My saved baskets", what: "A basket is a query you name and keep. Run again lists today's matches without rebuilding it; Edit puts it in the query box. Counts use today's data and your plan." }} /></h2>
          {user && q.data && <p className="qb-bks-sum"><span className="qb-bks-pill">Saved baskets: {nf(list.length, 0)} / {nf(max, 0)}</span><span className="qb-bks-meter" aria-hidden="true"><i style={{ width: `${max ? Math.min(100, (list.length / max) * 100) : 0}%` }} /></span></p>}</div>
        {list.length > 3 && <button type="button" className="btn sm" aria-expanded={all} onClick={() => setAll((v) => !v)}>{all ? "Show fewer" : `View all baskets (${nf(list.length, 0)})`}</button>}
      </div>
      {DEMO ? <p className="qb-sub">Baskets are part of the live site.</p>
        : !user ? <div className="qb-bk-empty"><span className="qb-ex-ic" aria-hidden="true"><Icon name="star" /></span><div><b>Sign in to keep baskets</b><p className="qb-sub">A basket is a query you name and keep, on any device: 3 with a free account.</p></div><Link className="btn" to="/login">Sign in</Link></div>
        : q.isLoading ? <div className="skeleton" style={{ height: 120 }} aria-busy="true" />
        : q.isError ? <div className="qb-bk-empty"><div><b>We could not load your baskets</b></div><button className="btn" onClick={() => q.refetch()}>Try again</button></div>
        : list.length === 0 ? <div className="qb-bk-empty"><span className="qb-ex-ic" aria-hidden="true"><Icon name="star" /></span><div><b>No baskets yet</b><p className="qb-sub">Saved queries live here, so you can revisit them without rebuilding. Run a query, then save it as a basket.</p></div><button type="button" className="btn" onClick={onExamples}>Start from an example</button></div>
        : <>
          {list.length >= max && <p className="qb-bkbar">All {max} baskets used · <Link className="alx-link" to="/account/plan">More with {TIER[q.data!.plan === "basic" ? "silver" : "gold"].n}</Link></p>}
          <ul className="qb-bklist">{shown.map((b) => <Card key={b.id} b={b} names={list.map((x) => x.name)} onOpen={onOpen} onRun={onRun} current={b.id === current} />)}</ul>
          <p className="faint qb-foot"><Icon name="info" /> Counts use today's data and your current plan. A basket is a list that matches your rules, not advice on what to buy or sell.</p>
        </>}
    </section>
  );
}

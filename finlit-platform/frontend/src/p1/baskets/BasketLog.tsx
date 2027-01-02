// Task #621, pack 02 (Basket change log and alerts): on each saved basket of the Query builder, "N companies · last run after the <date> close · saved
// on <date>", a change chip ("+1 joined · 2 left after the 7 Dec close") and, inside the row, the tabs Companies (as today: the list a run shows),
// Changes (each run after a close against the run before; joined: "meets every rule now"; left: the rule crossed and the new value) and Alerts
// (Tell me when companies join or leave; Bell and e-mail / Bell only; one a day; counts against the plan's alert allowance; a link to Alerts).
// The log is written by the server's basket-changes job (backend/finlit/screener/basket_log.py), never in the browser. Behind the p1_baskets_log
// switch (lib/features): off, the basket card is exactly as before. Describes, never advises: joined and left say whether a company meets the rules.
import { useEffect, useId, useRef, useState } from "react";
import { Link, useLocation } from "react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useFeature } from "../../lib/features";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import type { Basket } from "../../lib/query";
import "../p1.css";
import "./baskets.css";
import { NewTag } from "../../components/NewTag";

export type LastRun = { d: string; kind: "start" | "run" | "rules" | "locked" | "invalid"; count: number | null; joined: number; left: number; chip: string | null };
export type LogBasket = Basket & { lastRun?: LastRun | null; unseen_changes?: number; alertOn?: boolean };
type Change = { d: string; kind: "joined" | "left"; symbol: string; isin: string | null; name: string; rules: { text: string }[] };
type Run = { d: string; kind: LastRun["kind"]; count: number | null; joinedN: number; leftN: number; joined: Change[]; left: Change[] };
export type ChangesBody = { runs: Run[]; changes: Change[]; more: boolean; next: string | null; savedOn: string; start: { d: string; count: number | null } | null; keepMonths: number };
export type AlertBody = { on_change: boolean; where_to: "bell_email" | "bell"; size_delta: number | null; drift_pts: number | null; last_sent: string | null; limit: number; used: number; emails: boolean };

const IST = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", timeZone: "Asia/Kolkata" });
const UTC = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", timeZone: "UTC" });
/** "7 Dec" from a trade date ("2026-12-07"); the date is the market's own, never moved by the reader's time zone. */
export const dayText = (d: string): string => UTC.format(new Date(`${d}T00:00:00Z`));
/** "1 Dec" from a saved-at time, in India's time (the site's clock). */
export const savedText = (iso: string): string => IST.format(new Date(iso));
const n0 = (n: number) => n.toLocaleString("en-IN");
const plural = (n: number, one: string, many = one + "s") => `${n0(n)} ${n === 1 ? one : many}`;

/** The change chip: the server's words for the newest run, or what the log is waiting for. */
export function chipText(b: LogBasket): string {
  const r = b.lastRun;
  if (!r) return "The log starts after the next close";
  if (r.kind === "run") return r.chip ?? `No change after the ${dayText(r.d)} close`;
  if (r.kind === "start") return `Log started after the ${dayText(r.d)} close`;
  if (r.kind === "rules") return `Rules changed: the log started again after the ${dayText(r.d)} close`;
  return `Not run after the ${dayText(r.d)} close`;
}

/** "24 companies · last run after the 7 Dec close · saved on 1 Dec" (pack 02, section 1). */
export function metaText(b: LogBasket): string {
  const r = b.lastRun;
  const run = r && r.count != null ? `${plural(r.count, "company", "companies")} · last run after the ${dayText(r.d)} close` : "Not run after a close yet";
  return `${run} · saved on ${savedText(b.createdAt)}`;
}

function Who({ c, joined }: { c: Change; joined: boolean }) {
  return (
    <li className={"p1-co " + (joined ? "p1m-in" : "p1m-out")}>
      <Link className="p1-con" to={`/stocks/${encodeURIComponent(c.symbol)}`}>{c.name || c.symbol}</Link>
      {joined ? <small>meets every rule now</small> : c.rules.map((r, i) => <small key={i}>{r.text}</small>)}
    </li>
  );
}

function RunRow({ r }: { r: Run }) {
  const head = r.kind === "start" ? `First run after the ${dayText(r.d)} close` : `After the ${dayText(r.d)} close`;
  return (
    <li>
      <div className="p1m-d"><b>{head}</b>{r.count != null && <small>{plural(r.count, "company", "companies")}</small>}</div>
      <div>
        {r.kind === "run" && r.joined.length > 0 && <div className="p1-mv"><em className="p1m-up">Joined</em><ul>{r.joined.map((c) => <Who key={c.symbol} c={c} joined />)}</ul></div>}
        {r.kind === "run" && r.left.length > 0 && <div className="p1-mv"><em className="p1m-dn">Left</em><ul>{r.left.map((c) => <Who key={c.symbol} c={c} joined={false} />)}</ul></div>}
        {r.kind === "run" && !r.joined.length && !r.left.length && <span className="p1-mut">No change.</span>}
        {r.kind === "start" && <span className="p1-mut">The basket’s companies at its first run. Changes are compared from here.</span>}
        {r.kind === "rules" && <span className="p1-mut">You changed the rules, so the log starts again from this run.</span>}
        {r.kind === "locked" && <span className="p1-mut">Not run: the query uses a ratio your plan does not include.</span>}
        {r.kind === "invalid" && <span className="p1-mut">Not run: the query needs fixing.</span>}
      </div>
    </li>
  );
}

function ChangesTab({ b }: { b: LogBasket }) {
  const qc = useQueryClient();
  const [pages, setPages] = useState<string[]>([""]);
  const seen = useMutation({ mutationFn: () => apiSend("POST", `/api/screener/baskets/${b.id}/seen`), onSuccess: () => qc.invalidateQueries({ queryKey: ["baskets"] }) });
  useEffect(() => { if ((b.unseen_changes ?? 0) > 0) seen.mutate(); }, [b.id]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="p1-tabp">
      <p className="p1-note">Each run after a close, against the run before it. Kept for 12 months.</p>
      {pages.map((before, i) => <ChangesPage key={before || "first"} b={b} before={before} last={i === pages.length - 1} onMore={(n) => setPages((p) => [...p, n])} />)}
    </div>
  );
}

function ChangesPage({ b, before, last, onMore }: { b: LogBasket; before: string; last: boolean; onMore: (next: string) => void }) {
  const q = useQuery<ChangesBody, ApiError>({ queryKey: ["basket-changes", b.id, before], queryFn: () => apiGet(`/api/screener/baskets/${b.id}/changes${before ? `?before=${before}` : ""}`), retry: false });
  if (q.isLoading) return <div className="p1-wait" aria-busy="true">Loading the changes…</div>;
  if (q.isError || !q.data) return <p className="p1-note" role="alert">We could not load the changes. <button type="button" className="p1-lk" onClick={() => q.refetch()}>Try again</button></p>;
  const d = q.data;
  return (
    <>
      <ul className="p1-log">
        {d.runs.map((r) => <RunRow key={r.d} r={r} />)}
        {!d.more && (
          <li>
            <div className="p1m-d"><b>Saved on {savedText(d.savedOn)}</b>{d.start?.count != null && <small>{plural(d.start.count, "company", "companies")} at the first run</small>}</div>
            <div className="p1-mut">The log starts the day the basket is saved{d.runs.length ? "" : "; its first entry comes after the next close"}. Earlier days are never filled in.</div>
          </li>
        )}
      </ul>
      {last && d.more && d.next && <button type="button" className="p1-btn" onClick={() => onMore(d.next!)}>Show earlier closes</button>}
    </>
  );
}

function AlertsTab({ b }: { b: LogBasket }) {
  const qc = useQueryClient();
  const id = useId();
  const key = ["basket-alert", b.id];
  const q = useQuery<AlertBody, ApiError>({ queryKey: key, queryFn: () => apiGet(`/api/screener/baskets/${b.id}/alerts`), retry: false });
  const [err, setErr] = useState("");
  const save = useMutation({
    mutationFn: (v: Pick<AlertBody, "on_change" | "where_to">) => apiSend<AlertBody>("PUT", `/api/screener/baskets/${b.id}/alerts`,
      { ...v, size_delta: q.data?.size_delta ?? null, drift_pts: q.data?.drift_pts ?? null }),
    onSuccess: (r) => { setErr(""); qc.setQueryData(key, r); qc.invalidateQueries({ queryKey: ["baskets"] }); qc.invalidateQueries({ queryKey: ["alerts"] }); },
    onError: (e) => setErr(e instanceof ApiError && e.body.detail ? e.body.detail : "That did not work. Please try again."),
  });
  if (q.isLoading) return <div className="p1-wait" aria-busy="true">Loading the alert…</div>;
  if (q.isError || !q.data) return <p className="p1-note" role="alert">We could not load this alert. <button type="button" className="p1-lk" onClick={() => q.refetch()}>Try again</button></p>;
  const a = q.data;
  return (
    <div className="p1-tabp">
      <div className="p1-swrow">
        <button type="button" className="p1-sw" role="switch" aria-checked={a.on_change} aria-labelledby={`${id}-t`} disabled={save.isPending}
          onClick={() => save.mutate({ on_change: !a.on_change, where_to: a.where_to })} />
        <div><b id={`${id}-t`}>Tell me when companies join or leave</b><p className="p1-note">One alert after a close that changes the basket, never more than one a day.</p></div>
      </div>
      {err && <p className="p1-err" role="alert">{err}</p>}
      <div className="p1-where">
        <label htmlFor={`${id}-w`}>Where</label>
        <select id={`${id}-w`} className="p1-sel" value={a.where_to} disabled={save.isPending} onChange={(e) => save.mutate({ on_change: a.on_change, where_to: e.target.value as AlertBody["where_to"] })}>
          <option value="bell_email">Bell and e-mail</option>
          <option value="bell">Bell only</option>
        </select>
        <span className="p1-note">Counts against your plan’s alert allowance: {n0(a.used)} of {n0(a.limit)} in use. Your other alerts are in <Link className="p1-lk" to="/alerts">Alerts →</Link></span>
      </div>
      {!a.emails && a.where_to === "bell_email" && <p className="p1-note">Alert e-mails are off on FinLit for now, so every alert reaches the bell.</p>}
    </div>
  );
}

/** The new parts of one basket row. Null while the p1_baskets_log switch is off, so the card is exactly as before. */
export function BasketLog({ b, onRun }: { b: LogBasket; onRun: (b: Basket) => void }) {
  const on = useFeature("p1_baskets_log");
  // task #616 (pack 12): ?changes=<basket id> (the dashboard's basket rows) opens that basket's Changes tab and brings it into view
  const asked = new URLSearchParams(useLocation().search).get("changes") === b.id;
  const [open, setOpen] = useState(asked);
  const [tab, setTab] = useState<"co" | "changes" | "alerts">("changes");
  const id = useId(), box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!on || !asked) return;
    // the basket's whole card, with its name, below the page's sticky bars (the header, and on a phone the section chips under it); aimed again as the
    // parts above it finish loading and push it down (as the dashboard's #dsh-learn link does)
    const go = (behavior: ScrollBehavior) => { const card = box.current?.closest("li") ?? box.current; if (!card) return;
      const bars = [...document.querySelectorAll<HTMLElement>("header, nav")].filter((e) => /sticky|fixed/.test(getComputedStyle(e).position)).map((e) => e.getBoundingClientRect())
        .filter((r) => r.top < 150 && r.height > 0 && r.height < 200).map((r) => r.bottom);
      card.style.scrollMarginTop = `${Math.max(0, ...bars) + 12}px`;
      card.scrollIntoView?.({ block: "start", behavior }); };
    const t = [[400, "smooth"], [1300, "auto"], [2600, "auto"]].map(([ms, how]) => window.setTimeout(() => go(how as ScrollBehavior), ms as number));
    return () => t.forEach(clearTimeout);
  }, [on]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return null;
  const unseen = b.unseen_changes ?? 0;
  const tabs: [typeof tab, string, boolean][] = [["co", b.count != null ? `Companies · ${n0(b.count)}` : "Companies", false], ["changes", "Changes", true], ["alerts", "Alerts", true]];
  return (
    <div className="p1-root" data-p1="baskets" ref={box}>
      <div className="p1-bkh">
        <p className="p1-meta">{metaText(b)}</p>
        <span className="p1-chg">{chipText(b)}<NewTag of="basketLog" className="p1-new" /></span>
        <button type="button" className="p1-btn" aria-expanded={open} aria-controls={`${id}-b`} onClick={() => setOpen((v) => !v)}>
          {open ? "Hide changes and alerts" : "Changes and alerts"}{!open && unseen > 0 ? ` · ${n0(unseen)} new` : ""}{b.alertOn ? " · alert on" : ""}<span aria-hidden="true">{open ? " ▴" : " ▾"}</span>
        </button>
      </div>
      {open && (
        <div className="p1-bkb" id={`${id}-b`}>
          <div className="p1-tabs" role="tablist" aria-label={`${b.name}: companies, changes and alerts`}>
            {tabs.map(([k, label, isNew]) => (
              <button key={k} type="button" role="tab" id={`${id}-${k}`} aria-selected={tab === k} aria-controls={`${id}-p`} onClick={() => setTab(k)}>
                {label}{isNew && <NewTag of="basketLog" className="p1-new" />}
              </button>
            ))}
          </div>
          <div role="tabpanel" id={`${id}-p`} aria-labelledby={`${id}-${tab}`}>
            {tab === "co" && (
              <div className="p1-tabp">
                <p className="p1-note">The basket’s {b.count != null ? plural(b.count, "company", "companies") : "companies"}, as the Query builder lists them after a run.</p>
                <button type="button" className="p1-btn" onClick={() => onRun(b)}>▷ Run</button>
              </div>
            )}
            {tab === "changes" && <ChangesTab b={b} />}
            {tab === "alerts" && <AlertsTab b={b} />}
          </div>
        </div>
      )}
    </div>
  );
}

/** On the Alerts page, beside "n / limit alerts used": how many of them are saved baskets' alerts (they are set on the Query builder). */
export function BasketAlertsNote({ n }: { n: number }) {
  return <span className="p1-root" data-p1="baskets-alerts"><span className="p1-inc">, {n0(n)} on <Link className="p1-lk" to="/query-builder#qb-baskets">saved baskets</Link></span></span>;
}

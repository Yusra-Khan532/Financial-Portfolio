// Task #958: /admin/alerts-news, where a team member reads each piece of company news before it is sent: the headline, the kind, the size, the filing, Approve and Reject.
// Under it, the settings of the alerts and who may look before the feature opens. Administrators only; nothing on the site links here.
import { useState } from "react";
import { Navigate } from "react-router";
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "../lib/auth";
import { useDocTitle } from "../lib/title";
import { why } from "./data";
import { addTester, decideNews, dropTester, putSetting, readNews, readSettings, shown, typed, wrongShare, type NewsItem, type NewsPage, type Setting, type Show } from "./team";
import "../styles/pagefeedback.css";
import "../styles/alerts2.css";

const TABS: [Show, string][] = [["waiting", "Waiting"], ["approved", "Approved"], ["rejected", "Rejected"], ["late", "Too old"]];
const day = (t: string) => new Date(t).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

/** Who may see the team's pages; the page itself, a sign-in, or one sentence. */
export function TeamOnly({ title, path, children }: { title: string; path: string; children: React.ReactNode }) {
  const { ready, user, isAdmin } = useAuth();
  useDocTitle(title);
  if (!ready) return null;
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(path)}`} replace />;
  if (!isAdmin || !user.mfaOk) return <section className="sec"><div className="wrap"><h1 className="ui-title">{title}</h1><p className="muted">Administrators only, signed in with the authenticator code.</p></div></section>;
  return <section className="sec"><div className="wrap pfi al2-team"><div className="eyebrow">Admin</div><h1 className="ui-title">{title}</h1>{children}</div></section>;
}

function Item({ n, kinds, done }: { n: NewsItem; kinds: NewsPage["kinds"]; done: () => void }) {
  const [kind, setKind] = useState(n.kind ?? n.guess ?? ""), [text, setText] = useState(n.headline);
  const act = useMutation({ mutationFn: (approve: boolean) => decideNews(n.id, approve ? { approve, kind, headline: text } : { approve }), onSuccess: done });
  const waiting = n.review === "waiting";
  return (
    <article className={"pfi-item" + (waiting ? " new" : "")} aria-label={`${n.name}: ${n.headline || "not sure"}`}>
      <div className="pfi-meta"><b>{n.name}</b><span>{kinds.find((k) => k.id === (n.kind ?? n.guess))?.name ?? "Kind not known"}</span>{!n.kind && <span className="pfi-st new">Not sure</span>}
        {n.size != null && <span>₹{n.size.toLocaleString("en-IN", { maximumFractionDigits: 2 })} Cr{n.percent != null && n.basis ? `, ${n.percent}% of ${n.basis}` : ""}</span>}<span className="faint">Filed {n.filed}</span></div>
      {n.why && <p className="pfi-note">{n.why}.</p>}
      {waiting && n.can_send ? (
        <div className="al2-team-form">
          <label>Kind<select value={kind} onChange={(e) => setKind(e.target.value)}><option value="">Choose</option>{kinds.map((k) => <option key={k.id} value={k.id}>{k.name}</option>)}</select></label>
          <label>Headline, after the company's name<input value={text} maxLength={160} onChange={(e) => setText(e.target.value)} placeholder="won a ₹340 Cr order, 9% of last year's sales" /></label>
          <p className="faint">Members read: News on {n.name}: {text.trim() || "…"}. It was filed with the exchange at {n.filed}.</p>
        </div>) : <p className="pfi-msg">{n.headline || "No headline."}</p>}
      <ul className="al2-team-src">{n.sources.map((s) => <li key={s.id}><a href={s.link} target="_blank" rel="noopener noreferrer">{s.source} filing</a> <span className="faint">{s.title}</span></li>)}</ul>
      {!waiting && n.reviewed_at && <p className="pfi-from faint">{n.review === "approved" ? "Approved" : "Rejected"} by {n.reviewed_by} on {day(n.reviewed_at)}{n.changed ? ", with changes" : ""}{n.review === "approved" ? (n.sent_at ? `. Sent ${day(n.sent_at)}` : ". Goes out within 10 minutes") : ""}</p>}
      {waiting && <div className="pf-act pfi-act">
        {n.can_send && <button type="button" className="btn sm primary" disabled={act.isPending} onClick={() => act.mutate(true)}>Approve</button>}
        <button type="button" className="btn sm" disabled={act.isPending} onClick={() => act.mutate(false)}>Reject</button></div>}
      {act.isError && <div className="pf-err" role="alert">{why(act.error)}</div>}
    </article>);
}

function Row({ s, done }: { s: Setting; done: () => void }) {
  const [text, setText] = useState(shown(s.value));
  const put = useMutation({ mutationFn: (v: unknown) => putSetting(s.name, v), onSuccess: done });
  return (
    <li><label htmlFor={"set-" + s.name}>{s.what}</label>
      {typeof s.value === "boolean"
        ? <button id={"set-" + s.name} type="button" className="btn sm" aria-pressed={s.value} disabled={put.isPending} onClick={() => put.mutate(!s.value)}>{s.value ? "On. Turn off" : "Off. Turn on"}</button>
        : <span className="al2-team-set"><input id={"set-" + s.name} value={text} onChange={(e) => setText(e.target.value)} /><button type="button" className="btn sm" disabled={put.isPending || text === shown(s.value)} onClick={() => put.mutate(typed(text, s.value))}>Save</button></span>}
      {shown(s.value) !== shown(s.start) && <small className="faint">Starting value: {shown(s.start) || "empty"}</small>}
      {put.isError && <span className="pf-err" role="alert">{why(put.error)}</span>}</li>);
}

export function AlertSettings() {
  const qc = useQueryClient(), again = () => void qc.invalidateQueries({ queryKey: ["alerts2team"] });
  const q = useQuery({ queryKey: ["alerts2team", "settings"], queryFn: readSettings, retry: false });
  const [email, setEmail] = useState("");
  const add = useMutation({ mutationFn: () => addTester(email), onSuccess: () => { setEmail(""); again(); } }), drop = useMutation({ mutationFn: dropTester, onSuccess: again });
  return (
    <details className="pfi-sum"><summary>Settings of the alerts</summary>
      {q.isError && <div className="pf-err" role="alert">{why(q.error, "Could not read the settings.")}</div>}
      {q.data && <>
        <p className="muted">{q.data.on ? "The new Alerts are open to every member." : "The new Alerts are off. Only the members below can see them."}</p>
        <p className="muted">{q.data.whatsapp.ready ? "WhatsApp is connected to Meta." : "WhatsApp is not connected yet: Meta's keys are missing on the server."} {q.data.whatsapp.numbers.toLocaleString("en-IN")} confirmed numbers, {q.data.whatsapp.month.toLocaleString("en-IN")} messages this month{q.data.whatsapp.cost ? `, about ₹${q.data.whatsapp.cost.toLocaleString("en-IN")}` : ""}.</p>
        <form className="al2-team-set" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}><label htmlFor="al-tester">Let a member look before it opens</label><input id="al-tester" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@example.com" /><button className="btn sm" disabled={add.isPending}>Add</button></form>
        {add.isError && <div className="pf-err" role="alert">{why(add.error)}</div>}
        <ul className="al2-team-list">{q.data.testers.map((t) => <li key={t.id}>{t.email} <button type="button" className="btn sm" onClick={() => drop.mutate(t.id)}>Remove</button></li>)}</ul>
        <ul className="al2-team-list">{q.data.settings.map((s) => <Row key={s.name + shown(s.value)} s={s} done={again} />)}</ul></>}
    </details>);
}

export function NewsReviewPage() {
  return <TeamOnly title="Company news review" path="/admin/alerts-news"><Review /></TeamOnly>;
}

function Review() {
  const [show, setShow] = useState<Show>("waiting"), qc = useQueryClient();
  const q = useInfiniteQuery({ queryKey: ["alerts2team", "news", show], initialPageParam: null as number | null, queryFn: ({ pageParam }) => readNews(show, pageParam), getNextPageParam: (p) => p.next, retry: false });
  const first = q.data?.pages[0], c = first?.counts, w = c ? wrongShare(c) : null;
  const again = () => void qc.invalidateQueries({ queryKey: ["alerts2team"] });
  return (<>
    <p className="muted">{first ? (first.review ? "Nothing is sent before it is approved here." : "The review step is off: news the rules are sure of is sent at once, the rest waits here.") : "Loading…"} Each headline is a fact and its size, never a view.</p>
    <div className="pfi-bar"><div className="seg" role="group" aria-label="Show">{TABS.map(([k, l]) => <button key={k} type="button" aria-pressed={show === k} onClick={() => setShow(k)}>{l}{c ? ` (${c[k]})` : ""}</button>)}</div></div>
    {c && <details className="pfi-sum"><summary>{c.filings.toLocaleString("en-IN")} filings sorted in {c.days} days{w != null ? `, ${w.toFixed(1)}% of the reviewed ones were wrong` : ""}</summary>
      <table><thead><tr><th scope="col">Kind</th><th scope="col" className="num">Filings</th></tr></thead><tbody>
        {first!.kinds.map((k) => <tr key={k.id}><th scope="row">{k.name}</th><td className="num">{c.kinds[k.id] ?? 0}</td></tr>)}
        <tr><th scope="row">Left out</th><td className="num">{c.left_out.toLocaleString("en-IN")}</td></tr><tr><th scope="row">Not sure, in the list above</th><td className="num">{c.not_sure}</td></tr><tr><th scope="row">File still to be read</th><td className="num">{c.to_read}</td></tr></tbody></table>
      <p className="faint">The review step can go when fewer than 1 in 20 are wrong (rejected, or changed before approving).</p></details>}
    {q.isError && <div className="pf-err" role="alert">{why(q.error, "Could not read the list.")}</div>}
    {first && !first.news.length && <p className="muted">Nothing here.</p>}
    {q.data?.pages.flatMap((p) => p.news).map((n) => <Item key={n.id + n.review} n={n} kinds={first!.kinds} done={again} />)}
    {q.hasNextPage && <button type="button" className="btn sm" disabled={q.isFetchingNextPage} onClick={() => void q.fetchNextPage()}>Show more</button>}
    <AlertSettings />
  </>);
}

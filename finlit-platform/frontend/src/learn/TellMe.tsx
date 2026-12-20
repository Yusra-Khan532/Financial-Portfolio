// Task #845 (FinLit AI plan C4): "Since you last read" on a doc, and "Tell me when" for a company or a topic (the Learn hub's For you card).
// The doc follows stay the doc's own Follow button; the nightly learn-tell-me job (backend finlit/learn/tellme.py) sends one bell item a night.
import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiGet, apiSend } from "../lib/api";

export type Since = { last_read: string; rewritten: { key: string; title: string }[]; added: { key: string; title: string }[]; changes: number };
export type Watch = { id: number; kind: "company" | "topic"; value: string; label: string; createdAt: string };
export type Watches = { watches: Watch[]; docs: { docId: string; name: string; to: string }[]; max: number };

const DAY = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" });

/** The line under a doc's title: what was rewritten, added or published since the member last read it. Nothing when nothing changed. */
export function SinceLine({ since, jump }: { since: Since | null | undefined; jump: (key: string) => void }) {
  if (!since) return null;
  const n = since.rewritten.length + since.added.length;
  if (!n && !since.changes) return null;
  const list = (xs: { key: string; title: string }[]) => xs.map((x, i) => <span key={x.key}>{i > 0 && ", "}<button type="button" className="lk-clear" onClick={() => jump(x.key)}>{x.title}</button></span>);
  return (
    <p className="lk-since" role="status"><b>Since you last read it on {DAY.format(new Date(since.last_read))}:</b>{" "}
      {since.rewritten.length > 0 && <>{since.rewritten.length} {since.rewritten.length === 1 ? "section" : "sections"} rewritten ({list(since.rewritten)}). </>}
      {since.added.length > 0 && <>{since.added.length} new {since.added.length === 1 ? "section" : "sections"} ({list(since.added)}). </>}
      {since.changes > 0 && <>{since.changes} new {since.changes === 1 ? "line" : "lines"} in What changed.</>}
    </p>
  );
}

/** "Tell me when" a company or a topic is mentioned in a Learn update, and the docs followed; one bell item a night. */
export function TellMeWhen() {
  const qc = useQueryClient();
  const q = useQuery<Watches>({ queryKey: ["learn", "watch"], queryFn: () => apiGet("/api/learn/watch"), staleTime: 60_000, retry: 1 });
  const [kind, setKind] = useState<"company" | "topic">("company");
  const [value, setValue] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const add = async (e: FormEvent) => {
    e.preventDefault();
    if (!value.trim()) return;
    setBusy(true); setErr(null);
    try { await apiSend("PUT", "/api/learn/watch", { kind, value: value.trim() }); setValue(""); await qc.invalidateQueries({ queryKey: ["learn", "watch"] }); }
    catch (x) { setErr((x as { body?: { detail?: string } })?.body?.detail || "That could not be added. Please try again."); }
    finally { setBusy(false); }
  };
  const remove = async (id: number) => {
    try { await apiSend("DELETE", `/api/learn/watch/${id}`); await qc.invalidateQueries({ queryKey: ["learn", "watch"] }); } catch { /* the row stays */ }
  };
  const d = q.data;
  return (
    <div className="lk-tell">
      <h4>Tell me when</h4>
      <p className="lk-sm">A company or a topic is named in a Learn update, or a doc you follow changes: one bell item a night.</p>
      <form className="lk-tell-f" onSubmit={add}>
        <label className="sr-only" htmlFor="lk-tell-kind">What to watch</label>
        <select id="lk-tell-kind" value={kind} onChange={(e) => setKind(e.target.value as "company" | "topic")}><option value="company">Company (NSE symbol)</option><option value="topic">Topic (1 to 4 words)</option></select>
        <label className="sr-only" htmlFor="lk-tell-v">{kind === "company" ? "NSE symbol" : "Topic"}</label>
        <input id="lk-tell-v" value={value} maxLength={60} placeholder={kind === "company" ? "e.g. HDFCBANK" : "e.g. credit growth"} onChange={(e) => setValue(e.target.value)} />
        <button type="submit" className="lk-btn lk-btn-2" disabled={busy || !value.trim()}>Add</button>
      </form>
      {err && <p className="formerr" role="alert">{err}</p>}
      {q.isError && <p className="lk-sm">Your list could not be loaded.</p>}
      {d && (d.watches.length > 0 || d.docs.length > 0) && <ul className="lk-tell-l">
        {d.watches.map((w) => <li key={w.id}><span>{w.label}<small>{w.kind === "company" ? "Company" : "Topic"}</small></span>
          <button type="button" className="lk-clear" aria-label={`Stop telling me about ${w.label}`} onClick={() => remove(w.id)}>Remove</button></li>)}
        {d.docs.map((x) => <li key={x.docId}><span><Link to={x.to}>{x.name}</Link><small>Doc you follow</small></span></li>)}
      </ul>}
    </div>
  );
}

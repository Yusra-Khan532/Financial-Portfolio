// Task #781 (FinLit AI plan D18): Account > FinLit AI > "What FinLit AI remembers about you": every fact the member gave FinLit AI (by saying
// "remember ..." in the chat, or added here), in their own words: edit one in place, delete one, add one, or delete them all after a confirm.
// The facts are the member's own and are used only in their own written answers, to describe, never to advise (backend ask/facts.py).
import { useEffect, useState } from "react";
import { Button, Card, H2 } from "./ui";
import { ApiError } from "../lib/api";
import { FACT_KINDS, addFact, clearFacts, deleteFact, editFact, loadFacts, type AskFact, type FactKind } from "../lib/askMemory";
import "../styles/ask-memory.css";

const why = (e: unknown, fallback: string) => (e instanceof ApiError && e.body?.detail ? e.body.detail : fallback);

export function AccountAiFacts() {
  const [list, setList] = useState<AskFact[] | null>(null);
  const [max, setMax] = useState(30);
  const [remember, setRemember] = useState(true);
  const [failed, setFailed] = useState(false);
  const [draft, setDraft] = useState("");
  const [kind, setKind] = useState<FactKind | "">("");
  const [editing, setEditing] = useState<{ id: number; text: string } | null>(null);
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  useEffect(() => {
    let live = true;
    loadFacts().then((d) => { if (live) { setList(d.facts); setMax(d.max); setRemember(d.remember); } }).catch(() => { if (live) setFailed(true); });
    return () => { live = false; };
  }, []);
  const run = async (f: () => Promise<void>, fail: string) => {
    setBusy(true); setMsg(null);
    try { await f(); } catch (e) { setMsg({ ok: false, text: why(e, fail) }); } finally { setBusy(false); }
  };
  const add = () => run(async () => {
    const t = draft.trim();
    if (t.length < 2) return;
    const f = await addFact(t, kind || undefined);
    setList((l) => [...(l ?? []).filter((x) => x.id !== f.id), f]); setDraft(""); setKind(""); setMsg({ ok: true, text: "Kept." });
  }, "This could not be kept just now. Please try again.");
  const save = () => run(async () => {
    if (!editing || editing.text.trim().length < 2) return;
    const f = await editFact(editing.id, { text: editing.text.trim() });
    setList((l) => (l ?? []).map((x) => (x.id === f.id ? f : x))); setEditing(null); setMsg({ ok: true, text: "Saved." });
  }, "This could not be saved just now. Please try again.");
  const remove = (id: number) => run(async () => { await deleteFact(id); setList((l) => (l ?? []).filter((x) => x.id !== id)); setMsg({ ok: true, text: "Deleted." }); },
    "This could not be deleted just now. Please try again.");
  const clearAll = () => run(async () => { const r = await clearFacts(); setList([]); setConfirm(false); setMsg({ ok: true, text: r.deleted === 1 ? "1 fact was deleted." : `${r.deleted} facts were deleted.` }); },
    "Your facts could not be deleted just now. Please try again.");
  const n = list?.length ?? 0;
  return (
    <Card as="section" className="aim-acct" aria-labelledby="aim-facts-h">
      <H2 id="aim-facts-h">What FinLit AI remembers about you</H2>
      <p className="muted">Facts you gave FinLit AI, in your own words: your goal, how long you invest for, what you want to avoid. Say “remember that …” in
        the chat, or add one here. FinLit AI uses them in your own answers where they help describe; it never advises from them. Only you can see them;
        at most {max}.</p>
      {!remember && <p className="aim-off" role="note">“Remember my FinLit AI questions” is switched off, so these are not used in answers now and no new ones are kept from the chat.</p>}
      {failed ? <p className="formerr" role="alert">What FinLit AI keeps about you could not be read just now. Please try again later.</p>
        : list === null ? <p className="aim-count" role="status">Reading what FinLit AI keeps…</p>
        : n === 0 ? <p className="aim-count">FinLit AI keeps no facts about you.</p>
        : <ul className="aim-facts" aria-label="Facts FinLit AI keeps about you">{list.map((f) => (
          <li key={f.id} className="aim-fact">
            {editing?.id === f.id ? (
              <form className="aim-fact-edit" onSubmit={(e) => { e.preventDefault(); void save(); }}>
                <label className="sr-only" htmlFor={`aim-fe-${f.id}`}>Edit this fact</label>
                <input id={`aim-fe-${f.id}`} value={editing.text} maxLength={200} onChange={(e) => setEditing({ id: f.id, text: e.target.value })} autoFocus />
                <div className="aim-row"><Button type="submit" variant="primary" size="sm" disabled={busy || editing.text.trim().length < 2}>Save</Button>
                  <Button size="sm" onClick={() => setEditing(null)} disabled={busy}>Cancel</Button></div>
              </form>
            ) : <>
              <span className="aim-fact-t"><span>{f.text}</span><small className="aim-meta">{f.label} · {f.source === "chat" ? "from the chat" : "added here"}</small></span>
              <span className="aim-row">
                <Button variant="quiet" size="sm" onClick={() => { setMsg(null); setEditing({ id: f.id, text: f.text }); }} disabled={busy} aria-label={`Edit: ${f.text}`}>Edit</Button>
                <Button variant="quiet" size="sm" onClick={() => void remove(f.id)} disabled={busy} aria-label={`Delete: ${f.text}`}>Delete</Button>
              </span>
            </>}
          </li>))}</ul>}
      {list !== null && !failed && n < max && (
        <form className="aim-fact-add" onSubmit={(e) => { e.preventDefault(); void add(); }}>
          <label htmlFor="aim-fact-new">Add a fact</label>
          <div className="aim-row">
            <input id="aim-fact-new" value={draft} maxLength={200} placeholder="For example: I invest for 15 years" onChange={(e) => setDraft(e.target.value)} />
            <select aria-label="Kind of fact" value={kind} onChange={(e) => setKind(e.target.value as FactKind | "")}>
              <option value="">Kind: work it out</option>
              {FACT_KINDS.map((k) => <option key={k.id} value={k.id}>{k.label}</option>)}
            </select>
            <Button type="submit" disabled={busy || draft.trim().length < 2}>Add</Button>
          </div>
        </form>)}
      {n > 0 && (!confirm ? <div className="aim-row"><Button onClick={() => { setMsg(null); setConfirm(true); }} disabled={busy}>Delete all facts</Button></div> : (
        <div className="aim-confirm" role="group" aria-label="Confirm deleting every fact">
          <p>Delete all {n} fact{n === 1 ? "" : "s"} FinLit AI keeps about you? This cannot be undone.</p>
          <div className="aim-row"><Button variant="primary" onClick={() => void clearAll()} disabled={busy}>Yes, delete them</Button>
            <Button onClick={() => setConfirm(false)} disabled={busy}>Keep them</Button></div>
        </div>))}
      {msg && <p className={msg.ok ? "formok" : "formerr"} role={msg.ok ? "status" : "alert"}>{msg.text}</p>}
    </Card>
  );
}

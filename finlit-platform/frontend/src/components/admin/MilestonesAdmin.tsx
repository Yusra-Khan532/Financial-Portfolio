// Console > Company history (task #496): the milestones of a company's history timeline (section 01 of the company report). The team adds, edits,
// orders, publishes and removes them here; the page draws whatever is published, so no card is ever hard-coded and nothing is written by a model.
// The server refuses to publish a milestone that has no source, a summary outside 20 to 35 words, a link that is not https, a future year or
// wording that reads as advice, and lists the reasons; a draft can still be saved. Every write is admin + MFA, CSRF checked and audited.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { ExtMark } from "../../lib/icons";

type Fields = { year: number; event_date: string; category: string; title: string; summary: string; overview: string; background: string;
  developments: { date: string; text: string }[]; achievements: string[]; significance: string; images: { url: string; caption: string; credit: string }[];
  documents: { url: string; title: string }[]; sources: { title: string; url: string; publisher: string; date: string }[]; display_order: number; published: boolean };
type Row = { id: number; year: number; category: string; title: string; summary: string; published: boolean; problems: string[]; fields: Fields; updatedBy: string | null; updatedAt: string | null };
type List = { symbol: string; name: string | null; items: Row[]; categories: string[]; summaryWords: [number, number] };

const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const words = (s: string) => (s.trim() ? s.trim().split(/\s+/).length : 0);
/** The list fields are edited one item a line, parts split by " | " (written down in the form so nobody has to guess). */
const lines = (s: string) => s.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => l.split("|").map((p) => p.trim()));
const join = (rows: string[][]) => rows.map((r) => r.join(" | ").replace(/(\s\|\s)+$/, "")).join("\n");
const EMPTY: Fields = { year: new Date().getFullYear() - 1, event_date: "", category: "", title: "", summary: "", overview: "", background: "", developments: [], achievements: [],
  significance: "", images: [], documents: [], sources: [], display_order: 0, published: false };

type Draft = { year: string; event_date: string; category: string; title: string; summary: string; overview: string; background: string; developments: string;
  achievements: string; significance: string; images: string; documents: string; sources: string; display_order: string };
const toDraft = (f: Fields): Draft => ({ year: String(f.year), event_date: f.event_date || "", category: f.category, title: f.title, summary: f.summary, overview: f.overview,
  background: f.background, significance: f.significance, display_order: String(f.display_order),
  developments: join(f.developments.map((d) => [d.date, d.text])), achievements: f.achievements.join("\n"),
  images: join(f.images.map((i) => [i.url, i.caption, i.credit])), documents: join(f.documents.map((d) => [d.url, d.title])),
  sources: join(f.sources.map((s) => [s.title, s.url, s.publisher, s.date])) });
const fromDraft = (d: Draft, published: boolean): Fields => ({
  year: Number(d.year) || 0, event_date: d.event_date.trim(), category: d.category.trim(), title: d.title.trim(), summary: d.summary.trim(), overview: d.overview.trim(),
  background: d.background.trim(), significance: d.significance.trim(), display_order: Number(d.display_order) || 0, published,
  developments: lines(d.developments).map((p) => (p.length > 1 ? { date: p[0], text: p.slice(1).join(" | ") } : { date: "", text: p[0] })),
  achievements: d.achievements.split("\n").map((l) => l.trim()).filter(Boolean),
  images: lines(d.images).map(([url, caption = "", credit = ""]) => ({ url, caption, credit })),
  documents: lines(d.documents).map(([url, title = ""]) => ({ url, title: title || url })),
  sources: lines(d.sources).map(([title, url = "", publisher = "", date = ""]) => ({ title, url, publisher, date })) });

function Editor({ symbol, row, categories, span, nextOrder, onDone }: { symbol: string; row: Row | null; categories: string[]; span: [number, number]; nextOrder: number; onDone: () => void }) {
  const qc = useQueryClient();
  const [d, setD] = useState<Draft>(() => toDraft(row?.fields ?? { ...EMPTY, display_order: nextOrder }));
  const set = (k: keyof Draft) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setD({ ...d, [k]: e.target.value });
  const save = useMutation({
    mutationFn: (published: boolean) => row ? apiSend<Row>("PUT", `/api/admin/milestones/${encodeURIComponent(symbol)}/${row.id}`, fromDraft(d, published))
      : apiSend<Row>("POST", `/api/admin/milestones/${encodeURIComponent(symbol)}`, fromDraft(d, published)),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["milestones-admin", symbol] }); qc.invalidateQueries({ queryKey: ["milestones", symbol] }); onDone(); } });
  const n = words(d.summary), okWords = n >= span[0] && n <= span[1];
  const err = save.error instanceof ApiError ? (save.error.body as { problems?: string[] }).problems : undefined;
  const ta = (k: keyof Draft, label: string, hint: string, rows = 3, max = 6000) => (
    <label className="fld"><span>{label} <small className="faint">{hint}</small></span><textarea rows={rows} value={d[k]} onChange={set(k)} maxLength={max} /></label>);
  return (
    <section className="card acct-c">
      <h2>{row ? `Edit: ${row.year} · ${row.title}` : "Add a milestone"}</h2>
      <p className="muted">Only facts from a named source. It is published only with at least one source, a 20 to 35 word summary and https links; a draft can be saved without them.</p>
      <div className="row-gap">
        <label className="fld"><span>Year</span><input inputMode="numeric" value={d.year} onChange={set("year")} maxLength={4} style={{ width: 90 }} /></label>
        <label className="fld"><span>Exact date <small className="faint">(optional: 1977-03-15, 1977-03 or "March 1977")</small></span><input value={d.event_date} onChange={set("event_date")} maxLength={40} /></label>
        <label className="fld"><span>Category</span><input list="ms-cats" value={d.category} onChange={set("category")} maxLength={24} /></label>
        <datalist id="ms-cats">{categories.map((c) => <option key={c} value={c} />)}</datalist>
        <label className="fld"><span>Order <small className="faint">(left to right)</small></span><input inputMode="numeric" value={d.display_order} onChange={set("display_order")} style={{ width: 80 }} /></label>
      </div>
      <label className="fld"><span>Title <small className="faint">(a concise description, up to 90 characters)</small></span><input value={d.title} onChange={set("title")} maxLength={90} /></label>
      <label className="fld"><span>Summary on the card <small className={okWords ? "faint" : "down"}>{n} words (needs {span[0]} to {span[1]})</small></span><textarea rows={3} value={d.summary} onChange={set("summary")} maxLength={400} /></label>
      {ta("overview", "1. Historical overview", "(the full description of the event; blank lines start new paragraphs)", 5)}
      {ta("background", "2. Background and context", "(optional)")}
      {ta("developments", "3. Major developments", "(one a line: date | what happened)")}
      {ta("achievements", "4. Important achievements", "(one a line)")}
      {ta("significance", "5. Historical significance", "(optional)")}
      {ta("images", "6. Images", "(one a line: https address | caption | credit)", 2)}
      {ta("documents", "6. Archival documents and related links", "(one a line: https address | title)", 2)}
      {ta("sources", "7. Sources and references", "(one a line: title | https address | publisher | date; at least one to publish)", 3)}
      {(row?.problems.length ?? 0) > 0 && !err && <div className="formerr"><b>Not publishable yet:</b><ul>{row!.problems.map((p, i) => <li key={i}>{p}</li>)}</ul></div>}
      {save.error && <div className="formerr" role="alert">{err ? <><b>Not published:</b><ul>{err.map((p, i) => <li key={i}>{p}</li>)}</ul></> : msg(save.error)}</div>}
      <div className="row-gap">
        <button className="btn primary" disabled={save.isPending} onClick={() => save.mutate(true)}>Save and publish</button>
        <button className="btn" disabled={save.isPending} onClick={() => save.mutate(false)}>{row?.published ? "Save as draft (takes it off the page)" : "Save as draft"}</button>
        <button className="btn" onClick={onDone}>Cancel</button>
      </div>
    </section>);
}

export function MilestonesAdmin() {
  const qc = useQueryClient();
  const [input, setInput] = useState(""), [symbol, setSymbol] = useState("");
  const [edit, setEdit] = useState<Row | "new" | null>(null);
  const list = useQuery({ queryKey: ["milestones-admin", symbol], queryFn: () => apiGet<List>(`/api/admin/milestones/${encodeURIComponent(symbol)}`), enabled: !!symbol, retry: false });
  const del = useMutation({ mutationFn: (id: number) => apiSend("DELETE", `/api/admin/milestones/${encodeURIComponent(symbol)}/${id}`),
    onSettled: () => { qc.invalidateQueries({ queryKey: ["milestones-admin", symbol] }); qc.invalidateQueries({ queryKey: ["milestones", symbol] }); } });
  const d = list.data;
  return (
    <>
      <section className="card acct-c">
        <h2>Company history</h2>
        <p className="muted">The milestones on a company's history timeline (company report, section 01). Readers see only published milestones; each needs at least one source.</p>
        <form className="row-gap" onSubmit={(e) => { e.preventDefault(); setEdit(null); setSymbol(input.trim().toUpperCase()); }}>
          <label className="fld"><span>Company code (NSE)</span><input value={input} onChange={(e) => setInput(e.target.value)} placeholder="RELIANCE" maxLength={24} /></label>
          <button className="btn primary" type="submit" disabled={!input.trim()}>Open</button>
        </form>
        {list.isError && <div className="formerr" role="alert">{msg(list.error)}</div>}
        {d && <>
          <p><b>{d.name ?? d.symbol}</b> ({d.symbol}) · {d.items.filter((r) => r.published).length} published, {d.items.filter((r) => !r.published).length} draft{" "}
            · <a href={`/stocks/${encodeURIComponent(d.symbol)}#history`} target="_blank" rel="noopener noreferrer">See it on the company page<ExtMark /></a></p>
          {d.items.length === 0 ? <p className="muted">No milestones yet: the page tells readers so.</p> : (
            <div className="tw"><table className="qtt">
              <thead><tr><th>Order</th><th>Year</th><th>Category</th><th>Title</th><th>State</th><th /></tr></thead>
              <tbody>{d.items.map((r) => (
                <tr key={r.id}>
                  <td>{r.fields.display_order}</td><td>{r.year}</td><td>{r.category}</td><td>{r.title}</td>
                  <td>{r.published ? "Published" : r.problems.length ? `Draft (${r.problems.length} to fix)` : "Draft"}</td>
                  <td className="row-gap"><button className="btn" onClick={() => setEdit(r)}>Edit</button>
                    <button className="btn" disabled={del.isPending} onClick={() => { if (window.confirm(`Remove "${r.year} · ${r.title}"? This cannot be undone.`)) del.mutate(r.id); }}>Remove</button></td>
                </tr>))}</tbody>
            </table></div>)}
          {del.error && <div className="formerr" role="alert">{msg(del.error)}</div>}
          {!edit && <button className="btn" onClick={() => setEdit("new")}>Add a milestone</button>}
        </>}
      </section>
      {d && edit && <Editor key={edit === "new" ? "new" : edit.id} symbol={d.symbol} row={edit === "new" ? null : edit} categories={d.categories} span={d.summaryWords}
        nextOrder={Math.max(0, ...d.items.map((r) => r.fields.display_order)) + 1} onDone={() => setEdit(null)} />}
    </>);
}

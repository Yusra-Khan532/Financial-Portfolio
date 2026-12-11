// Console > News journal (task #535): the FinLit team writes, previews, publishes, edits, takes down and removes News Journal posts (world and
// market news, shown on /news/journal beside the live exchange feed). Nothing is seeded and nothing is written by a model. The server refuses to
// publish a post without a dated https source, a writer's name, a 15 to 60 word summary or a 60 word body, or with wording that reads as advice,
// and lists the reasons; a draft can still be saved. Every write is admin + authenticator code, CSRF checked and audited (finlit/newsjournal.py).
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import sanitize from "../../lib/sanitize";
import { journalDay, journalPath, REGIONS, type JournalSource } from "../../lib/newsJournal";
import "../../styles/news-journal.css";   // the preview draws the body as the post page does (.nj-body)

type Fields = { title: string; slug: string; summary: string; body: string; region: string; tags: string[]; sources: JournalSource[]; author: string; status: "draft" | "published" };
import { ExtMark } from "../../lib/icons";
type Row = { id: number; slug: string; title: string; region: string; status: "draft" | "published"; problems: string[]; fields: Fields; slugLocked: boolean;
  publishedAt: string | null; updatedAt: string | null; updatedBy: string | null };
type List = { items: Row[]; regions: string[]; summaryWords: [number, number]; bodyWordsMin: number; titleChars: [number, number]; tagsMax: number };
type Preview = { html: string; problems: string[]; words: number; summaryWords: number };

const msg = (e: unknown) => (e instanceof ApiError ? (e.body as { detail?: string; status?: string }).detail || (e.body as { status?: string }).status || "Failed" : "Could not reach the server.");
const words = (s: string) => (s.trim() ? s.trim().split(/\s+/).length : 0);
type Draft = { title: string; slug: string; summary: string; body: string; region: string; tags: string; sources: string; author: string };
const toDraft = (f: Fields): Draft => ({ title: f.title, slug: f.slug, summary: f.summary, body: f.body, region: f.region, author: f.author, tags: f.tags.join(", "),
  sources: f.sources.map((s) => [s.title, s.url || "", s.publisher || "", s.date || ""].join(" | ").replace(/(\s\|\s)+$/, "")).join("\n") });
/** Sources are typed one a line, "title | https address | publisher | date" (written on the form, so nobody has to guess). */
export const parseSources = (text: string): JournalSource[] => text.split("\n").map((l) => l.trim()).filter(Boolean)
  .map((l) => l.split("|").map((p) => p.trim())).map(([title, url = "", publisher = "", date = ""]) => ({ title, url, publisher, date }));
export const parseTags = (text: string) => text.split(",").map((t) => t.trim()).filter(Boolean);
const fromDraft = (d: Draft, status: Fields["status"]): Fields => ({ title: d.title.trim(), slug: d.slug.trim(), summary: d.summary.trim(), body: d.body, region: d.region,
  tags: parseTags(d.tags), sources: parseSources(d.sources), author: d.author.trim(), status });

function Editor({ row, meta, onDone }: { row: Row | null; meta: List; onDone: () => void }) {
  const qc = useQueryClient();
  const { user } = useAuth();
  const [d, setD] = useState<Draft>(() => row ? toDraft(row.fields) : { title: "", slug: "", summary: "", body: "", region: "Global", tags: "", sources: "", author: user?.name || "" });
  const [preview, setPreview] = useState<Preview | null>(null);
  const set = (k: keyof Draft) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => { setD({ ...d, [k]: e.target.value }); };
  const done = () => { qc.invalidateQueries({ queryKey: ["news-journal-admin"] }); qc.invalidateQueries({ queryKey: ["news-journal"] }); qc.invalidateQueries({ queryKey: ["news-journal-post"] }); };
  const save = useMutation({
    mutationFn: (status: Fields["status"]) => row ? apiSend<Row>("PUT", `/api/admin/news-journal/${row.id}`, fromDraft(d, status)) : apiSend<Row>("POST", "/api/admin/news-journal", fromDraft(d, status)),
    onSuccess: () => { done(); onDone(); } });
  const look = useMutation({ mutationFn: () => apiSend<Preview>("POST", "/api/admin/news-journal/preview", fromDraft(d, "draft")), onSuccess: (p) => setPreview(p) });
  const [lo, hi] = meta.summaryWords, n = words(d.summary), okSum = n >= lo && n <= hi, bw = words(d.body.replace(/[#>*_[\]()-]/g, " "));
  const err = save.error instanceof ApiError ? (save.error.body as { problems?: string[] }).problems : undefined;
  return (
    <section className="card acct-c">
      <h2>{row ? `Edit: ${row.title}` : "Write a post"}</h2>
      <p className="muted">Facts from named sources only, in FinLit's voice: describe what happened, never advise (no buy, sell, hold, target, “best”). A post is published only with a writer's name,
        a {lo} to {hi} word summary, a body of {meta.bodyWordsMin} words or more and at least one source with its https address and date; a draft can be saved without them.</p>
      <div className="form agrid nj-form">
        <label className="wide">Title <span className="faint">({meta.titleChars[0]} to {meta.titleChars[1]} characters; {d.title.trim().length} now)</span><input value={d.title} onChange={set("title")} maxLength={200} /></label>
        <label>Region<select value={d.region} onChange={set("region")}>{(meta.regions.length ? meta.regions : REGIONS).map((r) => <option key={r} value={r}>{r}</option>)}</select></label>
        <label>Writer's name <span className="faint">(shown under the title)</span><input value={d.author} onChange={set("author")} maxLength={120} /></label>
        <label>Tags <span className="faint">(up to {meta.tagsMax}, with commas)</span><input value={d.tags} onChange={set("tags")} maxLength={200} placeholder="Rates, Oil, Rupee" /></label>
        <label>Address <span className="faint">{row?.slugLocked ? "(fixed once published, so links keep working)" : "(blank: made from the title)"}</span>
          <input value={d.slug} onChange={set("slug")} maxLength={120} disabled={!!row?.slugLocked} placeholder="made from the title" /></label>
        <label className="wide">Summary <span className={okSum ? "faint" : "down"}>{n} words (needs {lo} to {hi}); shown on the card and to search engines</span><textarea rows={3} value={d.summary} onChange={set("summary")} maxLength={1200} /></label>
        <label className="wide">Body <span className={bw >= meta.bodyWordsMin ? "faint" : "down"}>about {bw} words (needs {meta.bodyWordsMin} or more)</span>
          <span className="faint nj-hint">Markdown: a blank line starts a paragraph; ## heading, ### smaller heading, - list, 1. numbered list, &gt; quote, **bold**, *italic*, [text](https://address)</span>
          <textarea className="nj-mono" rows={14} value={d.body} onChange={set("body")} maxLength={40000} /></label>
        <label className="wide">Sources <span className="faint">(one a line: title | https address | publisher | date)</span>
          <span className="faint nj-hint">For example: RBI policy statement | https://www.rbi.org.in/... | Reserve Bank of India | 5 Dec 2026</span>
          <textarea className="nj-mono" rows={4} value={d.sources} onChange={set("sources")} maxLength={8000} /></label>
      </div>
      {(row?.problems.length ?? 0) > 0 && !err && !preview && <div className="formerr"><b>Not publishable yet:</b><ul>{row!.problems.map((p, i) => <li key={i}>{p}</li>)}</ul></div>}
      {save.error && <div className="formerr" role="alert">{err ? <><b>Not published:</b><ul>{err.map((p, i) => <li key={i}>{p}</li>)}</ul></> : msg(save.error)}</div>}
      {look.error && <div className="formerr" role="alert">{msg(look.error)}</div>}
      {preview && (
        <div className="card" style={{ padding: 16 }} aria-label="Preview">
          <b>Preview</b> <span className="faint">(not saved; how readers will see the body)</span>
          {preview.problems.length > 0 ? <div className="formerr"><b>Before it can be published:</b><ul>{preview.problems.map((p, i) => <li key={i}>{p}</li>)}</ul></div> : <p className="up">Ready to publish.</p>}
          <div className="nj-body" dangerouslySetInnerHTML={{ __html: sanitize(preview.html) }} />
        </div>)}
      <div className="row-gap">
        <button className="btn" disabled={look.isPending} onClick={() => look.mutate()}>Preview</button>
        <button className="btn primary" disabled={save.isPending} onClick={() => save.mutate("published")}>{row?.status === "published" ? "Save changes" : "Save and publish"}</button>
        <button className="btn" disabled={save.isPending} onClick={() => save.mutate("draft")}>{row?.status === "published" ? "Save as draft (takes it off the site)" : "Save as draft"}</button>
        <button className="btn" onClick={onDone}>Cancel</button>
      </div>
    </section>);
}

export function NewsJournalAdmin() {
  const qc = useQueryClient();
  const [edit, setEdit] = useState<Row | "new" | null>(null);
  const list = useQuery({ queryKey: ["news-journal-admin"], queryFn: () => apiGet<List>("/api/admin/news-journal"), retry: false });
  const del = useMutation({ mutationFn: (id: number) => apiSend("DELETE", `/api/admin/news-journal/${id}`),
    onSettled: () => { qc.invalidateQueries({ queryKey: ["news-journal-admin"] }); qc.invalidateQueries({ queryKey: ["news-journal"] }); } });
  const d = list.data;
  const pub = d?.items.filter((r) => r.status === "published").length ?? 0;
  return (
    <>
      <section className="card acct-c">
        <h2>News journal</h2>
        <p className="muted">World and market news written by the FinLit team, shown on <a href="/news/journal" target="_blank" rel="noopener noreferrer">News Journal<ExtMark /></a> beside the live exchange filings
          and at the top of News &amp; filings. Readers see only published posts; each names its writer and its sources.</p>
        {list.isError && <div className="formerr" role="alert">{msg(list.error)}</div>}
        {!d ? (!list.isError && <div className="skeleton" style={{ height: 60 }} />) : <>
          <p><b>{pub}</b> published, <b>{d.items.length - pub}</b> {d.items.length - pub === 1 ? "draft" : "drafts"}</p>
          {d.items.length === 0 ? <p className="muted">No posts yet: the journal page tells readers so. Write the first one below.</p> : (
            <div className="tw"><table className="qtt">
              <thead><tr><th>Title</th><th>Region</th><th>State</th><th>Published</th><th>Last change</th><th /></tr></thead>
              <tbody>{d.items.map((r) => (
                <tr key={r.id}>
                  <td>{r.status === "published" ? <a href={journalPath(r.slug)} target="_blank" rel="noopener noreferrer">{r.title}</a> : r.title}</td><td>{r.region}</td>
                  <td>{r.status === "published" ? "Published" : r.problems.length ? `Draft (${r.problems.length} to fix)` : "Draft (ready)"}</td>
                  <td>{journalDay(r.publishedAt) || "—"}</td><td>{journalDay(r.updatedAt)}{r.updatedBy ? ` · ${r.updatedBy}` : ""}</td>
                  <td className="row-gap"><button className="btn" onClick={() => setEdit(r)}>Edit</button>
                    <button className="btn" disabled={del.isPending} onClick={() => { if (window.confirm(`Remove "${r.title}"? This cannot be undone. To take it off the site for now, save it as a draft instead.`)) del.mutate(r.id); }}>Remove</button></td>
                </tr>))}</tbody>
            </table></div>)}
          {del.error && <div className="formerr" role="alert">{msg(del.error)}</div>}
          {!edit && <button className="btn primary" onClick={() => setEdit("new")}>Write a post</button>}
        </>}
      </section>
      {d && edit && <Editor key={edit === "new" ? "new" : edit.id} row={edit === "new" ? null : edit} meta={d} onDone={() => setEdit(null)} />}
    </>);
}

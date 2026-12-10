// Console > World names (Global Desk Part 2, docs/WORLD.md): the entity dictionary the desk links stories with. Who and what a story can name
// (companies, countries, currencies, commodities, central banks, factors, sectors, indices, people, bodies, places) and every way each is written;
// the alias candidates from Wikidata and GDELT waiting for an editor; the names an extractor logged that nothing matched (most seen first), to
// link to an entity or dismiss; a box to try the matcher on a headline; and the world drivers and event types. The server checks role, sign-in
// code, Origin and CSRF (finlit/world/entities_api.py); every change is kept in the audit log. Styles: styles/world.css (wd-nm- classes).
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { dateFormat } from "../../lib/format";
import "../../styles/world.css";
import { afterDot, capFirst } from "../../lib/dots";

export type Alias = { id: number; entityId: string; entityName?: string; alias: string; lang: string; source: string; confidence: number; caseSensitive: boolean;
  context: string[]; avoid: string[]; status: "active" | "candidate" | "rejected"; note: string; reviewedAt: string | null };
export type Entity = { id: string; kind: string; name: string; country: string | null; codes: Record<string, unknown>; drivers: string[]; qid: string | null;
  wikidataAt: string | null; source: string; status: string; aliases: Alias[] };
type Counts = { kinds: Record<string, number>; entities: number; aliases: Record<string, number>; mentions: Record<string, number>; withQid: number;
  drivers: number; eventTypes: number; seedVersion: string | null; refreshedAt: string | null };
type EntitiesView = { counts: Counts; entities: Entity[]; limit: number; kinds: string[] };
export type Mention = { id: number; mention: string; lang: string; reason: "unmatched" | "ambiguous"; kindHint: string | null; count: number; extractors: string[];
  candidates: string[]; example: string; sourceRef: string; firstSeen: string; lastSeen: string; status: string; entityId: string | null; note: string };
type MatchLink = { entityId: string; kind: string; name: string; text: string; method: string; confidence: number; context: boolean };
type MatchResult = { links: MatchLink[]; ambiguous: { text: string; candidates: string[]; reason: string }[]; unresolved: string[] };
type Taxonomy = { drivers: { code: string; name: string; family: string; cadence: string; what: string }[];
  eventTypes: { code: string; name: string; family: string; cameo: string[]; acled: string[]; drivers: string[]; priority: boolean }[] };

const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const day = (s: string | null) => (s ? dateFormat({ day: "numeric", month: "short", year: "numeric" }).format(new Date(s)) : "—");
export const KIND_LABEL: Record<string, string> = { company: "Company", country: "Country", currency: "Currency", commodity: "Commodity", central_bank: "Central bank",
  factor: "Factor", sector: "Sector", index: "Index", person: "Person", body: "Body", place: "Place" };
const METHOD: Record<string, string> = { exact: "exact", normalised: "normalised", fuzzy: "near spelling" };
const words = (s: string) => s.split(",").map((w) => w.trim()).filter(Boolean);

/** What an alias's rules say, in words: "needs: order, contract · not with: olympic · capitals matter". */
export function aliasRules(a: Pick<Alias, "context" | "avoid" | "caseSensitive">): string {
  const out: string[] = [];
  if (a.context.length) out.push(`needs: ${a.context.join(", ")}`);
  if (a.avoid.length) out.push(`not with: ${a.avoid.join(", ")}`);
  if (a.caseSensitive) out.push("capitals matter");
  return out.map(afterDot).join(" · ");
}

function useDebounced<T>(v: T, ms = 300): T {
  const [d, setD] = useState(v);
  useEffect(() => { const t = setTimeout(() => setD(v), ms); return () => clearTimeout(t); }, [v, ms]);
  return d;
}

function AliasChip({ a }: { a: Alias }) {
  const rules = aliasRules(a);
  return (
    <li className={`wd-nm-chip wd-nm-${a.status}`} title={`${a.source}${a.note ? ` · ${a.note}` : ""}`}>
      <span className="wd-nm-alias">{a.alias}</span>{a.lang !== "en" && <span className="wd-nm-lang">{a.lang}</span>}
      {a.status !== "active" && <span className="wd-nm-tag">{a.status}</span>}
      {rules && <span className="wd-nm-rules">{rules}</span>}
    </li>
  );
}

function AddAlias({ e, onDone }: { e: Entity; onDone: () => void }) {
  const [alias, setAlias] = useState(""), [ctx, setCtx] = useState(""), [lang, setLang] = useState("en");
  const add = useMutation({ mutationFn: () => apiSend<{ alias: Alias; sharedWith: string[] }>("POST", `/api/world/admin/entities/${encodeURIComponent(e.id)}/aliases`,
    { alias, lang, context: words(ctx) }), onSuccess: () => { setAlias(""); setCtx(""); onDone(); } });
  return (
    <form className="wd-nm-add" onSubmit={(ev) => { ev.preventDefault(); if (alias.trim()) add.mutate(); }}>
      <label className="fld"><span>New alias for {e.name}</span><input value={alias} onChange={(ev) => setAlias(ev.target.value)} maxLength={120} placeholder="e.g. Larsen" /></label>
      <label className="fld"><span>Context words (comma-separated; the alias links only when one of them is in the text)</span><input value={ctx} onChange={(ev) => setCtx(ev.target.value)} placeholder="e.g. order, contract" /></label>
      <label className="fld wd-nm-langf"><span>Language</span><input value={lang} onChange={(ev) => setLang(ev.target.value.toLowerCase())} maxLength={3} /></label>
      <button className="btn primary" disabled={add.isPending || !alias.trim()}>{add.isPending ? "Adding…" : "Add alias"}</button>
      {add.data && <p className="muted" role="status">Added “{add.data.alias.alias}”{add.data.sharedWith.length ? `; also an alias of ${add.data.sharedWith.join(", ")} (the matcher will ask for a context word)` : ""}.</p>}
      {add.error && <div className="formerr" role="alert">{msg(add.error)}</div>}
    </form>
  );
}

function EntityCard({ e }: { e: Entity }) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const codes = Object.entries(e.codes).filter(([k, v]) => ["nse", "bse", "isin", "iso2", "iso4217", "mcx", "ask", "role"].includes(k) && v)
    .map(([k, v]) => `${k.toUpperCase()} ${String(v)}`);
  const adr = e.codes.adr as { ticker?: string; exchange?: string } | undefined;
  if (adr?.ticker) codes.push(`ADR ${adr.ticker} (${adr.exchange})`);
  if (typeof e.codes.parent === "string") codes.push(`parent ${e.codes.parent}`);
  return (
    <li className="wd-nm-ent">
      <div className="wd-nm-ent-top">
        <h3 className="wd-nm-name">{e.name}</h3>
        <span className="wd-nm-kind">{KIND_LABEL[e.kind] ?? e.kind}</span>
        <span className="muted mono">{e.id}</span>
        <button className="btn" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Close" : "Add alias"}</button>
      </div>
      <p className="wd-nm-codes muted">{[...codes, e.qid ? `Wikidata ${e.qid}` : "no Wikidata id yet", e.drivers.length ? `drivers: ${e.drivers.join(", ")}` : ""].filter(Boolean).map(afterDot).join(" · ")}</p>
      <ul className="wd-nm-chips">{e.aliases.map((a) => <AliasChip key={a.id} a={a} />)}</ul>
      {open && <AddAlias e={e} onDone={() => qc.invalidateQueries({ queryKey: ["world-names"] })} />}
    </li>
  );
}

function Entities({ kinds }: { kinds: string[] }) {
  const [q, setQ] = useState(""), [kind, setKind] = useState("");
  const dq = useDebounced(q);
  const v = useQuery({ queryKey: ["world-names", "entities", dq, kind], queryFn: () => apiGet<EntitiesView>(`/api/world/admin/entities?${new URLSearchParams({ q: dq, kind })}`), retry: false });
  return (
    <section className="card acct-c" aria-labelledby="wd-nm-ents">
      <h2 id="wd-nm-ents">Entities and aliases</h2>
      <div className="wd-nm-filters">
        <label className="fld wd-nm-q"><span>Search a name, id or alias</span><input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. Titan, co:LT, Tanishq" /></label>
        <label className="fld"><span>Kind</span><select value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="">Every kind</option>{kinds.map((k) => <option key={k} value={k}>{KIND_LABEL[k] ?? k}</option>)}</select></label>
      </div>
      {v.isError && <div className="formerr">{msg(v.error)}</div>}
      {!v.data && !v.isError && <div className="skeleton" style={{ height: 120 }} />}
      {v.data && (v.data.entities.length === 0 ? <p className="muted">No entity matches “{dq}”.</p> : <>
        <ul className="wd-nm-ents">{v.data.entities.map((e) => <EntityCard key={e.id} e={e} />)}</ul>
        {v.data.entities.length >= v.data.limit && <p className="muted">The first {v.data.limit} are shown; narrow the search for more.</p>}
      </>)}
    </section>
  );
}

function Candidates() {
  const qc = useQueryClient();
  const v = useQuery({ queryKey: ["world-names", "candidates"], queryFn: () => apiGet<{ aliases: Alias[]; total: number }>("/api/world/admin/aliases?status=candidate"), retry: false });
  const review = useMutation({ mutationFn: ({ id, status }: { id: number; status: string }) => apiSend("PUT", `/api/world/admin/aliases/${id}`, { status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["world-names"] }) });
  return (
    <section className="card acct-c" aria-labelledby="wd-nm-cands">
      <h2 id="wd-nm-cands">Alias candidates</h2>
      <p className="muted">Names from Wikidata and GDELT that the matcher does not use on their own: one English word, short, an “also known as”, or a name another entity already has. Approving makes the matcher use it; rejecting keeps it out through every rebuild.</p>
      {review.error && <div className="formerr" role="alert">{msg(review.error)}</div>}
      {v.isError && <div className="formerr">{msg(v.error)}</div>}
      {v.data && (v.data.aliases.length === 0 ? <p className="muted">No candidates waiting.</p> : (
        <ul className="wd-nm-ments">{v.data.aliases.map((a) => (
          <li key={a.id} className="wd-nm-ment">
            <div className="wd-nm-ent-top">
              <h3 className="wd-nm-name">{a.alias}{a.lang !== "en" && <span className="wd-nm-lang">{a.lang}</span>}</h3>
              <span className="wd-nm-kind">{a.source}</span>
            </div>
            <p className="wd-nm-ex">For {a.entityName ?? a.entityId} <span className="muted mono">{a.entityId}</span></p>
            <div className="wd-nm-acts">
              <button className="btn" disabled={review.isPending} onClick={() => review.mutate({ id: a.id, status: "active" })} aria-label={`Approve ${a.alias} for ${a.entityName ?? a.entityId}`}>Approve</button>
              <button className="btn" disabled={review.isPending} onClick={() => review.mutate({ id: a.id, status: "rejected" })} aria-label={`Reject ${a.alias} for ${a.entityName ?? a.entityId}`}>Reject</button>
            </div>
          </li>))}</ul>))}
      {v.data && v.data.total > v.data.aliases.length && <p className="muted">The newest {v.data.aliases.length} of {v.data.total} are shown.</p>}
    </section>
  );
}

function LinkPicker({ m, onLinked }: { m: Mention; onLinked: () => void }) {
  const [q, setQ] = useState(m.candidates.length ? "" : m.mention);
  const dq = useDebounced(q);
  const found = useQuery({ queryKey: ["world-names", "pick", dq], enabled: dq.trim().length >= 2, retry: false,
    queryFn: () => apiGet<EntitiesView>(`/api/world/admin/entities?${new URLSearchParams({ q: dq })}`) });
  const link = useMutation({ mutationFn: (entityId: string) => apiSend("POST", `/api/world/admin/mentions/${m.id}/link`, { entityId }), onSuccess: onLinked });
  const options = [...m.candidates.map((id) => ({ id, name: id })), ...(found.data?.entities ?? []).slice(0, 6).map((e) => ({ id: e.id, name: `${e.name} (${e.id})` }))];
  return (
    <div className="wd-nm-pick">
      <label className="fld"><span>Find the entity “{m.mention}” names</span><input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="name or id" /></label>
      <ul className="wd-nm-opts">{options.map((o) => (
        <li key={o.id}><button className="btn" disabled={link.isPending} onClick={() => link.mutate(o.id)}>Link to {o.name}</button></li>))}</ul>
      {link.error && <div className="formerr" role="alert">{msg(link.error)}</div>}
    </div>
  );
}

function Mentions() {
  const qc = useQueryClient();
  const [picking, setPicking] = useState<number | null>(null);
  const v = useQuery({ queryKey: ["world-names", "mentions"], queryFn: () => apiGet<{ mentions: Mention[]; total: number }>("/api/world/admin/mentions?status=open"), retry: false });
  const done = () => { setPicking(null); qc.invalidateQueries({ queryKey: ["world-names"] }); };
  const dismiss = useMutation({ mutationFn: (id: number) => apiSend("POST", `/api/world/admin/mentions/${id}/dismiss`, {}), onSuccess: done });
  return (
    <section className="card acct-c" aria-labelledby="wd-nm-ments">
      <h2 id="wd-nm-ments">Names nothing matched</h2>
      <p className="muted">Logged by any extractor (the matcher, GDELT's organisation names, a named-entity model later), counted, most seen first. Linking one makes it an alias of that entity; dismissing keeps it out of this list.</p>
      {dismiss.error && <div className="formerr" role="alert">{msg(dismiss.error)}</div>}
      {v.isError && <div className="formerr">{msg(v.error)}</div>}
      {v.data && (v.data.mentions.length === 0 ? <p className="muted">Nothing logged.</p> : (
        <ul className="wd-nm-ments">{v.data.mentions.map((m) => (
          <li key={m.id} className="wd-nm-ment">
            <div className="wd-nm-ent-top">
              <h3 className="wd-nm-name">{m.mention}</h3>
              <span className="wd-nm-kind">{m.reason === "ambiguous" ? "Ambiguous" : "Unmatched"}</span>
              <span className="muted">seen {m.count} time{m.count === 1 ? "" : "s"} · {day(m.firstSeen)} to {day(m.lastSeen)} · {m.extractors.join(", ")}</span>
            </div>
            {m.candidates.length > 0 && <p className="wd-nm-codes muted">Could be: {m.candidates.join(", ")}</p>}
            {m.example && <p className="wd-nm-ex">“{m.example}”{m.sourceRef && <> · <a href={m.sourceRef} target="_blank" rel="noopener noreferrer">source</a></>}</p>}
            <div className="wd-nm-acts">
              <button className="btn" aria-expanded={picking === m.id} onClick={() => setPicking(picking === m.id ? null : m.id)}>{picking === m.id ? "Close" : "Link to an entity"}</button>
              <button className="btn" disabled={dismiss.isPending} onClick={() => dismiss.mutate(m.id)} aria-label={`Dismiss ${m.mention}`}>Dismiss</button>
            </div>
            {picking === m.id && <LinkPicker m={m} onLinked={done} />}
          </li>))}</ul>))}
      {v.data && v.data.total > v.data.mentions.length && <p className="muted">The {v.data.mentions.length} most seen of {v.data.total} are shown.</p>}
    </section>
  );
}

function TryMatch() {
  const [text, setText] = useState("");
  const run = useMutation({ mutationFn: () => apiSend<MatchResult>("POST", "/api/world/admin/entities/match", { text }) });
  const r = run.data;
  return (
    <section className="card acct-c" aria-labelledby="wd-nm-try">
      <h2 id="wd-nm-try">Try a headline</h2>
      <form className="wd-nm-tryf" onSubmit={(e) => { e.preventDefault(); if (text.trim()) run.mutate(); }}>
        <label className="fld"><span>Headline or sentence</span><input value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} placeholder="e.g. L&T bags mega order from NHAI" /></label>
        <button className="btn primary" disabled={run.isPending || !text.trim()}>{run.isPending ? "Matching…" : "Match"}</button>
      </form>
      {run.error && <div className="formerr" role="alert">{msg(run.error)}</div>}
      {r && (
        <div className="wd-nm-res" role="status">
          {r.links.length === 0 && r.ambiguous.length === 0 && r.unresolved.length === 0 && <p className="muted">Nothing in the dictionary is named here.</p>}
          {r.links.length > 0 && <ul className="wd-nm-links">{r.links.map((l, n) => (
            <li key={l.entityId + n}><b>{l.text}</b> → {l.name} <span className="muted mono">{l.entityId}</span> <span className="muted">· {capFirst(METHOD[l.method] ?? l.method)}{l.context ? ", with a context word" : ""} · {l.confidence.toFixed(2)}</span></li>))}</ul>}
          {r.ambiguous.map((a, n) => <p key={a.text + n} className="wd-nm-amb">“{a.text}” not linked ({a.reason}): {a.candidates.join(", ")}</p>)}
          {r.unresolved.length > 0 && <p className="muted">Names nothing matched: {r.unresolved.join(", ")}</p>}
        </div>
      )}
    </section>
  );
}

function TaxonomyView() {
  const v = useQuery({ queryKey: ["world-names", "taxonomy"], queryFn: () => apiGet<Taxonomy>("/api/world/admin/taxonomy"), retry: false });
  if (v.isError) return <div className="formerr">{msg(v.error)}</div>;
  if (!v.data) return <div className="skeleton" style={{ height: 120 }} />;
  return (
    <>
      <section className="card acct-c" aria-labelledby="wd-nm-drv">
        <h2 id="wd-nm-drv">World drivers ({v.data.drivers.length})</h2>
        <div className="tw"><table className="qtt wd-nm-table"><thead><tr><th className="fp-l">Code</th><th className="fp-l">Driver</th><th>Family</th><th>How often</th></tr></thead>
          <tbody>{v.data.drivers.map((d) => <tr key={d.code}><td className="mono fp-l">{d.code}</td><td className="fp-l wd-nm-long"><b>{d.name}</b><div className="muted">{d.what}</div></td><td>{d.family}</td><td>{d.cadence}</td></tr>)}</tbody>
        </table></div>
      </section>
      <section className="card acct-c" aria-labelledby="wd-nm-evt">
        <h2 id="wd-nm-evt">Event types ({v.data.eventTypes.length})</h2>
        <div className="tw"><table className="qtt wd-nm-table"><thead><tr><th className="fp-l">Code</th><th className="fp-l">Event type</th><th>Family</th><th>CAMEO</th><th>ACLED</th><th>Drivers</th></tr></thead>
          <tbody>{v.data.eventTypes.map((t) => <tr key={t.code}><td className="mono fp-l">{t.code}</td><td className="fp-l"><b>{t.name}</b>{t.priority && <span className="wd-nm-tag">priority</span>}</td><td>{t.family}</td>
            <td className="mono">{t.cameo.join(", ") || "—"}</td><td className="wd-nm-long">{t.acled.join(", ") || "—"}</td><td className="mono wd-nm-long">{t.drivers.join(", ") || "—"}</td></tr>)}</tbody>
        </table></div>
      </section>
    </>
  );
}

type View = "entities" | "candidates" | "mentions" | "taxonomy";

export function WorldNamesAdmin() {
  const [view, setView] = useState<View>("entities");
  const head = useQuery({ queryKey: ["world-names", "entities", "", ""], queryFn: () => apiGet<EntitiesView>("/api/world/admin/entities?q=&kind="), retry: false });
  if (head.isError) return <div className="formerr">{msg(head.error)}</div>;
  if (!head.data) return <div className="skeleton" style={{ height: 160 }} />;
  const c = head.data.counts;
  const kinds = Object.entries(c.kinds).sort((a, b) => b[1] - a[1]).map(([k, n]) => `${n.toLocaleString("en-IN")} ${(KIND_LABEL[k] ?? k).toLowerCase()}`);
  const cand = c.aliases.candidate ?? 0, open = c.mentions.open ?? 0;
  return (
    <div className="wd-adm wd-nm">
      <section className="card acct-c">
        <h2>World names</h2>
        <p className="muted">The dictionary the Global Desk links stories with, so a story is tied to an Indian company or a world driver only by a name listed here,
          never by a guess. {c.entities.toLocaleString("en-IN")} entities ({kinds.join(", ")}); {(c.aliases.active ?? 0).toLocaleString("en-IN")} aliases in use,
          {" "}{cand.toLocaleString("en-IN")} waiting for review; {c.withQid.toLocaleString("en-IN")} with a Wikidata id; {c.drivers} world drivers and {c.eventTypes} event types.
          {c.refreshedAt ? ` Rebuilt from FinLit's tables ${day(c.refreshedAt)} (the world-entities job, nightly).` : " Not rebuilt from FinLit's tables yet (the world-entities job, nightly)."}</p>
      </section>
      <TryMatch />
      <div className="seg wd-nm-seg" role="tablist" aria-label="World names sections">
        {([["entities", "Entities"], ["candidates", `Candidates (${cand})`], ["mentions", `Unmatched names (${open})`], ["taxonomy", "Drivers and events"]] as const).map(([k, l]) =>
          <button key={k} role="tab" aria-selected={view === k} onClick={() => setView(k)}>{l}</button>)}
      </div>
      {view === "entities" && <Entities kinds={head.data.kinds} />}
      {view === "candidates" && <Candidates />}
      {view === "mentions" && <Mentions />}
      {view === "taxonomy" && <TaxonomyView />}
    </div>
  );
}

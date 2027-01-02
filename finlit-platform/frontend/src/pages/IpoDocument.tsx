// Task #927: an IPO's offer document, read on our own page (/ipo/<id>/drhp, ?doc=rhp for another of the issue's documents). The site's header, one slim
// bar and the PDF over the rest of the screen: nothing else, no footer, no second scrollbar. The document comes from its source as it is read; FinLit
// keeps the link only. Not in search results.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { apiUrl } from "../lib/api";
import { useBackClose } from "../lib/backClose";
import { fmtDate } from "../lib/format";
import { docOpened, docSlug, newerDoc, useIpoDocs, type IpoDoc } from "../lib/ipoDocs";
import { Icon } from "../lib/icons";
import { useDocTitle } from "../lib/title";
import { Info } from "../components/Info";
import { RetryButton } from "../components/LoadState";
import { Parts } from "../ipoReader/parts";
import type { Found, Item, Opened } from "../ipoReader/viewer";
import "../styles/ipo-reader.css";

const load = () => import("../ipoReader/viewer");
const noLtd = (n: string) => n.replace(/\s+(Limited|Ltd\.?)$/i, "");
/** The bar is slim: a document on the company's own site says so in two words. */
const shortSource = (s: string) => (s === "the company's website" ? "Company site" : s);
const PHONE = "(max-width: 760px)";
type View = { at: "loading" | "ready" | "failed"; got: number; of: number | null };

export default function IpoDocument() {
  const { id = "" } = useParams(), ipo = /^\d{1,8}$/.test(id) ? Number(id) : 0;
  const [qs, setQs] = useSearchParams(), nav = useNavigate();
  const q = useIpoDocs(ipo);
  const docs = useMemo(() => q.data?.docs ?? [], [q.data]);
  const doc = docOpened(docs, qs.get("doc")), newer = doc && newerDoc(docs, doc);
  const name = q.data ? noLtd(q.data.name) : "";
  useDocTitle(name ? `${name} ${doc?.label ?? "offer document"}` : "IPO offer document");
  useEffect(() => {                // the server says so too (seo.py); this is for a reader who came from another page of the site
    const m = document.createElement("meta"); m.name = "robots"; m.content = "noindex"; document.head.appendChild(m);
    return () => m.remove();
  }, []);
  useLayoutEffect(() => {          // this page alone fills the screen under the header (styles/ipo-reader.css)
    const c = document.documentElement.classList; c.add("idoc-on");
    try { window.history.scrollRestoration = "auto"; } catch { /* not supported */ }
    return () => c.remove("idoc-on");
  }, []);
  const back = () => (((window.history.state as { idx?: number } | null)?.idx ?? 0) > 0 ? nav(-1) : nav(ipo ? `/ipo/${ipo}` : "/ipo", { replace: true }));
  const pick = (d: IpoDoc) => setQs({ doc: docSlug(d.type) }, { replace: true });      // replace: Back still leaves the reader in one step
  const missing = !q.isPending && !doc;
  const head = { back, name, ipo, doc, docs, pick };
  if (q.isPending && ipo) return <Shell {...head}><Waiting got={0} of={null} /></Shell>;
  const unknown = [404, 422].includes((q.error as { status?: number } | null)?.status ?? 0);
  if (q.isError) return <Shell {...head}><Note title={unknown ? "There is no IPO at this address" : "This document could not be opened here right now"}>
    {unknown ? <Link className="btn" to="/ipo">All IPO</Link> : <RetryButton retry={() => q.refetch()} />}</Note></Shell>;
  if (missing || !doc) return <Shell {...head}><Note title={q.data?.notPublic ? "DRHP not public yet" : "DRHP not available yet"}
    text={q.data?.notPublic ? "The company filed its draft confidentially. It becomes public later." : "FinLit holds no checked link to this IPO's offer document yet. New ones are looked for every day."}>
    <Link className="btn" to={ipo ? `/ipo/${ipo}` : "/ipo"}>{ipo ? "IPO page" : "All IPO"}</Link></Note></Shell>;
  return <Reader key={doc.id} head={head} doc={doc} part={q.data!.part} newer={newer} />;
}

type Head = { back: () => void; name: string; ipo: number; doc: IpoDoc | null; docs: IpoDoc[]; pick: (d: IpoDoc) => void };
function Shell({ back, name, ipo, doc, docs, pick, tools, under, children }: Head & { tools?: ReactNode; under?: ReactNode; children: ReactNode }) {
  return (
    <div className="idoc">
      <div className="idoc-bar" role="toolbar" aria-label="Document">
        <button type="button" className="idoc-ib" onClick={back} aria-label="Back"><Icon name="chevronLeft" /><span className="idoc-wide">Back</span></button>
        <div className="idoc-id">
          <h1 className="sr-only">{ipo && name ? `${name}: ${doc?.label ?? "offer document"}` : "IPO offer document"}</h1>{/* the bar is one slim line, so the page's title is for screen readers */}
          <p className="idoc-name">{ipo && name ? <Link to={`/ipo/${ipo}`} title={name}>{name}</Link> : "IPO offer document"}</p>
          {doc && <p className="idoc-meta"><b>{doc.label}</b><span>{doc.date ? fmtDate(doc.date) : <span title="The date on the cover could not be read: it is often part of a picture. Page 1 shows it if the document prints one.">Date not read</span>}</span><span>{shortSource(doc.source)}</span>
            <Info g={{ key: "ipo-document", label: "this document", what: `Document from ${doc.source}. FinLit does not store or edit it. Not investment advice.` }} /></p>}
        </div>
        {doc && docs.length > 1 && <label className="idoc-pick"><span className="sr-only">Document</span>
          <select value={doc.id} onChange={(e) => { const d = docs.find((x) => x.id === Number(e.target.value)); if (d) pick(d); }}>
            {docs.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}</select></label>}
        {tools}
      </div>
      {under}
      <div className="idoc-body">{children}</div>
    </div>
  );
}

function Waiting({ got, of }: { got: number; of: number | null }) {
  const pc = of ? Math.min(99, Math.round((got / of) * 100)) : null;
  return <div className="idoc-note" role="status"><p className="idoc-nt">Loading document{pc ? ` · ${pc}%` : ""}</p>
    <div className="idoc-prog" role="progressbar" aria-label="Loading document" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pc ?? undefined}><i className={pc ? "" : "is-wait"} style={pc ? { width: `${pc}%` } : undefined} /></div></div>;
}
function Note({ title, text, children }: { title: string; text?: string; children?: ReactNode }) {
  return <div className="idoc-note" role="alert"><p className="idoc-nt">{title}</p>{text && <p className="idoc-ns">{text}</p>}<div className="idoc-nb">{children}</div></div>;
}

function Reader({ head, doc, part, newer }: { head: Head; doc: IpoDoc; part: number; newer: IpoDoc | null }) {
  const box = useRef<HTMLDivElement>(null), api = useRef<Opened | null>(null), field = useRef<HTMLInputElement>(null);
  const [view, setView] = useState<View>({ at: "loading", got: 0, of: null }), [go, setGo] = useState(0);
  const [pages, setPages] = useState(doc.pages ?? 0), [page, setPage] = useState(1), [typed, setTyped] = useState<string | null>(null);
  const [scale, setScale] = useState({ pct: 100, fit: true }), [trouble, setTrouble] = useState(false);
  const [contents, setContents] = useState<Item[]>([]), [panel, setPanel] = useState<"" | "find" | "contents" | "menu">("");
  const [words, setWords] = useState(""), [found, setFound] = useState<Found | null>(null);
  const close = useCallback(() => { setPanel(""); api.current?.find("", "new"); setFound(null); setWords(""); }, []);
  useBackClose(panel === "contents" || panel === "menu", () => setPanel(""));      // on a phone Back closes the panel first

  useEffect(() => {
    let live = true, opened: Opened | null = null;
    const el = box.current!, url = apiUrl(`/api/ipo-docs/${doc.id}/file`);
    setView({ at: "loading", got: 0, of: null }); setTrouble(false); setContents([]); setPage(1);
    const say = (got: number, of: number | null) => { if (live) setView((v) => (v.at === "loading" ? { at: "loading", got, of } : v)); };
    const on = { first: () => live && setView({ at: "ready", got: 0, of: null }), pages: (n: number) => live && setPages(n), page: (n: number) => live && setPage(n),
      scale: (pct: number, fit: boolean) => live && setScale({ pct, fit }), found: (f: Found) => live && setFound(f), contents: (i: Item[]) => live && setContents(i), trouble: () => live && setTrouble(true) };
    let parts: Parts | null = null;
    if (doc.ranges && doc.bytes) {
      const size = doc.bytes, need = doc.firstParts.reduce((n, p) => n + Math.max(0, Math.min(size, (p + 1) * part) - p * part), 0);
      parts = new Parts(url, size, part, () => say(parts!.loaded, need || null));
      parts.first(doc.firstParts);                 // asked for now, while the reader's own code loads
    }
    const phone = typeof matchMedia === "function" && matchMedia(PHONE).matches;
    const whole = { url, bytes: doc.bytes, progress: say };
    void load().then((v) => v.open(el, parts ? { parts } : whole, on, phone).catch((e: { kind?: string }) => {
      if (!parts || e.kind !== "whole" || !live) throw e;
      parts.close(); parts = null; return v.open(el, whole, on, phone);      // the source no longer sends parts: the whole file, with its progress
    })).then((o) => { if (live) { opened = api.current = o; el.focus({ preventScroll: true }); } else o.close(); },
      () => { if (live) setView({ at: "failed", got: 0, of: null }); });
    return () => { live = false; api.current = null; opened?.close(); parts?.close(); };
  }, [doc, part, go]);

  const openFind = useCallback(() => { setPanel("find"); setTimeout(() => { field.current?.focus(); field.current?.select(); }, 0); }, []);
  useEffect(() => {
    // the browser's own find sees only the pages on screen, so Ctrl F (Cmd F) opens this page's search, which reads the whole document
    const k = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "f") { e.preventDefault(); openFind(); }
      else if (e.key === "Escape" && panel) { close(); box.current?.focus({ preventScroll: true }); }
    };
    addEventListener("keydown", k); return () => removeEventListener("keydown", k);
  }, [openFind, panel, close]);
  useEffect(() => { if (panel !== "find") return; const t = setTimeout(() => api.current?.find(words.trim(), "new"), 350); return () => clearTimeout(t); }, [words, panel]);

  const ready = view.at === "ready";
  const jump = (e: FormEvent) => { e.preventDefault(); const n = parseInt(typed ?? "", 10); if (n > 0) api.current?.go(n); setTyped(null); box.current?.focus({ preventScroll: true }); };
  const goTo = (i: Item) => { if (i.dest) api.current?.to(i.dest); if (matchMedia(PHONE).matches) setPanel(""); };
  const tools = (
    <div className="idoc-tools">
      <form className="idoc-page" onSubmit={jump}><input aria-label={`Page, of ${pages || "an unknown number"}`} inputMode="numeric" disabled={!ready} value={typed ?? String(page)} onFocus={(e) => e.currentTarget.select()}
        onChange={(e) => setTyped(e.target.value.replace(/\D/g, "").slice(0, 5))} onBlur={() => setTyped(null)} /><span>/ {pages || "–"}</span></form>
      <span className="idoc-wide idoc-grp">
        <button type="button" className="idoc-ib" disabled={!ready} onClick={() => api.current?.zoom(-1)} aria-label="Zoom out"><Icon name="minus" /></button>
        <span className="idoc-pct" aria-live="polite">{scale.pct}%</span>
        <button type="button" className="idoc-ib" disabled={!ready} onClick={() => api.current?.zoom(1)} aria-label="Zoom in"><Icon name="plus" /></button>
        <button type="button" className="idoc-ib" disabled={!ready} onClick={() => api.current?.fit()}>Fit width</button>
        {contents.length > 0 && <button type="button" className={"idoc-ib" + (panel === "contents" ? " is-on" : "")} aria-expanded={panel === "contents"} onClick={() => setPanel(panel === "contents" ? "" : "contents")}><Icon name="list" />Contents</button>}
        <button type="button" className={"idoc-ib" + (panel === "find" ? " is-on" : "")} disabled={!ready} aria-expanded={panel === "find"} onClick={() => (panel === "find" ? close() : openFind())}><Icon name="search" />Search</button>
      </span>
      <button type="button" className={"idoc-ib idoc-phone" + (panel ? " is-on" : "")} disabled={!ready} aria-expanded={!!panel} aria-label="Search and contents" onClick={() => (panel ? close() : setPanel("menu"))}><Icon name={panel ? "close" : "menu"} /></button>
    </div>);
  const under = <>
    {newer && <button type="button" className="idoc-newer" onClick={() => head.pick(newer)}>A newer document ({newer.label}) is available<Icon name="chevronRight" size={16} /></button>}
    {panel === "menu" && <div className="idoc-menu"><button type="button" className="idoc-ib" onClick={openFind}><Icon name="search" />Search this document</button>
      <button type="button" className="idoc-ib" disabled={!contents.length} onClick={() => setPanel("contents")}><Icon name="list" />{contents.length ? "Contents" : "No contents list in this PDF"}</button>
      <button type="button" className="idoc-ib" onClick={() => { api.current?.fit(); setPanel(""); }}>Fit width</button></div>}
    {panel === "find" && <form className="idoc-find" role="search" onSubmit={(e) => { e.preventDefault(); api.current?.find(words.trim(), "next"); }}>
      <input ref={field} type="search" enterKeyHint="search" value={words} onChange={(e) => setWords(e.target.value)} placeholder="Search this document" aria-label="Search this document" />
      <span className="idoc-found" role="status">{!words.trim() || !found ? "" : found.of ? `${found.at} of ${found.of}${found.state === "looking" ? "…" : ""}` : found.state === "looking" ? "Searching…" : "No match"}</span>
      <button type="button" className="idoc-ib" disabled={!found?.of} aria-label="Previous match" onClick={() => api.current?.find(words.trim(), "prev")}><Icon name="chevronUp" /></button>
      <button type="submit" className="idoc-ib" disabled={!found?.of} aria-label="Next match"><Icon name="chevronDown" /></button>
      <button type="button" className="idoc-ib" aria-label="Close search" onClick={close}><Icon name="close" /></button></form>}
    {trouble && <div className="idoc-newer" role="alert">Some pages could not be loaded from {doc.source}. <button type="button" className="idoc-ib" onClick={() => { setTrouble(false); api.current?.again(); }}>Try again</button></div>}
  </>;
  return (
    <Shell {...head} tools={tools} under={under}>
      {panel === "contents" && <nav className="idoc-toc" aria-label="Contents"><Toc items={contents} onGo={goTo} /></nav>}
      <div className="idoc-view">
        {/* the box PDF.js scrolls and draws into; it must be there, and measured, before the document opens */}
        <div className="idoc-scroll" ref={box} tabIndex={0} aria-label={`${head.name} ${doc.label}`} role="document" data-ready={ready || undefined}><div className="pdfViewer" /></div>
        {view.at === "loading" && <Waiting got={view.got} of={view.of} />}
        {view.at === "failed" && <Note title="This document could not be opened here right now"><button type="button" className="btn primary" onClick={() => setGo((n) => n + 1)}>Try again</button>
          <a className="btn" href={doc.sourceUrl} target="_blank" rel="noopener noreferrer">Open on {doc.source}</a></Note>}
      </div>
    </Shell>
  );
}

function Toc({ items, onGo }: { items: Item[]; onGo: (i: Item) => void }) {
  return <ul>{items.map((i, k) => <li key={k}>{i.items?.length
    ? <details><summary>{i.title}</summary>{i.dest ? <button type="button" onClick={() => onGo(i)}>Open this section</button> : null}<Toc items={i.items} onGo={onGo} /></details>
    : <button type="button" onClick={() => onGo(i)}>{i.title}</button>}</li>)}</ul>;
}

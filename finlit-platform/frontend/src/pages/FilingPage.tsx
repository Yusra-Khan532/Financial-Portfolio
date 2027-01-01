// Task #840 (FinLit AI plan D7, "proof you can open": every figure opens the filing page with the line highlighted). A figure of a FinLit AI answer
// that was found in a kept filing (B4's figure check, backend ask/figcheck.py) links here: /filing/<id>/<page>?f=<the figure as written>. The page
// shows that filing page as FinLit read it (GET /api/filings/{id}/{page}), the sentences holding the figure marked and the first one scrolled into
// view, and the exchange's own file opened at the same page. Nothing is written here: the text is the company's.
import { useEffect, useMemo, useRef } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../lib/api";
import { fmtDate } from "../lib/format";
import "../styles/filing840.css";

type FilingPageData = { symbol: string; document: string; title: string | null; filed: string | null; page: number; pages: number; text: string; source: string | null };

/** The figure's digits as they may be printed ("₹23,295 Cr" -> "23,295"; "18.4%" -> "18.4"); the first group of 2 or more digits. Pure: tested. */
export function figureDigits(f: string): string | null {
  const m = (f || "").match(/\d[\d,]*(?:\.\d+)?/);
  return m && m[0].replace(/[,.]/g, "").length >= 2 ? m[0] : null;
}

const LONG = 300;     // a piece longer than this (a table page read as one run of text) is marked only around the figure
const AROUND = 60;   // characters kept on each side of the figure in such a piece

/** The page's sentences, each marked when it holds the figure (with or without its thousands commas). Pure: tested.
 *  The owner's signed-in check (22 Dec 2026): a results page is mostly table rows with no full stops, so it read as one "sentence" and the whole
 *  page was marked. Lines are kept apart first (a table row is its own piece), then sentences; a piece still longer than LONG marks only the
 *  words around the figure. */
export function markSentences(text: string, figure: string | null): { s: string; hit: boolean }[] {
  const parts = (text || "").split(/\n+/).flatMap((line) => line.replace(/\s+/g, " ").trim().split(/(?<=[.!?])\s+(?=[A-Z0-9₹(])/));
  const d = figure ? figureDigits(figure) : null;
  const plain = d ? d.replace(/,/g, "") : null;
  const out: { s: string; hit: boolean }[] = [];
  for (const s of parts.filter(Boolean)) {
    const hit = !!d && (s.includes(d) || (!!plain && s.replace(/,/g, "").includes(plain)));
    // the figure as the page prints it, with or without thousands commas (the link's "12075" finds the page's "12,075", and the other way round)
    const found = hit && plain ? new RegExp(plain.split("").map((c) => c.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join(",?")).exec(s) : null;
    if (!hit || s.length <= LONG || !found) { out.push({ s, hit }); continue; }
    const at = found.index;
    let from = Math.max(0, at - AROUND), to = Math.min(s.length, at + found[0].length + AROUND);
    while (from > 0 && s[from - 1] !== " ") from--;          // whole words only
    while (to < s.length && s[to] !== " ") to++;
    if (from > 0) out.push({ s: s.slice(0, from).trim(), hit: false });
    out.push({ s: s.slice(from, to).trim(), hit: true });
    if (to < s.length) out.push({ s: s.slice(to).trim(), hit: false });
  }
  return out;
}

export function FilingPage() {
  const { id = "", page = "1" } = useParams();
  const [qs] = useSearchParams();
  const fig = qs.get("f");
  const q = useQuery({ queryKey: ["filing-page", id, page], queryFn: () => apiGet<FilingPageData>(`/api/filings/${encodeURIComponent(id)}/${encodeURIComponent(page)}`), retry: 1 });
  const marked = useMemo(() => (q.data ? markSentences(q.data.text, fig) : []), [q.data, fig]);
  const first = useRef<HTMLElement | null>(null);
  useEffect(() => { first.current?.scrollIntoView?.({ block: "center" }); }, [marked]);
  const d = q.data;
  const hits = marked.filter((x) => x.hit).length;
  let firstSet = false;
  return (
    <main className="fp840" aria-labelledby="fp840-h">
      <p className="fp840-crumb"><Link to="/documents">Annual reports &amp; presentations</Link>{d ? <> › <Link to={`/stocks/${d.symbol}`}>{d.symbol}</Link></> : null}</p>
      <h1 id="fp840-h" className="ui-title">{d ? `${d.document}${d.filed ? `, ${fmtDate(d.filed, { year: true })}` : ""}: page ${d.page} of ${d.pages}` : "Filing page"}</h1>
      {q.isLoading && <p className="fp840-note">Reading the page…</p>}
      {q.isError && <p className="fp840-note" role="status">FinLit no longer keeps this filing, or the page does not exist. Filings are kept for about 8 quarters.</p>}
      {d && <>
        <p className="fp840-note">
          {d.title ? <>{d.title}. </> : null}
          The page as FinLit read it from the company's filing{fig ? <>; {hits ? <>the {hits === 1 ? "sentence" : `${hits} sentences`} holding <b>{fig}</b> {hits === 1 ? "is" : "are"} marked</> : <>FinLit did not find <b>{fig}</b> on this page as written (it may be a total or a rounding of figures here)</>}</> : null}.
          {d.source && <> <a href={d.source} target="_blank" rel="noopener noreferrer">Open the exchange's file at page {d.page}</a>.</>}
        </p>
        <div className="fp840-page" lang="en">
          {marked.map((x, i) => {
            if (x.hit && !firstSet) { firstSet = true; return <mark key={i} ref={(el) => { first.current = el; }}>{x.s} </mark>; }
            return x.hit ? <mark key={i}>{x.s} </mark> : <span key={i}>{x.s} </span>;
          })}
        </div>
        <nav className="fp840-nav" aria-label="Pages of this filing">
          {d.page > 1 && <Link to={`/filing/${id}/${d.page - 1}${fig ? `?f=${encodeURIComponent(fig)}` : ""}`}>Page {d.page - 1}</Link>}
          {d.page < d.pages && <Link to={`/filing/${id}/${d.page + 1}${fig ? `?f=${encodeURIComponent(fig)}` : ""}`}>Page {d.page + 1}</Link>}
        </nav>
      </>}
    </main>
  );
}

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

const LONG = 240;    // a passage longer than this (a slide's table read as one run of words) is narrowed to the words around the figure
const AROUND = 10;  // words kept on each side of the figure in a narrowed passage

/** The page's sentences (each printed line apart), each marked when it holds the figure (with or without its thousands commas). A long passage
 * with no sentence breaks, as a slide's table reads, is marked only in the words around the figure, never as a whole (the owner, 22 Dec 2026:
 * CENTRALBK's presentation p.9 marked the whole page for 2.39). The parts, joined with spaces, are the page's words in order. Pure: tested. */
export function markSentences(text: string, figure: string | null): { s: string; hit: boolean }[] {
  const d = figure ? figureDigits(figure) : null;
  const plain = d ? d.replace(/,/g, "") : null;
  const has = (s: string) => !!d && (s.includes(d) || (!!plain && s.replace(/,/g, "").includes(plain)));
  const out: { s: string; hit: boolean }[] = [];
  const lines = (text || "").split(/\n+/).map((l) => l.replace(/\s+/g, " ").trim()).filter(Boolean);
  for (const line of lines) {
    for (const s of line.split(/(?<=[.!?])\s+(?=[A-Z0-9₹(])/).filter(Boolean)) {
      if (!has(s) || s.length <= LONG) { out.push({ s, hit: has(s) }); continue; }
      const words = s.split(" ");
      const at = words.map((w, i) => (has(w) ? i : -1)).filter((i) => i >= 0);
      if (!at.length) { out.push({ s, hit: true }); continue; }      // the figure spans words: the passage stays marked
      let start = 0;
      for (const i of at) {
        if (i < start) continue;                                      // already inside the window before
        const a = Math.max(start, i - AROUND), b = Math.min(words.length, i + AROUND + 1);
        if (a > start) out.push({ s: words.slice(start, a).join(" "), hit: false });
        out.push({ s: words.slice(a, b).join(" "), hit: true });
        start = b;
      }
      if (start < words.length) out.push({ s: words.slice(start).join(" "), hit: false });
    }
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
          The page as FinLit read it from the company's filing{fig ? <>; {hits ? <>the {hits === 1 ? "sentence" : `${hits} sentences`} holding <b>{fig}</b> {hits === 1 ? "is" : "are"} marked</> : <><b>{fig}</b> is not printed on this page as written (it may be a total or a rounding of figures here)</>}</> : null}.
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

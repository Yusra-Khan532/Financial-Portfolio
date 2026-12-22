// Task #714: the call window's "AI summary" box (the pack's locked preview), wired to the site's real AI summaries (POST /api/concalls/summary).
// A visitor sees what a summary covers and "Sign in to read"; the Free plan sees it with "See the plans"; a paid plan reads it with one press (it uses
// one of the plan's 10 a month; a summary written before opens free), never on opening the window, so moving through calls with ← → uses nothing.
// Everything the page's summary had before stays: the saved summaries open by themselves on every login (task #510), Hide / Show summary kept with the
// account, Write it again after a clear word on what it uses, the PDF download with the page references (task #432), FinLit's own sentence for a
// failure of the moment with Try again (task #466), and the feedback buttons (task #366).
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { AiFeedback } from "../components/AiFeedback";
import { useAuth } from "../lib/auth";
import type { ApiError } from "../lib/api";
import { setSummaryShown, shortDay, summaryBlocks, useMySummaries, writeSummary, type Summary } from "../lib/concalls";
import { downloadSummaryPdf } from "../lib/summaryPdf";
import { PAGE_REF, pageItems } from "../lib/pageRefs";
import { capFirst } from "../lib/dots";
import { ExtMark, Icon } from "../lib/icons";
import { NO_SUMMARY, SUMMARY_PARTS, SUMMARY_SHAPE } from "./content";
import type { DeckCall } from "./calls";

/** A point's page reference as small chips, one per page: "(p. 5)", "(pp. 5, 7)", "(p. 5, p. 10)", "(p. 10 and p. 47)" (the text is already escaped). */
export function pageRefs(html: string) {
  return html.replace(PAGE_REF, (_m, inner: string) => pageItems(inner).map((t) => `<span class="cdw-pg">${t}</span>`).join(""));
}
/** **word** -> <b>word</b>, the rest escaped. */
export function bold(t: string) {
  const esc = t.replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch]!);
  return esc.replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>");
}

const Ext = ({ href, children }: { href: string; children: ReactNode }) => <a className="cdw-ext" href={href} target="_blank" rel="noopener noreferrer">{children}<ExtMark /></a>;
const Chev = ({ up = false }: { up?: boolean }) => <Icon name="chevronDown" size={16} className={"cdw-chev" + (up ? " up" : "")} />;
const TGL = "cdw-btn cdw-btn--sm cdw-tgl";

function Parts() {
  return <>{SUMMARY_PARTS.map(([title, desc], i) => (
    <div key={title} className="cdw-part">
      <span className="cdw-part__n cdw-num">{i + 1}</span>
      <div><div className="cdw-part__t">{title}</div><div className="cdw-part__d">{desc}</div></div>
    </div>))}</>;
}

/** The summary itself, asked for once when shown (written, or the stored copy opened). */
function SummaryView({ c, mine, onHide }: { c: DeckCall; mine: boolean; onHide: () => void }) {
  const link = c.raw.summary.link!;
  const source = c.raw.summary.source;
  const [state, setState] = useState<{ s?: Summary; err?: string; again?: boolean; busy?: boolean }>({ busy: true });
  const [pdf, setPdf] = useState<"" | "busy" | "failed">("");
  const [redo, setRedo] = useState<"" | "ask" | "busy" | string>("");
  const qc = useQueryClient();
  const asked = useRef(false);
  const ask = useCallback(() => {
    setState({ busy: true });
    // a refusal that is final (no plan, no summaries left, a scan with no text) is not offered again; a failure of the moment is (task #466)
    writeSummary(link).then((s) => { setState({ s }); qc.invalidateQueries({ queryKey: ["concall-my-summaries"] }); },
      (e: ApiError) => setState({ err: e.body?.detail || e.message, again: !(e.status === 403 || e.status === 404 || e.status === 422 || e.status === 429) }));
  }, [link, qc]);
  useEffect(() => { if (!asked.current) { asked.current = true; ask(); } }, [ask]);
  const writeAgain = () => {
    setRedo("busy");
    // the stored summary stays on screen while the new one is written; if it cannot be written, it stays and nothing is used
    writeSummary(link, true).then((s) => { setState({ s }); setRedo(""); }, (e: ApiError) => setRedo(e.body?.detail || e.message));
  };
  if (state.busy) return <p className="cdw-why" role="status">{mine ? "Opening your saved summary…" : `Writing the summary from the ${source}…`}</p>;
  if (state.err) return (
    <p className="cdw-why" role="note">{state.err}
      {state.again ? <> <button type="button" className="cdw-link" onClick={ask}>Try again</button></> : null}
      {" · "}<Ext href={link}>Open the {source === "transcript" ? "transcript" : "presentation"} PDF</Ext></p>);
  const s = state.s!;
  const download = () => {
    setPdf("busy");
    downloadSummaryPdf({ text: s.text, company: c.raw.name, symbol: c.symbol, kind: c.raw.kind, quarter: c.quarter, callDate: c.date ? shortDay(c.date) : null,
      source: s.source, written: s.written ? new Date(s.written) : new Date(), disclaimer: s.disclaimer })
      .then(() => setPdf(""), () => setPdf("failed"));
  };
  return (
    <div className="cdw-sum">
      <div className="cdw-sumbar"><span>{s.cached || mine ? "Your saved AI summary" : "Your AI summary"}</span>
        <button type="button" className={TGL} aria-expanded="true" onClick={onHide}>Hide summary <Chev up /></button></div>
      {summaryBlocks(s.text).map((b, i) => "h" in b ? (b.sub ? <h5 key={i}>{b.h}</h5> : <h4 key={i}>{b.h}</h4>)
        : <p key={i} className="cdw-li" dangerouslySetInnerHTML={{ __html: pageRefs(bold(b.li)) }} />)}
      <div className="cdw-dl">
        <button type="button" className="cdw-btn cdw-btn--primary cdw-dl__btn" disabled={pdf === "busy"} onClick={download}>
          <Icon name="download" size={16} />{pdf === "busy" ? "Preparing the PDF…" : "Download AI summary"}</button>
        <span className="cdw-dl__note">{pdf === "failed" ? "The PDF could not be made just now; try again." : "PDF · The whole summary with its page references"}</span>
      </div>
      {s.local ? null : <div className={"cdw-redo" + (redo === "ask" ? " is-ask" : "")} role="group" aria-label="Write this summary again">{redo === "busy" ? <span className="cdw-redo__q" role="status">Writing a new summary…</span>
        : redo === "ask" ? <><span className="cdw-redo__q">A new summary uses one of your {s.limit} this month ({s.left} left) and replaces this one.</span>
            <span className="cdw-redo__acts"><button type="button" className="cdw-btn cdw-btn--sm cdw-btn--primary" onClick={writeAgain}><Icon name="refresh" size={16} />Write it again</button>
              <button type="button" className="cdw-btn cdw-btn--sm" onClick={() => setRedo("")}>Keep this one</button></span></>
        : redo ? <span className="cdw-redo__q" role="note">{redo}</span>
        : <><span className="cdw-redo__q">Not satisfied with it?</span><button type="button" className="cdw-btn cdw-btn--sm" onClick={() => setRedo("ask")}><Icon name="refresh" size={16} />Write it again</button></>}</div>}
      {s.local ? <p className="cdw-src">{s.note || "Written by FinLit's own rules from the company's own sentences; no AI model wrote it."}</p>
      : <p className="cdw-src">Written by FinLit AI from the {s.source === "transcript" ? "call's transcript" : "investor presentation (no transcript filed yet)"}
        {s.rewritten ? " · Rewritten in the new, fuller form; none of your summaries was used"
          : s.again ? ` · Written again at your request · ${capFirst(s.used)} of ${s.limit} AI summaries used this month`
          : s.cached ? " · Opened free (written earlier)" : ` · ${capFirst(s.used)} of ${s.limit} AI summaries used this month`}</p>}
      <p className="cdw-disc">{s.disclaimer}</p>
      <AiFeedback surface="concall_summary" refKey={link} text={s.text} label="this summary" />
    </div>);
}

export function AiSummaryBox({ c }: { c: DeckCall }) {
  const { user, plan } = useAuth();
  const allowed = !!user && plan !== "basic";
  const mineMap = useMySummaries(allowed);
  const link = c.raw.summary.link;
  const mine = link ? mineMap.get(link) : undefined;
  const [open, setOpen] = useState(false);
  const seeded = useRef(false);
  // a summary the member already has opens by itself (from the saved copy, free), or stays hidden as they left it (task #510)
  useEffect(() => { if (mine !== undefined && !seeded.current) { seeded.current = true; if (mine) setOpen(true); } }, [mine]);
  const show = (on: boolean) => {
    setOpen(on);
    if (link && mine !== undefined) void setSummaryShown(link, on).catch(() => {});   // kept with the account; the window works on if it fails
  };
  const head = !c.hasAiSummary ? <span className="cdw-ai__na">Not available for this call</span>
    : !allowed ? <span className="cdw-lock"><Icon name="lock" size={16} />Paid plan</span>
    : <span className="cdw-lock cdw-lock--open">{mine !== undefined ? "Saved to your account" : "In your plan"}</span>;
  let body;
  if (!c.hasAiSummary) body = <div className="cdw-ai__none">{c.summaryWhy || NO_SUMMARY}</div>;
  else if (allowed && open) body = <div className="cdw-ai__body"><SummaryView c={c} mine={mine !== undefined} onHide={() => show(false)} /></div>;
  else if (allowed && mine !== undefined) body = (
    <div className="cdw-ai__body"><div className="cdw-sumbar is-hidden"><span>Your AI summary is saved</span>
      <button type="button" className={TGL} aria-expanded="false" onClick={() => show(true)}>Show summary <Chev /></button></div></div>);
  else body = (
    <div className="cdw-ai__body">
      <Parts />
      <div className="cdw-ai__cta">
        {!user ? <><span>{SUMMARY_SHAPE} For signed-in members on a paid plan.</span><Link className="cdw-btn cdw-btn--sm cdw-btn--primary" to="/login">Sign in to read</Link></>
          : !allowed ? <><span>AI summaries are part of the paid plans (10 a month).</span><Link className="cdw-btn cdw-btn--sm cdw-btn--primary" to="/plans">See the plans</Link></>
          : <><span>{SUMMARY_SHAPE} Uses one of your 10 this month; one written before opens free.</span>
              <button type="button" className="cdw-btn cdw-btn--sm cdw-btn--primary" onClick={() => show(true)}>Read the AI summary</button></>}
      </div>
    </div>);
  return (
    <div className="cdw-ai" role="region" aria-label="AI summary">
      <div className="cdw-ai__head"><span>AI summary</span>{head}</div>
      {body}
    </div>
  );
}

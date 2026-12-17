// Task #715 part B (Discover pack of 13 Dec 2026, 01 §10 and §12): Earnings calls, desktop and phone.
//   The "Free for now" note, the line with its i and the tone key, the 8 topic cards from GET /api/discovery/sources?source=calls (4 per row; 2 on a
//   phone), and the topic panel under its row (a bottom sheet on a phone): what management said (closest matches first, the top 8), keywords, what to
//   verify, the topic page (/discover/calls/<slug>) and "See all N companies". Describes what companies said; never a pick.
import { RetryButton } from "../../LoadState";   // task #660 (SW-2): a failed load offers Retry and the site status
import { Fragment, useMemo, useState } from "react";
import { Link } from "react-router";
import { useUniverse } from "../../../lib/screener";
import { count, dLong, dShort, plural, shown } from "./format";
import { useCallTopic, useCalls, usePhone, type CallCompany, type CallTopic } from "./data";
import { cleanQuote, toneLine, topicPath, toneShares } from "./calls";
import { Tip } from "./Tip";
import { Sheet } from "./Sheet";
import "../../../styles/discover715b.css";

const TONES = ["Positive", "Mixed", "Negative"] as const;
export const CALLS_NOTE = "A topic on a call is not proof of business: check the figures in the call or filing itself. Information only, not investment advice.";

export function EarningsCalls715() {
  const q = useCalls(), phone = usePhone();
  const [open, setOpen] = useState<string | null>(null);
  const d = q.data;
  if (q.isError) return <div className="d7b d7b-calls"><p className="d7b-empty" role="alert">Earnings calls could not be loaded just now. <RetryButton /></p></div>;
  if (!d) return <div className="d7b d7b-calls"><p className="d7b-empty" aria-busy="true">Loading the earnings calls…</p></div>;
  const topics = d.buckets, per = phone ? 2 : 4, rows: CallTopic[][] = [];
  for (let i = 0; i < topics.length; i += per) rows.push(topics.slice(i, i + per));
  const kws = topics.reduce((a, b) => a + b.keywords.length, 0);
  const cur = topics.find((b) => b.name === open) ?? null;
  return <div className="d7b d7b-calls">
    <div className="d7b-freenote"><span className="d7b-free">Free for now</span><span>What management said on its latest results call, by topic. These views will be part of the paid plans.</span></div>
    <div className="d7b-cline">
      <p>The newest earnings-call transcript of {count(d.companies)} companies, filed with NSE in the last {d.days} days{d.newest ? ` (newest ${dLong(d.newest)})` : ""}, sorted into {topics.length} topics.
        <Tip k="calls" o={{ days: d.days, topics: topics.length, keywords: kws }} /></p>
      <span className="d7b-tkey" aria-label="Tone key">{TONES.map((t) => <span key={t}><i className={"d7b-tn tn-" + t.toLowerCase()} aria-hidden="true" />{t === "Negative" ? "Negative tone" : t}</span>)}</span>
    </div>
    {rows.map((row, i) => <Fragment key={i}>
      <div className="d7b-cgrid">{row.map((b) => <TopicCard key={b.name} b={b} on={open === b.name} go={() => setOpen(open === b.name ? null : b.name)} />)}</div>
      {!phone && cur && row.includes(cur) && <Panel b={cur} close={() => setOpen(null)} />}
    </Fragment>)}
    <p className="d7b-ccaut">{CALLS_NOTE}</p>
    {phone && cur && <PanelSheet b={cur} close={() => setOpen(null)} />}
  </div>;
}

function TopicCard({ b, on, go }: { b: CallTopic; on: boolean; go: () => void }) {
  const sh = toneShares(b.tones);
  const raw = b.preview ?? b.list?.slice(0, 3).map((x) => x.company) ?? [], names = raw.map(shown).join(", ");
  return <button type="button" className={"d7b-cc" + (on ? " on" : "")} aria-expanded={on} onClick={go}>
    <b className="d7b-cc-t">{b.label}</b>
    <span className="d7b-cc-n"><b>{count(b.companies)}</b> {b.companies === 1 ? "company" : "companies"}</span>
    {sh.length > 0 && <span className="d7b-tnbar" aria-hidden="true">{sh.map((x) => <i key={x.k} className={"d7b-tn tn-" + x.k.toLowerCase()} style={{ flex: `${x.n} 1 0%` }} title={`${x.k}: ${count(x.n)}`} />)}</span>}
    <span className="d7b-cc-e">{count(b.withEvidence)} put a figure on it</span>
    {names && <span className="d7b-cc-names" title={raw.join("; ")}>{names}</span>}
  </button>;
}

/** The topic's top 8, with each company's industry from the screener universe. */
function useTop(b: CallTopic) {
  const t = useCallTopic(b.name), u = useUniverse();
  const ind = useMemo(() => new Map((u.data?.rows ?? []).map((r) => [r.symbol, r.cls_industry ?? r.nse_industry ?? null])), [u.data]);
  const list = t.data?.buckets.find((x) => x.name === b.name)?.list ?? null;
  return { list: list?.slice(0, 8) ?? null, all: list, loading: t.isLoading, error: t.isError, ind };
}
function Quote({ r, ind }: { r: CallCompany; ind: string | null }) {
  const q = cleanQuote(r.evidence[0] ?? null), tone = r.tone.label;
  const more = r.keywords.length - 1;
  return <li className="d7b-cq">
    <div className="d7b-cq-h"><b title={r.company}>{shown(r.company)}</b><span className="d7b-mut d7b-sm">{r.symbol}{ind ? ` · ${ind}` : ""}</span>
      <span className="d7b-cq-m">{r.distinct != null && <span className="d7b-kd" title="Different keywords named">{r.distinct}</span>}
        {r.keywords[0] && <span className="d7b-mut d7b-sm">{r.keywords[0]}{more > 0 ? ` +${more}` : ""}</span>}
        {r.document.date && <span className="d7b-mut d7b-sm">{dShort(r.document.date)}</span>}
        {tone && <span className={"d7b-tnl tnl-" + tone.toLowerCase()}>{tone}</span>}</span></div>
    {q ? <p className="d7b-qt">{q}</p> : <p className="d7b-mut d7b-sm">No sentence with a figure; the keywords alone placed it here.</p>}
  </li>;
}
function Panel({ b, close }: { b: CallTopic; close: () => void }) {
  const t = useTop(b);
  const tones = t.all ? toneLine(t.all) : b.tones ? toneLine(b.tones) : "";
  return <section className="d7b-cpanel" aria-label={b.label}>
    <div className="d7b-cp-h"><div><h3>{b.label}</h3>
      <p className="d7b-mut d7b-sm">{plural(b.companies, "company", "companies")} · {count(b.withEvidence)} quote a figure · {plural(b.keywords.length, "keyword", "keywords")}{tones ? ` · tone of the call: ${tones}` : ""}</p></div>
      <div className="d7b-cp-a"><Link className="d7b-pbtn" to={topicPath(b.label)}>Open the topic page →</Link><button type="button" className="d7b-x" aria-label="Close" onClick={close}>×</button></div></div>
    <div className="d7b-cp-b">
      <div className="d7b-dbx"><div className="d7b-dk">What management said <span className="d7b-mut d7b-sm">· closest matches first</span></div>
        {t.error ? <p className="d7b-mut d7b-sm">The quotes could not be loaded just now. <RetryButton /></p>
          : !t.list ? <p className="d7b-mut d7b-sm" aria-busy="true">Loading the quotes…</p>
          : <ul className="d7b-cql">{t.list.map((r) => <Quote key={r.symbol} r={r} ind={t.ind.get(r.symbol) ?? null} />)}</ul>}</div>
      <div className="d7b-cp-side">
        <div className="d7b-dbx"><div className="d7b-dk">Keywords in this topic</div><div className="d7b-kwl">{b.keywords.map((k) => <span key={k} className="d7b-wd">{k}</span>)}</div></div>
        <div className="d7b-dbx"><div className="d7b-dk d7b-dk2">What to verify</div><ul className="d7b-vl">{b.verify.slice(0, 4).map((v) => <li key={v}>{v}</li>)}</ul></div>
        <Link className="d7b-main" to={topicPath(b.label)}>See all {plural(b.companies, "company", "companies")} →</Link>
      </div>
    </div>
  </section>;
}
function PanelSheet({ b, close }: { b: CallTopic; close: () => void }) {
  const t = useTop(b);
  const tones = t.all ? toneLine(t.all) : b.tones ? toneLine(b.tones) : "";
  return <Sheet title={b.label} onClose={close}
    sub={`${plural(b.companies, "company", "companies")} · ${count(b.withEvidence)} quote a figure · ${plural(b.keywords.length, "keyword", "keywords")}${tones ? ` · tone of the call: ${tones}` : ""}`}
    foot={<Link className="d7b-main wide" to={topicPath(b.label)}>See all {plural(b.companies, "company", "companies")}</Link>}>
    <h4 className="d7b-sh-k">What management said</h4>
    {t.error ? <p className="d7b-mut d7b-sm">The quotes could not be loaded just now. <RetryButton /></p>
      : !t.list ? <p className="d7b-mut d7b-sm" aria-busy="true">Loading the quotes…</p>
      : <ul className="d7b-cql">{t.list.map((r) => <Quote key={r.symbol} r={r} ind={t.ind.get(r.symbol) ?? null} />)}</ul>}
    <h4 className="d7b-sh-k">What to verify</h4>
    <ul className="d7b-vl">{b.verify.slice(0, 4).map((v) => <li key={v}>{v}</li>)}</ul>
  </Sheet>;
}

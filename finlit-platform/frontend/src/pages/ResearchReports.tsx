// Task #804 (FinLit AI plan D5, research on demand): a sourced report for a company, a comparison of 2 to 4 companies, or an industry, built in
// seconds from FinLit's own data with no outside model (backend/finlit/research.py), every figure traced to what it read. Signed-in members; read as
// their plan, exactly what the website shows them. Describe, never advise. Private page (seo.PRIVATE "research-reports").
import { useState } from "react";
import { Link } from "react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiGet, apiSend } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useDocTitle } from "../lib/title";
import { StockPicker } from "../components/AlertComposer";
import { AnswerText } from "../components/AnswerText";

export type ResearchKind = "company" | "compare" | "industry";
export type ResearchReport = { id: number; again?: boolean; title: string; kind: ResearchKind; text: string; sources: string[]; missing: string[];
  audit: { figures: number; found: number; cut: number; advice: number }; disclaimer: string; builtWith: string; builtAt?: string };
export const INDUSTRIES: { id: string; label: string }[] = [{ id: "banks", label: "Banks" }, { id: "cement", label: "Cement" }, { id: "it", label: "IT - Software" },
  { id: "pharma", label: "Pharmaceuticals" }, { id: "autos", label: "Automobiles" }];
/** The line under a report: how many of its figures were traced to what FinLit read. Pure: tested. */
export const auditLine = (a: ResearchReport["audit"]): string =>
  `${a.found} of ${a.figures} figures traced to the FinLit data this report read` + (a.cut ? `; ${a.cut} line${a.cut > 1 ? "s" : ""} left out (figure not found)` : "");

export function ResearchReports() {
  useDocTitle("Research reports", "A sourced report on any company, a comparison or an industry, from FinLit's own data.");
  const { user } = useAuth();
  const qc = useQueryClient();
  const [kind, setKind] = useState<ResearchKind>("company");
  const [one, setOne] = useState(""), [many, setMany] = useState<string[]>([]);   // task #660 (X3): companies are picked by name, no symbol to know
  const [industry, setIndustry] = useState("banks");
  const [shown, setShown] = useState<ResearchReport | null>(null);
  const list = useQuery({ queryKey: ["research-mine"], queryFn: () => apiGet<{ reports: { id: number; title: string; builtAt: string }[] }>("/api/research"), enabled: !!user, retry: false });
  const make = useMutation({
    mutationFn: (body: Record<string, unknown>) => apiSend<ResearchReport>("POST", "/api/research", body),
    onSuccess: (r) => { setShown(r); void qc.invalidateQueries({ queryKey: ["research-mine"] }); },
  });
  const open = async (id: number) => { setShown(await apiGet<ResearchReport>(`/api/research/${id}`)); };
  if (!user) return <div className="wrap state"><h1 className="ui-title">Research reports</h1><p className="muted">Sign in to build a sourced report on any company, a comparison or an industry.</p>
    <Link className="btn primary" to="/login?next=%2Fresearch-reports">Sign in</Link></div>;
  const s = kind === "compare" ? many : one ? [one] : [];
  const ok = kind === "industry" || (kind === "company" ? s.length === 1 : s.length >= 2 && s.length <= 4);
  const send = () => make.mutate(kind === "industry" ? { kind, industry } : { kind, symbols: s });
  return (
    <div className="wrap rsr">
      <header className="dash-h"><div><div className="eyebrow">FinLit AI</div><h1 className="ui-title">Research reports</h1>
        <p className="muted">A report built in seconds from FinLit's own data: the company page, results, industry measures read from filings and checked filing articles. Every figure is traced to its source; nothing is guessed.</p></div></header>
      <form className="card rsr-form" onSubmit={(e) => { e.preventDefault(); if (ok) send(); }}>
        <div className="seg" role="radiogroup" aria-label="Report on">
          {([["company", "A company"], ["compare", "Compare companies"], ["industry", "An industry"]] as [ResearchKind, string][]).map(([k, l]) =>
            <button key={k} type="button" role="radio" aria-checked={kind === k} className={kind === k ? "on" : ""} onClick={() => setKind(k)}>{l}</button>)}
        </div>
        {kind === "industry"
          ? <label className="rsr-field">Industry <select value={industry} onChange={(e) => setIndustry(e.target.value)}>{INDUSTRIES.map((i) => <option key={i.id} value={i.id}>{i.label}</option>)}</select></label>
          : <div className="rsr-field"><label htmlFor="rsr-co">{kind === "company" ? "Company" : "2 to 4 companies"}</label>
            {kind === "company" ? <StockPicker id="rsr-co" value={one} onChange={setOne} />
              : many.length < 4 && <StockPicker key={many.join()} id="rsr-co" value="" onChange={(x) => { if (x && !many.includes(x)) setMany([...many, x]); }} />}
            {kind === "compare" && many.length > 0 && <div className="rsr-picked">{many.map((x) => <button key={x} type="button" className="chip" aria-label={`Remove ${x}`} onClick={() => setMany(many.filter((y) => y !== x))}>{x} ×</button>)}</div>}</div>}
        <button className="btn primary" type="submit" disabled={!ok || make.isPending}>{make.isPending ? "Building…" : "Build the report"}</button>
        {make.isError && <p className="rsr-err" role="alert">The report could not be built just now. Please try again. <button type="button" className="btn" onClick={send}>Try again</button></p>}
      </form>
      {shown && <article className="card rsr-out" aria-label={shown.title}>
        <h2>{shown.title}</h2>
        <AnswerText text={shown.text} />
        <p className="muted rsr-audit">{auditLine(shown.audit)} · {shown.builtWith}{shown.again ? " · built earlier today" : ""}</p>
        <p className="muted rsr-disc">{shown.disclaimer}</p>
      </article>}
      {!!list.data?.reports.length && <section className="card rsr-list"><h2>Your reports</h2><ul>
        {list.data.reports.map((r) => <li key={r.id}><button type="button" className="linklike" onClick={() => void open(r.id)}>{r.title}</button> <span className="muted">{r.builtAt.slice(0, 10)}</span></li>)}
      </ul></section>}
    </div>
  );
}

// Task #831 (FinLit AI plan D10, "the AI comes to you"): the member's morning brief. Built on weekday mornings by the server (finlit/brief/):
// what was filed and published about the companies they hold and follow, each with its figure and source, the day's Indian policy releases,
// and a holding's measure that left its own range of the previous 8 quarters. Describes only; never advises. The bell links here.
import { useMemo, useState } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../lib/api";
import { useAuth } from "../lib/auth";
import { prefs, usePrefs } from "../lib/prefs";
import { useDocTitle } from "../lib/title";
import { PageHeader } from "../components/PageHeader";
import { RetryButton, Waiting } from "../components/LoadState";
import "../styles/brief831.css";

export type BriefLine = { kind: "result" | "filing" | "policy" | "trade" | "trend"; group: "held" | "followed" | "economy"; symbol: string | null;
  company: string | null; title: string; figure: string | null; source: string; link: string | null; date: string | null; topic?: string | null; note?: string };
export type Brief = { day: string; since: string; createdAt: string; lines: BriefLine[]; counts: Record<string, number> };
export type BriefResp = { briefs: Brief[]; on: boolean; note: string };

export const GROUPS: { key: BriefLine["group"]; label: string }[] = [
  { key: "held", label: "Your holdings" }, { key: "followed", label: "Your watchlists" }, { key: "economy", label: "The economy" }];
export const KIND_LABEL: Record<BriefLine["kind"], string> = { result: "Results", filing: "Filing", policy: "Policy", trade: "Insider / SAST trade", trend: "Trend alert" };

const dayLabel = (d: string) => new Date(d + "T00:00:00").toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });

function Line({ x }: { x: BriefLine }) {
  const external = !!x.link && /^https?:\/\//.test(x.link);
  return (
    <li className={"brf-i" + (x.kind === "trend" ? " is-trend" : "")}>
      <div className="brf-h">
        <span className="brf-k">{x.topic || KIND_LABEL[x.kind]}</span>
        {x.symbol && <Link to={`/stocks/${encodeURIComponent(x.symbol)}`}>{x.company || x.symbol}</Link>}
      </div>
      <p className="brf-t">{x.title}</p>
      {x.figure && <p className="brf-f">{x.figure}</p>}
      {!x.figure && x.note && <p className="brf-note">{x.note}</p>}
      <div className="brf-s">
        <span>Source: {x.link ? (external ? <a href={x.link} target="_blank" rel="noopener noreferrer">{x.source}</a> : <Link to={x.link}>{x.source}</Link>) : x.source}</span>
        {x.date && <span>{new Date(x.date + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}</span>}
      </div>
    </li>
  );
}

export function BriefPage() {
  useDocTitle("Your morning brief", "What was filed and published about the companies you hold and follow, each with its figure and source.");
  const { user } = useAuth();
  const p = usePrefs();
  const q = useQuery<BriefResp>({ queryKey: ["me", "brief"], queryFn: () => apiGet("/api/me/brief"), enabled: !!user, staleTime: 5 * 60_000, retry: 1 });
  const [pick, setPick] = useState<string | null>(null);
  const briefs = useMemo(() => q.data?.briefs || [], [q.data]);
  const brief = useMemo(() => briefs.find((b) => b.day === pick) || briefs[0], [briefs, pick]);
  const header = <PageHeader plan="silver" title="Your morning brief" links={["/holdings", "/watchlist", "/alerts"]}
    description="Each weekday morning: what was filed and published about the companies you hold and follow, each with its figure and source." />;
  if (!user) {
    return <div className="wrap brf">{header}<section className="card dw-empty"><b>Sign in to see your brief</b><p>The brief follows your equity portfolio and your watchlists.</p></section></div>;
  }
  return (
    <div className="wrap brf">
      {header}
      <div className="brf-top">
        <label className="sw"><input type="checkbox" checked={p.morningBrief} onChange={(e) => prefs.set({ morningBrief: e.target.checked })} /><span aria-hidden="true" /><b>Build my morning brief and tell me when a holding leaves its own range</b></label>
        {briefs.length > 1 && <div className="brf-days" role="group" aria-label="Day">
          {briefs.map((b) => <button key={b.day} type="button" aria-pressed={b.day === brief?.day} onClick={() => setPick(b.day)}>{dayLabel(b.day)}</button>)}
        </div>}
      </div>
      {q.isLoading && <Waiting>Loading your brief…</Waiting>}
      {q.isError && <div className="formerr" role="alert">Your brief did not arrive. <RetryButton retry={() => q.refetch()} /></div>}
      {q.isSuccess && !brief && <section className="card dw-empty"><b>No brief yet</b><p>{p.morningBrief
        ? "Your first brief is built on the next weekday morning when something is filed or published about the companies you hold or follow."
        : "The brief is switched off. Switch it on above to get one on weekday mornings."}</p></section>}
      {brief && GROUPS.map((g) => {
        const lines = brief.lines.filter((x) => x.group === g.key);
        return lines.length ? <section key={g.key} className="brf-grp" aria-label={g.label}><h2>{g.label}</h2><ul className="brf-list">{lines.map((x, i) => <Line key={i} x={x} />)}</ul></section> : null;
      })}
      {q.data && <p className="brf-note">{q.data.note}</p>}
    </div>
  );
}

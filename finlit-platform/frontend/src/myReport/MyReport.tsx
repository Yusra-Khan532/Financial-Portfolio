// Task #957 (developer pack of 29 Dec 2026): My investments report (/my-investments/report), everything a member owns in one report, as the approved design
// draws it. This component asks the server for the report (GET /api/me/report; ?copy=2026-12 a month-end copy), runs the design's own page code (engine.js)
// inside the site's frame, and passes back what the member does: links, Short or Full, hidden amounts, the saved file. The page sends no holdings and
// keeps none in the address, in errors or in the site's figures on visits. Styles: report.css (the pack's stylesheet, scoped by
// scripts/port-report-pack-css.mjs) and report-site.css (the site's frame and paper). Describes the member's own list; never advice.
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { apiGet, ApiError } from "../lib/api";
import { useAuth } from "../lib/auth";
import { MY_REPORT_PATH } from "../lib/myReport";
import { prefs } from "../lib/prefs";
import { reportError } from "../lib/resilience";
import { useDocTitle } from "../lib/title";
import { readHidden, setHidden, subscribe as onHidden } from "../p1/hide/mask";
import { useSiteHeader } from "../portfolioPages/useSiteHeader";
import { createMyReport, type Engine, type Host, type LinkKind, type ReportAnswer, type ReportData } from "./engine";
import "./report.css";
import "./report-site.css";

export const REPORT_TITLE = "My investments report";
const DESC = "Everything you own in one report: what you have, how you did next to the Nifty, tax and dividends, what you pay and what a fall would cost. Information only, not investment advice.";
const SLOW_AFTER = 10_000;
/** the report's paper: added while the report is open and taken away with it, so every other page prints as before */
const PAPER = "@page{size:A4 portrait;margin:0}";

export const monthOf = (search: string): string => { const m = new URLSearchParams(search).get("copy") ?? ""; return /^20\d{2}-(0[1-9]|1[0-2])$/.test(m) ? m : ""; };
export const linkOf = (kind: LinkKind, id: string) => `/${{ eq: "stocks", etf: "etfs", mf: "funds" }[kind]}/${encodeURIComponent(id)}`;

/** The answer, or what the page says in its place. */
export function dataOf(q: { data?: ReportAnswer; error: ApiError | null; isFetching: boolean }, slow: boolean, latest: string | null): ReportData {
  const e = q.error;
  if (q.data) return { st: "ok", a: q.data, latest };
  if (!e || q.isFetching) return { st: "wait", slow };
  if (e.status === 403 && e.body.status === "plan_required") return { st: "lock" };
  if (e.status === 404 && /copy/.test(e.body.detail ?? "")) return { st: "nocopy" };
  return { st: "fail", why: e.status === 429 ? "Too many requests in a short time. Your holdings are safe. Please try again in a minute." : undefined };
}

export function MyReport({ locked = false }: { locked?: boolean }) {
  useDocTitle(REPORT_TITLE, DESC);
  const nav = useNavigate(), loc = useLocation(), { user } = useAuth(), month = monthOf(loc.search), root = useRef<HTMLDivElement>(null), eng = useRef<Engine | null>(null), top = useSiteHeader();
  const [slow, setSlow] = useState(false), [broken, setBroken] = useState(false), latest = useRef<string | null>(null);
  const q = useQuery<ReportAnswer, ApiError>({
    queryKey: ["my-report", user?.id ?? "", month], queryFn: () => apiGet<ReportAnswer>(`/api/me/report${month ? `?copy=${month}` : ""}`), enabled: !locked, staleTime: 5 * 60_000, refetchOnMount: "always",
    placeholderData: keepPreviousData, retry: (n, e) => n < 1 && (e.status ?? 500) >= 500,
  });
  // the report on screen stays while another month is on its way, unless there is no such copy
  const mine = q.data && (!q.isPlaceholderData || q.isFetching) ? q.data : undefined;
  if (mine && !mine.copy) latest.current = mine.dates?.shares ?? mine.dates?.today ?? null;
  const waiting = !locked && !mine && (q.isFetching || !q.error);
  useEffect(() => { setSlow(false); if (!waiting) return; const t = setTimeout(() => setSlow(true), SLOW_AFTER); return () => clearTimeout(t); }, [waiting, month]);
  const data = useMemo<ReportData>(() => (locked ? { st: "lock" } : dataOf({ data: mine, error: q.error, isFetching: q.isFetching }, slow, latest.current)), [locked, mine, q.error, q.isFetching, slow]);

  const again = useRef(() => {}); again.current = () => { setSlow(false); void q.refetch(); };
  const host = useMemo((): Omit<Host, "root" | "layer" | "data" | "full0"> => ({
    top: () => top.current, hidden: readHidden, hide: setHidden, full: (on) => prefs.set({ reportFull: on }), go: (href) => { void nav(href); }, link: linkOf,
    copy: (m) => { void nav(MY_REPORT_PATH + (m ? `?copy=${m}` : "")); }, again: () => again.current(), report: reportError,
    download: (name, text, mime) => { const u = URL.createObjectURL(new Blob([text], { type: mime })), a = document.createElement("a"); a.href = u; a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 1000); },
  }), [nav, top]);

  const now = useRef(data); now.current = data;
  useLayoutEffect(() => {
    const el = root.current; if (!el) return;
    const layer = document.createElement("div"), paper = document.createElement("style");
    layer.id = "rpt-layer"; layer.dataset.textAsis = ""; paper.textContent = PAPER;
    document.body.appendChild(layer); document.head.appendChild(paper); document.documentElement.classList.add("rpt-on");
    try { eng.current = createMyReport({ ...host, root: el, layer, data: now.current, full0: prefs.get().reportFull }); setBroken(false); }
    catch (e) { reportError(e); setBroken(true); el.innerHTML = ""; }
    const off = onHidden(() => eng.current?.redraw());
    return () => { off(); try { eng.current?.destroy(); } finally { eng.current = null; layer.remove(); paper.remove(); document.documentElement.classList.remove("rpt-on"); } };
  }, [host]);
  const first = useRef(true);
  useLayoutEffect(() => { if (first.current) { first.current = false; return; } try { eng.current?.update(data); } catch (e) { reportError(e); } }, [data]);

  // /my-investments/report#s-tax opens at that section, once the report is there
  const shown = data.st === "ok", at = loc.hash.startsWith("#s-") ? loc.hash.slice(3) : "";
  useEffect(() => { if (shown && /^[a-z]+$/.test(at)) eng.current?.go(at); }, [shown, at]);
  // fonts that arrive later change widths: what sticks and what is fitted is measured again
  useEffect(() => { void document.fonts?.ready?.then(() => dispatchEvent(new Event("resize"))); }, []);

  return <>
    {broken && <div className="card" role="alert" style={{ margin: 16, padding: 20 }}><h1 className="ui-title">{REPORT_TITLE}</h1><p>The report could not be drawn just now. Your holdings are safe. Please reload the page.</p></div>}
    <div className="rpt" id="content" data-text-asis="" ref={root} tabIndex={-1} />
  </>;
}

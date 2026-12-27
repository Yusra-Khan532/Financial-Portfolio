// Task #922: a public page keeps the server's own text (its h1 and facts) while its data is slow or refused. Before, /funds, /etfs, /ipo and /learn
// pages replaced that text with one short line when /api answered 429 or failed, so to a search engine they all looked the same (211 pages merged
// into others in Search Console, 22 Dec 2026). The company page does the same with its waiting card (task #758, stock/ServerCopy).
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useLocation } from "react-router";
import { serverPage } from "../lib/serverPage";
import { keptDelay } from "../lib/retryRules";
import { textFirst } from "../lib/textFirst";
import { ServerCopy, TextWhileLoading } from "../stock/ServerCopy";
import "../styles/preparing.css";

type Query = { data: unknown; error: unknown; failureReason: unknown; isError: boolean; isFetching: boolean; errorUpdatedAt: number; refetch: () => unknown };

/** How long a page may load before the server's text is shown: a normal answer comes sooner, so nothing flashes. */
export const KEPT_AFTER_MS = 4000;

/** What to draw in place of the page's loading or failure view, and the server's title for it; both null when the page has its data, when the server
 *  sent no text for this address (a page opened inside the app keeps its own message), and on a real "not found".
 *  `what` completes "Below is what we hold on ...". */
export function useKeptText(q: Query, what: string): { view: ReactNode; title: string | null } {
  const { pathname } = useLocation();
  const page = serverPage(pathname);
  const failure = (q.failureReason ?? q.error) as { status?: number } | null;
  const waiting = !!page && q.data == null && failure?.status !== 404;

  // once the text is up it stays until the data is in: a repeat clears the query's error, and the loading view must not come back between two tries
  const [up, setUp] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => { if (waiting && failure) { setUp(pathname); setFailed(true); } }, [waiting, failure, pathname]);
  useEffect(() => {
    if (!waiting) { setUp(null); setFailed(false); return; }
    const t = setTimeout(() => setUp(pathname), KEPT_AFTER_MS);
    return () => clearTimeout(t);
  }, [waiting, pathname]);

  // ask again by itself, never sooner than the server said
  const tries = useRef(0), refetch = useRef(q.refetch);
  useEffect(() => { refetch.current = q.refetch; });
  useEffect(() => { tries.current = 0; }, [pathname]);
  const wait = waiting && q.isError ? keptDelay(tries.current, q.error) : null;
  useEffect(() => {
    if (wait === null || q.isFetching) return;
    const t = setTimeout(() => { tries.current++; void refetch.current(); }, wait);
    return () => clearTimeout(t);
  }, [wait, q.isFetching, q.errorUpdatedAt]);

  if (!waiting) return { view: null, title: null };
  // task #666: the page opened with that text, so it stays where it is until the data is in, with the same words at the foot of the screen once it is late
  if (textFirst(pathname) && !failure && !failed) return { title: page.title, view: <TextWhileLoading page={page} after={KEPT_AFTER_MS} note="The live page is still loading." /> };
  if (up !== pathname && !failure) return { view: null, title: page.title };
  const bad = failed || !!failure;
  return { title: page.title, view: (
    <>
      <div className="wrap state server-note">
        <p role="status">{bad ? "The live page could not load just now." : "The live page is still loading."} Below is what we hold on {what}.</p>
        <button type="button" className="btn" onClick={() => { if (!q.isFetching) { tries.current = 0; void q.refetch(); } }}>Try again</button>
      </div>
      <ServerCopy page={page} />
    </>) };
}

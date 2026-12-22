// Task #660 (UI/UX pack of 13 Dec 2026, SW-28 / A1d, with SW-2 and 01-1): "One shared LoadState: skeleton; after 10 s 'Taking longer than usual.' +
// Retry; on error 'Couldn't load this.' + Retry; never 0/empty when the call failed." Seen: Dashboard cards, Watchlists, the portfolios, Alerts,
// Query builder, Discover, Superinvestors and Results stayed on the logo loader or "Loading…" with no end while the server answered 503/524.
//   useSlow(waiting)        true once something has been waiting 10 s
//   <SlowNote retry />      "Taking longer than usual." and a Retry button
//   <LoadFailed retry />    "Couldn't load this." and a Retry button
//   <Waiting retry>…</>     a waiting line ("Loading the chart…") that adds the slow note after 10 s
//   <LoadState q={query}>   the three states of one query around its content
// Retry refetches the given query; with none given, every query on the page that is still waiting or failed, or (none) the page itself.
import { useContext, useEffect, useState, type HTMLAttributes, type ReactNode } from "react";
import { QueryClientContext, type QueryClient } from "@tanstack/react-query";
import { Link, useInRouterContext } from "react-router";
import "../styles/loadstate660.css";

export const SLOW_MS = 10_000;

/** True once `waiting` has stayed true for `ms` (10 s); false again as soon as it stops. */
export function useSlow(waiting: boolean, ms = SLOW_MS): boolean {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (!waiting) { setSlow(false); return; }
    const t = window.setTimeout(() => setSlow(true), ms);
    return () => window.clearTimeout(t);
  }, [waiting, ms]);
  return slow;
}

/** Ask again: the queries still waiting or failed (or, when nothing is waiting on data, the page itself: page code that did not arrive). */
export function retryWaiting(client: QueryClient | undefined) {
  const stuck = client?.getQueryCache().findAll({ predicate: (q) => q.state.status === "error" || q.state.fetchStatus === "fetching" || q.state.status === "pending" }) ?? [];
  if (client && stuck.length) { void client.refetchQueries({ predicate: (q) => stuck.includes(q) }); return; }
  window.location.reload();
}

/** Retry, and `again` true for the next 10 s, so a press is answered ("Trying again…") and the clock starts over. */
function useRetry(retry?: () => unknown): [() => void, boolean] {
  const client = useContext(QueryClientContext);
  const [again, setAgain] = useState(false);
  useEffect(() => {
    if (!again) return;
    const t = window.setTimeout(() => setAgain(false), SLOW_MS);
    return () => window.clearTimeout(t);
  }, [again]);
  return [() => { setAgain(true); if (retry) void retry(); else retryWaiting(client); }, again];
}

const Again = () => <span className="ls-again">Trying again…</span>;

export function SlowNote({ retry, className = "" }: { retry?: () => unknown; className?: string }) {
  const [go, again] = useRetry(retry);
  return <span className={("ls-note " + className).trim()} role="status">{again ? <Again /> : <>Taking longer than usual. <button type="button" className="ls-retry" onClick={go}>Retry</button></>}</span>;
}

/** Task #660 (38-2, the 13 Dec v2 pack: "Error boxes link to /status"): "See site status" beside a failure's Retry, so a reader can see whether a part
 *  of the site is down. A router link inside the app; a plain link where a box is drawn outside the router. */
export function StatusLink() {
  const routed = useInRouterContext();
  return routed ? <Link to="/status" className="ls-status">See site status</Link> : <a href="/status" className="ls-status">See site status</a>;
}

export function LoadFailed({ retry, what, className = "", status = true }: { retry?: () => unknown; /** what did not load, when the place does not say it */ what?: string; className?: string;
  /** "See site status" after Retry (task #660, 38-2); false in a row of small cards, where the page's own failure line carries it */ status?: boolean }) {
  const [go, again] = useRetry(retry);
  return <span className={("ls-note ls-failed " + className).trim()} role="alert">{what ? `Couldn't load ${what}.` : "Couldn't load this."} {again ? <Again /> : <button type="button" className="ls-retry" onClick={go}>Retry</button>}{status && <> <StatusLink /></>}</span>;
}

/** Just the Retry button, for a failure line that already says what did not load; with "See site status" after it (task #660, 38-2: every failure
 *  line that offers Retry also points to /status; `status={false}` leaves it out where the line sits inside a link or a small cell). */
export function RetryButton({ retry, status = true }: { retry?: () => unknown; status?: boolean }) {
  const [go, again] = useRetry(retry);
  return <>{again ? <Again /> : <button type="button" className="ls-retry" onClick={go}>Retry</button>}{status && <> <StatusLink /></>}</>;
}

/** A waiting line that adds "Taking longer than usual." and Retry after 10 s. `as` keeps the caller's element (a <p> in a card). */
export function Waiting({ children, retry, as = "p", ...rest }: { children: ReactNode; retry?: () => unknown; as?: "p" | "span" | "div" } & HTMLAttributes<HTMLElement>) {
  const slow = useSlow(true);
  const Tag = as;
  return <Tag {...rest}>{children}{slow && <> <SlowNote retry={retry} /></>}</Tag>;
}

type Q<T> = { data?: T; isPending?: boolean; isLoading?: boolean; isError?: boolean; refetch?: () => unknown };

/** The three states of one query: waiting (the skeleton, then the slow note), failed (never a 0 or an empty list: "Couldn't load this." + Retry),
 *  and the content. */
export function LoadState<T>({ q, children, skeleton, what }: { q: Q<T>; children: (data: T) => ReactNode; skeleton?: ReactNode; what?: string }) {
  const waiting = !q.isError && q.data === undefined;
  const slow = useSlow(waiting);
  if (q.isError && q.data === undefined) return <LoadFailed retry={q.refetch} what={what} />;
  if (waiting) return <>{skeleton ?? <span className="ls-wait" role="status">Loading…</span>}{slow && <SlowNote retry={q.refetch} />}</>;
  return <>{children(q.data as T)}</>;
}

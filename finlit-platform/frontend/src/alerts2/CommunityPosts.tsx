// Task #958: /admin/community, the texts for the WhatsApp Community. FinLit prepares them; a team member copies one, posts it in WhatsApp, and taps Posted.
// Nothing is posted by software. Administrators only; nothing on the site links here.
import { useState } from "react";
import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { why } from "./data";
import { TeamOnly } from "./NewsReview";
import { markPosted, readPosts, type CommunityPost, type ShowPosts } from "./team";

const TABS: [ShowPosts, string][] = [["waiting", "Waiting"], ["posted", "Posted"], ["missed", "Missed"]];
const when = (t: string) => new Date(t).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

function Post({ p, done }: { p: CommunityPost; done: () => void }) {
  const [copied, setCopied] = useState("");
  const mark = useMutation({ mutationFn: (posted: boolean) => markPosted(p.id, posted), onSuccess: done });
  const copy = async () => { try { await navigator.clipboard.writeText(p.body); setCopied("Copied. Paste it in WhatsApp, then tap Posted."); } catch { setCopied("Your browser did not allow copying. Select the text and copy it."); } };
  return (
    <article className={"pfi-item" + (p.state === "late" ? " new" : "")} aria-label={p.title}>
      <div className="pfi-meta"><b>{p.title}</b>{p.state === "late" && <span className="pfi-st new">Late</span>}<span className="faint">Ready {when(p.ready_at)}</span>{p.state !== "posted" && <span className="faint">Post by {when(p.due_at)}</span>}</div>
      {p.note && <p className="pfi-note">{p.note}</p>}
      <p className="pfi-msg al2-team-text">{p.body}</p>
      {p.posted_at && <p className="pfi-from faint">Posted by {p.posted_by} on {when(p.posted_at)}</p>}
      <div className="pf-act pfi-act"><button type="button" className={"btn sm" + (p.posted_at ? "" : " primary")} onClick={() => void copy()}>Copy</button>
        <button type="button" className="btn sm" disabled={mark.isPending} onClick={() => mark.mutate(!p.posted_at)}>{p.posted_at ? "Not posted" : "Posted"}</button></div>
      <p className="pfi-note" role="status">{copied}</p>
      {mark.isError && <div className="pf-err" role="alert">{why(mark.error)}</div>}
    </article>);
}

export function CommunityPostsPage() {
  return <TeamOnly title="Community posts" path="/admin/community"><Posts /></TeamOnly>;
}

function Posts() {
  const [show, setShow] = useState<ShowPosts>("waiting"), qc = useQueryClient();
  const q = useInfiniteQuery({ queryKey: ["alerts2team", "community", show], initialPageParam: null as number | null, queryFn: ({ pageParam }) => readPosts(show, pageParam), getNextPageParam: (p) => p.next, refetchInterval: 60_000, retry: false });
  const first = q.data?.pages[0], c = first?.counts;
  return (<>
    <p className="muted">Tap Copy, post the text in the WhatsApp Community, then tap Posted. {c ? (c.late ? `${c.late} ${c.late === 1 ? "is" : "are"} late.` : "Nothing is late.") : ""} {first?.invite && <a href={first.invite} target="_blank" rel="noopener noreferrer">Open the Community</a>}</p>
    <div className="pfi-bar"><div className="seg" role="group" aria-label="Show">{TABS.map(([k, l]) => <button key={k} type="button" aria-pressed={show === k} onClick={() => setShow(k)}>{l}{c ? ` (${c[k]})` : ""}</button>)}</div></div>
    {q.isError && <div className="pf-err" role="alert">{why(q.error, "Could not read the list.")}</div>}
    {first && !first.posts.length && <p className="muted">{show === "waiting" ? "Nothing waits. IPO texts are ready by 9:00 am, the market close note by 6:30 pm, and a news insight when it is published." : "Nothing here."}</p>}
    {q.data?.pages.flatMap((p) => p.posts).map((p) => <Post key={p.id} p={p} done={() => void qc.invalidateQueries({ queryKey: ["alerts2team", "community"] })} />)}
    {q.hasNextPage && <button type="button" className="btn sm" disabled={q.isFetchingNextPage} onClick={() => void q.fetchNextPage()}>Show more</button>}
  </>);
}

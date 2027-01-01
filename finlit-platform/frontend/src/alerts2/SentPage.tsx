// Task #958: Sent alerts (/alerts/sent): every alert that was sent and every other notice of the bell, newest first, 30 at a time. The bell in the header opens it.
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useDocTitle } from "../lib/title";
import { buttonClass } from "../components/ui/Button";
import { AlertForm, type Open } from "./AlertForm";
import { AlertIcon } from "./icons";
import { Seg, useMessage } from "./parts";
import { Skeleton } from "./AlertsPage";
import { KEYS, clock, dayOf, sentOne, sentPage, useCatalog, useChange, usePage, why, type SentRow } from "./data";

export function SentPage() {
  useDocTitle("Sent alerts", "Every alert that was sent to you, kept in one list.");
  const [params] = useSearchParams(), id = params.get("id"), nav = useNavigate();
  const [show, setShow] = useState<"all" | "unread">("all"), [form, setForm] = useState<Open | null>(null), [message, say] = useMessage();
  const page = usePage().data, cat = useCatalog().data, change = useChange();
  const q = useInfiniteQuery({ queryKey: [...KEYS.sent, show], initialPageParam: null as string | null, queryFn: ({ pageParam }) => sentPage(show === "unread", pageParam), getNextPageParam: (l) => l.next, staleTime: 10_000, retry: 1, refetchOnWindowFocus: true });
  const one = useQuery({ queryKey: [...KEYS.sent, "one", id], enabled: !!id, queryFn: () => sentOne(id!), staleTime: 60_000, retry: 1 });
  const rows = q.data?.pages.flatMap((x) => x.sent) ?? [], unread = q.data?.pages[0].unread ?? 0;
  // opened from a WhatsApp message or a browser notification: that alert stands first, and counts as read
  const done = useRef("");
  useEffect(() => { if (one.data && !one.data.read && done.current !== one.data.id) { done.current = one.data.id; void change.read([one.data.id]).catch(() => undefined); } }, [one.data, change]);
  const read = (r: SentRow) => { if (!r.read) void change.read([r.id]).catch(() => undefined); };
  const open = (r: SentRow) => { read(r); if (r.link && !r.link.startsWith("/alerts")) void nav(r.link); };
  const all = async () => { try { await change.read(null); say("All marked as read"); } catch (e) { say(why(e)); } };
  const again = async (r: SentRow) => { read(r); try { const x = await change.turn(r.rule!.id, true); say(`${x.name ?? "The alert"}: on${x.waits ? ". It waits for the next cross." : ""}`, () => change.turn(r.rule!.id, false).catch((e) => say(why(e)))); } catch (e) { say(why(e)); } };
  const act = (r: SentRow) => {
    const ready = r.alert && cat?.ready_made.some((a) => a.id === r.alert), mine = page?.rules.find((x) => x.id === r.rule?.id), auto = cat?.automatic.find((a) => a.id === r.alert);
    if (ready && (!r.rule || r.rule.status === "deleted")) return <span className="al2-fx">Deleted</span>;
    if (r.rule?.status === "sent") return <button type="button" className={buttonClass("secondary", "sm")} aria-label={`Turn on again: ${r.title}`} onClick={() => again(r)}>Turn on again</button>;
    if (mine) return <button type="button" className={buttonClass("secondary", "sm")} aria-label={`Edit alert: ${r.title}`} onClick={() => setForm({ edit: mine })}>Edit</button>;
    if (auto && auto.personal && !auto.always_on) return <button type="button" className={buttonClass("secondary", "sm")} aria-label={`Edit alert: ${r.title}`} onClick={() => setForm({ auto: auto.id })}>Edit</button>;
    return null;
  };
  const group = (r: SentRow) => { const g = cat?.automatic.find((a) => a.id === r.alert)?.group; return "g-" + (g ?? "own"); };
  const line = (r: SentRow) => (
    <div key={r.id} className={"al2-r" + (r.read ? "" : " u")} id={r.id}><AlertIcon id={r.alert ?? "bell"} className={group(r)} />
      <button type="button" className="al2-nm" onClick={() => open(r)}><b>{r.title}</b>{!r.read && <span className="sr-only">, unread</span>}<p>{r.body}</p>{r.lines.length > 0 && <ul>{r.lines.map((x) => <li key={x}>{x}</li>)}</ul>}</button>
      <div className={"al2-dv" + (r.place.text.startsWith("WhatsApp failed") ? " bad" : "")}>{r.place.text}{/kept here|Kept here/.test(r.place.text) ? "" : `, ${clock(r.created_at)}`}</div><div className="al2-ra">{act(r)}</div></div>
  );
  let day = "";
  return (
    <div className="wrap al2 al2-page">
      <section className="al2-card al2-hd"><div><h1 className="ui-title ui-title--read">Sent alerts</h1><p>Every alert is saved here, even if WhatsApp fails.</p></div><div className="al2-ac"><Link className={buttonClass("secondary")} to="/alerts">Back to alerts</Link></div></section>
      {one.data && <section className="al2-card al2-tbl"><h2 className="al2-day">{dayOf(one.data.created_at)}</h2>{line(one.data)}</section>}
      {q.isError && !q.data ? <section className="al2-card al2-empty" role="alert"><h2>Your sent alerts did not load</h2><p>They are saved. Check your connection and try again.</p><button type="button" className={buttonClass("primary")} onClick={() => q.refetch()}>Try again</button></section>
        : q.isPending ? <Skeleton /> : <section className="al2-card al2-tbl">
          <div className="al2-bar"><Seg label="Show" value={show} options={[["all", "All"], ["unread", `Unread${unread ? " " + unread : ""}`]] as const} onPick={setShow} />{unread > 0 && <button type="button" className={buttonClass("secondary", "sm")} onClick={all}>Mark all as read</button>}</div>
          {rows.map((r) => { const d = dayOf(r.created_at), h = d !== day; day = d; return [h && <h2 className="al2-day" key={"d" + r.id}>{d}</h2>, line(r)]; })}
          {!rows.length && <div className="al2-empty"><b>{show === "unread" ? "All read" : "Nothing sent yet"}</b>{show === "all" && <p>When an alert is sent, it is kept here with its time.</p>}</div>}
          {q.hasNextPage && <div className="al2-more"><button type="button" className={buttonClass("secondary")} disabled={q.isFetchingNextPage} onClick={() => q.fetchNextPage()}>{q.isFetchingNextPage ? "Loading…" : "Show older"}</button></div>}
        </section>}
      {form && <AlertForm open={form} onClose={() => setForm(null)} say={say} />}
      {message}
    </div>
  );
}

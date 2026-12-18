// Task #775 (FinLit AI plan D16): an action FinLit AI proposes (add to or take off a watchlist, set an alert, save a screen), drawn as a card with
// a button the member presses; nothing changes before. The change goes through the site's own stores and routes (lib/askActions.ts runAction),
// then the card says what happened, with Undo and a link to the page. A refusal of the site's route (the plan's limit, a duplicate alert) is said
// in its own words. Also the one-tap choices of a clarifying question (AskClarifyChips). Scoped aact- / aclr- classes, tokens only
// (styles/ask-actions.css).
import { useState } from "react";
import { Link } from "react-router";
import { reportOutcome, runAction, type AskAction, type AskClarify } from "../lib/askActions";
import { useWatchlist } from "../lib/watchlist";
import { Button } from "./ui";
import "../styles/ask-actions.css";

type Phase = { at: "open" } | { at: "busy" } | { at: "done"; text: string; undo?: () => Promise<string> } | { at: "failed"; text: string; plans?: boolean } | { at: "cancelled" } | { at: "undone"; text: string };
const NEW = "__new__";

export function AskActionCard({ action, synced, screensMax, onLeave }: { action: AskAction; synced: boolean; screensMax: number; onLeave?: () => void }) {
  const [phase, setPhase] = useState<Phase>({ at: "open" });
  const wl = useWatchlist();
  const isWatch = action.kind === "watch_add" || action.kind === "watch_remove";
  const wanted = action.list?.name?.toLowerCase();
  const match = wanted ? wl.lists.find((l) => l.name.toLowerCase() === wanted) : undefined;
  const [pick, setPick] = useState<string>(() => (match ? match.id : wanted && action.kind === "watch_add" ? NEW : action.kind === "watch_remove" && !wanted ? "" : wl.lists[0]?.id ?? ""));
  const onLists = action.kind === "watch_remove" ? action.symbols.filter((s) => wl.lists.some((l) => (!pick || l.id === pick) && l.symbols.includes(s))) : [];
  const already = action.kind === "watch_add" ? action.symbols.filter((s) => wl.lists.some((l) => l.id === pick && l.symbols.includes(s))) : [];
  const nothing = (action.kind === "watch_remove" && !onLists.length) || (action.kind === "watch_add" && pick !== NEW && already.length === action.symbols.length);

  const confirm = async () => {
    setPhase({ at: "busy" });
    const r = await runAction(action, { synced, screensMax, listTarget: isWatch ? (pick === NEW ? { newName: action.list?.name || "New list" } : pick ? { id: pick } : null) : null });
    if (r.ok) { setPhase({ at: "done", text: r.text, undo: r.undo }); reportOutcome(action.id, "done", r.code); }
    else { setPhase({ at: "failed", text: r.text, plans: r.code === "plan_limit" || r.code === "plan_required" }); reportOutcome(action.id, "failed", r.code); }
  };
  const cancel = () => { setPhase({ at: "cancelled" }); reportOutcome(action.id, "cancelled"); };
  const undo = async (f: () => Promise<string>) => {
    setPhase({ at: "busy" });
    try { const t = await f(); setPhase({ at: "undone", text: t }); reportOutcome(action.id, "undone"); }
    catch { setPhase({ at: "failed", text: "Undo could not be saved just now. Please change it on the page itself." }); }
  };
  const live = phase.at === "done" || phase.at === "failed" || phase.at === "undone" || phase.at === "cancelled";
  return (
    <section className="aact" aria-label={action.title}>
      <p className="aact-h">{action.title}</p>
      {action.kind === "screen_save" && phase.at === "open" && <p className="aact-text">{action.text}</p>}{/* under a written answer: the card says what it saves */}
      {phase.at === "open" || phase.at === "busy" ? <>
        {isWatch && wl.lists.length > 0 && (
          <label className="aact-list">
            <span>{action.kind === "watch_add" ? "Add to" : "Take off"}</span>
            <select value={pick} onChange={(e) => setPick(e.target.value)} disabled={phase.at === "busy"}>
              {action.kind === "watch_remove" && <option value="">Every watchlist</option>}
              {wl.lists.map((l) => <option key={l.id} value={l.id}>{l.name} ({l.symbols.length})</option>)}
              {action.kind === "watch_add" && action.list?.name && !match && <option value={NEW}>New list “{action.list.name}”</option>}
            </select>
          </label>
        )}
        {nothing && <p className="aact-note">{action.kind === "watch_add" ? "Already on this list." : "Not on this list."}</p>}
        {already.length > 0 && !nothing && <p className="aact-note">Already on this list: {already.join(", ")}. The rest will be added.</p>}
        <div className="aact-btns">
          <Button variant="primary" size="sm" onClick={confirm} disabled={phase.at === "busy" || nothing} aria-busy={phase.at === "busy" || undefined}>
            {phase.at === "busy" ? "Saving…" : action.confirm}
          </Button>
          <Button variant="quiet" size="sm" onClick={cancel} disabled={phase.at === "busy"}>Not now</Button>
        </div>
        {action.note && <p className="aact-note">{action.note}</p>}
      </> : null}
      {live && (
        <p className={"aact-res" + (phase.at === "failed" ? " aact-res-err" : "")} role="status">
          {phase.at === "cancelled" ? "Not done. Nothing was changed." : phase.text}
          {phase.at === "done" && phase.undo && <> <button type="button" className="aact-undo" onClick={() => undo(phase.undo!)}>Undo</button></>}
        </p>
      )}
      {phase.at === "failed" && phase.plans && (           // the page itself is linked under the answer ("Read on FinLit"); a plan's limit links the plans
        <p className="aact-links"><Link to="/plans" onClick={onLeave}>See the plans</Link></p>
      )}
    </section>
  );
}

/** The one-tap answers to a clarifying question: each choice asks the question again with the doubt removed; "Answer without choosing" asks it
 *  as it was, and FinLit AI does not ask back again. Spent once a choice is made (the answer follows below). */
export function AskClarifyChips({ clarify, busy, onPick }: { clarify: AskClarify; busy: boolean; onPick: (ask: string, skip: boolean) => void }) {
  const [chosen, setChosen] = useState<string | null>(null);
  const pick = (ask: string, skip: boolean, label: string) => { if (busy || chosen) return; setChosen(label); onPick(ask, skip); };
  return (
    <div className="aclr" role="group" aria-label={clarify.question}>
      <ul>
        {clarify.options.map((o) => (
          <li key={o.label}><button type="button" className="aclr-opt" aria-pressed={chosen === o.label} disabled={busy || !!chosen} onClick={() => pick(o.ask, false, o.label)}>{o.label}</button></li>
        ))}
        {clarify.skip && <li><button type="button" className="aclr-opt aclr-skip" aria-pressed={chosen === clarify.skip.label} disabled={busy || !!chosen} onClick={() => pick(clarify.skip!.ask, true, clarify.skip!.label)}>{clarify.skip.label}</button></li>}
      </ul>
    </div>
  );
}

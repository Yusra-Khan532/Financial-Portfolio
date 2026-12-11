// Task #366 (Chinmay, 24 Nov 2026): under every piece of AI-written text: Copy (the whole text), thumbs up and thumbs down (stored for the team, so we
// learn which answers help). Pressing a pressed thumb withdraws the vote. Works for visitors too; nothing personal is sent.
// Task #628 (the team's UI issues PDF, issue 13): Copy says "Copied ✓" beside the button for a moment, and with `reasons` (FinLit AI's answers) a
// thumbs down asks what went wrong: Wrong data, Outdated, Didn't answer, Formatting (one tap, sent with the vote for the team).
import { useState } from "react";
import { plainMath } from "../lib/plainMath";   // task #574: Copy gives the formula as it reads, not its LaTeX
import { plainLinks } from "../lib/answerLinks";   // task #610: Copy gives each web source as "name (address)", not Markdown
import { REASONS, rememberVote, sendVote, storedVote, type AiEngine, type AiReason, type AiSurface, type Vote } from "../lib/aiFeedback";
import "../styles/aifeedback.css";
import { Icon } from "../lib/icons";

const Copy = () => <Icon name="copy" size={16} />;
const Thumb = ({ down }: { down?: boolean }) => <Icon name="thumbUp" size={16} className={down ? "aifb-dn" : ""} />;   // thumbs down: the same icon turned over (aifeedback.css)
const Tick = () => <Icon name="check" size={16} />;

export function AiFeedback({ surface, refKey, text, getText, question, label = "this answer", engine, reasons = false }: {
  surface: AiSurface; /** which answer: stable for the same text */ refKey: string; /** what Copy copies, and the start of it is kept with a vote */ text?: string;
  /** or read it when needed (a long rendered block) */ getText?: () => string; question?: string; label?: string; /** Ask answers: who wrote it */ engine?: AiEngine;
  /** task #628: after a thumbs down, ask what went wrong */ reasons?: boolean;
}) {
  const body = () => plainLinks(plainMath((getText ? getText() : text) || ""));
  const [vote, setVote] = useState<Vote>(() => storedVote(surface, refKey));
  const [copied, setCopied] = useState(false), [note, setNote] = useState<string | null>(null);
  const [asking, setAsking] = useState(false), [why, setWhy] = useState<AiReason | null>(null);
  const copy = async () => {
    try { await navigator.clipboard.writeText(body()); setCopied(true); setNote(null); window.setTimeout(() => setCopied(false), 1800); }
    catch { setNote("Copy is blocked in this browser; select the text instead."); }
  };
  const cast = async (v: 1 | -1) => {
    const next: Vote = vote === v ? 0 : v, before = vote;
    setVote(next); rememberVote(surface, refKey, next); setNote(null); setAsking(false); setWhy(null);
    try {
      await sendVote({ surface, ref: refKey, rating: next, question, excerpt: body(), ...(engine ? { engine } : {}) });
      if (next === -1 && reasons) { setAsking(true); setNote("Thanks. What went wrong?"); }
      else if (next) setNote(next === 1 ? "Thanks, glad it helped." : "Thanks, noted. The team reads every thumbs down.");
    } catch {
      setVote(before); rememberVote(surface, refKey, before); setNote("Could not send your vote just now. Please try again.");
    }
  };
  const tell = async (r: AiReason) => {
    setWhy(r);
    try {
      await sendVote({ surface, ref: refKey, rating: -1, question, excerpt: body(), reason: r, ...(engine ? { engine } : {}) });
      setAsking(false); setNote(`Thanks: “${REASONS.find((x) => x.id === r)!.label}” noted. The team reads every thumbs down.`);
    } catch { setWhy(null); setNote("Could not send that just now. Please try again."); }
  };
  return (
    <div className="aifb" role="group" aria-label={`Copy or rate ${label}`}>
      <button type="button" className="aifb-b" onClick={copy} aria-label={copied ? "Copied" : `Copy ${label}`} title={copied ? "Copied" : "Copy"}>{copied ? <Tick /> : <Copy />}</button>
      <button type="button" className="aifb-b" aria-pressed={vote === 1} onClick={() => cast(1)} aria-label="Good answer" title="Good answer"><Thumb /></button>
      <button type="button" className="aifb-b" aria-pressed={vote === -1} onClick={() => cast(-1)} aria-label="Bad answer" title="Bad answer"><Thumb down /></button>
      {copied ? <span className="aifb-note aifb-copied" role="status">Copied ✓</span> : note && <span className="aifb-note" role="status">{note}</span>}
      {asking && <span className="aifb-why" role="group" aria-label="What went wrong">
        {REASONS.map((r) => <button key={r.id} type="button" className="aifb-r" aria-pressed={why === r.id} onClick={() => tell(r.id)}>{r.label}</button>)}</span>}
    </div>
  );
}

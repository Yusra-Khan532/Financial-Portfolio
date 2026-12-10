// Task #366 (Chinmay, 24 Nov 2026): under every piece of AI-written text: Copy (the whole text), thumbs up and thumbs down (stored for the team, so we
// learn which answers help). Pressing a pressed thumb withdraws the vote. Works for visitors too; nothing personal is sent.
import { useState } from "react";
import { plainMath } from "../lib/plainMath";   // task #574: Copy gives the formula as it reads, not its LaTeX
import { plainLinks } from "../lib/answerLinks";   // task #610: Copy gives each web source as "name (address)", not Markdown
import { rememberVote, sendVote, storedVote, type AiEngine, type AiSurface, type Vote } from "../lib/aiFeedback";
import "../styles/aifeedback.css";
import { Icon } from "../lib/icons";

const Copy = () => <Icon name="copy" size={16} />;
const Thumb = ({ down }: { down?: boolean }) => <Icon name="thumbUp" size={16} className={down ? "aifb-dn" : ""} />;   // thumbs down: the same icon turned over (aifeedback.css)
const Tick = () => <Icon name="check" size={16} />;

export function AiFeedback({ surface, refKey, text, getText, question, label = "this answer", engine }: {
  surface: AiSurface; /** which answer: stable for the same text */ refKey: string; /** what Copy copies, and the start of it is kept with a vote */ text?: string;
  /** or read it when needed (a long rendered block) */ getText?: () => string; question?: string; label?: string; /** Ask answers: who wrote it */ engine?: AiEngine;
}) {
  const body = () => plainLinks(plainMath((getText ? getText() : text) || ""));
  const [vote, setVote] = useState<Vote>(() => storedVote(surface, refKey));
  const [copied, setCopied] = useState(false), [note, setNote] = useState<string | null>(null);
  const copy = async () => {
    try { await navigator.clipboard.writeText(body()); setCopied(true); window.setTimeout(() => setCopied(false), 1800); }
    catch { setNote("Copy is blocked in this browser; select the text instead."); }
  };
  const cast = async (v: 1 | -1) => {
    const next: Vote = vote === v ? 0 : v, before = vote;
    setVote(next); rememberVote(surface, refKey, next); setNote(null);
    try {
      await sendVote({ surface, ref: refKey, rating: next, question, excerpt: body(), ...(engine ? { engine } : {}) });
      if (next) setNote(next === 1 ? "Thanks, glad it helped." : "Thanks, noted. The team reads every thumbs down.");
    } catch {
      setVote(before); rememberVote(surface, refKey, before); setNote("Could not send your vote just now. Please try again.");
    }
  };
  return (
    <div className="aifb" role="group" aria-label={`Copy or rate ${label}`}>
      <button type="button" className="aifb-b" onClick={copy} aria-label={copied ? "Copied" : `Copy ${label}`} title={copied ? "Copied" : "Copy"}>{copied ? <Tick /> : <Copy />}</button>
      <button type="button" className="aifb-b" aria-pressed={vote === 1} onClick={() => cast(1)} aria-label="Good answer" title="Good answer"><Thumb /></button>
      <button type="button" className="aifb-b" aria-pressed={vote === -1} onClick={() => cast(-1)} aria-label="Bad answer" title="Bad answer"><Thumb down /></button>
      {note && <span className="aifb-note" role="status">{note}</span>}
    </div>
  );
}

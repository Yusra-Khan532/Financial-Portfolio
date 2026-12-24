// The qualitative answer shape (the owner, 24 Dec 2026: FinLit AI answers that explain, not bare values; backend/finlit/ask/answershape.py): two or
// three follow-up questions under the latest answer, each a chip that asks it as if typed. The server sends them in done.followups (written
// answers) or card.followups (answer cards); they are checked there (plain questions, no advice, no judgement), and again here only for shape.
// Styles: styles/ask-actions.css (aif-fu-).
import { useState } from "react";

export const FOLLOWUPS_MAX = 3;

/** done.followups as the panel may draw them: strings that read as a question (8 to 140 characters, ending "?"), each once, at most three. */
export function safeFollowups(v: unknown): string[] {
  if (!Array.isArray(v)) return [];
  const out: string[] = [];
  for (const x of v) {
    if (typeof x !== "string") continue;
    const q = x.replace(/\s+/g, " ").trim();
    if (q.length < 8 || q.length > 140 || !q.endsWith("?") || out.includes(q)) continue;
    out.push(q);
    if (out.length === FOLLOWUPS_MAX) break;
  }
  return out;
}

/** The chips: one tap asks the question (once; the row is then spent, as the clarify chips are). */
export function AskFollowups({ qs, busy, onPick }: { qs: string[]; busy: boolean; onPick: (q: string) => void }) {
  const [chosen, setChosen] = useState<string | null>(null);
  if (!qs.length) return null;
  const pick = (q: string) => { if (busy || chosen) return; setChosen(q); onPick(q); };
  return (
    <div className="aif-fu" role="group" aria-label="You could ask next">
      <p className="aif-fu-l" aria-hidden="true">You could ask next</p>
      <ul>
        {qs.map((q) => (
          <li key={q}><button type="button" className="aif-fu-q" aria-pressed={chosen === q} disabled={busy || !!chosen} onClick={() => pick(q)}>{q}</button></li>
        ))}
      </ul>
    </div>
  );
}

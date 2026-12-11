/** Fired by the header button (and the tools that open the chat); the Ask FinLit AI panel listens for it. In its own file so the buttons do not pull
 *  the whole assistant into the first download. */
export const OPEN_AI = "finlit:open-ai";

/** Task #640 (FinLit Learn, spec 6.5): a page that opens FinLit AI with a question (a doc's "Ask" on a section, its starter questions) leaves the question
 *  here and fires OPEN_AI; the panel takes it once open and asks it, so a panel mounted by that same event still gets it. */
let pending: string | null = null;
export const takePendingQuestion = (): string | null => { const q = pending; pending = null; return q; };
export function openAiWith(question?: string): void {
  const q = (question || "").trim();
  pending = q ? q.slice(0, 1000) : null;
  dispatchEvent(new CustomEvent(OPEN_AI));
}

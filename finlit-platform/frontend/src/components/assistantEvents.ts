/** Fired by the header button (and the tools that open the chat); the Ask FinLit AI panel listens for it. In its own file so the buttons do not pull
 *  the whole assistant into the first download. */
export const OPEN_AI = "finlit:open-ai";

/** Global Desk Part 20 (task #649, docs/WORLD.md D123): what FinLit AI was opened about from a world page (a story, a driver, sector heat, a page's
 *  global links), so the panel shows that subject's questions and sends its page with every written question. `from` is the address the reader
 *  opened it on: the subject holds only while they stay there. `answer`: a pre-answered question to show at once when the panel opens. */
export interface AskContext {
  kind: "story" | "driver" | "heat" | "links";
  id: string;
  label: string;
  page: string;
  from: string;
  answer?: { q: string; a: string; cite?: { to: string; label: string }; label?: string };
}
export const ASK_CONTEXT = "finlit:ask-context";
let current: AskContext | null = null;
/** The subject FinLit AI was last opened about (kept here, outside the panel, which loads only when first opened). */
export const askContext = (): AskContext | null => current;
/** Opens FinLit AI about one world subject. */
export function openAiAbout(c: AskContext): void {
  current = c;
  dispatchEvent(new Event(ASK_CONTEXT));
  dispatchEvent(new Event(OPEN_AI));
}
/** The panel has shown the pre-answered question it was opened with; the subject stays. */
export function answeredContext(): void {
  if (current?.answer) current = { ...current, answer: undefined };
}
/** "Leave this story": the panel goes back to its general questions. */
export function clearAskContext(): void {
  current = null;
  dispatchEvent(new Event(ASK_CONTEXT));
}

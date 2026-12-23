// Task #565 (6 Dec 2026): a History click in FinLit AI opens the saved conversation; it never asks the question again.
// Before this, a History row only held the question's text, so a click sent it again: a new answer was written and one of the month's written
// answers was used up. Each conversation is now kept in this browser once an answer is complete (like the History list itself, which is kept
// here too), and a click on any of its questions opens it as it was. Nothing is sent and nothing is counted.
// Kept: the newest 30 conversations, at most about 400 KB in all (the oldest go first); cleared with the History list and by "Clear my AI history".

/** One message as it is kept: the panel's own message objects are plain data (text, links, the figures read, the disclaimer). */
export type SavedMsg = { role: "user" | "assistant"; content: string } & Record<string, unknown>;
export type SavedChat = { id: string; at: string; msgs: SavedMsg[] };

const KEY = "finlit-ai-chats", MAX_CHATS = 30, MAX_CHARS = 400_000;

const isMsg = (m: unknown): m is SavedMsg => {
  const r = m as Partial<SavedMsg> | null;
  return !!r && (r.role === "user" || r.role === "assistant") && typeof r.content === "string";
};
const isChat = (c: unknown): c is SavedChat => {
  const r = c as Partial<SavedChat> | null;
  return !!r && typeof r.id === "string" && typeof r.at === "string" && Array.isArray(r.msgs) && r.msgs.every(isMsg);
};

export function loadChats(): SavedChat[] {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) || "[]");
    return Array.isArray(v) ? v.filter(isChat).slice(0, MAX_CHATS) : [];
  } catch { return []; }
}

function writeChats(list: SavedChat[]) {
  let keep = list.slice(0, MAX_CHATS);
  try {
    let s = JSON.stringify(keep);
    while (s.length > MAX_CHARS && keep.length > 1) { keep = keep.slice(0, -1); s = JSON.stringify(keep); }   // the oldest go first
    localStorage.setItem(KEY, s);
  } catch { /* a private window or a full store: the conversation lasts for this visit */ }
}

/** A conversation is worth keeping once it holds a question and a finished answer: not while an answer is still being written,
 *  not an answer that failed (that one can be asked again, as before), and not the "not saved on this device" note. */
export const chatComplete = (msgs: readonly SavedMsg[]): boolean => {
  const last = msgs[msgs.length - 1] as (SavedMsg & { ai?: { status?: string; error?: boolean }; notKept?: boolean }) | undefined;
  return msgs.some((m) => m.role === "user") && !!last && last.role === "assistant" && !!last.content.trim() && !last.ai?.status && !last.ai?.error
    && !last.notKept;   // the "not saved on this device" note is not an answer
};

/** Keeps the conversation `id` (newest first). Only finished conversations are kept; the messages are copied as plain data. */
export function saveChat(id: string, msgs: readonly SavedMsg[], now: Date = new Date()): void {
  if (!id || !chatComplete(msgs)) return;
  let plain: SavedMsg[];
  try { plain = JSON.parse(JSON.stringify(msgs)); } catch { return; }
  writeChats([{ id, at: now.toISOString(), msgs: plain }, ...loadChats().filter((c) => c.id !== id)]);
}

/** The newest kept conversation in which `question` was asked, and where: `at` is the index of that question in its messages. */
export function findChat(question: string): { chat: SavedChat; at: number } | null {
  const q = question.trim();
  if (!q) return null;
  for (const chat of loadChats()) {
    for (let i = chat.msgs.length - 1; i >= 0; i--) {
      const m = chat.msgs[i];
      // the answer after it must be finished: a question whose answer failed is not "saved"
      if (m.role === "user" && m.content.trim() === q && i + 1 < chat.msgs.length && chatComplete(chat.msgs.slice(0, i + 2))) return { chat, at: i };
    }
  }
  return null;
}

/** Takes one question out of History: its exchange leaves the kept conversations too (a conversation with nothing left goes). */
export function forgetQuestion(question: string): void {
  const q = question.trim();
  const out: SavedChat[] = [];
  for (const c of loadChats()) {
    const msgs: SavedMsg[] = [];
    for (let i = 0; i < c.msgs.length; i++) {
      if (c.msgs[i].role === "user" && c.msgs[i].content.trim() === q) { if (c.msgs[i + 1]?.role === "assistant") i++; continue; }
      msgs.push(c.msgs[i]);
    }
    if (msgs.some((m) => m.role === "user")) out.push({ ...c, msgs });
  }
  writeChats(out);
}

export function clearChats(): void {
  try { localStorage.removeItem(KEY); } catch { /* a private window */ }
}

/** A new conversation's id. */
export const newChatId = (): string => `c${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;

/** What a History click shows when a written answer was never kept on this device (asked before 6 Dec 2026, or on another device): the question
 *  goes into the box and nothing is sent, so a new answer is written, and counted, only when the member presses Send. */
export const NOT_KEPT = "This answer is not saved on this device: it was given before FinLit AI kept answers here, or on another device. "
  + "The question is in the box below. Press Send to ask it again: a new answer is written and it uses one of this month's FinLit AI questions.";

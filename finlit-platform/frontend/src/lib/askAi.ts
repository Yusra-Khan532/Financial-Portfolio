// Ask FinLit AI's written answers (backend finlit/ask, docs/ASK-AI.md): a question the listed answers do not cover is sent to POST /api/ask, which reads
// FinLit's own data as the signed-in member and streams the answer back as Server-Sent Events. Each plan has a monthly allowance (Basic 5, Silver 50,
// Gold 100); GET /api/ask/quota says what is left. Everything here is the transport and the event parsing; the panel decides what to show.
import { useContext } from "react";
import { QueryClient, QueryClientContext, useQuery } from "@tanstack/react-query";
import { API_BASE, apiGet, apiSend, apiUrl, csrfToken, errorBody, type ApiError } from "./api";
import { viewAsHeader } from "./adminView";
import { useAuth } from "./auth";

export type AskAllowance = { limit: number; used: number; left: number; resets: string };
/** `summary` (task #228): the AI summaries of the FinLit Prism card, 10 a month on Silver and Gold, counted apart from the questions. */
/** enabled: a model writes the answers; answers: FinLit answers a typed question at all (with no outside key, from its own data: OWN-AI PR0); mode: which */
export type AskQuota = { enabled: boolean; answers?: boolean; mode?: "written" | "local"; signedIn: boolean; plan?: string; limit?: number; used?: number; left?: number; resets?: string; summary?: AskAllowance };
/** `figures` (task #349 PR 5): on an answer, the "figures read" summary its `done` event gave; sent back so a follow-up keeps those figures. */
export type AskTurn = { role: "user" | "assistant"; content: string; figures?: string };
export type AskEvent =
  | { type: "meta"; limit: number; used: number; left: number; resets: string; cached: boolean; subject?: unknown }
  | { type: "status"; text: string }
  | ({ type: "since" } & AskSinceData)
  | { type: "relation"; tags: AskRelationTag[] }
  | { type: "text"; text: string }
  | { type: "replace"; text: string }
  | { type: "done"; disclaimer: string; sources: string[]; /** ANSWER-PRESENTATION.md: the answer as a document of typed blocks (lib/answerDoc.checkDoc checks it); sent only behind ask_explain */ doc?: unknown; pages?: AskPage[]; /** the qualitative answer shape (24 Dec 2026): follow-up questions, checked by components/AskFollowups safeFollowups */ followups?: unknown; figures?: string; /** task #762: each figure checked against what the answer read (components/AskFigureCheck.tsx parses it) */ figureCheck?: unknown; /** who wrote it (Console > FinLit AI > engine) */ engine?: string;
      /** task #613: the answering level it was written at (brief, standard, deep) */ level?: string;
      /** task #621 (pack 07): an advice question answered with the fixed reply, before the model; not counted in the member's answers */
      refusal?: boolean; note?: string; fixed?: string; counted?: boolean;
      /** Global Desk Part 20 (task #649): "AI-assisted · not reviewed" on an answer that read the Global Desk */ label?: string;
      /** task #771 (never a dead end): the rung that answered when the first engine did not ("standin", "retry", "data", "have"), why, the plans
       *  note on a Free member's answer from FinLit's data, and whether the facts were added under a withdrawn answer */
      fallback?: string; reason?: string; upgrade?: boolean; facts?: boolean }
  | { type: "error"; code: string; text: string }
  /** task #779 (D17): charts drawn from the figures the answer's own tools returned (lib/askCharts.ts safeCharts) */
  | { type: "charts"; charts?: unknown }
  /** task #775 (D16): an action the member confirms with a button (lib/askActions.ts safeAction), and a clarifying question (safeClarify) */
  | ({ type: "action" } & Record<string, unknown>)
  | ({ type: "clarify" } & Record<string, unknown>);

/** A FinLit page an answer read (task #218): shown under the answer as "Read on FinLit" links. */
export type AskPage = { to: string; label: string };
/** Only this site's own pages, at most four, each once: a link is never taken to another site, whatever the server sends. */
export function safePages(p: unknown): AskPage[] {
  if (!Array.isArray(p)) return [];
  const out: AskPage[] = [];
  for (const x of p) {
    const to = typeof x?.to === "string" ? x.to : "", label = typeof x?.label === "string" ? x.label.trim().slice(0, 60) : "";
    if (/^\/[a-z0-9]/i.test(to) && !to.startsWith("//") && !/[\s\\]/.test(to) && label && !out.some((o) => o.to === to)) out.push({ to, label });
  }
  return out.slice(0, 4);
}

/** Task #349 PR 3: "since you last asked". When the member asked the same or a similar question 1 hour to 30 days ago, the server sends this before
 *  the words: when and what was asked, one line per change (each with its dates), the filings since then (FinLit's own pages only) and, for the
 *  same question, the key lines said then. */
export type AskSinceItem = { title: string; date: string; to: string };
export type AskSinceData = { askedAt: string; question: string; match: "strong" | "weak"; changes: string[]; newItems: AskSinceItem[]; said: string[] };
const strs = (x: unknown, n: number, len: number): string[] =>
  (Array.isArray(x) ? x : []).filter((s): s is string => typeof s === "string" && !!s.trim()).slice(0, n).map((s) => s.trim().slice(0, len));
/** The `since` event, checked: unknown fields dropped, at most 12 changes, 3 filings and 8 points; each filing's link one of this site's pages
 *  (the same rule as safePages), or the filing is left out. Null when it is not a usable event. */
export function safeSince(e: unknown): AskSinceData | null {
  const r = e as Partial<Record<keyof AskSinceData, unknown>> | null;
  if (!r || typeof r.askedAt !== "string" || Number.isNaN(Date.parse(r.askedAt))) return null;
  const items: AskSinceItem[] = [];
  for (const x of Array.isArray(r.newItems) ? r.newItems : []) {
    const it = x as Partial<AskSinceItem> | null;
    const title = typeof it?.title === "string" ? it.title.trim().slice(0, 140) : "";
    const page = safePages([{ to: it?.to, label: title }])[0];
    if (page && title && typeof it?.date === "string" && /^\d{4}-\d{2}-\d{2}/.test(it.date)) items.push({ title, date: it.date.slice(0, 10), to: page.to });
    if (items.length >= 3) break;
  }
  return { askedAt: r.askedAt, question: typeof r.question === "string" ? r.question.slice(0, 500) : "", match: r.match === "weak" ? "weak" : "strong",
    changes: strs(r.changes, 12, 240), newItems: items, said: r.match === "weak" ? [] : strs(r.said, 8, 200) };
}

/** Task #349 PR 4: how the member is linked to the company the answer is about ("You hold this", "In 2 of your funds", "In your ETF", "On your
 *  watchlist", "Alert set"), sent right after `meta` only when they hold, watch or have an alert on it. `tip`: the shares and weight, the funds'
 *  % with their disclosure dates, the lists, the alerts. */
export type AskRelationKind = "hold" | "fund" | "etf" | "watch" | "alert";
export type AskRelationTag = { kind: AskRelationKind; text: string; tip?: string };
const RELATION_KINDS: readonly AskRelationKind[] = ["hold", "fund", "etf", "watch", "alert"];
/** The `relation` event, checked: known kinds only, plain text cut to size, at most 10 tags, each text once. Empty when nothing is usable. */
export function safeRelation(e: unknown): AskRelationTag[] {
  const tags = (e as { tags?: unknown } | null)?.tags;
  const out: AskRelationTag[] = [];
  for (const x of Array.isArray(tags) ? tags : []) {
    const t = x as Partial<AskRelationTag> | null;
    const kind = RELATION_KINDS.find((k) => k === t?.kind), text = typeof t?.text === "string" ? t.text.trim().slice(0, 48) : "";
    if (!kind || !text || out.some((o) => o.text === text)) continue;
    const tip = typeof t?.tip === "string" && t.tip.trim() ? t.tip.trim().slice(0, 240) : undefined;
    out.push({ kind, text, ...(tip ? { tip } : {}) });
    if (out.length >= 10) break;
  }
  return out;
}

/** Task #349 fix C (the founder's Gold QA, 24 Nov 2026): what an answer is about, from `meta.subject`. With BSE pinned, the RBI and banking answers
 *  showed BSE's tag, report link, related questions and the company disclaimer. The company's own context now shows only for a company answer. */
export type AskSubjectKind = "company" | "economy" | "sector" | "market" | "fund" | "etf" | "mine" | "concept" | "general";
export type AskSubject = { kind: AskSubjectKind; id: string };
const SUBJECT_KINDS: readonly AskSubjectKind[] = ["company", "economy", "sector", "market", "fund", "etf", "mine", "concept", "general"];
/** `meta.subject`, checked: a known kind and a short plain id; null when missing or unusable (an older server: the panel behaves as before). */
export function safeSubject(x: unknown): AskSubject | null {
  const r = x as Partial<AskSubject> | null;
  const kind = SUBJECT_KINDS.find((k) => k === r?.kind);
  if (!kind) return null;
  const id = typeof r?.id === "string" ? r.id.trim().toUpperCase().slice(0, 80) : "";
  return { kind, id: kind === "company" ? id : id.toLowerCase() };
}
/** The pinned company's own context (its related questions, "More about" it) belongs under an answer only when the answer is about that company.
 *  An answer with no subject (a listed answer, an older server) keeps the company as before. */
export const aboutPinned = (s: AskSubject | null | undefined, pinned: string | null): boolean => !s || (s.kind === "company" && !!pinned && s.id === pinned.toUpperCase());
/** The company disclaimer (service.DISCLAIMER) and the one every other subject gets, should an answer come without its own. */
export const COMPANY_ASK_DISCLAIMER = "Describes the company's financial health from its filings and prices; not a recommendation. Information only, not investment advice.";
export const FIELD_ASK_DISCLAIMER = "General information from FinLit's data and published sources; not a recommendation. Information only, not investment advice.";
/** The disclaimer shown under a written answer: the server's, except that the company one never stands under a non-company answer. */
export const disclaimerFor = (s: AskSubject | null | undefined, given: string | undefined): string | undefined =>
  s && s.kind !== "company" && (!given || given === COMPANY_ASK_DISCLAIMER) ? FIELD_ASK_DISCLAIMER : given;
/** The answer's "Read on FinLit" links: a non-company answer never links a company report or Prism page (the server already leaves them out). */
export const pagesFor = (s: AskSubject | null | undefined, pages: AskPage[]): AskPage[] =>
  s && s.kind !== "company" ? pages.filter((p) => !/^\/(stocks|prism)\//.test(p.to)) : pages;

/** Why a question could not be sent at all (before any answer): not signed in, the allowance used, not switched on, or another refusal. */
export class AskRefused extends Error {
  constructor(public status: number, public code: string, message: string, public body: ApiError["body"] & { left?: number; resets?: string } = {}) { super(message); }
}

/** Whether written answers are on and, for a signed-in member, the questions left this month. */
export function useAskQuota(enabled = true) {
  const { user } = useAuth();
  return useQuery<AskQuota, ApiError>({ queryKey: ["ask-quota", user?.id ?? null], queryFn: () => apiGet<AskQuota>("/api/ask/quota"), enabled, staleTime: 60_000, retry: false });
}

/** Splits a Server-Sent Events buffer into finished events and the unfinished rest. */
export function parseSse(buffer: string): { events: AskEvent[]; rest: string } {
  const events: AskEvent[] = [];
  const parts = buffer.split("\n\n");
  const rest = parts.pop() ?? "";
  for (const chunk of parts) {
    let name = "", data = "";
    for (const line of chunk.split("\n")) {
      if (line.startsWith("event: ")) name = line.slice(7).trim();
      else if (line.startsWith("data: ")) data += line.slice(6);
    }
    if (!name || !data) continue;
    try { events.push({ type: name, ...JSON.parse(data) } as AskEvent); } catch { /* a broken event is skipped, never shown */ }
  }
  return { events, rest };
}

/** Task #349: each earlier turn sent with a follow-up is cut to this many characters (the server takes up to 4,000 and cuts the rest), so a long
 *  answer never makes the next question fail. */
export const TURN_CHARS = 6000;   // task #613: a Detailed answer runs longer; follow-ups still see its figures
/** Task #349: a written answer gets this long to start writing; then it is stopped and the member is told, never left on "Reading…". */
export const ASK_TIMEOUT_MS = 120_000;
/** Task #613 (the owner, 7 Dec 2026: answers complete, never cut): once the answer is being written, it may run to this long in all. */
export const WRITING_TIMEOUT_MS = 240_000;
/** Task #613: the answer level the member picks in the panel (Auto lets the question decide) and that "Go deeper" asks for. */
export type AnswerDepth = "auto" | "brief" | "standard" | "deep";
export const DEPTHS: { id: AnswerDepth; label: string; hint: string }[] = [
  { id: "auto", label: "Auto", hint: "FinLit AI matches the length to the question" },
  { id: "brief", label: "Brief", hint: "The short answer, in a few lines" },
  { id: "deep", label: "Detailed", hint: "A full analysis: key takeaways, every part covered, tables" },
];
/** Task #614: the address of the FinLit page the question was asked from (location.pathname), so FinLit AI reads "these results" from it.
 *  Only a plain site path of at most 200 characters is sent. Pure: tested. */
export const pageOf = (p?: string): string | undefined => (p && p.length <= 200 && /^\/[A-Za-z0-9/_&.%-]*$/.test(p) ? p : undefined);
export const isDepth = (v: unknown): v is AnswerDepth => v === "auto" || v === "brief" || v === "standard" || v === "deep";
/** Task #771 (FinLit AI B7, never a dead end): every error the panel shows can be asked again, except a plan the member does not have (that one
 *  links the plans). Pure: tested. */
export const canRetry = (code?: string): boolean => code !== "plan_required";
/** Task #771: a "done" that brought no words is never a blank bubble. */
export const EMPTY_ANSWER = "FinLit AI could not write this answer just now. Ask again, or ask about one company, one figure or one period.";
/** Task #771: the line under an answer from FinLit's own data, without a model (ask/ladder.py rungs 3 and 4). Pure: tested. */
export const fallbackLabel = (f: unknown): string | undefined =>
  f === "data" ? "From FinLit's data · no written answer"
    : f === "have" ? "What FinLit has on this · no written answer"
    : f === "own" ? "Written by FinLit's own model from FinLit's data · every figure checked"   // task #814 part 2 (F6), served only after its gate
    : undefined;
/** The codes of the error events the browser makes itself (task #349): the stream ended with no "done" or "error", or the answer took too long. */
export const INTERRUPTED = "interrupted", TIMED_OUT = "timeout";

export const trimTurn = (t: AskTurn): AskTurn => (t.content.length <= TURN_CHARS ? t : { ...t, content: t.content.slice(0, TURN_CHARS - 1).trimEnd() + "…" });

/** Task #349 PR 5: the server's summary of the figures an answer read (at most 600 characters, each figure with its date), kept on the answer and
 *  sent back with it. Anything else (not text, empty, too long) is not kept. */
export const FIGURES_CHARS = 600;
export const safeFigures = (x: unknown): string | undefined => {
  const t = typeof x === "string" ? x.trim() : "";
  return t && t.length <= FIGURES_CHARS ? t : undefined;
};

/** Sends one question and calls `on` for every event as it arrives. Throws AskRefused when the server refuses before answering, and the abort
 *  reason when `signal` stops it (the Stop button). Task #349: the answer always ends with "done" or "error": a stream that ends without either is
 *  reported as an error event with code INTERRUPTED, and an answer still running after `timeoutMs` is stopped and reported with code TIMED_OUT. */
export async function askAi(question: string, history: AskTurn[], symbol: string | null, on: (e: AskEvent) => void, signal?: AbortSignal,
  timeoutMs = ASK_TIMEOUT_MS, opts: { fresh?: boolean; depth?: AnswerDepth; writingMs?: number; page?: string; clarified?: boolean } = {}): Promise<void> {
  const ctl = new AbortController();
  const stop = () => ctl.abort(signal?.reason);
  if (signal?.aborted) stop(); else signal?.addEventListener("abort", stop, { once: true });
  let late = false;
  const started = Date.now(), writingMs = opts.writingMs ?? WRITING_TIMEOUT_MS;
  const expire = () => { late = true; ctl.abort(); };
  let timer = setTimeout(expire, timeoutMs);
  let writing = false, ended = false;
  const seen = (e: AskEvent) => {
    if (e.type === "done" || e.type === "error") ended = true;
    // task #613: the first words are here: a long answer may finish, up to writingMs in all
    if (e.type === "text" && e.text && !writing && writingMs > timeoutMs) { writing = true; clearTimeout(timer); timer = setTimeout(expire, Math.max(0, writingMs - (Date.now() - started))); }
    on(e);
  };
  try {
    // task #349 PR 3: `fresh` asks for the full answer, without "since you last asked"; task #613: `depth`, the answer level the member chose
    await send({ question, history: history.slice(-6).map(trimTurn), ...(symbol ? { symbol } : {}), ...(opts.fresh ? { fresh: true } : {}),
      ...(opts.depth && opts.depth !== "auto" ? { depth: opts.depth } : {}), ...(pageOf(opts.page) ? { page: pageOf(opts.page) } : {}),
      ...(opts.clarified ? { clarified: true } : {}) }, seen, ctl.signal);
  } catch (err) {
    if (!late || signal?.aborted) throw err;              // a refusal, a network failure, or the member's Stop
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", stop);
  }
  if (ended) return;
  on(late ? { type: "error", code: TIMED_OUT, text: "The answer took too long and was stopped. Ask again." }
    : { type: "error", code: INTERRUPTED, text: "The answer was interrupted. Ask again." });
}

/** Task #228: the AI summary of the company's FinLit Prism card: what it means, in words. The server writes what is asked; it uses one of the
 *  month's AI summaries (10 on Silver and Gold), never one of the questions. */
export async function askSummary(symbol: string, on: (e: AskEvent) => void, signal?: AbortSignal): Promise<void> {
  return send({ kind: "summary", symbol }, on, signal);
}

async function send(body: Record<string, unknown>, on: (e: AskEvent) => void, signal?: AbortSignal): Promise<void> {
  const headers: Record<string, string> = { "Content-Type": "application/json", Accept: "text/event-stream", ...viewAsHeader() };
  const token = csrfToken();
  if (token) headers["X-CSRF-Token"] = token;
  const res = await fetch(apiUrl("/api/ask"), { method: "POST", headers, credentials: API_BASE ? "include" : "same-origin", signal, body: JSON.stringify(body) });
  if (!res.ok || !res.body) {
    let body: AskRefused["body"] = {};
    try { body = errorBody(await res.json()) as AskRefused["body"]; } catch { /* not JSON */ }
    throw new AskRefused(res.status, body.status || "failed", body.detail || "FinLit AI could not answer just now. Please try again.", body);
  }
  const reader = res.body.getReader(), dec = new TextDecoder();
  // Task #349: stopping (Stop, the time limit) ends the read at once, whatever the transport does with the signal
  const cancel = () => { void reader.cancel().catch(() => undefined); };
  signal?.addEventListener("abort", cancel, { once: true });
  let buf = "";
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (signal?.aborted) break;
      if (done) break;
      buf += dec.decode(value, { stream: true });
      const { events, rest } = parseSse(buf);
      buf = rest;
      events.forEach(on);
    }
  } finally {
    signal?.removeEventListener("abort", cancel);
  }
  if (signal?.aborted) throw signal.reason ?? new DOMException("Aborted", "AbortError");
  const { events } = parseSse(buf + "\n\n");
  events.forEach(on);
}


/** Task #827 (FinLit AI E1): an answer card for a visitor or a Free member (POST /api/ask/card; backend finlit/ask/opencards.py), behind the
 *  Console switch `ai_cards_open`. `card` is null when FinLit's documents and data do not answer the question outright, or the day's or month's
 *  cards are used (`code` says which); `note` and `pages` then say what is open instead. Never a model: written answers stay on the paid plans. */
export type OpenCard = { kind: string; text: string; pages: AskPage[]; label: string; disclaimer: string; /** the qualitative answer shape (24 Dec 2026) */ followups?: unknown };
export type OpenCardAnswer = { card: OpenCard | null; used: number; limit: number; left: number | null; per: "day" | "month" | "none";
  resets?: string; note?: string; pages?: AskPage[]; code?: "no_card" | "limit_used" };
/** Whether the panel offers answer cards to this visitor or Free member (GET /api/ask/card/open: the Console switch `ai_cards_open`). Off until
 *  the answer comes, and off if it fails: the panel is then exactly as before. */
let cardsAlone: QueryClient | null = null;      // drawn outside the app's QueryClientProvider (a test of the panel alone): a private client
export function useCardsOpen(enabled: boolean): boolean {
  const qc = useContext(QueryClientContext);
  const q = useQuery({ queryKey: ["ask-cards-open"], queryFn: () => apiGet<{ open: boolean }>("/api/ask/card/open"), staleTime: 60_000, retry: 1, enabled },
    qc ?? (cardsAlone ??= new QueryClient()));
  return q.data?.open === true;
}
export async function askCard(question: string, symbol: string | null): Promise<OpenCardAnswer> {
  return apiSend<OpenCardAnswer>("POST", "/api/ask/card", { question, ...(symbol ? { symbol } : {}) }, { timeoutMs: 20_000 });
}

/** The line under a card or a "no card" reply: how many of the day's or month's cards are left. Pure: tested. */
export function cardsLeftLine(a: Pick<OpenCardAnswer, "left" | "limit" | "per">): string {
  if (a.per === "none" || a.left === null || a.left === undefined) return "";
  return `${a.left} of ${a.limit} answer cards left ${a.per === "day" ? "today" : "this month"}.`;
}

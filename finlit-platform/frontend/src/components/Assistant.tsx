import { Suspense, lazy, useEffect, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { AiFeedback } from "./AiFeedback";   // task #366
import { askRef, engineOf, type AiEngine } from "../lib/aiFeedback";
import { useLocation } from "react-router";
import { faqForPath } from "../lib/pageFaqs";
import { SECOND } from "../lib/questionBank";
import { answerCompany, generalAnswer, matchQuestion, searchListed, type Match } from "../lib/askAnswers";
import { apiGet, type SearchIndex } from "../lib/api";
import type { Quotes } from "../lib/globalSearch";
import { askCard, cardsLeftLine, useCardsOpen } from "../lib/askAi";   // task #827 (FinLit AI E1): answer cards for visitors and the Free plan
import { AnswerWords } from "./ReaderWords";
import { AskRefused, DEPTHS, EMPTY_ANSWER, aboutPinned, askAi, canRetry, fallbackLabel, disclaimerFor, isDepth, type AnswerDepth, pagesFor, safeFigures, safePages, safeRelation, safeSince, safeSubject, useAskQuota, type AskRelationTag, type AskSinceData, type AskSubject, type AskTurn } from "../lib/askAi";
import { AskSince } from "./AskSince";   // task #349 PR 3: "since you last asked"
import { AskRelation } from "./AskRelation";   // task #349 PR 4: holdings-aware answers
import { AskFigureCheck, safeFigureCheck, type FigureCheck } from "./AskFigureCheck";   // task #762: every figure checked
import { AskChart } from "./AskChart";
import { ProviderPageNote } from "./ProviderMark";   // task #923   // task #779 (D17): charts from the figures the answer read
import { safeCharts, type AskChart as AnswerChart } from "../lib/askCharts";
import { AskActionCard, AskClarifyChips } from "./AskActionCard";   // task #775 (D16): actions from chat and asking back
import { isChatCommand, safeAction, safeClarify, type AskAction, type AskClarify } from "../lib/askActions";
import { limitsFor } from "../lib/auth";
import { RANK } from "../lib/ui";
import { useAuth } from "../lib/auth";
import { AskHistoryButton, AskHistoryView, AskMemoryNotice } from "./AskHistory";   // task #349 PR 2: question memory
import { memoryApplies } from "../lib/askMemory";
import { useQueryClient } from "@tanstack/react-query";
import {
  CATEGORIES, MARKET_QUESTIONS, QUARTERS, SEGMENTS, TABS, categoryQuestions, isLenderSector, financialYears, quarterQuestion, quarterTrendQuestion, related, tabQuestions, fits,
  type CategoryId, type Q, type TabId,
} from "../lib/askFlow";
import { askSuggested, isFiled, useFit } from "../lib/askFit";
import { Icon } from "../lib/icons";
import { Link } from "react-router";
import { writtenAnswersInPlan } from "../lib/askPlan";
import { aiQuestionsText } from "../lib/planLimits";   // task #875: the enforced figures, one source
import { clearRecent, loadNames, loadPinned, loadRecent, loadSaved, pushRecent, removeRecent, renameChat, sideList, toggleSaved, togglePinned } from "../lib/askExplorer";
import { AskChatItem } from "./AskChatMenu";
import { NOT_KEPT, clearChats, findChat, forgetQuestion, newChatId, saveChat, type SavedMsg } from "../lib/askChats";   // task #565
import { SHOWN_STARTERS } from "../lib/questionBank";
import { onTouch } from "../lib/touchWords";
import "../styles/ask-ai.css";
/** Task #660 (F11): the box's hint on a phone, short enough to be read whole at 344 px (the longer ones were cut in half). Null with a mouse. */
const phoneHint = (company: string, ai: boolean): string | null => (!onTouch() ? null : ai ? "Ask about a company or fund" : company ? `Search ${company.slice(0, 12)}'s questions` : "Search the questions");
import { CoLogo } from "./CoLogo";
import { AskSuggest, suggestCount, useSuggestKeys } from "./AskSuggest";
import { AskFollowups, safeFollowups } from "./AskFollowups";   // the qualitative answer shape (24 Dec 2026): follow-up chips
import { AnswerText, disclaimerOf } from "./AnswerText";
import { AnswerDocView, docFollowups } from "./answer/AnswerDocView";
import { checkDoc, type AnswerDoc } from "../lib/answerDoc";
import { Button } from "./ui";
import { QUICK_PICKS } from "../lib/outlookPick";
import type { FundCtx } from "../lib/askFunds";
import type { Answer } from "../lib/askAnswers";
const AskFunds = lazy(() => import("./AskFunds").then((m) => ({ default: m.AskFunds })));   // task #203: the 1,391 fund questions load only when the theme opens
const AskDiscovery = lazy(() => import("./AskDiscovery").then((m) => ({ default: m.AskDiscovery })));   // task #221: loads only when Discovery opens

/** The theme card on the start screen (the other four are lib/askFlow.ts CATEGORIES). */
const FUNDS_CARD = { id: "funds", title: "Mutual funds & ETFs", sub: "Mutual funds, returns, costs, ETFs", icon: "pie" } as const;
/** Task #349 PR 5: answered from the member's own holdings and watchlists, each compared with their last question on it or the last 7 days. */
export const WHATS_NEW_Q = "What's new in my holdings?";
/** Task #551: the member's AI portfolio summary (SWOT) in the chat, the same cached summary the portfolio pages show (no new figures). */
export const SWOT_Q = "Summarise my portfolio (SWOT)";
/** Task #628 (the team's UI issues PDF, 8 Dec 2026): a question may run to 1,000 characters (the server takes as many), in a box that grows with it;
 *  the count shows from 800, so nothing is ever cut without a word. */
export const MAX_Q = 1000, COUNT_FROM = 800;
/** Task #628: the start of the server's refusal of an answer that read like advice (ask/service.py WITHDRAWN): drawn as plain text, never with
 *  "Go deeper", and followed by the company's key figures from FinLit's data (listed answers: no written answer used). */
export const WITHDRAWN_START = "This answer was withdrawn because it read like investment advice";
const KEY_FIGURE_QS = ["C.6.Q22", "C.5.Q18"];   // valuation ratios, then ROE / ROCE / ROA over five years
/** Task #628: the conversation follows a new answer only while the reader is within this many pixels of the bottom. */
const NEAR_END = 80;

import { useBackClose } from "../lib/backClose";
import { ASK_CONTEXT, OPEN_AI, answeredContext, askContext, clearAskContext, takePendingQuestion, type AskContext } from "./assistantEvents";
import { AskWorldBlock } from "./world/AskWorld";   // Global Desk Part 20 (task #649): FinLit AI opened about a world story, driver, heat map or links
import { pageForAsk } from "../lib/worldAsk";
import { AiCanCard, FixedReplyNote } from "../p1/ai/AiCard";   // task #621, pack 07: the can / cannot card and the fixed reply's line
import { coTitle, subLine, titleOf } from "../lib/companyLabel";
import { dateFormat } from "../lib/format";
export { OPEN_AI };
/** `ai`: a written answer from FinLit AI (task #211): what it is reading while the words have not come yet, the disclaimer once done, a refusal, or the note
 *  that written answers are part of Silver and Gold (Basic and visitors keep the listed questions: founder, 17 Nov 2026). */
type Msg = { role: "user" | "assistant"; content: string; /** task #827: the plain "cards left" line under an answer card (not an answer itself) */ cardsLeft?: boolean; /** task #565: the "not saved on this device" note of a History click, never kept as an answer */ notKept?: boolean; link?: { to: string; label: string }; actions?: { to: string; label: string }[]; suggest?: Q[]; ai?: { status?: string; /** the qualitative answer shape (24 Dec 2026): the follow-up questions drawn as chips under the latest answer */ followups?: string[]; disclaimer?: string; /** Global Desk Part 20: D5's fixed label on a written answer that read the desk */ label?: string; error?: boolean; plans?: boolean; retry?: string; engine?: AiEngine; /** task #613: the level it was written at */ level?: string;
    /** task #628: the answer was withdrawn as advice (no "Go deeper") */ refusal?: boolean;
    /** task #621 (pack 07): the fixed reply to an advice question, its note and "not counted" line */ fixedNote?: string; fixed?: string };
  /** task #349 PR 3: "since you last asked" for this answer, and the question it answers (re-sent with `fresh` by "Full answer") */
  since?: AskSinceData; sinceQ?: string;
  /** task #349 PR 5: the figures this answer read, with their dates (the server's summary), sent back with it on a follow-up */
  figures?: string;
  /** task #762: each figure of the answer checked against the data it read */
  figureCheck?: FigureCheck;
  /** task #349 PR 4: how the member is linked to the company ("You hold this", "In 2 of your funds" ...), shown on the answer */
  relation?: AskRelationTag[];
  /** task #349 fix C: what a written answer is about (meta.subject); the pinned company's tag, links and related questions only for a company answer */
  subject?: AskSubject;
  /** Global Desk Part 20: a pre-answered story question's label (the impact card's, where it quotes one) */
  tag?: string;
  /** task #779 (D17): charts drawn from the figures this answer's own tools returned, with their source and date */
  charts?: AnswerChart[];
  /** ANSWER-PRESENTATION.md: the checked document of typed blocks; drawn in place of the text once the answer is complete */
  doc?: AnswerDoc;
  /** task #775 (D16): an action FinLit AI proposes, done only when the member presses its button; a clarifying question's one-tap choices */
  action?: AskAction; clarify?: AskClarify };
type View = "home" | "segments" | "topic" | "company" | "chat" | "history" | "saved" | "funds" | "discovery";

let indexPromise: Promise<SearchIndex> | null = null;
/** Companies matching what the user typed (symbol first, then name), from the site's own search index (loaded once). */
async function findCompanies(q: string): Promise<{ symbol: string; name: string }[]> {
  const t = q.trim().toLowerCase();
  if (t.length < 2) return [];
  indexPromise ??= apiGet<SearchIndex>("/api/stocks/search-index").catch((e) => { indexPromise = null; throw e; });
  const idx = await indexPromise;
  const rows = idx.rows.map((r) => ({ symbol: r[0], name: r[1] }));
  const starts = rows.filter((r) => r.symbol.toLowerCase().startsWith(t) || r.name.toLowerCase().startsWith(t));
  const has = rows.filter((r) => !starts.includes(r) && r.name.toLowerCase().includes(t));
  return [...starts, ...has].slice(0, 6);
}

/** Task #349 fix G: the financial year in the company box, short enough to read whole ("FY26 (Apr 2025 to Mar 2026)" was cut before its bracket). */
export const fyLabel = (y: string): string => { const n = Number(y.slice(2)), yy = (v: number) => String((v + 100) % 100).padStart(2, "0"); return `${y} (Apr ’${yy(n - 1)}–Mar ’${yy(n)})`; };

const companyOf = (pathname: string) => { const m = /^\/stocks\/([A-Za-z0-9&.\-]{1,20})\/?$/.exec(pathname); return m ? decodeURIComponent(m[1]).toUpperCase() : null; };

/** Ask FinLit AI. The flow: a general landing, a choice of segment, a company with its question tabs (Q1 to Q4 for results), then answers with related
 *  questions, the company kept in context. Chosen questions answer from written text or the company's own FinLit figures (task #138: no language model); nothing here is advice. */
export function Assistant({ sector, startOpen = false }: { sector?: string | null; startOpen?: boolean } = {}) {
  const win = useRef<HTMLElement>(null);   // the panel itself (the pop-up keeps Tab inside it)
  const [open, setOpen] = useState(startOpen);   // AssistantLauncher mounts it on the first "open" event, which fired before this panel listened
  const [view, setView] = useState<View>("home");
  const [back, setBack] = useState<View>("home");          // where the back arrow goes from the conversation
  const [category, setCategory] = useState<Exclude<CategoryId, "company"> | null>(null);
  const [company, setCompany] = useState<string | null>(null);
  const [tab, setTab] = useState<TabId>("suggested");
  const [pendingTab, setPendingTab] = useState<TabId>("financials");   // the segment chosen before a company was
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const run = useRef<AbortController | null>(null);           // task #349: the written answer being streamed, so Stop can end it
  const thread = useRef(0);                                   // task #349 fix B: bumped by "New chat", so an answer still arriving never lands in the new thread
  const chatId = useRef(newChatId());                         // task #565: the conversation's key in the kept conversations (lib/askChats)
  const focusMsg = useRef<number | null>(null);               // task #565: the question a History click opened, scrolled into view once
  const [streaming, setStreaming] = useState(false);
  const [find, setFind] = useState("");
  const [sgOpen, setSgOpen] = useState(false);              // task #268: the suggestion panel of the box being typed in
  const pickRef = useRef<(i: number) => void>(() => {});
  const [found, setFound] = useState<{ symbol: string; name: string }[]>([]);
  const [findErr, setFindErr] = useState("");
  const [menuOpen, setMenuOpen] = useState(true);
  const [qtr, setQtr] = useState<number | null>(null), [fy, setFy] = useState<string>(() => financialYears()[1]);   // the period chosen in the full window (the latest finished financial year first)
  const [big, setBig] = useState<boolean>(() => { try { const v = localStorage.getItem("finlit-ai-full"); if (v != null) return v === "1"; } catch { /* private window */ } return typeof window !== "undefined" && window.innerWidth >= 1100; });   // the full window: remembered once chosen, and the first choice on a wide screen (task #59)
  const toggleBig = () => setBig((b) => { try { localStorage.setItem("finlit-ai-full", b ? "0" : "1"); } catch { /* private window */ } return !b; });
  // Task #613 (the owner, 7 Dec 2026): the answer level the member picks (Auto lets the question decide), remembered on this device.
  const [depthPref, setDepthPref] = useState<AnswerDepth>(() => { try { const v = localStorage.getItem("finlit-ai-depth"); if (isDepth(v)) return v; } catch { /* private window */ } return "auto"; });
  const pickDepth = (d: AnswerDepth) => { setDepthPref(d); try { localStorage.setItem("finlit-ai-depth", d); } catch { /* private window */ } };
  const end = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLTextAreaElement>(null), topField = useRef<HTMLTextAreaElement>(null);
  // Task #628 (issue 1, 8): the conversation follows a new answer only while the reader is at its end (within NEAR_END px); scrolled up to read,
  // they keep their place and a "New answer" button takes them down. A change of window (full <-> docked) or of size keeps the place too: the end,
  // or the same point of the message that was at the top.
  const body = useRef<HTMLDivElement>(null);
  const stick = useRef(true), anchor = useRef<{ i: number; frac: number } | null>(null);
  const [behind, setBehind] = useState(false);              // new words arrived below while the reader was up
  const seen = useRef({ users: 0, view: "home" as string });
  const [footOpen, setFootOpen] = useState(false);          // task #628: the footer's ⓘ (the full disclaimer, the 180-day note, the renewal date)
  const [pick, setPick] = useState(0);                      // bumps when the input must select XYZ
  const [fundCtx, setFundCtx] = useState<FundCtx>({});   // task #203: the fund or ETF in context for the next fund question   // the question explorer of the full window
  const [recent, setRecent] = useState<string[]>(() => loadRecent()), [saved, setSaved] = useState<string[]>(() => loadSaved());
  const [pinned, setPinned] = useState<string[]>(() => loadPinned()), [names, setNames] = useState<Record<string, string>>(() => loadNames());   // the ⋯ menu on a History chat
  const chatItem = (t: string) => <AskChatItem key={t} text={t} name={names[t]} pinned={pinned.includes(t)} saved={saved.includes(t)} onAsk={() => openChat(t)}
    onPin={() => setPinned((l) => togglePinned(l, t))} onRename={(n) => setNames((x) => renameChat(x, t, n))} onSave={() => setSaved((l) => toggleSaved(l, t))}
    onDelete={() => { forgetQuestion(t); setRecent((l) => removeRecent(l, t)); setPinned((l) => (l.includes(t) ? togglePinned(l, t) : l)); setNames((x) => renameChat(x, t, "")); }} />;
  const loc = useLocation();
  const pageCompany = companyOf(loc.pathname);
  const lender = isLenderSector(sector);

  const [opened, setOpened] = useState(0);                 // task #640: bumps on every "open" event, so a question left with it is asked
  useEffect(() => { const o = () => { setOpen(true); setOpened((n) => n + 1); }; addEventListener(OPEN_AI, o); return () => removeEventListener(OPEN_AI, o); }, []);   // the "Ask FinLit AI" button in the header bar
  // Global Desk Part 20 (task #649, D123): the world subject the panel was opened about (a story, a driver, sector heat, a page's global links), held
  // only while the reader stays on the page they opened it from; a pre-answered question it was opened with is shown at once.
  const [wctx, setWctx] = useState<AskContext | null>(() => askContext());
  useEffect(() => { const f = () => setWctx(askContext()); addEventListener(ASK_CONTEXT, f); return () => removeEventListener(ASK_CONTEXT, f); }, []);
  const worldCtx = wctx && wctx.from === loc.pathname ? wctx : null;
  useEffect(() => () => run.current?.abort(), []);   // task #349: a written answer stops with the panel
  // Task #565: a conversation is kept in this browser once its answer is complete, so a History click can open it as it was
  useEffect(() => { if (!busy) saveChat(chatId.current, msgs as SavedMsg[]); }, [msgs, busy]);
  useEffect(() => {   // the conversation keeps its newest message in view; every other screen opens at its top (task #201: the start screen used to open scrolled down, its top cut off)
    const at = focusMsg.current;
    const users = msgs.filter((m) => m.role === "user").length, was = seen.current;
    // task #628: a question just sent, or the conversation just opened, follows the answer; otherwise only a reader already at the end is moved
    if (users > was.users || (view === "chat" && was.view !== "chat")) { stick.current = true; setBehind(false); }
    seen.current = { users, view };
    if (view === "chat" && at !== null) { focusMsg.current = null; stick.current = false; (body.current?.querySelector(`[data-msg="${at}"]`) as HTMLElement | null)?.scrollIntoView?.({ block: "start" }); return; }
    if (view === "chat") { if (stick.current) end.current?.scrollIntoView?.({ block: "end" }); else if (msgs.length) setBehind(true); }
    else body.current?.scrollTo?.({ top: 0 });
  }, [msgs, view, tab, open, busy, found]);
  /** Task #628: the message at the top of the view and how far into it the reader is, so a resize can put them back at the same point. */
  const onBodyScroll = () => {
    const b = body.current;
    if (!b || view !== "chat") return;
    const near = b.scrollHeight - b.scrollTop - b.clientHeight <= NEAR_END;
    stick.current = near;
    if (near) setBehind(false);
    const top = b.getBoundingClientRect().top;
    const el = [...b.querySelectorAll<HTMLElement>("[data-msg]")].find((x) => x.getBoundingClientRect().bottom > top + 1);
    if (el) { const r = el.getBoundingClientRect(); anchor.current = { i: Number(el.dataset.msg), frac: r.height ? (top - r.top) / r.height : 0 }; }
  };
  const keepPlace = () => {
    const b = body.current;
    if (!b || view !== "chat") return;
    if (stick.current) { b.scrollTop = b.scrollHeight; return; }
    const a = anchor.current, el = a && b.querySelector<HTMLElement>(`[data-msg="${a.i}"]`);
    if (!a || !el) return;
    const r = el.getBoundingClientRect();
    b.scrollTop += r.top - b.getBoundingClientRect().top + a.frac * r.height;
  };
  const keepRef = useRef(keepPlace);
  keepRef.current = keepPlace;
  useLayoutEffect(() => { keepRef.current(); }, [big]);   // task #628 (issue 8): full -> docked keeps the latest answer (or the reader's place)
  useEffect(() => {   // task #628: so does any change of the panel's size (the window, a phone turned, the suggestions opening)
    const b = body.current;
    if (!b || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => keepRef.current());
    ro.observe(b);
    return () => ro.disconnect();
  }, [open]);
  const toEnd = () => { stick.current = true; setBehind(false); const b = body.current; if (b) b.scrollTo?.({ top: b.scrollHeight, behavior: "smooth" }); };
  useEffect(() => {   // task #628 (issue 2): the boxes grow with the question, up to about six lines, then scroll
    for (const el of [field.current, topField.current]) { if (!el) continue; el.style.height = "auto"; if (el.scrollHeight) el.style.height = `${Math.min(el.scrollHeight, 160)}px`; }
  }, [text, view, big]);
  useEffect(() => {   // Esc closes the panel (a dialog must)
    if (!open) return;
    const k = (e: KeyboardEvent) => {
      if (e.key === "Tab" && big && win.current) {   // the pop-up is modal: Tab and Shift+Tab stay inside it (the page behind is dimmed and inert)
        const f = [...win.current.querySelectorAll<HTMLElement>("a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex]:not([tabindex='-1'])")].filter((x) => x.offsetParent !== null);
        if (!f.length) return;
        const first = f[0], last = f[f.length - 1], at = document.activeElement as HTMLElement | null;
        if (e.shiftKey && (at === first || !win.current.contains(at))) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && (at === last || !win.current.contains(at))) { e.preventDefault(); first.focus(); }
        return;
      }
      if (e.key !== "Escape") return; setOpen(false);
    };   // task #660 (GS-8): Esc closes the panel, from the full window too (it only left the full window before; the panel stayed)
    document.addEventListener("keydown", k); return () => document.removeEventListener("keydown", k);
  }, [open, big]);
  useBackClose(open, () => setOpen(false));   // task #660 (GS-8): the phone's Back closes the panel instead of leaving the page
  useEffect(() => {   // task #660 (GS-8): the focus moves into the panel when it opens (the question box; on a touch screen the panel itself, so the
    if (!open) return;  // keyboard does not jump up) and back to the button that opened it when it closes
    const from = document.activeElement as HTMLElement | null;
    const t = window.setTimeout(() => {
      const w = win.current;
      if (!w || w.contains(document.activeElement)) return;
      const touch = typeof matchMedia === "function" && matchMedia("(pointer: coarse)").matches;
      const box = touch ? null : (field.current ?? topField.current);
      if (box && box.offsetParent !== null) box.focus(); else w.focus();
    }, 0);
    return () => { window.clearTimeout(t); if (from && from !== document.body && from.isConnected) from.focus?.(); };
  }, [open]);
  useEffect(() => {   // the page behind a full window does not scroll
    if (!open || !big) return;
    const o = document.body.style.overflow; document.body.style.overflow = "hidden"; return () => { document.body.style.overflow = o; };
  }, [open, big]);
  useEffect(() => {   // a question about two companies lands in the input with XYZ selected, ready to be typed over
    const el = field.current;
    if (!pick || !el) return;
    const at = el.value.indexOf(SECOND);
    el.focus();
    if (at >= 0) el.setSelectionRange(at, at + SECOND.length);
  }, [pick]);
  useEffect(() => {   // on a company page the assistant starts in that company's context; moving to another company page follows it
    if (pageCompany) { setCompany(pageCompany); setView((v) => (v === "home" && !msgs.length ? "company" : v)); setTab("suggested"); }
  }, [pageCompany]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // company search as the user types
    if (view !== "segments") return;
    let live = true;
    const id = setTimeout(() => { findCompanies(find).then((r) => { if (live) { setFound(r); setFindErr(""); } }).catch(() => live && setFindErr("The company list could not be loaded just now. Please try again.")); }, 150);
    return () => { live = false; clearTimeout(id); };
  }, [find, view]);
  const asked = useMemo(() => msgs.filter((m) => m.role === "user").map((m) => m.content), [msgs]);
  const { user, plan, planKey, seesAll } = useAuth();
  const qc = useQueryClient();
  const quota = useAskQuota(open);
  const qd = quota.data;
  // OWN-AI PR0 (22 Dec 2026): FinLit answers a typed question with or without an outside key ("answers"; with none, from its own data), so the
  // question is sent either way; only an older server that says neither keeps the listed questions
  const aiOn = !!(qd?.enabled || qd?.answers);
  const aiPlan = aiOn && (!user || quota.data?.limit === 0);           // a visitor or a Basic member: written answers are part of Silver and Gold
  // Task #621 (rework): a member whose plan has written answers (landing/goliveData.js) is never put in the Free listed-questions mode only because
  // the month's count is still loading or could not be read (a slow or restarting server): their own question goes to the server, which answers an
  // advice question with the fixed reply (never counted) and, with the month used up, says so with the day it renews. Only a count that says
  // written answers are switched off keeps the listed questions.
  const aiPaid = !!user && writtenAnswersInPlan(planKey, seesAll) && (qd?.enabled !== false || !!qd?.answers);
  const aiReady = (aiOn && !!user && (quota.data?.left ?? 0) > 0) || (aiPaid && !(qd && qd.left !== undefined && qd.left <= 0));   // questions left (or not yet known)
  const aiSend = aiReady || aiPaid;                                     // a typed question not listed goes to the server
  // task #827 (FinLit AI E1): with the Console switch on, a visitor's or Free member's own question gets an answer card (no model) before the listed
  // questions are offered; written answers stay on the paid plans
  const openCards = useCardsOpen(open && !aiSend) && !aiSend;
  const remembered = memoryApplies(!!user, plan);                       // task #349 PR 2: the server keeps a Silver or Gold member's questions
  // task #268: the company card of the side panel (the reference's): its price and day change, and its name from the site's search index
  const [coRow, setCoRow] = useState<[number, number | null] | null>(null);    // price and day change, read again each minute while the window is open
  useEffect(() => {
    setCoRow(null);
    if (!company || !open || !big) return;
    let live = true;
    const read = () => apiGet<Quotes>(`/api/search/quotes?symbols=${encodeURIComponent(company)}`).then((d) => {
      const r = d?.rows?.find((x) => x[0] === company);
      if (live) setCoRow(r && typeof r[1] === "number" ? [r[1], typeof r[2] === "number" ? r[2] : null] : null);
    }).catch(() => undefined);
    void read();
    const t = setInterval(read, 60_000);
    return () => { live = false; clearInterval(t); };
  }, [company, open, big]);
  const [coName, setCoName] = useState<string | null>(null);
  useEffect(() => {
    if (!company || !open || !big) { setCoName(null); return; }
    let live = true;
    findCompanies(company).then((r) => { if (live) setCoName(r.find((x) => x.symbol === company)?.name ?? null); }).catch(() => undefined);
    return () => { live = false; };
  }, [company, open, big]);
  // Task #961, fix 3: what fits the company's kind of business; an unfit measure is never suggested, in the lists or in the typing box
  const fit = useFit(company, open);
  const listed = (t: string, n: number, loose = false): Q[] => searchListed(t, company, n + 6, loose).filter((q) => !company || fits(q.text, fit ?? null)).slice(0, n);
  const typed = text.trim().length >= 2 && !text.includes(SECOND) ? listed(text, 5) : [];   // the typing box searches the listed questions
  const sgShow = sgOpen && text.trim().length >= 2 && !text.includes(SECOND);
  const keys = useSuggestKeys(suggestCount(typed), sgShow, (i) => pickRef.current(i), () => setSgOpen(false));   // a hook: before the return below
  // Global Desk Part 20: a pre-answered story question the panel was opened with (from the reading pane or the story page) is shown at once
  const pre = wctx?.answer;
  useEffect(() => {
    if (!pre) return;
    answeredContext(); setBack(view); setView("chat");
    setMsgs((m) => [...m, { role: "user", content: pre.q }, { role: "assistant", content: pre.a, ...(pre.cite ? { link: pre.cite } : {}), ...(pre.label ? { tag: pre.label } : {}) }]);
  }, [pre]);   // eslint-disable-line react-hooks/exhaustive-deps
  // Task #640: a question a page opened the panel with (a doc's Ask on a section) is asked once the panel is open. Above the admin return so the hooks
  // keep their order; `ask` (below) exists by the time an effect runs, and the panel is not drawn on admin pages, so nothing is asked there.
  useEffect(() => { if (!open || loc.pathname.startsWith("/admin")) return; const q = takePendingQuestion(); if (q) void ask(q, "home"); }, [open, opened]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (loc.pathname.startsWith("/admin")) return null;

  const pool: Q[] = category ? categoryQuestions(category) : company ? [...tabQuestions(tab, company, lender, fit), ...tabQuestions("suggested", company, lender, fit)] : [];
  // task #349 fix C: the pinned company's related questions only under an answer about that company (not under an RBI or a sector answer)
  const lastSubject = [...msgs].reverse().find((m) => m.role === "assistant")?.subject;
  const relatedQs = !category && company && !aboutPinned(lastSubject, company) ? [] : related(pool, asked);
  /** Task #349 fix B: a new, empty thread (Home and reopening the panel keep the current one); the earlier questions stay in Chat History. */
  const newChat = () => {
    thread.current += 1;
    run.current?.abort();
    chatId.current = newChatId();   // task #565
    setMsgs([]); setText(""); setSgOpen(false); setBack("home"); setCategory(null);
    setView(company && pageCompany === company ? "company" : "home");
  };

  const goCompany = (sym: string, t: TabId) => { setCompany(sym); setTab(t); setFind(""); setFound([]); setView("company"); };
  /** Task #138 (founder, 14 Nov 2026): no language model. A listed question answers at once: a general one from its written answer, a company one from
   *  that company's own FinLit figures. Anything else typed is matched against the listed questions and the closest ones are offered. */
  /** A question the listed answers do not cover: FinLit AI reads FinLit's own data as this member and the answer streams into the last bubble. */
  const written = async (q: string, before: Msg[], fresh = false, level?: AnswerDepth, clarified = false) => {
    // task #349 PR 5: an answer's "figures read" goes back with it, so a follow-up keeps the figures (and their dates) without reading them again
    const history: AskTurn[] = before.filter((m) => m.content && !m.ai?.error && !m.ai?.plans && !m.suggest)
      .map((m) => ({ role: m.role, content: m.content, ...(m.role === "assistant" && m.figures ? { figures: m.figures } : {}) }));
    while (history.length && history[0].role !== "user") history.shift();
    const pairs: AskTurn[] = [];                                         // only whole question-and-answer pairs, in order
    for (let i = 0; i + 1 < history.length; i++) if (history[i].role === "user" && history[i + 1].role === "assistant") { pairs.push(history[i], history[i + 1]); i++; }
    const mine = thread.current;                                         // task #349 fix B: after "New chat" this answer writes nowhere
    const patch = (f: (m: Msg) => Msg) => { if (thread.current === mine) setMsgs((ms) => { if (!ms.length) return ms; const c = [...ms]; c[c.length - 1] = f(c[c.length - 1]); return c; }); };
    setMsgs((m) => [...m, { role: "assistant", content: "", ai: { status: "Reading FinLit's data" } }]);
    setBusy(true);
    const ctl = new AbortController();
    run.current = ctl; setStreaming(true);
    let words = "", about: AskSubject | null = null, done = false, facts = false;   // task #628: what was written, about what, to follow a refusal with key figures
    try {
      await askAi(q, pairs, company, (e) => {
        if (e.type === "text") words += e.text; else if (e.type === "replace") words = e.text; else if (e.type === "done") { done = true; facts = e.facts === true; }
        if (e.type === "meta") { const s = safeSubject(e.subject); about = s; if (s) patch((m) => ({ ...m, subject: s })); }   // task #349 fix C
        else if (e.type === "status") patch((m) => ({ ...m, ai: { ...m.ai, status: e.text } }));
        // task #349 PR 3: what changed since the member last asked, shown above the words (it arrives before them)
        else if (e.type === "since") { const s = safeSince(e); if (s) patch((m) => ({ ...m, since: s, sinceQ: q })); }
        // task #349 PR 4: the member's own link to the company, as tags on the answer (it arrives right after meta)
        else if (e.type === "relation") { const t = safeRelation(e); if (t.length) patch((m) => (m.subject && m.subject.kind !== "company" ? m : { ...m, relation: t })); }
        else if (e.type === "text") patch((m) => ({ ...m, content: m.content + e.text, ai: { ...m.ai, status: undefined } }));
        // "" clears the words written before FinLit AI read more data (task #349): the bubble goes back to "Reading…"
        else if (e.type === "replace") patch((m) => ({ ...m, content: e.text, ai: { ...m.ai, status: e.text ? undefined : m.ai?.status || "Reading FinLit's data" } }));
        else if (e.type === "done") patch((m) => {
          // task #771: a "done" with no words is never a blank bubble: it says so, and can be asked again
          if (!m.content.trim()) return { ...m, content: EMPTY_ANSWER, ai: { error: true, retry: q } };
          const fbLabel = fallbackLabel(e.fallback), upgrade = e.upgrade === true;
          const pages = pagesFor(m.subject, safePages(e.pages)), figures = safeFigures(e.figures), figureCheck = safeFigureCheck(e.figureCheck), refusal = m.content.startsWith(WITHDRAWN_START) || e.refusal === true;
          const doc = refusal ? null : checkDoc(e.doc).doc;   // a document that fails the contract is not drawn: the text stays, as before
          const followups = refusal ? [] : doc && docFollowups(doc).length ? docFollowups(doc) : safeFollowups(e.followups);   // a document's follow-ups are checked by answerDoc; a request ("Explain … as a beginner.") is a fine one
          const fixed = e.refusal === true ? { fixedNote: typeof e.note === "string" ? e.note.slice(0, 200) : undefined, fixed: typeof e.fixed === "string" ? e.fixed.slice(0, 200) : undefined } : {};
          return { ...m, ai: { disclaimer: disclaimerFor(m.subject, e.disclaimer), engine: engineOf(e.engine), ...(typeof e.label === "string" && e.label ? { label: e.label.slice(0, 60) } : fbLabel ? { label: fbLabel } : {}), ...(upgrade ? { plans: true } : {}), ...(e.level ? { level: e.level } : {}), ...(refusal ? { refusal } : {}), ...(followups.length ? { followups } : {}), ...fixed }, ...(pages.length ? { actions: pages } : {}), ...(figures ? { figures } : {}), ...(figureCheck ? { figureCheck } : {}), ...(doc ? { doc } : {}) };
        });   // task #218: the FinLit pages the answer read; task #349 fix C: by subject
        else if (e.type === "charts") { const c = safeCharts(e); if (c.length) patch((m) => ({ ...m, charts: c })); }   // task #779
        else if (e.type === "action") { const a = safeAction(e); if (a) patch((m) => ({ ...m, action: a })); }      // task #775: a button, never done here
        else if (e.type === "clarify") { const c = safeClarify(e); if (c) patch((m) => ({ ...m, clarify: c })); }
        else if (e.type === "error") patch((m) => ({ ...m, content: m.content ? `${m.content}\n\n${e.text || EMPTY_ANSWER}` : e.text || EMPTY_ANSWER,
          ai: { error: true, ...(canRetry(e.code) ? { retry: q } : {}) } }));   // task #349: an interrupted answer can be asked again; task #771: every error
      }, ctl.signal, undefined, { fresh, depth: level ?? depthPref, page: pageForAsk(worldCtx, loc.pathname), clarified });   // task #614: the page asked from (Part 20: the world subject's page)
      const subj = about as AskSubject | null, sym = subj?.kind === "company" && subj.id ? subj.id : !subj ? company : null;
      if (done && words.startsWith(WITHDRAWN_START) && sym && !facts) void keyFigures(sym, mine);   // task #771: not when the server added the facts
    } catch (err) {
      if (ctl.signal.aborted) patch((m) => ({ ...m, content: m.content ? `${m.content}\n\nYou stopped this answer.` : "You stopped this answer.", ai: { error: true, retry: q } }));
      else {
        const text = err instanceof AskRefused ? err.message : "FinLit AI could not be reached just now. Please try again.";
        const plans = err instanceof AskRefused && err.code === "plan_required";
        // task #771 (gap 8): a refusal or a failed request can be asked again, except a plan the member does not have (that one links the plans)
        patch((m) => ({ ...m, content: text || EMPTY_ANSWER, ai: { error: true, plans, ...(!plans && canRetry(err instanceof AskRefused ? err.code : undefined) ? { retry: q } : {}) } }));
      }
    } finally {
      if (run.current === ctl) { run.current = null; setStreaming(false); }
      setBusy(false);
      void qc.invalidateQueries({ queryKey: ["ask-quota"] });
    }
  };
  /** Task #628 (issue 12): after an answer withdrawn as advice, the company's key figures from FinLit's own data (the listed valuation and returns
   *  answers: no written answer used, nothing advised), so the member still gets the facts to judge for themselves. */
  const keyFigures = async (sym: string, mine: number) => {
    const got = await Promise.all(KEY_FIGURE_QS.map((id) => answerCompany(id, sym).catch(() => null)));
    const parts = got.filter((a): a is Answer => !!a && !!a.text && !/^(?:FinLit (?:has|does) not|[^\n]*could not)/i.test(a.text));
    if (thread.current !== mine || !parts.length) return;
    const text = [`${sym}'s key figures from FinLit's data:`, ...parts.map((a) => a.text)].join("\n");
    setMsgs((m) => [...m, { role: "assistant", content: text, link: { to: `/stocks/${encodeURIComponent(sym)}`, label: `Open the ${sym} company report` } }]);
  };
  /** Task #349: the failed answer at `i` is asked again in its place (its question stays, the bubble is written anew). */
  const retry = (i: number, q: string) => {
    if (busy) return;
    const before = msgs.slice(0, i - 1);
    setMsgs(msgs.slice(0, i));
    void written(q, before);
  };
  /** Task #613: "Go deeper" under an answer: the same question again as a new exchange, at the Detailed level, with the answer so far as context. */
  /** Task #827 (FinLit AI E1): a visitor's or Free member's question answered by an answer card (POST /api/ask/card). True when the reply is shown
   *  (a card, or the server's own note with the closest Learn sections and the listed questions closest to it); false when the cards are not open
   *  or could not be reached, so the listed questions answer as before. */
  /** Task #961, fix 3: a suggested question answered from the company's filings (a bank's four), open to everyone as the other listed questions are. */
  async function filedAnswer(id: string, sym: string): Promise<void> {
    setBusy(true);
    try {
      const a = await askSuggested(sym, id);
      setMsgs((m) => [...m, { role: "assistant", content: a.text, subject: { kind: "company", id: sym }, ai: { disclaimer: a.disclaimer, label: a.label.slice(0, 60) }, actions: safePages(a.pages) }]);
    } catch { setMsgs((m) => [...m, { role: "assistant", content: "This answer could not be put together just now. Please try again, or open the company report.", link: { to: `/stocks/${encodeURIComponent(sym)}`, label: `Open the ${sym} company report` } }]); }
    finally { setBusy(false); }
  }
  async function cardAnswer(q: string): Promise<boolean> {
    setBusy(true);
    try {
      const a = await askCard(q, company);
      const left = cardsLeftLine(a);
      if (a.card) {
        const c = a.card;
        setMsgs((m) => [...m, { role: "assistant", content: c.text, ai: { disclaimer: c.disclaimer, label: c.label.slice(0, 60), ...(safeFollowups(c.followups).length ? { followups: safeFollowups(c.followups) } : {}) }, ...(safePages(c.pages).length ? { actions: safePages(c.pages) } : {}) },
          ...(left ? [{ role: "assistant" as const, content: left, cardsLeft: true }] : [])]);
        return true;
      }
      const close = listed(q, 6, true);
      const pages = safePages(a.pages);
      setMsgs((m) => [...m, { role: "assistant", content: [a.note || "", left].filter(Boolean).join(" ") + (close.length ? " These listed questions are closest to yours:" : ""),
        suggest: close, ...(pages.length ? { actions: pages } : {}), ai: { plans: true } }]);
      return true;
    } catch {
      return false;
    } finally {
      setBusy(false);
    }
  }

  const goDeeper = (q: string) => {
    if (busy || !q) return;
    const before = msgs;
    setMsgs((m) => [...m, { role: "user", content: q }]);
    void written(q, before, true, "deep");
  };
  /** Task #349 PR 3: "Full answer" under "Since you last asked": the same question again, as a new exchange, without the comparison. */
  /** Task #775 (D16): a clarifying question's choice, asked as a new exchange without the asking-back pair (the choice names what was unclear);
   *  "Answer without choosing" asks the question as it was, and the server does not ask back again. */
  const pickClarify = (q: string, skip: boolean) => {
    if (busy) return;
    const last = msgs[msgs.length - 1];
    const before = last?.clarify ? msgs.slice(0, -2) : msgs;
    setMsgs((m) => [...m, { role: "user", content: q }]);
    void written(q, before, false, undefined, skip);
  };
  const fullAnswer = (q: string) => {
    if (busy) return;
    setMsgs((m) => [...m, { role: "user", content: q }]);
    void written(q, [], true);
  };
  const ask = async (q: string, via: View, meta?: Partial<Match>) => {
    if (!q || busy) return;
    setBack(via === "chat" ? back : via); setView("chat"); setText(""); setRecent((r) => pushRecent(r, q));
    const before = msgs;
    setMsgs((m) => [...m, { role: "user", content: q }]);
    const listedAnswer = generalAnswer(q);
    if (listedAnswer) { setMsgs((m) => [...m, { role: "assistant", content: listedAnswer }]); return; }
    // task #775 (D16): "add TCS to my watchlist", "alert me when ...": the server proposes it with a button, on every plan (the site's own route
    // decides when the member presses it); written answers stay on the paid plans
    if (user && !meta?.id && isChatCommand(q)) { await written(q, before); return; }
    const filed = company ? fit?.questions?.find((x) => x.text === q && isFiled(x.id)) : undefined;   // task #961: typed or opened again, the same answer
    const found = meta?.id && meta.sym ? (meta as Match) : filed && company ? { id: filed.id, sym: company } : matchQuestion(q, company);
    if (!found && aiSend) { await written(q, before); return; }
    if (!found && openCards && await cardAnswer(q)) return;
    if (!found && aiPlan) {
      const close = listed(q, 6, true);
      setMsgs((m) => [...m, { role: "assistant", content: `Written answers to your own questions are part of Gold (${aiQuestionsText("gold")} a month) and Platinum (${aiQuestionsText("platinum")} a month). The listed questions answer at once on every plan.` + (close.length ? " These are the closest to yours:" : ""), suggest: close, ai: { plans: true } }]);
      return;
    }
    if (!found) {
      const close = listed(q, 6, true);
      setMsgs((m) => [...m, { role: "assistant", content: close.length ? "FinLit AI answers its listed questions. These are the closest to yours; pick one for its answer:" : `FinLit AI answers its listed questions, and none matches “${q}”. Choose a topic or a company to see them all.`, suggest: close }]);
      return;
    }
    if (isFiled(found.id)) { await filedAnswer(found.id, found.sym); return; }
    setBusy(true);
    try {
      let second = found.second;
      if (found.id === "C.11.Q39" && second) { const hit = (await findCompanies(second).catch(() => []))[0]; second = hit ? hit.symbol : second.toUpperCase(); }
      const a = await answerCompany(found.id, found.sym, { second, quarter: found.quarter, fy: found.fy });
      const sym = encodeURIComponent(found.sym);   // task #201: clear next steps after an answer about a company
      setMsgs((m) => [...m, { role: "assistant", content: a.text, link: a.link, actions: [{ to: `/graphs?c=${sym}`, label: "View in Chart Builder" }, { to: `/compare?c=${sym}`, label: "Compare with peers" }] }]);
    } catch { setMsgs((m) => [...m, { role: "assistant", content: "This answer could not be put together just now. Please try again, or open the company report." }]); }
    finally { setBusy(false); }
  };
  /** A fund question (task #203): asked like any other, answered from FinLit's fund data or written text; the back button returns to the fund questions. */
  const askFund = async (question: string, answer: Promise<Answer>) => {
    if (busy) return;
    setBack("funds"); setView("chat"); setRecent((r) => pushRecent(r, question));
    setMsgs((m) => [...m, { role: "user", content: question }]);
    setBusy(true);
    try { const a = await answer; setMsgs((m) => [...m, { role: "assistant", content: a.text, link: a.link }]); }
    catch { setMsgs((m) => [...m, { role: "assistant", content: "This answer could not be put together just now. Please try again, or open the mutual funds list." , link: { to: "/funds", label: "Open the mutual funds list" } }]); }
    finally { setBusy(false); }
  };
  /** Task #565: a History click opens the saved conversation at that question; it never asks again (a new answer was written and one of
   *  the month's written answers used up). A written answer not saved on this device puts the question in the box and sends nothing.
   *  A listed question (answered at once, on every plan, never counted) is answered again as before. */
  const openChat = (t: string) => {
    const hit = findChat(t);
    const leave = () => { thread.current += 1; run.current?.abort(); setSgOpen(false); setBack("home"); setView("chat"); setRecent((r) => pushRecent(r, t)); };
    if (hit) {
      leave(); chatId.current = hit.chat.id; focusMsg.current = hit.at;
      setText(""); setMsgs(hit.chat.msgs as Msg[]);
      return;
    }
    if (!generalAnswer(t) && !matchQuestion(t, company) && aiOn && !!user) {
      leave(); chatId.current = newChatId();
      setMsgs([{ role: "user", content: t }, { role: "assistant", content: NOT_KEPT, notKept: true }]); setText(t);
      return;
    }
    void ask(t, "home");
  };
  const tapQ = (q: Q) => {
    if (q.needsSecondCompany) { setText(q.text); setPick((n) => n + 1); return; }   // the second company is the user's to name: nothing is sent yet
    void ask(q.text, view, company && isFiled(q.id) ? { id: q.id, sym: company } : company && /^C\./.test(q.id) && q.text.toUpperCase().includes(company) ? { id: q.id, sym: company } : undefined);
  };
  const askPage = (q: string, a: string, link?: { to: string; label: string }, tag?: string) => { setBack(view); setView("chat"); setMsgs((m) => [...m, { role: "user", content: q }, { role: "assistant", content: a, ...(link ? { link } : {}), ...(tag ? { tag } : {}) }]); };
  const worldBlock = worldCtx && <AskWorldBlock ctx={worldCtx} onAnswer={(x) => askPage(x.q, x.a, x.cite, x.label)} onAsk={(q) => void ask(q, "home")}
    onLeave={() => { clearAskContext(); }} />;
  const goBack = () => {
    if (view === "chat") { setView(back); return; }
    if (view === "company") { setView(pageCompany ? "home" : "segments"); return; }
    setView("home");
  };
  // task #628: the footer's disclaimer is the latest answer's own (a written answer's from the server, a listed answer's from its text), once
  /** The qualitative answer shape: follow-up chips stand under the latest answer only (a card's "cards left" line is not an answer). */
  const lastAnswer = msgs.reduce((n, m, k) => (m.role === "assistant" && !m.cardsLeft ? k : n), -1);
  const lastBot = view === "chat" ? [...msgs].reverse().find((m) => m.role === "assistant" && !m.ai?.status && m.content && !m.cardsLeft) : undefined;
  // (issue 12: a refusal describes no company, so it keeps the general line, not the company one)
  const footDisc = [...new Set((lastBot && !lastBot.ai?.refusal ? lastBot.ai?.disclaimer || disclaimerOf(lastBot.content) : "").split(/(?<=\.)\s+/).filter(Boolean))].join(" ")
    || "General information, not investment advice.";
  const footShort = /Information only, not investment advice\.$/.test(footDisc) ? "Information only, not investment advice." : footDisc;
  const quotaOn = aiOn && !!user && !!qd && (qd.limit ?? 0) > 0;
  const renews = qd?.resets ? `; they renew on ${dateFormat({ day: "numeric", month: "short" }).format(new Date(qd.resets))}` : "";
  const pageFaq = faqForPath(loc.pathname);
  const sub = view === "company" || (view === "chat" && company) ? company : null;
  const row = (q: Q) => <li key={q.id}><button type="button" className="aif-q" onClick={() => tapQ(q)} title={q.needsSecondCompany ? `Replace ${SECOND} with the second company, then send` : undefined}><Icon name="chat" /><span>{q.text}</span><Icon name="arrow" /></button></li>;
  // the box: a few search words ask their best listed question; a sentence that matches none exactly is offered the closest listed ones
  // with written answers on, a sentence that is not a listed question goes to FinLit AI as typed; without them, its closest listed question is asked
  const sendNow = () => { const t = text.trim(); if (!t) return; setSgOpen(false); const top = listed(t, 1)[0]; void ask(generalAnswer(t) || matchQuestion(t, company) || aiSend || aiPlan || (!!user && isChatCommand(t)) || !top ? t : top.text, view === "chat" ? back : view); };
  const send = (e: React.FormEvent) => { e.preventDefault(); sendNow(); };
  // task #268: the suggestions show beside the box being typed in (above the bottom box, under the start screen's): the listed questions, then the words as typed
  pickRef.current = (i: number) => { setSgOpen(false); if (i < typed.length) tapQ(typed[i]); else sendNow(); };
  // task #628 (issue 2): the boxes are text areas that grow; Enter asks, Shift+Enter starts a new line, the arrow keys still move through the suggestions
  const onBoxKey = (e: ReactKeyboardEvent<HTMLTextAreaElement>) => {
    keys.onKeyDown(e);
    if (e.defaultPrevented || e.key !== "Enter" || e.shiftKey || e.nativeEvent.isComposing) return;
    e.preventDefault();
    if (!busy) sendNow();
  };
  const comboProps = (listId: string) => ({ role: "combobox" as const, "aria-autocomplete": "list" as const, "aria-expanded": sgShow, "aria-controls": sgShow ? listId : undefined,
    "aria-activedescendant": sgShow && keys.active >= 0 ? `${listId}-${keys.active}` : undefined, onKeyDown: onBoxKey, rows: 1, maxLength: MAX_Q,
    onFocus: () => setSgOpen(true), onBlur: () => setSgOpen(false) });
  /** Task #628: how much of the 1,000 characters is used, once a question is long (never a silent cut). */
  const counter = text.length >= COUNT_FROM ? <span className={"aif-count" + (text.length >= MAX_Q ? " full" : "")} role="status" aria-live="polite">
    {text.length >= MAX_Q ? `${MAX_Q} of ${MAX_Q} characters: the limit` : `${text.length} / ${MAX_Q}`}</span> : null;
  const suggest = (listId: string, place: "up" | "down") => sgShow && <AskSuggest id={listId} text={text} qs={typed} company={company} aiReady={aiReady} aiPlan={aiPlan} left={qd?.left ?? null}
    active={keys.active} place={place} onPick={(q) => { setSgOpen(false); tapQ(q); }} onAsk={sendNow} />;
  /** Task #201: the start screen's search, above the cards: ask anything at once, with a few things to try. On the start screen it is the one box (the box at the
   *  bottom is hidden there), and the listed questions that match show under it. */
  // task #349 PR 5: a Silver or Gold member with written answers on is offered "what's new" in their own holdings and watchlists first
  const TRY: { label: string; go: () => void }[] = [
    ...(aiReady ? [{ label: WHATS_NEW_Q, go: () => void ask(WHATS_NEW_Q, "home") }, { label: SWOT_Q, go: () => void ask(SWOT_Q, "home") }] : []),
    { label: "Reliance financials", go: () => goCompany("RELIANCE", "financials") },
    { label: "P/E ratio", go: () => void ask("What is P/E and how is it used?", "home") },
    { label: "Sector outlook", go: () => void ask(MARKET_QUESTIONS[3].text, "home") },
    { label: "Red flags", go: () => void ask("What are the key red flags in the financials?", "home") },
  ];
  const askBox = (
    <div className="aif-askw">
      <form className="aif-ask" onSubmit={send} role="search">
        <Icon name="search" />
        <textarea ref={topField} className="aif-in" value={text} onChange={(e) => { setText(e.target.value); setSgOpen(true); }} aria-label="Ask FinLit AI anything"
          placeholder={onTouch() ? "Ask about a company or fund…" : "Ask anything about a company, sector or investment concept…"} autoComplete="off" {...comboProps("aif-sg-top")} />
        {counter}
        <kbd className="aif-enter" aria-hidden="true">Enter</kbd>
        <button disabled={busy || !text.trim()} aria-label="Ask"><Icon name="arrow" /></button>
      </form>
      {suggest("aif-sg-top", "down")}
      {remembered && <AskMemoryNotice onLeave={() => setOpen(false)} />}
      <p className="aif-try"><span>Try asking</span>{TRY.map((t) => <button key={t.label} type="button" onClick={t.go}>{t.label}</button>)}</p>
    </div>);
  // task #268: the five themes are the five cards (Mutual funds & ETFs is the fifth, no longer under "More"); Discovery stays here
  const moreThemes = <p className="aif-more"><span>Also</span><button type="button" onClick={() => setView("discovery")}><Icon name="globe" />Discovery</button></p>;

  return (
    <>
      {open && big && <div className="aif-scrim" aria-hidden="true" onClick={() => setOpen(false)} />}{/* the founder, 25 Nov 2026: a pop-up over the page, not the whole page */}
      {open && (
        <section className={"ai aif" + (big ? " full" : "") + (big && !menuOpen ? " nomenu" : "")} ref={win} tabIndex={-1} role="dialog" aria-modal={big || undefined} aria-label="FinLit AI assistant">
          {big && !menuOpen && <button type="button" className="aif-unfold" onClick={() => setMenuOpen(true)} aria-label="Show the menu" title="Show the menu"><Icon name="bars" /></button>}
          {big && menuOpen && <aside className="aif-side" aria-label="FinLit AI menu">
            <div className="aif-brand"><Icon name="bars" /><b>FinLit</b><span>AI</span><button type="button" className="aif-fold" onClick={() => setMenuOpen(false)} aria-label="Hide the menu" title="Hide the menu"><Icon name="bars" /></button></div>
            <nav aria-label="FinLit AI sections">
              <button type="button" className="aif-nav-new" onClick={newChat} disabled={!msgs.length} title={msgs.length ? "Start a new chat (earlier questions stay in Chat History)" : "This chat is empty"}><Icon name="pencil" />New chat</button>
              <button type="button" className={view === "home" ? "on" : ""} aria-current={view === "home" ? "page" : undefined} onClick={() => setView("home")}><Icon name="home" />Home</button>
              <button type="button" className={view === "history" ? "on" : ""} aria-current={view === "history" ? "page" : undefined} onClick={() => setView("history")}><Icon name="refresh" />Chat History</button>
              <button type="button" className={view === "saved" ? "on" : ""} aria-current={view === "saved" ? "page" : undefined} onClick={() => setView("saved")}><Icon name="star" />Saved Questions</button>
              <button type="button" className={view === "discovery" ? "on" : ""} aria-current={view === "discovery" ? "page" : undefined} onClick={() => setView("discovery")}><Icon name="globe" />Discovery</button>
            </nav>
            {company && <div className="aif-sco" aria-label={`In context: ${company}`}>
              <div className="aif-sco-h"><span><b>{company}</b>{coName && <small>{coName}</small>}</span>
                <button type="button" className="aif-sco-x" onClick={() => { setCompany(null); if (view === "company") setView("home"); }} aria-label={`Stop asking about ${company}`} title="Clear the company">×</button></div>
              {coRow && <p className="aif-sco-p"><span>₹{coRow[0].toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
                {coRow[1] != null && <em className={coRow[1] >= 0 ? "up" : "dn"}>{coRow[1] >= 0 ? "+" : "−"}{Math.abs(coRow[1]).toFixed(2)}%</em>}</p>}
              <button type="button" className="aif-sco-c" onClick={() => { setCompany(null); setView("segments"); }}>Change company</button>
            </div>}
            <p className="aif-sl"><Icon name="refresh" /> History</p>
            {recent.length || pinned.length ? <ul className="aif-hist" aria-label="Your recent questions">{sideList(recent, pinned).map(({ text: t }) => chatItem(t))}</ul>
              : <p className="aif-hist-none">Nothing yet. Ask a question and it collects here.</p>}
            {/* task #349 fix E: the side list shows the newest 5; every earlier question is one tap away in Chat History, never gone */}
            {(recent.length > 5 || remembered) && <button type="button" className="aif-va" onClick={() => setView("history")}>All your questions <Icon name="arrow" /></button>}
            <p className="aif-sl"><Icon name="spark" /> Popular Questions</p>
            <ul className="aif-pop">{SHOWN_STARTERS.slice(0, 4).map((x) => <li key={x.q}><button type="button" title={x.q} onClick={() => void ask(x.q, "home")}><Icon name="chat" /><span>{x.q}</span></button></li>)}</ul>
            <button type="button" className="aif-va" onClick={() => setView("home")}>View all <Icon name="arrow" /></button>
            {/* task #628 (issue 11): the meter and the plan card are pinned to the menu's bottom edge, whole, however long the lists above */}
            <div className="aif-side-ft">
            {aiOn && user && qd && (qd.limit ?? 0) > 0 && <div className={"aif-quota" + ((qd.left ?? 0) <= Math.max(3, Math.round((qd.limit ?? 0) / 10)) ? " low" : "")} aria-label="FinLit AI questions left this month">
              <span>Questions left <b>{qd.left} of {qd.limit}</b></span>
              {qd.summary && <small>Prism card summaries are counted apart ({qd.summary.limit} a month)</small>}
              <i aria-hidden="true"><i style={{ width: `${Math.max(0, Math.min(100, Math.round(((qd.left ?? 0) / (qd.limit || 1)) * 100)))}%` }} /></i>
              {qd.resets && <small>Renews on {dateFormat({ day: "numeric", month: "short" }).format(new Date(qd.resets))}</small>}</div>}
            {plan !== "gold" && <Link className="aif-pro" to="/plans" onClick={() => setOpen(false)}><Icon name="lock" /><span><b>FinLit AI <em>Pro</em></b><small>Deeper analysis · More questions</small></span><Icon name="arrow" /></Link>}
            </div>
          </aside>}
          <header className={big ? "aif-hd" : undefined}>
            {view !== "home" && <button type="button" className="aif-back" onClick={goBack} aria-label="Back"><Icon name="arrow" /></button>}
            {/* task #628 (issue 8): no tagline under the name in the small panel (it was cut to "Your investing & m…"); a company in context still shows */}
            <div className="aif-title"><b>FinLit AI</b>{sub && <span>{sub}</span>}</div>
            {company && view !== "home" && <button type="button" className="aif-change" onClick={() => { setCompany(null); setView("segments"); }}>Change company</button>}
            {msgs.length > 0 && <button type="button" className="aif-new" onClick={newChat} aria-label="New chat" title="Start a new chat (earlier questions stay in Chat History)"><Icon name="pencil" /><span className="aif-new-l">New chat</span></button>}
            {view !== "history" && <AskHistoryButton onOpen={() => setView("history")} />}
            <button type="button" className="aif-full" onClick={toggleBig} aria-pressed={big} aria-label={big ? "Back to the small window" : "Open in a full window"} title={big ? "Back to the small window" : "Full window"}><Icon name={big ? "collapse" : "expand"} size={16} /></button>
            {big && <Link className="aif-help" to="/faq" onClick={() => setOpen(false)} aria-label="Help and frequently asked questions" title="Help"><Icon name="info" /></Link>}
            <button type="button" onClick={() => setOpen(false)} aria-label="Close">×</button>
          </header>
          {/* task #321: the full window's start screen sits in the middle of the window (aif-homebody), not stuck to the top over empty space */}
          <div ref={body} onScroll={onBodyScroll} className={"ai-body" + (view === "home" && big ? " aif-homebody" : "")}>
            {view === "home" && big && <>
              <div className="aif-hero"><svg className="aif-bot" viewBox="0 0 120 110" width="132" height="120" aria-hidden="true">
                <defs><radialGradient id="aifbg" cx="50%" cy="55%" r="60%"><stop offset="0" stopColor="currentColor" stopOpacity=".35" /><stop offset="1" stopColor="currentColor" stopOpacity="0" /></radialGradient>
                  <linearGradient id="aifbh" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="currentColor" stopOpacity=".28" /><stop offset="1" stopColor="currentColor" stopOpacity=".06" /></linearGradient></defs>
                <ellipse cx="60" cy="62" rx="58" ry="44" fill="url(#aifbg)" />
                <line x1="60" y1="8" x2="60" y2="22" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" /><circle cx="60" cy="8" r="4.5" fill="currentColor" />
                <rect x="22" y="22" width="76" height="62" rx="26" fill="url(#aifbh)" stroke="currentColor" strokeWidth="3.5" />
                <rect x="32" y="35" width="56" height="36" rx="18" fill="#04120c" fillOpacity=".75" />
                <circle cx="48" cy="53" r="6.5" fill="currentColor" /><circle cx="72" cy="53" r="6.5" fill="currentColor" />
                <rect x="14" y="44" width="8" height="18" rx="4" fill="currentColor" fillOpacity=".7" /><rect x="98" y="44" width="8" height="18" rx="4" fill="currentColor" fillOpacity=".7" /></svg>
                <h2>Hi, I’m <em>FinLit AI</em></h2><p>Your investing &amp; market research assistant</p></div>
              <AiCanCard />{/* task #621, pack 07: under the greeting, above the ask box (p1_ai_card) */}
              {askBox}
              {/* task #305: the four questions about this page come right under the ask box, so they show without scrolling */}
              {worldBlock}
              {pageFaq && <section className="aif-pq" aria-label="Questions about this page"><p className="aif-label">Questions about this page</p><ul className="aif-qs" aria-label={`Questions about ${pageFaq.title}`}>
                {pageFaq.items.slice(0, 4).map((it) => <li key={it.q}><button type="button" className="aif-q" onClick={() => askPage(it.q, it.a)}><Icon name="chat" /><span>{it.q}</span><Icon name="arrow" /></button></li>)}</ul></section>}
              <ul className="aif-cats five" aria-label="What would you like to explore?">
                {CATEGORIES.map((c) => (
                  <li key={c.id}><button type="button" className={"aif-cat aif-c-" + c.id} onClick={() => { if (c.id === "company") { if (company) setView("company"); else setView("segments"); } else { setCategory(c.id); setView("topic"); } }}>
                    <Icon name={c.icon} /><b>{c.title}</b><small>{c.sub}</small><i className="aif-go" aria-hidden="true"><Icon name="arrow" /></i></button></li>))}
                <li><button type="button" className="aif-cat aif-c-funds" onClick={() => setView("funds")}><Icon name={FUNDS_CARD.icon} /><b>{FUNDS_CARD.title}</b><small>{FUNDS_CARD.sub}</small><i className="aif-go" aria-hidden="true"><Icon name="arrow" /></i></button></li>
              </ul>
              {moreThemes}
            </>}
            {view === "home" && !big && <>
              <div className="bub bot aif-hi"><b>Hi, I'm FinLit AI</b><span>How can I help you today?</span></div>
              <AiCanCard narrow />{/* task #621, pack 07 */}
              {askBox}
              {/* task #305: the four questions about this page come right under the ask box, so they show without scrolling */}
              {worldBlock}
              {pageFaq && <section className="aif-pq" aria-label="Questions about this page"><p className="aif-label">Questions about this page</p><ul className="aif-qs" aria-label={`Questions about ${pageFaq.title}`}>
                {pageFaq.items.slice(0, 4).map((it) => <li key={it.q}><button type="button" className="aif-q" onClick={() => askPage(it.q, it.a)}><Icon name="chat" /><span>{it.q}</span><Icon name="arrow" /></button></li>)}</ul></section>}
              <ul className="aif-cats five" aria-label="What would you like to explore?">
                {CATEGORIES.map((c) => (
                  <li key={c.id}><button type="button" className="aif-cat" onClick={() => { if (c.id === "company") { if (company) setView("company"); else setView("segments"); } else { setCategory(c.id); setView("topic"); } }}>
                    <Icon name={c.icon} /><b>{c.title}</b><small>{c.sub}</small></button></li>))}
                <li><button type="button" className="aif-cat" onClick={() => setView("funds")}><Icon name={FUNDS_CARD.icon} /><b>{FUNDS_CARD.title}</b><small>{FUNDS_CARD.sub}</small></button></li>
              </ul>
              {moreThemes}
            </>}

            {view === "history" && <AskHistoryView server={remembered} recent={recent} onAsk={(t) => openChat(t)} onClearLocal={() => { clearChats(); setRecent(clearRecent()); }} onLeave={() => setOpen(false)}
              item={chatItem} order={sideList(recent, pinned, 50).map((x) => x.text)} />}
            {view === "saved" && <>
              <div className="aif-h"><h2>Saved Questions</h2><p>Questions you starred, kept in this browser only.</p></div>
              {saved.length ? <ul className="aif-qs" aria-label="Saved questions">{saved.map((t) => <li key={t} className="aif-sv"><button type="button" className="aif-q" onClick={() => void ask(t, "home")}><Icon name="star" /><span>{t}</span><Icon name="arrow" /></button><button type="button" className="aif-unsave" aria-label={`Remove from saved: ${t}`} onClick={() => setSaved((l) => toggleSaved(l, t))}>×</button></li>)}</ul>
                : <p className="aif-none">Nothing saved yet. Use the star beside an answer’s question to keep it here.</p>}
            </>}

            {view === "segments" && <>
              <div className="aif-h"><h2>{big ? "What do you want to understand?" : "Explore a company"}</h2><p>{big ? "FinLit AI answers from a company's reported figures, filings and prices." : "Get insights on financials, performance, risks and more."}</p></div>
              {big && <ol className="aif-steps" aria-label="How it works">
                <li className={company ? "done" : ""}><i>1</i><span><b>Pick a company</b><small>Search below for Reliance, TCS or any listed stock</small></span></li>
                <li><i>2</i><span><b>Choose the period</b><small>Set the quarter and financial year in the company box once a company is chosen</small></span></li>
                <li><i>3</i><span><b>Pick a question</b><small>Choose from the listed questions, or search them below</small></span></li>
              </ol>}
              <ul className="aif-segs" aria-label="Choose a segment">
                {SEGMENTS.map((s) => (
                  <li key={s.id}><button type="button" className={"aif-seg" + (pendingTab === s.id ? " on" : "")} aria-pressed={pendingTab === s.id} onClick={() => { setPendingTab(s.id); if (company) goCompany(company, s.id); }}>
                    <Icon name={s.icon} /><span><b>{s.title}</b><small>{s.sub}</small></span><Icon name="arrow" /></button></li>))}
              </ul>
              {!company && <div className="aif-find">
                <label htmlFor="aif-find">Which company?</label>
                <input id="aif-find" type="search" value={find} onChange={(e) => setFind(e.target.value)} placeholder="Search a company (e.g. Reliance, TCS)" autoComplete="off" />
                {findErr && <p className="aif-err" role="status">{findErr}</p>}
                {found.length > 0 && <ul className="aif-found" aria-label="Matching companies">{found.map((c) => <li key={c.symbol}><button type="button" onClick={() => goCompany(c.symbol, pendingTab)}><b title={coTitle(c)}>{titleOf(c)}</b><span>{subLine(c, c.name)}</span></button></li>)}</ul>}
                {!found.length && find.trim().length >= 2 && !findErr && <p className="aif-none">No company matches “{find.trim()}”.</p>}
                {!find.trim() && <><p className="aif-label">Or choose from popular companies</p>
                  <ul className="aif-pops" aria-label="Popular companies">{QUICK_PICKS.map((c) => <li key={c.symbol}><button type="button" onClick={() => goCompany(c.symbol, pendingTab)}><CoLogo symbol={c.symbol} name={c.name} size={28} inline /><span>{c.name}</span></button></li>)}</ul></>}
              </div>}
            </>}

            {view === "topic" && category && <>
              <div className="aif-h"><h2>{CATEGORIES.find((c) => c.id === category)!.title}</h2><p>{CATEGORIES.find((c) => c.id === category)!.sub}</p></div>
              <ul className="aif-qs" aria-label="Questions you can ask">{categoryQuestions(category).map((q) => row(q))}</ul>
            </>}

            {view === "funds" && <>
              <div className="aif-h"><h2>{FUNDS_CARD.title}</h2><p>Questions on mutual funds and ETFs, answered from AMFI's and the NSE's figures on FinLit. Pick a segment, or search.</p></div>
              <Suspense fallback={<p className="aif-none" role="status">Loading…</p>}><AskFunds ctx={fundCtx} setCtx={setFundCtx} onAnswer={(q, a) => void askFund(q, a)} /></Suspense>
            </>}

            {view === "discovery" && <>
              <div className="aif-h"><h2>Discovery</h2><p>Themes from companies' own investor presentations: AI, defence, solar, batteries, data centres, EVs, nuclear, drones and more. <Link to="/discover" onClick={() => setOpen(false)}>Open the full page</Link></p></div>
              <Suspense fallback={<p className="aif-none" role="status">Loading…</p>}><AskDiscovery onLeave={() => setOpen(false)} /></Suspense>
            </>}

            {view === "company" && company && big && <div className="aif-ctx">
              <aside className="aif-cp" aria-label="This company and the period">
                <div className="aif-cpc"><span className="aif-logo" aria-hidden="true">{company.slice(0, 2)}</span><div><b>{company}</b><small>In context for every question</small></div>
                  <button type="button" className="aif-change" onClick={() => { setCompany(null); setQtr(null); setView("segments"); }}>Change</button></div>
                <p className="aif-label">Quarter</p>
                <div className="aif-qchips" role="group" aria-label="Quarter of the financial year">
                  {QUARTERS.map((q) => <button key={q.n} type="button" className={qtr === q.n ? "on" : ""} aria-pressed={qtr === q.n} onClick={() => setQtr(qtr === q.n ? null : q.n)}><b>Q{q.n}</b><small>{q.months}</small></button>)}
                </div>
                <label className="aif-label" htmlFor="aif-fy">Financial year</label>
                <select id="aif-fy" value={fy} onChange={(e) => setFy(e.target.value)}>{financialYears().map((y) => <option key={y} value={y} title={`${y}: April ${2000 + Number(y.slice(2)) - 1} to March ${2000 + Number(y.slice(2))}`}>{fyLabel(y)}</option>)}</select>
                <button type="button" className="btn primary aif-askq" disabled={qtr == null || busy} onClick={() => { const q = QUARTERS.find((x) => x.n === qtr); if (q) void ask(quarterQuestion(company, q, fy), "company", { id: "quarter", sym: company, quarter: q.n, fy }); }}>{qtr == null ? "Choose a quarter to ask" : `Ask about Q${qtr} ${fy}`}</button>
                <button type="button" className="aif-qtrend" onClick={() => void ask(quarterTrendQuestion(company), "company", { id: "quarter-trend", sym: company })}>Compare Q1 to Q4 over two years <Icon name="arrow" /></button>
                <p className="aif-note">Answers are general information drawn from the company's reported figures, filings and prices. They are not investment advice.</p>
              </aside>
              <div className="aif-cm">
                <div className="aif-h"><h2>What do you want to understand about {company}?</h2><p>Pick a group, then one of the questions. Or search them below.</p></div>
                <ol className="aif-steps" aria-label="How it works">
                  <li className="done"><i>1</i><span><b>Company</b><small>{company} is chosen</small></span></li>
                  <li className={qtr != null ? "done" : ""}><i>2</i><span><b>Period (optional)</b><small>Set the quarter and year in the company box</small></span></li>
                  <li><i>3</i><span><b>Question</b><small>Choose below, or search them</small></span></li>
                </ol>
                <div className="aif-tabs" role="tablist" aria-label="Question groups">
                  {TABS.map((t) => <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} className={tab === t.id ? "on" : ""} onClick={() => setTab(t.id)}>{t.label}</button>)}
                </div>
                <ul className="aif-qs" role="tabpanel" aria-busy={fit === undefined} aria-label={TABS.find((t) => t.id === tab)!.label}>{fit === undefined ? null : tabQuestions(tab, company, lender, fit).slice(0, 10).map((q) => row(q))}</ul>
              </div>
            </div>}
            {view === "company" && company && !big && <>
              <div className="aif-co"><span className="aif-logo" aria-hidden="true">{company.slice(0, 2)}</span><div><b>{company}</b><small>Questions about this company</small></div></div>
              <div className="aif-tabs" role="tablist" aria-label="Question groups">
                {TABS.map((t) => <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} className={tab === t.id ? "on" : ""} onClick={() => setTab(t.id)}>{t.label}</button>)}
              </div>
              <div role="tabpanel" aria-label={TABS.find((t) => t.id === tab)!.label}>
                {tab === "financials" && <div className="aif-qtr">
                  <p className="aif-label">Results by quarter</p>
                  <div className="aif-qchips" role="group" aria-label="Ask about a quarter of the financial year">
                    {QUARTERS.map((q) => <button key={q.n} type="button" onClick={() => void ask(quarterQuestion(company, q), "company", { id: "quarter", sym: company, quarter: q.n })}><b>Q{q.n}</b><small>{q.months}</small></button>)}
                  </div>
                  <button type="button" className="aif-qtrend" onClick={() => void ask(quarterTrendQuestion(company), "company", { id: "quarter-trend", sym: company })}>Compare Q1 to Q4 over two years <Icon name="arrow" /></button>
                </div>}
                <ul className="aif-qs" aria-busy={fit === undefined} aria-label="Questions about this company">{fit === undefined ? null : tabQuestions(tab, company, lender, fit).map((q) => row(q))}</ul>
              </div>
            </>}

            {view === "chat" && <>
              {msgs.map((m, i) => <div key={i} data-msg={i} className={"bub " + (m.role === "user" ? "me" : "bot") + (m.ai?.error ? " aif-bub-err" : "") + (big && m.role === "assistant" ? " aif-lab" : "")} style={m.role === "user" ? { whiteSpace: "pre-wrap" } : undefined} aria-busy={!!m.ai?.status || undefined}>{m.relation && <AskRelation tags={m.relation} signedIn={!!user} />}{m.since &&<AskSince data={m.since} busy={busy} onFull={m.sinceQ ? () => fullAnswer(m.sinceQ!) : undefined} onLeave={() => { if (!big) setOpen(false); }} />}{m.ai?.status && !m.content ? <span className="aif-reading" role="status"><i />{m.ai.status}…</span> : m.role === "assistant" ? (m.doc && !(streaming && i === msgs.length - 1) ? <AnswerDocView doc={m.doc} detailed={depthPref === "deep"} onDetailed={() => pickDepth("deep")} /> : <AnswerText text={m.content} streaming={streaming && i === msgs.length - 1 && !!m.ai} />) : <>{m.content}<span role="button" tabIndex={0} className={"aif-save" + (saved.includes(m.content) ? " on" : "")} aria-pressed={saved.includes(m.content)} aria-label={saved.includes(m.content) ? "Remove this question from saved" : "Save this question"} title={saved.includes(m.content) ? "Saved" : "Save this question"} onClick={() => setSaved((l) => toggleSaved(l, m.content))} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setSaved((l) => toggleSaved(l, m.content)); } }}><Icon name="star" /></span></>}{/* the save star: inline, a word joiner before it (drawn by the styles, so the question's text stays its own), so it stays beside the last word */}
                {/* task #628 (issue 3): the disclaimer stands once, in the footer under the box (by what the latest answer is about), not in every bubble */}
                {m.role === "assistant" && m.ai && !m.ai.status && !m.ai.error && m.content && !(streaming && i === msgs.length - 1) && (() => {
                  const q = msgs.slice(0, i).reverse().find((x) => x.role === "user")?.content ?? "";   // task #366: copy and rate this answer
                  return <>{m.figureCheck && !m.ai.refusal && <AskFigureCheck check={m.figureCheck} onLeave={() => { if (!big) setOpen(false); }} />}
                    {!m.ai.refusal && !m.doc && <AnswerWords text={m.content} question={q} />}{/* task #819 (D8): the words this answer uses, from FinLit's Glossary */}
                    {m.ai.level && m.ai.level !== "deep" && !m.ai.refusal && !busy && <p className="aif-deeper"><button type="button" onClick={() => goDeeper(q)}
                    title="Ask the same question again for a full analysis (uses one written answer)">Go deeper <Icon name="arrow" /></button></p>}
                    <AiFeedback surface="ask" refKey={askRef(company, q)} text={m.content} question={q} engine={m.ai.engine} reasons /></>; })()}
                {m.ai?.refusal && (m.ai.fixedNote || m.ai.fixed) && <FixedReplyNote note={m.ai.fixedNote} fixed={m.ai.fixed} />}
                {m.role === "assistant" && (m.tag || (m.ai?.label && !m.ai.status && !m.ai.error)) && <p className="wak-tag">{m.tag || m.ai?.label}</p>}{/* Global Desk Part 20: D5's fixed label */}
                {m.ai?.retry && i === msgs.length - 1 && !busy && <p className="aif-retry"><Button size="sm" onClick={() => retry(i, m.ai!.retry!)}>Ask again</Button></p>}
                {m.ai?.plans && <Link className="aif-ans-link" to="/plans" onClick={() => { if (!big) setOpen(false); }}>See the plans <Icon name="arrow" /></Link>}
                {m.link && <Link className="aif-ans-link" to={m.link.to} onClick={() => { if (!big) setOpen(false); }}>{m.link.label} <Icon name="arrow" /></Link>}
                {!m.doc?.blocks.some((b) => b.kind === "chart") && m.charts?.map((c) => <AskChart key={c.id} chart={c} onLeave={() => { if (!big) setOpen(false); }} />)}
                {!!m.charts?.length && <ProviderPageNote />}{/* task #923: charts read stored company figures */}
                {m.action && <AskActionCard action={m.action} synced={!!user && RANK[plan] >= RANK.silver} screensMax={limitsFor(plan)?.screens ?? 3} onLeave={() => { if (!big) setOpen(false); }} />}
                {m.clarify && <AskClarifyChips clarify={m.clarify} busy={busy} onPick={pickClarify} />}
                {!!m.ai?.followups?.length && i === lastAnswer && <AskFollowups qs={m.ai.followups} busy={busy} onPick={(q) => void ask(q, view === "chat" ? back : view)} />}
                {m.actions && <p className="aif-acts">{m.ai && <span className="aif-acts-l">Read on FinLit</span>}{m.actions.map((a) => <Link key={a.to} to={a.to} onClick={() => { if (!big) setOpen(false); }}>{a.label} <Icon name="arrow" /></Link>)}</p>}
                {m.suggest && m.suggest.length > 0 && <ul className="aif-qs aif-sugq" aria-label="Closest listed questions">{m.suggest.map((q) => row(q))}</ul>}</div>)}
              {streaming && <p className="aif-stopw"><Button size="sm" onClick={() => run.current?.abort()} aria-label="Stop this answer">Stop</Button></p>}
              {/* task #628 (issue 1): scrolled up while an answer arrives, the reader keeps their place; this takes them to the end */}
              {behind && <button type="button" className="aif-newpill" onClick={toEnd}><Icon name="arrow" />New answer</button>}
              {busy && !msgs[msgs.length - 1]?.ai && <div className="bub bot typing" role="status" aria-label="Putting the answer together from FinLit's figures"><i /><i /><i /></div>}
              {!busy && msgs.length > 0 && relatedQs.length > 0 && <div className="aif-rel"><p className="aif-label">Related questions</p>
                <ul className="aif-qs" aria-label="Related questions">{relatedQs.map((q) => row(q))}</ul></div>}
              {!busy && msgs.length > 0 && <div className="chips">{back === "funds" ? <button type="button" className="back" onClick={() => setView("funds")}>← More fund and ETF questions</button>
                : <button type="button" className="back" onClick={() => setView(company ? "company" : "home")}>{company ? `← More about ${company}` : "← Main menu"}</button>}
                {company && <button type="button" className="back" onClick={() => { setCompany(null); setView("segments"); }}>Change company</button>}</div>}
            </>}
            <div ref={end} />
          </div>
          <div className="aif-inw" hidden={view === "home"}>
          {view !== "home" && suggest("aif-sg-bottom", "up")}
          {aiReady && <div className="aif-depth" role="radiogroup" aria-label="Answer length">
            <span className="aif-depth-l" aria-hidden="true">Answer</span>
            {DEPTHS.map((d) => <button key={d.id} type="button" role="radio" aria-checked={depthPref === d.id} title={d.hint}
              className={depthPref === d.id ? "on" : ""} onClick={() => pickDepth(d.id)}>{d.label}</button>)}
          </div>}
          <form onSubmit={send}>
            <textarea ref={field} className="aif-in" value={text} onChange={(e) => { setText(e.target.value); setSgOpen(true); }} autoComplete="off" {...comboProps("aif-sg-bottom")}
              placeholder={phoneHint(company && view !== "home" ? company : "", aiReady) ?? (aiReady ? (company && view !== "home" ? `Ask anything, not just ${company}` : "Ask about a company, a fund or the market") : openCards ? "Ask a definition, a figure or a comparison, or search the questions" : company && view !== "home" ? `Search ${company}'s questions (e.g. debt, dividend, P/E)` : "Search the questions (e.g. P/E, cash flow, debt)")}
              aria-label={aiReady ? "Your question for FinLit AI" : "Search the listed questions"} />
            {counter}
            <kbd className="aif-enter" aria-hidden="true">Enter</kbd>
            <button disabled={busy || !text.trim()} aria-label="Send"><Icon name="arrow" /></button>
          </form>
          {remembered && big && <AskMemoryNotice onLeave={() => setOpen(false)} />}
          </div>
          {/* Task #628 (issues 3, 6, 8, 10): one footer line in every mode: the disclaimer of the latest answer (by what it is about: a company, the
              market, a fund, a concept), the questions left, and ⓘ for the rest (the full disclaimer, the 180-day note in the small panel,
              the renewal date). */}
          <div className="ai-fine aif-foot">
            <p className="aif-foot-l"><span className="aif-fdisc" title={footDisc}>{big ? footDisc : footShort}</span>
              {quotaOn && qd && <span className="aif-left" title={`FinLit AI: ${qd.left} of ${qd.limit} questions left this month${renews}`}>{big
                ? `FinLit AI: ${qd.left} of ${qd.limit} questions left this month${qd.left === 0 ? renews : ""}.` : `${qd.left} of ${qd.limit} questions left${qd.left === 0 ? renews : ""}`}</span>}
              <button type="button" className="aif-finfo" aria-expanded={footOpen} aria-controls="aif-fpop" aria-label="About FinLit AI's answers" title="About these answers"
                onClick={() => setFootOpen((o) => !o)}><Icon name="info" /></button></p>
            {footOpen && <div id="aif-fpop" className="aif-fpop" role="note">
              <p>{footDisc}</p>
              {quotaOn && qd && <p>FinLit AI: {qd.left} of {qd.limit} questions left this month{qd.resets ? `; they renew on ${dateFormat({ day: "numeric", month: "short" }).format(new Date(qd.resets))}` : ""}.</p>}
              {/* task #660 (13-ab7): the AI summaries of a FinLit Prism card are a second allowance, counted apart from these questions */}
              {quotaOn && qd?.summary && <p className="aif-sum">AI summaries of a FinLit Prism card are counted apart: {qd.summary.left} of {qd.summary.limit} left this month.</p>}
              {remembered && !big && <AskMemoryNotice onLeave={() => setOpen(false)} />}
            </div>}
          </div>
        </section>
      )}
    </>
  );
}

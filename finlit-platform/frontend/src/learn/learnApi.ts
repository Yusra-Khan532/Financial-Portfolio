// Task #640: FinLit Learn, Phase 1 (the team's developer pack v2 of 11 Dec 2026); task #723: the Learn pack v44, every page written, with the index docs
// (/learn/indices/...) and the tool guides (/learn/tools/...). The Learn hub (/learn), the docs (/learn/sectors/..., /learn/economy/...)
// and the entry points read these routes of backend/finlit/learn/api.py. The server decides what each plan receives (spec 9): a locked section
// arrives as a stub (title, one-line answer, the plan that opens it), so nothing here hides paid text; it never had it.
import type { Since } from "./TellMe";
import type { Highlights } from "./Highlights";
import type { Changed } from "./WhatChanged";
import type { ReportChart } from "./ReportCharts";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../lib/api";
import { quickDelay, quickRetry } from "../lib/retryRules";
import { openAiWith } from "../components/assistantEvents";

export type PulseState = { code: string; word: string; date?: string | null; source?: string };
export type DocBlock = { id: string; title: string; access: string; html?: string; locked?: boolean; held?: boolean; opens_on?: string };
export type Family = "A" | "B" | "C" | "D";
export type ChangeRow = { doc_id: string; doc: string; to: string; family: Family; date: string; html: string; importance: number; new: boolean };
export type DocSection = {
  no: number; key: string; title: string; short?: string | null; access: "free" | "paid"; lead: string; locked: boolean; opens_on?: string;
  writing?: boolean; held?: boolean; lenses?: string[]; body_html?: string; ask?: boolean; blocks?: DocBlock[]; kind?: string; data?: unknown; loading?: boolean;
  /** task #890 (A14): a deep report's charts on this section (Full report, open sections only), and why a chart is not drawn */
  charts?: ReportChart[]; chart_notes?: string[];
};
export type Crumb = { name: string; to: string | null };
export type Related = { doc_id: string; name: string; to: string; why: string };
export type DocPayload = {
  doc_id: string; title: string; eb: string | null; sub: string | null; meta: string | null; type: string | null; plan: "out" | "free" | "gold" | "plat";
  ai_on: boolean; last_visit: string | null; sections: DocSection[]; view: "quick" | "full"; to: string; slug: string; level: string; family: Family; group?: string | null;
  has_full: boolean; as_of: string | null; refresh: string | null; reading: { minutes: number; answers_minutes: number; sections: number; table_rows: number };
  questions: string[]; related: Related[]; breadcrumb: Crumb[]; signed_in: boolean; following: boolean; disclaimer: string;
  /** task #845 (plan C4): what changed since this member last read the doc; null on a first read or signed out */ since?: Since | null;
  /** task #890 (A14, step b): a deep report's Key highlights box, built by the server's code; null for other docs */ highlights?: Highlights | null;
  /** task #890 (A14, step d): what changed since the report's last version, for every reader; null when nothing has */ changed?: Changed | null;
};
export type DocAnswer = DocPayload | { redirect: string };

// coming: a published sector-family doc whose text is not loaded yet (task #640 rework, point 3): listed as "Coming", never linked (`to` is null)
export type HubIndustry = { doc_id: string; name: string; to: string | null; coming?: boolean; companies: number; state: { code: string; word: string } | null;
  subs: { doc_id: string; name: string; to: string | null; coming?: boolean; companies: number }[] };
export type HubMacro = { doc_id: string; name: string; to: string | null; coming?: boolean; companies: number;
  sectors: { doc_id: string; name: string; to: string | null; coming?: boolean; industries: HubIndustry[] }[] };
export type EconDoc = { doc_id: string; name: string; to: string | null; freq: string; this_week: boolean; synonyms: string[] };
export type Tile = { key: string; label: string; value: number; unit: string; period: string; date: string; source: string; sourceUrl?: string; to: string | null; prev?: number | null; prevPeriod?: string | null };
/** Coming up (rework point 6): basis "calendar" is a date the publisher (or FinLit's economic calendar) gives; "usual" is the publisher's usual day. */
export type CalendarRow = { date: string; title: string; doc: string | null; kind?: string; basis?: "calendar" | "usual" };
export type ForYouDoc = { doc_id: string; name: string; to: string | null; coming?: boolean; holdings: number; watchlist: number; state: PulseState | null; rotation: string | null; new: number };
export type Hub = {
  plan: DocPayload["plan"]; signed_in: boolean; ai_on: boolean; as_of: string | null; families: { industries: number; economy: number; indices: number; tools: number };
  published: { industries: number; economy: number; indices?: number; tools?: number; coming?: number };
  for_you: { signed_in: boolean; docs: ForYouDoc[]; economy: { name: string; to: string | null }[]; followed: string[] };
  changes: ChangeRow[]; feed: ChangeRow[]; calendar: { rows: CalendarRow[]; more: boolean; note: string }; tiles: { tiles: Tile[] } | null; tiles_lead: string;
  economy: { group: string; docs: EconDoc[] }[]; macros: HubMacro[];
  moving_now: { locked: true; opens_on: string; line: string } | { locked: false; groups: { code: string; word: string; industries: { doc_id: string; name: string; to: string | null; coming?: boolean; sector: string }[] }[] };
  pulse_date: string | null; indices: HubLink[]; tools: (HubLink & { group: string })[]; knowledge?: (HubLink & { group: string })[];
  also: { name: string; to: string }[]; starters: string[]; disclaimer: string;
};
/** An index doc or a tool guide on the hub (task #723): its address once it is published. */
export type HubLink = { doc_id?: string; name: string; to: string | null };
export type SearchResult = { kind: "doc" | "company"; title: string; to: string | null; sub: string; level?: string; symbol?: string; name?: string; coming?: boolean };
export type EntityAnswer = { doc: null } | { doc: { doc_id: string; name: string; level: string; to: string; exact: boolean }; line: string; companies: number;
  state: PulseState | null; change: { date: string; text: string } | null };

export const DISCLAIMER = "Information only, not investment advice.";
export const HUB = "/learn";
export const PLAN_NAME: Record<DocPayload["plan"], string> = { out: "Signed out", free: "Free", gold: "Gold", plat: "Platinum" };
/** The economy directory's filters (spec 7a). */
export const ECON_FILTERS = ["All", "Out this week", "Daily", "Weekly", "Monthly", "Quarterly", "When news lands"] as const;
/** The four state chips of the hub's industry filter (spec 7a), Platinum only, in the spec's order. */
export const STATE_CHIPS: { word: string; codes: string[] }[] = [
  { word: "Rising together", codes: ["confirmed"] }, { word: "Bouncing back", codes: ["thrust_c", "thrust_cap"] },
  { word: "Losing steam", codes: ["fading"] }, { word: "Below trend", codes: ["washout"] },
];

const notFound = (e: unknown) => e instanceof ApiError && e.status === 404;
export const isGone = notFound;

export function useLearnHub() {
  return useQuery<Hub>({ queryKey: ["learn", "hub"], queryFn: () => apiGet<Hub>("/api/learn/hub"), staleTime: 60_000, retry: (n, e) => !notFound(e) && n < 1 });
}

export function useLearnDoc(path: string, view: "quick" | "full") {
  return useQuery<DocAnswer>({ queryKey: ["learn", "doc", path, view], queryFn: () => apiGet<DocAnswer>(`/api/learn/doc?path=${encodeURIComponent(path)}&view=${view}`),
    staleTime: 30_000, retry: quickRetry(1), retryDelay: quickDelay });
}

export function useLearnSearch(q: string, on = true) {
  const t = q.trim();
  return useQuery<{ q: string; results: SearchResult[] }>({ queryKey: ["learn", "search", t], queryFn: () => apiGet(`/api/learn/search?q=${encodeURIComponent(t)}`),
    enabled: on && t.length >= 2, staleTime: 60_000, retry: 0 });
}

/** E1 / E2: the doc of a company or of an industry name; null when there is none (or the docs are switched off: the entry point then stays away). */
export function useLearnEntity(by: { symbol?: string | null; name?: string | null }, on = true) {
  const key = by.symbol ? `symbol=${encodeURIComponent(by.symbol)}` : by.name ? `name=${encodeURIComponent(by.name)}` : "";
  return useQuery<EntityAnswer | null>({ queryKey: ["learn", "entity", key], enabled: on && !!key, staleTime: 300_000, retry: quickRetry(1), retryDelay: quickDelay,
    queryFn: () => apiGet<EntityAnswer>(`/api/learn/entity?${key}`).catch((e) => (notFound(e) ? null : Promise.reject(e))) });
}

export const follow = (docId: string, on: boolean) => apiSend<{ following: boolean }>(on ? "PUT" : "DELETE", `/api/learn/follow/${encodeURIComponent(docId)}`);

/** Opens FinLit AI; with a question, asks it at once (the doc's Ask buttons and starter questions). */
export const askAi = (question?: string) => openAiWith(question);

/** The doc's own address with its section (the section bar, citations, the locked card's rows). */
export const sectionHref = (to: string, key: string) => `${to}#${key}`;

const DAY = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
/** "9 Dec 2026" from an ISO date (a day the server gave, read as that day wherever the reader is). */
export const day = (iso?: string | null): string => {
  if (!iso) return "";
  const t = Date.parse(iso.slice(0, 10) + "T00:00:00Z");
  return Number.isNaN(t) ? iso : DAY.format(t);
};

/** Defence in depth: the server cleans every doc's HTML against an allow-list (learn/sanitize.py); this drops anything active a second time before
 *  it is drawn (scripts, frames, forms, event handlers, javascript: links), keeping the classes and tables the doc's layout needs. */
const DROP = new Set(["SCRIPT", "STYLE", "IFRAME", "OBJECT", "EMBED", "FORM", "INPUT", "LINK", "META", "TEMPLATE", "NOSCRIPT", "TEXTAREA", "SELECT"]);
export function cleanHtml(html: string | null | undefined): string {
  if (!html) return "";
  if (typeof DOMParser === "undefined") return "";
  const doc = new DOMParser().parseFromString(`<div>${html}</div>`, "text/html");
  const root = doc.body.firstElementChild as HTMLElement | null;
  if (!root) return "";
  root.querySelectorAll("*").forEach((el) => {
    if (DROP.has(el.tagName.toUpperCase())) { el.remove(); return; }
    for (const a of Array.from(el.attributes)) {
      const n = a.name.toLowerCase();
      if (n.startsWith("on") || n === "srcdoc" || n === "formaction" || n === "style" && /expression|url\(/i.test(a.value)) el.removeAttribute(a.name);
      else if ((n === "href" || n === "src" || n === "xlink:href") && !/^(https?:|\/(?!\/)|#)/i.test(a.value.trim())) el.removeAttribute(a.name);
    }
    if (el.tagName === "A" && /^https?:/i.test(el.getAttribute("href") || "")) { el.setAttribute("target", "_blank"); el.setAttribute("rel", "noopener noreferrer"); }
  });
  // task #660 (35-ph1): a table scrolls inside its own box (.kd-tw, learn640.css), with its first column frozen, never the page. Most doc tables come
  // wrapped; one that does not (the Gold sections are written separately) is wrapped here, so it cannot stretch a 315 px phone box to 620–764 px;
  // a table without the doc table class gets it, so its cells wrap and its first column stays in view (learn640.css).
  root.querySelectorAll("table").forEach((t) => {
    if (!t.classList.contains("kd-t")) t.classList.add("kd-t");
    if (t.parentElement?.classList.contains("kd-tw")) return;
    const box = doc.createElement("div");
    box.className = "kd-tw";
    t.replaceWith(box);
    box.appendChild(t);
  });
  return root.innerHTML;
}

/** Sort a doc table by one column (the doc's sort buttons, `.kd-sort`): numbers by value, text A to Z; a second press reverses. */
export function sortTable(table: HTMLTableElement, col: number, dir: 1 | -1) {
  const body = table.tBodies[0];
  if (!body) return;
  const val = (tr: HTMLTableRowElement) => (tr.cells[col]?.textContent || "").trim();
  const num = (s: string) => { const m = s.replace(/[,₹%×x]/g, "").replace(/[−–]/g, "-").match(/-?\d+(\.\d+)?/); return m ? Number(m[0]) : NaN; };
  const rows = Array.from(body.rows);
  rows.sort((a, b) => {
    const x = val(a), y = val(b), nx = num(x), ny = num(y);
    if (!Number.isNaN(nx) && !Number.isNaN(ny)) return (nx - ny) * dir;
    if (Number.isNaN(nx) !== Number.isNaN(ny)) return Number.isNaN(nx) ? 1 : -1;
    return x.localeCompare(y) * dir;
  });
  rows.forEach((r) => body.appendChild(r));
}

/** Groups of consecutive locked sections (spec 6.6): a run of locked sections is one card for Signed out and Free. */
export type Run = { locked: false; s: DocSection } | { locked: true; items: DocSection[] };
export function runs(sections: DocSection[], group: boolean): Run[] {
  const out: Run[] = [];
  for (const s of sections) {
    const last = out[out.length - 1];
    if (group && s.locked) {
      if (last && last.locked) last.items.push(s);
      else out.push({ locked: true, items: [s] });
    } else out.push({ locked: false, s });
  }
  return out;
}

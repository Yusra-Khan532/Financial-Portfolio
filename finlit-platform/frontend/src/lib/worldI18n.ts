// Global Desk Part 21 (task #650, docs/WORLD.md D128-D130): Hindi for FinLit's own words on the desk. The words and their keys are the server's
// (backend finlit/world/i18n.py; the Hindi lines are the table world_i18n, migration 232, written by hand); GET /api/world/i18n?lang=hi answers every
// key, in Hindi where a line exists and in English otherwise. Only FinLit's own text is translated: driver names and descriptions, the channels and
// labels of the impact card, and the desk's labels (EN below, equal to the server's DESK, character for character: tests/test_world_i18n_650.py).
// Headlines, source and outlet names, company names and every number stay exactly as published. The reader's choice is kept in this browser
// (localStorage, read and written inside try/catch); English is the default and what shows while the Hindi lines load or when the route refuses.
import { createContext, useContext, useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

export const EN: Record<string, string> = {
  "desk.workspace": "Workspace",
  "desk.toolbar": "Workspace settings",
  "desk.density": "Density",
  "desk.comfortable": "Comfortable",
  "desk.compact": "Compact",
  "desk.language": "Language",
  "desk.langGroup": "Language of FinLit's own words",
  "desk.english": "English",
  "desk.hindi": "हिन्दी",
  "desk.theme": "Theme",
  "desk.dark": "Dark",
  "desk.light": "Light",
  "desk.keys": "Keyboard shortcuts",
  "desk.reset": "Reset the panel sizes",
  "desk.close": "Close",
  "desk.resize": "Drag, or use the arrow keys, to resize",
  "desk.langNote": "Hindi covers FinLit's own words: driver names and descriptions, the impact card's fixed lines and the desk's labels. Headlines, source names and numbers stay as published.",
  "panel.desk": "Desk",
  "panel.feed": "Stories",
  "panel.pane": "Reading pane",
  "panel.markets": "Markets",
  "panel.calendar": "Calendar",
  "panel.heat": "Sector heat",
  "panel.tone": "Coverage and tone",
  "panel.brief": "Brief",
  "panel.drivers": "Drivers",
  "panel.full": "Open the full page",
  "panel.loading": "Loading",
  "panel.error": "This panel could not be loaded. Please try again shortly.",
  "panel.closed": "Opens with the rest of the Global Desk.",
  "panel.signin": "Sign in to see this panel.",
  "panel.plan": "Part of the Gold and Platinum plans.",
  "panel.sections": "World hub sections",
  "feed.time": "Time (IST)",
  "feed.story": "Story",
  "feed.outlets": "Outlets",
  "feed.driver": "Driver",
  "feed.importance": "Importance",
  "feed.filters": "Filters",
  "feed.search": "Search stories",
  "feed.hint": "Choose a story to read it here: FinLit's one-line summary, every outlet's report with its link, and the story's timeline.",
  "keys.title": "Keyboard shortcuts",
  "keys.move": "Next and previous story",
  "keys.open": "Open the story",
  "keys.search": "Search the stories",
  "keys.markets": "Go to the markets",
  "keys.calendar": "Go to the calendar",
  "keys.desk": "Go to the stories",
  "keys.brief": "Go to the brief",
  "keys.filters": "Show or hide the filters",
  "keys.help": "Show this list",
  "keys.close": "Close the story or this list",
  "keys.typing": "Keys do nothing while the cursor is in a search or form box.",
  "keys.then": "then",
  "keys.or": "or",
  "cal.next": "Next releases (IST)",
  "cal.none": "No release rated medium or high for India in the next 7 days.",
  "heat.line": "Exposure map, not a forecast",
  "heat.none": "No driver reached an Indian sector in this window.",
  "heat.sectors": "sectors",
  "heat.stories": "stories",
  "tone.line": "Articles a day that GDELT counted, last 30 days",
  "brief.none": "No brief is stored yet.",
  "drivers.line": "The world drivers FinLit follows, and how each reaches India.",
  "markets.none": "No figures yet.",
};

export type Lang = "en" | "hi";
export const LANG_KEY = "finlit-world-lang";
const LANG_EVENT = "finlit-world-lang";

export function readLang(): Lang {
  try { return localStorage.getItem(LANG_KEY) === "hi" ? "hi" : "en"; } catch { return "en"; }
}
export function writeLang(l: Lang): void {
  try { localStorage.setItem(LANG_KEY, l); } catch { /* a private window: the choice lasts for this page only */ }
  try { dispatchEvent(new CustomEvent(LANG_EVENT, { detail: l })); } catch { /* no window (tests) */ }
}
/** The reader's language for the desk, shared by every part of the page that shows FinLit's words. */
export function useWorldLang(): [Lang, (l: Lang) => void] {
  const [lang, setLang] = useState<Lang>(readLang);
  useEffect(() => {
    const on = (e: Event) => setLang((e as CustomEvent<Lang>).detail === "hi" ? "hi" : "en");
    addEventListener(LANG_EVENT, on);
    return () => removeEventListener(LANG_EVENT, on);
  }, []);
  return [lang, (l: Lang) => { setLang(l); writeLang(l); }];
}

export interface I18nView {
  lang: Lang; name: string; labels: Record<string, string>; english: Record<string, string>; fallback: string[];
  counts: { keys: number; translated: number }; note: string;
}
/** The Hindi lines, asked only when Hindi is chosen and the desk is open to this reader (the route answers 403 desk_closed otherwise). */
export const useI18n = (lang: Lang, on: boolean) => useQuery<I18nView, ApiError>({
  queryKey: ["world", "i18n", lang], queryFn: () => apiGet<I18nView>(`/api/world/i18n?lang=${lang}`), enabled: on && lang === "hi",
  staleTime: 10 * 60_000, retry: (n, e) => e?.status !== 403 && n < 1,
});

export interface WorldT {
  /** "hi" only once the Hindi lines are in hand; until then the page reads in English. */
  lang: Lang;
  /** One label by its key; `fallback` is the English line for keys that are not desk labels. */
  t: (key: string, fallback?: string) => string;
  /** A line of FinLit's own text the server sent in English (a driver's name, a channel, a caveat): its Hindi line when there is one, else as sent. */
  tx: (english: string) => string;
  /** A driver's name or description by its code, else the English as sent. */
  driver: (code: string | null | undefined, english: string, part?: "name" | "what") => string;
}

export function makeT(view?: I18nView | null): WorldT {
  const hi = view?.lang === "hi" ? view : null;
  const labels = hi?.labels || {};
  const rev = new Map<string, string>();
  if (hi) for (const [k, en] of Object.entries(hi.english)) if (labels[k] && labels[k] !== en && !rev.has(en)) rev.set(en, labels[k]);
  return {
    lang: hi ? "hi" : "en",
    t: (key, fallback) => labels[key] ?? EN[key] ?? fallback ?? key,
    tx: (en) => rev.get(en) ?? en,
    driver: (code, en, part = "name") => (code && labels[`driver.${code}.${part}`]) || en,
  };
}

export const ENGLISH_T = makeT(null);
export const WorldTContext = createContext<WorldT>(ENGLISH_T);
/** The desk's words in the reader's language; outside the desk (the story page, Global links ...) always English. */
export const useWorldT = () => useContext(WorldTContext);

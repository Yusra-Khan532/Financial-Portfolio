// FinLit AI on the Global Desk (Global Desk Part 20, docs/WORLD.md D121-D124, task #649): a story's pre-answered questions (every plan, answered
// at once from the desk's own data, never counted) and the questions offered when FinLit AI is opened from a driver, the sector heat page or a
// page's global links (written answers, counted in the member's FinLit AI questions of the month).
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";
import type { AskContext } from "../components/assistantEvents";

export interface StoryQuestion { id: string; q: string; a: string; cite?: { to: string; label: string }; label?: string }
export interface StoryQuestions { storyId: number; title: string; story: string | null; note: string; questions: StoryQuestion[]; disclaimer: string }

/** A story's pre-answered questions; asked only while the desk is open to the reader (the route answers 403 desk_closed otherwise). */
export const useStoryQuestions = (id: number, enabled = true) => useQuery<StoryQuestions, ApiError>({
  queryKey: ["world", "questions", id], queryFn: () => apiGet<StoryQuestions>(`/api/world/stories/${id}/questions`), staleTime: 60_000,
  enabled: enabled && id > 0,
});

export const ASK_TITLE = "Ask FinLit AI about this story";
export const ASK_NOTE = "These answer at once from the desk's own data. Your own question about the story is written by FinLit AI and counts in your plan's FinLit AI questions.";
export const ASK_OWN = "Ask your own question";
export const BLOCK_NOTE = "Written answers read the Global Desk, cite its pages and are marked AI-assisted · not reviewed.";

/** The panel's heading for a subject. Pure: tested. */
export function aboutLine(c: Pick<AskContext, "kind" | "label">): string {
  if (c.kind === "story") return `About this story: ${c.label}`;
  if (c.kind === "driver") return `About the driver: ${c.label}`;
  if (c.kind === "heat") return "About sector heat from world events";
  return `About the global links of ${c.label}`;
}

/** The written questions offered for a driver, the heat map or a page's global links (a story has its pre-answered ones). Pure: tested. */
export function suggestedFor(c: Pick<AskContext, "kind" | "label">): string[] {
  if (c.kind === "driver") return [`How does ${c.label} reach Indian sectors?`, `Which Global Desk stories are matched to ${c.label} today?`,
    `Which channel rules link ${c.label} to Indian companies, and what are their caveats?`];
  if (c.kind === "heat") return ["Which sectors do today's world drivers touch, and through which channels?", "Which stories are behind today's sector heat?",
    "What did sectors do in the past when Brent crude rose 5% or more in a week?"];
  if (c.kind === "links") return [`Which world drivers reach ${c.label}, and how?`, `Which Global Desk stories of the last 7 days are linked to ${c.label}?`,
    `What has ${c.label} disclosed about its exposure abroad?`];
  return ["What do the outlets report about this story?", "How does this story reach India, and through which channels?"];
}

/** The page sent with a written question: the subject's page while the reader is where they opened it, else where they are. Pure: tested. */
export const pageForAsk = (c: AskContext | null, pathname: string): string => (c && c.from === pathname ? c.page : pathname);

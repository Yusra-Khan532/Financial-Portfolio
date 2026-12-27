import { apiGet } from "./api";

/** One line of the "Go deeper" list as the server gives it (/api/learn/deeper, learn/search.go_deeper). */
export type DeeperLine = { doc_id: string; title: string; question: string | null; as_of: string | null; link: string };

const DATE = /^\d{4}-\d{2}-\d{2}$/;

/** The lines the panel shows: only a page under /learn/knowledge/, its title, its matching FAQ question when one matched, and its date. Pure: tested. */
export function deeperLinks(raw: unknown): { to: string; label: string }[] {
  const list = raw && typeof raw === "object" && Array.isArray((raw as { go_deeper?: unknown }).go_deeper) ? (raw as { go_deeper: unknown[] }).go_deeper : [];
  const out: { to: string; label: string }[] = [];
  for (const x of list.slice(0, 3)) {
    const l = x as Partial<DeeperLine>;
    if (typeof l.link !== "string" || !l.link.startsWith("/learn/knowledge/") || typeof l.title !== "string" || !l.title) continue;
    const q = typeof l.question === "string" && l.question ? ` › ${l.question}` : "";
    const d = typeof l.as_of === "string" && DATE.test(l.as_of) ? ` · ${l.as_of}` : "";
    out.push({ to: l.link, label: (l.title + q).slice(0, 180) + d });
  }
  return out;
}

/** The "Go deeper" list for a question, [] when the server has none or cannot be reached (it never holds up an answer). */
export async function deeperFor(q: string): Promise<{ to: string; label: string }[]> {
  if (!q || q.trim().length < 2) return [];
  try {
    return deeperLinks(await apiGet(`/api/learn/deeper?q=${encodeURIComponent(q.slice(0, 300))}`));
  } catch {
    return [];
  }
}

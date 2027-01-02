// Task #751 (A1, the change spec of 16 Dec 2026): the "AI summary - SWOT" card on every mutual fund page, under the hero and above the 01-09 section
// bar. It only reads the summary the nightly mf-swot job stored (GET /api/mf/{code}/ai-swot, backend finlit/mf_ai_swot.py): the model is never called
// on a page view. It wears the company brief's card (styles/company-brief.css, .cb, used as it is) with its own compact four-block layout
// (styles/mfswot751.css). No summary, a failed one, a load error or the load itself: no card at all (no empty box, no error text).
import { useQuery } from "@tanstack/react-query";
import { dateIN } from "../../lib/format";
import type { ApiError } from "../../lib/api";
import { mfGet } from "../../lib/mf";
import "../../styles/company-brief.css";
import "../../styles/mfswot751.css";

export type AiSwot = {
  code: number; unavailable?: string;
  strengths?: string[]; weaknesses?: string[]; opportunities?: string[]; threats?: string[];
  asOf?: string | null; holdingsAsOf?: string | null; title?: string; footer?: string;
};

export const AI_SWOT_TITLE = "AI summary - SWOT";
export const AI_SWOT_FOOTER = "AI-generated from fund data. Information only, not investment advice.";
// OWN-AI (24 Dec 2026): the server names how the card was written (the model, or FinLit's rules when outside AI is off), so its title and footer
// are shown; these two only when an older answer carries none.
const BLOCKS = [
  { k: "strengths", label: "Strengths" }, { k: "weaknesses", label: "Weaknesses" },
  { k: "opportunities", label: "Opportunities" }, { k: "threats", label: "Threats" },
] as const;

export const useAiSwot = (code: number) =>
  useQuery<AiSwot, ApiError>({ queryKey: ["mf", "ai-swot", code], queryFn: () => mfGet<AiSwot>(`/api/mf/${code}/ai-swot`), staleTime: 3_600_000,
    retry: (n, e) => n < 1 && e.status >= 500 });   // a server hiccup is asked once more; a fund the server does not know is not

/** True when the answer holds all four blocks (the server never sends a part summary, but a card is drawn only from a whole one). */
export const shown = (s: AiSwot | undefined): s is AiSwot => !!s && !s.unavailable && BLOCKS.every((b) => (s[b.k]?.length ?? 0) > 0);

export function AiSwotCard({ code }: { code: number }) {
  const q = useAiSwot(code);
  const s = q.data;
  if (q.isError || !shown(s)) return null;
  return (
    <section className="block cb msw751" aria-labelledby="msw751-h">
      <div className="cb-head msw751-head">
        <h2 id="msw751-h" className="msw751-title">{s.title || AI_SWOT_TITLE}</h2>
        {s.asOf && <span className="cb-faint">Figures as of {dateIN(s.asOf)}{s.holdingsAsOf ? `, holdings as of ${dateIN(s.holdingsAsOf)}` : ""}</span>}
      </div>
      <div className="msw751-grid">
        {BLOCKS.map((b) => (
          <div key={b.k} className={`msw751-q msw751-${b.k}`}>
            <h3 className="cb-eyebrow">{b.label}</h3>
            <ul>{(s[b.k] ?? []).slice(0, 2).map((line, i) => <li key={i}>{line}</li>)}</ul>
          </div>
        ))}
      </div>
      <p className="cb-faint msw751-foot">{s.footer || AI_SWOT_FOOTER}</p>
    </section>
  );
}

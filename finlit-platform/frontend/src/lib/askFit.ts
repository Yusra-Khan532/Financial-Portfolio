// Task #961, fix 3: the questions that fit a company's kind of business, asked of the server once per company while the page is open.
import { useEffect, useState } from "react";
import { apiGet } from "./api";
import type { Fit } from "./askFlow";

const SETS = new Set(["bank", "no-ebitda", "usual", "general"]);
const kept = new Map<string, Fit>();

/** The reply as the panel uses it, or null when it is not one (then no unfit measure is suggested). Pure: tested. */
export function readFit(x: unknown): Fit | null {
  const f = x as Partial<Fit> | null;
  if (!f || typeof f.set !== "string" || !SETS.has(f.set)) return null;
  const q = Array.isArray(f.questions) ? f.questions.filter((i) => i && typeof i.id === "string" && typeof i.text === "string" && i.text.length <= 200).slice(0, 5) : [];
  return { set: f.set, questions: q.length ? q.map((i) => ({ id: i.id, text: i.text })) : null };
}

/** undefined while the server is asked; null when it did not answer. */
export function useFit(company: string | null, on: boolean): Fit | null | undefined {
  const [got, setGot] = useState<{ sym: string; fit: Fit | null } | null>(null);
  useEffect(() => {
    if (!company || !on || kept.has(company)) return;
    let live = true;
    apiGet<unknown>(`/api/ask/suggestions/${encodeURIComponent(company)}`).then(readFit, () => null).then((fit) => {
      if (fit) kept.set(company, fit);
      if (live) setGot({ sym: company, fit });
    });
    return () => { live = false; };
  }, [company, on]);
  if (!company) return undefined;
  return kept.get(company) ?? (got?.sym === company ? got.fit : undefined);
}

/** A suggested question whose answer the server reads from the company's filings. */
export const isFiled = (id: string): boolean => /^[BF]\.[a-z]+$/.test(id);
export type FiledAnswer = { question: string; text: string; pages: unknown; label: string; disclaimer: string };
export const askSuggested = (sym: string, id: string): Promise<FiledAnswer> =>
  apiGet<FiledAnswer>(`/api/ask/suggestions/${encodeURIComponent(sym)}/${encodeURIComponent(id)}`);

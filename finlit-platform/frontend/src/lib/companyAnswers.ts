import { useContext } from "react";
import { QueryClient, QueryClientContext, useQuery } from "@tanstack/react-query";
import { apiGet, ApiError } from "./api";

/** Task #663 (search pipeline S3, Phase 1 part 2): a company's answer-first reading and the questions people ask, in exactly the words of its
 *  crawler page (GET /api/stocks/<symbol>/answers, built by the same backend function), so people and search engines read the same text.
 *  Public, dated figures a visitor who is not signed in may see; never advice. */
export type CompanyAnswers = { symbol: string; heading: string; answer: string[]; questionsHeading: string; questions: { q: string; a: string }[] };

const SYMBOL = /^[A-Z0-9&_.-]{1,24}$/;
export const companyAnswersKey = (sym: string) => ["company-answers", sym] as const;

// The questions box (components/PageFaqs) is on every page, and some render it on their own with no query provider above it (a page drawn alone,
// as in tests). There it asks nothing: this idle client is never given a query to run.
const idle = new QueryClient();

export function useCompanyAnswers(symbol: string | null | undefined) {
  const sym = (symbol || "").toUpperCase();
  const client = useContext(QueryClientContext);
  return useQuery<CompanyAnswers | null, ApiError>({
    queryKey: companyAnswersKey(sym), enabled: !!client && SYMBOL.test(sym), staleTime: 10 * 60_000, retry: 1,
    queryFn: async () => {
      try {
        return await apiGet<CompanyAnswers>(`/api/stocks/${encodeURIComponent(sym)}/answers`);
      } catch (e) {
        if (e instanceof ApiError && (e.status === 404 || e.status === 400)) return null;   // not a company we list: nothing to say
        throw e;
      }
    },
  }, client ?? idle);
}

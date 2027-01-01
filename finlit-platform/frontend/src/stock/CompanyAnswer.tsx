import { calmCaps, minus } from "../lib/changeWords";
import { useCompanyAnswers } from "../lib/companyAnswers";

/** Task #663 (search pipeline S3, Phase 1 part 2): "How healthy is X financially?" in Company overview, the same words as the company's crawler page.
 *  Its questions sit in the page's "Questions about this page" box (components/PageFaqs.tsx). Nothing is shown until the figures are in. */
export function CompanyAnswer({ symbol, period }: { symbol: string; period?: string | null }) {
  const a = useCompanyAnswers(symbol).data;
  if (!a || !a.answer.length) return null;
  // 25 Dec 2026: "Over five years" was said of a company with three years of accounts; the rate's own period says how many. And the trade's operating margin (after depreciation) is not 05's
  const y = /^(\d)Y$/.exec(period ?? "")?.[1], words = ["", "one year", "two years", "three years", "four years", "five years"][Number(y ?? 5)] ?? "five years";
  const said = calmCaps(minus(a.answer.join(" "))).replace(/Over five years/, `Over ${words}`).replace(/an operating margin of/, "an operating margin (after depreciation) of");
  return (
    <div className="card ca-card" data-testid="company-answer">
      <h3 className="ca-h">{calmCaps(a.heading)}</h3>
      <p className="ca-p">{said}</p>
    </div>
  );
}

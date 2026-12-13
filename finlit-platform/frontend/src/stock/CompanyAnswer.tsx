import { useCompanyAnswers } from "../lib/companyAnswers";

/** Task #663 (search pipeline S3, Phase 1 part 2): "How healthy is X financially?" in Company overview, the same words as the company's crawler page.
 *  Its questions sit in the page's "Questions about this page" box (components/PageFaqs.tsx). Nothing is shown until the figures are in. */
export function CompanyAnswer({ symbol }: { symbol: string }) {
  const a = useCompanyAnswers(symbol).data;
  if (!a || !a.answer.length) return null;
  return (
    <div className="card ca-card" data-testid="company-answer">
      <h3 className="ca-h">{a.heading}</h3>
      <p className="ca-p">{a.answer.join(" ")}</p>
    </div>
  );
}

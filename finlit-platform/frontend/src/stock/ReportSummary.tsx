// Task #502, Part D R1 (developer file 44): the report's first box, right under the company header, before the FinLit Prism card: five lines a reader
// (a signed-out visitor included) can read without scrolling: the price, the rating, the strengths and red flags, the valuation against peers and the
// latest quarter. Each line names its source and date and links to the section it comes from; a line without a figure says why. Plans see what they see
// elsewhere on the page: the rating needs FinLit Prism (Gold), the findings need the report extras.
import { useContext } from "react";
import { Link } from "react-router";
import { OpenAccess } from "../components/Gate";
import { useAuthMaybe } from "../lib/auth";
import { tradeTime } from "../lib/liveQuote";
import { planName } from "../lib/planNames";
import { PLAN_FOR_PRISM, PLAN_FOR_REPORT_EXTRAS } from "../lib/planGates";
import { findingsLine, priceLine, quarterLine, ratingLine, valuationLine, type RatingState, type SumLine } from "../lib/reportSummary";
import type { Financials, Peers, Summary } from "../lib/api";
import { metric } from "./derive";
import { SectionHead } from "./Sections";
import { useReportHeader } from "./useReportHeader";
import { useUI } from "../lib/ui";
import "../styles/task502top.css";

type Found = { good: { title: string }[]; flags: { title: string }[] } | null;

export function ReportSummary({ s, fin, peers, found, jump }: { s: Summary; fin?: Financials; peers?: Peers; found: Found; jump: (id: string) => void }) {
  const { has } = useUI();
  const open = useContext(OpenAccess);
  const user = useAuthMaybe()?.user ?? null;
  const { two, seesAll, prismIn } = useReportHeader(s);
  const q = s.quote;
  const goldName = planName(PLAN_FOR_PRISM);
  // The Prism answer's kinds (stock/PrismCard): a report, "none" (no rating stored), "locked" (the server says the plan or the sign-in is missing, also on
  // the open example company for a visitor), "hidden" (the answer could not be read), or still loading.
  const shut: RatingState = user ? { kind: "locked", plan: goldName } : { kind: "visitor" };
  const rating: RatingState = !(two || seesAll) ? shut
    : prismIn.kind === "loading" ? { kind: "loading" }
    : prismIn.kind === "locked" ? shut
    : prismIn.kind === "none" ? { kind: "not-rated", why: null }
    : prismIn.kind !== "report" ? { kind: "not-rated", why: "The rating could not be read just now; the FinLit Prism card below says more." }
    : prismIn.final == null || prismIn.status === "NOT RATED" ? { kind: "not-rated", why: prismIn.reason }
    : { kind: "rated", score: prismIn.final, word: prismIn.word, provisional: prismIn.status === "PROVISIONAL" };
  const extras = open || seesAll || has(PLAN_FOR_REPORT_EXTRAS);
  const lines: [SumLine, string][] = [
    [priceLine(q.price, q.change, q.changePct, tradeTime(q.asOf), s.dataQuality.coverage?.reasons?.[0] ?? null), "price"],
    [ratingLine(rating), "prism"],
    [findingsLine(found?.good ?? null, found?.flags ?? null, extras ? null : planName("gold")), "notes"],
    [valuationLine(metric(s, "pe")?.value, s.profile.symbol, peers?.items, peers?.meta.generatedAt), "peers"],
    [quarterLine(fin), "quarter"],
  ];
  return (
    <section className="block rsum502" aria-label={`${s.profile.name} at a glance`}>
      <SectionHead id="summary" no="Summary" icon="notes" tier="basic" sub="Five lines from the sections below; each names its source and links to it." />
      <dl className="rsum502-l">
        {lines.map(([l, to]) => (
          <div className="rsum502-r" key={l.k}>
            <dt>{l.k}</dt>
            <dd>
              <span className="rsum502-v">{l.v}</span>
              {l.k === "Rating" && rating.kind === "visitor" && <> · <Link to="/login">Sign in</Link> · <Link to="/plans">See plans</Link></>}
              {l.k === "Rating" && rating.kind === "locked" && <> · <Link to="/plans">See plans</Link></>}
              {l.why && <span className="rsum502-why">{l.why}</span>}
              <a className="rsum502-src" href={`#${to}`} onClick={(e) => { e.preventDefault(); jump(to); }}>{l.src} →</a>
            </dd>
          </div>
        ))}
      </dl>
      <p className="rsum502-note">Describes the company from its filings and prices; not a recommendation. Information only, not investment advice.</p>
    </section>
  );
}

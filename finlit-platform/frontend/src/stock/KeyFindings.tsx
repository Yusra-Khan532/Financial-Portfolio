// Section 02, "What's going well and what to watch": every red flag, watch item and strength in one place (it replaces the two blocks that repeated each other: Scorecard notes and Key findings), each linking to the section it comes from.
// Red flags and watch items from the profit-and-loss checks (lib/plFlags) and the scorecard notes; strengths from the scorecard notes. They describe
// what the figures did and are not a recommendation. Same Silver plan as the scorecard notes they repeat.
import { minus, plainWords } from "../lib/changeWords";
import { useMemo, useState } from "react";
import type { Financials, Summary } from "../lib/api";
import { plInsights } from "../lib/plFlags";
import { earningsIntel, type Intel, type ModuleKey } from "../lib/earningsIntel";
import { useProfitReality } from "./ProfitReality";
import { Gate, usePlanLocked } from "../components/Gate";
import { SectionHead, type HeadCount } from "./Sections";
import "../styles/insights.css";
import { DropChev } from "../components/DropChev";
import { useEarningsList } from "./EarningsCash";
import { useOpenMark } from "../lib/openMark";
import { PLAN_FOR_REPORT_EXTRAS } from "../lib/planGates";

export type Findings = { flags: Item[]; watch: Item[]; good: Item[] };
type Item = { key: string; title: string; text: string; to: string; tag?: string };

/** The six earnings checks (section 11) in plain words, so a problem found there also shows here (task #37). */
export const CHECK_TITLE: Partial<Record<ModuleKey, string>> = {
  cash: "Profit is not turning into cash", receivables: "Customers are paying more slowly", inventory: "Stock is building up", fcf: "Little cash left after investment",
  normalized: "Profit leans on one-off items", sustain: "Profit may not last",
};

/** Checks that need a look: an alert is a red flag; "Investigate" goes in the Watch column with its tag. OK and not-enough-data checks add nothing. */
export function checkItems(intel: Intel | null): { flags: Item[]; watch: Item[] } {
  const out = { flags: [] as Item[], watch: [] as Item[] };
  for (const m of intel?.modules ?? []) {
    const title = CHECK_TITLE[m.key];
    if (!title || (m.tone !== "alert" && m.tone !== "watch")) continue;
    const item: Item = { key: "ec-" + m.key, title, text: m.facts[0] ?? `${m.name}: ${m.badge}.`, to: "earnings" };
    if (m.tone === "alert") out.flags.push(item); else out.watch.push({ ...item, tag: "Investigate" });
  }
  return out;
}

/** Task #312 (developer file 20, the check): two titles for one finding. Reliance showed "Customers are paying more slowly" (receivables +38.9% against
 *  sales +9.7%) beside "Collection efficiency deteriorating" (debtor days 14 to 17), and "Other income is 24% of pre-tax profit" beside "How much of the
 *  profit comes from non-operating income or one-off items?": Watch showed 6 where 4 were distinct. A finding's topic is read from its title. */
const TOPICS: [string, RegExp][] = [
  ["receivables", /customers are paying more slowly|collection efficiency|debtor days|receivables? (grow|rising|build)/i],
  ["other-income", /other income|non-operating income|one-off items|leans on one-off/i],
];
export const topicOf = (title: string): string => TOPICS.find(([, re]) => re.test(title))?.[0] ?? title.trim().toLowerCase();

/** One list per column with no finding twice; a finding found in more than one column, or under two titles, stays in the most serious (red flag, then
 *  watch, then strength) with the first item's title, and the other's fact is kept as a line in its details. */
export function dedupe(k: Findings): Findings {
  const kept = new Map<string, Item>();
  const keep = (list: Item[]) => {
    const out: Item[] = [];
    for (const i of list) {
      const t = topicOf(i.title), first = kept.get(t);
      if (!first) { const c = { ...i }; kept.set(t, c); out.push(c); continue; }
      const extra = i.title.trim().toLowerCase() === first.title.trim().toLowerCase() ? "" : i.text;
      if (extra && !first.text.includes(extra)) first.text = `${first.text} ${extra}`;
    }
    return out;
  };
  return { flags: keep(k.flags), watch: keep(k.watch), good: keep(k.good) };
}

/** The one list of section 03 (the 7 Nov merge rule, task #216 README 3.3): the profit-and-loss checks, the scorecard notes, section 11's own findings (red flag,
 *  watch, investigate; never "The read") and the six checks. A title found twice keeps the more serious kind and that item's explanation: red flags are taken
 *  first, so 11's red flag "Customers are paying more slowly" stays a red flag even where the six checks call it Investigate. */
export function findingsOf(s: Summary, f: Financials | undefined, lender: boolean, checks?: { flags: Item[]; watch: Item[] }, earn?: { flags: Item[]; watch: Item[] }): Findings {
  const pl = plInsights({ annual: f?.yearly?.pl, quarterly: f?.quarterly?.pl, lender });
  const fromPl = (sev: "caution" | "watch") => pl.filter((i) => i.severity === sev).map((i) => ({ key: "pl-" + i.key, title: i.title, text: i.why, to: "financials" }));
  return dedupe({
    flags: [...fromPl("caution"), ...(earn?.flags ?? []), ...(checks?.flags ?? [])],
    watch: [...fromPl("watch"), ...s.watchouts.map((n) => ({ key: "w-" + n.key, title: n.title, text: n.text, to: "prism" })), ...(earn?.watch ?? []), ...(checks?.watch ?? [])],
    good: s.strengths.map((n) => ({ key: "s-" + n.key, title: n.title, text: n.text, to: "prism" })),
  });
}

const jump = (id: string) => (e: React.MouseEvent) => { e.preventDefault(); document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" }); };

/** How many findings a column shows before its "Show N more" drop-down (founder, 26 Nov 2026: "too long, add a drop and show only 2/3"). */
export const KF_FIRST = 6;

/** 25 Dec 2026 (founder: "too much white space"): three columns, one a kind, left two of them empty for most companies (0 red flags, 0 to watch, 3 strengths).
 *  The counts are already beside the section's title, so the findings are one list: red flags first, then what to watch, then strengths, in rows that are
 *  always full (4 as two and two, 5 as three and two). */
export function FindingsList({ flags, watch, good }: { flags: Item[]; watch: Item[]; good: Item[] }) {
  const [all, setAll] = useState(false), mark = useOpenMark<HTMLDivElement>();
  const items = [...flags.map((i) => ({ i, kind: "f", tag: "Red flag" })), ...watch.map((i) => ({ i, kind: "w", tag: "Watch" })), ...good.map((i) => ({ i, kind: "s", tag: "Strength" }))];
  const shown = all ? items : items.slice(0, KF_FIRST), rest = items.length - KF_FIRST;
  return (
    <div className="kf-l">
      <div className="rowfill" data-n={shown.length} ref={mark}>
      {/* task #216 (README 3.3): each finding is a drop-down: kind and title in the summary; the explanation and "See the section" inside */}
      {shown.map(({ i, kind, tag }) => (
        <details className={"ins kf-it xdd " + kind} key={i.key}><summary><span className="ins-tag">{i.tag ?? tag}</span><b>{minus(i.title)}</b><DropChev /></summary>
          {/* task #502 (dev-44 R14): an earnings and cash finding ("Customers are paying more slowly") is told in full in 10 Earnings and cash, so here it is
              its title and a link there, not the same paragraph twice; 08's Debtor days row links to 10 the same way */}
          {i.to === "earnings" ? <p className="kf-ref">The figures and the full reading are in Earnings and cash. <a href={"#" + i.to} onClick={jump(i.to)}>Read it there ↓</a></p>
            : <><p>{plainWords(minus(i.text))}</p><a href={"#" + i.to} onClick={jump(i.to)}>See the section ↓</a></>}</details>
      ))}</div>
      {rest > 0 && <button type="button" className={"kf-more" + (all ? " open" : "")} aria-expanded={all} onClick={() => setAll(!all)}>
        {all ? "Show fewer" : `Show ${rest} more`}<DropChev /></button>}
    </div>);
}

export function KeyFindings({ s, f, lender }: { s: Summary; f?: Financials; lender: boolean }) {
  const pr = useProfitReality(s.profile.symbol, lender);
  const checks = useMemo(() => checkItems(earningsIntel(pr, s.profile.sector, s.profile.industry)), [pr, s.profile.sector, s.profile.industry]);
  const earn = useEarningsList(s.profile.symbol, lender, s.profile.sector, s.profile.industry, [s.profile.sector, s.profile.industry, s.profile.subIndustry]);
  const k = useMemo(() => findingsOf(s, f, lender, checks, earn), [s, f, lender, checks, earn]);
  const total = k.flags.length + k.watch.length + k.good.length;
  // 25 Dec 2026: the server sends a Free reader no findings, so the section was not drawn and the numbers jumped from 01 to 03 with nothing said; now its lock says what is here
  const locked = usePlanLocked(PLAN_FOR_REPORT_EXTRAS);
  if (!total && !locked) return null;
  const counts: HeadCount[] = [{ n: k.flags.length, label: k.flags.length === 1 ? "red flag" : "red flags", tone: "red" }, { n: k.watch.length, label: "to watch", tone: "amb" }, { n: k.good.length, label: k.good.length === 1 ? "positive" : "positives", tone: "pos" }];
  return (
    <section className="block">
      <SectionHead id="notes" no="Strengths & watch-outs" icon="notes" tier={PLAN_FOR_REPORT_EXTRAS} sub="Plain-language findings from the statements, ratios and price history, in one list." counts={locked ? undefined : counts} />
      <Gate tier={PLAN_FOR_REPORT_EXTRAS} title="See the full scorecard notes" points={["Red flags, items to watch and strengths together", "Each links to its section", "Updated with every result"]}>
        <div className="kf-g card acc acc-key kf-box">
          <FindingsList flags={k.flags} watch={k.watch} good={k.good} />
        </div>
      </Gate>
    </section>
  );
}

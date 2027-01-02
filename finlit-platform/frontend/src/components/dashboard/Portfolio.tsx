// Your equity at a glance (task #248; was "Your shares at a glance", task #135, and "Your portfolio at a glance" before), as the final pages pack draws it (04): the shares in the member's Equity portfolio, read with FinLit Prism like the Equity portfolio
// page (task #195: the average score in the shared Prism ring, one arc per Prism part; score colours; the average of each Prism part in the same bands; a card on the
// weak spot) and their spread across sectors and company sizes.
// Sizes by FinLit's rule (lib/capBuckets.ts: Large, Mid, Small, Micro), as on every page of the pack. Descriptive only; information only.
import { useMemo } from "react";
import { Link } from "react-router";
import type { Row } from "../../lib/screener";
import { nseLevels } from "../../lib/nseTaxonomy";
import { useUI } from "../../lib/ui";
import { Card, Rows } from "./parts";
import { capBucket, SIZE_SHORTS, type SizeShort } from "../../lib/capBuckets";
import { portfolioCard } from "../../lib/dashPack";
import { Tip } from "../sectors/pack/Common";
import { DashCards } from "./DashCards";
import { ScoreRing, bandWord } from "../ScoreRing";
import { afterDot, capFirst } from "../../lib/dots";

const PARTS: [keyof Row, string, string][] = [["prism_fundamental", "Growth & Profitability", "growth"], ["prism_valuation", "Valuation", "valuation"], ["prism_quality", "Quality", "quality"], ["prism_risk", "Safety index", "risk"]];
const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
const avg = (xs: (number | null)[]) => { const v = xs.filter((x): x is number => x != null); return v.length ? Math.round(v.reduce((a, b) => a + b, 0) / v.length) : null; };
/** Task #195: the site's bands, as the ring draws them (Strong 80+ and Healthy 65–79 green, Average 50–64 orange, Weak and Poor below 50 red), so a part of 69 is green on the ring and its bar alike. */
export const colourOf = (v: number | null) => { const b = bandWord(v).band; return b === "hi" ? "g" : b === "mid" ? "o" : b === "lo" ? "r" : "n"; };

/** FinLit's size of each listed company, from its market value. */
/** The score bar in band words (task #135: the model's cut-offs stay on the server): "6 strong or healthy · 6 average · 2 weak or poor". */
export const bandLine = (c: Glance["colours"]) => [`${c.g} strong or healthy`, `${c.o} average`, `${c.r} weak or poor`, ...(c.n ? [`${c.n} without a score`] : [])].map(afterDot).join(" · ");

export function finlitSizes(rows: Row[]): Map<string, SizeShort> {
  return new Map(rows.filter((r) => capBucket(r.market_cap)).map((r) => [r.symbol, capBucket(r.market_cap)!.short] as const));
}

export type Glance = {
  count: number; scored: number; avgPrism: number | null; colours: { g: number; o: number; r: number; n: number };
  parts: { key: string; label: string; value: number | null }[]; industries: number; largest: { name: string; count: number } | null; sizes: { label: string; count: number }[];
};
export function glance(held: string[], rows: Row[]): Glance {
  const by = new Map(rows.map((r) => [r.symbol, r])), sizeOf = finlitSizes(rows);
  const mine = held.map((s) => by.get(s)).filter((r): r is Row => !!r);
  const finals = mine.map((r) => num(r.prism_final));
  const colours = { g: 0, o: 0, r: 0, n: held.length - mine.length };
  for (const v of finals) colours[colourOf(v)] += 1;
  // task #542 (item 66): the count is of NSE's industries (the names and the count Sector Pulse uses), and says "industries"; it counted the provider's
  // finer industry names and called them sectors, so its number never matched Sector Pulse's
  const industries = new Map<string, number>();
  for (const r of mine) { const k = r.cls_industry || nseLevels(r.nse_industry)?.industry || "Not classified"; industries.set(k, (industries.get(k) ?? 0) + 1); }
  const largest = [...industries.entries()].sort((a, b) => b[1] - a[1])[0];
  const sizes = new Map<string, number>();
  for (const r of mine) { const s = sizeOf.get(r.symbol); if (s) sizes.set(s, (sizes.get(s) ?? 0) + 1); }
  return {
    count: held.length, scored: finals.filter((v) => v != null).length, avgPrism: avg(finals), colours,
    parts: PARTS.map(([k, label, key]) => ({ key, label, value: avg(mine.map((r) => num(r[k]))) })),
    industries: industries.size, largest: largest ? { name: largest[0], count: largest[1] } : null,
    sizes: SIZE_SHORTS.filter((l) => sizes.get(l)).map((l) => ({ label: l, count: sizes.get(l)! })),
  };
}

export function PortfolioGlance({ held, rows, loading }: { held: string[]; rows: Row[]; loading: boolean }) {
  const g = useMemo(() => glance(held, rows), [held, rows]);
  const { has } = useUI();
  if (!held.length) return (
    <Card id="portfolio" title="Your equity at a glance">
      <div className="dsh-empty"><b>No shares added yet</b><p>Add the shares you hold to see their average score, score colours and industry spread.</p><Link className="dsh-btn" to="/holdings">Add your shares</Link></div>
    </Card>
  );
  const total = Math.max(1, g.colours.g + g.colours.o + g.colours.r + g.colours.n);
  const w = (n: number) => `${(n / total) * 100}%`;
  const sizeLine = g.sizes.map((s) => `${s.count} ${s.label.toLowerCase()}`).join(", ");
  return (
    <Card id="portfolio" title={<>Your equity at a glance<Tip text="Average Prism Fundamental score. Prism Fundamental rates each company's financial health from 0 to 100. This is the average across your shares." label="About “Your equity at a glance”" /></>} className="dsh-pg"
      sub={`${g.count} ${g.count === 1 ? "share" : "shares"} · Read with FinLit Prism, like the Equity portfolio page`}>
      {loading ? <Rows n={3} h={40} /> : <>
        {g.scored === 0 ? (has("gold")
          ? <p className="dsh-note">No Prism Fundamental score is stored yet for these shares. A share's score appears here once its Prism Fundamental score has been calculated; <Link to="/prism">open FinLit Prism</Link>.</p>
          : <p className="dsh-note">The average score, score colours and Prism parts use FinLit Prism, part of Gold. <Link to="/plans">See plans</Link>.</p>) : <>
          <div className="dx-gl-a"><div className="dsh-pg-top">
            <div className="dsh-pg-ringw" role="img" aria-label={`Average Prism Fundamental score ${g.avgPrism ?? "not available"} out of 100${g.avgPrism != null ? `, ${bandWord(g.avgPrism).word}` : ""}; ${g.parts.map((p) => `${p.label} ${p.value ?? "no score"}`).join(", ")}`}>
              <ScoreRing parts={g.parts.map((p) => ({ key: p.key, value: p.value }))} score={g.avgPrism} /></div>
            <div>
              <p className="dsh-lh first">Score bands</p>
              <div className="dsh-pg-mix" role="img" aria-label={bandLine(g.colours)}>
                {g.colours.g > 0 && <i className="g" style={{ width: w(g.colours.g) }} />}{g.colours.o > 0 && <i className="o" style={{ width: w(g.colours.o) }} />}
                {g.colours.r > 0 && <i className="r" style={{ width: w(g.colours.r) }} />}{g.colours.n > 0 && <i className="n" style={{ width: w(g.colours.n) }} />}
              </div>
              <p className="dsh-pg-legend" aria-hidden="true"><span><b className="g">{g.colours.g}</b> strong or healthy</span><span><b className="o">{g.colours.o}</b> average</span><span><b className="r">{g.colours.r}</b> weak or poor</span>{g.colours.n > 0 && <span><b>{g.colours.n}</b> without a score</span>}</p>
            </div>
          </div></div>
          <div className="dx-gl-p"><p className="dsh-lh">Average by Prism part</p>
          <div className="dsh-pg-parts">{g.parts.map((p) => (
            <div className="dsh-pg-part" key={p.label}><span>{p.label}</span><span className="t" aria-hidden="true"><i className={colourOf(p.value)} style={{ width: `${p.value ?? 0}%` }} /></span><b>{p.value ?? "—"}</b></div>))}</div></div>
        </>}
        <div className="dx-gl-c"><p className="dsh-note dsh-pg-spread">{g.industries} {g.industries === 1 ? "industry" : "industries"}{g.largest && g.industries > 1 ? `, the largest holds ${g.largest.count} of ${g.count}` : ""}{sizeLine ? ` · ${capFirst(sizeLine)} ${g.sizes.reduce((a, b) => a + b.count, 0) === 1 ? "company" : "companies"}` : ""}</p>
        <Link className="dsh-link foot" to="/holdings">Open Equity portfolio →</Link></div>
        {g.scored > 0 && (() => { const v = (l: string) => g.parts.find((p) => p.label.startsWith(l))?.value ?? null; const c = portfolioCard({ growth: v("Growth"), valuation: v("Valuation"), quality: v("Quality"), risk: v("Safety") }); return c ? <div className="dx-gl-d"><div className="sp dsh-cards dsh-cards-after"><DashCards items={[c]} scope="portfolio" /></div></div> : null; })()}
      </>}
    </Card>
  );
}

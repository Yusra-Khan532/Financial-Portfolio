import { fixCaps } from "../../lib/changeWords";
import { ownWords } from "../../lib/ownWords";
import { useState } from "react";
import { DropChev } from "../../components/DropChev";
import { TONE, type InsightCard, type OwnInsights } from "../../lib/ownView";

/** The tone is always an icon and a word, never colour alone. */
export function ToneTag({ tone }: { tone: InsightCard["tone"] }) {
  const t = TONE[tone];
  return <span className={`ow-tone t-${tone}`}><span className="ow-glyph" aria-hidden="true">{t.glyph}</span>{t.word}</span>;
}

/** "What changed, in short": up to three cards (tone, short title, one number); the rest behind "Show more"; the quiet text when no rule fired. The full sentence is for tooltips and screen readers. */
export function OwnInsightCards({ ins, why, stale }: { ins?: OwnInsights; why?: string | null; stale?: boolean }) {
  const [more, setMore] = useState(false);
  // 25 Dec 2026: a company without promoters (HDFC Bank) is not told that its promoters are "steady" or "at a 5-year low" at 0.0%
  const none = (ins?.table ?? []).some((t) => t.key === "promoters" && (t.now ?? 0) < 0.005);
  const every = ownWords([...(ins?.cards ?? []), ...(ins?.more ?? [])]).filter((c) => !none || !/promoter/i.test(c.title)), n = none ? 3 : (ins?.cards ?? []).length;
  const cards = every.slice(0, n), rest = every.slice(n);
  let body: React.ReactNode;
  if (!ins && !why) body = <div className="skeleton" style={{ height: 96 }} aria-label="Reading the filings" />;
  else if (!ins?.available) body = <p className="ow-note" role="status">{why || ins?.reason || "The insights for this company are not available yet."}</p>;
  else if (stale) body = <p className="ow-note" role="status">The short readings are being refreshed for the newest filing.</p>;
  else if (!cards.length) body = <p className="ow-note">{ins.quiet_text || "The latest filing shows no notable change."}</p>;
  else body = (
    <>
      <div className="ow-cards rowfill" data-n={cards.length}>
        {cards.map((c) => (
          // task #216 (README 3.12): each card is a drop-down: tone, title and figures in the summary, the full sentence inside
          <details key={c.id} className={`ow-icard xdd t-${c.tone}`}>
            <summary><ToneTag tone={c.tone} /><DropChev /><div className="ow-ct">{fixCaps(c.title)}</div><div className="ow-cs">{c.stat}</div></summary>
            <p className="ow-cx">{fixCaps(c.text)}</p>
          </details>
        ))}
      </div>
      {more && rest.length > 0 && (
        <ul className="ow-more" id="ow-more">
          {rest.map((m) => <li key={m.id} title={fixCaps(m.text)}><ToneTag tone={m.tone} /><b>{fixCaps(m.title)}</b><span className="ow-muted">{m.stat}</span><span className="sr-only">{fixCaps(m.text)}</span></li>)}
        </ul>
      )}
    </>
  );
  return (
    <section className="ow-card" aria-labelledby="ow-says">
      <div className="ow-sec-h ow-wrap">
        <h3 id="ow-says">What changed, in short</h3>
        <span className="ow-small ow-muted">{ins?.as_of ? `Latest filing, ${ins.as_of} · ` : ""}same 21 rules for every stock</span>
        {ins?.available && !stale && cards.length > 0 && rest.length > 0 && <button type="button" className="ow-btn ow-more-btn" aria-expanded={more} aria-controls="ow-more" onClick={() => setMore((m) => !m)}>{more ? "Show fewer" : `Show ${rest.length} more`}</button>}
      </div>
      {body}
    </section>
  );
}

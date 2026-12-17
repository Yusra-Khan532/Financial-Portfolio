// Task #709 (pack src/components/Reader.jsx): the filing picked, its tone gauge (zones sized to the cut-offs), the company's other filings in view,
// and the actions: Company report (/stocks/SYMBOL), Exchange PDF (a new tab, noopener) and "Show only SYMBOL" (opens /timeline/SYMBOL).
import { Link } from "react-router";
import { ExtMark } from "../lib/icons";
import { filingSummary } from "./summary";
import { IconChevronLeft, IconChevronRight, IconFilter, IconPause, IconPlay, IconStar } from "./icons";
import { dayLabel, type NsItem } from "./model";
import { Tip, ToneLabel, ToneMeter } from "./primitives";
import { TONES, ZONES, formatScore, scoreLine, scoreToPercent, whyText } from "./tone";
import type { Digest } from "./useDigest";

const reportHref = (sym: string) => `/stocks/${encodeURIComponent(sym)}`;

export function Reader({ item, related, position, onPrev, onNext, canPrev, canNext, digest, watched, onToggleWatch, onOnlySymbol, onlySymbol, onSelect, today }: {
  item: NsItem | null; related: NsItem[]; position: string; onPrev: () => void; onNext: () => void; canPrev: boolean; canNext: boolean; digest: Digest;
  watched: boolean; onToggleWatch: () => void; onOnlySymbol: (sym: string) => void; onlySymbol: string; onSelect: (id: string) => void; today: string }) {
  if (!item) {
    return (
      <aside className="ns-card ns-reader" aria-label="Reader">
        <div className="ns-empty"><div className="ns-empty__title">Pick a filing</div><div className="ns-empty__text">Its tone, type and related filings appear here.</div></div>
      </aside>
    );
  }
  const pct = scoreToPercent(item.score);
  const zones = ZONES.map((z) => z + "%").join(" ");
  return (
    <aside className="ns-card ns-reader ns-scroll" aria-label="Reader">
      <div className="ns-reader__head">
        <div className="ns-reader__nav">
          <span className="ns-label ns-grow ns-reader__pos"><span className="ns-reader__word">Reader · </span><span className="ns-num">{position}</span></span>
          <button type="button" className={"ns-btn ns-btn--sm" + (digest.playing ? " ns-btn--primary" : "")} onClick={digest.toggle} aria-pressed={digest.playing}>
            {digest.playing ? <IconPause width={11} height={11} /> : <IconPlay width={11} height={11} />}{digest.playing ? "Pause" : "Auto-play"}
          </button>
          <button type="button" className="ns-icon-btn ns-icon-btn--sm" aria-label="Previous filing" onClick={onPrev} disabled={!canPrev}><IconChevronLeft width={15} height={15} /></button>
          <button type="button" className="ns-icon-btn ns-icon-btn--sm" aria-label="Next filing" onClick={onNext} disabled={!canNext}><IconChevronRight width={15} height={15} /></button>
        </div>
        <div className="ns-progress" aria-hidden="true"><i style={{ width: digest.progress + "%" }} /></div>
      </div>

      <div className="ns-reader__body" aria-live="polite">
        <div className="ns-reader__company">
          <span className="ns-tile ns-tile--lg" aria-hidden="true">{(item.company || item.symbol || "·").charAt(0).toUpperCase()}</span>
          <div className="ns-grow ns-minw0">
            <div className="ns-cell-strong">{item.company}</div>
            <div className="ns-cell-sub ns-num">{item.symbol ? item.symbol + " · " : ""}{dayLabel(item.date, today)}</div>
          </div>
          {item.symbol && <button type="button" className="ns-btn ns-btn--sm" onClick={onToggleWatch} aria-pressed={watched}><IconStar filled={watched} width={13} height={13} />{watched ? "Watching" : "Watch"}</button>}
        </div>

        <h2 className="ns-reader__headline">{item.headline}</h2>

        <div className="ns-reader__tags">
          <span className="ns-tag">{item.type}</span>
          {item.subtype && <span className="ns-tag ns-tag--dashed">{item.subtype}</span>}
        </div>

        <div className="ns-gauge">
          <div className="ns-gauge__head"><span className="ns-label">Tone of the wording</span><ToneLabel tone={item.tone} size="lg" /></div>
          {item.score !== null ? (
            <>
              <div className="ns-gauge__track-wrap">
                <div className="ns-gauge__track" style={{ gridTemplateColumns: zones }}><span className="neg" /><span className="neu" /><span className="pos" /></div>
                <span className="ns-gauge__bubble ns-num" style={{ left: pct + "%" }}>{formatScore(item.score)}</span>
                <span className="ns-gauge__marker" style={{ left: pct + "%" }} />
              </div>
              <div className="ns-gauge__labels" style={{ gridTemplateColumns: zones }}><span>{TONES.neg.label}</span><span>{TONES.neu.label}</span><span>{TONES.pos.label}</span></div>
            </>
          ) : (
            <div className="ns-gauge__none" data-testid="ns-why-short">{scoreLine(item)}</div>
          )}
          {/* task #736: with no score, the real reason (what the filing is, or what it waits for); with a score, what its band means */}
          <p className="ns-gauge__why" data-testid="ns-why">{whyText(item)}{item.score !== null ? " It describes the words, not the share." : ""}</p>
        </div>

        {/* task #737: "In brief", a summary written from a fixed template (summary.ts), never by AI: what this filing is, from its own fields */}
        <section className="ns-brief" aria-labelledby="ns-brief-h" data-testid="ns-brief">
          <div className="ns-brief__head"><span className="ns-label" id="ns-brief-h">In brief</span><span className="ns-brief__how">Fixed template, not AI</span></div>
          <p className="ns-brief__text">{filingSummary(item, today).join(" ")}</p>
        </section>

        {related.length > 0 && (
          <div>
            <div className="ns-label ns-mb4">More from {item.symbol} · {related.length}</div>
            {related.map((r) => (
              <button key={r.id} type="button" className="ns-related" onClick={() => onSelect(r.id)} title={TONES[r.tone].label}>
                <ToneMeter tone={r.tone} animate={false} /><span className="ns-ellipsis">{r.headline}</span>
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="ns-reader__foot">
        {item.symbol && <Link className="ns-btn ns-btn--sm ns-btn--primary" to={reportHref(item.symbol)}>Company report →</Link>}
        {item.pdfUrl && <a className="ns-btn ns-btn--sm" href={item.pdfUrl} target="_blank" rel="noopener noreferrer">Exchange PDF<ExtMark /></a>}
        {item.symbol && onlySymbol !== item.symbol && (
          <Tip content={"Show only " + item.company + " filings"} placement="up" align="right" width={180}>
            <button type="button" className="ns-icon-btn ns-icon-btn--sm" aria-label={"Show only " + item.symbol + " filings"} onClick={() => onOnlySymbol(item.symbol)}><IconFilter width={14} height={14} /></button>
          </Tip>
        )}
      </div>
    </aside>
  );
}

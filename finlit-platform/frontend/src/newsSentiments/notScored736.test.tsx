// @vitest-environment jsdom
// Task #736 (Chinmay Jain, 14 Dec 2026): "see the ui ux issue in news sentiment inmage and give reason of not scored something rational nad logical
// that user understands that it is not because of us". The marked picture: a feed row's tooltip cut off by the next row ("Not read yet: its wording
// has not"). The reason a filing has no score now comes from the server (notScored) and is said in the row, its tooltip, the reader and the tone card.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import type { FeedItem } from "../lib/feed";
import { ROUTINE_KINDS, notScoredShort, notScoredWhy, reasonGroup, runTime, type NotScored } from "../lib/notScored";
import { fromFeed, notScoredNote, type NsItem } from "./model";
import { Reader } from "./Reader";
import { TONES, scoreLine, toneTooltip, whyText } from "./tone";

afterEach(cleanup);
const CSS = readFileSync(join(process.cwd(), "src", "styles", "news-sentiments.css"), "utf8");
const ADVICE = /\b(buy|sell|hold|accumulate|avoid|target|best|multibagger|top pick)\b/i;
const BLAME = /\b(error|failed|failure|bug|our fault|sorry|broken)\b/i;

const REASONS: [NotScored, string, RegExp][] = [
  [{ why: "routine", routine: "meet schedule" }, "Routine: meeting schedule", /schedule of meetings with analysts or investors.*carries no news by nature/],
  [{ why: "routine", routine: "esop" }, "Routine: ESOP allotment", /employee stock plan \(ESOP\)/],
  [{ why: "routine", routine: "trading window" }, "Routine: trading-window notice", /insider-trading rules/],
  [{ why: "routine", routine: "reg 74(5) certificate" }, "Routine: Reg 74(5) certificate", /Regulation 74\(5\)/],
  [{ why: "routine", routine: "loss of share certificate" }, "Routine: lost share certificate", /duplicate is to be issued/],
  [{ why: "routine", routine: "newspaper copy" }, "Routine: newspaper copy", /placed in newspapers/],
  [{ why: "routine", routine: "compliance certificate" }, "Routine: compliance certificate", /compliance certificate/],
  [{ why: "routine", routine: null }, "Routine filing", /^Routine filing: by nature it carries no news/],
  [{ why: "pending", lastRun: "2026-12-14T21:07:16+00:00" }, "New filing", /after the last reading of filings \(finished 02:37 IST on 15 Dec\).*about every 3 hours when the server.s queue of heavy jobs is free, and every night at the latest/],
  [{ why: "pending", lastRun: null }, "New filing", /after the last reading of filings\. Filings are read/],
  [{ why: "no_text" }, "Scanned PDF, no text", /scanned image or a cover page with no text in it/],
  [{ why: "pdf_unavailable", retry: "2026-12-18" }, "PDF not given by exchange", /archive did not give FinLit the PDF when asked; it is asked again on 18 Dec/],
  [{ why: "pdf_unavailable", retry: null }, "PDF not given by exchange", /after several tries/],
  [{ why: "too_large" }, "Very large PDF", /over 20 MB/],
  [{ why: "long_report" }, "Long report", /annual report, a prospectus/],
  [{ why: "awaiting_pdf" }, "Subject line only so far", /only a subject line here; the words are in the attached PDF/],
  [{ why: "no_document" }, "Subject line only", /no document attached/],
  [{ why: "subject_only" }, "Subject line only", /no text of its own/],
  [{ why: "too_short", chars: 42 }, "One short line of text", /one short line \(42 characters\).*80 characters/],
  [{ why: "too_old" }, "Over two years old", /last two years only/],
];

describe("task #736: the reason a filing is Not scored", () => {
  it.each(REASONS)("%j reads %s, with a specific reason in plain words", (n, short, long) => {
    expect(notScoredShort(n)).toBe(short);
    const why = notScoredWhy(n);
    expect(why).toMatch(long);
    expect(why).not.toMatch(ADVICE);
    expect(why).not.toMatch(BLAME);                // the nature of the filing or the step it waits for, never "a FinLit failure"
    expect(why).not.toMatch(/Not read yet: its wording has not/);
  });

  it("every routine kind the backend names has its own words", () => {
    expect(Object.keys(ROUTINE_KINDS).sort()).toEqual(["compliance certificate", "esop", "loss of share certificate", "meet schedule", "newspaper copy",
      "reg 74(5) certificate", "trading window"]);
  });

  it("an answer without a reason (an older server) keeps the old two words, never an empty line", () => {
    expect(notScoredShort(undefined, true)).toBe("Routine");
    expect(notScoredShort(null, false)).toBe("Not read");
    expect(notScoredWhy(undefined, false)).toBe("Not scored yet: its wording has not been read.");
    expect(runTime("nonsense")).toBe("");
  });

  it("the feed row, its tooltip and the reader all use the server's reason", () => {
    const it = { tone: "none" as const, score: null, routine: true, notScored: { why: "routine", routine: "meet schedule" } };
    expect(scoreLine(it)).toBe("Routine: meeting schedule");
    expect(toneTooltip(it)).toMatch(/^Routine filing: this is a schedule of meetings/);
    expect(whyText(it)).toBe(toneTooltip(it));
    expect(TONES.none.desc).toMatch(/routine filing.*subject line or a scanned PDF.*arrived after the last reading/);
  });

  it("fromFeed keeps the reason only for a filing with no score", () => {
    const base: FeedItem = { id: 1, kind: "news", title: "PDS Limited has informed the Exchange about Schedule of meet", symbol: "PDSL", company: "PDS Ltd", source: "Exchange filing",
      link: "https://nsearchives.nseindia.com/a.pdf", date: "2026-12-15", category: "Analysts/Institutional Investor Meet/Con. Call Updates", period: null, summary: null, auto: true, topic: "documents" };
    expect(fromFeed({ ...base, sentiment: { score: null, band: "routine" }, notScored: { why: "routine", routine: "meet schedule" } }).notScored).toEqual({ why: "routine", routine: "meet schedule" });
    expect(fromFeed({ ...base, sentiment: { score: 0.3, band: "positive" }, notScored: { why: "pending" } }).notScored).toBeNull();
    expect(fromFeed({ ...base, sentiment: null }).notScored).toBeNull();
  });

  it("the Not scored card says what the loaded ones are, by reason", () => {
    const mk = (n: NotScored | null, routine = false) => ({ tone: "none" as const, routine, notScored: n });
    expect(notScoredNote([mk({ why: "routine", routine: "esop" }, true), mk({ why: "no_text" }), mk({ why: "awaiting_pdf" }), mk({ why: "pending" }),
      { tone: "neu", routine: false, notScored: null }])).toBe("Of the 4 loaded: 1 routine filing, 2 with no words of their own to read, 1 new since the last reading.");
    expect(notScoredNote([{ tone: "neu", routine: false, notScored: null }])).toBe("");
    expect([reasonGroup(null, true), reasonGroup(null, false), reasonGroup({ why: "too_short" })]).toEqual(["routine", "new", "nowords"]);
  });

  it("the reader shows the short and the full reason under Not scored, without the score's 'describes the words' line", () => {
    const item: NsItem = { id: "1", date: "2026-12-12", symbol: "SALZERELEC", company: "Salzer Electronics", headline: "Schedule of meet", score: null, routine: true,
      type: "Investor meets, presentations & reports", topic: "documents", subtype: "Analysts/Institutional Investor Meet/Con. Call Updates", pdfUrl: null, tone: "none",
      notScored: { why: "routine", routine: "meet schedule" } };
    const noop = () => undefined;
    render(<MemoryRouter><Reader item={item} related={[]} position="1 of 1 loaded" onPrev={noop} onNext={noop} canPrev={false} canNext={false}
      digest={{ playing: false, progress: 0, toggle: noop, stop: noop } as never} watched={false} onToggleWatch={noop} onOnlySymbol={noop} onlySymbol="" onSelect={noop} today="2026-12-15" /></MemoryRouter>);
    expect(screen.getByTestId("ns-why-short").textContent).toBe("Routine: meeting schedule");
    expect(screen.getByTestId("ns-why").textContent).toMatch(/^Routine filing: this is a schedule of meetings with analysts or investors/);
    expect(screen.getByTestId("ns-why").textContent).not.toMatch(/describes the words/);
    expect(screen.getByTestId("ns-why").textContent).not.toMatch(/ESOP grants and allotments/);   // the old one-size reason under a meeting schedule
  });

  it("a feed row's tooltip is no longer cut off by the next row: a row's rise-in animation does not keep it a stacking context", () => {
    const rule = CSS.match(/\.ns-root \.ns-table tbody tr \{[^}]*\}/)![0];
    expect(rule).toMatch(/animation: ns-rise [^;]* backwards;/);
    expect(rule).not.toMatch(/\bboth\b|\bforwards\b/);
  });

  it("the reading cadence is said honestly: every 3 hours only when the heavy-jobs queue is free, every night at the latest (live check, 15 Dec 2026)", () => {
    // Live, 15 Dec 16:40 IST: the last reading had finished at 02:37 IST, 14 h before, while the shared bulk queue was busy; "about every 3 hours"
    // alone promised more than the scheduler gives (jobs/registry.py news-sentiment: interval 180 min in the one-at-a-time bulk lane, NIGHT window).
    const FAQ = readFileSync(join(__dirname, "content.ts"), "utf8");
    expect(FAQ).toMatch(/about every 3 hours when the server's queue of heavy jobs is free, and every night at the latest/);
    expect(FAQ).not.toMatch(/scored at the next one, about every 3 hours\./);
    expect(notScoredWhy({ why: "pending", lastRun: null })).toMatch(/every night at the latest/);
  });

  it("on a phone a row's tooltip is not painted under the next row: the grid cells drop the global first-cell z-index (live check, 15 Dec 2026)", () => {
    // finlit.css: "th:first-child, td:first-child { ... z-index: 1; }". A table cell ignores it; at ≤ 688 px the row is a grid and its cells are grid
    // items, where z-index applies even unpositioned, so each tone cell trapped its tooltip below the next row.
    expect(readFileSync(join(__dirname, "../styles/finlit.css"), "utf8")).toMatch(/td:first-child \{[^}]*z-index: 1;/);
    const phone = CSS.slice(CSS.indexOf("@container ns (max-width: 688px)"));
    expect(phone).toMatch(/\.ns-root \.ns-table td \{[^}]*z-index: auto;[^}]*\}/);
    expect(phone).toMatch(/\.ns-root \.ns-table tbody tr \{ display: grid;/);
  });
});

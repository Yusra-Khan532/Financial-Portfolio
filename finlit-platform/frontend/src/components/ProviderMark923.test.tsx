// Task #923: the "provider figures as of 26 Dec 2026" line (components/ProviderMark.tsx, lib/providerMark.ts) and where it shows.
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";

vi.mock("./ChartHelp", () => ({ ChartHelp: () => null }));
vi.mock("../components/ChartHelp", () => ({ ChartHelp: () => null }));
import fixture from "../lib/__fixtures__/ownershipReliance.json";
import type { Ownership } from "../lib/api";
import { awaitingNote, awaitingText, statusText } from "../lib/qresults";
import { feedEnded, marksLine, markLine, PAGE_NOTE, type ProviderMark as Mark } from "../lib/providerMark";
import { OwnershipSection } from "../stock/Sections2";
import { ProviderMark, ProviderMarks, ProviderPageNote } from "./ProviderMark";

const html = (el: React.ReactElement) => renderToStaticMarkup(<MemoryRouter>{el}</MemoryRouter>);
const RESULTS: Mark = { asOf: "2026-12-26", note: "provider figures as of 26 Dec 2026", lastPeriod: "Sep 2026", missingQuarters: ["Dec 2026"], missingYears: [],
  text: "Results to Sep 2026: provider figures as of 26 Dec 2026. The results for the Dec 2026 quarter are due and not in FinLit's data yet." };
const SHARES: Mark = { asOf: "2026-12-26", note: "provider figures as of 26 Dec 2026", lastQuarter: "Sep 2026", missingQuarters: ["Dec 2026"],
  text: "Shareholding to Sep 2026: provider figures as of 26 Dec 2026. The Dec 2026 filing is due and not in FinLit's data yet." };

describe("one company's line", () => {
  it("shows the backend's sentence as a note, and nothing without the block", () => {
    const out = html(<ProviderMark mark={RESULTS} />);
    expect(out).toContain('role="note"');
    expect(out).toContain("Results to Sep 2026: provider figures as of 26 Dec 2026.");
    expect(html(<ProviderMark mark={undefined} />)).toBe("");
    expect(html(<ProviderMark mark={{ junk: 1 }} />)).toBe("");
  });
  it("falls back to the short note when the block has no sentence", () => {
    expect(markLine({ asOf: "2026-12-26", note: "provider figures as of 26 Dec 2026" })).toBe("Provider figures as of 26 Dec 2026.");
  });
  it("shows on the stock page's Ownership section when the shareholding answer carries it", () => {
    const o = { ...(fixture as unknown as Ownership), provider: SHARES };
    expect(html(<OwnershipSection o={o} />)).toContain("The Dec 2026 filing is due and not in FinLit&#x27;s data yet.");
    expect(html(<OwnershipSection o={fixture as unknown as Ownership} />)).not.toContain("provider-mark");
  });
});

describe("many companies in one line", () => {
  it("names the marked companies and counts them", () => {
    expect(marksLine([{ symbol: "TCS", mark: RESULTS }, { symbol: "INFY" }])).toBe(
      "One company (TCS) has results due that are not in FinLit's data yet: the figures shown are provider figures as of 26 Dec 2026.");
    const many = ["A", "B", "C", "D", "E", "F", "G"].map((s) => ({ symbol: s, name: `${s} Ltd`, mark: RESULTS }));
    expect(marksLine(many)).toBe("7 companies (A Ltd, B Ltd, C Ltd, D Ltd, E Ltd and 2 more) have results due that are not in FinLit's data yet: "
      + "the figures shown are provider figures as of 26 Dec 2026.");
    expect(html(<ProviderMarks items={[{ symbol: "TCS" }, { symbol: "INFY", mark: null }]} />)).toBe("");
  });
});

describe("the page note (screener, FinLit AI's charts)", () => {
  it("shows only after the feed's last day, India time", () => {
    expect(feedEnded(new Date("2026-12-26T18:00:00Z"))).toBe(false);   // 23:30 IST on 26 Dec
    expect(feedEnded(new Date("2026-12-26T18:31:00Z"))).toBe(true);    // 00:01 IST on 27 Dec
    expect(html(<ProviderPageNote now={new Date("2026-12-20T00:00:00Z")} />)).toBe("");
    const out = html(<ProviderPageNote now={new Date("2027-01-02T00:00:00Z")} wrap />);
    expect(out).toContain(PAGE_NOTE.replace(/'/g, "&#x27;"));
    expect(out).toContain('class="wrap provider-wrap"');
  });
});

describe("the results tracker after the feed ended", () => {
  it("says the figures are not in FinLit's data, never that the provider will publish or that we check every hour", () => {
    const r = { date: "2027-01-20", status: "awaiting" as const, awaitingWhy: "ended" as const, awaitingStage: "late" as const, lastCheckedAt: null, providerLatest: null };
    const text = awaitingText(r.date, "ended"), note = awaitingNote(r), status = statusText(r);
    for (const s of [text, note, status]) {
      expect(s).toContain("not in FinLit's data yet: provider figures are as of 26 Dec 2026");
      expect(s).not.toMatch(/has not published|check again|retrying/);
    }
  });
  it("keeps the earlier wording before the end", () => {
    expect(awaitingText("2026-11-10", "provider")).toContain("the data provider has not published the figures yet");
    expect(awaitingText("2026-11-10", "ours")).toBe("Declared, report being updated");
  });
});

describe("wording", () => {
  it("describes, never advises, and names no brand beyond the backend's note", () => {
    const all = [PAGE_NOTE, marksLine([{ symbol: "X", mark: RESULTS }])!, awaitingText("2027-01-20", "ended")].join(" ");
    expect(all).not.toMatch(/\b(buy|sell|should|recommend|FinEdge)\b/i);
  });
});

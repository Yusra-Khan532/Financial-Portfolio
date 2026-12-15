// Task #709: the pack's item from the site's feed (DATA-CONTRACT §1-3), the facet counts, the quick views, the plain words for counts that cover only
// the filings loaded, the empty states, the day groups and the tone tape's fit.
import { describe, expect, it } from "vitest";
import type { FeedItem } from "../lib/feed";
import { useDigest } from "./useDigest";
import { ANNOUNCEMENT_TYPES, DOCS_LABEL, QUICK_VIEWS, byTone, countByTone, countByType, dayLabel, emptyText, feedCountText, fromFeed, fromOf, groupByDay, loadedLine,
  spanWords, tapeFit, tickerOf, typeCountsOf, viewOn, type NsItem } from "./model";

const today = "2026-12-14";
const feed = (o: Partial<FeedItem>): FeedItem => ({ id: 1, kind: "news", title: "x", symbol: "ACME", company: "ACME INDUSTRIES LIMITED", source: "Exchange filing", link: "https://nsearchives.nseindia.com/a.pdf",
  date: today, category: "General Updates", period: null, summary: null, auto: true, topic: "other", sentiment: null, ...o });
const item = (o: Partial<NsItem>): NsItem => ({ id: "1", date: today, symbol: "A", company: "A", headline: "h", score: null, routine: false, type: "Other updates", topic: "other", subtype: "", pdfUrl: null, tone: "none", ...o });

describe("task #709: FeedItem → the pack's item", () => {
  it("symbol, short company name, tidy headline, score, type, subtype, safe PDF and the IST date", () => {
    const it = fromFeed(feed({ id: 9, title: "Jupiter Wagons Limited has informed the Exchange that it secures an order worth INR 128 crore", symbol: "JWL", company: "JUPITER WAGONS LIMITED",
      topic: "orders", category: "Bagging/Receiving of orders/contracts", sentiment: { score: 0.62, band: "clearly_positive" }, date: "2026-12-12" }));
    expect(it).toEqual({ id: "9", date: "2026-12-12", symbol: "JWL", company: "Jupiter Wagons", headline: "It secures an order worth INR 128 crore", score: 0.62, routine: false,
      type: "Orders & contracts", topic: "orders", subtype: "Bagging/Receiving of orders/contracts", pdfUrl: "https://nsearchives.nseindia.com/a.pdf", tone: "pos", notScored: null });
  });
  it("a routine filing has no score and says Routine; one not read yet has no score and is not routine", () => {
    const r = fromFeed(feed({ sentiment: { score: null, band: "routine" } })), n = fromFeed(feed({ sentiment: null }));
    expect([r.score, r.routine, r.tone, n.score, n.routine, n.tone]).toEqual([null, true, "none", null, false, "none"]);
  });
  it("the documents topic is the 12th type; a missing topic follows the kind; an unsafe link gives no PDF", () => {
    expect(fromFeed(feed({ kind: "document", topic: "documents" })).type).toBe(DOCS_LABEL);
    expect(fromFeed(feed({ kind: "result", topic: undefined })).type).toBe("Results");
    expect(fromFeed(feed({ link: "javascript:alert(1)" })).pdfUrl).toBeNull();
    expect(fromFeed(feed({ link: "-" })).pdfUrl).toBeNull();
    expect(ANNOUNCEMENT_TYPES.map((t) => t.label)).toEqual(["Results", "Orders & contracts", "Management & board", "Deals & tie-ups", "Shares & fund raising", "Credit rating",
      "Regulatory & legal", "Meetings & votes", "Business updates", "Compliance filings", "Other updates", "Investor meets, presentations & reports"]);
  });
});

describe("task #709: counts", () => {
  it("the type counts are the server's, exact; the documents type is the total less the 11 topics", () => {
    const c = typeCountsOf({ total: 100, topics: [["results", "Results", 30], ["orders", "Orders & contracts", 20], ["other", "Other updates", 10]] })!;
    expect([c.results, c.orders, c.other, c.people, c.documents]).toEqual([30, 20, 10, 0, 40]);
    expect(typeCountsOf(undefined)).toBeNull();
    expect(countByType([item({ topic: "orders" }), item({ topic: "orders" }), item({ topic: "documents" })])).toMatchObject({ orders: 2, documents: 1, results: 0 });
  });
  it("tone counts are facet counts: the tone filter narrows the list but never its own counts", () => {
    const xs = [item({ id: "1", tone: "pos" }), item({ id: "2", tone: "neu" }), item({ id: "3", tone: "neu" }), item({ id: "4", tone: "none" })];
    expect(countByTone(xs)).toEqual({ neg: 0, neu: 2, pos: 1, none: 1 });
    expect(byTone(xs, ["pos", "neg"]).map((i) => i.id)).toEqual(["1"]);
    expect(byTone(xs, []).length).toBe(4);
  });
  it("counts over the loaded filings say so, in plain words", () => {
    expect(loadedLine(120, 8677, "30", true)).toBe("Tone of the 120 newest filings loaded, of 8,677 filed in the last 30 days.");
    expect(loadedLine(60, 340, "7", true, true)).toBe("Tone of the 60 newest filings loaded, of 340 that match, filed in the last 7 days.");
    expect(loadedLine(45, 45, "today", false)).toBe("Tone of all 45 filings filed today.");
    expect(loadedLine(34, 23, "90", false, true)).toBe("Tone of all 34 filings in this view filed in the last 90 days.");
    expect(loadedLine(600, 17000, "90", true)).toBe("Tone of the 600 newest filings loaded, of 17,000 filed in the last 62 days.");
    expect(loadedLine(60, null, "30", true)).toBe("Tone of the 60 newest filings loaded.");
    expect(feedCountText(12, 240, 8677, true, true)).toBe("12 of the 240 filings loaded · newest first");
    expect(feedCountText(60, 60, 8677, true, false)).toBe("60 filings loaded of 8,677 · newest first");
    expect(feedCountText(45, 45, 45, false, false)).toBe("45 filings · newest first");
    expect([spanWords("today"), spanWords("7"), spanWords("90")]).toEqual(["today", "in the last 7 days", "in the last 62 days"]);
  });
});

describe("task #709: quick views", () => {
  it("a pill is on when the tone and type filters equal its own, in any order", () => {
    const on = (tones: string[], types: string[]) => QUICK_VIEWS.filter((v) => viewOn(v, { tones, types } as never)).map((v) => v.id);
    expect(on([], [])).toEqual(["all"]);
    expect(on(["neg", "pos"], [])).toEqual(["lean"]);
    expect(on([], ["documents"])).toEqual(["decks"]);
    expect(on(["pos"], [])).toEqual([]);
    expect(on([], ["orders", "people"])).toEqual([]);
    expect(QUICK_VIEWS.map((v) => v.label)).toEqual(["Everything", "Leaning one way", "Orders & contracts", "Management & board", "Shares & fund raising", "Results", "Presentations & calls"]);
  });
});

describe("task #709: days, the ticker, the tape and the empty states", () => {
  it("days are labelled from today; groups keep the newest-first order", () => {
    expect([dayLabel("2026-12-14", today), dayLabel("2026-12-13", today), dayLabel("2026-12-11", today), dayLabel("2025-12-31", today)])
      .toEqual(["Today · Mon 14 Dec", "Yesterday · Sun 13 Dec", "Fri 11 Dec", "Wed 31 Dec 2025"]);
    expect(groupByDay([item({ id: "a" }), item({ id: "b" }), item({ id: "c", date: "2026-12-13" })]).map((g) => [g.date, g.rows.length])).toEqual([["2026-12-14", 2], ["2026-12-13", 1]]);
    expect(fromOf("today", today)).toBe(today);
    expect(fromOf("7", today)).toBe("2026-12-07");
  });
  it("the ticker: the leaning filings, then up to 7 neutral ones", () => {
    const xs = [item({ id: "n1", tone: "neu" }), item({ id: "p", tone: "pos" }), ...Array.from({ length: 9 }, (_, i) => item({ id: "n" + (i + 2), tone: "neu" })), item({ id: "g", tone: "neg" })];
    expect(tickerOf(xs).map((i) => i.id)).toEqual(["p", "g", "n1", "n2", "n3", "n4", "n5", "n6", "n7"]);
  });
  it("the tape shows as many of the newest filings as fit (3px ticks, 2px gaps, days 24px apart and 64px wide at least)", () => {
    const one = Array.from({ length: 300 }, (_, i) => item({ id: String(i) }));
    expect(tapeFit(one, 1000)).toBe(199);   // one day: 64px holds the first 12, then 5px each: 64 + 187 × 5 = 999
    const daily = Array.from({ length: 30 }, (_, i) => item({ id: String(i), date: `2026-11-${String(30 - i).padStart(2, "0")}` }));
    expect(tapeFit(daily, 1000)).toBe(11);   // 11 days of 64 + 10 gaps of 24 = 944
  });
  it("every blank says why", () => {
    const base = { duration: "30" as const, scope: "top" as const, nScope: 1, newest: "2026-12-13", today, more: false, toneOn: false, filtered: false };
    expect(emptyText({ ...base, duration: "today" })).toBe("Nothing filed yet today — the newest filings are from yesterday.");
    expect(emptyText({ ...base, duration: "today", newest: "2026-12-11" })).toBe("Nothing filed yet today — the newest filings are from Fri 11 Dec.");
    expect(emptyText({ ...base, scope: "watch", nScope: 0 })).toBe("Your watchlist has no companies yet. Use Watch in the reader to follow a company's filings here.");
    expect(emptyText({ ...base, scope: "watch" })).toBe("No filings from your watchlist in these dates. Try a longer duration.");
    expect(emptyText({ ...base, toneOn: true, more: true })).toBe("No filing of this tone among those loaded. Load older filings, or pick another tone.");
    expect(emptyText({ ...base, filtered: true })).toBe("No filings match these filters.");
  });
  it("Play digest's hook is exported for the page (stepping is checked on the page)", () => { expect(typeof useDigest).toBe("function"); });
});

// Task #714 (the "Deck wall" pack, docs/DATA-CONTRACT.md and src/lib/calls.js): the site's API answer mapped to the pack's Call without inventing a
// field, the initials, the hover bar's words, the day grouping (undated calls one last group), the two filters the page runs itself (time, one day),
// "Show only this day" loading the whole day, and the quarter pills. Fails on the code before #714 (none of this existed).
import { describe, expect, it } from "vitest";
import type { Call } from "../lib/concalls";
import { cleanName, dayLabel, dayMissing, filedLabel, filterLocal, groupByDay, initials, isFiltered, quarterPills, toDeckCall } from "./calls";

// Three calls as GET /api/concalls returned them on 14 Dec 2026 (fields copied from the live answer, links shortened).
const TMB: Call = { id: "TMB|2026-12-10", symbol: "TMB", name: "Tamilnad Mercantile Bank Ltd", date: "2026-12-10", time: null, timeLabel: null, dateNote: null,
  timeNote: "Time not stated in the filings", kind: "Investor call", quarter: null, upcoming: false, schedule: null,
  listen: { letter: { link: "https://nsearchives.nseindia.in/corporate/tmb-rec.pdf", title: "Link of Recording", filed: "2026-12-10", pages: 1 } },
  transcript: { doc: { link: "https://nsearchives.nseindia.in/corporate/tmb-t.pdf", title: "Transcript", filed: "2026-12-10", pages: 11 } },
  ppt: { why: "No investor presentation filed with this call." }, summary: { source: "transcript", link: "https://nsearchives.nseindia.in/corporate/tmb-t.pdf" }, mine: null };
const CORDELIA: Call = { ...TMB, id: "CORDELIA|2026-12-09", symbol: "CORDELIA", name: "Waterways Leisure Tourism Ltd", date: "2026-12-09", kind: "Earnings call",
  schedule: { link: "https://nsearchives.nseindia.in/corporate/cordelia-meet.pdf", title: "Schedule of meet", filed: "2026-12-03", pages: 1 },
  listen: { why: "No recording link filed with the exchange for this call." }, transcript: { why: "Not filed yet." },
  summary: { why: "An AI summary is written from the call's transcript or presentation; neither is filed yet." } };
const PERSISTENT: Call = { ...TMB, id: "PERSISTENT|2026-12-08", symbol: "PERSISTENT", name: "Persistent Systems Limited", date: "2026-12-08", kind: "Earnings call",
  quarter: "Q2 FY27", time: "16:00", timeLabel: "04:00 PM", timeNote: null, schedule: null, listen: { why: "No recording." },
  ppt: { doc: { link: "https://nsearchives.nseindia.in/corporate/p.pdf", title: "Investor presentation", filed: "2026-12-08", pages: 46 } }, mine: "watchlist" };
const UNDATED: Call = { ...CORDELIA, id: "XYZ|none", symbol: "XYZ", name: "Xyz Industries Ltd", date: null, dateNote: "The filings do not state the call's date; first filed 30 Nov 2026." };

describe("task #714: the API answer as the pack's Call (DATA-CONTRACT)", () => {
  it("maps every field from the API, the name without 'Ltd', the type, the deck, the letter and the summary; blanks keep the server's reason", () => {
    const t = toDeckCall(TMB);
    expect(t).toMatchObject({ id: "TMB|2026-12-10", date: "2026-12-10", company: "Tamilnad Mercantile Bank", symbol: "TMB", type: "investor", quarter: null, time: null,
      hasDeck: false, deckUrl: null, hasAiSummary: true, note: null, upcoming: false, mine: null,
      intimationUrl: "https://nsearchives.nseindia.in/corporate/tmb-rec.pdf", letterKind: "recording",
      timeWhy: "Time not stated in the filings", deckWhy: "No investor presentation filed with this call.", summaryWhy: null });
    const c = toDeckCall(CORDELIA);
    expect(c).toMatchObject({ type: "earnings", hasAiSummary: false, intimationUrl: "https://nsearchives.nseindia.in/corporate/cordelia-meet.pdf", letterKind: "schedule",
      letterFiled: "2026-12-03", summaryWhy: "An AI summary is written from the call's transcript or presentation; neither is filed yet." });
    const p = toDeckCall(PERSISTENT);
    expect(p).toMatchObject({ company: "Persistent Systems", quarter: "Q2 FY27", time: "4:00 pm", hasDeck: true, deckUrl: "https://nsearchives.nseindia.in/corporate/p.pdf",
      deckPages: 46, intimationUrl: null, letterKind: null, mine: "watchlist" });
    expect(toDeckCall(UNDATED).note).toBe("The filings do not state the call's date; first filed 30 Nov 2026.");   // the amber note of the window
    expect(cleanName("Bajaj Finance Limited")).toBe("Bajaj Finance");
    expect(cleanName("Ltd")).toBe("Ltd");
  });

  it("initials: two letters for every name; one-word names use their first two (Coforge CO, UPL UP)", () => {
    expect(initials("Tamilnad Mercantile Bank")).toBe("TM");
    expect(initials("Coforge")).toBe("CO");
    expect(initials("UPL")).toBe("UP");
    expect(initials("L&T Finance")).toBe("LT");
  });

  it("the hover bar says what is filed", () => {
    expect(filedLabel({ hasDeck: true, hasAiSummary: true })).toBe("Deck + AI summary");
    expect(filedLabel({ hasDeck: true, hasAiSummary: false })).toBe("Deck only");
    expect(filedLabel({ hasDeck: false, hasAiSummary: true })).toBe("AI summary only");
    expect(filedLabel({ hasDeck: false, hasAiSummary: false })).toBe("Filing only");
  });
});

describe("task #714: day groups, Show only this day, the local filters", () => {
  const list = [TMB, UNDATED, CORDELIA, { ...CORDELIA, id: "B|2026-12-09", symbol: "B" }, PERSISTENT].map(toDeckCall);
  it("groups by day in the order given; the undated calls are one group, always last, and never split a day", () => {
    const g = groupByDay(list);
    expect(g.map((x) => [x.key, x.rows.length])).toEqual([["2026-12-10", 1], ["2026-12-09", 2], ["2026-12-08", 1], ["none", 1]]);
    expect(dayLabel(null)).toBe("Date not stated in the filing");
    expect(dayLabel("2026-12-10", new Date(2026, 11, 14))).toBe("Thu, 10 Dec");
    expect(dayLabel("2026-12-13", new Date(2026, 11, 14))).toBe("Yesterday · Sun, 13 Dec");
  });
  it("Show only this day keeps that day; Time stated keeps the calls whose filing states a time", () => {
    expect(filterLocal(list, { time: false, day: "2026-12-09" }).map((c) => c.symbol)).toEqual(["CORDELIA", "B"]);
    expect(filterLocal(list, { time: true, day: null }).map((c) => c.symbol)).toEqual(["PERSISTENT"]);
    expect(filterLocal(list, { time: false, day: null })).toHaveLength(5);
  });
  it("Show only this day shows the whole day: what is still to load is the server's count for that day minus the loaded calls", () => {
    expect(dayMissing("2026-12-09", list, { "2026-12-09": 5 })).toBe(3);
    expect(dayMissing("2026-12-09", list, { "2026-12-09": 2 })).toBe(0);
    expect(dayMissing("2026-12-09", list, undefined)).toBe(0);
  });
  it("Clear all shows whenever any filter is on", () => {
    const f = { q: "", kind: "", has: [], quarter: "", scope: "all", time: false, day: null };
    expect(isFiltered(f)).toBe(false);
    for (const p of [{ q: "bajaj" }, { kind: "Investor call" }, { has: ["ppt"] }, { quarter: "none" }, { scope: "portfolio" }, { time: true }, { day: "2026-12-09" }])
      expect(isFiltered({ ...f, ...p })).toBe(true);
  });
  it("quarter pills: the two quarters with the most calls (newest first), Not stated, the rest under More; a chosen quarter is always a pill", () => {
    const facet = [{ v: "Q3 FY27", n: 1 }, { v: "Q2 FY27", n: 1441 }, { v: "Q1 FY27", n: 347 }, { v: "Q2 FY26", n: 24 }, { v: "none", n: 274 }];
    expect(quarterPills(facet, "")).toEqual({ pills: ["Q2 FY27", "Q1 FY27", "none"], more: [{ v: "Q3 FY27", n: 1 }, { v: "Q2 FY26", n: 24 }] });
    expect(quarterPills(facet, "Q2 FY26").pills).toEqual(["Q2 FY27", "Q1 FY27", "Q2 FY26", "none"]);
    expect(quarterPills(undefined, "")).toEqual({ pills: [], more: [] });
  });
});

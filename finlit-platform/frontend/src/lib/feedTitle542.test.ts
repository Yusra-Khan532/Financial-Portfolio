// Task #542 (item 23, lines 38 and 118): exchange titles are tidied for display on News sentiments (and News & filings, which shares the rule):
// sentence case, no trailing full stop, no wrapping quotes, and a long or server-cut title ends at a word with "…".
import { describe, expect, it } from "vitest";
import { TITLE_CLIP, headline, tidyTitle } from "./feed";
import { cleanTitle } from "./filings";
import { unwrapQuotes } from "./format";
import { split } from "./marketEvents";

describe("task #542 item 23: tidyTitle", () => {
  it("drops wrapping quotes and the trailing full stop", () => {
    expect(tidyTitle("'Approval for Green Ammonia, Refining and Petrochemical Projects '.")).toBe("Approval for Green Ammonia, Refining and Petrochemical Projects");   // inside a run of capitalised words: kept as filed
    expect(tidyTitle("'Inaguration of new show rooms'.")).toBe("Inaguration of new show rooms");
    expect(tidyTitle("Please see attached Press Release.")).toBe("Please see attached press release");
    expect(tidyTitle("Appointment of Mr. A.")).toBe("Appointment of Mr. A.");   // an initial keeps its full stop
  });
  it("lowers Title Case filing words only; names stay as filed", () => {
    expect(tidyTitle("General Updates")).toBe("General updates");
    expect(tidyTitle("Amalgamation/Merger")).toBe("Amalgamation/merger");
    expect(tidyTitle("Outcome of the Meeting of the Board of Directors of Mitshi India Limited")).toBe("Outcome of the meeting of the Board of Directors of Mitshi India Limited");
    expect(tidyTitle("Acquisition of OGOEnergy India Private Limited")).toBe("Acquisition of OGOEnergy India Private Limited");
    expect(tidyTitle("Disclosure under Regulation 30 of SEBI (Listing Obligations and Disclosure Requirements)")).toBe("Disclosure under Regulation 30 of SEBI (Listing Obligations and Disclosure Requirements)");
    expect(tidyTitle("Intimation under Securities and Exchange Board of India")).toBe("Intimation under Securities and Exchange Board of India");
    expect(tidyTitle("Un-Audited Standalone Financial Results along with Limited Review Report")).toBe("Un-audited standalone financial results along with Limited Review Report");
  });
  it("a title filed in capitals reads in sentence case, abbreviations kept", () => {
    expect(tidyTitle("OUTCOME OF BOARD MEETING UNDER SEBI LODR")).toBe("Outcome of board meeting under SEBI LODR");
    expect(tidyTitle("AGM ON 12-08-2026")).toBe("AGM on 12-08-2026");
  });
  it("a long title ends at a word with …", () => {
    const long = "Intimation of the schedule of analysts and institutional investors meetings to be held over the coming weeks at various locations across India and abroad with funds";
    const out = tidyTitle(long);
    expect(out.length).toBeLessThanOrEqual(TITLE_CLIP + 1);
    expect(out.endsWith("…")).toBe(true);
    expect(long.startsWith(out.slice(0, -1))).toBe(true);
    expect(long.charAt(out.length - 1)).toBe(" ");   // cut at a word
  });
  it("a title the server already cut mid-word loses the broken word and gains …", () => {
    const desc = "Un-Audited Standalone Financial Results along with Limited Review Report of the Company for the 02nd quarter and half year ended September 30, 2026";
    const title = "Financial Results: " + desc.slice(0, TITLE_CLIP);
    expect(title.endsWith("September 3")).toBe(true);
    expect(headline({ title, category: "Financial Results" })).toBe("Un-audited standalone financial results along with Limited Review Report of the Company for the 02nd quarter and half year ended September…");
  });
  it("a cut that landed on a space (the server then strips it) is still read as cut", () => {
    const desc = "Disclosure under Regulation 30 of SEBI (Listing Obligations and Disclosure Requirements), Regulations 2015- Sponsor Support Undertaking for a subsidiary abroad";
    const cut = desc.slice(0, TITLE_CLIP), title = ("Updates: " + cut).replace(/[: ]+$/, "");
    expect(title.length).toBeLessThan("Updates: ".length + TITLE_CLIP);
    expect(headline({ title, category: "Updates" }).endsWith("…")).toBe(true);
  });
  it("a short whole title is never cut", () => {
    expect(headline({ title: "Allotment of 35000 securities pursuant to Non Convertible Securities", category: "Allotment" })).toBe("Allotment of 35000 securities pursuant to Non Convertible Securities");
  });
  it("a title whose closing quote the exchange cut away loses its opening quote too (seen live on /timeline)", () => {
    const desc = "'Disclosures under Regulation 29 of SEBI (Substantial acquisition of shares and takeovers) Regulations, 2011 for the sale of shares by the promoter group'";
    const out = tidyTitle(desc.slice(0, TITLE_CLIP), true);
    expect(out.startsWith("Disclosures under Regulation 29 of SEBI")).toBe(true);
    expect(out.endsWith("…")).toBe(true);
    expect(tidyTitle("'Board meeting outcome'")).toBe("Board meeting outcome");   // a whole quoted title is unchanged
    expect(tidyTitle("Company's AGM notice")).toBe("Company's AGM notice");         // an apostrophe is never taken for a quote
  });
});

describe("task #542 follow-up: wrapping quote marks go wherever filing titles are cleaned", () => {
  const HGS = "HGS (India) Limited has informed the Exchange regarding ''Regulation 8(2) of the SEBI (Prohibition of Insider Trading) Regulations, 2015.''";
  const BARE = "Regulation 8(2) of the SEBI (Prohibition of Insider Trading) Regulations, 2015";
  it("the HGS filing seen live reads without its doubled quotes on News sentiments and News & filings", () => {
    expect(headline({ title: HGS, category: "Updates" })).toBe(BARE);
  });
  it("…and in the company's filings list and the market events table", () => {
    expect(cleanTitle(HGS)).toBe(BARE + ".");
    expect(split({ description: HGS, category: "Updates" }).what).toBe(BARE + ".");
  });
  it.each([
    ["'Abc def'", "Abc def"], ['"Abc def"', "Abc def"], ["‘Abc def’", "Abc def"], ["“Abc def”", "Abc def"], ["''Abc def''", "Abc def"],
    ["'Abc def'.", "Abc def."], ["“Abc def", "Abc def"], ["Abc def", "Abc def"],
  ])("unwrapQuotes(%s) is %s", (raw, out) => { expect(unwrapQuotes(raw)).toBe(out); });
  it("quotes inside a title, and apostrophes, stay", () => {
    expect(unwrapQuotes('"Abc" and "Def"')).toBe('"Abc" and "Def"');
    expect(unwrapQuotes("'Company's results'")).toBe("Company's results");
    expect(unwrapQuotes("'Meeting with investors' representatives'")).toBe("Meeting with investors' representatives");
    expect(unwrapQuotes("Outcome of 'the Board' meeting")).toBe("Outcome of 'the Board' meeting");
  });
});

describe("task #793 (FinLit AI plan C5): the server's line for a filing", () => {
  it("is shown when the server made one, else the tidied title as before", () => {
    const e = { title: "Infosys Limited has informed the Exchange about Transcript", category: "Analysts/Institutional Investor Meet/Con. Call Updates" };
    expect(headline({ ...e, line: "Transcript of the earnings call" })).toBe("Transcript of the earnings call");
    expect(headline({ ...e, line: "  " })).toBe(headline(e));
    expect(headline({ ...e, line: null })).toBe(headline(e));
  });
});

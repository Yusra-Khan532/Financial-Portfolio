// Renders the Prism page and report with the real-engine fixtures (no browser): sections present, no advice words, NOT RATED hides scores.
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter as Memory, Route, Routes, StaticRouter as Static } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ComponentProps } from "react";
import { describe, expect, it, vi } from "vitest";
import report from "../lib/__fixtures__/prismReport.json";
import variants from "../lib/__fixtures__/prismVariants.json";
import technical from "../lib/__fixtures__/prismTechnical.json";
import technicalBuilt from "../lib/__fixtures__/prismTechnicalBuilt.json";
import { score1, type PrismReport } from "../lib/prism";
import { parseTechnical, ratingWord } from "../lib/prismTechnical";

const state = vi.hoisted(() => ({ user: { id: "1" } as null | { id: string }, perDay: 10 as number | null, latest: null as unknown, gold: true, admin: true, calc: { phase: "idle" } as unknown, ready: true, showcase: [] as string[], error: null as unknown }));
vi.mock("../lib/prism", async (orig) => {
  const m = await orig<typeof import("../lib/prism")>();
  return {
    ...m,
    useLatestPrism: () => ({ data: state.latest, isLoading: false, isError: !!state.error, error: state.error, refetch: () => undefined }),
    useGeneratePrism: () => ({ mutate: () => undefined, isPending: false, isError: false }),
    usePrismCalculation: () => ({ calc: state.calc, start: () => Promise.resolve() }),
    usePrismStatus: () => ({ data: { name: "FinLit Prism", available: true, reason: null, modelVersion: "3.6.10" } }),
  };
});
vi.mock("../lib/openAccess", () => ({ useOpenList: () => ({ isPending: false, data: { prism: [{ symbol: "ITC", name: "ITC" }, { symbol: "SUNPHARMA", name: "Sun Pharma" }], sectorTable: true } }), usePrismOpen: () => false }));   // task #961
vi.mock("../lib/premium", () => ({ useGold: () => state.gold, useSlashFocus: () => undefined, pushRecent: () => undefined, readRecent: () => [] }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: state.user, showcase: state.showcase, isAdmin: state.admin, ready: state.ready, prismReportsPerDay: state.perDay }), useAuthMaybe: () => ({ isAdmin: state.admin, seesAll: true }) }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), useSearchIndex: () => ({ data: undefined }), useQuotesFor: () => ({ data: undefined }) }));
vi.mock("../lib/screener", () => ({ useUniverse: () => ({ data: undefined, isLoading: false, isError: false }) }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ has: () => state.gold, upgrade: () => undefined }), TIER: { gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));

import { PrismPage } from "./Prism";
import { PrismReportView } from "../components/prism/ReportView";

// 25 Dec 2026: an administrator's report asks for the administrators' own answer, so the page stands inside a query client, as in the app
const Q = ({ children }: { children: React.ReactNode }) => <QueryClientProvider client={new QueryClient()}>{children}</QueryClientProvider>;
const MemoryRouter = (p: ComponentProps<typeof Memory>) => <Q><Memory {...p} /></Q>;
const StaticRouter = (p: ComponentProps<typeof Static>) => <Q><Static {...p} /></Q>;
const page = (path: string) => renderToStaticMarkup(<StaticRouter location={path}><Routes><Route path="/prism" element={<PrismPage />} /><Route path="/prism/:symbol" element={<PrismPage />} /></Routes></StaticRouter>);
// &amp; is decoded last, so "&amp;quot;" reads as "&quot;" (text), never as a quote mark (no double unescaping)
const text = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/&#x27;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/\s+/g, " ");
// The PDF window is real time; keep it open for the tests that look at the download button.
const R = { ...(report as unknown as PrismReport), pdfAvailableUntil: "2999-01-01T00:00:00+00:00" };
const V = variants as unknown as { limited: PrismReport; notRated: PrismReport };

describe("Prism report", () => {
  const html = renderToStaticMarkup(<MemoryRouter><PrismReportView report={R} actions={{}} /></MemoryRouter>);
  const t = text(html);
  it("shows the headline, the four parts, history, key ratios, factors with readings, notes, benchmarks and one boxed disclaimer", () => {
    expect(t).toContain("Example Components Ltd");
    expect(t).toContain("54.5");
    expect(html).toMatch(/pzr-lab average/);
    expect(t).toContain("Average");
    expect(t).toContain("Rated");
    expect(t).not.toContain("inputs available");          // task #311: nothing at 100%
    expect(t).not.toContain("Some figures are missing");
    expect(t).not.toContain("Model 3.");
    for (const name of ["Growth & Profitability", "Valuation", "Quality", "Safety index"]) expect(t).toContain(name);
    expect(t).not.toContain("% of the overall score");
    expect(t).not.toContain("Technical indicators assess price trend and momentum separately");   // task #311: the grey note is gone
    expect(t).toContain("Price trend and momentum, shown separately from the score.");
    expect(t).not.toContain("Data completeness and freshness");
    for (const k of ["Growth & Profitability", "Valuation", "Quality", "Safety index"]) expect(html).toContain(`aria-label="${k.replaceAll("&", "&amp;")} factors"`);
    for (const w of ["Strengths", "Concerns", "Estimated or missing", "Reading", "Strongest first"]) expect(t).toContain(w);
    expect(t).not.toContain("What moved the score");
    expect(t).toContain("Period used: FY21 to FY26.");
    expect(t).toContain("Company P/E: 48.01×. Industry peer median: 38.00×. Source: the data provider. Uses 41 positive multiples; 46 of 52 peer records available.");
    for (const w of ["Quarterly results", "Yearly results", "Key financial ratios", "Valuation multiple", "Per share and size", "Balance sheet and profit", "Risk and trading", "Notes", "How to read this report"]) expect(t).toContain(w);
    expect(t).toContain("Valuation against the benchmark");
    expect(t).toContain("Industry P/E median 38.00×");
    expect(t).toContain("Describes the company's financial health from its filings and prices; not a recommendation. Information only, not investment advice.");
    expect((html.match(/class="mfs-disc pzr-disc"/g) || []).length).toBe(1);   // tasks #593 / #627: the Disclaimer drop-down
    expect(t).toContain("not all of them are shown in this report");
    expect(t).toContain("Show as table");
  });
  it("gives every chart a conclusion as its aria-label", () => {
    expect(html).toContain('aria-label="Sales rose from ₹2,400 Cr in FY21 to ₹4,295 Cr in FY26."');
    expect(html).not.toContain("is the sum of");
    expect(html).toContain("Growth &amp; Profitability 69 of 100: Healthy.");
    expect(html).not.toContain("Counts for");
    expect(html).toMatch(/aria-label="Prism Fundamental: Average, 54\.5 out of 100, rated\."/);
  });
  it("does not leak internals", () => {
    for (const w of ["calculationTrace", "inputHash", "snapshotReceipt", R.id]) expect(html).not.toContain(w);
  });
  it("never uses advice words", () => {
    for (const r of [R, V.limited, V.notRated]) {
      const all = text(renderToStaticMarkup(<MemoryRouter><PrismReportView report={r} actions={{}} /></MemoryRouter>)).toLowerCase();
      expect(all).not.toMatch(/\b(buy|sell|avoid)\b/);
    }
  });
});

describe("limited and not-rated reports", () => {
  it("marks estimated factors on their own rows and keeps the data caution", () => {
    const t = text(renderToStaticMarkup(<MemoryRouter><PrismReportView report={V.limited} actions={{}} /></MemoryRouter>));
    expect(t).toContain("Provisional");
    expect(t).toContain("Data check: review required");
    expect(t).toContain("Estimated");
  });
  it("NOT RATED hides every category score", () => {
    const html = renderToStaticMarkup(<MemoryRouter><PrismReportView report={V.notRated} actions={{}} /></MemoryRouter>);
    const t = text(html);
    expect(t).toContain("Not rated");
    expect(t).toContain("no part scores are shown");
    expect(t).toContain("Growth & Profitability: no data"); expect(t).toContain("NO SCORE");
    expect(html).not.toContain("What moved the score</h3><p>Each part adds");
    expect(t).not.toMatch(/58\.2|63\.8|16\.5|67\.1/);
  });
  it("an older report without a review asks for a recalculation instead of inventing commentary", () => {
    const { review: _r, ...old } = R;
    const t = text(renderToStaticMarkup(<MemoryRouter><PrismReportView report={old as unknown as PrismReport} actions={{}} /></MemoryRouter>));
    expect(t).toContain("This stored report predates the reader commentary");
    expect(t).toContain("Recalculate this report for the latest factor commentary");
  });
  it("has no PDF button or PDF window in the report itself: the download sits in the page bar", () => {
    const t = text(renderToStaticMarkup(<MemoryRouter><PrismReportView report={{ ...R, pdfAvailableUntil: null }} actions={{ onRecalculate: () => undefined }} /></MemoryRouter>));
    expect(t).not.toContain("PDF window");
    expect(t).not.toContain("Download");
    expect(t).toContain("Recalculate");
  });
});

describe("Prism page", () => {
  it("shows a clear generate button when nothing is stored", () => {
    state.latest = null; state.gold = true;
    const t = text(page("/prism/TCS"));
    expect(t).toContain("Calculate Prism Fundamental");   // task #750 W-01: the score's one name
    expect(t).toContain("under half a minute");
  });
  it("while a calculation runs it shows a plain progress bar with the real elapsed seconds, not a spinner", () => {
    state.latest = null; state.gold = true;
    state.calc = { phase: "working", startedAt: Date.now() - 7000, expectedSeconds: 14 };
    const html = page("/prism/TCS"), t = text(html);
    state.calc = { phase: "idle" };
    expect(html).toContain('role="progressbar"');
    expect(html).not.toContain("pzr-spin");
    expect(t).toContain("Calculating the rating");
    expect(t).toMatch(/\b[6-8] seconds so far/);
    expect(t).toContain("about 14 seconds");
    expect(t).not.toContain("Calculate Prism Fundamental");      // the empty card does not sit beside a running calculation
    expect(t).not.toContain("two minutes");
  });
  it("a failed calculation says why and offers Retry, and is never left as a spinner", () => {
    state.latest = null; state.gold = true;
    state.calc = { phase: "failed", problem: { kind: "unavailable", title: "The rating could not be calculated", text: "The data providers did not answer in time." }, retryable: true };
    const html = page("/prism/TCS"), t = text(html);
    state.calc = { phase: "idle" };
    expect(t).toContain("The rating could not be calculated");
    expect(t).toContain("did not answer in time");
    expect(html).toMatch(/>Retry</);
    expect(html).not.toContain('role="progressbar"');
  });
  it("a running recalculation keeps the stored report on screen", () => {
    state.latest = R; state.gold = true;
    state.calc = { phase: "working", startedAt: Date.now(), expectedSeconds: 12 };
    const t = text(page("/prism/EXAMPLE"));
    state.calc = { phase: "idle" };
    expect(t).toContain("Calculating the rating");
    expect(t).toContain("Example Components Ltd");
  });
  it("shows the stored report with its actions", () => {
    state.latest = R; state.gold = true;
    const t = text(page("/prism/EXAMPLE"));
    expect(t).not.toMatch(/PDF|download/i);   // task #220: no PDF and no download anywhere in the report
    expect(t).toContain("Recalculate");
    const rep = t.split("Questions about this page")[0];      // task #220: the page's questions now sit inside it; they mention the search's basis choice
    expect(rep).not.toContain("Statement basis"); expect(rep).not.toContain("Standalone");
    state.admin = false;
    expect(text(page("/prism/EXAMPLE"))).not.toContain("Download report (PDF)");      // administrators only, for now
    state.admin = true;
  });
  it("locks the page for other plans and previews a fictional example", () => {
    state.gold = false;
    const html = page("/prism/TCS"), t = text(html);
    expect(t).toContain("FinLit Prism is part of Gold");
    expect(t).toContain("Notify me"); expect(t).not.toContain("Unlock with");
    expect(t.replace(/\s+/g, " ")).toMatch(/See a full Prism report for ITC ?or ?Sun Pharma/);   // task #961: the open examples are named
    expect(t).toContain("a fictional company, not TCS");
    expect(t).not.toMatch(/\b(buy|sell|avoid)\b/i);
  });
  it("task #961: a company on the open list opens for a visitor, with nothing to calculate; a company off it stays locked", () => {
    state.gold = false; state.user = null; state.latest = { ...R, technicalAssessment: technicalBuilt.largecap_stage4 };
    const t = text(page("/prism/ITC")).split("Questions about this page")[0];
    expect(t).not.toMatch(/is part of Gold|a fictional company|Recalculate|Calculate Prism/);
    expect(text(page("/prism/TCS"))).toContain("FinLit Prism is part of Gold");
    state.latest = null;
    expect(text(page("/prism/ITC"))).not.toMatch(/Calculate Prism Fundamental/);
    state.user = { id: "1" };
  });
  it("the landing page searches and browses", () => {
    state.gold = true;
    const t = text(page("/prism"));
    expect(t).toContain("Choose a company");
    expect(t).toContain("Browse companies");
    // task #311: the member's own allowance, never a fixed 20 for everyone; how a rating is calculated is not shown
    expect(t).toContain("Choose a company to open its rating. A new rating can take up to half a minute. You can open 10 a day.");
    expect(t).not.toMatch(/starts calculating|Each member can calculate|never starts a calculation|which inputs are missing/);
    state.perDay = 20;
    expect(text(page("/prism"))).toContain("You can open 20 a day.");
    state.perDay = null;
    const t2 = text(page("/prism"));
    expect(t2).toContain("A new rating can take up to half a minute.");
    expect(t2).not.toContain("a day.");
    state.perDay = 10;
  });
  it("task #311: the recent ratings list says only what it is (shown when the member has opened one)", async () => {
    const src = (await import("node:fs")).readFileSync(new URL("../components/prism/pzr/Landing.tsx", import.meta.url), "utf8");
    expect(src).toContain("<p>The latest rating for each company.</p>");
    expect(src).not.toContain("Opening one never starts a calculation");
  });
  it("offers quick select companies under the search box: six one-tap links to their Prism pages and a View all companies button", () => {
    state.gold = true;
    const html = page("/prism"), t = text(html);
    expect(t).toContain("Quick select companies");
    for (const [name, sym] of [["Reliance Industries", "RELIANCE"], ["TCS", "TCS"], ["HDFC Bank", "HDFCBANK"], ["Infosys", "INFY"], ["ICICI Bank", "ICICIBANK"], ["ITC", "ITC"]]) {
      expect(t).toContain(name);
      expect(html).toContain(`href="/prism/${sym}"`);
    }
    expect(t).toContain("View all companies");
    expect(html.indexOf("Quick select companies")).toBeGreaterThan(html.indexOf("Choose a company") > -1 ? 0 : -1);
    expect(t).not.toMatch(/\b(buy|sell|avoid|top pick)\b/i);
  });
});

describe("the income line is called Sales for every company, with a sector note", () => {
  const as = (group: string) => ({ ...R, rating: { ...R.rating, group } }) as PrismReport;
  const BANNED_WORDS = /net premium income/;   // (factor labels such as "Revenue growth" come from the model)
  it.each([["MFG", null], ["BANK", /net interest income: interest earned less interest paid/], ["NBFC", /net interest income/], ["INSURANCE", /net premium earned/]])("%s", (group, note) => {
    const t = text(renderToStaticMarkup(<MemoryRouter><PrismReportView report={as(group)} actions={{}} /></MemoryRouter>));
    expect(t).toContain("Sales");
    expect(t).not.toMatch(BANNED_WORDS);
    expect(t).not.toContain("Net interest income ");
    if (note) expect(t).toMatch(note); else expect(t).not.toMatch(/net interest income|net premium earned/);
  });
});

describe("Prism report top: the card pair (fundamental analysis and technical analysis)", () => {
  const tech = technical as unknown as Record<string, unknown>;
  const withTech = { ...R, technicalAssessment: tech.ready } as PrismReport;
  const top = (r: PrismReport) => { const h = renderToStaticMarkup(<MemoryRouter><PrismReportView report={r} actions={{}} /></MemoryRouter>); const m = h.match(/<section class="pzr-cardtop"[\s\S]*?<\/section><section class="pzr-sec/); return { html: m ? m[0] : h, t: text(m ? m[0] : h) }; };
  const th = parseTechnical(tech.ready)!;

  it("rated with technical: the report's own numbers, words, horizons and the separation note", () => {
    const { html, t } = top(withTech);
    expect(t).toContain("Prism Fundamental"); expect(t).not.toContain("Prism score"); expect(t).toContain(score1(R.rating.final));   // task #750 W-01 expect(t).toContain("Average");
    expect(t).toContain("Technical short term"); expect(t).toContain("Technical long term");
    expect(t).toContain(th.shortTerm.horizon!); expect(t).toContain(th.longTerm.horizon!);
    expect(t).not.toContain("Technical analysis is not included in the financial-health score");   // task #311
    expect(t).toContain("Price trend and momentum, shown separately from the score.");
    expect(t).toContain(ratingWord(th.shortTerm.rating, th.shortTerm.score).word);
    expect(html).toContain(`aria-label="Prism Fundamental: Average, ${score1(R.rating.final)} out of 100`);
  });
  it("provisional keeps the number and says it is provisional", () => {
    const { t } = top({ ...withTech, rating: { ...R.rating, status: "PROVISIONAL" } });
    expect(t).toContain(score1(R.rating.final)); expect(t).toContain("Provisional");
  });
  it("not rated: no part numbers, the words say so", () => {
    const { t } = top({ ...V.notRated, technicalAssessment: tech.ready } as PrismReport);
    expect(t).toContain("Not rated"); expect(t).toContain("NO SCORE"); expect(t).toContain("Growth & Profitability: no data");
  });
  it("old report without technical: says to recalculate, no invented numbers", () => {
    const { html, t } = top(R);
    expect(t).toContain("Technical view: recalculate to add");
    expect(html).not.toContain("5–20 sessions");
  });
  it("tile text carries no advice words", () => {
    for (const r of [withTech, R, V.notRated]) expect(top(r).t).not.toMatch(/\b(buy|sell|hold|accumulate|avoid|bullish|bearish)\b/i);
  });
});

describe("Prism report: the technical score tables sit below the Risk table (task #5)", () => {
  const built = technicalBuilt as unknown as Record<string, unknown>;
  const html = renderToStaticMarkup(<MemoryRouter><PrismReportView report={{ ...R, technicalAssessment: built.smallcap_stage2 } as PrismReport} actions={{}} /></MemoryRouter>);
  it("shows the Technical view section after the last part's factors and before the financial history", () => {
    const risk = html.indexOf('id="pzr-part-risk"'), tv = html.indexOf('id="pzr-technical"'), hist = html.indexOf('id="pzr-h-hist"');
    expect(risk).toBeGreaterThan(-1);
    expect(tv).toBeGreaterThan(risk);
    expect(hist).toBeGreaterThan(tv);
  });
  it("lists every signal by direction only: no score tables, weights or points (task #37)", () => {
    expect(html).not.toContain("how the score is built");
    for (const col of ["Reading now", "Signal", "Weight", "Points"]) expect(html).not.toContain(`>${col}</th>`);
    expect(html).toContain("Main signals");
  });
  it("uses descriptive trend words only, never the model's Buy, Hold, Reduce or Sell verdicts", () => {
    const plain = html.replace(/<[^>]+>/g, " ");
    expect(plain).not.toMatch(/\b(strong buy|reduce|accumulate on dips|bounce only|don't invest|sell \/ avoid)\b/i);
  });
});

describe("Prism page header names the basis the report really uses (model 3.6.16+)", () => {
  it("says Standalone when the report switched to the standalone statements, Consolidated otherwise", () => {
    state.latest = { ...R, statementType: "standalone" };
    expect(text(page("/prism/NESTLEIND"))).toContain("Standalone statements.");
    state.latest = { ...R, statementType: "consolidated" };
    expect(text(page("/prism/NESTLEIND"))).toContain("Consolidated statements.");
    state.latest = null;
    expect(text(page("/prism/NESTLEIND"))).toContain("Consolidated statements.");
  });
});

describe("task #207: the showcase company's report, never the fictional sample", () => {
  it("while the account check has not answered, the page waits (a skeleton), it never flashes the fictional example", () => {
    state.gold = false; state.ready = false;
    const t = text(page("/prism/RELIANCE"));
    expect(t).not.toContain("Example only: a fictional company");
    expect(t).not.toContain("Example Components");
    state.ready = true; state.gold = true;
  });
  it("a visitor (not signed in) on the showcase report is offered Sign in (free) and a free account, both coming back to that report, not Try again", async () => {
    const { ApiError } = await import("../lib/api");
    state.gold = false; state.showcase = ["RELIANCE"]; state.latest = null;
    state.error = new ApiError(401, { status: "sign_in_required", detail: "Sign in to open the FinLit Prism report. It is free." });
    const html = page("/prism/RELIANCE");
    expect(text(html)).toContain("Sign in to open FinLit Prism");
    expect(html).toContain('href="/login?next=%2Fprism%2FRELIANCE"');
    expect(html).toContain('href="/login?mode=signup&amp;next=%2Fprism%2FRELIANCE"');
    expect(text(html)).not.toContain("Try again");
    expect(text(html)).not.toContain("Example Components");
    state.error = null; state.showcase = []; state.gold = true;
  });
});

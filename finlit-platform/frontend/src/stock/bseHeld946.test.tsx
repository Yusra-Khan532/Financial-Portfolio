// @vitest-environment jsdom
// Task #946: a company listed only on BSE says up to which day its BSE filings are held; one on NSE reads as before.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import type { Events } from "../lib/api";
import { CompanyFilings, NewsSection } from "./NewsSection";

const TEXT = "This company's filings go to BSE, not NSE. FinLit holds BSE filings up to 10 Dec 2026, and newer ones are not here yet. A filing missing here does not mean the company filed nothing.";
const EV = { actions: [], announcements: [
  { date: "2026-09-29", time: null, category: "Board Meeting", description: "Outcome of the board meeting of the company", link: "https://www.bseindia.com/xml-data/corpfiling/AttachLive/a.pdf" },
  { date: "2026-08-20", time: null, category: "Press Release", description: "Press release on a new order received by the company", link: null }] } as unknown as Events;

const show = (el: React.ReactElement, bse: boolean) => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } });
  qc.setQueryData(["stock", "544467", "/trading"], { symbol: "544467", matched: true, ...(bse ? { bseFilings: { heldUntil: "2026-12-10", missing: true, text: TEXT } } : {}) });
  return render(<QueryClientProvider client={qc}><MemoryRouter>{el}</MemoryRouter></QueryClientProvider>).container.textContent || "";
};
afterEach(cleanup);

describe("BSE-only companies (#946)", () => {
  it("the company page's section: the day, and BSE as the place of the filings", () => {
    const t = show(<NewsSection e={EV} name="Zz Depository Ltd" symbol="544467" bse={{ heldUntil: "2026-12-10", missing: true, text: TEXT }} />, true);
    expect(t).toContain(TEXT);
    expect(t.replace(TEXT, "")).not.toContain("NSE");   // nowhere but in the sentence itself
  });
  it("the filings list: what FinLit holds, never what the company's latest filing was", () => {
    const t = show(<CompanyFilings e={EV} name="Zz Depository Ltd" symbol="544467" />, true);
    expect(t).toContain(TEXT);
    expect(t).toMatch(/FinLit holds 2 filings Zz Depository made with BSE since 20 Aug( 2026)?, the newest held of 29 Sep( 2026)?\./);
    expect(t).not.toMatch(/has made|the latest on/);
    expect(t).toContain("Source: BSE corporate announcements");
  });
  it("an empty list says it too", () => {
    expect(show(<CompanyFilings e={{ actions: [], announcements: [] } as unknown as Events} name="Zz" symbol="544467" />, true)).toContain(TEXT);
  });
  it("a company on NSE is unchanged", () => {
    const t = show(<CompanyFilings e={EV} name="Zz Depository Ltd" symbol="544467" />, false);
    expect(t).not.toContain("go to BSE");
    expect(t).toContain("has made 2 filings with NSE since");
    expect(t).toContain("Source: NSE corporate announcements");
  });
});

// @vitest-environment jsdom
// Task #786: a ratio term's own page shows "Example from listed companies" from GET /api/glossary/{term}/examples, in the words the crawler page
// prints (backend seo.term_examples): dated, with the working, the source and a link to each company; nothing when there is no example or on an
// error; asked only on a term with a formula. Made-up companies and figures.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";

const calls: string[] = [];
let reply: () => Promise<unknown> = async () => ({});
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), apiGet: (p: string) => { calls.push(p); return reply(); } }));
import { GlossExamples, sayDay, type GlossAnswer } from "./GlossExamples";
import { GlossaryPage } from "../../pages/Glossary";

const ANSWER: GlossAnswer = {
  term: "return-on-equity-roe", title: "Example from listed companies", asOf: "2026-12-18",
  rule: "Companies are picked by a fixed rule, not for their result: the largest listed company by market value in each sector, taking the first two sectors whose company has every stored figure this formula needs.",
  note: "These figures describe what each company reported; they are not a recommendation. Information only, not investment advice.",
  examples: [{ symbol: "ZZALPHA", name: "Alpha Made-up Industries", sector: "Made-up Sector One", result: "20.7%",
    inputs: [{ label: "Net profit, FY27 (year ended 31 Mar 2027)", value: "₹150 crore" }, { label: "Shareholders' equity at the end of FY27", value: "₹750 crore" }],
    working: "Average equity = (₹750 crore + ₹700 crore) ÷ 2 = ₹725 crore. ROE = ₹150 crore ÷ ₹725 crore × 100 = 20.7%.",
    sentence: "Alpha Made-up Industries' ROE for FY27 works out to 20.7%.", source: "Alpha Made-up Industries' consolidated annual results as stored by FinLit." }],
};

const wrap = (ui: React.ReactNode, path = "/") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter>
  </QueryClientProvider>);

beforeEach(() => { calls.length = 0; reply = async () => ANSWER; });
afterEach(cleanup);

describe("Example from listed companies", () => {
  it("draws each company's dated figures, the working, the source and a link, in the crawler page's words", async () => {
    wrap(<GlossExamples id="return-on-equity-roe" />);
    const box = await screen.findByRole("region", { name: "Example from listed companies" });
    expect(calls).toEqual(["/api/glossary/return-on-equity-roe/examples"]);
    expect(box.textContent).toContain(`Worked out on 18 Dec 2026 from figures FinLit stores. ${ANSWER.rule}`);
    const one = within(box).getByRole("article", { name: "Alpha Made-up Industries (ZZALPHA)" });
    expect(within(one).getByRole("heading", { level: 3 }).textContent).toBe("Alpha Made-up Industries (ZZALPHA), Made-up Sector One");
    expect(one.textContent).toContain("Net profit, FY27 (year ended 31 Mar 2027): ₹150 crore");
    expect(one.textContent).toContain(`Working: ${ANSWER.examples[0].working}`);
    expect(one.textContent).toContain(`${ANSWER.examples[0].sentence} Source: ${ANSWER.examples[0].source}`);
    expect(within(one).getByRole("link").getAttribute("href")).toBe("/stocks/ZZALPHA");
    expect(box.textContent).toContain(ANSWER.note);
  });

  it("draws nothing when the term has no example, or when the answer fails", async () => {
    reply = async () => ({ ...ANSWER, examples: [] });
    const a = wrap(<GlossExamples id="return-on-equity-roe" />);
    await waitFor(() => expect(calls.length).toBe(1));
    expect(a.container.textContent).toBe("");
    cleanup(); calls.length = 0;
    reply = async () => { throw new Error("down"); };
    const b = wrap(<GlossExamples id="return-on-equity-roe" />);
    await waitFor(() => expect(calls.length).toBe(1));
    expect(b.container.textContent).toBe("");
  });

  it("says the day as the crawler page does", () => {
    expect(sayDay("2026-12-18")).toBe("18 Dec 2026");
    expect(sayDay("2027-03-01")).toBe("1 Mar 2027");
    expect(sayDay(null)).toBe("");
  });

  it("is on the own page of a term with an example, and is not asked for any other term", async () => {
    const routes = <Routes><Route path="/glossary/:id" element={<GlossaryPage />} /></Routes>;
    wrap(routes, "/glossary/return-on-equity-roe");
    expect(await screen.findByRole("region", { name: "Example from listed companies" })).toBeTruthy();
    expect(calls.filter((c) => c.includes("/examples"))).toEqual(["/api/glossary/return-on-equity-roe/examples"]);
    cleanup(); calls.length = 0;
    wrap(routes, "/glossary/loan-spread");   // a formula, but no stored figures to work it on
    await screen.findByRole("heading", { level: 1 });
    expect(calls.filter((c) => c.includes("/examples"))).toEqual([]);
  });
});

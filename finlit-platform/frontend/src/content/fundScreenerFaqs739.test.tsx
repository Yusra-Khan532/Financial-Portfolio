// @vitest-environment jsdom
// Task #739 (Chinmay Jain, 14 Dec 2026): "Mutual fund screener page lacks questions about this page we need to add that like it is in other pages at the
// bottom". /funds/screener had no set in the FAQ list, so the layout's "Questions about this page" (components/PageFaqs.tsx, placed under every page by
// components/Layout.tsx) found nothing for its address and drew nothing. These tests would have caught that, and pin the answers to what the page does.
import { afterEach, describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { MF_SCREENER_FAQ } from "./fundScreenerFaqs";
import { HUB_FAQS, faqForPath, faqHref } from "../lib/pageFaqs";
import { PageFaqs } from "../components/PageFaqs";
import { FaqsPage } from "../pages/Faqs";
import { faqPoints } from "../lib/faqPoints";
import { PRESET_GROUPS } from "../lib/mfScreen";
import { LABELS } from "../lib/mfScoreUp";
import { COLOUR_KEY } from "../mf/screen/Results";
import { plansFrom } from "../lib/planNames";

afterEach(cleanup);
const read = (p: string) => readFileSync(resolve(__dirname, "..", p), "utf8");
const answer = (start: string) => MF_SCREENER_FAQ.items.find((it) => it.q.startsWith(start))!.a;

describe("task #739: the Mutual fund screener has its own questions", () => {
  it("its address finds the set (a trailing slash, a query or letter case aside); the neighbouring fund pages keep theirs", () => {
    for (const p of ["/funds/screener", "/funds/screener/", "/funds/screener?group=equity&page=2", "/Funds/Screener#faq"]) expect(faqForPath(p)?.id, p).toBe("mutual-fund-screener");
    expect(faqForPath("/funds")?.id).toBe("mutual-funds");
    expect(faqForPath("/funds/insights")?.id).toBe("fund-industry-trends");
    expect(faqForPath("/funds/123")).toBeNull();
    expect(faqHref(MF_SCREENER_FAQ)).toBe("/funds/screener");
  });

  it("the page's bottom shows the site's standard \"Questions about this page\" box with every question", () => {
    render(<MemoryRouter initialEntries={["/funds/screener"]}><PageFaqs /></MemoryRouter>);
    const box = document.getElementById("faq")!;
    expect(box).toBeTruthy();
    expect(box.textContent).toContain("Questions about this page");
    expect(box.textContent).toContain(`Mutual fund screener ${MF_SCREENER_FAQ.items.length} questions`);
    const qs = within(box).getAllByRole("button").filter((b) => b.hasAttribute("aria-controls")).map((b) => b.textContent!.trim());
    expect(qs).toEqual(MF_SCREENER_FAQ.items.map((it) => it.q));
    expect(box.textContent).toContain("Information only, not investment advice.");
    expect(within(box).getByRole("link", { name: "All FAQs" }).getAttribute("href")).toBe("/faq");
  });

  it("the layout draws it under the page: the screener is not one of the pages that place their own copy", () => {
    expect(read("components/Layout.tsx")).toContain("<PageDisclaimer /><Suspense fallback={null}><PageFaqs /></Suspense>");   // S6 (task #666): loaded after the first view
    expect(read("components/PageFaqs.tsx")).not.toMatch(/OWN_PLACE[^\n]*"\/funds\/screener"/);
    expect(read("pages/MfScreener.tsx")).not.toContain("<PageFaqs");
  });

  it("the All FAQs hub lists it under Mutual funds & ETFs, straight after Mutual funds", () => {
    const ids = HUB_FAQS.map((f) => f.id);
    expect(ids.indexOf("mutual-fund-screener")).toBe(ids.indexOf("mutual-funds") + 1);
    render(<MemoryRouter><FaqsPage /></MemoryRouter>);
    const block = document.getElementById("mutual-fund-screener")!;
    expect(block.closest("section")!.getAttribute("aria-label")).toBe("Mutual funds & ETFs");
    expect(within(block).getByRole("link", { name: "Mutual fund screener" }).getAttribute("href")).toBe("/funds/screener");
    expect(screen.getAllByText("Mutual fund screener").length).toBeGreaterThan(0);
  });

  it("is written like every other set: questions end in a question mark, answers read as whole points", () => {
    expect(MF_SCREENER_FAQ.items.length).toBeGreaterThanOrEqual(8);
    expect(new Set(MF_SCREENER_FAQ.items.map((it) => it.q)).size).toBe(MF_SCREENER_FAQ.items.length);
    for (const it of MF_SCREENER_FAQ.items) {
      expect(it.q.endsWith("?"), it.q).toBe(true);
      expect(it.a, it.q).not.toMatch(/\s{2}|\n/);
      const p = faqPoints(it.a);
      expect(p.join(" "), it.q).toBe(it.a);
      for (const x of p) expect(x, it.q).toMatch(/^[^a-z]/);
    }
  });

  it("describes, never advises", () => {
    const text = MF_SCREENER_FAQ.items.map((it) => it.q + " " + it.a).join(" ");
    expect(text).not.toMatch(/\b(buy|sell|hold|reduce|avoid|accumulate|target|best|multibagger|top pick|you should|we recommend|guarantee\w*)\b/i);
    expect(answer("Does the screener tell me")).toMatch(/^No\. .*Information only, not investment advice\.$/);
  });

  it("names no layout, so the words hold wherever the filters sit", () => {
    const text = MF_SCREENER_FAQ.items.map((it) => it.a).join(" ");
    expect(text).not.toMatch(/\b(on the left|on the right|at the top|top bar|side panel|left panel|sidebar)\b/i);
  });

  it("the answers match the page: the preset groups, the score's band words and plans, the colour key, the no-data box, Find a filter, Save screen", () => {
    expect(answer("What are the preset screens")).toContain(`grouped as ${PRESET_GROUPS.slice(0, -1).map((g) => g.label).join(", ")} and ${PRESET_GROUPS.at(-1)!.label}.`);
    expect(answer("What is the Mutual Fund Score")).toContain(`${LABELS.slice(0, -1).join(", ")} or ${LABELS.at(-1)}`);
    expect(answer("Which plan shows")).toContain(`part of the ${plansFrom("gold").join(" and ")} plans`);
    expect(read("pages/MfScreener.tsx")).toContain('const gold = has("gold");');
    for (const col of ["Volatility 3 yrs", "Biggest fall", "Rank 3 yrs"]) { expect(COLOUR_KEY).toContain(col); expect(answer("What do the coloured")).toContain(col); }
    expect(read("mf/screen/RangeFilter.tsx")).toContain("Include funds with no data");
    expect(answer("How do the number filters")).toContain("“Include funds with no data”");
    expect(read("mf/screen/Panel.tsx")).toContain('placeholder="Find a filter, e.g. ELSS"');
    expect(read("pages/MfScreener.tsx")).toMatch(/\.slice\(0, 8\);\s*\n\s*setSaved/);
    expect(answer("Can I compare")).toContain("up to eight");
  });

  it("every reason the score service gives for a missing score is covered", () => {
    const api = read("../../backend/finlit/mfscore/api.py");
    const reasons = [...api.slice(api.indexOf("NOT_SCORED = {"), api.indexOf("}", api.indexOf("NOT_SCORED = {"))).matchAll(/"(\w+)": "/g)].map((m) => m[1]);
    expect(reasons).toEqual(["idcw", "inactive", "no_plan", "etf_no_price", "etf_not_offered", "not_yet"]);
    const a = answer("Why does a fund show no score");
    for (const bit of ["no scored Growth option of the same plan", "stopped publishing NAVs", "plan (Direct or Regular) is not stated", "exchange price history is not loaded yet", "ETF the score does not cover", "daily score run has not reached it yet", "“not rated”"]) expect(a).toContain(bit);
  });
});

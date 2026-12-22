// @vitest-environment jsdom
// Task #656 (team review, 12 Dec 2026), Mutual funds item 4: "The accordion at the bottom (What is IDCW? · Direct or Regular: what differs? · What is
// the Mutual Fund Score? · What is an exit load?) is an FAQ. Move these answers to the site FAQ page (/faq) under a Mutual funds heading. On /funds,
// keep one collapsed "Questions about this page" line with an "All FAQs" link". The four sat at the foot of every fund's page (/funds/<code>).
import { cleanup, fireEvent, render } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PageFaqs } from "../components/PageFaqs";
import { FUND_PAGE_QUESTIONS } from "../content/fundPageFaqs";
import { PAGE_FAQS } from "../content/pageFaqs";
import { MUTUAL_FUNDS_FAQ, SITE_FAQS, faqForPath } from "../lib/pageFaqs";
import { FaqsPage } from "../pages/Faqs";

const src = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");
const wide = (on: boolean) => vi.stubGlobal("matchMedia", (q: string) => ({ matches: on ? /min-width/.test(q) : /max-width/.test(q), media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} }));
beforeEach(() => { wide(true); Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("task #656: the fund page's Common questions move to the site FAQ", () => {
  it("the four answers, word for word, join the Mutual funds set; the PDF-built list itself is untouched", () => {
    expect(FUND_PAGE_QUESTIONS.map((x) => x.q)).toEqual(["What is IDCW?", "Direct or Regular: what differs?", "What is the Mutual Fund Score?", "What is an exit load?"]);
    expect(MUTUAL_FUNDS_FAQ.title).toBe("Mutual funds");
    expect(MUTUAL_FUNDS_FAQ.items.slice(-4)).toEqual(FUND_PAGE_QUESTIONS);
    const before = PAGE_FAQS.find((f) => f.id === "mutual-funds")!;
    expect(MUTUAL_FUNDS_FAQ.items).toHaveLength(before.items.length + 4);
    const other = (f: { id: string }) => f.id !== "mutual-funds" && f.id !== "news-filings";   // task #752: the merged News & filings page has its own set
    expect(SITE_FAQS.filter(other)).toEqual(PAGE_FAQS.filter(other));
  });

  it("/faq lists them under the Mutual funds heading", () => {
    render(<MemoryRouter><FaqsPage /></MemoryRouter>);
    const block = document.getElementById("mutual-funds")!;
    expect(block.querySelector("h3")!.textContent).toContain("Mutual funds");
    const qs = [...block.querySelectorAll("button[aria-controls]")].map((b) => b.textContent!.trim());
    for (const x of FUND_PAGE_QUESTIONS) expect(qs.some((t) => t.startsWith(x.q))).toBe(true);
  });

  it("/funds keeps one collapsed line, at every width, with an All FAQs link", () => {
    render(<MemoryRouter initialEntries={["/funds"]}><PageFaqs /></MemoryRouter>);
    const line = document.querySelector(".pfq-fold.pfq-card > .pfq-line")!, b = line.querySelector("button.pfq-tog")!;
    const box = document.getElementById(b.getAttribute("aria-controls")!)!;
    expect([b.getAttribute("aria-expanded"), box.hidden]).toEqual(["false", true]);
    expect(b.textContent).toContain("Questions about this page");
    expect(box.getAttribute("hidden")).toBe("until-found");                  // task #671: find-in-page still reaches the shut questions ...
    fireEvent(box, new Event("beforematch"));                                // ... and a match opens the line
    expect([b.getAttribute("aria-expanded"), box.hidden]).toEqual(["true", false]);
    fireEvent.click(b);
    expect([b.getAttribute("aria-expanded"), box.hidden]).toEqual(["false", true]);
    fireEvent.click(b);
    expect([b.getAttribute("aria-expanded"), box.hidden]).toEqual(["true", false]);
    expect(b.querySelector("a")).toBeNull();                                 // task #671: the link is beside the button, never inside it
    const all = line.querySelector(":scope > a.pfq-all")!;                      // in the line itself, besides the one at the foot of the open box
    expect(all.textContent).toBe("All FAQs");
    expect(all.getAttribute("href")).toBe("/faq#mutual-funds");
  });

  it("the site's [hidden] rule leaves until-found to the browser (task #671), with no more weight than before", () => {
    expect(src("styles/finlit.css")).toContain('[hidden]:where(:not([hidden="until-found"])) { display: none !important; }');
  });

  it("the fund page shows one folded line in their place, opening the same set", () => {
    const s = src("mf/report/sectionsB.tsx");
    expect(s).not.toContain('<h3 className="msr-h3 msr-mt">Common questions</h3>');
    expect(s).not.toContain("What is an exit load?");
    // task #751 A3: the line is its own block at the page's foot (FundReport.tsx, after the disclaimer), no longer inside section 09
    expect(s).toContain("export function FundFaqLine()");
    expect(src("mf/report/FundReport.tsx")).toMatch(/<Disclaimer r=\{r\} \/>\n\s*<FundFaqLine \/>/);
    expect(s).toContain("<PageFaqs faq={MUTUAL_FUNDS_FAQ} fold={{ open, onOpen: setOpen }} allLink />");
    render(<MemoryRouter initialEntries={["/funds/122639"]}><PageFaqs faq={MUTUAL_FUNDS_FAQ} fold={{ open: false, onOpen: () => {} }} allLink /></MemoryRouter>);
    expect(document.querySelector(".pfq-line .pfq-tog")!.textContent).toContain(`Questions about this page · ${MUTUAL_FUNDS_FAQ.items.length}`);
    expect(document.querySelector(".pfq-line > a.pfq-all")!.getAttribute("href")).toBe("/faq#mutual-funds");
  });

  it("no other page picks the set up by mistake", () => {
    expect(faqForPath("/funds")!.id).toBe("mutual-funds");
    expect(faqForPath("/funds/122639")).toBeNull();
    expect(faqForPath("/funds/screener")!.id).toBe("mutual-fund-screener");   // task #739: the screener has its own set now, never the Mutual funds one
  });
});

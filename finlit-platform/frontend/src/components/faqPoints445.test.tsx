// @vitest-environment jsdom
// Task #445 (the team, 28 Nov 2026): "why in the answers provided so much blank space is there / make the answers in bullet points and use the blank space for
// every faq that is present across all the pages". Every Questions box shows an answer as its own sentences, one point each, across the box's full width.
import { afterEach, describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { PAGE_FAQS } from "../content/pageFaqs";
import { DISCOVER_FAQ } from "../content/discoverFaqs";
import { MF_SCREENER_FAQ } from "../content/fundScreenerFaqs";
import { MI_FAQ } from "../pages/MyInvestments";
import { MF_PORTFOLIO_FAQ } from "../content/mfPortfolioFaqs";
import { MY_PORTFOLIO_FAQ } from "../content/myPortfolioFaqs";
import { GLOSSARY_FAQ } from "../content/glossaryFaqs";
import { ETF_PORTFOLIO_FAQ, setEtfLimit } from "../content/etfPortfolioFaqs";
import { PRISM_Q } from "../content/reportFaqPlan";
import { faqPoints, sentencesOf } from "../lib/faqPoints";
import { FaqAccordion } from "./PageFaqs";

afterEach(cleanup);
const read = (p: string) => readFileSync(resolve(__dirname, "..", p), "utf8");

describe("an answer as points (task #445)", () => {
  it("splits at sentence ends only: not inside a decimal, an abbreviation or before a lower-case word", () => {
    expect(sentencesOf("Returns are 12.5% a year. SIP returns are XIRR.")).toEqual(["Returns are 12.5% a year.", "SIP returns are XIRR."]);
    expect(sentencesOf("Compare indices, e.g. Nifty 50 and Bank. Rs. 500 is the floor.")).toEqual(["Compare indices, e.g. Nifty 50 and Bank.", "Rs. 500 is the floor."]);
    expect(sentencesOf("Marked “Stopped publishing.” Choose Status to leave them out.")).toEqual(["Marked “Stopped publishing.”", "Choose Status to leave them out."]);
    expect(sentencesOf("See the 3Y avg. option.")).toEqual(["See the 3Y avg. option."]);
    expect(sentencesOf("Is it new? Yes! It is (since Nov). ₹100 crore is the cut.")).toEqual(["Is it new?", "Yes!", "It is (since Nov).", "₹100 crore is the cut."]);
  });
  it("keeps a very short sentence with the one after it, so every point says something", () => {
    expect(faqPoints("No. It shows what companies report. It is information only.")).toEqual(["No. It shows what companies report.", "It is information only."]);
    expect(faqPoints("One sentence only.")).toEqual(["One sentence only."]);
    expect(faqPoints("A full first point here. Gold only.")).toEqual(["A full first point here. Gold only."]);   // a short last one joins the point before
  });
  it("never rewords, adds or drops anything: the points of every answer on the site, joined, are the answer as written", () => {
    const sets = [...PAGE_FAQS, DISCOVER_FAQ, MF_SCREENER_FAQ, MI_FAQ, MF_PORTFOLIO_FAQ, MY_PORTFOLIO_FAQ, GLOSSARY_FAQ, ETF_PORTFOLIO_FAQ, { items: [PRISM_Q] }];
    // the method page's own questions, read from its source (it keeps them as [question, answer] pairs)
    const mfs = [...read("pages/MfScoreMethod.tsx").matchAll(/\["([^"]+\?)", "((?:[^"\\]|\\.)+)"\]/g)].map((m) => ({ q: m[1], a: JSON.parse(`"${m[2]}"`) as string }));
    expect(mfs.length).toBeGreaterThan(2);
    let multi = 0, all = 0;
    for (const items of [...sets.map((f) => f.items), mfs]) for (const it of items) {
      all++;
      const p = faqPoints(it.a);
      expect(p.join(" "), it.q).toBe(it.a.replace(/\s+/g, " ").trim());
      for (const x of p) expect(x, it.q).toMatch(/^[^a-z]/);              // no point starts mid-sentence
      if (p.length > 1) multi++;
    }
    expect(all).toBeGreaterThan(240);
    expect(multi).toBeGreaterThan(140);                                     // most answers have two or more sentences
    setEtfLimit(15);                                                        // the ETF answer read with a member's own limit splits the same way
    expect(faqPoints(ETF_PORTFOLIO_FAQ.items[0].a).at(-1)).toBe("Your plan holds up to 15 ETFs.");
    setEtfLimit(null);
  });
  it("the accordion shows a list of points for a multi-sentence answer and a plain line for a one-sentence one", () => {
    const faq = { id: "t445", title: "Test", section: "Tools", routes: ["/t"], items: [
      { q: "Which funds are listed?", a: "Schemes from AMFI's NAV files. Every scheme is listed when the page opens. A few fund houses are not listed." },
      { q: "What is a folio?", a: "An investor's account in a scheme." }] };
    render(<MemoryRouter><FaqAccordion faq={faq} /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: "Expand all" }));
    const [a1, a2] = screen.getAllByRole("region");
    expect([...a1.querySelectorAll("ul.pfq-pts > li")].map((li) => li.textContent)).toEqual(["Schemes from AMFI's NAV files.", "Every scheme is listed when the page opens.", "A few fund houses are not listed."]);
    expect(a1.textContent).toBe(faq.items[0].a);                              // copied or read out, the answer is as written
    expect(a2.querySelector("ul")).toBeNull();
    expect(a2.querySelector("p.pfq-p1")!.textContent).toBe("An investor's account in a scheme.");
  });
  it("uses the box's full width: no reading-width cap on an answer, points as a bulleted list", () => {
    const css = read("styles/pagefaqs.css").replace(/\/\*[\s\S]*?\*\//g, "");
    const rule = (sel: string) => css.split("\n").filter((l) => l.startsWith(sel + " {")).join("\n");
    expect(rule(".pfq-a p")).not.toMatch(/max-width/);
    expect(rule(".pfq-pts")).toMatch(/list-style: disc/);
    expect(rule(".pfq-pts")).not.toMatch(/max-width/);
    // on a phone the folded card is the only frame: the box inside it keeps no border, background or side gutter of its own
    // (task #607: the rule now holds at every width, so it is no longer inside the phone media query; on a phone it applies as before)
    const phone = css.match(/(?:^|\n)\.pfq-fold\.pfq-card \.pfq-in \{([^}]*)\}/);
    expect(phone, "phone rule for the box inside the folded card").not.toBeNull();
    expect(phone![1]).toMatch(/width: auto/);
    expect(phone![1]).toMatch(/padding: 0 0 16px/);
    expect(phone![1]).toMatch(/border: 0/);
  });
  it("the two pages with their own Questions lists show points too (the Mutual Fund Score method and the browser extension)", () => {
    expect(read("pages/MfScoreMethod.tsx")).toMatch(/<FaqAnswer text=\{a\} \/>/);
    // its one-line answer outranks the page's 80ch paragraph cap (".mfs-method .card p"), so it too runs the card's full width
    expect(read("styles/mf.css")).toMatch(/\.mfs-method \.mfu-faq \.pfq-p1 \{[^}]*max-width: none/);
    const ext = read("pages/BrowserExtension.tsx");
    expect(ext.match(/<details><summary>[^<]+<\/summary><ul className="pfq-pts">/g)).toHaveLength(4);   // the fifth answer is one sentence
  });
});

// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { DcfIntro } from "./DcfIntro";

afterEach(cleanup);
const BANNED = /\b(buy|buying|sell|hold|reduce|avoid|accumulate|target|best)\b/i;

describe("the DCF calculator introduction", () => {
  it("explains what a DCF is, five steps and six results, and is closed at the start (task #302), remembered per member", () => {
    localStorage.clear();
    const { container } = render(<DcfIntro />);
    expect(container.querySelector("details")?.hasAttribute("open")).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Show" }));
    expect(container.querySelector("details")?.hasAttribute("open")).toBe(true);
    expect(localStorage.getItem("finlit.dcf.intro.guest")).toBe("open");
    expect(screen.getByText("What is a DCF?")).toBeTruthy();
    const steps = within(container.querySelector("ol.dcf-steps:not(.dcf-what)")!).getAllByRole("listitem");
    expect(steps.length).toBe(5);
    expect(steps[0].textContent).toMatch(/Choose a company/); expect(steps[4].textContent).toMatch(/Review the working/);
    expect(container.querySelectorAll(".dcf-get li").length).toBe(6);
  });
  it("task #442: 'What is a DCF?' is six numbered points in the steps' own form, its sentences kept; the three headings are bolder; the six results line up three by two", () => {
    const { container } = render(<DcfIntro open onOpenChange={() => {}} />);
    const what = container.querySelector("ol.dcf-steps.dcf-what")!;
    const pts = within(what as HTMLElement).getAllByRole("listitem");
    expect(pts).toHaveLength(6);
    for (const li of pts) { expect(li.querySelector("b")!.textContent!.length).toBeGreaterThan(3); expect(li.querySelector("span")!.textContent).toMatch(/\.$/); }
    const text = pts.map((li) => li.querySelector("span")!.textContent).join(" ");
    // the old two paragraphs' facts, all still there
    for (const f of ["estimates what a business is worth today from the cash it is expected to generate", "free cash flow (FCF)", "discounted back to today at the return you require, called the discount rate",
      "depends entirely on the assumptions you set", "A different growth rate or discount rate gives a different answer", "the sensitivity grid and the three scenarios"]) expect(text).toContain(f);
    expect(container.querySelector(".dcf-intro-grid > div > p")).toBeNull();               // no paragraph left beside the points
    expect([...container.querySelectorAll(".dcf-get li")].map((li) => li.textContent)).toEqual(["Intrinsic value per share", "Price against estimated value", "Bear, Base and Bull cases", "Sensitivity grid", "Year-wise cash flow and terminal value", "Full calculation and assumptions"]);
    const css = readFileSync(resolve(__dirname, "../styles/dcf.css"), "utf8");
    expect(css).toMatch(/\.dcf-intro h3 \{[^}]*font: var\(--ui-fw-bold\)[^}]*color: var\(--text\)/);
    expect(css).toMatch(/\.dcf-get \{[^}]*grid-template-columns: repeat\(3, minmax\(0, 1fr\)\)[^}]*grid-auto-rows: 1fr/);
    expect(css).toMatch(/\.dcf-get li \{[^}]*border: 1\.5px solid var\(--frame\)/);
    expect(css).toMatch(/max-width: 820px\) \{[^\n]*\.dcf-get \{ grid-template-columns: repeat\(2, minmax\(0, 1fr\)\); \}/);
  });
  it("describes a calculation and never advises: no advice words, and the required sentence is there", () => {
    const { container } = render(<DcfIntro />);
    expect(container.textContent).not.toMatch(BANNED);
    expect(container.textContent).toContain("Describes the company's financial health from its filings and prices; not a recommendation. Information only, not investment advice.");
  });
  it("the DCF page and its words no longer call a price a 'buy price'", () => {
    for (const f of ["../pages/Dcf.tsx", "../lib/dcf.ts"]) expect(readFileSync(new URL(f, import.meta.url), "utf8"), f).not.toMatch(/buy price/i);
  });
});

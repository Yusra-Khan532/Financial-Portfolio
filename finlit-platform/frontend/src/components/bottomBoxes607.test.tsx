// @vitest-environment jsdom
// Task #607 (team, 7 Dec 2026, /dashboard): "see we have a box alignment issue at every bottom page of questions / add a disclamer box just like we have
// in mutual fund section". Before: on a computer the dashboard's folded questions card kept a framed box inside it, inset at the sides but not at the
// bottom, so the two bottom lines met (the phone rule that drops the inner frame applied below 860px only); and the Disclaimer box sat below the
// page's sources line, 70px away from the questions, not straight under them as on the Mutual fund and portfolio pages.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { PageDisclaimer } from "./PageDisclaimer";

const read = (p: string) => readFileSync(new URL(p, import.meta.url), "utf8");
const faqCss = read("../styles/pagefaqs.css").replace(/\/\*[\s\S]*?\*\//g, "");
const discCss = read("../styles/pagedisc593.css").replace(/\/\*[\s\S]*?\*\//g, "");
const dash = read("../pages/Dashboard.tsx");

describe("task #607: one box for the questions, the Disclaimer straight under them", () => {
  it("the folded questions card drops the inner box's frame at every width, not only on a phone", () => {
    const top = faqCss.replace(/@media[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}/g, "");   // the rules outside any media query
    const rule = top.match(/\.pfq-fold\.pfq-card \.pfq-in \{([^}]*)\}/);
    expect(rule, "an unconditional rule").not.toBeNull();
    for (const d of ["border: 0", "background: none", "width: auto", "box-shadow: none"]) expect(rule![1]).toContain(d);
  });
  it("the dashboard draws the Disclaimer box right after its questions and before the sources line", () => {
    const faq = dash.indexOf("<PageFaqs inline />"), disc = dash.indexOf("<PageDisclaimer inline />"), fine = dash.indexOf('className="dsh-fine"');
    expect(faq).toBeGreaterThan(0);
    expect(disc).toBeGreaterThan(faq);
    expect(fine).toBeGreaterThan(disc);
  });
  it("drawn by the page, the box is the Mutual fund drop-down, marked as the page's own so the layout's copy hides", () => {
    const { container } = render(<MemoryRouter initialEntries={["/dashboard"]}><main><PageDisclaimer inline /></main></MemoryRouter>);
    const s = container.querySelector("section.pgd593.is-in")!;
    expect(s).not.toBeNull();
    expect(s.hasAttribute("data-own-disc")).toBe(true);
    expect(s.querySelector("details.mfs-disc .mfs-disc-k")?.textContent).toBe("Disclaimer");
    expect(discCss).toMatch(/main:has\(\[data-own-disc\][^)]*\)\) > \.pgd593 \{ display: none; \}/);
  });
  it("the layout's own box is unchanged: not marked, so other pages keep it", () => {
    const { container } = render(<MemoryRouter initialEntries={["/screener"]}><main><PageDisclaimer /></main></MemoryRouter>);
    const s = container.querySelector("section.pgd593")!;
    expect(s.classList.contains("is-in")).toBe(false);
    expect(s.hasAttribute("data-own-disc")).toBe(false);
  });
  it("in the dashboard column it takes the column's width with no extra margin", () => {
    expect(discCss).toMatch(/\.pgd593\.is-in \{ margin: 0; max-width: none; \}/);
    expect(discCss).toMatch(/\.pgd593\.is-in \.pgd593-in \{ width: auto; \}/);
  });
});

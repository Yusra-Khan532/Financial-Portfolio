// @vitest-environment jsdom
// Task #516 (the team, on the Sortino page's Methodology: "you can see how whitespace takes over when we click on any box so we need to counter this and
// see how can everything can be aligned properly. come up with a solution for it"; the Sharpe page shares the component). The cards were two to a row,
// so opening one stretched its row and left an empty block under the closed card beside it (325px on a computer, measured on the live page). Now: one
// full-width list at every width, so nothing sits beside an open card; the open card's text starts under its title with one readable right edge; and an
// Open all / Close all control in the section head.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast: vi.fn() }) }));
import { SharpeRatioCalculator, SortinoRatioCalculator } from "./RiskRatioCalculators";

const page = (kind: "sharpe" | "sortino") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={[`/${kind}-ratio-calculator?k=r&f=12&y=5&d=1%2C-2%2C3%2C4%2C5%2C5%2C6%2C6%2C66`]}>{kind === "sharpe" ? <SharpeRatioCalculator /> : <SortinoRatioCalculator />}</MemoryRouter>
  </QueryClientProvider>);
const sec = () => document.querySelector('[data-snav="method"]') as HTMLElement;
const cards = () => [...sec().querySelectorAll("details.rrc-mc")] as HTMLDetailsElement[];
const css = readFileSync(resolve(__dirname, "../styles/risk-ratios.css"), "utf8");
const noComments = (t: string) => t.replace(/\/\*[\s\S]*?\*\//g, "");
const rule = (sel: string) => { const t = noComments(css); const i = t.indexOf("\n" + sel + " {"); expect(i, sel).toBeGreaterThan(-1); return t.slice(i, t.indexOf("}", i)); };

beforeEach(() => { window.scrollTo = vi.fn() as never; });
afterEach(() => { cleanup(); localStorage.clear(); });

describe("task #516: no whitespace beside an open card", () => {
  it("the cards are one full-width column at every width: no two-to-a-row grid, and no breakpoint that brings one back", () => {
    expect(rule(".rrc-method")).toContain("grid-template-columns: minmax(0, 1fr)");
    expect(rule(".rrc-method")).not.toMatch(/repeat\(/);
    const t = noComments(css);
    for (const m of t.matchAll(/[^{}]*\.rrc-method[^{}-][^{}]*\{([^{}]*)\}/g)) expect(m[1]).not.toMatch(/repeat\(\s*[2-9]/);
  });
  it("the same six cards in the same order, all closed at the start, on both pages", () => {
    for (const kind of ["sortino", "sharpe"] as const) {
      page(kind);
      expect(cards().map((c) => c.querySelector("summary b")!.textContent)).toEqual(kind === "sortino"
        ? ["Sortino ratio formula", "Excess return", "Downside deviation", "MAR, annualisation and periodic returns", "A worked example", "Things to know"]
        : ["Sharpe ratio formula", "Excess return", "Standard deviation", "Risk-free rate, annualisation and periodic returns", "A worked example", "Things to know"]);
      expect(cards().every((c) => !c.open)).toBe(true);
      expect(cards().every((c) => c.parentElement === cards()[0].parentElement)).toBe(true);   // one list, no columns
      cleanup();
    }
  });
  it("everything aligned: an open card's text starts under its title (16 + 28 + 12 = 56px) with one right edge; a phone uses the card's full width", () => {
    expect(rule(".rrc-mc-b")).toContain("padding: 0 16px 16px 56px");
    expect(rule(".rrc-mc-b > *")).toContain("max-width: 900px");
    expect(noComments(css)).toMatch(/@media \(max-width: 720px\) \{[^@]*\.rrc-mc-b \{ padding-left: 16px; \}/);
  });
});

describe("task #516 upgrade: Open all / Close all", () => {
  it("sits in the Methodology head, opens every card, then closes every card; its label and aria-expanded follow the cards", () => {
    page("sortino");
    const head = sec().querySelector(".rrc-mhead") as HTMLElement;
    expect(within(head).getByRole("heading", { level: 2 }).textContent).toBe("Methodology");
    expect(head.textContent).toContain("Open any card for the maths.");
    const b = within(head).getByRole("button", { name: "Open all" });
    expect(b.getAttribute("aria-expanded")).toBe("false");
    expect(b.getAttribute("aria-controls")).toBe("rrc-mlist");
    expect(document.getElementById("rrc-mlist")).toBe(cards()[0].parentElement);
    fireEvent.click(b);
    expect(cards().every((c) => c.open)).toBe(true);
    expect(b.textContent).toBe("Close all");
    expect(b.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(b);
    expect(cards().every((c) => !c.open)).toBe(true);
    expect(b.textContent).toBe("Open all");
  });
  it("follows cards opened one by one: Close all once the last one is open, Open all again when one closes", () => {
    page("sharpe");
    const b = screen.getByRole("button", { name: "Open all" });
    for (const c of cards()) { c.open = true; fireEvent(c, new Event("toggle")); }
    expect(b.textContent).toBe("Close all");
    cards()[2].open = false; fireEvent(cards()[2], new Event("toggle"));
    expect(b.textContent).toBe("Open all");
  });
  it("on a phone the button goes under the line, at the start; the head keeps the section's heading id for the section bar", () => {
    expect(noComments(css)).toMatch(/@media \(max-width: 720px\) \{[^@]*\.rrc-mhead \{ grid-template-columns: minmax\(0, 1fr\); \}\s*\.rrc-page \.rrc-mall \{ grid-column: 1; grid-row: auto; justify-self: start; \}/);
    page("sortino");
    expect(sec().getAttribute("aria-labelledby")).toBe("rrc-method-h");
    expect(document.getElementById("rrc-method-h")!.textContent).toBe("Methodology");
  });
});

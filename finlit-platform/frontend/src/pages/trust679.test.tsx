// @vitest-environment jsdom
// Task #679 (search pipeline S11): /editorial-policy, /corrections and /data-sources, which answered 404 on 12 Dec 2026 (pages/Trust.tsx).
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { CorrectionsPage, DataSourcesPage, EditorialPolicyPage, TRUST_LINKS, TRUST_NOTE, TRUST_PAGES, type TrustKey } from "./Trust";
import { About } from "./About";
import { panel } from "../lib/pageFeedback";
import TRUST from "../content/trust.json";

afterEach(() => { cleanup(); panel.set(null); });
const VIEWS: [TrustKey, () => React.JSX.Element][] = [["editorial-policy", EditorialPolicyPage], ["corrections", CorrectionsPage], ["data-sources", DataSourcesPage]];
const ADVICE = /\b(buy|sell|hold|reduce|avoid|accumulate|target|best|should|top pick|multibagger|undervalued|overvalued)\b/i;

describe("the trust pages (task #679)", () => {
  for (const [k, View] of VIEWS) {
    it(`${k}: one H1, every card under its own H2 with its lines, the See also and How FinLit works links, the note and the title`, () => {
      render(<MemoryRouter><View /></MemoryRouter>);
      const pg = TRUST_PAGES[k];
      expect(screen.getAllByRole("heading", { level: 1 }).map((h) => h.textContent)).toEqual([pg.h1]);
      for (const s of pg.sections) {
        const card = screen.getByRole("heading", { level: 2, name: s.heading }).closest("section")!;
        for (const x of s.lines) expect(within(card).getByText(x)).toBeTruthy();
      }
      for (const l of pg.see) expect(screen.getAllByRole("link", { name: l.label }).some((a) => a.getAttribute("href") === l.to)).toBe(true);
      const more = screen.getByRole("navigation", { name: "How FinLit works" });
      expect(within(more).getAllByRole("link").map((a) => a.getAttribute("href"))).toEqual(TRUST_LINKS.map((l) => l.to).filter((to) => to !== `/${k}`));
      expect(screen.getByText(TRUST_NOTE)).toBeTruthy();
      expect(document.title).toBe(`${pg.title} · FinLit`);
      expect(document.body.textContent!.replace(/it does not recommend/g, "")).not.toMatch(ADVICE);
    });
  }

  it("the corrections page opens Raise a Query and links to Contact", () => {
    render(<MemoryRouter><CorrectionsPage /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: /Raise a Query/ }));
    expect(panel.get()).toBe("query");
    expect(screen.getByRole("link", { name: "Contact the team" }).getAttribute("href")).toBe("/contact");
  });

  it("About links the three pages under How we publish", () => {
    render(<MemoryRouter><About /></MemoryRouter>);
    for (const a of TRUST.about) expect(screen.getByRole("link", { name: new RegExp(a.label) }).getAttribute("href")).toBe(a.to);
  });

  it("the footer (desktop and phone) links the three pages", () => {
    const layout = readFileSync("src/components/Layout.tsx", "utf8"), phone = readFileSync("src/components/mobile/MobileApp.tsx", "utf8");
    for (const [to, label] of [["/editorial-policy", "Editorial policy"], ["/corrections", "Corrections"], ["/data-sources", "Data sources"]]) {
      expect(layout).toContain(`<Link to="${to}">${label}</Link>`);
      expect(phone).toContain(`<Link to="${to}">${label}</Link>`);
    }
  });
});

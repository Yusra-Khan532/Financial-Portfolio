// @vitest-environment jsdom
// Task #660 (the 13 Dec UI/UX pack), pull request B: the fund page's Compare button and band labels, Learn's Today boxes, the 404 heading, the
// Seasonality heading, members' names, and the words the pack lists (N-12). The Glossary's 50-at-a-time list is in pages/Glossary.test.tsx; the
// All FAQs hub without the option chain is in lib/pageFaqs.test.tsx; the home page without "laptop" is in landing/golive553.test.tsx.
import { readFileSync } from "node:fs";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
vi.mock("./lib/title", () => ({ useDocTitle: () => undefined }));
import { NotFound } from "./pages/Legal";
import { personName } from "./lib/personName";

afterEach(cleanup);
const src = (p: string) => readFileSync(new URL(p, import.meta.url), "utf8");

describe("31-g1: the fund page's Compare mutual funds button", () => {
  it("opens Mutual fund compare with this fund in slot 1 (it scrolled 11,191 px down to 'AMC and Non-AMC'), with its name remembered for the slot", () => {
    const t = src("./mf/report/FundReport.tsx");
    expect(t).toContain('<Link className="msr-btn primary" to={`/funds/compare?ids=${d.code}`} onClick={() => rememberName(d.code, displayName(d.name))}>Compare mutual funds</Link>');
    expect(t).not.toContain('onClick={() => go("compare")}>Compare mutual funds');
    expect(src("./mf/compare548/Page.tsx")).toMatch(/parseIds\(sp\.get\("ids"\)\)/);   // the compare page reads ?ids=
  });
});

describe("31-d2: the score bands' names are read on the page background", () => {
  it("the names sit in their own row under the bar, not inside the coloured bands, in the darker text colour", () => {
    const t = src("./mf/report/sectionsA.tsx");
    expect(t.split("\n").find((l) => l.includes('className="msr-bands"'))).not.toMatch(/<em>/);
    expect(t).toContain('<div className="msr-bandl" aria-hidden="true">{SCORE_BANDS.map(([n, a, b]) => <span key={n} style={{ width: `${b - a}%` }}>{n}</span>)}</div>');
    const css = src("./styles/mfreport546.css");
    expect(css).toMatch(/\.msr \.msr-scale \.msr-bandl span \{[^}]*color: var\(--msr-t2\);/);
    expect(css).not.toMatch(/\.msr-bands em/);
  });
});

describe("35-d2: Learn's Today boxes", () => {
  it("each box ends where its content ends, and a long column shows 8 rows and Show all (N)", () => {
    expect(src("./styles/learn640.css")).toMatch(/\.kh-cols3 \{ display: grid; grid-template-columns: repeat\(3, minmax\(0, 1fr\)\); gap: 14px; align-items: start; \}/);
    const t = src("./learn/LearnHub.tsx");
    expect(t).toMatch(/const CAP = 8;/);
    expect(t).toContain("calRows.slice(0, CAP)");
    expect(t).toContain("h.for_you.docs.slice(0, CAP)");
    expect(t).toContain("`Show all (${n})`");
  });
});

describe("N-13: headings", () => {
  it("the 404 page has an h1 'Page not found'", () => {
    render(<MemoryRouter><NotFound /></MemoryRouter>);
    expect(screen.getByRole("heading", { level: 1, name: "Page not found" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Go home" })).toBeTruthy();
  });
  it("Seasonality's New badge sits beside the h1, not inside it", () => {
    const t = src("./p1/season/Seasonality.tsx");
    expect(t).toContain('<div className="p1-h1row"><h1 className="p1-h1">Seasonality and cycles</h1><NewTag of="seasonality" className="p1-new" /></div>');
  });
  it("a name typed all in lower case is shown capitalised; a name with capitals is left as typed", () => {
    expect(personName("pranjal jain")).toBe("Pranjal Jain");
    expect(personName("  asha   rao ")).toBe("Asha Rao");
    expect(personName("Rahul D'Souza")).toBe("Rahul D'Souza");
    expect(personName("deSilva")).toBe("deSilva");
    expect(personName(null)).toBe("");
    expect(src("./pages/Account.tsx")).toContain('{personName(user.name) || "Your account"}');
    expect(src("./components/header/PhoneMenu.tsx")).toContain('{personName(user.name) || "Your account"}');
  });
});

describe("N-12: words", () => {
  it("'tag' is 'label' on the Global Desk's methodology and sources pages and the story card", () => {
    for (const f of ["./pages/WorldMethodology.tsx", "./pages/WorldSources.tsx", "./components/world/ImpactCard.tsx"]) {
      const shown = src(f).split("\n").filter((l) => !/^\s*(\/\/|\*|\/\*)/.test(l)).join("\n");
      expect(shown, f).not.toMatch(/\b(the|a|its|desk's) tags?\b|\btagged and\b|Its tags|How the tags/);
    }
  });
  it("no 'the provider' in the FinLit Prism report's benchmark note or the glossary", () => {
    expect(src("./components/prism/pzr/Health.tsx")).not.toMatch(/The provider does not specify/);
    expect(src("./content/glossary.json")).not.toMatch(/the provider's figure/);
  });
});

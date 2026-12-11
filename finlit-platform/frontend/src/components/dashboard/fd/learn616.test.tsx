// @vitest-environment jsdom
// Task #616, pack 13 (Learn and Shortcuts): Learn (half): the glossary's term of the day (the header's Word of the Day), its meaning, formula and where to
// find it on FinLit, the next thing to learn for the persona, the "Explain the numbers" switch and the bookmarks; its term link opens the glossary.
// Shortcuts (off by default): six tiles, each also in the top menu. Sideways scroll, clipping and console errors at 1440 / 1280 / 1024 / 390 px are
// checked in a real browser (screenshots in the pull request).
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { TERMS, termOfTheDay, type Term } from "../../../lib/glossary";
import { LearnBody, ShortcutsBody, learnNote, type Gloss } from "./Learn";
import { NEXT, nextFor, tiles } from "../../../lib/fdLearn";
import { FD_BY, FD_OWN, FD_PEOPLE, fdPreset } from "../../../lib/fdLayout";

afterEach(cleanup);
const WITH_ALL = TERMS.find((t) => t.formula && t.where?.length && !t.where.some((w) => w.href.includes("{company}")))!;
const WITH_FINLIT = TERMS.find((t) => !t.where?.length && t.finlit)!;
const BARE = TERMS.find((t) => !t.where?.length && !t.finlit && !t.formula)!;
const g = (term: Term | null, failed = false): Gloss => ({ term, terms: TERMS, failed });
const show = (term: Term | null, person = "long", explain = false, onExplain = vi.fn(), failed = false) => {
  render(<MemoryRouter><LearnBody g={g(term, failed)} person={person} explain={explain} onExplain={onExplain} /></MemoryRouter>);
  return onExplain;
};

describe("task #616 pack 13 · Learn", () => {
  it("today's term is the header's Word of the Day; the line under the title names its topic", () => {
    const t = termOfTheDay();
    expect(learnNote(t)).toBe(`Term of the day · ${t.topic[0].toUpperCase()}${t.topic.slice(1)}`);
    expect(learnNote(null)).toBe("Term of the day");
  });
  it("the term, its meaning, its formula and where to find it on FinLit; the term link opens it in the glossary", async () => {
    show(WITH_ALL);
    const h = screen.getByRole("heading", { level: 3, name: WITH_ALL.term });
    expect(h.textContent).toBe(WITH_ALL.term);
    expect(within(h).getByRole("link").getAttribute("href")).toBe(`/glossary/${encodeURIComponent(WITH_ALL.id)}`);
    expect(screen.getByText(WITH_ALL.meaning)).toBeTruthy();
    expect(await screen.findByRole("group", { name: `Formula: ${WITH_ALL.formula}` })).toBeTruthy();
    const where = document.querySelector(".fd-lr-wl")!;
    expect([...where.querySelectorAll("a")].map((a) => a.getAttribute("href"))).toEqual(WITH_ALL.where!.map((w) => w.href));
    expect([...where.querySelectorAll("b")].map((b) => b.textContent)).toEqual(WITH_ALL.where!.map((w) => `${w.label}:`));
    expect(screen.getByRole("link", { name: "Open the glossary →" }).getAttribute("href")).toBe("/glossary");
  });
  it("a place with a query to type shows the query, as the glossary card does", () => {
    const t = TERMS.find((x) => x.where?.some((w) => w.code))!, w = t.where!.find((x) => x.code)!;
    show(t);
    const li = [...document.querySelectorAll(".fd-lr-wl li")].find((x) => x.querySelector("b")!.textContent === `${w.label}:`)!;
    expect(li.querySelector("code")!.textContent).toBe(w.code);
    expect(li.textContent).toBe(`${w.label}: type ${w.code} to ${w.text.replace(/^type it to /, "")} Open →`);
  });
  it("a term with no FinLit page of its own: How FinLit measures it, or a line that says it has none", () => {
    show(WITH_FINLIT);
    expect(document.querySelector(".fd-lr-w")!.textContent).toBe(`Where to find itHow FinLit measures it: ${WITH_FINLIT.finlit}`);
    cleanup();
    show(BARE);
    expect(document.querySelector(".fd-lr-w")!.textContent).toBe("Where to find itIt has no page of its own on FinLit; its glossary card explains it in full.");
    expect(document.querySelector(".fd-lr-f")).toBeNull();      // no formula, no formula box
  });
  it("the next thing to learn follows the persona; a layout changed by hand takes the default's", () => {
    for (const p of Object.keys(FD_PEOPLE)) {
      show(BARE, p);
      const a = document.querySelector(".fd-lr-nx a")!;
      expect([a.textContent, a.getAttribute("href")]).toEqual([`${NEXT[p as keyof typeof NEXT].label} →`, NEXT[p as keyof typeof NEXT].href]);
      cleanup();
    }
    expect(nextFor("own")).toEqual(NEXT.long);
    expect(NEXT.start).toEqual({ label: "What FinLit Prism measures", href: "/prism" });
  });
  it("Explain the numbers on every card is a switch for the whole dashboard", () => {
    const on = show(BARE, "long", false);
    const sw = screen.getByRole("switch", { name: "Explain the numbers on every card" });
    expect(sw.getAttribute("aria-checked")).toBe("false");
    fireEvent.click(sw);
    expect(on).toHaveBeenCalledWith(true);
  });
  it("the bookmarks stay (task #315), and the loading and failed states say so", () => {
    show(BARE);
    expect(screen.getByRole("region", { name: "Your bookmark" })).toBeTruthy();
    cleanup();
    show(null);
    expect(screen.getByText("Loading today's term…")).toBeTruthy();
    cleanup();
    show(null, "long", false, vi.fn(), true);
    expect(screen.getByText("The glossary could not be loaded. Try again in a moment.")).toBeTruthy();
  });
});

describe("task #616 pack 13 · Shortcuts", () => {
  it("six tiles in the pack's order, each with a real line, and the note that all are in the top menu", () => {
    render(<MemoryRouter><ShortcutsBody alerts={0} companies={5712} terms={TERMS.length} /></MemoryRouter>);
    expect([...document.querySelectorAll(".fd-sk-t")].map((a) => [a.querySelector("b")!.textContent, a.querySelector("small")!.textContent, a.getAttribute("href")])).toEqual([
      ["Alerts", "None set by you yet", "/alerts"], ["Screener", "Narrow 5,712 companies", "/screener"], ["Stress Lab", "Crude, rupee and rate shocks", "/research/stress-lab"],
      ["DCF calculator", "Value from your assumptions", "/dcf"], ["Compare companies", "Side by side", "/compare"], ["Glossary", `${TERMS.length.toLocaleString("en-IN")} terms in plain words`, "/glossary"]]);
    expect(screen.getByText("Every shortcut is also in the top menu.")).toBeTruthy();
  });
  it("the lines before their figures arrive never guess", () => {
    expect(tiles({ alerts: 3, companies: null, terms: null }).map((t) => t.line).slice(0, 2)).toEqual(["3 set by you", "Narrow every listed company"]);
    expect(tiles({ alerts: null, companies: null, terms: null }).map((t) => t.line)[0]).toBe("Price, score and filing alerts");
    expect(tiles({ alerts: null, companies: null, terms: null })[5].line).toBe("Terms in plain words");
  });
});

describe("task #616 pack 13 · wiring and styles", () => {
  it("Learn is a half card; Shortcuts is off in the default layout; both replace the old cards", () => {
    expect(FD_BY.learn.half).toBe(true);
    expect(fdPreset("long").hidden).toEqual(expect.arrayContaining(["learn", "tools"]));
    for (const k of ["long", "daily", "funds", "research", "income"] as const) expect(FD_PEOPLE[k].hide).toContain("tools");
    expect([...FD_OWN.learn!]).toEqual(["learn"]);
    expect([...FD_OWN.tools!]).toEqual(["stress", "dcf", "commodities"]);
    const dash = readFileSync(resolve(__dirname, "../../../pages/Dashboard.tsx"), "utf8");
    expect(dash).toContain('{r.id === "learn" && <LearnBody g={gloss} person={L.person} explain={L.explain} onExplain={(v) => setL({ ...L, explain: v, person: "own" })} />}');
    expect(dash).toContain('(document.getElementById("dsh-b-learn") ?? document.getElementById("fd-learn"))?.scrollIntoView({ block: "start" })');   // the header's "Your bookmark" link still lands
  });
  it("its rules sit under .fd, its classes are fd- prefixed, with no raw colours", () => {
    const css = readFileSync(resolve(__dirname, "fd.css"), "utf8");
    const from = css.indexOf("/* ---------- Task #616 (pack 13)"), to = css.indexOf("/* ---------- Task #616 (pack", from + 10);
    const block = css.slice(from, to < 0 ? undefined : to).replace(/\/\*[\s\S]*?\*\//g, "");
    const sels = block.match(/[^{}]+(?=\{)/g)!.map((s) => s.trim()).filter((s) => !s.startsWith("@"));
    for (const s of sels.flatMap((x) => x.split(/,(?![^(]*\))/)).map((x) => x.trim())) expect(s).toMatch(/^\.fd \.fd-(lr|sk)/);
    expect(block).not.toMatch(/#[0-9a-fA-F]{3,8}\b/);
  });
});

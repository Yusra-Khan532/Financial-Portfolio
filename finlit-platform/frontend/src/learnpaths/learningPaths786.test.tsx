// @vitest-environment jsdom
// Task #786 part 2: the learning paths. /learn/paths lists the five paths in order; /learn/paths/<slug> lists its steps in order (a glossary term with
// why it comes there and its meaning, or a page), the paths before and after, and the closing note; a made-up path is "Page not found". /glossary
// links the paths (a header link and the strip) and a term on a path says which, with its step. The data is a byte-for-byte copy of the backend's
// (the crawler pages read that), and the words match the crawler pages' (backend tests/test_learning_paths_786.py).
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
// a term page may ask the server for more (task #786 part 1, the company examples): no server here, so every answer is empty
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => ({ examples: [] }) }));
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { HUB, LearningPathsPage, PATHS, PATHS_NOTE, pathOf, stepsOf } from "./LearningPaths";
import { GlossaryPage } from "../pages/Glossary";
import { TERMS } from "../lib/glossary";

const BACKEND = resolve(__dirname, "../../../backend/finlit/data/learning_paths.json");
const COPY = resolve(__dirname, "learningPaths.json");
const open = (path: string) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[path]}><Routes>
    <Route path="/learn/paths" element={<LearningPathsPage />} /><Route path="/learn/paths/:slug" element={<LearningPathsPage />} />
    <Route path="/glossary" element={<GlossaryPage />} /><Route path="/glossary/:id" element={<GlossaryPage />} />
  </Routes></MemoryRouter></QueryClientProvider>);

afterEach(cleanup);

describe("learning paths", () => {
  it("reads the same file as the crawler pages, five paths in order, every term real", () => {
    expect(readFileSync(COPY, "utf8")).toBe(readFileSync(BACKEND, "utf8"));
    expect(PATHS.map((p) => p.slug)).toEqual(["investing-basics", "reading-financial-statements", "financial-ratios", "valuation-basics", "mutual-funds-basics"]);
    for (const p of PATHS) for (const s of p.steps) if (s.term) expect(TERMS.some((t) => t.id === s.term), s.term).toBe(true);
  });

  it("the hub lists each path with its line, its number of steps and its first steps", () => {
    open("/learn/paths");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Learning paths");
    expect(document.body.textContent).toContain(HUB.intro);
    const links = screen.getAllByRole("link").filter((a) => /^\/learn\/paths\/./.test(a.getAttribute("href") || ""));
    expect(links.map((a) => a.textContent)).toEqual(PATHS.map((p) => p.title));
    const first = stepsOf(PATHS[0]);
    expect(document.body.textContent).toContain(`${PATHS[0].short} ${first.length} steps, starting with ${first.slice(0, 3).map((s) => s.name).join(", ")}.`);
    expect(document.body.textContent).toContain(PATHS_NOTE);
  });

  it("a path lists its steps in order, each with why it comes there and the term's meaning, and the paths around it", () => {
    open("/learn/paths/financial-ratios");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Financial ratios");
    const steps = stepsOf(PATHS[2]);
    const lis = Array.from(document.querySelectorAll(".lpath-steps > li"));
    expect(lis.map((li) => li.querySelector("a")!.getAttribute("href"))).toEqual(steps.map((s) => s.to));
    const roe = TERMS.find((t) => t.id === "return-on-equity-roe")!;
    expect(lis[2].textContent).toBe(`${roe.term}: Profit measured against shareholders' money. ${roe.meaning.trim()}`);
    const near = screen.getByRole("navigation", { name: "Other paths" });
    expect(within(near).getByText("Reading financial statements").getAttribute("href")).toBe("/learn/paths/reading-financial-statements");
    expect(within(near).getByText("Valuation basics").getAttribute("href")).toBe("/learn/paths/valuation-basics");
    expect(document.body.textContent).toContain(PATHS_NOTE);
  });

  it("the first path has no path before it, the last none after it", () => {
    open("/learn/paths/investing-basics");
    expect(document.body.textContent).not.toContain("Before this path");
    cleanup();
    open("/learn/paths/mutual-funds-basics");
    expect(document.body.textContent).not.toContain("Next path");
  });

  it("a made-up path is Page not found", () => {
    open("/learn/paths/not-a-path");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Page not found");
  });

  it("/glossary links the paths, and a term on a path says which, with its step", () => {
    open("/glossary");
    expect(screen.getByRole("link", { name: "Learning paths →" }).getAttribute("href")).toBe("/learn/paths");
    const strip = screen.getByRole("region", { name: "Learning paths" });
    expect(within(strip).getAllByRole("link").map((a) => a.getAttribute("href"))).toEqual(PATHS.map((p) => `/learn/paths/${p.slug}`));
    cleanup();
    open("/glossary/return-on-equity-roe");
    expect(pathOf("return-on-equity-roe")).toMatchObject({ step: 3, of: 14 });
    expect(document.querySelector(".gp-back")!.textContent).toContain("Learning path: Financial ratios, step 3 of 14");
    expect(screen.queryByRole("region", { name: "Learning paths" })).toBeNull();   // the strip is on /glossary itself, not on a term page
  });
});

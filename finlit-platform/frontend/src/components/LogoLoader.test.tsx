// @vitest-environment jsdom
import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { FinLitLogo, InlineLoading, LogoLoader, PageLoading } from "./LogoLoader";
import { MARK_ARROW, MARK_BOTTOM, MARK_LEFT, MARK_RIGHT, MARK_VIEWBOX } from "./markPaths";

const html = readFileSync(resolve(process.cwd(), "index.html"), "utf8");
const css = readFileSync(resolve(process.cwd(), "src/styles/logo-loader.css"), "utf8");
const brand = (f: string) => readFileSync(resolve(process.cwd(), "public/brand", f), "utf8");

describe("the FinLit mark and its loader", () => {
  it("the loader tells a screen reader what is happening and hides the drawing", () => {
    render(<LogoLoader label="Loading the page" />);
    expect(screen.getByRole("status").textContent).toContain("Loading the page");
    expect(document.querySelector("svg")?.getAttribute("aria-hidden")).toBe("true");
  });
  it("comes in sizes", () => {
    const { container } = render(<><LogoLoader size="sm" /><LogoLoader size="xl" /></>);
    expect(container.querySelectorAll("svg.ll-sm").length).toBe(1);
    expect(container.querySelectorAll("svg.ll-xl").length).toBe(1);
  });
  it("task #553: the still mark and the loader are the pack's mark (three faces and the gold arrow), and nothing of the 28 Nov logo is left", () => {
    const still = renderToStaticMarkup(<FinLitLogo className="lg-svg" />), play = renderToStaticMarkup(<LogoLoader />);
    for (const part of ["ll-f1", "ll-f2", "ll-f3", "ll-arrow"]) { expect(still).toContain(part); expect(play).toContain(part); }
    for (const old of ["ll-person", "ll-stairs", "ll-F", "ll-n", "ll-b1", "ll-grad", "ll-ink"]) { expect(still).not.toContain(old); expect(play).not.toContain(old); }
    expect(still).not.toContain("ll-play");
    expect(play).toContain("ll-play");
    expect(play).toContain(`viewBox="${MARK_VIEWBOX}"`);
    expect(renderToStaticMarkup(<PageLoading />)).toContain(MARK_ARROW.slice(0, 40));
    expect(renderToStaticMarkup(<InlineLoading>Calculating…</InlineLoading>)).toContain("Calculating…");
    expect(existsSync(resolve(process.cwd(), "src/components/logoPaths.ts"))).toBe(false);   // the shapes traced from the old artwork are gone
  });
  it("its shapes are those of public/brand/finlit-mark-light.svg and -dark.svg (the pack's files), and its colours are theirs in each theme", () => {
    for (const theme of ["light", "dark"]) {
      const svg = brand(`finlit-mark-${theme}.svg`);
      expect(svg).toContain(`viewBox="${MARK_VIEWBOX}"`);
      for (const pts of [MARK_LEFT, MARK_RIGHT, MARK_BOTTOM]) expect(svg).toContain(`points="${pts}"`);
      expect(svg).toContain(`d="${MARK_ARROW}"`);
    }
    const fills = (svg: string) => [...svg.matchAll(/fill="(#[0-9A-F]{6})"/gi)].map((m) => m[1].toUpperCase());
    const [l1, l3, l2, lg] = fills(brand("finlit-mark-light.svg")), [d1, d3, d2, dg] = fills(brand("finlit-mark-dark.svg"));
    expect(css).toMatch(new RegExp(`\\.ll \\{[^}]*--ll-f1: ${l1}; --ll-f2: ${l2}; --ll-f3: ${l3}; --ll-gold: ${lg};`));
    expect(css).toContain(`html[data-theme="dark"] .ll { --ll-f1: ${d1}; --ll-f2: ${d2}; --ll-f3: ${d3}; --ll-gold: ${dg}; }`);
  });
  it("the first-load splash in index.html is the same markup as the component (regenerate it when the component changes)", () => {
    const want = renderToStaticMarkup(<div className="ll-splash"><LogoLoader size="xl" label="Loading FinLit" /></div>);
    expect(html).toContain(want);
    expect(html).toContain('href="/src/styles/logo-loader.css"');   // linked as a source file: Vite bundles it with a content hash, so it can never be served stale
    expect(existsSync(resolve(process.cwd(), "public/logo-loader.css"))).toBe(false);   // a plain file in public/ keeps its name and is cached by browsers
  });
  it("the animation has its beats (faces one after another, then the arrow), plays only for people who have not asked for less motion, and the still mark is the finished one", () => {
    for (const name of ["ll-life", "ll-face1", "ll-face2", "ll-face3", "ll-sweep"]) expect(css).toContain("@keyframes " + name);
    for (const old of ["ll-walk", "ll-wipe", "ll-rise-f", "ll-bar1"]) expect(css).not.toContain("@keyframes " + old);
    expect(css).toContain("prefers-reduced-motion: no-preference");
    expect(css.match(/\.ll-play [^{]*\{[^}]*animation:/g)?.length).toBeGreaterThanOrEqual(5);   // movement lives only under .ll-play and the media query
    for (const k of ["ll-face1", "ll-face2", "ll-face3"]) expect(css).toMatch(new RegExp(`@keyframes ${k} \\{[^\\n]*, 100% \\{ opacity: 1; transform: none; \\}`));   // each face ends in place
    expect(css).toMatch(/@keyframes ll-sweep \{[^\n]*66%, 100% \{ clip-path: inset\(0 0 0 0\); \}/);
    expect(css).toMatch(/\.ll \{[^}]*--ll-d: 2\.4s/);
  });
});

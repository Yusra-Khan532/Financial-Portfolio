// @vitest-environment jsdom
// Task #603 (Chinmay, 7 Dec 2026, /dashboard): "rather than underlininng this give a side ways arrow so a user knows we can click it give proper
// animation to it". The four figures under the dashboard's heading (TodayStrip) each carry an arrow; none of them underlines; the arrow slides
// and takes the gold on hover and keyboard focus, and stays still when the visitor asks for less motion.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { render, screen, within, cleanup } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("../../lib/api", () => ({ useQuotesFor: () => ({ data: undefined, isLoading: false }) }));
vi.mock("../../lib/indices", () => ({ useIndices: () => ({ data: undefined, isLoading: false }) }));
vi.mock("../../lib/flows", () => ({ useFlows: () => ({ data: undefined }) }));

import { TodayStrip } from "./Today";

const css = readFileSync(join(__dirname, "..", "..", "styles", "dash316.css"), "utf8");
afterEach(cleanup);

describe("task #603: the dashboard's four figures show an arrow, not an underline", () => {
  it("each of the four figures is a link with one arrow icon at its end, hidden from screen readers", () => {
    render(<TodayStrip symbols={[]} held={[]} rows={[]} prism />);
    const links = within(screen.getByRole("navigation", { name: "Today in four figures" })).getAllByRole("link");
    expect(links.map((a) => a.getAttribute("href"))).toEqual(["#dsh-b-mystocks", "#dsh-b-glance", "#dsh-b-market", "#dsh-b-flows"]);
    for (const a of links) {
      const go = a.querySelectorAll("svg.dx-td-go");
      expect(go).toHaveLength(1);
      expect(a.lastElementChild).toBe(go[0]);
      expect(go[0].getAttribute("aria-hidden")).toBe("true");
    }
    expect(links[1].textContent).toBe("Your equity, Prism Fundamental−Add the shares you hold to see this");   // the arrow adds no words to the link
  });
  it("the CSS: no underline on the figure or its parts, the arrow placed at the right, sliding 5px and turning gold on hover and focus", () => {
    for (const rule of [
      ".dsh .dx-td { position: relative; padding-right: 44px; }",
      ".dsh .dx-td, .dsh .dx-td:hover, .dsh .dx-td:focus-visible, .dsh .dx-td :is(span, b, small) { text-decoration: none; }",
      "transition: transform .22s cubic-bezier(.2, .8, .2, 1), color .22s ease; }",
      ".dsh .dx-td:hover .dx-td-go, .dsh .dx-td:focus-visible .dx-td-go { transform: translateX(5px); color: var(--gold); }",
      "@media (prefers-reduced-motion: reduce) { .dsh .dx-td .dx-td-go { transition: none; }",
      ".dsh .dx-td { padding: 10px 36px 10px 12px; }",
    ]) expect(css, rule).toContain(rule);
  });
});

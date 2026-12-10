// @vitest-environment jsdom
// Task #631 BE1: the extension page's example card used a real company (Reliance Industries) with made-up figures (FinLit Prism 78 Healthy, MCap
// ₹19.6 L Cr) while its real report said 58 Average. The example is now a made-up company, and the card says its figures are made up.
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title }: { title: string }) => <h1>{title}</h1> }));
import { BrowserExtensionPage } from "./BrowserExtension";

afterEach(cleanup);

describe("the extension's example card (task #631 BE1)", () => {
  it("shows a made-up company and says so, never a real one with made-up figures", () => {
    const { container } = render(<MemoryRouter><BrowserExtensionPage /></MemoryRouter>);
    const card = container.querySelector(".ext-demo") as HTMLElement;
    expect(card).toBeTruthy();
    expect(card.textContent).toContain("Example Industries Ltd");
    expect(card.textContent).toContain("Made-up company and figures");
    expect(card.textContent).not.toMatch(/Reliance|RELIANCE/);
    expect(screen.getByRole("img", { name: /made-up company, Example Industries/ })).toBe(card);
  });
});

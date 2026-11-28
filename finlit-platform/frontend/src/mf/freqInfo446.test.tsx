// @vitest-environment jsdom
// Task #446 (team, 28 Nov 2026): "doesnt look like a infromation box please correct this. like by seeing i dont know i need to click it to see about
// frequently visited funds. correct this". The lone round (i) after the last name is now a labelled button beside the heading that says what it opens.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { EMPTY_QUERY } from "../lib/mf";
import { ELSS_FOOTNOTE } from "../lib/mfCategories";
import { UIProvider } from "../lib/ui";
import { FrequentFunds } from "./Dashboard";

vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ ready: true, user: null, plan: "basic", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }) }));
afterEach(cleanup);
const css = readFileSync(resolve(process.cwd(), "src", "styles/task446.css"), "utf8");
const draw = () => render(
  <MemoryRouter><QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><UIProvider>
    <FrequentFunds q={EMPTY_QUERY} onPick={() => {}} onScore={() => {}} />
  </UIProvider></QueryClientProvider></MemoryRouter>);

describe("task #446: the Frequently visited funds info reads as information", () => {
  it("a labelled button sits beside the heading, not after the last name; it says what it opens", () => {
    const { container } = draw();
    const head = container.querySelector(".mf-freq-head")!;
    expect(head.querySelector(".mf-freq-k")!.textContent).toBe("Frequently visited funds");
    const b = head.querySelector<HTMLButtonElement>("button.mf-freq-about")!;
    expect(b.textContent).toBe("What are these?");
    expect(b.querySelector("svg")).not.toBeNull();                                    // the (i) icon stays, with words beside it
    const row = screen.getByRole("group", { name: "Frequently visited funds" });
    expect(row.querySelector("button:not(.mf-freq-b)")).toBeNull();                   // no lone round (i) among the names
    expect(container.querySelector(".mf-freq-i")).toBeNull();
  });
  it("it opens and closes the same box, keyboard and screen-reader friendly", () => {
    draw();
    const b = screen.getByRole("button", { name: "What are these?" });
    expect(b.getAttribute("aria-expanded")).toBe("false");
    expect(b.getAttribute("aria-controls")).toBe("mf-freq-info");
    expect(screen.queryByText(ELSS_FOOTNOTE)).toBeNull();
    fireEvent.click(b);
    const open = screen.getByRole("button", { name: "Hide what these are" });
    expect(open.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByRole("region", { name: "What these funds are" })).toBeTruthy();
    expect(screen.getByText(ELSS_FOOTNOTE)).toBeTruthy();
    fireEvent.click(open);
    expect(screen.queryByText(ELSS_FOOTNOTE)).toBeNull();
  });
  it("it looks like the page's other info buttons: a pill with the icon and words, a visible focus ring, scoped to the heading row", () => {
    expect(css).toMatch(/\.mf-list \.mf-freq-about \{ display: inline-flex;[^}]*border-radius: var\(--ui-r-pill\);/);
    expect(css).toMatch(/\.mf-list \.mf-freq-about:focus-visible \{ outline: 2px solid var\(--gold\);/);
    for (const sel of css.match(/^[^/@\s][^{]*\{/gm) || []) expect(sel.startsWith(".mf-list .mf-freq-")).toBe(true);
  });
});

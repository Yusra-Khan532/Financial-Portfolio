// @vitest-environment jsdom
// Task #921: a visitor whose plan does not open Tracked investors sees who they are, each a link; the same list is in the server's HTML
// (backend tests/test_internal_links_921.py compares the two).
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

let GOLD = false;
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ has: () => GOLD, upgrade: () => undefined }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: null }), useAuthMaybe: () => ({ user: null }) }));
vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title }: { title: string }) => <h1>{title}</h1> }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: () => new Promise(() => undefined) }));
import { SuperinvestorsPage } from "../pages/Superinvestors";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { resolveLinks } from "../lib/pageHeader";
import { TRACKED_HEADING, TRACKED_NAMES } from "./trackedNames";

afterEach(cleanup);
const open = (path: string) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[path]}><SuperinvestorsPage /></MemoryRouter></QueryClientProvider>);

describe("Data stories", () => {
  it("is among Company report's quick links, which the header would drop if it did not know the page", () => {
    expect(resolveLinks(["/screener", "/compare", "/prism", "/research/data"]).map((l) => [l.to, l.label]).at(-1)).toEqual(["/research/data", "Data stories"]);
    expect(readFileSync(resolve(process.cwd(), "src/pages/Research.tsx"), "utf8")).toContain('links={["/screener", "/compare", "/prism", "/research/data"]}');
  });
});

describe("Tracked investors, by name", () => {
  it("lists all of them A to Z for a visitor, each linked to its page, with no figure", () => {
    GOLD = false; open("/superinvestors");
    const box = screen.getByRole("region", { name: TRACKED_HEADING });
    const links = within(box).getAllByRole("link");
    expect(links.map((a) => [a.getAttribute("href"), a.textContent])).toEqual(TRACKED_NAMES.map(([k, n]) => [`/superinvestors/${k}`, n]));
    const names = links.map((a) => a.textContent!.toLowerCase());
    expect(names).toEqual([...names].sort());
    expect(box.textContent).not.toMatch(/₹|\d/);
  });
  it("is not repeated on the other tab, nor for Gold, whose tab has the full cards", () => {
    GOLD = false; open("/superinvestors?tab=all");
    expect(screen.queryByRole("region", { name: TRACKED_HEADING })).toBeNull();
    cleanup(); GOLD = true; open("/superinvestors");
    expect(screen.queryByRole("region", { name: TRACKED_HEADING })).toBeNull();
  });
});

// @vitest-environment jsdom
// Task #915: the name an investor's page says. A tracked investor's address is often no filed name's own, and the page then wrote the address in lower case
// ("radhakishan damani: portfolio"). The rows below are shaped like GET /api/superinvestors?key=<key>.
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("../lib/ui", () => ({ useUI: () => ({ has: () => false }), TIER: { gold: { n: "Gold", ic: "crown", tc: "--gold" }, basic: { n: "Free", ic: "sprout", tc: "--text" } } }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: null }) }));
vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title }: { title: string }) => <h1>{title}</h1> }));

const row = (key: string, name: string, tracked: { key: string; name: string } | null) => ({ key, name, kind: "person", tracked, companies: 2, valueCr: 10, valueNote: null, top: [], changes: { new: 0, added: 0, reduced: 0, exited: 0 } });
const DAMANI = { key: "radhakishan-damani", name: "Radhakishan Damani" };
const JAVERI = { key: "hitesh-javeri", name: "Hitesh Ramji Javeri" };
const ROWS = [row("radhakishan-shivkishan-damani", "Radhakishan Shivkishan Damani", DAMANI), row("bright-star-investments", "Bright Star Investments", DAMANI),
  row("hitesh-ramji-javeri", "Hitesh Ramji Javeri", JAVERI), row("example-holder", "Example Holder", null)];
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async (p: string) => {
  const key = new URL(p, "http://x").searchParams.get("key");
  return { investors: ROWS.filter((r) => r.key === key || r.tracked?.key === key), count: 4, people: 4, firms: 0, emptyWhy: null, covered: 1, companies: 1, asOf: "Sep 2026" };
} }));
import { SuperinvestorNamePage, SuperinvestorPage } from "../pages/Superinvestors";
import { TRACKED_NAMES } from "./trackedNames";

afterEach(cleanup);
const open = (path: string) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[path]}>
  <Routes><Route path="/superinvestors/name/:key" element={<SuperinvestorNamePage />} /><Route path="/superinvestors/:key" element={<SuperinvestorPage />} /></Routes></MemoryRouter></QueryClientProvider>);
const says = async (name: string) => {
  await waitFor(() => expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(name));
  expect(document.title).toContain(`${name}: portfolio`);
};

describe("task #915: an investor's page says the investor's name", () => {
  it.each([DAMANI, JAVERI])("$key is no filed name's address: the heading and the title say the tracked name", async ({ key, name }) => {
    expect(TRACKED_NAMES).toContainEqual([key, name]);   // the A to Z list links here under the same name
    open(`/superinvestors/${key}`);
    await says(name);
  });
  it("an old address of a name grouped into a tracked investor says the investor; an ungrouped name says itself", async () => {
    open("/superinvestors/bright-star-investments"); await says("Radhakishan Damani"); cleanup();
    open("/superinvestors/example-holder"); await says("Example Holder");
  });
  it("a filed name's own page says the name as filed, as the list that links to it does", async () => {
    open("/superinvestors/name/radhakishan-shivkishan-damani"); await says("Radhakishan Shivkishan Damani");
  });
  it("a tracked investor's address under /name/ is no filed name: the page says so, as the server does", async () => {
    open("/superinvestors/name/radhakishan-damani");
    expect(await screen.findByText(/No investor by that name in the stored filings/)).toBeTruthy();
  });
});

// @vitest-environment jsdom
// Task #578, Global Desk Part 3 (docs/WORLD.md): "Latest from official sources" on /world/sources. Behind the world_desk switch: a reader for whom the
// desk is closed sees nothing and the wire is never asked; an administrator sees it marked "Administrators only"; once the switch is on, everyone.
// Each item: the headline linked to the publisher's page (a new tab, noopener), the source's name, the time, the kind, and FinLit's own summary with
// its label only where one was given, otherwise the line of facts.
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const calls: string[] = [];
let status = { desk: false, adminOnly: false };
let wire: unknown = null;
vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async (url: string) => {
    calls.push(url);
    if (url.startsWith("/api/world/status")) return status;
    if (url.startsWith("/api/world/wire")) return wire;
    throw new Error("unexpected " + url);
  },
}));
import { WireLatest } from "./WireLatest";

const ITEMS = [
  { id: 2, title: "RBI keeps the policy repo rate at 5.50%", url: "https://rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=61234", kind: "official",
    kindLabel: "Official release", source: { id: "rbi-press", name: "Reserve Bank of India", credit: "Source: Reserve Bank of India", region: "IN" },
    publishedAt: "2026-12-05T06:30:00+00:00", dateOnly: false, when: "5 Dec 2026, 12:00 IST",
    summary: { text: "The RBI left its policy rate unchanged at 5.50%.", label: "AI-assisted · not reviewed" },
    facts: "Official release from Reserve Bank of India. Names: Reserve Bank of India.", entities: [{ id: "cb:rbi", name: "Reserve Bank of India", kind: "central-bank" }] },
  { id: 1, title: "Commerce: Antidumping duty order on steel nails", url: "https://www.federalregister.gov/d/2026-24001", kind: "official",
    kindLabel: "Official release", source: { id: "fedreg-documents", name: "Federal Register", credit: "Source: Federal Register", region: "US" },
    publishedAt: "2026-12-04T05:00:00+00:00", dateOnly: true, when: "4 Dec 2026", summary: null,
    facts: "Official release from Federal Register. Names: US Department of Commerce.", entities: [] },
];
const DATA = { items: ITEMS, count: 2, filters: { region: null, kind: "official", source: null, limit: 8 },
  sources: { inUse: 18, answered24h: 16, lastRead: "2026-12-07T05:58:00+00:00" },
  note: "Headline, link, source and time as each publisher gives them.", asOf: "2026-12-07T06:00:00+00:00" };

const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><WireLatest /></QueryClientProvider>);

describe("Latest from official sources (task #578)", () => {
  beforeEach(() => { calls.length = 0; wire = DATA; });
  afterEach(cleanup);

  it("is not shown, and the wire is not asked, while the desk is closed to the reader", async () => {
    status = { desk: false, adminOnly: false };
    const { container } = show();
    await waitFor(() => expect(calls).toContain("/api/world/status"));
    expect(container.textContent).toBe("");
    expect(calls.some((u) => u.startsWith("/api/world/wire"))).toBe(false);
  });

  it("shows an administrator the list, marked Administrators only, with links, source, time, kind and summary or facts", async () => {
    status = { desk: true, adminOnly: true };
    show();
    const sec = await screen.findByRole("region", { name: "Latest from official sources" });
    expect(within(sec).getByText("Administrators only")).toBeTruthy();
    const items = await within(sec).findAllByRole("listitem");
    expect(items).toHaveLength(2);
    const a = within(items[0]).getByRole("link");
    expect(a.getAttribute("href")).toBe(ITEMS[0].url);
    expect(a.getAttribute("target")).toBe("_blank");
    expect(a.getAttribute("rel")).toContain("noopener");
    expect(items[0].textContent).toContain("Reserve Bank of India");
    expect(items[0].textContent).toContain("5 Dec 2026, 12:00 IST");
    expect(items[0].textContent).toContain("Official release");
    expect(items[0].textContent).toContain("The RBI left its policy rate unchanged at 5.50%.");
    expect(items[0].textContent).toContain("AI-assisted · not reviewed");
    expect(items[1].textContent).toContain("4 Dec 2026");                                   // a date-only item: no time is invented
    expect(items[1].textContent).toContain("Official release from Federal Register. Names: US Department of Commerce.");
    expect(items[1].textContent).not.toContain("AI-assisted");
    expect(sec.textContent).toContain("16 of 18 sources answered in the last day");
  });

  it("shows everyone the list once the switch is on, without the administrators' mark", async () => {
    status = { desk: true, adminOnly: false };
    show();
    const sec = await screen.findByRole("region", { name: "Latest from official sources" });
    await within(sec).findAllByRole("listitem");
    expect(within(sec).queryByText("Administrators only")).toBeNull();
  });

  it("says plainly when there are no items yet", async () => {
    status = { desk: true, adminOnly: false };
    wire = { ...DATA, items: [], count: 0, sources: { inUse: 18, answered24h: 0, lastRead: null } };
    show();
    expect(await screen.findByText(/No items yet/)).toBeTruthy();
  });
});

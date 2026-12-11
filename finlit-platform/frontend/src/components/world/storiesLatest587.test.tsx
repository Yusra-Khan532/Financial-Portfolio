// @vitest-environment jsdom
// Task #587, Global Desk Part 4 (docs/WORLD.md): "Stories in the news" on /world/sources. Behind the world_desk switch like the wire: a reader for whom
// the desk is closed sees nothing and the stories are never asked; an administrator sees them marked "Administrators only"; once the switch is on,
// everyone. Each story: the lead headline linked to its publisher (a new tab, noopener), the outlet, how many outlets and when first reported, the
// official mark, FinLit's own summary with its label only where one was given, otherwise the facts line, the held-back count; "Show the reports"
// lists each outlet's headline, link and time, and a machine-translated headline says so.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router";

const calls: string[] = [];
let status = { desk: false, adminOnly: false };
let stories: unknown = null;
let one: unknown = null;
vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async (url: string) => {
    calls.push(url);
    if (url.startsWith("/api/world/status")) return status;
    if (url.startsWith("/api/world/stories/")) return one;
    if (url.startsWith("/api/world/stories")) return stories;
    throw new Error("unexpected " + url);
  },
}));
import { StoriesLatest } from "./StoriesLatest";

const LEAD = { url: "https://www.bseindia.com/xml-data/corpfiling/AttachLive/aether-basf.pdf", outlet: "BSE notices", kind: "official",
  kindLabel: "Official release", credit: "Source: BSE.", publishedAt: "2026-12-07T00:00:00+00:00", language: "en", translation: null };
const S1 = { id: 11, title: "Aether Industries Limited: joint venture agreement with BASF SE for specialty chemicals", lead: LEAD,
  summary: { text: "BASF and Aether Industries agreed a joint venture for specialty chemicals in India, several outlets reported.", label: "AI-assisted · Not reviewed" },
  facts: "Reported by 7 outlets since 05:30 IST. Official release from BSE notices. Names: Aether Industries, BASF.", outlets: 7, items: 7,
  outletsText: "7 outlets · First reported 05:30 IST", firstSeen: "2026-12-07T00:00:00+00:00", lastSeen: "2026-12-07T01:35:00+00:00",
  firstSeenText: "7 Dec 2026, 05:30 IST", official: true, officialSource: "BSE notices", hiddenTips: 1,
  hiddenText: "1 tip or brokerage-call headline held back under FinLit's no-advice rule", languages: ["en", "hi"], region: "IN", status: "open",
  version: 3, entities: [] };
const S2 = { ...S1, id: 12, title: "Fed cuts interest rates by a quarter point", official: false, officialSource: null, summary: null, hiddenTips: 0,
  hiddenText: null, items: 1, outlets: 1, outletsText: "1 outlet · First reported 07:50 IST", facts: "Reported by 1 outlet since 07:50 IST. Names: Federal Reserve.",
  lead: { ...LEAD, url: "https://www.bbc.co.uk/news/articles/x", outlet: "BBC News", kind: "media", kindLabel: "News report" } };
const DATA = { stories: [S1, S2], count: 2, filters: { region: null, hours: 48, minOutlets: 1, limit: 6 },
  totals: { open: 40, mediaItems24h: 431, outlets24h: 73, heldBack24h: 24, updated: "2026-12-07T06:00:00+00:00" },
  note: "Stories are grouped by FinLit from the headlines of the official wire and the press.", asOf: "2026-12-07T06:00:00+00:00" };
const REPORTS = [
  { id: 1, title: S1.title, url: LEAD.url, outlet: "BSE notices", kind: "official", kindLabel: "Official release", credit: "Source: BSE.",
    publishedAt: "2026-12-07T00:00:00+00:00", when: "7 Dec 2026, 05:30 IST", language: "en", translation: null, how: "first" },
  { id: 2, title: "Germany's BASF teams up with India's Aether in chemicals venture", url: "https://news.google.com/rss/articles/CBMi1", outlet: "Reuters",
    kind: "media", kindLabel: "News report", credit: "Source: Reuters, found via Google News.", publishedAt: "2026-12-07T01:10:00+00:00",
    when: "7 Dec 2026, 06:40 IST", language: "en", translation: null, how: "entities" },
  { id: 3, title: "बीएएसएफ और एथर इंडस्ट्रीज का संयुक्त उद्यम", url: "https://www.bhaskar.com/business/x", outlet: "Dainik Bhaskar", kind: "media",
    kindLabel: "News report", credit: "", publishedAt: "2026-12-07T01:35:00+00:00", when: "7 Dec 2026, 07:05 IST", language: "hi",
    translation: "In Hindi, found through GDELT's machine translation", how: "entities" },
];

const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><StoriesLatest /></MemoryRouter></QueryClientProvider>);

describe("Stories in the news (task #587)", () => {
  beforeEach(() => { calls.length = 0; stories = DATA; one = { ...DATA, stories: [{ ...S1, reports: REPORTS }], count: 1 }; });
  afterEach(cleanup);

  it("is not shown, and the stories are not asked, while the desk is closed to the reader", async () => {
    status = { desk: false, adminOnly: false };
    const { container } = show();
    await waitFor(() => expect(calls).toContain("/api/world/status"));
    expect(container.textContent).toBe("");
    expect(calls.some((u) => u.startsWith("/api/world/stories"))).toBe(false);
  });

  it("shows an administrator each story: headline link, outlet, outlets and first seen, official mark, summary or facts, held-back count", async () => {
    status = { desk: true, adminOnly: true };
    show();
    const sec = await screen.findByRole("region", { name: "Stories in the news" });
    expect(within(sec).getByText("Administrators only")).toBeTruthy();
    expect(within(sec).getByRole("link", { name: "Open the Global Desk" }).getAttribute("href")).toBe("/world");   // Part 6 (task #591)
    const items = (await within(sec).findAllByRole("listitem"));
    expect(items).toHaveLength(2);
    const a = within(items[0]).getAllByRole("link")[0];
    expect(a.getAttribute("href")).toBe(LEAD.url);
    expect(a.getAttribute("target")).toBe("_blank");
    expect(a.getAttribute("rel")).toContain("noopener");
    expect(items[0].textContent).toContain("BSE notices");
    expect(items[0].textContent).toContain("7 outlets · First reported 05:30 IST");
    expect(items[0].textContent).toContain("Official release");
    expect(items[0].textContent).toContain("AI-assisted · Not reviewed");
    expect(items[0].textContent).toContain("1 tip or brokerage-call headline held back under FinLit's no-advice rule.");
    expect(items[1].textContent).toContain("Reported by 1 outlet since 07:50 IST. Names: Federal Reserve.");
    expect(items[1].textContent).not.toContain("AI-assisted");
    expect(within(items[1]).queryByRole("button", { name: /reports/ })).toBeNull();  // a story of one report has no more reports to show (task #592's card button stays)
    expect(sec.textContent).toContain("431 reports from 73 outlets in the last day");
  });

  it("lists the reports on request, the machine-translated one labelled", async () => {
    status = { desk: true, adminOnly: false };
    show();
    const sec = await screen.findByRole("region", { name: "Stories in the news" });
    expect(within(sec).queryByText("Administrators only")).toBeNull();
    const more = await within(sec).findByRole("button", { name: "Show the 7 reports" });
    expect(more.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(more);
    const list = await within(sec).findByRole("list", { name: "Reports of this story" });
    expect(calls).toContain("/api/world/stories/11");
    const reps = within(list).getAllByRole("listitem");
    expect(reps).toHaveLength(3);
    expect(reps[1].textContent).toContain("Reuters");
    expect(reps[2].textContent).toContain("In Hindi, found through GDELT's machine translation");
    expect(within(reps[2]).getByRole("link").getAttribute("lang")).toBe("hi");
    expect(within(sec).getByRole("button", { name: "Hide the reports" }).getAttribute("aria-expanded")).toBe("true");
  });

  it("says plainly when there are no stories yet", async () => {
    status = { desk: true, adminOnly: false };
    stories = { ...DATA, stories: [], count: 0 };
    show();
    expect(await screen.findByText(/No stories yet/)).toBeTruthy();
  });
});

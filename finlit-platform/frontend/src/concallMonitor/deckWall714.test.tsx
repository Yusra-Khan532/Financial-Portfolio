// @vitest-environment jsdom
// Task #714 (Chinmay Jain, 13 Dec 2026, "these are the changes need to be done in concall monitor", the "Deck wall" pack): the page as the pack draws it,
// fed by the site's own API (GET /api/concalls, stubbed here with answers in the live shape). Day groups and "Show only this day" (loading the whole
// day), the call window's keys (← → Esc, focus on Close and back on the card), the Upcoming empty state, the chips and pills (server filters with the
// server's counts; Time stated on the loaded calls), the plan locks of the AI summary (visitor, Free, paid), and no advice words anywhere.
// Every test here fails on the page before #714 (a list of rows with PPT / AI summary buttons and dropdowns, no cards, no window).
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Call, CallList } from "../lib/concalls";

const st = vi.hoisted(() => ({ asked: [] as string[], summary: [] as string[], user: null as unknown, plan: "basic" }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/summaryPdf", () => ({ downloadSummaryPdf: async () => undefined }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: st.user, plan: st.plan }), limitsFor: () => ({ watchlist_symbols: 30 }) }));

const mk = (i: number, date: string | null, o: Partial<Call> = {}): Call => ({
  id: `S${i}|${date}`, symbol: `S${String(i).padStart(3, "0")}`, name: `Company ${String(i).padStart(3, "0")} Ltd`, date, time: i % 4 ? null : "16:00", timeLabel: i % 4 ? null : "04:00 PM",
  dateNote: date ? null : "The filings do not state the call's date; first filed 30 Nov 2026.", timeNote: i % 4 ? "Time not stated in the filings" : null,
  kind: i % 3 ? "Earnings call" : "Investor call", quarter: i % 2 ? "Q2 FY27" : null, upcoming: false,
  schedule: { link: `https://nsearchives.nseindia.in/corporate/s${i}.pdf`, title: "Schedule of meet", filed: "2026-12-01", pages: 1 }, listen: { why: "No recording." },
  transcript: { why: "Not filed yet." },
  ppt: i % 2 ? { doc: { link: `https://nsearchives.nseindia.in/corporate/p${i}.pdf`, title: "Investor presentation", filed: "2026-12-09", pages: 20 } } : { why: "No investor presentation filed with this call." },
  summary: i % 5 ? { source: "transcript", link: `https://nsearchives.nseindia.in/corporate/t${i}.pdf` } : { why: "An AI summary is written from the call's transcript or presentation; neither is filed yet." },
  mine: null, ...o });
// 35 calls: 10 Dec (28), 9 Dec (6: two on the first page of 30, four on the second), one undated
const ALL: Call[] = [...Array.from({ length: 28 }, (_, i) => mk(i, "2026-12-10")), ...Array.from({ length: 6 }, (_, i) => mk(28 + i, "2026-12-09")), mk(34, null)];
const FACETS = { scope: { all: 35, portfolio: null, watchlist: null }, has: { listen: 0, transcript: 0, ppt: 17, summary: 28 },
  quarter: [{ v: "Q2 FY27", n: 17 }, { v: "none", n: 18 }], kind: [{ v: "Earnings call", n: 23 }, { v: "Investor call", n: 12 }] };
const answer = (rows: Call[], u: URL, o: Partial<CallList> = {}): CallList => {
  const off = +(u.searchParams.get("offset") || 0), lim = +(u.searchParams.get("limit") || 30);
  const days: Record<string, number> = {};
  rows.forEach((c) => { days[c.date || ""] = (days[c.date || ""] || 0) + 1; });
  return { items: rows.slice(off, off + lim), total: rows.length, offset: off, counts: { latest: 35, upcoming: 0 }, scope: "all", tab: "latest", readAt: "2026-12-14T05:54:26+00:00",
    source: "The company's own filings with NSE", disclaimer: "Describes what the company said on its call, from its own filings; not a recommendation. Information only, not investment advice.",
    scopeNote: null, signIn: false, facets: FACETS, have: null, days, ...o };
};

beforeEach(() => {
  st.asked = []; st.summary = []; st.user = null; st.plan = "basic";
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const u = new URL(String(url), "https://finlitventures.com");
    st.asked.push(u.pathname + u.search);
    if (u.pathname === "/api/concalls/summary/mine") return new Response(JSON.stringify({ items: [] }));
    if (u.pathname === "/api/concalls/summary") { st.summary.push(String(init?.body));
      return new Response(JSON.stringify({ text: "## Revenue\n- Revenue rose 12% (p. 2)", source: "transcript", link: "x", written: null, cached: false, limit: 10, used: 1, left: 9, resets: "2027-01-01", disclaimer: "Not advice." })); }
    const p = u.searchParams;
    if (p.get("tab") === "upcoming") return new Response(JSON.stringify(answer([], u, { tab: "upcoming", facets: { ...FACETS, kind: [], quarter: [] } })));
    let rows = ALL;
    if (p.get("q")) rows = rows.filter((c) => c.symbol.toLowerCase().includes(p.get("q")!.toLowerCase()));
    if (p.get("has")) for (const h of p.get("has")!.split(",")) rows = rows.filter((c) => (h === "ppt" ? !!c.ppt.doc : !!c.summary.link));
    if (p.get("kind")) rows = rows.filter((c) => c.kind === p.get("kind"));
    return new Response(JSON.stringify(answer(rows, u)));
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); document.body.style.overflow = ""; });

import { ConcallMonitorPage } from "./ConcallMonitorPage";
const open = (path = "/concalls") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[path]}><ConcallMonitorPage /></MemoryRouter></QueryClientProvider>);
const cards = () => [...document.querySelectorAll<HTMLButtonElement>(".cdw-grid .cdw-deck")];
const cardOf = (name: string) => cards().find((c) => c.querySelector(".cdw-name")?.textContent === name)!;
const ready = async () => { await waitFor(() => expect(cards().length).toBeGreaterThan(0)); };

describe("task #714: the Deck wall page", () => {
  it("draws the pack's sections: the page bar (section links, call search; no second logo, theme button or Sign in), intro, Ready to read, All calls, help", async () => {
    open();
    await ready();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Concall monitor");
    expect(document.querySelector(".cdw-fresh")!.textContent).toMatch(/^Read from NSE filings · 14 Dec, 11:24 am$/);
    expect(screen.getByRole("searchbox", { name: "Search calls by company" }).getAttribute("placeholder")).toBe("Search calls by company or NSE symbol");
    expect([...document.querySelectorAll(".cdw-nav__link")].map((a) => a.textContent)).toEqual(["Results", "News & filings", "Concall monitor"]);
    expect(document.querySelector(".cdw-nav__link.is-on")!.getAttribute("aria-current")).toBe("page");
    expect(document.querySelector(".cdw-island")!.textContent).not.toMatch(/Sign in|FinLit/);   // the site's header has those
    expect(screen.queryByRole("button", { name: /Switch to (dark|light)/ })).toBeNull();
    for (const h of ["Ready to read", "All calls", "Questions about this page", "Where this comes from"]) expect(screen.getByRole("heading", { name: h })).toBeTruthy();
    expect(st.asked.some((u) => /has=ppt%2Csummary|has=ppt,summary/.test(u))).toBe(true);   // Ready to read: the server's newest calls with both
    expect(document.querySelectorAll(".cdw-spot").length).toBeLessThanOrEqual(6);
    expect(within(screen.getByRole("tablist", { name: "Which calls" })).getAllByRole("tab").map((t) => t.textContent)).toEqual(["Latest35", "Upcoming0"]);
    expect(document.querySelector(".cdw-sechead__left .cdw-hint")!.textContent).toBe("Showing the newest 30 of 35");
    expect(screen.getByRole("button", { name: "Show more · 5 older calls" })).toBeTruthy();
  });

  it("a card: the slide (type, quarter or 'Quarter not stated', initials), the name without Ltd, 'SYMBOL · Time not in filing', the Deck / AI summary chips", async () => {
    open();
    await ready();
    const a = cardOf("Company 001");
    expect(a.className).toContain("cdw-deck--E");
    expect(a.querySelector(".cdw-slide__type")!.textContent).toBe("Earnings call");
    expect(a.querySelector(".cdw-slide__q")!.textContent).toBe("Q2 FY27");
    expect(a.querySelector(".cdw-slide__ini")!.textContent).toBe("CO");
    expect(a.querySelector(".cdw-meta")!.textContent).toBe("S001 · Time not in filing");
    expect(a.querySelector(".cdw-meta")!.getAttribute("title")).toBe("Time not stated in the filings");   // the server's reason
    expect([...a.querySelectorAll(".cdw-badge")].map((b) => [b.textContent, b.className.includes("--on")])).toEqual([["Deck", true], ["AI summary", true]]);
    expect(a.querySelector(".cdw-peek")!.textContent).toBe("Deck + AI summaryOpen call →");
    const b = cardOf("Company 000");
    expect(b.className).toContain("cdw-deck--I");
    expect(b.querySelector(".cdw-slide__q")!.textContent).toBe("Quarter not stated");
    expect(b.querySelector(".cdw-meta")!.textContent).toBe("S000 · 4:00 pm IST");
    expect([...b.querySelectorAll(".cdw-badge")].map((x) => x.textContent)).toEqual(["Deck", "No summary"].map((s, i) => (i ? s : "No deck")));
    expect([...b.querySelectorAll(".cdw-tip__box")].map((x) => x.textContent)).toEqual(["No investor presentation filed with this call.", "An AI summary is written from the call's transcript or presentation; neither is filed yet."]);
  });

  it("day groups in order, the undated calls last; Show only this day loads the rest of that day from the server and shows only it, with a removable chip", async () => {
    open();
    await ready();
    expect([...document.querySelectorAll(".cdw-day__label")].map((h) => h.textContent)).toEqual(["Thu, 10 Dec", "Wed, 9 Dec"]);   // 30 loaded: no undated yet
    expect([...document.querySelectorAll(".cdw-day .cdw-hint")].map((h) => h.textContent)).toEqual(["28 calls", "6 calls"]);   // the server's count of the day
    const dec9 = screen.getByRole("region", { name: "Wed, 9 Dec" });
    fireEvent.click(within(dec9).getByRole("button", { name: "Show only this day" }));
    await waitFor(() => expect(cards().length).toBe(6));                                                     // all six, four of them from the next page
    expect(st.asked.some((u) => u.startsWith("/api/concalls?") && u.includes("offset=30"))).toBe(true);
    expect(cards().every((c) => /9 Dec/.test(c.getAttribute("aria-label")!))).toBe(true);
    expect(document.querySelector(".cdw-sechead__left .cdw-hint")!.textContent).toBe("Showing all 6 calls of Wed, 9 Dec");
    expect(screen.queryByRole("button", { name: "Show only this day" })).toBeNull();
    const chip = screen.getByRole("button", { name: "Remove filter: only Wed, 9 Dec" });
    expect(chip.textContent).toBe("Only Wed, 9 Dec×");
    expect(screen.getByRole("button", { name: "Clear all" })).toBeTruthy();
    fireEvent.click(chip);
    await waitFor(() => expect(cards().length).toBe(35));
    expect([...document.querySelectorAll(".cdw-day__label")].map((h) => h.textContent)).toEqual(["Thu, 10 Dec", "Wed, 9 Dec", "Date not stated in the filing"]);
    expect(screen.queryByRole("button", { name: "Clear all" })).toBeNull();
  });

  it("the call window: focus on Close, ← → move through the calls shown (‹ disabled at the first), Esc closes and focus goes back to the card", async () => {
    open();
    await ready();
    const first = cards()[0];
    first.focus();
    fireEvent.click(first);
    const dlg = await screen.findByRole("dialog");
    expect(dlg.getAttribute("aria-modal")).toBe("true");
    expect(document.activeElement).toBe(within(dlg).getByRole("button", { name: "Close" }));
    expect(document.body.style.overflow).toBe("hidden");
    expect(dlg.querySelector(".cdw-modal__bar .cdw-lbl")!.textContent).toBe("Call · 1 of 30");
    expect((within(dlg).getByRole("button", { name: "Previous call" }) as HTMLButtonElement).disabled).toBe(true);
    expect(within(dlg).getByRole("heading", { name: "Company 000" })).toBeTruthy();
    fireEvent.keyDown(dlg, { key: "ArrowRight" });
    expect(dlg.querySelector(".cdw-modal__bar .cdw-lbl")!.textContent).toBe("Call · 2 of 30");
    expect(within(dlg).getByRole("heading", { name: "Company 001" })).toBeTruthy();
    fireEvent.keyDown(dlg, { key: "ArrowRight" });
    fireEvent.keyDown(dlg, { key: "ArrowLeft" });
    expect(dlg.querySelector(".cdw-modal__bar .cdw-lbl")!.textContent).toBe("Call · 2 of 30");
    fireEvent.click(within(dlg).getByRole("button", { name: "Next call" }));
    expect(within(dlg).getByRole("heading", { name: "Company 002" })).toBeTruthy();
    fireEvent.keyDown(dlg, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.body.style.overflow).toBe("");
    await act(async () => { await new Promise((r) => setTimeout(r, 5)); });
    expect(document.activeElement).toBe(first);
  });

  it("the window's brief: When (with the call's own year), call type, the filed documents with their real links, Company report and News sentiments", async () => {
    open();
    await ready();
    fireEvent.click(cardOf("Company 001"));
    const dlg = await screen.findByRole("dialog");
    expect(dlg.querySelector(".cdw-fact__val")!.textContent).toBe("Thu, 10 Dec 2026");
    expect(dlg.textContent).toContain("The company’s letter does not state a time.");
    expect(within(dlg).getByRole("link", { name: /Open NSE intimation letter/ }).getAttribute("href")).toBe("https://nsearchives.nseindia.in/corporate/s1.pdf");
    expect(within(dlg).getByRole("link", { name: /Open deck/ }).getAttribute("href")).toBe("https://nsearchives.nseindia.in/corporate/p1.pdf");
    fireEvent.click(within(dlg).getByRole("button", { name: "Open investor presentation" }));   // shown in place from FinLit's copy
    expect(dlg.querySelector("iframe")!.getAttribute("src")).toContain("/api/concalls/file?link=" + encodeURIComponent("https://nsearchives.nseindia.in/corporate/p1.pdf"));
    expect(within(dlg).getByRole("link", { name: "Company report →" }).getAttribute("href")).toBe("/stocks/S001");
    expect(within(dlg).getByRole("link", { name: "News & filings" }).getAttribute("href")).toBe("/news?co=S001&range=90");   // task #752: News sentiments is part of /news
    fireEvent.keyDown(dlg, { key: "Escape" });
    fireEvent.click(cardOf("Company 000"));
    const d2 = await screen.findByRole("dialog");
    expect(d2.querySelector(".cdw-nodeck")!.textContent).toBe("No deck filed for this call yet.No investor presentation filed with this call.");
  });

  it("the Upcoming tab: the pack's empty state with its reason, and a way back to the latest calls", async () => {
    open();
    await ready();
    fireEvent.click(screen.getByRole("tab", { name: /Upcoming/ }));
    await screen.findByText("No upcoming calls filed yet");
    expect(st.asked.some((u) => u.includes("tab=upcoming"))).toBe(true);
    expect(screen.getByText(/Companies usually announce a call a few days ahead\. It appears here as soon as the company files the schedule with NSE\./)).toBeTruthy();
    expect(screen.queryByText(/Alert me/)).toBeNull();                                                   // FinLit has no alerts for new calls
    expect(cards()).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "See the latest calls" }));
    await waitFor(() => expect(cards().length).toBe(30));
  });

  it("the pills: Type, Has deck and AI summary go to the server with the server's counts; Time stated counts the loaded calls; quarter pills; Clear all", async () => {
    open();
    await ready();
    const bar = screen.getByRole("group", { name: "Filter calls" });
    const pill = (re: RegExp) => within(bar).getByRole("button", { name: re });
    expect([pill(/^All ?\d/), pill(/^Earnings/), pill(/^Investor/), pill(/^Has deck/), pill(/^AI summary/), pill(/^Time stated/)].map((b) => b.textContent))
      .toEqual(["All35", "Earnings23", "Investor12", "Has deck17", "AI summary28", "Time stated8"]);
    expect(pill(/^All ?\d/).getAttribute("aria-pressed")).toBe("true");
    expect([...bar.querySelectorAll(".cdw-pill")].map((b) => b.textContent).slice(6, 9)).toEqual(["Any quarter", "Q2 FY27", "Not stated"]);
    fireEvent.click(pill(/^Investor/));
    await waitFor(() => expect(st.asked.some((u) => u.includes("kind=Investor+call"))).toBe(true));
    await waitFor(() => expect(cards().length).toBe(12));
    fireEvent.click(pill(/^Has deck/));
    await waitFor(() => expect(st.asked.some((u) => u.includes("has=ppt") && u.includes("kind=Investor"))).toBe(true));
    expect(pill(/^Has deck/).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(within(bar).getByRole("button", { name: "Clear all" }));
    await waitFor(() => expect(cards().length).toBe(30));
    fireEvent.click(pill(/^Time stated/));
    await waitFor(() => expect(cards().length).toBe(8));
    expect(document.querySelector(".cdw-sechead__left .cdw-hint")!.textContent).toBe("Showing the 8 of the 30 loaded calls whose filing states a time");
    expect(cards().every((c) => /IST$/.test(c.querySelector(".cdw-meta")!.textContent!))).toBe(true);
  });

  it("the call search's placeholder fits whole on a phone (a shorter one below 761px), the full one from 761px; its name never changes", async () => {
    const mm = (phone: boolean) => vi.fn((q: string) => ({ matches: phone && q === "(max-width: 760px)", media: q, addEventListener: () => {}, removeEventListener: () => {} }));
    vi.stubGlobal("matchMedia", mm(true));
    open();
    await ready();
    const box = screen.getByRole("searchbox", { name: "Search calls by company" });
    expect(box.getAttribute("placeholder")).toBe("Company or NSE symbol");             // was cut to "…NSE syn" in the 16px phone field
    cleanup();
    vi.stubGlobal("matchMedia", mm(false));
    open();
    await ready();
    expect(screen.getByRole("searchbox", { name: "Search calls by company" }).getAttribute("placeholder")).toBe("Search calls by company or NSE symbol");
  });

  it("search: the call search asks the server", async () => {
    open();
    await ready();
    fireEvent.change(screen.getByRole("searchbox", { name: "Search calls by company" }), { target: { value: "s03" } });
    await waitFor(() => expect(st.asked.some((u) => u.includes("q=s03"))).toBe(true));
    await waitFor(() => expect(cards().length).toBe(5));
  });
});

describe("task #714: the AI summary's plan locks in the call window", () => {
  const openSummary = async () => { open(); await ready(); fireEvent.click(cardOf("Company 001")); return within(await screen.findByRole("region", { name: "AI summary" })); };
  it("a visitor: the Paid plan lock, what a summary covers, Sign in to read; nothing is written", async () => {
    const ai = await openSummary();
    expect(ai.getByText("Paid plan")).toBeTruthy();
    expect(document.querySelectorAll(".cdw-part")).toHaveLength(5);
    expect(ai.getByRole("link", { name: "Sign in to read" }).getAttribute("href")).toBe("/login");
    expect(st.summary).toEqual([]);
  });
  it("the Free plan: the lock and See the plans; nothing is written", async () => {
    st.user = { id: "u" }; st.plan = "basic";
    const ai = await openSummary();
    expect(ai.getByText("Paid plan")).toBeTruthy();
    expect(ai.getByRole("link", { name: "See the plans" }).getAttribute("href")).toBe("/plans");
    expect(ai.getByText("AI summaries are part of the paid plans (10 a month).")).toBeTruthy();
    expect(st.summary).toEqual([]);
  });
  it("a paid plan: opening the window or moving with ← → writes nothing; Read the AI summary writes it once, with the PDF download", async () => {
    st.user = { id: "u" }; st.plan = "silver";
    const ai = await openSummary();
    expect(ai.getByText("In your plan")).toBeTruthy();
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "ArrowRight" });
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "ArrowLeft" });
    expect(st.summary).toEqual([]);
    fireEvent.click(within(screen.getByRole("region", { name: "AI summary" })).getByRole("button", { name: "Read the AI summary" }));
    await screen.findByText("Revenue");
    expect(st.summary).toEqual([JSON.stringify({ link: "https://nsearchives.nseindia.in/corporate/t1.pdf" })]);
    expect(document.querySelector(".cdw-pg")!.textContent).toBe("p. 2");
    expect(screen.getByRole("button", { name: /Download AI summary/ })).toBeTruthy();
    expect(screen.getByText(/1 of 10 AI summaries used this month/)).toBeTruthy();
  });
  it("a call with nothing to summarise says why (the server's reason)", async () => {
    open(); await ready();
    fireEvent.click(cardOf("Company 000"));
    const ai = within(await screen.findByRole("region", { name: "AI summary" }));
    expect(ai.getByText("Not available for this call")).toBeTruthy();
    expect(ai.getByText("An AI summary is written from the call's transcript or presentation; neither is filed yet.")).toBeTruthy();
  });
});

describe("task #714: describe, never advise; the disclaimer stays", () => {
  const ADVICE = /\b(buy|sell|hold|target|best|multibagger|top pick|accumulate|recommend(ed|s)?)\b/i;
  it("no advice word on the page, in the open window or in the page's own words; the disclaimer is on screen", async () => {
    open();
    await ready();
    fireEvent.click(cardOf("Company 001"));
    await screen.findByRole("dialog");
    const text = document.body.textContent!.replace(/not a recommendation/gi, "");
    expect(text).not.toMatch(ADVICE);
    expect(document.body.textContent).toContain("Describes what the company said on its call, from its own filings; not a recommendation. Information only, not investment advice.");
    for (const f of readdirSync(__dirname).filter((n) => /\.(tsx?)$/.test(n) && !/\.test\./.test(n))) {
      const src = readFileSync(join(__dirname, f), "utf8").replace(/\/\/.*$/gm, "").replace(/not a recommendation/gi, "");
      expect(src.match(/"[^"\n]*"|`[^`\n]*`|'[^'\n]*'/g)?.filter((s) => ADVICE.test(s)) ?? [], f).toEqual([]);
    }
  });
});

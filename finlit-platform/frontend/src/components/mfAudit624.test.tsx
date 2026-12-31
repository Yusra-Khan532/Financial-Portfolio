// @vitest-environment jsdom
// Task #624 (the Mutual funds QA audit, part 1): MF-26 the search box keeps every letter typed, MF-33 a slow ETF request stops with an error after
// 10 seconds, MF-04 a page still loading waits inside the header and menus, MF-10 the /funds column names follow the page instead of an inner scroll box.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { useState } from "react";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SearchBox } from "./screener/FilterGroup";
import { ApiError } from "../lib/api";
import { ETF_TIMEOUT_MS, etfGet } from "../lib/etf";

const src = (p: string) => readFileSync(resolve(__dirname, "..", p), "utf8");
afterEach(() => { cleanup(); vi.useRealTimers(); vi.restoreAllMocks(); });

describe("MF-26: the search box keeps what is typed", () => {
  // the page writes the search to the address and reads it back late (a slow device); the late, shorter value must not replace the letters typed since
  function Slow({ sent }: { sent: string[] }) {
    const [q, setQ] = useState("");
    return <SearchBox value={q} label="Search schemes" placeholder="Search" delay={250} onChange={(v) => { sent.push(v); setQ(v); }} />;
  }
  it("sends one update with the whole word after the pause, not a letter at a time", () => {
    vi.useFakeTimers(); const sent: string[] = [];
    render(<Slow sent={sent} />); const box = screen.getByLabelText("Search schemes") as HTMLInputElement;
    fireEvent.focus(box);
    for (const v of ["h", "hd", "hdf", "hdfc"]) fireEvent.change(box, { target: { value: v } });
    expect(box.value).toBe("hdfc"); expect(sent).toEqual([]);
    act(() => { vi.advanceTimersByTime(260); });
    expect(sent).toEqual(["hdfc"]); expect(box.value).toBe("hdfc");
  });
  it("a value arriving from the page while typing does not overwrite the box", () => {
    const { rerender } = render(<SearchBox value="" label="Find" placeholder="Search" delay={250} onChange={() => {}} />);
    const box = screen.getByLabelText("Find") as HTMLInputElement;
    fireEvent.focus(box); fireEvent.change(box, { target: { value: "hdfc" } });
    rerender(<SearchBox value="h" label="Find" placeholder="Search" delay={250} onChange={() => {}} />);
    expect(box.value).toBe("hdfc");
  });
  it("Enter and leaving the box send at once; a change made elsewhere shows when the box is not in use", () => {
    vi.useFakeTimers(); const sent: string[] = [];
    const { rerender } = render(<SearchBox value="" label="Find" placeholder="Search" delay={250} onChange={(v) => sent.push(v)} />);
    const box = screen.getByLabelText("Find") as HTMLInputElement;
    fireEvent.focus(box); fireEvent.change(box, { target: { value: "axis" } }); fireEvent.keyDown(box, { key: "Enter" });
    expect(sent).toEqual(["axis"]);
    fireEvent.change(box, { target: { value: "axis b" } }); fireEvent.blur(box);
    expect(sent).toEqual(["axis", "axis b"]);
    rerender(<SearchBox value="axis b" label="Find" placeholder="Search" delay={250} onChange={(v) => sent.push(v)} />);   // the page took it
    rerender(<SearchBox value="" label="Find" placeholder="Search" delay={250} onChange={(v) => sent.push(v)} />);   // then "Clear filters"
    expect(box.value).toBe("");
  });
  it("without a pause (other screeners) every change is sent as before", () => {
    const sent: string[] = [];
    render(<SearchBox value="" label="Find" placeholder="Search" onChange={(v) => sent.push(v)} />);
    fireEvent.change(screen.getByLabelText("Find"), { target: { value: "s" } });
    expect(sent).toEqual(["s"]);
  });
  it("the screeners' toolbar uses the pause", () => {
    expect(src("components/screener/PageParts.tsx")).toMatch(/<SearchBox[^>]*delay=\{250\}/);
  });
});

describe("MF-33: a slow ETF request stops after 10 seconds", () => {
  it("throws a 408 'took too long' error when the time runs out", async () => {
    const timer = new AbortController();
    vi.spyOn(AbortSignal, "timeout").mockImplementation((ms) => { expect(ms).toBe(ETF_TIMEOUT_MS); return timer.signal; });
    vi.spyOn(globalThis, "fetch").mockImplementation((_u, init) => new Promise((_ok, fail) => {
      (init?.signal as AbortSignal).addEventListener("abort", () => fail(new DOMException("aborted", "AbortError")));
    }));
    const p = etfGet("/api/etf?x=1"); timer.abort();
    const err = await p.catch((e) => e);
    expect(err).toBeInstanceOf(ApiError); expect((err as ApiError).status).toBe(408); expect((err as ApiError).message).toMatch(/too long/);
  });
  it("a request the page cancels itself is not reported as slow", async () => {
    const mine = new AbortController();
    vi.spyOn(globalThis, "fetch").mockImplementation((_u, init) => new Promise((_ok, fail) => {
      (init?.signal as AbortSignal).addEventListener("abort", () => fail(new DOMException("aborted", "AbortError")));
    }));
    const p = etfGet("/api/etf?x=1", mine.signal); mine.abort();
    const err = await p.catch((e) => e);
    expect(err).not.toBeInstanceOf(ApiError);
  });
  it("the ETF list passes the query's own cancel signal", () => {
    expect(src("lib/etf.ts")).toContain('queryFn: ({ signal }) => etfGet<EtfList>("/api/etf?" + apiQuery(s), signal)');
  });
});

describe("MF-04: a page still loading waits inside the header and menus", () => {
  it("the header's page area wraps its page in Suspense with the page loader", () => {
    expect(src("components/Layout.tsx")).toMatch(/<Suspense fallback=\{<PageLoading[^>]*\/>\}><Outlet \/><\/Suspense>/);
  });
  it("and so does the menus' (components/PageSlot.tsx since task #666)", () => {
    expect(src("components/AppShell.tsx")).toMatch(/<div className=\{"shell-main"[^\n]*<PageSlot \/><\/div>/);
    const slot = src("components/PageSlot.tsx");
    expect(slot).toMatch(/<Suspense fallback=\{<Waiting [^>]*\/>\}><Outlet \/><\/Suspense>/);
    expect(slot).toMatch(/function Waiting[\s\S]*?return <PageLoading [^>]*route \/>;/);
  });
});

describe("MF-10: the /funds column names follow the page", () => {
  const table = src("mf/FundTable.tsx"), css = src("styles/mfaudit624.css");
  it("no inner scroll box; the names pin under the top bar and, on a phone, the section chips; the sideways buttons show", () => {
    const tag = table.match(/<HScroll label="schemes table"[^>]*>/)?.[0] ?? "";
    expect(tag).toMatch(/pinBelow="header\.top, \.ma-hub(, [^"]*)?"/); expect(tag).toContain("pinCells");   // task #656: and under the sticky filter bar
    expect(tag).not.toMatch(/\btall\b/); expect(tag).not.toContain("controls={false}");
    expect(table).toContain('import "../styles/mfaudit624.css"');
  });
  it("each header cell moves with an opaque fill and the Scheme cell keeps its sideways stickiness", () => {
    expect(css).toMatch(/\.mf-tw thead\.is-pinned > tr > :is\(th, td\) \{ transform: translateY\(var\(--pin, 0px\)\)/);
    expect(css).toMatch(/:not\(:first-child\) \{ position: relative; \}/);
    expect(css).toMatch(/\.mf-tw thead > tr > :is\(th, td\) \{ background: var\(--s1\); \}/);
  });
  it("the right edge fades while more columns are off to the side", () => {
    expect(css).toMatch(/\.mf-tw\.has-more \{ -webkit-mask-image: linear-gradient\(to right/);
  });
});

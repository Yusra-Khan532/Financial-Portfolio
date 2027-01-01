// @vitest-environment jsdom
// Task #927: the reader page. PDF.js itself is not run here (it is checked in real browsers); this is everything the page says and does around it.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryRouter, RouterProvider } from "react-router";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../lib/api";
import type { Events, Source } from "../ipoReader/viewer";

const D = (id: number, type: string, label: string, date: string | null, more = {}) => ({ id, type, label, date, source: "SEBI", sourceUrl: `https://www.sebi.gov.in/${id}.pdf`, bytes: 400_000, ranges: true, pages: 426, firstParts: [0, 6], checked: null, ...more });
const ALL = [D(3, "PROSPECTUS", "Prospectus", "2026-11-04"), D(2, "RHP", "RHP", "2026-10-29"), D(1, "DRHP", "DRHP", "2026-06-27")];
let answer: unknown;
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => { if (answer instanceof Error) throw answer; return answer; } }));
const api = { go: vi.fn(), zoom: vi.fn(), fit: vi.fn(), find: vi.fn(), to: vi.fn(), again: vi.fn(), close: vi.fn() };
const opened: { from: Source; on: Events }[] = [];
let fails: unknown[] = [];
vi.mock("../ipoReader/viewer", () => ({ open: async (_b: unknown, from: Source, on: Events) => { opened.push({ from, on }); const f = fails.shift(); if (f) throw f; on.pages(426); on.page(1); on.first(); on.scale(125, true); on.contents([{ title: "Risk factors", dest: "r", items: [] }]); return api; } }));
import IpoDocument from "./IpoDocument";
import { InfoProvider } from "../components/Info";

const show = async (path = "/ipo/7/drhp") => {
  const r = createMemoryRouter([{ path: "/ipo/:id/drhp", element: <IpoDocument /> }, { path: "*", element: <p>elsewhere</p> }], { initialEntries: [path] });
  await act(async () => { render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: 1 } } })}><InfoProvider><RouterProvider router={r} /></InfoProvider></QueryClientProvider>); });
  for (let i = 0; i < 4; i++) await act(async () => { await new Promise((ok) => setTimeout(ok, 5)); });
  return r;
};
beforeEach(() => { answer = { id: 7, name: "Example Cables Ltd.", board: "sme", docs: ALL, part: 65536, notPublic: false }; opened.length = 0; fails = [];
  Object.values(api).forEach((f) => f.mockClear()); vi.stubGlobal("fetch", vi.fn(async () => new Response(new Uint8Array(65536), { status: 206 }))); vi.stubGlobal("matchMedia", () => ({ matches: false })); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("the reader (task #927)", () => {
  it("one bar: Back, the company, the document, its date, its source; the page is kept out of search and fills the screen", async () => {
    await show();
    const bar = screen.getByRole("toolbar", { name: "Document" }).textContent!;
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Example Cables: DRHP"); expect(screen.getByRole("link", { name: "Example Cables" }).getAttribute("href")).toMatch(/^\/ipo\/\d+$/); expect(bar).toMatch(/DRHP.*27 Jun 2026.*SEBI/);
    expect(document.querySelector('meta[name="robots"]')?.getAttribute("content")).toBe("noindex"); expect(document.documentElement.classList.contains("idoc-on")).toBe(true);
    expect(screen.queryByRole("button", { name: /download|print/i })).toBeNull(); expect(screen.queryByRole("link", { name: /download|print/i })).toBeNull();
    cleanup(); expect(document.documentElement.classList.contains("idoc-on")).toBe(false); expect(document.querySelector('meta[name="robots"]')).toBeNull();
  });
  it("the small line in the i: whose document it is", async () => {
    await show(); fireEvent.click(screen.getByRole("button", { name: /this document/i }));
    expect(document.body.textContent).toContain("Document from SEBI. FinLit does not store or edit it. Not investment advice.");
  });
  it("asks for the first page's parts before the reader has loaded, by the document's number only", async () => {
    await show();
    const urls = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls.map((c) => c[0] as string);
    expect(urls.length).toBe(2); expect(urls.every((u) => u.endsWith("/api/ipo-docs/1/file"))).toBe(true);
  });
  it("more than one document: a switch, and a line that a newer one is there; ?doc= opens that one", async () => {
    const r = await show();
    expect([...(screen.getByLabelText("Document", { selector: "select" }) as HTMLSelectElement).options].map((o) => o.textContent)).toEqual(expect.arrayContaining(["DRHP", "RHP", "Prospectus"]));
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: /A newer document \(Prospectus\) is available/ })); });
    expect(r.state.location.search).toBe("?doc=prospectus"); expect(screen.queryByText(/A newer document/)).toBeNull();
    cleanup(); await show("/ipo/7/drhp?doc=rhp"); expect(screen.getByRole("toolbar", { name: "Document" }).textContent).toContain("29 Oct 2026");
  });
  it("page jump, zoom, fit width, contents and search speak to the document", async () => {
    await show();
    const pg = screen.getByRole("textbox", { name: /^Page, of 426/ }); fireEvent.focus(pg); fireEvent.change(pg, { target: { value: "40" } }); fireEvent.submit(pg); expect(api.go).toHaveBeenCalledWith(40);
    fireEvent.click(screen.getByRole("button", { name: "Zoom in" })); expect(api.zoom).toHaveBeenCalledWith(1); fireEvent.click(screen.getByRole("button", { name: "Fit width" })); expect(api.fit).toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Contents" })); fireEvent.click(screen.getByText("Risk factors")); expect(api.to).toHaveBeenCalledWith("r");
    fireEvent.keyDown(window, { key: "f", ctrlKey: true }); const f = screen.getByRole("searchbox"); fireEvent.change(f, { target: { value: "lead manager" } }); fireEvent.submit(f); expect(api.find).toHaveBeenCalledWith("lead manager", "next");
    act(() => opened[0].on.found({ state: "found", at: 3, of: 31 })); expect(screen.getByText("3 of 31")).toBeTruthy();
  });
  it("a document that does not open keeps the header and says so, with Try again and the source in a new tab", async () => {
    fails = [new Error("gone")]; await show();
    expect(screen.getByRole("alert").textContent).toContain("This document could not be opened here right now");
    const a = screen.getByRole("link", { name: /Open on SEBI/ }); expect([a.getAttribute("href"), a.getAttribute("target")]).toEqual(["https://www.sebi.gov.in/1.pdf", "_blank"]); expect(a.getAttribute("rel")).toContain("noopener");
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Try again" })); await new Promise((ok) => setTimeout(ok, 10)); });
    expect(opened).toHaveLength(2); expect(screen.queryByRole("alert")).toBeNull();
  });
  it("a source that stops sending parts, or never did, is read whole with its progress", async () => {
    fails = [Object.assign(new Error("whole"), { kind: "whole" })]; await show(); expect(opened.map((o) => "url" in o.from)).toEqual([false, true]);
    cleanup(); opened.length = 0; answer = { ...(answer as object), docs: [D(5, "RHP", "RHP", null, { ranges: false })] }; await show();
    expect("url" in opened[0].from).toBe(true); expect(screen.getByText("Date not printed")).toBeTruthy();
  });
  it.each([[{ docs: [], notPublic: false }, "DRHP not available yet"], [{ docs: [], notPublic: true }, "DRHP not public yet"]])("no document: %o", async (more, words) => {
    answer = { ...(answer as object), ...more }; await show(); expect(screen.getByText(words)).toBeTruthy(); expect(screen.getByRole("link", { name: "IPO page" }).getAttribute("href")).toBe("/ipo/7"); expect(opened).toHaveLength(0);
  });
  it("an address with no IPO behind it says so", async () => {
    answer = new ApiError(404, { detail: "No IPO with that id" }); await show("/ipo/123456/drhp"); expect(screen.getByText("There is no IPO at this address")).toBeTruthy();
  });
  it("our own PDF.js, loaded by this page only, with its step that reads the last page first left out of our copy", () => {
    const cfg = readFileSync(join(__dirname, "../../vite.config.ts"), "utf8"); expect(cfg).toContain("checkLastPage");
    const src = readFileSync(join(__dirname, "../ipoReader/viewer.ts"), "utf8"); expect(src).toContain("disableAutoFetch: true, disableStream: true"); expect(src).not.toMatch(/https?:\/\//);
  });
});

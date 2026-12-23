// @vitest-environment jsdom
// Task #915: the company box keeps the room of the rows still to come (classification, Learn doc line, Discover themes), so nothing under it moves when they
// arrive; it keeps none for a row that will not come, and the room says nothing a reader or a search engine could take for text.
import { cleanup, render, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../lib/api";

type Gate = { ok: (v: unknown) => void; no: (e: unknown) => void };
let gates: Record<string, Gate> = {};
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: (p: string) => new Promise((ok, no) => { gates[p.split("?")[0]] = { ok, no }; }) }));
import { ClassPathDoc } from "./Hero";
import { ThemeChips } from "./DiscoverThemes";

afterEach(() => { cleanup(); gates = {}; });
const FULL = ["Information Technology", "Computers - Software & Consulting", "IT - Software", "Computers - Software & Consulting"];
const LEARN = "/api/learn/entity", TAX = "/api/taxonomy/company/TCS", DISC = "/api/discovery/company";
const NSE = { symbol: "TCS", macro_sector: "Information Technology", sector: "Information Technology", industry: "IT - Software", basic_industry: "Computers - Software & Consulting", source: "basic_industry", note: null };
const DOC = { doc: { doc_id: "d", name: "Computers", level: "sub", to: "/learn/sectors/x", exact: true }, line: "l", companies: 71, state: null, change: null };
const show = (el: React.ReactElement) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{el}</MemoryRouter></QueryClientProvider>).container;
const rooms = (c: HTMLElement) => [...c.querySelectorAll(".hx-room")].map((x) => x.className.split(" ")[0]);

describe("task #915: the company box keeps the room of the rows to come", () => {
  it("a classified company: the four chips and the doc line, unseen and without text, until each answer comes", async () => {
    const c = show(<ClassPathDoc symbol="TCS" fallback="IT - Software" levels={FULL} />);
    expect(rooms(c)).toEqual(["hx-cls", "lk-eline"]);
    expect(c.textContent!.trim()).toBe("");
    expect([...c.querySelectorAll(".hx-room")].every((x) => x.getAttribute("aria-hidden") === "true")).toBe(true);
    expect([...c.querySelectorAll(".hx-room b")].slice(0, 4).map((x) => x.getAttribute("data-room"))).toEqual(["Information Technology", "Information Technology", "IT - Software", "Computers - Software & Consulting"]);
    gates[TAX].ok(NSE);
    await waitFor(() => expect(rooms(c)).toEqual(["lk-eline"]));
    gates[LEARN].ok(DOC);
    await waitFor(() => expect(rooms(c)).toEqual([]));
    expect(c.textContent).toContain("Open the 2-minute view");
  });
  it("a company without a basic industry has no doc: no room is kept for the line", () => {
    expect(rooms(show(<ClassPathDoc symbol="TCS" levels={["Industrials", "Capital Goods", "Industrial Manufacturing", ""]} />))).toEqual(["hx-cls"]);
    cleanup();
    const c = show(<ClassPathDoc symbol="TCS" levels={["", "Mining & Mineral products", "", ""]} />);
    expect(rooms(c)).toEqual(["hx-cls"]);
    expect(c.querySelectorAll(".hc-s")).toHaveLength(1);   // the one "Industry" chip it will show
  });
  it("no doc after all, or the docs switched off: the room goes", async () => {
    const c = show(<ClassPathDoc symbol="TCS" levels={FULL} />);
    gates[LEARN].no(new ApiError(404, {}));
    await waitFor(() => expect(rooms(c)).toEqual(["hx-cls"]));
  });
  it("Discover: room while it is read, then the line; none when it cannot be read", async () => {
    const c = show(<ThemeChips symbol="TCS" name="Tata Consultancy Services Ltd" />);
    expect(rooms(c)).toEqual(["dth"]);
    expect(c.textContent!.trim()).toBe("");
    gates[DISC].no(new ApiError(404, {}));
    await waitFor(() => expect(rooms(c)).toEqual([]));
    expect(c.textContent).toContain("is not in a Discover theme yet");
  });
});

// @vitest-environment jsdom
// Task #958, test case 54: the Community page. Copy puts the text on the clipboard, Posted tells the server, and nothing is posted by the page.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { CommunityPostsPage } from "./CommunityPosts";

const auth = vi.hoisted(() => ({ now: { ready: true, isAdmin: true, user: { mfaOk: true } } }));
vi.mock("../lib/auth", () => ({ useAuth: () => auth.now }));
const P = { id: 4, kind: "ipo", title: "IPO listing day", body: "*Lists today*\nGodavari Power", note: null, ready_at: "2026-12-23T03:30:00Z", due_at: "2026-12-23T04:00:00Z", posted_at: null as string | null, posted_by: null as string | null, state: "late" };
let sent: { path: string; body: unknown }[], copied: string[];

beforeEach(() => {
  sent = []; copied = []; auth.now = { ready: true, isAdmin: true, user: { mfaOk: true } };
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: async (t: string) => { copied.push(t); } } });
  vi.stubGlobal("fetch", vi.fn(async (u: RequestInfo | URL, init?: RequestInit) => {
    const path = String(u), json = (b: unknown) => new Response(JSON.stringify(b), { status: 200, headers: { "Content-Type": "application/json" } });
    if (init?.method === "POST") { sent.push({ path, body: JSON.parse(String(init.body)) }); return json(P); }
    const posts = path.includes("waiting") ? [P] : path.includes("show=posted") ? [{ ...P, state: "posted", posted_at: "2026-12-23T03:40:00Z", posted_by: "team@example.com" }] : [];
    return json({ posts, next: null, counts: { waiting: 1, late: 1, posted: 1, missed: 0 }, invite: null });
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const open = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/admin/community"]}><CommunityPostsPage /></MemoryRouter></QueryClientProvider>);

describe("Community posts", () => {
  it("is for administrators with the authenticator code", () => {
    auth.now = { ready: true, isAdmin: false, user: { mfaOk: true } };
    open();
    expect(screen.getByText(/Administrators only/)).toBeTruthy();
    expect(fetch).not.toHaveBeenCalled();
  });
  it("copies the text as it is, marks it posted, and says what is late", async () => {
    open();
    const card = await screen.findByRole("article", { name: "IPO listing day" });
    expect(card.textContent).toContain("Late");
    expect(card.textContent).toMatch(/Ready 23 Dec, 9:00\sam/i);
    expect(screen.getByText(/1 is late/)).toBeTruthy();
    fireEvent.click(screen.getByText("Copy"));
    await waitFor(() => expect(copied).toEqual([P.body]));
    expect(await screen.findByText(/Paste it in WhatsApp/)).toBeTruthy();
    expect(sent).toEqual([]);
    fireEvent.click(screen.getByRole("button", { name: "Posted" }));
    await waitFor(() => expect(sent).toEqual([{ path: expect.stringContaining("/api/admin/alerts2/community/4"), body: { posted: true } }]));
  });
  it("shows who posted it, and takes it back", async () => {
    open();
    fireEvent.click(await screen.findByRole("button", { name: "Posted (1)" }));
    expect(await screen.findByText(/Posted by team@example.com/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Not posted" }));
    await waitFor(() => expect(sent.at(-1)?.body).toEqual({ posted: false }));
  });
});

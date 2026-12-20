// @vitest-environment jsdom
// Task #845 (FinLit AI C4): the "Since you last read" line names the rewritten and new sections (each jumps there) and the new What changed
// lines, and says nothing when nothing changed; "Tell me when" adds a company or a topic, shows the server's reason when it refuses, and removes one.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ list: { watches: [] as unknown[], docs: [] as unknown[], max: 30 }, sends: [] as [string, string, unknown][], refuse: false }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async () => st.list),
  apiSend: vi.fn(async (m: string, p: string, b?: unknown) => {
    st.sends.push([m, p, b]);
    if (st.refuse) throw Object.assign(new Error("400"), { body: { detail: "No listed company with that symbol." } });
    if (m === "PUT") st.list = { ...st.list, watches: [...st.list.watches, { id: 9, kind: (b as { kind: string }).kind, value: "x", label: "HDFC Bank", createdAt: "" }] };
    if (m === "DELETE") st.list = { ...st.list, watches: [] };
    return {};
  }) }));

import { SinceLine, TellMeWhen } from "./TellMe";

const wrap = (n: React.ReactNode) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>{n}</MemoryRouter></QueryClientProvider>);
beforeEach(() => { st.list = { watches: [], docs: [{ docId: "B15", name: "Bank credit and deposits", to: "/learn/economy/bank-credit-and-deposits" }], max: 30 }; st.sends = []; st.refuse = false; });
afterEach(cleanup);

describe("Since you last read", () => {
  it("names the rewritten and new sections, each a jump, and the new lines", () => {
    const jump = vi.fn();
    wrap(<SinceLine since={{ last_read: "2026-12-10T08:00:00Z", rewritten: [{ key: "quarter", title: "The latest quarter in numbers" }],
      added: [{ key: "watch", title: "What to watch next" }], changes: 3 }} jump={jump} />);
    const line = screen.getByRole("status");
    expect(line.textContent).toContain("Since you last read it on 10 Dec 2026:");
    expect(line.textContent).toContain("1 section rewritten (The latest quarter in numbers).");
    expect(line.textContent).toContain("1 new section (What to watch next).");
    expect(line.textContent).toContain("3 new lines in What changed.");
    fireEvent.click(within(line).getByRole("button", { name: "The latest quarter in numbers" }));
    expect(jump).toHaveBeenCalledWith("quarter");
  });
  it("says nothing on a first read or when nothing changed", () => {
    const { container } = wrap(<><SinceLine since={null} jump={() => {}} /><SinceLine since={{ last_read: "2026-12-10T08:00:00Z", rewritten: [], added: [], changes: 0 }} jump={() => {}} /></>);
    expect(container.textContent).toBe("");
  });
});

describe("Tell me when", () => {
  it("adds a company, removes it, and lists the docs followed", async () => {
    wrap(<TellMeWhen />);
    expect(await screen.findByRole("link", { name: "Bank credit and deposits" })).toBeTruthy();
    fireEvent.change(screen.getByLabelText("NSE symbol"), { target: { value: "hdfcbank" } });
    fireEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(await screen.findByText("HDFC Bank")).toBeTruthy();
    expect(st.sends[0]).toEqual(["PUT", "/api/learn/watch", { kind: "company", value: "hdfcbank" }]);
    fireEvent.click(screen.getByRole("button", { name: "Stop telling me about HDFC Bank" }));
    await waitFor(() => expect(screen.queryByText("HDFC Bank")).toBeNull());
    expect(st.sends[1]).toEqual(["DELETE", "/api/learn/watch/9", undefined]);
  });
  it("takes a topic, and shows the server's reason when it refuses", async () => {
    wrap(<TellMeWhen />);
    fireEvent.change(await screen.findByLabelText("What to watch"), { target: { value: "topic" } });
    expect(screen.getByLabelText("Topic")).toBeTruthy();
    st.refuse = true;
    fireEvent.change(screen.getByLabelText("Topic"), { target: { value: "NOSUCH" } });
    fireEvent.click(screen.getByRole("button", { name: "Add" }));
    expect((await screen.findByRole("alert")).textContent).toBe("No listed company with that symbol.");
  });
});

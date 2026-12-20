// @vitest-environment jsdom
// Task #781 (FinLit AI plan D18): memory and history.
//  1. Account > FinLit AI shows every fact FinLit AI keeps about the member, and the member edits, deletes, adds and clears them.
//  2. Chat History searches past chats: the server's kept questions (with the answer's key line that matched) and this browser's own list,
//     answers kept here included.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountAiFacts } from "./AccountAiFacts";
import { AskHistoryView, inChats } from "./AskHistory";
import { saveChat, clearChats } from "../lib/askChats";

const net = vi.hoisted(() => ({ gets: [] as string[], sends: [] as { m: string; p: string; b: unknown }[], facts: [] as Record<string, unknown>[] }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real,
    apiGet: async (p: string) => {
      net.gets.push(p);
      if (p === "/api/ask/facts") return { facts: net.facts, max: 30, remember: true };
      const q = new URL(p, "http://x").searchParams.get("q");
      const all = [{ id: 1, askedAt: "2026-12-10T09:00:00Z", topic: "company:TCS:results", subjectKind: "company", subjectId: "TCS", intent: "results", question: "How did TCS do in Q2?" },
        { id: 2, askedAt: "2026-12-11T09:00:00Z", topic: "concept:roce:concept", subjectKind: "concept", subjectId: "roce", intent: "concept", question: "What is ROCE?" }];
      const items = q ? [{ ...all[0], match: "Attrition fell to 13.3%" }] : all;
      return { items, count: 2, remember: true, retentionDays: 180, maxRows: 200, ...(q ? { q, matched: 1 } : {}) };
    },
    apiSend: async (m: string, p: string, b?: unknown) => {
      net.sends.push({ m, p, b });
      if (m === "POST") return { id: 9, text: (b as { text: string }).text, kind: "horizon", source: "member", createdAt: "", updatedAt: "" };
      if (m === "PATCH") return { id: 7, text: (b as { text: string }).text, kind: "horizon", source: "chat", createdAt: "", updatedAt: "" };
      if (p === "/api/ask/facts") return { status: "cleared", deleted: 2 };
      return { status: "deleted" };
    } };
});
afterEach(() => { cleanup(); net.gets = []; net.sends = []; net.facts = []; clearChats(); vi.useRealTimers(); });

describe("what FinLit AI remembers about the member", () => {
  it("shows every fact, and the member edits, deletes, adds and clears them", async () => {
    net.facts = [{ id: 7, text: "I invest for 15 years", kind: "horizon", source: "chat", createdAt: "", updatedAt: "" },
      { id: 8, text: "I avoid tobacco companies", kind: "avoid", source: "member", createdAt: "", updatedAt: "" }];
    await act(async () => { render(<AccountAiFacts />); });
    const list = screen.getByRole("list", { name: "Facts FinLit AI keeps about you" });
    expect(within(list).getAllByRole("listitem").map((li) => li.querySelector(".aim-fact-t")?.textContent))
      .toEqual(["I invest for 15 yearsTime horizon · from the chat", "I avoid tobacco companiesAvoid · added here"]);
    fireEvent.click(screen.getByRole("button", { name: "Edit: I invest for 15 years" }));
    fireEvent.change(screen.getByLabelText("Edit this fact"), { target: { value: "I invest for 20 years" } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Save" })); });
    expect(net.sends.at(-1)).toEqual({ m: "PATCH", p: "/api/ask/facts/7", b: { text: "I invest for 20 years" } });
    expect(screen.getByText("I invest for 20 years")).toBeTruthy();
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Delete: I avoid tobacco companies" })); });
    expect(net.sends.at(-1)).toEqual({ m: "DELETE", p: "/api/ask/facts/8", b: undefined });
    fireEvent.change(screen.getByLabelText("Add a fact"), { target: { value: "Saving for a house in 2030" } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Add" })); });
    expect(net.sends.at(-1)).toEqual({ m: "POST", p: "/api/ask/facts", b: { text: "Saving for a house in 2030" } });
    fireEvent.click(screen.getByRole("button", { name: "Delete all facts" }));
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Yes, delete them" })); });
    expect(net.sends.at(-1)).toEqual({ m: "DELETE", p: "/api/ask/facts", b: undefined });
    expect(screen.getByText("FinLit AI keeps no facts about you.")).toBeTruthy();
  });
});

describe("search over past chats", () => {
  it("asks the server with the words and shows the key line that matched", async () => {
    await act(async () => { render(<MemoryRouter><AskHistoryView server recent={[]} onAsk={() => {}} onClearLocal={() => {}} /></MemoryRouter>); });
    expect(screen.getAllByRole("listitem").length).toBe(2);
    fireEvent.change(screen.getByLabelText("Search your past chats"), { target: { value: "attrition" } });
    await act(async () => { await new Promise((r) => setTimeout(r, 300)); });
    expect(net.gets.at(-1)).toBe("/api/ask/history?limit=50&q=attrition");
    expect(screen.getByRole("status").textContent).toBe("1 past chat matches “attrition”.");
    const items = screen.getAllByRole("listitem");
    expect(items.length).toBe(1);
    expect(items[0].textContent).toContain("“Attrition fell to 13.3%”");
  });
  it("searches this browser's list by its questions and the answers kept here", async () => {
    saveChat("c1", [{ role: "user", content: "Tell me about Infosys" }, { role: "assistant", content: "Infosys's deal wins were $4.1 billion." }]);
    expect(inChats("Tell me about Infosys", "deal wins")).toBe(true);
    expect(inChats("Tell me about Infosys", "infosys")).toBe(true);
    expect(inChats("Tell me about Infosys", "wipro")).toBe(false);
    await act(async () => { render(<MemoryRouter><AskHistoryView server={false} recent={["Tell me about Infosys", "What is ROCE?"]} onAsk={() => {}} onClearLocal={() => {}} /></MemoryRouter>); });
    fireEvent.change(screen.getByLabelText("Search your past chats"), { target: { value: "deal wins" } });
    await act(async () => { await new Promise((r) => setTimeout(r, 300)); });
    expect(screen.getByRole("list", { name: "Recent questions" }).textContent).toBe("Tell me about Infosys");
  });
});

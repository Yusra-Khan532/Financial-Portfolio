// @vitest-environment jsdom
// Task #565: the conversations FinLit AI keeps in this browser so a History click can open one instead of asking again.
import { afterEach, describe, expect, it } from "vitest";
import { chatComplete, clearChats, findChat, forgetQuestion, loadChats, saveChat, type SavedMsg } from "./askChats";

afterEach(() => { try { localStorage.clear(); } catch { /* none */ } });
const u = (content: string): SavedMsg => ({ role: "user", content });
const a = (content: string, extra: Record<string, unknown> = {}): SavedMsg => ({ role: "assistant", content, ...extra });

describe("task #565: kept conversations", () => {
  it("keeps only finished answers: not one still being written, a failed one, or the 'not saved here' note", () => {
    expect(chatComplete([u("q"), a("Answer.")])).toBe(true);
    expect(chatComplete([u("q"), a("", { ai: { status: "Reading FinLit's data" } })])).toBe(false);
    expect(chatComplete([u("q"), a("Part", { ai: { status: "Writing" } })])).toBe(false);
    expect(chatComplete([u("q"), a("Could not finish.", { ai: { error: true } })])).toBe(false);
    expect(chatComplete([u("q"), a("Not saved here.", { notKept: true })])).toBe(false);
    expect(chatComplete([a("Hello")])).toBe(false);
  });

  it("finds the newest conversation that asked the question, and where", () => {
    saveChat("c1", [u("q1"), a("one")], new Date("2026-12-06T10:00:00Z"));
    saveChat("c2", [u("q0"), a("zero"), u("q1"), a("one again")], new Date("2026-12-06T11:00:00Z"));
    const hit = findChat(" q1 ");
    expect(hit?.chat.id).toBe("c2");
    expect(hit?.at).toBe(2);
    expect(findChat("never asked")).toBeNull();
    saveChat("c1", [u("q1"), a("one"), u("q2"), a("two")]);                      // saved again: it moves to the front, once
    expect(loadChats().map((c) => c.id)).toEqual(["c1", "c2"]);
    expect(findChat("q1")?.chat.id).toBe("c1");
  });

  it("deleting a question drops its exchange; clearing drops everything", () => {
    saveChat("c1", [u("q1"), a("one"), u("q2"), a("two")]);
    saveChat("c2", [u("q1"), a("again")]);
    forgetQuestion("q1");
    expect(findChat("q1")).toBeNull();
    expect(loadChats().map((c) => [c.id, c.msgs.map((m) => m.content)])).toEqual([["c1", ["q2", "two"]]]);
    clearChats();
    expect(loadChats()).toEqual([]);
  });

  it("keeps at most 30 conversations and stays small, the oldest going first", () => {
    for (let i = 0; i < 35; i++) saveChat(`c${i}`, [u(`q${i}`), a("x".repeat(20_000))]);
    const kept = loadChats();
    expect(kept.length).toBeLessThanOrEqual(30);
    expect(JSON.stringify(kept).length).toBeLessThanOrEqual(400_000);
    expect(kept[0].id).toBe("c34");
    expect(findChat("q0")).toBeNull();
  });

  it("ignores a damaged store", () => {
    localStorage.setItem("finlit-ai-chats", "{not json");
    expect(loadChats()).toEqual([]);
    localStorage.setItem("finlit-ai-chats", JSON.stringify([{ id: 1 }, { id: "ok", at: "x", msgs: [{ role: "user", content: "q" }, { role: "assistant", content: "a" }] }]));
    expect(loadChats().map((c) => c.id)).toEqual(["ok"]);
  });
});

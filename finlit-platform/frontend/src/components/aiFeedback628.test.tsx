// @vitest-environment jsdom
// Task #628 (the team's "FinLit AI Chatbot UI Issues" of 8 Dec 2026, issue 13): Copy shows "Copied ✓"; a thumbs down on a FinLit AI answer asks what
// went wrong (Wrong data, Outdated, Didn't answer, Formatting), and the reason goes to the team with the vote.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AiFeedback } from "./AiFeedback";

const sent: unknown[] = [];
vi.mock("../lib/api", () => ({ apiSend: vi.fn(async (_m: string, _p: string, body: unknown) => { sent.push(body); return { status: "saved" }; }) }));
beforeEach(() => { sent.length = 0; localStorage.clear(); });
afterEach(cleanup);

describe("task #628: feedback on FinLit AI answers", () => {
  it("Copy says Copied ✓ beside the button", async () => {
    Object.assign(navigator, { clipboard: { writeText: vi.fn(async () => {}) } });
    render(<AiFeedback surface="ask" refKey="R|q" text="An answer." />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Copy this answer" })); });
    expect(screen.getByRole("status").textContent).toBe("Copied ✓");
  });
  it("a thumbs down asks what went wrong, and the reason chosen is sent with the vote", async () => {
    render(<AiFeedback surface="ask" refKey="R|q" text="Answer." question="How is Reliance?" reasons />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Bad answer" })); });
    expect(sent.at(-1)).toMatchObject({ rating: -1 });
    expect(screen.getByText("Thanks. What went wrong?")).toBeTruthy();
    const why = screen.getByRole("group", { name: "What went wrong" });
    expect(within(why).getAllByRole("button").map((b) => b.textContent)).toEqual(["Wrong data", "Outdated", "Didn't answer", "Formatting"]);
    await act(async () => { fireEvent.click(within(why).getByRole("button", { name: "Outdated" })); });
    expect(sent.at(-1)).toMatchObject({ surface: "ask", ref: "R|q", rating: -1, reason: "outdated", question: "How is Reliance?" });
    expect(screen.queryByRole("group", { name: "What went wrong" })).toBeNull();
    expect(screen.getByText(/“Outdated” noted/)).toBeTruthy();
  });
  it("without `reasons` (the other AI texts) a thumbs down is thanked as before, and a thumbs up never asks", async () => {
    render(<AiFeedback surface="company_brief" refKey="TCS|d" text="Brief." />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Bad answer" })); });
    expect(screen.getByText(/Thanks, noted/)).toBeTruthy();
    expect(screen.queryByRole("group", { name: "What went wrong" })).toBeNull();
    cleanup();
    render(<AiFeedback surface="ask" refKey="R|2" text="Answer." reasons />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Good answer" })); });
    expect(screen.queryByRole("group", { name: "What went wrong" })).toBeNull();
    expect((sent.at(-1) as { reason?: string }).reason).toBeUndefined();
  });
});

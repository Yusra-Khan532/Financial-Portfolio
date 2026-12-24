// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { AskFollowups, safeFollowups } from "./AskFollowups";

afterEach(cleanup);

describe("follow-up chips (the qualitative answer shape, 24 Dec 2026)", () => {
  it("keeps two or three plain questions, each once", () => {
    expect(safeFollowups(["How did margins change in Q2 FY27?", "How did margins change in Q2 FY27?", "  How does it compare\nwith TCS?  "]))
      .toEqual(["How did margins change in Q2 FY27?", "How does it compare with TCS?"]);
    expect(safeFollowups(["a?", "No question mark here", 42, null, "x".repeat(150) + "?"])).toEqual([]);
    expect(safeFollowups(["One more question here?", "Two more questions here?", "Three more questions?", "Four more questions here?"])).toHaveLength(3);
    expect(safeFollowups("How did margins change?")).toEqual([]);
    expect(safeFollowups(undefined)).toEqual([]);
  });

  it("draws nothing without questions", () => {
    const { container } = render(<AskFollowups qs={[]} busy={false} onPick={() => {}} />);
    expect(container.firstChild).toBeNull();
  });

  it("asks a question on tap, once", () => {
    const onPick = vi.fn();
    render(<AskFollowups qs={["How did margins change in Q2 FY27?", "How does it compare with TCS?"]} busy={false} onPick={onPick} />);
    expect(screen.getByRole("group", { name: "You could ask next" })).toBeTruthy();
    const b = screen.getByRole("button", { name: "How does it compare with TCS?" });
    fireEvent.click(b);
    expect(onPick).toHaveBeenCalledWith("How does it compare with TCS?");
    expect(b.getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "How did margins change in Q2 FY27?" }));
    expect(onPick).toHaveBeenCalledTimes(1);
  });

  it("waits while an answer is being written", () => {
    const onPick = vi.fn();
    render(<AskFollowups qs={["How did margins change in Q2 FY27?", "How does it compare with TCS?"]} busy onPick={onPick} />);
    const b = screen.getByRole("button", { name: "How did margins change in Q2 FY27?" }) as HTMLButtonElement;
    expect(b.disabled).toBe(true);
    fireEvent.click(b);
    expect(onPick).not.toHaveBeenCalled();
  });
});

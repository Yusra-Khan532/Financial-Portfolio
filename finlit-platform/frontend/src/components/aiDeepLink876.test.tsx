// @vitest-environment jsdom
// Task #876 (seen 20 Dec 2026): opening https://finlitventures.com/ai showed "Page not found". /ai now opens the home page with FinLit AI's panel open, as
// the header's "Ask FinLit AI" button does, for a signed-out visitor too; /?ask=1&q=... asks the question once the panel is open. The server side (the
// 301 from /ai, query kept) is tested in backend/tests/test_ai_address_876.py.
import { act, cleanup, render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { MemoryRouter, Navigate, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { OPEN_AI, takePendingQuestion } from "./assistantEvents";

vi.mock("./Assistant", () => ({ Assistant: ({ startOpen }: { startOpen?: boolean }) => <div role="dialog" aria-label="Ask FinLit AI">{startOpen ? "open" : "closed"}</div> }));
import { AssistantLauncher } from "./AssistantLauncher";

function Where() { const l = useLocation(); return <output aria-label="where">{l.pathname + l.search}</output>; }

let off: (() => void) | null = null;
afterEach(() => { off?.(); off = null; cleanup(); });

function site(at: string) {
  const opened = vi.fn();
  addEventListener(OPEN_AI, opened);
  off = () => removeEventListener(OPEN_AI, opened);
  render(<MemoryRouter initialEntries={[at]}>
    <Routes>
      <Route path="/" element={<p>Home</p>} />
      <Route path="ai" element={<Navigate to="/?ask=1" replace />} />
    </Routes>
    <Where /><AssistantLauncher />
  </MemoryRouter>);
  return opened;
}

describe("/ai opens FinLit AI (task #876)", () => {
  it("/ai lands on the home page with the panel open, and the address is left clean", async () => {
    const opened = site("/ai");
    await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
    expect(opened).toHaveBeenCalled();
    expect((await screen.findByRole("dialog", { name: "Ask FinLit AI" })).textContent).toBe("open");
    expect(screen.getByText("Home")).toBeTruthy();
    expect(screen.getByLabelText("where").textContent).toBe("/");
  });
  it("/?ask=1&q=... asks the question once the panel is open", async () => {
    site("/?ask=1&q=What%20is%20P%2FE%3F");
    await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
    expect(takePendingQuestion()).toBe("What is P/E?");
    expect(screen.getByLabelText("where").textContent).toBe("/");
  });
  it("any other address leaves the panel closed", async () => {
    const opened = site("/");
    await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
    expect(opened).not.toHaveBeenCalled();
    expect(screen.queryByRole("dialog")).toBeNull();
  });
  it("the site's routes send /ai there", () => {
    expect(readFileSync("src/App.tsx", "utf8")).toContain('<Route path="ai" element={<Navigate to="/?ask=1" replace />} />');
  });
});

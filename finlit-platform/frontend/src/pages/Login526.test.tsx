// @vitest-environment jsdom
// Task #526 (4 Dec 2026, the team's screenshot of the sign-in page): "in this y is not capital after comma / remove comma and full stop as show in
// red box". The heading read "Your research, your way." It now reads "Your research" over "Your way": Y capital, no comma, no full stop, the two
// lines kept by a line break (without the comma they would run together as one line on a wide screen).
import { cleanup, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("../lib/auth", () => ({ useAuth: () => ({ refresh: vi.fn(), user: null }) }));
import { Login } from "./Login";

afterEach(cleanup);

describe("task #526: the sign-in heading", () => {
  it("reads 'Your research' then 'Your way', with a capital Y and no comma or full stop", () => {
    const { container } = render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/login"]}><Login /></MemoryRouter></QueryClientProvider>);
    const h1 = container.querySelector(".login-l h1")!;
    expect(h1.textContent).toBe("Your researchYour way");
    expect(h1.querySelector("br")).not.toBeNull();                 // always two lines
    expect(h1.querySelector("em")!.textContent).toBe("Your way");  // the gold italic line keeps its style
    expect(h1.textContent).not.toMatch(/[,.]/);
  });
});

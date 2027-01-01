// @vitest-environment jsdom
// 25 Dec 2026 (the founder, with a Screener picture): News and filings shows the documents themselves in four boxes, the way readers know it: Announcements,
// Annual reports, Credit ratings and Concalls. This replaces the pointer with three rows (tasks #470, #502 R20, #725 changes 38 and 57).
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Events } from "../lib/api";
import { NewsSection } from "./NewsSection";

const N = 9;
const EV = { announcements: Array.from({ length: N }, (_, i) => ({ date: `2026-11-${String(28 - i).padStart(2, "0")}`, time: "10:00", category: "Press Release", description: `Press release number ${i + 1} on the new plant`, link: `https://nsearchives.nseindia.com/f${i}.pdf` })) } as unknown as Events;
const show = (e?: Events) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><NewsSection e={e} name="TD Power Systems Ltd" symbol="TDPOWERSYS" /></MemoryRouter></QueryClientProvider>);
beforeEach(() => { vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ items: [] }), { headers: { "Content-Type": "application/json" } }))); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("News and filings: four document boxes", () => {
  it("names the four boxes in the readers' order", async () => {
    const { container } = show(EV);
    await screen.findByText(/number 1 on the new plant/i);
    expect([...container.querySelectorAll(".cdx-h h3")].map((h) => h.textContent)).toEqual(["Announcements", "Annual reports", "Credit ratings", "Concalls"]);
    expect(container.querySelector("#news h2")!.textContent).toBe("News and filings");
  });
  it("an announcement opens its own document in a new tab; the rest are one press away, and the full list on its page", async () => {
    show(EV);
    const box = screen.getByRole("region", { name: "Announcements" });
    const first = (await within(box).findByText(/number 1 on the new plant/i)).closest("li")!.querySelector("a")!;
    expect(first.getAttribute("href")).toBe("https://nsearchives.nseindia.com/f0.pdf"); expect(first.getAttribute("rel")).toContain("noopener");
    expect(within(box).queryByText(new RegExp(`number ${N} on`, "i"))).toBeNull();
    fireEvent.click(within(box).getByRole("button", { name: /^Show \d+ more$/ }));
    expect(within(box).getByText(new RegExp(`number ${N} on`, "i"))).toBeTruthy();
    expect(within(box).getByRole("link", { name: /^All filings/ }).getAttribute("href")).toContain("TDPOWERSYS");
  });
  it("a search looks through this company's filings and says so when nothing matches", async () => {
    show(EV);
    const box = screen.getByRole("region", { name: "Announcements" });
    await within(box).findByText(/number 1 on the new plant/i);
    fireEvent.click(within(box).getByRole("button", { name: /search/i }));
    fireEvent.change(within(box).getByRole("searchbox"), { target: { value: "zzz" } });
    expect(box.textContent).toContain("No filing here has “zzz” in it.");
  });
  it("an empty box says why", async () => {
    show({ announcements: [] } as unknown as Events);
    expect((await screen.findByRole("region", { name: "Credit ratings" })).textContent).toContain("No credit rating letter in the filings held here.");
  });
});

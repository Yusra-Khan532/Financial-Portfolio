// @vitest-environment jsdom
/** Task #961, fix 4: "Notify me" in place of "Unlock with Gold" while no plan is on sale, the open Prism companies named on a lock, and the open Sector Pulse table. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { execSync } from "node:child_process";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ user: null as null | { email: string }, sale: false, upgrade: vi.fn(), send: vi.fn(), get: vi.fn() }));
vi.mock("../lib/config", async (o) => ({ ...(await o() as object), get SHOW_PRICES() { return st.sale; } }));
vi.mock("../lib/auth", async (o) => ({ ...(await o() as object), useAuthMaybe: () => ({ user: st.user }) }));
vi.mock("../lib/ui", async (o) => ({ ...(await o() as object), useUI: () => ({ has: () => false, upgrade: st.upgrade }) }));
vi.mock("../lib/api", async (o) => ({ ...(await o() as object), apiSend: st.send, apiGet: st.get }));
import { ApiError } from "../lib/api";
import { fillOpen } from "../landing/r926/liveScores";
import { Gate } from "./Gate";
import { OpenPrismLine, PrismAccess } from "./OpenPrism";
import { PlanButton } from "./PlanButton";
import { OpenSectors } from "./sectors/OpenSectors";

const LIST = { prism: [["RELIANCE", "Reliance Industries"], ["HDFCBANK", "HDFC Bank"], ["INFY", "Infosys"], ["ITC", "ITC"], ["SUNPHARMA", "Sun Pharma"]].map(([symbol, name]) => ({ symbol, name })), sectorTable: true };
const ROWS = { date: "2026-12-31", rows: [{ name: "Healthcare", stateCode: "confirmed", stocks: 120, rising: 61.5, belowHigh: -4.2 }, { name: "Realty", stateCode: "washout", stocks: 30, rising: 71, belowHigh: null }] };
const show = (ui: ReactNode, at = "/stocks/TCS") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[at]}>{ui}</MemoryRouter></QueryClientProvider>);
beforeEach(() => { st.user = null; st.sale = false; st.upgrade.mockReset(); st.send.mockReset().mockResolvedValue({}); st.get.mockReset().mockImplementation(async (p: string) => (p === "/api/open-access" ? LIST : ROWS)); });
afterEach(cleanup);

describe("Notify me", () => {
  it("a visitor gives an address once; the page, the part and the plan go with it", async () => {
    show(<PlanButton tier="gold" feature="FinLit Prism" />);
    fireEvent.click(screen.getByRole("button", { name: "Notify me" }));
    const box = screen.getByRole("dialog", { name: "Get one email when Gold opens." });
    expect(screen.getByRole("link", { name: "Privacy policy" }).getAttribute("href")).toBe("/legal/privacy");
    expect(box.textContent).not.toMatch(/₹|discount|\bprice|20\d\d|soon/i);          // no date, price or discount
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "not an address" } });
    fireEvent.submit(box.querySelector("form")!);
    expect(screen.getByRole("alert").textContent).toBe("Please enter a valid email address.");
    expect(st.send).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: " reader@example.com " } });
    fireEvent.submit(box.querySelector("form")!);
    expect((await screen.findByText("Done. We will email you when Gold opens."))).toBeTruthy();
    expect(st.send).toHaveBeenCalledWith("POST", "/api/notify/plan", { plan: "gold", feature: "FinLit Prism", page: "/stocks/TCS", email: "reader@example.com", website: "" });
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });
  it("a signed-in member taps once and types nothing", async () => {
    st.user = { email: "m@example.com" };
    show(<PlanButton tier="silver" feature="Checks" />);
    fireEvent.click(screen.getByRole("button", { name: "Notify me" }));
    expect(await screen.findByText("Done. We will email you when Gold opens.")).toBeTruthy();
    expect(st.send).toHaveBeenCalledTimes(1);
    expect(st.send).toHaveBeenCalledWith("POST", "/api/notify/plan", { plan: "gold", feature: "Checks", page: "/stocks/TCS" });
    expect(document.querySelector(".pnb-dlg input")).toBeNull();
  });
  it("says so plainly when it was not saved", async () => {
    st.user = { email: "m@example.com" }; st.send.mockRejectedValueOnce(new ApiError(500, {} as never));
    show(<PlanButton tier="gold" feature="Checks" />);
    fireEvent.click(screen.getByRole("button", { name: "Notify me" }));
    expect((await screen.findByRole("alert")).textContent).toBe("We could not save this just now. Please try again.");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText(/^Done\./)).toBeTruthy();
  });
  it("one setting turns every button back on launch day", () => {
    st.sale = true;
    show(<Gate tier="gold" title="Unlock FinLit Prism" points={["One"]}><p>x</p></Gate>);
    fireEvent.click(screen.getByRole("button", { name: /^Unlock with Gold/ }));
    expect(st.upgrade).toHaveBeenCalledWith("gold", "FinLit Prism is part of Gold.");
    expect(document.body.textContent).not.toMatch(/Notify me|Pricing at launch/);
  });
  it("no page writes its own unlock button", () => {
    const own = execSync(`grep -rlE "Unlock with" src --include=*.tsx --include=*.ts --include=*.js --include=*.html --include=*.json | grep -v "\\.test\\." || true`).toString().trim().split("\n");
    const shown = own.filter((f) => execSync(`sed -E 's#/\\*.*\\*/##; s#//.*##' ${f}`).toString().includes("Unlock with"));
    expect(shown).toEqual(["src/components/PlanButton.tsx"]);
  });
});

describe("what is open to everyone", () => {
  it("names the open companies, each a link, and opens the cards of those only", async () => {
    show(<><OpenPrismLine /><PrismAccess symbol="ITC"><Gate tier="gold" title="A" points={[]}><p>a</p></Gate></PrismAccess><PrismAccess symbol="TCS"><Gate tier="gold" title="B" points={[]}><p>b</p></Gate></PrismAccess></>);
    expect((await screen.findByText(/^See a full Prism report/)).textContent).toBe("See a full Prism report for Reliance Industries, HDFC Bank, Infosys, ITC or Sun Pharma.");
    expect(screen.getByRole("link", { name: "Sun Pharma" }).getAttribute("href")).toBe("/prism/SUNPHARMA");
    const [a, b] = document.querySelectorAll(".gate");
    expect(a.className).toBe("gate"); expect(b.className).toBe("gate is-locked");
  });
  it("shows the all-sectors table with its date, and no link into a sector", async () => {
    show(<OpenSectors />, "/sectors");
    expect(await screen.findByText(/Prices as of 31 Dec 2026/)).toBeTruthy();
    const rows = [...document.querySelectorAll("tbody tr")].map((r) => [...r.children].map((c) => c.textContent));
    expect(rows).toEqual([["Realty", "Below trend", "71%", "–", "30"], ["Healthcare", "Rising together", "62%", "4.2%", "120"]]);
    expect(document.querySelector(".osx a")).toBeNull();
  });
  it("shows no table while it is switched off", async () => {
    st.get.mockImplementation(async () => ({ ...LIST, sectorTable: false }));
    show(<OpenSectors />, "/sectors");
    await waitFor(() => expect(st.get).toHaveBeenCalledWith("/api/open-access"));
    expect(st.get).not.toHaveBeenCalledWith("/api/sectors/open"); expect(document.querySelector(".osx")).toBeNull();
  });
  it("the home page follows the founders' list", () => {
    document.body.innerHTML = '<p><span data-open-prism><a href="/prism/RELIANCE">Reliance Industries</a></span><span data-open-sectors> and</span></p>';
    fillOpen(document.body, { prism: [{ symbol: "M&M", name: "Mahindra & Mahindra" }], sectorTable: false });
    expect(document.body.querySelector("a")!.getAttribute("href")).toBe("/prism/M%26M");
    expect(document.body.querySelectorAll("a")).toHaveLength(1);
    expect(document.body.querySelector<HTMLElement>("[data-open-sectors]")!.hidden).toBe(true);
  });
});

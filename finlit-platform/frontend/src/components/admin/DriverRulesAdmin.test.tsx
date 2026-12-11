// @vitest-environment jsdom
// Global Desk Part 9 (docs/WORLD.md, task #580): Console > Driver rules. The totals, a driver's card with its review date, its rules with their
// status and problems, adding a rule with the live check (the sentence readers will see, the problems), a refused publish showing the server's
// problems, editing a rule (PUT), the version history, editing the card (PUT) and marking it reviewed (POST). The rules here are made up.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DriverRulesAdmin, reviewAge, type AdminCard, type AdminRule, type AdminView } from "./DriverRulesAdmin";

const SRC = { title: "Petroleum statistics", url: "https://example.com/ppac", publisher: "Example cell", date: "2026-12-07" };
const card = (o: Partial<AdminCard>): AdminCard => ({ code: "crude-oil", name: "Crude oil", familyLabel: "Commodities", what: "Brent and WTI", move: "crude oil prices rise",
  note: "", series: "brent", sources: [SRC, { ...SRC, title: "Oil market report" }], version: 1, edited: false, reviewedBy: "FinLit team",
  reviewedAt: "2026-12-01T00:00:00Z", problems: [], rules: { active: 1, draft: 1, retired: 0 }, ...o });
const rule = (o: Partial<AdminRule>): AdminRule => ({ id: 11, driver: "crude-oil", channel: "input-cost", level: "industry", code: "IN050201", name: "Paints", sector: "Chemicals",
  effect: "headwind", tends: "pay more for raw materials", why: "Many paint inputs come from crude.", strength: "strong", caveat: "", sources: [], status: "active",
  version: 1, origin: "seed", edited: false, updatedBy: null, updatedAt: "2026-12-07T00:00:00Z",
  line: "When crude oil prices rise, companies in Paints tend to pay more for raw materials.", problems: [], ...o });
const VIEW: AdminView = {
  drivers: [card({}), card({ code: "gold", name: "Gold", move: "gold prices rise", reviewedAt: null, rules: { active: 0, draft: 0, retired: 0 } })],
  channels: [{ code: "input-cost", name: "Input costs", mechanism: "input_cost", line: "" }, { code: "realisation", name: "Selling prices", mechanism: "realisation", line: "" }],
  rules: [rule({}), rule({ id: 12, name: "Ceramics", code: "IN050301", status: "draft", tends: "be worth buying", line: "When crude oil prices rise, companies in Ceramics tend to be worth buying.",
    problems: ["“buying” reads as advice: describe what tends to happen instead."] })],
  companies: [{ id: 21, driver: "crude-oil", channel: "realisation", symbol: "RELIANCE", name: "Reliance Industries Ltd", basis: "exporter", effect: "mixed",
    tends: "see margins move", why: "It refines and exports.", strength: "moderate", caveat: "", sources: [SRC], status: "active", version: 1, origin: "seed",
    edited: false, updatedBy: null, updatedAt: null, line: "When crude oil prices rise, Reliance Industries Ltd tends to see margins move.", problems: [] }],
  series: [{ key: "brent", label: "Brent crude" }, { key: "gold", label: "Gold" }],
  targets: [{ code: "IN05", level: "sector", name: "Chemicals", sector: "Chemicals", industry: null },
    { code: "IN050201", level: "industry", name: "Paints", sector: "Chemicals", industry: "Paints" },
    { code: "IN050301", level: "industry", name: "Ceramics", sector: "Chemicals", industry: "Ceramics" },
    { code: "IN050201001", level: "basic_industry", name: "Paints & Varnishes", sector: "Chemicals", industry: "Paints" }],
  reviewDays: 180,
  labels: { effect: { tailwind: "Tailwind", headwind: "Headwind", mixed: "Mixed" }, strength: { strong: "Direct link", moderate: "Clear link", weak: "Indirect link" },
    level: { sector: "Sector", industry: "Industry", basic_industry: "Basic industry" },
    basis: { exporter: "Exporter", importer: "Importer", overseas: "Overseas plant", business: "Business tied to it" } },
};

const calls = vi.hoisted(() => ({ list: [] as [string, string, unknown][], refuse: false }));
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real,
    apiGet: async (url: string) => {
      calls.list.push(["GET", url, undefined]);
      if (url === "/api/world/admin/rules") return VIEW;
      if (url.startsWith("/api/world/admin/versions")) return { versions: [{ version: 2, action: "edit", actor: "editor@example.com", at: "2026-12-07T00:00:00Z", reason: "clearer", snapshot: {} },
        { version: 1, action: "add", actor: "seed", at: "2026-12-01T00:00:00Z", reason: "", snapshot: {} }] };
      throw new Error("unexpected " + url);
    },
    apiSend: async (method: string, url: string, body?: { rule?: { tends?: string; code?: string } }) => {
      calls.list.push([method, url, body]);
      if (url.endsWith("/rules/check")) {
        const r = body?.rule ?? {};
        const name = VIEW.targets.find((t) => t.code === r.code)?.name;
        return { line: name && r.tends ? `When crude oil prices rise, companies in ${name} tend to ${r.tends}.` : null,
          problems: /buy/.test(r.tends ?? "") ? ["“buy” reads as advice."] : name ? [] : ["Choose an NSE target."] };
      }
      if (calls.refuse) throw new real.ApiError(422, { status: "not_publishable", detail: "Not published: “buy” reads as advice.", problems: ["“buy” reads as advice."] } as never);
      return { ok: true };
    } };
});
beforeEach(() => { vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-12-07T12:00:00Z")); });   // the review age never reads the real clock
afterEach(() => { cleanup(); calls.list.length = 0; calls.refuse = false; vi.useRealTimers(); });

const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><DriverRulesAdmin /></MemoryRouter></QueryClientProvider>);

describe("Console > Driver rules (Part 9)", () => {
  it("shows the totals, the driver card and its rules with status and problems", async () => {
    show();
    expect(await screen.findByText("1 published rule and 1 company note across 2 drivers · 0 published with a problem · 1 card due a review.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Driver library" }).getAttribute("href")).toBe("/world/drivers");
    expect(screen.getByText("When crude oil prices rise …")).toBeTruthy();
    expect(screen.getByText(/Last reviewed 1 Dec 2026 by FinLit team/)).toBeTruthy();
    const draft = screen.getByText("Ceramics").closest("li")!;
    expect(within(draft).getByText("Draft")).toBeTruthy();
    expect(within(draft).getByRole("list", { name: "Problems of #12" }).textContent).toMatch(/reads as advice/);
    expect(screen.getByText("Reliance Industries Ltd (RELIANCE)")).toBeTruthy();
    fireEvent.click(within(screen.getByRole("group", { name: "Show" })).getByRole("button", { name: "Draft" }));
    expect(screen.queryByText("Paints")).toBeNull();
    fireEvent.change(screen.getByLabelText("Driver"), { target: { value: "gold" } });
    expect(screen.getByText(/Last reviewed never · Due \(every 180 days\)/)).toBeTruthy();
  });

  it("adds a rule with the live check, and shows the server's problems when publishing is refused", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Add a rule" }));
    const form = screen.getByRole("form", { name: "Add a rule" });
    fireEvent.change(within(form).getByLabelText("NSE industry"), { target: { value: "IN050201" } });
    fireEvent.change(within(form).getByLabelText(/Tends to/), { target: { value: "pay more for solvents" } });
    fireEvent.change(within(form).getByLabelText("Why (one plain line)"), { target: { value: "Solvents come from crude." } });
    expect(await within(form).findByText("When crude oil prices rise, companies in Paints tend to pay more for solvents.", {}, { timeout: 2000 })).toBeTruthy();
    expect(within(form).getByText("No problems: it can be published.")).toBeTruthy();
    fireEvent.change(within(form).getByLabelText("Status"), { target: { value: "active" } });
    calls.refuse = true;
    fireEvent.click(within(form).getByRole("button", { name: "Save and publish" }));
    expect(await within(form).findByRole("alert")).toBeTruthy();
    expect(within(form).getByRole("list", { name: "Problems" }).textContent).toMatch(/reads as advice/);
    const post = calls.list.find(([m, u]) => m === "POST" && u === "/api/world/admin/rules")!;
    expect(post[2]).toMatchObject({ driver: "crude-oil", channel: "input-cost", level: "industry", code: "IN050201", effect: "headwind", tends: "pay more for solvents",
      status: "active", sources: [] });
    calls.refuse = false;
    fireEvent.click(within(form).getByRole("button", { name: "Save and publish" }));
    await waitFor(() => expect(screen.queryByRole("form", { name: "Add a rule" })).toBeNull());
  });

  it("edits a rule with PUT and shows its history", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Edit Paints (Input costs)" }));
    const form = screen.getByRole("form", { name: "Edit a rule" });
    fireEvent.change(within(form).getByLabelText(/Reason for the change/), { target: { value: "clearer" } });
    fireEvent.click(within(form).getByRole("button", { name: "Save and publish" }));
    await waitFor(() => expect(calls.list.some(([m, u, b]) => m === "PUT" && u === "/api/world/admin/rules/11" && (b as { reason: string }).reason === "clearer")).toBe(true));
    const row = (await screen.findByText("Paints")).closest("li")!;
    fireEvent.click(within(row).getByRole("button", { name: "History" }));
    expect((await within(row).findByRole("list", { name: "Versions" })).textContent).toMatch(/v2 edit · editor@example.com · 7 Dec 2026 · “clearer”/);
  });

  it("edits the driver card and marks it reviewed", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Mark reviewed today" }));
    await waitFor(() => expect(calls.list).toContainEqual(["POST", "/api/world/admin/drivers/crude-oil/reviewed", { note: "" }]));
    fireEvent.click(screen.getByRole("button", { name: "Edit the card" }));
    const form = screen.getByRole("form", { name: "Edit the driver card" });
    fireEvent.change(within(form).getByLabelText(/When …/), { target: { value: "Brent crude rises" } });
    fireEvent.click(within(form).getByRole("button", { name: "Save the card" }));
    await waitFor(() => expect(calls.list.some(([m, u, b]) => m === "PUT" && u === "/api/world/admin/drivers/crude-oil/card"
      && (b as { move: string; series: string }).move === "Brent crude rises" && (b as { series: string }).series === "brent")).toBe(true));
  });

  it("counts days since the last review", () => {
    expect(reviewAge(null)).toBeNull();
    expect(reviewAge("2026-06-01T00:00:00Z", Date.parse("2026-12-07T00:00:00Z"))).toBe(189);
  });
});

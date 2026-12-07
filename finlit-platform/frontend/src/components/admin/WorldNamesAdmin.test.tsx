// @vitest-environment jsdom
// Global Desk Part 2 (docs/WORLD.md): Console > World names. The counts, an entity with its aliases and their rules, adding an alias (POST), the
// candidates with approve / reject (PUT), the unmatched names with dismiss and link (POST), the matcher box, and the drivers and event types.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorldNamesAdmin, aliasRules } from "./WorldNamesAdmin";

const al = (o: Record<string, unknown>) => ({ id: 1, entityId: "co:TITAN", alias: "Titan", lang: "en", source: "seed", confidence: 1, caseSensitive: true,
  context: ["jewellery", "tanishq"], avoid: [], status: "active", note: "", reviewedAt: null, ...o });
const TITAN = { id: "co:TITAN", kind: "company", name: "Titan Company Ltd", country: "IN", codes: { nse: "TITAN", isin: "INE280A01028" }, drivers: [], qid: null,
  wikidataAt: null, source: "companies", status: "active",
  aliases: [al({}), al({ id: 2, alias: "Tanishq", caseSensitive: false, context: [] }), al({ id: 3, alias: "टाइटन", lang: "hi", source: "wikidata", status: "candidate", context: [], caseSensitive: false })] };
const COUNTS = { kinds: { company: 5745, country: 66, commodity: 60 }, entities: 5871, aliases: { active: 9100, candidate: 12 }, mentions: { open: 2 }, withQid: 410,
  drivers: 27, eventTypes: 74, seedVersion: "2026-12-07.1:abc", refreshedAt: "2026-12-06T21:00:00Z" };
const MENTIONS = { total: 2, mentions: [
  { id: 7, mention: "Acme Widgets Ltd", lang: "en", reason: "unmatched", kindHint: "organisation", count: 4, extractors: ["matcher", "gdelt"], candidates: [],
    example: "Acme Widgets Ltd raises Rs 200 crore", sourceRef: "https://example.com/a", firstSeen: "2026-12-01T00:00:00Z", lastSeen: "2026-12-06T00:00:00Z", status: "open", entityId: null, note: "" },
  { id: 8, mention: "ITC", lang: "en", reason: "ambiguous", kindHint: null, count: 1, extractors: ["matcher"], candidates: ["co:ITC", "body:usitc"],
    example: "ITC to rule on chip imports", sourceRef: "", firstSeen: "2026-12-06T00:00:00Z", lastSeen: "2026-12-06T00:00:00Z", status: "open", entityId: null, note: "" }] };
const calls = vi.hoisted(() => [] as [string, string, unknown][]);
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real,
    apiGet: async (url: string) => {
      calls.push(["GET", url, undefined]);
      if (url.startsWith("/api/world/admin/entities")) return { counts: COUNTS, entities: [TITAN], limit: 60, kinds: ["company", "country", "commodity"] };
      if (url.startsWith("/api/world/admin/aliases")) return { total: 1, aliases: [al({ id: 3, alias: "टाइटन", lang: "hi", source: "wikidata", status: "candidate", entityName: "Titan Company Ltd" })] };
      if (url.startsWith("/api/world/admin/mentions")) return MENTIONS;
      if (url.startsWith("/api/world/admin/taxonomy")) return { drivers: [{ code: "crude-oil", name: "Crude oil", family: "energy", cadence: "continuous", what: "Brent and WTI" }],
        eventTypes: [{ code: "rate-decision", name: "Central bank rate decision", family: "monetary", cameo: [], acled: [], drivers: ["rbi-policy"], priority: true }] };
      throw new Error("unexpected " + url);
    },
    apiSend: async (method: string, url: string, body?: unknown) => {
      calls.push([method, url, body]);
      if (url.endsWith("/match")) return { links: [{ entityId: "co:LT", kind: "company", name: "Larsen & Toubro Ltd", text: "L&T", method: "exact", confidence: 0.95, context: true }],
        ambiguous: [{ text: "Tata", candidates: ["co:TCS", "co:TATASTEEL"], reason: "needs a context word" }], unresolved: ["NHAI"] };
      if (url.includes("/aliases") && method === "POST") return { alias: al({ id: 9, alias: "Titan Co", context: [] }), sharedWith: [] };
      return { ok: true };
    } };
});
afterEach(() => { cleanup(); calls.length = 0; });

const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><WorldNamesAdmin /></QueryClientProvider>);

describe("Console > World names (Part 2)", () => {
  it("says what the dictionary holds and lists an entity with its aliases and their rules", async () => {
    show();
    expect(await screen.findByRole("heading", { level: 2, name: "World names" })).toBeTruthy();
    expect(screen.getByText(/5,871 entities \(5,745 company, 66 country, 60 commodity\); 9,100 aliases in use,\s+12 waiting for review; 410 with a Wikidata id; 27 world drivers and 74 event types/)).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Candidates (12)" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Unmatched names (2)" })).toBeTruthy();
    const card = screen.getByRole("heading", { level: 3, name: "Titan Company Ltd" }).closest("li")!;
    expect(within(card).getByText("needs: jewellery, tanishq · capitals matter")).toBeTruthy();
    expect(within(card).getByText(/NSE TITAN · ISIN INE280A01028 · no Wikidata id yet/)).toBeTruthy();
    expect(within(card).getByText("hi")).toBeTruthy();
    expect(within(card).getByText("candidate")).toBeTruthy();
  });

  it("adds an alias with its context words", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Add alias" }));
    fireEvent.change(screen.getByLabelText("New alias for Titan Company Ltd"), { target: { value: "Titan Co" } });
    fireEvent.change(screen.getByLabelText(/Context words/), { target: { value: "watches, jewellery " } });
    fireEvent.click(screen.getByRole("button", { name: "Add alias" }));          // the card's own button now reads "Close"
    await waitFor(() => expect(calls).toContainEqual(["POST", "/api/world/admin/entities/co%3ATITAN/aliases", { alias: "Titan Co", lang: "en", context: ["watches", "jewellery"] }]));
    expect((await screen.findByRole("status")).textContent).toBe("Added “Titan Co”.");
  });

  it("tries a headline", async () => {
    show();
    fireEvent.change(await screen.findByLabelText("Headline or sentence"), { target: { value: "L&T bags order; Tata plans push; NHAI" } });
    fireEvent.click(screen.getByRole("button", { name: "Match" }));
    const out = await screen.findByRole("status");
    expect(out.textContent).toContain("L&T → Larsen & Toubro Ltd co:LT · exact, with a context word · 0.95");
    expect(out.textContent).toContain("“Tata” not linked (needs a context word): co:TCS, co:TATASTEEL");
    expect(out.textContent).toContain("Names nothing matched: NHAI");
  });

  it("approves or rejects a candidate", async () => {
    show();
    fireEvent.click(await screen.findByRole("tab", { name: "Candidates (12)" }));
    fireEvent.click(await screen.findByRole("button", { name: "Reject टाइटन for Titan Company Ltd" }));
    await waitFor(() => expect(calls).toContainEqual(["PUT", "/api/world/admin/aliases/3", { status: "rejected" }]));
    fireEvent.click(screen.getByRole("button", { name: "Approve टाइटन for Titan Company Ltd" }));
    await waitFor(() => expect(calls).toContainEqual(["PUT", "/api/world/admin/aliases/3", { status: "active" }]));
  });

  it("dismisses an unmatched name or links it to an entity", async () => {
    show();
    fireEvent.click(await screen.findByRole("tab", { name: "Unmatched names (2)" }));
    const acme = (await screen.findByRole("heading", { level: 3, name: "Acme Widgets Ltd" })).closest("li")!;
    expect(within(acme).getByText(/seen 4 times · .+ · matcher, gdelt/)).toBeTruthy();
    fireEvent.click(within(acme).getByRole("button", { name: "Dismiss Acme Widgets Ltd" }));
    await waitFor(() => expect(calls).toContainEqual(["POST", "/api/world/admin/mentions/7/dismiss", {}]));
    const itc = screen.getByRole("heading", { level: 3, name: "ITC" }).closest("li")!;
    expect(within(itc).getByText("Could be: co:ITC, body:usitc")).toBeTruthy();
    fireEvent.click(within(itc).getByRole("button", { name: "Link to an entity" }));
    fireEvent.click(await within(itc).findByRole("button", { name: "Link to co:ITC" }));
    await waitFor(() => expect(calls).toContainEqual(["POST", "/api/world/admin/mentions/8/link", { entityId: "co:ITC" }]));
  });

  it("lists the drivers and event types", async () => {
    show();
    fireEvent.click(await screen.findByRole("tab", { name: "Drivers and events" }));
    expect(await screen.findByRole("heading", { level: 2, name: "World drivers (1)" })).toBeTruthy();
    expect(screen.getByText("Central bank rate decision")).toBeTruthy();
  });

  it("puts an alias's rules in words", () => {
    expect(aliasRules({ context: [], avoid: [], caseSensitive: false })).toBe("");
    expect(aliasRules({ context: ["order"], avoid: ["olympic"], caseSensitive: true })).toBe("needs: order · not with: olympic · capitals matter");
  });
});

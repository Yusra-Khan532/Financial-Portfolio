// @vitest-environment jsdom
// Task #958 step 3: the new Alerts page, the one form, Sent alerts, the bell and the chart's levels; and that nothing of it shows while the switch is off.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const S = vi.hoisted(() => ({ features: ["alerts_v2"] as string[], user: { id: "1" } as unknown, get: (_p: string): unknown => ({}), calls: [] as [string, string, unknown][], send: (_m: string, _p: string, _b: unknown): unknown => ({}) }));
vi.mock("../lib/auth", async (real) => ({ ...(await real<object>()), useAuth: () => ({ ready: true, user: S.user, features: S.features }), useAuthMaybe: () => ({ ready: true, user: S.user, features: S.features }) }));
vi.mock("../lib/api", async (real) => ({ ...(await real<object>()), apiGet: async (p: string) => S.get(p), apiSend: async (m: string, p: string, b: unknown) => { S.calls.push([m, p, b]); return S.send(m, p, b); } }));
vi.mock("../pages/Alerts", () => ({ AlertsPage: () => <p>today's alerts page</p> }));
import { withLevels } from "../charts/PriceChart";
import { NotificationBell } from "../components/Notifications";
import { AddAlertButton } from "./AddAlertButton";
import { check, choices } from "./AlertForm";
import { counts, headLine } from "./AlertsPage";
import { fullText, withValue, type Catalog, type Page, type Rule } from "./data";
import { hasIcon } from "./icons";
import { ALERTS2_FAQ } from "./faq";
import { AlertsRoute, SentAlertsRoute } from "./routes";

const ROOT = join(__dirname, "../../../backend/finlit/alerts2");
const json = JSON.parse(readFileSync(join(ROOT, "alerts.json"), "utf8"));
const cat = { ...json, news: [{ name: "Credit rating cut", when: "Always" }], news_left_out: "Left out: rating reaffirmed." } as Catalog;
const rule = (o: Partial<Rule> = {}): Rule => ({ id: "r_1", target: "one", kind: "stock", code: "ABC", name: "Abc Steel", alert: "price_below", value: 155, label: "Falls below ₹155", frequency: "once", channel: "dashboard", status: "on", note: null, last_sent_at: null, ...o });
const page = (o: Partial<Page> = {}): Page => ({ whatsapp: { connected: true, phone_end: "4321", stopped: false, used: 34, limit: 100, resets_on: "2027-02-01", in_plan: true }, plan: { key: "gold", alerts_used: 1, alerts_limit: 300 }, has_holdings: true,
  community: { invite_url: "https://chat.example/x", tapped_join: false }, settings: { quiet_from: "20:00", quiet_to: "08:00", weekly_at: "sat_0900", paused_until: null }, rules: [rule()], old: [],
  automatic: cat.automatic.filter((a) => a.group !== "mkt").map((a) => ({ alert: a.id, frequency: a.default_frequency, channel: a.default_channel, on: true })), closed: {}, unread: 2, ...o });
const serve = (p: Page | null, sent: unknown[] = []) => { S.get = (u) => { if (u.endsWith("/catalog")) return cat; if (u.includes("/sent")) return { sent, next: null, unread: sent.length }; if (u.includes("/one?")) return { kind: "stock", code: "ABC", name: "Abc Steel", price: 160, in_lists: true }; if (u.startsWith("/api/notifications")) return { notifications: [], unread: 3 }; if (u === "/api/alerts/v2") { if (!p) throw new Error("down"); return p; } return {}; }; };
const show = (node: React.ReactNode, at = "/alerts") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: 0 } } })}><MemoryRouter initialEntries={[at]}>{node}</MemoryRouter></QueryClientProvider>);
const draft = (o = {}) => ({ to: "one" as const, name: { kind: "stock" as const, code: "ABC", name: "Abc Steel" }, tab: "price", pick: "price_above", value: "", freq: "once", where: "dashboard" as const, ...o });

beforeEach(() => { S.features = ["alerts_v2"]; S.user = { id: "1" }; S.calls = []; S.send = () => ({}); serve(page()); });
afterEach(cleanup);

describe("task #958: the switch", () => {
  it("off: /alerts is today's page, /alerts/sent is not there, as today, and the bell is today's panel", async () => {
    S.features = [];
    show(<AlertsRoute />); expect(await screen.findByText("today's alerts page")).toBeTruthy(); cleanup();
    show(<SentAlertsRoute />, "/alerts/sent"); expect(screen.getByText("Page not found")).toBeTruthy(); expect(screen.queryByText("Sent alerts")).toBeNull(); cleanup();
    show(<NotificationBell />); expect((await screen.findByRole("button", { name: "Notifications: 3 new" })).getAttribute("aria-haspopup")).toBe("dialog");
  });
  it("on: the bell opens Sent alerts and names the unread count", async () => {
    show(<NotificationBell />); expect((await screen.findByRole("link", { name: "Sent alerts, 3 unread" })).getAttribute("href")).toBe("/alerts/sent");
  });
});

describe("task #958: the page", () => {
  it("one list: the member's alerts, the 16 automatic ones in their groups, and the counts of the four boxes", async () => {
    show(<AlertsRoute />);
    expect(await screen.findByText("Abc Steel")).toBeTruthy();
    for (const a of cat.automatic) expect(screen.getByText(a.name)).toBeTruthy();
    expect(screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual(["Alerts you added", "Stocks", "Mutual funds", "Portfolio and plan", "Market, in the Community"]);
    expect(screen.getByText("WhatsApp +91 ••••• •4321. 34 of 100 messages used this month.")).toBeTruthy();
    expect(counts(page(), cat)).toEqual({ all: 17, whatsapp: 12, dashboard: 2, community: 3 });
    expect(screen.getAllByText("Always on")).toHaveLength(2);
  });
  it("every alert has its own icon", () => { for (const a of [...cat.automatic, ...cat.ready_made]) expect(hasIcon(a.id), a.id).toBe(true); });
  it("the line under the title says what holds WhatsApp back", () => {
    const w = page().whatsapp;
    expect(headLine(page({ whatsapp: { ...w, connected: false } }))[0]).toBe("WhatsApp is off. Alerts stay on the dashboard.");
    expect(headLine(page({ whatsapp: { ...w, used: 100 } }))[0]).toBe("All 100 WhatsApp messages are used. Alerts stay on the dashboard until 1 February.");
    expect(headLine(page({ whatsapp: { ...w, in_plan: false } }))[0]).toContain("part of every paid plan");
    expect(headLine(page({ settings: { ...page().settings, paused_until: "always" } }))[0]).toBe("Paused until you turn them on");
  });
  it("a switch turns at once; a failed save puts it back and says so", async () => {
    S.send = () => { throw new Error("down"); };
    show(<AlertsRoute />);
    const sw = await screen.findByRole("switch", { name: "Abc Steel, Falls below ₹155" }); fireEvent.click(sw);
    expect(await screen.findByText("Not saved. Try again.")).toBeTruthy();
    expect(S.calls[0]).toEqual(["PATCH", "/api/alerts/v2/rules/r_1", { on: false }]);
    await waitFor(() => expect(screen.getByRole("switch", { name: "Abc Steel, Falls below ₹155" }).getAttribute("aria-checked")).toBe("true"));
  });
  it("could not load, and a new member", async () => {
    serve(null); show(<AlertsRoute />); expect(await screen.findByText("Your alerts did not load", {}, { timeout: 4000 })).toBeTruthy(); expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy(); cleanup();
    serve(page({ has_holdings: false, rules: [] })); show(<AlertsRoute />); expect(await screen.findByText("Add your stocks and funds first.")).toBeTruthy(); expect(screen.getByText("None yet. Try a 5% move in any of your stocks.")).toBeTruthy();
  });
  it("an alert the plan does not include leads to Plans and is not counted as on", async () => {
    const p = page({ closed: { prism_score_change: "Part of Gold and above." } }); serve(p); show(<AlertsRoute />);
    expect((await screen.findByRole("link", { name: "See Plans" })).getAttribute("href")).toBe("/plans"); expect(counts(p, cat).dashboard).toBe(1);
  });
});

describe("task #958: the form", () => {
  it("offers only the alerts that fit the name or the group", () => {
    expect(choices(cat, draft({ to: "stocks", name: null }))).not.toContain("price_above");
    expect(choices(cat, draft())).toContain("price_above");
    for (const kind of ["fund", "etf", "index"] as const) for (const id of choices(cat, draft({ name: { kind, code: "1", name: "x" } }))) expect(cat.ready_made.find((a) => a.id === id)!.applies_to, `${kind} ${id}`).toContain(kind);
    expect(choices(cat, draft({ to: "market", name: null }))).toHaveLength(3);
  });
  it("the messages of a price", () => {
    const c = (value: string, pick = "price_above") => check(cat, page(), draft({ value, pick }), {}, 160);
    expect(c("").text).toBe("Enter a price"); expect(c("0").text).toBe("Enter a number above 0"); expect(c("170.123").text).toBe("Use up to 2 decimals");
    expect(c("150").text).toBe("Enter more than today's ₹160"); expect(c("170", "price_below").text).toBe("Enter less than today's ₹160");
    expect(c("170")).toEqual({ ok: true, go: "Add alert" }); expect(c("155", "price_below").text).toBe("You already have this alert");
    expect(check(cat, page(), draft({ value: "150" }), {}, null).ok).toBe(true);      // no price held: the level is not judged against one
  });
  it("a full plan, and an automatic alert that is already on", () => {
    const p = page({ plan: { key: "free", alerts_used: 3, alerts_limit: 3 } });
    expect(check(cat, p, draft({ value: "170" }), {}, 160)).toMatchObject({ ok: false, plans: true, text: fullText(p) });
    const a = page().automatic[0]; expect(check(cat, page(), draft({ to: "stocks", name: null, pick: "@" + a.alert, freq: a.frequency, where: a.channel }), {}, null)).toMatchObject({ ok: false, text: "This one is already on" });
  });
  it("opens from a company page with the name chosen, shows what is set, saves, and says what was added", async () => {
    S.send = () => rule({ id: "r_9", label: "Goes above ₹170" });
    show(<AddAlertButton kind="stock" code="ABC" name="Abc Steel Ltd" />);
    fireEvent.click(await screen.findByRole("button", { name: "Alerts 1, Abc Steel" }));
    expect(await screen.findByText("Already set")).toBeTruthy(); const d = screen.getByRole("dialog", { name: "Add an alert" }); expect(within(d).queryByText("Pick one")).toBeNull();
    fireEvent.click(within(d).getByLabelText("Goes above a price"));
    const go = within(d).getByRole("button", { name: "Add alert" }) as HTMLButtonElement; expect(go.disabled).toBe(true);
    expect(await within(d).findByText("Now ₹160")).toBeTruthy();
    fireEvent.change(within(d).getByLabelText("Goes above, price"), { target: { value: "170" } }); expect(go.disabled).toBe(false); fireEvent.click(go);
    expect(await screen.findByText("Added: Abc Steel, Goes above ₹170")).toBeTruthy(); expect(screen.queryByRole("dialog")).toBeNull();
    expect(S.calls[0]).toEqual(["POST", "/api/alerts/v2/rules", { target: "one", kind: "stock", code: "ABC", alert: "price_above", value: "170", frequency: "once", channel: "dashboard" }]);
    fireEvent.click(screen.getByRole("button", { name: "Undo" })); await waitFor(() => expect(S.calls.at(-1)).toEqual(["DELETE", "/api/alerts/v2/rules/r_9", undefined]));
  });
  it("an index has a level, not rupees", () => { const a = cat.ready_made.find((x) => x.id === "price_above")!; expect(withValue(a, 24000, "index")).toBe("Goes above 24,000"); expect(withValue(a, 24000, "stock")).toBe("Goes above ₹24,000"); });
});

describe("task #958: Sent alerts", () => {
  const row = (o = {}) => ({ id: "e_1", alert: "price_below", kind: "stock", code: "ABC", title: "Abc Steel fell below ₹155", body: "₹154.60 at 2:10 pm.", link: "/stocks/ABC", lines: [], rule: { id: "r_1", status: "sent" }, place: { on: "dashboard", text: "Dashboard" }, read: false, created_at: "2026-12-24T08:42:00Z", ...o });
  it("by day, with the time in India and the right button", async () => {
    serve(page(), [row(), row({ id: "e_2", rule: { id: "r_7", status: "deleted" }, title: "Old one", read: true }), row({ id: "n_3", alert: null, rule: null, title: "Account notice", read: true, place: { on: "whatsapp", text: "WhatsApp failed, kept here" } })]);
    show(<SentAlertsRoute />, "/alerts/sent");
    expect(await screen.findByRole("heading", { name: "Thursday, 24 December" })).toBeTruthy(); expect(screen.getAllByText("Dashboard, 2:12 pm")).toHaveLength(2); expect(screen.getByText("WhatsApp failed, kept here")).toBeTruthy();
    expect(await screen.findByText("Deleted")).toBeTruthy(); fireEvent.click(screen.getByRole("button", { name: /Turn on again/ }));
    await waitFor(() => expect(S.calls.map((c) => c[1])).toEqual(expect.arrayContaining(["/api/alerts/v2/sent/read", "/api/alerts/v2/rules/r_1"])));
  });
  it("nothing sent yet", async () => { show(<SentAlertsRoute />, "/alerts/sent"); expect(await screen.findByText("Nothing sent yet")).toBeTruthy(); });
});

describe("task #958: words and the chart", () => {
  it("no advice in any text of the feature", () => {
    const files = ["AlertsPage.tsx", "AlertForm.tsx", "dialogs.tsx", "SentPage.tsx", "faq.ts"].map((f) => readFileSync(join(__dirname, f), "utf8")).join("\n") + JSON.stringify(json) + JSON.stringify(ALERTS2_FAQ);
    expect(files).not.toMatch(/\b(you should (buy|sell)|buy now|sell now|best stock|recommend|target price)\b/i);
  });
  it("levels widen the chart only when they are near the prices; none changes nothing", () => {
    expect(withLevels(100, 120, [])).toEqual({ mn: 100, mx: 120 }); expect(withLevels(100, 120, [{ value: 130, text: "" }])).toEqual({ mn: 100, mx: 130 }); expect(withLevels(100, 120, [{ value: 900, text: "" }])).toEqual({ mn: 100, mx: 120 });
  });
});

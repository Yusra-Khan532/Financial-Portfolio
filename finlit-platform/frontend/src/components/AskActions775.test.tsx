// @vitest-environment jsdom
// Task #775 (FinLit AI plan D16): actions from chat, each confirmed with a button, and a clarifying question answered in one tap.
//  1. The `action` and `clarify` events are checked before anything is drawn (safeAction, safeClarify): no button from a broken event.
//  2. Nothing changes until the member presses the button; then the site's own store or route does it (the watchlist store and PUT
//     /api/me/watchlist, POST /api/alerts, the saved screens store), with Undo; a refusal of the route is said in its words.
//  3. A typed action is sent to the server on every plan (isChatCommand); a question about the site is not an action.
//  4. A clarifying choice asks again in one tap; "Answer without choosing" sends `clarified`.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { changedLists, isChatCommand, runAction, safeAction, safeClarify, type AskAction } from "../lib/askActions";
import { watch } from "../lib/watchlist";
import { screens } from "../lib/screens";
import { ApiError } from "../lib/api";
import { AskActionCard, AskClarifyChips } from "./AskActionCard";
import { Assistant, OPEN_AI } from "./Assistant";

const net = vi.hoisted(() => ({ sent: [] as { method: string; path: string; body: unknown }[], fail: null as unknown, runs: [] as unknown[][], asked: [] as { q: string; opts: unknown }[],
  auth: { user: { id: "u1" }, plan: "basic", planKey: "free", seesAll: false } as Record<string, unknown> }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async () => ({ fields: [], rows: [["TCS", "Tata Consultancy Services Ltd", null, 1]] }),
    apiSend: async (method: string, path: string, body?: unknown) => { net.sent.push({ method, path, body }); if (net.fail && path !== "/api/ask/actions/" + "a".repeat(32)) { const f = net.fail; net.fail = null; throw f; } return path === "/api/alerts" ? { id: "al1", alreadyMet: false } : { status: "ok" }; } };
});
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => net.auth }));
vi.mock("../lib/askAi", async (orig) => ({ ...(await orig<typeof import("../lib/askAi")>()),
  useAskQuota: () => ({ data: net.auth.planKey === "free" ? { enabled: true, signedIn: true, limit: 0, used: 0, left: 0, resets: "2026-12-01" } : { enabled: true, signedIn: true, limit: 100, used: 0, left: 100, resets: "2026-12-01" } }),
  askAi: async (q: string, _h: unknown, _s: unknown, on: (e: unknown) => void, _sig: unknown, _t: unknown, opts: unknown) => { net.asked.push({ q, opts }); (net.runs.shift() ?? []).forEach(on); } }));
vi.mock("@tanstack/react-query", async (orig) => ({ ...(await orig<typeof import("@tanstack/react-query")>()), useQueryClient: () => ({ invalidateQueries: async () => {} }) }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
beforeEach(() => { watch.replace({ lists: [{ id: "main", name: "My watchlist", symbols: ["INFY"] }, { id: "it", name: "IT", symbols: [] }], meta: {} }); screens.replace([]); });
afterEach(() => { cleanup(); net.sent = []; net.fail = null; net.runs = []; net.asked = []; net.auth = { user: { id: "u1" }, plan: "basic", planKey: "free", seesAll: false }; });

const ID = "a".repeat(32);
const WATCH = { id: ID, kind: "watch_add", title: "Add to watchlist", text: "Add TCS to your watchlist “IT”?", confirm: "Add to watchlist", note: "Nothing changes until you press the button.",
  symbols: ["TCS"], names: { TCS: "Tata Consultancy Services" }, list: { name: "IT" } };
const ALERT = { id: ID, kind: "alert_set", title: "Set an alert", text: "Set an alert on TCS?", confirm: "Set alert", note: "n", symbols: ["TCS"], names: {},
  alert: { symbol: "TCS", metric: "price", op: "below", value: 3500, channels: ["app"], repeat: "once", note: "Set from FinLit AI" } };
const SCREEN = { id: ID, kind: "screen_save", title: "Save this screen", text: "Save?", confirm: "Save screen", note: "n",
  screen: { name: "ROE > 20", state: { ranges: { roe: { min: 20 } }, sectors: [], bands: [] } } };

describe("the events are checked before a button is drawn", () => {
  it("keeps a well-formed action and drops a broken one", () => {
    expect(safeAction(WATCH)?.symbols).toEqual(["TCS"]);
    expect(safeAction({ ...WATCH, id: "x" })).toBeNull();
    expect(safeAction({ ...WATCH, kind: "buy" })).toBeNull();
    expect(safeAction({ ...WATCH, symbols: ["<script>"] })).toBeNull();
    expect(safeAction({ ...ALERT, alert: { ...ALERT.alert, op: "sideways" } })).toBeNull();
    expect(safeAction(ALERT)?.alert).toEqual({ ...ALERT.alert, channels: ["app"] });
    expect(safeAction({ ...SCREEN, screen: { name: "x", state: { ranges: { "a;b": { min: 1 } } } } })).toBeNull();
    expect(safeAction(SCREEN)?.screen?.state).toEqual({ ranges: { roe: { min: 20 } }, sectors: [], bands: [] });
  });
  it("keeps at most six plain choices", () => {
    const c = safeClarify({ question: "Which Tata company?", options: Array.from({ length: 9 }, (_, i) => ({ label: `C${i}`, ask: `tata ${i} results` })), skip: { label: "Answer without choosing", ask: "tata results" } });
    expect(c?.options.length).toBe(6);
    expect(safeClarify({ question: "x", options: [] })).toBeNull();
  });
});

describe("a typed action goes to the server on every plan", () => {
  it.each(["add TCS to my watchlist", "Please remove Wipro from my watchlist", "alert me when TCS falls below 3,500", "tell me when Infosys results are due",
    "save this screen", "can you set an alert for ITC at 500"])("%s", (q) => expect(isChatCommand(q)).toBe(true));
  it.each(["How do I add a stock to my watchlist?", "tell me about TCS", "What is an alert?", "Show my watchlist", "Explain ROCE"])("not: %s", (q) => expect(isChatCommand(q)).toBe(false));
});

describe("the change is made on a copy, then saved through the site's own route", () => {
  it("adds to the chosen or a new list, and takes off every list", () => {
    const s = watch.get();
    expect(changedLists(s, "watch_add", ["TCS", "INFY"], { id: "main" }).changed).toEqual(["TCS"]);
    const n = changedLists(s, "watch_add", ["TCS"], { newName: "Tech" });
    expect(n.next.lists.at(-1)).toMatchObject({ name: "Tech", symbols: ["TCS"] });
    expect(changedLists(s, "watch_remove", ["INFY"], null).next.lists[0].symbols).toEqual([]);
    expect(s.lists[0].symbols).toEqual(["INFY"]);                                     // the store itself untouched
  });
  it("saves the watchlist first on a synced plan; a refusal changes nothing and says why", async () => {
    const a = safeAction(WATCH)!;
    net.fail = new ApiError(403, { status: "plan_limit", detail: "Your plan includes 30 stocks." });
    const r1 = await runAction(a, { synced: true, listTarget: { id: "it" }, screensMax: 3 });
    expect(r1).toMatchObject({ ok: false, text: "Your plan includes 30 stocks.", code: "plan_limit" });
    expect(watch.get().lists[1].symbols).toEqual([]);
    const r2 = await runAction(a, { synced: true, listTarget: { id: "it" }, screensMax: 3 });
    expect(r2.ok).toBe(true);
    expect(net.sent.at(-1)).toMatchObject({ method: "PUT", path: "/api/me/watchlist" });
    expect(watch.get().lists[1].symbols).toEqual(["TCS"]);
    expect(await r2.undo!()).toContain("Undone");
    expect(watch.get().lists[1].symbols).toEqual([]);
  });
  it("posts the alert to the alert route as it is, and Undo deletes it", async () => {
    const r = await runAction(safeAction(ALERT)!, { synced: true, screensMax: 3 });
    expect(net.sent[0]).toEqual({ method: "POST", path: "/api/alerts", body: { ...ALERT.alert } });
    await r.undo!();
    expect(net.sent[1]).toMatchObject({ method: "DELETE", path: "/api/alerts/al1" });
  });
  it("saves the screen within the plan's number of screens", async () => {
    expect((await runAction(safeAction(SCREEN)!, { synced: true, screensMax: 3 })).ok).toBe(true);
    expect(screens.get()[0].name).toBe("ROE > 20");
    screens.replace([{ name: "a", state: {} as never }, { name: "b", state: {} as never }, { name: "c", state: {} as never }]);
    expect(await runAction(safeAction(SCREEN)!, { synced: true, screensMax: 3 })).toMatchObject({ ok: false, code: "plan_limit" });
  });
});

describe("the card", () => {
  it("changes nothing before the button, then does it and reports it", async () => {
    render(<MemoryRouter><AskActionCard action={safeAction(WATCH)!} synced={false} screensMax={3} /></MemoryRouter>);
    expect((screen.getByRole("combobox") as HTMLSelectElement).value).toBe("it");      // the list the question named
    expect(watch.get().lists[1].symbols).toEqual([]);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Add to watchlist" })); });
    expect(watch.get().lists[1].symbols).toEqual(["TCS"]);
    expect(screen.getByRole("status").textContent).toContain("Added Tata Consultancy Services to “IT”.");
    expect(net.sent.at(-1)).toEqual({ method: "POST", path: `/api/ask/actions/${ID}`, body: { outcome: "done" } });
    expect(screen.queryByRole("link", { name: "Open your watchlists" })).toBeNull();     // linked once, under the answer
  });
  it("Not now changes nothing", async () => {
    render(<MemoryRouter><AskActionCard action={safeAction(WATCH)!} synced={false} screensMax={3} /></MemoryRouter>);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Not now" })); });
    expect(watch.get().lists[1].symbols).toEqual([]);
    expect(screen.getByRole("status").textContent).toBe("Not done. Nothing was changed.");
    expect(net.sent.at(-1)?.body).toEqual({ outcome: "cancelled" });
  });
  it("the choices ask again in one tap, once", () => {
    const picked: [string, boolean][] = [];
    render(<AskClarifyChips busy={false} onPick={(a, s) => picked.push([a, s])} clarify={safeClarify({ question: "Which Tata company?", options: [{ label: "Tata Steel (TATASTEEL)", ask: "Tata Steel results" }], skip: { label: "Answer without choosing", ask: "tata results" } })!} />);
    fireEvent.click(screen.getByRole("button", { name: "Tata Steel (TATASTEEL)" }));
    fireEvent.click(screen.getByRole("button", { name: "Answer without choosing" }));
    expect(picked).toEqual([["Tata Steel results", false]]);
  });
});

describe("in the panel", () => {
  it("a free member's typed action reaches the server and shows its button", async () => {
    net.runs = [[{ type: "meta", limit: 0, used: 0, left: 0, resets: "2026-12-01", cached: false }, { type: "text", text: WATCH.text }, { type: "action", ...WATCH },
      { type: "done", disclaimer: "d", sources: [], counted: false }]];
    render(<MemoryRouter initialEntries={["/"]}><Assistant /></MemoryRouter>);
    act(() => { dispatchEvent(new Event(OPEN_AI)); });
    const box = screen.getByLabelText("Search the listed questions");          // the free plan's box: listed questions, and now actions
    fireEvent.change(box, { target: { value: "add TCS to my IT watchlist" } });
    await act(async () => { fireEvent.submit(box.closest("form")!); });
    expect(net.asked[0].q).toBe("add TCS to my IT watchlist");
    expect(screen.getByRole("button", { name: "Add to watchlist" })).toBeTruthy();
    expect(watch.get().lists[1].symbols).toEqual([]);                                  // proposed, not done
  });
  it("a paid member's ambiguous question gets one-tap choices; Answer without choosing sends clarified", async () => {
    net.auth = { user: { id: "u1" }, plan: "gold", planKey: "gold", seesAll: false };
    net.runs = [[{ type: "text", text: "Which Tata company?" }, { type: "clarify", question: "Which Tata company?", options: [{ label: "Tata Steel", ask: "Tata Steel results" }], skip: { label: "Answer without choosing", ask: "tata results" } }, { type: "done", disclaimer: "d", sources: [] }],
      [{ type: "text", text: "Answered." }, { type: "done", disclaimer: "d", sources: [] }]];
    render(<MemoryRouter initialEntries={["/"]}><Assistant /></MemoryRouter>);
    act(() => { dispatchEvent(new Event(OPEN_AI)); });
    fireEvent.change(screen.getByLabelText("Your question for FinLit AI"), { target: { value: "tata results" } });
    await act(async () => { fireEvent.submit(screen.getByLabelText("Your question for FinLit AI").closest("form")!); });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Answer without choosing" })); });
    expect(net.asked.at(-1)).toMatchObject({ q: "tata results", opts: { clarified: true } });
  });
});

export type { AskAction };

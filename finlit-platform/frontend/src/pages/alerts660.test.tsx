// @vitest-environment jsdom
// Task #660 (part V, Alerts): the Create alert form says why it is off and refuses a price of 0 or below (07-g1, 07-g2), tells "reading" and "could not
// be read" apart from "no value" (07-ab4), keeps its Create bar in view (07-ab2), does not raise the keyboard when the stock is filled in (07-ab3); each
// Quick alert has an i that opens on tap (07-i) and the 13 types sit two to a row on a phone (07-ph1); the report's "Alert set · N" opens the list
// filtered to its share (07-ab7).
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ mutate: vi.fn(), alerts: [] as unknown[], cur: { value: null as number | null, state: "ready" as string } }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: { id: "u" } }) }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ has: () => true, toast: vi.fn(), upgrade: vi.fn(), plan: "gold" }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/alerts", async (orig) => ({ ...(await orig<typeof import("../lib/alerts")>()),
  useAlerts: () => ({ alerts: st.alerts, limit: 300, loading: false, error: null, create: { mutate: st.mutate, isPending: false }, patch: { mutate: vi.fn() }, remove: { mutate: vi.fn() } }),
  useNotices: () => ({ items: [], unread: 0, markRead: vi.fn(), clear: vi.fn() }),
  useCurrentValue: () => st.cur,
  useAlertLists: () => ({ lists: [], loading: false }) }));
import { AlertsPage } from "./Alerts";
import { targetProblem } from "../components/AlertComposer";
import { InfoProvider } from "../components/Info";

beforeEach(() => { st.mutate.mockClear(); st.alerts = []; st.cur = { value: 1285, state: "ready" }; });
afterEach(cleanup);
const open = (path = "/alerts") => render(<QueryClientProvider client={new QueryClient()}><InfoProvider><MemoryRouter initialEntries={[path]}><AlertsPage /></MemoryRouter></InfoProvider></QueryClientProvider>);
const sheet = () => screen.getByRole("dialog", { name: "Create alert" });
const css = readFileSync(join(__dirname, "../styles/alerts272.css"), "utf8");

describe("Create alert: targets (07-g1, 07-g2)", () => {
  it("a price of 0 is refused with a message under the field; the minus sign cannot be typed for a price", () => {
    open("/alerts?symbol=RELIANCE");
    const d = sheet();
    const val = within(d).getByLabelText(/Target value/) as HTMLInputElement;
    const create = within(d).getByRole("button", { name: /Create alert/ }) as HTMLButtonElement;
    fireEvent.change(val, { target: { value: "0" } });
    expect(create.disabled).toBe(true);
    expect(within(d).getByRole("alert").textContent).toBe("Enter a price above ₹0.");
    expect(val.getAttribute("aria-invalid")).toBe("true");
    expect(val.getAttribute("aria-describedby")).toBe("alx-val-why");
    fireEvent.change(val, { target: { value: "-5" } });
    expect(val.value).toBe("5");
    expect(create.disabled).toBe(false);
  });
  it("an empty target says why Create alert is off, tied to the button", () => {
    open("/alerts?symbol=RELIANCE");
    const d = sheet();
    fireEvent.change(within(d).getByLabelText(/Target value/), { target: { value: "" } });
    const create = within(d).getByRole("button", { name: /Create alert/ }) as HTMLButtonElement;
    expect(create.disabled).toBe(true);
    expect(create.getAttribute("aria-describedby")).toBe("alx-why");
    expect(d.querySelector("#alx-why")!.textContent).toBe("Enter a target to create the alert.");
  });
  it("targetProblem: price, sizes and counts above 0; distances and RSI not below 0; a fall in day change stays allowed", () => {
    expect(targetProblem("price", -5)).toBe("Enter a price above ₹0.");
    expect(targetProblem("price", 0)).toBe("Enter a price above ₹0.");
    expect(targetProblem("price", 0.05)).toBeNull();
    expect(targetProblem("market_cap", 0)).toBe("Enter a value above 0.");
    expect(targetProblem("rsi14", -1)).toBe("Enter 0 or more.");
    expect(targetProblem("rsi14", 130)).toBe("Enter a value from 0 to 100.");
    expect(targetProblem("change_pct", -3)).toBeNull();
    expect(targetProblem("promoter_chg", -1)).toBeNull();
  });
});

describe("Create alert: the current value (07-ab4, signed-in view, checked with fixtures)", () => {
  it("says it is still reading, or could not read, rather than 'not available'", () => {
    st.cur = { value: null, state: "loading" };
    const { unmount } = open("/alerts?symbol=RELIANCE");
    expect(sheet().textContent).toContain("Reading the current value…");
    expect(sheet().textContent).not.toContain("not available");
    unmount();
    st.cur = { value: null, state: "error" };
    open("/alerts?symbol=RELIANCE");
    expect(sheet().textContent).toContain("The current value could not be read just now. The alert still works.");
  });
  it("shows the value when there is one", () => {
    open("/alerts?symbol=RELIANCE");
    expect(sheet().textContent).toContain("Currently ₹1,285");
  });
});

describe("Create alert: focus and the Create bar (07-ab3, 07-ab2)", () => {
  it("with the stock filled in, the heading takes focus, not the stock box", () => {
    vi.useFakeTimers();
    try {
      open("/alerts?symbol=RELIANCE");
      act(() => { vi.advanceTimersByTime(100); });
      expect(document.activeElement?.tagName).toBe("H2");
      expect(document.activeElement?.textContent).toBe("Create alert");
    } finally { vi.useRealTimers(); }
  });
  it("the Create bar sticks to the bottom of the sheet and of the dialog", () => {
    expect(css).toMatch(/\.alx-drawer \.alx-foot, \.alx-modal \.alx-foot \{ position: sticky; bottom: 0;/);
  });
});

describe("Quick alerts (07-i, 07-ph1)", () => {
  it("every tile has the site's i beside its button, which opens its text on tap", () => {
    open();
    const q = screen.getByRole("region", { name: "Quick alerts" });
    fireEvent.click(within(q).getByRole("button", { name: /View all \(13\)/ }));
    const wraps = [...q.querySelectorAll(".alx-qw")];
    expect(wraps).toHaveLength(13);
    for (const w of wraps) {
      const i = w.querySelector(":scope > .alx-qinfo > button.info")!;
      expect(i).toBeTruthy();
      expect(w.querySelector(".alx-q button")).toBeNull();   // never a button inside the tile's button
    }
    const rsi = within(q).getByRole("button", { name: "What is Oversold (RSI below 30)?" });
    fireEvent.pointerDown(rsi, { pointerType: "touch" });
    fireEvent.click(rsi);
    expect(document.body.textContent).toContain("Below 30: the price has fallen fast in the last 14 days.");
  });
  it("under 760 px the types sit two to a row without the short line", () => {
    expect(css).toMatch(/@media \(max-width: 760px\) \{\n {2}\.alx-quick \.alx-qg \{ grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);/);
    expect(css).toMatch(/\.alx-quick \.alx-q small, \.alx-quick \.alx-qi \{ display: none; \}/);
  });
});

describe("the report's Alert set · N lands on the share's alerts (07-ab7)", () => {
  it("?q= fills the search box, so the list shows that share", () => {
    st.alerts = [
      { id: "1", symbol: "RELIANCE", metric: "price", label: "Price", unit: "₹", op: "above", value: 1300, keyword: null, channels: ["app"], repeat: "once", status: "active", note: null, lastValue: 1285, met: false, lastCheckedAt: null, lastFiredAt: null, firedCount: 0, createdAt: "2026-12-01T00:00:00Z" },
      { id: "2", symbol: "TCS", metric: "price", label: "Price", unit: "₹", op: "above", value: 3300, keyword: null, channels: ["app"], repeat: "once", status: "active", note: null, lastValue: 3100, met: false, lastCheckedAt: null, lastFiredAt: null, firedCount: 0, createdAt: "2026-12-01T00:00:00Z" },
    ];
    const { container } = open("/alerts?q=RELIANCE");
    expect((screen.getByLabelText("Search your alerts") as HTMLInputElement).value).toBe("RELIANCE");
    expect(container.querySelectorAll(".alx-cards > *")).toHaveLength(1);
  });
});

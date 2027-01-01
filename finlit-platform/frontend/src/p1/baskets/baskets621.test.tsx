// @vitest-environment jsdom
// Task #621, pack 02 (Basket change log and alerts): on each saved basket, the run line, the change chip, and the tabs Companies, Changes and Alerts
// inside the row; left rows name the rule crossed and the new value; the alert switch persists and counts against the allowance; switch off: nothing.
import { tagShows } from "../../components/NewTag";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

let flag = true;
vi.mock("../../lib/features", () => ({ useFeature: () => flag }));
import { BasketAlertsNote, BasketLog, chipText, dayText, metaText, type AlertBody, type ChangesBody, type LogBasket } from "./BasketLog";
const tag = tagShows("basketLog") ? "New" : "";   // task #660 (27 Dec 2026, C10): a "New" tag goes by itself after 14 days

const basket: LogBasket = {
  id: "11111111-2222-3333-4444-555555555555", name: "Low P/E, high ROCE", query: "Market Cap > 500 Cr\nP/E < 15\nROCE > 22%", note: null, columns: [], sort: null, recent: false,
  createdAt: "2026-12-01T06:30:00+00:00", updatedAt: "2026-12-01T06:30:00+00:00", count: 24, countedAt: null, status: "ok", stale: false,
  lastRun: { d: "2026-12-07", kind: "run", count: 24, joined: 1, left: 2, chip: "+1 joined · 2 left after the 7 Dec close" }, unseen_changes: 3, alertOn: false,
};
const changes: ChangesBody = {
  runs: [
    { d: "2026-12-07", kind: "run", count: 24, joinedN: 1, leftN: 2,
      joined: [{ d: "2026-12-07", kind: "joined", symbol: "ALPHA", isin: null, name: "Alpha Ltd", rules: [{ text: "P/E fell to 14.6 (rule: P/E < 15)" }] }],
      left: [{ d: "2026-12-07", kind: "left", symbol: "BETA", isin: null, name: "Beta Ltd", rules: [{ text: "P/E rose to 15.4 (rule: P/E < 15)" }] },
             { d: "2026-12-07", kind: "left", symbol: "GAMMA", isin: null, name: "Gamma Ltd", rules: [{ text: "ROCE fell to 21.6% in its new results (rule: ROCE > 22%)" }] }] },
    { d: "2026-12-04", kind: "run", count: 25, joinedN: 0, leftN: 0, joined: [], left: [] },
    { d: "2026-12-02", kind: "start", count: 25, joinedN: 0, leftN: 0, joined: [], left: [] },
  ],
  changes: [], more: false, next: null, savedOn: "2026-12-01T06:30:00+00:00", start: { d: "2026-12-02", count: 25 }, keepMonths: 12,
};
let alert: AlertBody;
let calls: { method: string; url: string; body?: unknown }[];

beforeEach(() => {
  flag = true;
  calls = [];
  alert = { on_change: false, where_to: "bell_email", size_delta: null, drift_pts: null, last_sent: null, limit: 30, used: 4, emails: false };
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    calls.push({ method, url, body });
    let out: unknown = { status: "ok" }, status = 200;
    if (url.includes("/changes")) out = changes;
    else if (url.endsWith("/alerts") && method === "GET") out = alert;
    else if (url.endsWith("/alerts") && method === "PUT") {
      if (alert.used >= alert.limit) { status = 409; out = { detail: { status: "allowance_used", reason: "allowance_used", resets: null, detail: "Your plan includes 30 alerts at a time, and they are all in use. Remove one on the Alerts page first." } }; }
      else { alert = { ...alert, ...(body as object), used: alert.used + ((body as AlertBody).on_change ? 1 : 0) }; out = alert; }
    }
    return new Response(JSON.stringify(out), { status, headers: { "Content-Type": "application/json" } });
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const draw = (b: LogBasket = basket, onRun = vi.fn()) => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter><ul><li><BasketLog b={b} onRun={onRun} /></li></ul></MemoryRouter></QueryClientProvider>);
  return onRun;
};

describe("pack 02: the basket row", () => {
  it("shows the run line and the change chip, inside a p1 root", () => {
    draw();
    const root = document.querySelector('.p1-root[data-p1="baskets"]')!;
    expect(root).toBeTruthy();
    expect(within(root as HTMLElement).getByText("24 companies · last run after the 7 Dec close · saved on 1 Dec")).toBeTruthy();
    expect(root.querySelector(".p1-chg")!.textContent).toBe("+1 joined · 2 left after the 7 Dec close" + tag);
    expect(/after the \d+ \w+ close/.test(root.textContent!)).toBe(true);           // the pack's regression check
    expect(screen.getByRole("button", { name: /Changes and alerts · 3 new/ }).getAttribute("aria-expanded")).toBe("false");
  });

  it("says what the log waits for before the first close, and names the other run kinds", () => {
    expect(chipText({ ...basket, lastRun: null })).toBe("The log starts after the next close");
    expect(chipText({ ...basket, lastRun: { ...basket.lastRun!, kind: "start", chip: null } })).toBe("Log started after the 7 Dec close");
    expect(chipText({ ...basket, lastRun: { ...basket.lastRun!, kind: "rules", chip: null } })).toBe("Rules changed: the log started again after the 7 Dec close");
    expect(metaText({ ...basket, lastRun: null })).toBe("Not run after a close yet · saved on 1 Dec");
    expect(dayText("2026-12-07")).toBe("7 Dec");
  });

  it("with the switch off the card shows nothing new", () => {
    flag = false;
    draw();
    expect(document.querySelector(".p1-root")).toBeNull();
    expect(document.querySelector("li")!.innerHTML).toBe("");
    expect(calls).toEqual([]);
  });
});

describe("pack 02: the tabs inside the row", () => {
  it("Changes: each run after a close; joined meets every rule now; left names the rule crossed and the new value; marks them seen", async () => {
    draw();
    fireEvent.click(screen.getByRole("button", { name: /Changes and alerts/ }));
    const tabs = screen.getAllByRole("tab").map((t) => t.textContent);
    expect(tabs).toEqual(["Companies · 24", "Changes" + tag, "Alerts" + tag]);
    await screen.findByText("After the 7 Dec close");
    expect(screen.getByText("Alpha").closest("li")!.textContent).toContain("meets every rule now");
    expect(screen.getByText("Beta").closest("li")!.textContent).toContain("P/E rose to 15.4 (rule: P/E < 15)");
    expect(screen.getByText("Gamma").closest("li")!.textContent).toContain("ROCE fell to 21.6% in its new results (rule: ROCE > 22%)");
    expect(screen.getByText("No change.")).toBeTruthy();
    expect(screen.getByText("Saved on 1 Dec")).toBeTruthy();
    expect(screen.getByText(/Kept for 12 months/)).toBeTruthy();
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.url.endsWith(`/api/screener/baskets/${basket.id}/seen`))).toBe(true));
  });

  it("Companies: as today, the list a run shows", () => {
    const onRun = draw();
    fireEvent.click(screen.getByRole("button", { name: /Changes and alerts/ }));
    fireEvent.click(screen.getByRole("tab", { name: "Companies · 24" }));
    fireEvent.click(screen.getByRole("button", { name: "▷ Run" }));
    expect(onRun).toHaveBeenCalledWith(basket);
  });

  it("Alerts: the switch persists, Where is Bell and e-mail or Bell only, and it counts against the allowance", async () => {
    draw();
    fireEvent.click(screen.getByRole("button", { name: /Changes and alerts/ }));
    fireEvent.click(screen.getByRole("tab", { name: /Alerts/ }));
    const sw = await screen.findByRole("switch", { name: "Tell me when companies join or leave" });
    expect(sw.getAttribute("aria-checked")).toBe("false");
    expect(screen.getByText(/never more than one a day/)).toBeTruthy();
    expect(screen.getByText(/Counts against your plan’s alert allowance: 4 of 30 in use/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Alerts →" }).getAttribute("href")).toBe("/alerts");
    expect([...screen.getByLabelText("Where").querySelectorAll("option")].map((o) => o.textContent)).toEqual(["Bell and e-mail", "Bell only"]);
    expect(screen.getByText(/Alert e-mails are off on FinLit for now/)).toBeTruthy();
    fireEvent.click(sw);
    await waitFor(() => expect(screen.getByRole("switch").getAttribute("aria-checked")).toBe("true"));
    const put = calls.find((c) => c.method === "PUT")!;
    expect(put.url).toBe(`/api/screener/baskets/${basket.id}/alerts`);
    expect(put.body).toEqual({ on_change: true, where_to: "bell_email", size_delta: null, drift_pts: null });
    expect(screen.getByText(/5 of 30 in use/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Where"), { target: { value: "bell" } });
    await waitFor(() => expect((calls.filter((c) => c.method === "PUT").pop()!.body as AlertBody).where_to).toBe("bell"));
  });

  it("Alerts: with the allowance used up, the server's words are shown and the switch stays off", async () => {
    alert = { ...alert, used: 30 };
    draw();
    fireEvent.click(screen.getByRole("button", { name: /Changes and alerts/ }));
    fireEvent.click(screen.getByRole("tab", { name: /Alerts/ }));
    fireEvent.click(await screen.findByRole("switch"));
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain("alerts at a time, and they are all in use");
    expect(screen.getByRole("switch").getAttribute("aria-checked")).toBe("false");
  });
});

describe("pack 02: the Alerts page counts basket alerts", () => {
  it("says how many of the alerts used are on saved baskets, with a link to them", () => {
    render(<MemoryRouter><span>3 / 30 alerts used<BasketAlertsNote n={1} /></span></MemoryRouter>);
    expect(document.body.textContent).toBe("3 / 30 alerts used, 1 on saved baskets");
    expect(screen.getByRole("link", { name: "saved baskets" }).getAttribute("href")).toBe("/query-builder#qb-baskets");
  });
});

describe("pack 02: rules of every pack", () => {
  const css = readFileSync(resolve(__dirname, "baskets.css"), "utf8");
  const tsx = readFileSync(resolve(__dirname, "BasketLog.tsx"), "utf8");
  it("every selector is scoped to .p1-root, and no font is under 12 px", () => {
    const sels = css.replace(/\/\*[\s\S]*?\*\//g, "").replace(/@media[^{]+\{/g, "").split("}").map((r) => r.split("{")[0].trim()).filter(Boolean);
    for (const s of sels) for (const one of s.split(",")) expect(one.trim().startsWith(".p1-root")).toBe(true);
    for (const m of css.matchAll(/font-size:\s*(\d+(?:\.\d+)?)px/g)) expect(Number(m[1])).toBeGreaterThanOrEqual(12);
  });
  it("only p1 classes, no downloads, no advice words", () => {
    for (const m of tsx.matchAll(/className="([^"]+)"/g)) for (const c of m[1].split(/\s+/)) expect(c.startsWith("p1")).toBe(true);
    expect(/download|\.csv|export (csv|to excel)/i.test(tsx)).toBe(false);
    expect(/\b(buy|sell|hold|accumulate|target|best)\b/i.test(tsx.replace(/\/\/.*$/gm, "").replace(/\.target\b/g, ""))).toBe(false);
  });
});

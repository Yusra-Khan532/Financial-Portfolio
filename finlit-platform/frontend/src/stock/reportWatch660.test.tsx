// @vitest-environment jsdom
// Task #660 (06-ab2, 07-ab7): the report's watch button says what it does and asks which list when there are two or more; the alert button shows
// "Alert set · N" once the member has alerts on the share and leads to them.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ user: { email: "member" } as object | null, alerts: [] as { symbol: string; status: string }[] }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: st.user, ready: true }), useAuthMaybe: () => null }));
vi.mock("../lib/alerts", () => ({ useAlerts: () => ({ alerts: st.alerts }) }));
vi.mock("../components/AlertComposer", () => ({ AlertButton: ({ label }: { label: string }) => <button type="button">{label}</button> }));

import { ReportAlert, ReportWatch, WATCH_ADD, WATCH_ON } from "./ReportWatch";
import { watch as wl } from "../lib/watchlist";

const props = () => ({ symbol: "HDFCLIFE", toggleWatch: vi.fn(), canAdd: vi.fn(() => true), addTo: vi.fn(), locked: false, className: "ui-btn" });

describe("ReportWatch", () => {
  beforeEach(() => { wl.reset(); });
  afterEach(cleanup);

  it("reads Add to watchlist / On watchlist ✓, never the bare word Watchlist", () => {
    const p = props();
    const { rerender } = render(<ReportWatch {...p} watch={false} />);
    expect(screen.getByRole("button").textContent).toBe(WATCH_ADD);
    rerender(<ReportWatch {...p} watch />);
    expect(screen.getByRole("button").textContent).toBe(WATCH_ON);
    expect(screen.getByRole("button").getAttribute("aria-pressed")).toBe("true");
  });

  it("with one list the press adds straight away", () => {
    const p = props();
    render(<ReportWatch {...p} watch={false} />);
    fireEvent.click(screen.getByRole("button"));
    expect(p.toggleWatch).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("with two lists the press opens a menu of the lists; a pick adds to that list; a tap outside closes it", () => {
    act(() => { wl.create("Banks to read"); });
    const p = props();
    render(<><ReportWatch {...p} watch={false} /><p>outside</p></>);
    const b = screen.getByRole("button", { name: "Add to watchlist: HDFCLIFE" });
    fireEvent.click(b);
    expect(p.toggleWatch).not.toHaveBeenCalled();
    const items = screen.getAllByRole("menuitem");
    expect(items.map((x) => x.querySelector("span")!.textContent)).toEqual([wl.get().lists[0].name, "Banks to read"]);
    expect(b.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(items[1]);
    expect(p.addTo).toHaveBeenCalledWith(wl.get().lists[1].id);
    expect(screen.queryByRole("menu")).toBeNull();
    fireEvent.click(b);
    expect(screen.getByRole("menu")).toBeTruthy();
    fireEvent.pointerDown(screen.getByText("outside"));
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("the plan check runs before the menu opens", () => {
    act(() => { wl.create("Second"); });
    const p = { ...props(), canAdd: vi.fn(() => false) };
    render(<ReportWatch {...p} watch={false} />);
    fireEvent.click(screen.getByRole("button"));
    expect(p.canAdd).toHaveBeenCalled();
    expect(screen.queryByRole("menu")).toBeNull();
  });
});

describe("ReportAlert", () => {
  afterEach(() => { cleanup(); st.alerts = []; st.user = { email: "member" }; });
  const draw = () => render(<MemoryRouter><ReportAlert symbol="RELIANCE" className="ui-btn" label="Set alert" /></MemoryRouter>);

  it("reads Set alert when there is no alert on the share", () => {
    st.alerts = [{ symbol: "TCS", status: "active" }];
    draw();
    expect(screen.getByRole("button").textContent).toBe("Set alert");
  });

  it("reads Alert set · N and links to the share's alerts", () => {
    st.alerts = [{ symbol: "RELIANCE", status: "active" }, { symbol: "RELIANCE", status: "paused" }, { symbol: "RELIANCE", status: "done" }, { symbol: "TCS", status: "active" }];
    draw();
    const a = screen.getByRole("link");
    expect(a.textContent).toBe("Alert set · 2");
    expect(a.getAttribute("href")).toBe("/alerts?q=RELIANCE");
  });

  it("signed out keeps the plain button", () => {
    st.user = null;
    st.alerts = [{ symbol: "RELIANCE", status: "active" }];
    draw();
    expect(screen.getByRole("button").textContent).toBe("Set alert");
  });
});

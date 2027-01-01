// @vitest-environment jsdom
// Task #927: the button is a link in the same tab to our own reader; no document is plain words; Back finds the place and the choices again.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st: { data?: unknown; isError: boolean } = { isError: false };
vi.mock("../../lib/ipoDocs", async (orig) => ({ ...(await orig<typeof import("../../lib/ipoDocs")>()), useIpoDocIndex: () => st }));
import { ReadDrhp } from "./ReadDrhp";
import { useBackState } from "../../lib/backState";
import { useRouteTop } from "../../lib/keepPlace";

const row = vi.fn();
function Top() { useRouteTop(); return null; }
function List() {
  const [n, setN] = useBackState("rows", 50);
  return <div onClick={row}><Top /><p>{n} rows</p><button type="button" onClick={() => setN((x) => x + 50)}>More</button><ReadDrhp id={7} name="Example Cables" /></div>;
}
const at = () => createMemoryRouter([{ path: "/ipo", element: <List /> }, { path: "/ipo/:id/drhp", element: <><Top /><p>reader</p></> }, { path: "/other", element: <><Top /><p>other</p></> }], { initialEntries: ["/ipo"] });
let y = 0;
beforeEach(() => { st.data = { docs: { "7": "DR" }, notPublic: [8] }; st.isError = false; row.mockClear(); sessionStorage.clear(); y = 0;
  vi.stubGlobal("scrollTo", vi.fn((o: { top: number }) => { y = o.top; })); Object.defineProperty(window, "scrollY", { configurable: true, get: () => y }); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("Read DRHP (task #927)", () => {
  it("is a link to our reader, in the same tab, named with the company for a screen reader", () => {
    render(<RouterProvider router={at()} />);
    const a = screen.getByRole("link", { name: "Read DRHP: Example Cables" });
    expect(a.getAttribute("href")).toBe("/ipo/7/drhp"); expect(a.getAttribute("target")).toBeNull();
  });
  it("no document: words, never a link or a button", () => {
    const show = (id: number | null) => { cleanup(); render(<RouterProvider router={createMemoryRouter([{ path: "*", element: <ReadDrhp id={id} name="X" /> }])} />); expect(screen.queryByRole("link")).toBeNull(); expect(screen.queryByRole("button")).toBeNull(); };
    show(9); expect(screen.getByText("DRHP not available yet")).toBeTruthy(); show(null); expect(screen.getByText("DRHP not available yet")).toBeTruthy();
    show(8); expect(screen.getByText("DRHP not public yet")).toBeTruthy();
    st.data = undefined; st.isError = true; show(7); expect(screen.getByText("DRHP link not loaded")).toBeTruthy();
  });
  it("Back returns to the same place with the same choices, and a click on it does not open the row", async () => {
    const r = at(); render(<RouterProvider router={r} />);
    fireEvent.click(screen.getByText("More")); row.mockClear(); y = 840;
    await act(async () => { fireEvent.click(screen.getByRole("link")); });
    expect(row).not.toHaveBeenCalled(); expect(screen.getByText("reader")).toBeTruthy(); expect(y).toBe(0);
    await act(async () => { await r.navigate(-1); });
    expect(screen.getByText("100 rows")).toBeTruthy(); expect(y).toBe(840); expect(sessionStorage.getItem("finlit-reader-back")).toBeNull();
  });
  it("going anywhere else forgets it", async () => {
    const r = at(); render(<RouterProvider router={r} />); fireEvent.click(screen.getByText("More")); y = 300;
    await act(async () => { fireEvent.click(screen.getByRole("link")); }); await act(async () => { await r.navigate("/other"); });
    expect(sessionStorage.getItem("finlit-reader-back")).toBeNull();
    await act(async () => { await r.navigate("/ipo"); }); expect(screen.getByText("50 rows")).toBeTruthy(); expect(y).toBe(0);
  });
});

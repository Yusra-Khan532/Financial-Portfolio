// @vitest-environment jsdom
// S6 (task #666): leaving the landing page brings the site's whole style sheet in as that page goes away (lib/wholeSheet). The tap that opens a page
// took 0.7 to 1 s on a slow phone when the sheet was switched on inside it (22 Dec 2026).
import { act, cleanup, render } from "@testing-library/react";
import { Suspense, useInsertionEffect, useLayoutEffect, useState } from "react";
import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it } from "vitest";
import { lazyPage } from "./resilience";
import { sheetIn, sheetOn } from "./wholeSheet";

const put = () => { const l = document.createElement("link"); l.rel = "stylesheet"; l.media = "print"; l.setAttribute("data-css-later", ""); l.dataset.href = "/assets/frontend-a1.css"; document.head.appendChild(l); return l as HTMLLinkElement & { ready?: boolean }; };
const settled = async (p: Promise<unknown>) => { let done = false; void p.then(() => { done = true; }); await new Promise((r) => setTimeout(r, 5)); return done; };
afterEach(() => { cleanup(); document.querySelectorAll("link").forEach((l) => l.remove()); history.replaceState(null, "", "/"); });

describe("the whole style sheet as the landing page is left", () => {
  it("does nothing on a page that has the sheet from the start", async () => {
    history.replaceState(null, "", "/screener");
    expect(await settled(sheetIn())).toBe(true);
    expect(() => sheetOn()).not.toThrow();
  });
  it("another page's code waits until the sheet is in; what opens over the landing page itself waits for nothing", async () => {
    const l = put();
    expect(await settled(sheetIn())).toBe(true);
    expect(l.getAttribute("href")).toBeNull();
    history.replaceState(null, "", "/screener");
    const p = sheetIn();
    expect(l.getAttribute("href")).toBe("/assets/frontend-a1.css");
    expect(await settled(p)).toBe(false);
    l.dispatchEvent(new Event("load"));
    expect(await settled(p)).toBe(true);
    expect([l.ready, l.media]).toEqual([true, "print"]);   // in, not on
  });
  it("a sheet that fails holds no page back", async () => {
    const l = put(); history.replaceState(null, "", "/screener"); const p = sheetIn(); l.dispatchEvent(new Event("error"));
    expect(await settled(p)).toBe(true);
  });
  it("switched on before it is in: it goes on when it arrives", () => {
    const l = put(); sheetOn();
    expect([l.getAttribute("href"), l.media]).toEqual(["/assets/frontend-a1.css", "print"]);
    l.dispatchEvent(new Event("load"));
    expect(l.media).toBe("all");
  });
  it("is on before the next page measures itself, and off while the landing page is still there", async () => {
    const l = put(); l.ready = true; l.setAttribute("href", "/assets/frontend-a1.css");
    let seen = "", go = () => undefined as void;
    const Landing = () => { useInsertionEffect(() => sheetOn, []); return <p>home</p>; };   // as in pages/Home.tsx
    const Page = () => { useLayoutEffect(() => { seen = l.media; }, []); return <p>next</p>; };
    const Next = lazyPage(async () => ({ default: Page }));
    const App = () => { const [n, setN] = useState(false); go = () => setN(true); return <Suspense fallback={null}>{n ? <Next /> : <Landing />}</Suspense>; };
    render(<App />);
    expect(l.media).toBe("print");
    await act(async () => { go(); await new Promise((r) => setTimeout(r, 20)); });
    expect(document.body.textContent).toContain("next");
    expect(seen).toBe("all");
  });
  it("the landing page does so", () => {
    const home = readFileSync("src/pages/Home.tsx", "utf8"), hide = home.indexOf("useInsertionEffect(() => leaveHome, []);"), on = home.indexOf("useInsertionEffect(() => sheetOn, []);");
    expect(hide).toBeGreaterThan(0);
    expect(on).toBeGreaterThan(hide);   // hidden first, or the browser styles the page it is about to drop
  });
});

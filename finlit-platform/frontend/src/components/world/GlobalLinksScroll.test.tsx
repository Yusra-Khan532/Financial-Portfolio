// @vitest-environment jsdom
// Tapping a summary tile opens its tab and, on the next frame, scrolls the tabs into view (GlobalLinks.tsx ReportBody `pick`). jsdom has no
// scrollIntoView, and a frame that fired before the test's cleanup threw "scrollIntoView is not a function" as an unhandled error: vitest then
// exited 1 with every test passing (stock/task725b.test.tsx, about 1 run in 3 on CI, 22 Dec 2026). The frame is now cancelled on unmount and
// the call is guarded.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import FIX from "./links647.fixture.json";
import type { LinksView } from "../../lib/worldLinks";

vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    if (url === "/api/world/status") return { desk: true, adminOnly: true };
    if (url.startsWith("/api/world/links/")) return FIX.admin as unknown as LinksView;
    throw Object.assign(new Error("not stood in: " + url), { status: 503 });
  } };
});
import { GlobalLinksSlot } from "./GlobalLinksSlot";

const nextFrame = () => new Promise<void>((r) => requestAnimationFrame(() => r()));
const errors: unknown[] = [];
const onError = (e: ErrorEvent) => { errors.push(e.error ?? e.message); e.preventDefault(); };

const show = async () => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const view = render(<QueryClientProvider client={qc}><MemoryRouter><GlobalLinksSlot kind="stock" id="ASIANPAINT" /></MemoryRouter></QueryClientProvider>);
  await screen.findByText("Stories in the last 7 days");
  return view;
};

describe("Global links: a tile's scroll on the next frame", () => {
  beforeEach(() => { errors.length = 0; window.addEventListener("error", onError); });
  afterEach(() => { window.removeEventListener("error", onError); cleanup(); vi.restoreAllMocks(); });

  it("does not throw where the browser has no scrollIntoView (jsdom), with the tabs still on the page when the frame comes", async () => {
    expect((Element.prototype as { scrollIntoView?: unknown }).scrollIntoView).toBeUndefined();   // jsdom, as in every test file
    await show();
    fireEvent.click(document.querySelectorAll(".fx-gsum .fx-gt")[1]);
    await nextFrame();
    await nextFrame();
    expect(errors).toEqual([]);
  });

  it("scrolls the tabs into view on the next frame where the browser can", async () => {
    const scroll = vi.fn();
    Object.defineProperty(Element.prototype, "scrollIntoView", { value: scroll, configurable: true, writable: true });
    try {
      await show();
      fireEvent.click(document.querySelectorAll(".fx-gsum .fx-gt")[1]);
      expect(scroll).not.toHaveBeenCalled();
      await nextFrame();
      await nextFrame();
      expect(scroll).toHaveBeenCalledTimes(1);
      expect(scroll).toHaveBeenCalledWith({ block: "nearest" });
    } finally {
      delete (Element.prototype as { scrollIntoView?: unknown }).scrollIntoView;
    }
  });

  it("never scrolls after the report has gone: the frame is cancelled on unmount", async () => {
    const scroll = vi.fn();
    Object.defineProperty(Element.prototype, "scrollIntoView", { value: scroll, configurable: true, writable: true });
    try {
      const view = await show();
      fireEvent.click(document.querySelectorAll(".fx-gsum .fx-gt")[1]);
      view.unmount();
      await nextFrame();
      await nextFrame();
      expect(scroll).not.toHaveBeenCalled();
    } finally {
      delete (Element.prototype as { scrollIntoView?: unknown }).scrollIntoView;
    }
  });
});

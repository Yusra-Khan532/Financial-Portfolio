// @vitest-environment jsdom
// Task #816 (FinLit AI plan D14): link a broker, read-only. The consent window says what is read and what never is, starts the link only on
// Continue, and the holdings come back as a file the page's usual import reads (lib/holdingsFile.ts), so every line is checked before it is added.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, expect, it, vi } from "vitest";
import * as api from "../lib/api";
import { BACK_WORDS, BrokerConsent, takeImport, type BrokerStatus } from "./BrokerLink";
import { entriesAndAmountsFromFile } from "../lib/holdingsFile";

afterEach(() => { cleanup(); vi.restoreAllMocks(); });
const STATUS: BrokerStatus = {
  offered: true, why: null, stored: "Nothing from the broker is kept: the holdings you add go into your own Equity portfolio, which you can change or clear at any time.",
  broker: { id: "upstox", name: "Upstox", reads: ["Your long-term holdings: each share's ISIN, name, quantity and average buy price"],
    never: ["orders or trades", "funds, margins or bank details", "any permission to trade", "your broker password (you sign in on the broker's own page)"] },
};

it("says what is read, what never is and that nothing is kept, and starts the link only on Continue", async () => {
  const send = vi.spyOn(api, "apiSend").mockResolvedValue({ url: "https://api.upstox.com/v2/login/authorization/dialog?state=x" });
  const assign = vi.fn();
  vi.stubGlobal("location", { ...window.location, assign });
  const onClose = vi.fn();
  render(<BrokerConsent status={STATUS} onClose={onClose} />);
  expect(screen.getByRole("dialog", { name: "Link Upstox, read-only" })).toBeTruthy();
  expect(screen.getByText(/quantity and average buy price/)).toBeTruthy();
  expect(screen.getByText("any permission to trade")).toBeTruthy();
  expect(screen.getByText(/Nothing from the broker is kept/)).toBeTruthy();
  expect(send).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Cancel"));
  expect(onClose).toHaveBeenCalled() ;
  fireEvent.click(screen.getByText("Continue to Upstox"));
  await waitFor(() => expect(assign).toHaveBeenCalledWith("https://api.upstox.com/v2/login/authorization/dialog?state=x"));
  expect(send).toHaveBeenCalledWith("POST", "/api/me/broker/upstox/start");
  vi.unstubAllGlobals();
});

it("hands the linked holdings to the page's usual import, read by ISIN with quantity and average price", async () => {
  vi.spyOn(api, "apiGet").mockResolvedValue({ csv: "ISIN,Instrument,Quantity,Average price\nINE002A01018,RELIANCE INDUSTRIES LTD,12,1250.55\nINE467B01029,TCS,3,\n",
    lines: 2, skipped: 0, broker: "Upstox", file: "Upstox holdings.csv" });
  const { file, data } = await takeImport("abcdefghijklmnop");
  // jsdom's File has no arrayBuffer (the browser's does): give this one its bytes, as the browser would
  Object.defineProperty(file, "arrayBuffer", { value: async () => new TextEncoder().encode(data.csv).buffer });
  expect(file.name).toBe("Upstox holdings.csv") ;
  expect(data.lines).toBe(2);
  const r = await entriesAndAmountsFromFile(file);
  const rel = r.entries.find((e) => e.isin === "INE002A01018");
  expect(rel?.qty).toBe(12);
  expect(rel?.avg).toBeCloseTo(1250.55, 2);
  expect(r.entries.some((e) => e.isin === "INE467B01029")).toBe(true);
});

it("has words for every way the link can come back without holdings", () => {
  for (const k of ["expired", "declined", "broker", "not_offered", "signed_out"]) expect(BACK_WORDS[k]).toMatch(/\.$/);
});

it("is on the Equity portfolio page only behind the server's answer", () => {
  const page = readFileSync(join(process.cwd(), "src/pages/Holdings.tsx"), "utf8");
  expect(page).toMatch(/brokerStatus\.data\?\.offered && <button type="button" role="menuitem"/);
  expect(page).toMatch(/entriesAndAmountsFromFile\(f, matcher\); await add\(r\.entries/);
});

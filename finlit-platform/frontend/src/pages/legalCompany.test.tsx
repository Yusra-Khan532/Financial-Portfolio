// @vitest-environment jsdom
// The company that runs the site is named on the legal pages and the Contact page, with the grievance officer the owner named (31 Dec 2026).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { GRIEVANCE_LINE, REGISTERED } from "../content/site";
import { Contact } from "./Contact";
import { Legal } from "./Legal";

afterEach(cleanup);
const page = (path: string) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[path]}><Routes>
  <Route path="/legal/:doc" element={<Legal />} /><Route path="/contact" element={<Contact />} /></Routes></MemoryRouter></QueryClientProvider>).container.textContent!;

describe("the registered company", () => {
  it.each(["/legal/terms", "/legal/privacy", "/contact"])("is named in full on %s", (path) => {
    const text = page(path);
    for (const v of [REGISTERED.name, REGISTERED.cin, REGISTERED.office]) expect(text).toContain(v);
  });
  it("is covered by the research disclosures", () => expect(page("/legal/disclosures")).toContain(`The same is true of ${REGISTERED.name}`));
  it.each(["/legal/terms", "/legal/privacy", "/contact"])("names the grievance officer on %s", (path) => {
    expect(REGISTERED.grievance).not.toBe("");
    expect(GRIEVANCE_LINE).toContain(`Complaints: ${REGISTERED.grievance}, Grievance Officer, `);
    expect(page(path)).toContain(GRIEVANCE_LINE);
  });
});

// @vitest-environment jsdom
// Task #496: Console > Company history. The team adds, edits, publishes and removes milestones without touching the page's design (point 27);
// list fields are typed one a line ("date | text", "title | https address | publisher | date") and sent as the structured data the API keeps;
// a refusal lists the server's reasons. The data is invented for the test.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MilestonesAdmin } from "./MilestonesAdmin";

const F = { year: 1966, event_date: "1966-05", category: "Foundation", title: "The beginning", summary: "one two", overview: "", background: "", developments: [{ date: "May 1966", text: "Started." }],
  achievements: [], significance: "", images: [], documents: [], sources: [{ title: "Annual report", url: "https://example.com/ar.pdf", publisher: "Demo", date: "1967" }], display_order: 1, published: true };
const LIST = { symbol: "DEMO", name: "Demo Ltd", categories: ["Foundation", "Expansion"], summaryWords: [20, 35],
  items: [{ id: 5, year: 1966, category: "Foundation", title: "The beginning", summary: "one two", published: true, problems: [], fields: F, updatedBy: "a@example.com", updatedAt: null }] };
const sent: { method: string; path: string; body: unknown }[] = [];
const api = vi.hoisted(() => ({ fail: false }));
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real, apiGet: async () => LIST,
    apiSend: async (method: string, path: string, body: unknown) => {
      sent.push({ method, path, body });
      if (api.fail) throw new real.ApiError(422, { status: "not_publishable", detail: "Not published", problems: ["add at least one source with its https address"] } as never);
      return {};
    } };
});
afterEach(() => { cleanup(); sent.length = 0; api.fail = false; });
const open = async () => {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MilestonesAdmin /></QueryClientProvider>);
  fireEvent.change(screen.getByLabelText("Company code (NSE)"), { target: { value: "demo" } });
  fireEvent.click(screen.getByRole("button", { name: "Open" }));
  await screen.findByText("The beginning");
};

describe("Console > Company history (task #496)", () => {
  it("lists a company's milestones with their state and a link to the page", async () => {
    await open();
    expect(screen.getByText("Published")).toBeTruthy();
    expect(document.querySelector('a[href="/stocks/DEMO#history"]')).not.toBeNull();
  });
  it("edits a milestone: the list fields round-trip as structured data, and publishing sends published: true", async () => {
    await open();
    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    const dev = screen.getByLabelText(/3\. Major developments/) as HTMLTextAreaElement;
    expect(dev.value).toBe("May 1966 | Started.");
    expect((screen.getByLabelText(/7\. Sources and references/) as HTMLTextAreaElement).value).toBe("Annual report | https://example.com/ar.pdf | Demo | 1967");
    fireEvent.change(dev, { target: { value: "May 1966 | Started.\nJune 1966 | First sale." } });
    fireEvent.change(screen.getByLabelText(/4\. Important achievements/), { target: { value: "First product\n\nFirst export" } });
    fireEvent.click(screen.getByRole("button", { name: "Save and publish" }));
    await waitFor(() => expect(sent.length).toBe(1));
    const b = sent[0].body as typeof F;
    expect(sent[0].method).toBe("PUT"); expect(sent[0].path).toBe("/api/admin/milestones/DEMO/5");
    expect(b.developments).toEqual([{ date: "May 1966", text: "Started." }, { date: "June 1966", text: "First sale." }]);
    expect(b.achievements).toEqual(["First product", "First export"]);
    expect(b.sources).toEqual(F.sources); expect(b.published).toBe(true); expect(b.year).toBe(1966);
  });
  it("adds a new one as a draft, and shows the server's reasons when publishing is refused", async () => {
    await open();
    fireEvent.click(screen.getByRole("button", { name: "Add a milestone" }));
    expect(screen.getByText(/0 words \(needs 20 to 35\)/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Save as draft" }));
    await waitFor(() => expect(sent.length).toBe(1));
    expect(sent[0].method).toBe("POST"); expect((sent[0].body as typeof F).published).toBe(false); expect((sent[0].body as typeof F).display_order).toBe(2);
    fireEvent.click(screen.getByRole("button", { name: "Add a milestone" }));
    api.fail = true;
    fireEvent.click(screen.getByRole("button", { name: "Save and publish" }));
    expect(await screen.findByText("add at least one source with its https address")).toBeTruthy();
  });
  it("removes a milestone only after a confirmation", async () => {
    await open();
    const ask = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    expect(sent.length).toBe(0);
    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    await waitFor(() => expect(sent[0]).toEqual({ method: "DELETE", path: "/api/admin/milestones/DEMO/5", body: undefined }));
    ask.mockRestore();
  });
});

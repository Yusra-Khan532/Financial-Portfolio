// @vitest-environment jsdom
// Task #535: Console > News journal. The team writes, previews, publishes, edits and takes down posts; sources are typed one a line
// ("title | https address | publisher | date") and sent as structured data; a refusal lists the server's reasons; a published post's address is
// fixed. The posts here are made up for the test.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { NewsJournalAdmin, parseSources, parseTags } from "./NewsJournalAdmin";

const F = { title: "Central banks hold rates steady", slug: "central-banks-hold-rates", summary: "one two", body: "## Head\n\nText.", region: "Global", tags: ["Rates"],
  sources: [{ title: "Example statement", url: "https://example.com/s", publisher: "Example Bank", date: "2026-12-03" }], author: "FinLit News Desk", status: "published" };
const LIST = { regions: ["India", "Global"], summaryWords: [15, 60], bodyWordsMin: 60, titleChars: [8, 140], tagsMax: 6,
  items: [{ id: 7, slug: F.slug, title: F.title, region: "Global", status: "published", problems: [], fields: F, slugLocked: true, publishedAt: "2026-12-04T05:00:00Z", updatedAt: "2026-12-04T05:00:00Z", updatedBy: "editor@example.com" },
    { id: 8, slug: "a-draft", title: "A draft", region: "India", status: "draft", problems: ["The body is 3 words; a post needs at least 60."], fields: { ...F, title: "A draft", slug: "a-draft", status: "draft" }, slugLocked: false, publishedAt: null, updatedAt: "2026-12-05T05:00:00Z", updatedBy: null }] };
const sent: { method: string; path: string; body: Record<string, unknown> }[] = [];
const api = vi.hoisted(() => ({ fail: false }));
vi.mock("../../lib/auth", () => ({ useAuth: () => ({ user: { name: "Asha Editor" } }) }));
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real, apiGet: async () => LIST,
    apiSend: async (method: string, path: string, body: Record<string, unknown>) => {
      sent.push({ method, path, body });
      if (path.endsWith("/preview")) return { html: "<h2>Head</h2><p>Text &lt;b&gt;</p><script>x</script>", problems: ["The summary is 2 words; it needs 15 to 60."], words: 2, summaryWords: 2 };
      if (api.fail) throw new real.ApiError(422, { status: "not_publishable", detail: "Not published", problems: ["Add at least one source with its title, its address (https://...) and its date: a post is never published without one."] } as never);
      return {};
    } };
});
afterEach(() => { cleanup(); sent.length = 0; api.fail = false; });
const open = async () => {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><NewsJournalAdmin /></QueryClientProvider>);
  await screen.findByText("A draft");
};

describe("Console > News journal (task #535)", () => {
  it("lists posts with their state, the published one linked to its page", async () => {
    await open();
    expect(screen.getByText("Published", { selector: "td" })).toBeTruthy();
    expect(screen.getByText("Draft (1 to fix)")).toBeTruthy();
    expect(screen.getByRole("link", { name: F.title }).getAttribute("href")).toBe("/news/journal/central-banks-hold-rates");
  });
  it("writes a post: the writer is prefilled, sources and tags go as structured data, and publishing asks for status published", async () => {
    await open();
    fireEvent.click(screen.getByRole("button", { name: "Write a post" }));
    expect((screen.getByLabelText(/Writer's name/) as HTMLInputElement).value).toBe("Asha Editor");
    fireEvent.change(screen.getByLabelText(/^Title/), { target: { value: "Rupee steadies after outflows" } });
    fireEvent.change(screen.getByLabelText(/^Region/), { target: { value: "India" } });
    fireEvent.change(screen.getByLabelText(/^Tags/), { target: { value: "Rupee, Flows" } });
    fireEvent.change(screen.getByLabelText(/^Sources/), { target: { value: "RBI reference rate | https://example.com/rbi | Reserve Bank of India | 5 Dec 2026" } });
    fireEvent.click(screen.getByRole("button", { name: "Save and publish" }));
    await waitFor(() => expect(sent.length).toBe(1));
    expect(sent[0].method).toBe("POST");
    expect(sent[0].path).toBe("/api/admin/news-journal");
    expect(sent[0].body).toMatchObject({ title: "Rupee steadies after outflows", region: "India", tags: ["Rupee", "Flows"], author: "Asha Editor", status: "published",
      sources: [{ title: "RBI reference rate", url: "https://example.com/rbi", publisher: "Reserve Bank of India", date: "5 Dec 2026" }] });
  });
  it("shows the server's reasons when publishing is refused", async () => {
    api.fail = true;
    await open();
    fireEvent.click(screen.getAllByRole("button", { name: "Edit" })[1]);
    fireEvent.click(screen.getByRole("button", { name: "Save and publish" }));
    expect(await screen.findByText(/a post is never published without one/)).toBeTruthy();
  });
  it("an edit of a published post keeps its address fixed and can take it off the site", async () => {
    await open();
    fireEvent.click(screen.getAllByRole("button", { name: "Edit" })[0]);
    expect((screen.getByLabelText(/^Address/) as HTMLInputElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Save as draft (takes it off the site)" }));
    await waitFor(() => expect(sent.length).toBe(1));
    expect(sent[0]).toMatchObject({ method: "PUT", path: "/api/admin/news-journal/7", body: { status: "draft", slug: "central-banks-hold-rates" } });
  });
  it("previews the body the way readers will see it, with no script, and lists what is left to fix", async () => {
    await open();
    fireEvent.click(screen.getAllByRole("button", { name: "Edit" })[0]);
    fireEvent.click(screen.getByRole("button", { name: "Preview" }));
    expect(await screen.findByText(/The summary is 2 words/)).toBeTruthy();
    const pv = document.querySelector('[aria-label="Preview"] .nj-body')!;
    expect(pv.innerHTML).toContain("<h2>Head</h2>");
    expect(pv.querySelector("script")).toBeNull();
    expect(sent[0].path).toBe("/api/admin/news-journal/preview");
  });
  it("reads the typed lines", () => {
    expect(parseSources("A | https://e.com | P | 2026\n\nB")).toEqual([{ title: "A", url: "https://e.com", publisher: "P", date: "2026" }, { title: "B", url: "", publisher: "", date: "" }]);
    expect(parseTags(" Oil, , Rates ")).toEqual(["Oil", "Rates"]);
  });
});

// @vitest-environment jsdom
// Task #671: on a phone the data story's two tables scroll sideways inside their boxes, so each box is a named region that a keyboard can focus.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, expect, it } from "vitest";
import story from "../../public/demo/data-story.json";
import { DataStoryPage } from "./DataStory";

afterEach(cleanup);

it("both table boxes are named regions a keyboard can scroll", () => {
  const qc = new QueryClient();
  qc.setQueryData(["data-story", story.slug], story);
  render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[story.path]}><Routes><Route path="/research/data/:slug" element={<DataStoryPage />} /></Routes></MemoryRouter></QueryClientProvider>);
  for (const name of ["Table: debt-free companies by sector", "Table: debt-free companies by size"]) {
    const box = screen.getByRole("region", { name });
    expect(box.tabIndex).toBe(0);
    expect(box.querySelector("table")).not.toBeNull();
  }
});

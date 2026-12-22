// @vitest-environment jsdom
// A page opened at #faq scrolls to its questions after 150 ms. jsdom has no scrollIntoView: when that moment came before a test's cleanup the call
// threw outside any test, and the whole run ended with an error although every test had passed (22 Dec 2026).
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { PageFaqs } from "./PageFaqs";

const proto = Element.prototype as { scrollIntoView?: unknown };
beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => { cleanup(); vi.useRealTimers(); delete proto.scrollIntoView; });
const show = () => render(<MemoryRouter initialEntries={["/funds#faq"]}><PageFaqs /></MemoryRouter>);

it("does nothing where the browser cannot scroll to an element", () => {
  expect(proto.scrollIntoView).toBeUndefined();
  show();
  expect(document.getElementById("faq")).toBeTruthy();
  expect(() => vi.advanceTimersByTime(200)).not.toThrow();
});

it("scrolls to the questions where it can", () => {
  const scroll = vi.fn();
  proto.scrollIntoView = scroll;
  show();
  vi.advanceTimersByTime(200);
  expect(scroll).toHaveBeenCalledWith({ behavior: "smooth" });
});

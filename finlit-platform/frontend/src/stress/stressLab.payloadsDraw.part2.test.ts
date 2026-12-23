// @vitest-environment jsdom
// Task 79's "Stress Lab draws every payload the server can send, and every control works", part 2 of 3 (see stressLab.variants.ts).
import { afterEach, describe, vi } from "vitest";
import { drawEveryPayload } from "./stressLab.variants";

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
Element.prototype.scrollIntoView = () => {};
afterEach(() => { document.body.innerHTML = ""; });

describe("Stress Lab draws every payload the server can send, and every control works (part 2 of 3)", () => {
  drawEveryPayload(1);
});

// Task #926: starts the redesigned landing page's own movement and links (r926/behaviour.js) on a page already drawn, with every section set up at once
// (jsdom has no IntersectionObserver that answers; the page sets all of it up when a browser has none).
import { act } from "@testing-library/react";
import CONTACT from "../r926/contact.html?raw";
import { initLanding926, type Landing926Options } from "../r926/behaviour";

export async function startParts(o: Partial<Landing926Options> = {}) {
  const w = window as unknown as Record<string, unknown>, had = w.IntersectionObserver;
  delete w.IntersectionObserver;
  let parts!: ReturnType<typeof initLanding926>;
  act(() => { parts = initLanding926({ articles: {}, contactHtml: CONTACT, sendContact: async () => {}, ...o }); });
  await act(async () => { await new Promise((r) => setTimeout(r, 80)); });
  if (had) w.IntersectionObserver = had;
  return parts;
}

// Task #659 (09-ph1, 09-s36): an i's note opens on screen. On a desktop the note sits under its i; near the bottom of the window it opens above it
// instead, and near a side it moves in, 8 px from the edge. On a phone the stylesheet makes it a bottom sheet (position fixed), which is left as it is.
// It moves itself with a class and margin-left (never `translate`), so the site's on-screen helper, which writes `translate` and leaves a note that
// already fits alone, never moves it twice.
import { useLayoutEffect, type RefObject } from "react";

export const NOTE_EDGE = 8;
export const NOTE_UP = "psx-ip-up";

/** Places `note` (absolutely placed under `anchor`) on screen; returns what it did, for tests. */
export function placeNote(note: HTMLElement | null, anchor: HTMLElement | null): { up: boolean; dx: number } {
  if (!note || !anchor) return { up: false, dx: 0 };
  note.classList.remove(NOTE_UP); note.style.marginLeft = "";
  if (getComputedStyle(note).position !== "absolute") return { up: false, dx: 0 };
  const vw = document.documentElement.clientWidth || window.innerWidth, vh = window.innerHeight;
  let r = note.getBoundingClientRect();
  if (!r.width || !r.height) return { up: false, dx: 0 };
  const a = anchor.getBoundingClientRect();
  let up = false;
  if (r.bottom > vh - NOTE_EDGE && a.top - r.height - NOTE_EDGE >= NOTE_EDGE) { note.classList.add(NOTE_UP); up = true; r = note.getBoundingClientRect(); }
  const dx = r.right > vw - NOTE_EDGE ? Math.max(NOTE_EDGE - r.left, vw - NOTE_EDGE - r.right) : r.left < NOTE_EDGE ? NOTE_EDGE - r.left : 0;
  if (dx) note.style.marginLeft = `${Math.round(dx)}px`;
  return { up, dx: Math.round(dx) };
}

/** Places the note each time it opens. */
export function useNotePlace(open: boolean, note: RefObject<HTMLElement | null>, anchor: RefObject<HTMLElement | null>) {
  useLayoutEffect(() => { if (open) placeNote(note.current, anchor.current); }, [open, note, anchor]);
}

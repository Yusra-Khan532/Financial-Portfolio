// Task #660 (SW-33, N-09, GS-2): mounted once in Layout. On a phone the bars stuck to the screen slide away while the page scrolls down and come
// back when it scrolls up (lib/stuckBars.ts has the rule).
import { useEffect } from "react";
import { watchBars } from "../lib/stuckBars";

export function StuckBars() {
  useEffect(() => watchBars(), []);
  return null;
}

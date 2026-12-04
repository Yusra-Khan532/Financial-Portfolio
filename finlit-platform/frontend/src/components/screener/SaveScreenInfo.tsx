// Task #500 (team, 2 Dec 2026: "for save screen make a i button in the same box which tells what does save screen means, i.e. they shall know their
// filters are getting saved"). The Stock screener's Save screen box carries the site's usual (i) (components/Info), which says what a saved screen
// keeps, where it is kept, how to open it again and the plan's limit, each as the page really does it:
//   kept         ScreenerPro's save(): the reader's filters (ranges, size, sectors, industries, indices, rating, the ready-made screens that are on),
//                the sort and the columns; the name search and custom ratios are not part of it
//   where        lib/screens: this browser; signed in, lib/sync mirrors it to the account
//   open again   the Ready-made tab, My screens, Open
//   limit        limitsFor(plan).screens, the same number save() and the server enforce; one name kept twice replaces the older screen
import { Info } from "../Info";
import type { Glossary } from "../../lib/api";

/** The explanation behind the (i): `max` is the plan's number of saved screens, `signedIn` whether it is also kept with the account. */
export function saveScreenTip(max: number, signedIn: boolean): Glossary {
  return {
    key: "ssw-save-screen", label: "Save screen",
    what: "Saves your filters under a name, so you can open them again.",
    lines: [   // task #509 (team, 4 Dec 2026: "too much of information reduce it and also make the headers bold"): four short lines, each with a bold label
      { k: "Saved:", t: "your rules, the ready-made screens that are on, the sort and the columns." },
      { k: "Not saved:", t: "the name search and custom ratios." },
      { k: "Open again:", t: "Ready-made tab, then My screens." },
      { k: "Kept:", t: `${signedIn ? "with your account, on any device" : "in this browser (sign in to keep it on any device)"}; up to ${max} ${max === 1 ? "screen" : "screens"}.` },
    ],
    note: "Needs at least one filter on.",
  };
}

export function SaveScreenInfo({ max, signedIn }: { max: number; signedIn: boolean }) {
  return <Info g={saveScreenTip(max, signedIn)} />;
}

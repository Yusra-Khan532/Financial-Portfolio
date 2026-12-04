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
    what: "Save screen keeps the screen you have built under a name you choose, so your filters are saved and you can open it again later without setting them again.",
    lines: [
      "What is saved: your filters (every rule under Your rules, and the ready-made screens that are on), the sort order and the columns shown.",
      "Not part of it: the name search and custom ratios.",
      signedIn ? "Where: with your account, so it is there on any device you sign in on." : "Where: in this browser only, as you are not signed in.",
      "To open it again: the Ready-made tab beside Your rules, then My screens, then Open.",
      `Your plan keeps up to ${max} saved ${max === 1 ? "screen" : "screens"}. Saving under a name already used replaces that screen.`,
    ],
    note: "Save screen works once at least one filter is on. Tell me when a company joins saves it the same way and also sends a message after each close.",
  };
}

export function SaveScreenInfo({ max, signedIn }: { max: number; signedIn: boolean }) {
  return <Info g={saveScreenTip(max, signedIn)} />;
}

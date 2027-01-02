// Task #407: types for ./golive.js (the landing page's interactive parts, ported from the go-live pack).
export type GoLiveQuote = { price: number | null; changePct: number | null; priceDate: string | null };
export type GoLiveOptions = {
  /** go to a page of the site through the app's router */
  navigate: (to: string) => void;
  /** the site's company list (the header search's index) */
  searchIndex: () => Promise<{ rows: (string | number | null)[][]; sectors?: string[]; sec?: number[]; mc?: number[] }>;
  /** the latest close of one company */
  quote: (symbol: string) => Promise<GoLiveQuote | null>;
  /** task #411: true keeps the plan table at five columns with the combined plan as a separate card under it (/plans); the landing page shows the
   *  combined plan as the table's sixth column */
  combinedCard?: boolean;
  /** task #926: the redesigned landing page and plans view (landing/r926); /plans leaves it out and stays as it was */
  redesign?: boolean;
  /** task #542 (item 15): a signed-in member's start buttons read "Go to dashboard" and go there instead of to sign-up */
  signedIn?: boolean;
  /** task #631 H11: signed in, a plan's Notify me calls this with the plan's key (lib/account notifyPlan) and the button then reads "We'll email you
   *  when Gold opens" ("included": "Already in your plan"; "failed": the link's own page, the account's Plan tab, opens instead) */
  notify?: (plan: string) => Promise<"requested" | "included" | "failed">;
};
/* Task #553: plan prices follow lib/config SHOW_PRICES, the site's one switch (task #436's FL_PRICES_LIVE and the pricesLive option are gone). */
/** Starts the landing page's interactive parts on the markup already on the page; returns the function that removes them. */
export function initGoLive(opts: GoLiveOptions): () => void;

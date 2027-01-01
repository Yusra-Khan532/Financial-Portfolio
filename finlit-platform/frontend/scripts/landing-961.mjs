// Task #961: what the landing page says and shows that the pack of task #926 does not: plain headings in place of slogans (fix 13), no promise that every
// Prism weight is shown (fix 1), and no made-up score or portfolio return (fix 5). Called by port-landing-926.mjs on the page it has just made, so a
// later run keeps them. Each replacement states how often it must be found.
function put(t, from, to, times = 1) {
  const n = t.split(from).length - 1;
  if (n !== times) throw new Error(`task #961: expected ${times} of ${from}, found ${n}`);
  return t.split(from).join(to);
}
/** Fix 1: what the Prism report really shows. */
export const transparency = (t) => put(t, "Every pillar, input and weight shown</mark>, for Prism and Mutual Fund Score", "See the inputs</mark> behind every Prism score, and the four parts behind every Mutual Fund Score");

/** Fix 13: a heading names what the page does. ("Your money deserves an answer you can check" changes with fix 2.) */
export function plainHeadings(t) {
  t = put(t, 'Your research lives in ten places. <em>The answer lives in <span class="rd-none">none.</span></em>', "Research a company <em>without opening ten tabs</em>");
  t = put(t, "Every company and fund, <em>scored and explained.</em>", "Scores for companies and funds, <em>with the reasons</em>");
  t = put(t, "A score you can trust <em>explains itself.</em>", "What goes into <em>a FinLit score</em>");
  t = put(t, "Life gets busy. <em>FinLit watches what you can’t.</em>", "Get told when <em>something you own changes</em>");
  t = put(t, "<h3>Your portfolio, X-rayed</h3>", "<h3>See what your portfolio holds</h3>");
  t = put(t, "From first look to last check, <em>one connected workflow.</em>", "Find a company, understand it, <em>keep watch</em>");
  t = put(t, "{{AREAS}} areas. {{TOOLS_ROUND}} tools. <em>One scoring model underneath.</em>", "All the tools, <em>in {{AREAS_L}} areas</em>");
  return put(t, "Your investment research journey <em>starts here.</em>", "Start with <em>a company you own</em>");
}

export const plainPage = (t) => plainHeadings(transparency(t));
/** Fix 1 again, in the comparison articles: the Mutual Fund Score shows its parts, not their weights. */
export const plainArticles = (t) => put(t, '"Pillars and weights shown"', '"Four parts shown"', 2);

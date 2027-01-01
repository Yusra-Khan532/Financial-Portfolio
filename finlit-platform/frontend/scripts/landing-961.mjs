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

export const plainPage = (t) => transparency(t);
/** Fix 1 again, in the comparison articles: the Mutual Fund Score shows its parts, not their weights. */
export const plainArticles = (t) => put(t, '"Pillars and weights shown"', '"Four parts shown"', 2);

// Task #542 (item 64): the Discover cards' count words, chosen from the number ("1 company", "1 more mentions it"). The number sits in its own node on
// the card (`<div class="n">1<small>company · …`), so the word is picked here rather than written with the number.
export const coWord = (n: number) => (n === 1 ? "company" : "companies");
/** "1 more mentions it", "3 more mention it": the companies that mention a theme without it being their main one. */
export const alsoWords = (n: number) => `${n} more ${n === 1 ? "mentions" : "mention"} it`;

// 25 Dec 2026 (company report, every sentence read): the shareholding pattern names only holders of 1% or more. A holder that was not on the list a year
// ago came as "raised its stake to 4.12% from 0.00%", and one that left it as "cut its stake to 0.00%". Neither is known: below 1% the filing says nothing.
// And one fund written two ways in two filings came as a cut and a rise at once. One helper puts the stored cards into words the filing supports.
import type { InsightCard } from "./ownView";
import { fixCaps, holderName } from "./changeWords";

const RE = /^([\d.]+)%\s*→\s*([\d.]+)%$/;
const nameOf = (c: InsightCard) => c.title.replace(/ (raised|cut) its stake$/i, "").trim();
/** The fund itself, whatever trustee or house name stands before it: "Aditya Birla Sun Life Trustee Private Limited A/C - Aditya Birla Sun Life Large Cap
 *  Fund" and "Aditya Birla Sun Life Mutual Fund - Aditya Birla Sun Life Large Cap Fund" are one holder. */
export const fundKey = (n: string): string => {
  const last = n.split(/\s*-\s*(?=[A-Z][a-z]+ )|A\/C\s*-?\s*/i).filter(Boolean).pop() ?? n;
  return last.toLowerCase().replace(/\b(limited|ltd|private|pvt|company|co|trustee|schemes?|the|fund)\b/g, "").replace(/[^a-z0-9]/g, "");
};
/** "Nippon Life India Trustee Ltd-A/C Nippon India Etf Nifty 50 Bees" → "Nippon India ETF Nifty 50 Bees": the fund, not its trustee. */
export const shortHolder = (n: string): string => {
  const m = n.match(/^.*?\b(?:Trustee|Mutual Fund)\b.*?(?:A\/C\s*-?\s*|-\s*)(.{6,})$/i);
  return holderName(fixCaps((m ? m[1] : n).trim()));
};

export function ownWords(cards: InsightCard[]): InsightCard[] {
  const at = cards.map((c) => (c.id === "H1" ? RE.exec(c.stat ?? "") : null)), key = cards.map((c, i) => (at[i] ? fundKey(nameOf(c)) : ""));
  const gone = new Set<number>(), out: InsightCard[] = [];
  cards.forEach((c, i) => {
    if (gone.has(i)) return;
    if (/^Big quarter for/i.test(c.title)) {   // "Big quarter for indian funds" stood over a fall
      const who = c.title.replace(/^Big quarter for /i, "").replace(/^i/, "I").replace(/^retail$/, "retail investors"), fell = /fell/.test(c.text);
      out.push({ ...c, title: `${who[0].toUpperCase() + who.slice(1)}: big ${fell ? "fall" : "rise"} this quarter`, text: c.text.replace(/^Retail & others/, "Retail and others") });
      return;
    }
    const m = at[i];
    if (!m) { out.push(c); return; }
    let was = Number(m[1]), now = Number(m[2]);
    const twin = was === 0 || now === 0 ? cards.findIndex((_, j) => j > i && !gone.has(j) && at[j] && key[j] === key[i] && (was === 0 ? Number(at[j]![2]) === 0 : Number(at[j]![1]) === 0)) : -1;
    if (twin >= 0) { gone.add(twin); if (was === 0) was = Number(at[twin]![1]); else now = Number(at[twin]![2]); if (Math.abs(now - was) < 0.3) return; }
    const who = shortHolder(nameOf(c)), f = (x: number) => x.toFixed(2) + "%";
    if (was === 0) out.push({ ...c, title: `${who} is new on the list`, stat: `now ${f(now)}`, text: `${who} holds ${f(now)}. It was not among the holders of 1% or more a year ago; a filing does not name smaller holders, so what it held then is not known.` });
    else if (now === 0) out.push({ ...c, title: `${who} is no longer on the list`, stat: `was ${f(was)}`, text: `${who} held ${f(was)} a year ago and is not among the holders of 1% or more now. It may hold less than 1%, or nothing.` });
    else out.push({ ...c, title: `${who} ${now > was ? "raised" : "cut"} its stake`, stat: `${f(was)} → ${f(now)}`, text: `${who} ${now > was ? "raised" : "cut"} its stake to ${f(now)} from ${f(was)} a year ago.` });
  });
  return out;
}

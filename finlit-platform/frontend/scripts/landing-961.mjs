// Task #961: what the landing page says and shows that the pack of task #926 does not: plain headings in place of slogans (fix 13), no promise that every
// Prism weight is shown (fix 1), and no made-up score or portfolio return (fix 5). Called by port-landing-926.mjs on the page it has just made, so a
// later run keeps them. Each replacement states how often it must be found.
function put(t, from, to, times = 1) {
  const n = t.split(from).length - 1;
  if (n !== times) throw new Error(`task #961: expected ${times} of ${from}, found ${n}`);
  return t.split(from).join(to);
}
const between = (t, from, to, make) => {
  const i = t.indexOf(from), j = t.indexOf(to, i + from.length);
  if (i < 0 || j < 0) throw new Error(`task #961: no ${from} … ${to}`);
  return t.slice(0, i) + make(t.slice(i, j)) + t.slice(j);
};

/** Fix 1: what the Prism report really shows. */
export const transparency = (t) => put(t, "Every pillar scored, with its reasons</mark>, for Prism and Mutual Fund Score", "See the inputs</mark> behind every Prism Fundamental score, and the four parts behind every Mutual Fund Score");

/** Fix 13: a heading names what the page does. ("Your money deserves an answer you can check" changes with fix 2.) */
export function plainHeadings(t) {
  t = put(t, 'Your research lives in ten places. <em>The answer lives in <span class="rd-none">none.</span></em>', "Research a company <em>without opening ten tabs</em>");
  t = put(t, "Every company and fund, <em>scored and explained.</em>", "Scores for companies and funds, <em>with the reasons</em>");
  t = put(t, "A score you can trust <em>explains itself.</em>", "What goes into <em>a FinLit score</em>");
  t = put(t, "Life gets busy. <em>FinLit watches what you can’t.</em>", "Get told when <em>something you own changes</em>");
  t = put(t, "<h3>Your portfolio, X-rayed</h3>", "<h3>See what your portfolio holds</h3>");
  t = put(t, "From first look to last check, <em>one connected workflow.</em>", "Find a company, understand it, <em>keep watch</em>");
  t = put(t, "{{AREAS}} areas. {{TOOLS_ROUND}} tools. <em>One scoring model underneath.</em>", "All the tools, <em>in {{AREAS_L}} areas</em>");
  t = put(t, "Your money deserves <em>an answer you can check.</em>", "Answers with <em>the source page beside them</em>");
  return put(t, "Your investment research journey <em>starts here.</em>", "Start with <em>a company you own</em>");
}

/** The FinLit screener's own run of 1 Jan 2027 on the live site: size Large (the 100 largest), ROE 18% or more, debt to equity 0.5 or less, sales growth of
 *  12% a year or more over 5 years. 17 matches; the first 9 by market value. Scores are not shown: these companies' scores are not public. */
export const RUN = { date: "1 Jan 2027", matches: 17, rows: [
  ["Infosys", "Information Technology", "31.0%", "0.00", "12.2%"], ["Bharat Electronics", "Industrials", "24.4%", "0.00", "14.4%"],
  ["Eicher Motors", "Consumer Discretionary", "23.0%", "0.01", "21.8%"], ["Coal India", "Energy", "26.2%", "0.12", "13.3%"],
  ["Solar Industries India", "Commodities", "29.5%", "0.22", "31.4%"], ["Trent", "Consumer Discretionary", "24.4%", "0.06", "50.6%"],
  ["BSE", "Financial Services", "38.8%", "0.00", "57.3%"], ["Bosch", "Consumer Discretionary", "34.6%", "0.00", "15.6%"],
  ["Pidilite Industries", "Commodities", "23.9%", "0.00", "14.9%"]] };
const SHOWN = 6;   // the card has room for six (landing.css hides the rest)
const HOLDS = [["Shares", 39, "₹4,82,350"], ["Mutual funds", 44, "₹5,46,150"], ["ETFs", 17, "₹2,12,000"]];   // the example portfolio, which adds up to ₹12,40,500

/** Fix 5: real rows in the screener cards, and what the example portfolio holds in place of its return and its value chart. */
export function realFigures(t) {
  const row = ([n, s, ...v], k) => `<div class="l9-mstr l9-m4" style="--k:${k}"><span><b>${n}</b><small>${s}</small></span>${v.map((x) => `<em class="l9-rt">${x}</em>`).join("")}</div>`;
  t = between(t, '<div class="l9-mstb">', '<div class="l9-msact">', () => '<div class="l9-mstb"><div class="l9-mstr l9-m4 l9-hd"><span>Company</span><em class="l9-rt">ROE</em><em class="l9-rt">Debt / eq.</em><em class="l9-rt">Sales 5 yr</em></div>'
    + `${RUN.rows.slice(0, SHOWN).map(row).join("")}</div><p class="l9-msnote">Ratios from a real run of the FinLit screener, ${RUN.date}. The first ${SHOWN} of ${RUN.matches} matches, by market value.</p>`);
  t = put(t, "<b>19 matches</b><small>19 Dec 2026 · by market value</small>", `<b>${RUN.matches} matches</b><small>${RUN.date} · by market value</small>`);
  let cards = 0;
  t = t.replace(/<article data-rx="c\d+" data-rg="g7" class="l9-cc cc-scr">[\s\S]*?<\/article>/g, (c) => {
    cards++;
    c = put(c, "19 matches · 19 Dec 2026", `${RUN.matches} matches · ${RUN.date}`).replace(/<i [^>]*class="cc-tag">Sample scores<\/i>/, "");
    c = put(put(put(c, ">Prism</th>", ">ROE</th>"), ">Short</th>", ">Debt / eq.</th>"), ">Long</th>", ">Sales 5 yr</th>");
    return c.replace(/<tr [^>]*><td[\s\S]*?<\/tr>/g, (r) => {
      const name = /<td[^>]*>([^<]*)<\/td>/.exec(r)[1], real = RUN.rows.find((x) => x[0] === name);
      if (!real) throw new Error(`task #961: ${name} is not in the run`);
      let i = 1;
      return r.replace(/<td([^>]*)>([^<]*)<\/td>/g, (td, a) => (i === 1 && td.includes(`>${name}<`) ? td : `<td${a.replace(/ class="[^"]*"/, "").replace(/data-rg="[^"]*"/, 'data-rg="g4"')}>${real[++i]}</td>`));
    });
  });
  if (cards !== 2) throw new Error(`task #961: expected 2 screener cards, found ${cards}`);
  cards = 0;
  const plain = /<div data-rx="c\d+" data-rg="([^"]*)" class="cc-two"><span data-rx="c\d+" data-rg="([^"]*)"><small data-rx="c\d+" data-rg="([^"]*)">Read against/.exec(t);   // the plain tile of the fund card
  if (!plain) throw new Error("task #961: no plain tile to copy the marks of");
  const split = `<div class="cc-split" role="img" aria-label="Example portfolio: ${HOLDS.map(([n, w]) => `${n.toLowerCase().replace("etfs", "ETFs")} ${w}%`).join(", ")}">${HOLDS.map(([, w]) => `<i style="flex:${w}"></i>`).join("")}</div>`
    + `<div data-rg="${plain[1]}" class="cc-two cc-three">${HOLDS.map(([n, w, v]) => `<span data-rg="${plain[2]}"><small data-rg="${plain[3]}">${n} · ${w}%</small><b data-rg="${plain[1]}">${v}</b></span>`).join("")}</div>\n`;
  t = t.replace(/<article data-rx="c\d+" data-rg="g7" class="l9-cc cc-pf">[\s\S]*?<\/article>/g, (c) => {
    cards++;
    c = c.replace(/<span [^>]*class="up">\+21\.6% this year<\/span>/, "");
    const i = c.indexOf("<svg", c.indexOf("₹12,40,500")), j = c.lastIndexOf("<span", c.indexOf('class="cc-go"'));
    return c.slice(0, i) + split + c.slice(j);
  });
  if (cards !== 2) throw new Error(`task #961: expected 2 portfolio cards, found ${cards}`);
  t = put(t, "<b>₹12,40,500</b><em>+21.6% this year</em>", "<b>₹12,40,500</b><em>Example</em>");
  const a = t.indexOf('<div class="l9-mchw"><p class="l9-mchh">Value over the year'), b = t.indexOf("</svg></div>", a) + "</svg></div>".length;
  if (a < 0) throw new Error("task #961: no value chart");
  t = t.slice(0, a) + `<div class="l9-mchw l9-hold"><p class="l9-mchh">What it holds <span>Example data</span></p><ul>${HOLDS.map(([n, w], k) => `<li style="--k:${k}"><span>${n}</span><i><u style="width:${w}%"></u></i><b>${w}%</b></li>`).join("")}</ul></div>` + t.slice(b);
  if (/21\.6%|ample scores|sample values|polyline data-rx="c134"/.test(t)) throw new Error("task #961: a made-up score or a return is left");
  return t;
}
/** Fix 4: the five open Prism reports and the open Sector Pulse table, one click from here. The page's list is the one of 1 Jan 2027; liveScores.ts puts the
 *  server's in its place, so a change of the founders' list shows without a release. */
const OPEN = [["RELIANCE", "Reliance Industries"], ["HDFCBANK", "HDFC Bank"], ["INFY", "Infosys"], ["ITC", "ITC"], ["SUNPHARMA", "Sun Pharma"]];
export function openExamples(t) {
  const i = t.indexOf('href="/prism/RELIANCE">Open FinLit Prism'), j = t.indexOf("</a>", i) + 4;
  if (i < 0) throw new Error("task #961: no Open FinLit Prism link");
  return t.slice(0, j) + `<p class="lp-open961">Open without an account: <span data-open-prism>${OPEN.map(([s, n]) => `<a href="/prism/${s}">${n}</a>`).join(", ")}</span><span data-open-sectors> and <a href="/sectors">today’s Sector Pulse table</a></span>.</p>` + t.slice(j);
}
export const plainPage = (t) => openExamples(realFigures(plainHeadings(transparency(t))));
/** Fix 1 again, in the comparison articles: the Mutual Fund Score shows its parts, not their weights. */
export const plainArticles = (t) => put(t, '"Pillars and reasons shown"', '"Four parts shown"', 2);

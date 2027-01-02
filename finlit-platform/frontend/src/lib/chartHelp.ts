/**
 * Plain-English explanations shown by the "?" next to every chart (components/ChartHelp.tsx).
 * Each entry says what the chart plots, what its two axes mean and in which unit, how to read it and why it is worth a look.
 * Written from what each chart actually draws. Nothing here is advice to buy or sell.
 */
export type ChartHelpEntry = {
  title: string;
  what: string;
  x?: string;
  y?: string;
  read: string;
  why: string;
  /** "How to use it" in place of "How to read it" and "Why it matters" (task #222: 18 News and filings, a list rather than a chart). */
  use?: string;
  /** Task #660 (13-d3): the short form the company report opens with, when the first sentences of `what` and `read` would be too long. */
  short?: string;
};

/** Task #660 (13 Dec v2 pack, row 13-d3: "chart i's are 365 to 900 characters, cut to 300 or fewer"): what the company report's chart i opens with,
 *  its title and this line (what the chart shows and how to read it) at most BRIEF_MAX characters together; the full entry stays one tap away under
 *  "More about this chart". Made from the entry's own words: its `short`, else `what` and the first sentence of `read` (or `use`), else `what` alone. */
export const BRIEF_MAX = 300;
const firstSentence = (s: string) => (/^.*?[.!?](?=\s|$)/.exec(s)?.[0] ?? s).trim();
export function chartBrief(e: ChartHelpEntry): string {
  if (e.short) return e.short;
  const room = BRIEF_MAX - e.title.length - 1, both = `${e.what} ${firstSentence(e.use ?? e.read)}`;
  return both.length <= room ? both : e.what;
}

/** Quarter or financial-year columns, depending on the Quarterly / Annual switch above the trend cards. */
const PERIOD = "Quarter or financial year (April to March), following the Quarterly / Annual switch.";

type TrendArgs = { title: string; what: string; y: string; read?: string; why: string; x?: string };
const trend = ({ title, what, y, read, why, x = PERIOD }: TrendArgs): ChartHelpEntry => ({
  title, what, x, y,
  read: read ?? "Taller columns mean a bigger number. The last column is highlighted as the latest period; point at or tap any column for its exact value.",
  why,
});

export const CHART_HELP: Record<string, ChartHelpEntry> = {
  /* ---------------------------------------------------------------- stock page: price */
  "price-section": {
    title: "Price over time",
    what: "The closing price of the share over the range you pick, with the 50-day and 200-day averages and trading volume as optional extras. Candles draws each bar's open, high, low and close instead of the close alone.",
    x: "Date. Daily closes up to one year, weekly closes for longer ranges. The intraday ranges show Indian time: one bar a minute for 1D, every 5 minutes for 5D and every hour for 1M.",
    y: "Closing share price in rupees (right-hand scale). Bars along the bottom are shares traded, scaled to the busiest day.",
    read: "A line climbing from left to right means the price has risen over the period. The averages smooth out day-to-day noise, so price above them points to an upward trend and below them to a downward one. A candle is green when the price closed at or above where it opened and red when it closed below; its box runs from the open to the close and its thin line from the high to the low. When the range has more bars than the chart has room for, each candle covers a week, a month or a quarter (or 5 to 60 minutes, or a whole session, intraday), and the note under the chart says which.",
    why: "It puts today's price in context against where it has been, which is the starting point for judging whether a move is unusual.",
  },
  "monthly-returns": {
    title: "Monthly returns",
    what: "How much the share price rose or fell in every calendar month, year by year.",
    x: "Month of the year, January to December.",
    y: "Calendar year, one row each. Every cell shows that month's price change in per cent.",
    read: "Green cells are months when the price rose and red cells months when it fell; a stronger colour means a bigger move. Scan a row for one year's story and a column to see how a particular month has usually behaved.",
    why: "It shows how steady or lumpy the returns have been. Past months do not predict future ones, so treat any pattern as background only.",
  },
  drawdown: {
    title: "Distance from the running high",
    what: "How far the price is below the highest price it had reached up to that day.",
    x: "Date, over the price history available for this company.",
    y: "Per cent below the previous peak. 0% means the price is at a new high; -30% means it is 30% under its peak.",
    read: "The line touches 0% whenever the share makes a new high. Deep, long dips show big falls and slow recoveries; short, shallow dips show a share that bounced back quickly.",
    why: "It shows how much an investor would have had to sit through during the bad stretches, which a plain price line hides.",
  },
  volatility: {
    title: "How bumpy the ride is",
    what: "Volatility is the size of the usual daily price swings, restated as a yearly figure. Each point looks at the last 60 trading sessions.",
    x: "Date, over the price history available for this company.",
    y: "Volatility in per cent a year. Higher means the price has been moving up and down by larger amounts.",
    read: "Compare the line with the dashed 'usual' line, which is this company's own median. Above it, the share is currently more restless than normal; below it, calmer.",
    why: "Bigger swings mean a less predictable ride in both directions, so it helps you judge how much movement to expect.",
  },
  "daily-histogram": {
    title: "How big a typical day's move is",
    what: "A count of how many trading sessions ended with each size of daily price change.",
    x: "Daily price change in per cent, from big falls on the left to big rises on the right. Red bars are falls and green bars are rises.",
    y: "Number of trading sessions in that range. Point at or tap a bar to see its count and share of all sessions.",
    read: "Most bars cluster near 0%, so most days are small moves. Long, thin tails on either side are the rare days with large moves.",
    why: "It shows what an ordinary day looks like for this share and how often the extreme days happen.",
  },
  "daily-box": {
    title: "Daily moves by year",
    what: "For each calendar year, the spread of that year's daily price changes, drawn as a box plot.",
    x: "Calendar year.",
    y: "Daily price change in per cent.",
    read: "The box holds the middle half of the year's days and the line inside it is the median day. The thin line shows the normal range and the dots are unusual days. A short box means a calm year; a tall one means a restless year.",
    why: "It shows which years were calm and which were turbulent, so you can see whether today's behaviour is typical for this company.",
  },

  /* ---------------------------------------------------------------- stock page: profit and loss */
  "pl-waterfall": {
    title: "From revenue to net profit",
    what: "A step-by-step walk from the latest year's revenue down to the net profit that belongs to the company's shareholders. Every step adds up: each total is the one before it plus and minus the steps in between.",
    x: "The steps in order, one row each: revenue, operating costs, operating profit, other income, interest, depreciation, any one-offs, profit before tax, tax, minority and other, and net profit. Operating costs are revenue less operating profit; the statement's \"Total expenses\" also holds interest and depreciation, which have their own rows here.",
    y: "Each row's amount in rupees crore, and the same amount for every ₹100 of revenue. Minority and other is the difference between profit after tax and the net profit reported; for a group it is mostly the share of minority shareholders in its subsidiaries and its share of associates' results.",
    read: "Blue rows are totals, green adds to profit and red takes away. Where revenue and operating costs are far larger than the later steps, their bars are cut short (a slanted break) and the scale fits the steps after them; their full amounts are in the ₹ Crore column. The bigger a red bar, the more of the revenue that cost uses up.",
    why: "It shows exactly which costs shrink the profit, rather than just the final number.",
  },
  "pl-margin-split": {
    title: "Where each ₹100 of income goes",
    what: "Each year's income (revenue plus other income) split into what it paid for: operating costs, interest, depreciation, tax, the share of minority shareholders and other items, and the net profit that remains. Every column is ₹100.",
    x: "Financial year (April to March).",
    y: "Rupees out of every ₹100 of income. The part for operating costs is cut short at the top (a slanted break) and the scale below the break shows the smaller parts.",
    read: "The green part at the bottom is the profit kept from every ₹100. A green part that grows from year to year means the business keeps more of each rupee it takes in. Point at a year to read all its parts. Because income includes other income, the profit here is a little lower than the net margin on revenue.",
    why: "It shows whether profits are growing because sales are growing, or because the company is keeping more of each rupee it earns.",
  },
  eps: {
    title: "Earnings per share",
    what: "The company's net profit divided by the number of shares, for each year.",
    x: "Financial year (April to March).",
    y: "Earnings per share in rupees.",
    read: "A rising line means each share is earning more. A flat or falling line means profit per share is stagnating, even if total profit is rising, for example because more shares were issued.",
    why: "It is the profit that belongs to one share, so it is the figure most closely tied to the share price and to the P/E ratio.",
  },
  "yoy-growth": {
    title: "Year-on-year growth by line",
    what: "The percentage change from the previous year for each line of the profit and loss statement.",
    x: "Financial year (April to March), starting from the second year on record.",
    y: "Profit and loss lines: revenue, expenses, operating profit, other income, interest, depreciation, profit before tax, tax, net profit and EPS. Each cell is the change in per cent.",
    read: "Green is growth and red is a decline; a stronger colour means a larger change. For costs such as expenses, interest and tax, green means the cost rose, which is fine if revenue rose faster.",
    why: "It lets you see whether profits are growing faster or slower than sales, and which line is driving the change.",
  },

  /* ---------------------------------------------------------------- stock page: balance sheet */
  "bs-assets": {
    title: "What the company owns",
    what: "The company's total assets for each year, split into plant and equipment, work in progress, investments, inventories, receivables, cash and other assets.",
    x: "Financial year (balance sheet date).",
    y: "Rupees crore. The full height of a column is total assets and each colour is one kind of asset.",
    read: "Watch how the colours change in size. A growing cash and investments slice gives the company room to move; a growing work-in-progress slice means projects that are not earning yet.",
    why: "It shows what the business is made of and where its money has been put to work.",
  },
  "bs-treemap": {
    title: "Assets at a glance",
    what: "The latest year's assets as a set of boxes, one per kind of asset.",
    read: "The bigger the box, the bigger that kind of asset is as a share of the total. Point at or tap a box for its value in rupees crore.",
    why: "It gives a quick picture of what the company holds most of, such as factories, cash or amounts customers owe.",
  },

  /* ---------------------------------------------------------------- stock page: cash flow */
  "cf-bridge": {
    title: "Cash bridge",
    what: "A walk showing how the latest year's three cash streams add up to the overall change in the company's cash.",
    x: "The steps: operations, investing, financing and the net change in cash.",
    y: "Rupees crore for the latest financial year.",
    read: "Green steps add cash and red steps remove it. The final bar is the sum, so a positive result means the company ended the year with more cash than it started.",
    why: "It explains in one view why a company's cash balance went up or down.",
  },

  /* ---------------------------------------------------------------- stock page: ownership */
  "own-donut": {
    title: "Owners today",
    what: "A ring showing the share of the company held by each group of owners in the latest report.",
    read: "Bigger slices are bigger holders. Point at or tap a slice, or a name in the list beside it, to highlight both.",
    why: "It shows who controls the company, which affects how big decisions are made.",
  },
  "own-bought-sold": {
    title: "Whose share went up or down",
    what: "For each group of owners, its share in the earliest quarter on record next to its share in the latest, with the difference spelled out.",
    x: "Share of the company's shares held, in per cent.",
    y: "The owner groups, one row each.",
    read: "A group labelled 'Raised' holds more now than at the start, and one labelled 'Cut' holds less. The numbers are percentage points (pts).",
    why: "It shows whether insiders and institutions have been adding to or cutting their stake over time.",
  },

  /* ---------------------------------------------------------------- stock page: valuation, events, peers */
  "events-timeline": {
    title: "Dividends, bonus and splits",
    what: "A timeline of the company's corporate actions: dividends, bonus shares, stock splits and rights offers.",
    x: "Date of each action.",
    read: "Dots on the line are cash dividends. Larger dots above the line are bonus issues, splits or rights offers. Point at or tap a dot for the details.",
    why: "Regular payouts show a company that shares profit, and bonuses or splits change the number of shares you hold.",
  },

  /* ---------------------------------------------------------------- stock page: sections */
  momentum: {
    title: "Momentum",
    what: "The 14-day relative strength index (RSI) dial, how far the price sits from its 50-day and 200-day averages, and the total return over several holding periods.",
    x: "On the return bars, the total return in per cent (price plus dividends). Bars extend right from the centre line for a gain and left for a loss. The RSI dial runs from 0 to 100.",
    y: "On the return bars, the holding period, such as 1 month or 1 year.",
    read: "RSI below 30 means the price has recently fallen a lot and above 70 means it has risen a lot. Price above its averages points to an upward trend. 'n/a' means the history is too short for that period.",
    why: "It shows whether recent price action has been strong or weak, which helps you understand the trend without predicting it.",
  },
  "news-filings": {   // task #222 (19 Nov pack S1): 18 News and filings, a list, so "How to use it"
    title: "Exchange filings",
    what: "Listed companies must tell the stock exchange about results, dividends, share issues, large orders and other events. These are the company's own filings to NSE, as filed.",
    use: "Pick a group to see only those filings. Open a filing to read the company's document on the NSE website. Routine compliance certificates are hidden until you show them.",
    read: "", why: "",
  },
  "div-dps": {
    title: "Dividend per share",
    what: "The cash dividend paid for each share in every financial year.",
    x: "Financial year (April to March).",
    y: "Dividend in rupees per share. The arrows show the change against the previous year and the dashed line is the average.",
    read: "Columns above the average line are years with a bigger payout than usual. A steady climb means the company has been raising what it pays.",
    why: "It shows how reliable and growing the dividend income has been.",
  },
  payout: {
    title: "Payout ratio over time",
    what: "The share of each year's profit that the company paid out as dividends.",
    x: "Financial year (April to March).",
    y: "Per cent of profit paid as dividends.",
    read: "A high ratio means most profit goes to shareholders. A low one means the company keeps more to grow the business. A ratio near or above 100% means it is paying out about all, or more than, it earns.",
    why: "It shows how much room there is to keep paying and whether the dividend is sustainable.",
  },
  "div-calc": {
    title: "What would it pay you?",
    what: "A calculator that turns the latest declared dividend per share into rupees for the number of shares you enter.",
    x: "The number of shares you own, set by typing or by the slider.",
    y: "Outputs: the rupees you would invest at today's price, the dividends for the latest year (and about a month's worth) and the dividend yield on that money.",
    read: "The dividend yield is the latest dividend per share divided by today's price. It is before tax and based on the last declared dividend only.",
    why: "It makes the dividend concrete. Past dividends do not guarantee future ones.",
  },
  "div-months": {
    title: "When it usually pays",
    what: "The months of the year in which the company has paid dividends in the past, with its most recent payouts.",
    x: "Month of the year, January to December.",
    read: "Highlighted months are ones with at least one past payout. Each payout card shows the amount per share, the type (interim, special or final) and the date.",
    why: "It helps you know when dividend income has usually arrived.",
  },
  segments: {
    title: "Where the revenue comes from",
    what: "The company's latest revenue split by business segment (the bar and tiles), then how that split has changed year by year (the stacked chart and the trends table).",
    x: "Top: each segment's share of the sum of segment revenues, in per cent. Chart: the financial year (April to March), every year shown. Switch between rupees crore (L means lakh crore) and share of revenue.",
    y: "Segments, largest first. In the chart each colour is one segment, the same colour in the tiles, the chart and the table.",
    read: "A wide slice means a big part of revenue. In the trends table, the arrow shows whether a segment's share rose or fell in percentage points since its first comparable year, and 'growth a year' is its compound yearly revenue growth over the same years (three or more needed). Companies sometimes reorganise their segments, so a flag warns when years may not be comparable.",
    why: "Revenue spread across several segments tends to be less risky than revenue from just one, and the history shows which parts of the business are growing or shrinking. The shares are of the sum of segment revenues, which can differ from reported revenue. Information only, not advice.",
  },
  "profit-ratios": {
    title: "Profitability ratios",
    what: "Margins, tax rate and returns for the last eight years, such as gross margin, net margin, return on equity and return on capital.",
    x: "Financial year (April to March).",
    y: "Each ratio in per cent. Margins are profit per ₹100 of sales; returns are profit per ₹100 of money put into the business.",
    read: "The table colours each year against that row's own median, and a dot marks unusual years. Switch to trend lines to compare ratios, or to 'Then vs now' to compare two years.",
    why: "Rising margins and returns show a business that earns more from what it has, while falling ones can be an early warning.",
  },
  "dupont": {
    title: "DuPont analysis",
    what: "Splits return on equity into three parts: how much profit each ₹100 of sales leaves (net margin), how many rupees of sales each rupee of assets produces (asset turnover), and how many rupees of assets each rupee of shareholders' money supports (equity multiplier).",
    x: "Financial year (April to March).",
    y: "Net margin in per cent, turnover and equity multiplier as multiples ('×'), and the resulting return on equity in per cent.",
    read: "The three parts multiply to the return on equity. Compare the first and last year: the tiles show which part moved and how much of the change it explains. A flag marks a year whose profit includes one-off or discontinued-operations profit.",
    why: "The same return on equity can come from strong margins, from efficient use of assets, or from leverage. Knowing which one tells you how durable it is.",
  },
  "ratio-trend": {
    title: "Historical trend of margins and returns",
    what: "One small line chart each for gross margin, operating margin, net margin, return on equity and return on capital over the years.",
    x: "Financial year (April to March), oldest on the left.",
    y: "Per cent. The big number is the latest value and the chip shows its change in percentage points.",
    read: "A line sloping up means the ratio has improved. Low, Avg and High underneath give the range over the period.",
    why: "A single year can mislead, while the trend shows whether the business is getting better or worse at making money.",
  },
  "ratio-history": {
    title: "Ratio history",
    what: "A table of every ratio the company reports, year by year, with the latest change and a small trend line.",
    x: "Financial year (April to March), oldest on the left.",
    y: "Ratios, one per row, in their own units (per cent, times or rupees).",
    read: "Green cells mark the best years for that ratio and red cells the weakest, where 'better' is clear. Cells stay uncoloured when better depends on the business.",
    why: "It lets you spot improving and worsening ratios together, instead of checking one at a time.",
  },
  "valuation-history": {
    title: "Valuation history",
    what: "How much investors have paid for the company over the years, measured as P/E (price to earnings), P/B (price to book) or P/S (price to sales).",
    x: "Period, year by year.",
    y: "The multiple in times (×): rupees paid for each rupee of profit, book value or sales.",
    read: "The dashed line is the average over the years shown. A line above it means investors are paying more than usual and below it, less.",
    why: "It helps you see whether today's price is rich or modest compared with the company's own past.",
  },
  "quarter-table": {
    title: "Profit and loss for the quarter",
    what: "The latest quarter's revenue, costs and profit side by side with the previous quarter and the same quarter a year ago.",
    x: "Three columns: the latest quarter, the last quarter and the year-ago quarter.",
    y: "Profit and loss lines in rupees crore (EPS in rupees per share).",
    read: "Under each latest figure, green or red tags show the change against the last quarter and against a year earlier. The year-ago comparison is fairer for seasonal businesses.",
    why: "Quarterly results are the freshest evidence of how the business is doing.",
  },

  "trend-total_income": trend({ title: "Total income trend", what: "Revenue and other income together, for each period. Shown where our second source gives only this total.", y: "Rupees crore.", why: "It is not the same as revenue, so the two are never compared with each other." }),
  "trend-revenue": trend({ title: "Revenue trend", what: "Total sales for each period.", y: "Rupees crore.", why: "Growing revenue is the starting point for growing profit." }),
  "trend-operating_profit": trend({ title: "Operating profit trend", what: "Profit from the core business before interest, tax and other income, for each period.", y: "Rupees crore.", why: "It shows how well the main business earns, before financing and tax effects." }),
  "trend-fcf": trend({ title: "Free cash flow trend", what: "Cash from operations minus capital spending, for each year.", x: "Financial year (annual only).", y: "Rupees crore.", why: "It is the cash left for dividends, debt repayment or buybacks." }),
  "trend-net_profit": trend({ title: "Net profit trend", what: "The final profit left for shareholders after all costs and tax, for each period.", y: "Rupees crore.", why: "It is the bottom line that earnings per share and the P/E ratio are built on." }),
  "trend-eps": trend({ title: "Earnings per share trend", what: "Net profit divided by the number of shares, for each period.", y: "Rupees per share.", why: "It is the profit that belongs to a single share." }),
  "trend-cashdebt": trend({ title: "Cash and borrowings", what: "The company's cash next to its borrowings at the end of each year.", x: "Financial year (annual only).", y: "Rupees crore.", read: "Taller cash columns than borrowings columns means the company holds more cash than it owes. Point at or tap a column for exact values.", why: "It shows how comfortable the company's debt position is." }),
  "trend-cfo": trend({ title: "Cash from operations", what: "Cash generated by running the business, for each year.", x: "Financial year (annual only).", y: "Rupees crore.", why: "A business that steadily produces cash from operations can fund itself." }),
  "trend-opm": trend({ title: "Operating margin trend", what: "Operating profit as a share of revenue.", y: "Per cent of revenue.", read: "Taller columns mean more profit is kept from each ₹100 of sales before interest and tax.", why: "It shows the pricing power and cost control of the core business." }),
  "trend-npm": trend({ title: "Net margin trend", what: "Net profit as a share of revenue.", y: "Per cent of revenue.", read: "Taller columns mean more profit is left from each ₹100 of sales after all costs and tax.", why: "It is the bottom-line version of margin and the most complete measure of profitability." }),
  "trend-capex": trend({ title: "Capital spending", what: "Money spent on factories, equipment and other long-term assets, for each year.", x: "Financial year (annual only).", y: "Rupees crore, shown as positive amounts.", why: "It shows how much the company is investing to grow or maintain the business." }),
  "trend-roe": trend({ title: "Return on equity and capital", what: "Return on equity (ROE) and return on capital employed (ROCE) side by side for each year.", x: "Financial year (annual only).", y: "Per cent. Profit earned each year for every ₹100 of shareholders' money (ROE) or of all capital used (ROCE).", read: "Taller columns mean the business earns more from the money put into it.", why: "High and steady returns suggest a business that uses money well." }),
  "trend-int": trend({ title: "Interest and depreciation", what: "Interest paid on borrowings next to depreciation for each year.", x: "Financial year (annual only).", y: "Rupees crore.", why: "Both are costs that reduce profit; rising interest points to more debt." }),
  "trend-tax": trend({ title: "Tax paid on profit", what: "The tax charged on the company's profit for each year.", x: "Financial year (annual only).", y: "Rupees crore.", why: "It shows how much of the profit goes to the government." }),
  "trend-dps": trend({ title: "Dividend per share trend", what: "The cash dividend paid per share in each financial year.", x: "Financial year (annual only).", y: "Rupees per share.", why: "It shows how reliable and growing the dividend has been." }),
  "trend-paid": trend({ title: "Dividends paid out", what: "The total cash the company paid out as dividends each year.", x: "Financial year (annual only).", y: "Rupees crore.", why: "It shows how much cash was returned to shareholders." }),
  "trend-payout": trend({ title: "Share of profit paid out", what: "The dividend payout ratio: the share of profit paid out as dividends.", x: "Financial year (annual only).", y: "Per cent of profit.", read: "Taller columns mean more of the profit is handed to shareholders and less is kept in the business.", why: "It shows whether the dividend is affordable and how much is kept for growth." }),

  /* ---------------------------------------------------------------- stock page: hero score */
  /* ---------------------------------------------------------------- compare */
  "cmp-fundamentals": {
    title: "Eight measures against every company",
    what: "A radar chart of eight measures for each selected company: ROE, ROCE, margin, sales growth, profit growth, low debt, low P/E and dividend.",
    x: "The eight spokes are the measures.",
    y: "Distance from the centre is the percentage of all companies the company beats on that measure, from 0 to 100. Further out is better.",
    read: "A point further out means the company beats more of the others on that measure. 'Low debt' and 'Low P/E' reward lower debt and a lower P/E. The table under the chart gives each real value.",
    why: "It shows the kind of company at a glance: strong on returns, on growth, on safety or on value.",
  },

  /* ---------------------------------------------------------------- markets */
  "idx-tiles": {
    title: "Key indices today",
    what: "A tile for each key market index showing its latest level, today's change and, where available, its P/E.",
    read: "Green tiles are indices that rose today and red tiles are ones that fell; a stronger colour means a bigger move. On the index prices tab the colours are reversed for the volatility index (India VIX), because a rising VIX is not good news.",
    why: "It gives a quick read on how the broad market and its main sectors are doing today.",
  },
  "idx-valuation": {
    title: "Index valuation against its own history",
    what: "How an index's P/E, P/B or dividend yield has changed over the last 1, 3 or 5 years you pick, against its own median.",
    x: "Date, daily over the chosen period.",
    y: "The chosen measure. P/E and P/B are in times (×) and dividend yield is in per cent.",
    read: "The dashed line is the median and the faint lines mark the usual range of one standard deviation either side. Above the range means unusually dear; below means unusually cheap (for dividend yield it is the other way round).",
    why: "It shows whether the market is priced high or low compared with its own past, which is useful context for how much risk is being taken.",
  },
  "idx-pe-history": {
    title: "Index P/E over time",
    what: "The price to earnings ratio of the selected index over the chosen dates.",
    x: "Date, across the chosen period.",
    y: "P/E in times (×): rupees paid for each rupee of the index companies' yearly profit.",
    read: "The dashed line is the average over the period. A line above it means the index is dearer than it has been in this period.",
    why: "It shows whether the market is expensive or cheap relative to recent history.",
  },
  "commodity-trend": {
    title: "Commodity or core industry trend",
    what: "The monthly index level for the selected commodity or core industry series.",
    x: "Month, oldest to latest.",
    y: "Index level, not a price in rupees.",
    read: "A rising line means output or prices measured by the index have gone up. Compare the latest value with the month before in the cards above.",
    why: "Commodity and core industry data show demand across the economy, which affects many companies.",
  },

  /* ---------------------------------------------------------------- fundamentals page and premium report */
  "fund-statement": {
    title: "Charting a statement line",
    what: "A bar chart of the statement line you select in the table below it.",
    x: "Reporting period, oldest to latest.",
    y: "Value of the selected line, in the unit shown beside the chart (for example rupees crore).",
    read: "Click any row in the table and the chart switches to it. The last bar is highlighted as the latest period.",
    why: "Seeing one line over time shows trends that a table of numbers hides.",
  },
  "fund-growth": {
    title: "Revenue and net profit",
    what: "Two bar charts side by side: revenue and net profit for each reporting period.",
    x: "Reporting period, oldest to latest.",
    y: "Value in the unit shown (for example rupees crore).",
    read: "If profit grows faster than revenue, the business is becoming more profitable. The note gives revenue's average yearly growth.",
    why: "Growth in both sales and profit is the basis for a business becoming more valuable.",
  },
  "fund-margin": {
    title: "Net margin",
    what: "Net profit as a share of revenue for each reporting period.",
    x: "Reporting period, oldest to latest.",
    y: "Per cent of revenue, which is profit kept from each ₹100 of sales.",
    read: "A rising line means a bigger share of each sale becomes profit; a falling line means costs are catching up.",
    why: "It shows whether growth is profitable.",
  },
  "fund-own-donut": {
    title: "Who owns the company",
    what: "The latest split of the company's shares between groups of owners.",
    read: "Bigger slices are bigger holders. The figure in the middle is the largest group's share.",
    why: "It shows who controls the company and who else has a say.",
  },
  "fund-own-trend": {
    title: "How ownership has moved",
    what: "A stacked area chart showing how the groups of owners' shares have changed over time.",
    x: "Reporting quarter, oldest to latest.",
    y: "Per cent of all shares. The coloured bands always add up to 100%.",
    read: "A band that gets thicker means that group owns more of the company; a thinner band means it owns less.",
    why: "It shows long-term shifts, such as institutions buying in or the founders selling out.",
  },
  "report-spark": {
    title: "Price over the last 12 months",
    what: "A small line of the share's closing price over the past year.",
    x: "Date, over the past 12 months.",
    y: "Closing price in rupees (scale not shown).",
    read: "Green means the price ended the year higher than it began and red means lower. The shape shows the ups and downs along the way.",
    why: "It gives a quick sense of the recent trend before reading the numbers.",
  },
  "report-pillars": {
    title: "The parts of Prism Fundamental",
    what: "A bar for each of the four parts of Prism Fundamental, showing its score out of 100.",
    x: "Score from 0 to 100.",
    y: "The parts: Growth & Profitability, Valuation, Quality and Safety index.",
    read: "A fuller bar is a stronger part; higher is better for all four (a high Safety index means lower risk).",
    why: "It shows which parts lift Prism Fundamental and which weigh on it.",
  },

  /* ---------------------------------------------------------------- dashboard and watchlist */
  "dash-snapshot": {
    title: "Market snapshot",
    what: "How many listed companies rose and fell today, the biggest gainers and decliners, and how each sector moved on average.",
    x: "In the breadth bar, the split between rising, flat and falling companies. Each sector tile is one sector.",
    y: "Sector tiles show the average change in per cent today; a stronger colour means a bigger move.",
    read: "A mostly green breadth bar means most stocks rose. Green sector tiles rose on average and red ones fell.",
    why: "It shows whether a move is broad or limited to a few names.",
  },
  "dash-results": {
    title: "Latest quarter results",
    what: "For each stock you follow, its newest quarter's revenue and net profit with the change against a year ago (YoY) and against the previous quarter (QoQ), plus a mini chart of net profit.",
    x: "Quarter, for the last six quarters in the mini chart.",
    y: "Net profit in rupees crore in the mini chart. Revenue and net profit figures above it are in rupees crore too.",
    read: "Green changes mean growth and red means a fall. The last column of the mini chart is the latest quarter.",
    why: "It shows at a glance whether the companies you follow are growing.",
  },
  "dash-movers": {
    title: "Watchlist movers",
    what: "The stocks in your watchlists that moved the most today.",
    x: "Today's price change in per cent. Bars extend right for a rise and left for a fall from the centre.",
    y: "The stocks, biggest move first.",
    read: "A longer bar is a bigger move; the colour shows its direction.",
    why: "It points you to the stocks that need a look today.",
  },
  "dash-second": {
    title: "Worth a second look",
    what: "Companies from your watchlist with a Strong or Healthy Prism Fundamental score (65 or more) whose Prism Valuation part is 65 or more: the share price against earnings, book value and the company's own history.",
    read: "Each row shows the company, its Prism Fundamental band, its Prism Fundamental score and its Valuation part, highest Valuation part first. Open it to see the full picture.",
    why: "It points to companies worth a closer look; it describes the scores and is not a recommendation.",
  },
  "dash-buckets": {
    title: "Watchlist by band",
    what: "A bar showing how your followed stocks split across the Prism Fundamental bands: Strong (80 or more), Healthy (65 to 79), Average (50 to 64) and Weak (below 50).",
    read: "Each coloured block's width is the number of your stocks in that band; the list underneath gives the counts.",
    why: "It shows how your list is balanced between stronger and weaker companies.",
  },
  "wl-concentration": {
    title: "Where your list is concentrated",
    what: "How your watchlist's stocks are spread across industries.",
    x: "A single band split into one block per industry, in proportion to the number of stocks in each.",
    read: "A wide block means many of your stocks are in that industry. A note says if half or more are in one industry.",
    why: "Stocks in one industry tend to rise and fall together, so concentration means less diversification.",
  },
  "wl-second": {
    title: "Worth a second look",
    what: "Stocks on your list that have a flag: a weak FinLit band, a weak balance sheet, a fall of 10% or more in a month, a P/E of 60 or more, or a price within 5% of your target.",
    read: "Each row names the stock and the reasons it was flagged, separated by dots.",
    why: "It points you to the stocks that need checking, but is not a reason to buy or sell.",
  },

  /* ---------------------------------------------------------------- IPO, results, portfolio, screeners */
  "ipo-gmp": {
    title: "What GMP said vs what actually listed",
    what: "Every listed IPO with a grey market premium (GMP) on record: the last GMP InvestorGain recorded before listing, against the price the share listed at. Both are a percent of the issue price.",
    x: "What the GMP said: the last GMP before listing, as a percent of the issue price.",
    y: "The listing price against the issue price, in percent.",
    read: "By GMP range (the first view): one row per range of what the GMP said, with the share of issues that listed lower than the GMP (orange), within 5 points of it (grey) or higher (teal), and those that opened at the +90% cap. Every issue: a dot on the dashed line listed exactly where the GMP said; the shaded band is within 5 points; a bigger dot is a bigger issue; hollow dots lie outside the view, drawn at the edge. These colours say how the listing compared with the GMP, not gain or loss.",
    why: "It shows how closely the grey market's last price has matched listings in the past, range by range. GMP is unofficial, and the past says nothing certain about the next listing. NSE and BSE cap an SME issue's opening price at +90% of the issue price.",
  },

  "ipo-timeline": {
    title: "IPO timeline",
    what: "A timeline of about seven weeks showing when each IPO's application window is open. It starts ten days before today.",
    x: "Date, with a marker for today.",
    y: "One row per issue, up to eight.",
    read: "A bar is the period in which you can apply. Its colour shows the status: open, upcoming, closed or listed.",
    why: "It shows at a glance which issues are open now and which are coming up, so you do not miss a window.",
  },
  "pulse-map": { title: "Industry map", what: "Every NSE industry with a reading as one dot: how many of every 100 of its stocks are rising, against how far the industry is below its 1-year high.", x: "Stocks rising, of every 100 in the industry.", y: "How far the industry is below its 1-year high; the top line is at the high.", why: "To see at a glance which industries are broadly rising and which are still far from their highs.", read: "Dots to the right have more stocks rising; dots near the top are close to their 1-year high. The colour is the state today. It describes the market, it is not advice." },
  "pulse-year": { title: "A year of an industry", what: "How many of every 100 stocks in the industry were rising on each trading day of the last year, with its state each day.", x: "Trading days, oldest on the left.", y: "Stocks rising, of every 100.", why: "To see how often the industry was below trend, how long its bounces lasted and where it stands at the latest close.", read: "Green band: almost all rising; red band: almost all falling; the dashed line is half. The strip under the line is the state each day and the numbers mark the moments told below the chart. It describes what happened, it is not advice." },
  "pulse-mood": { title: "The market's mood, day by day", what: "How many NSE industries were in each state on each trading day of the last six months.", x: "Trading days, oldest on the left.", y: "The share of industries, stacked by state.", read: "A wide band of one colour means many industries were in the same state at once. Below trend means most of an industry's stocks have fallen, Bouncing back means most turned up together, Rising together means most are moving up together.", why: "It shows whether the market is moving as a whole or industry by industry." },
  "pulse-strip": { title: "Six months of every industry", what: "Each industry's state on every trading day of the last six months, one strip per industry.", x: "Trading days, oldest on the left.", y: "One strip for each industry.", read: "Each coloured block is the state on that day. A change of colour is a change of state.", why: "It shows how long an industry has stayed in a state and which ones changed lately." },
  "rotation-ahead": { title: "Who is ahead, and which way they are moving", what: "How far each industry's return is ahead of or behind the average industry, over six months and over the last month.", x: "Percentage points against the average industry; the centre line is the average.", y: "Industries, the furthest ahead over six months first.", read: "A filled dot is the six-month figure and a ring is the last month. A ring on the other side of the line from the dot, marked ↺, means the direction changed last month.", why: "It shows whether an industry's lead or lag is holding or turning." },
  "rotation-ranks": { title: "Six months of ranks", what: "Each industry's rank among all the industries at every weekly close of the last 26 weeks.", x: "Weeks, oldest on the left.", y: "Rank: 1 at the top.", read: "A line falling towards the top is an industry moving up the ranking; a line rising is one moving down.", why: "It shows which ranks have lasted and which are recent." },
  "results-calendar": {
    title: "Results calendar",
    what: "A month calendar showing the days on which companies hold board meetings to announce quarterly results.",
    x: "Day of the week, Monday to Sunday.",
    y: "Weeks of the month. Each day lists the companies reporting.",
    read: "A day with names has results due. Click it to see the companies and a link to the filing once it is out.",
    why: "Share prices often move on results, so knowing the dates helps you plan.",
  },
  "pf-cumulative": {
    title: "Cumulative realised P&L",
    what: "The running total of profit and loss from trades that have been closed, before the effect of anything unsold.",
    x: "Date of each closed trade.",
    y: "Total gross profit or loss so far in rupees.",
    read: "A line climbing from left to right means gains are adding up. Dips are periods of net losses. The gold dot marks the latest total.",
    why: "It shows the path taken to the result, not just the final figure.",
  },
  "pf-monthly": {
    title: "Monthly realised P&L",
    what: "The profit or loss booked from closed trades in each month.",
    x: "Rupees of realised profit or loss. Longer bars mean bigger amounts.",
    y: "Month, one row each.",
    read: "Green bars are profitable months and red bars are loss-making months, all scaled to the largest month.",
    why: "It shows whether results came steadily or from a few big months.",
  },
  "pf-contrib": {
    title: "Top contributors",
    what: "The profit or loss that each stock added to the total.",
    x: "Rupees of realised profit or loss. Longer bars mean bigger amounts.",
    y: "The stocks, one row each.",
    read: "Green bars made money and red bars lost money.",
    why: "It shows whether a few stocks drove the result or the gains were spread out.",
  },
  "pf-outcomes": {
    title: "Trade outcomes",
    what: "How many closed trades ended in each outcome, such as a win or a loss.",
    x: "Number of trades. Longer bars mean more trades.",
    y: "Outcome, one row each.",
    read: "Compare the bar lengths to see how often trades won against lost. This shows how often, not how much.",
    why: "Win rate alone does not decide success, but it is part of the picture.",
  },
  "pf-holding": {
    title: "Holding period",
    what: "How many trades were held for each length of time.",
    x: "Number of trades. Longer bars mean more trades.",
    y: "Holding period bucket, from very short to long.",
    read: "A long bar for short periods means mostly quick trades and a long bar for long periods means mostly patient holding.",
    why: "It shows the trading style behind the results.",
  },
  "pf-charges": {
    title: "Charges breakdown",
    what: "The brokerage, taxes and other charges paid, listed by type.",
    y: "Each tile is one charge, in rupees.",
    read: "Compare the tiles to see which charge costs the most. The total is shown in the heading.",
    why: "Charges reduce profit on every trade, so they explain the gap between gross and net results.",
  },
  "screener-range": {
    title: "Spread of this measure",
    what: "A histogram of how this measure is spread across all the companies that report it, with sliders to set the range you want.",
    x: "The value of the measure in its own unit, from the lowest to the highest reported.",
    y: "Number of companies in each slice. Taller bars mean more companies.",
    read: "Bars inside your chosen range are highlighted. 'Most companies' underneath gives the range where the middle 80% of companies sit.",
    why: "It shows how common or rare a value is before you filter, so you do not set a range that is too tight.",
  },
  "screener-avg": {
    title: "Spread of the 3Y, 5Y or 7Y average",
    what: "A histogram of how the average of this measure over the last 3, 5 or 7 years is spread across the companies that report it.",
    x: "The average value of the measure in its own unit, across the period you select (Now, 3Y, 5Y or 7Y).",
    y: "Number of companies in each slice. Taller bars mean more companies.",
    read: "Switch between Now, 3Y, 5Y and 7Y to compare. Highlighted bars are inside your range.",
    why: "A longer average smooths out one-off years, so it picks companies with lasting characteristics.",
  },
  "score-filter": {
    title: "Pillar score bands",
    what: "Buttons that filter the screener by each part's rating word (Watch, Mixed, Healthy, Strong).",
    x: "The three score bands for each pillar: quality, growth, profitability and balance sheet.",
    y: "The four pillars, one row each.",
    read: "Select a band on one or more rows to keep only companies whose score sits there. 'Strong on all four' picks 78 or above on every pillar.",
    why: "It lets you find companies strong in the areas you care about.",
  },
  "score-table": {
    title: "Score columns",
    what: "The results table with a colour-coded score for each company's Business, pillar, Technical and overall score.",
    x: "The score columns, from Business to Overall.",
    y: "Companies, one row each. Scores run from 0 to 100.",
    read: "Higher numbers are better. Select a column heading to sort by it.",
    why: "It shows where each company is strong or weak, and a score screen narrows a long list.",
  },
  "profit-reality": {
    title: "Profit Reality Check",
    what: "Tests whether reported profit is real, repeatable and backed by cash. It sets reported profit beside a normalized profit (without discontinued operations, exceptional items and unusually high other income), operating cash flow, and the growth of receivables and inventory against sales.",
    x: "Financial year (April to March), up to eight years.",
    y: "Rupees crore for profit and cash flow, per cent for cash conversion, one-off shares and growth.",
    read: "Paired bars compare reported and normalized profit: a big gap means part of the profit may not repeat. Cash conversion is operating cash flow divided by net profit; below 80% marks a gap year. A flag marks one-offs at 15% or more of profit, and receivables or inventory growing 10 or more points faster than revenue.",
    why: "Profit is an accounting opinion; cash is what arrives. When profit jumps from a one-off gain, or keeps running ahead of cash, the headline number may overstate what the business earns year after year.",

    short: "Sets reported profit beside profit without one-off items and beside operating cash flow, year by year. A big gap between the paired bars means part of the profit may not repeat; a flag marks a year worth a closer look.",
  },
  "revenue-cash": {
    title: "Earnings & cash quality: revenue turning into cash",
    what: "Shows how much of a company's sales arrived as operating cash. The headline is operating cash flow divided by revenue (the OCF margin) for the latest financial year, and the chart sets it beside revenue growth for the last five years.",
    x: "Financial year (April to March), the last five. A missing year is left as a gap, never drawn as zero.",
    y: "Per cent. The line at 0% is the zero line: an OCF margin below it means operating cash flow was negative.",
    read: "The solid gold line is the OCF margin and the dashed line is revenue growth. Revenue climbing while the OCF margin sits near or under zero means sales are not turning into cash yet. Warnings below the chart come from fixed rules on the company's own statements, and each shows the numbers behind it.",
    why: "Sales are only a promise of cash until customers pay. This view shows whether growth is arriving as cash or sitting in receivables and inventory, which is a question to look into, not a verdict.",
  },
  "qr-table": {
    title: "Quarter results table",
    what: "Every company's results for one quarter, grouped by the day it declared, the most recent day first. Each row gives revenue, operating profit, net profit, margins and EPS, with growth against the same quarter last year (YoY) and the quarter before (QoQ).",
    x: "The measures, left to right: revenue, operating profit and its margin (OPM), net profit and its margin (NPM), then EPS.",
    y: "Companies, one row each, under the day they declared. Amounts are in rupees crore; EPS is in rupees per share.",
    read: "Green is growth and red is a fall. A blank growth figure means last year's quarter was a loss, so a percentage would mislead. A company whose date has passed but whose report has not been refreshed yet shows the date and a note, never last quarter's figures.",
    why: "Results are when a business shows its progress. Seeing the whole market's quarter in one place shows who is growing, whose margins are moving, and how the season is going.",
  },
  "qr-verdict": {
    title: "Verdict against its industry",
    what: "How the company's quarter compares with similar companies: its revenue growth, profit growth and margin change on a year ago, each set against the typical company of the same NSE industry this quarter.",
    x: "Three checks: Rev, Profit and Margin. ▲ better than typical, ● close to typical, ▼ worse than typical, ✕ a loss.",
    y: "One verdict per company: Strong (better on most checks), Good (better on balance), In line, Weak (worse on balance), Poor (worse on most checks), or Loss.",
    read: "Company size does not change the yardstick: a small company is compared with the same typical company as a large one. Use the size filter to compare like with like. A company with too few figures has no verdict.",
    why: "A 20% rise in profit means one thing in an industry where the typical company grew 40% and another where it fell. The verdict puts each result in that context. It describes the quarter, not the shares.",
  },
  "qr-scoreboard": {
    title: "Results scoreboard",
    what: "A summary of the quarter so far: how many companies have declared and how many are still due, the middle growth in revenue and profit, and the share of companies whose profit and net margin rose.",
    x: "Each tile is one measure.",
    y: "Per cent against the same quarter last year, except the first tile which counts companies.",
    read: "Medians are the middle company, so a few huge jumps do not distort them. Only companies with figures loaded are counted, and the line under the tiles says how many that is. The tiles follow your filters.",
    why: "It tells you whether a quarter is strong or weak overall, so one company's result can be read against its peers.",
  },
  "qr-gap": {
    title: "Profit and sales moved apart",
    what: "A red flag on a company whose net profit growth and revenue growth, each against the same quarter last year, differ by 15 percentage points or more.",
    x: "Not a chart. The gap is the difference between the two growth rates, in percentage points.",
    y: "Not a chart. Sales up 37% with profit down 36% is a gap of 73 points.",
    read: "A big gap can come from costs, a one-off gain or loss, tax, or a change in how the business earns. It is a prompt to open the company report, not a verdict. You can set an alert to be told when a company you follow shows it.",
    why: "Sales and profit usually move in the same direction. When they do not, the headline number may be hiding something worth understanding.",
  },

  /* ---------------------------------------------------------------- Sector Pulse: the table's columns (task #86) */
  "sx-col-state": {
    title: "Cycle state",
    what: "Where the industry is in its cycle, in one phrase, from how many of its counted stocks are above their 9, 20 and 50-day averages and how that has moved.",
    read: "The usual order is Below trend, then Bouncing back (after a deep fall when almost every stock had kept falling to the end), then Rising together, then Losing steam. No clear signal means none of these fit today.",
    why: "It is the industry's reading in a word. It describes price data only.",
  },
  "sx-col-bars": {
    title: "Above the 9, 20 and 50-day average",
    what: "The share of the group's counted stocks whose latest close is above their 9-day (short-term), 20-day (medium) and 50-day (longer) average.",
    read: "A longer bar means more of the stocks are above that average. Purple is the 9-day, blue the 20-day and orange the 50-day average, the same on every Sector Pulse chart. The figure at the right end of each bar is that share.",
    why: "It shows whether a move is shared by most stocks or by only a few.",
  },
  "sx-col-index": {
    title: "Index vs 52-week high",
    what: "How far the group's index (its counted stocks averaged with equal weight) is from its highest level in the past 52 weeks.",
    read: "−10.1% means the index is 10.1% below that high. 0% means it is at the high.",
    why: "It puts the size of a fall, or of a recovery from it, into one number.",
  },
  "sx-col-thrust": {
    title: "Last bounce",
    what: "The latest session on which most of the group's stocks turned up together after a fall.",
    read: "After a deep fall (CAP) means almost every stock had kept falling to the end of that fall; a plain bounce means a smaller one. “1 session ago” counts trading sessions, the days the market was open, so a weekend or a holiday does not count.",
    why: "It shows how recent the last turn was, and how deep the fall before it had been.",
  },
  "sx-col-flags": {
    title: "Leader flags",
    what: "Stocks that closed at a 52-week high while their industry is still well below its own high.",
    read: "A full flag means the industry is further down, an early flag less far. The number is how many stocks in the group carry a flag today. Leader flags are part of every paid plan.",
    why: "They show stocks holding up inside a weak group. About the share price only.",
  },
  "sx-col-corner": {
    title: "Corner",
    what: "Where the group sits on Sector Rotation: ahead of or behind the market, and gaining or slowing. The small square in the badge marks the corner.",
    read: "The top row is gaining, the bottom row slowing; the left is behind the market, the right ahead of it. Select the badge to open Sector Rotation on that corner.",
    why: "It shows the group's strength against the market and which way it is moving.",
  },
  "sx-col-rotation": {
    title: "Rotation rank",
    what: "The group's place in this week's Sector Rotation ranking, 1 being the strongest, and how many places it moved in the past week.",
    read: "▲3 means up three places and ▼3 down three. A dash means no change. New means its first ranked week.",
    why: "It orders the groups by strength and shows which are climbing or falling.",
  },
};

export const CHART_HELP_IDS = Object.keys(CHART_HELP);

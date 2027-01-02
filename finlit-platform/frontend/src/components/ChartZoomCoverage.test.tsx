// @vitest-environment jsdom
// Every chart in the platform either has the shared enlarge arrow (components/ChartZoom.tsx), has its own, or is exempt with a reason.
// The scan fails when a file that draws a chart is on none of the three lists, so a new chart cannot ship without a decision.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LineChart } from "../charts/LineChart";
import { MiniBars } from "../charts/MiniBars";
import { Radar } from "../charts/Radar";
import { Waterfall } from "../charts/Waterfall";
import { RoeLines } from "../charts/RoeLines";
import { Radar as FundRadar } from "../mf/Radar";

const SRC = join(process.cwd(), "src") + "/";

/** Files whose charts carry the shared arrow: each must use ChartZoom (or MiniBars' zoomLabel). */
const ZOOM = [
  "components/answer/AnswerBars.tsx",   // FinLit AI's drawn answer: its bar or line chart (docs/finlit-ai/ANSWER-PRESENTATION.md)
  "pages/MarketsToday.tsx",   // the Nifty 50 line (docs/MOBILE-APP.md)
  "pages/OrderFlow.tsx",      // Trading Lab > Order Flow: the market depth curve and the flow board
  "components/lab/OptionPulse.tsx",   // Trading Lab > Order Flow > Option Pulse: the OI ladder and the max pain curve
  "components/lab/GlobalCues.tsx",    // Trading Lab > Order Flow > Global cues: a small line per cue
  "components/lab/StockZones.tsx",    // Trading Lab > Order Flow > Stock zones: the candles with their zones and levels
  "components/lab/StrategyBacktest.tsx",   // Trading Lab > Order Flow > Strategy backtest: the running total in R, the daily chart with past triggers, the rules table
  "components/lab/SetupScanner.tsx",       // Trading Lab > Order Flow > Setup scanner: matches per rule, the results table and cards with each row's last 40 closes
  "components/lab/RsiHeatmap.tsx",    // Trading Lab > Order Flow > RSI heatmap: the band counts and the sector heatmap
  "components/lab/RiskReadout.tsx",   // Trading Lab > Order Flow > Risk read-out: underwater, rolling volatility, return histogram, beta scatter
  "components/lab/StockRadar.tsx",    // Trading Lab > Order Flow > Stock radar: one stock's five facts as a radar (with up to two compared) and the small radars
  "components/lab/TimeMachine.tsx",   // Trading Lab > Order Flow > Time Machine: the fan of replays, the price at the flat-by time, every past session
  "components/lab/TradingJournal.tsx", // Trading Lab > Order Flow > Trading journal: the cumulative P&L curve and the daily P&L calendar
  "components/lab/MarketMood.tsx",    // Trading Lab > Order Flow > Market mood: the 30-day tone chart
  "components/lab/OIFlow.tsx",   // Trading Lab > Option Pulse > OI Flow: OI change by strike and the strike-by-time heat map
  "components/academy/PayoffWidget.tsx",   // Learn > F&O Academy: the payoff diagram of each structure at expiry
  "components/academy/GreeksExplorer.tsx", // Learn > F&O Academy: the Greeks explorer (Black-Scholes, across prices and days left)
  "components/AskChart.tsx",   // FinLit AI: the charts under an answer, drawn from the figures it read (task #779)
  "learn/ReportCharts.tsx",    // FinLit Learn: a deep report's charts (task #890); the share bars carry the arrow, the others are AskChart's
  // company page
  "charts/MiniBars.tsx", "charts/PriceChart.tsx", "charts/IntradayChart.tsx", "charts/FinChart.tsx", "charts/LineChart.tsx", "charts/RoeLines.tsx", "charts/Waterfall.tsx", "charts/Radar.tsx", "charts/ScenarioChart.tsx",
  "stock/Sections.tsx", "stock/Sections2.tsx", "stock/Sections3.tsx", "stock/MoreCharts.tsx", "stock/SegmentMix.tsx", "stock/ProfitReality.tsx", "stock/RevenueCash.tsx",
  "stock/ScoreMoves.tsx", "stock/PrismHistory.tsx", "stock/MacroOutlook.tsx", "stock/pack/IndustryNow.tsx" /* developer file 54: 14's six months, the rotation map and the rank */, "stock/own/OwnCharts.tsx", "stock/own/OwnersToday.tsx", "components/prism/pzr/History.tsx",
  "components/dashboard/QuarterWide604.tsx",   // Dashboard > Latest quarter results, expanded view: the quarterly growth comparison (task #604)
  // markets, flows, macro, sectors
  "pages/marketsIndex.tsx", "components/FlowsCharts.tsx", "pages/Macro.tsx",
  // funds, MF, ETFs
  "mf/FundChart.tsx", "mf/AumWatch.tsx", "mf/H2HChart.tsx", "mf/Radar.tsx", "mf/ScoreHistory.tsx", "mf/ScoreCompare.tsx", "mf/screen/Graphics.tsx", "pages/FundInsights.tsx",
  "etf/EtfChart.tsx", "etf/Detail.tsx", "etf/Compare.tsx",
  // portfolio, dashboard, calculators, tools
  "pages/Portfolio.tsx", "holdings/HoldingsSection.tsx", "pages/SipCalculator.tsx", "pages/EpsCalculator.tsx", "pages/Dcf.tsx",
  "pages/OptionChain.tsx", "components/ipo/GmpRecord.tsx", "components/ipo/ReportCharts.tsx", "stock/own/OwnDeals.tsx", "components/AdvScatter.tsx", "components/TableZoom.tsx",
];

/** Charts that already had their own enlarge arrow before the shared one: the file must still carry it. */
const OWN: { file: string; needle: RegExp; why: string }[] = [
  { file: "pages/GraphStudio.tsx", needle: /Enlarge chart \$\{i \+ 1\}|ZoomGlyph/, why: "chart builder cells: .gx-zoom enlarges a cell over the page (now drawn with the shared glyph)" },
  { file: "stock/Sections4.tsx", needle: /Expand \$\{c\.title\}/, why: "Trends cards: .tr-x grows a card to the full row" },
];

/** Drawings with nothing to enlarge: sparklines, gauges and rings that show one figure, decorative art, icons, tiny inline bars. */
const EXEMPT: Record<string, string> = {
  "components/SocialFollow.tsx": "icons only: the LinkedIn and Instagram marks on the footer's Follow buttons (task #549); no chart",
  "components/OwnModelMark.tsx": "icons only: the small crown that marks FinLit's own models (task #542, item 56); no chart",
  "components/sectors/pack/YourSectors.tsx": "icons only: the drawn bell of the alert buttons (task #448, 07 M8); no chart",
  "pages/XirrCalculator.tsx": "icons only: the up or down arrow beside the XIRR on the result card (task #439); no chart",
  "myinvest/sort438.tsx": "icons only: the sort arrows on All my investments' table headings (task #438); no chart",
  "stock/ProfitCharts.tsx": "Financials' profit and loss walk and ₹100 chart (developer file 42): drawn inside stock/MoreCharts.tsx's Card, whose ChartZoom carries the enlarge arrow",
  "components/lab/FlowTips.tsx": "the small day's path inside an Order Flow hover card (founder, 26 Nov 2026); the card follows the pointer, so it cannot hold an arrow, and the full chart is on the page",
  "components/AskChatMenu.tsx": "only the pin mark on a pinned FinLit AI chat (owner, 25 Nov 2026); no data",
  "components/mobile/MobileApp.tsx": "icons only: the Menu sheet's close mark and the Tools button's plus (docs/MOBILE-APP.md)",
  "portfolio/kit/AddBox.tsx": "the add box's magnifier icon (task #276); no data",
  "ipoDashboard/parts.tsx": "icons only: the IPO dashboard's search, clock, calendar, info, star, close and arrow marks (task #716, the team's pack); its listing-day bars and timeline are drawn with boxes, every figure is in the table beside them",
  "pages/IpoHistory.tsx": "only the toolbar's icons on All IPOs (task #308): magnifier, chevrons, More filters, ×, tick; no data",
  "superinvestors/Follow.tsx": "the bell icon of the Follow button (task #289); no data",
  "mf/FundTable.tsx": "the wishlist star beside each scheme (task #375); the table itself enlarges with its card's own arrow; no chart",
  "components/dashboard/MarketToday.tsx": "the Nifty 50 and Sensex chart of Market today enlarges with the card's own expand button, the dashboard's expanded view (task #316, dashboard file 22: it replaces Enlarge chart)",
  "components/dashboard/dx.tsx": "only the icons of the dashboard's dropdowns, expand button and card menu (task #316); no chart",
  "components/dashboard/MarketRead.tsx": "only the chevron of the Show the six readings fold (task #316); no chart",
  "pages/Markets.tsx": "the Market events page frame: the expand icon and tiles; its charts are in pages/marketsIndex.tsx (task #322)",
  "components/MkDd.tsx": "the Market events dropdown's chevron icon (task #322); no data",
  "components/dashboard/GlobalMarkets.tsx": "the world view and the 1-month lines of the Global markets card (task #294): every figure is in the table beside them",
  "superinvestors/InvestorBody.tsx": "the 8-quarter stake sparkline inside a holdings row (task #289); its figures are in the line's label",
  "portfolio/kit/FilterRow.tsx": "the Find box's magnifier icon (task #276); no data",
  "portfolio/kit/KitSection.tsx": "the Hide button's eye icon (task #276); no data",
  "portfolio/kit/ViewCards.tsx": "the view cards' check and arrow icons (task #276); no data",
  "stock/IndustryCard.tsx": "section 05's Against its industry card (task #222): small bullet bars and table bars read with their printed figures, as the owner's pack draws them; no enlarge arrow in the pack",
  "landing/GoLiveMarkup.tsx": "the plan comparison (task #407): one tick icon in its key; no data",
  "components/MfScoreShowcase.tsx": "the landing page's Mutual Fund Score card (task #239): small score rings and part bars, each read with its printed figure, as the Prism card above it; a sample, not a chart to study",
  "components/AnswerText.tsx": "a small sketch of a series inside a FinLit AI answer (task #201); every figure is also in the answer's own text, so enlarging adds nothing",
  "components/ExploreTools.tsx": "decorative corner art on the six platform group cards; no data",
  "components/screener/presets/ScreensStrip.tsx": "the Ready-made screens strip's crown and group icons (task #64, N-38); no data",
  "components/nav/parts.tsx": "only the stroke icons of the menus (sections, the tick of the toast) (task #499, developer file 43); no data",
  "components/nav/Account.tsx": "only the plan avatar's badge icon (task #499, developer file 43, Part J); no data",
  "components/WordOfDay.tsx": "only the book icon of the signed-in header's Word of the Day button (task #499, developer file 43, Part C); no data",
  "components/Hideable.tsx": "only the eye icon of the Hide button; no data",
  "components/results/pack/IndustriesView.tsx": "only the round chevron at the start of each Industries row and in the hint above the table (task #224, A2); no data",
  "components/results/v710/Top.tsx": "only the calendar and crown icons of the Results header and tab box (task #710); no data",
  "components/results/v710/Companies.tsx": "only the chevron, search, filter and sort icons of the Results Companies view (task #710); the table itself follows the pack, which draws no enlarge arrow",
  "components/dashboard/FundsGlance.tsx": "the ring of Your ETFs at a glance (task #223, dashboard pack of 18 Nov, D2): a donut of what the ETFs track, every count written in the legend beside it; the pack draws it without an enlarge arrow",
  "components/dashboard/DashCards.tsx": "only the round icon and the chevron of the dashboard's insight cards (task #135); no data",
  "portfolio/pack/EqTop.tsx": "only the check and arrow icons on the Equity view tabs and the Next view card (task #274); no data",
  "components/sectors/pack/Common.tsx": "the (i), card and chip icons and the small 6-month line inside a table row (the final pages pack draws them without an enlarge arrow)",
  "components/sectors/pack/PulseSimple.tsx": "Sector Pulse as the final pages pack draws it (docs/design/finlit-final-pages/05): its mood chart and industry map have Hide, not an enlarge arrow, and each has the same figures as a table or list beside it",
  "components/sectors/pack/PulseMap.tsx": "Sector Pulse map and mood chart, moved here by task #333 (file 30): the map has filters, playback and a list of every group beside it; the mood chart is a row of columns, each opening its counts in a line under it",
  "components/rotation/pack/RotationSimple.tsx": "Sector Rotation as the final pages pack draws it (08): the map has box toggles, rings and paths and scrolls sideways on a phone; its bars and rank lines sit in rows; no enlarge arrow in the pack",
  "components/rotation/pack/Rotation449.tsx": "Sector Rotation, developer file 43 (task #449): no chart; its only drawing is the small bell icon of the one alert for all your sectors",
  "components/rotation/pack/RotationTable.tsx": "the Full table view as the final pages pack draws it (09): rank lines inside table rows and Six months of ranks, which scrolls sideways on a phone; no enlarge arrow in the pack",
  "components/sectors/pack/SectorPage.tsx": "the sector and industry pages as dev pack 47 v4.4 draws them (task #537, K5 and L7): A year of <name> has its moments written out as a numbered list beside it and a tooltip on every day, the rank line and the 6-month bars sit inside their section with every figure written beside them; no enlarge arrow in the pack",
  "stock/pack/WhereStands.tsx": "Where the company stands as the final pages pack draws it (17): the breadth sparkline, the 6-month bars, the 12-month price line and the group-leader lines sit inside their tab with every figure written beside them; the pack has no enlarge arrow on them",
  "portfolio/ViewKit.tsx": "task #235: the view tabs' and the sticky switcher's line icons only; no chart",
  "discovery/CompanyTable.tsx": "task #251: only the ▸ chevron that opens a company's details row; no chart",
  "discovery/Toolbar.tsx": "task #303: only the dropdown icons of the Discover toolbar (search, chevron, check, close); no chart",
  "discovery/Sources.tsx": "task #303: only the chevron that opens a bucket row's details; no chart",
  "portfolio/HoldingCells.tsx": "task #249: only the chevron of the buys drop-down next to a holding's name; no chart",
  "portfolio/pack/DivPack.tsx": "task #235 (pack B3): the spread score's small ring sits inside its card with the score written in it and the two readings beside it; no enlarge arrow in the pack",
  "portfolio/pack/Div385.tsx": "task #385 (developer file 33): the pairs chart of Share by share fits its card at every width and reads each dot in words below it, as the pack draws it; no enlarge arrow in the pack",
  "portfolio/pack/EquityPack.tsx":"the Equity portfolio as the final pages pack draws it (12-14): the score rings, the small group-leader lines and the bars sit inside cards with their figures written beside them; no enlarge arrow in the pack",
  "components/sectors/pack/PulseTable.tsx": "the Full table view as the final pages pack draws it (06): 6-month lines inside table rows and the Friday squares, which scroll sideways on a phone; no enlarge arrow in the pack",
  "components/diversification/DiversificationCard.tsx": "small icons on the list row; its charts are bars drawn in sections.tsx",
  "components/ChartSays.tsx": "The collapsible reading under a chart: it has a small caret icon, not a chart.",
  "charts/Small.tsx": "sparklines, the RSI gauge and a small donut (the donut is wrapped where it is a chart: Fundamentals)",
  "charts/Atlas.tsx": "chart primitives; the arrow is on the card that holds them (Chart lab cards, Fundamentals, fund portfolio mix)",
  "charts/RiskLine.tsx": "the drawdown and volatility line of Price statistics (developer file 47); the arrow is on the card that holds it (MoreCharts' Card)",
  "components/GraphCharts.tsx": "chart builder primitives; the builder's cells have their own arrow (GraphStudio)",
  "components/DrawLayer.tsx": "drawing tool layer, not a chart",
  "components/Art.tsx": "decorative art", "components/BlogArt.tsx": "decorative art", "components/PageArt.tsx": "decorative art", "components/PageHeaderArt.tsx": "decorative art",
  "components/LogoLoader.tsx": "logo animation", "landing/OpeningAnimation.tsx": "the opening animation of the logo (task #553), no data", "landing/LaunchSoon.tsx": "the logo mark in the Launching soon pop-up (task #553), no data", "components/Assistant.tsx": "icon in the chat header", "pages/Feedback.tsx": "a decorative line in the side panel, no data", "components/TierEmblem.tsx": "plan emblem", "lib/icons.tsx": "icons",
  "components/AppShell.tsx": "icons", "components/Layout.tsx": "icons", "components/header/icons.tsx": "the icons of the header, its menus, the bottom bar and the phone menu, and FinLit's model mark (task #553)", "components/Notifications.tsx": "the bell icon of the header (task #553)", "components/PageFaqs.tsx": "icon", "components/QueryRules.tsx": "icons", "components/BasketsView.tsx": "the drop-down's chevron (developer file 40)", "components/SearchFilters.tsx": "icons",
  "components/SplitDivider.tsx": "panel divider handle", "components/screener/FilterGroup.tsx": "icons", "components/AiFeedback.tsx": "icons (copy, thumbs)", "components/screener/RuleTopics.tsx": "icons (chevrons)", "components/screener/PageParts.tsx": "small completeness ring in a summary strip", "components/screener/RatioDrawer.tsx": "small spread chart of one ratio inside the Custom ratio drawer",
  "components/search/SearchOverlay.tsx": "the search panel (task #750): its icons come from gspParts.tsx", "components/search/parts.tsx": "sparklines and icons in search rows", "components/search/prismParts.tsx": "score ring in a search row",
  "components/prism/pzr/Hero.tsx": "score ring and scale: one figure", "components/prism/pzr/Landing.tsx": "decorative mark", "components/prism/shared/PartTile.tsx": "score tile ring",
  "components/prism/shared/PrismGlyph.tsx": "glyph", "components/rotation/Parts.tsx": "corner glyphs and a sparkline in a table row",
  "mf/ScoreCard.tsx": "score ring: one figure", "pages/Blog594.tsx": "the blog's card icons and the hero drawing (task #594, the handoff's build.py ICONS), no chart", "pages/Compare.tsx": "score ring; its radar charts carry the arrow (charts/Radar.tsx)", "pages/FundScoreScreener.tsx": "score ring",
  "pages/Forum.tsx": "icons", "components/forum/ForumParts.tsx": "icons (vote arrow, comment bubble, pencil)", "pages/Home.tsx": "FinLit IQ dial: one figure", "pages/Plans.tsx": "icons", "stock/Hero.tsx": "price sparkline in the header", "stock/PlFlagsLayer.tsx": "icons and small revenue-against-profit gap bars",
  "stock/PrismCardView.tsx": "score rings, scale bar and info icon", "stock/PrismBox.tsx": "task #532: the bracket joining the ring to its pillars and the chevron of Show the Prism card; the ring and the scales are PrismCardView's", "components/ScoreRing.tsx": "one score ring on a card; the figures are written beside it",
  "components/Callout.tsx": "a small count bar inside a callout card; its counts are written under it", "components/StepsBar.tsx": "icons of the sections bar, no chart", "components/DropChev.tsx": "the drop-down arrow icon, no chart", "components/TabGroup.tsx": "the Key view crown icon, no chart", "components/prism/pzr/Technical.tsx": "technical gauges: one figure each",
  "components/dashboard/Legacy.tsx": "six-bar spark inside a link card", "components/dashboard/Snapshot.tsx": "one breadth bar", "components/FlowsPanel.tsx": "46px bars under two figures (the full charts are on the FII/DII page)",
  "pages/ScreenerPro.tsx": "small distribution histogram inside a filter and a completeness ring", "pages/AdvancedScoreScreener.tsx": "completeness ring",
  "pages/Watchlist.tsx": "one stacked industry strip", "stock/DuPont.tsx": "per-factor mini bars inside a table", "stock/CompanyBrief.tsx": "inline progress bars", "pages/PremiumReport.tsx": "inline score bars",
  "components/sectors/Parts.tsx": "three small bars inside a table cell", "components/sectors/pack/Guide.tsx": "only the icons of the page guide and the sections bar (task #192)", "components/dashboard/Flows.tsx": "30 small bars inside a dashboard card; the full charts are on the FII / DII page", "components/dashboard/fd/Frame.tsx": "the 64 x 24 Nifty 50 line and the ten small FII bars in two of the dashboard's five figure tiles (task #616, pack 00), and the header's icons; each tile opens its section, which holds the full chart", "components/dashboard/Portfolio.tsx": "one colour strip and four short bars inside a dashboard card", "components/dashboard/parts.tsx": "only the chevron icon of the Show more button", "stock/DiscoverThemes.tsx": "only the spark and chevron icons of the Discover themes row and card (task #271), no chart", "myinvest/Top.tsx": "the check and arrow icons of the view tabs and a thin bar of shares under each (task #277, All my investments pack of 20 Nov), with the figures written beside it; no enlarge arrow in the pack", "components/prism/pzr/Parts.tsx": "a small score ring and one bar on each part card", "components/PrismShowcase.tsx": "the landing page's drawn sample of the FinLit Prism card (task #122): score rings and bars of one dated example, no enlarge arrow in the team's picture", "etf/common.tsx": "sparklines in list rows", "pages/ConcallMonitor.tsx": "only the icons of the four call buttons and the search button (task #278), no chart", "components/WordOfDayPanel.tsx": "only the calendar, bulb, bookmark and close icons of the Word of the Day panel (task #315), no chart","pages/Fundamentals.tsx.exempt": "", "portfolio/pack/Round388.tsx": "only the search icon of the peers Find box (task #388, developer file 36), no chart", "mf/pack/MfTop.tsx": "the Mutual Fund Score card's small ring and the crown icon (task #389, developer file 32), with the figure written inside; no enlarge arrow in the pack", "portfolio/pack/EqTop385.tsx": "the score card's small ring and the crown icon (task #385, developer file 33), with the figure written inside; no enlarge arrow in the pack", "watchlist/Chart.tsx": "the Watchlists Details block's small 3-month price line (task #408 pack, Details block 1) with its Added and target lines, in a 12-column grid; the company report holds the full chart; no enlarge arrow in the pack", "watchlist/Table.tsx": "the 72 x 26 rank line in a Sectors cell and the chevron, sort and note icons of the Watchlists table (task #408), no chart", "components/screener/ScreenerFrame.tsx": "only the chart, report and bookmark icons of the Advanced screener's action buttons (task #504, developer file 45, S3), no chart",
};
delete EXEMPT["pages/Fundamentals.tsx.exempt"];
// task #727: News & filings is the team's pack (newsFilings/): its drawings are icons and small bars with their figures written beside them
// task #752: the News & filings page of the new pack: its drawings are small marks with their figures beside them, each tick and square a button
EXEMPT["components/nav/Row.tsx"] = "icons only: the small gold crown beside a page the Gold plan opens, in every menu (26 Dec 2026); no chart";
EXEMPT["components/nav/pageIcons.tsx"] = "icons only: the menus' icon family, one drawing per page, section and plan (26 Dec 2026); no chart";
EXEMPT["newsFilings/NewsFilingsPage.tsx"] = "the tone tape (one 2 px tick per filing, each a button that opens it, its counts in the chips above), the Filing pulse (a grid of buttons, each square's count in its label and tooltip) and the reader's three-step tone gauge (task #752); no chart to enlarge";
EXEMPT["components/CompareBar.tsx"] = "only the cross icon of the button that takes a company out of the comparison (task #660, P4), no chart";
EXEMPT["newsFilings/DealsDesk.tsx"] = "the search magnifier (task #727); the bought / sold bars and the value bars sit beside their written figures in the pack's cards and table";
EXEMPT["pages/Funds.tsx"] = "the Mutual Funds list page: only the wishlist star icon of its Wishlist button; the scheme report (/funds/<code>) moved to mf/report (task #546)";
EXEMPT["components/dashboard/fd/Flows.tsx"] = "the 30-session FII and DII bars inside the dashboard's FII / DII flows card, with a hover, tap and arrow-key readout (task #616, pack 09); the full charts are on the FII / DII page, which the card's menu opens";
EXEMPT["components/dashboard/fd/Global.tsx"] = "an 88 x 26 one-month line in each row of the dashboard's Global markets table, with the month's start and end written in the row's tooltip (task #616, pack 10); the full lines are on World markets, which the card opens";
EXEMPT["components/dashboard/fd/Income.tsx"] = "the 12-month payouts bar chart inside the dashboard's Dividends card, each month's count written above its bar and in its tooltip (task #748 rework, 17 Dec: the pack's y-axis and grid lines); the full dividends view is on the Equity portfolio page; no enlarge arrow in the pack";
EXEMPT["components/dashboard/fd/Sections.tsx"] = "only the fold chevron in each numbered section's head (task #748); no chart";
EXEMPT["mf/report/charts.tsx"] = "the scheme report as the FinLit-MF-Report pack draws it (task #546): the NAV line, the weekly score lines, the top-10 map and the asset ring each sit in a collapsible section with every figure written beside them (range buttons, the week table, the names list, the legend); no enlarge arrow in the pack";
EXEMPT["mf/report/ui.tsx"] = "the scheme report's score ring (one figure) and the lock icon (task #546); no chart";
EXEMPT["mf/report/OtherHoldings.tsx"] = "the other holdings of the scheme report (task #635): only the search box's magnifier icon; the type bar is a row of boxes whose counts are written on the buttons under it";
EXEMPT["pages/QueryBuilder.tsx"] = "only the chevrons of the guide toggle (task #501) and the icons of its steps and example cards, no chart";
EXEMPT["alerts2/icons.tsx"] = "icons only: the drawn marks of the Alerts page and its form (task #958); no chart";
EXEMPT["swot/AiSummaryCard.tsx"] = "only the thumbs icons on each point of the AI portfolio summary (task #551), no chart";
EXEMPT["components/world/GaugeTile.tsx"] = "a 64 px history line inside an opened gauge tile (task #581): the day under the pointer, the low, the high and the count are written above it, and every stored day is in the picker below it";
// task #722: the forecasting page as the design pack "Forecast studio" draws it: the chart sits beside its method panel, every figure of it is in the
// Year by year table under it and in its hover and arrow-key readout; the pack has no enlarge arrow
EXEMPT["forecastStudio/Chart.tsx"] = "the Forecast studio chart (task #722): every reported and estimated figure and range is in the Year by year table under it and in its tooltip, read year by year with the arrow keys; the pack draws no enlarge arrow";
EXEMPT["stock/ForecastSection.tsx"] = "the company report's small forecast cards (25 Dec 2026): each figure is written beside its bar and in the table under them; the full chart is the Forecast studio's";
EXEMPT["forecastStudio/ui.tsx"] = "not a chart: the search, chevron and swap icons of the Forecast studio (task #722)";
EXEMPT["forecastStudio/ForecastStudioPage.tsx"] = "not a chart: only the play and pause icon of Play the years (task #722); the chart is forecastStudio/Chart.tsx";
EXEMPT["components/world/MarketTile.tsx"] = "a 120 x 28 line of the month's closes inside each world markets tile (task #588), no axis; the week's and month's moves, the figure and its as-of time are written above it";
EXEMPT["components/world/Sparkline.tsx"] = "the Global Desk's small coverage bars (240 x 40, one bar a day) inside the How widely a story is covered card (task #579), with the day's article count and tone written beside them; nothing to enlarge";
EXEMPT["components/world/Workspace.tsx"] = "not a chart: the 24 x 24 icons of the phone World hub tabs (task #650), each beside its written tab name";
EXEMPT["components/filterbar/FilterBar.tsx"] = "not a chart: only the funnel icon of the shared filter bar's Filters button (task #656)";
EXEMPT["components/filterbar/FbQuick.tsx"] = "not a chart: only the info icon of the quick screens' What are these? button (task #656)";
EXEMPT["components/PageTour.tsx"] = "not a chart: only the play icon of the page tour's Take the tour button (task #656)";
EXEMPT["components/results/v710b/IndustriesView710.tsx"] = "the Results page's Industries view (task #710, pack 03 §5): three short bars inside the open group's performance table, each with its figure written beside it, and the chevron icons of the group buttons; no enlarge arrow in the pack";
EXEMPT["p1/season/charts.tsx"] = "Seasonality and cycles (task #621, pack 03): the month chart's every figure is in the year-by-year table under it and in its hover list, the cycle line's ranks are in the table above it; both draw at the box's real width so their 12px labels stay readable on a phone, and Phase 1 parts carry only p1 classes (the pack's own check), so no site enlarge arrow";
EXEMPT["p1/hide/HideAmounts.tsx"] = "only the eye and eye-off icons of the Hide amounts switch and its bar (task #621, pack 04), no chart";
EXEMPT["pages/WorldCalendar.tsx"] = "the small line (100 x 28) inside each world macro tile of the Global Desk calendar (task #582), with the latest figure, its source and as-of date written beside it; nothing to enlarge";
EXEMPT["mf/pack/SectorPies.tsx"] = "the two small pies above What your funds own (task #653): every slice's name and share is written in the legend beside its pie, and the sector pie's drop-down and its biggest-companies line say the rest; nothing to enlarge";
EXEMPT["p1/track/RecordChart.tsx"] = "Screen track record (task #621, pack 01): every figure of the record chart is in the tiles above it, the Period by period table under it and its pointer tooltip; it draws at the box's real width so its 12px labels stay readable on a phone, and Phase 1 parts carry only p1 classes (the pack's own check), so no site enlarge arrow";
// task #548: the compare page as the team's design pack "FinLit-MF-Compare" draws it: the Growth of ₹100 chart has the pack's own zoom (+, −, Reset, keys
// + and −) and every panel chart sits in the chart panel beside the table, whose rows write every figure; the pack has no enlarge arrow
for (const f of ["mf/compare548/charts.tsx", "mf/compare548/ui.tsx", "mf/compare548/Matrix.tsx", "mf/compare548/Page.tsx", "mf/compare548/Panel.tsx"]) EXEMPT[f] = "the compare page as the design pack FinLit-MF-Compare draws it (task #548): its own zoom on the ₹100 chart, the panel charts beside a table that writes every figure; no enlarge arrow in the pack";
EXEMPT["components/p2/breadth/BreadthBand.tsx"] = "Sector Pulse's market breadth band as Phase 2 pack 01 draws it (task #632): the year chart has its own Chart, Average and Period switches and a tooltip on every day, the five figures and the size table write every number beside it; no enlarge arrow in the pack";
EXEMPT["components/search/gspParts.tsx"] = "the search panel's icons, score rings and trend rings (one figure each, written beside it), and the 1-year line and 52-week bar inside the preview card with their figures written under them (task #750, search developer pack of 16 Dec); no enlarge arrow in the pack";
EXEMPT["components/discover/v715b/AllCompanies715.tsx"] = "only the lock, chevron and search icons of Discover's All companies table and filter bar (task #715, Discover developer pack of 13 Dec), no chart";

const files = (() => {
  const out: string[] = [];
  const walk = (d: string) => { for (const n of readdirSync(d)) { const p = join(d, n); if (statSync(p).isDirectory()) { if (n !== "content") walk(p); } else if (/\.tsx$/.test(n) && !/\.test\.tsx$/.test(n)) out.push(relative(SRC, p)); } };
  walk(SRC);
  return out;
})();
const text = (f: string) => readFileSync(join(SRC, f), "utf8");
/** A file that draws a chart: a chart hook, a labelled SVG, or a marked list or grid of bars. */
const DRAWS = /useChart\(|<svg[^>]*role="(?:img|group)"|<svg[^>]*viewBox|data-chart/;

describe("every chart has the enlarge arrow, or a reason not to", () => {
  it("each file on the list uses the shared wrapper", () => {
    for (const f of ZOOM) expect(/ChartZoom|TableZoom|zoomLabel=/.test(text(f)), `${f} should use ChartZoom (or TableZoom, the same arrow for a table)`).toBe(true);
  });

  it("charts that kept their own arrow still have it", () => {
    for (const o of OWN) expect(o.needle.test(text(o.file)), `${o.file}: ${o.why}`).toBe(true);
  });

  it("every exemption names its reason and points at a real file", () => {
    for (const [f, why] of Object.entries(EXEMPT)) { expect(why.length, f).toBeGreaterThan(3); expect(files.includes(f), `${f} does not exist`).toBe(true); }
  });

  it("no file is both exempt and on the list", () => {
    for (const f of Object.keys(EXEMPT)) expect(ZOOM.includes(f), f).toBe(false);
  });

  it("no chart file is missing from the inventory", () => {
    const known = new Set([...ZOOM, ...OWN.map((o) => o.file), ...Object.keys(EXEMPT), "components/ChartZoom.tsx"]);
    const unknown = files.filter((f) => DRAWS.test(text(f)) && !known.has(f));
    expect(unknown, "A file draws a chart but is on no list in ChartZoomCoverage.test.tsx: wrap it in <ChartZoom>, or exempt it with a reason.").toEqual([]);
  });
});

describe("the chart components render the arrow", () => {
  beforeEach(() => vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }));
  afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
  const arrows = () => screen.queryAllByRole("button", { name: /^Enlarge chart/ });

  it("line chart", () => {
    render(<LineChart periods={["2023", "2024", "2025"]} series={[{ key: "a", label: "Margin", color: "red", values: [1, 2, 3] }]} fmt={(v) => String(v)} />);
    expect(arrows().map((b) => b.getAttribute("aria-label"))).toEqual(["Enlarge chart: Margin"]);
  });

  it("bar chart: only when it is asked for, so small tiles stay plain", () => {
    const props = { labels: ["a", "b"], series: [{ key: "x", label: "X", color: "red", values: [1, 2] }], fmt: (v: number) => String(v) };
    const { unmount } = render(<MiniBars {...props} />);
    expect(arrows()).toHaveLength(0);
    unmount();
    render(<MiniBars {...props} zoomLabel="Revenue by period" />);
    expect(arrows()).toHaveLength(1);
  });

  it("radar, fund radar, bridge and ROE lines", () => {
    render(<Radar axes={["A", "B", "C"]} series={[{ key: "s", label: "S", cls: "k0", values: [10, 20, 30] }]} />);
    render(<FundRadar label="Fund parts" series={[{ name: "Fund", values: [10, 20, 30, 40], color: "red" }]} />);
    render(<Waterfall ariaLabel="Bridge" bars={[{ key: "s", label: ["2025", "ROE"], value: 10, kind: "total" }, { key: "t", label: ["Tax", ""], value: 2, kind: "delta" }]} />);
    render(<RoeLines labels={["2024", "2025"]} series={[{ key: "r", label: "ROE", values: [10, 12], color: "red", marker: "circle" }]} fmt={(v) => String(v)} ariaLabel="ROE" />);
    expect(arrows()).toHaveLength(4);
  });
});

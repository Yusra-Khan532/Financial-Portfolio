import { Suspense, useState } from "react";
import { ProviderPageNote } from "./components/ProviderMark";   // task #923
import { PageLoading } from "./components/LogoLoader";
import { lazyPage as lazy } from "./lib/resilience";
import { Navigate, Route, Routes } from "react-router";
import { Layout } from "./components/Layout";
import { MovedTo } from "./components/MovedTo";
import { UpdateBanner } from "./components/UpdateBanner";
import { AppShell } from "./components/AppShell";
import { SearchPalette } from "./components/SearchPalette";
import { Home } from "./pages/Home";
import { ReportRoute } from "./myReport/routes";   // task #957: My investments report
import { PortfolioRoute } from "./portfolioPages/routes";   // task #929: the four portfolio pages, new and earlier behind one switch
import { primeGlossary } from "./lib/glossaryStore";
const MarketsToday = lazy(() => import("./pages/MarketsToday").then((m) => ({ default: m.MarketsToday })));
const SeasonalityPage = lazy(() => import("./p1/season/Seasonality").then((m) => ({ default: m.SeasonalityPage })));   // task #621, pack 03 (p1_season)
const AllToolsPage = lazy(() => import("./pages/AllTools").then((m) => ({ default: m.AllToolsPage })));
const CalculatorsHubPage = lazy(() => import("./pages/Hubs").then((m) => ({ default: m.CalculatorsHubPage })));   // task #665: the /calculators hub
const MethodologyHubPage = lazy(() => import("./pages/Hubs").then((m) => ({ default: m.MethodologyHubPage })));   // task #665: the /methodology hub
const EditorialPolicyPage = lazy(() => import("./pages/Trust").then((m) => ({ default: m.EditorialPolicyPage })));   // task #679 (S11): the trust pages
const CorrectionsPage = lazy(() => import("./pages/Trust").then((m) => ({ default: m.CorrectionsPage })));
const DataSourcesPage = lazy(() => import("./pages/Trust").then((m) => ({ default: m.DataSourcesPage })));
const Research = lazy(() => import("./pages/Research").then((m) => ({ default: m.Research })));
const PlansPage = lazy(() => import("./pages/Plans").then((m) => ({ default: m.PlansPage })));   // task #295: the landing page no longer holds the plans band, so /plans loads on its own
const Services = lazy(() => import("./pages/Services").then((m) => ({ default: m.Services })));
const About = lazy(() => import("./pages/About").then((m) => ({ default: m.About })));
const Why = lazy(() => import("./pages/Why").then((m) => ({ default: m.Why })));
const Contact = lazy(() => import("./pages/Contact").then((m) => ({ default: m.Contact })));
const FaqsPage = lazy(() => import("./pages/Faqs").then((m) => ({ default: m.FaqsPage })));
import { Legal, NotFound } from "./pages/Legal";
const Login = lazy(() => import("./pages/Login").then((m) => ({ default: m.Login })));
const Unsubscribe = lazy(() => import("./pages/Unsubscribe").then((m) => ({ default: m.Unsubscribe })));
import { ForgotPassword, ResetPassword, VerifyEmail } from "./pages/AccountFlows";

// Heavier pages load on demand so the first visit stays small and fast.
const ReverseValuationPage = lazy(() => import("./pages/ReverseValuation").then((m) => ({ default: m.ReverseValuationPage })));
const StockPage = lazy(() => import("./stock/StockPage").then((m) => ({ default: m.StockPage })));
const Portfolio = lazy(() => import("./pages/Portfolio").then((m) => ({ default: m.Portfolio })));
const FundScoreScreener = lazy(() => import("./pages/FundScoreScreener").then((m) => ({ default: m.FundScoreScreenerPage })));
const MfScreener = lazy(() => import("./pages/MfScreener").then((m) => ({ default: m.MfScreenerPage })));
const MfScoreMethod = lazy(() => import("./pages/MfScoreMethod").then((m) => ({ default: m.MfScoreMethodPage })));
const Blog = lazy(() => import("./pages/Blog").then((m) => ({ default: m.Blog })));
const BlogPost = lazy(() => import("./pages/Blog").then((m) => ({ default: m.BlogPost })));
const Screener = lazy(() => import("./pages/Screener").then((m) => ({ default: m.Screener })));
const PremiumHub = lazy(() => import("./pages/Premium").then((m) => ({ default: m.PremiumHub })));
const MarketsPage = lazy(() => import("./pages/Markets").then((m) => ({ default: m.MarketsPage })));
const PremiumReportPage = lazy(() => import("./pages/PremiumReport").then((m) => ({ default: m.PremiumReportPage })));
const PrismPage = lazy(() => import("./pages/Prism").then((m) => ({ default: m.PrismPage })));
const QueryBuilder = lazy(() => import("./pages/QueryBuilder").then((m) => ({ default: m.QueryBuilder })));
const AdvancedScoreScreener = lazy(() => import("./pages/AdvancedScoreScreener").then((m) => ({ default: m.AdvancedScoreScreener })));
const Compare = lazy(() => import("./pages/Compare").then((m) => ({ default: m.Compare })));
const GraphStudio = lazy(() => import("./pages/GraphStudio").then((m) => ({ default: m.GraphStudio })));
const AdvancedCharts = lazy(() => import("./pages/AdvancedCharts").then((m) => ({ default: m.AdvancedCharts })));
const FeedbackPage = lazy(() => import("./pages/Feedback").then((m) => ({ default: m.FeedbackPage })));
const LeadershipLabelPage = lazy(() => import("./pages/LeadershipLabel").then((m) => ({ default: m.LeadershipLabelPage })));
const ConnectAIPage = lazy(() => import("./pages/ConnectAI").then((m) => ({ default: m.ConnectAIPage })));
const TradingLabPage = lazy(() => import("./pages/TradingLab").then((m) => ({ default: m.TradingLabPage })));
const OrderFlowPage = lazy(() => import("./pages/OrderFlow").then((m) => ({ default: m.OrderFlowPage })));
const BrowserExtensionPage = lazy(() => import("./pages/BrowserExtension").then((m) => ({ default: m.BrowserExtensionPage })));
const CompaniesPage = lazy(() => import("./pages/Companies").then((m) => ({ default: m.CompaniesPage })));
const GlossaryPage = lazy(() => Promise.all([import("./pages/Glossary"), primeGlossary(window.location.pathname)]).then(([m]) => ({ default: m.GlossaryPage })));   // S6: with its term (or the whole Glossary), side by side
const FilingPage = lazy(() => import("./pages/FilingPage").then((m) => ({ default: m.FilingPage })));   // task #840 (D7): a filing page from an answer's figure
const ResearchReports = lazy(() => import("./pages/ResearchReports").then((m) => ({ default: m.ResearchReports })));   // task #804 (D5): research on demand
const WatchlistPage = lazy(() => import("./pages/Watchlist").then((m) => ({ default: m.WatchlistPage })));
const SectorPagesRoute = lazy(() => import("./sectorPages/SectorPages").then((m) => ({ default: m.SectorPagesRoute })));   // task #753: Sector Pulse and Sector Rotation, one frame
const LearnSectorRotationPage = lazy(() => import("./pages/LearnSectorRotation").then((m) => ({ default: m.LearnSectorRotationPage })));
const SectorIndustryPage = lazy(() => import("./pages/SectorIndustry").then((m) => ({ default: m.SectorIndustryPage })));
const LearningPathsPage = lazy(() => import("./learnpaths/LearningPaths").then((m) => ({ default: m.LearningPathsPage })));   // task #786: learning paths
const FnoAcademyPage = lazy(() => import("./pages/FnoAcademy").then((m) => ({ default: m.FnoAcademyPage })));   // Learn > F&O Academy
const LearnHubPage = lazy(() => import("./learn/LearnHub").then((m) => ({ default: m.LearnHubPage })));   // task #640: FinLit Learn hub
const LearnDocPage = lazy(() => import("./learn/LearnDoc").then((m) => ({ default: m.LearnDocPage })));   // task #640: sector, industry and economy docs
const LearnSectorSignalsPage = lazy(() => import("./pages/LearnSectorSignals").then((m) => ({ default: m.LearnSectorSignalsPage })));
const MacroPage = lazy(() => import("./pages/Macro").then((m) => ({ default: m.MacroPage })));
const FiiDiiPage = lazy(() => import("./pages/FiiDii").then((m) => ({ default: m.FiiDiiPage })));
const SipCalculator = lazy(() => import("./pages/SipCalculator").then((m) => ({ default: m.SipCalculator })));
const XirrCalculator = lazy(() => import("./pages/XirrCalculator").then((m) => ({ default: m.XirrCalculator })));   // task #439
const SharpeRatioCalculator = lazy(() => import("./pages/RiskRatioCalculators").then((m) => ({ default: m.SharpeRatioCalculator })));     // task #474
const SortinoRatioCalculator = lazy(() => import("./pages/RiskRatioCalculators").then((m) => ({ default: m.SortinoRatioCalculator })));   // task #474
const StressLabPage = lazy(() => import("./pages/StressLab").then((m) => ({ default: m.StressLabPage })));
const SuperinvestorsPage = lazy(() => import("./pages/Superinvestors").then((m) => ({ default: m.SuperinvestorsPage })));
const DiscoveryPage = lazy(() => import("./pages/Discovery").then((m) => ({ default: m.DiscoveryPage })));   // task #241
const DiscoveryRedirect = lazy(() => import("./pages/Discovery").then((m) => ({ default: m.DiscoveryRedirect })));   // task #260: /discovery -> /discover
const SuperinvestorPage = lazy(() => import("./pages/Superinvestors").then((m) => ({ default: m.SuperinvestorPage })));
const SuperinvestorNamePage = lazy(() => import("./pages/Superinvestors").then((m) => ({ default: m.SuperinvestorNamePage })));
const StressLabIndexPage = lazy(() => import("./pages/StressLab").then((m) => ({ default: m.StressLabIndexPage })));
const OutlookPage = lazy(() => import("./pages/Outlook").then((m) => ({ default: m.OutlookPage })));
const OutlookIndexPage = lazy(() => import("./pages/Outlook").then((m) => ({ default: m.OutlookIndexPage })));
const DcfPage = lazy(() => import("./pages/Dcf").then((m) => ({ default: m.DcfPage })));
const EpsCalculatorPage = lazy(() => import("./pages/EpsCalculator").then((m) => ({ default: m.EpsCalculatorPage })));
const Account = lazy(() => import("./pages/Account").then((m) => ({ default: m.Account })));
const Dashboard = lazy(() => import("./pages/Dashboard").then((m) => ({ default: m.Dashboard })));
const Console = lazy(() => import("./pages/Console").then((m) => ({ default: m.Console })));
const IpoPage = lazy(() => import("./pages/Ipo").then((m) => ({ default: m.IpoPage })));
const BlockBulkDealsPage = lazy(() => import("./pages/BlockBulkDeals").then((m) => ({ default: m.BlockBulkDealsPage })));   // task #751 E1: the deals' Markets page
const DealsRedirect = lazy(() => import("./pages/Deals").then((m) => ({ default: m.DealsRedirect })));   // /deals -> /markets/block-bulk-deals (tasks #727, #751)
const IpoAllRedirect = lazy(() => import("./pages/IpoHistory").then((m) => ({ default: m.IpoAllRedirect })));   // task #329: /ipo/all -> /ipo?view=all
const IpoDocumentPage = lazy(() => import("./pages/IpoDocument"));   // task #927
const IpoReportPage = lazy(() => import("./pages/IpoReport").then((m) => ({ default: m.IpoReportPage })));
const StatusPage = lazy(() => import("./pages/Status").then((m) => ({ default: m.StatusPage })));
const ConcallMonitorPage = lazy(() => import("./pages/ConcallMonitor").then((m) => ({ default: m.ConcallMonitorPage })));
const ResultsPage = lazy(() => import("./pages/Results").then((m) => ({ default: m.ResultsPage })));
const QuarterResultsPage = lazy(() => import("./pages/QuarterResults").then((m) => ({ default: m.QuarterResultsPage })));
const NewsPage = lazy(() => import("./newsFilings/NewsFilingsPage").then((m) => ({ default: m.NewsFilingsPage })));   // task #752: the News & filings developer pack (News sentiments merged in)
const TimelineRedirect = lazy(() => import("./newsFilings/NewsFilingsPage").then((m) => ({ default: m.TimelineRedirect })));   // task #752: /timeline(/SYMBOL) -> /news(?co=SYMBOL)
// task #535: the FinLit News Journal (world and market news written by the team, beside the live exchange feed)
const NewsJournalPage = lazy(() => import("./pages/NewsJournal").then((m) => ({ default: m.NewsJournalPage })));
const NewsJournalPostPage = lazy(() => import("./pages/NewsJournal").then((m) => ({ default: m.NewsJournalPostPage })));
const DataStoriesPage = lazy(() => import("./datastory/DataStory").then((m) => ({ default: m.DataStoriesPage })));   // task #787: FinLit's monthly data stories
const DataStoryPage = lazy(() => import("./datastory/DataStory").then((m) => ({ default: m.DataStoryPage })));
const WorldSourcesPage = lazy(() => import("./pages/WorldSources").then((m) => ({ default: m.WorldSourcesPage })));   // Global Desk Part 0 (docs/WORLD.md)
const WorldDriversPage = lazy(() => import("./pages/WorldDrivers").then((m) => ({ default: m.WorldDriversPage })));   // Global Desk Part 9 (docs/WORLD.md, task #580)
const WorldGaugesPage = lazy(() => import("./pages/WorldGauges").then((m) => ({ default: m.WorldGaugesPage })));   // Global Desk Part 26 (task #581)
const WorldMarketsPage = lazy(() => import("./pages/WorldMarkets").then((m) => ({ default: m.WorldMarketsPage })));   // Global Desk Part 7 (task #588)
const WorldMethodologyPage = lazy(() => import("./pages/WorldMethodology").then((m) => ({ default: m.WorldMethodologyPage })));   // Global Desk Part 12 (task #637)
const WorldCalendarPage = lazy(() => import("./pages/WorldCalendar").then((m) => ({ default: m.WorldCalendarPage })));   // Global Desk Part 8 (docs/WORLD.md, task #582)
const WorldBriefPage = lazy(() => import("./pages/WorldBrief").then((m) => ({ default: m.WorldBriefPage })));   // Global Desk Part 11 (docs/WORLD.md D89-D92, task #641)
const WorldDeskPage = lazy(() => import("./pages/WorldDesk").then((m) => ({ default: m.WorldDeskPage })));   // Global Desk Part 6 (docs/WORLD.md, task #591)
const WorldStoryPage = lazy(() => import("./pages/WorldStory").then((m) => ({ default: m.WorldStoryPage })));
const WorldSectorsPage = lazy(() => import("./pages/WorldSectors").then((m) => ({ default: m.WorldSectorsPage })));   // Global Desk Part 17 (docs/WORLD.md D93-D96, task #642)
const WorldAlertsPage = lazy(() => import("./pages/WorldAlerts").then((m) => ({ default: m.WorldAlertsPage })));   // Global Desk Part 19 (docs/WORLD.md D117-D120, task #648)
const WorldDigestPage = lazy(() => import("./pages/WorldDigest").then((m) => ({ default: m.WorldDigestPage })));
const DocumentsPage = lazy(() => import("./pages/Documents").then((m) => ({ default: m.DocumentsPage })));
import { AlertsRoute, SentAlertsRoute } from "./alerts2/routes";
const BriefPage = lazy(() => import("./pages/Brief").then((m) => ({ default: m.BriefPage })));   // task #831 (FinLit AI D10): the morning brief
const ForumPage = lazy(() => import("./pages/Forum").then((m) => ({ default: m.ForumPage })));
const EtfListPage = lazy(() => import("./pages/Etfs").then((m) => ({ default: m.EtfListPage })));
const EtfDetailPage = lazy(() => import("./pages/Etfs").then((m) => ({ default: m.EtfDetailPage })));
const EtfComparePage = lazy(() => import("./pages/Etfs").then((m) => ({ default: m.EtfComparePage })));
const EtfVsIndexPage = lazy(() => import("./pages/Etfs").then((m) => ({ default: m.EtfVsIndexPage })));
const FundListPage = lazy(() => import("./pages/Funds").then((m) => ({ default: m.FundListPage })));
const FundDetailPage = lazy(() => import("./mf/report/FundReport").then((m) => ({ default: m.FundReportPage })));   // task #546: the MF report pack
const FundSimilarPage = lazy(() => import("./pages/FundSimilar").then((m) => ({ default: m.FundSimilarPage })));   // task #473
const FundComparePage = lazy(() => import("./pages/Funds").then((m) => ({ default: m.FundComparePage })));
const IpoYearPage = lazy(() => import("./pages/IpoYear").then((m) => ({ default: m.IpoYearPage })));   // task #921 part C
const FundHousePage = lazy(() => import("./pages/FundHouse").then((m) => ({ default: m.FundHousePage })));   // task #921
const FundInsightsPage = lazy(() => import("./pages/FundInsights").then((m) => ({ default: m.FundInsightsPage })));
const SipPulsePage = lazy(() => import("./sippulse/SipPulse").then((m) => ({ default: m.SipPulsePage })));   // task #550
const Admin = lazy(() => import("./pages/Admin").then((m) => ({ default: m.Admin })));
const AdminLogin = lazy(() => import("./pages/Admin").then((m) => ({ default: m.AdminLogin })));
const NewsReviewPage = lazy(() => import("./alerts2/NewsReview").then((m) => ({ default: m.NewsReviewPage })));
const CommunityPostsPage = lazy(() => import("./alerts2/CommunityPosts").then((m) => ({ default: m.CommunityPostsPage })));
const FeedbackInbox = lazy(() => import("./pages/FeedbackInbox").then((m) => ({ default: m.FeedbackInbox })));

const Fallback = () => <PageLoading label="Loading the page" route />;

export default function App() {
  const [search, setSearch] = useState(false);
  return (
    <>
    <UpdateBanner />
    <Suspense fallback={<Fallback />}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Home />} />   {/* the landing page first, on a phone too (owner, 25 Nov 2026); Markets today is the Markets tab */}
          <Route element={<AppShell />}>
            <Route path="research" element={<><Research onSearch={() => setSearch(true)} /><SearchPalette open={search} onClose={() => setSearch(false)} /></>} />
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="markets" element={<MarketsToday />} />
            <Route path="markets/seasonality" element={<SeasonalityPage />} />
            <Route path="markets/block-bulk-deals" element={<BlockBulkDealsPage />} />{/* task #751 E1: Block and Bulk Deals, public */}
            <Route path="tools" element={<AllToolsPage />} />
            <Route path="calculators" element={<CalculatorsHubPage />} />
            <Route path="methodology" element={<MethodologyHubPage />} />
            <Route path="editorial-policy" element={<EditorialPolicyPage />} />{/* task #679 (S11): how FinLit makes and checks what it publishes */}
            <Route path="corrections" element={<CorrectionsPage />} />
            <Route path="data-sources" element={<DataSourcesPage />} />
            <Route path="screener" element={<Screener />} />
            <Route path="query-builder" element={<QueryBuilder />} />
            <Route path="ai" element={<Navigate to="/?ask=1" replace />} />{/* task #876: /ai opens FinLit AI's panel (the server sends /ai?q=... to /?ask=1&q=...) */}
            <Route path="baskets" element={<Navigate to="/query-builder?view=baskets" replace />} />{/* founder, 25 Nov 2026: My baskets is on the Query builder page */}
            {/* task #283: the Basic stock screener is retired with its score; an old link (any query string) opens the Advanced stock screener. The server answers 301 too (finlit/seo.py REDIRECTS). */}
            <Route path="score-screener" element={<Navigate to="/advanced-score-screener" replace />} />
            <Route path="advanced-score-screener" element={<><ProviderPageNote wrap /><AdvancedScoreScreener /></>} />{/* task #923 */}
            {/* task #394 re-check (28 Nov): "/screener/advanced" (typed in the founder's check) opens the Advanced stock screener, not "page not found" */}
            <Route path="screener/advanced" element={<Navigate to="/advanced-score-screener" replace />} />
            <Route path="premium" element={<PremiumHub />} />
            <Route path="premium/markets" element={<MarketsPage />} />
            {/* Task #317 (developer file 23): Company financials is off the site; its old address goes to the Company report (a 301 on the server). */}
            <Route path="premium/fundamentals" element={<Navigate to="/research" replace />} />
            {/* Option chain: off for now (task #213); old links land on the Gold dashboards. The page (pages/OptionChain.tsx), /api/options and the option lot-size job stay, so it can come back by restoring this route and its nav entry. */}
            <Route path="premium/options" element={<Navigate to="/premium" replace />} />
            <Route path="premium/report" element={<PremiumReportPage />} />
            <Route path="premium/report/:symbol" element={<PremiumReportPage />} />
            <Route path="prism" element={<PrismPage />} />
            <Route path="prism/:symbol" element={<PrismPage />} />
            <Route path="compare" element={<Compare />} />
            <Route path="graphs" element={<GraphStudio />} />
            <Route path="graphs/advanced" element={<Navigate to="/graphs/advanced/valuation" replace />} />
            <Route path="graphs/advanced/:section" element={<AdvancedCharts />} />
            <Route path="etfs" element={<EtfListPage />} />
            <Route path="etfs/compare" element={<EtfComparePage />} />
            <Route path="etfs/compare-index-funds" element={<EtfVsIndexPage />} />
            <Route path="etfs/:symbol" element={<EtfDetailPage />} />
            {/* Task #317 (developer file 23): Commodity prices is off the site; its old address goes to India economy (a 301 on the server). */}
            <Route path="team" element={<Navigate to="/about" replace />} />{/* task #784: the team is on the About page (seo.REDIRECTS) */}
            <Route path="commodities" element={<Navigate to="/macro" replace />} />
            <Route path="fund-score-screener" element={<FundScoreScreener />} />
            <Route path="methodology/mf-score" element={<MfScoreMethod />} />
            <Route path="funds" element={<FundListPage />} />
            <Route path="funds/screener" element={<MfScreener />} />
            <Route path="funds/compare" element={<FundComparePage />} />
            <Route path="funds/insights" element={<FundInsightsPage />} />
            <Route path="sip-pulse" element={<SipPulsePage />} />
            <Route path="funds/:id" element={<FundDetailPage />} />
            <Route path="funds/house/:slug" element={<FundHousePage />} />{/* task #921: a fund house and its funds */}
            <Route path="funds/:id/similar" element={<FundSimilarPage />} />
            <Route path="watchlist" element={<WatchlistPage />} />
            <Route path="dcf-calculator" element={<DcfPage />} />
            <Route path="dcf" element={<MovedTo to="/dcf-calculator" />} />{/* task #665 part 5: the address says what it is; the server answers /dcf with a 301 (seo.KEEP_QUERY) */}
            <Route path="reverse-valuation" element={<ReverseValuationPage />} />
            <Route path="outlook" element={<OutlookIndexPage />} />
            <Route path="outlook/:symbol" element={<OutlookPage />} />
            <Route path="research/data" element={<DataStoriesPage />} />
            <Route path="research/data/:slug" element={<DataStoryPage />} />
            <Route path="research/stress-lab" element={<StressLabIndexPage />} />
            <Route path="superinvestors" element={<SuperinvestorsPage />} />
            <Route path="discover/*" element={<DiscoveryPage />} />
            <Route path="discovery" element={<DiscoveryRedirect />} />
            <Route path="superinvestors/name/:key" element={<SuperinvestorNamePage />} />
            <Route path="superinvestors/:key" element={<SuperinvestorPage />} />
            <Route path="research/stress-lab/:symbol" element={<StressLabPage />} />
            <Route path="eps-calculator" element={<EpsCalculatorPage />} />
            <Route path="sip-calculator" element={<SipCalculator />} />
            <Route path="xirr-calculator" element={<XirrCalculator />} />
            <Route path="sharpe-ratio-calculator" element={<SharpeRatioCalculator />} />
            <Route path="sortino-ratio-calculator" element={<SortinoRatioCalculator />} />
            <Route path="my-investments" element={<PortfolioRoute page="all" />} />
            <Route path="my-investments/report" element={<ReportRoute />} />
            <Route path="holdings" element={<PortfolioRoute page="equity" />} />
            <Route path="mf-portfolio" element={<PortfolioRoute page="mf" />} />
            <Route path="etf-portfolio" element={<PortfolioRoute page="etf" />} />
            <Route path="alerts" element={<AlertsRoute />} />
            <Route path="alerts/sent" element={<SentAlertsRoute />} />{/* task #958: the new Alerts feature, behind the switch alerts_v2 (off by default); "/alerts" stays today's page while it is off */}
            <Route path="brief" element={<BriefPage />} />
            <Route path="forum/*" element={<ForumPage />} />
            <Route path="ipo" element={<IpoPage />} />
            <Route path="ipo/all" element={<IpoAllRedirect />} />
            <Route path="deals" element={<DealsRedirect />} />
            <Route path="ipo/year/:year" element={<IpoYearPage />} />{/* task #921: a year of IPOs */}
            <Route path="ipo/:id/drhp" element={<IpoDocumentPage />} />{/* task #927: the offer document, read on our own page */}
            <Route path="ipo/:id" element={<IpoReportPage />} />
            <Route path="status" element={<StatusPage />} />
            <Route path="concalls" element={<ConcallMonitorPage />} />
            <Route path="macro" element={<MacroPage />} />
            <Route path="sectors" element={<SectorPagesRoute page="pulse" />} />
            <Route path="sectors/rotation" element={<SectorPagesRoute page="rot" />} />
            <Route path="sector-rotation" element={<Navigate to="/sectors/rotation" replace />} />{/* task #449 Gold check: the stock page linked here until 29 Nov 2026 */}
            <Route path="sectors/:slug" element={<SectorIndustryPage />} />
            <Route path="learn/sector-rotation" element={<LearnSectorRotationPage />} />
            <Route path="learn/sector-signals" element={<LearnSectorSignalsPage />} />
            <Route path="learn/fno-academy" element={<FnoAcademyPage />} />   {/* Learn > F&O Academy (docs/TRADING-LAB.md "F&O Academy") */}
            <Route path="learn/fno-academy/:slug" element={<FnoAcademyPage />} />
            <Route path="learn/paths" element={<LearningPathsPage />} />   {/* task #786: five ordered paths through the glossary (seo.render_paths_hub) */}
            <Route path="learn/paths/:slug" element={<LearningPathsPage />} />
            <Route path="learn" element={<LearnHubPage />} />   {/* task #640: FinLit Learn docs (learn/) */}
            <Route path="learn/sectors" element={<Navigate to="/learn" replace />} />{/* task #640: a family has no page of its own (seo.REDIRECTS) */}
            <Route path="learn/economy" element={<Navigate to="/learn" replace />} />
            <Route path="learn/indices" element={<Navigate to="/learn" replace />} />{/* task #723: the index docs and the tool guides, the same way */}
            <Route path="learn/tools" element={<Navigate to="/learn" replace />} />
            <Route path="learn/sectors/*" element={<LearnDocPage />} />
            <Route path="learn/economy/*" element={<LearnDocPage />} />
            <Route path="learn/indices/*" element={<LearnDocPage />} />
            <Route path="learn/tools/*" element={<LearnDocPage />} />
            <Route path="fii-dii" element={<FiiDiiPage />} />
            <Route path="results" element={<ResultsPage />} />
            <Route path="results/quarter" element={<QuarterResultsPage />} />
            <Route path="news" element={<NewsPage />} />
            <Route path="news/journal" element={<NewsJournalPage />} />
            <Route path="news/journal/:slug" element={<NewsJournalPostPage />} />
            <Route path="world" element={<WorldDeskPage />} />{/* Global Desk Part 6: the desk itself (behind world_desk for members) */}
            <Route path="world/story/:id" element={<WorldStoryPage />} />{/* Global Desk Part 6: one story (behind world_desk for members) */}
            <Route path="world/sources" element={<WorldSourcesPage />} />{/* Global Desk Part 0: every source the desk reads, the AI note and Report a problem */}
            <Route path="world/drivers" element={<WorldDriversPage />} />{/* Global Desk Part 9: the driver library (behind world_desk for members) */}
            <Route path="world/drivers/:code" element={<WorldDriversPage />} />
            <Route path="world/methodology" element={<WorldMethodologyPage />} />{/* Global Desk Part 12: methodology, lane freshness, the gold set's scores and the corrections log */}
            <Route path="world/gauges" element={<WorldGaugesPage />} />{/* Global Desk Part 26: the gauges FinLit works out, each with its inputs */}
            <Route path="world/markets" element={<WorldMarketsPage />} />{/* Global Desk Part 7: the world markets screen, public */}
            <Route path="world/sectors" element={<WorldSectorsPage />} />{/* Global Desk Part 17: sector heat and the analog explorer (world_desk, then the Gold tier) */}
            <Route path="world/calendar" element={<WorldCalendarPage />} />{/* Global Desk Part 8: the economic calendar and world macro tiles (behind world_desk for members) */}
            <Route path="world/brief" element={<WorldBriefPage />} />{/* Global Desk Part 11: the India pre-open brief and evening wrap (behind world_desk for members; full edition for Gold and Platinum) */}
            <Route path="world/alerts" element={<WorldAlertsPage />} />{/* Global Desk Part 19: saved feeds, alerts and preferences (members; world_desk, then world_alerts) */}
            <Route path="world/digest" element={<WorldDigestPage />} />{/* Global Desk Part 19: the exposure digest (members; world_desk and world_alerts) */}
            <Route path="documents" element={<DocumentsPage />} />
            {/* task #752: News sentiments (task #470, #709) is part of News & filings now: /timeline opens /news, /timeline/<SYMBOL> opens it filtered to
                that company (/news?co=SYMBOL), with the company's own filings section below */}
            <Route path="timeline" element={<TimelineRedirect />} />
            <Route path="timeline/:symbol" element={<TimelineRedirect />} />
            <Route path="companies" element={<CompaniesPage />} />
            <Route path="companies/:letter" element={<CompaniesPage />} />
            <Route path="research-reports" element={<ResearchReports />} />
            <Route path="glossary" element={<GlossaryPage />} />
            <Route path="glossary/:id" element={<GlossaryPage />} />
            <Route path="filing/:id/:page" element={<FilingPage />} />
            <Route path="browser-extension" element={<BrowserExtensionPage />} />
            <Route path="account" element={<Account />} />
            <Route path="account/:tab" element={<Account />} />
            <Route path="console" element={<Console />} />
            <Route path="lab" element={<TradingLabPage />} />   {/* Trading Lab: admin-granted access (docs/TRADING-LAB.md) */}
            <Route path="lab/flow" element={<OrderFlowPage />} />   {/* Trading Lab > Order Flow (docs/TRADING-LAB.md) */}
            {/* task #310 part D (04-navigation.md): the company report has the same left menu as every other tool page */}
            <Route path="stocks/:symbol" element={<StockPage />} />
          </Route>
          <Route path="plans" element={<PlansPage />} />
          <Route path="pricing" element={<Navigate to="/plans" replace />} />
          <Route path="faq" element={<FaqsPage />} />
          <Route path="services" element={<Services />} />
          <Route path="about" element={<About />} />
          <Route path="mcp" element={<ConnectAIPage />} />
          <Route path="why-we-exist" element={<Why />} />
          <Route path="leadership-label" element={<LeadershipLabelPage />} />
          <Route path="contact" element={<Contact />} />
          <Route path="feedback" element={<FeedbackPage />} />
          <Route path="portfolio" element={<Portfolio />} />
          <Route path="blog" element={<Blog />} />
          <Route path="blog/:slug" element={<BlogPost />} />
          <Route path="legal/:doc" element={<Legal />} />
          <Route path="login" element={<Login />} />
          <Route path="unsubscribe" element={<Unsubscribe />} />
          <Route path="verify-email" element={<VerifyEmail />} />
          <Route path="forgot-password" element={<ForgotPassword />} />
          <Route path="reset-password" element={<ResetPassword />} />
          <Route path="admin" element={<Admin />} />
          <Route path="admin/login" element={<AdminLogin />} />
          <Route path="admin/feedback" element={<FeedbackInbox />} />
          <Route path="admin/community" element={<CommunityPostsPage />} />   {/* task #958: the texts for the WhatsApp Community, posted by a person */}
          <Route path="admin/alerts-news" element={<NewsReviewPage />} />   {/* task #958: the team approves company news before it is sent */}
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
    </>
  );
}

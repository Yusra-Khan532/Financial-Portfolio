"""Cheap questions the supervisor asks before it starts an expensive job: is there anything to do? (True/False; an error means unknown, so the job follows its clock)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, Optional

BEHIND_SHARE = 0.02      # more than 2% of the reports behind the newest session = work to do (a few companies Dhan has no candles for are normal)


def build(store: Any) -> Dict[str, Callable[[], Awaitable[Optional[bool]]]]:
    async def technicals() -> Optional[bool]:
        from ..prism_technical import current_target, no_newer
        target = await current_target(store.redis, datetime.now(timezone.utc))
        async with store.pool.acquire() as conn:
            total = await conn.fetchval("SELECT count(DISTINCT symbol) FROM prism_reports")
            behind = await conn.fetch("SELECT symbol FROM (SELECT symbol, min(COALESCE(card->>'technicalBarDate', report #>> '{technicalAssessment,asOf}')) AS bar "
                                         "FROM prism_reports GROUP BY symbol) t WHERE bar IS NULL OR bar < $1", target.isoformat())
        # the companies already asked for this session, with nothing newer, are no work (about a fifth of the reports: with them it was always true)
        asked = await no_newer(store.redis, [r["symbol"] for r in behind], target)
        return bool(total) and (len(behind) - len(asked)) / total > BEHIND_SHARE

    async def prism() -> Optional[bool]:
        from .. import prism as prism_mod
        # 1 Dec 2026: the companies left out after a failed calculation are left out here too (it used to pass [], so one company that could not be
        # rated kept the probe true and the job restarting every few minutes, each time making the FinEdge capture step aside)
        return bool(await prism_mod._pending(store, "consolidated", 7, 1, await prism_mod.failed_skip(store.redis, "consolidated")))

    async def ath() -> Optional[bool]:
        async with store.pool.acquire() as conn:   # a company with a stored report but no stored all-time high
            return bool(await conn.fetchval("SELECT EXISTS (SELECT 1 FROM (SELECT DISTINCT symbol FROM snapshots WHERE section = 'price-MAX') s "
                                            "LEFT JOIN price_history_long h ON h.symbol = s.symbol WHERE h.symbol IS NULL OR h.ath IS NULL)"))

    async def candles() -> Optional[bool]:
        from .. import candles as candles_mod   # task #394: Dhan has a session (confirmed by the technicals run) the candle store does not hold yet
        return await candles_mod.has_new_session(store)

    async def presets() -> Optional[bool]:
        from ..presets import listday   # task #394: the candles hold a newer list day than the lists were built on (the charts moved, the lists must too)
        return await listday.has_work(store)

    async def watchlist_prices() -> Optional[bool]:
        from .. import watchprices   # task #408: a watchlist entry without an added price whose close is already stored
        return await watchprices.has_work(store)

    async def peer_labels() -> Optional[bool]:
        from .. import peerlabels   # task #409: the weekly peer-label record is still empty and there are stored weekly readings to build it from
        return await peerlabels.needs_rebuild(store)

    async def price_sections() -> Optional[bool]:
        from .. import price_sections as ps   # task #394: candles were stored after the charts were last rewritten
        return await ps.has_work(store)

    async def scores_live() -> Optional[bool]:
        from .. import scorelive
        return await scorelive.has_work(store)

    async def macro_outlook() -> Optional[bool]:
        from ..macro_outlook import store as mo
        return await mo.has_new_data(store)

    async def discovery() -> Optional[bool]:
        from ..discovery import service as discovery_service   # the last run stopped with presentations it never reached
        return await discovery_service.has_work(store)

    async def stress() -> Optional[bool]:
        from ..stress import service as stress_service      # the last run stopped at its time cap with covered companies it never reached
        return await stress_service.has_work(store)

    async def eod_candles() -> Optional[bool]:
        from .. import eod_bhav   # today's end-of-day file of NSE or BSE is not loaded yet (16:30 to 23:30 IST on weekdays)
        return await eod_bhav.has_work(store)

    async def scores_export() -> Optional[bool]:
        from .. import scores_export as sx   # the presets job has finished a day that has no export file yet (or, at night, a back-fill day waits)
        return await sx.has_work(store)

    async def basket_changes() -> Optional[bool]:
        from ..screener import basket_log   # task #621 part F: the presets job has finished a day that some saved basket has no run for yet
        return await basket_log.has_work(store)

    async def commodity_history() -> Optional[bool]:
        from .. import commodity_history as ch   # task #460: a commodity with a listed MCX contract not brought up to date in this job day
        return await ch.has_work(store)

    async def lab_scanner() -> Optional[bool]:
        from ..lab import scanner   # the candle store holds a newer session than the latest Setup scanner run was made on
        return await scanner.has_work(store)

    async def sectors_view() -> Optional[bool]:
        # task #192: the live sector set was built before the Sectors view existed; the sector job adds it in a few minutes (only in its weekend-night hours)
        import asyncio
        from .. import sector_data as sd
        rel = await asyncio.to_thread(sd.live_release)
        return bool(rel) and not await asyncio.to_thread(lambda: (rel / sd.LEVELS_DIR / "sectors" / "_board.json").is_file())

    async def breadth() -> Optional[bool]:
        from .. import breadth as br   # Phase 2 pack 01: the live sector board holds a session the market-breadth tables do not
        return await br.has_work(store)

    async def rotation_sets() -> Optional[bool]:
        from .. import rotation_sets as rs   # Phase 2 pack 02: the live sector board holds a session the rotation-set tables do not
        return await rs.has_work(store)

    async def learn_docs() -> Optional[bool]:
        from ..learn import loader as learn_loader   # task #640 rework: the sector board holds a session the Learn docs are not stamped with yet
        return await learn_loader.has_work(store)

    async def learn_facts() -> Optional[bool]:
        from ..learn import nightfacts   # A14: a deep report's facts not worked out since the docs' last nightly write
        return await nightfacts.has_work(store)

    async def finedge_capture() -> Optional[bool]:
        from .. import finedge_capture as fc   # a FinEdge request is waiting, or the weekly plan refresh or 1% re-check is due
        return await fc.has_work(store)

    async def finedge_capture_behind() -> Optional[bool]:
        from .. import finedge_capture as fc   # 23 Dec 2026 (for #899): the capture's lead on the pace line is under CAPTURE_LANE_FLOOR_H
        return await fc.behind(store)

    async def finedge_export() -> Optional[bool]:
        from .. import finedge_capture as fc   # an export is half-way, or the capture queue is empty with answers newer than the last export
        return await fc.export_due(store)

    async def doc_history() -> Optional[bool]:
        from .. import dochistory   # task #560: a history filing waits to be read, or the stored feed holds filings the index has not read
        return await dochistory.has_work(store)

    async def results_waiting() -> Optional[bool]:
        from .. import results   # 24 Dec 2026: a declared result waiting to be read (the results job's own rule; Job.work_probe of results)
        return await results.waiting(store)

    async def ai_h2h_check() -> Optional[bool]:
        from ..ask import irisjob   # task #566: the head-to-head set is due (changed, 7 days old, or never asked by the job) and no other check is asking
        return await irisjob.has_work(store)

    async def ai_recheck() -> Optional[bool]:
        from ..ask import recheckjob   # task #867: the recheck set is due (a deploy, a week, or never asked by the job), in the quiet hours, no other check asking
        return await recheckjob.has_work(store)

    async def company_docs() -> Optional[bool]:
        from .. import company_docs as cd   # task #807: a listed company has no document yet, or one older than 20 hours
        return await cd.has_work(store)

    async def connection_map() -> Optional[bool]:
        from .. import connections   # task #811: no connection built in the last 20 hours (and there are filing passages)
        return await connections.has_work(store)

    async def ai_never_dead_end() -> Optional[bool]:
        from ..ask import drill   # task #771: tonight's drill has not run yet (India day)
        return await drill.has_work(store)

    async def data_shadow() -> Optional[bool]:
        from .. import data_source   # Part 13: a dataset is in shadow, the platform key is set, it is night and tonight's comparison is not finished
        return await data_source.has_work(store)

    async def report_pdfs() -> Optional[bool]:
        from .. import report_job   # Part 13R: an administrator queued a company's report PDFs
        return await report_job.has_work(store)

    async def flows() -> Optional[bool]:
        from .. import flows as flows_mod   # task #564: one catch-up run keeps NSDL's own figures beside NSE's; afterwards the probe says no for good
        return await flows_mod.needs_refill(store)

    async def world_calendar() -> Optional[bool]:
        from ..world import calendar as world_cal   # Part 8: a scheduled release is inside its 35-minute window and its figure is not stored yet
        return await world_cal.has_work(store)

    async def world_brief() -> Optional[bool]:
        from ..world import brief as world_brief_mod   # Part 11: an edition is owed now (morning 07:50-15:30, evening from 20:30 IST) and not stored
        return await world_brief_mod.has_work(store)

    async def doc_index() -> Optional[bool]:
        from ..ask import passages   # task #615: a kept document without passages, or (with the key) a passage without its meaning
        from ..config import get_settings
        return await passages.has_work(store, getattr(get_settings(), "perplexity_api_key", ""))

    async def own_embed() -> Optional[bool]:
        from ..ask import ownvec     # task #759: the model is in the image and a Learn section or a passage waits for our vector
        from ..world.offload.embed_tasks import server_job_plan   # task #899: the free pieces the offload covers do not count
        return await ownvec.has_work(store, (await server_job_plan(store))["learnMode"])

    async def promise_tracker() -> Optional[bool]:
        from ..ask import promises   # task #839: the promise tracker did not run in the last 20 hours
        return await promises.has_work(store)

    async def ask_cards() -> Optional[bool]:
        from ..ask import cards      # task #767: the most-asked questions' answer cards were not built in the last 20 hours
        return await cards.has_work(store)

    async def filing_day() -> Optional[bool]:
        from .. import filingday     # task #768: new filings in the feed, a filing to read, or a kept filing waiting for its What changed line
        return await filingday.has_work(store)

    async def world_lines() -> Optional[bool]:
        from .. import world_lines as wl     # task #828: a story the gate kept since the last world line, or lines to hold after the desk closed
        return await wl.has_work(store)

    async def filing_feed() -> Optional[bool]:
        from .. import filingfeed   # task #773: today's announcement count is more than an hour old
        return await filingfeed.has_work(store)

    async def doc_articles_local() -> Optional[bool]:
        from ..ask import articles_local   # plan F3: a kept document without its local article (or by older rules)
        return await articles_local.has_work(store)

    async def filing_lines() -> Optional[bool]:
        from .. import filing_lines as fl   # task #793: a stored filing has no line yet (or one by older rules)
        return await fl.has_work(store)

    async def doc_articles() -> Optional[bool]:
        from ..ask import articles   # task #620: a kept document without its article, within today's cap (and with the key)
        from ..config import get_settings
        return await articles.has_work(store, getattr(get_settings(), "anthropic_api_key", ""))

    async def doc_kpis() -> Optional[bool]:
        from ..ask import kpis       # task #763: the statement rows are due today, or a document of the five industries waits (with the key)
        from ..config import get_settings
        return await kpis.has_work(store, getattr(get_settings(), "anthropic_api_key", ""))

    async def kpi_registry() -> Optional[bool]:
        from ..kpireg import service as kpireg   # task #887: a kept bank results filing not read by this reader version
        from ..kpireg import ops_results as kpiops   # task #887 (A14): or a document of a company no registry reader covers
        return await kpireg.has_work(store) or await kpiops.has_work(store)

    async def company_mix() -> Optional[bool]:
        from ..kpireg import mix as kpimix   # task #889: a kept results filing not read by this segment reader version
        return await kpimix.has_work(store)

    async def brsr() -> Optional[bool]:
        from ..kpireg import esg as kpiesg   # task #888: a kept annual report not read by this BRSR reader version
        return await kpiesg.has_work(store)
    async def results_reader() -> Optional[bool]:
        from ..resultsread import store as rstore   # task #923: a kept results filing not read by this results reader version
        return await rstore.has_work(store)

    async def reported_eps() -> Optional[bool]:
        from ..repeps import service as repeps   # task #896: a kept results filing or annual report not read by this reader version
        return await repeps.has_work(store)

    async def alerts2_market() -> Optional[bool]:
        from ..alerts2 import jobs as alerts2   # task #958: market hours, and an alert on a price is set by a member the feature is open to
        return await alerts2.market_due(store)

    async def alerts2_hourly() -> Optional[bool]:
        from ..alerts2 import jobs as alerts2   # task #958: 8:00 to 22:00 IST, and the feature is open to somebody
        return await alerts2.hourly_due(store)

    async def alerts2_news() -> Optional[bool]:
        from ..alerts2 import news   # task #958: a filing that is not sorted yet, a file to read, or approved news to send
        return await news.due(store)

    async def alerts2_send() -> Optional[bool]:
        from ..alerts2 import deliver   # task #958: a WhatsApp message is due, and Meta's keys are set
        return await deliver.due(store)

    async def news_sentiment() -> Optional[bool]:
        from ..world.offload.sentiment_tasks import server_job_plan   # task #899: no every-3-hours run while the offload covers it all
        return False if (await server_job_plan(store))["action"] == "skip" else None

    return {"alerts2-market": alerts2_market, "alerts2-hourly": alerts2_hourly, "alerts2-news": alerts2_news, "alerts2-send": alerts2_send, "news-sentiment": news_sentiment, "breadth": breadth, "rotation-sets": rotation_sets, "learn-docs": learn_docs, "learn-facts": learn_facts, "doc-articles": doc_articles, "doc-articles-local": doc_articles_local, "filing-lines": filing_lines, "filing-feed": filing_feed, "world-lines": world_lines, "filing-day": filing_day, "doc-kpis": doc_kpis, "kpi-registry": kpi_registry, "company-mix": company_mix, "reported-eps": reported_eps, "results-reader": results_reader, "world-calendar": world_calendar, "world-brief": world_brief, "flows": flows, "report-pdfs": report_pdfs, "data-shadow": data_shadow, "finedge-capture": finedge_capture, "finedge-capture-behind": finedge_capture_behind, "finedge-export": finedge_export, "sectors-view": sectors_view, "macro-outlook": macro_outlook, "technicals": technicals, "prism": prism, "ath": ath, "candles": candles, "presets": presets, "watchlist-prices": watchlist_prices, "eod-candles": eod_candles, "peer-labels": peer_labels, "price-sections": price_sections, "scores-live": scores_live, "stress": stress, "discovery": discovery, "doc-history": doc_history, "ai-h2h-check": ai_h2h_check, "results-waiting": results_waiting, "ai-recheck": ai_recheck, "doc-index": doc_index, "own-embed": own_embed, "ask-cards": ask_cards, "promise-tracker": promise_tracker, "scores-export": scores_export, "commodity-history": commodity_history, "lab-scanner": lab_scanner, "basket-changes": basket_changes, "ai-never-dead-end": ai_never_dead_end, "connection-map": connection_map, "company-docs": company_docs, "brsr": brsr}

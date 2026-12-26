"""Task #923: a block of columns whose dates are followed by a status line ("Unaudited Unaudited"), as Sun Pharma's Sep 2026 filing prints
them, is put back beside the rows (pl.stitch_blocks). Only lines of status words are passed over; any other line still ends the block, and a
row that prints one figure for two columns still leaves the block out (which column is blank is never guessed). The move to results-pl-4
reads again only the filings results-pl-3 got no profit and loss rows from (store.PENDING)."""
from datetime import date

from test_integration import store  # noqa: F401  (fixture)

from finlit.resultsread import pl
from finlit.resultsread import store as ST

HEAD = ("Statement of Unaudited Standalone Financial Results\nQuarter ended Half Year ended\nParticulars 30.09.2026 30.06. 2026\n"
        "Unaudited Un audited\nRevenue from operations 100.0 90.0\nOther income 10.0 9.0\nTotal income 110.0 99.0\nF\nG\nH\nI\n")


def test_a_status_line_under_the_block_dates_is_passed_over():
    st, cols = pl.stitch_blocks(HEAD + "30.09.2025 30.09.2026\nUnaudited Unaudited\n80.0 190.0\n8.0 19.0\n88.0 209.0\n")
    assert cols == [date(2026, 9, 30), date(2026, 6, 30), date(2025, 9, 30), date(2026, 9, 30)]
    assert "Revenue from operations 100.0 90.0 80.0 190.0" in st and "Total income 110.0 99.0 88.0 209.0" in st


def test_each_block_may_carry_its_own_status_line_and_ocr_spacing():
    text = (HEAD + "30.09.2025 30.09.2026\nUn audited Unaudited\n80.0 190.0\n8.0 19.0\n88.0 209.0\n"
            "30.09.2025 31.03.2026\nUnaudited Audited\n170.0 400.0\n17.0 40.0\n187.0 440.0\n")
    st, cols = pl.stitch_blocks(text)
    assert len(cols) == 6 and cols[-1] == date(2026, 3, 31)
    assert "Total income 110.0 99.0 88.0 209.0 187.0 440.0" in st


def test_a_line_that_is_not_only_status_words_still_ends_the_block():
    assert pl.stitch_blocks(HEAD + "30.09.2025 30.09.2026\nUnaudited Refer note 3\n80.0 190.0\n8.0 19.0\n88.0 209.0\n") is None


def test_a_row_with_one_figure_for_two_columns_still_leaves_the_block_out():
    # Sun Pharma's second cause: "315.3" alone in a block of two columns; the block is 2 lines short, so it is not paired, never guessed
    assert pl.stitch_blocks(HEAD + "30.09.2025 30.09.2026\nUnaudited Unaudited\n80.0 190.0\n8.0\n88.0 209.0\n") is None


def test_the_reader_version_moved_and_names_the_version_it_reads_after():
    assert pl.READER == "results-pl-4" and pl.READER_PRIOR == "results-pl-3"
    assert ST.JOB_READER.replace(pl.READER + "+", pl.READER_PRIOR + "+", 1) == "results-pl-3+results-bs-1+results-cf-1"


async def test_only_filings_the_prior_version_got_no_profit_and_loss_from_are_read_again(store):  # noqa: F811
    """The move to results-pl-4 changes only tables pl-3 did not recognise, so a filing pl-3 read rows from stays read (its rows kept); one it
    got no profit and loss rows from, or that failed, goes again, as does any filing of an older version or never read (the coordinator, 26 Dec)."""
    prior = ST.JOB_READER.replace(pl.READER + "+", pl.READER_PRIOR + "+", 1)
    cases = {"zz-blk-rows": (prior, "ok", "pl_quarterly"), "zz-blk-half": (prior, "ok", "pl_halfyear"),
             "zz-blk-bsonly": (prior, "ok", "bs"), "zz-blk-none": (prior, "none", None), "zz-blk-failed": (prior, "failed", None),
             "zz-blk-older": ("results-pl-2+results-bs-1+results-cf-1", "ok", "pl_quarterly"), "zz-blk-current": (ST.JOB_READER, "none", None),
             "zz-blk-unread": (None, None, None)}
    async with store.pool.acquire() as conn:
        for link, (reader, status, statement) in cases.items():
            await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, 'ZZBLK', $2, 'r', $3, '[]'::jsonb)",
                               link, ST.KIND, date(2026, 11, 5))
            if reader:
                await conn.execute("INSERT INTO filing_statement_reads (link, symbol, reader, status, kept, dropped) VALUES ($1, 'ZZBLK', $2, $3, 5, 1)",
                                   link, reader, status)
            if statement:
                pe = date(2026, 3, 31) if statement in ("pl_halfyear", "bs") else date(2026, 9, 30)
                await conn.execute("INSERT INTO filing_statement_rows (symbol, basis, statement, period_end, row, role, source_link, reader) "
                                   "VALUES ($1, 'standalone', $2, $3, '{}'::jsonb, 'current', $4, 'r')", "ZZBLK" + link[-4:].upper(), statement, pe, link)
        got = {r["link"] for r in await conn.fetch(f"SELECT d.link {ST.PENDING} AND d.link LIKE 'zz-blk-%' LIMIT $3", ST.KIND, ST.JOB_READER, 100,  # nosec B608
                                                     ST.JOB_READER_BANK, ST.JOB_READER_NBFC)}
    assert got == {"zz-blk-bsonly", "zz-blk-none", "zz-blk-failed", "zz-blk-older", "zz-blk-unread"}


async def test_never_read_filings_come_before_the_re_reads_latest_season_largest_company_first(store):  # noqa: F811
    """results-pl-4 never delays a first reading (the coordinator, 26 Dec): every never-read filing is taken before any filing read again; within
    each, the latest season (filed in the last SEASON_DAYS) first, largest company first (listing_quotes, none after those with one), then
    newest; a filing of an older season after the season's (as A13's #2686 orders the KPI readers)."""
    from datetime import timedelta
    today = date.today()
    prior = ST.JOB_READER.replace(pl.READER + "+", pl.READER_PRIOR + "+", 1)
    # link: (symbol, filed days ago, market cap or None, read by the prior version with no rows)
    docs = {"zz-ord-reread-big": ("ZZORDA", 5, 900000.0, True), "zz-ord-new-small": ("ZZORDB", 3, 1000.0, False),
            "zz-ord-new-big": ("ZZORDC", 40, 500000.0, False), "zz-ord-new-nocap": ("ZZORDD", 1, None, False),
            "zz-ord-new-old": ("ZZORDE", 200, 990000.0, False), "zz-ord-reread-small": ("ZZORDF", 2, 10.0, True)}
    async with store.pool.acquire() as conn:
        for link, (sym, ago, cap, reread) in docs.items():
            await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, $2, $3, 'r', $4, '[]'::jsonb)",
                               link, sym, ST.KIND, today - timedelta(days=ago))
            if cap is not None:
                await conn.execute("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET market_cap = $2",
                                   sym, cap)
            if reread:
                await conn.execute("INSERT INTO filing_statement_reads (link, symbol, reader, status) VALUES ($1, $2, $3, 'none')", link, sym, prior)
        got = [r["link"] for r in await conn.fetch(f"SELECT d.link {ST.PENDING} AND d.link LIKE 'zz-ord-%' {ST.ORDER} LIMIT $3",  # nosec B608
                                                   ST.KIND, ST.JOB_READER, 100, ST.JOB_READER_BANK, ST.JOB_READER_NBFC)]
    assert got == ["zz-ord-new-big", "zz-ord-new-small", "zz-ord-new-nocap", "zz-ord-new-old", "zz-ord-reread-big", "zz-ord-reread-small"]

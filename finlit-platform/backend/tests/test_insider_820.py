"""Task #820 (FinLit AI plan A10): insider and SAST trades, first route: the filings already in the feed, read from their PDFs by rules.

The fixtures are the text of eight real filings as pypdf reads them (tests/fixtures/insider/, each with its public source link; PAN, telephone,
e-mail and personal addresses masked): three Regulation 29(2) disclosures (Kamat Hotels, Ducon Infratechnologies, Chembond Chemicals), three
Form C files (Dabur's batch of ESOP forms, Laurus Labs' six purchases, IRIS Business Services' gift) and two Form C files the reader must refuse
(Carborundum Universal's form with an empty "after" column, ONGC Petro additions' scanned form whose cover letter's crores add up by chance).
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from finlit.insider import forms, job
from finlit.jobs.registry import build_jobs
from test_integration import store  # noqa: F401

pg = pytest.mark.integration
FIX = Path(__file__).parent / "fixtures" / "insider"


def _read(name: str) -> forms.Reading:
    d = json.loads((FIX / f"{name}.json").read_text())
    return forms.read(d["plain"], d["layout"])


def test_sast_29_2_rows_are_checked_by_the_form_s_own_sums():
    k = _read("sast_kamat")                       # warrants converted: row (a) adds up, the total (e) does not move
    assert k.form == "sast_29_2" and len(k.trades) == 1
    t = k.trades[0]
    assert (t.direction, t.shares, t.before_shares, t.after_shares, t.checked) == ("acquired", 1253601, 15154326, 16407927, "shares")
    assert (t.before_pct, t.after_pct, t.change_pct) == (61.47, 63.35, 4.83)
    assert t.person == "Mrs. Vidhya V. Kamat" and t.promoter is True and t.how == "conversion" and t.mode == "conversion of warrants"
    assert t.trade_from == date(2024, 3, 7) and t.company == "Kamat Hotels (India) Limited"

    d = _read("sast_ducon").trades[0]             # shares pledged: the change in brackets, the total row (e) adds up
    assert (d.direction, d.shares, d.before_shares, d.after_shares, d.checked) == ("disposed", 6000000, 174249038, 168249038, "shares:total")
    assert d.person == "Arun Govil" and d.how == "pledge" and d.trade_from == date(2023, 1, 13)

    c = _read("sast_chembond").trades[0]          # a badly scanned change ("11 20 1"): the percentages agree, the change is after - before
    assert (c.direction, c.shares, c.before_shares, c.after_shares, c.checked) == ("acquired", 11201, 1294619, 1305820, "percent:total")
    assert c.person == "Visan Holdings Private Limited" and c.mode == "on market" and c.trade_from == date(2019, 8, 13)


def test_form_c_rows_add_up_exactly_or_are_not_kept():
    dab = _read("formc_dabur").trades
    assert [(t.person, t.before_shares, t.shares, t.after_shares) for t in dab] == [
        ("Mukesh Kumar Mishra", 111200, 3500, 114700), ("Anshul Gupta", 11200, 2500, 13700), ("ADARSH SHARMA", 202028, 10000, 212028),
        ("Shree Vardhan", 84570, 1900, 86470)]                       # its nil percentage printed "0" is not the traded count
    assert all(t.how == "esop" and t.category == "employee" and t.promoter is False for t in dab)
    assert dab[0].value_rs == 1965250.0 and (dab[0].trade_from, dab[0].intimated) == (date(2021, 6, 9), date(2021, 6, 10))

    lau = _read("formc_laurus").trades             # six purchases, each one's after is the next one's before
    assert [t.shares for t in lau] == [131162, 59, 315480, 571, 8171, 888]
    assert all(a.after_shares == b.before_shares for a, b in zip(lau, lau[1:]))
    assert {t.person for t in lau} == {"Naga Rani Chava"} and lau[0].value_rs == 58399643.0 and lau[0].trade_from == date(2018, 8, 14)

    iris = _read("formc_iris").trades
    assert [(t.direction, t.shares, t.how, t.mode, t.category) for t in iris] == [("disposed", 100000, "gift", "off market", "promoter")]

    for name in ("formc_cumi_refused", "formc_opal_refused"):
        r = _read(name)
        assert r.form == "pit_form_c" and r.trades == [] and "adds up" in r.refused


def test_nothing_but_the_facts_is_kept():
    for f in FIX.glob("*.json"):
        d = json.loads(f.read_text())
        for t in forms.read(d["plain"], d["layout"]).trades:
            flat = json.dumps(t.__dict__, default=str)
            assert "PAN" not in flat and "@" not in flat and "Address" not in flat
            assert t.shares > 0 and (t.before_shares + t.shares == t.after_shares or t.before_shares - t.shares == t.after_shares)


def test_column_numbers_and_prose_are_not_rows():
    heading = ("FORM C\nSEBI (Prohibition of Insider Trading) Regulations, 2015\n[Regulation 7 (2) read with Regulation 6(2)]\n"
               "Details of change in holding of Securities\n1 2 3 4 5 6 7 8 9 10 11 12 13 14\n")
    assert forms.read_form_c([heading]).trades == []
    cover = ("Dear Sir,\nONGC paid Rs 492 Cr towards CCD-III and Rs 5,615 Cr towards CCD-I, converted into Rs 6107 Cr of shares.\n"
             "Yours faithfully\n")
    assert forms.read_form_c([cover, heading]).trades == []
    row = heading + "Name: Asha Rao PAN: XXXXXXXXXX\nPromoter Equity 1,00,000 1.25% Equity 5,000 4,10,000 Sale Equity 95,000 1.19% 02/12/2026 02/12/2026 03/12/2026 On Market NSE"
    t = forms.read_form_c([row]).trades
    assert [(x.person, x.category, x.direction, x.how, x.shares, x.value_rs, x.trade_from, x.intimated) for x in t] == [
        ("Asha Rao", "promoter", "disposed", "sale", 5000, 410000.0, date(2026, 12, 2), date(2026, 12, 3))]
    assert forms.which("an outcome of the board meeting") is None


def test_the_job_is_registered_light_and_resumable():
    j = {x.name: x for x in build_jobs({})}["insider-trades"]
    assert j.resumable and j.weight_mb == 290 and j.max_runtime_min <= 15   # #899: declared at the gate's measured figure (tests/fixtures/jobs_weights_899.json)
    assert j.args[0] == "insider-trades" and "--max-minutes" in j.args
    assert "insider-trades" in (Path(__file__).parents[2] / "docs" / "JOBS.md").read_text()


class _Fetcher:
    """Serves the fixtures' readings by link; 'refused' links raise the exchange's refusal."""

    def __init__(self, T):
        self.T, self.asked = T, []

    async def pdf(self, url, cap=None):
        self.asked.append(url)
        if url.endswith("/refused_file.pdf"):
            raise self.T.Blocked("nsearchives.nseindia.com refused the request (403)")
        return url.encode()

    async def aclose(self):
        pass


@pg
async def test_the_job_reads_each_filing_once_and_serves_the_rows(store, monkeypatch):  # noqa: F811
    from finlit.earnings import transcripts as T
    from finlit.feed import FILING_SOURCE
    from finlit.insider import api

    monkeypatch.setattr(job, "read_pdf", lambda pdf: _read(pdf.decode().rsplit("/", 1)[1].split(".")[0]))
    today = date.today()
    feed = [("DABUR", "Insider Trading / SAST", "https://nsearchives.nseindia.com/corporate/formc_dabur.pdf"),
            ("KAMATHOTEL", "Insider Trading / SAST", "https://nsearchives.nseindia.com/corporate/sast_kamat.pdf"),
            ("CARBORUNIV", "Insider Trading / SAST", "https://nsearchives.nseindia.com/corporate/formc_cumi_refused.pdf"),
            ("LAURUSLABS", "Insider Trading / SAST", "https://nsearchives.nseindia.com/corporate/refused_file.pdf"),
            ("TCS", "General Updates", "https://nsearchives.nseindia.com/corporate/order_win.pdf")]           # not an insider filing
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE insider_trade, insider_read")
        await conn.execute("DELETE FROM feed_items WHERE dedupe LIKE 'test-820-%'")
        for i, (sym, cat, link) in enumerate(feed):
            await conn.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe) "
                               "VALUES ('news', $1, $2, $2, $3, $4, $5, $1, true, $6)", cat, sym, FILING_SOURCE, link, today, f"test-820-{i}")
    f = _Fetcher(T)
    out = await job.run(store, limit=20, fetcher=f)
    assert out["filings"] == 4 and out["read"] == 3 and out["rows"] == 5 and out["failed"] == 1 and out["none"] == 1
    assert not any("order_win" in u for u in f.asked)
    again = await job.run(store, limit=20, fetcher=_Fetcher(T))
    assert again["filings"] == 0                                      # each filing read once; the refused one waits 3 days
    async with store.pool.acquire() as conn:
        st = dict(await conn.fetch("SELECT status, count(*) FROM insider_read GROUP BY status"))
        retry = await conn.fetchval("SELECT retry_after > now() + interval '2 days' FROM insider_read WHERE status = 'failed'")
    assert st == {"ok": 2, "none": 1, "failed": 1} and retry

    got = await api.for_symbol(store.pool, "DABUR")
    assert got["total"] == 4 and got["rows"][0]["form"] == "pit_form_c" and got["rows"][0]["link"].endswith("formc_dabur.pdf")
    assert {r["person"] for r in got["rows"]} == {"Mukesh Kumar Mishra", "Anshul Gupta", "ADARSH SHARMA", "Shree Vardhan"}
    kam = (await api.for_symbol(store.pool, "KAMATHOTEL"))["rows"][0]
    assert (kam["direction"], kam["shares"], kam["beforePct"], kam["afterPct"]) == ("acquired", 1253601, 61.47, 63.35)
    s = await job.summary(store.pool)
    assert s["rows"]["pit_form_c"]["rows"] == 4 and s["files"]["failed"] == 1
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE insider_trade, insider_read")
        await conn.execute("DELETE FROM feed_items WHERE dedupe LIKE 'test-820-%'")

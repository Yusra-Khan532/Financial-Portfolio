"""OWN-AI single (the coordinator's queue, 23 Dec 2026): with no model, India's official monthly figures (FIS-11 GST collected last month, M6-26
power demand this year, ECO-17 the high-frequency mix) are read from FinLit's official monthly data (/api/alt-data) as published, each with its
month, changes and release; a figure the question names that FinLit does not keep (e-way bills, fuel) is said as not held, and which companies
gain is not worked out."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.altdata import store as altstore
from finlit.ask import cards, ladder
from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, store  # noqa: F401  (fixtures)

FIS11 = "How much GST did the government collect last month?"
M626 = "How does the power demand trend in India look this year, and which listed power companies benefit?"
ECO17 = "What do high-frequency indicators (GST, e-way bills, power, fuel) say about demand?"


@pytest.mark.parametrize("q, keys, absent, gains", [
    (FIS11, ["gst_gross", "gst_net"], [], False),
    (M626, ["cea_gen_total", "cea_gen_total_growth", "cea_gen_ytd_growth", "cea_peak_demand"], [], True),
    (ECO17, ["gst_gross", "cea_gen_total", "veh_total"], ["e-way bills", "fuel sales"], False),
    ("What were vehicle registrations last month?", ["veh_total", "veh_2w", "veh_pv"], [], False),
    ("How much were mutual fund inflows in November?", ["mf_net_flow", "mf_equity_net_flow"], [], False),
])
def test_official_monthly_figures_read_the_monthly_data(q, keys, absent, gains):
    assert ladder.monthly_ask(q) == {"keys": keys, "absent": absent, "gains": gains}


@pytest.mark.parametrize("q", ["How does the GST council change rates, and what changed at the last meeting?",       # FIS-14: rates and the council
                               "What is GST?", "How many SIP accounts are active, and what is the monthly SIP flow?",    # MFD-29: SIP not in these
                               "Will GST collections rise next year?", "Should I buy power stocks as demand rises?",
                               "What is India's CPI inflation?"])
def test_rates_the_council_a_meaning_sip_a_forecast_advice_or_another_figure_does_not(q):
    assert ladder.monthly_ask(q) is None
    assert ladder.monthly_ask("What is the dollar-rupee rate today?") is None and cards.economy_ask(FIS11) == []   # the economy card has no GST


def ser(key, label, unit, family, month, value, mom=None, yoy=None, link="https://example.gov.in/release.pdf"):
    return {"key": key, "label": label, "unit": unit, "family": family,
            "latest": {"month": month, "value": value, "link": link} if value is not None else None, "mom": mom, "yoy": yoy}


DATA = {"series": [ser("gst_gross", "GST collections, gross", "Rs crore", "gst", "2026-11", 195236.0, 4.12, 8.55),
                   ser("cea_gen_total", "Power generation, all India", "BU", "cea", "2026-11", 141.37, -3.1, 5.6),
                   ser("veh_total", "Vehicle registrations, all", "units", "vehicles", "2026-11", None)],
        "families": {"gst": {"name": "GST Network, monthly GST revenue release"}, "cea": {"name": "Central Electricity Authority"},
                     "vehicles": {"name": "FADA", "why": "FADA's November release is not out yet"}}}


def test_lines_give_each_figure_as_published_and_say_what_is_not_kept():
    got = ladder.monthly_lines(ladder.monthly_ask(ECO17), DATA)
    assert got[0].startswith("- From the official monthly releases FinLit keeps, as published") and "not where it goes next" in got[0]
    assert got[1] == ("- GST collections, gross: Rs 195,236 crore in Nov 2026 (+4.12% on the month, +8.55% on a year) "
                      "(GST Network, monthly GST revenue release; https://example.gov.in/release.pdf).")
    assert got[2].startswith("- Power generation, all India: 141.37 BU in Nov 2026 (-3.10% on the month, +5.60% on a year)")
    assert got[3] == "- Vehicle registrations, all: FinLit's official monthly data holds no figure yet (FADA's November release is not out yet); nothing is guessed."
    assert got[4] == "- E-way bills and fuel sales: FinLit's official monthly data holds no such series; nothing is guessed."
    m = ladder.monthly_lines(ladder.monthly_ask(M626), DATA)
    assert m[-1] == "- Which companies gain: not worked out from these figures; FinLit describes the figures, it does not pick companies."


def test_a_failed_read_or_nothing_kept_is_the_uncounted_reply():
    a = ladder.monthly_ask(FIS11)
    failed = ladder.monthly_lines(a, None)
    empty = ladder.monthly_lines(a, {"series": [], "families": {}})
    assert all(ladder._NOT_HELD_LINE.match(x) for x in failed)
    assert all(ladder._NOT_HELD_LINE.match(x) for x in empty[1:]) and len(empty) == 3


# ------------------------------------------------------------------------------------------------ the whole route, as a member
@pg
async def test_a_member_asking_how_much_gst_was_collected_gets_the_kept_release(app, ingested):  # noqa: F811
    st = app.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("TRUNCATE alt_point, alt_source")
        await altstore.put_points(conn, [altstore.Point("gst_gross", date(2026, 11, 1), 195236, "https://tutorial.gst.gov.in/nov.pdf"),
                                         altstore.Point("gst_gross", date(2026, 10, 1), 187510, "https://tutorial.gst.gov.in/oct.pdf"),
                                         altstore.Point("gst_gross", date(2025, 11, 1), 179850, "https://tutorial.gst.gov.in/nov25.pdf"),
                                         altstore.Point("gst_net", date(2026, 11, 1), 171002, "https://tutorial.gst.gov.in/nov.pdf")])
    try:
        m = await signed_in(app, "monthly-gold@example.com", plan="gold")
        r, ev = await ask(m, FIS11)
        text = "".join(d["text"] for e, d in ev if e == "text")
        assert r.status_code == 200 and ev[-1][1]["fallback"] == "data", text[:1500]
        assert "- GST collections, gross: Rs 195,236 crore in Nov 2026 (+4.12% on the month, +8.55% on a year)" in text, text[:2000]
        assert "- GST collections, net: Rs 171,002 crore in Nov 2026" in text and "https://tutorial.gst.gov.in/nov.pdf" in text, text[:2000]
    finally:
        async with st.pool.acquire() as conn:
            await conn.execute("TRUNCATE alt_point, alt_source")

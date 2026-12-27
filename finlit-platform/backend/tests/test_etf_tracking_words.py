"""The ETF pages' tracking words say what the tool measures (the coordinator, 27 Dec 2026, from KC-2's checker).

etf_vs_index.tracking_1y measures the ETF's price return against the PRICE index, which leaves out the dividends of the companies in it while
most ETFs keep them in the fund; so the tracking difference is mostly the index's dividend yield less costs, not "slightly negative". Tracking error is
how much the daily gap moves about, not how far the fund drifts (the ETF page's fallback here; the Glossary entry in its own PR). Volatility is the day-to-day move as a yearly figure."""
from pathlib import Path

from finlit import etf_vs_index as ev

ROOT = Path(__file__).resolve().parents[2]


def test_an_etf_that_keeps_dividends_shows_a_gap_above_zero_against_the_price_index():
    days = list(range(738000, 738000 + 400))
    idx = [100.0 for _ in range(400)]                                    # the price index stands still
    etf_ = [100 * (1.012 * 0.998) ** (i / 365) for i in range(400)]   # calendar days: 1.2% dividends kept, 0.2% costs, a year
    t = ev.tracking_1y(days, etf_, idx)
    assert 0.9 < t["difference"]["value"] < 1.1                         # the dividend yield less costs, in points
    assert t["error"]["value"] is not None and t["error"]["value"] < 0.01   # a steady gap barely moves the error


def test_the_tracking_difference_answer_names_the_price_index_and_no_longer_says_slightly_negative():
    faq = (ROOT / "frontend/src/content/etfPortfolioFaqs.ts").read_text(encoding="utf-8")
    line = next(x for x in faq.splitlines() if '"What is tracking difference?"' in x)
    assert "price index" in line and "dividend yield" in line and "slightly negative" not in line
    assert "while most ETFs keep them in the fund" in line and "while the ETF keeps them" not in line   # some ETFs pay dividends out


def test_finlit_ai_says_the_page_shows_the_tracking_difference_and_what_it_is_measured_against():
    # the coordinator (27 Dec 2026): the ETF page shows the figure, so the answer must not say it doesn't, nor "usually slightly negative"
    q1205 = next(ln for ln in (ROOT / "frontend/src/lib/askFundsText.ts").read_text(encoding="utf-8").splitlines() if ln.strip().startswith("Q1205:"))
    assert "shows the **tracking difference** of {etf} over the last year, measured against its index's price levels" in q1205
    assert "does not show" not in q1205 and "slightly negative" not in q1205 and "dividend yield" in q1205
    assert "while most ETFs keep them in the fund" in q1205 and "while the ETF keeps them" not in q1205


def test_only_share_index_etfs_get_a_tracking_difference_so_the_dividend_yield_sentence_holds():
    # "mostly the index's dividend yield" is true for share ETFs only (the coordinator, 27 Dec 2026). The ETF page gives a tracking
    # difference only for an ETF whose index is in etf_vs_index.INDICES (etfportfolio/api.py, by INDEX_BY); every one is an Indian share index.
    # A gold, silver, bond or overseas index added there would need the texts to begin "For an ETF of shares, ...".
    assert len(ev.INDICES) == 19
    assert all(label.startswith(("Nifty", "BSE")) for _, label, _, _ in ev.INDICES)
    api = (ROOT / "backend/finlit/etfportfolio/api.py").read_text(encoding="utf-8")
    assert 'if e["index"] in etf_vs_index.INDEX_BY' in api


def test_tracking_error_is_how_much_the_gap_moves_in_every_copy():
    facts = (ROOT / "frontend/src/etf/Facts.tsx").read_text(encoding="utf-8")
    assert "How much the gap between the fund's daily returns and its index's moves about, as a yearly figure." in facts
    assert "drifts from the index it follows" not in facts
    # the Glossary's "Tracking error" entry is fixed in the Glossary pull request stacked on #2735, which rewrites every Glossary copy


def test_the_etf_volatility_help_is_the_day_to_day_move():
    detail = (ROOT / "frontend/src/etf/Detail.tsx").read_text(encoding="utf-8")
    assert "How much the price moves from day to day, as a yearly figure." in detail and "swings, per year" not in detail

"""A filing's own words beside its category (task #899, coordinator 27 Dec 2026): finlit/filing_words.py, the events section and feed_for.
The cases are Reliance's real exchange lines as stored on 27 Dec 2026 (/api/batch/stocks/RELIANCE/sections?names=events)."""
from datetime import date

from finlit import filing_words as FW
from finlit import sentiment
from test_integration import api, ingested, make_settings, store  # noqa: F401  (fixtures)

NETWORK18 = ("Pursuant to the inter-se transfer of 78,55,68,919 shares amongst the promoters, Network18 Media & Investments Limited has become a direct "
             "subsidiary of the Company.")
PRESS_11_DEC = ("Reliance Industries Limited has informed the Exchange regarding a press release dated December 11, 2026, titled  Gas Migration Dispute "
                "Settlement Agreement with RIL restores Govt. with principal and interest at current exchange rate .")
BARE = "Reliance Industries Limited has informed the Exchange about Credit Rating"
FURTHER = ("This is further to the disclosure dated November 13, 2026 made by the Company. We wish to inform you that the Company executives participated "
           "in the Institutional Investors' Meeting - Morgan Stanley 25th Annual Asia-Pacific Summit and no unpublished price sensitive information was "
           "shared/discussed in the said one-on-one meeting.")
RATING_PDF = ("CRISIL Ratings has reaffirmed its rating of CRISIL AAA/Stable on the long-term bank facilities and debt instruments of the Company. "
              "The rating on the commercial paper programme has been reaffirmed at CRISIL A1+. "
              "For any queries, please contact the Company Secretary at investor.relations@example.com or Tel: +91 22 1234 5678. "
              "The rating rationale is available on the website of the rating agency and the")


def test_network18_reads_the_exchange_s_own_words():
    assert FW.filing_words("General Updates", NETWORK18) == {"text": NETWORK18, "words": "exchange"}


def test_the_press_release_of_11_dec_keeps_its_title_and_govt_does_not_end_the_sentence():
    got = FW.filing_words("Press Release", PRESS_11_DEC)
    assert got["words"] == "exchange"
    assert got["text"] == " ".join(PRESS_11_DEC.split()) and "Govt. with principal" in got["text"]


def test_the_bare_subject_line_has_no_words_without_a_lead():
    assert FW.filing_words("Credit Rating", BARE) == {"text": None, "words": "none"}
    assert FW.filing_words("Action(s) taken or orders passed", "Reliance Industries Limited has informed the Exchange about Action(s) taken or orders passed") \
        == {"text": None, "words": "none"}


def test_the_bare_subject_line_with_a_pdf_lead_reads_the_filing_s_words_without_contact_details_or_a_cut_sentence():
    got = FW.filing_words("Credit Rating", BARE, RATING_PDF, "pdf")
    assert got["words"] == "pdf"
    assert got["text"] == ("CRISIL Ratings has reaffirmed its rating of CRISIL AAA/Stable on the long-term bank facilities and debt instruments of the Company. "
                           "The rating on the commercial paper programme has been reaffirmed at CRISIL A1+.")
    assert "@" not in got["text"] and "+91" not in got["text"] and not got["text"].endswith("and the")


def test_a_routine_notice_shows_what_it_says_and_nothing_when_it_is_only_its_subject():
    bare = "Reliance Industries Limited has informed the Exchange about Closure of Trading Window"
    assert sentiment.is_routine("document", "Trading Window", bare)
    assert FW.filing_words("Trading Window", bare) == {"text": None, "words": "none"}
    esop = "The Company has allotted 1,24,560 equity shares of Rs. 10 each to eligible employees under the Employee Stock Option Scheme 2017."
    assert FW.filing_words("Allotment of ESOP / ESPS", esop) == {"text": esop, "words": "exchange"}


def test_a_short_real_line_shows_but_the_category_itself_does_not():
    assert FW.filing_words("General Updates", "Initial Public Offer of Jio Platforms Limited") == {"text": "Initial Public Offer of Jio Platforms Limited", "words": "exchange"}
    assert FW.filing_words("Investor Presentation", "Investor Presentation") == {"text": None, "words": "none"}
    assert FW.filing_words("Updates", "See attached") == {"text": None, "words": "none"}


def test_the_sentiment_gate_keeps_its_own_minimum():
    assert sentiment.label_only("Initial Public Offer of Jio Platforms Limited", "General Updates")          # 45 characters: still not scored
    assert not sentiment.label_only("Initial Public Offer of Jio Platforms Limited", "General Updates", min_chars=FW.SHOW_MIN)


def test_whole_sentences_up_to_about_240_and_a_thin_opening_takes_the_next():
    got = FW.filing_words("Updates", FURTHER)["text"]
    assert got == " ".join(FURTHER.split())                                 # 78 characters alone say nothing: the next sentence comes too (under 400)
    three = "The Board met today. It approved the results for the quarter ended September 30, 2026. " + "It also noted a long list of routine items. " * 6
    t = FW.filing_words("Outcome of Board Meeting", three)["text"]
    assert t == "The Board met today. It approved the results for the quarter ended September 30, 2026. It also noted a long list of routine items. " \
                "It also noted a long list of routine items. It also noted a long list of routine items."
    assert len(t) <= FW.TEXT_MAX and t.endswith(".")


def test_a_sentence_is_never_cut_and_a_runaway_one_is_not_shown():
    long_one = "The Company " + "and its subsidiaries " * 20 + "agreed the terms."
    assert 240 < len(long_one) <= 600
    assert FW.filing_words("Updates", long_one)["text"] == long_one          # one long sentence is kept whole
    runaway = "Item " + "1,234 5,678 9,012 " * 60 + "end."
    assert FW.filing_words("Updates", runaway) == {"text": None, "words": "none"}


def test_a_title_cut_at_140_characters_never_shows_its_cut_end():
    desc = ("Disclosure under Regulation 30 of the Securities and Exchange Board of India (Listing Obligations and Disclosure Requirements) Regulations, 2015. "
            "The Company has signed a share purchase agreement for the acquisition of a majority stake in an engineering services firm for a consideration "
            "to be paid in cash.")
    title = f"Acquisition: {desc[:140]}"                                     # feed.rows_from_announcements' form for a description over 160 characters
    got = FW.filing_words("Acquisition", title)
    assert got["text"] is None or got["text"].endswith(".")
    assert FW.filing_words("Acquisition", title, desc, "exchange")["text"].startswith("Disclosure under Regulation 30")


def test_abbreviations_and_initials_do_not_end_a_sentence():
    t = "Reliance Retail Ventures Ltd. (RRVL) has acquired a stake in M/s. ABC Pvt. Ltd. for Rs. 120 crore. The deal closes by March 2027."
    s, rest = FW.sentences(t)
    assert s == ["Reliance Retail Ventures Ltd. (RRVL) has acquired a stake in M/s. ABC Pvt. Ltd. for Rs. 120 crore."] and rest == "The deal closes by March 2027."


# ------------------------------------------------------------------ the served events section and feed_for

LINK = "https://nsearchives.nseindia.com/corporate/PVIVINMA_25092026224843_SE.pdf"   # a bare Credit Rating filing in the RELIANCE fixture


async def _events(api):  # noqa: F811
    r = await api.get("/api/stocks/RELIANCE/events")
    assert r.status_code == 200
    return r, r.json()


async def test_the_events_section_gains_text_and_words_and_a_lead_that_arrives_later_shows_with_a_new_validator(api, ingested):  # noqa: F811
    stored = (await ingested.get_section("RELIANCE", "consolidated", "events"))
    import json
    before_keys = [set(a) for a in json.loads(stored[0])["announcements"]]
    r1, body = await _events(api)
    items = body["announcements"]
    assert [set(a) - {"text", "words"} for a in items] == before_keys           # added; nothing renamed or removed
    assert all(a["words"] in ("exchange", "pdf", "none") for a in items)
    rating = next(a for a in items if a["link"] == LINK)
    assert rating["words"] == "none" and rating["text"] is None
    async with ingested.pool.acquire() as conn:
        n = await conn.execute("UPDATE feed_items SET lead = $1, lead_src = 'pdf' WHERE symbol = 'RELIANCE' AND link = $2", RATING_PDF, LINK)
        assert n != "UPDATE 0"
    r2, body2 = await _events(api)
    rating2 = next(a for a in body2["announcements"] if a["link"] == LINK)
    assert rating2["words"] == "pdf" and rating2["text"].startswith("CRISIL Ratings has reaffirmed")
    assert r2.headers["etag"] != r1.headers["etag"]
    batch = (await api.get("/api/batch/stocks/RELIANCE/sections?names=events")).json()["sections"]["events"]["body"]
    assert batch == body2                                                       # the batch route answers exactly as the section's own address


async def test_a_failed_read_serves_the_section_as_stored_without_the_fields(api, ingested, monkeypatch):  # noqa: F811
    async def broken(*a, **k):
        raise RuntimeError("database busy")
    monkeypatch.setattr(FW, "with_words", broken)
    _, body = await _events(api)
    assert body["announcements"] and all("words" not in a and "text" not in a for a in body["announcements"])   # not known, never "none"


async def test_feed_for_carries_the_words_and_its_reader_picks_and_titles_the_same_documents(ingested):  # noqa: F811
    from finlit.company_brief import core as B
    from finlit.company_brief.service import feed_for
    async with ingested.pool.acquire() as conn:
        link = await conn.fetchval("SELECT link FROM feed_items WHERE symbol = 'RELIANCE' AND auto AND kind IN ('document', 'result') AND link IS NOT NULL "
                                   "ORDER BY item_date DESC, id DESC LIMIT 1")
        assert link
        await conn.execute("UPDATE feed_items SET lead = $1, lead_src = 'pdf' WHERE symbol = 'RELIANCE' AND link = $2", RATING_PDF, link)
        feed = await feed_for(conn, "RELIANCE", date(2020, 1, 1))
    items = feed["announcements"]
    assert items and all(a["words"] in ("exchange", "pdf", "none") for a in items)
    got = next(a for a in items if a["link"] == link)
    assert got["words"] == "pdf" and got["text"].startswith("CRISIL Ratings has reaffirmed")
    plain = {"announcements": [{k: a[k] for k in ("date", "category", "description", "link")} for a in items]}
    assert B.collect_sources(feed) == B.collect_sources(plain)                  # the brief's reader is unchanged by the two fields

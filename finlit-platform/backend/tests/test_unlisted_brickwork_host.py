"""Brickwork Ratings' rationales live on bcrisp.in (A3-auto, 21 Dec 2026: brickworkratings.com's 32 rationale links all point there). The store
(finlit/unlisted/store.py) allows bcrisp.in for a rating rationale only, only over https, and only at the rationale page; both sides pinned."""
from finlit.unlisted import store

OK = ("https://bcrisp.in/BLRHTML/HTMLDocument/ViewRatingRationaleInitial?id=12345",
      "https://bcrisp.in/BLRHTML/HTMLDocument/ViewRatingRationaleReview?id=AB-77_9")


def test_a_brickwork_rationale_page_is_a_rating_rationale_host():
    for link in OK:
        assert store.brickwork_rationale(link)
        assert store.host_ok(link, "rating_rationale")


def test_bcrisp_in_is_refused_anywhere_else():
    bad = (
        "http://bcrisp.in/BLRHTML/HTMLDocument/ViewRatingRationaleInitial?id=12345",          # not https
        "https://bcrisp.in/BLRHTML/HTMLDocument/ViewRatingRationaleOther?id=12345",           # another page
        "https://bcrisp.in/BLRHTML/HTMLDocument/ViewRatingRationaleInitial",                  # no id
        "https://bcrisp.in/BLRHTML/HTMLDocument/ViewRatingRationaleInitial?id=1&x=2",         # anything more in the query
        "https://bcrisp.in/",                                                                 # the site itself
        "https://evil.bcrisp.in/BLRHTML/HTMLDocument/ViewRatingRationaleInitial?id=1",        # a subdomain
        "https://bcrisp.in.example.com/BLRHTML/HTMLDocument/ViewRatingRationaleInitial?id=1",  # a look-alike host
    )
    for link in bad:
        assert not store.brickwork_rationale(link)
        assert not store.host_ok(link, "rating_rationale")
    for kind in ("regulator_table", "industry_body", "offer_document", "listed_debt_results", "mca_master"):
        assert not store.host_ok(OK[0], kind)                                  # a rationale page is never another kind of source
    assert store.host_ok("https://www.brickworkratings.com/x.pdf", "rating_rationale")   # the agency's own host stays as it was

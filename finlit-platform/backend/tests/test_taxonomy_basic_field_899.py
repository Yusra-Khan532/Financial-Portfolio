"""23 Dec 2026 (for #899; data-even, through the coordinator: CARE Ratings is in the screener with sector "Ratings", yet learn/groups.py's "Ratings"
sub-industry holds only ICRA, so the deep-report builder left CARE out). The provider's fields come at mixed levels (taxonomy._classify), and its
sector or industry field often names one of NSE's 197 basic industries itself: "Ratings" for CARE and ICRA. With no sub-industry read (CARE's
classification came from its screener row), _classify fell to NSE's quote page, industry level only. Now a basic industry named in the industry or
sector field is used when it sits inside the company's NSE industry (its quote page), the same check the sub-industry gets; one in another industry
is never used. A read of the screener universe on 23 Dec 2026: 1,680 companies name a basic industry of their own industry in that field; 46 name
one of a different industry and stay as they are."""
from finlit import taxonomy as t


def test_care_ratings_is_placed_in_ratings_from_its_sector_field_like_icra():
    care = t.classify("CARERATING", None, "Capital Markets", "Ratings", "Financial Services")      # NSE's quote page: Capital Markets
    assert (care["industry"], care["basic_industry"], care["source"]) == ("Capital Markets", "Ratings", "basic_industry_field")
    assert care["note"] == "Basic industry Ratings from the provider's sector field, inside NSE's industry Capital Markets."
    icra = t.classify("ICRA", "Ratings", "Capital Markets", "Ratings", "Financial Services")       # the sub-industry, when read, wins as before
    assert (icra["basic_industry"], icra["source"]) == ("Ratings", "basic_industry")


def test_crisil_follows_nses_own_industry_finance():
    c = t.classify("CRISIL", None, "Finance", "Other Financial Services", "Financial Services")     # NSE's quote page: Finance
    assert (c["industry"], c["basic_industry"]) == ("Finance", "Other Financial Services")


def test_a_basic_industry_of_another_industry_is_never_used():
    c = t.classify("ABREL", None, None, "Paper & Paper Products", None)                             # NSE's quote page: Realty
    assert c["industry"] == "Realty" and c["basic_industry"] is None and c["source"] == "nse_quote_page"
    j = t.classify("JSLL", "Pharmaceuticals", None, None, None)                                       # Jeena Sikho: unchanged, its reason kept
    assert j["basic_industry"] is None and "Leisure Services" in j["note"]


def test_without_a_quote_page_the_field_alone_places_it_and_the_rules_version_moves():
    c = t.classify("ZZNOQUOTE", None, "Ratings", None, None)
    assert (c["industry"], c["basic_industry"], c["note"]) == ("Capital Markets", "Ratings",
                                                               "Basic industry Ratings from the provider's industry field, inside NSE's industry Capital Markets.")
    assert t.VERSION == 3                                                 # every company is placed again at the next start (classify_all)

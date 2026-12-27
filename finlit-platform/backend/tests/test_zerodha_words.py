"""27 Dec 2026 (the coordinator): Zerodha is on MF_EXCLUDED_AMCS ("not listed: not loaded, not shown, not searchable"), but AMFI now names the house
"Zerodha CASE Mutual Fund", which the whole-name exclusion does not match: its schemes are shown while the portfolio job never loads their holdings, so
"not loaded yet" was untrue. Only the words change: the portfolio answer says FinLit doesn't load this fund house's holdings, and the footnote names the
house as listed but not loaded instead of "not listed". Whether its schemes stay visible is the owner's decision; nothing is hidden or removed."""
from finlit.mf import MF_EXCLUDED_AMCS, NOT_LOADED_HOUSE, split_excluded


def test_a_shown_house_whose_holdings_are_never_loaded_is_named_and_left_out_of_not_listed():
    shown, listed = split_excluded(["Zerodha CASE Mutual Fund", "HDFC Mutual Fund", "Union Mutual Fund", "Unifi Mutual Fund", None])
    assert shown == ["Zerodha CASE Mutual Fund"]
    assert "Zerodha" not in listed and listed == [x for x in MF_EXCLUDED_AMCS if x != "Zerodha"]


def test_with_no_such_house_the_lists_are_as_before():
    assert split_excluded(["HDFC Mutual Fund", "Trust Mutual Fund"]) == ([], list(MF_EXCLUDED_AMCS))
    assert NOT_LOADED_HOUSE == "FinLit doesn't load this fund house's holdings."

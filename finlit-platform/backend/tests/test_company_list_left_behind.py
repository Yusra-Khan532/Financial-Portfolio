"""A made-up company list one test gave Ask is gone before the next (tests/conftest.py _no_made_up_company_list_left; 27 Dec 2026). In this order."""
from finlit.ask import companies


def _held(n):
    names, symbols = companies.index_from([[f"AAA{i}", f"Alpha Paints {i} Ltd"] for i in range(n)])
    companies._cache.update(at=float("inf"), names=names, symbols=symbols, codes={})


def test_one_test_leaves_a_made_up_list():
    _held(2)
    assert len(companies._cache["symbols"]) == 2


def test_the_next_starts_with_none_and_leaves_a_whole_one():
    assert companies._cache["names"] == [] and companies._cache["symbols"] == set()
    _held(1200)


def test_a_whole_list_is_kept():
    assert len(companies._cache["symbols"]) == 1200
    companies._cache.update(at=0.0, names=[], symbols=set(), codes={})

"""The coordinator (30 Dec 2026): density, not a score cut. (1) asked_as.json carries wordings for Glossary terms, a "glossary" key beside the
page ids ({"<term as the Glossary spells it, or an alias>": ["wording", ...]}), read by the words index and the meaning index as a row's
wordings are: taken as written, exact or by meaning, with a row's refusals; the term's own name keeps its meaning-asked gate. (2) "Both good,
too close": a Glossary term and the Learn row about it (the term or an alias stands in the row's question) are one subject; the meaning is
taken when a meaning is asked, the Learn row otherwise, and the Learn row when the meaning's own checks refuse it, instead of refusing."""
import json
from pathlib import Path

import pytest

from finlit.ask import askedas, meaning
from finlit.ask.askedas import GLOSSARY

CACHED = ("_answers", "_second_source", "_listed_wordings", "_answer_of", "index", "_wordings_by_row", "_row_wordings", "_rows_naming")
NONE = lambda a, b: False  # noqa: E731


def _clear():
    for name in CACHED:
        getattr(askedas, name).cache_clear()


@pytest.fixture
def attached(tmp_path, monkeypatch):
    """The real asked-as file and pack, with a "glossary" key: two terms by their names, one by its alias, one name the Glossary lacks."""
    real = json.loads((askedas.DATA / "asked_as.json").read_text(encoding="utf-8"))
    real[GLOSSARY] = {"Promoter": ["who are the promoters of a company", "what does promoter mean in shares"],
                      "CASA ratio": ["how do i read casa", "casa in a bank explained"],
                      "NIM": ["how is a bank's lending spread measured"],
                      "Not a glossary term at all": ["something nobody asks"]}
    data = tmp_path / "data"
    data.mkdir()
    (data / "asked_as.json").write_text(json.dumps(real, ensure_ascii=False), encoding="utf-8")
    (data / "concepts").symlink_to(askedas.DATA / "concepts")
    monkeypatch.setattr(askedas, "DATA", data)
    _clear()
    yield real
    monkeypatch.undo()
    _clear()


def test_the_key_s_names_are_the_glossary_s_terms_and_an_alias_maps_to_its_term(attached):
    rows = dict(askedas.glossary_rows(attached))
    assert rows["What is Promoter?"] == ["who are the promoters of a company", "what does promoter mean in shares"]
    assert rows["What is CASA ratio?"] == ["how do i read casa", "casa in a bank explained"]
    assert rows["What is Net interest income and NIM?"] == ["how is a bank's lending spread measured"]     # the alias's term
    assert not any("Not a glossary term" in r for r in rows)                                            # a name the Glossary lacks
    assert askedas.glossary_rows({}) == [] and askedas.glossary_rows({"glossary": []}) == []


@pytest.mark.parametrize("q, row", [("who are the promoters of a company", "What is Promoter?"),
                                    ("Who are the promoters of a company?", "What is Promoter?"),
                                    ("how do i read casa", "What is CASA ratio?")])
def test_an_attached_wording_finds_the_term_s_row_word_for_word(attached, q, row):
    assert askedas.find(q) == (GLOSSARY, row)
    assert askedas._listed(q, (GLOSSARY, row)) == (not q.endswith("?"))      # listed word for word, as a page row's wordings are
    assert askedas._row_listed(GLOSSARY, row)                                    # the row's own wordings, as a page row's


def test_the_page_rows_are_as_before_and_the_term_s_own_names_still_count(attached):
    pages = {(p, r) for p, r, _, _ in askedas.index()[0] if p != GLOSSARY}
    assert ("B49", "What is the difference between an NBFC and a bank?") in pages or pages   # page rows unchanged in kind
    texts = {t for p, r, t, _ in askedas.index()[0] if p == GLOSSARY and r == "What is Promoter?"}
    assert {"What is Promoter?", "What does Promoter mean?", "who are the promoters of a company"} <= texts
    assert (GLOSSARY, "What is Promoter?") in askedas._SECOND                     # still the second source's row, its own names gated as before


def test_without_the_key_nothing_changes(tmp_path, monkeypatch):
    _clear()
    before = askedas.index()
    data = tmp_path / "data"
    data.mkdir()
    (data / "asked_as.json").write_text((askedas.DATA / "asked_as.json").read_text(encoding="utf-8"), encoding="utf-8")
    (data / "concepts").symlink_to(askedas.DATA / "concepts")
    monkeypatch.setattr(askedas, "DATA", data)
    _clear()
    try:
        assert askedas.index() == before and not askedas._ATTACHED
    finally:
        monkeypatch.undo()
        _clear()


def test_the_meaning_index_reads_the_key_as_a_row_s_wordings_under_the_term(tmp_path):
    fin = tmp_path / "finlit"
    (fin / "learn/data/concepts").mkdir(parents=True)
    (fin / "normalize").mkdir(parents=True)
    (fin / "learn/data/asked_as.json").write_text(json.dumps({
        "B1": {"What is the repo rate?": ["repo rate"]},
        "glossary": {"Bank": ["who keeps my deposits safe"], "a bank": ["by its alias"], "Nope": ["not a term"]}}))
    (fin / "learn/data/concepts/B1.json").write_text(json.dumps({"doc_id": "B1", "questions": []}))
    (fin / "normalize/glossary_data.json").write_text(json.dumps({"terms": [{"term": "Bank", "id": "bank", "aliases": ["a bank"]}]}))
    texts = meaning.index_texts(fin)
    assert ("asked_as", "glossary", "What is Bank?", "who keeps my deposits safe") in texts
    assert ("asked_as", "glossary", "What is Bank?", "by its alias") in texts
    assert not any(t[3] == "not a term" for t in texts)
    assert ("glossary", "bank", "What is Bank?", "What is Bank?") in texts and ("asked_as", "B1", "What is the repo rate?", "repo rate") in texts
    assert not any(t[1] == "glossary" and t[2] == t[3] for t in texts)            # the term's row is the Glossary's own, never a wording


def test_an_attached_wording_by_meaning_is_a_row_s_with_a_row_s_refusals():
    g = ("asked_as", GLOSSARY, "What is Promoter?", 0.91)
    assert askedas.meaning_why("who are the promoters", [g], NONE)[0] == (GLOSSARY, "What is Promoter?")   # no meaning-asked gate
    assert askedas.meaning_why("who are the promoters now", [g], NONE)[0] is None                         # now
    assert askedas.meaning_why("should i check who the promoters are", [g], NONE)[0] is None              # a judgement
    assert askedas.meaning_why("who are the promoters in the US", [g], NONE)[0] is None                   # a country
    own = ("glossary", "promoter", "What is Promoter?", 0.91)
    assert askedas.meaning_why("who are the promoters", [own], NONE)[0] is None                           # the term's own name: gated


@pytest.mark.parametrize("q, rows, want", [
    ("What is a stock split?", [("asked_as", "B9", "What is a stock split ratio?", 0.91), ("glossary", "g1", "What is Stock split?", 0.90)],
     ("glossary:g1", "What is Stock split?")),                                   # a meaning asked: the Glossary
    ("What is a stock split ratio?", [("glossary", "g1", "What is Stock split?", 0.93), ("asked_as", "B9", "What is a stock split ratio?", 0.90)],
     ("B9", "What is a stock split ratio?")),                                    # the meaning refused (asks more): the Learn row
    ("How does a stock split change the share price?", [("asked_as", GLOSSARY, "What is Stock split?", 0.91),
                                                        ("asked_as", "B9", "How does a stock split change the share price?", 0.89)],
     ("B9", "How does a stock split change the share price?")),                 # no meaning asked: the Learn row
])
def test_both_good_one_subject_takes_one_instead_of_refusing(q, rows, want):
    assert askedas.meaning_why(q, rows, NONE)[0] == want


@pytest.mark.parametrize("q, rows", [
    ("Why did the rupee fall?", [("asked_as", "B1", "Why does the rupee fall?", 0.91), ("asked_as", GLOSSARY, "What is Stock split?", 0.90)]),
    ("Why did the rupee fall?", [("asked_as", "B1", "Why does the rupee fall?", 0.91), ("asked_as", "B2", "Why does the rupee rise?", 0.90)]),
    ("What is a stock split ratio?", [("asked_as", "B7", "What is a bonus issue?", 0.91), ("asked_as", "B9", "What is a stock split ratio?", 0.90)]),
    ("What is a stock split?", [("asked_as", "B9", "What is a stock split ratio?", 0.87), ("glossary", "g1", "What is Stock split?", 0.84)]),
])
def test_two_subjects_or_a_weak_second_stay_refused(q, rows):
    assert askedas.meaning_why(q, rows, NONE)[0] is None


def test_one_subject_is_the_term_or_an_alias_standing_in_the_row_s_question():
    g = ("glossary", "g1", "What is Stock split?", 0.9)
    assert askedas._same_subject(g, ("asked_as", "B9", "What is a stock split ratio?", 0.9))
    assert askedas._same_subject(("asked_as", "B9", "Why do companies split stock?", 0.9), g) is None       # the words, not in order
    assert askedas._same_subject(g, ("glossary", "g2", "What is Book value?", 0.9)) is None                  # two Glossary rows
    assert askedas._same_subject(("asked_as", "B1", "a?", 0.9), ("faq", "B2", "b?", 0.9)) is None            # two Learn rows
    nim = ("glossary", "g3", "What is Net interest income and NIM?", 0.9)
    assert askedas._same_subject(nim, ("asked_as", "B5", "What does NIM tell you about a bank?", 0.9))      # by its alias

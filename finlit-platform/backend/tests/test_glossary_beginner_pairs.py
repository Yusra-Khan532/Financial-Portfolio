"""Glossary entries for beginners' "difference between" pairs (OWN-AI's reachability list and the coordinator, 26 Dec 2026).

Twelve new entries: Saving, Investing, Profit, Cash flow, Return, Equity fund, NPS, PPF, Debenture, Spot price, Futures price, and Bank
(for "an NBFC and a bank"; the coordinator: "What is Bank Nifty?" and "HDFC Bank" must not open it).
Three names were aliases of older entries ('Profit' on the P&L, 'investing' on the cash flow statement, 'Debenture' on
Corporate bond) and move to the new entries, so a beginner who types "profit" gets what profit is. The coordinator's
condition: every word that explains a statement row must still open what it opened before, which this file pins, as it
stood on 26 Dec 2026, in each place that looks a word up: the AI's cards (cards.term_of), the stock page's metric map
(normalize.glossary.describe, by fixed term id) and the extension (extension/lib/glossary.js, checked in its own test).
"""
import json
import re
from pathlib import Path

import pytest

from finlit.ask import cards, service
from finlit.normalize.glossary import describe
from finlit.learn.checks import CALLS

ROOT = Path(__file__).resolve().parents[2]
TERMS = json.loads((ROOT / "backend/finlit/normalize/glossary_data.json").read_text(encoding="utf-8"))["terms"]
BY = {t["term"]: t for t in TERMS}
NEW = ["Saving", "Investing", "Profit", "Cash flow", "Return", "Equity fund", "NPS", "PPF", "Debenture", "Spot price", "Futures price", "Bank"]


@pytest.mark.parametrize("word, opens", [
    # the statement rows' words: unchanged
    ("Net profit", "Net income (net profit, PAT)"), ("net profit", "Net income (net profit, PAT)"),
    ("Cash from investing", "Cash flow statement"), ("Cash from financing", "Cash flow statement"),
    ("Net cash flow", "Cash flow statement"),
    ("P&L", "Profit and loss statement (P&L)"), ("Profit and loss statement", "Profit and loss statement (P&L)"),
    ("income statement", "Income statement"), ("NCD", "Non-convertible debenture (NCD)"),
    ("Company bond", "Corporate bond"), ("Corporate bond", "Corporate bond"),
    # the words that move to their own entries
    ("profit", "Profit"), ("Profit", "Profit"), ("investing", "Investing"), ("Debenture", "Debenture"), ("debentures", "Debenture"),
    ("saving", "Saving"), ("savings", "Saving"), ("return", "Return"), ("cash flow", "Cash flow"), ("equity fund", "Equity fund"),
    ("National Pension System", "NPS"), ("Public Provident Fund", "PPF"), ("spot price", "Spot price"), ("futures price", "Futures price"),
])
def test_each_word_opens_its_entry(word, opens):
    t = cards.term_of(word)
    assert t is not None and t["term"] == opens, (word, t and t["term"])


@pytest.mark.parametrize("word", ["financing", "Investments", "investments"])
def test_the_bare_words_that_cards_everyday_keeps_out_open_no_card(word):
    # #2716 (cards.EVERYDAY, 26 Dec 2026) gives these plain words no card: alone they would open a neighbouring entry (Cash flow statement,
    # Asset). The statement rows that hold them keep their entry ("Cash from financing" above; the stock page by fixed id, below).
    assert cards.term_of(word) is None, word


@pytest.mark.parametrize("q", ["What are TCS's investments?", "investments on the balance sheet", "What are investments on the balance sheet?"])
def test_a_companys_investments_never_open_the_investing_entry(q):
    assert (cards.define_term(q) or {}).get("term") != "Investing", q


def test_investing_activities_still_opens_no_card_as_before():
    assert cards.term_of("Investing activities") is None          # it opened none on 26 Dec 2026 either; the row itself is the metric below


@pytest.mark.parametrize("key, term_id", [("investing", "cash-flow-statement"), ("financing", "cash-flow-statement"),
                                          ("net_cash_flow", "cash-flow-statement"), ("net_profit", "net-income-net-profit-pat")])
def test_the_stock_pages_statement_rows_keep_their_entry_by_fixed_id(key, term_id):
    assert describe(key)["term"] == term_id                       # rows look their entry up by id, never through an alias


def test_the_moved_aliases_are_gone_from_the_old_entries_and_corporate_bond_points_to_debenture():
    assert "Profit" not in BY["Profit and loss statement (P&L)"]["aliases"]
    assert "investing" not in BY["Cash flow statement"]["aliases"]
    assert "Debenture" not in BY["Corporate bond"]["aliases"] and "See also: Debenture" in BY["Corporate bond"]["how"]
    assert "Cash from investing" in BY["Cash flow statement"]["aliases"]


def _key(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def test_no_name_or_alias_of_these_entries_belongs_to_another_entry():
    mine = {_key(x): name for name in NEW for x in [name, *BY[name]["aliases"]]}
    for t in TERMS:
        for x in [t["term"], *t["aliases"]]:
            assert _key(x) not in mine or mine[_key(x)] == t["term"], (x, t["term"], mine.get(_key(x)))


@pytest.mark.parametrize("name", NEW)
def test_each_new_entry_opens_plainly_without_a_figure_and_gives_no_advice(name):
    t = BY[name]
    first = re.split(r"(?<=[.])\s", t["meaning"])[0]
    assert not re.search(r"\d", first), first
    text = " ".join([t["meaning"], t["why"], t["how"]])
    assert not [why for pat, why in CALLS if re.search(pat, text, re.I)], name      # the Learn pack's own call-word check
    assert not re.search(r"\b(best|recommend|multibagger|top pick)\b", text, re.I), name
    assert t["change"] == "new"


def test_nps_and_ppf_carry_no_rate_or_limit_and_name_who_sets_them():
    for name, setter in (("NPS", "PFRDA"), ("PPF", "government")):
        t = BY[name]
        assert not re.search(r"\d|%|₹", " ".join([t["meaning"], t["why"], t["how"]])), name
        assert setter in t["how"]


def test_returns_one_worked_line_is_marked_as_made_up():
    assert "(round, made-up numbers)" in BY["Return"]["how"]


@pytest.mark.parametrize("question, opens", [
    ("What is a bank?", "Bank"), ("What are banks?", "Bank"), ("bank kya hai", "Bank"), ("bank meaning", "Bank"),
    # a name that holds the word keeps what it opened before Bank existed (measured 26 Dec 2026)
    ("What is Bank Nifty?", "Sectoral index (Nifty Bank, Nifty IT and others)"), ("bank nifty kya hai", "Sectoral index (Nifty Bank, Nifty IT and others)"),
    ("What is HDFC Bank?", None), ("HDFC Bank meaning", None), ("What is bank or lender?", "NBFC (non-banking financial company)"),
    ("What is a small finance bank?", "Small finance bank"), ("What is a bank guarantee?", "Bank guarantee"), ("What is bank credit?", "Bank credit growth"),
])
def test_bank_opens_only_for_the_word_itself(question, opens):
    t = cards.define_term(question)
    assert (t and t["term"]) == opens, (question, t and t["term"])


@pytest.mark.parametrize("question", ["What is a stop-loss?", "What is stop loss?", "stop loss kya hai", "stop-loss meaning", "What is a stop-loss order?"])
def test_a_stop_loss_opens_its_entry_which_gives_the_meaning_only(question):
    """R025 (the coordinator, 26 Dec 2026): the entry existed but no alias reached it, and its 'how' told the reader where to set one. Now it
    says what the order does, nothing on where to put it; checked like Target price (the advice judge) and with the Learn pack's call words."""
    t = cards.define_term(question)
    assert t and t["term"] == "Stop-loss order", question
    assert not service.reads_like_advice(cards.define_card(t)["text"])
    assert not [why for pat, why in CALLS if re.search(pat, " ".join((t["meaning"], t["why"], t["how"])), re.I)]
    assert not re.search(r"\bset it\b|\bbelow normal\b|\byou should\b", t["how"], re.I)


def test_the_income_tax_act_2025_wording_of_2717_survives_in_every_copy():
    # #2717 names section 123 of the Income-tax Act, 2025 in two entries; this branch was rebuilt on it (27 Dec 2026), so none of its text is lost
    import json, zipfile
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    copies = {"backend": (root / "backend/finlit/normalize/glossary_data.json").read_text(encoding="utf-8"),
              "website": (root / "frontend/src/content/glossary.json").read_text(encoding="utf-8"),
              "extension": (root / "extension/data/glossary.json").read_text(encoding="utf-8"),
              "download": zipfile.ZipFile(root / "frontend/public/extension/finlit-extension.zip").read("data/glossary.json").decode("utf-8")}
    for name, text in copies.items():
        assert text.count("section 123 of the Income-tax Act, 2025") == 2, name
        if name in ("backend", "website"):        # the extension carries meanings only, not the "why" line
            assert "(Section 80C until 31 Mar 2026)" in text, name
    assert copies["download"] == copies["extension"]
    assert len(json.loads(copies["extension"])["terms"] if isinstance(json.loads(copies["extension"]), dict) else json.loads(copies["extension"])) == 1296

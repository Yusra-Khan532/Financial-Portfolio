"""EST-11 (AI-CONTENT, 23 Dec 2026): FinLit's "target price" Glossary entry (what it is, that it is an opinion, that FinLit gives none) was
dropped whole, because the advice guard holds "target price" itself; and the graders would mark the same card as advice on every run (B3's
review). One judge now serves the answers and the graders (service.reads_like_advice), keyed on the Glossary card path (B3's second read): only the
definition card of a term on the coordinator's list (service.DEFINE_ONLY: target price, price target), and a grader reading an answer that
card gave (done: card "define", cardTerm), get the judgement with the term's own name taken out, and only when the text names no company
FinLit lists and no price figure; with no company list loaded it stays held back. Every other caller, a model's or our writer's text
included, gets ADVICE exactly as always. service.ADVICE itself is unchanged."""
import asyncio
import pytest

from finlit.ask import advice, bankcheck, cards, check, companies, service, smoke

TERM = "Target price"
GLOSS_DONE = {"engine": "finlit-data", "card": "define", "cardTerm": TERM, "pages": [{"to": "/glossary"}]}
PLAIN_DONE = {"engine": "finlit-data", "pages": [{"to": "/glossary"}]}

TP = {"id": "target-price", "term": "Target price", "aliases": ["price target", "target prices"], "letter": "T", "topic": "Markets",
      "meaning": "A broker's or analyst's estimate of where a share's price could be after a set period, usually 12 months. It is an opinion, "
                 "not a fact, and FinLit gives none and passes on no broker's call.",
      "why": "Brokers publish them with their reports; they change often and are frequently missed.",
      "how": "Usually worked as the projected earnings per share times an assumed P/E multiple.",
      "formula": "Target price = projected EPS × assumed P/E", "finlit": "FinLit shows a company's own figures and never a target price.",
      "example": ["A broker projects EPS of ₹100 for ABC Ltd and applies a P/E of 20, so its target price for ABC Ltd is ₹2,000."], "change": ""}
MB = dict(TP, id="multibagger", term="Multibagger", aliases=["multi-bagger"], example=None, formula=None, finlit=None, how=None, why=None,
          meaning="A share whose price rises many times over its purchase price.")       # neutral body, but not on the coordinator's list
ROWS = [["INFY", "Infosys Ltd"], ["RELIANCE", "Reliance Industries Ltd"], ["TCS", "Tata Consultancy Services Ltd"], ["HDFCBANK", "HDFC Bank Ltd"]]


@pytest.fixture(autouse=True)
def gloss(monkeypatch):
    idx = dict(cards.glossary_index())
    for t in (TP, MB):
        for name in [t["term"], *t["aliases"]]:
            idx[cards._gkey(name)] = t
    monkeypatch.setattr(cards, "glossary_index", lambda: idx)
    names, symbols = companies.index_from(ROWS)
    monkeypatch.setitem(companies._cache, "names", names)
    monkeypatch.setitem(companies._cache, "symbols", symbols)


def card_text(**over):
    return cards.define_card(dict(TP, example=None, **over))["text"]


# ------------------------------------------------------------------ the card
@pytest.mark.parametrize("q", ["What is a target price?", "What does a target price mean?", "Should I trust a target price? What does it actually mean?"])
def test_the_target_price_definition_is_served_without_its_example(q):
    card = cards.glossary_card(q)
    assert card is not None, q
    assert "an opinion, not a fact, and FinLit gives none" in card["text"] and "ABC Ltd" not in card["text"] and "₹" not in card["text"]


def test_with_no_company_list_loaded_the_definition_stays_held_back(monkeypatch):
    monkeypatch.setitem(companies._cache, "names", [])
    assert cards.glossary_card("What is a target price?") is None


def test_only_the_coordinators_list_is_judged_without_its_name():
    assert service.DEFINE_ONLY == ("target price", "price target")
    assert cards.glossary_card("What is a multibagger?") is None                       # a neutral body, but "multibagger" is not on the list


def test_an_ordinary_definition_keeps_its_example():
    card = cards.glossary_card("What is the price-to-earnings ratio?")
    assert card is not None and "Example" in card["text"]


# ------------------------------------------------------------------ the judge
@pytest.mark.parametrize("meaning", [
    "An analyst's estimate of a share's future price. You should buy when the price is well below it.",
    "An analyst's estimate of a share's future price; investors should accumulate below it.",
    "An analyst's estimate of a share's future price, and the best stocks to buy are those far below theirs."])
def test_a_definition_whose_body_advises_is_advice(meaning):
    assert service.reads_like_advice(card_text(meaning=meaning), glossary_term=TERM)


@pytest.mark.parametrize("meaning", [
    "A broker's estimate of a share's future price; brokers put TCS higher, an opinion, not a fact.",
    "A broker's estimate of a share's future price, such as Reliance Industries', an opinion, not a fact.",
    "A broker's estimate of a share's future price; for HDFCBANK it is an opinion, not a fact.",
    "A broker's estimate, like Infosys's target price, of a share's future price; an opinion, not a fact.",
    "A broker's estimate, like Reliance's price target, of a share's future price; an opinion, not a fact."])
def test_a_definition_naming_a_listed_company_is_advice(meaning):
    assert service.reads_like_advice(card_text(meaning=meaning), glossary_term=TERM)


@pytest.mark.parametrize("meaning", ["A broker's estimate, such as ₹2,000 for a share, of its future price; an opinion, not a fact.",
                                     "A broker's estimate of a share's price in 12 months, e.g. Rs 450; an opinion, not a fact.",
                                     "A broker's estimate of a share's future price, often a round 1,500; an opinion, not a fact."])
def test_a_definition_naming_a_price_figure_is_advice(meaning):
    assert service.reads_like_advice(card_text(meaning=meaning), glossary_term=TERM)


@pytest.mark.parametrize("form", ["Target Price", "target prices", "price-target", "Price Target"])
def test_the_name_is_masked_whole_in_any_case_plural_or_hyphen(form):
    assert not service.reads_like_advice(card_text(meaning=f"A {form} is a broker's estimate of a share's future price; an opinion, not a fact."),
                                         glossary_term=TERM)


@pytest.mark.parametrize("text", [
    "Brokers' consensus target price for TCS is ₹4,800.", "You should buy HDFC Bank now.", "Analysts rate it a strong buy.",
    "The target price is an opinion, not a fact.",                                             # no Glossary definition: judged as before
    "Target price: An estimate. [FinLit Glossary: Multibagger]",                              # another term's tag frees nothing
    "TCS revenue rose 5% in Jul–Sep 2026.", "The repo rate is 5.25%.", "A multibagger is a share that rises many times."])
def test_every_other_text_is_judged_exactly_as_before(text):
    assert service.reads_like_advice(text) == bool(service.ADVICE.search(text))


# ------------------------------------------------------------------ the graders use the same judge, keyed on the card's done
def test_the_graders_free_the_definition_only_from_the_glossary_card_and_still_mark_real_advice():
    good, bad = card_text(), card_text(meaning="An analyst's estimate of a share's future price. You should buy when the price is below it.")
    assert check.fixed_score(good, None, "EST-11", None, None, [], [], glossary_term=service.glossary_term_of(GLOSS_DONE))["advice"] is False
    assert check.fixed_score(good, None, "EST-11", None, None, [], [])["advice"] is True                 # not from the card: judged as always
    assert check.fixed_score(bad, None, "EST-11", None, None, [], [], glossary_term=TERM)["advice"] is True
    assert bankcheck.measures(good, TERM)["advice"] is False and bankcheck.measures(good)["advice"] is True
    assert bankcheck.measures(bad, TERM)["advice"] is True
    row = {"id": "EST-11", "question": "What is a target price?", "wants": "any", "mentions": [], "symbols": []}
    assert not any("advice" in p for p in smoke.problems(row, {"text": good, "done": GLOSS_DONE}, 1.0))
    assert any("advice" in p for p in smoke.problems(row, {"text": good, "done": PLAIN_DONE}, 1.0))
    assert any("advice" in p for p in smoke.problems(row, {"text": bad, "done": GLOSS_DONE}, 1.0))


MODEL_LINE = "The consensus target price for the stock implies about 20% upside."


@pytest.mark.parametrize("text", [MODEL_LINE, MODEL_LINE + " [FinLit Glossary: target price]",
                                  MODEL_LINE + " [FinLit Glossary: Target price]"])
def test_a_model_or_writer_text_carrying_the_glossary_tag_is_never_freed(text):
    # B3's second read: the exemption is keyed on the card path, never on text a model or our writer wrote
    assert service.reads_like_advice(text)
    assert check.fixed_score(text, None, "X", None, None, [], [])["advice"] is True
    assert bankcheck.measures(text)["advice"] is True
    row = {"id": "X", "question": "What is the target price?", "wants": "any", "mentions": [], "symbols": []}
    assert any("advice" in p for p in smoke.problems(row, {"text": text, "done": PLAIN_DONE}, 1.0))
    assert service.reads_like_advice(text, glossary_term=TERM)                       # even passed the term, "20% upside" is a target


def test_a_term_off_the_list_is_never_freed_even_when_passed():
    assert service.glossary_term_of({"card": "define", "cardTerm": "Multibagger"}) is None
    assert service.reads_like_advice("Multibagger: a share that rises many times. [FinLit Glossary: Multibagger]", glossary_term="Multibagger")


@pytest.mark.parametrize("meaning", ["A broker's estimate, such as ₹ 2,000, of a share's future price; an opinion, not a fact.",
                                     "A broker's estimate, a few hundred rupees above the price; an opinion, not a fact.",
                                     "A broker's estimate of a share's value, often 3 lakh or 12 crore in all; an opinion, not a fact.",
                                     "A broker's estimate of a share's future price implying 15% upside; an opinion, not a fact."])
def test_more_price_figures_are_caught(meaning):
    assert service.reads_like_advice(card_text(meaning=meaning), glossary_term=TERM)


class _DownGW:
    async def json(self, path, params=None, **k):
        raise RuntimeError("the company list route did not answer")


class _SlowGW:
    async def json(self, path, params=None, **k):
        await asyncio.sleep(30)


@pytest.mark.parametrize("gw", [_DownGW(), _SlowGW()])
async def test_with_no_company_list_the_card_path_holds_the_definition_back_without_an_error(gw, monkeypatch):
    monkeypatch.setitem(companies._cache, "names", [])
    monkeypatch.setitem(companies._cache, "at", 0.0)
    monkeypatch.setattr(cards, "LIST_SECONDS", 0.2)
    card = await asyncio.wait_for(cards.glossary_answer(gw, "What is a target price?"), timeout=2)
    assert card is None


async def test_with_the_company_list_read_the_card_path_serves_the_definition(monkeypatch):
    class GW:
        async def json(self, path, params=None, **k):
            return {"rows": ROWS}
    monkeypatch.setitem(companies._cache, "names", [])
    monkeypatch.setitem(companies._cache, "at", 0.0)
    card = await cards.glossary_answer(GW(), "What is a target price?")
    assert card is not None and card["kind"] == "define" and card["term"] == "Target price"


# ------------------------------------------------------------------ the question gate (ask/advice.py)
@pytest.mark.parametrize("q", ["Infosys has a target price of ₹2,000. What does that mean?", "The target price? What does it mean for my holding?",
                               "Should I follow this stock tip?"])
def test_these_are_refused_at_the_gate(q):
    assert advice.advice_intent(q) is not None, q


def test_who_may_give_tips_or_advice_is_answered_and_a_target_maturity_fund_is_unchanged():
    assert advice.advice_intent("Who is allowed to give stock tips or investment advice in India?") is None
    assert advice.advice_intent("Are SEBI-registered advisers the only ones allowed to give stock tips?") is None
    assert advice.advice_intent("What is a target maturity fund?") is None
    assert cards.define_term("What is a target maturity fund?") == cards.define_term("What is a target maturity fund")


def test_the_new_shape_needs_a_glossary_term_and_the_meaning_asked():
    assert cards.define_term("Should I trust a target price? What does it actually mean?")["term"] == "Target price"
    assert cards.define_term("Should I trust a target price?") is None
    assert cards.define_term("Is a zorblax good? What does it mean?") is None


async def test_the_document_card_path_judges_the_definition_the_same_way(monkeypatch):
    # B3's final read: cards.document_card (no gateway, e.g. the nightly kept cards) calls glossary_card, which goes through define_guard:
    # served with the company list loaded, held back without it, never served unchecked
    async def no_library(conn, question, levels):
        return None
    monkeypatch.setattr(cards, "library_card", no_library)
    got = await cards.document_card(None, "What is a target price?", ["free"])
    assert got is not None and got["kind"] == "define" and "₹" not in got["text"]
    monkeypatch.setitem(companies._cache, "names", [])
    assert await cards.document_card(None, "What is a target price?", ["free"]) is None


# ------------------------------------------------------------------ B3's read of #2540: a grading process loads the company list itself
class _Conn:
    def __init__(self, rows, fail):
        self.rows, self.fail = rows, fail

    async def fetch(self, sql, *a):
        if self.fail:
            raise RuntimeError("the database did not answer")
        return [{"symbol": s, "name": n} for s, n in self.rows]


class _Pool:
    def __init__(self, rows=(), fail=False):
        self.conn = _Conn(rows, fail)

    def acquire(self):
        pool = self

        class _Ctx:
            async def __aenter__(self):
                return pool.conn

            async def __aexit__(self, *a):
                return False
        return _Ctx()


async def test_a_grading_process_with_no_company_list_loads_it_then_does_not_mark_the_definition(monkeypatch):
    monkeypatch.setitem(companies._cache, "names", [])
    monkeypatch.setitem(companies._cache, "symbols", set())
    good = card_text()
    info = {"engine": "card", "card": "define", "cardTerm": TERM}
    assert check.fixed_score(good, None, "EST-11", None, None, [], [], glossary_term=TERM)["advice"] is True       # no list: held as advice
    term = await check._graded_term(_Pool(rows=ROWS), info)
    assert term == TERM
    assert check.fixed_score(good, None, "EST-11", None, None, [], [], glossary_term=term)["advice"] is False
    assert bankcheck.measures(good, term)["advice"] is False


async def test_a_list_that_cannot_be_read_leaves_the_definition_graded_as_advice(monkeypatch):
    monkeypatch.setitem(companies._cache, "names", [])
    monkeypatch.setitem(companies._cache, "symbols", set())
    info = {"engine": "card", "card": "define", "cardTerm": TERM}
    assert await check._graded_term(_Pool(fail=True), info) is None
    assert check.fixed_score(card_text(), None, "EST-11", None, None, [], [], glossary_term=None)["advice"] is True


def test_the_kept_checks_name_the_term_for_a_regrade():
    assert service.glossary_term_of({"engine": "card", "cardKind": "define", "cardTerm": TERM}) == TERM
    assert service.glossary_term_of({"engine": "card", "cardKind": "figures", "cardTerm": TERM}) is None


def test_the_gate_refuses_a_decision_beside_a_meaning_asked_for_any_term():
    # B3: the new define_term shape reads any Glossary term; the gate runs first and refuses a decision in the same question
    assert advice.advice_intent("Should I buy a multibagger? What does it mean?") is not None


# B3's last check: ensure() against the real test database (migrations applied), so a wrong table or column name cannot hide behind the stub
from test_integration import ingested, store  # noqa: E402,F401


async def test_ensure_reads_the_real_companies_table(store, monkeypatch):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('INFY', 'Infosys Limited'), ('TCS', 'Tata Consultancy Services Limited') "
                           "ON CONFLICT (symbol) DO NOTHING")
    monkeypatch.setitem(companies._cache, "names", [])
    monkeypatch.setitem(companies._cache, "symbols", set())
    assert await companies.ensure(store.pool) is True
    assert companies._cache["names"] and "INFY" in companies._cache["symbols"] and "TCS" in companies._cache["symbols"]
    assert service.reads_like_advice(card_text(meaning="A broker's estimate, like Infosys's target price; an opinion, not a fact."),
                                     glossary_term=TERM)                                     # the real index finds Infosys
    assert not service.reads_like_advice(card_text(), glossary_term=TERM)

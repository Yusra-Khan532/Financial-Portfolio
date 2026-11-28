"""Task #469: the sentiment model's v1.1 amendments (docs/SENTIMENT-MODEL.md), pure functions: the content gate (a subject line or category label is
never content: Not scored, never Neutral), text_of's refusal for filings, the L1 event facts, the Section 11 document block and aggregate, the
Section 9 exact-zero warning, the robustness suite's two new tests, and the routine list's fallback. The database side is in test_sentiment_v11_469_db.py."""
import asyncio

from finlit import sentiment as S
from finlit.jobs.registry import build_jobs

ORDER_SUBJECT = "Larsen & Toubro Limited has informed the Exchange about Bagging/Receiving of orders/contracts"
ORDER_CAT = "Bagging/Receiving of orders/contracts"
ORDER_LEAD = ("L&T Wins (Significant*) Order for Battery Energy Storage System in Gujarat. Two L&T verticals have jointly won an order to develop a "
              "300 MW / 900 MWh Battery Energy Storage System at Khavda in Gujarat.")


class Words:
    """A stand-in model that reads words, as the real one does: positive for an order won, negative for a downgrade, else neutral."""
    def score(self, texts):
        out = []
        for t in texts:
            low = t.lower()
            if not t.strip():
                out.append(None)
            elif "won an order" in low or "upgrad" in low:
                out.append(S.Score(0.8, 0.85, 0.1, 0.05))
            elif "downgrad" in low:
                out.append(S.Score(-0.7, 0.05, 0.2, 0.75))
            else:
                out.append(S.Score(0.0, 0.01, 0.98, 0.01))
        return out


def label(m, text):
    s = m.score([text])[0]
    return "not scored" if s is None else S.band(s.score)


# ------------------------------------------------------------------ Sections 1, 3, 4 (L0b gate, L2 text_of)
def test_text_of_refuses_a_filing_with_no_summary():
    assert S.text_of(ORDER_SUBJECT, None, filing=True) == ""
    assert S.text_of(ORDER_SUBJECT, "   ", filing=True) == ""
    assert S.text_of(ORDER_SUBJECT, ORDER_LEAD, filing=True).startswith("Bagging/Receiving of orders/contracts. L&T Wins")   # the subject as a header
    assert S.text_of("Net loss widens") == "Net loss widens"                       # an administrator's headline is still read


def test_a_bare_subject_line_is_not_scored_and_the_model_never_sees_it():
    g = S.gate(True, ORDER_CAT, ORDER_SUBJECT, None, None, None)
    assert g == {"source": "none", "chars": 0, "text": ""}
    rating = S.gate(True, "Credit Rating", "Container Corporation Of India Limited has informed the Exchange about Credit Rating", None, None, None)
    assert rating["text"] == "" and rating["source"] == "none"


def test_content_shorter_than_the_minimum_is_not_scored():
    g = S.gate(True, "Updates", "Updates", None, "Intimation of the meeting.", "pdf")
    assert g["source"] == "pdf" and g["chars"] < S.MIN_CONTENT_CHARS and g["text"] == ""


def test_content_comes_from_the_description_then_the_pdf():
    desc = ("Updates on the Business Transfer Agreement with Vyoma.AI Limited (Vyoma), Wholly owned Subsidiary of the Company and Share Purchase Agreement")
    g = S.gate(True, "General Updates", "General Updates: " + desc, None, None, None)     # the stored title is the exchange's description itself
    assert g["source"] == "description" and desc[:60] in g["text"]
    long = S.gate(True, "General Updates", "General Updates: " + desc[:140], None, desc + " signed today.", "exchange")
    assert long["source"] == "description" and long["text"].endswith("signed today.")
    pdf = S.gate(True, ORDER_CAT, ORDER_SUBJECT, None, ORDER_LEAD, "pdf")
    assert pdf["source"] == "pdf" and pdf["chars"] == len(ORDER_LEAD) and pdf["text"].startswith("Bagging/Receiving of orders/contracts. L&T Wins")
    admin = S.gate(False, None, "Net loss widens", "Revenue fell 18% on weak demand", None, None)
    assert admin["source"] == "text" and admin["text"] == "Net loss widens. Revenue fell 18% on weak demand"


def test_label_only_spots_a_category_label_and_a_quoted_subject():
    assert S.label_only("Bagging/Receiving of orders/contracts", ORDER_CAT)
    assert S.label_only("'Analyst Presentation.- Q2 / H1 FY27'.", "Investor Presentation")
    assert not S.label_only(ORDER_LEAD, ORDER_CAT)


# ------------------------------------------------------------------ Section 9: the robustness suite's two new tests
def test_robustness_label_only_input_returns_not_scored_never_neutral():
    m = Words()
    for cat, subject in ((ORDER_CAT, ORDER_SUBJECT), ("Credit Rating", "X Limited has informed the Exchange about Credit Rating"),
                         ("Outcome of Board Meeting", "X Limited has informed the Exchange about Outcome of Board Meeting")):
        assert label(m, S.gate(True, cat, subject, None, None, None)["text"]) == "not scored"


def test_robustness_description_versus_subject_can_change_the_label():
    m = Words()
    subject = "Asian Paints Limited has informed the Exchange about Credit Rating"
    up = S.gate(True, "Credit Rating", subject, None, "CRISIL has upgraded the long-term rating of the company to AAA from AA+ with a stable outlook.", "pdf")
    down = S.gate(True, "Credit Rating", subject, None, "ICRA has downgraded the long-term rating of the company to A from A+ with a negative outlook.", "pdf")
    assert label(m, S.gate(True, "Credit Rating", subject, None, None, None)["text"]) == "not scored"
    assert label(m, up["text"]) == "clearly_positive" and label(m, down["text"]) == "clearly_negative"   # an upgrade and a downgrade read differently


# ------------------------------------------------------------------ Section 4 L1: event facts
def test_event_facts_of_an_order_a_rating_an_allotment_and_a_board_meeting():
    f = S.event_facts("Bagging/Receiving of orders/contracts. L&T Wins (Significant*) Order for BESS. The order from NTPC Renewable Energy "
                      "Limited is worth Rs 1,500 crore.", ORDER_CAT)
    assert f["order_value_cr"] == 1500.0 and f["order_class"] == "significant" and f["order_client"].startswith("NTPC Renewable Energy Limited")
    up = S.event_facts("CRISIL has upgraded the long-term rating to AAA with a stable outlook.", "Credit Rating")
    down = S.event_facts("ICRA has downgraded the rating to A; outlook negative.", "Credit Rating")
    assert up["rating_agency"] == "CRISIL" and up["rating_action"] == "upgrade" and up["rating_outlook"] == "stable"
    assert down["rating_agency"] == "ICRA" and down["rating_action"] == "downgrade" and down["rating_outlook"] == "negative"
    assert S.event_facts("CARE Ratings has reaffirmed the rating.", "Credit Rating")["rating_action"] == "reaffirmation"
    a = S.event_facts("The committee approved the allotment of 21,098 equity shares to grantees under the Employee Stock Option Scheme.", "Allotment")
    assert a["allotment_count"] == 21098 and a["allotment_of"] == "equity shares" and a["allotment_kind"] == "esop"
    p = S.event_facts("Allotment of 5,00,000 equity shares on a preferential basis at Rs 250 per share.", "Allotment")
    assert p["allotment_kind"] == "preferential" and p["allotment_price"] == 250.0
    b = S.event_facts("The Board approved the financial results and declared an interim dividend of Rs 10 per share.", "Outcome of Board Meeting")
    assert b["board_decisions"] == ["results approved", "dividend"]
    assert S.event_facts("Intimation of the trading window closure.", "Trading Window") is None


# ------------------------------------------------------------------ Section 11: output and aggregation
def test_the_document_block_is_null_unless_scored():
    scored = S.document_block({"s_score": 0.63, "s_state": "read", "s_source": "pdf", "s_pos": 0.70, "s_neu": 0.23, "s_neg": 0.07})
    assert scored == {"status": "scored", "content_source": "pdf", "score": 0.63, "band": "clearly_positive", "label": "positive",
                      "probs": [0.07, 0.23, 0.7], "confidence": 0.7}
    routine = S.document_block({"s_score": None, "s_state": "routine", "s_source": "description"})
    assert routine == {"status": "routine", "content_source": "description", "score": None, "band": "routine", "label": None, "probs": None, "confidence": None}
    empty = S.document_block({"s_score": None, "s_state": "empty", "s_source": "none"})
    assert empty["status"] == "not_scored" and empty["score"] is None and empty["band"] is None and empty["probs"] is None
    neg0 = S.document_block({"s_score": -0.001, "s_state": "read", "s_pos": 0.01, "s_neu": 0.98, "s_neg": 0.011})
    assert str(neg0["score"]) == "0.0"                                                   # never -0.00


def test_the_aggregate_uses_scored_items_only_and_is_null_when_none():
    blocks = [{"status": "scored", "score": 0.5}, {"status": "scored", "score": 0.14}, {"status": "routine", "score": None},
              {"status": "not_scored", "score": None}]
    a = S.aggregate(blocks)
    assert a == {"score": 0.32, "band": "positive", "n_scored": 2, "n_total": 4, "n_routine": 1, "n_not_scored": 1}   # "+0.32 · 2 read"
    none = S.aggregate([{"status": "not_scored", "score": None}, {"status": "routine", "score": None}])
    assert none["score"] is None and none["band"] is None and none["n_scored"] == 0 and none["n_total"] == 2


# ------------------------------------------------------------------ Section 9: neutral share by kind at exactly 0.00
def test_the_job_warns_when_most_of_a_kind_sits_at_exactly_zero():
    assert S.zero_warning({"news": {"read": 100, "neutral": 100, "zero": 91}}) is not None
    assert S.zero_warning({"news": {"read": 100, "neutral": 100, "zero": 90}}) is None       # neutral but not at 0.00: not this warning
    assert S.zero_warning({"news": {"read": 10, "neutral": 10, "zero": 10}}) is None         # too few to judge


# ------------------------------------------------------------------ Section 4A: the routine list is a table; a fault falls back, never stops the job
def test_the_routine_list_falls_back_to_the_built_in_one_when_the_table_cannot_be_read():
    class Broken:
        class pool:
            @staticmethod
            def acquire():
                raise RuntimeError("no database")
    res = asyncio.run(S.load_routine(Broken()))
    assert res["source"] == "built-in"
    assert S.routine_reason("news", "Allotment of Securities", "allotment of 44116 securities pursuant to ESOP/ESPS") == "esop"
    assert S.routine_reason("document", "Analysts/Institutional Investor Meet/Con. Call Updates", "X has informed the Exchange about Schedule of meet") == "meet schedule"
    assert S.routine_reason("news", ORDER_CAT, ORDER_SUBJECT) is None                          # order wins are read, never routine
    assert S.routine_reason("news", "Credit Rating", "X has informed the Exchange about Credit Rating") is None


def test_the_nightly_job_is_not_weakened():
    j = next(x for x in build_jobs({}) if x.name == "news-sentiment")
    assert j.args == ("score-sentiment", "--max-minutes", "30", "--limit", "40000") and j.max_runtime_min == 40 and j.resumable and j.max_attempts == 5
    assert S.TEXT_RULES == "v1.1"                                                            # the version string raised: the job re-scores 730 days

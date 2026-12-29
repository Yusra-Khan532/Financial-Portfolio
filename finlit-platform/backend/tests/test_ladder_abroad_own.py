"""OWN-AI, 22 Dec 2026 (AI-CONTENT's routing check, via the coordinator): a question about another country and nothing Indian never reads an
Indian industry's Learn doc first on a word such as "banks"; the open search then finds the country's own doc (B56 China, B57 Taiwan). A question
that also names India keeps its industry. Stacked on #2189 (a central bank is not the Banks industry)."""
import json

import pytest

from finlit.ask import ladder

BANKS = "/learn/sectors/financial-services/banks"


@pytest.mark.parametrize("q", [
    "How deep is China's property crisis, and how exposed are banks and local governments?",       # CTY-CN-02
    "What is Taiwan's central bank doing on rates and the Taiwan dollar?",                         # CTY-TW-05 (#2189 already)
    "How did US banks do in the Fed's latest stress test?",                                        # BNK-18
    "Are Japanese banks profitable again?", "How are euro area banks funded?", "How exposed are UK banks to property?",
])
def test_a_question_about_another_country_reads_no_indian_industry_doc(q):
    assert ladder.abroad_only(q) and ladder.industry_doc(q) is None


@pytest.mark.parametrize("q, doc", [
    ("How exposed are Indian banks to China?", BANKS),
    ("How do US tariffs affect Indian textiles?", "/learn/sectors/textiles/textiles-apparels"),
    ("How does the Fed's cut affect bank margins in India?", BANKS),
    ("Can you tell us about bank margins?", BANKS),                    # "us" is a word, not the country
])
def test_a_question_that_also_names_india_keeps_its_industry(q, doc):
    assert not ladder.abroad_only(q) and ladder.industry_doc(q) == doc


async def test_with_no_model_a_china_question_searches_every_doc_not_the_banks_doc():
    asked = []

    class Gw:
        async def json(self, path, params):
            asked.append(params)
            # a piece on the question's subject and topic, as the China doc's are (the on-topic guard, #2192, rightly hides a line that
            # shares one word of seven with the question)
            return {"pieces": [{"text": "China's property sales fell for a fourth year as the crisis deepened, leaving banks and local "
                                        "governments exposed to developers' debts.", "doc": "China", "heading": "Property",
                                "cite": "FinLit Learn: China › Property · 22 Dec 2026", "link": "/learn/economy/china#property"}]}
    got = await ladder.no_model(Gw(), "How deep is China's property crisis, and how exposed are banks and local governments?",
                                intro=ladder.DATA_INTRO_NO_MODEL)
    assert asked and all("id" not in p for p in asked)                 # never narrowed to the Banks doc
    assert "China's property sales" in got["text"] and json.dumps(asked)

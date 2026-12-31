"""The Glossary's advice sentences (the coordinator, 29-30 Dec 2026): 48 that tell the reader what to do with money or call a choice good or
sensible for them, and the 52 of 59 borderline ones that do the same, now describe instead (a sentence that says what others do, or what a rule
requires, stays: 7 were kept). Two facts change with them: the closing price (a closing auction for shares with futures and options, as B98 holds)
and derivatives trading hours (to 3:45 pm, as the F&O Academy holds from SEBI's circular of 15 October 2026). glossary_no_advice.json lists each
term, field, old sentence and new one."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHANGES = json.loads((Path(__file__).parent / "glossary_no_advice.json").read_text(encoding="utf-8"))
TERMS = {t["term"]: t for t in json.loads((ROOT / "finlit" / "normalize" / "glossary_data.json").read_text(encoding="utf-8"))["terms"]}
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should|recommend\w*|sensible|you|your|worth a look|be careful)\b", re.I)
IMPERATIVE = re.compile(r"^(Set|Keep|Match|Decide|Avoid|Aim|Compare|Check|Use|Read|Note|Mark|Ask|Track|Pick|Judge|Treat|Claim|Add|Name|Count|"
                        r"Revisit|Repay|Start|Think|Do not|Don't)\b")


def test_every_old_sentence_is_gone_and_its_new_one_stands():
    assert len(CHANGES) == 102 and sum(c["kind"] == "advice" for c in CHANGES) == 48
    for c in CHANGES:
        v = TERMS[c["term"]][c["field"]]
        assert c["old"] not in v and c["new"] in v, (c["term"], c["field"])


def test_no_new_sentence_advises():
    for c in CHANGES:
        if c["kind"] == "fact":
            continue
        assert not ADVICE.search(c["new"]) and not IMPERATIVE.match(c["new"]), (c["term"], c["new"])


def test_the_two_facts_match_what_finlit_holds():
    close = TERMS["Last traded price (LTP) and closing price"]["meaning"]
    assert "closing auction from 3:30 pm to 3:40 pm" in close and "last 30 minutes" in close and "last half hour" not in close
    session = TERMS["Trading session"]["meaning"]
    assert "until 3:45 pm" in session and "SEBI circular of 15 October 2026, in force from 7 December 2026" in session
    b98 = (ROOT / "finlit" / "learn" / "data" / "concepts" / "B98.json").read_text(encoding="utf-8")
    fno = (ROOT / "finlit" / "data" / "fno_academy.json").read_text(encoding="utf-8")
    assert "closing auction from 3:30 pm to 3:40 pm" in b98 and "9:15 am to 3:45 pm" in fno

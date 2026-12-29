"""Line one stands alone (never ends in a colon), on every builder and on the fixed replies; the sources are written "Sources: ..." (the coordinator,
28 Dec 2026)."""
import json
import re
import sys
from pathlib import Path

import pytest
from test_answer_none import ev, on, run  # noqa: F401 (the switch, on)

from finlit.ask import answerdoc as D
from finlit.ask import answernone as N

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import answer_doc_examples as X  # noqa: E402

MADE = {k: v for k, v in X.files().items() if isinstance(v, dict) and v.get("blocks")}


@pytest.mark.parametrize("name", list(MADE))
def test_every_builder_s_line_one_ends_as_a_sentence_and_its_sources_are_named(name):
    doc = MADE[name]
    text = D.to_text(doc)
    one = text.split("\n")[0].rstrip()
    assert D.validate(doc) == [] and not one.endswith((":", ";", ",")) and one[-1] in ".?!\u201d)", one
    line = [x for x in text.split("\n") if x.startswith("Sources")]
    assert len(line) == 1 and re.match(r"Sources: 1\. \S", line[0]) and line[0].endswith(".") and text.endswith(line[0])
    listed = next(b for b in doc["blocks"] if b["kind"] == "sources")["items"]
    assert all(s["name"] in line[0] for s in listed) and f"{len(listed)}. " in line[0]


def test_a_colon_at_the_end_of_line_one_is_a_fault_and_is_mended_on_the_way_out():
    doc = json.loads(json.dumps(next(iter(MADE.values()))))
    doc["blocks"][0]["text"] = "Titan's figures, from its FinLit company report:"
    assert "line one ends in a colon" in D.validate(doc)
    mended = D.fitted(doc)
    assert mended["blocks"][0]["text"] == "Titan's figures, from its FinLit company report." and "line one ends in a colon" not in D.validate(mended)


CARD = "Pidilite Industries (PIDILITIND), from its FinLit company report:\n- Working-capital days: 84 (FY26)"
FIXED = [CARD, "TCS, Infosys and HCL Tech, side by side from their FinLit company reports:\n| Measure |", "Titan (TITAN): what institutions hold, from its shareholding pattern:\n- FII: 16%",
         "Here is what FinLit's own data shows on this, each with its source (answered from FinLit's data, without a written answer):\n\n- Price: 1",
         "Written answers from FinLit AI are part of the paid plans.\n\nHere is what FinLit's own data shows on this, each with its source (no writer):\n- x",
         "Old or new income-tax regime: how to compare the two for your own salary and deductions (FinLit Glossary and calculator steps):\n- Formula: x",
         "From FinLit's India economy page:\n- CPI: 4%", "These had the widest swing in combined net profit (continuing operations) over those quarters:\n- Metals",
         "FinLit does not hold a figure on it. The nearest figures FinLit has are on these pages:\n- TITAN company report"]


@pytest.mark.parametrize("text", FIXED)
def test_the_fixed_replies_open_with_a_sentence(text):
    got = N.opened(text)
    lines = [x for x in got.split("\n") if x]
    assert not any(x.endswith(":") for x in lines[:2]) and len(got) == len(text) and sum(a != b for a, b in zip(got, text)) == 1


@pytest.mark.parametrize("text", ["Titan's profit rose for two reasons:\n- gold", "Sales rose 10%. From its FinLit company report:", "", "- From FinLit company reports: sales rose.\n- x", "- From FinLit's index prices:\n- x",
                                  "Titan's margin rose, FinLit's figures show: 9.5% in FY26.\n- x"])
def test_other_text_is_left_as_it_is(text):
    assert N.opened(text) == text


@pytest.mark.parametrize("wait", [0.0, 0.01])
async def test_a_card_without_a_document_opens_with_a_sentence_in_the_stream(wait):
    got = b"".join(await run([ev("text", text=CARD, more=1), ev("done", engine="card")], wait)).decode()
    assert "FinLit company report.\\n- Working" in got and '"more": 1' in got and "event: doc" not in got


def test_the_tax_card_opens_with_a_sentence():
    """PFT-17, from the card's own words."""
    from pathlib import Path as P

    from finlit.ask import taxcards
    head = re.search(r'"(Old or new income-tax regime: [^"]+:)"', P(taxcards.__file__).read_text()).group(1)
    assert N.opened(head + "\n- a") == head[:-1] + ".\n- a"

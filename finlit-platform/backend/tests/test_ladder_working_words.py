"""The coordinator (27 Dec 2026): FinLit's own working words ("pack", "fact file", "fact builder", "aggregate.", "registry is not built", "stored
on FinLit when") never become a line of an answer, while the published deep reports still carry them. A trailing attribution to the pack is
cut (words removed only); a sentence still holding one goes; a line left with none goes. Every figure is invented."""
import pytest

from finlit.ask import ladder

CITE = " (FinLit Learn: Vega Textiles › Questions people ask · 24 Dec 2026, finlitventures.com/learn/sectors/vega-textiles#faq)"


@pytest.mark.parametrize("line, want", [
    ("- The Vega tariff of 40% ended on 7 Feb 2026, FinLit's pack records." + CITE, "- The Vega tariff of 40% ended on 7 Feb 2026." + CITE),
    ("- Exports for October: the export council, statement of 15 Nov 2026, as recorded in FinLit's pack v44.",
     "- Exports for October: the export council, statement of 15 Nov 2026."),
    ("- Upstream sit resin makers. In the pack's words, prices follow world markets. Pipes pass to dealers." + CITE,
     "- Upstream sit resin makers. Pipes pass to dealers." + CITE),
    ("- Market-share moves: The fact file gives each company's share only for today.", None),
    ("- Deals: none is in the fact builder yet.", None),
    ("- The KPI registry is not built for this sector.", None),
    ("- Vega Foods leads the category. The pack names twelve makers in all." + CITE, "- Vega Foods leads the category." + CITE),
    ("- Exports rose 8%. According to the pack, prices fell.", "- Exports rose 8%."),
    ("- Margins held. Totals are from aggregate.sum of the rows.", "- Margins held."),
    # the coordinator's example: a sentence leaning on the dropped one goes with it; the next one standing on its own stays
    ("- The rate is 40%, the pack notes. It fell later. Exports rose 8%.", "- Exports rose 8%."),
    ("- The pack names three risks. These include debt. The two largest makers borrowed. Vega Foods did not.",
     "- Vega Foods did not."),
])
def test_working_words_are_cut_or_the_sentence_goes(line, want):
    assert ladder.without_working_words(line) == want


@pytest.mark.parametrize("line", [
    "- A bottler makes, packs and sells drinks." + CITE,          # the verb
    "- A pack of cards costs ₹100.", "- Packaging makers grew 4%.",
    "- The Vega tariff of 40% ended on 7 Feb 2026." + CITE,
    "- Ratios as shown. (FinLit Learn: Packs › The pack text · 24 Dec 2026, finlitventures.com/learn/x#p)",   # a cite is never read
    # the coordinator's six (27 Dec 2026): "pack" and "aggregate" as ordinary words of an industry stay
    "- Vega Foods raised its pack sizes in Jul–Sep 2026.", "- The pack price of ₹10 held for a year.",
    "- The pack of twenty cigarettes costs ₹340.", "- Udaan Cells' battery pack lasts 8 years; its pack voltage is 48 V.",
    "- This pack format sells mostly in villages.", "- Sales of the 14 listed makers rose 12% in aggregate.",
])
def test_a_line_without_working_words_comes_back_as_it_is(line):
    assert ladder.without_working_words(line) == line


def test_facts_of_never_gives_a_working_word_line():
    import json
    piece = {"doc": "Vega Textiles", "heading": "Questions people ask", "section": "Questions people ask", "as_of": "2026-12-24",
             "text": "The Vega tariff of 40% ended on 7 Feb 2026, FinLit's pack records. The fact file holds no later figure.",
             "cite": "FinLit Learn: Vega Textiles › Questions people ask · 24 Dec 2026", "link": "finlitventures.com/learn/sectors/vega-textiles#faq"}
    reads = [("search_documents", {"query": "vega tariff"}, json.dumps({"tool": "search_documents", "data": {"learn": [piece]}}))]
    lines, _ = ladder.facts_of(reads, "What is the Vega tariff now?")
    text = "\n".join(lines)
    assert "pack" not in text and "fact file" not in text and "tariff of 40% ended on 7 Feb 2026" in text

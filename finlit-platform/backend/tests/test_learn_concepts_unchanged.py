"""No concept doc says "unchanged" (steady, flat, held at, stable at ...) in a clause that holds two different figures of one kind: FinLit AI's
consistency check reads such a clause as a claim that two different figures are equal, and marks an answer quoting it down. The cause was
wording ("a steady 10%" beside other rates in B76 and B90), so every concept doc is held to it here, not one doc at a time (the coordinator,
24 Dec 2026). Each block of a section is read as an answer quotes it: one line per paragraph, list item, row or FAQ heading."""
import html
import json
import re

from finlit.ask import consistency
from finlit.learn import pack

_BLOCK_END = re.compile(r"</(?:p|li|tr|summary|div|h3|h4)>", re.I)


def _lines(section):
    body = html.unescape(re.sub(r"<[^>]+>", " ", _BLOCK_END.sub("\n", section.get("body_html") or "")))
    return [section.get("lead") or ""] + body.split("\n")


def test_no_concept_doc_calls_two_different_figures_unchanged():
    bad = []
    for doc_id, path in sorted(pack.concept_files().items()):
        for s in json.loads(path.read_text(encoding="utf-8"))["sections"]:
            for line in _lines(s):
                bad += [(doc_id, s["key"], pair, " ".join(line.split())[:120]) for pair in consistency.unchanged_mismatch(line)]
    assert not bad, bad


def test_the_check_still_catches_the_wording_it_is_for():
    # A genuinely wrong line, read block by block as the first test reads every doc, is caught: it calls two different figures unchanged.
    # (B53's old line, "4.3% ..., unchanged from the second estimate, after 2.2% in Apr–Jun", is true, and the sharper check passes it.)
    # B53's rewording is not caught.
    old = {"lead": "", "body_html": "<li>GDP, third estimate: 4.3% annual rate, unchanged from the second estimate's 4.1%.</li>"}
    new = {"lead": "", "body_html": "<li>GDP, third estimate: 4.3% annual rate, as in the second estimate; Apr–Jun grew 2.2%.</li>"}
    assert [p for line in _lines(old) for p in consistency.unchanged_mismatch(line)] == ["4.3% and 4.1%"]
    assert not [p for line in _lines(new) for p in consistency.unchanged_mismatch(line)]

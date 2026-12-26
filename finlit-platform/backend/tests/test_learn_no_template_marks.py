"""No template mark reaches a page (coordinator, 26 Dec 2026: B86's last FAQ answer printed "(SEBI, {D})", a generator's f-string left plain).
Over every published view (the team's pack, the deep industry reports and the concept docs), no stored text, heading, FAQ answer, glossary
note or FinLit AI answer line holds a "{name}" or "{name!r}"-style placeholder, and neither do the pieces FinLit AI answers from."""
import json
import re

from finlit.learn import chunker, content, loader

MARK = re.compile(r"\{[A-Za-z_][A-Za-z0-9_.]*(?:![rsa])?(?::[^{}]{0,12})?\}")


def test_no_stored_view_or_piece_carries_a_template_mark():
    bad = []
    for doc_id, view in content.every_view():
        d = loader.checked(content.stored(doc_id, view))[0]
        for m in MARK.findall(json.dumps(d, ensure_ascii=False)):
            bad.append((doc_id, view, m))
        for p in chunker.pieces(d, "d"):
            for m in MARK.findall(p["text"] + " " + " ".join(p["table_rows"])):
                bad.append((doc_id, view, "piece", m))
    assert not bad, bad[:10]


def test_the_check_catches_the_mark_it_is_for():
    assert MARK.findall("flexibility for QIB sellers (SEBI, {D}).") == ["{D}"]
    assert MARK.findall("{name!r} and {x:,.0f}") == ["{name!r}", "{x:,.0f}"]
    assert not MARK.findall('{"q": 1} and ₹{ } and {1,2}')

"""Marking a passed date never loses a word (28 Dec 2026). content.mark_passed rebuilds a piece that holds a look-ahead cue from its sentences;
the old split could not cross a decimal point, so the text between "₹9.8" and the next sentence end vanished (313 pieces on the 27 Dec pack;
FinLit AI's ALT-18 read "...when the customer pays.3% a year before fees")."""
import re
from datetime import date

from finlit.learn import chunker, content, pack, tree

ALT18 = ("Invoice-discounting platforms let investors pay a business now for an invoice its customer will settle later, earning the difference "
         "when the customer pays. As a worked example on assumed figures, paying ₹9.8 lakh for a ₹10 lakh invoice due in 90 days earns ₹0.2 lakh, "
         "about 8.3% a year before fees. The main risks are that the customer pays late, and that the money can't be got back before it is due.")


def test_the_alt_18_piece_keeps_every_word():
    assert content.mark_passed(ALT18, date(2026, 12, 28), date(2026, 12, 27)) == ALT18


def test_the_sentence_split_covers_the_whole_text():
    for t in (ALT18, "Rs 9.8 lakh?! Yes... ok.  Two spaces.", "e.g. this. And 1.5%.", "No stop at the end 2.5", ". A stray stop", "finlitventures.com/x. Next."):
        assert "".join(m.group(0) for m in content._SENTENCE.finditer(t)) == t


def test_a_passed_date_is_still_noted_beside_decimals():
    t = "The 2.5% bond pays on 3.1 terms. The next release is due on 5 Jan 2026. After 1.5 years, it ends."
    got = content.mark_passed(t, date(2026, 12, 28))
    assert got.startswith("The 2.5% bond pays on 3.1 terms. The next release is due on 5 Jan 2026") and got.endswith("After 1.5 years, it ends.")
    assert got != t and got.replace(content.PASSED_NOTE, "") == t


def test_marking_the_whole_pack_adds_only_the_note():
    day, seen = date(2026, 12, 27), 0
    ids = sorted({d["doc_id"] for d in tree.by_id().values()} | set(pack.deep_ids()))
    for doc_id in ids:
        for view in ("quick", "full"):
            d = content.stored(doc_id, view) if view == "full" else content.stored(doc_id)
            for p in chunker.pieces(d, view) if d else []:
                text = " ".join(p["text"].split())
                got = content.mark_passed(text, day, content.written_on(doc_id, view))
                if got != text:
                    seen += 1
                    rest = got.replace(content.PASSED_NOTE, "")
                    rest = re.sub(r" \(written before that date, \d{1,2} [A-Z][a-z]{2} \d{4}; it has now passed\)", "", rest)
                    assert rest == text, (doc_id, view, text[:120])
    assert seen > 0

"""FinLit AI's pieces once a look-ahead date has passed (the coordinator, 26 Dec 2026): at search time a sentence that looks ahead with a full date
that has passed in India gets " (written before that date; it has now passed)" right after that date. Nothing else changes; a past-tense sentence is
never touched. The page itself is not changed by this (see test_learn_release_due.py for its meta line)."""
from datetime import date, datetime, timezone

from finlit.learn import api as learn_api
from finlit.learn import chunker, content, pack, tree

NOTE = content.PASSED_NOTE
B05_FAQ = "November CPI comes out on Monday 14 December 2026 at 4 pm."


def test_b05s_faq_line_turns_at_midnight_in_india():
    assert any(B05_FAQ in p["text"] for p in chunker.pieces(content.stored("B05"), "d"))
    before = content.today_ist(datetime(2026, 12, 14, 18, 29, 59, tzinfo=timezone.utc))      # 23:59:59 IST, 14 Dec
    after = content.today_ist(datetime(2026, 12, 14, 18, 30, 0, tzinfo=timezone.utc))        # 00:00 IST, 15 Dec
    assert content.mark_passed(B05_FAQ, before) == B05_FAQ
    assert content.mark_passed(B05_FAQ, after) == "November CPI comes out on Monday 14 December 2026 at 4 pm" + NOTE + "."


def test_a_past_tense_sentence_or_a_reference_date_is_never_touched():
    day = date(2026, 12, 27)
    for s in ("November CPI came out on Monday 14 December 2026 at 4 pm.",
              "The November figure was due on 14 Dec 2026 and is not in this report's data.",
              "Trade data for November were due around 15 Dec 2026 from the Ministry of Commerce.",
              "NTPC said on 31 Oct 2026 that its capacity was 91,506 MW; the next results are due by 14 Feb 2027.",
              "No order covers tiles on the list read on 21 Dec 2026; results are due by 14 Feb 2027.",
              "Results, due by 14 Feb 2027, will show whether margins hold after the excise duty of 1 Feb 2026.",
              "November CPI comes out on 14 Dec.",           # no year: not a full date
              ""):
        assert content.mark_passed(s, day) == s, s


def test_two_dates_one_passed_one_ahead_marks_only_the_passed_one():
    b03 = "Next: the minutes on 18 Dec 2026 and the next meeting on 3–5 Feb 2027, two days after the Union Budget."
    assert any(b03 in p["text"] for p in chunker.pieces(content.stored("B03"), "d"))
    out = content.mark_passed(b03, date(2026, 12, 27))
    assert out == b03.replace("18 Dec 2026", "18 Dec 2026" + NOTE) and out.count(NOTE) == 1
    assert content.mark_passed(out, date(2026, 12, 27)) == out                        # applied twice, still one note
    assert content.mark_passed(b03, date(2027, 2, 6)).count(NOTE) == 2                # both passed by then
    around = "The core industries figure for November is due around 21 Dec 2026."
    assert content.mark_passed(around, date(2026, 12, 26)) == around and NOTE in content.mark_passed(around, date(2026, 12, 27))


# The full pack on 27 Dec 2026: every sentence the rule marks (listed for the coordinator in the PR). A pack change that moves this list is meant to be
# seen here and the list read again, not the count changed to fit.
MARKED_27_DEC = {
    "A-B-capital-goods--industrial-products--castings-forgings": 2, "A-B-capital-goods--industrial-products--electrodes-refractories": 1,
    "A-B-chemicals--chemicals-petrochemicals--carbon-black": 1, "A-B-chemicals--chemicals-petrochemicals--trading-chemicals": 1,
    "A-B-consumer-durables--consumer-durables--ceramics": 1, "A-B-consumer-durables--consumer-durables--granites-marbles": 1,
    "A-B-consumer-durables--consumer-durables--plywood-boards-laminates": 1, "A-B-consumer-durables--consumer-durables--sanitary-ware": 1,
    "A-B-fast-moving-consumer-goods--food-products--seafood": 1, "A-B-metals-mining--non-ferrous-metals--copper": 1,
    "A-B-services--commercial-services-supplies--trading-distributors": 2, "A-B-services--engineering-services--dredging": 1,
    "B03": 1, "B05": 1, "B36": 1,
}


def test_the_full_pack_count_of_marked_sentences_on_27_december():
    day, got = date(2026, 12, 27), {}
    ids = sorted({d["doc_id"] for d in tree.by_id().values()} | set(pack.deep_ids()))
    for doc_id in ids:
        seen = set()
        for view in ("quick", "full"):
            d = content.stored(doc_id, view) if view == "full" else content.stored(doc_id)
            for p in chunker.pieces(d, view) if d else []:
                text = " ".join(p["text"].split())
                for s in content._SENTENCE.finditer(content.mark_passed(text, day)):
                    if NOTE in s.group(0):
                        seen.add(s.group(0).strip())
        if seen:
            got[doc_id] = len(seen)
    assert got == MARKED_27_DEC


async def test_finlit_ais_search_results_carry_the_mark_and_the_table_rows_do_not(monkeypatch):
    found = [{"text": B05_FAQ, "rows": ["Mon 14 Dec 2026, 4 pm · CPI for November"], "link": "/x", "cite": "c", "access": "free"}]

    async def search(*a, **k):
        return [dict(x) for x in found]
    monkeypatch.setattr(learn_api.piece_search, "query_vector", lambda q: (None, None))
    monkeypatch.setattr(learn_api.piece_search, "search", search)
    monkeypatch.setattr(content, "today_ist", lambda now=None: date(2026, 12, 27))
    got = await learn_api._pieces(None, "when is cpi out", "free", None, 5)
    assert got[0]["text"].endswith("4 pm" + NOTE + ".") and got[0]["rows"] == found[0]["rows"]

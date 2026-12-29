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
    assert content.mark_passed(b03, date(2027, 2, 6)).count(NOTE) == 1                # "3–5 Feb 2027" is a range: left as written, like "between"
    around = "The core industries figure for November is due around 21 Dec 2026."
    assert content.mark_passed(around, date(2026, 12, 26)) == around and NOTE in content.mark_passed(around, date(2026, 12, 27))


# The full pack on 27 Dec 2026: every sentence the rule marks (17 with a full date, 15 placed by the text's own date) (listed for the coordinator in the PR). A pack change that moves this list is meant to be
# seen here and the list read again, not the count changed to fit.
# 28 Dec 2026 (32 to 39, the coordinator's yes): the sentence split lost the text between a decimal point ("15.4%") and the next sentence end in
# 313 pieces, and with it 7 passed dates: construction-vehicles and industrial-gases (0 to 1); ceramics, granites-marbles,
# plywood-boards-laminates, sanitary-ware and trading-metals (1 to 2), each "The core industries data for November, due around 21 Dec 2026".
MARKED_27_DEC = {
    "A-B-capital-goods--agricultural-commercial-construction-vehicles--construction-vehicles": 1,
    "A-B-capital-goods--industrial-products--castings-forgings": 2, "A-B-capital-goods--industrial-products--electrodes-refractories": 1,
    "A-B-chemicals--chemicals-petrochemicals--carbon-black": 1, "A-B-chemicals--chemicals-petrochemicals--industrial-gases": 1, "A-B-chemicals--chemicals-petrochemicals--trading-chemicals": 2,
    "A-B-consumer-durables--consumer-durables--ceramics": 2, "A-B-consumer-durables--consumer-durables--granites-marbles": 2,
    "A-B-consumer-durables--consumer-durables--leather-and-leather-products": 1, "A-B-consumer-durables--consumer-durables--plywood-boards-laminates": 2,
    "A-B-consumer-durables--consumer-durables--sanitary-ware": 2, "A-B-fast-moving-consumer-goods--food-products--seafood": 2,
    "A-B-forest-materials--paper-forest-jute-products--jute-jute-products": 1, "A-B-metals-mining--ferrous-metals--pig-iron": 1,
    "A-B-metals-mining--metals-minerals-trading--trading-metals": 2, "A-B-metals-mining--non-ferrous-metals--copper": 1,
    "A-B-services--commercial-services-supplies--trading-distributors": 2, "A-B-services--engineering-services--dredging": 1,
    "A-B-textiles--textiles-apparels--trading-textile-products": 1,
    "B03": 2, "B05": 3, "B06": 1, "B09": 1, "B14": 1, "B16": 1, "B20": 1, "B36": 1,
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
                for s in content._SENTENCE.finditer(content.mark_passed(text, day, content.written_on(doc_id, view))):
                    if "(written before that date" in s.group(0):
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


def test_a_next_cue_straight_before_a_colon_still_governs_the_date():
    day = date(2026, 12, 27)
    for cue in ("Next release", "Next meeting", "Next data", "Next"):
        assert content.mark_passed(f"{cue}: 14 December 2026.", day) == f"{cue}: 14 December 2026{NOTE}.", cue
    assert content.mark_passed("Data source: 14 December 2026; it is due later.", day) == "Data source: 14 December 2026; it is due later."


WRITTEN = date(2026, 12, 13)


def test_a_date_without_a_year_is_placed_by_the_texts_own_day_and_the_note_names_the_year():
    b05 = "November CPI comes on Monday 14 Dec at 4 pm."
    assert content.written_on("B05", "quick") == WRITTEN and any(b05 in p["text"] for p in chunker.pieces(content.stored("B05"), "x"))
    assert content.mark_passed(b05, date(2026, 12, 14), WRITTEN) == b05                       # the day itself has not passed
    assert content.mark_passed(b05, date(2026, 12, 15), WRITTEN) == \
        "November CPI comes on Monday 14 Dec at 4 pm (written before that date, 14 Dec 2026; it has now passed)."
    # the year boundary: "4 Jan" in a text of 20 Dec is next January
    assert content.mark_passed("Results are due on 4 Jan.", date(2027, 1, 5), date(2026, 12, 20)) == \
        "Results are due on 4 Jan (written before that date, 4 Jan 2027; it has now passed)."


def test_a_date_without_a_year_is_left_alone_when_any_condition_fails():
    late = date(2027, 6, 1)
    assert content.mark_passed("The November bulletin comes on Wed 15 Dec.", late, WRITTEN) == "The November bulletin comes on Wed 15 Dec."   # Tue
    assert content.mark_passed("The November bulletin comes on Tue 15 Dec.", late, None) == "The November bulletin comes on Tue 15 Dec."     # no date
    assert content.mark_passed("The survey is due on 14 Mar.", late, WRITTEN) == "The survey is due on 14 Mar."           # 91 days on: over 60
    assert content.mark_passed("The data came on 14 Dec.", late, WRITTEN) == "The data came on 14 Dec."                    # no look-ahead cue
    # deliberately unmarked (the coordinator, 26 Dec 2026): "will report on", "to open on", a range, a month alone
    for s in ("The company will report on 14 Dec 2026.", "The issue is to open on 14 Dec 2026.", "It is due between 20 and 22 Dec 2026.",
              "The next release is due in December 2026."):
        assert content.mark_passed(s, late, WRITTEN) == s, s

"""A how-to's numbered steps reach FinLit AI's answer as steps (AI-CONTENT, 24 Dec 2026; the coordinator's yes for a post-launch PR).

Learn's chunker joined all whitespace, so "Compare totals. 1. Find the reference rate … 2. Ask each bank …" was stored, and quoted, as one
run-on line: the member never saw the steps as steps, and the answer check's step count found none (CUR-15 "no steps in order"). The chunker now
puts each step of a run 1., 2., 3. ... on its own line (content_hash "v7"), and the no-model answer keeps those lines when it quotes a piece."""
from finlit.ask import bankcheck
from finlit.ask.ladder import _clip, piece_lines, piece_text
from finlit.learn import chunker, content

HOWTO = ("Compare each bank's total rupees against the day's reference rate. 1. Find the reference rate: FBIL's rate was ₹92.9061 on "
         "23 Dec 2026. 2. Ask each bank for its rate and fees. 3. Markup = bank rate ÷ reference rate − 1. 4. Add the fees.")


def test_a_run_of_steps_is_put_on_its_own_lines():
    out = chunker._steps(" ".join(HOWTO.split()))
    lines = out.split("\n")
    assert lines[0] == "Compare each bank's total rupees against the day's reference rate."
    assert [ln[:3] for ln in lines[1:]] == ["1. ", "2. ", "3. ", "4. "]
    assert " ".join(out.split()) == " ".join(HOWTO.split())                 # no word added or lost


def test_what_is_not_a_run_of_steps_is_left_alone():
    for s in ("Revenue grew 4.3% in FY26. 1. Only a lone step here.",          # one step is not a list
              "In 2020. 2. Out of order. 1. First. 3. Third.",                 # 2 before 1: left as it is
              "GDP grew 4.3% and 2.2% in the two quarters.",                   # decimals are not steps
              "The ratio is 1. 5 per cent of it is cash."):                    # "1." after a figure, not after a sentence end
        assert chunker._steps(s) == s, s


def test_a_doc_piece_keeps_its_steps_and_the_answer_quotes_them():
    doc = {"doc_id": "T01", "title": "Test", "sections": [
        {"no": 1, "key": "faq", "title": "Questions people ask", "access": "free", "lead": "Short answers.",
         "body_html": f'<details class="kd-dd"><summary>How do I compare bank exchange-rate markups?</summary><div><p>{HOWTO}</p></div></details>'}]}
    piece = next(p for p in chunker.pieces(doc, "2026-12-24") if "Find the reference rate" in p["text"])
    assert "\n1. Find the reference rate" in piece["text"] and "\n4. Add the fees." in piece["text"]
    p = {"doc": "Test", "heading": piece.get("heading"), "text": piece["text"], "section": "Questions people ask", "as_of": "2026-12-24"}
    assert "\n2. Ask each bank" in piece_text(p)
    [line] = piece_lines([p])
    assert line.startswith("- ") and "\n1. Find the reference rate" in line
    # the answer check's step rule (two or more numbered lines) now sees the steps it could not before
    assert len(bankcheck.STEPS.findall(line)) >= 2
    assert len(bankcheck.STEPS.findall(" ".join(line.split()))) == 0


def test_search_keeps_the_steps_when_it_shortens_a_piece():
    # Learn search's result shortened the text with " ".join(text.split()[:TEXT_WORDS]), which undid the lines; it keeps them now, with no mark
    t = chunker._steps(" ".join(HOWTO.split()))
    assert chunker.first_words(t, 260) == t
    assert chunker.first_words(t, 12) == "Compare each bank's total rupees against the day's reference rate.\n1. Find"


def test_clip_counts_words_across_lines_and_keeps_them():
    assert _clip("a b c\n1. d e\n2. f g h", 5) == "a b c\n1. d…"
    assert _clip("a b c\n1. d e", 6) == "a b c\n1. d e"           # "1." is a word, as in the one-line clip
    assert _clip("a b c d e f", 5) == "a b c d e…"
    assert _clip("a b c d e\n1. f", 5) == "a b c d e…"


def test_v7_is_in_the_content_hash():
    import inspect
    assert 'h.update(b"v7")' in inspect.getsource(content.content_hash)

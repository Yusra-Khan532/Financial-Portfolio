"""The suite's memory of checks.check_words and chunker.pieces (tests/learn_memo.py): it gives exactly the answers the functions give, a changed
input or setting is worked out afresh, a caller cannot change what is kept, and the verifying mode catches a wrong kept answer."""
import pytest

from finlit.learn import checks, chunker
from learn_memo import Memo


def test_the_session_memory_is_installed_and_gives_the_functions_answers():
    assert isinstance(checks.check_words, Memo) and isinstance(chunker.pieces, Memo)
    text = "<p>You should buy this stock now; it is a multibagger.</p>"
    assert checks.check_words("x", text) == checks.check_words.original("x", text)
    assert checks.check_words("x", text) == checks.check_words.original("x", text)        # the kept answer too


def test_a_changed_setting_is_worked_out_afresh(monkeypatch):
    calls = []

    def f(x):
        calls.append(x)
        return [{"x": x, "s": setting[0]}]
    setting = ["a"]
    m = Memo("f", f, lambda: setting[0], verify=False)
    assert m(1) == [{"x": 1, "s": "a"}] and m(1) == [{"x": 1, "s": "a"}] and calls == [1]
    setting[0] = "b"                                   # e.g. a test setting chunker.ITEM_SECTIONS = ()
    assert m(1) == [{"x": 1, "s": "b"}] and calls == [1, 1]


def test_a_caller_changing_its_answer_cannot_change_what_is_kept():
    m = Memo("f", lambda x: [{"x": x}], lambda: None, verify=False)
    got = m(1)
    got[0]["x"] = "changed"
    got.append("more")
    assert m(1) == [{"x": 1}]


def test_the_verifying_mode_fails_on_a_wrong_kept_answer():
    m = Memo("f", lambda x: [x], lambda: None, verify=True)
    m(1)
    m.kept[next(iter(m.kept))] = ["wrong"]
    with pytest.raises(AssertionError, match="differs from a fresh one"):
        m(1)


def test_pieces_kept_for_a_doc_carry_each_call_s_own_date():
    from finlit.learn import content, loader
    doc_id, view = next(iter(content.every_view()))
    doc = loader.checked(content.stored(doc_id, view))[0]                 # a real doc, as the loader passes it
    a = chunker.pieces(doc, "2026-12-01T00:00:00")
    b = chunker.pieces(doc, "2026-12-22T10:00:00")                        # the kept answer, with this call's date
    assert a and [p["as_of"] for p in b] == ["2026-12-22T10:00:00"] * len(b)
    assert b == chunker.pieces.original(doc, "2026-12-22T10:00:00")


def test_ci_shard_0_verifies_every_kept_answer_on_every_run():
    from pathlib import Path
    import yaml
    wf = yaml.safe_load((Path(__file__).resolve().parents[3] / ".github" / "workflows" / "platform-ci.yml").read_text())
    steps = [s for job in wf["jobs"].values() for s in job.get("steps", []) if s.get("name") == "Backend tests (this shard's files)"]
    assert steps and steps[0]["env"]["LEARN_MEMO_VERIFY"] == "${{ matrix.shard == 0 && 'all' || '' }}"


_DOC = {"doc_id": "T1", "title": "Test doc", "sections": [
    {"key": "s1", "title": "One", "access": "free", "lead": "Revenue grew 12% in FY26.",
     "body_html": '<p>Revenue grew 12%; see <a href="https://www.example.com/r">the filing</a>.</p><table><tr><td>FY26</td><td>12%</td></tr></table>'},
    {"key": "s2", "title": "Two", "access": "paid", "lead": "Margins held at 18%.", "body_html": "<p>Margins held at 18% across the year.</p>"}]}


def test_chunks_and_run_doc_are_kept_too_and_give_the_functions_answers():
    assert isinstance(chunker.chunks, Memo) and isinstance(checks.run_doc, Memo)
    for _ in range(2):                                                                      # the fresh answer, then the kept one
        assert chunker.chunks(_DOC, "2026-12-23T10:00:00") == chunker.chunks.original(_DOC, "2026-12-23T10:00:00")
        assert checks.run_doc(_DOC) == checks.run_doc.original(_DOC)


def test_kept_chunks_carry_each_call_s_own_date():
    a = chunker.chunks(_DOC, "2026-12-23T10:00:00")
    b = chunker.chunks(_DOC, "2026-12-24T09:30:00")
    assert {c["as_of"] for c in a} == {"2026-12-23T10:00:00"} and {c["as_of"] for c in b} == {"2026-12-24T09:30:00"}
    assert [dict(c, as_of=None) for c in a] == [dict(c, as_of=None) for c in b]


def test_a_check_a_test_swaps_gives_run_doc_a_fresh_answer(monkeypatch):
    before = checks.run_doc(_DOC)
    extra = checks.Issue("error", "T1", "swapped in by a test", "test_rule")
    monkeypatch.setattr(checks, "check_links", lambda where, html, company_domains=(): [extra])
    after = checks.run_doc(_DOC)
    assert sum(i.rule == "test_rule" for i in after) == 2 and not any(i.rule == "test_rule" for i in before)
    monkeypatch.undo()
    assert checks.run_doc(_DOC) == before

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

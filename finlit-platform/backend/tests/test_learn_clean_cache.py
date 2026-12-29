"""The Learn clean answers kept between CI shards (tests/conftest.py CleanKeeper, LEARN_CLEAN_CACHE, 22 Dec 2026): an answer comes from the file only
when the code that makes it, the Python version and the published-address map are the ones of this run; LEARN_CLEAN_VERIFY=all makes every answer
from the file afresh and fails on a difference; without it a sample is checked and one difference throws the file away. Every test sees exactly what
content.clean gives."""
import json
import sys
from types import SimpleNamespace

import pytest

from conftest import CLEAN_CHECK_EVERY, CleanKeeper, _clean_key, _read_clean_file, _text_key, _write_clean_file


class Clean:
    """A stand-in for content.clean that counts its calls."""

    def __init__(self):
        self.calls = []

    def __call__(self, h):
        self.calls.append(h)
        return f"<clean>{h}</clean>"


@pytest.fixture
def mods(tmp_path):
    (tmp_path / "sanitize.py").write_text("# sanitize v1\n")
    (tmp_path / "content.py").write_text("# content v1\n")
    addresses = {"/learn/a": "/learn/a"}
    content = SimpleNamespace(__file__=str(tmp_path / "content.py"), published_slugs=lambda: addresses)
    sanitize = SimpleNamespace(__file__=str(tmp_path / "sanitize.py"))
    return SimpleNamespace(content=content, sanitize=sanitize, path=str(tmp_path / "clean.json.gz"), tmp=tmp_path, addresses=addresses)


@pytest.fixture
def no_random_checks(monkeypatch):
    import conftest
    monkeypatch.setattr(conftest.random, "random", lambda: 1.0)   # only every CLEAN_CHECK_EVERY-th answer is checked


TEXTS = [f"<p>text {i}</p>" for i in range(60)]


def _fill(mods, texts=TEXTS):
    k = CleanKeeper(Clean(), mods.content, mods.sanitize, mods.path)
    for t in texts:
        k(t)
    k.save()
    return k


def test_a_second_run_takes_the_answers_from_the_file_and_checks_a_sample(mods, no_random_checks):
    first = _fill(mods)
    assert len(first.original.calls) == len(TEXTS)
    again = CleanKeeper(Clean(), mods.content, mods.sanitize, mods.path)
    got = [again(t) for t in TEXTS]
    assert got == [f"<clean>{t}</clean>" for t in TEXTS]
    assert again.used == len(TEXTS) and again.checked == len(again.original.calls) == -(-len(TEXTS) // CLEAN_CHECK_EVERY)


@pytest.mark.parametrize("change", ["sanitize code", "content code", "python", "addresses"])
def test_a_changed_code_file_python_version_or_address_map_reads_nothing_from_the_file(mods, monkeypatch, change):
    _fill(mods)
    if change == "sanitize code":
        (mods.tmp / "sanitize.py").write_text("# sanitize v2\n")
    elif change == "content code":
        (mods.tmp / "content.py").write_text("# content v2\n")
    elif change == "python":
        monkeypatch.setattr(sys, "version", sys.version + " (another build)")
    else:
        other = {"/learn/a": "/learn/a", "/learn/b": "/learn/b"}
        monkeypatch.setattr(mods.content, "published_slugs", lambda: other)
    again = CleanKeeper(Clean(), mods.content, mods.sanitize, mods.path)
    for t in TEXTS:
        again(t)
    assert again.used == 0 and len(again.original.calls) == len(TEXTS)


def test_verify_all_makes_every_answer_afresh_and_a_wrong_file_fails(mods):
    _fill(mods)
    k = CleanKeeper(Clean(), mods.content, mods.sanitize, mods.path, verify_all=True)
    assert [k(t) for t in TEXTS] == [f"<clean>{t}</clean>" for t in TEXTS] and len(k.original.calls) == len(TEXTS)
    key, entries = _read_clean_file(mods.path)
    entries[_text_key(TEXTS[7])] = "<p>not what clean gives</p>"
    _write_clean_file(mods.path, key, entries)
    k = CleanKeeper(Clean(), mods.content, mods.sanitize, mods.path, verify_all=True)
    with pytest.raises(AssertionError, match="the file is wrong"):
        for t in TEXTS:
            k(t)


def test_without_verify_all_a_wrong_answer_found_by_the_check_drops_the_file_and_the_fresh_answer_is_used(mods, no_random_checks):
    _fill(mods)
    key, entries = _read_clean_file(mods.path)
    entries[_text_key(TEXTS[0])] = "<p>not what clean gives</p>"          # the first answer taken is always checked
    _write_clean_file(mods.path, key, entries)
    k = CleanKeeper(Clean(), mods.content, mods.sanitize, mods.path)
    assert [k(t) for t in TEXTS] == [f"<clean>{t}</clean>" for t in TEXTS]
    assert k.dropped and len(k.original.calls) == len(TEXTS)                 # nothing else came from the file
    k.save()
    assert _read_clean_file(mods.path)[1][_text_key(TEXTS[0])] == "<p>not what clean gives</p>"   # a dropped file is never written back


def test_a_new_address_map_mid_session_is_kept_apart_and_the_save_keeps_the_map_most_of_the_session_used(mods, monkeypatch):
    k = CleanKeeper(Clean(), mods.content, mods.sanitize, mods.path)
    for t in TEXTS:
        k(t)
    other = {"/learn/z": "/learn/z"}
    monkeypatch.setattr(mods.content, "published_slugs", lambda: other)     # a test made the map again, and it stays so at the end
    k("<p>one text under the other map</p>")
    k.save()
    key, entries = _read_clean_file(mods.path)
    assert key == _clean_key(mods.content, mods.sanitize, mods.addresses)
    assert len(entries) == len(TEXTS)


def test_without_a_file_named_nothing_is_read_or_written(mods):
    k = CleanKeeper(Clean(), mods.content, mods.sanitize, None)
    for t in TEXTS + TEXTS:
        k(t)
    k.save()
    assert len(k.original.calls) == len(TEXTS) and not (mods.tmp / "clean.json.gz").exists()


def test_the_real_clean_answers_survive_the_file_unchanged(tmp_path):
    from finlit.learn import content, pack, sanitize
    raw = pack.doc(content.PSB, "quick") or {}
    texts = [s.get("body_html") or "" for s in raw.get("sections") or []][:40]
    assert texts, "the pack's private-sector bank doc has no sections"
    def real(h):                                   # content.clean itself (during the suite content.clean is the session's own keeper)
        return sanitize.drop_preview(sanitize.clean(h or "", content.link_for, content.go_for))
    path = str(tmp_path / "clean.json.gz")
    first = CleanKeeper(real, content, sanitize, path)
    made = [first(t) for t in texts]
    first.save()
    again = CleanKeeper(real, content, sanitize, path, verify_all=True)   # every answer from the file is made afresh and compared
    assert [again(t) for t in texts] == made and again.used == len(set(texts))
    assert json.loads(json.dumps(made)) == made

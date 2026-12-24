"""CI speed (22 Dec 2026, two more on 23 Dec): the test suite keeps the answers of pure functions the Learn loader calls thousands of times per run
(checks.check_words and chunker.pieces; since 23 Dec also chunker.chunks and checks.run_doc, see the fixture).

A forced Learn loader sync (learn/loader.py sync(force=True)) is called by about 40 tests directly and by about 40 more through
test_learn_640._seed; each one spends about 26 s of CPU in two functions whose answer depends only on their arguments and on a few module settings:
checks.check_words (the wording checks, about 10,000 calls a sync) and chunker.pieces (the AI pieces of each doc, 589 calls a sync). Measured on
22 Dec 2026: a warm forced sync, 58 s, of which 7.7 s check_words and 18 s pieces.

Here each answer is kept for the test session, keyed by a sha256 of the exact arguments AND of the module settings the function reads (checks.CALLS,
chunker.ITEM_SECTIONS and the word and row limits), so a test that changes an input or a setting gets a fresh answer. Answers are deep-copied in and
out, so a caller that changes the list it got cannot change what is kept.

With LEARN_MEMO_VERIFY=all (CI's backend shard 0, every run), EVERY answer taken from memory is also worked out afresh and compared: a difference
fails the test at once, naming the function. That shard therefore runs at the old speed and proves the memory right on each run.

The live site is unchanged: this is test infrastructure only (a session fixture that swaps the module attribute and puts the original back), and
the tests of check_words and pieces themselves get the same answers they always did.
"""
import copy
import hashlib
import json
import os

import pytest


def _digest(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=repr, ensure_ascii=False).encode()).hexdigest()


class Memo:
    """`key(args, kwargs)` picks what the answer depends on (default: all of it); `finish(answer, args, kwargs)` puts back what the key left out."""

    def __init__(self, name, original, settings, verify, key=None, finish=None):
        self.name, self.original, self.settings, self.verify = name, original, settings, verify
        self.key = key or (lambda args, kwargs: (args, kwargs))
        self.finish = finish or (lambda out, args, kwargs: out)
        self.kept, self.hits, self.misses = {}, 0, 0

    def __call__(self, *args, **kwargs):
        key = _digest(self.settings(), self.key(args, kwargs))
        if key in self.kept:
            self.hits += 1
            got = self.finish(copy.deepcopy(self.kept[key]), args, kwargs)
            if self.verify:
                fresh = self.original(*args, **kwargs)
                if fresh != got:
                    raise AssertionError(f"learn_memo: a kept answer of {self.name} differs from a fresh one: the memory is wrong")
            return got
        self.misses += 1
        out = self.original(*args, **kwargs)
        self.kept[key] = copy.deepcopy(out)
        return out


@pytest.fixture(autouse=True, scope="session")
def _learn_memo():
    try:
        from finlit.learn import checks, chunker
    except Exception:
        yield
        return
    verify = os.environ.get("LEARN_MEMO_VERIFY") == "all"
    words = Memo("checks.check_words", checks.check_words, lambda: (id(checks.CALLS), len(checks.CALLS)), verify)
    # pieces(doc, as_of): as_of (the sync's clock, new on every sync) is only copied into each piece's "as_of", so it is left out of the key and
    # set on the kept answer's pieces (the verifying mode compares with a fresh call made with the real as_of)
    def pieces_key(args, kwargs):
        a = dict(zip(("doc", "as_of"), args), **kwargs)
        return a["doc"]

    def pieces_finish(out, args, kwargs):
        as_of = dict(zip(("doc", "as_of"), args), **kwargs)["as_of"]
        for p in out:
            p["as_of"] = as_of
        return out
    pieces = Memo("chunker.pieces", chunker.pieces,
                  lambda: (tuple(chunker.ITEM_SECTIONS), chunker.MAX_WORDS, chunker.PART_WORDS, chunker.MIN_WORDS, chunker.TABLE_ROWS,
                           chunker.TABLE_ROW_LIMIT), verify, key=pieces_key, finish=pieces_finish)
    # chunks(doc, as_of, sources_by_section): the same treatment as pieces (as_of only copied into each chunk). Measured 23 Dec 2026: 3.6 s of a
    # warm forced sync's 30.9 s
    def chunks_key(args, kwargs):
        a = dict(zip(("doc", "as_of", "sources_by_section"), args), **kwargs)
        return a["doc"], a.get("sources_by_section")

    def chunks_finish(out, args, kwargs):
        as_of = dict(zip(("doc", "as_of", "sources_by_section"), args), **kwargs)["as_of"]
        for c in out:
            c["as_of"] = as_of
        return out
    chunks = Memo("chunker.chunks", chunker.chunks, lambda: (id(chunker._text), id(chunker._plain)), verify, key=chunks_key, finish=chunks_finish)
    # run_doc(doc, allow): every check a doc gets before it publishes, 2.7 s of a warm forced sync. Its answer depends on the doc and on what the
    # checks module holds: the identity of each check function (a test that swaps one gets a fresh answer) and the lists and patterns they read
    run_doc = Memo("checks.run_doc", checks.run_doc,
                   lambda: (tuple(id(getattr(checks, f)) for f in ("check_lead", "check_words", "check_links", "check_samples", "check_words_limit",
                                                                    "run_section", "run_block", "sample_marks")),
                            id(checks.CALLS), len(checks.CALLS), checks.OFFICIAL, checks.REGULATED_DISCLOSURE, checks.BROKERS,
                            sorted(checks.NAV_SECTIONS), checks.NON_ANSWER.pattern), verify)
    checks.check_words, chunker.pieces, chunker.chunks, checks.run_doc = words, pieces, chunks, run_doc
    yield
    checks.check_words, chunker.pieces, chunker.chunks, checks.run_doc = words.original, pieces.original, chunks.original, run_doc.original

"""Task #715 (Discover pack of 13 Dec 2026, 01 §10): each earnings-call topic carries its tone counts (Positive, Mixed, Negative) so the topic card's
tone bar is drawn from the whole topic, not from a sample. Pure: tone_counts() on the entries overview() builds."""

from finlit.discovery import sources as S


def entry(label):
    return {"symbol": "X", "tone": {"score": 0.1, "label": label}}


def test_tone_counts_count_each_label_and_leave_out_calls_with_no_tone():
    got = S.tone_counts([entry("Positive"), entry("Positive"), entry("Mixed"), entry("Negative"), entry(None), {"symbol": "Y"}])
    assert got == {"Positive": 2, "Mixed": 1, "Negative": 1}


def test_tone_counts_of_an_empty_topic_are_zero():
    assert S.tone_counts([]) == {"Positive": 0, "Mixed": 0, "Negative": 0}


def test_the_overview_puts_the_counts_on_every_bucket():
    import inspect
    src = inspect.getsource(S.overview)
    assert '"tones": tone_counts(entries)' in src

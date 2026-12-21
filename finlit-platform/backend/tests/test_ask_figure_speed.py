"""The upgrade plan's target "figure answer speed p50 under 10 s" (20 Dec 2026), measured: every answer that carries figures (a fresh answer with
a figure line, and an answer card) keeps its seconds a day (Redis ask:figspeed:<day>, ask/api.figure_speed), and the scorecard's speed row reads
the last 7 days against the target (ask/scorecard.figure_line)."""
from datetime import date

from finlit.ask import api as ask_api, scorecard as SC


def test_the_figure_line_reads_half_within_against_the_10_s_target():
    assert SC.figure_line([]) == ("Answers with figures: none timed yet (target: half within 10 s).", {})
    line, nums = SC.figure_line([4.0, 6.0, 8.0, 30.0])
    assert nums["figureN"] == 4 and nums["figureMedian"] < 10 and nums["figureTargetMet"] is True and line.endswith(": met.")
    line2, nums2 = SC.figure_line([12.0, 14.0, 9.0])
    assert nums2["figureTargetMet"] is False and line2.endswith("not met yet.")


def test_the_speed_row_carries_the_figure_answers_in_both_of_its_forms():
    with_first = SC.speed_row([1.0, 2.0], [5.0, 9.0], figure=[5.0, 9.0])
    assert any(x.startswith("Answers with figures: half within") for x in with_first["lines"]) and with_first["numbers"]["figureN"] == 2
    no_first = SC.speed_row([], [5.0], figure=[])
    assert any("none timed yet" in x for x in no_first["lines"])
    assert SC.speed_row([1.0], [2.0])["status"] == SC.speed_row([1.0], [2.0], figure=[30.0])["status"]   # the row's own status is unchanged


class _Redis:
    def __init__(self):
        self.lists = {}

    def pipeline(self, transaction=False):
        r = self

        class P:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            def lpush(self, k, v):
                r.lists.setdefault(k, []).insert(0, str(v))

            def ltrim(self, k, a, b):
                r.lists[k] = r.lists[k][a:b + 1]

            def expire(self, *a):
                pass

            async def execute(self):
                pass
        return P()

    async def lrange(self, k, a, b):
        return [x.encode() for x in self.lists.get(k, [])]


class _Store:
    def __init__(self):
        self.redis = _Redis()


async def test_each_answer_with_figures_is_timed_and_the_scorecard_reads_the_week():
    st = _Store()
    await ask_api.figure_speed(st, 7.25)
    await ask_api.figure_speed(st, 3.5)
    await ask_api.figure_speed(st, 99.0, checking=True)                       # a test question is never counted
    [(key, vals)] = st.redis.lists.items()
    assert key.startswith("ask:figspeed:") and vals == ["3.5", "7.25"]
    day = date.fromisoformat(key.split(":")[-1])
    assert sorted(await SC.figure_seconds(st.redis, day)) == [3.5, 7.25]


async def test_a_counter_that_fails_never_breaks_an_answer():
    class Broken:
        def pipeline(self, **k):
            raise RuntimeError("redis down")

    class S:
        redis = Broken()
    await ask_api.figure_speed(S(), 4.0)                                      # no exception

"""The CPU time a block of code itself spends, for the tests' linear-time guards (CI speed, 22 Dec 2026).

time.thread_time() counts a thread's user AND system time. In a long test process with a large heap, the system part grows with work the code
under test did not ask for (page faults and swapping under memory pressure; touching 400 MB of fresh pages measured 0.17 s of system time against
0.02 s of user time), and a full pass of Python's garbage collector over every other test's objects can land inside the timed block. A guard of
0.5 s on 0.04 s of real work was failed that way once (test_ask_figcheck_762, 0.60 s in a long local run, 3/3 alone).

    with own_cpu() as took:
        work()
    assert took() < 0.5

collects garbage first, pauses the collector for the block and reads this thread's USER time (getrusage RUSAGE_THREAD; thread_time where that is
not available). A slow (polynomial) pattern still burns user time and still fails every limit, which stays as it was.
"""
import gc
import resource
import time
from contextlib import contextmanager


def _user_seconds() -> float:
    try:
        return resource.getrusage(resource.RUSAGE_THREAD).ru_utime
    except (AttributeError, OSError, ValueError):     # not Linux: this thread's CPU time, user and system
        return time.thread_time()


class _Took:
    def __init__(self):
        self.start, self.seconds = _user_seconds(), None

    def __call__(self) -> float:
        return self.seconds if self.seconds is not None else _user_seconds() - self.start


@contextmanager
def own_cpu():
    gc.collect()
    was = gc.isenabled()
    gc.disable()
    took = _Took()
    try:
        yield took
    finally:
        took.seconds = _user_seconds() - took.start
        if was:
            gc.enable()

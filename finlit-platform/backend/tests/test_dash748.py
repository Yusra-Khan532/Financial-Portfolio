"""Task #748 (dashboard developer pack of 16 Dec 2026, 01 §2 and §5): the saved layout takes the 11 sections (05 Market brief joins), the
"Active trader" preset, the folded sections and the layout version, and still takes a layout saved before task #748."""
import pytest
from pydantic import ValidationError

from finlit.auth.routes import DashLayout

ELEVEN = ["money", "alerts", "week", "news", "brief", "market", "sectors", "income", "flows", "global", "heat"]


def test_the_new_layout_saves():
    d = DashLayout(v=2, person="active", order=ELEVEN, hidden=["heat"], collapsed=["income", "flows"])
    assert d.v == 2 and d.person == "active" and d.collapsed == ["income", "flows"] and "brief" in d.order


def test_a_layout_from_before_task_748_still_saves():
    old = {"person": "research", "order": ["money", "screens", "learn", "tools", "funds"], "hidden": ["learn"], "wide": ["funds"], "explain": True}
    assert DashLayout(**old).person == "research"


@pytest.mark.parametrize("bad", [{"collapsed": ["nope"]}, {"v": 100}, {"person": "trader"}, {"collapsed": ELEVEN * 2}])
def test_a_wrong_layout_is_refused(bad):
    with pytest.raises(ValidationError):
        DashLayout(**bad)

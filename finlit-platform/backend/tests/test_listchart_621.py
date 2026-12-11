"""Task #621, pack 08 (Screener List + chart, switch p1_listchart): the release turns the switch on unless an administrator set it, and the view adds no
endpoint (the pack's api.md: "No new endpoint"); it reads only the routes the live view reads today."""
import re
from pathlib import Path

import pytest

from finlit import p1_flags

ROOT = Path(__file__).resolve().parents[1]
MIG = ROOT / "finlit" / "migrations" / "213_p1_listchart_on.sql"
FRONT = ROOT.parent / "frontend" / "src"


def _statements(sql: str) -> list[str]:
    body = "\n".join(line for line in sql.splitlines() if not line.strip().startswith("--"))
    return [s.strip() for s in body.split(";") if s.strip()]


def test_the_migration_turns_the_switch_on_only_where_no_administrator_set_it_and_changes_nothing_else():
    st = _statements(MIG.read_text())
    assert st == ["UPDATE feature_flags SET enabled = true, updated_at = now() WHERE name = 'p1_listchart' AND updated_by IS NULL"]
    assert "p1_listchart" in p1_flags.P1_FLAGS


def test_the_view_adds_no_endpoint_and_reads_the_live_views_routes():
    src = "\n".join(p.read_text() for p in (FRONT / "p1" / "listchart").glob("*.tsx") if not p.name.endswith(".test.tsx"))
    assert "apiGet" not in src and "fetch(" not in src            # the list reads nothing new; the chart is the site's own panel
    panel = (FRONT / "components" / "screener" / "ChartPanel.tsx").read_text()
    for route in ("/api/indices/NIF500/history", "/events"):
        assert route in panel
    api = (FRONT / "lib" / "api.ts").read_text()
    assert re.search(r"usePrice = \(s: string, range: string, enabled = true, grain\?: \"daily\", keep = false\)", api)


def test_the_pack_words_never_advise():
    words = "\n".join(p.read_text() for p in (FRONT / "p1" / "listchart").glob("*.ts*"))
    text = " ".join(re.findall(r">([^<>{}]+)<", words)) + " ".join(re.findall(r'"([A-Z][^"]{8,})"', words))
    assert not re.search(r"\b(buy|sell|hold|setup|entry|breakout)\b", text, re.I), text


@pytest.mark.integration
async def test_the_migration_on_the_database_keeps_an_administrators_choice(store):  # noqa: F811
    sql = MIG.read_text()
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('p1_listchart', false) ON CONFLICT (name) DO UPDATE SET enabled = false, updated_by = NULL")
        await conn.execute(sql)
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'p1_listchart'") is True
        # an administrator turned it off: the release leaves it off
        await conn.execute("UPDATE feature_flags SET enabled = false, updated_by = 'admin@finlit.test' WHERE name = 'p1_listchart'")
        await conn.execute(sql)
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'p1_listchart'") is False
        await conn.execute("UPDATE feature_flags SET enabled = false, updated_by = NULL WHERE name = 'p1_listchart'")
    p1_flags.reset()


from test_integration import store  # noqa: F401,E402  (fixture)

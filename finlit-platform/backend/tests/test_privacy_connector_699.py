"""Task #699: the privacy notice's section on the AI-assistant connector (/legal/privacy#ai-assistants) says what backend/finlit/mcp does.
Each test pins one sentence of it to the code, so a change that makes the notice untrue fails here first (and the notice is updated with it)."""
import re
from pathlib import Path
from types import SimpleNamespace

from finlit.mcp import server
from finlit.mcp.gateway import Gateway

ROOT = Path(__file__).resolve().parents[2]
LEGAL = (ROOT / "frontend" / "src" / "pages" / "Legal.tsx").read_text()
TOOLS_SRC = (ROOT / "backend" / "finlit" / "mcp" / "tools.py").read_text()


def section() -> str:
    m = re.search(r'\["AI assistants that connect to FinLit", "([^"]+)", "ai-assistants"\]', LEGAL)
    assert m, "the privacy notice has the connector section, linkable as #ai-assistants"
    return m.group(1)


def test_the_section_is_in_the_privacy_notice():
    privacy = LEGAL[LEGAL.index("privacy: {"):LEGAL.index("disclosures: {")]
    assert '"AI assistants that connect to FinLit"' in privacy
    assert "finlitventures.com/mcp" in section()


def test_read_only_and_administrators_only():
    # "a read-only connector ... For now only FinLit's administrators can use it" (21 Dec 2026, the owner: admin only until its plan is decided)
    assert "read-only" in section() and "only FinLit's administrators can use it" in section()
    assert "free" not in section().split(".")[0] and "no sign-in" not in section()
    assert server.ADMIN_ONLY_MESSAGE
    for t in server.tools_listing(True):
        a = t["annotations"]
        assert a["readOnlyHint"] is True and a["destructiveHint"] is False, t["name"]
    headers = {k.lower() for k in Gateway(None, "finlitventures.com", "203.0.113.9").client().headers}
    assert "cookie" not in headers and "authorization" not in headers       # the tools ask the site as an anonymous visitor


def test_the_answers_are_the_websites_own_data_and_no_ai_engine_is_asked():
    # "We answer with the same market and company data the website shows."
    paths = set(re.findall(r'f?"(/api/[^"?{]*)', TOOLS_SRC))
    assert paths and not any(p.startswith(("/api/ask", "/api/ai", "/api/chat")) for p in paths)


async def test_the_daily_count_holds_the_tool_name_only():
    # "We count how many times each tool is used each day, with nothing that identifies you."
    seen = []

    class Pipe:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        def hincrby(self, key, field, n):
            seen.append((key, field))

        def expire(self, *a):
            pass

        async def execute(self):
            return []

    redis = SimpleNamespace(pipeline=lambda transaction=False: Pipe())
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(store=SimpleNamespace(redis=redis))))
    await server.count_call(request, "get_stock_quote", True)
    (key, field), = seen
    assert re.fullmatch(r"mcp:calls:\d{4}-\d{2}-\d{2}", key) and field == "get_stock_quote"


def test_the_address_counters_clear_within_a_day_and_no_access_log_is_kept():
    # "Your internet address is used only to limit how many requests one address can make, in counters that clear themselves after a minute,
    # an hour or a day." and "We do not keep a record of who asked what."
    windows = {int(w) for w in re.findall(r"\.hit\([^)]*?,\s*(\d+)(?:,\s*fail_open=\w+)?\)", "\n".join(
        p.read_text() for p in (ROOT / "backend" / "finlit").rglob("*.py")))}
    assert windows and max(windows) <= 86400
    start = (ROOT / "deploy" / "start.sh").read_text()
    assert re.search(r"uvicorn --factory finlit\.api:create_app .*--no-access-log", start)
    caddy = (ROOT / "deploy" / "aws" / "Caddyfile").read_text()
    site = caddy[caddy.index("{$SITE_ADDRESS"):]
    assert not re.search(r"^\s*log\b", site, re.M)                         # the site block writes no per-request log

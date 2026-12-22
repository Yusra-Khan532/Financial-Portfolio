"""Task #713, revised 22 Dec 2026 (the owner's decision, through the coordinator: FinLit AI's answers come only from FinLit's own data and readers;
the owner approved the wording, and then asked that no AI provider or model be named anywhere members read, and no outside AI service mentioned):
the privacy notice and the research disclosures say that FinLit AI's answers are built from FinLit's own data, filings and reports, with sources,
and that a question is handled on FinLit's own server.

What makes that true is the global switch (finlit/ai_modes.py): while ai_outside is off, every feature runs in local mode and a request to an AI
host is refused at the network before any connection is opened. It is off by default since migration 334 (a row still at migration 286's
default is switched off; a value set by hand is kept; a missing row, and the state before the first read, are off). These tests pin the notice
to that switch, and the switch's default.

Before 22 Dec the notice named Anthropic (Claude), OpenAI (ChatGPT), Perplexity and Groq as the services that wrote the answers (task #713, which
had replaced an older claim about Google's Gemini)."""
import re
from pathlib import Path

import httpx

from finlit import ai_modes
from finlit.ai import providers
from test_ask import pg
from test_integration import store  # noqa: F401  (the test database)

ROOT = Path(__file__).resolve().parents[2]
LEGAL = (ROOT / "frontend" / "src" / "pages" / "Legal.tsx").read_text()
PRIVACY = LEGAL[LEGAL.index("privacy: {"):LEGAL.index("disclosures: {")]
DISCLOSURES = LEGAL[LEGAL.index("disclosures: {"):]
PROVIDERS = re.compile(r"\b(Anthropic|OpenAI|Perplexity|Groq|Grok|Gemini|Claude|ChatGPT|GPT-?\d|Llama|Mistral|DeepSeek|SambaNova|OpenRouter|Copilot)\b"
                       r"|generative AI model|outside AI|Google if you use", re.I)
OWN = "built from FinLit's own data, filings and reports, with sources"


def section(doc: str, heading: str) -> str:
    m = re.search(r'\["' + re.escape(heading) + r'", "([^"]+)"', doc)
    assert m, f"the page has the section {heading!r}"
    return m.group(1)


AI, WHO, SCORES = section(PRIVACY, "AI assistant"), section(PRIVACY, "Who sees it"), section(DISCLOSURES, "How scores are made")


def test_the_notice_says_answers_come_from_finlits_own_data_and_names_no_ai_service():
    assert AI == ("If you use the FinLit AI chat, its answers are built from FinLit's own data, filings and reports, with sources. Your question, and "
                  "what it needs from your account to answer it (for example your watchlist or portfolio when you ask about them), is handled on "
                  "FinLit's own server. The same applies to questions you ask on the Global Desk. Do not type personal details or account numbers "
                  "into the chat.")                                    # the owner's wording, 22 Dec 2026
    assert SCORES.endswith("The FinLit AI chat is separate: its answers are built from FinLit's own data, filings and reports, with sources, and can "
                           "also make mistakes.")
    for text in (AI, WHO, SCORES):
        assert not PROVIDERS.search(text), text
    assert "Amazon Web Services" in WHO and "Google Analytics if you accept analytics cookies" in WHO     # the other providers are unchanged
    assert not PROVIDERS.search(PRIVACY + DISCLOSURES), PROVIDERS.search(PRIVACY + DISCLOSURES)          # nowhere on the two pages, the connector line too


def test_with_the_switch_off_no_feature_may_call_an_outside_model_and_ai_hosts_are_refused():
    """The claim holds while ai_outside is off: every feature, the chat ("ask") and the Global Desk's router included, is local, and a request to
    an AI host (Anthropic, OpenAI, Perplexity, Groq ...) is refused before a connection opens."""
    ai_modes.reset()
    try:
        ai_modes.force_local()                                      # what the live switch being off means for every process
        for f in ai_modes.FEATURES:
            assert ai_modes.mode_of(f) in ("local", "off") and not ai_modes.outside(f), f
        assert "ask" in ai_modes.FEATURES
        for url in ("https://api.anthropic.com/v1/messages", "https://api.openai.com/v1/chat/completions", "https://api.perplexity.ai/chat/completions",
                    "https://api.groq.com/openai/v1/chat/completions"):
            assert ai_modes.is_ai_host(httpx.URL(url)), url
            with ai_modes.using("ask"):
                assert not ai_modes.allowed(httpx.URL(url)), url
        assert providers.MEMBER_TASKS == ("ask",)                   # member text goes only with a FinLit AI question, which the switch keeps local
    finally:
        ai_modes.reset()


MIG_334 = ROOT / "backend" / "finlit" / "migrations" / "334_ai_outside_default_off.sql"


class _Pool:
    """A pool whose database has no ai_outside row (and no feature modes)."""

    def acquire(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def fetch(self, *a):
        return []

    async def fetchval(self, *a):
        return None


async def test_the_switch_is_off_by_default_before_the_first_read_and_with_no_row():
    ai_modes.reset()
    try:
        assert ai_modes.snapshot()["outside"] is False and not ai_modes.outside("ask")          # before the first read: off
        await ai_modes.load(_Pool(), force=True)
        assert ai_modes.snapshot()["outside"] is False and ai_modes.mode_of("ask") == "local"   # a missing row: off
        with ai_modes.using("ask"):
            assert not ai_modes.allowed(httpx.URL("https://api.anthropic.com/v1/messages"))
    finally:
        ai_modes.reset()


@pg
async def test_migration_334_switches_off_only_the_untouched_default_and_adds_a_missing_row(store):  # noqa: F811
    sql = MIG_334.read_text()
    async with store.pool.acquire() as conn:
        try:
            await conn.execute("UPDATE feature_flags SET enabled = true, updated_by = NULL WHERE name = 'ai_outside'")   # migration 286's default
            await conn.execute(sql)
            row = await conn.fetchrow("SELECT enabled, updated_by FROM feature_flags WHERE name = 'ai_outside'")
            assert (row["enabled"], row["updated_by"]) == (False, "migration 334")
            await conn.execute("UPDATE feature_flags SET enabled = true, updated_by = 'admin@example.com' WHERE name = 'ai_outside'")   # set by hand
            await conn.execute(sql)
            row = await conn.fetchrow("SELECT enabled, updated_by FROM feature_flags WHERE name = 'ai_outside'")
            assert (row["enabled"], row["updated_by"]) == (True, "admin@example.com")             # never overridden
            await conn.execute("DELETE FROM feature_flags WHERE name = 'ai_outside'")
            await conn.execute(sql)
            row = await conn.fetchrow("SELECT enabled, updated_by FROM feature_flags WHERE name = 'ai_outside'")
            assert (row["enabled"], row["updated_by"]) == (False, "migration 334")                # a missing row: added as off
            await conn.execute(sql)                                                                # run again: nothing changes
            assert await conn.fetchval("SELECT count(*) FROM feature_flags WHERE name = 'ai_outside' AND enabled = false") == 1
        finally:     # the shared test database runs with outside AI on (tests/test_integration.py)
            await conn.execute("INSERT INTO feature_flags (name, enabled, updated_by) VALUES ('ai_outside', true, 'tests') "
                               "ON CONFLICT (name) DO UPDATE SET enabled = true, updated_by = 'tests', updated_at = now()")
    assert ai_modes.GLOBAL_FLAG == "ai_outside"


def test_gemini_is_not_named_for_the_chat():
    assert not providers.KINDS["gemini"].member_ok                       # Gemini's free tier: public text only
    for text in (AI, WHO, SCORES):
        assert "Gemini" not in text and "Google if you use" not in text
    site = (ROOT / "site-api" / "backend" / "server.py").read_text()
    assert re.search(r'@api_router\.post\("/chat"\)\nasync def chat_switched_off', site)   # the old Gemini chat answers that it is off


def test_the_crawler_text_says_the_same():
    from finlit.seo_pages import TEXT
    text = " ".join(s for _, ss in TEXT["legal/privacy"].sections for s in ss) + " ".join(s for _, ss in TEXT["legal/disclosures"].sections for s in ss)
    assert not PROVIDERS.search(text), PROVIDERS.search(text)
    assert OWN in text and "handled on FinLit's own server" in text

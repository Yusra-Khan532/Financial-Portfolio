"""Task #713, revised 22 Dec 2026 (the owner's decision, through the coordinator: FinLit AI's answers come only from FinLit's own data and readers,
with no outside service; the global switch ai_outside stays off): the privacy notice and the research disclosures say that no outside AI service
writes FinLit AI's answers and that a member's question is not sent to one, and they name no AI provider for the chat.

What makes that true is the global switch (finlit/ai_modes.py): while ai_outside is off, every feature runs in local mode and a request to an AI
host is refused at the network before any connection is opened. These tests pin the notice to that switch. The switch is a live setting
(feature_flags, Console > FinLit AI modes), and its code default is on (migration 286, and a missing row reads as on), so turning it on needs the
notice changed first: the tests below pin that default too, so a change to it fails here until the notice is looked at again.

Before 22 Dec the notice named Anthropic (Claude), OpenAI (ChatGPT), Perplexity and Groq as the services that wrote the answers (task #713, which
had replaced an older claim about Google's Gemini)."""
import re
from pathlib import Path

import httpx

from finlit import ai_modes
from finlit.ai import providers

ROOT = Path(__file__).resolve().parents[2]
LEGAL = (ROOT / "frontend" / "src" / "pages" / "Legal.tsx").read_text()
PRIVACY = LEGAL[LEGAL.index("privacy: {"):LEGAL.index("disclosures: {")]
DISCLOSURES = LEGAL[LEGAL.index("disclosures: {"):]
PROVIDERS = re.compile(r"Anthropic|OpenAI|Perplexity|Groq|Gemini|Claude|ChatGPT|generative AI model|Google if you use")
OWN = "built from FinLit's own data, filings and reports, with sources"


def section(doc: str, heading: str) -> str:
    m = re.search(r'\["' + re.escape(heading) + r'", "([^"]+)"', doc)
    assert m, f"the page has the section {heading!r}"
    return m.group(1)


AI, WHO, SCORES = section(PRIVACY, "AI assistant"), section(PRIVACY, "Who sees it"), section(DISCLOSURES, "How scores are made")


def test_the_notice_says_no_outside_ai_service_writes_the_answers_and_names_none():
    assert f"its answers are {OWN}; no outside AI service writes them" in AI
    assert "is handled on our own server and is not sent to an outside AI service" in AI
    assert "The same applies to questions you ask on the Global Desk." in AI and "Do not type personal details or account numbers into the chat." in AI
    assert f"its answers are {OWN}, and no outside AI service writes them" in SCORES
    for text in (AI, WHO, SCORES):
        assert not PROVIDERS.search(text), text
    assert "Amazon Web Services" in WHO and "Google Analytics if you accept analytics cookies" in WHO     # the other providers are unchanged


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


def test_the_switchs_code_default_is_on_so_the_notice_depends_on_the_live_setting():
    """Pinned so that a change to the default is seen here: the notice is true only while the live switch is off (the owner's decision)."""
    mig = (ROOT / "backend" / "finlit" / "migrations" / "286_ai_feature_modes.sql").read_text()
    assert "INSERT INTO feature_flags (name, enabled) VALUES ('ai_outside', true) ON CONFLICT (name) DO NOTHING;" in mig
    ai_modes.reset()
    assert ai_modes.snapshot()["outside"] is True                  # before the first load (and when the row is missing): on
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
    assert "no outside AI service writes them" in text and OWN in text and "handled on FinLit's own server" in text

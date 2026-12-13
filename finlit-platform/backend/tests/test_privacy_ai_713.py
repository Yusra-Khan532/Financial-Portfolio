"""Task #713: the privacy notice and the research disclosures name the AI services that really receive a member's FinLit AI question.
Before, they said the chat went to Google (Gemini) and that Google's free tier might use it; the Gemini chat of the site backend is switched off,
FinLit AI answers with Claude, ChatGPT or Perplexity (ask/engine.py), and the AI router sends member text only to a provider kind marked as one
that may receive it (ai/providers.py: Groq and Anthropic; never Gemini's free tier). Each test pins one claim to that code, so a new engine or a
new member-data provider fails here until the notice names it."""
import re
from pathlib import Path

from finlit.ai import providers
from finlit.ask import engine

ROOT = Path(__file__).resolve().parents[2]
LEGAL = (ROOT / "frontend" / "src" / "pages" / "Legal.tsx").read_text()
PRIVACY = LEGAL[LEGAL.index("privacy: {"):LEGAL.index("disclosures: {")]
DISCLOSURES = LEGAL[LEGAL.index("disclosures: {"):]
COMPANY = {"claude": "Anthropic (Claude)", "openai": "OpenAI (ChatGPT)", "perplexity": "Perplexity"}   # each engine's maker, as the notice names it
ROUTER = {"groq": "Groq", "anthropic": "Anthropic"}


def section(doc: str, heading: str) -> str:
    m = re.search(r'\["' + re.escape(heading) + r'", "([^"]+)"', doc)
    assert m, f"the page has the section {heading!r}"
    return m.group(1)


AI, WHO, SCORES = section(PRIVACY, "AI assistant"), section(PRIVACY, "Who sees it"), section(DISCLOSURES, "How scores are made")


def test_every_finlit_ai_engine_is_named():
    assert set(engine.ENGINES) == set(COMPANY), "a new FinLit AI engine: name its maker in the notice and here"
    assert {e: engine.NAMES[e] for e in engine.ENGINES} == {"claude": "Claude", "openai": "ChatGPT", "perplexity": "Perplexity"}
    for e in engine.ENGINES:
        assert COMPANY[e] in AI, e
    assert "Anthropic, OpenAI or Perplexity" in SCORES


def test_every_router_provider_that_may_get_member_text_is_named():
    member = {k for k, kind in providers.KINDS.items() if kind.member_ok and kind.style != "none"}   # a kind whose client exists
    assert member == set(ROUTER), "a new provider that may receive member text: name it in the notice and here"
    assert "Groq" in AI and "(Anthropic, OpenAI, Perplexity and Groq) if you use the AI chat" in WHO
    assert providers.MEMBER_TASKS == ("ask",)


def test_gemini_is_not_named_for_the_chat():
    assert not providers.KINDS["gemini"].member_ok                       # Gemini's free tier: public text only
    for text in (AI, WHO, SCORES):
        assert "Gemini" not in text and "Google if you use" not in text
    site = (ROOT / "site-api" / "backend" / "server.py").read_text()
    assert re.search(r'@api_router\.post\("/chat"\)\nasync def chat_switched_off', site)   # the old Gemini chat answers that it is off


def test_the_crawler_text_says_the_same():
    from finlit.seo_pages import TEXT
    text = " ".join(s for _, ss in TEXT["legal/privacy"].sections for s in ss) + " ".join(s for _, ss in TEXT["legal/disclosures"].sections for s in ss)
    assert "Gemini" not in text
    assert "Anthropic (Claude), OpenAI (ChatGPT) or Perplexity" in text and "Groq" in text

"""Task #719: the MCP server's descriptions say what each tool returns, never how the model should behave.

Claude's connector directory (the founder's browser prompt P6 part A2, 13 Dec 2026) asks the developer to confirm: "Tool descriptions contain
no instructions about model behavior, other tools, or external instruction sources, and no hidden or encoded text." Two descriptions had
instruction wording ("Use this first when you only know a company name.", "Use the code from search_funds."), and the directory's self-test
question on TCS's latest quarter revenue and net profit went to web search twice: get_financials did not say, in the words a question uses,
that its quarterly view holds them."""
import re

from finlit.mcp.protocol import INSTRUCTIONS
from finlit.mcp.tools import BY_NAME, TOOLS

STEERING = re.compile(r"(^|[.;:!?]\s+)(use|call|always|never|do not|don't|prefer|ignore|remember|make sure|try|first)\b"
                      r"|\b(you|your|must|should)\b", re.IGNORECASE)


def texts():
    """Every description the server sends: each tool's, each argument's (nested ones too) and the server's own text."""
    yield "server instructions", INSTRUCTIONS
    for t in TOOLS:
        yield t.name, t.description
        stack = [(t.name, t.properties)]
        while stack:
            where, props = stack.pop()
            for key, prop in props.items():
                if isinstance(prop, dict):
                    if isinstance(prop.get("description"), str):
                        yield f"{where}.{key}", prop["description"]
                    for inner in ("properties", "items", "additionalProperties"):
                        if isinstance(prop.get(inner), dict):
                            stack.append((f"{where}.{key}.{inner}", prop[inner] if inner == "properties" else {inner: prop[inner]}))


def test_no_description_tells_the_model_what_to_do():
    found = [(where, text) for where, text in texts() if STEERING.search(text)]
    assert not found, found


def test_the_check_catches_the_old_wording():
    for old in ("Find listed Indian companies by name or symbol. Use this first when you only know a company name.",
                "One scheme in full. Use the code from search_funds.", "Use the tools for every number; missing figures must be reported as missing."):
        assert STEERING.search(old), old


def test_the_latest_quarter_question_finds_get_financials():
    fin = BY_NAME["get_financials"].description.lower()
    for words in ("quarterly", "latest", "revenue", "net profit", "eps", "crore"):
        assert words in fin, words


def test_no_description_names_another_tool_or_hides_text():
    """Policy statement 5 of the directory form: no instructions about other tools, and no hidden or encoded text."""
    hidden = re.compile("[\x00-\x09\x0b-\x1f\x7f\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")
    for where, text in texts():
        others = [n for n in BY_NAME if n in text and not where.startswith(n)]
        assert not others, (where, others)
        assert not hidden.search(text), where


def test_the_server_text_names_the_latest_quarter_in_a_question_s_words():
    """The founder's P6 A3 self-test (14 Dec 2026): "TCS latest quarter" went to web search, the connector's tools unloaded; the server's own text
    now says what it holds in a question's words."""
    text = INSTRUCTIONS.lower()
    for words in ("listed in india", "latest quarterly results", "revenue", "net profit", "eps", "shareholding", "mutual funds", "crore rupees"):
        assert words in text, words

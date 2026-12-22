"""The owner, 22 Dec 2026 (through the coordinator, PR #2163): FinLit AI's answers come only from FinLit's own data and readers, and the copy members
read names no AI provider or model anywhere: the legal pages, the plans, the FinLit AI panel, the crawler copy of the pages (seo_pages) and the
emails. Code notes (comments) are not member copy and are left out; every string a member can be shown is read.

The site's Connect AI page (/mcp, for administrators only for now) is about the outside assistants a person connects FinLit's data to, not about
who writes FinLit's answers; it is not part of this list."""
from __future__ import annotations

import io
import re
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAMES = re.compile(r"\b(Anthropic|OpenAI|Perplexity|Groq|Grok|Gemini|Claude|ChatGPT|GPT-?\d|Llama|Mistral|DeepSeek|SambaNova|OpenRouter|Copilot)\b", re.I)

FRONTEND = ["src/pages/Legal.tsx", "src/landing/goliveData.js", "src/components/Assistant.tsx", "src/lib/askPlan.ts"]
BACKEND = ["finlit/seo_pages.py", "finlit/mailer.py", "finlit/member_mail.py", "finlit/digest.py", "finlit/notify.py", "finlit/mailpolicy.py",
           "finlit/alertengine.py", "finlit/world/alerts_job.py", "finlit/ask/opencards.py"]


def js_strings(path: Path) -> str:
    """A script's text without its comments (a // inside a string, such as a web address, is kept)."""
    src = path.read_text(encoding="utf-8")
    src = re.sub(r"/\*[\s\S]*?\*/", "", src)
    return re.sub(r"(^|[^:\"'`\\])//.*$", r"\1", src, flags=re.M)


def py_strings(path: Path) -> str:
    """Every string in a Python module (its comments left out), docstrings included: the safe side."""
    toks = tokenize.generate_tokens(io.StringIO(path.read_text(encoding="utf-8")).readline)
    return "\n".join(t.string for t in toks if t.type == tokenize.STRING or t.type == getattr(tokenize, "FSTRING_MIDDLE", -1))


def test_the_files_are_where_this_test_reads_them():
    for f in FRONTEND:
        assert (ROOT / "frontend" / f).is_file(), f
    for f in BACKEND:
        assert (ROOT / "backend" / f).is_file(), f


def test_member_facing_copy_names_no_ai_provider_or_model():
    hits = []
    for f in FRONTEND:
        hits += [f"frontend/{f}: {m.group(0)}" for m in NAMES.finditer(js_strings(ROOT / "frontend" / f))]
    for f in BACKEND:
        hits += [f"backend/{f}: {m.group(0)}" for m in NAMES.finditer(py_strings(ROOT / "backend" / f))]
    assert hits == []


def test_finlit_ais_notes_to_members_name_no_ai_provider():
    """ask/ladder.py also holds engine ids and the team's key alert (administrators), so its notes to members are read one by one."""
    from finlit.ask import ladder, service
    notes = [ladder.FREE_NOTE, ladder.ALLOWANCE_NOTE, ladder.DATA_INTRO, ladder.DATA_INTRO_NO_MODEL, ladder.HAVE_INTRO, service.INCOMPLETE,
             service.CUT_SHORT, service.WITHDRAWN, service.ran_out([("get_company_card", {"symbol": "TCS"})])]
    notes += [service.disclaimer_for(k) for k in ("company", "general", "mine", "sector", "economy", None)]
    for n in notes:
        assert isinstance(n, str) and n.strip() and not NAMES.search(n), n


def test_the_reader_sees_through_comments_but_not_strings(tmp_path):
    js = tmp_path / "a.ts"
    js.write_text('// Claude wrote this note\nconst a = "https://x.example/y"; /* Groq */\nconst b = "Ask Claude";\n')
    assert NAMES.findall(js_strings(js)) == ["Claude"]
    py = tmp_path / "a.py"
    py.write_text('# Groq in a comment\nX = "Answers by Perplexity"\n')
    assert NAMES.findall(py_strings(py)) == ["Perplexity"]

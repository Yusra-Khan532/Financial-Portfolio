"""Every Global Desk string FinLit writes, for the one wording test (Part 16, task #645, tests/test_world_wording.py).

  * backend: every string constant and f-string template in finlit/world/ (docstrings, regular expressions and SQL left out: they are not text a
    reader sees), from Python's own parser;
  * frontend: every string literal, template literal and JSX text of the world pages (src/pages/World*.tsx), components (src/components/world/)
    and libraries (src/lib/world*.ts), and the Console's world panels (src/components/admin/World*.tsx, ImpactReviewAdmin.tsx), from a small
    tokenizer that knows comments, strings, template literals and regular-expression literals. Test files are left out.

A text is anything with at least three words. Each comes with its file and line, so a failure names where to reword.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Iterator, List, Tuple
from urllib.parse import urlparse

BACKEND = Path(__file__).resolve().parents[1]
WORLD = BACKEND / "finlit" / "world"
FRONTEND = BACKEND.parent / "frontend" / "src"

REGEXY = re.compile(r"\\[bdswSW]|\(\?[:!=<i]|\[\^|\\\.|\|\\b")
SQL = re.compile(r"^\s*(?:SELECT|INSERT|UPDATE|DELETE|WITH|CREATE|ALTER|DROP)\b|\b(?:FROM|WHERE|JOIN|VALUES)\b.*\b(?:SELECT|FROM|WHERE|ORDER BY|LIMIT)\b")
Text = Tuple[str, int, str]          # (file relative to the platform folder, line, text)


def _words(s: str) -> int:
    return len(re.findall(r"[A-Za-z]{2,}", s))


def _is_address(s: str) -> bool:
    """A bare web address (one token with a scheme): an address, not words a reader reads as a sentence."""
    t = s.strip()
    return bool(t) and not any(c.isspace() for c in t) and urlparse(t).scheme in ("http", "https", "mailto")


def is_text(s: str) -> bool:
    return _words(s) >= 3 and not REGEXY.search(s) and not SQL.search(s) and not _is_address(s)


# ------------------------------------------------------------------------------------------------ backend
def py_strings(path: Path) -> List[Tuple[int, str, str]]:
    """(line, text, the name it is assigned to or '') for every string of a Python file, docstrings and regular expressions left out."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skip, names = set(), {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body and \
                isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
            skip.add(id(node.body[0].value))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "re":
            for a in node.args[:1]:
                skip.update(id(n) for n in ast.walk(a))
        if isinstance(node, ast.JoinedStr):
            skip.update(id(v) for v in node.values)
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            for n in ast.walk(node.value):
                names[id(n)] = node.targets[0].id
    out = []
    for node in ast.walk(tree):
        if id(node) in skip:
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            out.append((node.lineno, node.value, names.get(id(node), "")))
        elif isinstance(node, ast.JoinedStr):
            out.append((node.lineno, "".join(v.value if isinstance(v, ast.Constant) else " x " for v in node.values), names.get(id(node), "")))
    return out


def backend_texts() -> Iterator[Tuple[str, int, str, str]]:
    for p in sorted(WORLD.rglob("*.py")):
        rel = str(p.relative_to(BACKEND.parent))
        for line, s, name in py_strings(p):
            if is_text(s):
                yield rel, line, s, name


# ------------------------------------------------------------------------------------------------ frontend
_REGEX_BEFORE = set("(,=:[!&|?{};+-*%<>~^") | {""}


def ts_tokens(src: str) -> Iterator[Tuple[int, str, str]]:
    """(line, kind, value): kind "str" for a string or template literal (each ${...} as " x "), "code" for the code between them, comments and
    regular-expression literals dropped."""
    i, n, line = 0, len(src), 1
    code: List[str] = []
    code_line = 1

    def flush():
        nonlocal code
        if code:
            yield (code_line, "code", "".join(code))
            code = []

    while i < n:
        c = src[i]
        two = src[i:i + 2]
        if two == "//":
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if two == "/*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            line += src.count("\n", i, j)
            i = j
            continue
        if c == "/":
            prev = "".join(code).rstrip()[-1:] if code else ""
            word = re.search(r"(\w+)\s*$", "".join(code[-40:]))
            if prev in _REGEX_BEFORE or (word and word.group(1) in ("return", "typeof", "case", "in", "of")):
                j, cls = i + 1, False
                while j < n and src[j] != "\n":
                    if src[j] == "\\":
                        j += 2
                        continue
                    if src[j] == "[":
                        cls = True
                    elif src[j] == "]":
                        cls = False
                    elif src[j] == "/" and not cls:
                        break
                    j += 1
                i = j + 1
                while i < n and src[i].isalpha():
                    i += 1
                code.append(" ")
                continue
        if c in "'\"`" and not (c != "`" and i and (src[i - 1].isalnum() or src[i - 1] in ".,")):   # FinLit's in JSX text is no string
            yield from flush()
            start_line = line
            j, buf, depth = i + 1, [], 0
            while j < n:
                ch = src[j]
                if ch == "\\":
                    buf.append(src[j + 1:j + 2])
                    j += 2
                    continue
                if ch == "\n":
                    line += 1
                    if c != "`":
                        break
                if c == "`" and src[j:j + 2] == "${":
                    depth, j = 1, j + 2
                    while j < n and depth:
                        if src[j] == "{":
                            depth += 1
                        elif src[j] == "}":
                            depth -= 1
                        elif src[j] == "\n":
                            line += 1
                        j += 1
                    buf.append(" x ")
                    continue
                if ch == c:
                    break
                buf.append(ch)
                j += 1
            yield (start_line, "str", "".join(buf))
            i = j + 1
            code_line = line
            code.append(" ")
            continue
        if c == "\n":
            line += 1
        if not code:
            code_line = line
        code.append(c)
        i += 1
    yield from flush()


_JSX = re.compile(r"[>}]([^<>{};=()]+)(?=[<{])")


def ts_strings(path: Path) -> List[Tuple[int, str]]:
    out: List[Tuple[int, str]] = []
    for line, kind, val in ts_tokens(path.read_text(encoding="utf-8")):
        if kind == "str":
            out.append((line, val))
        else:   # JSX text: what stands between a tag's > (or an expression's }) and the next < or {
            for m in _JSX.finditer(val):
                out.append((line + val.count("\n", 0, m.start()), " ".join(m.group(1).split())))
    return out


def frontend_files() -> List[Path]:
    files = sorted(FRONTEND.glob("pages/World*.tsx")) + sorted((FRONTEND / "components" / "world").glob("*.tsx")) + \
        sorted(FRONTEND.glob("lib/world*.ts")) + sorted(FRONTEND.glob("components/admin/World*.tsx")) + \
        sorted(FRONTEND.glob("components/admin/ImpactReviewAdmin.tsx")) + sorted(FRONTEND.glob("components/dashboard/World*.tsx"))
    return [p for p in files if ".test." not in p.name]


def frontend_texts() -> Iterator[Tuple[str, int, str]]:
    for p in frontend_files():
        rel = str(p.relative_to(BACKEND.parent))
        for line, s in ts_strings(p):
            if is_text(s):
                yield rel, line, s

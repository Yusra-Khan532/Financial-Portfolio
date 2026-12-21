"""Does this CodeQL language need to analyse this event? (.github/workflows/codeql.yml, CI speed of 21 Dec 2026)

On a push to main, the weekly run and any manual run: always yes. On a pull request: yes when the pull request changes a file that language's CodeQL
extractor can read, or a file this rule does not know; no only when EVERY changed file has an extension that extractor never reads (for example
a Python-only pull request for javascript-typescript, or a Markdown-only one for both), because then the analysis of the pull request would read
exactly the files main's analysis read. A change to the CodeQL workflow or to this file is always analysed, and so is anything this script cannot
read (GitHub not answering, more than 3,000 changed files). The job always runs and reports under its own name ("Analyze <language>"), so the
check names stay the same whether it analyses or not.

    python3 .github/scripts/codeql_scope.py LANGUAGE [FILE ...]      # FILEs given: decide for them (a local check); else ask GitHub for the PR's files

Prints scan=true|false (also to $GITHUB_OUTPUT when set) and the reason.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import PurePosixPath

ALWAYS = {".github/workflows/codeql.yml", ".github/scripts/codeql_scope.py"}

# Extensions no CodeQL extractor for the language reads (documents, data, pictures, fonts, archives), plus the other language's sources.
# Anything not listed, including a file without an extension (Dockerfile, Caddyfile), counts as read: the language is analysed.
_NEVER_READ = {"md", "txt", "csv", "tsv", "pdf", "png", "jpg", "jpeg", "gif", "webp", "ico", "gz", "zip", "woff", "woff2", "ttf", "otf"}
NEVER_READ = {
    # The Python extractor reads Python sources only; it never reads JSON, SQL, shell, CSS or the frontend's JavaScript and TypeScript.
    "python": _NEVER_READ | {"json", "sql", "sh", "css", "scss", "svg", "js", "jsx", "mjs", "cjs", "ts", "tsx", "mts", "cts"},
    # The JavaScript/TypeScript extractor also reads HTML, JSON, YAML, XML and SVG, so those are never skipped here; it never reads Python, SQL or shell.
    "javascript-typescript": _NEVER_READ | {"py", "pyi", "pyw", "sql", "sh", "css", "scss"},
}


def decide(language: str, files: list[str]) -> tuple[bool, str]:
    if language not in NEVER_READ:
        return True, f"no rule for {language}"
    if not files:
        return True, "no changed files listed"
    for f in files:
        if f in ALWAYS:
            return True, f"{f} changed"
        ext = PurePosixPath(f).suffix.lstrip(".").lower()
        if ext not in NEVER_READ[language]:
            return True, f"{f} can be read by the {language} extractor"
    return False, f"none of the {len(files)} changed files can be read by the {language} extractor"


def pr_files(repo: str, number: str) -> list[str] | None:
    files: list[str] = []
    for page in range(1, 31):                                   # GitHub lists at most 3,000 files of a pull request
        try:
            out = subprocess.run(["gh", "api", f"repos/{repo}/pulls/{number}/files?per_page=100&page={page}"],
                                 capture_output=True, text=True, timeout=60, check=True).stdout
            batch = json.loads(out)
        except Exception as exc:                                # noqa: BLE001 - any failure means: analyse
            print(f"could not list the pull request's files: {exc}", file=sys.stderr)
            return None
        for item in batch:
            files.append(item["filename"])
            if item.get("previous_filename"):                   # a renamed file counts under both names
                files.append(item["previous_filename"])
        if len(batch) < 100:
            return files
    return None                                                 # 3,000 files or more: not the whole list


def main(argv: list[str]) -> int:
    language, given = argv[0], argv[1:]
    if given:
        scan, why = decide(language, given)
    elif os.environ.get("GITHUB_EVENT_NAME") != "pull_request":
        scan, why = True, f"{os.environ.get('GITHUB_EVENT_NAME') or 'not a pull request'}: always analysed"
    else:
        files = pr_files(os.environ["GITHUB_REPOSITORY"], os.environ["PR_NUMBER"])
        scan, why = (True, "the changed files could not be listed in full") if files is None else decide(language, files)
    print(f"scan={'true' if scan else 'false'}: {why}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"scan={'true' if scan else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

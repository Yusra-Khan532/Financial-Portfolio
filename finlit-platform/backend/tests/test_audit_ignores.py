"""The advisories the security audit may ignore (.github/scripts/audit_ignores.py, the owner's decision of 22 Dec 2026): each one only for its own
requirements file and only until its date, after which the audit fails again; and FinLit never uses what an ignored advisory is about, so the
ignore stays true while it lasts."""
import importlib.util
import re
from datetime import date
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
REPO = BACKEND.parent.parent
_spec = importlib.util.spec_from_file_location("audit_ignores", REPO / ".github" / "scripts" / "audit_ignores.py")
AI = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(AI)

BACKEND_REQ = "finlit-platform/backend/requirements.txt"
SITE_API_REQ = "finlit-platform/site-api/backend/requirements.txt"


def test_the_pillow_advisory_is_ignored_for_the_backend_and_site_api_only_until_4_january():
    assert AI.flags(BACKEND_REQ, date(2026, 12, 22)) == ["--ignore-vuln", "GHSA-rr9w-vmjp-9cg9"]
    assert AI.flags(BACKEND_REQ, date(2027, 1, 4)) == ["--ignore-vuln", "GHSA-rr9w-vmjp-9cg9"]     # the last day
    assert AI.flags(BACKEND_REQ, date(2027, 1, 5)) == []                                          # then the audit is strict again
    assert AI.flags(SITE_API_REQ, date(2026, 12, 22)) == ["--ignore-vuln", "GHSA-rr9w-vmjp-9cg9"]   # site-api: Pillow through reportlab
    assert AI.flags(SITE_API_REQ, date(2027, 1, 5)) == []
    assert AI.flags("finlit-platform/content/blog/requirements.txt", date(2026, 12, 22)) == []      # any other file: strict


def test_every_ignore_names_its_file_a_date_within_a_week_and_why():
    for i in AI.IGNORES:
        assert set(i) == {"id", "alias", "file", "until", "why"} and i["why"]
        assert (REPO / i["file"]).is_file()
        assert (date.fromisoformat(i["until"]) - date(2026, 12, 28)).days <= 7   # looked at again on 28 Dec 2026: no fixed release; one week from that day


def test_the_script_prints_the_flags_and_says_in_the_log_what_it_ignores(capsys, monkeypatch):
    class Day(AI.datetime):
        @classmethod
        def now(cls, tz=None):
            return AI.datetime(2026, 12, 22, 1, 0, tzinfo=tz)
    monkeypatch.setattr(AI, "datetime", Day)
    assert AI.main([BACKEND_REQ]) == 0
    out, err = capsys.readouterr()
    assert out.strip() == "--ignore-vuln GHSA-rr9w-vmjp-9cg9"
    assert "ignoring GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940)" in err and "until 2027-01-04" in err and "ImageMath" in err
    assert AI.main([SITE_API_REQ]) == 0
    assert capsys.readouterr().out.strip() == "--ignore-vuln GHSA-rr9w-vmjp-9cg9"
    assert AI.main(["finlit-platform/content/blog/requirements.txt"]) == 0
    assert capsys.readouterr().out.strip() == ""


def test_after_the_date_the_log_says_the_advisory_is_no_longer_ignored(capsys, monkeypatch):
    class Day(AI.datetime):
        @classmethod
        def now(cls, tz=None):
            return AI.datetime(2027, 1, 5, 0, 1, tzinfo=tz)
    monkeypatch.setattr(AI, "datetime", Day)
    assert AI.main([BACKEND_REQ]) == 0
    out, err = capsys.readouterr()
    assert out.strip() == "" and "no longer ignored" in err


def test_finlit_code_never_imports_pillow_or_names_imagemath():
    """GHSA-rr9w-vmjp-9cg9 is in Pillow's ImageMath. It is ignored only because no FinLit code can reach it: nothing in the backend's finlit/
    and scripts/, nor in site-api's backend (its tests aside), imports PIL or names ImageMath (Pillow comes only through reportlab and
    pdfplumber). Code that starts using Pillow must first end the ignore."""
    pil = re.compile(r"^\s*(from\s+PIL\b|import\s+PIL\b)|\bImageMath\b", re.M)
    site_api = REPO / "finlit-platform" / "site-api" / "backend"
    files = [p for folder in ("finlit", "scripts") for p in sorted((BACKEND / folder).rglob("*.py"))]
    files += [p for p in sorted(site_api.rglob("*.py")) if "tests" not in p.relative_to(site_api).parts]
    assert any(p.is_relative_to(site_api) for p in files), "site-api's code was not found"
    found = [f"{p.relative_to(REPO)}:{text[:m.start()].count(chr(10)) + 1}"
             for p in files for text in [p.read_text(encoding="utf-8", errors="replace")] for m in [pil.search(text)] if m]
    assert found == [], f"Pillow is used here while its advisory is ignored (.github/scripts/audit_ignores.py): {found}"


def test_the_security_workflow_reads_the_ignores_through_the_script_only():
    wf = (REPO / ".github" / "workflows" / "platform-security.yml").read_text()
    for req in (BACKEND_REQ, SITE_API_REQ):
        assert f"audit_ignores.py {req}" in wf
        assert re.search(rf"pip-audit --strict -r {re.escape(req)} \$flags", wf)
    assert "--ignore-vuln" not in wf                                                                              # only the script adds one

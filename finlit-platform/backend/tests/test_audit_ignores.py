"""The advisories the security audit may ignore (.github/scripts/audit_ignores.py, the owner's decision of 22 Dec 2026): each one only for its own
requirements file and only until its date, after which the audit fails again. The list is empty since 2 Jan 2027, when Pillow 13.1.0 fixed the one
advisory it held and both requirements files pinned it; FinLit code still never imports Pillow."""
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
# the date logic is held on a sample entry now that the list is empty (the Pillow entries' own shape, ended on 2 Jan 2027)
SAMPLE = [{"id": "GHSA-xxxx-xxxx-xxxx", "alias": "CVE-0000-0000", "file": BACKEND_REQ, "until": "2027-01-04", "why": "a sample entry"}]


def test_the_pillow_advisory_is_no_longer_ignored_because_both_files_pin_the_fixed_release():
    """GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940) was ignored for the backend and site-api from 22 Dec 2026 until a fixed Pillow shipped; Pillow
    13.1.0 fixed it on 2 Jan 2027. Both requirements files pin it, and the entries are gone, so the audit is strict for both."""
    assert AI.IGNORES == []
    for req in (BACKEND_REQ, SITE_API_REQ):
        pins = re.findall(r"^pillow==(\d+)\.(\d+)\.(\d+)\s*$", (REPO / req).read_text(), re.M | re.I)
        assert len(pins) == 1 and tuple(map(int, pins[0])) >= (13, 1, 0), (req, pins)
        assert AI.flags(req, date(2027, 1, 2)) == []


def test_an_ignore_holds_only_for_its_file_and_until_its_date():
    assert AI.flags(BACKEND_REQ, date(2026, 12, 22), SAMPLE) == ["--ignore-vuln", "GHSA-xxxx-xxxx-xxxx"]
    assert AI.flags(BACKEND_REQ, date(2027, 1, 4), SAMPLE) == ["--ignore-vuln", "GHSA-xxxx-xxxx-xxxx"]     # the last day
    assert AI.flags(BACKEND_REQ, date(2027, 1, 5), SAMPLE) == []                                          # then the audit is strict again
    assert AI.flags(SITE_API_REQ, date(2026, 12, 22), SAMPLE) == []                                       # any other file: strict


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
    monkeypatch.setattr(AI, "IGNORES", SAMPLE)
    assert AI.main([BACKEND_REQ]) == 0
    out, err = capsys.readouterr()
    assert out.strip() == "--ignore-vuln GHSA-xxxx-xxxx-xxxx"
    assert "ignoring GHSA-xxxx-xxxx-xxxx (CVE-0000-0000)" in err and "until 2027-01-04" in err and "a sample entry" in err
    assert AI.main([SITE_API_REQ]) == 0
    assert capsys.readouterr().out.strip() == ""


def test_after_the_date_the_log_says_the_advisory_is_no_longer_ignored(capsys, monkeypatch):
    class Day(AI.datetime):
        @classmethod
        def now(cls, tz=None):
            return AI.datetime(2027, 1, 5, 0, 1, tzinfo=tz)
    monkeypatch.setattr(AI, "datetime", Day)
    monkeypatch.setattr(AI, "IGNORES", SAMPLE)
    assert AI.main([BACKEND_REQ]) == 0
    out, err = capsys.readouterr()
    assert out.strip() == "" and "no longer ignored" in err


def test_with_no_entries_the_script_prints_no_flags(capsys):
    for req in (BACKEND_REQ, SITE_API_REQ):
        assert AI.main([req]) == 0
        out, err = capsys.readouterr()
        assert out.strip() == "" and err == ""


def test_finlit_code_never_imports_pillow_or_names_imagemath():
    """Kept after the Pillow advisory (GHSA-rr9w-vmjp-9cg9, in ImageMath) was fixed by the 13.1.0 pin: nothing in the backend's finlit/ and
    scripts/, nor in site-api's backend (its tests aside), imports PIL or names ImageMath; Pillow comes only through reportlab and pdfplumber.
    Code that starts using Pillow is a decision of its own (the share pictures are drawn without it, finlit/share_pictures.py)."""
    pil = re.compile(r"^\s*(from\s+PIL\b|import\s+PIL\b)|\bImageMath\b", re.M)
    site_api = REPO / "finlit-platform" / "site-api" / "backend"
    files = [p for folder in ("finlit", "scripts") for p in sorted((BACKEND / folder).rglob("*.py"))]
    files += [p for p in sorted(site_api.rglob("*.py")) if "tests" not in p.relative_to(site_api).parts]
    assert any(p.is_relative_to(site_api) for p in files), "site-api's code was not found"
    found = [f"{p.relative_to(REPO)}:{text[:m.start()].count(chr(10)) + 1}"
             for p in files for text in [p.read_text(encoding="utf-8", errors="replace")] for m in [pil.search(text)] if m]
    assert found == [], f"Pillow is imported here; FinLit code does not use it directly (see the docstring): {found}"


def test_the_security_workflow_reads_the_ignores_through_the_script_only():
    wf = (REPO / ".github" / "workflows" / "platform-security.yml").read_text()
    for req in (BACKEND_REQ, SITE_API_REQ):
        assert f"audit_ignores.py {req}" in wf
        assert re.search(rf"pip-audit --strict -r {re.escape(req)} \$flags", wf)
    assert "--ignore-vuln" not in wf                                                                              # only the script adds one

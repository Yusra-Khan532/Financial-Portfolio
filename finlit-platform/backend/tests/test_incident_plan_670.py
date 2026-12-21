"""Task #670 (launch L4): docs/launch-readiness/INCIDENT-PLAN.md names only things the repository really has.

Every `D <command>` (deploy.sh) and `A <command>` (auto-deploy.sh) it gives must be a command those scripts accept, every file it points at must exist,
the endpoints it sends people to must be served, and the page must hold no server address, e-mail address or secret. When a deploy change renames
or removes one of these, this test fails until the plan is updated in the same pull request."""
from pathlib import Path
import re

PLATFORM = Path(__file__).resolve().parents[2]
REPO = PLATFORM.parent
PLAN = (PLATFORM / "docs/launch-readiness/INCIDENT-PLAN.md").read_text()


def _commands(script: str) -> set:
    """The words a deploy script's command dispatch accepts (`case` arms such as `rollback)` or `pause)  : > ...`)."""
    text = (PLATFORM / "deploy/aws" / script).read_text()
    arms = re.findall(r"^\s{2,4}([a-z][a-z-]*(?:\|[a-z][a-z-]*)*)\)\s", text, re.M)
    return {w for arm in arms for w in arm.split("|")}


def test_every_deploy_and_auto_deploy_command_in_the_plan_exists():
    deploy, auto = _commands("deploy.sh"), _commands("auto-deploy.sh")
    used_d = set(re.findall(r"`D ([a-z][a-z-]*)", PLAN))
    used_a = set(re.findall(r"`A ([a-z][a-z-]*)", PLAN))
    assert {"rollback", "restart", "status", "restore", "backups", "offsite", "compose", "logs", "clean"} <= used_d
    assert {"pause", "resume", "status", "now", "force", "skip-ci"} <= used_a
    assert used_d <= deploy, used_d - deploy
    assert used_a <= auto, used_a - auto
    assert "bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh" in PLAN and "bash /opt/finlit/bin/auto-deploy.sh" in PLAN
    assert "/opt/finlit/bin/auto-deploy.sh" in (PLATFORM / "deploy/aws/install-auto-deploy.sh").read_text()


def test_every_file_the_plan_points_at_exists():
    paths = set(re.findall(r"`((?:deploy|docs|backend|frontend|\.github)/[^`\s]+)`", PLAN))
    paths |= {"docs/" + p for p in re.findall(r"\(((?:MONITORING|JOBS|accounts-and-plans)\.md)\)", PLAN.replace("docs/", ""))}
    assert paths, "the plan names files"
    paths = {p for p in paths if "YYYY" not in p}   # the incident note's name pattern, not a file
    missing = [p for p in sorted(paths) if not ((PLATFORM / p).exists() or (REPO / p).exists())]
    assert not missing, missing
    for doc in ("CHECKLIST.md", "PROGRESS.md"):
        assert (PLATFORM / "docs/launch-readiness" / doc).exists()
    assert (PLATFORM / "docs/technicals/INCIDENT-2026-10.md").exists()


def test_the_endpoints_and_the_updating_page_it_relies_on_are_there():
    api = (PLATFORM / "backend/finlit/api.py").read_text()
    assert '@app.get("/api/health")' in api and '@app.get("/api/ping")' in api
    assert '"/api/admin/monitoring"' in (PLATFORM / "backend/finlit/monitoring.py").read_text()
    assert re.search(r'APIRouter\(prefix="/api/admin/system"\)', (PLATFORM / "backend/finlit/sysctl.py").read_text())
    assert any("/api/jobs/status" in p.read_text() for p in (PLATFORM / "backend/finlit").rglob("*.py"))
    caddy = (PLATFORM / "deploy/aws/Caddyfile").read_text()
    assert "handle_errors 502 503 504" in caddy and "FinLit is updating" in caddy and "lb_try_duration 90s" in caddy
    assert 'max-size: "10m", max-file: "3"' in (PLATFORM / "deploy/aws/docker-compose.aws.yml").read_text()   # "3 x 10 MB of logs per container"
    assert "pg_restore --list" in (PLATFORM / "deploy/aws/backup.sh").read_text()
    assert "sha256sum" in (PLATFORM / "deploy/aws/backup-offsite.sh").read_text()


def test_the_plan_holds_no_address_email_or_secret():
    assert not re.search(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", PLAN), "no IP address"
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", PLAN), "no e-mail address"
    assert not re.search(r"(?i)(api[_-]?key|token|password)\s*=\s*\S", PLAN), "no secret value"
    assert "ssh " not in PLAN.lower()


def test_the_plan_has_its_sections():
    for h in ("## 1. Who is told", "## 2. The first 15 minutes", "## 3. The standard moves", "## 4. Restoring the database",
              "## 5. A security incident", "## 6. Telling members", "## 7. Afterwards: the incident note", "## Gaps", "## What this plan depends on"):
        assert h in PLAN, h
    assert "within 6 hours" in PLAN

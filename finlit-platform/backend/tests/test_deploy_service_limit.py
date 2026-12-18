"""The automatic deploy's time limit (deploy/aws/install-auto-deploy.sh, 18 Dec 2026).

A deploy that changes what the database holds takes a full backup first, inside the same systemd run. On 18 Dec 2026 that backup alone ran past
37 minutes, and the unit's TimeoutStartSec=45min stopped every run before its deploy (03:14 and 03:59 UTC): nothing went live for 12 hours while
every check on GitHub was green. These tests keep the limit well above a slow backup plus a deploy, and keep the backup's time in the log."""
import re
from pathlib import Path

AWS = Path(__file__).resolve().parents[2] / "deploy" / "aws"
INSTALL = AWS / "install-auto-deploy.sh"
AUTO_DEPLOY = AWS / "auto-deploy.sh"

_UNITS = {"min": 60, "m": 60, "h": 3600, "s": 1, "": 1}


def _seconds(value: str) -> int:
    total = 0
    for num, unit in re.findall(r"(\d+)\s*([a-z]*)", value.strip()):
        total += int(num) * _UNITS[unit]
    return total


def _service_unit() -> str:
    text = INSTALL.read_text()
    m = re.search(r"finlit-auto-deploy\.service >/dev/null <<UNIT\n(.*?)\nUNIT\n", text, re.S)
    assert m, "the service unit is not in install-auto-deploy.sh"
    return m.group(1)


def test_the_deploy_run_may_outlast_a_slow_backup_and_a_deploy():
    limits = re.findall(r"^TimeoutStartSec=(\S+)$", _service_unit(), re.M)
    assert len(limits) == 1, limits
    # a full backup took more than 37 minutes on 18 Dec 2026, a website deploy (build, handover) takes up to about 20: at least 2 hours
    assert _seconds(limits[0]) >= 2 * 3600, limits[0]


def test_the_limit_is_read_as_systemd_reads_it():
    assert _seconds("45min") == 2700 and _seconds("3h") == 10800 and _seconds("1h 30min") == 5400


def test_one_check_at_a_time_so_a_long_run_never_starts_a_second_backup():
    text = AUTO_DEPLOY.read_text()
    assert re.search(r'^exec 8>"\$STATE/auto_deploy\.lock"\nflock -n 8 \|\| exit 0', text, re.M)


def test_the_backup_before_a_deploy_logs_how_long_it_took():
    text = AUTO_DEPLOY.read_text()
    i = text.index('bash "$DEPLOY_SH" backup >> "$LOG"')
    assert "the backup before the deploy took" in text[i:i + 400]

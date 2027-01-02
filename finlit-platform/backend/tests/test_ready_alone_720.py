"""The only website container says "ready" as soon as it listens (2 Jan 2027, #720). deploy.sh writes /tmp/finlit-alone into a container it had to restart
in place; nothing else serves then, so Caddy must not wait for the warm-up. A container another one covers for has no mark and still waits."""
import re
from pathlib import Path

from finlit import ready

ROOT = Path(__file__).resolve().parents[2]


def test_a_container_with_company_waits_for_its_warm_up_and_the_lone_one_does_not(tmp_path, monkeypatch):
    mark = tmp_path / "alone"
    monkeypatch.setattr(ready, "ALONE_FILE", str(mark))
    r = ready.Readiness(max_s=60, now=100.0)
    assert not r.ready(now=101.0)          # another container serves: not before the warm-up is done
    mark.touch()
    assert r.ready(now=101.0)              # the only one: at once
    mark.unlink()
    assert not r.ready(now=101.0)
    assert r.ready(now=160.0)              # the cap of 60 s is as before


def test_leaving_still_wins_over_alone():
    """A lone container that is being replaced in a later handover must leave Caddy's service: /api/ping asks draining() before ready()."""
    src = (ROOT / "backend/finlit/api.py").read_text()
    body = src[src.index("async def ping("):]
    assert 0 < body.index("ready_mod.draining()") < body.index("r.ready()")


def test_deploy_sh_writes_the_file_this_process_reads():
    sh = (ROOT / "deploy/aws/deploy.sh").read_text()
    default = re.search(r'ALONE_FILE = os\.environ\.get\("FINLIT_ALONE_FILE", "([^"]+)"\)', (ROOT / "backend/finlit/ready.py").read_text()).group(1)
    assert f"exec -T app sh -c ': > {default}'" in sh

"""20 Dec 2026: the live server had 83 zombie processes, all children of redis-server. Redis is PID 1 in its container (the command execs it), its
health check runs a shell every 5 s, and a check killed at its timeout under swap pressure leaves redis-cli/grep children that only an init reaps.
The redis service runs with `init: true`, like app, jobs and app-b."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _service(compose: str, name: str, nxt: str) -> str:
    return compose.split(f"\n  {name}:\n", 1)[1].split(f"\n  {nxt}:\n", 1)[0]


def test_redis_runs_with_an_init_that_reaps_its_health_checks_leftovers():
    compose = (ROOT / "deploy/aws/docker-compose.aws.yml").read_text()
    redis = _service(compose, "redis", "caddy")
    assert "init: true" in redis
    assert "CMD-SHELL" in redis and "exec redis-server" in redis       # the reason: a shell health check beside an exec'd PID 1


def test_every_container_with_a_shell_health_check_and_an_execd_server_has_an_init():
    compose = (ROOT / "deploy/aws/docker-compose.aws.yml").read_text()
    for name, nxt in (("app", "jobs"), ("jobs", "db"), ("redis", "caddy")):
        assert "init: true" in _service(compose, name, nxt), name

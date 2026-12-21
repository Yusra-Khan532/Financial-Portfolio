"""Memory headroom on the 2 GB server (21 Dec 2026).

1. Postgres's and Redis's memory settings are read from the env file, and the defaults are exactly what the server ran with before. deploy.sh runs
   `up -d db redis caddy backup` on every deploy, so any change to the resolved db or redis command restarts the database at the next auto-deploy,
   whenever that falls. These tests freeze the resolved commands: a value is changed only in /opt/finlit/.env.aws, in the quiet gap.
2. Every Python process the image starts (website, site backend, job supervisor and, through its environment, every job) runs with a fixed glibc
   mmap threshold, so freed large blocks go back to the kernel at once instead of staying in the process."""
import os
import platform
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = (ROOT / "deploy/aws/docker-compose.aws.yml").read_text()
START = (ROOT / "deploy/start.sh").read_text()
JOBS = (ROOT / "deploy/jobs.sh").read_text()

# The db command, word for word: what the server ran before PR #2028, plus the two autovacuum caps (applied in a quiet gap).
DB_COMMAND_BEFORE = [
    "postgres", "-c", "shared_buffers=256MB", "-c", "effective_cache_size=768MB", "-c", "work_mem=8MB", "-c", "maintenance_work_mem=64MB",
    "-c", "autovacuum_work_mem=32MB", "-c", "autovacuum_max_workers=2",   # PR 2 (21 Dec 2026): the autovacuum peak, 3 x 64 MB before, now 2 x 32 MB
    "-c", "max_connections=60", "-c", "random_page_cost=1.1", "-c", "effective_io_concurrency=200", "-c", "checkpoint_completion_target=0.9",
    "-c", "wal_buffers=8MB", "-c", "max_wal_size=1GB", "-c", "min_wal_size=128MB",
]
REDIS_COMMAND_BEFORE = ('exec redis-server --requirepass "$$REDIS_PASSWORD" --save \'\' --appendonly no --maxmemory 256mb '
                        '--maxmemory-policy allkeys-lru')

SETTINGS = {"PG_SHARED_BUFFERS": "256MB", "PG_EFFECTIVE_CACHE_SIZE": "768MB", "PG_WORK_MEM": "8MB", "PG_MAINTENANCE_WORK_MEM": "64MB",
            "PG_MAX_CONNECTIONS": "60", "REDIS_MAXMEMORY": "256mb",
            "PG_AUTOVACUUM_WORK_MEM": "32MB", "PG_AUTOVACUUM_MAX_WORKERS": "2"}


def service(name: str) -> str:
    return re.split(r"\n  [a-z][a-z0-9-]*:\n", COMPOSE.split(f"\n  {name}:\n", 1)[1], maxsplit=1)[0]


def resolve(text: str, env: dict) -> str:
    """Compose's ${VAR:-default}: the env file's value when set and not empty, else the default."""
    return re.sub(r"\$\{([A-Z_]+):-([^}]*)\}", lambda m: env.get(m.group(1)) or m.group(2), text)


def db_command(env: dict) -> list:
    block = service("db").split("    command:\n", 1)[1].split("    volumes:", 1)[0]
    return [resolve(line.split(" #", 1)[0].strip()[2:], env) for line in block.splitlines() if line.strip().startswith("- ")]


def redis_command(env: dict) -> str:
    line = next(ln for ln in service("redis").splitlines() if ln.strip().startswith("command:"))
    return resolve(line.split('"sh", "-c", "', 1)[1].rsplit('"]', 1)[0].replace('\\"', '"'), env)


def test_a_merge_changes_neither_the_database_nor_redis():
    assert db_command({}) == DB_COMMAND_BEFORE
    assert redis_command({}) == REDIS_COMMAND_BEFORE


def test_each_memory_setting_comes_from_the_env_file_with_the_old_value_as_default():
    found = dict(re.findall(r"\$\{((?:PG|REDIS)_[A-Z_]+):-([^}]*)\}", service("db") + service("redis")))
    assert found == SETTINGS


def test_the_env_file_changes_only_its_own_setting():
    after = db_command({"PG_SHARED_BUFFERS": "128MB"})
    assert after[2] == "shared_buffers=128MB" and after[:2] + after[3:] == DB_COMMAND_BEFORE[:2] + DB_COMMAND_BEFORE[3:]
    assert "--maxmemory 128mb " in redis_command({"REDIS_MAXMEMORY": "128mb"})


def test_the_compose_file_says_why_and_how():
    db = service("db")
    assert "quiet gap" in db and "recreate db alone" in db and "test_memory_headroom.py" in db
    readme = (ROOT / "deploy/aws/README.md").read_text()
    assert "## Memory settings" in readme and "PG_SHARED_BUFFERS=128MB" in readme and "--no-deps --force-recreate db" in readme


def test_every_python_process_gets_the_fixed_mmap_threshold():
    line = 'export MALLOC_MMAP_THRESHOLD_="${MALLOC_MMAP_THRESHOLD_:-131072}"'
    # start.sh: before the site backend, the migrations and the website start, so all three inherit it
    assert line in START
    for later in ('-m uvicorn server:app', '$PY -m finlit.worker migrate', 'exec $PY -m uvicorn'):
        assert START.index(line) < START.index(later), later
    # jobs.sh: before the scheduler takes over; the runner hands its environment on to every job process
    assert line in JOBS and JOBS.index(line) < JOBS.index('exec bash -c "./scheduler.sh')
    runner = (ROOT / "backend/finlit/jobs/runner.py").read_text()
    assert "env = {**os.environ," in runner
    for f in ("deploy/start.sh", "deploy/jobs.sh"):
        assert subprocess.run(["bash", "-n", str(ROOT / f)]).returncode == 0


BURST = textwrap.dedent("""
    import gc
    def rss():
        for line in open("/proc/self/status"):
            if line.startswith("VmRSS"):
                return int(line.split()[1]) // 1024
    x = bytearray(8 << 20); del x          # one big freed block raises glibc's dynamic threshold
    blocks, survivors = [], []
    for i in range(300):                   # medium blocks (query results, JSON) with a long-lived object now and then between them
        blocks.append(bytearray(600_000))
        if i % 20 == 0:
            survivors.append(bytearray(200_000))
    peak = rss(); del blocks; gc.collect()
    print(peak, rss())
""")


@pytest.mark.skipif(not (sys.platform.startswith("linux") and platform.libc_ver()[0] == "glibc"), reason="glibc's malloc on Linux only")
def test_the_threshold_gives_freed_memory_back():
    env = {k: v for k, v in os.environ.items() if not k.startswith("MALLOC_")}
    env["MALLOC_ARENA_MAX"] = "2"
    run = lambda e: [int(v) for v in subprocess.run([sys.executable, "-I", "-c", BURST], env=e, capture_output=True, text=True, check=True).stdout.split()]
    peak, kept = run({**env, "MALLOC_MMAP_THRESHOLD_": "131072"})
    assert peak > 150 and kept < peak / 4, (peak, kept)

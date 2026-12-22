"""The launch smoke set's live check (task #796, ask/smoke.py): after a deploy, read as a visitor whether the data behind the set is live.
Read only, two requests in all, 15 seconds apart: /api/health (the version) and ONE call of the public batch route for every company the set
names. Never an on-demand company route, never a sign-in, never a write. A 429 stops the check at once.

    python scripts/ask_smoke_live.py [--base https://finlitventures.com]
"""
import argparse
import json
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finlit.ask import smoke  # noqa: E402

UA = "FinLit-B7-livecheck/1.0 (+https://finlitventures.com)"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://finlitventures.com")
    a = ap.parse_args()
    with httpx.Client(base_url=a.base, headers={"user-agent": UA}, timeout=60) as http:
        h = http.get("/api/health")
        if h.status_code == 429:
            print("429 from /api/health: stopped (wait 15 minutes)")
            return 2
        time.sleep(15)
        r = http.get(smoke.BATCH, params={"symbols": ",".join(smoke.live_symbols())})
        if r.status_code != 200:
            print(f"{r.status_code} from the batch route: stopped")
            return 2
        out = {"version": (h.json() or {}).get("version") if h.status_code == 200 else None, **smoke.read_live(r.json().get("items") or {})}
    print(json.dumps(out, indent=1))
    return 0 if not out["missing"] else 1


if __name__ == "__main__":
    sys.exit(main())

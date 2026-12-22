"""Task #875: write the plan figures the backend enforces to the frontend, so the plans table and the account page show exactly those.

    python scripts/export_plan_limits.py          (from finlit-platform/backend)

Writes ../frontend/src/landing/planLimits.json from finlit.auth.entitlements.plan_limits(); tests/test_plan_limits_875.py fails when the file and
the backend differ, so a limit changed in the backend is changed on the pages in the same pull request."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from finlit.auth.entitlements import PLAN_LIMITS_SOURCE, plan_limits  # noqa: E402

OUT = ROOT.parent / "frontend" / "src" / "landing" / "planLimits.json"


def main() -> None:
    OUT.write_text(json.dumps({"plans": plan_limits(), "source": PLAN_LIMITS_SOURCE}, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()

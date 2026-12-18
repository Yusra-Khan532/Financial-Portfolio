"""Task #754: tag each section of a deep report for the Full report's "Read as" row (docs/learn-deep/STANDARD.md, file shape). One fixed map, the same
readers the pack's Full reports use; a section with no tags would never fold, and a report with none hides the row.

    python scripts/deep_report_lenses.py finlit/learn/data/deep/<doc_id>.json [...]
"""

import json
import sys
from pathlib import Path

LENSES = {
    "key": ["all", "long", "active", "analyst", "fund", "new"], "overview": ["new", "long", "analyst", "fund"], "demand": ["long", "analyst", "fund"],
    "money": ["new", "long", "analyst"], "quarter": ["active", "analyst", "fund", "long"], "peer": ["analyst", "fund", "long"],
    "profit": ["long", "analyst", "new"], "bs": ["fund", "long", "analyst"], "drivers": ["long", "analyst", "fund"],
    "policy": ["long", "analyst", "active"], "val": ["long", "fund", "analyst"], "risk": ["long", "fund", "analyst", "active"],
    "watch": ["active", "fund", "long"], "cos": ["long", "fund", "analyst", "active"], "faq": ["new", "all", "long"], "gloss": ["new", "analyst"],
    "meth": ["analyst"],
}


def tag(path: Path) -> None:
    doc = json.loads(path.read_text(encoding="utf-8"))
    for s in doc["sections"]:
        s["lenses"] = list(LENSES[s["key"]])
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    for a in sys.argv[1:]:
        tag(Path(a))

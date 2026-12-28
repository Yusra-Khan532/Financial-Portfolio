"""What every answer document keeps to, the samples and the ones the tests build alike (conftest.py watches the second kind)."""
import re
from typing import Any, Dict, List

PERIOD = re.compile(r"FY\d{2}|[A-Z][a-z]{2} \d{4}( quarter)?|\d{4}")
ADDRESS = re.compile(r"https?://|www\.|[a-z0-9]\.(?:com|in|org|net|gov)\b|\(\s*[,)]", re.I)


def faults(doc: Dict[str, Any]) -> List[str]:
    """Tables that show more than six rows in the short answer (a table of periods: eight), and source names with a web address or an empty bracket."""
    out = []
    for b in doc.get("blocks") or []:
        if b["kind"] == "table":
            shown = [r for r in b["rows"] if not r.get("detail")]
            first = [str((r["cells"].get(b["columns"][0]["key"]) or {}).get("text") or "") for r in shown]
            if len(shown) > (8 if all(PERIOD.fullmatch(t) for t in first) else 6):
                out.append(f"{b.get('title')}: {len(shown)} rows on Auto {first}")
        if b["kind"] == "sources":
            out += [f"source name: {s['name']}" for s in b["items"] if ADDRESS.search(str(s["name"]))]
    return out

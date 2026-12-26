"""Corrections to the team's Learn pack text (data/docs.jsonl.xz), each an exact old -> new string in one doc and view, with its reason.

    python scripts/learn_pack_errata.py            apply every correction in data/pack_errata.json that is not applied yet
    python scripts/learn_pack_errata.py --check    exit 1 unless every correction is applied (no write)

Why (24 Dec 2026): the pack's B25 (mutual fund and SIP flows) printed November 2026's "All funds" net as -Rs 4,093 Cr. AMFI's report prints a
Grand Total of -4,178.72 crore; the pack's figure left out the close-ended ELSS row (net -86.01, its mobilised cell "-"). FinLit's own stored
series already held AMFI's figure; only the pack's written text was wrong. A correction is applied only where its old text occurs exactly once
in its doc and view (or its new text already does: applied before), so nothing else in the pack changes. The manifest's sha256 (of the
uncompressed lines, as scripts/learn_pack_build.py writes it) is updated with the file. learn_pack_build.py applies the same corrections when it
packs a pack again, so a rebuild of the same pack keeps them; a new pack whose text differs fails loudly instead of being guessed at.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import sys
from pathlib import Path
from typing import Dict, List, Tuple

DATA = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data"
PACK = DATA / "docs.jsonl.xz"
MANIFEST = DATA / "docs_manifest.json"
ERRATA = DATA / "pack_errata.json"


def load_errata(path: Path = ERRATA) -> List[Dict[str, str]]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    for e in rows:
        if not all(e.get(k) for k in ("doc", "old", "new", "why")) or e["old"] == e["new"]:
            raise ValueError(f"a correction needs doc, old, new (different) and why: {e}")
    return rows


def apply(lines: List[str], errata: List[Dict[str, str]]) -> Tuple[List[str], List[str]]:
    """The lines ("<doc_id>|<view>\\t<json>") with every correction applied, and what was done. Raises ValueError when a correction's old text
    is not found exactly once (and its new text is not already there) in its doc and view. Pure."""
    out = list(lines)
    done: List[str] = []
    for e in errata:
        idx = [i for i, ln in enumerate(out) if ln.split("\t", 1)[0] == e["doc"]]
        if len(idx) != 1:
            raise ValueError(f"{e['doc']}: {len(idx)} lines in the pack, expected 1")
        i = idx[0]
        key, body = out[i].split("\t", 1)
        old, new = json.dumps(e["old"], ensure_ascii=False)[1:-1], json.dumps(e["new"], ensure_ascii=False)[1:-1]   # as the JSON line holds them
        n_old, n_new = body.count(old), body.count(new)
        if n_old == 1:
            body = body.replace(old, new)
            json.loads(body)                                   # still one valid JSON document
            out[i] = key + "\t" + body
            done.append(f"{e['doc']}: applied")
        elif n_old == 0 and n_new >= 1:
            done.append(f"{e['doc']}: already applied")
        else:
            raise ValueError(f"{e['doc']}: the old text occurs {n_old} times (and the new {n_new}); expected exactly once: {e['old'][:80]!r}")
    return out, done


def read_lines(path: Path = PACK) -> List[str]:
    return lzma.decompress(path.read_bytes()).decode("utf-8").rstrip("\n").split("\n")


def raw_of(lines: List[str]) -> bytes:
    return ("\n".join(lines) + "\n").encode("utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    lines = read_lines()
    fixed, done = apply(lines, load_errata())
    if a.check:
        pending = [d for d in done if d.endswith(": applied")]
        print(json.dumps({"pending": pending}))
        return 1 if pending else 0
    raw = raw_of(fixed)
    if fixed != lines:
        PACK.write_bytes(lzma.compress(raw, preset=9 | lzma.PRESET_EXTREME))
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    m["sha256"] = hashlib.sha256(raw).hexdigest()
    MANIFEST.write_text(json.dumps(m, ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"done": done, "sha256": m["sha256"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())

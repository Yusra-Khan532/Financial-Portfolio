"""Pack FinLit Learn's analyst-written docs into the one compact file the site loads (task #723, the team's Learn pack v44 of 14 Dec 2026).

    python scripts/learn_pack_build.py <pack folder> [--version v44]

Reads the pack's docs/*.json (one file per doc and view: the Quick view, and the Full report as <name>--full.json), docs/analyst_index.json (the
page keys) and data/doc_list_non_tree.csv, and writes into finlit/learn/data/:
    docs.jsonl.xz       one line per doc and view, "<doc_id>|<view>\\t<the pack's JSON, unchanged>", xz-compressed (about 1 MB for 19 MB of JSON:
                        the macro, sector and industry docs share much of their text, which xz finds and gzip's 32 KB window does not)
    docs_manifest.json  the pack version, the number of files, the SHA-256 of the uncompressed lines and every page's address and page key
    doc_list_non_tree.csv  the pack's list of the economy, index and tool-guide docs, as given
A new pack replaces the earlier one in full: run this again on it, then run the Learn tests. The corrections in data/pack_errata.json
(scripts/learn_pack_errata.py) are applied on the way; one whose old text a new pack no longer has stops the build, to be reviewed. The pack is read as data only; none of its scripts run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import shutil
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data"


def build(pack: Path, version: str) -> dict:
    docs = pack / "docs"
    lines = []
    paths = {}
    seen = set()
    for f in sorted(docs.glob("*.json")):
        if f.name == "analyst_index.json":
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        view = d.get("view") or ("full" if f.stem.endswith("--full") else "quick")
        if view not in ("quick", "full"):
            raise ValueError(f"{f.name}: unknown view {view!r}")
        doc_id = d["doc_id"][:-len("--full")] if d["doc_id"].endswith("--full") else d["doc_id"]
        path = d["path"].split("?")[0]
        key = f"{doc_id}|{view}"
        if key in seen:
            raise ValueError(f"{f.name}: a second file for {key}")
        seen.add(key)
        lines.append(key + "\t" + json.dumps(d, ensure_ascii=False, separators=(",", ":")))
        paths.setdefault(path, {"doc_id": doc_id, "views": []})["views"].append(view)
    keys = {}
    ix = docs / "analyst_index.json"
    if ix.exists():
        for k, v in json.loads(ix.read_text(encoding="utf-8")).items():
            keys[v["path"].split("?")[0]] = k
    import learn_pack_errata                    # the corrections to the pack's text (data/pack_errata.json), applied again on a rebuild
    lines, _done = learn_pack_errata.apply(lines, learn_pack_errata.load_errata())
    raw = ("\n".join(lines) + "\n").encode("utf-8")
    (OUT / "docs.jsonl.xz").write_bytes(lzma.compress(raw, preset=9 | lzma.PRESET_EXTREME))
    manifest = {"pack": version, "files": len(lines), "pages": len(paths), "sha256": hashlib.sha256(raw).hexdigest(),
                "page": {p: {**v, "key": keys.get(p)} for p, v in sorted(paths.items())}}
    (OUT / "docs_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    shutil.copyfile(pack / "data" / "doc_list_non_tree.csv", OUT / "doc_list_non_tree.csv")
    return {"files": len(lines), "pages": len(paths), "raw_bytes": len(raw), "xz_bytes": (OUT / "docs.jsonl.xz").stat().st_size}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pack", type=Path)
    ap.add_argument("--version", default="v44")
    a = ap.parse_args(argv)
    print(json.dumps(build(a.pack.resolve(), a.version)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

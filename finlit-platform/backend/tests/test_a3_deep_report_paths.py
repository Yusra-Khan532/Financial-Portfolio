"""Every deep report on file has its Learn address, and that address answers (coordinator, 23 Dec 2026).

A3-odd's live check after train 22 read rank 237 (Transport Related Services) at its stored "path", which was null, and got a 404. The page itself
answers at its tree address; two files on main (that report and the Capital Goods sector report) carried "path": null. Anything that reads a
report's own path (checks, live proofs, links) then has no address to open. Now each file's path is its tree slug, and each slug serves the deep
report."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from finlit.learn import tree
from test_auth import app, new_client  # noqa: F401  (fixtures + helpers)
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed

pg = pytest.mark.integration
DEEP = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data" / "deep"
FILES = sorted(DEEP.glob("*.json"))


def _served():
    """(doc_id, path) of every deep report the site serves: its tree node is live (phase 1) and opens its own page (no canonical redirect)."""
    out = []
    for p in FILES:
        d = json.loads(p.read_text(encoding="utf-8"))
        node = tree.by_id().get(d["doc_id"])
        if node and node.get("phase") == 1 and not node.get("canonical"):
            out.append((d["doc_id"], d.get("path")))
    return out


def test_there_are_deep_reports_on_file():
    assert len(FILES) > 200 and len(_served()) > 200


def test_every_served_deep_report_has_a_path_and_it_is_its_tree_address():
    bad = [f"{i}: path {p!r}, tree {tree.by_id()[i]['slug']!r}" for i, p in _served() if not p or p != tree.by_id()[i]["slug"]]
    assert bad == []


def test_every_deep_report_file_is_named_for_its_doc_id_and_has_a_tree_node():
    bad = []
    for p in FILES:
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("doc_id") != p.stem or d["doc_id"] not in tree.by_id():
            bad.append(p.stem)
    assert bad == []


@pg
async def test_every_served_deep_report_answers_200_at_its_path(app):  # noqa: F811
    await _seed(app.state.store)
    bad = []
    async with new_client(app) as c:
        for doc_id, path in _served():
            r = await c.get("/api/learn/doc", params={"path": path, "view": "full"})
            if r.status_code != 200:
                bad.append(f"{doc_id}: {r.status_code}")
                continue
            out = r.json()
            if out.get("doc_id") != doc_id or out.get("view") != "full" or "Deep report" not in (out.get("eb") or ""):
                bad.append(f"{doc_id}: served {out.get('doc_id')!r}, view {out.get('view')!r}, {out.get('eb')!r}")
    assert bad == []

"""Task #678 (S10): the official MCP Registry entry (deploy/mcp-registry/server.json) and the domain proof file it needs
(/.well-known/mcp-registry-auth). The registry refuses an entry whose name, lengths or address are off, and a proof file
that is not one plain-text line answered with 200 and no redirect."""
import base64
import json
import re
import shutil
from pathlib import Path

import httpx
from fastapi import FastAPI

from finlit.mcp import protocol
from finlit.web import mount_frontend

ROOT = Path(__file__).resolve().parents[2]
ENTRY = ROOT / "deploy" / "mcp-registry" / "server.json"
PROOF = ROOT / "frontend" / "public" / ".well-known" / "mcp-registry-auth"


def entry() -> dict:
    return json.loads(ENTRY.read_text())


def test_the_entry_has_what_the_registry_requires():
    e = entry()
    assert e["$schema"] == "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json"
    assert re.fullmatch(r"[a-zA-Z0-9.-]+/[a-zA-Z0-9._-]+", e["name"])
    assert e["name"].startswith("com.finlitventures/")        # the namespace the domain proof below allows
    assert 1 <= len(e["description"]) <= 100 and 1 <= len(e["title"]) <= 100
    assert e["version"] == protocol.SERVER_VERSION              # the same version the server reports when a client connects
    assert e["title"] == "FinLit Indian stock data"            # the same title the server reports


def test_the_entry_points_at_the_live_connector_only():
    e = entry()
    assert e["remotes"] == [{"type": "streamable-http", "url": "https://finlitventures.com/mcp"}]
    assert "packages" not in e                                  # nothing to install: the connector runs on the site
    assert all(i["src"].startswith("https://finlitventures.com/") and i["mimeType"] == "image/png" for i in e["icons"])
    assert (ROOT / "frontend" / "public" / "icon-512.png").is_file()


def test_the_entry_describes_without_advising():
    words = (entry()["description"] + " " + entry()["title"]).lower()
    assert not re.search(r"\b(buy|sell|hold|target|best|recommend\w*|tips?)\b", words)


def test_the_proof_file_is_one_public_key_line():
    text = PROOF.read_text()
    assert text.endswith("\n") and text.count("\n") == 1 and len(text.encode()) <= 4096
    m = re.fullmatch(r"v=MCPv1; k=ed25519; p=([A-Za-z0-9+/]{43}=)", text.strip())
    assert m and len(base64.b64decode(m.group(1))) == 32        # an Ed25519 public key is 32 bytes; never a private key


async def test_the_site_serves_the_proof_file_as_plain_text(tmp_path):
    (tmp_path / "index.html").write_text("<html><head><title>x</title></head><body><div id=\"root\"></div></body></html>")
    (tmp_path / ".well-known").mkdir()
    shutil.copy(PROOF, tmp_path / ".well-known" / "mcp-registry-auth")
    app = FastAPI()
    assert mount_frontend(app, tmp_path)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/.well-known/mcp-registry-auth", headers={"Accept": "text/plain", "User-Agent": "mcp-registry/1.0"})
    assert r.status_code == 200 and r.text == PROOF.read_text()
    assert r.headers["content-type"].startswith("text/plain")

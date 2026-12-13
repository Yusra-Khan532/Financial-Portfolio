"""Task #678 (S10, P6 part B): the plugin package uploaded at platform.openai.com > Plugins (deploy/openai-plugin/). OpenAI's upload refuses a
package that breaks its limits, so they are checked here: lengths, the category list, HTTPS addresses that exist on the site, square icons, five
positive and three negative review cases naming real tools, the connector entry with no sign-in, the skills' front matter, and the ZIP layout."""
import json
import os
import re
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

from finlit import seo
from finlit.mcp.tools import BY_NAME

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "deploy" / "openai-plugin"
CATEGORIES = {"Productivity", "Creativity", "Developer Tools", "Business & Operations", "Data & Analytics", "Communication",
              "Education & Research", "Security", "Finance", "Healthcare", "Travel", "Entertainment", "Other"}


def manifest() -> dict:
    return json.loads((PKG / "plugin.json").read_text())


def oai() -> dict:
    return manifest()["extensions"]["com.openai"]


def luminance(hex_color: str) -> float:
    def ch(v: int) -> float:
        c = v / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_the_manifest_root_fields():
    m = manifest()
    assert m["$schema"] == "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
    assert set(m) <= {"$schema", "name", "version", "description", "author", "homepage", "repository", "license", "keywords", "extensions"}
    assert re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", m["name"]) and len(m["name"]) <= 64
    assert re.fullmatch(r"\d+\.\d+\.\d+", m["version"])
    assert 0 < len(m["description"]) <= 1024 and 0 < len(m["author"]["name"]) <= 120
    assert len(m["keywords"]) <= 25


def test_the_listing_fits_the_final_submission_limits():
    i = oai()["interface"]
    assert 0 < len(i["displayName"]) <= 30 and 0 < len(i["shortDescription"]) <= 30 and "\n" not in i["shortDescription"]
    assert 0 < len(i["longDescription"]) <= 4000 and 0 < len(i["developerName"]) <= 80
    assert i["category"] in CATEGORIES
    assert len(i["capabilities"]) <= 20 and all(0 < len(c) <= 120 and "\n" not in c for c in i["capabilities"])
    prompts = i["defaultPrompt"]
    assert len(prompts) <= 3 and len(set(prompts)) == len(prompts) and all(len(p) <= 128 and "@" not in p and "\n" not in p for p in prompts)
    assert contrast(i["brandColor"], "#FFFFFF") >= 2 and contrast(i["brandColorDark"], "#212121") >= 2


def test_the_addresses_are_https_pages_that_exist():
    i = oai()["interface"]
    for key in ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL"):
        url = i[key]
        assert url.startswith("https://finlitventures.com/") and len(url) <= 1024, key
        path = url.removeprefix("https://finlitventures.com/")
        assert path == "mcp" or path in seo.PUBLIC, f"{key}: /{path} is not a public page of the site"


def test_the_listing_describes_without_advising():
    i = oai()["interface"]
    short = " ".join([i["displayName"], i["shortDescription"], *i["capabilities"], *i["defaultPrompt"]]).lower()
    assert not re.search(r"\b(buy|sell|hold|target|best|recommend\w*|tips?)\b", short)
    assert "not investment advice" in i["longDescription"] and "never recommends" in i["longDescription"]


def test_five_positive_and_three_negative_review_cases_on_real_tools():
    cases = oai()["review"]["test_cases"]
    assert len(cases["positive"]) == 5 and len(cases["negative"]) == 3
    for c in cases["positive"]:
        assert c["description"] and c["prompt"] and c["expected_behavior"]
        tools = [t.strip() for t in c["tools_triggered"].split(",")]        # one comma-separated string, as the upload expects
        assert tools and all(t in BY_NAME for t in tools), tools
        assert "get_finlit_score" not in tools                              # it answers "needs a FinLit plan" to a visitor
    assert all(set(c) == {"description", "prompt"} for c in cases["negative"])
    assert oai()["review"]["commerce"] is False
    text = json.dumps(oai())
    assert "test_credentials" not in text and "reviewer_instructions" not in text


def test_the_connector_entry_needs_no_sign_in():
    m = json.loads((PKG / "mcp.json").read_text())
    assert m["$schema"] == "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"
    (name, server), = m["mcpServers"].items()
    assert server["type"] == "streamable-http" and server["url"] == "https://finlitventures.com/mcp"
    assert server["extensions"]["com.openai"]["auth"] == {"type": "none"} and not server.get("headers")


def test_the_skills():
    skills = sorted(p for p in (PKG / "skills").iterdir())
    assert skills and all(p.is_dir() and not p.name.startswith(".") for p in skills)
    for d in skills:
        text = (d / "SKILL.md").read_text()
        m = re.match(r"---\nname: (.+)\ndescription: (.+)\n---\n(.+)", text, re.S)
        assert m, d.name
        name, description, body = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
        assert name == d.name and len(f"{manifest()['name']}:{name}") <= 64
        assert 0 < len(description) <= 1024 and body
        assert not re.search(r"\b(buy|sell|hold)\b(?![^.]*\bnever\b)", description.lower())
    onboarding = oai()["onboardingSkill"]
    assert (PKG / onboarding.removeprefix("./")).is_file()


def test_the_zip_has_one_folder_with_square_icons_and_nothing_private(tmp_path):
    env = {**os.environ, "PATH": os.path.dirname(sys.executable) + os.pathsep + os.environ.get("PATH", "")}
    out = subprocess.run(["sh", str(PKG / "build.sh"), str(tmp_path)], check=True, capture_output=True, text=True, env=env).stdout.strip()
    z = zipfile.ZipFile(out)
    names = sorted(z.namelist())
    assert names == ["finlit/assets/icon.png", "finlit/assets/logo.png", "finlit/mcp.json", "finlit/plugin.json",
                     "finlit/skills/company-snapshot/SKILL.md", "finlit/skills/get-started/SKILL.md"]
    i = json.loads(z.read("finlit/plugin.json"))["extensions"]["com.openai"]["interface"]
    for key in ("logo", "composerIcon"):
        png = z.read("finlit/" + i[key].removeprefix("./"))
        assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) <= 5 * 1024 * 1024
        w, h = struct.unpack(">II", png[16:24])
        assert w == h and 48 <= w <= 4096
    for n in names:
        if not n.endswith(".png"):
            text = z.read(n).decode()
            assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text), n            # no email address in the package
            assert not re.search(r"(?i)(api[_-]?key|secret|password|bearer\s)", text), n

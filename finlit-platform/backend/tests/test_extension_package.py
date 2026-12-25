"""The browser extension package (extension/): a minimal manifest, the glossary in step with the site, and the privacy rules written into the code."""
import importlib.util
import json
import re
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "extension"
SITE_GLOSSARY = ROOT / "frontend" / "src" / "content" / "glossary.json"


def manifest():
    return json.loads((EXT / "manifest.json").read_text())


def test_manifest_asks_for_the_least_it_needs():
    m = manifest()
    assert m["manifest_version"] == 3
    assert sorted(m["permissions"]) == ["activeTab", "contextMenus", "storage"]
    assert sorted(m["host_permissions"]) == ["https://app.finlitventures.com/*", "https://finlitventures.com/*", "https://www.finlitventures.com/*"]   # FinLit's own addresses only
    scripts = {tuple(c["js"]): c for c in m["content_scripts"]}
    assert set(scripts) == {("content.js",), ("site.js",)} and all(c["all_frames"] is False for c in scripts.values())
    assert all(re.match(r"^https://(www\.|app\.)?finlitventures\.com/\*$", x) for x in scripts[("site.js",)]["matches"])    # the website marker runs on FinLit's own pages only
    assert "web_accessible_resources" not in m and "externally_connectable" not in m       # pages cannot reach into the extension
    assert "unsafe" not in json.dumps(m.get("content_security_policy", {}))
    for size, rel in m["icons"].items():
        assert (EXT / rel).is_file() and int(size) in (16, 32, 48, 128)
    for rel in ("background.js", "popup.html", "popup.js", "popup.css", "data/glossary.json", "lib/text.js", "lib/glossary.js", "lib/companies.js", "lib/format.js"):
        assert (EXT / rel).is_file(), rel


def test_the_store_takes_the_description_and_the_build_refuses_a_longer_one(tmp_path, monkeypatch):
    """The Chrome Web Store refused version 1.6.0 on 23 Dec 2026: "The description field in manifest is too long: 178. It exceeds maximum size limit of 132
    characters." The package on the website is the one that is uploaded, so its own manifest is read too."""
    with zipfile.ZipFile(ROOT / "frontend" / "public" / "extension" / "finlit-extension.zip") as z:
        packed = json.loads(z.read("manifest.json"))
    for m in (manifest(), packed):
        assert 0 < len(m["description"]) <= 132, len(m["description"])
    spec = importlib.util.spec_from_file_location("extension_build", EXT / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    monkeypatch.setattr(build, "HERE", tmp_path)
    monkeypatch.setattr(build, "SHIP", ["manifest.json"])
    for n, ok in ((132, True), (133, False), (0, False)):
        (tmp_path / "manifest.json").write_text(json.dumps({"description": "x" * n}))
        out = tmp_path / f"{n}.zip"
        if ok:
            build.pack(out)
        else:
            with pytest.raises(SystemExit):
                build.pack(out)
        assert out.exists() is ok, n


def test_the_extension_glossary_is_the_site_glossary():
    site, ext = json.loads(SITE_GLOSSARY.read_text()), json.loads((EXT / "data" / "glossary.json").read_text())
    assert ext["version"] == site["version"], "run: python extension/build.py"
    assert [t["id"] for t in ext["terms"]] == [t["id"] for t in site["terms"]], "run: python extension/build.py"
    assert all(e["meaning"] == s["meaning"] and e["term"] == s["term"] for e, s in zip(ext["terms"], site["terms"])), "run: python extension/build.py"


def test_the_page_script_reads_only_the_selection_and_never_uses_the_network_or_html_injection():
    js = (EXT / "content.js").read_text()
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "document.body.innerText",
                   "document.body.textContent", "document.documentElement.innerText", "querySelectorAll", "document.cookie", "localStorage", "navigator.clipboard"):
        assert banned not in js, banned
    assert "getSelection" in js and "textContent" in js


def test_background_sends_only_a_symbol_and_the_public_list_and_uses_no_remote_code():
    js = "\n".join(re.sub(r"(^|\s)//.*$", "", ln) for ln in (EXT / "background.js").read_text().splitlines())   # code only, not comments
    assert "eval(" not in js and "importScripts" not in js and not re.search(r"import\(\s*['\"]https?:", js)
    urls = set(re.findall(r"/api/[A-Za-z0-9/_\-]+", js))
    assert urls == {"/api/stocks/search-index", "/api/ext/company/"}, urls
    assert 'credentials: "omit"' in js                      # the public list is fetched without the session cookie
    assert "text" not in re.search(r"company/\$\{[^}]*\}", js).group(0)   # the selected words are not part of the company request


def test_the_website_marker_sets_one_attribute_and_names_the_finlit_address_and_nothing_else():
    js = "\n".join(ln for ln in (EXT / "site.js").read_text().splitlines() if not ln.strip().startswith("//"))
    assert js.count("setAttribute") == 1 and "data-finlit-extension" in js
    assert js.count("sendMessage") == 1 and 'type: "seen-site", origin: location.origin' in js
    for banned in ("fetch(", "innerHTML", "querySelector", "storage", "cookie", "innerText", "textContent"):
        assert banned not in js, banned


def test_the_website_download_is_this_exact_extension_and_its_version_is_the_one_the_site_shows():
    import zipfile
    zpath = ROOT / "frontend" / "public" / "extension" / "finlit-extension.zip"
    assert zpath.is_file(), "run: python extension/build.py --site"
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
        assert names[0] == "manifest.json" and "site.js" in names and "content.js" in names
        for n in names:
            assert z.read(n) == (EXT / n).read_bytes(), f"{n} differs from extension/: run: python extension/build.py --site"
    ts = (ROOT / "frontend" / "src" / "lib" / "extension.ts").read_text()
    assert f'version: "{manifest()["version"]}"' in ts, "frontend/src/lib/extension.ts must show the manifest version"


BRAND = ROOT / "frontend" / "public" / "brand"


def _png_size(path):
    b = path.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n", path.name
    return int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")


def test_the_extension_shows_the_site_logo_and_never_the_retired_one():
    """Task #677: icons and the in-page logo from frontend/public/brand (since task #900, 21 Dec 2026), as given (byte for byte where the site has the file); the 28 Nov pictures are gone."""
    assert (EXT / "icons" / "icon32.png").read_bytes() == (BRAND / "favicon-32.png").read_bytes()
    for v in ("light", "dark"):
        assert (EXT / "icons" / f"finlit-lockup-{v}.svg").read_bytes() == (BRAND / f"finlit-lockup-{v}.svg").read_bytes()
    for n in (16, 32, 48, 128):
        assert _png_size(EXT / "icons" / f"icon{n}.png") == (n, n)
    assert not (EXT / "icons" / "logo-light.png").exists() and not (EXT / "icons" / "logo-dark.png").exists()
    js, popup = (EXT / "content.js").read_text(), (EXT / "popup.html").read_text()
    assert "data:image/png" not in js and "logo-light.png" not in popup and "logo-dark.png" not in popup
    import base64
    for key, name in (("light", "finlit-lockup-light.svg"), ("dark", "finlit-lockup-dark.svg"), ("mark", "finlit-mark-light.svg")):
        assert f'{key}: "data:image/svg+xml;base64,{base64.b64encode((BRAND / name).read_bytes()).decode()}"' in js, f"run: python3 extension/make-icons.py ({name})"
    m = manifest()
    assert m["icons"]["128"] == "icons/icon128.png" and m["action"]["default_icon"] == {"16": "icons/icon16.png", "32": "icons/icon32.png"}


def test_the_package_ships_the_menu_logo():
    import zipfile
    with zipfile.ZipFile(ROOT / "frontend" / "public" / "extension" / "finlit-extension.zip") as z:
        names = set(z.namelist())
    assert {"icons/finlit-lockup-light.svg", "icons/finlit-lockup-dark.svg", "icons/icon128.png"} <= names
    assert not any(n.endswith("logo-light.png") or n.endswith("logo-dark.png") for n in names)


def test_the_store_pictures_are_at_chrome_web_store_sizes():
    store = EXT / "store"
    shots = sorted((store / "screenshots").glob("*.png"))
    assert 1 <= len(shots) <= 5, "the Chrome Web Store takes one to five screenshots"
    for s in shots:
        assert _png_size(s) == (1280, 800), s.name
    assert _png_size(store / "promo-tile-440x280.png") == (440, 280)
    assert _png_size(store / "marquee-1400x560.png") == (1400, 560)

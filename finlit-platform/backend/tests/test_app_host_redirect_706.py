"""Task #706 (18 Dec 2026): app.finlitventures.com answered every page with 200, a full second copy of the site.

The Caddyfile now sends GET and HEAD of every page or site file on the app host to the same path and query on https://finlitventures.com with a
301, and keeps on the app host what programs call there: /api and /api/* (the browser extension may use the app host, extension/background.js),
/mcp, /.well-known/*, /assets/*, /version.json and /sw.js. This guard reads the rule from the real Caddyfile and evaluates it the way Caddy does
(host and method lists; a path pattern ending in * is a prefix, otherwise exact). deploy/aws/test-app-host.sh checks the same through a real Caddy."""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[2]
CADDY = (ROOT / "deploy/aws/Caddyfile").read_text()


def _rule():
    block = re.search(r"\n\t@app_page \{\n(.*?)\n\t\}\n\tredir @app_page (\S+) (\S+)\n", CADDY, re.S)
    assert block, "the @app_page rule and its redir are in the Caddyfile"
    lines = dict(line.strip().split(" ", 1) for line in block.group(1).splitlines())
    assert set(lines) == {"host", "method", "not"}
    kind, *kept = lines["not"].split()
    assert kind == "path"
    return lines["host"].split(), lines["method"].split(), kept, block.group(2), block.group(3)


def _path_matches(pattern: str, path: str) -> bool:
    return path.startswith(pattern[:-1]) if pattern.endswith("*") else path == pattern


def redirect_for(host: str, method: str, uri: str):
    """Where Caddy sends this request: the Location of the 301, or None when the website answers it."""
    hosts, methods, kept, target, code = _rule()
    path = uri.split("?", 1)[0]
    if host.lower() in hosts and method in methods and not any(_path_matches(k, path) for k in kept):
        assert target == "https://finlitventures.com{uri}" and code == "permanent"
        return "https://finlitventures.com" + uri
    return None


APP = "app.finlitventures.com"


def test_pages_on_the_app_host_go_to_the_same_path_and_query_on_the_bare_domain():
    for uri in ["/", "/stocks/TCS", "/stocks/TCS?tab=peers&q=1", "/blog/what-is-pe-ratio/", "/plans", "/robots.txt", "/sitemap.xml",
                "/stocks/TCS.md", "/llms.txt", "/apidocs", "/mcp-server", "/assetsx", "/sw.js.map"]:
        assert redirect_for(APP, "GET", uri) == "https://finlitventures.com" + uri, uri
    assert redirect_for(APP, "HEAD", "/stocks/TCS") == "https://finlitventures.com/stocks/TCS"
    assert redirect_for("APP.FinLitVentures.com", "GET", "/plans") == "https://finlitventures.com/plans"


def test_api_mcp_well_known_and_open_tab_files_stay_on_the_app_host():
    for uri in ["/api", "/api/health", "/api/ping?ready=1", "/api/ext/company/TCS", "/api/stocks/search-index", "/mcp", "/mcp/x",
                "/.well-known/mcp.json", "/.well-known/mcp-registry-auth", "/assets/index-abc123.js", "/version.json?_=1", "/sw.js"]:
        for method in ("GET", "HEAD"):
            assert redirect_for(APP, method, uri) is None, (method, uri)


def test_other_methods_and_other_hosts_are_never_redirected_by_this_rule():
    for method in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS"):
        assert redirect_for(APP, method, "/stocks/TCS") is None
        assert redirect_for(APP, method, "/mcp") is None
    for host in ("finlitventures.com", "localhost", "app", "workspace.finlitventures.com"):
        assert redirect_for(host, "GET", "/stocks/TCS") is None
    assert "@www host www.finlitventures.com\n\tredir @www https://finlitventures.com{uri} permanent" in CADDY   # www unchanged


def test_the_rule_comes_before_the_website_and_the_extension_keeps_the_app_host_for_api_calls():
    assert CADDY.index("redir @app_page") < CADDY.index("reverse_proxy app:8000")
    ext = ROOT / "extension"
    manifest = json.loads((ext / "manifest.json").read_text())
    assert "https://app.finlitventures.com/*" in manifest["host_permissions"]      # its saved address may still be the app host: /api calls keep working
    background = (ext / "background.js").read_text()
    calls = set(re.findall(r"`\$\{await base\(\)\}(/[^`$?]+)", background))
    assert calls and all(c.startswith("/api/") for c in calls), calls                # every network call of the extension is under /api/
    assert len(re.findall(r"getJson\(`", background)) == len(re.findall(r"getJson\(`\$\{await base\(\)\}/api/", background)) == 2
    assert background.count("fetch(") == 2                                            # getJson's own fetch and the packed glossary file


def test_the_real_caddy_check_runs_in_ci():
    ci = (ROOT.parent / ".github/workflows/platform-ci.yml").read_text()
    assert "test-app-host.sh" in ci

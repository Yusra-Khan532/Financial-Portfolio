#!/bin/sh
# Builds the ZIP that is uploaded at platform.openai.com > Plugins (task #678, P6 part B). Usage: sh build.sh [output folder]
# The icons are copied from the website's own files, so the package never carries a second copy that could drift.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=${1:-$here/dist}
version=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['version'])" "$here/plugin.json")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/finlit/assets" "$out"
cp "$here/plugin.json" "$here/mcp.json" "$work/finlit/"
cp -R "$here/skills" "$work/finlit/skills"
cp "$here/../../frontend/public/icon-512.png" "$work/finlit/assets/logo.png"
cp "$here/../../frontend/public/icon-192.png" "$work/finlit/assets/icon.png"
zip_path="$out/finlit-openai-plugin-$version.zip"
rm -f "$zip_path"
python3 - "$work" "$zip_path" <<'PY'
import os, sys, zipfile
root, dest = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
    for base, dirs, files in sorted(os.walk(root)):
        dirs.sort()
        for name in sorted(files):
            full = os.path.join(base, name)
            z.write(full, os.path.relpath(full, root).replace(os.sep, "/"))
PY
echo "$zip_path"

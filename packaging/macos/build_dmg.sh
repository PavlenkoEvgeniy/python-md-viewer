#!/usr/bin/env bash
# Build a macOS disk image from a PyInstaller .app bundle.
#
# Usage: build_dmg.sh <version> <app-bundle> <output-dir>
set -euo pipefail

if [ "$#" -ne 3 ]; then
  echo "usage: $0 <version> <app-bundle> <output-dir>" >&2
  exit 2
fi

version=$1
app_bundle=$2
outdir=$3
workdir=$(mktemp -d)
trap 'rm -rf "$workdir"' EXIT

mkdir -p "$outdir"
cp -R "$app_bundle" "$workdir/"
ln -s /Applications "$workdir/Applications"

# Declare Markdown document support without claiming to be the default handler.
"${PYTHON:-python3}" - "$workdir/$(basename "$app_bundle")/Contents/Info.plist" <<'PY'
import plistlib
import sys

path = sys.argv[1]
with open(path, "rb") as handle:
    data = plistlib.load(handle)
data["CFBundleDocumentTypes"] = [
    {
        "CFBundleTypeName": "Markdown Document",
        "CFBundleTypeRole": "Viewer",
        "LSHandlerRank": "Alternate",
        "CFBundleTypeExtensions": ["md", "markdown", "mdown"],
    }
]
with open(path, "wb") as handle:
    plistlib.dump(data, handle)
PY

hdiutil create -volname "Markdown Viewer" \
  -srcfolder "$workdir" -ov -format UDZO \
  "$outdir/MarkdownViewer-$version-macos.dmg"

echo "Disk image written to $outdir:"
ls -1 "$outdir"

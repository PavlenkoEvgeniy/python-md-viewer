#!/usr/bin/env bash
# Build Debian and RPM packages from a PyInstaller one-file binary.
#
# Usage: build_packages.sh <version> <pyinstaller-binary> <output-dir>
set -euo pipefail

if [ "$#" -ne 3 ]; then
  echo "usage: $0 <version> <pyinstaller-binary> <output-dir>" >&2
  exit 2
fi

version=$1
binary=$2
outdir=$3
repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
workdir=$(mktemp -d)
trap 'rm -rf "$workdir"' EXIT

mkdir -p "$outdir"
architecture=$(dpkg --print-architecture)

# --- Debian package ---------------------------------------------------------
debroot="$workdir/deb"
install -Dm755 "$binary" "$debroot/usr/bin/markdown-viewer"
install -Dm644 "$repo_root/packaging/linux/markdown-viewer.desktop" \
  "$debroot/usr/share/applications/markdown-viewer.desktop"
install -Dm644 "$repo_root/packaging/linux/markdown-viewer.png" \
  "$debroot/usr/share/icons/hicolor/256x256/apps/markdown-viewer.png"

mkdir -p "$debroot/DEBIAN"
installed_size=$(du -sk "$debroot" | cut -f1)
cat > "$debroot/DEBIAN/control" <<EOF
Package: markdown-viewer
Version: $version
Section: utils
Priority: optional
Architecture: $architecture
Maintainer: Pavlenko Evgeniy <pavlenkoevgeniy85@gmail.com>
Installed-Size: $installed_size
Depends: libc6
Description: Read-only Markdown viewer with a file tree and outline
 Markdown Viewer is a read-only Markdown reader with a file tree,
 outline, search and RU/EN interface. It is a self-contained
 PyInstaller build.
EOF
chmod 0644 "$debroot/DEBIAN/control"
dpkg-deb --build --root-owner-group "$debroot" \
  "$outdir/MarkdownViewer-$version-linux-$architecture.deb"

# --- RPM package ------------------------------------------------------------
topdir="$workdir/rpm"
mkdir -p "$topdir/BUILD" "$topdir/RPMS" "$topdir/SOURCES" "$topdir/SPECS" "$topdir/SRPMS"
cp "$binary" "$topdir/SOURCES/MarkdownViewer"
cp "$repo_root/packaging/linux/markdown-viewer.desktop" "$topdir/SOURCES/"
cp "$repo_root/packaging/linux/markdown-viewer.png" "$topdir/SOURCES/"
sed "s/@VERSION@/$version/g" "$repo_root/packaging/linux/markdown-viewer.spec" \
  > "$topdir/SPECS/markdown-viewer.spec"
rpmbuild --define "_topdir $topdir" -bb "$topdir/SPECS/markdown-viewer.spec"

rpm_path=$(find "$topdir/RPMS" -name '*.rpm' -print -quit)
cp "$rpm_path" "$outdir/MarkdownViewer-$version-linux-$(uname -m).rpm"

echo "Packages written to $outdir:"
ls -1 "$outdir"

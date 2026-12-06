
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
version="${1:-1.0.0}"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
[[ "$(uname -m)" == x86_64 ]]
if [[ "${VICE_USE_GENERATED:-0}" != 1 ]]; then npm --prefix frontend run generate; fi
python -m PyInstaller --noconfirm --clean installer/twenty.spec
python installer/verify_release.py --bundle dist/TWENTY-Vice
mkdir -p build dist/release
stage="$(mktemp -d build/linux.XXXXXXXX)"
install -d "$stage/DEBIAN" "$stage/opt/twenty-vice" "$stage/usr/bin" "$stage/usr/share/applications"
cp -a dist/TWENTY-Vice/. "$stage/opt/twenty-vice/"
ln -s ../../opt/twenty-vice/TWENTY-Vice "$stage/usr/bin/twenty-vice"
install -m644 installer/twenty-vice.desktop "$stage/usr/share/applications/"
install -Dm644 frontend/public/art/favicon.svg "$stage/usr/share/icons/hicolor/scalable/apps/twenty-vice.svg"
cat > "$stage/DEBIAN/control" <<EOF
Package: twenty-vice
Version: $version
Architecture: amd64
Maintainer: TWENTY: Vice Edition contributors
Depends: libc6 (>= 2.35), libx11-6, libxext6, libxrender1, libxft2, libfontconfig1, libfreetype6, libxss1, libxau6, libxcb1, zlib1g, xdg-utils
Section: games
Priority: optional
Description: TWENTY Vice Edition local Twenty Questions game
 Guess the secret in a walkable neon-noir campaign, with offline practice.
EOF
deb="dist/release/TWENTY-Vice-$version.deb"
dpkg-deb --root-owner-group --build "$stage" "$deb"
dpkg-deb --info "$deb"
python installer/verify_release.py --hash "$deb"

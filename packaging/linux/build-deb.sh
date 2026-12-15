#!/usr/bin/env bash
# Đóng gói file .deb nhấp đúp cài đặt Fone Browser cho Ubuntu / Linux Mint / Debian
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEFAULT_VER="$(tr -d '[:space:]' < "$ROOT_DIR/VERSION" 2>/dev/null || echo 0.1.0)"
VERSION="${FONE_VERSION:-$DEFAULT_VER}"
ARCH="$(dpkg --print-architecture 2>/dev/null || echo amd64)"
PKG_NAME="pod_${VERSION}_${ARCH}"
STAGE="$ROOT_DIR/build/deb-stage/$PKG_NAME"
OUT_DIR="$ROOT_DIR/dist"
OUT_DEB="$OUT_DIR/${PKG_NAME}.deb"

echo "==> 1. Chuẩn bị cây thư mục gói Debian ($PKG_NAME)..."
rm -rf "$STAGE"
mkdir -p \
  "$STAGE/DEBIAN" \
  "$STAGE/usr/share/fone/fone_browser" \
  "$STAGE/usr/share/fone/assets" \
  "$STAGE/usr/bin" \
  "$STAGE/usr/share/applications" \
  "$STAGE/usr/share/icons/hicolor/scalable/apps" \
  "$STAGE/usr/share/doc/fone" \
  "$OUT_DIR"

cp "$ROOT_DIR/fone" "$STAGE/usr/share/fone/fone"
chmod 755 "$STAGE/usr/share/fone/fone"
printf '%s\n' "${VERSION}" > "$STAGE/usr/share/fone/VERSION"
cp "$ROOT_DIR/fone_browser/"*.py "$STAGE/usr/share/fone/fone_browser/"
cp "$ROOT_DIR/fone_browser/styles.css" "$STAGE/usr/share/fone/fone_browser/"
cp "$ROOT_DIR/assets/fone-icon.svg" "$STAGE/usr/share/fone/assets/fone-icon.svg"
cp "$ROOT_DIR/assets/fone-icon.svg" "$STAGE/usr/share/icons/hicolor/scalable/apps/fone-browser.svg"
if [ -f "$ROOT_DIR/LICENSE" ]; then
  cp "$ROOT_DIR/LICENSE" "$STAGE/usr/share/doc/fone/copyright"
fi
cp "$ROOT_DIR/README.md" "$STAGE/usr/share/doc/fone/README.md"

cat > "$STAGE/usr/bin/fone" <<'EOF'
#!/usr/bin/env bash
exec /usr/bin/env python3 /usr/share/fone/fone "$@"
EOF
chmod 755 "$STAGE/usr/bin/fone"
ln -sf /usr/bin/fone "$STAGE/usr/bin/pod-browser"

cat > "$STAGE/usr/share/applications/fone-browser.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Version=1.0
Name=Pod
GenericName=Web Browser
Comment=Trình duyệt web siêu nhẹ, tự ngủ đông tab nền & chặn quảng cáo gốc
Keywords=pod;fone;browser;web;
Exec=/usr/bin/fone %U
Icon=fone-browser
Terminal=false
Categories=Network;WebBrowser;
MimeType=text/html;x-scheme-handler/http;x-scheme-handler/https;
StartupNotify=true
EOF

if command -v desktop-file-validate >/dev/null 2>&1; then
  desktop-file-validate "$STAGE/usr/share/applications/fone-browser.desktop"
fi

INSTALLED_KB="$(du -sk "$STAGE/usr" | awk '{print $1}')"

cat > "$STAGE/DEBIAN/control" <<EOF
Package: pod
Version: ${VERSION}
Section: web
Priority: optional
Architecture: ${ARCH}
Installed-Size: ${INSTALLED_KB}
Replaces: fone
Conflicts: fone
Provides: fone
Maintainer: Pod Browser Contributors <pod@localhost>
Depends: python3, python3-gi, gir1.2-gtk-3.0, gir1.2-webkit2-4.1, gstreamer1.0-libav, gstreamer1.0-plugins-good, gstreamer1.0-plugins-bad, gstreamer1.0-plugins-ugly
Description: Pod — Trình duyệt web siêu nhẹ tối ưu RAM & tốc độ
 Pod Browser (trước là Fone) là trình duyệt web gọn nhẹ chạy trên nhân WebKit2GTK 4.1
 sẵn có của hệ điều hành (không dùng Electron). Hỗ trợ tự ngủ đông tab nền giải phóng
 RAM, chặn quảng cáo/tracker gốc biên dịch C++, chế độ Siêu nhẹ và Ẩn danh.
EOF

cat > "$STAGE/DEBIAN/postinst" <<'EOF'
#!/usr/bin/env bash
set -e
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
fi
exit 0
EOF
chmod 755 "$STAGE/DEBIAN/postinst"

cat > "$STAGE/DEBIAN/postrm" <<'EOF'
#!/usr/bin/env bash
set -e
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
fi
exit 0
EOF
chmod 755 "$STAGE/DEBIAN/postrm"

echo "==> 2. Đóng gói $OUT_DEB..."
dpkg-deb --root-owner-group --build "$STAGE" "$OUT_DEB"
ls -lh "$OUT_DEB"
echo "Hoàn tất gói cài đặt nhấp đúp Linux: $OUT_DEB"

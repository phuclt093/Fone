#!/usr/bin/env bash
# Tạo lối tắt Fone Browser vào Menu Ứng dụng (Internet) và ~/.local/bin/fone cho người dùng hiện tại
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
APP_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"
BIN_DIR="$HOME/.local/bin"

mkdir -p "$APP_DIR" "$ICON_DIR" "$BIN_DIR"
chmod +x "$ROOT_DIR/fone"
ln -sf "$ROOT_DIR/fone" "$BIN_DIR/fone"
cp "$ROOT_DIR/assets/fone-icon.svg" "$ICON_DIR/fone-browser.svg"

cat > "$APP_DIR/fone-browser.desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Fone Browser
GenericName=Web Browser
Comment=Trình duyệt web siêu nhẹ, tự ngủ đông tab nền & chặn quảng cáo gốc
Exec=$ROOT_DIR/fone %U
Icon=fone-browser
Terminal=false
Categories=Network;WebBrowser;
MimeType=text/html;x-scheme-handler/http;x-scheme-handler/https;
StartupNotify=true
EOF

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true
fi

echo "Đã cài lối tắt Fone Browser! Bạn có thể mở từ Menu Ứng dụng (Internet) hoặc gõ: fone"

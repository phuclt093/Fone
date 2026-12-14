"""Quản lý cấu hình cục bộ cho Fone Browser (~/.config/fone/config.json)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict

DEFAULT_CONFIG: Dict[str, Any] = {
    "search_engine": "google",          # google | duckduckgo | bing
    "adblock_enabled": True,            # Chặn quảng cáo & tracker bằng WebKit Content Filter native
    "block_autoplay": True,             # Chặn video tự phát gây tốn CPU
    "eco_ram_mode": True,               # Chế độ tiết kiệm RAM (tắt page-cache lớn + hạ ưu tiên tiến trình nền)
    "hibernate_minutes": 5,             # Tự ngủ đông tab nền sau N phút (0 = tắt)
    "restore_session": True,            # Khôi phục tab phiên trước (mở ở trạng thái ngủ đông để khởi động tức thì)
    "dark_mode": True,                  # Giao diện Obsidian tối tinh tế mặc định (có thể chuyển Sáng 1 chạm)
    "show_ram_badge": False,            # Tuỳ chọn hiển thị thanh RAM trên dải tab (bật/tắt trong 🛡 hoặc Cài đặt)
    "show_bookmarks_bar": True,         # Thanh dấu trang dưới thanh địa chỉ chuẩn Firefox (Ctrl+Shift+B)
    "show_sidebar_rail": True,          # Thanh bên trái gọn kiểu Firefox (Ctrl+Shift+S)
    "homepage": "fone://newtab",        # Trang chủ
    "download_dir": str(Path.home() / "Downloads"),
    "quick_links": [
        {"title": "Google", "url": "https://www.google.com"},
        {"title": "YouTube", "url": "https://www.youtube.com"},
        {"title": "GitHub", "url": "https://github.com"},
        {"title": "Chipmunk", "url": "https://lt-chipmunkt.pages.dev"},
        {"title": "OffitPod", "url": "https://offitpod.pages.dev"},
        {"title": "Wikipedia", "url": "https://vi.wikipedia.org"},
    ],
}


def config_dir() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "fone"
    base.mkdir(parents=True, exist_ok=True)
    return base


def cache_dir() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "fone"
    base.mkdir(parents=True, exist_ok=True)
    return base


def data_dir() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "fone"
    base.mkdir(parents=True, exist_ok=True)
    return base


def config_path(custom_dir: Path | None = None) -> Path:
    root = custom_dir if custom_dir is not None else config_dir()
    root.mkdir(parents=True, exist_ok=True)
    return root / "config.json"


def load_config(custom_dir: Path | None = None) -> Dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    p = config_path(custom_dir)
    if p.is_file():
        try:
            loaded = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cfg.update(loaded)
        except (OSError, json.JSONDecodeError):
            pass
    return cfg


def save_config(cfg: Dict[str, Any], custom_dir: Path | None = None) -> Path:
    p = config_path(custom_dir)
    merged = dict(DEFAULT_CONFIG)
    merged.update(cfg)
    p.write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")
    return p

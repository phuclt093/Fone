"""Quản lý cấu hình cục bộ cho Pod Browser (~/.config/fone/config.json)."""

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
    "homepage": "pod://newtab",         # Trang chủ
    "download_dir": str(Path.home() / "Downloads"),
    "download_ask_where": False,        # Luôn hỏi nơi lưu trước khi tải xuống (giống Firefox)
    "dub_voice": "vi-VN-HoaiMyNeural",  # Giọng lồng tiếng Neural VI (miễn phí, 0 token)
    "dub_bg_volume": 0.18,              # Âm lượng nền video gốc khi đang lồng tiếng (0.0–0.6)
    "dub_rate": 1.05,                   # Tốc độ giọng đọc lồng tiếng (0.85–1.40)
    "dub_show_subtitles": True,         # Hiện thanh phụ đề tiếng Việt trên video
    "dub_auto_live_asr": True,          # Tự bật AI Nghe trực tiếp Offline khi video không có phụ đề
    "dub_custom_tts_url": "",           # Tùy chọn trỏ về server TTS cục bộ (vd: VieNeu-TTS)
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


def unique_download_path(directory: Path, suggested_name: str) -> Path:
    """Sinh đường dẫn lưu tệp an toàn không ghi đè tệp đã có (`name (1).ext`)."""
    clean = os.path.basename((suggested_name or "").replace("\\", "/")).strip() or "download.bin"
    dest = directory / clean
    stem, suf = dest.stem, dest.suffix
    idx = 1
    while dest.exists():
        dest = directory / f"{stem} ({idx}){suf}"
        idx += 1
    return dest


def format_file_size(num_bytes: int | float | None) -> str:
    """Định dạng dung lượng tệp gọn đẹp (B, KB, MB, GB)."""
    if not num_bytes or num_bytes <= 0:
        return ""
    val = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if val < 1024.0 or unit == "TB":
            return f"{val:.0f} {unit}" if unit == "B" else f"{val:.1f} {unit}"
        val /= 1024.0
    return ""

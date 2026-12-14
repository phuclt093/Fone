"""Fone Browser — Trình duyệt web siêu nhẹ, tối ưu RAM & tốc độ."""

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
try:
    __version__ = (ROOT_DIR / "VERSION").read_text(encoding="utf-8").strip() or "0.1.0"
except OSError:
    __version__ = "0.1.0"

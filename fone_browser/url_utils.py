"""Chuẩn hóa URL, nhận diện tên miền và tạo đường dẫn tìm kiếm thông minh."""

from __future__ import annotations

import re
from urllib.parse import quote_plus, urlparse

SEARCH_ENGINES = {
    "google": ("Google", "https://www.google.com/search?q={q}"),
    "duckduckgo": ("DuckDuckGo", "https://duckduckgo.com/?q={q}"),
    "bing": ("Bing", "https://www.bing.com/search?q={q}"),
}

_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
_IPV4_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}(:\d+)?(/.*)?$")
_LOCALHOST_RE = re.compile(r"^localhost(:\d+)?(/.*)?$", re.IGNORECASE)
_DOMAIN_RE = re.compile(r"^[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+(:\d+)?(/.*)?$")


def normalize_input(raw: str, search_engine: str = "google") -> str:
    """Chuyển chuỗi nhập từ thanh địa chỉ thành URL hợp lệ hoặc URL tìm kiếm."""
    text = (raw or "").strip()
    if not text:
        return "fone://newtab"

    if text.lower().startswith("fone://"):
        return text.lower()

    if _SCHEME_RE.match(text):
        lower = text.lower()
        if lower.startswith(("http://", "https://", "file://", "about:", "data:")):
            return text

    if " " not in text:
        if _LOCALHOST_RE.match(text) or _IPV4_RE.match(text):
            return f"http://{text}"
        if _DOMAIN_RE.match(text):
            return f"https://{text}"

    _, template = SEARCH_ENGINES.get(search_engine, SEARCH_ENGINES["google"])
    return template.format(q=quote_plus(text))


def display_host(url: str) -> str:
    """Rút gọn tên miền hiển thị cho nhãn tab hoặc thanh gợi ý."""
    low = (url or "").strip().lower()
    if low == "fone://settings":
        return "Cài đặt"
    if not low or low.startswith("fone://"):
        return "Tab mới"
    try:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        return host or url
    except Exception:
        return url


def is_internal_url(url: str) -> bool:
    return (url or "").strip().lower().startswith("fone://")

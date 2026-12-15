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
        return "pod://newtab"

    low_text = text.lower()
    if low_text.startswith("pod://"):
        return low_text
    if low_text.startswith("fone://"):
        return "pod://" + low_text[len("fone://"):]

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
    if low in ("pod://settings", "fone://settings"):
        return "Cài đặt"
    if not low or low.startswith(("pod://", "fone://")):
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
    return (url or "").strip().lower().startswith(("pod://", "fone://"))


def strip_url_for_matching(url: str) -> str:
    """Bỏ scheme (https://, http://), www. và dấu / cuối để so khớp & gom trùng URL."""
    s = (url or "").strip().lower()
    for prefix in ("https://", "http://"):
        if s.startswith(prefix):
            s = s[len(prefix):]
            break
    if s.startswith("www."):
        s = s[4:]
    return s.rstrip("/")


def build_omnibox_suggestions(
    query: str,
    bookmarks: list[dict],
    history: list[dict],
    quick_links: list[dict] | None = None,
    open_tabs: list[dict] | None = None,
    limit: int = 8,
) -> list[dict]:
    """Xếp hạng gợi ý thanh địa chỉ chuẩn Firefox (không bỏ sót URL theo host/tiêu đề/nhiều từ khóa)."""
    q = (query or "").strip().lower()
    if not q:
        return []
    tokens = [t for t in q.split() if t]
    if not tokens:
        return []

    candidates: dict[str, dict] = {}

    def _consider(url: str, title: str, kind: str, base_bonus: int) -> None:
        raw_url = (url or "").strip()
        if not raw_url or raw_url.startswith(("about:", "data:", "javascript:")):
            return
        stripped = strip_url_for_matching(raw_url)
        if not stripped:
            return
        clean_title = (title or display_host(raw_url)).strip()
        hay_url = raw_url.lower()
        hay_title = clean_title.lower()

        # Mọi từ khóa trong truy vấn đều phải khớp URL hoặc tiêu đề
        for tok in tokens:
            if tok not in stripped and tok not in hay_url and tok not in hay_title:
                return

        host = stripped.split("/", 1)[0]
        score = base_bonus
        if host.startswith(q):
            score += 520
        elif stripped.startswith(q):
            score += 460
        elif q in host:
            score += 320
        elif q in stripped:
            score += 210
        if hay_title.startswith(q):
            score += 180
        elif q in hay_title:
            score += 90
        # Ưu tiên trang gốc gọn hơn trang con dài (vd lt-chipmunkt.pages.dev trước ?symbol=...)
        if "/" not in stripped and "?" not in stripped:
            score += 45

        existing = candidates.get(stripped)
        if existing is None or score > existing["score"]:
            candidates[stripped] = {
                "url": raw_url,
                "title": clean_title,
                "kind": kind,
                "display_url": stripped,
                "score": score,
            }

    for b in bookmarks or []:
        _consider(b.get("url", ""), b.get("title", ""), "bookmark", 150)
    for ql in quick_links or []:
        _consider(ql.get("url", ""), ql.get("title", ""), "quick", 120)
    for tab in open_tabs or []:
        u = tab.get("url", "")
        if not is_internal_url(u):
            _consider(u, tab.get("title", ""), "tab", 95)
    for h in history or []:
        vc = int(h.get("visit_count") or 1)
        _consider(h.get("url", ""), h.get("title", ""), "history", min(85, 25 + vc * 8))

    ranked = sorted(candidates.values(), key=lambda x: (-x["score"], len(x["display_url"])))
    return ranked[:limit]


def parse_dropped_url_payload(
    is_moz_url: bool,
    raw_bytes: bytes,
    text: str | None,
    uris: list[str] | None,
) -> tuple[str, str]:
    """Tách (url, title) từ dữ liệu Drag & Drop (text/x-moz-url, text/uri-list, text/plain)."""
    if is_moz_url and raw_bytes:
        for enc in ("utf-16-le", "utf-8"):
            try:
                decoded = raw_bytes.decode(enc, errors="ignore").replace("\x00", "").strip()
                lines = [ln.strip() for ln in decoded.splitlines() if ln.strip()]
                if lines and lines[0].startswith(("http://", "https://", "file://")):
                    url = lines[0]
                    title = lines[1] if len(lines) > 1 else ""
                    return url, title
            except Exception:
                pass

    if uris:
        for u in uris:
            u = (u or "").strip()
            if u.startswith(("http://", "https://", "file://")):
                return u, ""

    if text:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        if lines:
            first = lines[0]
            title = lines[1] if len(lines) > 1 and not lines[1].startswith(("http://", "https://")) else ""
            if first.startswith(("http://", "https://", "file://")):
                return first, title
            norm = normalize_input(first)
            if norm.startswith(("http://", "https://")) and "search?q=" not in norm and "?q=" not in norm:
                return norm, title

    return "", ""

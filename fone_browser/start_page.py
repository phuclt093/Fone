"""Sinh trang Tab Mới (fone://newtab) siêu nhẹ bằng HTML/CSS thuần, không tải tài nguyên mạng."""

from __future__ import annotations

import html
from typing import Dict, List

from . import __version__
from .url_utils import SEARCH_ENGINES, display_host


def render_newtab_html(
    quick_links: List[Dict],
    bookmarks: List[Dict],
    search_engine: str = "google",
    dark_mode: bool = False,
    adblock_on: bool = True,
    eco_mode: bool = True,
    hibernated_count: int = 0,
    ram_mb: float = 0.0,
) -> str:
    engine_name, engine_tpl = SEARCH_ENGINES.get(search_engine, SEARCH_ENGINES["google"])
    bg = "#0f172a" if dark_mode else "#f8fafc"
    card = "#1e293b" if dark_mode else "#ffffff"
    border = "#334155" if dark_mode else "#e2e8f0"
    text = "#f1f5f9" if dark_mode else "#0f172a"
    muted = "#94a3b8" if dark_mode else "#64748b"
    input_bg = "#1e293b" if dark_mode else "#ffffff"

    tiles = quick_links[:8] if quick_links else []
    tile_html = []
    for item in tiles:
        title = html.escape(str(item.get("title") or display_host(item.get("url", ""))))
        url = html.escape(str(item.get("url") or "https://www.google.com"), quote=True)
        letter = html.escape((title[:1] or "F").upper())
        host = html.escape(display_host(item.get("url", "")))
        tile_html.append(
            f'<a class="tile" href="{url}">'
            f'<span class="tile-ico">{letter}</span>'
            f'<span class="tile-name">{title}</span>'
            f'<span class="tile-host">{host}</span>'
            f"</a>"
        )

    bm_section = ""
    if bookmarks:
        bm_items = []
        for b in bookmarks[:8]:
            t = html.escape(str(b.get("title") or display_host(b.get("url", ""))))
            u = html.escape(str(b.get("url") or ""), quote=True)
            bm_items.append(f'<a class="bm-chip" href="{u}" title="{u}">★ {t}</a>')
        bm_section = (
            '<section class="bm-box">'
            '<div class="sec-title">Trang đã đánh dấu</div>'
            f'<div class="bm-row">{"".join(bm_items)}</div>'
            "</section>"
        )

    ram_label = f"{ram_mb:.0f} MB" if ram_mb > 0 else "Siêu nhẹ"
    ad_label = "Đang bật" if adblock_on else "Đang tắt"
    eco_label = "Tiết kiệm RAM" if eco_mode else "Tiêu chuẩn"

    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<title>Tab mới — Fone</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; min-height: 100vh; display: flex; flex-direction: column;
    align-items: center; justify-content: center; padding: 32px 20px;
    background: {bg}; color: {text};
    font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  }}
  .wrap {{ width: 100%; max-width: 720px; text-align: center; }}
  .logo-row {{ display: inline-flex; align-items: center; gap: 12px; margin-bottom: 18px; }}
  .logo-badge {{
    width: 48px; height: 48px; border-radius: 14px;
    background: linear-gradient(135deg, #0ea5e9, #2563eb 55%, #4f46e5);
    color: #fff; font-weight: 800; font-size: 26px;
    display: inline-flex; align-items: center; justify-content: center;
    box-shadow: 0 8px 20px rgba(37, 99, 235, .28);
  }}
  .brand {{ font-size: 32px; font-weight: 800; letter-spacing: -0.5px; }}
  .sub {{ font-size: 13px; color: {muted}; margin-top: 2px; text-align: left; }}
  .search-form {{
    display: flex; gap: 8px; margin: 22px auto 16px;
    background: {input_bg}; border: 1.5px solid {border}; border-radius: 999px;
    padding: 6px 8px 6px 20px; box-shadow: 0 6px 20px rgba(15, 23, 42, .06);
  }}
  .search-form:focus-within {{ border-color: #2563eb; box-shadow: 0 0 0 3px rgba(37, 99, 235, .18); }}
  .search-form input {{
    flex: 1; border: 0; outline: 0; background: transparent; color: {text}; font-size: 15px;
  }}
  .search-form button {{
    border: 0; border-radius: 999px; padding: 10px 20px; cursor: pointer;
    background: linear-gradient(135deg, #0ea5e9, #2563eb); color: #fff;
    font-weight: 600; font-size: 14px;
  }}
  .pills {{
    display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin-bottom: 26px;
  }}
  .pill {{
    font-size: 12px; padding: 5px 12px; border-radius: 999px;
    background: {card}; border: 1px solid {border}; color: {muted};
  }}
  .pill b {{ color: {text}; }}
  .grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(112px, 1fr));
    gap: 12px; margin-top: 8px;
  }}
  .tile {{
    display: flex; flex-direction: column; align-items: center; gap: 6px;
    padding: 14px 10px; border-radius: 14px; text-decoration: none;
    background: {card}; border: 1px solid {border}; color: {text};
    transition: transform .12s ease, border-color .12s ease;
  }}
  .tile:hover {{ transform: translateY(-2px); border-color: #2563eb; }}
  .tile-ico {{
    width: 38px; height: 38px; border-radius: 11px;
    background: rgba(37, 99, 235, .12); color: #2563eb;
    font-weight: 800; font-size: 17px;
    display: inline-flex; align-items: center; justify-content: center;
  }}
  .tile-name {{ font-size: 13px; font-weight: 600; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .tile-host {{ font-size: 11px; color: {muted}; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .bm-box {{ margin-top: 24px; text-align: left; }}
  .sec-title {{ font-size: 12px; font-weight: 700; color: {muted}; text-transform: uppercase; letter-spacing: .5px; margin-bottom: 8px; }}
  .bm-row {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .bm-chip {{
    font-size: 12.5px; padding: 6px 12px; border-radius: 999px; text-decoration: none;
    background: {card}; border: 1px solid {border}; color: {text};
  }}
  .bm-chip:hover {{ border-color: #2563eb; color: #2563eb; }}
  .tips {{ margin-top: 26px; font-size: 12px; color: {muted}; }}
  kbd {{
    padding: 2px 6px; border-radius: 5px; border: 1px solid {border};
    background: {card}; font-family: ui-monospace, monospace; font-size: 11px; color: {text};
  }}
</style>
</head>
<body>
  <div class="wrap">
    <div class="logo-row">
      <div class="logo-badge">F</div>
      <div>
        <div class="brand">Fone <span style="font-size:13px;font-weight:600;color:{muted}">v{html.escape(__version__)}</span></div>
        <div class="sub">Lướt web siêu nhẹ · Tự ngủ đông tab nền · Chặn quảng cáo gốc</div>
      </div>
    </div>

    <form class="search-form" id="sf">
      <input id="q" type="text" placeholder="Tìm với {html.escape(engine_name)} hoặc nhập địa chỉ web..." autofocus autocomplete="off">
      <button type="submit">Đi</button>
    </form>

    <div class="pills">
      <span class="pill">⚡ RAM hiện tại: <b>{ram_label}</b></span>
      <span class="pill">🛡 Chặn quảng cáo: <b>{ad_label}</b></span>
      <span class="pill">🌿 Chế độ: <b>{eco_label}</b></span>
      <span class="pill">💤 Tab đang ngủ đông: <b>{hibernated_count}</b></span>
    </div>

    <div class="grid">{"".join(tile_html)}</div>
    {bm_section}

    <div class="tips">
      Phím tắt: <kbd>Ctrl+T</kbd> Tab mới · <kbd>Ctrl+W</kbd> Đóng tab · <kbd>Ctrl+Shift+T</kbd> Mở lại tab · <kbd>Ctrl+L</kbd> Thanh địa chỉ · <kbd>Ctrl+Shift+H</kbd> Ngủ đông tab nền
    </div>
  </div>
  <script>
    const tpl = {engine_tpl!r};
    document.getElementById('sf').addEventListener('submit', (e) => {{
      e.preventDefault();
      const raw = document.getElementById('q').value.trim();
      if (!raw) return;
      if (/^https?:\\/\\//i.test(raw)) {{ location.href = raw; return; }}
      if (!raw.includes(' ') && (/^[a-z0-9-]+(\\.[a-z0-9-]+)+(:\\d+)?(\\/.*)?$/i.test(raw) || /^localhost(:\\d+)?/i.test(raw))) {{
        location.href = (raw.startsWith('localhost') ? 'http://' : 'https://') + raw;
        return;
      }}
      location.href = tpl.replace('{{q}}', encodeURIComponent(raw));
    }});
  </script>
</body>
</html>"""

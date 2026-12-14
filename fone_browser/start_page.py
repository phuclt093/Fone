"""Sinh trang Tab Mới (fone://newtab) siêu nhẹ theo phong cách Obsidian + Coral-Ember tinh tế."""

from __future__ import annotations

import html
from typing import Dict, List

from . import __version__
from .url_utils import SEARCH_ENGINES, display_host

_LOGO_SVG = """<svg viewBox="0 0 128 128" width="46" height="46" aria-hidden="true">
  <defs>
    <linearGradient id="ob" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#1c202e"/><stop offset="100%" stop-color="#090a0f"/>
    </linearGradient>
    <linearGradient id="wt" x1="0" y1="0" x2="1" y2="0.4">
      <stop offset="0%" stop-color="#ff3b5c"/><stop offset="55%" stop-color="#ff6b35"/><stop offset="100%" stop-color="#ffbe55"/>
    </linearGradient>
    <linearGradient id="wm" x1="0" y1="0" x2="1" y2="0.6">
      <stop offset="0%" stop-color="#ff5e3a"/><stop offset="100%" stop-color="#ff9f43"/>
    </linearGradient>
  </defs>
  <rect x="6" y="6" width="116" height="116" rx="30" fill="url(#ob)" stroke="rgba(255,255,255,.16)" stroke-width="2.5"/>
  <path d="M34 31 L98 31 L86 48 L48 48 Z" fill="url(#wt)"/>
  <path d="M34 31 L48 48 L48 97 L34 86 Z" fill="#f1f5f9"/>
  <path d="M53 56 L84 56 L74 71 L53 71 Z" fill="url(#wm)"/>
  <circle cx="94" cy="63.5" r="4.5" fill="#ffbe55"/>
</svg>"""


def render_newtab_html(
    quick_links: List[Dict],
    bookmarks: List[Dict],
    search_engine: str = "google",
    dark_mode: bool = True,
    adblock_on: bool = True,
    eco_mode: bool = True,
    hibernated_count: int = 0,
    ram_mb: float = 0.0,
    show_ram: bool = False,
) -> str:
    engine_name, engine_tpl = SEARCH_ENGINES.get(search_engine, SEARCH_ENGINES["google"])
    if dark_mode:
        bg = "#1c1b22"
        bg_glow = "radial-gradient(640px 300px at 50% 0%, rgba(255, 107, 74, .08), transparent 70%)"
        card = "#2b2a33"
        card_hover = "#353440"
        border = "#3d3c49"
        text = "#fbfbfe"
        muted = "#a3a3b2"
        input_bg = "#2b2a33"
        accent = "#ff6b4a"
    else:
        bg = "#f9f9fb"
        bg_glow = "radial-gradient(640px 300px at 50% 0%, rgba(255, 107, 74, .07), transparent 70%)"
        card = "#ffffff"
        card_hover = "#f4f4f8"
        border = "#dcdce4"
        text = "#15141a"
        muted = "#6b6a78"
        input_bg = "#ffffff"
        accent = "#e8482c"

    tiles = quick_links[:6] if quick_links else []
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
            bm_items.append(f'<a class="bm-chip" href="{u}" title="{u}">{t}</a>')
        bm_section = (
            '<section class="bm-box">'
            '<div class="sec-title">Đã đánh dấu</div>'
            f'<div class="bm-row">{"".join(bm_items)}</div>'
            "</section>"
        )

    ram_label = f"{ram_mb:.0f} MB" if ram_mb > 0 else "Tối ưu"
    ad_label = "Bật" if adblock_on else "Tắt"
    eco_label = "Eco RAM" if eco_mode else "Tiêu chuẩn"
    ram_meta = f'<span><i class="dot"></i>RAM <b>{ram_label}</b></span>' if show_ram else '<span><i class="dot"></i>Nhân <b>WebKit</b></span>'

    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<title>Tab mới — Fone</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; min-height: 100vh; display: flex; flex-direction: column;
    align-items: center; justify-content: center; padding: 36px 20px;
    background: {bg_glow}, {bg}; color: {text};
    font-family: "Inter", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  .wrap {{ width: 100%; max-width: 680px; text-align: center; }}
  .logo-row {{ display: inline-flex; align-items: center; gap: 14px; margin-bottom: 24px; }}
  .brand-wrap {{ text-align: left; }}
  .brand {{ font-size: 28px; font-weight: 800; letter-spacing: -0.6px; line-height: 1.1; }}
  .ver {{ font-size: 12px; font-weight: 600; color: {muted}; margin-left: 6px; }}
  .sub {{ font-size: 13px; color: {muted}; margin-top: 3px; }}
  .search-form {{
    display: flex; align-items: center; gap: 8px; margin: 0 auto 18px;
    background: {input_bg}; border: 1.5px solid {border}; border-radius: 16px;
    padding: 6px 8px 6px 18px;
    box-shadow: 0 12px 30px -12px rgba(0, 0, 0, .22);
    transition: border-color .15s ease, box-shadow .15s ease;
  }}
  .search-form:focus-within {{
    border-color: {accent};
    box-shadow: 0 0 0 3px rgba(255, 90, 54, .18);
  }}
  .search-form input {{
    flex: 1; border: 0; outline: 0; background: transparent; color: {text}; font-size: 15px;
  }}
  .search-form button {{
    border: 0; border-radius: 11px; padding: 9px 18px; cursor: pointer;
    background: linear-gradient(135deg, #ff3b5c, #ff6b35); color: #fff;
    font-weight: 700; font-size: 13.5px; letter-spacing: 0.1px;
  }}
  .meta-line {{
    display: inline-flex; flex-wrap: wrap; gap: 16px; justify-content: center;
    margin-bottom: 28px; font-size: 12px; color: {muted};
  }}
  .meta-line b {{ color: {text}; font-weight: 600; }}
  .dot {{ display: inline-block; width: 6px; height: 6px; border-radius: 999px; background: {accent}; margin-right: 6px; vertical-align: middle; }}
  .grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(100px, 1fr));
    gap: 10px;
  }}
  .tile {{
    display: flex; flex-direction: column; align-items: center; gap: 7px;
    padding: 15px 8px; border-radius: 14px; text-decoration: none;
    background: {card}; border: 1px solid {border}; color: {text};
    transition: transform .14s ease, border-color .14s ease, background .14s ease;
  }}
  .tile:hover {{ transform: translateY(-2px); border-color: {accent}; background: {card_hover}; }}
  .tile-ico {{
    width: 36px; height: 36px; border-radius: 11px;
    background: rgba(255, 90, 54, .13); color: {accent};
    font-weight: 800; font-size: 16px;
    display: inline-flex; align-items: center; justify-content: center;
  }}
  .tile-name {{ font-size: 12.5px; font-weight: 600; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .tile-host {{ font-size: 11px; color: {muted}; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .bm-box {{ margin-top: 24px; text-align: left; }}
  .sec-title {{ font-size: 11px; font-weight: 700; color: {muted}; text-transform: uppercase; letter-spacing: .7px; margin-bottom: 8px; }}
  .bm-row {{ display: flex; flex-wrap: wrap; gap: 7px; }}
  .bm-chip {{
    font-size: 12px; padding: 5px 12px; border-radius: 999px; text-decoration: none;
    background: {card}; border: 1px solid {border}; color: {text};
  }}
  .bm-chip:hover {{ border-color: {accent}; color: {accent}; }}
  .tips {{ margin-top: 28px; font-size: 11.5px; color: {muted}; }}
  kbd {{
    padding: 2px 6px; border-radius: 5px; border: 1px solid {border};
    background: {card}; font-family: ui-monospace, monospace; font-size: 10.5px; color: {text};
  }}
</style>
</head>
<body>
  <div class="wrap">
    <div class="logo-row">
      {_LOGO_SVG}
      <div class="brand-wrap">
        <div class="brand">Fone<span class="ver">v{html.escape(__version__)}</span></div>
        <div class="sub">Trình duyệt nhẹ, gọn và tập trung</div>
      </div>
    </div>

    <form class="search-form" id="sf">
      <input id="q" type="text" placeholder="Tìm với {html.escape(engine_name)} hoặc nhập địa chỉ web..." autofocus autocomplete="off">
      <button type="submit">Lướt</button>
    </form>

    <div class="meta-line">
      {ram_meta}
      <span>Chặn quảng cáo <b>{ad_label}</b></span>
      <span>Chế độ <b>{eco_label}</b></span>
      <span>Ngủ đông <b>{hibernated_count} tab</b></span>
    </div>

    <div class="grid">{"".join(tile_html)}</div>
    {bm_section}

    <div class="tips">
      <kbd>Ctrl+T</kbd> Tab mới · <kbd>Ctrl+W</kbd> Đóng · <kbd>Ctrl+L</kbd> Địa chỉ · <kbd>Ctrl+Shift+H</kbd> Ngủ đông tab nền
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

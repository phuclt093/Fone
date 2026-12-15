"""Sinh trang Tab Mới (pod://newtab) siêu nhẹ theo phong cách Cosmic Velvet + Solar Ember với linh vật Pod."""

from __future__ import annotations

import html
from typing import Dict, List

from . import __version__
from .url_utils import SEARCH_ENGINES, display_host

_LOGO_SVG = """<svg viewBox="0 0 128 128" width="58" height="58" fill="none" aria-hidden="true">
  <defs>
    <radialGradient id="pg" cx="40%" cy="32%" r="68%">
      <stop offset="0%" stop-color="#38bdf8"/><stop offset="28%" stop-color="#6366f1"/>
      <stop offset="68%" stop-color="#3730a3"/><stop offset="100%" stop-color="#17113b"/>
    </radialGradient>
    <linearGradient id="pb" x1="12%" y1="30%" x2="90%" y2="85%">
      <stop offset="0%" stop-color="#fb7185"/><stop offset="38%" stop-color="#e11d48"/>
      <stop offset="72%" stop-color="#f97316"/><stop offset="100%" stop-color="#fde047"/>
    </linearGradient>
    <linearGradient id="pr" x1="18%" y1="84%" x2="96%" y2="24%">
      <stop offset="0%" stop-color="#be123c"/><stop offset="45%" stop-color="#f43f5e"/>
      <stop offset="80%" stop-color="#fb923c"/><stop offset="100%" stop-color="#fef08a"/>
    </linearGradient>
    <linearGradient id="pt" x1="25%" y1="90%" x2="85%" y2="5%">
      <stop offset="0%" stop-color="#fb923c"/><stop offset="50%" stop-color="#fde047"/><stop offset="100%" stop-color="#fffbeb"/>
    </linearGradient>
    <linearGradient id="ph" x1="15%" y1="10%" x2="88%" y2="75%">
      <stop offset="0%" stop-color="#fde047"/><stop offset="32%" stop-color="#fb923c"/>
      <stop offset="76%" stop-color="#f43f5e"/><stop offset="100%" stop-color="#be123c"/>
    </linearGradient>
    <linearGradient id="pm" x1="0%" y1="0%" x2="100%" y2="80%">
      <stop offset="0%" stop-color="#fffbeb"/><stop offset="100%" stop-color="#fed7aa"/>
    </linearGradient>
  </defs>
  <circle cx="65" cy="66" r="42" fill="url(#pg)"/>
  <path d="M44 37 C56 30, 74 30, 86 38" stroke="#bae6fd" stroke-opacity=".35" stroke-width="3" stroke-linecap="round"/>
  <path d="M27 25 C14 40, 8 60, 11 80 C16 105, 40 123, 68 121 C94 119, 116 99, 118 72 C120 54, 114 37, 108 26 C106 39, 104 49, 102 58 C102 78, 88 94, 68 96 C47 98, 30 83, 28 63 C27 50, 27 37, 27 25 Z" fill="url(#pb)"/>
  <path d="M22 92 C38 112, 68 116, 91 104 C109 94, 118 73, 116 51 C115 39, 112 29, 108 22 C100 31, 94 40, 92 49 C99 54, 103 63, 101 73 C98 88, 84 99, 67 100 C48 101, 31 94, 22 92 Z" fill="url(#pr)" opacity=".92"/>
  <path d="M108 22 C113 30, 117 42, 116 55 C112 48, 105 43, 97 41 C99 33, 103 27, 108 22 Z" fill="url(#pt)"/>
  <path d="M48 27 L59 10 L66 29 Z" fill="#f43f5e"/>
  <path d="M52 26 L58.5 15 L62.5 27.5 Z" fill="#fde047" opacity=".9"/>
  <path d="M30 13 L45 25 C54 23, 64 25, 72 30 L84 39.5 C86 41.2, 85.5 44.5, 82.5 45.5 L67 49.5 C58 52, 51 59, 48 69 C44 79, 46 89, 53 95 C34 90, 20 75, 19 56 C18 40, 22 25, 30 13 Z" fill="url(#ph)"/>
  <path d="M31 15 L41 26.5 L33 32 C29 26.5, 29 20, 31 15 Z" fill="#fffbeb" opacity=".88"/>
  <path d="M45 47.5 C55 41.5, 68 39.5, 82.5 42.2 C84.5 42.6, 84.5 44.8, 82 45.6 L66.5 49.6 C58.5 51.6, 51.5 52.2, 45 50.5 Z" fill="url(#pm)"/>
  <path d="M79.5 40.3 L85.2 42.6 L80.5 45.6 Z" fill="#17113b"/>
  <path d="M49.5 37.5 C53.5 34.8, 59.5 35.8, 63 39.8 C58.8 41.5, 53 40.8, 49.5 37.5 Z" fill="#17113b"/>
  <ellipse cx="56.5" cy="38.2" rx="3.1" ry="1.8" transform="rotate(14 56.5 38.2)" fill="#38bdf8"/>
  <circle cx="55.3" cy="37.4" r=".95" fill="#fff"/>
  <circle cx="88" cy="22" r="3.2" fill="#38bdf8"/>
  <circle cx="96" cy="17" r="1.8" fill="#fde047"/>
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
        bg = "#171622"
        bg_glow = "radial-gradient(700px 320px at 50% -4%, rgba(99, 102, 241, .18), rgba(244, 63, 94, .07) 48%, transparent 74%)"
        card = "#242333"
        card_hover = "#2e2c40"
        border = "#3a3850"
        text = "#fbfbfe"
        muted = "#a3a3b8"
        input_bg = "#242333"
        accent = "#ff5d47"
    else:
        bg = "#f8f8fc"
        bg_glow = "radial-gradient(700px 320px at 50% -4%, rgba(99, 102, 241, .11), rgba(244, 63, 94, .06) 48%, transparent 74%)"
        card = "#ffffff"
        card_hover = "#f3f2fa"
        border = "#dcdbe8"
        text = "#15141f"
        muted = "#64637a"
        input_bg = "#ffffff"
        accent = "#e11d48"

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
<title>Tab mới — Pod</title>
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
        <div class="brand">Pod<span class="ver">v{html.escape(__version__)}</span></div>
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

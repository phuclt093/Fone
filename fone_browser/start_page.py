"""Sinh trang Tab Mới (pod://newtab) siêu nhẹ theo phong cách Cosmic Velvet + Solar Ember với linh vật Pod."""

from __future__ import annotations

import html
from typing import Dict, List

from . import __version__
from .url_utils import SEARCH_ENGINES, display_host

_LOGO_SVG = """<svg viewBox="0 0 128 128" width="58" height="58" fill="none" aria-hidden="true">
  <defs>
    <radialGradient id="pg" cx="38%" cy="32%" r="68%">
      <stop offset="0%" stop-color="#86efac"/><stop offset="28%" stop-color="#22c55e"/>
      <stop offset="68%" stop-color="#059669"/><stop offset="100%" stop-color="#022c22"/>
    </radialGradient>
    <linearGradient id="pcap" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#e2e8f0"/><stop offset="45%" stop-color="#64748b"/><stop offset="100%" stop-color="#1e293b"/>
    </linearGradient>
    <linearGradient id="pfuse" x1="0%" y1="100%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#94a3b8"/><stop offset="65%" stop-color="#fde68a"/><stop offset="100%" stop-color="#fff"/>
    </linearGradient>
    <radialGradient id="pspk" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#fff"/><stop offset="40%" stop-color="#fde047"/><stop offset="74%" stop-color="#38bdf8" stop-opacity=".65"/><stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="pb" x1="12%" y1="22%" x2="92%" y2="88%">
      <stop offset="0%" stop-color="#272c3a"/><stop offset="32%" stop-color="#11131b"/>
      <stop offset="72%" stop-color="#090b10"/><stop offset="100%" stop-color="#1c2333"/>
    </linearGradient>
    <linearGradient id="pr" x1="16%" y1="84%" x2="96%" y2="20%">
      <stop offset="0%" stop-color="#07080c"/><stop offset="48%" stop-color="#161b28"/>
      <stop offset="82%" stop-color="#283247"/><stop offset="100%" stop-color="#38bdf8"/>
    </linearGradient>
    <linearGradient id="pt" x1="25%" y1="92%" x2="86%" y2="6%">
      <stop offset="0%" stop-color="#1e293b"/><stop offset="48%" stop-color="#38bdf8"/><stop offset="100%" stop-color="#e0f2fe"/>
    </linearGradient>
    <linearGradient id="ph" x1="14%" y1="10%" x2="88%" y2="78%">
      <stop offset="0%" stop-color="#31384a"/><stop offset="32%" stop-color="#151822"/>
      <stop offset="76%" stop-color="#0b0d14"/><stop offset="100%" stop-color="#06070a"/>
    </linearGradient>
    <linearGradient id="pm" x1="0%" y1="0%" x2="100%" y2="80%">
      <stop offset="0%" stop-color="#475569"/><stop offset="55%" stop-color="#262d3d"/><stop offset="100%" stop-color="#131722"/>
    </linearGradient>
    <linearGradient id="prim" x1="10%" y1="12%" x2="90%" y2="92%">
      <stop offset="0%" stop-color="#94a3b8" stop-opacity=".55"/><stop offset="50%" stop-color="#38bdf8" stop-opacity=".4"/><stop offset="100%" stop-color="#4ade80" stop-opacity=".45"/>
    </linearGradient>
  </defs>
  <g transform="translate(82 32) rotate(32)">
    <rect x="-10" y="-7" width="20" height="11" rx="3" fill="url(#pcap)" stroke="#0f172a" stroke-width="1.4"/>
    <rect x="-12" y="-10" width="24" height="5" rx="2.2" fill="#cbd5e1" stroke="#0f172a" stroke-width="1.2"/>
  </g>
  <path d="M88 23 C91 14, 98 10, 105 12" stroke="#0f172a" stroke-width="5.2" stroke-linecap="round"/>
  <path d="M88 23 C91 14, 98 10, 105 12" stroke="url(#pfuse)" stroke-width="3" stroke-linecap="round"/>
  <circle cx="107" cy="12" r="12" fill="url(#pspk)"/>
  <path d="M107 2 L109.2 8.8 L116.5 6.8 L111.2 11.8 L116.8 16.6 L109.4 15 L107 21.5 L104.6 15 L97.6 16.4 L102.8 11.8 L97.8 6.8 L104.8 8.8 Z" fill="#fde047"/>
  <path d="M107 5.5 L108.4 10 L113 10.5 L109.3 13 L110.8 17.5 L107 14.5 L103.2 17.5 L104.7 13 L101 10.5 L105.6 10 Z" fill="#fff"/>
  <circle cx="96" cy="5.5" r="1.9" fill="#38bdf8"/><circle cx="119" cy="12.5" r="1.6" fill="#4ade80"/>
  <circle cx="65" cy="67" r="41" fill="url(#pg)"/>
  <path d="M46 39 C56 32, 71 32, 81 38" stroke="#ecfdf5" stroke-opacity=".62" stroke-width="3.6" stroke-linecap="round"/>
  <path d="M27 25 C14 40, 8 60, 11 80 C16 105, 40 123, 68 121 C94 119, 116 99, 118 72 C120 55, 115 40, 109 29 C107 41, 104 51, 102 59 C102 79, 88 95, 68 97 C47 99, 30 84, 28 64 C27 51, 27 37, 27 25 Z" fill="url(#pb)" stroke="url(#prim)" stroke-width="1.4"/>
  <path d="M22 92 C38 112, 68 116, 91 104 C109 94, 118 73, 116 53 C115 41, 112 32, 109 26 C101 34, 95 43, 93 51 C100 56, 103 65, 101 75 C98 89, 84 100, 67 101 C48 102, 31 94, 22 92 Z" fill="url(#pr)" opacity=".94"/>
  <path d="M109 26 C114 33, 117 44, 116 57 C112 50, 106 45, 98 43 C100 36, 104 30, 109 26 Z" fill="url(#pt)"/>
  <path d="M48 27 L59 10 L66 29 Z" fill="#0d1018" stroke="#475569" stroke-opacity=".55" stroke-width="1"/>
  <path d="M52.5 26 L58.5 15.5 L62.5 27.5 Z" fill="#38bdf8" opacity=".88"/>
  <path d="M30 13 L45 25 C54 23, 64 25, 72 30 L84 39.5 C86 41.2, 85.5 44.5, 82.5 45.5 L67 49.5 C58 52, 51 59, 48 69 C44 79, 46 89, 53 95 C34 90, 20 75, 19 56 C18 40, 22 25, 30 13 Z" fill="url(#ph)" stroke="url(#prim)" stroke-width="1.2"/>
  <path d="M31 15.5 L41 26.5 L33 32 C29.2 26.5, 29.2 20.5, 31 15.5 Z" fill="#38bdf8" opacity=".72"/>
  <path d="M45 47.5 C55 41.5, 68 39.5, 82.5 42.2 C84.5 42.6, 84.5 44.8, 82 45.6 L66.5 49.6 C58.5 51.6, 51.5 52.2, 45 50.5 Z" fill="url(#pm)"/>
  <path d="M79.5 40.3 L85.2 42.6 L80.5 45.6 Z" fill="#020617"/>
  <path d="M48.5 37.2 C53 33.8, 60.2 35, 64 39.8 C59.2 42.2, 52.5 41.2, 48.5 37.2 Z" fill="#020617"/>
  <path d="M50.2 37.4 C53.8 34.9, 59.2 35.8, 62.2 39.4 C58.6 41.2, 53.2 40.4, 50.2 37.4 Z" fill="#38bdf8"/>
  <ellipse cx="56.8" cy="38.2" rx="1.25" ry="2.2" transform="rotate(14 56.8 38.2)" fill="#082f49"/>
  <circle cx="55.1" cy="37.2" r="1.15" fill="#fff"/>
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
        bg = "#13161c"
        bg_glow = "radial-gradient(720px 320px at 50% -4%, rgba(16, 185, 129, .16), rgba(56, 189, 248, .08) 48%, transparent 74%)"
        card = "#1e222b"
        card_hover = "#272c38"
        border = "#323846"
        text = "#f8fafc"
        muted = "#94a3b8"
        input_bg = "#1e222b"
        accent = "#10b981"
    else:
        bg = "#f6faf8"
        bg_glow = "radial-gradient(720px 320px at 50% -4%, rgba(16, 185, 129, .11), rgba(14, 165, 233, .06) 48%, transparent 74%)"
        card = "#ffffff"
        card_hover = "#f0f7f4"
        border = "#d4e2dc"
        text = "#0f172a"
        muted = "#5b6b66"
        input_bg = "#ffffff"
        accent = "#059669"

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

"""Trang Cài đặt đầy đủ dạng Tab (pod://settings) theo bố cục chuẩn Firefox about:preferences."""

from __future__ import annotations

import html
import json
from typing import Any, Dict

from . import __version__


def render_settings_html(
    config: Dict[str, Any],
    ram_mb: float = 0.0,
    tab_count: int = 1,
    hibernated_count: int = 0,
    bookmark_count: int = 0,
    history_count: int = 0,
) -> str:
    dark = bool(config.get("dark_mode", True))
    state_json = json.dumps(
        {
            "search_engine": str(config.get("search_engine", "google")),
            "homepage": str(config.get("homepage", "pod://newtab")),
            "download_dir": str(config.get("download_dir", "")),
            "download_ask_where": bool(config.get("download_ask_where", False)),
            "hibernate_minutes": int(config.get("hibernate_minutes", 5)),
            "adblock_enabled": bool(config.get("adblock_enabled", True)),
            "eco_ram_mode": bool(config.get("eco_ram_mode", True)),
            "block_autoplay": bool(config.get("block_autoplay", True)),
            "restore_session": bool(config.get("restore_session", True)),
            "dark_mode": dark,
            "show_ram_badge": bool(config.get("show_ram_badge", False)),
            "show_bookmarks_bar": bool(config.get("show_bookmarks_bar", True)),
            "show_sidebar_rail": bool(config.get("show_sidebar_rail", True)),
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")

    ram_text = f"{ram_mb:.0f} MB" if ram_mb > 0 else "Đang đo…"
    ver_esc = html.escape(__version__)

    if dark:
        scheme = "dark"
        bg = "#1c1b22"
        sidebar_bg = "#23222b"
        card_bg = "#2b2a33"
        card_hover = "#353440"
        input_bg = "#1c1b22"
        border = "#3d3c4a"
        text = "#fbfbfe"
        muted = "#b4b4c4"
        accent = "#ff6b4a"
        accent_soft = "rgba(255, 107, 74, 0.15)"
        switch_off = "#4e4d5e"
        danger = "#f87171"
        arrow_color = "%23d6d6e2"
    else:
        scheme = "light"
        bg = "#f9f9fb"
        sidebar_bg = "#f2f2f6"
        card_bg = "#ffffff"
        card_hover = "#f5f5f9"
        input_bg = "#f4f4f8"
        border = "#d8d8e2"
        text = "#15141a"
        muted = "#595868"
        accent = "#e8482c"
        accent_soft = "rgba(232, 72, 44, 0.11)"
        switch_off = "#c8c8d4"
        danger = "#dc2626"
        arrow_color = "%2332313c"

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Cài đặt — Pod</title>
<style>
  :root {{
    color-scheme: {scheme};
    --bg: {bg};
    --sidebar-bg: {sidebar_bg};
    --card-bg: {card_bg};
    --card-hover: {card_hover};
    --input-bg: {input_bg};
    --border: {border};
    --text: {text};
    --muted: {muted};
    --accent: {accent};
    --accent-soft: {accent_soft};
    --switch-off: {switch_off};
    --danger: {danger};
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    height: 100%;
    background: var(--bg);
    color: var(--text);
    font-family: "Noto Sans", "Ubuntu", "Cantarell", -apple-system, sans-serif;
    font-size: 14px;
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }}
  .layout {{
    display: flex;
    min-height: 100vh;
  }}
  /* Thanh danh mục bên trái chuẩn Firefox about:preferences */
  .nav {{
    width: 248px;
    flex-shrink: 0;
    background: var(--sidebar-bg);
    border-right: 1px solid var(--border);
    padding: 28px 16px;
    position: sticky;
    top: 0;
    height: 100vh;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 0 10px 18px 10px;
    margin-bottom: 8px;
    border-bottom: 1px solid var(--border);
  }}
  .brand-badge {{
    width: 32px;
    height: 32px;
    border-radius: 9px;
    background: linear-gradient(135deg, #ff3b5c, #ff6b35);
    color: #fff;
    font-weight: 800;
    font-size: 16px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }}
  .brand-title {{ font-weight: 700; font-size: 15px; letter-spacing: -0.01em; }}
  .brand-ver {{ font-size: 11.5px; color: var(--muted); }}

  .nav-btn {{
    display: flex;
    align-items: center;
    gap: 11px;
    width: 100%;
    padding: 10px 12px;
    border: none;
    border-radius: 8px;
    background: transparent;
    color: var(--text);
    font: inherit;
    font-weight: 500;
    text-align: left;
    cursor: pointer;
    opacity: 0.84;
  }}
  .nav-btn:hover {{
    background: var(--card-hover);
    opacity: 1;
  }}
  .nav-btn.active {{
    background: var(--accent-soft);
    color: var(--accent);
    font-weight: 600;
    opacity: 1;
  }}
  .nav-ico {{
    width: 18px;
    height: 18px;
    flex-shrink: 0;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }}
  .nav-footer {{
    margin-top: auto;
    padding: 12px 10px 0 10px;
    border-top: 1px solid var(--border);
    font-size: 12px;
    color: var(--muted);
  }}

  /* Nội dung cài đặt bên phải */
  .main {{
    flex: 1;
    padding: 34px 48px 64px 48px;
    max-width: 860px;
  }}
  .topbar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 26px;
  }}
  .topbar h1 {{
    margin: 0;
    font-size: 24px;
    font-weight: 700;
    letter-spacing: -0.02em;
  }}
  .search-box {{
    width: 260px;
    padding: 8px 12px;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--card-bg);
    color: var(--text);
    font: inherit;
    font-size: 13px;
    outline: none;
  }}
  .search-box:focus {{ border-color: var(--accent); }}

  .section {{ display: none; }}
  .section.active {{ display: block; }}

  .group-title {{
    font-size: 12px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    margin: 22px 0 10px 2px;
  }}
  .group-title:first-child {{ margin-top: 0; }}

  .card {{
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-radius: 10px;
    overflow: hidden;
  }}
  .row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 20px;
    padding: 14px 18px;
    border-bottom: 1px solid var(--border);
  }}
  .row:last-child {{ border-bottom: none; }}
  .row-info {{ flex: 1; min-width: 0; }}
  .row-title {{ font-weight: 600; font-size: 14px; }}
  .row-desc {{ font-size: 12.5px; color: var(--muted); margin-top: 2px; }}

  /* Switch hiện đại */
  .switch {{
    position: relative;
    display: inline-block;
    width: 42px;
    height: 24px;
    flex-shrink: 0;
  }}
  .switch input {{ opacity: 0; width: 0; height: 0; }}
  .slider {{
    position: absolute;
    cursor: pointer;
    inset: 0;
    background: var(--switch-off);
    border-radius: 999px;
    transition: background-color 140ms ease;
  }}
  .slider:before {{
    content: "";
    position: absolute;
    height: 18px;
    width: 18px;
    left: 3px;
    bottom: 3px;
    background: #ffffff;
    border-radius: 50%;
    transition: transform 140ms ease;
  }}
  .switch input:checked + .slider {{ background: var(--accent); }}
  .switch input:checked + .slider:before {{ transform: translateX(18px); }}

  select, .num-input, .text-input {{
    background-color: var(--input-bg);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 7px;
    padding: 8px 12px;
    font: inherit;
    font-size: 13px;
    outline: none;
  }}
  select {{
    -webkit-appearance: none;
    appearance: none;
    min-width: 170px;
    padding-right: 34px;
    cursor: pointer;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath fill='none' stroke='{arrow_color}' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round' d='M2.5 4.5 6 8l3.5-3.5'/%3E%3C/svg%3E");
    background-repeat: no-repeat;
    background-position: right 12px center;
  }}
  select option {{
    background-color: var(--card-bg);
    color: var(--text);
  }}
  select:focus, .num-input:focus, .text-input:focus {{ border-color: var(--accent); }}
  ::placeholder {{ color: var(--muted); opacity: 0.85; }}
  .num-input {{ width: 82px; text-align: center; }}
  .text-input {{ width: 240px; }}

  .btn {{
    padding: 8px 14px;
    border-radius: 7px;
    border: 1px solid var(--border);
    background: var(--input-bg);
    color: var(--text);
    font: inherit;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }}
  .btn:hover {{ background: var(--card-hover); border-color: var(--muted); }}
  .btn-primary {{
    background: linear-gradient(135deg, #ff3b5c, #ff6b35);
    border-color: transparent;
    color: #fff;
  }}
  .btn-primary:hover {{ filter: brightness(1.06); border-color: transparent; }}
  .btn-danger {{ color: var(--danger); border-color: rgba(248, 113, 113, 0.35); }}
  .btn-danger:hover {{ background: rgba(248, 113, 113, 0.12); }}

  .stats-grid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
    margin-bottom: 16px;
  }}
  .stat-box {{
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 14px 16px;
  }}
  .stat-val {{ font-size: 20px; font-weight: 700; color: var(--accent); }}
  .stat-lbl {{ font-size: 12px; color: var(--muted); margin-top: 2px; }}

  .kbd {{
    display: inline-block;
    padding: 2px 7px;
    border-radius: 5px;
    border: 1px solid var(--border);
    background: var(--input-bg);
    font-family: "Noto Mono", monospace;
    font-size: 12px;
  }}
  .toast {{
    position: fixed;
    right: 24px;
    bottom: 24px;
    padding: 10px 16px;
    border-radius: 8px;
    background: var(--card-bg);
    border: 1px solid var(--accent);
    color: var(--text);
    font-size: 13px;
    font-weight: 500;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.3);
    opacity: 0;
    pointer-events: none;
    transition: opacity 150ms ease;
  }}
  .toast.show {{ opacity: 1; }}
  @media (max-width: 820px) {{
    .layout {{ flex-direction: column; }}
    .nav {{ width: 100%; height: auto; position: static; flex-direction: row; flex-wrap: wrap; padding: 12px; }}
    .brand, .nav-footer {{ display: none; }}
    .nav-btn {{ width: auto; }}
    .main {{ padding: 20px; }}
  }}
</style>
</head>
<body>
<div class="layout">
  <aside class="nav">
    <div class="brand">
      <div class="brand-badge">P</div>
      <div>
        <div class="brand-title">Cài đặt Pod</div>
        <div class="brand-ver">Phiên bản v{ver_esc}</div>
      </div>
    </div>
    <button class="nav-btn active" data-sec="general">
      <span class="nav-ico">⚙</span><span>Chung &amp; Giao diện</span>
    </button>
    <button class="nav-btn" data-sec="search">
      <span class="nav-ico">🔍</span><span>Tìm kiếm &amp; Trang chủ</span>
    </button>
    <button class="nav-btn" data-sec="perf">
      <span class="nav-ico">⚡</span><span>Hiệu năng &amp; RAM</span>
    </button>
    <button class="nav-btn" data-sec="privacy">
      <span class="nav-ico">🛡</span><span>Quyền riêng tư</span>
    </button>
    <button class="nav-btn" data-sec="about">
      <span class="nav-ico">⌨</span><span>Phím tắt &amp; Cập nhật</span>
    </button>
    <div class="nav-footer">
      Pod Browser · Nhân WebKit2GTK<br />Thay đổi được lưu tự động
    </div>
  </aside>

  <main class="main">
    <div class="topbar">
      <h1 id="page-title">Chung &amp; Giao diện</h1>
      <input id="filter-input" class="search-box" type="search" placeholder="Tìm trong Cài đặt..." />
    </div>

    <!-- 1. CHUNG & GIAO DIỆN -->
    <section id="sec-general" class="section active" data-title="Chung &amp; Giao diện">
      <div class="group-title">Khởi động</div>
      <div class="card">
        <div class="row">
          <div class="row-info">
            <div class="row-title">Khôi phục phiên làm việc trước</div>
            <div class="row-desc">Tự mở lại các tab đã mở lần trước (tab nền ở trạng thái ngủ đông 0 MB RAM để khởi động tức thì).</div>
          </div>
          <label class="switch"><input type="checkbox" data-key="restore_session" /><span class="slider"></span></label>
        </div>
      </div>

      <div class="group-title">Giao diện &amp; Thanh công cụ</div>
      <div class="card">
        <div class="row">
          <div class="row-info">
            <div class="row-title">Chế độ Tối (Graphite Dark)</div>
            <div class="row-desc">Tông xám graphite 3 tầng chuẩn Firefox Proton dịu mắt khi làm việc lâu.</div>
          </div>
          <label class="switch"><input type="checkbox" data-key="dark_mode" /><span class="slider"></span></label>
        </div>
        <div class="row">
          <div class="row-info">
            <div class="row-title">Hiển thị thanh Dấu trang (Bookmarks Bar)</div>
            <div class="row-desc">Hiện thanh truy cập nhanh các trang đã đánh dấu dưới thanh địa chỉ (<span class="kbd">Ctrl+Shift+B</span>).</div>
          </div>
          <label class="switch"><input type="checkbox" data-key="show_bookmarks_bar" /><span class="slider"></span></label>
        </div>
        <div class="row">
          <div class="row-info">
            <div class="row-title">Hiển thị thanh Sidebar dọc bên trái</div>
            <div class="row-desc">Mở nhanh Dấu trang, Lịch sử, Tải xuống và Cài đặt từ cạnh trái (<span class="kbd">Ctrl+Shift+S</span>).</div>
          </div>
          <label class="switch"><input type="checkbox" data-key="show_sidebar_rail" /><span class="slider"></span></label>
        </div>
        <div class="row">
          <div class="row-info">
            <div class="row-title">Hiển thị chip đo RAM trên dải tab</div>
            <div class="row-desc">Tắt mặc định để tối ưu hoàn toàn luồng UI; bật nếu bạn muốn theo dõi RAM trực tiếp.</div>
          </div>
          <label class="switch"><input type="checkbox" data-key="show_ram_badge" /><span class="slider"></span></label>
        </div>
      </div>

      <div class="group-title">Tệp &amp; Tải xuống</div>
      <div class="card">
        <div class="row">
          <div class="row-info">
            <div class="row-title">Lưu tệp tải xuống vào thư mục</div>
            <div class="row-desc">Đường dẫn mặc định khi tải tệp tự động mà không hỏi lại.</div>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;justify-content:flex-end;">
            <input id="download-dir-input" class="text-input" type="text" data-key="download_dir" readonly style="width:240px;opacity:0.9;" />
            <button class="btn" onclick="sendAction('choose_download_dir')">Chọn thư mục…</button>
            <button class="btn" onclick="sendAction('open_download_dir')">Mở</button>
          </div>
        </div>
        <div class="row">
          <div class="row-info">
            <div class="row-title">Luôn hỏi nơi lưu trước khi tải xuống</div>
            <div class="row-desc">Mở hộp thoại chọn thư mục và đổi tên tệp cho mỗi lần tải (giống Firefox).</div>
          </div>
          <label class="switch"><input type="checkbox" data-key="download_ask_where" /><span class="slider"></span></label>
        </div>
      </div>
    </section>

    <!-- 2. TÌM KIẾM & TRANG CHỦ -->
    <section id="sec-search" class="section" data-title="Tìm kiếm &amp; Trang chủ">
      <div class="group-title">Thanh địa chỉ &amp; Tìm kiếm</div>
      <div class="card">
        <div class="row">
          <div class="row-info">
            <div class="row-title">Công cụ tìm kiếm mặc định</div>
            <div class="row-desc">Áp dụng khi nhập từ khóa trực tiếp vào thanh địa chỉ hoặc ô tìm kiếm Tab mới.</div>
          </div>
          <select data-key="search_engine">
            <option value="google">Google</option>
            <option value="duckduckgo">DuckDuckGo</option>
            <option value="bing">Bing</option>
          </select>
        </div>
        <div class="row">
          <div class="row-info">
            <div class="row-title">Trang chủ khi mở trình duyệt mới</div>
            <div class="row-desc">Mặc định là <code>pod://newtab</code> siêu nhẹ, hoặc nhập URL bất kỳ.</div>
          </div>
          <input class="text-input" type="text" data-key="homepage" placeholder="pod://newtab" />
        </div>
      </div>
    </section>

    <!-- 3. HIỆU NĂNG & RAM -->
    <section id="sec-perf" class="section" data-title="Hiệu năng &amp; RAM">
      <div class="stats-grid">
        <div class="stat-box">
          <div class="stat-val" id="stat-ram">{html.escape(ram_text)}</div>
          <div class="stat-lbl">RAM toàn trình duyệt</div>
        </div>
        <div class="stat-box">
          <div class="stat-val">{tab_count} tab</div>
          <div class="stat-lbl">Đang ngủ đông: {hibernated_count} tab</div>
        </div>
        <div class="stat-box">
          <div class="stat-val">GPU 60fps</div>
          <div class="stat-lbl">Tăng tốc phần cứng + 2D Canvas</div>
        </div>
      </div>

      <div class="group-title">Tối ưu tốc độ &amp; bộ nhớ</div>
      <div class="card">
        <div class="row">
          <div class="row-info">
            <div class="row-title">Tự ngủ đông tab nền sau (phút)</div>
            <div class="row-desc">Giải phóng 100% WebView của tab không dùng sang 0 MB RAM; đặt <code>0</code> để tắt.</div>
          </div>
          <input class="num-input" type="number" min="0" max="120" data-key="hibernate_minutes" />
        </div>
        <div class="row">
          <div class="row-info">
            <div class="row-title">Chế độ Eco RAM thông minh</div>
            <div class="row-desc">Tự điều chỉnh ngưỡng RAM theo dung lượng máy để vừa nhẹ RAM vừa không làm khựng tab đang mở.</div>
          </div>
          <label class="switch"><input type="checkbox" data-key="eco_ram_mode" /><span class="slider"></span></label>
        </div>
        <div class="row">
          <div class="row-info">
            <div class="row-title">Chặn video tự phát khi mở tab nền</div>
            <div class="row-desc">Giảm tải CPU &amp; băng thông khi mở nhiều tab tin tức, mạng xã hội cùng lúc.</div>
          </div>
          <label class="switch"><input type="checkbox" data-key="block_autoplay" /><span class="slider"></span></label>
        </div>
        <div class="row">
          <div class="row-info">
            <div class="row-title">Giải phóng RAM &amp; Bộ nhớ đệm ngay</div>
            <div class="row-desc">Ngủ đông toàn bộ tab nền hoặc xóa bộ nhớ đệm WebKit nếu cần làm mới trang web.</div>
          </div>
          <div style="display:flex;gap:8px;">
            <button class="btn" onclick="sendAction('hibernate_now')">Ngủ đông tab nền</button>
            <button class="btn" onclick="sendAction('clear_cache')">Xóa Cache</button>
          </div>
        </div>
      </div>
    </section>

    <!-- 4. QUYỀN RIÊNG TƯ -->
    <section id="sec-privacy" class="section" data-title="Quyền riêng tư">
      <div class="group-title">Bảo vệ &amp; Chặn theo dõi</div>
      <div class="card">
        <div class="row">
          <div class="row-info">
            <div class="row-title">Chặn quảng cáo &amp; tracker gốc (Native Content Filter)</div>
            <div class="row-desc">Lọc trực tiếp trong nhân WebKit trước khi tải mạng — tăng tốc tải trang và giảm RAM đáng kể.</div>
          </div>
          <label class="switch"><input type="checkbox" data-key="adblock_enabled" /><span class="slider"></span></label>
        </div>
        <div class="row">
          <div class="row-info">
            <div class="row-title">Duyệt web Ẩn danh</div>
            <div class="row-desc">Không lưu lịch sử, cookie hay bộ nhớ đệm sau khi đóng cửa sổ (<span class="kbd">Ctrl+Shift+N</span>).</div>
          </div>
          <button class="btn" onclick="sendAction('open_private')">Mở cửa sổ Ẩn danh</button>
        </div>
      </div>

      <div class="group-title">Dữ liệu duyệt web</div>
      <div class="card">
        <div class="row">
          <div class="row-info">
            <div class="row-title">Lịch sử duyệt web ({history_count} mục đã lưu)</div>
            <div class="row-desc">Xóa toàn bộ lịch sử truy cập khỏi cơ sở dữ liệu cục bộ (giữ nguyên {bookmark_count} dấu trang).</div>
          </div>
          <button class="btn btn-danger" onclick="sendAction('clear_history')">Xóa lịch sử</button>
        </div>
      </div>
    </section>

    <!-- 5. PHÍM TẮT & CẬP NHẬT -->
    <section id="sec-about" class="section" data-title="Phím tắt &amp; Cập nhật">
      <div class="group-title">Cập nhật Pod Browser</div>
      <div class="card">
        <div class="row">
          <div class="row-info">
            <div class="row-title">Pod Browser phiên bản v{ver_esc}</div>
            <div class="row-desc">Trình duyệt nguồn mở siêu nhẹ dùng nhân WebKit2GTK, tự cập nhật 1 chạm từ GitHub Releases.</div>
          </div>
          <button class="btn btn-primary" onclick="sendAction('check_updates')">Kiểm tra cập nhật…</button>
        </div>
      </div>

      <div class="group-title">Phím tắt chuẩn Firefox</div>
      <div class="card">
        <div class="row"><div class="row-title">Mở tab mới / Mở lại tab vừa đóng</div><div><span class="kbd">Ctrl+T</span> · <span class="kbd">Ctrl+Shift+T</span></div></div>
        <div class="row"><div class="row-title">Đóng tab hiện tại / Chuyển nhanh tab 1–9</div><div><span class="kbd">Ctrl+W</span> · <span class="kbd">Ctrl+1..9</span></div></div>
        <div class="row"><div class="row-title">Chọn thanh địa chỉ / Tìm trong trang</div><div><span class="kbd">Ctrl+L</span> · <span class="kbd">Ctrl+F</span></div></div>
        <div class="row"><div class="row-title">Ẩn/Hiện thanh Dấu trang / Sidebar trái</div><div><span class="kbd">Ctrl+Shift+B</span> · <span class="kbd">Ctrl+Shift+S</span></div></div>
        <div class="row"><div class="row-title">Đánh dấu trang / Mở Lịch sử</div><div><span class="kbd">Ctrl+D</span> · <span class="kbd">Ctrl+H</span></div></div>
        <div class="row"><div class="row-title">Thu phóng / Đặt lại 100% / Toàn màn hình</div><div><span class="kbd">Ctrl+±</span> · <span class="kbd">Ctrl+0</span> · <span class="kbd">F11</span></div></div>
        <div class="row"><div class="row-title">Ngủ đông toàn bộ tab nền / In trang PDF</div><div><span class="kbd">Ctrl+Shift+H</span> · <span class="kbd">Ctrl+P</span></div></div>
      </div>
    </section>
  </main>
</div>

<div class="toast" id="toast">Đã lưu cài đặt</div>

<script>
const STATE = {state_json};

function postNative(payload) {{
  try {{
    if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.foneSettings) {{
      window.webkit.messageHandlers.foneSettings.postMessage(JSON.stringify(payload));
    }}
  }} catch (e) {{}}
}}

let toastTimer = null;
function showToast(msg) {{
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 1800);
}}

function sendAction(action) {{
  postNative({{ type: "action", action }});
  const labels = {{
    hibernate_now: "Đã ngủ đông các tab nền",
    clear_cache: "Đã xóa bộ nhớ đệm WebKit",
    clear_history: "Đã xóa lịch sử duyệt web",
    check_updates: "Đang kiểm tra phiên bản mới…",
    open_private: "Đang mở cửa sổ Ẩn danh…",
    open_download_dir: "Đang mở thư mục tải xuống…"
  }};
  if (labels[action]) showToast(labels[action]);
}}

window.__podUpdateDownloadDir = function(newDir) {{
  const el = document.getElementById("download-dir-input");
  if (el && newDir) {{
    el.value = newDir;
    STATE.download_dir = newDir;
    showToast("Đã đổi thư mục tải xuống");
  }}
}};

// Khởi tạo giá trị controls từ STATE
document.querySelectorAll("[data-key]").forEach((el) => {{
  const k = el.dataset.key;
  if (!(k in STATE)) return;
  if (el.type === "checkbox") {{
    el.checked = Boolean(STATE[k]);
    el.addEventListener("change", () => {{
      postNative({{ type: "set", key: k, value: el.checked }});
      showToast("Đã áp dụng cài đặt");
    }});
  }} else if (el.type === "number") {{
    el.value = String(STATE[k]);
    el.addEventListener("change", () => {{
      const v = Math.max(0, Math.min(120, parseInt(el.value || "0", 10) || 0));
      el.value = String(v);
      postNative({{ type: "set", key: k, value: v }});
      showToast("Đã lưu thời gian ngủ đông");
    }});
  }} else {{
    el.value = String(STATE[k]);
    el.addEventListener("change", () => {{
      postNative({{ type: "set", key: k, value: el.value.trim() || "pod://newtab" }});
      showToast("Đã lưu cài đặt");
    }});
  }}
}});

// Chuyển mục sidebar
const navBtns = document.querySelectorAll(".nav-btn");
const sections = document.querySelectorAll(".section");
const titleEl = document.getElementById("page-title");
const filterInput = document.getElementById("filter-input");

function selectSection(secId) {{
  filterInput.value = "";
  document.querySelectorAll(".row").forEach((r) => (r.style.display = ""));
  navBtns.forEach((b) => b.classList.toggle("active", b.dataset.sec === secId));
  sections.forEach((s) => {{
    const on = s.id === "sec-" + secId;
    s.classList.toggle("active", on);
    if (on) titleEl.textContent = s.dataset.title || "Cài đặt";
  }});
}}

navBtns.forEach((b) => b.addEventListener("click", () => selectSection(b.dataset.sec)));

// Tìm kiếm nhanh trong toàn bộ mục Cài đặt
filterInput.addEventListener("input", () => {{
  const q = filterInput.value.trim().toLowerCase();
  if (!q) {{
    const activeNav = document.querySelector(".nav-btn.active");
    selectSection(activeNav ? activeNav.dataset.sec : "general");
    return;
  }}
  titleEl.textContent = "Kết quả tìm kiếm";
  sections.forEach((s) => {{
    let any = false;
    s.querySelectorAll(".row").forEach((r) => {{
      const hit = r.textContent.toLowerCase().includes(q);
      r.style.display = hit ? "" : "none";
      if (hit) any = true;
    }});
    s.classList.toggle("active", any);
  }});
}});
</script>
</body>
</html>
"""

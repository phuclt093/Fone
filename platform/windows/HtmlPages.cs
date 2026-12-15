using System;
using System.Collections.Generic;
using System.Net;
using System.Text;
using System.Web.Script.Serialization;

namespace FoneBrowser
{
    /// <summary>
    /// Sinh trang nội bộ fone://newtab và fone://settings đồng bộ 100% với start_page.py & settings_page.py trên Linux.
    /// </summary>
    internal static class HtmlPages
    {
        private const string LogoSvg = @"<svg viewBox=""0 0 128 128"" width=""58"" height=""58"" fill=""none"" aria-hidden=""true"">
  <defs>
    <radialGradient id=""pg"" cx=""38%"" cy=""32%"" r=""68%"">
      <stop offset=""0%"" stop-color=""#86efac""/><stop offset=""28%"" stop-color=""#22c55e""/>
      <stop offset=""68%"" stop-color=""#059669""/><stop offset=""100%"" stop-color=""#022c22""/>
    </radialGradient>
    <linearGradient id=""pcap"" x1=""0%"" y1=""0%"" x2=""100%"" y2=""100%"">
      <stop offset=""0%"" stop-color=""#e2e8f0""/><stop offset=""45%"" stop-color=""#64748b""/><stop offset=""100%"" stop-color=""#1e293b""/>
    </linearGradient>
    <linearGradient id=""pfuse"" x1=""0%"" y1=""100%"" x2=""100%"" y2=""0%"">
      <stop offset=""0%"" stop-color=""#94a3b8""/><stop offset=""65%"" stop-color=""#fde68a""/><stop offset=""100%"" stop-color=""#fff""/>
    </linearGradient>
    <radialGradient id=""pspk"" cx=""50%"" cy=""50%"" r=""50%"">
      <stop offset=""0%"" stop-color=""#fff""/><stop offset=""40%"" stop-color=""#fde047""/><stop offset=""74%"" stop-color=""#38bdf8"" stop-opacity="".65""/><stop offset=""100%"" stop-color=""#38bdf8"" stop-opacity=""0""/>
    </radialGradient>
    <linearGradient id=""pb"" x1=""12%"" y1=""22%"" x2=""92%"" y2=""88%"">
      <stop offset=""0%"" stop-color=""#272c3a""/><stop offset=""32%"" stop-color=""#11131b""/>
      <stop offset=""72%"" stop-color=""#090b10""/><stop offset=""100%"" stop-color=""#1c2333""/>
    </linearGradient>
    <linearGradient id=""pr"" x1=""16%"" y1=""84%"" x2=""96%"" y2=""20%"">
      <stop offset=""0%"" stop-color=""#07080c""/><stop offset=""48%"" stop-color=""#161b28""/>
      <stop offset=""82%"" stop-color=""#283247""/><stop offset=""100%"" stop-color=""#38bdf8""/>
    </linearGradient>
    <linearGradient id=""pt"" x1=""25%"" y1=""92%"" x2=""86%"" y2=""6%"">
      <stop offset=""0%"" stop-color=""#1e293b""/><stop offset=""48%"" stop-color=""#38bdf8""/><stop offset=""100%"" stop-color=""#e0f2fe""/>
    </linearGradient>
    <linearGradient id=""ph"" x1=""14%"" y1=""10%"" x2=""88%"" y2=""78%"">
      <stop offset=""0%"" stop-color=""#31384a""/><stop offset=""32%"" stop-color=""#151822""/>
      <stop offset=""76%"" stop-color=""#0b0d14""/><stop offset=""100%"" stop-color=""#06070a""/>
    </linearGradient>
    <linearGradient id=""pm"" x1=""0%"" y1=""0%"" x2=""100%"" y2=""80%"">
      <stop offset=""0%"" stop-color=""#475569""/><stop offset=""55%"" stop-color=""#262d3d""/><stop offset=""100%"" stop-color=""#131722""/>
    </linearGradient>
    <linearGradient id=""prim"" x1=""10%"" y1=""12%"" x2=""90%"" y2=""92%"">
      <stop offset=""0%"" stop-color=""#94a3b8"" stop-opacity="".55""/><stop offset=""50%"" stop-color=""#38bdf8"" stop-opacity="".4""/><stop offset=""100%"" stop-color=""#4ade80"" stop-opacity="".45""/>
    </linearGradient>
  </defs>
  <g transform=""translate(82 32) rotate(32)"">
    <rect x=""-10"" y=""-7"" width=""20"" height=""11"" rx=""3"" fill=""url(#pcap)"" stroke=""#0f172a"" stroke-width=""1.4""/>
    <rect x=""-12"" y=""-10"" width=""24"" height=""5"" rx=""2.2"" fill=""#cbd5e1"" stroke=""#0f172a"" stroke-width=""1.2""/>
  </g>
  <path d=""M88 23 C91 14, 98 10, 105 12"" stroke=""#0f172a"" stroke-width=""5.2"" stroke-linecap=""round""/>
  <path d=""M88 23 C91 14, 98 10, 105 12"" stroke=""url(#pfuse)"" stroke-width=""3"" stroke-linecap=""round""/>
  <circle cx=""107"" cy=""12"" r=""12"" fill=""url(#pspk)""/>
  <path d=""M107 2 L109.2 8.8 L116.5 6.8 L111.2 11.8 L116.8 16.6 L109.4 15 L107 21.5 L104.6 15 L97.6 16.4 L102.8 11.8 L97.8 6.8 L104.8 8.8 Z"" fill=""#fde047""/>
  <path d=""M107 5.5 L108.4 10 L113 10.5 L109.3 13 L110.8 17.5 L107 14.5 L103.2 17.5 L104.7 13 L101 10.5 L105.6 10 Z"" fill=""#fff""/>
  <circle cx=""96"" cy=""5.5"" r=""1.9"" fill=""#38bdf8""/><circle cx=""119"" cy=""12.5"" r=""1.6"" fill=""#4ade80""/>
  <circle cx=""65"" cy=""67"" r=""41"" fill=""url(#pg)""/>
  <path d=""M46 39 C56 32, 71 32, 81 38"" stroke=""#ecfdf5"" stroke-opacity="".62"" stroke-width=""3.6"" stroke-linecap=""round""/>
  <path d=""M27 25 C14 40, 8 60, 11 80 C16 105, 40 123, 68 121 C94 119, 116 99, 118 72 C120 55, 115 40, 109 29 C107 41, 104 51, 102 59 C102 79, 88 95, 68 97 C47 99, 30 84, 28 64 C27 51, 27 37, 27 25 Z"" fill=""url(#pb)"" stroke=""url(#prim)"" stroke-width=""1.4""/>
  <path d=""M22 92 C38 112, 68 116, 91 104 C109 94, 118 73, 116 53 C115 41, 112 32, 109 26 C101 34, 95 43, 93 51 C100 56, 103 65, 101 75 C98 89, 84 100, 67 101 C48 102, 31 94, 22 92 Z"" fill=""url(#pr)"" opacity="".94""/>
  <path d=""M109 26 C114 33, 117 44, 116 57 C112 50, 106 45, 98 43 C100 36, 104 30, 109 26 Z"" fill=""url(#pt)""/>
  <path d=""M48 27 L59 10 L66 29 Z"" fill=""#0d1018"" stroke=""#475569"" stroke-opacity="".55"" stroke-width=""1""/>
  <path d=""M52.5 26 L58.5 15.5 L62.5 27.5 Z"" fill=""#38bdf8"" opacity="".88""/>
  <path d=""M30 13 L45 25 C54 23, 64 25, 72 30 L84 39.5 C86 41.2, 85.5 44.5, 82.5 45.5 L67 49.5 C58 52, 51 59, 48 69 C44 79, 46 89, 53 95 C34 90, 20 75, 19 56 C18 40, 22 25, 30 13 Z"" fill=""url(#ph)"" stroke=""url(#prim)"" stroke-width=""1.2""/>
  <path d=""M31 15.5 L41 26.5 L33 32 C29.2 26.5, 29.2 20.5, 31 15.5 Z"" fill=""#38bdf8"" opacity="".72""/>
  <path d=""M45 47.5 C55 41.5, 68 39.5, 82.5 42.2 C84.5 42.6, 84.5 44.8, 82 45.6 L66.5 49.6 C58.5 51.6, 51.5 52.2, 45 50.5 Z"" fill=""url(#pm)""/>
  <path d=""M79.5 40.3 L85.2 42.6 L80.5 45.6 Z"" fill=""#020617""/>
  <path d=""M48.5 37.2 C53 33.8, 60.2 35, 64 39.8 C59.2 42.2, 52.5 41.2, 48.5 37.2 Z"" fill=""#020617""/>
  <path d=""M50.2 37.4 C53.8 34.9, 59.2 35.8, 62.2 39.4 C58.6 41.2, 53.2 40.4, 50.2 37.4 Z"" fill=""#38bdf8""/>
  <ellipse cx=""56.8"" cy=""38.2"" rx=""1.25"" ry=""2.2"" transform=""rotate(14 56.8 38.2)"" fill=""#082f49""/>
  <circle cx=""55.1"" cy=""37.2"" r=""1.15"" fill=""#fff""/>
</svg>";

        private static string H(string s) => WebUtility.HtmlEncode(s ?? "");

        public static string RenderNewTabHtml(
            string version,
            FoneConfig config,
            List<BookmarkRecord> bookmarks,
            int hibernatedCount,
            double ramMb)
        {
            var eng = UrlUtils.GetSearchEngine(config.search_engine);
            string engineName = eng.Item1;
            string engineTpl = eng.Item2;
            bool dark = config.dark_mode;

            string bg = dark ? "#13161c" : "#f6faf8";
            string bgGlow = dark
                ? "radial-gradient(720px 320px at 50% -4%, rgba(16, 185, 129, .16), rgba(56, 189, 248, .08) 48%, transparent 74%)"
                : "radial-gradient(720px 320px at 50% -4%, rgba(16, 185, 129, .11), rgba(14, 165, 233, .06) 48%, transparent 74%)";
            string card = dark ? "#1e222b" : "#ffffff";
            string cardHover = dark ? "#272c38" : "#f0f7f4";
            string border = dark ? "#323846" : "#d4e2dc";
            string text = dark ? "#f8fafc" : "#0f172a";
            string muted = dark ? "#94a3b8" : "#5b6b66";
            string inputBg = dark ? "#1e222b" : "#ffffff";
            string accent = dark ? "#10b981" : "#059669";

            var tilesSb = new StringBuilder();
            var quick = config.quick_links ?? FoneConfig.DefaultQuickLinks();
            int tileLimit = Math.Min(6, quick.Count);
            for (int i = 0; i < tileLimit; i++)
            {
                var item = quick[i];
                string url = string.IsNullOrWhiteSpace(item.url) ? "https://www.google.com" : item.url;
                string title = string.IsNullOrWhiteSpace(item.title) ? UrlUtils.DisplayHost(url) : item.title;
                string letter = (title.Length > 0 ? title.Substring(0, 1) : "F").ToUpperInvariant();
                string host = UrlUtils.DisplayHost(url);
                tilesSb.Append("<a class=\"tile\" href=\"").Append(H(url)).Append("\">")
                    .Append("<span class=\"tile-ico\">").Append(H(letter)).Append("</span>")
                    .Append("<span class=\"tile-name\">").Append(H(title)).Append("</span>")
                    .Append("<span class=\"tile-host\">").Append(H(host)).Append("</span>")
                    .Append("</a>");
            }

            string bmSection = "";
            if (bookmarks != null && bookmarks.Count > 0)
            {
                var bmSb = new StringBuilder();
                int bmLimit = Math.Min(8, bookmarks.Count);
                for (int i = 0; i < bmLimit; i++)
                {
                    var b = bookmarks[i];
                    string t = string.IsNullOrWhiteSpace(b.title) ? UrlUtils.DisplayHost(b.url) : b.title;
                    bmSb.Append("<a class=\"bm-chip\" href=\"").Append(H(b.url)).Append("\" title=\"").Append(H(b.url)).Append("\">")
                        .Append(H(t)).Append("</a>");
                }
                bmSection = "<section class=\"bm-box\"><div class=\"sec-title\">Đã đánh dấu</div><div class=\"bm-row\">" + bmSb + "</div></section>";
            }

            string ramLabel = ramMb > 0 ? string.Format("{0:F0} MB", ramMb) : "Tối ưu";
            string adLabel = config.adblock_enabled ? "Bật" : "Tắt";
            string ecoLabel = config.eco_ram_mode ? "Eco RAM" : "Tiêu chuẩn";
            string ramMeta = config.show_ram_badge
                ? "<span><i class=\"dot\"></i>RAM <b>" + H(ramLabel) + "</b></span>"
                : "<span><i class=\"dot\"></i>Nhân <b>WebView2</b></span>";

            var ser = new JavaScriptSerializer();
            string engineTplJs = ser.Serialize(engineTpl);

            return $@"<!doctype html>
<html lang=""vi"">
<head>
<meta charset=""utf-8"">
<title>Tab mới — Pod</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; min-height: 100vh; display: flex; flex-direction: column;
    align-items: center; justify-content: center; padding: 36px 20px;
    background: {bgGlow}, {bg}; color: {text};
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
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
    background: {inputBg}; border: 1.5px solid {border}; border-radius: 16px;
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
  .tile:hover {{ transform: translateY(-2px); border-color: {accent}; background: {cardHover}; }}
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
    background: {card}; font-family: Consolas, ui-monospace, monospace; font-size: 10.5px; color: {text};
  }}
</style>
</head>
<body>
  <div class=""wrap"">
    <div class=""logo-row"">
      {LogoSvg}
      <div class=""brand-wrap"">
        <div class=""brand"">Pod<span class=""ver"">v{H(version)}</span></div>
        <div class=""sub"">Trình duyệt nhẹ, gọn và tập trung</div>
      </div>
    </div>

    <form class=""search-form"" id=""sf"">
      <input id=""q"" type=""text"" placeholder=""Tìm với {H(engineName)} hoặc nhập địa chỉ web..."" autofocus autocomplete=""off"">
      <button type=""submit"">Lướt</button>
    </form>

    <div class=""meta-line"">
      {ramMeta}
      <span>Chặn quảng cáo <b>{adLabel}</b></span>
      <span>Chế độ <b>{ecoLabel}</b></span>
      <span>Ngủ đông <b>{hibernatedCount} tab</b></span>
    </div>

    <div class=""grid"">{tilesSb}</div>
    {bmSection}

    <div class=""tips"">
      <kbd>Ctrl+T</kbd> Tab mới · <kbd>Ctrl+W</kbd> Đóng · <kbd>Ctrl+L</kbd> Địa chỉ · <kbd>Ctrl+Shift+H</kbd> Ngủ đông tab nền
    </div>
  </div>
  <script>
    const tpl = {engineTplJs};
    document.getElementById('sf').addEventListener('submit', (e) => {{
      e.preventDefault();
      const raw = document.getElementById('q').value.trim();
      if (!raw) return;
      if (/^https?:\/\//i.test(raw)) {{ location.href = raw; return; }}
      if (!raw.includes(' ') && (/^[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?(\/.*)?$/i.test(raw) || /^localhost(:\d+)?/i.test(raw))) {{
        location.href = (raw.toLowerCase().startsWith('localhost') ? 'http://' : 'https://') + raw;
        return;
      }}
      location.href = tpl.replace('{{q}}', encodeURIComponent(raw));
    }});
  </script>
</body>
</html>";
        }

        public static string RenderSettingsHtml(
            string version,
            FoneConfig config,
            double ramMb,
            int tabCount,
            int hibernatedCount,
            int bookmarkCount,
            int historyCount)
        {
            bool dark = config.dark_mode;
            var ser = new JavaScriptSerializer();
            string stateJson = ser.Serialize(new
            {
                search_engine = config.search_engine ?? "google",
                homepage = config.homepage ?? "pod://newtab",
                download_dir = config.download_dir ?? "",
                download_ask_where = config.download_ask_where,
                hibernate_minutes = config.hibernate_minutes,
                adblock_enabled = config.adblock_enabled,
                eco_ram_mode = config.eco_ram_mode,
                block_autoplay = config.block_autoplay,
                restore_session = config.restore_session,
                dark_mode = dark,
                show_ram_badge = config.show_ram_badge,
                show_bookmarks_bar = config.show_bookmarks_bar,
                show_sidebar_rail = config.show_sidebar_rail
            }).Replace("</", "<\\/");

            string ramText = ramMb > 0 ? string.Format("{0:F0} MB", ramMb) : "Đang đo…";
            string verEsc = H(version);

            string scheme = dark ? "dark" : "light";
            string bg = dark ? "#1c1b22" : "#f9f9fb";
            string sidebarBg = dark ? "#23222b" : "#f2f2f6";
            string cardBg = dark ? "#2b2a33" : "#ffffff";
            string cardHover = dark ? "#353440" : "#f5f5f9";
            string inputBg = dark ? "#1c1b22" : "#f4f4f8";
            string border = dark ? "#3d3c4a" : "#d8d8e2";
            string text = dark ? "#fbfbfe" : "#15141a";
            string muted = dark ? "#b4b4c4" : "#595868";
            string accent = dark ? "#ff6b4a" : "#e8482c";
            string accentSoft = dark ? "rgba(255, 107, 74, 0.15)" : "rgba(232, 72, 44, 0.11)";
            string switchOff = dark ? "#4e4d5e" : "#c8c8d4";
            string danger = dark ? "#f87171" : "#dc2626";
            string arrowColor = dark ? "%23d6d6e2" : "%2332313c";

            return $@"<!DOCTYPE html>
<html lang=""vi"">
<head>
<meta charset=""utf-8"" />
<meta name=""viewport"" content=""width=device-width, initial-scale=1"" />
<title>Cài đặt — Pod</title>
<style>
  :root {{
    color-scheme: {scheme};
    --bg: {bg};
    --sidebar-bg: {sidebarBg};
    --card-bg: {cardBg};
    --card-hover: {cardHover};
    --input-bg: {inputBg};
    --border: {border};
    --text: {text};
    --muted: {muted};
    --accent: {accent};
    --accent-soft: {accentSoft};
    --switch-off: {switchOff};
    --danger: {danger};
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0; height: 100%;
    background: var(--bg); color: var(--text);
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    font-size: 14px; line-height: 1.5; -webkit-font-smoothing: antialiased;
  }}
  .layout {{ display: flex; min-height: 100vh; }}
  .nav {{
    width: 248px; flex-shrink: 0; background: var(--sidebar-bg);
    border-right: 1px solid var(--border); padding: 28px 16px;
    position: sticky; top: 0; height: 100vh;
    display: flex; flex-direction: column; gap: 4px;
  }}
  .brand {{
    display: flex; align-items: center; gap: 10px;
    padding: 0 10px 18px 10px; margin-bottom: 8px; border-bottom: 1px solid var(--border);
  }}
  .brand-badge {{
    width: 32px; height: 32px; border-radius: 9px;
    background: linear-gradient(135deg, #ff3b5c, #ff6b35); color: #fff;
    font-weight: 800; font-size: 16px; display: flex; align-items: center; justify-content: center; flex-shrink: 0;
  }}
  .brand-title {{ font-weight: 700; font-size: 15px; letter-spacing: -0.01em; }}
  .brand-ver {{ font-size: 11.5px; color: var(--muted); }}
  .nav-btn {{
    display: flex; align-items: center; gap: 11px; width: 100%; padding: 10px 12px;
    border: none; border-radius: 8px; background: transparent; color: var(--text);
    font: inherit; font-weight: 500; text-align: left; cursor: pointer; opacity: 0.84;
  }}
  .nav-btn:hover {{ background: var(--card-hover); opacity: 1; }}
  .nav-btn.active {{ background: var(--accent-soft); color: var(--accent); font-weight: 600; opacity: 1; }}
  .nav-ico {{ width: 18px; height: 18px; flex-shrink: 0; display: inline-flex; align-items: center; justify-content: center; }}
  .nav-footer {{
    margin-top: auto; padding: 12px 10px 0 10px; border-top: 1px solid var(--border);
    font-size: 12px; color: var(--muted);
  }}
  .main {{ flex: 1; padding: 34px 48px 64px 48px; max-width: 860px; }}
  .topbar {{ display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 26px; }}
  .topbar h1 {{ margin: 0; font-size: 24px; font-weight: 700; letter-spacing: -0.02em; }}
  .search-box {{
    width: 260px; padding: 8px 12px; border-radius: 8px; border: 1px solid var(--border);
    background: var(--card-bg); color: var(--text); font: inherit; font-size: 13px; outline: none;
  }}
  .search-box:focus {{ border-color: var(--accent); }}
  .section {{ display: none; }}
  .section.active {{ display: block; }}
  .group-title {{
    font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em;
    color: var(--muted); margin: 22px 0 10px 2px;
  }}
  .group-title:first-child {{ margin-top: 0; }}
  .card {{ background: var(--card-bg); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
  .row {{
    display: flex; align-items: center; justify-content: space-between; gap: 20px;
    padding: 14px 18px; border-bottom: 1px solid var(--border);
  }}
  .row:last-child {{ border-bottom: none; }}
  .row-info {{ flex: 1; min-width: 0; }}
  .row-title {{ font-weight: 600; font-size: 14px; }}
  .row-desc {{ font-size: 12.5px; color: var(--muted); margin-top: 2px; }}
  .switch {{ position: relative; display: inline-block; width: 42px; height: 24px; flex-shrink: 0; }}
  .switch input {{ opacity: 0; width: 0; height: 0; }}
  .slider {{
    position: absolute; cursor: pointer; inset: 0; background: var(--switch-off);
    border-radius: 999px; transition: background-color 140ms ease;
  }}
  .slider:before {{
    content: """"; position: absolute; height: 18px; width: 18px; left: 3px; bottom: 3px;
    background: #ffffff; border-radius: 50%; transition: transform 140ms ease;
  }}
  .switch input:checked + .slider {{ background: var(--accent); }}
  .switch input:checked + .slider:before {{ transform: translateX(18px); }}
  select, .num-input, .text-input {{
    background-color: var(--input-bg); color: var(--text); border: 1px solid var(--border);
    border-radius: 7px; padding: 8px 12px; font: inherit; font-size: 13px; outline: none;
  }}
  select {{
    -webkit-appearance: none; appearance: none; min-width: 170px; padding-right: 34px; cursor: pointer;
    background-image: url(""data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath fill='none' stroke='{arrowColor}' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round' d='M2.5 4.5 6 8l3.5-3.5'/%3E%3C/svg%3E"");
    background-repeat: no-repeat; background-position: right 12px center;
  }}
  select option {{ background-color: var(--card-bg); color: var(--text); }}
  select:focus, .num-input:focus, .text-input:focus {{ border-color: var(--accent); }}
  ::placeholder {{ color: var(--muted); opacity: 0.85; }}
  .num-input {{ width: 82px; text-align: center; }}
  .text-input {{ width: 240px; }}
  .btn {{
    padding: 8px 14px; border-radius: 7px; border: 1px solid var(--border);
    background: var(--input-bg); color: var(--text); font: inherit; font-size: 13px; font-weight: 600; cursor: pointer;
  }}
  .btn:hover {{ background: var(--card-hover); border-color: var(--muted); }}
  .btn-primary {{ background: linear-gradient(135deg, #ff3b5c, #ff6b35); border-color: transparent; color: #fff; }}
  .btn-primary:hover {{ filter: brightness(1.06); border-color: transparent; }}
  .btn-danger {{ color: var(--danger); border-color: rgba(248, 113, 113, 0.35); }}
  .btn-danger:hover {{ background: rgba(248, 113, 113, 0.12); }}
  .stats-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 16px; }}
  .stat-box {{ background: var(--card-bg); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }}
  .stat-val {{ font-size: 20px; font-weight: 700; color: var(--accent); }}
  .stat-lbl {{ font-size: 12px; color: var(--muted); margin-top: 2px; }}
  .kbd {{
    display: inline-block; padding: 2px 7px; border-radius: 5px; border: 1px solid var(--border);
    background: var(--input-bg); font-family: Consolas, monospace; font-size: 12px;
  }}
  .toast {{
    position: fixed; right: 24px; bottom: 24px; padding: 10px 16px; border-radius: 8px;
    background: var(--card-bg); border: 1px solid var(--accent); color: var(--text);
    font-size: 13px; font-weight: 500; box-shadow: 0 10px 28px rgba(0, 0, 0, 0.3);
    opacity: 0; pointer-events: none; transition: opacity 150ms ease;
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
<div class=""layout"">
  <aside class=""nav"">
    <div class=""brand"">
      <div class=""brand-badge"">P</div>
      <div>
        <div class=""brand-title"">Cài đặt Pod</div>
        <div class=""brand-ver"">Phiên bản v{verEsc}</div>
      </div>
    </div>
    <button class=""nav-btn active"" data-sec=""general""><span class=""nav-ico"">⚙</span><span>Chung &amp; Giao diện</span></button>
    <button class=""nav-btn"" data-sec=""search""><span class=""nav-ico"">🔍</span><span>Tìm kiếm &amp; Trang chủ</span></button>
    <button class=""nav-btn"" data-sec=""perf""><span class=""nav-ico"">⚡</span><span>Hiệu năng &amp; RAM</span></button>
    <button class=""nav-btn"" data-sec=""privacy""><span class=""nav-ico"">🛡</span><span>Quyền riêng tư</span></button>
    <button class=""nav-btn"" data-sec=""about""><span class=""nav-ico"">⌨</span><span>Phím tắt &amp; Cập nhật</span></button>
    <div class=""nav-footer"">
      Pod Browser · Nhân Edge WebView2<br />Thay đổi được lưu tự động
    </div>
  </aside>

  <main class=""main"">
    <div class=""topbar"">
      <h1 id=""page-title"">Chung &amp; Giao diện</h1>
      <input id=""filter-input"" class=""search-box"" type=""search"" placeholder=""Tìm trong Cài đặt..."" />
    </div>

    <section id=""sec-general"" class=""section active"" data-title=""Chung &amp; Giao diện"">
      <div class=""group-title"">Khởi động</div>
      <div class=""card"">
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Khôi phục phiên làm việc trước</div>
            <div class=""row-desc"">Tự mở lại các tab đã mở lần trước (tab nền ở trạng thái ngủ đông 0 MB RAM để khởi động tức thì).</div>
          </div>
          <label class=""switch""><input type=""checkbox"" data-key=""restore_session"" /><span class=""slider""></span></label>
        </div>
      </div>

      <div class=""group-title"">Giao diện &amp; Thanh công cụ</div>
      <div class=""card"">
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Chế độ Tối (Graphite Dark)</div>
            <div class=""row-desc"">Tông xám graphite 3 tầng chuẩn Firefox Proton dịu mắt khi làm việc lâu.</div>
          </div>
          <label class=""switch""><input type=""checkbox"" data-key=""dark_mode"" /><span class=""slider""></span></label>
        </div>
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Hiển thị thanh Dấu trang (Bookmarks Bar)</div>
            <div class=""row-desc"">Hiện thanh truy cập nhanh các trang đã đánh dấu dưới thanh địa chỉ (<span class=""kbd"">Ctrl+Shift+B</span>).</div>
          </div>
          <label class=""switch""><input type=""checkbox"" data-key=""show_bookmarks_bar"" /><span class=""slider""></span></label>
        </div>
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Hiển thị thanh Sidebar dọc bên trái</div>
            <div class=""row-desc"">Mở nhanh Dấu trang, Lịch sử, Tải xuống và Cài đặt từ cạnh trái (<span class=""kbd"">Ctrl+Shift+S</span>).</div>
          </div>
          <label class=""switch""><input type=""checkbox"" data-key=""show_sidebar_rail"" /><span class=""slider""></span></label>
        </div>
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Hiển thị chip đo RAM trên dải tab</div>
            <div class=""row-desc"">Tắt mặc định để tối ưu hoàn toàn luồng UI; bật nếu bạn muốn theo dõi RAM trực tiếp.</div>
          </div>
          <label class=""switch""><input type=""checkbox"" data-key=""show_ram_badge"" /><span class=""slider""></span></label>
        </div>
      </div>

      <div class=""group-title"">Tệp &amp; Tải xuống</div>
      <div class=""card"">
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Lưu tệp tải xuống vào thư mục</div>
            <div class=""row-desc"">Đường dẫn mặc định khi tải tệp tự động mà không hỏi lại.</div>
          </div>
          <div style=""display:flex;gap:8px;align-items:center;flex-wrap:wrap;justify-content:flex-end;"">
            <input id=""download-dir-input"" class=""text-input"" type=""text"" data-key=""download_dir"" readonly style=""width:240px;opacity:0.9;"" />
            <button class=""btn"" onclick=""sendAction('choose_download_dir')"">Chọn thư mục…</button>
            <button class=""btn"" onclick=""sendAction('open_download_dir')"">Mở</button>
          </div>
        </div>
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Luôn hỏi nơi lưu trước khi tải xuống</div>
            <div class=""row-desc"">Mở hộp thoại chọn thư mục và đổi tên tệp cho mỗi lần tải (giống Firefox).</div>
          </div>
          <label class=""switch""><input type=""checkbox"" data-key=""download_ask_where"" /><span class=""slider""></span></label>
        </div>
      </div>
    </section>

    <section id=""sec-search"" class=""section"" data-title=""Tìm kiếm &amp; Trang chủ"">
      <div class=""group-title"">Thanh địa chỉ &amp; Tìm kiếm</div>
      <div class=""card"">
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Công cụ tìm kiếm mặc định</div>
            <div class=""row-desc"">Áp dụng khi nhập từ khóa trực tiếp vào thanh địa chỉ hoặc ô tìm kiếm Tab mới.</div>
          </div>
          <select data-key=""search_engine"">
            <option value=""google"">Google</option>
            <option value=""duckduckgo"">DuckDuckGo</option>
            <option value=""bing"">Bing</option>
          </select>
        </div>
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Trang chủ khi mở trình duyệt mới</div>
            <div class=""row-desc"">Mặc định là <code>pod://newtab</code> siêu nhẹ, hoặc nhập URL bất kỳ.</div>
          </div>
          <input class=""text-input"" type=""text"" data-key=""homepage"" placeholder=""pod://newtab"" />
        </div>
      </div>
    </section>

    <section id=""sec-perf"" class=""section"" data-title=""Hiệu năng &amp; RAM"">
      <div class=""stats-grid"">
        <div class=""stat-box"">
          <div class=""stat-val"" id=""stat-ram"">{H(ramText)}</div>
          <div class=""stat-lbl"">RAM toàn trình duyệt</div>
        </div>
        <div class=""stat-box"">
          <div class=""stat-val"">{tabCount} tab</div>
          <div class=""stat-lbl"">Đang ngủ đông: {hibernatedCount} tab</div>
        </div>
        <div class=""stat-box"">
          <div class=""stat-val"">GPU 60fps</div>
          <div class=""stat-lbl"">Tăng tốc phần cứng + WebView2</div>
        </div>
      </div>

      <div class=""group-title"">Tối ưu tốc độ &amp; bộ nhớ</div>
      <div class=""card"">
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Tự ngủ đông tab nền sau (phút)</div>
            <div class=""row-desc"">Giải phóng 100% WebView của tab không dùng sang 0 MB RAM; đặt <code>0</code> để tắt.</div>
          </div>
          <input class=""num-input"" type=""number"" min=""0"" max=""120"" data-key=""hibernate_minutes"" />
        </div>
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Chế độ Eco RAM thông minh</div>
            <div class=""row-desc"">Tự hạ ưu tiên CPU tiến trình nền để vừa nhẹ RAM vừa không làm khựng tab đang mở.</div>
          </div>
          <label class=""switch""><input type=""checkbox"" data-key=""eco_ram_mode"" /><span class=""slider""></span></label>
        </div>
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Chặn video tự phát khi mở tab nền</div>
            <div class=""row-desc"">Giảm tải CPU &amp; băng thông khi mở nhiều tab tin tức, mạng xã hội cùng lúc.</div>
          </div>
          <label class=""switch""><input type=""checkbox"" data-key=""block_autoplay"" /><span class=""slider""></span></label>
        </div>
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Giải phóng RAM &amp; Bộ nhớ đệm ngay</div>
            <div class=""row-desc"">Ngủ đông toàn bộ tab nền hoặc xóa bộ nhớ đệm WebView2 nếu cần làm mới trang web.</div>
          </div>
          <div style=""display:flex;gap:8px;"">
            <button class=""btn"" onclick=""sendAction('hibernate_now')"">Ngủ đông tab nền</button>
            <button class=""btn"" onclick=""sendAction('clear_cache')"">Xóa Cache</button>
          </div>
        </div>
      </div>
    </section>

    <section id=""sec-privacy"" class=""section"" data-title=""Quyền riêng tư"">
      <div class=""group-title"">Bảo vệ &amp; Chặn theo dõi</div>
      <div class=""card"">
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Chặn quảng cáo &amp; tracker gốc (Native Network Filter)</div>
            <div class=""row-desc"">Lọc trực tiếp trên tầng mạng WebView2 trước khi tải — tăng tốc tải trang và giảm RAM đáng kể.</div>
          </div>
          <label class=""switch""><input type=""checkbox"" data-key=""adblock_enabled"" /><span class=""slider""></span></label>
        </div>
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Duyệt web Ẩn danh</div>
            <div class=""row-desc"">Không lưu lịch sử, cookie hay bộ nhớ đệm sau khi đóng cửa sổ (<span class=""kbd"">Ctrl+Shift+N</span>).</div>
          </div>
          <button class=""btn"" onclick=""sendAction('open_private')"">Mở cửa sổ Ẩn danh</button>
        </div>
      </div>

      <div class=""group-title"">Dữ liệu duyệt web</div>
      <div class=""card"">
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Lịch sử duyệt web ({historyCount} mục đã lưu)</div>
            <div class=""row-desc"">Xóa toàn bộ lịch sử truy cập khỏi cơ sở dữ liệu cục bộ (giữ nguyên {bookmarkCount} dấu trang).</div>
          </div>
          <button class=""btn btn-danger"" onclick=""sendAction('clear_history')"">Xóa lịch sử</button>
        </div>
      </div>
    </section>

    <section id=""sec-about"" class=""section"" data-title=""Phím tắt &amp; Cập nhật"">
      <div class=""group-title"">Cập nhật Pod Browser</div>
      <div class=""card"">
        <div class=""row"">
          <div class=""row-info"">
            <div class=""row-title"">Pod Browser phiên bản v{verEsc}</div>
            <div class=""row-desc"">Trình duyệt nguồn mở siêu nhẹ dùng nhân Edge WebView2, tự cập nhật 1 chạm từ GitHub Releases.</div>
          </div>
          <button class=""btn btn-primary"" onclick=""sendAction('check_updates')"">Kiểm tra cập nhật…</button>
        </div>
      </div>

      <div class=""group-title"">Phím tắt chuẩn Firefox</div>
      <div class=""card"">
        <div class=""row""><div class=""row-title"">Mở tab mới / Mở lại tab vừa đóng</div><div><span class=""kbd"">Ctrl+T</span> · <span class=""kbd"">Ctrl+Shift+T</span></div></div>
        <div class=""row""><div class=""row-title"">Đóng tab hiện tại / Chuyển nhanh tab 1–9</div><div><span class=""kbd"">Ctrl+W</span> · <span class=""kbd"">Ctrl+1..9</span></div></div>
        <div class=""row""><div class=""row-title"">Chọn thanh địa chỉ / Tìm trong trang</div><div><span class=""kbd"">Ctrl+L</span> · <span class=""kbd"">Ctrl+F</span></div></div>
        <div class=""row""><div class=""row-title"">Ẩn/Hiện thanh Dấu trang / Sidebar trái</div><div><span class=""kbd"">Ctrl+Shift+B</span> · <span class=""kbd"">Ctrl+Shift+S</span></div></div>
        <div class=""row""><div class=""row-title"">Đánh dấu trang / Mở Lịch sử</div><div><span class=""kbd"">Ctrl+D</span> · <span class=""kbd"">Ctrl+H</span></div></div>
        <div class=""row""><div class=""row-title"">Thu phóng / Đặt lại 100% / Toàn màn hình</div><div><span class=""kbd"">Ctrl+±</span> · <span class=""kbd"">Ctrl+0</span> · <span class=""kbd"">F11</span></div></div>
        <div class=""row""><div class=""row-title"">Ngủ đông toàn bộ tab nền / In trang PDF</div><div><span class=""kbd"">Ctrl+Shift+H</span> · <span class=""kbd"">Ctrl+P</span></div></div>
      </div>
    </section>
  </main>
</div>

<div class=""toast"" id=""toast"">Đã lưu cài đặt</div>

<script>
const STATE = {stateJson};

function postNative(payload) {{
  try {{
    if (window.chrome && window.chrome.webview) {{
      window.chrome.webview.postMessage(JSON.stringify(payload));
    }}
  }} catch (e) {{}}
}}

let toastTimer = null;
function showToast(msg) {{
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 1800);
}}

function sendAction(action) {{
  postNative({{ type: 'action', action }});
  const labels = {{
    hibernate_now: 'Đã ngủ đông các tab nền',
    clear_cache: 'Đã xóa bộ nhớ đệm WebView2',
    clear_history: 'Đã xóa lịch sử duyệt web',
    check_updates: 'Đang kiểm tra phiên bản mới…',
    open_private: 'Đang mở cửa sổ Ẩn danh…',
    open_download_dir: 'Đang mở thư mục tải xuống…'
  }};
  if (labels[action]) showToast(labels[action]);
}}

window.__podUpdateDownloadDir = function(newDir) {{
  const el = document.getElementById('download-dir-input');
  if (el && newDir) {{
    el.value = newDir;
    STATE.download_dir = newDir;
    showToast('Đã đổi thư mục tải xuống');
  }}
}};

document.querySelectorAll('[data-key]').forEach((el) => {{
  const k = el.dataset.key;
  if (!(k in STATE)) return;
  if (el.type === 'checkbox') {{
    el.checked = Boolean(STATE[k]);
    el.addEventListener('change', () => {{
      postNative({{ type: 'set', key: k, value: el.checked }});
      showToast('Đã áp dụng cài đặt');
    }});
  }} else if (el.type === 'number') {{
    el.value = String(STATE[k]);
    el.addEventListener('change', () => {{
      const v = Math.max(0, Math.min(120, parseInt(el.value || '0', 10) || 0));
      el.value = String(v);
      postNative({{ type: 'set', key: k, value: v }});
      showToast('Đã lưu thời gian ngủ đông');
    }});
  }} else {{
    el.value = String(STATE[k]);
    el.addEventListener('change', () => {{
      postNative({{ type: 'set', key: k, value: el.value.trim() || 'pod://newtab' }});
      showToast('Đã lưu cài đặt');
    }});
  }}
}});

const navBtns = document.querySelectorAll('.nav-btn');
const sections = document.querySelectorAll('.section');
const titleEl = document.getElementById('page-title');
const filterInput = document.getElementById('filter-input');

function selectSection(secId) {{
  filterInput.value = '';
  document.querySelectorAll('.row').forEach((r) => (r.style.display = ''));
  navBtns.forEach((b) => b.classList.toggle('active', b.dataset.sec === secId));
  sections.forEach((s) => {{
    const on = s.id === 'sec-' + secId;
    s.classList.toggle('active', on);
    if (on) titleEl.textContent = s.dataset.title || 'Cài đặt';
  }});
}}

navBtns.forEach((b) => b.addEventListener('click', () => selectSection(b.dataset.sec)));

filterInput.addEventListener('input', () => {{
  const q = filterInput.value.trim().toLowerCase();
  if (!q) {{
    const activeNav = document.querySelector('.nav-btn.active');
    selectSection(activeNav ? activeNav.dataset.sec : 'general');
    return;
  }}
  titleEl.textContent = 'Kết quả tìm kiếm';
  sections.forEach((s) => {{
    let any = false;
    s.querySelectorAll('.row').forEach((r) => {{
      const hit = r.textContent.toLowerCase().includes(q);
      r.style.display = hit ? '' : 'none';
      if (hit) any = true;
    }});
    s.classList.toggle('active', any);
  }});
}});
</script>
</body>
</html>";
        }
    }
}

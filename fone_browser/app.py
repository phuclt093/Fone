"""Fone Browser — Trình duyệt web siêu nhẹ, tinh tế & tối ưu RAM (GTK3 + WebKit2GTK 4.1)."""

from __future__ import annotations

import base64
import concurrent.futures
import html as html_lib
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import unquote, urlparse

from .media_tune import configure_linux_media_env

# Áp dụng tối ưu giải mã video phần cứng GPU (VA-API) trước khi nạp WebKit2GTK
configure_linux_media_env()

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("WebKit2", "4.1")

from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango, WebKit2  # noqa: E402

from . import ROOT_DIR, __version__  # noqa: E402
from .adblock import FILTER_IDENTIFIER, build_content_blocker_json  # noqa: E402
from .config import cache_dir, data_dir, format_file_size, load_config, save_config, unique_download_path  # noqa: E402
from .dubbing import (  # noqa: E402
    DEFAULT_DUB_VOICE,
    DUB_VOICES,
    fetch_url_text,
    fetch_youtube_captions,
    prepare_dub_cues,
    synthesize_vietnamese_tts,
    translate_batch_to_vietnamese,
    translate_to_vietnamese,
)
from .dubbing_js import build_dubbing_controller_js  # noqa: E402
from .live_asr import LiveAudioDubber, check_asr_status, install_offline_asr_async  # noqa: E402
from .pip_helper import PIP_TRACKER_JS, compute_pip_geometry  # noqa: E402
from .ram_monitor import lower_child_priorities, measure_browser_memory  # noqa: E402
from .settings_page import render_settings_html  # noqa: E402
from .start_page import render_newtab_html  # noqa: E402
from .storage import BrowserStorage  # noqa: E402
from .updater import DOWNLOAD_PAGE, download_deb, fetch_latest_release, install_deb  # noqa: E402
from .url_utils import (  # noqa: E402
    SEARCH_ENGINES,
    build_omnibox_suggestions,
    display_host,
    is_internal_url,
    normalize_input,
    parse_dropped_url_payload,
)

# Khắc phục triệt để lỗi WebKit2GTK vẽ <select> nền trắng + chữ trắng trên các trang giao diện tối
# chưa khai báo `color-scheme: dark` (vd: LT_ChipmunkT, trang biểu đồ, web quản trị dark theme).
_DARK_FORM_CONTROLS_JS = r"""
(function() {
  if (window.__podDarkFormsInstalled) return;
  window.__podDarkFormsInstalled = true;
  const STYLE_ID = '__pod_dark_forms_css';
  const CHEVRON_SVG = "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'><path fill='none' stroke='%23cbd5e1' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round' d='M1 1l4 4 4-4'/></svg>\")";

  function parseRgb(str) {
    if (!str || str === 'transparent') return null;
    const m = str.match(/rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?/i);
    if (!m) return null;
    const a = m[4] !== undefined ? parseFloat(m[4]) : 1;
    if (a < 0.25) return null;
    return [parseFloat(m[1]), parseFloat(m[2]), parseFloat(m[3])];
  }

  function lum(rgb) {
    return (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255;
  }

  function isDarkPage() {
    const body = document.body;
    const html = document.documentElement;
    const bRgb = body ? parseRgb(getComputedStyle(body).backgroundColor) : null;
    const hRgb = html ? parseRgb(getComputedStyle(html).backgroundColor) : null;
    const rgb = bRgb || hRgb;
    return rgb ? lum(rgb) < 0.36 : false;
  }

  function ensureStyle(on) {
    let st = document.getElementById(STYLE_ID);
    if (!on) {
      if (st) st.remove();
      document.querySelectorAll('select[data-pod-dark-select="1"]').forEach(el => el.removeAttribute('data-pod-dark-select'));
      return;
    }
    if (!st) {
      st = document.createElement('style');
      st.id = STYLE_ID;
      st.textContent = [
        ':root { color-scheme: dark; }',
        'select[data-pod-dark-select="1"] {',
        '  color-scheme: dark !important;',
        '  -webkit-appearance: none !important;',
        '  appearance: none !important;',
        '  background-color: rgba(30, 35, 46, 0.94) !important;',
        '  border: 1px solid rgba(255, 255, 255, 0.16) !important;',
        '  border-radius: 6px !important;',
        '  padding-left: 8px !important;',
        '  padding-right: 26px !important;',
        '  background-image: ' + CHEVRON_SVG + ' !important;',
        '  background-repeat: no-repeat !important;',
        '  background-position: right 8px center !important;',
        '  background-size: 10px 6px !important;',
        '}',
        'select[data-pod-dark-select="1"]:hover {',
        '  background-color: rgba(42, 49, 64, 0.98) !important;',
        '  border-color: rgba(255, 255, 255, 0.28) !important;',
        '}',
        'select[data-pod-dark-select="1"] option, select[data-pod-dark-select="1"] optgroup {',
        '  background-color: #1c212c !important;',
        '  color: #edf2f7 !important;',
        '}',
      ].join('\n');
      (document.head || document.documentElement).appendChild(st);
    }
  }

  function apply() {
    if (!document.documentElement || !document.body) return;
    if (!isDarkPage()) {
      ensureStyle(false);
      return;
    }
    ensureStyle(true);
    document.querySelectorAll('select').forEach(sel => {
      if (sel.getAttribute('data-pod-dark-select') === '1') return;
      const cs = getComputedStyle(sel);
      const app = (cs.appearance || cs.webkitAppearance || '').toLowerCase();
      if (app === 'none') return;
      const fg = parseRgb(cs.color);
      const bg = parseRgb(cs.backgroundColor);
      const fgIsLight = fg ? lum(fg) > 0.45 : true;
      const bgMissingOrLight = !bg || lum(bg) > 0.55;
      if (fgIsLight && bgMissingOrLight) {
        sel.setAttribute('data-pod-dark-select', '1');
      }
    });
  }

  let timer = null;
  function schedule() {
    if (timer) return;
    timer = setTimeout(() => { timer = null; apply(); }, 180);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', apply, { once: true });
  } else {
    apply();
  }
  const obs = new MutationObserver(schedule);
  obs.observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'style', 'data-theme'], childList: true, subtree: true });
})();
"""


def _sym_icon(name: str, size: Gtk.IconSize = Gtk.IconSize.MENU) -> Gtk.Image:
    return Gtk.Image.new_from_icon_name(name, size)


_GLOBE_SVG_TEMPLATE = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="15" height="15" '
    'fill="none" stroke="{color}" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round">'
    '<circle cx="8" cy="8" r="6.1"/>'
    '<ellipse cx="8" cy="8" rx="2.9" ry="6.1"/>'
    '<path d="M2.2 8h11.6M3.1 4.8h9.8M3.1 11.2h9.8"/>'
    '</svg>'
)


def _make_globe_pixbuf(dark: bool) -> Optional[GdkPixbuf.Pixbuf]:
    try:
        color = "#b8b8c6" if dark else "#5b5a68"
        svg = _GLOBE_SVG_TEMPLATE.format(color=color).encode("utf-8")
        loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.write(svg)
        loader.close()
        return loader.get_pixbuf()
    except Exception:
        return None


def _system_total_ram_mb() -> int:
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    return max(1024, kb // 1024)
    except Exception:
        pass
    return 8192


# ---- Hằng số & bộ tách URL cho Kéo-Thả (Drag & Drop) ----
_DND_TAB = 1
_DND_BOOKMARK = 2
_DND_MOZ_URL = 3
_DND_URI_LIST = 4
_DND_TEXT = 5

_TE_TAB = Gtk.TargetEntry.new("application/x-fone-tab", Gtk.TargetFlags.SAME_APP, _DND_TAB)
_TE_BM = Gtk.TargetEntry.new("application/x-fone-bookmark", Gtk.TargetFlags.SAME_APP, _DND_BOOKMARK)
_TE_MOZ = Gtk.TargetEntry.new("text/x-moz-url", 0, _DND_MOZ_URL)
_TE_URI = Gtk.TargetEntry.new("text/uri-list", 0, _DND_URI_LIST)
_TE_UTF8 = Gtk.TargetEntry.new("UTF8_STRING", 0, _DND_TEXT)
_TE_TXT = Gtk.TargetEntry.new("text/plain", 0, _DND_TEXT)

_URL_DRAG_SRC_TARGETS = [_TE_MOZ, _TE_URI, _TE_UTF8, _TE_TXT]
_TAB_DRAG_SRC_TARGETS = [_TE_TAB, _TE_MOZ, _TE_URI, _TE_UTF8, _TE_TXT]
_BM_DRAG_SRC_TARGETS = [_TE_BM, _TE_MOZ, _TE_URI, _TE_UTF8, _TE_TXT]

_BM_DROP_TARGETS = [_TE_BM, _TE_TAB, _TE_MOZ, _TE_URI, _TE_UTF8, _TE_TXT]
_TAB_DROP_TARGETS = [_TE_TAB, _TE_BM, _TE_MOZ, _TE_URI, _TE_UTF8, _TE_TXT]
_URL_DROP_TARGETS = [_TE_BM, _TE_MOZ, _TE_URI, _TE_UTF8, _TE_TXT]


class PodPiPWindow(Gtk.Window):
    """Cửa sổ nổi Hình trong hình (Picture-in-Picture) Always-on-Top cho Pod Browser trên Linux."""

    def __init__(self, tab: "BrowserTab", title: str = "Hình trong hình") -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.tab = tab
        self.set_title(f"{title} — Pod PiP")
        self.set_keep_above(True)
        self.set_resizable(True)
        self.set_decorated(False)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.set_skip_taskbar_hint(False)
        self.get_style_context().add_class("fone-pip-window")
        self.stick()

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(outer)

        # Thanh điều khiển PiP siêu gọn 32px (kéo để di chuyển cửa sổ)
        drag_ev = Gtk.EventBox()
        drag_ev.set_visible_window(True)
        drag_ev.get_style_context().add_class("fone-pip-bar")
        drag_ev.connect("button-press-event", self._on_bar_press)

        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        bar.set_margin_start(8)
        bar.set_margin_end(6)
        bar.set_margin_top(3)
        bar.set_margin_bottom(3)
        drag_ev.add(bar)

        self.title_lbl = Gtk.Label(label=title or "Hình trong hình")
        self.title_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        self.title_lbl.set_xalign(0.0)
        self.title_lbl.set_width_chars(6)
        self.title_lbl.get_style_context().add_class("fone-pip-title")
        bar.pack_start(self.title_lbl, True, True, 0)

        def _mk_btn(lbl: str, tip: str, cb) -> Gtk.Button:
            b = Gtk.Button(label=lbl)
            b.set_relief(Gtk.ReliefStyle.NONE)
            b.set_can_focus(False)
            b.set_tooltip_text(tip)
            b.get_style_context().add_class("fone-pip-btn")
            b.connect("clicked", lambda _w: cb())
            bar.pack_start(b, False, False, 0)
            return b

        self.btn_back10 = _mk_btn("↺", "Tua lùi 10 giây", lambda: self.tab.send_pip_command("seekBack"))
        self.btn_play = _mk_btn("⏸", "Phát / Tạm dừng", lambda: self.tab.send_pip_command("togglePlay"))
        self.btn_fwd10 = _mk_btn("↻", "Tua tới 10 giây", lambda: self.tab.send_pip_command("seekForward"))
        self.btn_mute = _mk_btn("🔊", "Tắt / Bật tiếng", lambda: self.tab.send_pip_command("toggleMute"))
        self.btn_return = _mk_btn("↩", "Đưa video về tab gốc", lambda: self.tab.exit_pip(restore_focus=True))
        self.btn_close = _mk_btn("✕", "Đóng Hình trong hình", lambda: self.tab.exit_pip(restore_focus=False))
        self.btn_close.get_style_context().add_class("fone-pip-close")

        outer.pack_start(drag_ev, False, False, 0)

        self.content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.content_box.get_style_context().add_class("fone-pip-stage")
        outer.pack_start(self.content_box, True, True, 0)

        self.connect("delete-event", self._on_delete_event)
        self.connect("key-press-event", self._on_key_press)

    def _on_bar_press(self, _widget: Gtk.Widget, event: Gdk.EventButton) -> bool:
        if event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS:
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
            return True
        if event.button == 1 and event.type == Gdk.EventType._2BUTTON_PRESS:
            self.tab.exit_pip(restore_focus=True)
            return True
        return False

    def _on_key_press(self, _w: Gtk.Widget, event: Gdk.EventKey) -> bool:
        if event.keyval == Gdk.KEY_Escape:
            self.tab.exit_pip(restore_focus=False)
            return True
        if event.keyval == Gdk.KEY_space:
            self.tab.send_pip_command("togglePlay")
            return True
        return False

    def _on_delete_event(self, _w: Gtk.Widget, _ev) -> bool:
        self.tab.exit_pip(restore_focus=False)
        return True

    def sync_controls(self, paused: bool, muted: bool, title: str = "") -> None:
        self.btn_play.set_label("▶" if paused else "⏸")
        self.btn_mute.set_label("🔇" if muted else "🔊")
        if title:
            self.title_lbl.set_text(title)
            self.set_title(f"{title} — Pod PiP")


class BrowserTab:
    """Một tab trong Fone — hỗ trợ ngủ đông (giải phóng hoàn toàn WebView khỏi RAM) & đánh thức tức thì."""

    _seq = 0

    def __init__(
        self,
        window: "FoneWindow",
        url: str = "pod://newtab",
        title: str = "Tab mới",
        hibernated: bool = False,
        lite_mode: bool = False,
        related_view: Optional[WebKit2.WebView] = None,
        auto_load: bool = True,
    ) -> None:
        BrowserTab._seq += 1
        self.tab_id = f"tab-{BrowserTab._seq}"
        self.window = window
        self.url = url or "pod://newtab"
        self.title = title or display_host(self.url)
        self.hibernated = hibernated
        self.lite_mode = lite_mode
        self.pinned = False
        self.zoom_level = 1.0
        self._tab_width = 210
        self._is_active = False
        self.last_active_at = time.monotonic()
        self.is_loading = False
        self.progress = 0.0
        self._crash_times: List[float] = []
        self._related_view = related_view
        self._auto_load = auto_load

        # Trạng thái Lồng tiếng tiếng Việt (0 token) riêng cho từng tab
        self.dub_enabled = False
        self.dub_status = "Đang tắt"
        self._dub_video_key = ""
        self._dub_live_dubber: Optional[LiveAudioDubber] = None
        self._dub_tts_sem = threading.Semaphore(2)
        self._dub_cues: List[Dict] = []
        self._dub_lang = "auto"
        self._dub_prefetch_gen = 0
        self._dub_playhead_idx = 0
        self._dub_sent_ids: Set[int] = set()
        self._dub_prefetch_evt = threading.Event()

        # Nội dung tab nằm trong Gtk.Stack
        self.container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.webview: Optional[WebKit2.WebView] = None
        self.placeholder: Optional[Gtk.Widget] = None

        # Trạng thái Hình trong hình (Picture-in-Picture)
        self.has_video: bool = False
        self.pip_window: Optional[PodPiPWindow] = None
        self.pip_placeholder: Optional[Gtk.Widget] = None

        # Nút tab kiểu Proton Floating Pill đồng đều chuẩn Firefox (210x32)
        self.tab_widget = Gtk.EventBox()
        self.tab_widget.set_visible_window(True)
        self.tab_widget.set_valign(Gtk.Align.CENTER)
        self.tab_widget.set_size_request(210, 32)
        self.tab_widget.get_style_context().add_class("fone-tab-item")
        self.tab_widget.connect("button-press-event", self._on_tab_press)

        # Kéo thả Tab: sắp xếp lại thứ tự tab hoặc kéo thẳng xuống thanh Dấu trang để ghim bookmark
        self.tab_widget.drag_source_set(
            Gdk.ModifierType.BUTTON1_MASK,
            _TAB_DRAG_SRC_TARGETS,
            Gdk.DragAction.MOVE | Gdk.DragAction.COPY,
        )
        self.tab_widget.connect("drag-data-get", self._on_tab_drag_data_get)
        self.tab_widget.drag_dest_set(
            Gtk.DestDefaults.ALL,
            _TAB_DROP_TARGETS,
            Gdk.DragAction.MOVE | Gdk.DragAction.COPY,
        )
        self.tab_widget.connect("drag-motion", self._on_tab_drag_motion)
        self.tab_widget.connect("drag-leave", self._on_tab_drag_leave)
        self.tab_widget.connect("drag-data-received", self._on_tab_drag_data_received)

        inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        inner.set_margin_start(10)
        inner.set_margin_end(6)
        inner.set_margin_top(2)
        inner.set_margin_bottom(2)
        self.favicon_img = Gtk.Image()
        self.favicon_img.get_style_context().add_class("fone-tab-favicon")

        self.dot_label = Gtk.Label(label="●")
        self.dot_label.get_style_context().add_class("fone-tab-dot")
        self.dot_label.set_no_show_all(True)

        self.tab_label = Gtk.Label()
        self.tab_label.get_style_context().add_class("fone-tab-title")
        self.tab_label.set_ellipsize(Pango.EllipsizeMode.END)
        # Đặt width_chars=1 để nhãn không ép chiều rộng tối thiểu làm phình cửa sổ khi mở nhiều tab
        self.tab_label.set_max_width_chars(1)
        self.tab_label.set_width_chars(1)
        self.tab_label.set_xalign(0.0)

        self.close_btn = Gtk.Button()
        self.close_btn.set_image(_sym_icon("window-close-symbolic", Gtk.IconSize.MENU))
        self.close_btn.set_relief(Gtk.ReliefStyle.NONE)
        self.close_btn.set_can_focus(False)
        self.close_btn.get_style_context().add_class("fone-tab-close")
        self.close_btn.set_tooltip_text("Đóng tab (Ctrl+W)")
        self.close_btn.connect("clicked", lambda _b: self.window.close_tab(self))

        inner.pack_start(self.favicon_img, False, False, 0)
        inner.pack_start(self.dot_label, False, False, 0)
        inner.pack_start(self.tab_label, True, True, 0)
        inner.pack_end(self.close_btn, False, False, 0)
        self.tab_widget.add(inner)
        self._set_default_favicon()
        self.tab_widget.show_all()

        if self.hibernated:
            self._show_hibernated_placeholder()
        else:
            self._create_webview(related_view=self._related_view)
            self._related_view = None
            if self._auto_load:
                self.load_url(self.url)

        self.update_tab_label()
        self.container.show_all()

    def _on_tab_press(self, _widget: Gtk.Widget, event: Gdk.EventButton) -> bool:
        if event.button == 2:
            if not self.pinned:
                self.window.close_tab(self)
            return True
        if event.button == 1:
            self.window.select_tab(self)
            # Trả False để GTK tiếp tục nhận diện thao tác kéo thả (Drag & Drop) trên tab
            return False
        if event.button == 3:
            self.window._show_tab_context_menu(self, event)
            return True
        return False

    def _on_tab_drag_data_get(self, _w, _ctx, selection: Gtk.SelectionData, info: int, _time: int) -> None:
        if info == _DND_TAB:
            selection.set(selection.get_target(), 8, self.tab_id.encode("utf-8"))
        elif info == _DND_MOZ_URL:
            payload = f"{self.url}\n{self.title}".encode("utf-16-le")
            selection.set(selection.get_target(), 8, payload)
        elif info == _DND_URI_LIST:
            selection.set_uris([self.url])
        else:
            selection.set_text(self.url, -1)

    def _on_tab_drag_motion(self, widget: Gtk.Widget, _ctx, _x: int, _y: int, _time: int) -> bool:
        widget.get_style_context().add_class("drop-hover")
        return True

    def _on_tab_drag_leave(self, widget: Gtk.Widget, _ctx, _time: int) -> None:
        widget.get_style_context().remove_class("drop-hover")

    def _on_tab_drag_data_received(
        self, widget: Gtk.Widget, _ctx, _x: int, _y: int, selection: Gtk.SelectionData, info: int, _time: int
    ) -> None:
        widget.get_style_context().remove_class("drop-hover")
        if info == _DND_TAB:
            raw = selection.get_data() or b""
            src_id = raw.decode("utf-8", errors="ignore").strip()
            src_tab = self.window.find_tab_by_id(src_id)
            if src_tab is not None and src_tab is not self:
                self.window.reorder_tab(src_tab, self)
            return
        url, title = self.window._extract_drop_url_title(selection, info)
        if url:
            self.window.open_tab(url, title=title or display_host(url), switch=True)

    def set_pinned(self, pinned: bool) -> None:
        self.pinned = bool(pinned)
        sc = self.tab_widget.get_style_context()
        inner = self.tab_widget.get_child()
        if self.pinned:
            sc.add_class("pinned")
            self.tab_widget.set_size_request(36, 32)
            if inner is not None:
                inner.set_margin_start(9)
                inner.set_margin_end(9)
            self.tab_label.hide()
            self.close_btn.hide()
        else:
            sc.remove_class("pinned")
            self._tab_width = -1
            if inner is not None:
                inner.set_margin_start(10)
                inner.set_margin_end(6)
            self.tab_label.show()
            self.close_btn.show()
            self.set_tab_width(210)
        self.update_tab_label()

    def set_tab_width(self, width: int) -> None:
        """Tự co giãn chiều rộng tab gọn trong khung cửa sổ hiện tại (không bao giờ đẩy phình cửa sổ)."""
        if self.pinned:
            return
        w = max(34, min(215, int(width)))
        if self._tab_width != w:
            self._tab_width = w
            self.tab_widget.set_size_request(w, 32)
            inner = self.tab_widget.get_child()
            if inner is not None:
                inner.set_margin_start(5 if w < 72 else (7 if w < 104 else 10))
                inner.set_margin_end(4 if w < 104 else 6)
        if w < 52:
            self.tab_label.hide()
        else:
            self.tab_label.show()
        show_close = (self._is_active and w >= 58) or (w >= 96)
        if show_close:
            self.close_btn.show()
        else:
            self.close_btn.hide()

    def _create_webview(self, related_view: Optional[WebKit2.WebView] = None) -> WebKit2.WebView:
        if related_view is not None:
            # Dùng new_with_related_view chuẩn WebKit2GTK cho popup / target="_blank" để giữ window.opener và tránh đơ trang
            wv = WebKit2.WebView.new_with_related_view(related_view)
        else:
            ucm = WebKit2.UserContentManager()
            if self.window.adblock_enabled and self.window.content_filter is not None:
                ucm.add_filter(self.window.content_filter)
            try:
                ucm.register_script_message_handler("foneSettings")
                ucm.connect("script-message-received::foneSettings", self._on_settings_message)
            except Exception:
                pass
            try:
                ucm.register_script_message_handler("podDub")
                ucm.connect("script-message-received::podDub", self._on_dub_message)
            except Exception:
                pass
            try:
                ucm.register_script_message_handler("podPip")
                ucm.connect("script-message-received::podPip", self._on_pip_message)
            except Exception:
                pass
            try:
                ucm.add_script(
                    WebKit2.UserScript.new(
                        _DARK_FORM_CONTROLS_JS,
                        WebKit2.UserContentInjectedFrames.ALL_FRAMES,
                        WebKit2.UserScriptInjectionTime.END,
                        None,
                        None,
                    )
                )
            except Exception:
                pass
            try:
                ucm.add_script(
                    WebKit2.UserScript.new(
                        PIP_TRACKER_JS,
                        WebKit2.UserContentInjectedFrames.ALL_FRAMES,
                        WebKit2.UserScriptInjectionTime.END,
                        None,
                        None,
                    )
                )
            except Exception:
                pass

            wv = WebKit2.WebView(
                web_context=self.window.web_context,
                user_content_manager=ucm,
            )
        self._apply_webview_settings(wv)
        wv.set_zoom_level(self.zoom_level)

        wv.connect("load-changed", self._on_load_changed)
        wv.connect("load-failed", self._on_load_failed)
        wv.connect("notify::title", self._on_title_changed)
        wv.connect("notify::uri", self._on_uri_changed)
        wv.connect("notify::favicon", self._on_favicon_changed)
        wv.connect("notify::estimated-load-progress", self._on_progress_changed)
        wv.connect("notify::is-web-process-responsive", self._on_responsiveness_changed)
        wv.connect("web-process-terminated", self._on_web_process_terminated)
        wv.connect("permission-request", self._on_permission_request)
        wv.connect("mouse-target-changed", self._on_mouse_target_changed)
        wv.connect("context-menu", self._on_webview_context_menu)
        wv.connect("create", self._on_create_popup)
        wv.connect("ready-to-show", self._on_ready_to_show)
        wv.connect("close", lambda _v: self.window.close_tab(self))

        self.webview = wv
        self.hibernated = False
        if self.placeholder is not None:
            self.container.remove(self.placeholder)
            self.placeholder.destroy()
            self.placeholder = None

        self.container.pack_start(wv, True, True, 0)
        wv.show()
        return wv

    def _on_settings_message(self, _ucm, js_result) -> None:
        if (self.url or "").strip().lower() not in ("pod://settings", "fone://settings"):
            return
        try:
            val = js_result.get_js_value()
            raw = val.to_string() if val is not None else ""
            payload = json.loads(raw) if raw else None
            if isinstance(payload, dict):
                self.window.handle_settings_message(payload, self)
        except Exception:
            pass

    def _dub_cfg_dict(self, clear_cache: bool = False) -> dict:
        return {
            "enabled": self.dub_enabled,
            "bgVolume": float(self.window.config.get("dub_bg_volume", 0.18)),
            "rate": float(self.window.config.get("dub_rate", 1.05)),
            "showSubtitles": bool(self.window.config.get("dub_show_subtitles", True)),
            "clearAudioCache": bool(clear_cache),
        }

    def _run_dub_js(self, js_code: str) -> None:
        if self.webview is None:
            return
        try:
            self.webview.run_javascript(js_code, None, None, None)
        except Exception:
            pass

    def _set_dub_status(self, status: str) -> None:
        self.dub_status = status
        GLib.idle_add(self.window._refresh_dub_popover_status, self, status)

    def set_dubbing_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        self.dub_enabled = enabled
        if not enabled:
            self._stop_dub_prefetch()
            self._stop_live_asr()
            self._set_dub_status("Đang tắt")
            self._run_dub_js("if(window.__podDub){window.__podDub.configure({enabled:false});}")
        else:
            self._set_dub_status("Đang tìm video trên trang…")
            self.inject_dubbing_controller(clear_cache=False)
        self.window.sync_toolbar(self)

    def inject_dubbing_controller(self, clear_cache: bool = False) -> None:
        if self.webview is None or is_internal_url(self.url):
            return
        js = build_dubbing_controller_js(self._dub_cfg_dict(clear_cache=clear_cache))
        self._run_dub_js(js)

    def push_dub_config(self, clear_cache: bool = False) -> None:
        if not self.dub_enabled or self.webview is None:
            return
        if clear_cache:
            self._dub_sent_ids.clear()
            self._dub_prefetch_evt.set()
        cfg_json = json.dumps(self._dub_cfg_dict(clear_cache=clear_cache), ensure_ascii=False)
        self._run_dub_js(f"if(window.__podDub){{window.__podDub.configure({cfg_json});}}")

    def start_live_asr(self) -> Tuple[bool, str]:
        self._stop_live_asr()
        if not self.dub_enabled:
            self.dub_enabled = True
            self.inject_dubbing_controller()
            self.window.sync_toolbar(self)

        def _on_live_audio(vi_text: str, mp3_bytes: bytes) -> None:
            if not self.dub_enabled or not mp3_bytes:
                return
            b64 = base64.b64encode(mp3_bytes).decode("ascii")
            payload = json.dumps(
                {"text": vi_text, "dataUrl": f"data:audio/mpeg;base64,{b64}", "badge": "Pod AI Nghe trực tiếp (Offline · 0 token)"},
                ensure_ascii=False,
            )
            GLib.idle_add(
                self._run_dub_js,
                f"if(window.__podDub){{window.__podDub.onLiveAudio({payload});}}",
            )

        def _on_live_status(msg: str) -> None:
            self._set_dub_status(msg)

        def _on_ext_speaking(speaking: bool, vi_text: str) -> None:
            if not self.dub_enabled and speaking:
                return
            payload = json.dumps(
                {"speaking": bool(speaking), "text": vi_text, "badge": "Pod AI Nghe trực tiếp (Offline · chống vọng)"},
                ensure_ascii=False,
            )
            GLib.idle_add(
                self._run_dub_js,
                f"if(window.__podDub){{window.__podDub.onExternalSpeak({payload});}}",
            )

        dubber = LiveAudioDubber(
            get_voice=lambda: str(self.window.config.get("dub_voice", DEFAULT_DUB_VOICE)),
            get_rate=lambda: float(self.window.config.get("dub_rate", 1.05)),
            get_custom_tts_url=lambda: str(self.window.config.get("dub_custom_tts_url", "")),
            on_audio=_on_live_audio,
            on_status=_on_live_status,
            on_external_speaking=_on_ext_speaking,
            get_context_hint=lambda: self.title or "",
        )
        ok, msg = dubber.start()
        if ok:
            self._dub_live_dubber = dubber
            self._set_dub_status(msg)
        else:
            self._set_dub_status(msg)
        return ok, msg

    def _stop_live_asr(self) -> None:
        if self._dub_live_dubber is not None:
            try:
                self._dub_live_dubber.stop()
            except Exception:
                pass
            self._dub_live_dubber = None

    def _stop_dub_prefetch(self) -> None:
        self._dub_prefetch_gen += 1
        self._dub_cues = []
        self._dub_sent_ids.clear()
        self._dub_prefetch_evt.set()

    def _start_dub_prefetch(self, cues: List[Dict], video_key: str, lang: str, start_time: float = 0.0) -> None:
        """Khởi động luồng nạp đệm (pre-buffer) trước 16 đoạn hội thoại nối tiếp qua 1 socket ấm để đọc mượt 100%, không khựng."""
        self._dub_prefetch_gen += 1
        gen = self._dub_prefetch_gen
        self._dub_cues = cues
        self._dub_lang = lang or "auto"
        self._dub_sent_ids = set()
        start_idx = next((i for i, c in enumerate(cues) if float(c.get("end", 0.0)) >= start_time), 0)
        self._dub_playhead_idx = start_idx
        self._dub_prefetch_evt.clear()

        def _worker() -> None:
            total = len(cues)
            while self.dub_enabled and self._dub_prefetch_gen == gen and video_key == self._dub_video_key:
                head = max(0, min(total - 1, self._dub_playhead_idx))
                # 1. Dịch trước lô ngữ cảnh 24 câu liên tiếp phía trước playhead
                tr_end = min(total, head + 24)
                untr_indices = [i for i in range(head, tr_end) if not cues[i].get("translated")]
                if untr_indices:
                    batch_src = [cues[i]["text"] for i in untr_indices]
                    try:
                        tr_out = translate_batch_to_vietnamese(batch_src, src_lang=self._dub_lang)
                        for idx, txt in zip(untr_indices, tr_out):
                            cues[idx]["text"] = txt
                            cues[idx]["translated"] = True
                    except Exception:
                        pass

                # 2. Tổng hợp song song 3 luồng & đẩy trước 16 đoạn kế tiếp (~4x nhanh hơn tốc độ phát thật -> 0 khựng!)
                buf_end = min(total, head + 16)
                pending_indices = [
                    i for i in range(head, buf_end)
                    if int(cues[i]["id"]) not in self._dub_sent_ids
                ]
                did_work = False
                if pending_indices:
                    voice_now = str(self.window.config.get("dub_voice", DEFAULT_DUB_VOICE))
                    rate_now = float(self.window.config.get("dub_rate", 1.05))
                    custom_now = str(self.window.config.get("dub_custom_tts_url", ""))

                    def _synth_one(idx: int) -> Tuple[int, str, bytes]:
                        c = cues[idx]
                        txt = c["text"] if c.get("translated") else translate_to_vietnamese(c["text"], src_lang=self._dub_lang)
                        c["text"] = txt
                        c["translated"] = True
                        try:
                            mp3, _prov = synthesize_vietnamese_tts(
                                txt, voice=voice_now, rate=rate_now, custom_tts_url=custom_now
                            )
                        except Exception:
                            mp3 = b""
                        return int(c["id"]), txt, mp3

                    # Chạy từng đợt 3 đoạn song song (ưu tiên các đoạn gần playhead nhất trước)
                    batch_slice = pending_indices[:6]
                    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
                        futs = [pool.submit(_synth_one, idx) for idx in batch_slice]
                        for fut in concurrent.futures.as_completed(futs):
                            if not self.dub_enabled or self._dub_prefetch_gen != gen or video_key != self._dub_video_key:
                                return
                            try:
                                cid, vi_text, mp3_bytes = fut.result()
                            except Exception:
                                continue
                            if mp3_bytes:
                                self._dub_sent_ids.add(cid)
                                data_url = f"data:audio/mpeg;base64,{base64.b64encode(mp3_bytes).decode('ascii')}"
                                payload = json.dumps(
                                    {"id": cid, "text": vi_text, "dataUrl": data_url, "videoKey": video_key},
                                    ensure_ascii=False,
                                )
                                GLib.idle_add(
                                    self._run_dub_js,
                                    f"if(window.__podDub){{window.__podDub.onTtsReady({payload});}}",
                                )
                                buffered_ahead = sum(1 for j in range(head, buf_end) if int(cues[j]["id"]) in self._dub_sent_ids)
                                self._set_dub_status(
                                    f"Đang lồng tiếng mượt (đã nạp trước {buffered_ahead} đoạn · tổng {total} đoạn)"
                                )
                                did_work = True

                if not did_work:
                    self._dub_prefetch_evt.wait(0.8)
                    self._dub_prefetch_evt.clear()

        threading.Thread(target=_worker, name="pod-dub-prefetch", daemon=True).start()

    def stop_dubbing(self) -> None:
        self.dub_enabled = False
        self._stop_dub_prefetch()
        self._stop_live_asr()
        self.dub_status = "Đang tắt"

    def _on_dub_message(self, _ucm, js_result) -> None:
        if not self.dub_enabled:
            return
        try:
            val = js_result.get_js_value()
            raw = val.to_string() if val is not None else ""
            msg = json.loads(raw) if raw else None
        except Exception:
            return
        if not isinstance(msg, dict):
            return

        mtype = msg.get("type", "")
        video_key = str(msg.get("videoKey", ""))
        if video_key:
            self._dub_video_key = video_key

        if mtype == "status":
            detail = str(msg.get("detail", ""))
            if detail:
                self._set_dub_status(detail)
        elif mtype == "fetch_youtube":
            self._stop_live_asr()
            yt_id = str(msg.get("videoId", ""))
            cur_time = float(msg.get("currentTime") or 0.0)
            self._set_dub_status("Đang tải phụ đề chuẩn YouTube (ưu tiên bản tiếng Việt gốc)…")

            def _fetch_yt() -> None:
                try:
                    fmt, raw_txt, lang = fetch_youtube_captions(yt_id)
                except Exception:
                    fmt, raw_txt, lang = "", "", ""
                if not self.dub_enabled or (video_key and video_key != self._dub_video_key):
                    return
                if not fmt or not raw_txt:
                    fb_payload = json.dumps({"videoKey": video_key}, ensure_ascii=False)
                    GLib.idle_add(
                        self._run_dub_js,
                        f"if(window.__podDub){{window.__podDub.onYouTubeFallbackDom({fb_payload});}}",
                    )
                    return
                try:
                    cues, needs_tr = prepare_dub_cues(fmt=fmt, raw=raw_txt, lang=lang, translate_first_n=0)
                except Exception:
                    cues, needs_tr = [], False
                if not self.dub_enabled or (video_key and video_key != self._dub_video_key):
                    return
                if not cues:
                    fb_payload = json.dumps({"videoKey": video_key}, ensure_ascii=False)
                    GLib.idle_add(
                        self._run_dub_js,
                        f"if(window.__podDub){{window.__podDub.onYouTubeFallbackDom({fb_payload});}}",
                    )
                    return

                # Nếu cần dịch sang tiếng Việt -> ưu tiên dịch ngay 45 câu quanh vị trí đang xem (cur_time) theo đoạn ngữ cảnh!
                if needs_tr:
                    start_idx = next((i for i, c in enumerate(cues) if c["end"] >= cur_time), 0)
                    win_end = min(len(cues), start_idx + 45)
                    slice_texts = [cues[i]["text"] for i in range(start_idx, win_end)]
                    translated = translate_batch_to_vietnamese(slice_texts, src_lang=lang or "auto")
                    for offset, tr in enumerate(translated):
                        cues[start_idx + offset]["text"] = tr
                        cues[start_idx + offset]["translated"] = True

                label_src = "phụ đề gốc tiếng Việt" if not needs_tr else f"phụ đề YouTube ({lang} → VI)"
                self._set_dub_status(f"Đã tải {len(cues)} đoạn {label_src} · đang nạp trước âm thanh…")
                payload = json.dumps({"cues": cues, "videoKey": video_key}, ensure_ascii=False)
                GLib.idle_add(
                    self._run_dub_js,
                    f"if(window.__podDub){{window.__podDub.onCuesReady({payload});}}",
                )
                self._start_dub_prefetch(cues, video_key, lang=lang, start_time=cur_time)

            threading.Thread(target=_fetch_yt, name="pod-dub-yt", daemon=True).start()
        elif mtype == "captions":
            self._stop_live_asr()
            fmt = str(msg.get("format", "json3"))
            lang = str(msg.get("lang", "auto"))
            cur_time = float(msg.get("currentTime") or 0.0)
            raw_data = msg.get("raw")
            self._set_dub_status("Đang chuẩn hóa & dịch phụ đề tiếng Việt…")

            def _prep() -> None:
                try:
                    cues, _needs = prepare_dub_cues(fmt=fmt, raw=raw_data, lang=lang, translate_first_n=35)
                except Exception:
                    cues = []
                if not self.dub_enabled or (video_key and video_key != self._dub_video_key):
                    return
                if not cues:
                    self._handle_no_captions(video_key)
                    return
                self._set_dub_status(f"Đã tải {len(cues)} đoạn phụ đề · đang nạp trước âm thanh…")
                payload = json.dumps({"cues": cues, "videoKey": video_key}, ensure_ascii=False)
                GLib.idle_add(
                    self._run_dub_js,
                    f"if(window.__podDub){{window.__podDub.onCuesReady({payload});}}",
                )
                self._start_dub_prefetch(cues, video_key, lang=lang, start_time=cur_time)

            threading.Thread(target=_prep, name="pod-dub-prep", daemon=True).start()
        elif mtype == "fetch_track_url":
            track_url = str(msg.get("trackUrl", ""))
            referer = str(msg.get("referer", ""))
            lang = str(msg.get("lang", "auto"))
            cur_time = float(msg.get("currentTime") or 0.0)

            def _fetch_vtt() -> None:
                try:
                    vtt_text = fetch_url_text(track_url, referer=referer)
                    cues, _needs = prepare_dub_cues(fmt="vtt", raw=vtt_text, lang=lang, translate_first_n=35)
                except Exception:
                    cues = []
                if not self.dub_enabled or (video_key and video_key != self._dub_video_key):
                    return
                if not cues:
                    self._handle_no_captions(video_key)
                    return
                self._set_dub_status(f"Đã tải {len(cues)} đoạn phụ đề · đang nạp trước âm thanh…")
                payload = json.dumps({"cues": cues, "videoKey": video_key}, ensure_ascii=False)
                GLib.idle_add(
                    self._run_dub_js,
                    f"if(window.__podDub){{window.__podDub.onCuesReady({payload});}}",
                )
                self._start_dub_prefetch(cues, video_key, lang=lang, start_time=cur_time)

            threading.Thread(target=_fetch_vtt, name="pod-dub-vtt", daemon=True).start()
        elif mtype == "progress":
            idx = int(msg.get("cueIndex") or 0)
            if idx != self._dub_playhead_idx:
                self._dub_playhead_idx = max(0, idx)
                self._dub_prefetch_evt.set()
        elif mtype == "seek":
            t_sec = float(msg.get("currentTime") or 0.0)
            if self._dub_cues:
                new_idx = next((i for i, c in enumerate(self._dub_cues) if float(c.get("end", 0.0)) >= t_sec), 0)
                self._dub_playhead_idx = new_idx
                # Bỏ đánh dấu đã gửi cho vùng mới nếu client đã dọn cache cũ
                for j in range(new_idx, min(len(self._dub_cues), new_idx + 16)):
                    self._dub_sent_ids.discard(int(self._dub_cues[j]["id"]))
                self._dub_prefetch_evt.set()
        elif mtype == "no_captions":
            self._handle_no_captions(video_key)
        elif mtype == "live_caption":
            raw_text = str(msg.get("text", "")).strip()
            if not raw_text:
                return

            def _synth_live() -> None:
                with self._dub_tts_sem:
                    if not self.dub_enabled or (video_key and video_key != self._dub_video_key):
                        return
                    vi_text = translate_to_vietnamese(raw_text)
                    if not vi_text:
                        return
                    try:
                        mp3_bytes, _prov = synthesize_vietnamese_tts(
                            vi_text,
                            voice=str(self.window.config.get("dub_voice", DEFAULT_DUB_VOICE)),
                            rate=float(self.window.config.get("dub_rate", 1.05)),
                            custom_tts_url=str(self.window.config.get("dub_custom_tts_url", "")),
                        )
                    except Exception:
                        mp3_bytes = b""
                    if not mp3_bytes or not self.dub_enabled or (video_key and video_key != self._dub_video_key):
                        return
                    b64 = base64.b64encode(mp3_bytes).decode("ascii")
                    payload = json.dumps(
                        {"text": vi_text, "dataUrl": f"data:audio/mpeg;base64,{b64}", "badge": "Pod Lồng tiếng VI"},
                        ensure_ascii=False,
                    )
                    GLib.idle_add(
                        self._run_dub_js,
                        f"if(window.__podDub){{window.__podDub.onLiveAudio({payload});}}",
                    )

            threading.Thread(target=_synth_live, name="pod-dub-livecap", daemon=True).start()
        elif mtype == "tts_req":
            # Nếu luồng nạp trước đang chạy -> đánh thức ngay thay vì mở thêm nhiều socket cạnh tranh
            if self._dub_cues:
                cue_id = int(msg.get("id") or 0)
                if cue_id not in self._dub_sent_ids:
                    idx = next((i for i, c in enumerate(self._dub_cues) if int(c["id"]) == cue_id), -1)
                    if idx >= 0 and idx < self._dub_playhead_idx:
                        self._dub_playhead_idx = idx
                    self._dub_prefetch_evt.set()
                return
            cue_id = msg.get("id")
            text = str(msg.get("text", ""))
            already_tr = bool(msg.get("translated", True))

            def _synth() -> None:
                with self._dub_tts_sem:
                    if not self.dub_enabled or (video_key and video_key != self._dub_video_key):
                        return
                    vi_text = text if already_tr else translate_to_vietnamese(text)
                    try:
                        mp3_bytes, _prov = synthesize_vietnamese_tts(
                            vi_text,
                            voice=str(self.window.config.get("dub_voice", DEFAULT_DUB_VOICE)),
                            rate=float(self.window.config.get("dub_rate", 1.05)),
                            custom_tts_url=str(self.window.config.get("dub_custom_tts_url", "")),
                        )
                    except Exception:
                        mp3_bytes = b""
                    if not self.dub_enabled or (video_key and video_key != self._dub_video_key):
                        return
                    data_url = (
                        f"data:audio/mpeg;base64,{base64.b64encode(mp3_bytes).decode('ascii')}"
                        if mp3_bytes
                        else ""
                    )
                    payload = json.dumps(
                        {"id": cue_id, "text": vi_text, "dataUrl": data_url, "videoKey": video_key},
                        ensure_ascii=False,
                    )
                    GLib.idle_add(
                        self._run_dub_js,
                        f"if(window.__podDub){{window.__podDub.onTtsReady({payload});}}",
                    )

            threading.Thread(target=_synth, name="pod-dub-tts", daemon=True).start()

    def _handle_no_captions(self, video_key: str) -> None:
        if not self.dub_enabled or (video_key and video_key != self._dub_video_key):
            return
        if not bool(self.window.config.get("dub_auto_live_asr", True)):
            self._set_dub_status("Video không có phụ đề (bật AI Nghe trực tiếp trong menu 🎙)")
            return
        st = check_asr_status()
        if st["ready"]:
            self.start_live_asr()
        else:
            self._set_dub_status("Video không có phụ đề · Bấm 🎙 để cài AI Nghe Offline (0 token)")

    def _set_default_favicon(self) -> None:
        low = (self.url or "").strip().lower()
        if low in ("pod://settings", "fone://settings"):
            self.favicon_img.set_from_icon_name("preferences-system-symbolic", Gtk.IconSize.MENU)
        elif is_internal_url(low) and self.window.fone_mini_pixbuf is not None:
            self.favicon_img.set_from_pixbuf(self.window.fone_mini_pixbuf)
        else:
            gp = self.window.get_globe_pixbuf()
            if gp is not None:
                self.favicon_img.set_from_pixbuf(gp)
            else:
                self.favicon_img.set_from_icon_name("web-browser-symbolic", Gtk.IconSize.MENU)

    def _on_favicon_changed(self, wv: WebKit2.WebView, _pspec) -> None:
        if is_internal_url(self.url):
            self._set_default_favicon()
            return
        surf = wv.get_favicon()
        if surf is None:
            self._set_default_favicon()
            return
        try:
            w = surf.get_width()
            h = surf.get_height()
            if w > 0 and h > 0:
                pb = Gdk.pixbuf_get_from_surface(surf, 0, 0, w, h)
                if pb is not None:
                    scaled = pb.scale_simple(16, 16, GdkPixbuf.InterpType.BILINEAR)
                    if scaled is not None:
                        self.favicon_img.set_from_pixbuf(scaled)
                        return
        except Exception:
            pass
        self._set_default_favicon()

    def _apply_webview_settings(self, wv: WebKit2.WebView) -> None:
        cfg = self.window.config
        eco = bool(cfg.get("eco_ram_mode", True))
        s = wv.get_settings()
        s.set_enable_smooth_scrolling(True)
        s.set_enable_developer_extras(True)
        # Giữ page cache cho tab đang mở để Back/Forward và chuyển trang tức thì;
        # việc tiết kiệm RAM đã được xử lý triệt để bằng tự ngủ đông tab nền (0 MB WebView)
        s.set_enable_page_cache(True)
        if hasattr(s, "set_enable_2d_canvas_acceleration"):
            s.set_enable_2d_canvas_acceleration(True)
        elif hasattr(s, "set_enable_accelerated_2d_canvas"):
            s.set_enable_accelerated_2d_canvas(True)
        if hasattr(s, "set_enable_webgl"):
            s.set_enable_webgl(True)
        if hasattr(s, "set_enable_write_console_messages_to_stdout"):
            s.set_enable_write_console_messages_to_stdout(False)
        s.set_media_playback_requires_user_gesture(bool(cfg.get("block_autoplay", True)))
        s.set_auto_load_images(not self.lite_mode)
        s.set_enable_javascript(True)
        if hasattr(s, "set_enable_mediasource"):
            s.set_enable_mediasource(True)
        if hasattr(s, "set_enable_encrypted_media"):
            s.set_enable_encrypted_media(True)
        # Đặt font hiện đại không chân sắc nét (tránh WebKit rơi về DejaVu Serif gây vỡ chữ)
        s.set_default_font_family("Noto Sans")
        s.set_sans_serif_font_family("Noto Sans")
        s.set_serif_font_family("Liberation Serif")
        s.set_monospace_font_family("Noto Mono")
        s.set_default_font_size(16)
        s.set_default_monospace_font_size(13)
        s.set_minimum_font_size(11)
        # Luôn bật GPU compositing để cuộn trang, gõ chữ và video 60fps mượt mà, nhạy thao tác
        if hasattr(s, "set_hardware_acceleration_policy"):
            s.set_hardware_acceleration_policy(WebKit2.HardwareAccelerationPolicy.ALWAYS)
        s.set_user_agent_with_application_details("Pod", __version__)

    def apply_runtime_settings(self) -> None:
        if self.webview is None:
            return
        self._apply_webview_settings(self.webview)
        ucm = self.webview.get_user_content_manager()
        ucm.remove_all_filters()
        if self.window.adblock_enabled and self.window.content_filter is not None:
            ucm.add_filter(self.window.content_filter)

    def _show_hibernated_placeholder(self) -> None:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_valign(Gtk.Align.CENTER)
        box.set_halign(Gtk.Align.CENTER)
        box.get_style_context().add_class("fone-hibernated-box")
        lbl = Gtk.Label(label=f"Tab đang ngủ đông để tiết kiệm RAM\n{self.url}")
        lbl.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        lbl.set_max_width_chars(72)
        lbl.set_justify(Gtk.Justification.CENTER)
        box.pack_start(lbl, False, False, 0)
        box.show_all()
        self.placeholder = box
        self.container.pack_start(box, True, True, 0)

    def hibernate(self) -> bool:
        if self.hibernated or self.webview is None or self.pip_window is not None:
            return False
        if self.window.current_tab() is self:
            return False
        self.stop_dubbing()
        self.webview.stop_loading()
        self.container.remove(self.webview)
        self.webview.destroy()
        self.webview = None
        self.hibernated = True
        self.is_loading = False
        self.progress = 0.0
        self._show_hibernated_placeholder()
        self.update_tab_label()
        return True

    def wake(self) -> None:
        self.last_active_at = time.monotonic()
        if not self.hibernated and self.webview is not None:
            return
        self._create_webview()
        self.load_url(self.url)
        self.update_tab_label()

    def load_url(self, raw_url: str) -> None:
        self.url = raw_url or "pod://newtab"
        self.has_video = False
        if self.pip_window is not None and is_internal_url(self.url):
            self.exit_pip(restore_focus=False)
        self.last_active_at = time.monotonic()
        if self.hibernated or self.webview is None:
            self._create_webview()
        assert self.webview is not None
        if is_internal_url(self.url):
            low = self.url.strip().lower()
            if low in ("pod://settings", "fone://settings"):
                self.url = "pod://settings"
                self.title = "Cài đặt"
                self._set_default_favicon()
                self.webview.load_html(self.window.build_settings_html(), "pod://settings")
            else:
                self.url = "pod://newtab"
                self.title = "Tab mới"
                self._set_default_favicon()
                self.webview.load_html(self.window.build_newtab_html(), "pod://newtab")
            self.update_tab_label()
            self.window.sync_toolbar(self)
            return
        self._set_default_favicon()
        self.webview.load_uri(self.url)
        self.update_tab_label()
        self.window.sync_toolbar(self)

    def toggle_lite_mode(self) -> bool:
        self.lite_mode = not self.lite_mode
        if self.webview is not None:
            self._apply_webview_settings(self.webview)
            if not is_internal_url(self.url):
                self.webview.reload()
        self.update_tab_label()
        return self.lite_mode

    def set_active_style(self, active: bool) -> None:
        self._is_active = bool(active)
        sc = self.tab_widget.get_style_context()
        if active:
            sc.add_class("active")
        else:
            sc.remove_class("active")
        if not self.pinned:
            if (self._is_active and self._tab_width >= 58) or self._tab_width >= 96:
                self.close_btn.show()
            else:
                self.close_btn.hide()

    def update_tab_label(self) -> None:
        base_title = self.title or display_host(self.url)
        text = f"📺 {base_title}" if self.pip_window is not None else base_title
        self.tab_label.set_text(text)
        if self.pip_window is not None:
            state_hint = " (Hình trong hình)"
        elif self.hibernated:
            state_hint = " (Ngủ đông)"
        elif self.lite_mode:
            state_hint = " (Siêu nhẹ)"
        else:
            state_hint = ""
        self.tab_widget.set_tooltip_text(f"{base_title}{state_hint}\n{self.url}")
        sc = self.tab_widget.get_style_context()
        if self.hibernated:
            sc.add_class("hibernated")
        else:
            sc.remove_class("hibernated")
        if self.lite_mode and not self.hibernated:
            self.dot_label.show()
        else:
            self.dot_label.hide()

    def _on_load_changed(self, wv: WebKit2.WebView, event: WebKit2.LoadEvent) -> None:
        if event == WebKit2.LoadEvent.STARTED:
            self.is_loading = True
        elif event == WebKit2.LoadEvent.COMMITTED:
            uri = wv.get_uri() or self.url
            if uri and not is_internal_url(uri):
                self.url = uri
                if not self.window.is_private:
                    self.window.storage.record_visit(uri, wv.get_title() or display_host(uri))
                    self.window._completions_dirty = True
        elif event == WebKit2.LoadEvent.FINISHED:
            self.is_loading = False
            self.progress = 1.0
            uri = wv.get_uri() or self.url
            if uri and not is_internal_url(uri):
                self.url = uri
                title = wv.get_title() or display_host(uri)
                self.title = title
                if not self.window.is_private:
                    self.window.storage.record_visit(uri, title)
                    self.window._completions_dirty = True
                if self.dub_enabled:
                    GLib.timeout_add(450, lambda: (self.inject_dubbing_controller(), False)[1])
            self.update_tab_label()
        self.window.sync_toolbar(self)

    def _on_title_changed(self, wv: WebKit2.WebView, _pspec) -> None:
        t = wv.get_title()
        if t:
            self.title = t
            self.update_tab_label()
            if self.window.current_tab() is self:
                self.window.update_window_title()

    def _on_uri_changed(self, wv: WebKit2.WebView, _pspec) -> None:
        uri = wv.get_uri()
        if uri and not uri.startswith("about:blank"):
            self.url = uri
            self.window.sync_toolbar(self)

    def _on_progress_changed(self, wv: WebKit2.WebView, _pspec) -> None:
        self.progress = wv.get_estimated_load_progress()
        if self.window.current_tab() is self:
            self.window.update_progress(self.progress, self.is_loading)

    def _on_mouse_target_changed(
        self, _wv: WebKit2.WebView, hit: WebKit2.HitTestResult, _mods: int
    ) -> None:
        if self.window.current_tab() is not self:
            return
        if hit.context_is_link():
            link_uri = hit.get_link_uri() or ""
            self.window.show_floating_hint(link_uri, auto_hide_ms=0)
            self.window.prefetch_link_dns(link_uri)
        else:
            self.window.hide_floating_hint()

    def _on_pip_message(self, _ucm, js_result) -> None:
        try:
            val = js_result.get_js_value()
            raw = val.to_string() if val is not None else ""
            msg = json.loads(raw) if raw else None
        except Exception:
            return
        if not isinstance(msg, dict):
            return
        mtype = msg.get("type")
        if mtype == "presence":
            self.has_video = bool(msg.get("hasVideo"))
        elif mtype == "entered":
            if msg.get("ok"):
                self._enter_pip_window(
                    video_w=int(msg.get("width") or 16),
                    video_h=int(msg.get("height") or 9),
                    paused=bool(msg.get("paused")),
                    muted=bool(msg.get("muted")),
                    title=str(msg.get("title") or self.title or "Hình trong hình"),
                )
            else:
                self.window.show_floating_hint("Không tìm thấy video đang phát trên trang này để bật Hình trong hình.")
        elif mtype == "state" and self.pip_window is not None:
            self.pip_window.sync_controls(
                paused=bool(msg.get("paused")),
                muted=bool(msg.get("muted")),
                title=str(msg.get("title") or self.title or ""),
            )

    def toggle_pip(self) -> None:
        if self.pip_window is not None:
            self.exit_pip(restore_focus=True)
            return
        if self.hibernated or self.webview is None or is_internal_url(self.url):
            self.window.show_floating_hint("Không có video nào trên tab này để mở Hình trong hình.")
            return
        try:
            self.webview.run_javascript(
                "window.__podPipEnter && window.__podPipEnter();",
                None,
                None,
                None,
            )
        except Exception:
            pass

    def send_pip_command(self, cmd: str) -> None:
        if self.webview is None:
            return
        try:
            self.webview.run_javascript(
                f"window.__podPipCmd && window.__podPipCmd({json.dumps(cmd)});",
                None,
                None,
                None,
            )
        except Exception:
            pass

    def _enter_pip_window(
        self,
        video_w: int = 16,
        video_h: int = 9,
        paused: bool = False,
        muted: bool = False,
        title: str = "",
    ) -> None:
        if self.webview is None or self.pip_window is not None:
            return
        # Đảm bảo chỉ có 1 cửa sổ PiP đang hoạt động cùng lúc trong cửa sổ trình duyệt
        for other in list(self.window.tabs):
            if other is not self and other.pip_window is not None:
                other.exit_pip(restore_focus=False)

        wv = self.webview
        if wv.get_parent() is self.container:
            self.container.remove(wv)

        # Tạo màn hình thay thế trong tab gốc
        ph = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        ph.set_valign(Gtk.Align.CENTER)
        ph.set_halign(Gtk.Align.CENTER)
        ph.get_style_context().add_class("fone-hibernated-box")
        lbl_ic = Gtk.Label(label="📺")
        lbl_ic.set_markup("<span size='xx-large'>📺</span>")
        lbl_t = Gtk.Label()
        lbl_t.set_markup("<b>Video đang phát ở chế độ Hình trong hình (Picture-in-Picture)</b>")
        lbl_s = Gtk.Label(label="Bạn có thể chuyển sang tab khác hoặc ứng dụng khác mà video vẫn luôn nổi trên màn hình.")
        lbl_s.set_line_wrap(True)
        btn_back = Gtk.Button(label="↩ Đưa video về tab này")
        btn_back.get_style_context().add_class("fone-pop-primary")
        btn_back.set_halign(Gtk.Align.CENTER)
        btn_back.connect("clicked", lambda _b: self.exit_pip(restore_focus=True))
        ph.pack_start(lbl_ic, False, False, 0)
        ph.pack_start(lbl_t, False, False, 0)
        ph.pack_start(lbl_s, False, False, 0)
        ph.pack_start(btn_back, False, False, 6)
        ph.show_all()
        self.pip_placeholder = ph
        self.container.pack_start(ph, True, True, 0)

        # Tính vị trí góc dưới phải màn hình hiện tại
        sw, sh = 1920, 1080
        try:
            disp = self.window.get_display()
            gdk_win = self.window.get_window()
            mon = disp.get_monitor_at_window(gdk_win) if (disp and gdk_win) else None
            if mon is not None:
                geo = mon.get_geometry()
                sw, sh = geo.width, geo.height
        except Exception:
            pass
        w, h, x, y = compute_pip_geometry(video_w, video_h, screen_w=sw, screen_h=sh)

        pip = PodPiPWindow(self, title=title or self.title)
        pip.set_default_size(w, h)
        pip.resize(w, h)
        pip.move(x, y)
        pip.content_box.pack_start(wv, True, True, 0)
        pip.sync_controls(paused=paused, muted=muted, title=title or self.title)
        pip.show_all()
        pip.present()
        self.pip_window = pip
        self.update_tab_label()
        self.window.show_floating_hint("Đã bật Hình trong hình (PiP) — nhấn ↩ hoặc Esc để quay về tab.", 3200)

    def exit_pip(self, restore_focus: bool = False) -> None:
        pip = self.pip_window
        if pip is None:
            return
        self.pip_window = None
        wv = self.webview
        if wv is not None:
            try:
                wv.run_javascript("window.__podPipExit && window.__podPipExit();", None, None, None)
            except Exception:
                pass
            if wv.get_parent() is pip.content_box:
                pip.content_box.remove(wv)
        if self.pip_placeholder is not None:
            if self.pip_placeholder.get_parent() is self.container:
                self.container.remove(self.pip_placeholder)
            self.pip_placeholder.destroy()
            self.pip_placeholder = None
        if wv is not None and wv.get_parent() is None:
            self.container.pack_start(wv, True, True, 0)
            wv.show()
        try:
            pip.destroy()
        except Exception:
            pass
        self.update_tab_label()
        if restore_focus and self in self.window.tabs:
            self.window.select_tab(self)
            self.window.present()

    def _on_webview_context_menu(
        self,
        wv: WebKit2.WebView,
        menu: WebKit2.ContextMenu,
        _event: Gdk.Event,
        hit: WebKit2.HitTestResult,
    ) -> bool:
        """Menu chuột phải tiếng Việt đầy đủ chuẩn Firefox trên trang web (liên kết, ảnh, văn bản, vùng trống)."""
        menu.remove_all()
        action_seq = [0]

        def make_custom_item(label: str, cb) -> WebKit2.ContextMenuItem:
            action_seq[0] += 1
            act = Gio.SimpleAction.new(f"fone-ctx-{action_seq[0]}", None)
            act.connect("activate", lambda _a, _p: cb())
            return WebKit2.ContextMenuItem.new_from_gaction(act, label, None)

        def make_stock(stock_act: WebKit2.ContextMenuAction, label: str) -> WebKit2.ContextMenuItem:
            return WebKit2.ContextMenuItem.new_from_stock_action_with_label(stock_act, label)

        has_specific = False

        # 0. Nếu đang mở Hình trong hình (PiP), ưu tiên hiện nút quay về tab ngay đầu menu
        if self.pip_window is not None:
            has_specific = True
            menu.append(make_custom_item("↩ Đưa video về tab (Tắt Hình trong hình)", lambda: self.exit_pip(restore_focus=True)))
            menu.append(make_custom_item("⏯ Phát / Tạm dừng video", lambda: self.send_pip_command("togglePlay")))
            menu.append(make_custom_item("🔇 Tắt / Bật tiếng video", lambda: self.send_pip_command("toggleMute")))

        # 1. Liên kết
        if hit.context_is_link():
            link_uri = hit.get_link_uri() or ""
            if link_uri:
                has_specific = True
                menu.append(make_custom_item("Mở liên kết trong tab mới", lambda u=link_uri: self.window.open_tab(u, switch=True)))
                menu.append(make_custom_item("Mở liên kết ở cửa sổ Ẩn danh", lambda u=link_uri: self.window.app_ref.open_new_window([u], is_private=True)))
                menu.append(make_custom_item("Lưu liên kết vào dấu trang", lambda u=link_uri: self.window.add_bookmark_direct(u, display_host(u))))
                menu.append(make_custom_item("Sao chép địa chỉ liên kết", lambda u=link_uri: self.window.copy_to_clipboard(u, "Đã sao chép liên kết.")))
                menu.append(make_stock(WebKit2.ContextMenuAction.DOWNLOAD_LINK_TO_DISK, "Tải liên kết về máy…"))

        # 2. Hình ảnh
        if hit.context_is_image():
            img_uri = hit.get_image_uri() or ""
            if img_uri:
                if has_specific:
                    menu.append(WebKit2.ContextMenuItem.new_separator())
                has_specific = True
                menu.append(make_custom_item("Mở ảnh trong tab mới", lambda u=img_uri: self.window.open_tab(u, switch=True)))
                menu.append(make_stock(WebKit2.ContextMenuAction.COPY_IMAGE_TO_CLIPBOARD, "Sao chép hình ảnh"))
                menu.append(make_custom_item("Sao chép địa chỉ hình ảnh", lambda u=img_uri: self.window.copy_to_clipboard(u, "Đã sao chép địa chỉ ảnh.")))
                menu.append(make_stock(WebKit2.ContextMenuAction.DOWNLOAD_IMAGE_TO_DISK, "Lưu hình ảnh về máy…"))

        # 3. Ô nhập liệu (Editable)
        if hit.context_is_editable():
            if has_specific:
                menu.append(WebKit2.ContextMenuItem.new_separator())
            has_specific = True
            menu.append(make_stock(WebKit2.ContextMenuAction.CUT, "Cắt"))
            menu.append(make_stock(WebKit2.ContextMenuAction.COPY, "Sao chép"))
            menu.append(make_stock(WebKit2.ContextMenuAction.PASTE, "Dán"))
            menu.append(make_stock(WebKit2.ContextMenuAction.PASTE_AS_PLAIN_TEXT, "Dán văn bản thuần"))
            menu.append(make_stock(WebKit2.ContextMenuAction.SELECT_ALL, "Chọn tất cả"))

        # 4. Văn bản đang bôi đen (Selection)
        elif hit.context_is_selection():
            if has_specific:
                menu.append(WebKit2.ContextMenuItem.new_separator())
            has_specific = True
            menu.append(make_stock(WebKit2.ContextMenuAction.COPY, "Sao chép"))
            eng_name = SEARCH_ENGINES.get(self.window.config.get("search_engine", "google"), ("Google", ""))[0]
            menu.append(
                make_custom_item(
                    f"Tìm kiếm văn bản đã chọn bằng {eng_name}",
                    lambda view=wv: self.window._search_selected_text(view),
                )
            )

        # 5. Video / Audio (hoặc vùng overlay trên trang có video như YouTube/Facebook/TikTok)
        if hit.context_is_media():
            if has_specific:
                menu.append(WebKit2.ContextMenuItem.new_separator())
            has_specific = True
            if self.pip_window is None:
                menu.append(make_custom_item("📺 Hình trong hình (Picture-in-Picture)", self.toggle_pip))
            menu.append(make_stock(WebKit2.ContextMenuAction.TOGGLE_MEDIA_CONTROLS, "Hiện / Ẩn thanh điều khiển"))
            menu.append(make_stock(WebKit2.ContextMenuAction.MEDIA_MUTE, "Tắt / Bật tiếng"))
            menu.append(make_stock(WebKit2.ContextMenuAction.ENTER_VIDEO_FULLSCREEN, "Toàn màn hình video"))
        elif self.has_video and self.pip_window is None and not is_internal_url(self.url):
            if has_specific:
                menu.append(WebKit2.ContextMenuItem.new_separator())
            menu.append(make_custom_item("📺 Hình trong hình (Picture-in-Picture)", self.toggle_pip))
            if not has_specific:
                menu.append(WebKit2.ContextMenuItem.new_separator())

        # 6. Menu trang tổng quát (khi chuột phải vùng trống của trang)
        if not has_specific:
            if wv.can_go_back():
                menu.append(make_stock(WebKit2.ContextMenuAction.GO_BACK, "Quay lại"))
            if wv.can_go_forward():
                menu.append(make_stock(WebKit2.ContextMenuAction.GO_FORWARD, "Đi tiếp"))
            menu.append(make_stock(WebKit2.ContextMenuAction.RELOAD, "Tải lại trang"))
            menu.append(WebKit2.ContextMenuItem.new_separator())
            if not is_internal_url(self.url):
                bm_lbl = "Bỏ đánh dấu trang này" if self.url in self.window._bookmark_urls else "Đánh dấu trang này (Ctrl+D)"
                menu.append(make_custom_item(bm_lbl, self.window._toggle_bookmark))
                menu.append(make_custom_item("Sao chép địa chỉ trang", lambda u=self.url: self.window.copy_to_clipboard(u, "Đã sao chép địa chỉ trang.")))
            menu.append(make_custom_item("In / Xuất PDF… (Ctrl+P)", self.window._print_current_page))
            menu.append(make_stock(WebKit2.ContextMenuAction.SELECT_ALL, "Chọn tất cả"))

        # 7. Luôn có Kiểm tra phần tử ở cuối
        menu.append(WebKit2.ContextMenuItem.new_separator())
        menu.append(make_stock(WebKit2.ContextMenuAction.INSPECT_ELEMENT, "Kiểm tra phần tử (Inspect)"))
        return False

    def _on_ready_to_show(self, _wv: WebKit2.WebView) -> None:
        if self in self.window.tabs:
            self.window.select_tab(self)

    def _on_permission_request(self, _wv: WebKit2.WebView, request) -> bool:
        # Từ chối sạch popup thông báo spam (tránh trang web treo chờ promise), vẫn cho phép toàn màn hình/media bình thường
        if hasattr(WebKit2, "NotificationPermissionRequest") and isinstance(request, WebKit2.NotificationPermissionRequest):
            request.deny()
            return True
        return False

    def _on_responsiveness_changed(self, wv: WebKit2.WebView, _pspec) -> None:
        try:
            responsive = wv.get_is_web_process_responsive()
        except Exception:
            return
        if not responsive and self.window.current_tab() is self:
            self.window.show_floating_hint("Trang đang phản hồi chậm — nhấn F5 hoặc tải lại nếu bị đơ.", 4200)

    def _on_load_failed(self, _wv: WebKit2.WebView, _event, failing_uri: str, error) -> bool:
        # Bỏ qua lỗi hủy tải do chuyển trang nhanh hoặc chính sách tải về
        msg = str(error or "")
        if "cancelled" in msg.lower() or "frame load interrupted" in msg.lower():
            return False
        self.is_loading = False
        self.progress = 0.0
        self.window.sync_toolbar(self)
        return False

    def _on_web_process_terminated(self, _wv: WebKit2.WebView, reason) -> None:
        """Tự động khôi phục khi WebKitWebProcess bị dừng hoặc tràn bộ nhớ — không để tab đơ trắng vĩnh viễn."""
        now = time.monotonic()
        self._crash_times = [t for t in self._crash_times if now - t < 15.0]
        self._crash_times.append(now)
        self.is_loading = False
        self.progress = 0.0

        if len(self._crash_times) == 1 and not is_internal_url(self.url) and self.url:
            if self.window.current_tab() is self:
                self.window.show_floating_hint("Tiến trình trang web vừa khởi động lại — đang tự tải lại…", 3000)

            def _auto_reload() -> bool:
                if self in self.window.tabs and self.webview is not None and not self.hibernated:
                    self.webview.reload()
                return False

            GLib.timeout_add(200, _auto_reload)
            return

        # Nếu trang tiếp tục gặp sự cố -> hiển thị trang khôi phục gọn gàng kèm nút Tải lại
        if self.webview is not None:
            safe_url = html_lib.escape(self.url or "", quote=True)
            reason_txt = "vượt ngưỡng bộ nhớ" if "MEMORY" in str(reason).upper() else "gặp lỗi tiến trình dựng trang"
            dark = bool(self.window.config.get("dark_mode", True))
            bg = "#13161c" if dark else "#f6faf8"
            card = "#1e222b" if dark else "#ffffff"
            fg = "#f8fafc" if dark else "#0f172a"
            muted = "#94a3b8" if dark else "#475569"
            err_html = f"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>Trang vừa tạm dừng — Pod</title>
<style>body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:{bg};color:{fg};font-family:system-ui,sans-serif;padding:24px}}
.box{{max-width:460px;background:{card};border-radius:16px;padding:28px;border:1px solid rgba(148,163,184,.25);text-align:center}}
h2{{margin:0 0 10px;font-size:19px}}p{{margin:0 0 18px;color:{muted};font-size:14px;line-height:1.55}}
a.btn{{display:inline-block;padding:10px 20px;border-radius:999px;background:#059669;color:#fff;text-decoration:none;font-weight:600;font-size:14px}}</style></head>
<body><div class="box"><h2>Trang web tạm thời bị dừng</h2>
<p>Tab này vừa {reason_txt}. Bạn có thể bấm nút bên dưới để mở lại ngay.</p>
<a class="btn" href="{safe_url}">Tải lại trang</a></div></body></html>"""
            self.webview.load_html(err_html, self.url or "pod://newtab")

    def _on_create_popup(self, wv: WebKit2.WebView, nav_action: WebKit2.NavigationAction):
        req = nav_action.get_request()
        target_uri = (req.get_uri() if req else "") or ""
        # Chuẩn WebKit2GTK: dùng related_view và auto_load=False để WebKit tự điều hướng popup, tránh treo/đơ trang!
        new_tab = self.window.open_tab(
            target_uri or "pod://newtab",
            title=display_host(target_uri) if target_uri else "Đang mở…",
            switch=True,
            related_view=wv,
            auto_load=False,
        )
        return new_tab.webview


class FoneWindow(Gtk.ApplicationWindow):
    """Cửa sổ chính Fone Browser — dải tab phía trên, omnibox tinh gọn phía dưới, không rác."""

    def __init__(
        self,
        app: "FoneApplication",
        initial_urls: Optional[List[str]] = None,
        is_private: bool = False,
    ) -> None:
        super().__init__(application=app, title="Pod")
        self.app_ref = app
        self.is_private = is_private
        self.config = app.config
        self.storage = app.storage
        self.adblock_enabled = bool(self.config.get("adblock_enabled", True))
        self.content_filter: Optional[WebKit2.UserContentFilter] = None
        self.tabs: List[BrowserTab] = []
        self._active_tab: Optional[BrowserTab] = None
        self.closed_tabs: List[Dict[str, str]] = []
        self.downloads: List[Dict] = []
        self._dl_popover_widgets: Optional[Dict] = None
        if not self.is_private:
            for rec in self.storage.list_downloads(30):
                self.downloads.append({
                    "id": rec.get("id", 0),
                    "name": rec.get("name", ""),
                    "path": rec.get("path", ""),
                    "url": rec.get("url", ""),
                    "total_bytes": int(rec.get("total_bytes") or 0),
                    "received_bytes": int(rec.get("total_bytes") or 0),
                    "progress": 1.0 if rec.get("status") == "done" else 0.0,
                    "done": rec.get("status") == "done",
                    "failed": rec.get("status") == "failed",
                    "cancelled": rec.get("status") == "cancelled",
                    "_dl": None,
                })
        self.last_ram_mb: float = 0.0
        self._ram_measuring = False
        self._hint_timer_id = 0
        self._is_fullscreen = False
        self._bookmark_urls = {b["url"] for b in self.storage.list_bookmarks(500)}
        self._last_reload_loading: Optional[bool] = None
        self._last_bm_state: Optional[bool] = None
        self._last_sec_mode: Optional[str] = None
        self._last_url_text: Optional[str] = None
        self._last_can_back: Optional[bool] = None
        self._last_can_fwd: Optional[bool] = None
        self._last_zoom_pct: Optional[int] = None
        self._last_dub_state: Optional[bool] = None
        self._dub_popover_status_label: Optional[Gtk.Label] = None
        self._dub_popover_tab: Optional[BrowserTab] = None
        self._asr_installing = False
        self._last_alloc_width = 0
        self._completions_dirty = True
        self._prefetched_hosts: Set[str] = set()
        self._globe_dark_pb = _make_globe_pixbuf(True)
        self._globe_light_pb = _make_globe_pixbuf(False)
        self._sidebar_panel_mode: Optional[str] = None

        display = self.get_display()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        width, height = 1280, 820
        if monitor:
            area = monitor.get_workarea()
            width = min(width, int(area.width * 0.95))
            height = min(height, int(area.height * 0.95))
        self.set_default_size(width, height)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.get_style_context().add_class("fone-window")
        if self.is_private:
            self.get_style_context().add_class("fone-private")
        dark_on = bool(self.config.get("dark_mode", True))
        if dark_on:
            self.get_style_context().add_class("fone-dark")
        try:
            gtk_settings = Gtk.Settings.get_default()
            if gtk_settings is not None:
                gtk_settings.set_property("gtk-application-prefer-dark-theme", dark_on)
        except Exception:
            pass

        icon_path = ROOT_DIR / "assets" / "fone-icon.svg"
        self.fone_mini_pixbuf: Optional[GdkPixbuf.Pixbuf] = None
        if icon_path.is_file():
            try:
                self.set_icon_from_file(str(icon_path))
                self.fone_mini_pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(icon_path), 15, 15, True)
            except Exception:
                pass

        self.web_context = self._create_web_context()
        self._init_content_blocker()

        self._build_ui()
        self.connect("key-press-event", self._on_key_press)
        self.connect("delete-event", self._on_window_close)

        if initial_urls:
            for idx, u in enumerate(initial_urls):
                self.open_tab(normalize_input(u, self.config.get("search_engine", "google")), switch=(idx == 0))
        elif not self.is_private and self.config.get("restore_session", True):
            saved = self.storage.load_session()
            if saved:
                active_idx = next((i for i, s in enumerate(saved) if s.get("active")), 0)
                for idx, s in enumerate(saved):
                    self.open_tab(
                        s["url"],
                        title=s.get("title") or display_host(s["url"]),
                        switch=(idx == active_idx),
                        hibernated=(idx != active_idx),
                    )
            else:
                self.open_tab(self.config.get("homepage", "pod://newtab"), switch=True)
        else:
            self.open_tab("pod://newtab", switch=True)

        self._ram_timer_id = GLib.timeout_add(5000, self._tick_ram_monitor)
        self._hib_timer_id = GLib.timeout_add_seconds(30, self._tick_auto_hibernate)
        if self.config.get("show_ram_badge", False):
            GLib.idle_add(self._tick_ram_monitor)

    def _create_web_context(self) -> WebKit2.WebContext:
        if self.is_private:
            ctx = WebKit2.WebContext.new_ephemeral()
        else:
            mgr = WebKit2.WebsiteDataManager(
                base_data_directory=str(data_dir() / "webkit-data"),
                base_cache_directory=str(cache_dir() / "webkit-cache"),
            )
            # Chỉ đặt MemoryPressureSettings nhẹ cho máy ít RAM (< 8 GB);
            # máy >= 8 GB đã có tính năng tự ngủ đông tab nền (0 MB WebView) nên không siết GC trên tab đang xem video/web nặng
            if self.config.get("eco_ram_mode", True) and hasattr(WebKit2, "MemoryPressureSettings"):
                try:
                    total_mb = _system_total_ram_mb()
                    if total_mb < 8192:
                        limit_mb = max(1024, total_mb // 3)
                        mps = WebKit2.MemoryPressureSettings.new()
                        mps.set_memory_limit(limit_mb)
                        mps.set_poll_interval(60.0)
                        mps.set_strict_threshold(0.95)
                        mps.set_conservative_threshold(0.85)
                        mps.set_kill_threshold(0.0)
                        mgr.set_memory_pressure_settings(mps)
                except Exception:
                    pass

            ctx = WebKit2.WebContext.new_with_website_data_manager(mgr)
            ctx.set_favicon_database_directory(str(cache_dir() / "favicons"))
            cm = ctx.get_cookie_manager()
            cm.set_persistent_storage(
                str(data_dir() / "cookies.sqlite"),
                WebKit2.CookiePersistentStorage.SQLITE,
            )

        # Luôn dùng WEB_BROWSER cache model để giữ HTTP/JS/CSS cache giúp lướt & tải trang cực nhanh
        ctx.set_cache_model(WebKit2.CacheModel.WEB_BROWSER)

        ctx.connect("download-started", self._on_download_started)
        return ctx

    def _init_content_blocker(self) -> None:
        store_dir = cache_dir() / "content-filters"
        store_dir.mkdir(parents=True, exist_ok=True)
        self._filter_store = WebKit2.UserContentFilterStore.new(str(store_dir))

        def apply_filter(flt) -> None:
            self.content_filter = flt
            for tab in self.tabs:
                tab.apply_runtime_settings()

        def on_saved(store: WebKit2.UserContentFilterStore, res: Gio.AsyncResult) -> None:
            try:
                apply_filter(store.save_finish(res))
            except Exception as exc:
                sys.stderr.write(f"[Fone] Không thể nạp bộ lọc quảng cáo: {exc}\n")

        def on_loaded(store: WebKit2.UserContentFilterStore, res: Gio.AsyncResult) -> None:
            try:
                apply_filter(store.load_finish(res))
                return
            except Exception:
                pass
            raw = GLib.Bytes.new(build_content_blocker_json())
            self._filter_store.save(FILTER_IDENTIFIER, raw, None, on_saved)

        # Nạp ngay bộ lọc đã biên dịch sẵn trên đĩa (~1ms) thay vì biên dịch lại JSON mỗi lần mở Fone
        self._filter_store.load(FILTER_IDENTIFIER, None, on_loaded)

    def get_globe_pixbuf(self) -> Optional[GdkPixbuf.Pixbuf]:
        return self._globe_dark_pb if self.config.get("dark_mode", True) else self._globe_light_pb

    def prefetch_link_dns(self, uri: str) -> None:
        if not uri or not uri.startswith(("http://", "https://")):
            return
        try:
            host = (urlparse(uri).hostname or "").lower()
        except Exception:
            return
        if not host or host in self._prefetched_hosts:
            return
        if len(self._prefetched_hosts) > 256:
            self._prefetched_hosts.clear()
        self._prefetched_hosts.add(host)
        try:
            self.web_context.prefetch_dns(host)
        except Exception:
            pass

    def _build_ui(self) -> None:
        # ---- 1. CSD HEADERBAR: Dải tab tự co giãn gọn trong khung cửa sổ (KHÔNG scroll, KHÔNG đẩy tràn màn hình) ----
        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_has_subtitle(False)
        header.get_style_context().add_class("fone-headerbar")

        # PolicyType.EXTERNAL: ẩn hoàn toàn scrollbar & giữ min-width=0 để mở bao nhiêu tab cũng không đẩy phình cửa sổ
        self.tab_clip = Gtk.ScrolledWindow()
        self.tab_clip.get_style_context().add_class("fone-tab-scroll")
        self.tab_clip.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.NEVER)
        self.tab_clip.set_propagate_natural_width(False)
        self.tab_clip.set_propagate_natural_height(True)
        self.tab_clip.set_hexpand(True)
        self.tab_clip.set_valign(Gtk.Align.CENTER)

        self.tabs_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.tabs_box.set_valign(Gtk.Align.CENTER)
        self.tabs_box.set_halign(Gtk.Align.START)
        self.btn_add_tab = Gtk.Button()
        self.btn_add_tab.set_image(_sym_icon("list-add-symbolic", Gtk.IconSize.MENU))
        self.btn_add_tab.set_relief(Gtk.ReliefStyle.NONE)
        self.btn_add_tab.set_can_focus(False)
        self.btn_add_tab.set_valign(Gtk.Align.CENTER)
        self.btn_add_tab.get_style_context().add_class("fone-add-tab-btn")
        self.btn_add_tab.set_tooltip_text("Mở tab mới (Ctrl+T) · Thả liên kết vào đây để mở tab mới")
        self.btn_add_tab.connect("clicked", lambda _b: (self.open_tab("pod://newtab", switch=True), self.url_entry.grab_focus()))
        self.btn_add_tab.drag_dest_set(Gtk.DestDefaults.ALL, _URL_DROP_TARGETS, Gdk.DragAction.COPY | Gdk.DragAction.LINK)
        self.btn_add_tab.connect("drag-data-received", self._on_newtab_drop_received)
        self.tabs_box.pack_start(self.btn_add_tab, False, False, 0)

        self.tab_clip.add(self.tabs_box)
        self.tab_clip.drag_dest_set(Gtk.DestDefaults.ALL, _URL_DROP_TARGETS, Gdk.DragAction.COPY | Gdk.DragAction.LINK)
        self.tab_clip.connect("drag-data-received", self._on_newtab_drop_received)
        self.tab_clip.connect("size-allocate", self._on_window_size_allocate)
        header.set_custom_title(self.tab_clip)

        self.btn_ram = Gtk.Button(label="… MB")
        self.btn_ram.set_relief(Gtk.ReliefStyle.NONE)
        self.btn_ram.set_can_focus(False)
        self.btn_ram.set_valign(Gtk.Align.CENTER)
        self.btn_ram.set_no_show_all(True)
        self.btn_ram.get_style_context().add_class("fone-ram-chip")
        self.btn_ram.set_tooltip_text("RAM thực tế của Pod · Bấm để ngủ đông ngay mọi tab nền (Ctrl+Shift+H)")
        self.btn_ram.connect("clicked", lambda _b: self.hibernate_background_tabs(notify=True))
        header.pack_end(self.btn_ram)

        self.set_titlebar(header)
        header.show_all()
        self._sync_ram_badge_visibility()

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(root)

        # ---- 2. KHỐI CHROME LIỀN MẠCH (Toolbar + Bookmarks Bar trên cùng nền #2B2A33 chuẩn Firefox) ----
        chrome_top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        chrome_top.get_style_context().add_class("fone-chrome-top")
        root.pack_start(chrome_top, False, False, 0)

        tb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=3)
        tb.get_style_context().add_class("fone-toolbar")
        chrome_top.pack_start(tb, False, False, 0)

        self.btn_sidebar = self._make_sym_btn(
            "sidebar-show-symbolic",
            "Bật / Tắt thanh bên trái (Ctrl+Shift+S)",
            lambda _b: self._set_show_sidebar_rail(not bool(self.config.get("show_sidebar_rail", True))),
        )
        self.btn_back = self._make_sym_btn("go-previous-symbolic", "Quay lại (Alt+←)", lambda _b: self._go_back())
        self.btn_fwd = self._make_sym_btn("go-next-symbolic", "Đi tiếp (Alt+→)", lambda _b: self._go_forward())
        self.btn_reload = self._make_sym_btn("view-refresh-symbolic", "Tải lại / Dừng (Ctrl+R)", lambda _b: self._reload_or_stop())

        tb.pack_start(self.btn_sidebar, False, False, 0)
        tb.pack_start(self.btn_back, False, False, 0)
        tb.pack_start(self.btn_fwd, False, False, 0)
        tb.pack_start(self.btn_reload, False, False, 0)

        # Omnibox thụt nhẹ chuẩn Firefox: [🛡 Shield] [🔒 HTTPS] [URL] [Zoom%] [★ Star]
        self.omnibox_wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=3)
        self.omnibox_wrap.get_style_context().add_class("fone-omnibox")

        self.btn_shield = Gtk.Button()
        self.btn_shield.set_image(_sym_icon("security-high-symbolic", Gtk.IconSize.MENU))
        self.btn_shield.set_relief(Gtk.ReliefStyle.NONE)
        self.btn_shield.set_can_focus(False)
        self.btn_shield.set_valign(Gtk.Align.CENTER)
        self.btn_shield.get_style_context().add_class("fone-omni-inline-btn")
        self.btn_shield.set_tooltip_text("Bảo vệ & Tối ưu RAM Pod")
        self.btn_shield.connect("clicked", self._show_shield_popover)
        self.omnibox_wrap.pack_start(self.btn_shield, False, False, 0)

        # Bọc ổ khóa/icon đầu thanh địa chỉ trong EventBox có thể Kéo thả xuống thanh Dấu trang!
        self.url_drag_handle = Gtk.EventBox()
        self.url_drag_handle.set_visible_window(False)
        self.url_drag_handle.set_valign(Gtk.Align.CENTER)
        self.sec_icon = _sym_icon("system-search-symbolic", Gtk.IconSize.MENU)
        self.sec_icon.get_style_context().add_class("fone-omni-icon")
        self.url_drag_handle.add(self.sec_icon)
        self.url_drag_handle.drag_source_set(
            Gdk.ModifierType.BUTTON1_MASK,
            _URL_DRAG_SRC_TARGETS,
            Gdk.DragAction.COPY | Gdk.DragAction.LINK,
        )
        self.url_drag_handle.connect("drag-data-get", self._on_url_drag_data_get)
        self.url_drag_handle.set_tooltip_text("Kéo biểu tượng này xuống thanh Dấu trang để tạo bookmark nhanh")
        self.omnibox_wrap.pack_start(self.url_drag_handle, False, False, 0)

        self.url_entry = Gtk.Entry()
        self.url_entry.set_width_chars(1)
        self.url_entry.set_has_frame(False)
        self.url_entry.get_style_context().add_class("fone-omni-entry")
        self.url_entry.set_placeholder_text("Tìm kiếm hoặc nhập địa chỉ web...")
        self.url_entry.connect("activate", self._on_url_activate)
        self.url_entry.connect("changed", self._on_url_changed)
        self.url_entry.connect("key-press-event", self._on_url_key_press)
        self.url_entry.connect("focus-in-event", self._on_url_focus_in)
        self.url_entry.connect("focus-out-event", self._on_url_focus_out)
        self.url_entry.connect("populate-popup", self._on_url_entry_populate_popup)

        # Cho phép thả liên kết/URL trực tiếp vào Omnibox để mở ngay trên tab hiện tại
        self.omnibox_wrap.drag_dest_set(Gtk.DestDefaults.ALL, _URL_DROP_TARGETS, Gdk.DragAction.COPY | Gdk.DragAction.LINK)
        self.omnibox_wrap.connect("drag-motion", lambda w, *_a: (w.get_style_context().add_class("drop-hover"), True)[1])
        self.omnibox_wrap.connect("drag-leave", lambda w, *_a: w.get_style_context().remove_class("drop-hover"))
        self.omnibox_wrap.connect("drag-data-received", self._on_omnibox_drop_received)

        # Popover gợi ý thanh địa chỉ chuẩn Firefox (không bỏ sót URL như Gtk.EntryCompletion mặc định)
        self._suppress_url_suggest = False
        self._omni_items: List[Dict] = []
        self._omni_rows: List[Gtk.EventBox] = []
        self._omni_sel_idx = -1
        self.url_popover = Gtk.Popover.new(self.omnibox_wrap)
        self.url_popover.set_modal(False)
        self.url_popover.set_position(Gtk.PositionType.BOTTOM)
        self.url_popover.set_transitions_enabled(False)
        self.url_popover.set_constrain_to(Gtk.PopoverConstraint.NONE)
        self.url_suggest_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.url_suggest_box.set_border_width(6)
        self.url_popover.add(self.url_suggest_box)

        self.omnibox_wrap.pack_start(self.url_entry, True, True, 0)

        # Chỉ báo Thu phóng chuẩn Firefox (chỉ hiện khi != 100%, bấm để đặt lại 100%)
        self.btn_zoom_pill = Gtk.Button(label="100%")
        self.btn_zoom_pill.set_relief(Gtk.ReliefStyle.NONE)
        self.btn_zoom_pill.set_can_focus(False)
        self.btn_zoom_pill.set_valign(Gtk.Align.CENTER)
        self.btn_zoom_pill.set_no_show_all(True)
        self.btn_zoom_pill.get_style_context().add_class("fone-zoom-pill")
        self.btn_zoom_pill.set_tooltip_text("Đặt lại thu phóng về 100% (Ctrl+0)")
        self.btn_zoom_pill.connect("clicked", lambda _b: self._reset_zoom())

        self.btn_bookmark = Gtk.Button()
        self.btn_bookmark.set_image(_sym_icon("non-starred-symbolic", Gtk.IconSize.MENU))
        self.btn_bookmark.set_relief(Gtk.ReliefStyle.NONE)
        self.btn_bookmark.set_can_focus(False)
        self.btn_bookmark.set_valign(Gtk.Align.CENTER)
        self.btn_bookmark.get_style_context().add_class("fone-omni-inline-btn")
        self.btn_bookmark.set_tooltip_text("Đánh dấu trang (Ctrl+D)")
        self.btn_bookmark.connect("clicked", lambda _b: self._toggle_bookmark())
        self.omnibox_wrap.pack_end(self.btn_bookmark, False, False, 0)
        self.omnibox_wrap.pack_end(self.btn_zoom_pill, False, False, 0)

        tb.pack_start(self.omnibox_wrap, True, True, 8)

        self.btn_dub = self._make_sym_btn(
            "audio-input-microphone-symbolic",
            "Lồng tiếng tiếng Việt (0 token · Miễn phí)",
            self._show_dub_popover,
        )
        self.btn_downloads = self._make_sym_btn("folder-download-symbolic", "Tệp đã tải", self._show_downloads_popover)
        self.btn_menu = self._make_sym_btn("open-menu-symbolic", "Menu Pod", self._show_main_menu)

        tb.pack_start(self.btn_dub, False, False, 0)
        tb.pack_start(self.btn_downloads, False, False, 0)
        tb.pack_start(self.btn_menu, False, False, 0)

        # ---- 2B. THANH DẤU TRANG (BOOKMARKS BAR CHUẨN FIREFOX — hỗ trợ Kéo-Thả URL & Chuột phải) ----
        self.bookmarks_bar = Gtk.EventBox()
        self.bookmarks_bar.set_visible_window(True)
        self.bookmarks_bar.get_style_context().add_class("fone-bm-bar")
        self.bookmarks_bar.set_no_show_all(True)
        self.bookmarks_bar.connect("button-press-event", self._on_bookmarks_bar_empty_press)
        self.bookmarks_bar.drag_dest_set(
            Gtk.DestDefaults.ALL,
            _BM_DROP_TARGETS,
            Gdk.DragAction.COPY | Gdk.DragAction.LINK | Gdk.DragAction.MOVE,
        )
        self.bookmarks_bar.connect("drag-motion", lambda w, *_a: (w.get_style_context().add_class("drop-hover"), True)[1])
        self.bookmarks_bar.connect("drag-leave", lambda w, *_a: w.get_style_context().remove_class("drop-hover"))
        self.bookmarks_bar.connect("drag-data-received", self._on_bookmarks_bar_drop_received)

        bm_scroll = Gtk.ScrolledWindow()
        bm_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        bm_scroll.set_overlay_scrolling(True)
        bm_scroll.set_hexpand(True)
        bm_scroll.connect("button-press-event", self._on_bookmarks_bar_empty_press)
        bm_scroll.drag_dest_set(
            Gtk.DestDefaults.ALL,
            _BM_DROP_TARGETS,
            Gdk.DragAction.COPY | Gdk.DragAction.LINK | Gdk.DragAction.MOVE,
        )
        bm_scroll.connect("drag-motion", lambda _w, *_a: (self.bookmarks_bar.get_style_context().add_class("drop-hover"), True)[1])
        bm_scroll.connect("drag-leave", lambda _w, *_a: self.bookmarks_bar.get_style_context().remove_class("drop-hover"))
        bm_scroll.connect("drag-data-received", self._on_bookmarks_bar_drop_received)
        self.bookmarks_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        bm_scroll.add(self.bookmarks_box)
        self.bookmarks_bar.add(bm_scroll)
        bm_scroll.show_all()
        chrome_top.pack_start(self.bookmarks_bar, False, False, 0)
        self.refresh_bookmarks_bar()
        self._sync_bookmarks_bar_visibility()

        # ---- 3. THANH TIẾN TRÌNH MẢNH 2px ----
        self.progress_bar = Gtk.ProgressBar()
        self.progress_bar.get_style_context().add_class("fone-progress")
        self.progress_bar.set_no_show_all(True)
        root.pack_start(self.progress_bar, False, False, 0)

        # ---- 4. KHUNG CHÍNH: SIDEBAR DỌC CHUẨN FIREFOX + PANEL PHỤ + TRANG WEB ----
        main_body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        root.pack_start(main_body, True, True, 0)

        # 4A. Thanh công cụ dọc bên trái (40px — giống Firefox Sidebar Rail)
        self.sidebar_rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.sidebar_rail.get_style_context().add_class("fone-sidebar-rail")
        self.sidebar_rail.set_no_show_all(True)

        self.btn_rail_bm = self._make_rail_btn(
            "user-bookmarks-symbolic",
            "Dấu trang (Bookmarks)",
            lambda _b: self._toggle_sidebar_panel("bookmarks"),
        )
        self.btn_rail_hist = self._make_rail_btn(
            "document-open-recent-symbolic",
            "Lịch sử duyệt web (Ctrl+H)",
            lambda _b: self._toggle_sidebar_panel("history"),
        )
        self.btn_rail_dl = self._make_rail_btn(
            "folder-download-symbolic",
            "Tệp đã tải xuống",
            self._show_downloads_popover,
        )
        self.btn_rail_shield = self._make_rail_btn(
            "security-high-symbolic",
            "Trung tâm Tối ưu RAM & Chặn quảng cáo",
            self._show_shield_popover,
        )
        self.btn_rail_settings = self._make_rail_btn(
            "preferences-system-symbolic",
            "Cài đặt Pod",
            lambda _b: self._open_settings_dialog(),
        )

        self.sidebar_rail.pack_start(self.btn_rail_bm, False, False, 0)
        self.sidebar_rail.pack_start(self.btn_rail_hist, False, False, 0)
        self.sidebar_rail.pack_start(self.btn_rail_dl, False, False, 0)
        self.sidebar_rail.pack_start(self.btn_rail_shield, False, False, 0)
        self.sidebar_rail.pack_end(self.btn_rail_settings, False, False, 0)
        for w in (self.btn_rail_bm, self.btn_rail_hist, self.btn_rail_dl, self.btn_rail_shield, self.btn_rail_settings):
            w.show_all()
        main_body.pack_start(self.sidebar_rail, False, False, 0)

        # 4B. Panel phụ gắn bên cạnh (Dấu trang / Lịch sử mở rộng khi bấm trên thanh dọc)
        self.sidebar_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.sidebar_panel.get_style_context().add_class("fone-sidebar-panel")
        self.sidebar_panel.set_size_request(256, -1)
        self.sidebar_panel.set_no_show_all(True)

        sp_head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.sidebar_title_lbl = Gtk.Label(label="Dấu trang", xalign=0.0)
        self.sidebar_title_lbl.get_style_context().add_class("fone-sidebar-title")
        sp_close = self._make_sym_btn("window-close-symbolic", "Đóng bảng bên", lambda _b: self._close_sidebar_panel())
        sp_head.pack_start(self.sidebar_title_lbl, True, True, 2)
        sp_head.pack_end(sp_close, False, False, 0)
        self.sidebar_panel.pack_start(sp_head, False, False, 0)

        sp_scroll = Gtk.ScrolledWindow()
        sp_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.sidebar_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        sp_scroll.add(self.sidebar_list_box)
        self.sidebar_panel.pack_start(sp_scroll, True, True, 0)
        sp_head.show_all()
        sp_scroll.show_all()
        main_body.pack_start(self.sidebar_panel, False, False, 0)

        # 4C. Khung hiển thị trang web + Floating hover pill
        overlay = Gtk.Overlay()
        self.stack = Gtk.Stack()
        # Tab nền không được quyết định kích thước tối thiểu của cửa sổ.
        self.stack.set_homogeneous(False)
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        overlay.add(self.stack)

        self.hover_pill = Gtk.Label()
        self.hover_pill.get_style_context().add_class("fone-hover-pill")
        self.hover_pill.set_halign(Gtk.Align.START)
        self.hover_pill.set_valign(Gtk.Align.END)
        self.hover_pill.set_ellipsize(Pango.EllipsizeMode.END)
        self.hover_pill.set_max_width_chars(70)
        self.hover_pill.set_no_show_all(True)
        overlay.add_overlay(self.hover_pill)
        overlay.set_overlay_pass_through(self.hover_pill, True)

        main_body.pack_start(overlay, True, True, 0)
        self._sync_sidebar_rail_visibility()

        # ---- 5. THANH TÌM KIẾM TRONG TRANG (Ctrl+F) ----
        self.find_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.find_bar.get_style_context().add_class("fone-findbar")
        self.find_bar.set_no_show_all(True)

        self.find_entry = Gtk.SearchEntry()
        self.find_entry.set_placeholder_text("Tìm trong trang...")
        self.find_entry.set_width_chars(28)
        self.find_entry.connect("search-changed", lambda _e: self._find_in_page(forward=True))
        self.find_entry.connect("activate", lambda _e: self._find_in_page(forward=True))
        self.find_entry.connect("key-press-event", self._on_find_key)

        btn_f_prev = self._make_sym_btn("go-up-symbolic", "Kết quả trước", lambda _b: self._find_in_page(forward=False))
        btn_f_next = self._make_sym_btn("go-down-symbolic", "Kết quả tiếp", lambda _b: self._find_in_page(forward=True))
        btn_f_close = self._make_sym_btn("window-close-symbolic", "Đóng (Esc)", lambda _b: self._hide_find_bar())

        self.find_bar.pack_start(Gtk.Label(label="Tìm:"), False, False, 0)
        self.find_bar.pack_start(self.find_entry, False, False, 0)
        self.find_bar.pack_start(btn_f_prev, False, False, 0)
        self.find_bar.pack_start(btn_f_next, False, False, 0)
        self.find_bar.pack_end(btn_f_close, False, False, 0)
        root.pack_start(self.find_bar, False, False, 0)

        self._sync_shield_icon()

    def _make_sym_btn(self, icon_name: str, tooltip: str, cb) -> Gtk.Button:
        b = Gtk.Button()
        b.set_image(_sym_icon(icon_name, Gtk.IconSize.MENU))
        b.set_relief(Gtk.ReliefStyle.NONE)
        b.set_can_focus(False)
        b.get_style_context().add_class("fone-icon-btn")
        b.set_tooltip_text(tooltip)
        b.connect("clicked", cb)
        return b

    def _make_rail_btn(self, icon_name: str, tooltip: str, cb) -> Gtk.Button:
        b = Gtk.Button()
        b.set_image(_sym_icon(icon_name, Gtk.IconSize.MENU))
        b.set_relief(Gtk.ReliefStyle.NONE)
        b.set_can_focus(False)
        b.set_halign(Gtk.Align.CENTER)
        b.get_style_context().add_class("fone-rail-btn")
        b.set_tooltip_text(tooltip)
        b.connect("clicked", cb)
        return b

    def _on_url_focus_in(self, _w: Gtk.Widget, _e) -> bool:
        self.omnibox_wrap.get_style_context().add_class("focused")
        return False

    def _on_url_focus_out(self, _w: Gtk.Widget, _e) -> bool:
        self.omnibox_wrap.get_style_context().remove_class("focused")
        self._hide_url_suggestions()
        return False

    def _hide_url_suggestions(self) -> None:
        self._omni_sel_idx = -1
        if self.url_popover.get_visible():
            self.url_popover.popdown()

    def _set_url_entry_silent(self, text: str) -> None:
        self._suppress_url_suggest = True
        try:
            self.url_entry.set_text(text)
        finally:
            self._suppress_url_suggest = False

    def _on_url_changed(self, entry: Gtk.Entry) -> None:
        if self._suppress_url_suggest or not entry.has_focus():
            return
        q = (entry.get_text() or "").strip()
        if not q:
            self._hide_url_suggestions()
            return
        self._update_url_suggestions(q)

    def _update_url_suggestions(self, query: str) -> None:
        db_hits = self.storage.search_suggestions(query, limit=18)
        bms = [h for h in db_hits if h.get("is_bookmark")]
        hist = [h for h in db_hits if not h.get("is_bookmark")]
        open_tabs = [{"url": t.url, "title": t.title} for t in self.tabs if not is_internal_url(t.url)]
        items = build_omnibox_suggestions(
            query=query,
            bookmarks=bms,
            history=hist,
            quick_links=self.config.get("quick_links", []),
            open_tabs=open_tabs,
            limit=8,
        )
        self._omni_items = items
        self._omni_rows = []
        self._omni_sel_idx = -1

        for ch in list(self.url_suggest_box.get_children()):
            self.url_suggest_box.remove(ch)
            ch.destroy()

        if not items:
            self._hide_url_suggestions()
            return

        w = max(360, self.omnibox_wrap.get_allocated_width() - 8)
        self.url_suggest_box.set_size_request(w, -1)

        icon_map = {
            "bookmark": ("starred-symbolic", "Dấu trang"),
            "quick": ("emblem-favorite-symbolic", "Lối tắt"),
            "tab": ("go-jump-symbolic", "Đang mở"),
            "history": ("document-open-recent-symbolic", "Lịch sử"),
        }

        for idx, it in enumerate(items):
            ev = Gtk.EventBox()
            ev.set_visible_window(True)
            ev.get_style_context().add_class("fone-omni-row")

            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            ico_name, badge_txt = icon_map.get(it["kind"], ("web-browser-symbolic", ""))
            ico = _sym_icon(ico_name, Gtk.IconSize.MENU)
            row.pack_start(ico, False, False, 0)

            text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            lbl_t = Gtk.Label(label=it["title"])
            lbl_t.set_xalign(0.0)
            lbl_t.set_ellipsize(Pango.EllipsizeMode.END)
            lbl_t.get_style_context().add_class("fone-omni-title")
            lbl_u = Gtk.Label(label=it["display_url"])
            lbl_u.set_xalign(0.0)
            lbl_u.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            lbl_u.get_style_context().add_class("fone-omni-url")
            text_col.pack_start(lbl_t, False, False, 0)
            text_col.pack_start(lbl_u, False, False, 0)
            row.pack_start(text_col, True, True, 0)

            if badge_txt:
                bd = Gtk.Label(label=badge_txt)
                bd.set_valign(Gtk.Align.CENTER)
                bd.get_style_context().add_class("fone-omni-badge")
                row.pack_end(bd, False, False, 0)

            ev.add(row)

            def _on_pick(_w, event, url=it["url"]):
                if event.button == 1:
                    self._hide_url_suggestions()
                    self._navigate_current(url)
                    tab = self.current_tab()
                    if tab and tab.webview:
                        tab.webview.grab_focus()
                    return True
                return False

            ev.connect("button-press-event", _on_pick)
            self.url_suggest_box.pack_start(ev, False, False, 0)
            self._omni_rows.append(ev)

        self.url_suggest_box.show_all()
        if not self.url_popover.get_visible():
            self.url_popover.popup()

    def _highlight_omni_row(self, new_idx: int) -> None:
        if not self._omni_rows:
            return
        for i, row in enumerate(self._omni_rows):
            sc = row.get_style_context()
            if i == new_idx:
                sc.add_class("selected")
            else:
                sc.remove_class("selected")
        self._omni_sel_idx = new_idx
        if 0 <= new_idx < len(self._omni_items):
            self._set_url_entry_silent(self._omni_items[new_idx]["url"])
            self.url_entry.set_position(-1)

    def _on_url_key_press(self, _entry: Gtk.Entry, event: Gdk.EventKey) -> bool:
        kv = event.keyval
        if kv == Gdk.KEY_Escape:
            if self.url_popover.get_visible():
                self._hide_url_suggestions()
                return True
            return False
        if not self.url_popover.get_visible() or not self._omni_items:
            return False
        if kv == Gdk.KEY_Down:
            nxt = (self._omni_sel_idx + 1) % len(self._omni_items)
            self._highlight_omni_row(nxt)
            return True
        if kv == Gdk.KEY_Up:
            nxt = (self._omni_sel_idx - 1) % len(self._omni_items)
            self._highlight_omni_row(nxt)
            return True
        if kv == Gdk.KEY_Tab:
            pick_idx = self._omni_sel_idx if self._omni_sel_idx >= 0 else 0
            self._highlight_omni_row(pick_idx)
            return True
        return False

    # ---- Floating toast / hover link ----
    def show_floating_hint(self, text: str, auto_hide_ms: int = 2400) -> None:
        if self._hint_timer_id:
            GLib.source_remove(self._hint_timer_id)
            self._hint_timer_id = 0
        if not text:
            self.hover_pill.hide()
            return
        self.hover_pill.set_text(text)
        self.hover_pill.show()
        if auto_hide_ms > 0:
            self._hint_timer_id = GLib.timeout_add(auto_hide_ms, self._clear_hint_timer)

    def _clear_hint_timer(self) -> bool:
        self._hint_timer_id = 0
        self.hover_pill.hide()
        return False

    def hide_floating_hint(self) -> None:
        if self._hint_timer_id == 0:
            self.hover_pill.hide()

    # ---- Phím tắt ----
    def _on_key_press(self, _win: Gtk.Widget, event: Gdk.EventKey) -> bool:
        ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(event.state & Gdk.ModifierType.SHIFT_MASK)
        alt = bool(event.state & Gdk.ModifierType.MOD1_MASK)
        key = event.keyval

        if ctrl and not shift and key in (Gdk.KEY_t, Gdk.KEY_T):
            self.open_tab("pod://newtab", switch=True)
            self.url_entry.grab_focus()
            return True
        if ctrl and shift and key in (Gdk.KEY_t, Gdk.KEY_T):
            self.reopen_last_closed_tab()
            return True
        if ctrl and not shift and key in (Gdk.KEY_w, Gdk.KEY_W):
            tab = self.current_tab()
            if tab:
                self.close_tab(tab)
            return True
        if ctrl and not shift and key in (Gdk.KEY_l, Gdk.KEY_L):
            self.url_entry.grab_focus()
            self.url_entry.select_region(0, -1)
            return True
        if (ctrl and key in (Gdk.KEY_r, Gdk.KEY_R)) or key == Gdk.KEY_F5:
            self._reload_or_stop()
            return True
        if ctrl and key in (Gdk.KEY_f, Gdk.KEY_F):
            self._show_find_bar()
            return True
        if ctrl and key in (Gdk.KEY_d, Gdk.KEY_D):
            self._toggle_bookmark()
            return True
        if ctrl and shift and key in (Gdk.KEY_b, Gdk.KEY_B):
            self._set_show_bookmarks_bar(not bool(self.config.get("show_bookmarks_bar", True)))
            return True
        if ctrl and shift and key in (Gdk.KEY_s, Gdk.KEY_S):
            self._set_show_sidebar_rail(not bool(self.config.get("show_sidebar_rail", True)))
            return True
        if ctrl and not shift and key in (Gdk.KEY_h, Gdk.KEY_H):
            if bool(self.config.get("show_sidebar_rail", True)):
                self._toggle_sidebar_panel("history")
            else:
                self._show_library_popover(self.btn_bookmark, initial_page=1)
            return True
        if ctrl and shift and key in (Gdk.KEY_h, Gdk.KEY_H):
            self.hibernate_background_tabs(notify=True)
            return True
        if ctrl and not shift and key in (Gdk.KEY_p, Gdk.KEY_P):
            self._print_current_page()
            return True
        if ctrl and shift and key in (Gdk.KEY_p, Gdk.KEY_P, Gdk.KEY_bracketright, Gdk.KEY_braceright):
            tab = self.current_tab()
            if tab:
                tab.toggle_pip()
            return True
        if ctrl and shift and key in (Gdk.KEY_i, Gdk.KEY_I):
            tab = self.current_tab()
            if tab and tab.webview:
                tab.webview.get_inspector().show()
            return True
        if ctrl and not shift and Gdk.KEY_1 <= key <= Gdk.KEY_9 and self.tabs:
            idx = (len(self.tabs) - 1) if key == Gdk.KEY_9 else min(key - Gdk.KEY_1, len(self.tabs) - 1)
            self.select_tab(self.tabs[idx])
            return True
        if key == Gdk.KEY_F11:
            self._toggle_fullscreen()
            return True
        if ctrl and shift and key in (Gdk.KEY_n, Gdk.KEY_N):
            self.app_ref.open_new_window(is_private=True)
            return True
        if ctrl and key in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
            self._adjust_zoom(0.1)
            return True
        if ctrl and key in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            self._adjust_zoom(-0.1)
            return True
        if ctrl and key in (Gdk.KEY_0, Gdk.KEY_KP_0):
            self._reset_zoom()
            return True
        if ctrl and key == Gdk.KEY_Tab and len(self.tabs) > 1:
            cur_idx = self.tabs.index(self._active_tab) if self._active_tab in self.tabs else 0
            nxt = (cur_idx - 1) % len(self.tabs) if shift else (cur_idx + 1) % len(self.tabs)
            self.select_tab(self.tabs[nxt])
            return True
        if alt and key == Gdk.KEY_Left:
            self._go_back()
            return True
        if alt and key == Gdk.KEY_Right:
            self._go_forward()
            return True
        if key == Gdk.KEY_F12:
            tab = self.current_tab()
            if tab and tab.webview:
                tab.webview.get_inspector().show()
            return True
        if key == Gdk.KEY_Escape and self.find_bar.get_visible():
            self._hide_find_bar()
            return True
        return False

    # ---- Quản lý Tab & Ngủ đông ----
    def current_tab(self) -> Optional[BrowserTab]:
        return self._active_tab

    def open_tab(
        self,
        url: str = "pod://newtab",
        title: str = "",
        switch: bool = True,
        hibernated: bool = False,
        related_view: Optional[WebKit2.WebView] = None,
        auto_load: bool = True,
    ) -> BrowserTab:
        tab = BrowserTab(
            self,
            url=url,
            title=title or display_host(url),
            hibernated=hibernated,
            related_view=related_view,
            auto_load=auto_load,
        )
        self.tabs.append(tab)
        self.stack.add_named(tab.container, tab.tab_id)
        # Đặt tab mới ngay trước nút '+'
        self.tabs_box.pack_start(tab.tab_widget, False, False, 0)
        self.tabs_box.reorder_child(self.btn_add_tab, len(self.tabs))
        self._relayout_tab_widths()
        if switch or self._active_tab is None:
            self.select_tab(tab)
        return tab

    def select_tab(self, tab: BrowserTab) -> None:
        if tab not in self.tabs:
            return
        for t in self.tabs:
            t.set_active_style(t is tab)
        self._active_tab = tab
        self.stack.set_visible_child_name(tab.tab_id)
        if tab.hibernated:
            tab.wake()
        else:
            tab.last_active_at = time.monotonic()
        self.sync_toolbar(tab)
        self.update_window_title()

    def close_tab(self, tab: BrowserTab) -> None:
        if tab not in self.tabs:
            return
        idx = self.tabs.index(tab)
        was_active = (tab is self._active_tab)
        if not is_internal_url(tab.url):
            self.closed_tabs.append({"url": tab.url, "title": tab.title})
            self.closed_tabs = self.closed_tabs[-20:]
        tab.stop_dubbing()
        if tab.pip_window is not None:
            tab.exit_pip(restore_focus=False)
        if tab.webview is not None:
            tab.webview.stop_loading()
            tab.webview.destroy()
            tab.webview = None
        self.tabs.pop(idx)
        self.tabs_box.remove(tab.tab_widget)
        self.stack.remove(tab.container)
        tab.tab_widget.destroy()
        tab.container.destroy()

        if not self.tabs:
            self._active_tab = None
            self.open_tab("pod://newtab", switch=True)
        elif was_active:
            next_idx = min(idx, len(self.tabs) - 1)
            self.select_tab(self.tabs[next_idx])
        self._relayout_tab_widths()

    def _on_window_size_allocate(self, _widget: Gtk.Widget, alloc: Gdk.Rectangle) -> None:
        if alloc.width > 100 and abs(alloc.width - self._last_alloc_width) >= 4:
            self._last_alloc_width = alloc.width
            self._relayout_tab_widths()

    def _relayout_tab_widths(self) -> None:
        """Tự co giãn chiều rộng tab nằm gọn trong khung cửa sổ hiện tại (không bao giờ tràn màn hình)."""
        normal_tabs = [t for t in self.tabs if not t.pinned]
        if not normal_tabs:
            return
        pinned_count = len(self.tabs) - len(normal_tabs)
        clip_w = self._last_alloc_width or self.tab_clip.get_allocated_width()
        if clip_w < 120:
            clip_w = max(480, (self.get_size()[0] or 1280) - 160)
        # Chừa chỗ chính xác cho tab ghim (39px/tab) + nút '+' (36px) + đệm nhỏ (8px)
        avail = max(120, clip_w - pinned_count * 39 - 44)
        per_tab = max(34, min(215, (avail // len(normal_tabs)) - 3))
        for t in normal_tabs:
            t.set_tab_width(per_tab)

    def reopen_last_closed_tab(self) -> None:
        if not self.closed_tabs:
            self.show_floating_hint("Không có tab nào vừa đóng.")
            return
        item = self.closed_tabs.pop()
        self.open_tab(item["url"], title=item["title"], switch=True)

    def hibernate_background_tabs(self, notify: bool = False) -> int:
        cur = self.current_tab()
        count = 0
        for tab in self.tabs:
            if tab is cur or tab.hibernated or is_internal_url(tab.url):
                continue
            if tab.hibernate():
                count += 1
        self._tick_ram_monitor()
        if notify:
            if count > 0:
                self.show_floating_hint(f"Đã ngủ đông {count} tab nền để giải phóng RAM.")
            else:
                self.show_floating_hint("Không có tab nền nào đang chạy để ngủ đông.")
        return count

    def _tick_auto_hibernate(self) -> bool:
        mins = int(self.config.get("hibernate_minutes", 5) or 0)
        if mins <= 0:
            return True
        threshold = mins * 60.0
        now = time.monotonic()
        cur = self.current_tab()
        hib = 0
        for tab in self.tabs:
            if tab is cur or tab.hibernated or is_internal_url(tab.url):
                continue
            if (now - tab.last_active_at) >= threshold and tab.hibernate():
                hib += 1
        if hib:
            self._tick_ram_monitor()
        return True

    # ---- Điều hướng & Toolbar ----
    def _navigate_current(self, raw: str) -> None:
        tab = self.current_tab()
        if not tab:
            tab = self.open_tab("pod://newtab", switch=True)
        url = normalize_input(raw, self.config.get("search_engine", "google"))
        tab.load_url(url)

    def _on_url_activate(self, entry: Gtk.Entry) -> None:
        chosen = (
            self._omni_items[self._omni_sel_idx]["url"]
            if (self.url_popover.get_visible() and 0 <= self._omni_sel_idx < len(self._omni_items))
            else entry.get_text()
        )
        self._hide_url_suggestions()
        self._navigate_current(chosen)
        tab = self.current_tab()
        if tab and tab.webview:
            tab.webview.grab_focus()

    def _go_back(self) -> None:
        tab = self.current_tab()
        if tab and tab.webview and tab.webview.can_go_back():
            tab.webview.go_back()

    def _go_forward(self) -> None:
        tab = self.current_tab()
        if tab and tab.webview and tab.webview.can_go_forward():
            tab.webview.go_forward()

    def _reload_or_stop(self) -> None:
        tab = self.current_tab()
        if not tab or not tab.webview:
            return
        if tab.is_loading:
            tab.webview.stop_loading()
        elif is_internal_url(tab.url):
            tab.load_url("pod://newtab")
        else:
            tab.webview.reload()

    def sync_toolbar(self, tab: BrowserTab) -> None:
        if self.current_tab() is not tab:
            return
        if not self.url_entry.has_focus():
            low = (tab.url or "").strip().lower()
            shown_url = "pod://settings" if low in ("pod://settings", "fone://settings") else ("" if is_internal_url(low) else tab.url)
            if self._last_url_text != shown_url:
                self._last_url_text = shown_url
                self._set_url_entry_silent(shown_url)
        wv = tab.webview
        can_back = bool(wv and wv.can_go_back())
        can_fwd = bool(wv and wv.can_go_forward())
        if self._last_can_back is not can_back:
            self._last_can_back = can_back
            self.btn_back.set_sensitive(can_back)
        if self._last_can_fwd is not can_fwd:
            self._last_can_fwd = can_fwd
            self.btn_fwd.set_sensitive(can_fwd)
        if self._last_reload_loading is not tab.is_loading:
            self._last_reload_loading = tab.is_loading
            self.btn_reload.set_image(
                _sym_icon("process-stop-symbolic" if tab.is_loading else "view-refresh-symbolic")
            )
        self.update_progress(tab.progress, tab.is_loading)

        # Cập nhật biểu tượng bảo mật HTTPS / tìm kiếm đầu thanh địa chỉ (chỉ đổi khi khác trạng thái)
        sec_mode = "internal" if is_internal_url(tab.url) else ("https" if tab.url.startswith("https://") else "http")
        if self._last_sec_mode != sec_mode:
            self._last_sec_mode = sec_mode
            sec_sc = self.sec_icon.get_style_context()
            sec_sc.remove_class("secure")
            if sec_mode == "internal":
                self.sec_icon.set_from_icon_name("system-search-symbolic", Gtk.IconSize.MENU)
                self.sec_icon.set_tooltip_text("Tìm kiếm hoặc nhập địa chỉ web")
            elif sec_mode == "https":
                self.sec_icon.set_from_icon_name("channel-secure-symbolic", Gtk.IconSize.MENU)
                sec_sc.add_class("secure")
                self.sec_icon.set_tooltip_text("Kết nối an toàn (HTTPS)")
            else:
                self.sec_icon.set_from_icon_name("channel-insecure-symbolic", Gtk.IconSize.MENU)
                self.sec_icon.set_tooltip_text("Kết nối chưa mã hóa (HTTP)")

        bm = (not is_internal_url(tab.url)) and (tab.url in self._bookmark_urls)
        if self._last_bm_state is not bm:
            self._last_bm_state = bm
            self.btn_bookmark.set_image(_sym_icon("starred-symbolic" if bm else "non-starred-symbolic"))
            sc = self.btn_bookmark.get_style_context()
            if bm:
                sc.add_class("accent-on")
            else:
                sc.remove_class("accent-on")

        # Đồng bộ chỉ báo thu phóng chuẩn Firefox
        pct = int(round(tab.zoom_level * 100))
        if self._last_zoom_pct != pct:
            self._last_zoom_pct = pct
            if pct != 100:
                self.btn_zoom_pill.set_label(f"{pct}%")
                self.btn_zoom_pill.show()
            else:
                self.btn_zoom_pill.hide()

        dub_on = bool(tab.dub_enabled)
        if self._last_dub_state is not dub_on:
            self._last_dub_state = dub_on
            dsc = self.btn_dub.get_style_context()
            if dub_on:
                dsc.add_class("fone-dub-active")
                self.btn_dub.set_tooltip_text("Đang lồng tiếng tiếng Việt · Bấm để tùy chỉnh")
            else:
                dsc.remove_class("fone-dub-active")
                self.btn_dub.set_tooltip_text("Lồng tiếng tiếng Việt cho mọi video (0 token · Miễn phí)")

    def update_progress(self, fraction: float, loading: bool) -> None:
        if loading and 0.0 < fraction < 1.0:
            self.progress_bar.set_fraction(fraction)
            self.progress_bar.show()
        else:
            self.progress_bar.hide()

    def update_window_title(self) -> None:
        tab = self.current_tab()
        prefix = "[Ẩn danh] " if self.is_private else ""
        if tab and tab.title and not is_internal_url(tab.url):
            self.set_title(f"{prefix}{tab.title} — Pod")
        else:
            self.set_title(f"{prefix}Pod")

    def build_newtab_html(self) -> str:
        hib = sum(1 for t in self.tabs if t.hibernated)
        return render_newtab_html(
            quick_links=self.config.get("quick_links", []),
            bookmarks=self.storage.list_bookmarks(8),
            search_engine=self.config.get("search_engine", "google"),
            dark_mode=bool(self.config.get("dark_mode", True)),
            adblock_on=self.adblock_enabled,
            eco_mode=bool(self.config.get("eco_ram_mode", True)),
            hibernated_count=hib,
            ram_mb=self.last_ram_mb,
            show_ram=bool(self.config.get("show_ram_badge", False)),
        )

    def build_settings_html(self) -> str:
        hib = sum(1 for t in self.tabs if t.hibernated)
        bm_cnt = len(self.storage.list_bookmarks(500))
        hist_cnt = len(self.storage.recent_history(500))
        return render_settings_html(
            config=self.config,
            ram_mb=self.last_ram_mb,
            tab_count=len(self.tabs),
            hibernated_count=hib,
            bookmark_count=bm_cnt,
            history_count=hist_cnt,
        )

    # ---- Trung tâm Tối ưu (Shield Popover) & Menu chính ----
    def _sync_shield_icon(self) -> None:
        if self.adblock_enabled:
            self.btn_shield.set_image(_sym_icon("security-high-symbolic"))
            self.btn_shield.set_tooltip_text("Đang chặn quảng cáo & tracker · Bấm để mở Trung tâm Tối ưu")
        else:
            self.btn_shield.set_image(_sym_icon("security-low-symbolic"))
            self.btn_shield.set_tooltip_text("Chặn quảng cáo đang tắt · Bấm để bật lại")

    def _show_shield_popover(self, button: Gtk.Widget) -> None:
        pop = Gtk.Popover.new(button)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_border_width(14)
        box.set_size_request(280, -1)

        title = Gtk.Label(label="Trung tâm Tối ưu Pod")
        title.set_xalign(0.0)
        title.get_style_context().add_class("fone-pop-title")
        box.pack_start(title, False, False, 0)

        hib = sum(1 for t in self.tabs if t.hibernated)
        ram_str = f"{self.last_ram_mb:.0f} MB" if self.last_ram_mb > 0 else "đang đo…"
        sub = Gtk.Label(label=f"RAM hiện tại: {ram_str} · {len(self.tabs)} tab ({hib} ngủ đông)")
        sub.set_xalign(0.0)
        sub.get_style_context().add_class("fone-pop-sub")
        box.pack_start(sub, False, False, 0)
        self._trigger_ram_measure_async(on_done=lambda mb: sub.set_text(f"RAM hiện tại: {mb:.0f} MB · {len(self.tabs)} tab ({sum(1 for t in self.tabs if t.hibernated)} ngủ đông)"))

        box.pack_start(Gtk.Separator(), False, False, 2)

        # Switch Chặn quảng cáo
        row_ad = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row_ad.pack_start(Gtk.Label(label="Chặn quảng cáo & tracker", xalign=0.0), True, True, 0)
        sw_ad = Gtk.Switch()
        sw_ad.set_active(self.adblock_enabled)
        sw_ad.connect("state-set", lambda _w, state: (self._set_adblock(state), False)[1])
        row_ad.pack_end(sw_ad, False, False, 0)
        box.pack_start(row_ad, False, False, 0)

        # Switch Chế độ Siêu nhẹ cho tab hiện tại
        tab = self.current_tab()
        row_lite = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row_lite.pack_start(Gtk.Label(label="Chế độ Siêu nhẹ (tắt ảnh tab này)", xalign=0.0), True, True, 0)
        sw_lite = Gtk.Switch()
        sw_lite.set_active(bool(tab and tab.lite_mode))
        sw_lite.connect("state-set", lambda _w, _s: (self._toggle_lite_current(), False)[1])
        row_lite.pack_end(sw_lite, False, False, 0)
        box.pack_start(row_lite, False, False, 0)

        # Switch Tuỳ chọn hiển thị thanh RAM trên dải tab
        row_ram = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row_ram.pack_start(Gtk.Label(label="Hiển thị RAM trên thanh tab", xalign=0.0), True, True, 0)
        sw_ram = Gtk.Switch()
        sw_ram.set_active(bool(self.config.get("show_ram_badge", False)))
        sw_ram.connect("state-set", lambda _w, state: (self._set_show_ram_badge(state), False)[1])
        row_ram.pack_end(sw_ram, False, False, 0)
        box.pack_start(row_ram, False, False, 0)

        btn_hib = Gtk.Button(label="Ngủ đông toàn bộ tab nền ngay")
        btn_hib.get_style_context().add_class("fone-pop-primary")
        btn_hib.connect("clicked", lambda _b: (pop.popdown(), self.hibernate_background_tabs(notify=True)))
        box.pack_start(btn_hib, False, False, 4)

        pop.add(box)
        box.show_all()
        pop.popup()

    def _refresh_dub_popover_status(self, tab: BrowserTab, status: str) -> bool:
        if self._dub_popover_tab is tab and self._dub_popover_status_label is not None:
            try:
                self._dub_popover_status_label.set_text(status)
            except Exception:
                pass
        return False

    def _show_dub_popover(self, button: Gtk.Widget) -> None:
        tab = self.current_tab()
        pop = Gtk.Popover.new(button)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        box.set_border_width(14)
        box.set_size_request(320, -1)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label(label="Lồng tiếng tiếng Việt")
        title.set_xalign(0.0)
        title.get_style_context().add_class("fone-pop-title")
        hdr.pack_start(title, True, True, 0)
        pill = Gtk.Label(label="0 TOKEN · MIỄN PHÍ")
        pill.get_style_context().add_class("fone-dub-pill")
        hdr.pack_end(pill, False, False, 0)
        box.pack_start(hdr, False, False, 0)

        sub = Gtk.Label(label="Giọng đọc Neural truyền cảm cho YouTube & mọi trang video.")
        sub.set_xalign(0.0)
        sub.set_line_wrap(True)
        sub.set_max_width_chars(40)
        sub.get_style_context().add_class("fone-pop-sub")
        box.pack_start(sub, False, False, 0)

        # Trạng thái trực tiếp
        status_lbl = Gtk.Label(label=(tab.dub_status if tab else "Đang tắt"))
        status_lbl.set_xalign(0.0)
        status_lbl.set_line_wrap(True)
        status_lbl.set_max_width_chars(38)
        status_lbl.get_style_context().add_class("fone-dub-status")
        box.pack_start(status_lbl, False, False, 0)
        self._dub_popover_tab = tab
        self._dub_popover_status_label = status_lbl
        pop.connect("closed", lambda _p: setattr(self, "_dub_popover_status_label", None))

        # Switch bật/tắt lồng tiếng cho tab hiện tại
        row_on = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row_on.pack_start(Gtk.Label(label="Bật lồng tiếng cho tab này", xalign=0.0), True, True, 0)
        sw_on = Gtk.Switch()
        sw_on.set_active(bool(tab and tab.dub_enabled))
        sw_on.set_sensitive(bool(tab and not is_internal_url(tab.url)))

        def _on_toggle(_w, st):
            if tab:
                tab.set_dubbing_enabled(st)
            return False

        sw_on.connect("state-set", _on_toggle)
        row_on.pack_end(sw_on, False, False, 0)
        box.pack_start(row_on, False, False, 0)

        box.pack_start(Gtk.Separator(), False, False, 2)

        # Chọn giọng đọc Neural
        row_voice = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row_voice.pack_start(Gtk.Label(label="Giọng đọc", xalign=0.0), False, False, 0)
        combo_voice = Gtk.ComboBoxText()
        cur_voice = str(self.config.get("dub_voice", DEFAULT_DUB_VOICE))
        active_idx = 0
        for idx, (vid, vlabel) in enumerate(DUB_VOICES):
            combo_voice.append(vid, vlabel)
            if vid == cur_voice:
                active_idx = idx
        combo_voice.set_active(active_idx)

        def _on_voice_changed(cb):
            vid = cb.get_active_id() or DEFAULT_DUB_VOICE
            self.config["dub_voice"] = vid
            save_config(self.config)
            if tab and tab.dub_enabled:
                tab.push_dub_config(clear_cache=True)

        combo_voice.connect("changed", _on_voice_changed)
        row_voice.pack_end(combo_voice, True, True, 0)
        box.pack_start(row_voice, False, False, 0)

        # Thanh trượt âm lượng nền video gốc (Audio Ducking)
        bg_val = int(round(float(self.config.get("dub_bg_volume", 0.18)) * 100))
        lbl_bg = Gtk.Label(label=f"Âm nền video gốc: {bg_val}%", xalign=0.0)
        lbl_bg.get_style_context().add_class("fone-pop-sub")
        box.pack_start(lbl_bg, False, False, 0)
        sc_bg = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 60, 5)
        sc_bg.set_draw_value(False)
        sc_bg.set_value(bg_val)

        def _on_bg_changed(scale):
            v = int(round(scale.get_value()))
            lbl_bg.set_text(f"Âm nền video gốc: {v}%")
            self.config["dub_bg_volume"] = round(v / 100.0, 2)
            save_config(self.config)
            if tab and tab.dub_enabled:
                tab.push_dub_config(clear_cache=False)

        sc_bg.connect("value-changed", _on_bg_changed)
        box.pack_start(sc_bg, False, False, 0)

        # Thanh trượt tốc độ đọc
        rate_val = float(self.config.get("dub_rate", 1.05))
        lbl_rate = Gtk.Label(label=f"Tốc độ đọc: {rate_val:.2f}x", xalign=0.0)
        lbl_rate.get_style_context().add_class("fone-pop-sub")
        box.pack_start(lbl_rate, False, False, 0)
        sc_rate = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.85, 1.40, 0.05)
        sc_rate.set_draw_value(False)
        sc_rate.set_value(rate_val)

        def _on_rate_changed(scale):
            r = round(scale.get_value(), 2)
            lbl_rate.set_text(f"Tốc độ đọc: {r:.2f}x")
            self.config["dub_rate"] = r
            save_config(self.config)
            if tab and tab.dub_enabled:
                tab.push_dub_config(clear_cache=False)

        sc_rate.connect("value-changed", _on_rate_changed)
        box.pack_start(sc_rate, False, False, 0)

        # Hiện thanh phụ đề tiếng Việt
        chk_sub = Gtk.CheckButton(label="Hiện thanh phụ đề tiếng Việt trên video")
        chk_sub.set_active(bool(self.config.get("dub_show_subtitles", True)))

        def _on_sub_toggled(cb):
            self.config["dub_show_subtitles"] = bool(cb.get_active())
            save_config(self.config)
            if tab and tab.dub_enabled:
                tab.push_dub_config(clear_cache=False)

        chk_sub.connect("toggled", _on_sub_toggled)
        box.pack_start(chk_sub, False, False, 0)

        box.pack_start(Gtk.Separator(), False, False, 2)

        # Tầng 2 — AI Nghe trực tiếp Offline (0 token) cho video không có phụ đề
        asr_title = Gtk.Label(label="AI Nghe trực tiếp (Video không phụ đề · Offline)", xalign=0.0)
        asr_title.get_style_context().add_class("fone-pop-title")
        box.pack_start(asr_title, False, False, 0)

        row_auto_asr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row_auto_asr.pack_start(Gtk.Label(label="Tự nghe khi video không có phụ đề", xalign=0.0), True, True, 0)
        sw_asr = Gtk.Switch()
        sw_asr.set_active(bool(self.config.get("dub_auto_live_asr", True)))

        def _on_auto_asr(_w, st):
            self.config["dub_auto_live_asr"] = bool(st)
            save_config(self.config)
            return False

        sw_asr.connect("state-set", _on_auto_asr)
        row_auto_asr.pack_end(sw_asr, False, False, 0)
        box.pack_start(row_auto_asr, False, False, 0)

        asr_st = check_asr_status()
        if asr_st["ready"]:
            btn_live = Gtk.Button(label="Bật AI Nghe trực tiếp cho tab này ngay")
            btn_live.get_style_context().add_class("fone-pop-primary")
            btn_live.set_sensitive(bool(tab and not is_internal_url(tab.url)))

            def _start_live(_b):
                if tab:
                    sw_on.set_active(True)
                    tab.start_live_asr()

            btn_live.connect("clicked", _start_live)
            box.pack_start(btn_live, False, False, 2)
        else:
            btn_install = Gtk.Button(
                label="Đang cài AI Offline…" if self._asr_installing else "Cài bộ AI Nghe Offline (~145 MB · 0 token)"
            )
            btn_install.get_style_context().add_class("fone-pop-primary")
            btn_install.set_sensitive(not self._asr_installing)

            def _do_install(_b):
                if self._asr_installing:
                    return
                self._asr_installing = True
                btn_install.set_sensitive(False)
                btn_install.set_label("Đang cài AI Offline…")

                def _prog(m):
                    GLib.idle_add(status_lbl.set_text, m)

                def _done(ok, m):
                    def _ui():
                        self._asr_installing = False
                        status_lbl.set_text(m)
                        if ok:
                            btn_install.set_label("Đã cài xong AI Offline! Bấm để nghe ngay")
                            btn_install.set_sensitive(True)
                            self.show_floating_hint("Đã cài xong AI Nghe trực tiếp Offline (0 token)!")
                        else:
                            btn_install.set_label("Thử cài lại AI Offline")
                            btn_install.set_sensitive(True)
                        return False

                    GLib.idle_add(_ui)

                install_offline_asr_async(on_progress=_prog, on_done=_done)

            btn_install.connect("clicked", _do_install)
            box.pack_start(btn_install, False, False, 2)

        pop.add(box)
        box.show_all()
        pop.popup()

    def _show_main_menu(self, button: Gtk.Widget) -> None:
        pop = Gtk.Popover.new(button)
        pop.set_transitions_enabled(False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.set_border_width(6)
        box.set_size_request(246, -1)

        def add_item(label: str, cb) -> None:
            btn = Gtk.Button(label=label)
            btn.set_relief(Gtk.ReliefStyle.NONE)
            btn.set_can_focus(False)
            btn.set_alignment(0.0, 0.5)
            btn.get_style_context().add_class("fone-pop-btn")
            btn.connect("clicked", lambda _b: (pop.popdown(), cb()))
            box.pack_start(btn, False, False, 0)

        add_item("Tab mới  (Ctrl+T)", lambda: (self.open_tab("pod://newtab", switch=True), self.url_entry.grab_focus()))
        add_item("Cửa sổ Ẩn danh  (Ctrl+Shift+N)", lambda: self.app_ref.open_new_window(is_private=True))
        add_item("Mở lại tab vừa đóng  (Ctrl+Shift+T)", self.reopen_last_closed_tab)
        box.pack_start(Gtk.Separator(), False, False, 3)

        # Hàng điều khiển Thu phóng chuẩn Firefox: [ - ]  100%  [ + ]  [ ⛶ ]
        cur_tab = self.current_tab()
        cur_pct = int(round((cur_tab.zoom_level if cur_tab else 1.0) * 100))
        zrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        zrow.set_border_width(4)
        zrow.pack_start(Gtk.Label(label="Thu phóng", xalign=0.0), True, True, 2)
        btn_zm = Gtk.Button(label="−")
        btn_zm.set_can_focus(False)
        btn_zm.get_style_context().add_class("fone-pop-zoom-btn")
        btn_z0 = Gtk.Button(label=f"{cur_pct}%")
        btn_z0.set_can_focus(False)
        btn_z0.get_style_context().add_class("fone-pop-zoom-btn")
        btn_zp = Gtk.Button(label="+")
        btn_zp.set_can_focus(False)
        btn_zp.get_style_context().add_class("fone-pop-zoom-btn")

        def refresh_zoom_lbl() -> None:
            t = self.current_tab()
            btn_z0.set_label(f"{int(round((t.zoom_level if t else 1.0) * 100))}%")

        btn_zm.connect("clicked", lambda _b: (self._adjust_zoom(-0.1), refresh_zoom_lbl()))
        btn_z0.connect("clicked", lambda _b: (self._reset_zoom(), refresh_zoom_lbl()))
        btn_zp.connect("clicked", lambda _b: (self._adjust_zoom(0.1), refresh_zoom_lbl()))
        zrow.pack_end(btn_zp, False, False, 0)
        zrow.pack_end(btn_z0, False, False, 0)
        zrow.pack_end(btn_zm, False, False, 0)
        box.pack_start(zrow, False, False, 0)

        box.pack_start(Gtk.Separator(), False, False, 3)
        bm_bar_on = bool(self.config.get("show_bookmarks_bar", True))
        add_item(
            ("Ẩn thanh dấu trang  (Ctrl+Shift+B)" if bm_bar_on else "Hiện thanh dấu trang  (Ctrl+Shift+B)"),
            lambda: self._set_show_bookmarks_bar(not bm_bar_on),
        )
        rail_on = bool(self.config.get("show_sidebar_rail", True))
        add_item(
            ("Ẩn thanh bên trái  (Ctrl+Shift+S)" if rail_on else "Hiện thanh bên trái  (Ctrl+Shift+S)"),
            lambda: self._set_show_sidebar_rail(not rail_on),
        )
        add_item("Bookmark & Lịch sử  (Ctrl+H)", lambda: self._toggle_sidebar_panel("history") if rail_on else self._show_library_popover(self.btn_bookmark))
        add_item("Tìm trong trang  (Ctrl+F)", self._show_find_bar)
        add_item("In trang / Xuất PDF  (Ctrl+P)", self._print_current_page)
        add_item("Toàn màn hình  (F11)", self._toggle_fullscreen)
        dark_label = "Chuyển giao diện Sáng" if self.config.get("dark_mode", True) else "Chuyển giao diện Tối"
        add_item(dark_label, self._toggle_dark_mode)
        box.pack_start(Gtk.Separator(), False, False, 3)
        add_item("Công cụ nhà phát triển  (F12)", self._open_devtools)
        add_item("Cài đặt Pod…", self._open_settings_dialog)
        add_item(f"Kiểm tra cập nhật (v{__version__})", lambda: self._check_updates_interactive(self))

        pop.add(box)
        box.show_all()
        pop.popup()


    def _toggle_fullscreen(self) -> None:
        if self._is_fullscreen:
            self.unfullscreen()
            self._is_fullscreen = False
        else:
            self.fullscreen()
            self._is_fullscreen = True

    def _print_current_page(self) -> None:
        tab = self.current_tab()
        if not tab or not tab.webview:
            return
        try:
            op = WebKit2.PrintOperation.new(tab.webview)
            op.run_dialog(self)
        except Exception as exc:
            self.show_floating_hint(f"Không mở được hộp thoại in: {exc}")

    def _open_devtools(self) -> None:
        tab = self.current_tab()
        if tab and tab.webview:
            tab.webview.get_inspector().show()

    def _show_tab_context_menu(self, tab: BrowserTab, event: Gdk.EventButton) -> None:
        menu = Gtk.Menu()

        def add_mi(label: str, cb, sensitive: bool = True) -> None:
            mi = Gtk.MenuItem(label=label)
            mi.set_sensitive(sensitive)
            mi.connect("activate", lambda _m: cb())
            menu.append(mi)

        add_mi("Tải lại tab", lambda: (tab.wake() if tab.hibernated else (tab.webview.reload() if tab.webview and not is_internal_url(tab.url) else tab.load_url(tab.url))))
        add_mi("Nhân bản tab", lambda: self.open_tab(tab.url, title=tab.title, switch=True))
        add_mi("Bỏ ghim tab" if tab.pinned else "Ghim tab", lambda: self._toggle_pin_tab(tab))
        if not is_internal_url(tab.url):
            add_mi("Sao chép địa chỉ tab", lambda: self.copy_to_clipboard(tab.url, "Đã sao chép địa chỉ tab."))
            add_mi("Đánh dấu tab này", lambda: self.add_bookmark_direct(tab.url, tab.title))
        if tab.pip_window is not None:
            add_mi("↩ Đưa video về tab (Tắt Hình trong hình)", lambda: tab.exit_pip(restore_focus=True))
        elif tab.has_video and not tab.hibernated and not is_internal_url(tab.url):
            add_mi("📺 Hình trong hình (Picture-in-Picture)", lambda: tab.toggle_pip())
        if tab is not self.current_tab() and not tab.hibernated and tab.pip_window is None:
            add_mi("Ngủ đông tab này (tiết kiệm RAM)", lambda: (tab.hibernate(), self.show_floating_hint("Đã ngủ đông tab nền.")))
        menu.append(Gtk.SeparatorMenuItem())

        idx = self.tabs.index(tab) if tab in self.tabs else -1
        has_others = any((t is not tab and not t.pinned) for t in self.tabs)
        has_right = idx >= 0 and any(not t.pinned for t in self.tabs[idx + 1 :])
        add_mi("Đóng các tab khác", lambda: self._close_other_tabs(tab), sensitive=has_others)
        add_mi("Đóng các tab bên phải", lambda: self._close_tabs_to_right(tab), sensitive=has_right)
        add_mi("Mở lại tab vừa đóng", self.reopen_last_closed_tab, sensitive=bool(self.closed_tabs))
        if not tab.pinned:
            menu.append(Gtk.SeparatorMenuItem())
            add_mi("Đóng tab", lambda: self.close_tab(tab))

        menu.show_all()
        menu.popup_at_pointer(event)

    def _toggle_pin_tab(self, tab: BrowserTab) -> None:
        tab.set_pinned(not tab.pinned)
        # Sắp xếp lại: tab ghim nằm ở đầu dải tab
        pinned_tabs = [t for t in self.tabs if t.pinned]
        normal_tabs = [t for t in self.tabs if not t.pinned]
        self.tabs = pinned_tabs + normal_tabs
        for pos, t in enumerate(self.tabs):
            self.tabs_box.reorder_child(t.tab_widget, pos)
        self.tabs_box.reorder_child(self.btn_add_tab, len(self.tabs))
        self._relayout_tab_widths()

    def _close_other_tabs(self, keep: BrowserTab) -> None:
        targets = [t for t in list(self.tabs) if t is not keep and not t.pinned]
        for t in targets:
            self.close_tab(t)

    def _close_tabs_to_right(self, tab: BrowserTab) -> None:
        if tab not in self.tabs:
            return
        idx = self.tabs.index(tab)
        targets = [t for t in list(self.tabs[idx + 1 :]) if not t.pinned]
        for t in targets:
            self.close_tab(t)

    def _sync_sidebar_rail_visibility(self) -> None:
        show = bool(self.config.get("show_sidebar_rail", True))
        if show:
            self.sidebar_rail.show()
        else:
            self.sidebar_rail.hide()
            self._close_sidebar_panel()

    def _set_show_sidebar_rail(self, enabled: bool) -> None:
        self.config["show_sidebar_rail"] = bool(enabled)
        save_config(self.config)
        self._sync_sidebar_rail_visibility()
        self.show_floating_hint("Đã hiện thanh bên trái (Ctrl+Shift+S)." if enabled else "Đã ẩn thanh bên trái (Ctrl+Shift+S).")

    def _close_sidebar_panel(self) -> None:
        self._sidebar_panel_mode = None
        self.sidebar_panel.hide()
        self.btn_sidebar.get_style_context().remove_class("active-toggle")
        self.btn_rail_bm.get_style_context().remove_class("rail-active")
        self.btn_rail_hist.get_style_context().remove_class("rail-active")

    def _toggle_sidebar_panel(self, mode: str) -> None:
        if self._sidebar_panel_mode == mode and self.sidebar_panel.get_visible():
            self._close_sidebar_panel()
            return
        self._sidebar_panel_mode = mode
        self.btn_sidebar.get_style_context().add_class("active-toggle")
        self.btn_rail_bm.get_style_context().remove_class("rail-active")
        self.btn_rail_hist.get_style_context().remove_class("rail-active")
        if mode == "bookmarks":
            self.btn_rail_bm.get_style_context().add_class("rail-active")
            self.sidebar_title_lbl.set_text("Dấu trang")
        else:
            self.btn_rail_hist.get_style_context().add_class("rail-active")
            self.sidebar_title_lbl.set_text("Lịch sử duyệt web")
        self._populate_sidebar_panel(mode)
        self.sidebar_panel.show()

    def _populate_sidebar_panel(self, mode: str) -> None:
        for child in list(self.sidebar_list_box.get_children()):
            self.sidebar_list_box.remove(child)
            child.destroy()

        rows = self.storage.list_bookmarks(80) if mode == "bookmarks" else self.storage.recent_history(80)
        if not rows:
            empty = Gtk.Label(
                label=("Chưa có dấu trang nào.\nBấm ★ trên thanh địa chỉ để lưu." if mode == "bookmarks" else "Chưa có lịch sử duyệt web.")
            )
            empty.get_style_context().add_class("fone-pop-sub")
            empty.set_margin_top(16)
            self.sidebar_list_box.pack_start(empty, False, False, 0)
        else:
            icon_name = "starred-symbolic" if mode == "bookmarks" else "web-browser-symbolic"
            for r in rows:
                url = str(r.get("url") or "")
                title = str(r.get("title") or display_host(url))
                short = title if len(title) <= 28 else title[:27] + "…"
                btn = Gtk.Button()
                btn.set_relief(Gtk.ReliefStyle.NONE)
                btn.get_style_context().add_class("fone-sidebar-item")
                btn.set_tooltip_text(f"{title}\n{url}")
                row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
                row_box.pack_start(_sym_icon(icon_name, Gtk.IconSize.MENU), False, False, 0)
                lbl = Gtk.Label(label=short, xalign=0.0)
                lbl.set_ellipsize(Pango.EllipsizeMode.END)
                row_box.pack_start(lbl, True, True, 0)
                btn.add(row_box)
                btn.set_can_focus(False)
                btn.connect("clicked", lambda _b, u=url: self._navigate_current(u))

                def on_side_press(_w, ev: Gdk.EventButton, u=url, t_title=title, m_mode=mode) -> bool:
                    if ev.button == 2:
                        self.open_tab(u, switch=True)
                        return True
                    if ev.button == 3:
                        m = Gtk.Menu()
                        mi1 = Gtk.MenuItem(label="Mở trong tab mới")
                        mi1.connect("activate", lambda _x: self.open_tab(u, switch=True))
                        m.append(mi1)
                        mi_cp = Gtk.MenuItem(label="Sao chép liên kết")
                        mi_cp.connect("activate", lambda _x: self.copy_to_clipboard(u, "Đã sao chép liên kết."))
                        m.append(mi_cp)
                        m.append(Gtk.SeparatorMenuItem())
                        if m_mode == "bookmarks":
                            mi_ed = Gtk.MenuItem(label="Sửa dấu trang…")
                            mi_ed.connect("activate", lambda _x: self._open_bookmark_editor(u, t_title))
                            m.append(mi_ed)
                            mi_del = Gtk.MenuItem(label="Xóa dấu trang")
                            mi_del.connect("activate", lambda _x: self._remove_bookmark_url(u))
                            m.append(mi_del)
                        else:
                            mi_bm = Gtk.MenuItem(label="Lưu vào dấu trang")
                            mi_bm.connect("activate", lambda _x: self.add_bookmark_direct(u, t_title))
                            m.append(mi_bm)
                            mi_del = Gtk.MenuItem(label="Xóa khỏi lịch sử")
                            mi_del.connect("activate", lambda _x: self._delete_history_item(u))
                            m.append(mi_del)
                        m.show_all()
                        m.popup_at_pointer(ev)
                        return True
                    return False

                btn.connect("button-press-event", on_side_press)
                self.sidebar_list_box.pack_start(btn, False, False, 0)

        self.sidebar_list_box.show_all()

    def _sync_bookmarks_bar_visibility(self) -> None:
        if bool(self.config.get("show_bookmarks_bar", True)):
            self.bookmarks_bar.show()
        else:
            self.bookmarks_bar.hide()

    def _set_show_bookmarks_bar(self, enabled: bool) -> None:
        self.config["show_bookmarks_bar"] = bool(enabled)
        save_config(self.config)
        self._sync_bookmarks_bar_visibility()
        self.show_floating_hint("Đã hiện thanh dấu trang (Ctrl+Shift+B)." if enabled else "Đã ẩn thanh dấu trang (Ctrl+Shift+B).")

    def refresh_bookmarks_bar(self) -> None:
        for child in list(self.bookmarks_box.get_children()):
            self.bookmarks_box.remove(child)
            child.destroy()

        saved = self.storage.list_bookmarks(24)
        items = saved if saved else self.config.get("quick_links", [])[:6]
        is_saved = bool(saved)

        for item in items:
            url = str(item.get("url") or "")
            title = str(item.get("title") or display_host(url))
            short = title if len(title) <= 22 else title[:21] + "…"
            btn = Gtk.Button()
            btn.set_relief(Gtk.ReliefStyle.NONE)
            btn.set_can_focus(False)
            btn.get_style_context().add_class("fone-bm-item")
            btn.set_tooltip_text(f"{title}\n{url}")

            inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            ico_img = Gtk.Image()
            if is_internal_url(url) and self.fone_mini_pixbuf is not None:
                ico_img.set_from_pixbuf(self.fone_mini_pixbuf)
            else:
                gp = self.get_globe_pixbuf()
                if gp is not None:
                    ico_img.set_from_pixbuf(gp)
                else:
                    ico_img.set_from_icon_name("web-browser-symbolic", Gtk.IconSize.MENU)
                self._load_cached_favicon_into(url, ico_img)
            inner.pack_start(ico_img, False, False, 0)
            inner.pack_start(Gtk.Label(label=short, xalign=0.0), False, False, 0)
            btn.add(inner)

            def on_press(_w, ev: Gdk.EventButton, u=url, t_title=title, saved_flag=is_saved) -> bool:
                if ev.button == 2:
                    self.open_tab(u, switch=True)
                    return True
                if ev.button == 3:
                    m = Gtk.Menu()
                    mi1 = Gtk.MenuItem(label="Mở trong tab mới")
                    mi1.connect("activate", lambda _x: self.open_tab(u, switch=True))
                    m.append(mi1)
                    mi_priv = Gtk.MenuItem(label="Mở ở cửa sổ Ẩn danh")
                    mi_priv.connect("activate", lambda _x: self.app_ref.open_new_window([u], is_private=True))
                    m.append(mi_priv)
                    mi_cp = Gtk.MenuItem(label="Sao chép liên kết")
                    mi_cp.connect("activate", lambda _x: self.copy_to_clipboard(u, "Đã sao chép liên kết."))
                    m.append(mi_cp)
                    m.append(Gtk.SeparatorMenuItem())
                    if saved_flag:
                        mi_edit = Gtk.MenuItem(label="Sửa dấu trang…")
                        mi_edit.connect("activate", lambda _x: self._open_bookmark_editor(u, t_title))
                        m.append(mi_edit)
                        mi2 = Gtk.MenuItem(label="Xóa khỏi thanh dấu trang")
                        mi2.connect("activate", lambda _x: self._remove_bookmark_url(u))
                        m.append(mi2)
                    else:
                        mi_pin = Gtk.MenuItem(label="Ghim cố định vào thanh dấu trang")
                        mi_pin.connect("activate", lambda _x: self.add_bookmark_direct(u, t_title))
                        m.append(mi_pin)
                    m.show_all()
                    m.popup_at_pointer(ev)
                    return True
                return False

            btn.connect("clicked", lambda _b, u=url: self._navigate_current(u))
            btn.connect("button-press-event", on_press)

            # Kéo thả trên nút Bookmark: sắp xếp thứ tự hoặc thả sang thanh tab/omnibox để mở
            btn.drag_source_set(
                Gdk.ModifierType.BUTTON1_MASK,
                _BM_DRAG_SRC_TARGETS,
                Gdk.DragAction.MOVE | Gdk.DragAction.COPY,
            )
            btn.connect("drag-data-get", self._on_bm_item_drag_data_get, url, title)
            btn.drag_dest_set(
                Gtk.DestDefaults.ALL,
                _BM_DROP_TARGETS,
                Gdk.DragAction.MOVE | Gdk.DragAction.COPY | Gdk.DragAction.LINK,
            )
            btn.connect("drag-motion", lambda w, *_a: (w.get_style_context().add_class("drop-hover"), True)[1])
            btn.connect("drag-leave", lambda w, *_a: w.get_style_context().remove_class("drop-hover"))
            btn.connect("drag-data-received", self._on_bm_item_drop_received, url)
            self.bookmarks_box.pack_start(btn, False, False, 0)

        if not is_saved:
            hint = Gtk.Label(label="· Kéo URL hoặc bấm ★ để ghim trang vào đây")
            hint.get_style_context().add_class("fone-bm-hint")
            self.bookmarks_box.pack_start(hint, False, False, 4)

        self.bookmarks_box.show_all()
        if self._sidebar_panel_mode == "bookmarks" and self.sidebar_panel.get_visible():
            self._populate_sidebar_panel("bookmarks")

    # ---- Kéo & Thả (Drag & Drop), Clipboard & Chỉnh sửa Dấu trang ----
    def copy_to_clipboard(self, text: str, toast: str = "Đã sao chép.") -> None:
        if not text:
            return
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        cb.set_text(text, -1)
        cb.store()
        self.show_floating_hint(toast)

    def find_tab_by_id(self, tab_id: str) -> Optional[BrowserTab]:
        for t in self.tabs:
            if t.tab_id == tab_id:
                return t
        return None

    def reorder_tab(self, src_tab: BrowserTab, dst_tab: BrowserTab) -> None:
        if src_tab not in self.tabs or dst_tab not in self.tabs or src_tab is dst_tab:
            return
        # Giữ nhóm tab ghim tách biệt với tab thường
        if src_tab.pinned != dst_tab.pinned:
            return
        self.tabs.remove(src_tab)
        dst_idx = self.tabs.index(dst_tab)
        self.tabs.insert(dst_idx, src_tab)
        for pos, t in enumerate(self.tabs):
            self.tabs_box.reorder_child(t.tab_widget, pos)
        self.tabs_box.reorder_child(self.btn_add_tab, len(self.tabs))
        self._relayout_tab_widths()

    def _extract_drop_url_title(self, selection: Gtk.SelectionData, info: int) -> Tuple[str, str]:
        if info == _DND_TAB:
            raw = selection.get_data() or b""
            t = self.find_tab_by_id(raw.decode("utf-8", errors="ignore").strip())
            if t and not is_internal_url(t.url):
                return t.url, t.title
            return "", ""
        if info == _DND_BOOKMARK:
            raw = selection.get_data() or b""
            u = raw.decode("utf-8", errors="ignore").strip()
            return u, display_host(u) if u else ""
        raw = selection.get_data() or b""
        uris = selection.get_uris() if info == _DND_URI_LIST else None
        txt = selection.get_text() if info in (_DND_TEXT, _DND_URI_LIST) else None
        return parse_dropped_url_payload(info == _DND_MOZ_URL, raw, txt, uris)

    def _on_url_drag_data_get(self, _w, _ctx, selection: Gtk.SelectionData, info: int, _time: int) -> None:
        tab = self.current_tab()
        if not tab or is_internal_url(tab.url):
            return
        if info == _DND_MOZ_URL:
            payload = f"{tab.url}\n{tab.title}".encode("utf-16-le")
            selection.set(selection.get_target(), 8, payload)
        elif info == _DND_URI_LIST:
            selection.set_uris([tab.url])
        else:
            selection.set_text(tab.url, -1)

    def _on_newtab_drop_received(
        self, _w, _ctx, _x: int, _y: int, selection: Gtk.SelectionData, info: int, _time: int
    ) -> None:
        url, title = self._extract_drop_url_title(selection, info)
        if url and not is_internal_url(url):
            self.open_tab(url, title=title or display_host(url), switch=True)

    def _on_omnibox_drop_received(
        self, widget: Gtk.Widget, _ctx, _x: int, _y: int, selection: Gtk.SelectionData, info: int, _time: int
    ) -> None:
        widget.get_style_context().remove_class("drop-hover")
        url, _title = self._extract_drop_url_title(selection, info)
        if url:
            self._navigate_current(url)

    def _on_bookmarks_bar_drop_received(
        self, widget: Gtk.Widget, _ctx, _x: int, _y: int, selection: Gtk.SelectionData, info: int, _time: int
    ) -> None:
        widget.get_style_context().remove_class("drop-hover")
        self.bookmarks_bar.get_style_context().remove_class("drop-hover")
        if info == _DND_BOOKMARK:
            return
        url, title = self._extract_drop_url_title(selection, info)
        if not url or is_internal_url(url):
            return
        cur = self.current_tab()
        if not title and cur and cur.url == url:
            title = cur.title
        self.add_bookmark_direct(url, title or display_host(url))

    def _on_bm_item_drag_data_get(
        self, _w, _ctx, selection: Gtk.SelectionData, info: int, _time: int, url: str, title: str
    ) -> None:
        if info == _DND_BOOKMARK:
            selection.set(selection.get_target(), 8, url.encode("utf-8"))
        elif info == _DND_MOZ_URL:
            selection.set(selection.get_target(), 8, f"{url}\n{title}".encode("utf-16-le"))
        elif info == _DND_URI_LIST:
            selection.set_uris([url])
        else:
            selection.set_text(url, -1)

    def _on_bm_item_drop_received(
        self,
        widget: Gtk.Widget,
        _ctx,
        _x: int,
        _y: int,
        selection: Gtk.SelectionData,
        info: int,
        _time: int,
        target_url: str,
    ) -> None:
        widget.get_style_context().remove_class("drop-hover")
        if info == _DND_BOOKMARK:
            raw = selection.get_data() or b""
            src_url = raw.decode("utf-8", errors="ignore").strip()
            if src_url and src_url != target_url:
                saved = [b["url"] for b in self.storage.list_bookmarks(100)]
                if src_url in saved and target_url in saved:
                    saved.remove(src_url)
                    idx = saved.index(target_url)
                    saved.insert(idx, src_url)
                    self.storage.reorder_bookmarks(saved)
                    self.refresh_bookmarks_bar()
            return
        url, title = self._extract_drop_url_title(selection, info)
        if url and not is_internal_url(url):
            cur = self.current_tab()
            if not title and cur and cur.url == url:
                title = cur.title
            self.add_bookmark_direct(url, title or display_host(url))

    def _on_bookmarks_bar_empty_press(self, _widget: Gtk.Widget, event: Gdk.EventButton) -> bool:
        if event.button != 3:
            return False
        m = Gtk.Menu()
        tab = self.current_tab()
        if tab and not is_internal_url(tab.url):
            mi_cur = Gtk.MenuItem(label="Đánh dấu trang hiện tại vào đây")
            mi_cur.connect("activate", lambda _x: self.add_bookmark_direct(tab.url, tab.title))
            m.append(mi_cur)
        mi_add = Gtk.MenuItem(label="Thêm dấu trang mới…")
        mi_add.connect("activate", lambda _x: self._open_bookmark_editor("", ""))
        m.append(mi_add)
        m.append(Gtk.SeparatorMenuItem())
        mi_hide = Gtk.MenuItem(label="Ẩn thanh dấu trang (Ctrl+Shift+B)")
        mi_hide.connect("activate", lambda _x: self._set_show_bookmarks_bar(False))
        m.append(mi_hide)
        m.show_all()
        m.popup_at_pointer(event)
        return True

    def _on_url_entry_populate_popup(self, _entry: Gtk.Entry, menu: Gtk.Menu) -> None:
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clip_text = (cb.wait_for_text() or "").strip()
        menu.prepend(Gtk.SeparatorMenuItem())
        tab = self.current_tab()
        if tab and not is_internal_url(tab.url):
            mi_copy = Gtk.MenuItem(label="Sao chép địa chỉ trang")
            mi_copy.connect("activate", lambda _m: self.copy_to_clipboard(tab.url, "Đã sao chép địa chỉ trang."))
            menu.prepend(mi_copy)
        if clip_text:
            mi_pg = Gtk.MenuItem(label="Dán và đi tới")
            mi_pg.connect("activate", lambda _m, txt=clip_text: self._navigate_current(txt))
            menu.prepend(mi_pg)
        menu.show_all()

    def _search_selected_text(self, wv: WebKit2.WebView) -> None:
        def on_js_done(view, res) -> None:
            try:
                js_res = view.evaluate_javascript_finish(res)
                selected = (js_res.to_string() if js_res is not None else "").strip()
                if selected:
                    target = normalize_input(selected, self.config.get("search_engine", "google"))
                    self.open_tab(target, switch=True)
            except Exception:
                pass

        try:
            wv.evaluate_javascript("window.getSelection().toString()", -1, None, None, None, on_js_done)
        except Exception:
            pass

    def add_bookmark_direct(self, url: str, title: str = "") -> None:
        clean_url = (url or "").strip()
        if not clean_url or is_internal_url(clean_url):
            return
        clean_title = (title or display_host(clean_url)).strip()
        added = self.storage.add_bookmark(clean_url, clean_title)
        self._bookmark_urls.add(clean_url)
        self._completions_dirty = True
        self.refresh_bookmarks_bar()
        cur = self.current_tab()
        if cur:
            self.sync_toolbar(cur)
        self.show_floating_hint(
            f"Đã ghim vào thanh dấu trang: {clean_title}" if added else f"Đã cập nhật dấu trang: {clean_title}"
        )

    def _open_bookmark_editor(self, old_url: str, old_title: str) -> None:
        is_new = not old_url
        dlg = Gtk.Dialog(
            title=("Thêm dấu trang mới" if is_new else "Sửa dấu trang"),
            transient_for=self,
            flags=Gtk.DialogFlags.MODAL,
        )
        dlg.add_button("Hủy", Gtk.ResponseType.CANCEL)
        dlg.add_button("Lưu", Gtk.ResponseType.OK)
        dlg.set_default_size(420, 150)

        area = dlg.get_content_area()
        area.set_border_width(14)
        area.set_spacing(10)

        grid = Gtk.Grid(column_spacing=10, row_spacing=10)
        lbl_t = Gtk.Label(label="Tên:", xalign=0.0)
        ent_t = Gtk.Entry()
        ent_t.set_hexpand(True)
        ent_t.set_text(old_title or "")
        ent_t.set_placeholder_text("VD: Cổng thông tin, GitHub...")

        lbl_u = Gtk.Label(label="Địa chỉ:", xalign=0.0)
        ent_u = Gtk.Entry()
        ent_u.set_hexpand(True)
        ent_u.set_text(old_url or "")
        ent_u.set_placeholder_text("https://...")
        ent_u.connect("activate", lambda _e: dlg.response(Gtk.ResponseType.OK))

        grid.attach(lbl_t, 0, 0, 1, 1)
        grid.attach(ent_t, 1, 0, 1, 1)
        grid.attach(lbl_u, 0, 1, 1, 1)
        grid.attach(ent_u, 1, 1, 1, 1)
        area.pack_start(grid, True, True, 0)
        area.show_all()

        if dlg.run() == Gtk.ResponseType.OK:
            new_title = ent_t.get_text().strip()
            raw_u = ent_u.get_text().strip()
            if raw_u:
                new_url = raw_u if raw_u.startswith(("http://", "https://")) else normalize_input(raw_u)
                if is_new:
                    self.add_bookmark_direct(new_url, new_title or display_host(new_url))
                else:
                    if self.storage.update_bookmark(old_url, new_title or display_host(new_url), new_url):
                        self._bookmark_urls.discard(old_url)
                        self._bookmark_urls.add(new_url)
                        self._completions_dirty = True
                        self.refresh_bookmarks_bar()
                        cur = self.current_tab()
                        if cur:
                            self.sync_toolbar(cur)
                        self.show_floating_hint("Đã cập nhật dấu trang.")
        dlg.destroy()

    def _delete_history_item(self, url: str) -> None:
        self.storage.delete_history_item(url)
        self._completions_dirty = True
        if self._sidebar_panel_mode == "history" and self.sidebar_panel.get_visible():
            self._populate_sidebar_panel("history")
        self.show_floating_hint("Đã xóa mục khỏi lịch sử.")

    def _remove_bookmark_url(self, url: str) -> None:
        if url in self._bookmark_urls:
            self.storage.remove_bookmark(url)
            self._bookmark_urls.discard(url)
            self._completions_dirty = True
            self.refresh_bookmarks_bar()
            cur = self.current_tab()
            if cur:
                self.sync_toolbar(cur)
            self.show_floating_hint("Đã xóa khỏi thanh dấu trang.")

    def _load_cached_favicon_into(self, url: str, target_img: Gtk.Image) -> None:
        if self.is_private or not url.startswith(("http://", "https://")):
            return
        try:
            db = self.web_context.get_favicon_database()
            if db is None:
                return

            def on_ready(fdb, res) -> None:
                try:
                    surf = fdb.get_favicon_finish(res)
                    if surf is None:
                        return
                    w, h = surf.get_width(), surf.get_height()
                    if w > 0 and h > 0:
                        pb = Gdk.pixbuf_get_from_surface(surf, 0, 0, w, h)
                        if pb is not None:
                            scaled = pb.scale_simple(15, 15, GdkPixbuf.InterpType.BILINEAR)
                            if scaled is not None:
                                target_img.set_from_pixbuf(scaled)
                except Exception:
                    pass

            db.get_favicon(url, None, on_ready)
        except Exception:
            pass

    def _toggle_dark_mode(self) -> None:
        nxt = not bool(self.config.get("dark_mode", True))
        self.config["dark_mode"] = nxt
        save_config(self.config)
        sc = self.get_style_context()
        if nxt:
            sc.add_class("fone-dark")
        else:
            sc.remove_class("fone-dark")
        try:
            gtk_settings = Gtk.Settings.get_default()
            if gtk_settings is not None:
                gtk_settings.set_property("gtk-application-prefer-dark-theme", nxt)
        except Exception:
            pass
        self.refresh_bookmarks_bar()
        for t in self.tabs:
            if is_internal_url(t.url) and not t.hibernated:
                t.load_url(t.url)
            elif not is_internal_url(t.url):
                t._set_default_favicon()

    def _set_adblock(self, enabled: bool) -> None:
        self.adblock_enabled = bool(enabled)
        self.config["adblock_enabled"] = self.adblock_enabled
        save_config(self.config)
        self._sync_shield_icon()
        for tab in self.tabs:
            tab.apply_runtime_settings()
        cur = self.current_tab()
        if cur and cur.webview and not is_internal_url(cur.url):
            cur.webview.reload()
        self.show_floating_hint("Đã bật chặn quảng cáo gốc." if self.adblock_enabled else "Đã tắt chặn quảng cáo.")

    def _sync_ram_badge_visibility(self) -> None:
        if bool(self.config.get("show_ram_badge", False)):
            self.btn_ram.show()
        else:
            self.btn_ram.hide()
        self._relayout_tab_widths()

    def _set_show_ram_badge(self, enabled: bool) -> None:
        self.config["show_ram_badge"] = bool(enabled)
        save_config(self.config)
        self._sync_ram_badge_visibility()
        if enabled:
            self._trigger_ram_measure_async()
        for t in self.tabs:
            if is_internal_url(t.url) and not t.hibernated:
                t.load_url("pod://newtab")

    def _toggle_lite_current(self) -> None:
        tab = self.current_tab()
        if not tab:
            return
        on = tab.toggle_lite_mode()
        self.show_floating_hint("Đã bật chế độ Siêu nhẹ cho tab này." if on else "Đã tắt chế độ Siêu nhẹ.")

    def _trigger_ram_measure_async(self, on_done=None) -> None:
        if self._ram_measuring:
            return
        self._ram_measuring = True

        def worker() -> None:
            try:
                snap = measure_browser_memory()
                GLib.idle_add(self._apply_ram_snapshot, snap, on_done)
            except Exception:
                GLib.idle_add(self._clear_ram_measuring)

        threading.Thread(target=worker, daemon=True).start()

    def _clear_ram_measuring(self) -> bool:
        self._ram_measuring = False
        return False

    def _apply_ram_snapshot(self, snap, on_done=None) -> bool:
        self._ram_measuring = False
        self.last_ram_mb = snap.total_mb
        hib = sum(1 for t in self.tabs if t.hibernated)
        self.btn_ram.set_label(f"{snap.total_mb:.0f} MB · {hib} ngủ" if hib else f"{snap.total_mb:.0f} MB")

        sc = self.btn_ram.get_style_context()
        for cls in ("fone-ram-ok", "fone-ram-warn", "fone-ram-high"):
            sc.remove_class(cls)
        if snap.total_mb < 300:
            sc.add_class("fone-ram-ok")
        elif snap.total_mb < 600:
            sc.add_class("fone-ram-warn")
        else:
            sc.add_class("fone-ram-high")
        if callable(on_done):
            try:
                on_done(snap.total_mb)
            except Exception:
                pass
        return False

    def _tick_ram_monitor(self) -> bool:
        # Khi thanh RAM đang ẩn, không chạy quét /proc định kỳ để giữ 0% độ trễ UI
        if not self.config.get("show_ram_badge", False):
            return True
        self._trigger_ram_measure_async()
        return True

    # ---- Autocomplete, Bookmark & Lịch sử ----
    def refresh_url_completions(self) -> None:
        self._completions_dirty = False

    def _toggle_bookmark(self) -> None:
        tab = self.current_tab()
        if not tab or is_internal_url(tab.url):
            return
        added = self.storage.toggle_bookmark(tab.url, tab.title)
        if added:
            self._bookmark_urls.add(tab.url)
        else:
            self._bookmark_urls.discard(tab.url)
        self.refresh_bookmarks_bar()
        self.refresh_url_completions()
        self.sync_toolbar(tab)
        self.show_floating_hint("Đã lưu vào thanh dấu trang." if added else "Đã bỏ khỏi dấu trang.")

    def _show_library_popover(self, button: Gtk.Widget, initial_page: int = 0) -> None:
        pop = Gtk.Popover.new(button)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_border_width(10)
        box.set_size_request(360, 360)

        nb = Gtk.Notebook()
        bm_scroll = Gtk.ScrolledWindow()
        bm_list = Gtk.ListBox()
        bms = self.storage.list_bookmarks(40)
        if not bms:
            bm_list.add(Gtk.Label(label="Chưa có trang nào được đánh dấu (Ctrl+D)."))
        for b in bms:
            row = Gtk.Button(label=f"{b['title'][:42]}\n{display_host(b['url'])}")
            row.set_relief(Gtk.ReliefStyle.NONE)
            row.set_alignment(0.0, 0.5)
            row.connect("clicked", lambda _w, u=b["url"]: (pop.popdown(), self.open_tab(u, switch=True)))
            bm_list.add(row)
        bm_scroll.add(bm_list)
        nb.append_page(bm_scroll, Gtk.Label(label="Bookmark"))

        hist_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        hist_scroll = Gtk.ScrolledWindow()
        hist_list = Gtk.ListBox()
        hist = self.storage.recent_history(40)
        if not hist:
            hist_list.add(Gtk.Label(label="Chưa có lịch sử duyệt web."))
        for h in hist:
            row = Gtk.Button(label=f"{h['title'][:44]}\n{display_host(h['url'])}")
            row.set_relief(Gtk.ReliefStyle.NONE)
            row.set_alignment(0.0, 0.5)
            row.connect("clicked", lambda _w, u=h["url"]: (pop.popdown(), self.open_tab(u, switch=True)))
            hist_list.add(row)
        hist_scroll.add(hist_list)
        hist_box.pack_start(hist_scroll, True, True, 0)

        btn_clear = Gtk.Button(label="Xóa toàn bộ lịch sử")
        btn_clear.connect("clicked", lambda _b: (self.storage.clear_history(), self.refresh_url_completions(), pop.popdown(), self.show_floating_hint("Đã xóa lịch sử.")))
        hist_box.pack_end(btn_clear, False, False, 0)
        nb.append_page(hist_box, Gtk.Label(label="Lịch sử"))

        box.pack_start(nb, True, True, 0)
        pop.add(box)
        box.show_all()
        if initial_page in (0, 1):
            nb.set_current_page(initial_page)
        pop.popup()

    # ---- Tìm kiếm trong trang & Zoom ----
    def _show_find_bar(self) -> None:
        self.find_bar.show_all()
        self.find_entry.grab_focus()
        self.find_entry.select_region(0, -1)

    def _hide_find_bar(self) -> None:
        self.find_bar.hide()
        tab = self.current_tab()
        if tab and tab.webview:
            tab.webview.get_find_controller().search_finish()
            tab.webview.grab_focus()

    def _on_find_key(self, _w: Gtk.Widget, event: Gdk.EventKey) -> bool:
        if event.keyval == Gdk.KEY_Escape:
            self._hide_find_bar()
            return True
        return False

    def _find_in_page(self, forward: bool = True) -> None:
        tab = self.current_tab()
        if not tab or not tab.webview:
            return
        q = self.find_entry.get_text()
        fc = tab.webview.get_find_controller()
        if not q:
            fc.search_finish()
            return
        opts = WebKit2.FindOptions.CASE_INSENSITIVE | WebKit2.FindOptions.WRAP_AROUND
        if not forward:
            opts |= WebKit2.FindOptions.BACKWARDS
        fc.search(q, opts, 200)

    def _adjust_zoom(self, delta: float) -> None:
        tab = self.current_tab()
        if not tab or not tab.webview:
            return
        tab.zoom_level = max(0.5, min(2.5, round(tab.zoom_level + delta, 2)))
        tab.webview.set_zoom_level(tab.zoom_level)
        self.sync_toolbar(tab)
        self.show_floating_hint(f"Thu phóng: {int(tab.zoom_level * 100)}%")

    def _reset_zoom(self) -> None:
        tab = self.current_tab()
        if not tab or not tab.webview:
            return
        tab.zoom_level = 1.0
        tab.webview.set_zoom_level(1.0)
        self.sync_toolbar(tab)
        self.show_floating_hint("Thu phóng: 100%")

    # ---- Quản lý Tải xuống (chuẩn Firefox: Hỏi nơi lưu, chọn thư mục, chuột phải trỏ tệp) ----
    def _default_download_dir(self) -> Path:
        d = Path(self.config.get("download_dir") or (Path.home() / "Downloads")).expanduser()
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _reveal_in_file_manager(self, file_path: str) -> None:
        """Mở trình quản lý tệp và trỏ/chọn sẵn đúng tệp đã tải (DBus FileManager1 + fallback)."""
        p = Path(file_path).expanduser() if file_path else self._default_download_dir()
        if p.is_file():
            uri = p.resolve().as_uri()
            # Ưu tiên DBus org.freedesktop.FileManager1.ShowItems (hỗ trợ Nemo/Linux Mint, Nautilus, Dolphin, Thunar)
            try:
                res = subprocess.run(
                    [
                        "gdbus", "call", "--session",
                        "--dest", "org.freedesktop.FileManager1",
                        "--object-path", "/org/freedesktop/FileManager1",
                        "--method", "org.freedesktop.FileManager1.ShowItems",
                        f"['{uri}']", "",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=2.5,
                )
                if res.returncode == 0:
                    return
            except Exception:
                pass
            try:
                subprocess.Popen(["xdg-open", str(p.parent)])
                return
            except Exception:
                pass
        elif p.parent.is_dir():
            try:
                subprocess.Popen(["xdg-open", str(p.parent)])
                return
            except Exception:
                pass
        else:
            try:
                subprocess.Popen(["xdg-open", str(self._default_download_dir())])
                return
            except Exception:
                pass
        self.show_floating_hint("Không mở được thư mục chứa tệp.")

    def _open_downloaded_file(self, entry: Dict) -> None:
        path = str(entry.get("path") or "")
        if not path or not Path(path).exists():
            self.show_floating_hint("Tệp không còn tồn tại (có thể đã bị xóa hoặc di chuyển).")
            return
        try:
            subprocess.Popen(["xdg-open", path])
        except Exception as exc:
            self.show_floating_hint(f"Không mở được tệp: {exc}")

    def _delete_downloaded_file(self, entry: Dict) -> None:
        path = str(entry.get("path") or "")
        if path and Path(path).exists():
            trashed = False
            try:
                r = subprocess.run(["gio", "trash", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
                trashed = (r.returncode == 0)
            except Exception:
                trashed = False
            if not trashed:
                try:
                    os.remove(path)
                except OSError as exc:
                    self.show_floating_hint(f"Không xóa được tệp: {exc}")
                    return
        self._remove_download_entry(entry)
        self.show_floating_hint(f"Đã xóa tệp: {entry.get('name', '')}")

    def _remove_download_entry(self, entry: Dict) -> None:
        if entry in self.downloads:
            self.downloads.remove(entry)
        if not self.is_private and entry.get("id"):
            self.storage.delete_download_record(int(entry["id"]))
        self._refresh_open_downloads_popover()

    def _clear_finished_downloads(self) -> None:
        active = [d for d in self.downloads if not d.get("done") and not d.get("failed") and not d.get("cancelled")]
        self.downloads = active
        if not self.is_private:
            self.storage.clear_downloads()
        self._refresh_open_downloads_popover()
        self.show_floating_hint("Đã xóa danh sách tải xuống.")

    def _choose_download_dir(self, source_tab: Optional[BrowserTab] = None) -> Optional[str]:
        dlg = Gtk.FileChooserDialog(
            title="Chọn thư mục lưu tệp tải xuống",
            parent=self,
            action=Gtk.FileChooserAction.SELECT_FOLDER,
        )
        dlg.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            "Chọn thư mục này", Gtk.ResponseType.OK,
        )
        try:
            dlg.set_current_folder(str(self._default_download_dir()))
        except Exception:
            pass
        resp = dlg.run()
        chosen = dlg.get_filename() if resp == Gtk.ResponseType.OK else None
        dlg.destroy()
        if chosen and os.path.isdir(chosen):
            self.config["download_dir"] = chosen
            save_config(self.config)
            self.show_floating_hint(f"Thư mục tải xuống mới: {chosen}")
            js_dir = json.dumps(chosen, ensure_ascii=False)
            for t in self.tabs:
                if (t.url or "").strip().lower() in ("pod://settings", "fone://settings") and t.webview is not None:
                    try:
                        t.webview.run_javascript(f"if(window.__podUpdateDownloadDir){{window.__podUpdateDownloadDir({js_dir});}}", None, None, None)
                    except Exception:
                        pass
            self._refresh_open_downloads_popover()
            return chosen
        return None

    def _refresh_open_downloads_popover(self) -> None:
        w = self._dl_popover_widgets
        if not w:
            return
        pop = w.get("popover")
        if pop is None or not pop.get_visible():
            self._dl_popover_widgets = None
            return
        builder = w.get("rebuild")
        if callable(builder):
            try:
                builder()
            except Exception:
                pass

    def _on_download_started(self, _ctx: WebKit2.WebContext, dl: WebKit2.Download) -> None:
        dl_dir = self._default_download_dir()
        req_uri = ""
        try:
            req = dl.get_request()
            if req is not None:
                req_uri = req.get_uri() or ""
        except Exception:
            req_uri = ""

        entry: Dict = {
            "id": 0,
            "name": "Đang chuẩn bị…",
            "path": "",
            "url": req_uri,
            "total_bytes": 0,
            "received_bytes": 0,
            "progress": 0.0,
            "done": False,
            "failed": False,
            "cancelled": False,
            "_dl": dl,
        }
        self.downloads.insert(0, entry)
        self.downloads = self.downloads[:30]

        def on_decide_dest(download: WebKit2.Download, suggested: str) -> bool:
            safe_name = os.path.basename(unquote(suggested or "download.bin").replace("\\", "/")).strip() or "download.bin"
            dest: Optional[Path] = None

            if bool(self.config.get("download_ask_where", False)):
                dlg = Gtk.FileChooserDialog(
                    title="Lưu tệp tải xuống",
                    parent=self,
                    action=Gtk.FileChooserAction.SAVE,
                )
                dlg.add_buttons(
                    Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                    "Lưu tệp", Gtk.ResponseType.ACCEPT,
                )
                dlg.set_do_overwrite_confirmation(True)
                try:
                    dlg.set_current_folder(str(dl_dir))
                except Exception:
                    pass
                dlg.set_current_name(safe_name)
                resp = dlg.run()
                picked = dlg.get_filename() if resp == Gtk.ResponseType.ACCEPT else None
                dlg.destroy()
                if not picked:
                    entry["cancelled"] = True
                    entry["_dl"] = None
                    if entry in self.downloads:
                        self.downloads.remove(entry)
                    try:
                        download.cancel()
                    except Exception:
                        pass
                    self._refresh_open_downloads_popover()
                    return True
                dest = Path(picked)
                dest.parent.mkdir(parents=True, exist_ok=True)
            else:
                dest = unique_download_path(dl_dir, safe_name)

            entry["name"] = dest.name
            entry["path"] = str(dest)
            try:
                resp_obj = download.get_response()
                if resp_obj is not None:
                    entry["total_bytes"] = int(resp_obj.get_content_length() or 0)
            except Exception:
                pass
            if not self.is_private:
                entry["id"] = self.storage.record_download(
                    entry["name"], entry["path"], entry["url"], entry["total_bytes"], status="downloading"
                )
            download.set_destination(dest.as_uri())
            self.show_floating_hint(f"Đang tải: {dest.name}")
            self._refresh_open_downloads_popover()
            return True

        def on_prog(download: WebKit2.Download, _pspec) -> None:
            entry["progress"] = float(download.get_estimated_progress() or 0.0)
            try:
                entry["received_bytes"] = int(download.get_received_data_length() or 0)
            except Exception:
                pass
            self._refresh_open_downloads_popover()

        def on_finished(_download: WebKit2.Download) -> None:
            if entry.get("cancelled") or entry.get("failed"):
                return
            entry["done"] = True
            entry["progress"] = 1.0
            entry["_dl"] = None
            try:
                if entry["path"] and Path(entry["path"]).is_file():
                    entry["total_bytes"] = Path(entry["path"]).stat().st_size
            except OSError:
                pass
            if not self.is_private and entry.get("id"):
                self.storage.update_download(int(entry["id"]), total_bytes=entry["total_bytes"], status="done")
            self.show_floating_hint(f"Đã tải xong: {entry['name']}")
            self._refresh_open_downloads_popover()

        def on_failed(_download: WebKit2.Download, _err) -> None:
            if entry.get("cancelled"):
                return
            entry["failed"] = True
            entry["_dl"] = None
            if not self.is_private and entry.get("id"):
                self.storage.update_download(int(entry["id"]), status="failed")
            self.show_floating_hint(f"Tải thất bại: {entry['name']}")
            self._refresh_open_downloads_popover()

        dl.connect("decide-destination", on_decide_dest)
        dl.connect("notify::estimated-progress", on_prog)
        dl.connect("finished", on_finished)
        dl.connect("failed", on_failed)

    def _show_download_item_context_menu(self, entry: Dict, event: Gdk.EventButton, pop: Gtk.Popover) -> None:
        menu = Gtk.Menu()
        path = str(entry.get("path") or "")
        url = str(entry.get("url") or "")
        file_exists = bool(path and Path(path).exists())
        in_progress = (not entry.get("done") and not entry.get("failed") and not entry.get("cancelled") and entry.get("_dl") is not None)

        def add_mi(label: str, cb, sensitive: bool = True) -> None:
            mi = Gtk.MenuItem(label=label)
            mi.set_sensitive(sensitive)
            mi.connect("activate", lambda _m: cb())
            menu.append(mi)

        if in_progress:
            def _cancel():
                entry["cancelled"] = True
                try:
                    entry["_dl"].cancel()
                except Exception:
                    pass
                entry["_dl"] = None
                if not self.is_private and entry.get("id"):
                    self.storage.update_download(int(entry["id"]), status="cancelled")
                self._refresh_open_downloads_popover()
            add_mi("Hủy tải xuống", _cancel)
        else:
            add_mi("Mở tệp", lambda: (pop.popdown(), self._open_downloaded_file(entry)), sensitive=file_exists)
            add_mi("Hiển thị trong thư mục", lambda: (pop.popdown(), self._reveal_in_file_manager(path)), sensitive=bool(path))

        if url:
            add_mi("Tải lại tệp này", lambda: (pop.popdown(), self.open_tab(url, switch=False)))
            add_mi("Sao chép liên kết tải xuống", lambda: self.copy_to_clipboard(url, "Đã sao chép liên kết tải xuống."))
        if path:
            add_mi("Sao chép đường dẫn tệp", lambda: self.copy_to_clipboard(path, "Đã sao chép đường dẫn tệp."))

        menu.append(Gtk.SeparatorMenuItem())
        add_mi("Xóa khỏi danh sách", lambda: self._remove_download_entry(entry))
        if file_exists and not in_progress:
            add_mi("Xóa tệp khỏi máy tính", lambda: self._delete_downloaded_file(entry))

        menu.show_all()
        menu.popup_at_pointer(event)

    def _show_downloads_popover(self, button: Gtk.Widget) -> None:
        pop = Gtk.Popover.new(button)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        outer.set_border_width(12)
        outer.set_size_request(385, -1)

        # Đầu popover: Tiêu đề + Xóa danh sách + Cài đặt tải xuống
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        t = Gtk.Label(label="Tệp tải xuống")
        t.set_xalign(0.0)
        t.get_style_context().add_class("fone-pop-title")
        hdr.pack_start(t, True, True, 0)

        btn_clear = Gtk.Button(label="Xóa DS")
        btn_clear.set_relief(Gtk.ReliefStyle.NONE)
        btn_clear.set_can_focus(False)
        btn_clear.get_style_context().add_class("fone-pop-btn")
        btn_clear.set_tooltip_text("Xóa các tệp đã hoàn tất khỏi danh sách (không xóa file trên máy)")
        btn_clear.connect("clicked", lambda _b: self._clear_finished_downloads())
        hdr.pack_end(btn_clear, False, False, 0)

        btn_cfg = Gtk.Button()
        btn_cfg.set_image(_sym_icon("preferences-system-symbolic", Gtk.IconSize.MENU))
        btn_cfg.set_relief(Gtk.ReliefStyle.NONE)
        btn_cfg.set_can_focus(False)
        btn_cfg.get_style_context().add_class("fone-dl-icon-btn")
        btn_cfg.set_tooltip_text("Mở Cài đặt Tải xuống")
        btn_cfg.connect("clicked", lambda _b: (pop.popdown(), self._open_settings_dialog()))
        hdr.pack_end(btn_cfg, False, False, 0)
        outer.pack_start(hdr, False, False, 0)

        # Danh sách cuộn các tệp tải xuống
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(140)
        scroll.set_max_content_height(310)
        scroll.set_propagate_natural_height(True)
        list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        scroll.add(list_box)
        outer.pack_start(scroll, True, True, 0)

        outer.pack_start(Gtk.Separator(), False, False, 2)

        # Công tắc nhanh "Luôn hỏi nơi lưu trước khi tải"
        row_ask = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row_ask.pack_start(Gtk.Label(label="Luôn hỏi nơi lưu trước khi tải", xalign=0.0), True, True, 0)
        sw_ask = Gtk.Switch()
        sw_ask.set_active(bool(self.config.get("download_ask_where", False)))
        row_ask.pack_end(sw_ask, False, False, 0)
        outer.pack_start(row_ask, False, False, 0)

        # Dòng hiển thị thư mục lưu mặc định
        lbl_dir = Gtk.Label()
        lbl_dir.set_xalign(0.0)
        lbl_dir.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        lbl_dir.get_style_context().add_class("fone-pop-sub")
        outer.pack_start(lbl_dir, False, False, 0)

        def _sync_dir_label() -> None:
            d = str(self._default_download_dir())
            if bool(self.config.get("download_ask_where", False)):
                lbl_dir.set_text(f"Hỏi mỗi lần tải · Mặc định: {d}")
            else:
                lbl_dir.set_text(f"Lưu vào: {d}")

        def _on_ask_toggled(_w, state: bool) -> bool:
            self.config["download_ask_where"] = bool(state)
            save_config(self.config)
            _sync_dir_label()
            return False

        sw_ask.connect("state-set", _on_ask_toggled)
        _sync_dir_label()

        # Hàng nút dưới cùng: Đổi thư mục… | Mở thư mục
        foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        btn_pick = Gtk.Button(label="Đổi thư mục…")
        btn_pick.connect("clicked", lambda _b: (pop.popdown(), self._choose_download_dir()))
        btn_open_dir = Gtk.Button(label="Mở thư mục")
        btn_open_dir.get_style_context().add_class("fone-pop-primary")
        btn_open_dir.connect(
            "clicked",
            lambda _b: (
                pop.popdown(),
                subprocess.Popen(["xdg-open", str(self._default_download_dir())]),
            ),
        )
        foot.pack_start(btn_pick, True, True, 0)
        foot.pack_start(btn_open_dir, True, True, 0)
        outer.pack_end(foot, False, False, 0)

        def _rebuild_list() -> None:
            for ch in list(list_box.get_children()):
                list_box.remove(ch)
                ch.destroy()
            _sync_dir_label()

            if not self.downloads:
                empty = Gtk.Label(label="Chưa có tệp nào tải xuống.\nChuột phải vào tệp để mở thư mục, tải lại hoặc xóa.")
                empty.set_justify(Gtk.Justification.CENTER)
                empty.set_line_wrap(True)
                empty.get_style_context().add_class("fone-pop-sub")
                empty.set_margin_top(26)
                empty.set_margin_bottom(26)
                list_box.pack_start(empty, True, True, 0)
                list_box.show_all()
                return

            for entry in self.downloads[:15]:
                ev = Gtk.EventBox()
                ev.set_visible_window(True)
                ev.get_style_context().add_class("fone-dl-row")

                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)

                name_lbl = Gtk.Label(label=entry.get("name") or "download")
                name_lbl.set_xalign(0.0)
                name_lbl.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
                name_lbl.get_style_context().add_class("fone-dl-name")
                info.pack_start(name_lbl, False, False, 0)

                path = str(entry.get("path") or "")
                exists = bool(path and Path(path).exists())
                in_prog = (not entry.get("done") and not entry.get("failed") and not entry.get("cancelled") and entry.get("_dl") is not None)

                if in_prog:
                    pct = int(round(float(entry.get("progress") or 0.0) * 100))
                    recv_s = format_file_size(entry.get("received_bytes"))
                    tot_s = format_file_size(entry.get("total_bytes"))
                    sz = f"{recv_s} / {tot_s}" if (recv_s and tot_s) else (recv_s or "")
                    meta_text = f"Đang tải {pct}%{(' · ' + sz) if sz else ''}"
                elif entry.get("cancelled"):
                    meta_text = "Đã hủy"
                elif entry.get("failed"):
                    meta_text = "Tải thất bại"
                elif not exists:
                    meta_text = "Tệp đã bị xóa hoặc di chuyển"
                else:
                    sz = format_file_size(entry.get("total_bytes"))
                    meta_text = f"Hoàn tất{(' · ' + sz) if sz else ''} · Nhấp mở · Chuột phải tùy chọn"

                meta_lbl = Gtk.Label(label=meta_text)
                meta_lbl.set_xalign(0.0)
                meta_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                meta_lbl.get_style_context().add_class("fone-dl-meta")
                info.pack_start(meta_lbl, False, False, 0)

                if in_prog:
                    pb = Gtk.ProgressBar()
                    pb.set_fraction(max(0.0, min(1.0, float(entry.get("progress") or 0.0))))
                    info.pack_start(pb, False, False, 2)

                row.pack_start(info, True, True, 0)

                if in_prog:
                    btn_x = Gtk.Button()
                    btn_x.set_image(_sym_icon("process-stop-symbolic", Gtk.IconSize.MENU))
                    btn_x.set_relief(Gtk.ReliefStyle.NONE)
                    btn_x.set_can_focus(False)
                    btn_x.get_style_context().add_class("fone-dl-icon-btn")
                    btn_x.set_tooltip_text("Hủy tải xuống")
                    def _do_cancel(_b, e=entry):
                        e["cancelled"] = True
                        try:
                            if e.get("_dl"):
                                e["_dl"].cancel()
                        except Exception:
                            pass
                        e["_dl"] = None
                        if not self.is_private and e.get("id"):
                            self.storage.update_download(int(e["id"]), status="cancelled")
                        self._refresh_open_downloads_popover()
                    btn_x.connect("clicked", _do_cancel)
                    row.pack_end(btn_x, False, False, 0)
                else:
                    btn_dir = Gtk.Button()
                    btn_dir.set_image(_sym_icon("folder-open-symbolic", Gtk.IconSize.MENU))
                    btn_dir.set_relief(Gtk.ReliefStyle.NONE)
                    btn_dir.set_can_focus(False)
                    btn_dir.get_style_context().add_class("fone-dl-icon-btn")
                    btn_dir.set_tooltip_text("Hiển thị trong thư mục (trỏ tới tệp)")
                    btn_dir.connect("clicked", lambda _b, p=path: (pop.popdown(), self._reveal_in_file_manager(p)))
                    row.pack_end(btn_dir, False, False, 0)

                ev.add(row)

                def _on_row_press(_w, event, e=entry, ip=in_prog):
                    if event.button == 3:
                        self._show_download_item_context_menu(e, event, pop)
                        return True
                    if event.button == 1 and not ip:
                        pop.popdown()
                        self._open_downloaded_file(e)
                        return True
                    return False

                ev.connect("button-press-event", _on_row_press)
                ev.set_tooltip_text(path or entry.get("url") or entry.get("name") or "")
                list_box.pack_start(ev, False, False, 0)

            list_box.show_all()

        self._dl_popover_widgets = {"popover": pop, "rebuild": _rebuild_list}
        pop.connect("closed", lambda _p: setattr(self, "_dl_popover_widgets", None))
        _rebuild_list()

        pop.add(outer)
        outer.show_all()
        pop.popup()


    # ---- Trang Cài đặt đầy đủ dạng Tab (fone://settings chuẩn Firefox about:preferences) ----
    def _open_settings_dialog(self) -> None:
        for t in self.tabs:
            if (t.url or "").strip().lower() in ("pod://settings", "fone://settings"):
                self.select_tab(t)
                if t.webview is not None:
                    t.load_url("pod://settings")
                return
        self.open_tab("pod://settings", title="Cài đặt", switch=True)

    def handle_settings_message(self, payload: Dict, source_tab: BrowserTab) -> None:
        msg_type = payload.get("type")
        if msg_type == "set":
            key = str(payload.get("key") or "")
            val = payload.get("value")
            if key == "dark_mode":
                want = bool(val)
                if bool(self.config.get("dark_mode", True)) != want:
                    self._toggle_dark_mode()
                return
            if key == "show_bookmarks_bar":
                self._set_show_bookmarks_bar(bool(val))
                return
            if key == "show_sidebar_rail":
                self._set_show_sidebar_rail(bool(val))
                return
            if key == "show_ram_badge":
                self._set_show_ram_badge(bool(val))
                return
            if key == "adblock_enabled":
                self._set_adblock(bool(val))
                return
            if key in ("eco_ram_mode", "block_autoplay", "restore_session", "download_ask_where"):
                self.config[key] = bool(val)
                save_config(self.config)
                if key != "download_ask_where":
                    for tab in self.tabs:
                        tab.apply_runtime_settings()
                return
            if key == "download_dir":
                d = str(val or "").strip()
                if d:
                    self.config["download_dir"] = d
                    save_config(self.config)
                return
            if key == "hibernate_minutes":
                self.config["hibernate_minutes"] = max(0, min(120, int(val or 0)))
                save_config(self.config)
                return
            if key in ("search_engine", "homepage"):
                self.config[key] = str(val or "").strip() or ("google" if key == "search_engine" else "pod://newtab")
                save_config(self.config)
                for t in self.tabs:
                    if (t.url or "").strip().lower() in ("pod://newtab", "fone://newtab") and not t.hibernated:
                        t.load_url("pod://newtab")
                return
        elif msg_type == "action":
            act = str(payload.get("action") or "")
            if act == "hibernate_now":
                self.hibernate_background_tabs(notify=True)
            elif act == "clear_cache":
                try:
                    self.web_context.clear_cache()
                except Exception:
                    pass
                self.show_floating_hint("Đã xóa bộ nhớ đệm (Cache) WebKit.")
            elif act == "clear_history":
                self.storage.clear_history()
                self._completions_dirty = True
                if self._sidebar_panel_mode == "history" and self.sidebar_panel.get_visible():
                    self._populate_sidebar_panel("history")
                self.show_floating_hint("Đã xóa toàn bộ lịch sử duyệt web.")
            elif act == "check_updates":
                self._check_updates_interactive(self)
            elif act == "open_private":
                self.app_ref.open_new_window(is_private=True)
            elif act == "choose_download_dir":
                self._choose_download_dir(source_tab)
            elif act == "open_download_dir":
                try:
                    subprocess.Popen(["xdg-open", str(self._default_download_dir())])
                except Exception:
                    pass

    def _create_update_progress_dialog(self, parent: Gtk.Window, title: str, subtitle: str) -> Dict:
        dlg = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        dlg.set_title("Cập nhật Pod")
        dlg.set_transient_for(parent)
        dlg.set_modal(True)
        dlg.set_resizable(False)
        dlg.set_deletable(False)
        dlg.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        dlg.set_default_size(400, 130)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        outer.set_border_width(18)

        head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        spinner = Gtk.Spinner()
        spinner.start()
        lbl_title = Gtk.Label()
        lbl_title.set_markup(f"<b>{GLib.markup_escape_text(title)}</b>")
        lbl_title.set_xalign(0.0)
        lbl_title.set_line_wrap(True)
        head.pack_start(spinner, False, False, 0)
        head.pack_start(lbl_title, True, True, 0)
        outer.pack_start(head, False, False, 0)

        pbar = Gtk.ProgressBar()
        pbar.set_show_text(True)
        pbar.set_text("Đang xử lý…")
        outer.pack_start(pbar, False, False, 2)

        lbl_sub = Gtk.Label(label=subtitle)
        lbl_sub.set_xalign(0.0)
        lbl_sub.set_line_wrap(True)
        lbl_sub.get_style_context().add_class("fone-pop-sub")
        outer.pack_start(lbl_sub, False, False, 0)

        dlg.add(outer)
        dlg.show_all()

        state: Dict = {"win": dlg, "title": lbl_title, "sub": lbl_sub, "pbar": pbar, "spinner": spinner, "pulse_id": 0, "pulsing": True}

        def pulse_tick() -> bool:
            if not state["pulsing"] or not dlg.get_visible():
                state["pulse_id"] = 0
                return False
            pbar.pulse()
            return True

        state["pulse_id"] = GLib.timeout_add(90, pulse_tick)
        return state

    def _update_progress_dialog(self, st: Dict, title: Optional[str] = None, subtitle: Optional[str] = None, fraction: Optional[float] = None, text: Optional[str] = None) -> bool:
        win = st.get("win")
        if not win or not win.get_visible():
            return False
        if title is not None:
            st["title"].set_markup(f"<b>{GLib.markup_escape_text(title)}</b>")
        if subtitle is not None:
            st["sub"].set_text(subtitle)
        pbar: Gtk.ProgressBar = st["pbar"]
        if fraction is not None and fraction >= 0.0:
            st["pulsing"] = False
            pbar.set_fraction(max(0.0, min(1.0, fraction)))
            pbar.set_text(text or f"{int(fraction * 100)}%")
        else:
            st["pulsing"] = True
            if text is not None:
                pbar.set_text(text)
            if not st.get("pulse_id"):
                def pulse_tick() -> bool:
                    if not st["pulsing"] or not win.get_visible():
                        st["pulse_id"] = 0
                        return False
                    pbar.pulse()
                    return True
                st["pulse_id"] = GLib.timeout_add(90, pulse_tick)
        return False

    def _close_progress_dialog(self, st: Optional[Dict]) -> None:
        if not st:
            return
        st["pulsing"] = False
        pid = st.get("pulse_id", 0)
        if pid:
            try:
                GLib.source_remove(pid)
            except Exception:
                pass
            st["pulse_id"] = 0
        try:
            st["spinner"].stop()
            st["win"].destroy()
        except Exception:
            pass

    def _check_updates_interactive(self, parent: Gtk.Window) -> None:
        loading = self._create_update_progress_dialog(
            parent,
            "Đang kiểm tra cập nhật Pod…",
            "Đang kết nối tới máy chủ phát hành, vui lòng chờ giây lát.",
        )

        def worker() -> None:
            try:
                info = fetch_latest_release()
                GLib.idle_add(self._on_update_checked, parent, loading, info, None)
            except Exception as exc:
                GLib.idle_add(self._on_update_checked, parent, loading, None, str(exc))

        threading.Thread(target=worker, daemon=True).start()

    def _on_update_checked(self, parent: Gtk.Window, loading: Dict, info: Optional[Dict], err: Optional[str]) -> bool:
        self._close_progress_dialog(loading)
        if err or not info:
            md = Gtk.MessageDialog(
                transient_for=parent,
                flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.INFO,
                buttons=Gtk.ButtonsType.OK,
                text="Không kiểm tra được cập nhật Pod",
            )
            md.format_secondary_text(f"{err or 'Lỗi mạng'}\nBạn có thể kiểm tra tại: {DOWNLOAD_PAGE}")
            md.run()
            md.destroy()
            return False

        if not info.get("update_available"):
            md = Gtk.MessageDialog(
                transient_for=parent,
                flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.INFO,
                buttons=Gtk.ButtonsType.OK,
                text=f"Pod đã là bản mới nhất (v{info['current_version']})",
            )
            md.format_secondary_text("Chưa có phiên bản mới hơn.")
            md.run()
            md.destroy()
            return False

        md = Gtk.MessageDialog(
            transient_for=parent,
            flags=Gtk.DialogFlags.MODAL,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text=f"Đã có Pod v{info['latest_version']}!",
        )
        md.format_secondary_text(
            f"Phiên bản hiện tại: v{info['current_version']}.\nBạn có muốn tải và cài đặt tự động ngay bây giờ không?"
        )
        resp = md.run()
        md.destroy()
        if resp == Gtk.ResponseType.YES:
            asset = info.get("asset")
            if asset:
                prog = self._create_update_progress_dialog(
                    parent,
                    f"Đang tải Pod v{info['latest_version']}…",
                    f"Tệp: {asset['name']}",
                )

                def on_dl_progress(received: int, total: int) -> None:
                    if total > 0:
                        frac = min(1.0, received / total)
                        kb_r = received / 1024.0
                        kb_t = total / 1024.0
                        GLib.idle_add(
                            self._update_progress_dialog,
                            prog,
                            f"Đang tải Pod v{info['latest_version']}…",
                            f"{asset['name']} ({kb_r:.0f} / {kb_t:.0f} KB)",
                            frac,
                            f"{int(frac * 100)}%",
                        )
                    else:
                        GLib.idle_add(
                            self._update_progress_dialog,
                            prog,
                            f"Đang tải Pod v{info['latest_version']}…",
                            f"Đã tải {received / 1024.0:.0f} KB…",
                            None,
                            "Đang tải…",
                        )

                def dl_worker() -> None:
                    try:
                        p = download_deb(asset, on_progress=on_dl_progress)
                        GLib.idle_add(
                            self._update_progress_dialog,
                            prog,
                            f"Đang cài đặt Pod v{info['latest_version']}…",
                            "Đang cài đặt gói cập nhật & các thành phần hỗ trợ.\nVui lòng nhập mật khẩu quản trị nếu hệ thống yêu cầu.",
                            None,
                            "Đang cài đặt…",
                        )
                        ok, msg = install_deb(p)
                        GLib.idle_add(self._on_update_installed, parent, prog, ok, msg, info["latest_version"])
                    except Exception as exc:
                        GLib.idle_add(self._on_update_installed, parent, prog, False, f"Lỗi cập nhật: {exc}", info["latest_version"])

                threading.Thread(target=dl_worker, daemon=True).start()
            else:
                self.open_tab(info.get("release_url") or DOWNLOAD_PAGE, switch=True)
        return False

    def _on_update_installed(self, parent: Gtk.Window, prog: Dict, ok: bool, msg: str, latest: str) -> bool:
        self._close_progress_dialog(prog)
        if ok:
            md = Gtk.MessageDialog(
                transient_for=parent,
                flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.INFO,
                buttons=Gtk.ButtonsType.NONE,
                text=f"Đã cập nhật Pod v{latest} thành công!",
            )
            md.format_secondary_text("Khởi động lại Pod ngay để áp dụng phiên bản mới.")
            md.add_button("Để sau", Gtk.ResponseType.CANCEL)
            md.add_button("Khởi động lại ngay", Gtk.ResponseType.ACCEPT)
            resp = md.run()
            md.destroy()
            if resp == Gtk.ResponseType.ACCEPT:
                try:
                    launcher = "/usr/bin/fone" if Path("/usr/bin/fone").is_file() else str(ROOT_DIR / "fone")
                    subprocess.Popen([launcher], start_new_session=True)
                except Exception:
                    pass
                self.app_ref.quit()
        else:
            md = Gtk.MessageDialog(
                transient_for=parent,
                flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.WARNING,
                buttons=Gtk.ButtonsType.OK,
                text="Cập nhật Pod",
            )
            md.format_secondary_text(msg)
            md.run()
            md.destroy()
        return False

    def _on_window_close(self, _win: Gtk.Widget, _event: Gdk.Event) -> bool:
        if self._ram_timer_id:
            GLib.source_remove(self._ram_timer_id)
            self._ram_timer_id = 0
        if self._hib_timer_id:
            GLib.source_remove(self._hib_timer_id)
            self._hib_timer_id = 0
        if self._hint_timer_id:
            GLib.source_remove(self._hint_timer_id)
            self._hint_timer_id = 0

        if not self.is_private and self.config.get("restore_session", True):
            cur = self.current_tab()
            session_data = [
                {"url": t.url, "title": t.title, "active": (t is cur)}
                for t in self.tabs
                if t.url
            ]
            self.storage.save_session(session_data)

        # Chủ động dừng và hủy mọi WebView trước khi đóng cửa sổ để giải phóng sạch tiến trình WebKit & DMABuf
        for tab in list(self.tabs):
            tab.stop_dubbing()
            if tab.pip_window is not None:
                tab.exit_pip(restore_focus=False)
            if tab.webview is not None:
                try:
                    tab.webview.stop_loading()
                    if tab.webview.get_parent() is tab.container:
                        tab.container.remove(tab.webview)
                    tab.webview.destroy()
                except Exception:
                    pass
                tab.webview = None

        # Nếu là cửa sổ cuối cùng -> yêu cầu Gtk.Application thoát gọn ngay + watchdog dự phòng tránh zombie 100% CPU
        remaining = [w for w in self.app_ref.get_windows() if w is not self]
        if not remaining:
            GLib.idle_add(self.app_ref.quit)
            watchdog = threading.Timer(2.5, lambda: os._exit(0))
            watchdog.daemon = True
            watchdog.start()
        return False


class FoneApplication(Gtk.Application):
    def __init__(self, initial_urls: Optional[List[str]] = None) -> None:
        super().__init__(application_id="vn.fone.browser", flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.initial_urls = initial_urls or []
        self.config = load_config()
        self.storage = BrowserStorage()
        self._css_loaded = False

    def _load_css(self) -> None:
        if self._css_loaded:
            return
        css_path = Path(__file__).resolve().parent / "styles.css"
        if css_path.is_file():
            provider = Gtk.CssProvider()
            provider.load_from_path(str(css_path))
            Gtk.StyleContext.add_provider_for_screen(
                Gdk.Screen.get_default(),
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )
        self._css_loaded = True

    def do_activate(self) -> None:
        self._load_css()
        win = self.get_active_window()
        if win is not None and isinstance(win, FoneWindow):
            if self.initial_urls:
                for u in self.initial_urls:
                    win.open_tab(normalize_input(u, self.config.get("search_engine", "google")), switch=True)
                self.initial_urls = []
            win.present()
            return
        self.open_new_window(initial_urls=self.initial_urls, is_private=False)
        self.initial_urls = []

    def open_new_window(
        self, initial_urls: Optional[List[str]] = None, is_private: bool = False
    ) -> FoneWindow:
        self._load_css()
        win = FoneWindow(self, initial_urls=initial_urls, is_private=is_private)
        win.show_all()
        return win

    def do_shutdown(self) -> None:
        try:
            self.storage.close()
        except Exception:
            pass
        Gtk.Application.do_shutdown(self)
        # Bộ giám sát thoát an toàn (1.2s): chặn triệt để lỗi treo EGL/DMABuf atexit của WebKitGTK 2.52 gây zombie 100% CPU
        watchdog = threading.Timer(1.2, lambda: os._exit(0))
        watchdog.daemon = True
        watchdog.start()


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    urls = [a for a in args if not a.startswith("-")]
    app = FoneApplication(initial_urls=urls)
    return app.run([])

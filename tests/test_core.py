"""Kiểm thử lõi Fone Browser (URL, SQLite Storage, AdBlock rules, RAM monitor, Start Page)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fone_browser.adblock import BLOCKED_DOMAINS, build_content_blocker_json, build_content_blocker_rules
from fone_browser.config import DEFAULT_CONFIG, load_config, save_config
from fone_browser.media_tune import build_gst_feature_rank
from fone_browser.ram_monitor import measure_browser_memory
from fone_browser.settings_page import render_settings_html
from fone_browser.start_page import render_newtab_html
from fone_browser.storage import BrowserStorage
from fone_browser import updater
from fone_browser.url_utils import display_host, is_internal_url, normalize_input, parse_dropped_url_payload


class TestUrlUtils(unittest.TestCase):
    def test_normalize_domain_and_urls(self) -> None:
        self.assertEqual(normalize_input(""), "pod://newtab")
        self.assertEqual(normalize_input("pod://newtab"), "pod://newtab")
        self.assertEqual(normalize_input("fone://newtab"), "pod://newtab")
        self.assertEqual(normalize_input("https://github.com/phuclt093"), "https://github.com/phuclt093")
        self.assertEqual(normalize_input("vnexpress.net"), "https://vnexpress.net")
        self.assertEqual(normalize_input("localhost:3000/test"), "http://localhost:3000/test")
        self.assertEqual(normalize_input("127.0.0.1:4781"), "http://127.0.0.1:4781")

    def test_normalize_search_queries(self) -> None:
        q = normalize_input("thời tiết hôm nay", search_engine="google")
        self.assertTrue(q.startswith("https://www.google.com/search?q="))
        ddg = normalize_input("rust browser", search_engine="duckduckgo")
        self.assertTrue(ddg.startswith("https://duckduckgo.com/?q="))

    def test_display_host_and_internal(self) -> None:
        self.assertEqual(display_host("https://www.github.com/abc"), "github.com")
        self.assertEqual(display_host("pod://newtab"), "Tab mới")
        self.assertEqual(display_host("pod://settings"), "Cài đặt")
        self.assertEqual(display_host("fone://newtab"), "Tab mới")
        self.assertEqual(display_host("fone://settings"), "Cài đặt")
        self.assertTrue(is_internal_url("pod://newtab"))
        self.assertTrue(is_internal_url("pod://settings"))
        self.assertTrue(is_internal_url("fone://newtab"))
        self.assertTrue(is_internal_url("fone://settings"))
        self.assertFalse(is_internal_url("https://example.com"))


class TestStorageAndConfig(unittest.TestCase):
    def test_config_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            cfg = load_config(d)
            self.assertEqual(cfg["search_engine"], DEFAULT_CONFIG["search_engine"])
            cfg["hibernate_minutes"] = 3
            cfg["dark_mode"] = True
            save_config(cfg, d)
            reloaded = load_config(d)
            self.assertEqual(reloaded["hibernate_minutes"], 3)
            self.assertTrue(reloaded["dark_mode"])

    def test_sqlite_history_bookmarks_and_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            st = BrowserStorage(Path(tmp) / "test.db")
            try:
                st.record_visit("https://github.com", "GitHub")
                st.record_visit("https://github.com", "GitHub Home")
                hist = st.recent_history(10)
                self.assertEqual(len(hist), 1)
                self.assertEqual(hist[0]["visit_count"], 2)
                self.assertEqual(hist[0]["title"], "GitHub Home")

                self.assertFalse(st.is_bookmarked("https://github.com"))
                self.assertTrue(st.toggle_bookmark("https://github.com", "GitHub"))
                self.assertTrue(st.is_bookmarked("https://github.com"))
                self.assertTrue(st.add_bookmark("https://youtube.com", "YouTube"))
                self.assertFalse(st.add_bookmark("https://youtube.com", "YouTube VN"))
                self.assertTrue(st.update_bookmark("https://youtube.com", "YT", "https://www.youtube.com"))
                st.reorder_bookmarks(["https://www.youtube.com", "https://github.com"])
                bms = st.list_bookmarks(10)
                self.assertEqual([b["url"] for b in bms], ["https://www.youtube.com", "https://github.com"])
                self.assertEqual(bms[0]["title"], "YT")
                st.delete_history_item("https://github.com")
                self.assertEqual(len(st.recent_history(10)), 0)
                st.record_visit("https://github.com", "GitHub Home")

                sugg = st.search_suggestions("git")
                self.assertEqual(len(sugg), 1)
                self.assertEqual(sugg[0]["is_bookmark"], 1)

                st.save_session(
                    [
                        {"url": "https://github.com", "title": "GitHub", "active": True},
                        {"url": "https://vi.wikipedia.org", "title": "Wikipedia", "active": False},
                    ]
                )
                sess = st.load_session()
                self.assertEqual(len(sess), 2)
                self.assertEqual(sess[0]["active"], 1)
                self.assertEqual(sess[1]["url"], "https://vi.wikipedia.org")
            finally:
                st.close()


class TestAdBlockAndRamAndStartPage(unittest.TestCase):
    def test_content_blocker_json_valid(self) -> None:
        rules = build_content_blocker_rules()
        self.assertGreaterEqual(len(rules), 20)
        raw = build_content_blocker_json()
        parsed = json.loads(raw.decode("utf-8"))
        self.assertEqual(len(parsed), len(rules))
        for r in parsed:
            self.assertIn("trigger", r)
            self.assertIn("action", r)
        # Không được chặn nhầm CDN chính của các báo/web Việt Nam
        self.assertNotIn("mediacdn.vn", BLOCKED_DOMAINS)

    def test_media_tune_prioritizes_vaapi_and_blocks_slow_cpu_av1(self) -> None:
        # Intel UHD 630 (có vavp9dec/vah264dec/vah265dec + libaom av1dec, không có vaav1dec hay dav1ddec)
        rank = build_gst_feature_rank({"vavp9dec", "vah264dec", "vah265dec", "av1dec", "msdkav1dec"})
        self.assertIn("vavp9dec:MAX", rank)
        self.assertIn("vah264dec:MAX", rank)
        self.assertIn("av1dec:NONE", rank)
        self.assertIn("msdkav1dec:NONE", rank)

        # GPU đời mới có phần cứng vaav1dec -> KHÔNG chặn av1 và ưu tiên vaav1dec:MAX
        rank_hw_av1 = build_gst_feature_rank({"vavp9dec", "vah264dec", "vaav1dec", "av1dec"})
        self.assertIn("vaav1dec:MAX", rank_hw_av1)
        self.assertNotIn("av1dec:NONE", rank_hw_av1)

        # Giữ nguyên cấu hình tay người dùng truyền qua biến môi trường
        rank_user = build_gst_feature_rank({"vavp9dec", "av1dec"}, existing_rank="av1dec:PRIMARY")
        self.assertTrue(rank_user.startswith("av1dec:PRIMARY"))
        self.assertNotIn("av1dec:NONE", rank_user)

    def test_ram_monitor(self) -> None:
        snap = measure_browser_memory()
        self.assertGreater(snap.total_mb, 0.0)
        self.assertGreaterEqual(snap.ui_mb, 0.0)
        self.assertGreaterEqual(len(snap.pids), 1)

    def test_start_page_renders_html(self) -> None:
        html_doc = render_newtab_html(
            quick_links=[{"title": "GitHub", "url": "https://github.com"}],
            bookmarks=[{"title": "OffitPod", "url": "https://offitpod.pages.dev"}],
            dark_mode=True,
            hibernated_count=2,
            ram_mb=92.4,
            show_ram=True,
        )
        self.assertIn("<!doctype html>", html_doc)
        self.assertIn("Pod", html_doc)
        self.assertIn("92 MB", html_doc)
        self.assertIn("OffitPod", html_doc)

        html_no_ram = render_newtab_html(
            quick_links=[{"title": "GitHub", "url": "https://github.com"}],
            bookmarks=[],
            dark_mode=True,
            hibernated_count=0,
            ram_mb=92.4,
            show_ram=False,
        )
        self.assertNotIn("92 MB", html_no_ram)

    def test_settings_page_renders_html(self) -> None:
        doc = render_settings_html(DEFAULT_CONFIG, ram_mb=140.0, tab_count=3, hibernated_count=1)
        self.assertIn("<!DOCTYPE html>", doc)
        self.assertIn("Cài đặt Pod", doc)
        self.assertIn("foneSettings", doc)
        self.assertIn("140 MB", doc)

    def test_dnd_url_payload_parser(self) -> None:
        moz = "https://github.com/phuclt093\nGitHub Profile".encode("utf-16-le")
        u, t = parse_dropped_url_payload(True, moz, None, None)
        self.assertEqual(u, "https://github.com/phuclt093")
        self.assertEqual(t, "GitHub Profile")

        u2, t2 = parse_dropped_url_payload(False, b"", None, ["https://keypod.pages.dev"])
        self.assertEqual(u2, "https://keypod.pages.dev")
        self.assertEqual(t2, "")

        u3, _ = parse_dropped_url_payload(False, b"", "offitpod.pages.dev", None)
        self.assertEqual(u3, "https://offitpod.pages.dev")

    def test_updater_semver_and_fallback(self) -> None:
        self.assertEqual(updater.compare_versions("0.2.0", "0.1.0"), 1)
        self.assertEqual(updater.compare_versions("v0.1.0", "0.1.0"), 0)
        self.assertEqual(updater.compare_versions("0.0.9", "0.1.0"), -1)
        asset = updater.select_linux_deb_asset(
            [
                {"name": "Fone-Setup-0.2.0.exe", "browser_download_url": "https://x/a.exe", "size": 10},
                {"name": "fone_0.2.0_amd64.deb", "browser_download_url": "https://x/a.deb", "size": 20},
            ],
            arch="amd64",
        )
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "fone_0.2.0_amd64.deb")

        orig = updater._fetch_json
        try:
            def fake_fetch(url, ua, acc, to):
                if "api.github.com" in url:
                    raise RuntimeError("HTTP 403 rate limit")
                return {
                    "version": "0.2.0",
                    "html_url": "https://fone-browser.pages.dev/download.html",
                    "assets": [{"name": "fone_0.2.0_amd64.deb", "browser_download_url": "https://x/fb.deb"}],
                }
            updater._fetch_json = fake_fetch
            res = updater.fetch_latest_release(current_version="0.1.0", arch="amd64")
            self.assertTrue(res["update_available"])
            self.assertEqual(res["latest_version"], "0.2.0")
            self.assertEqual(res["asset"]["name"], "fone_0.2.0_amd64.deb")
        finally:
            updater._fetch_json = orig


if __name__ == "__main__":
    unittest.main()

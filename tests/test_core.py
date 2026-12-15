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
from fone_browser.config import (
    DEFAULT_CONFIG,
    format_file_size,
    load_config,
    save_config,
    unique_download_path,
)
from fone_browser.dubbing import (
    SubtitleCue,
    _parse_timedtext_xml,
    _pick_best_caption_track,
    clean_caption_text,
    generate_sec_ms_gec_v2,
    is_vietnamese_text,
    merge_subtitle_cues,
    parse_webvtt,
    parse_youtube_json3,
    prepare_dub_cues,
)
from fone_browser.dubbing_js import build_dubbing_controller_js
from fone_browser.live_asr import VadSegmenter, check_asr_status, compute_pcm16_rms, normalize_pcm16_agc
from fone_browser.media_tune import build_gst_feature_rank, configure_linux_tls_env
from fone_browser.ram_monitor import measure_browser_memory
from fone_browser.settings_page import render_settings_html
from fone_browser.start_page import render_newtab_html
from fone_browser.storage import BrowserStorage
from fone_browser import updater
from fone_browser.url_utils import (
    build_omnibox_suggestions,
    display_host,
    is_internal_url,
    normalize_input,
    parse_dropped_url_payload,
)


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

    def test_omnibox_suggestions_never_miss_prefix_or_quick_links(self) -> None:
        res = build_omnibox_suggestions(
            query="lt-",
            bookmarks=[{"url": "https://tsnn.tdtu.edu.vn/admin", "title": "TSNN"}],
            history=[
                {"url": "https://lt-chipmunkt.pages.dev/?symbol=BTCUSDT&tf=1h", "title": "Chipmunk Chart", "visit_count": 2},
                {"url": "https://lt-chipmunkt.pages.dev/", "title": "Chipmunk Chart", "visit_count": 4},
            ],
            quick_links=[{"url": "https://lt-chipmunkt.pages.dev", "title": "Chipmunk"}],
            open_tabs=[{"url": "https://lt-chipmunkt.pages.dev/", "title": "BTCUSDT"}],
        )
        self.assertGreaterEqual(len(res), 2)
        # Trang gốc phải lên đầu và gom trùng có/không có dấu / cuối
        self.assertEqual(res[0]["display_url"], "lt-chipmunkt.pages.dev")

        # Tìm nhiều từ khóa tách rời
        res2 = build_omnibox_suggestions(
            query="tsnn video",
            bookmarks=[],
            history=[{"url": "https://tsnn.tdtu.edu.vn/admin/quanlyvideo", "title": "Quản lý Video", "visit_count": 1}],
        )
        self.assertEqual(len(res2), 1)
        self.assertIn("quanlyvideo", res2[0]["url"])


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

        # Kiểm tra cấu hình TLS ưu tiên ECDHE tránh lỗi DH prime ngắn của GnuTLS
        prio = configure_linux_tls_env()
        self.assertIn("-DHE-RSA", prio)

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
        self.assertIn("download_ask_where", doc)
        self.assertIn("choose_download_dir", doc)

    def test_download_helpers_and_sqlite_downloads(self) -> None:
        self.assertEqual(format_file_size(0), "")
        self.assertEqual(format_file_size(512), "512 B")
        self.assertEqual(format_file_size(1536), "1.5 KB")
        self.assertEqual(format_file_size(2 * 1024 * 1024), "2.0 MB")

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            p1 = unique_download_path(d, "report.pdf")
            self.assertEqual(p1.name, "report.pdf")
            p1.write_text("a")
            p2 = unique_download_path(d, "report.pdf")
            self.assertEqual(p2.name, "report (1).pdf")
            p2.write_text("b")
            p3 = unique_download_path(d, "../../report.pdf")
            self.assertEqual(p3.name, "report (2).pdf")

            st = BrowserStorage(d / "dl.db")
            try:
                dl_id = st.record_download("pod.deb", str(p1), "https://example.com/pod.deb", 1024, status="downloading")
                self.assertGreater(dl_id, 0)
                st.update_download(dl_id, total_bytes=2048, status="done")
                rows = st.list_downloads(10)
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["status"], "done")
                self.assertEqual(rows[0]["total_bytes"], 2048)
                st.delete_download_record(dl_id)
                self.assertEqual(len(st.list_downloads(10)), 0)
            finally:
                st.close()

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


class TestVietnameseDubbingAndAsr(unittest.TestCase):
    def test_clean_and_vietnamese_detection(self) -> None:
        self.assertEqual(clean_caption_text("<i>[Music]</i>  Xin chào ♪  thế giới!"), "Xin chào thế giới!")
        self.assertTrue(is_vietnamese_text("Xin chào mọi người, hôm nay chúng ta học lập trình."))
        self.assertFalse(is_vietnamese_text("Hello everyone, today we build a fast web browser."))

    def test_parse_youtube_json3_and_merge_sentences(self) -> None:
        sample = json.dumps({
            "events": [
                {"tStartMs": 1000, "dDurationMs": 1500, "segs": [{"utf8": "Hello everyone"}]},
                {"tStartMs": 2500, "dDurationMs": 1600, "segs": [{"utf8": "welcome to Pod Browser."}]},
                {"tStartMs": 4200, "dDurationMs": 1200, "segs": [{"utf8": "[Music]"}]},
                {"tStartMs": 5500, "dDurationMs": 2000, "segs": [{"utf8": "It is super fast!"}]},
            ]
        })
        cues = parse_youtube_json3(sample)
        self.assertEqual(len(cues), 3)
        merged = merge_subtitle_cues(cues)
        self.assertEqual(len(merged), 2)
        self.assertEqual(merged[0].text, "Hello everyone welcome to Pod Browser.")
        self.assertEqual(merged[1].text, "It is super fast!")

    def test_parse_webvtt_and_prepare_vi_skips_translate(self) -> None:
        vtt = (
            "WEBVTT\n\n"
            "00:00:01.000 --> 00:00:03.000\n"
            "Xin chào các bạn\n\n"
            "00:00:03.200 --> 00:00:05.500\n"
            "hôm nay trời rất đẹp.\n"
        )
        parsed = parse_webvtt(vtt)
        self.assertEqual(len(parsed), 2)
        ready, needs_tr = prepare_dub_cues("vtt", vtt, lang="auto")
        self.assertFalse(needs_tr)
        self.assertEqual(len(ready), 1)
        self.assertIn("hôm nay trời rất đẹp.", ready[0]["text"])

    def test_edge_gec_v2_token_format_and_controller_js(self) -> None:
        tok = generate_sec_ms_gec_v2(1765784122.0)
        parts = tok.split("-")
        self.assertEqual(len(parts), 2)
        self.assertEqual(len(parts[0]), 16)
        self.assertEqual(len(parts[1]), 64)
        js = build_dubbing_controller_js({"enabled": True, "bgVolume": 0.2, "rate": 1.05, "showSubtitles": True})
        self.assertIn("window.__podDub", js)
        self.assertIn("ytInitialPlayerResponse", js)

    def test_live_asr_rms_and_vad_segmenter(self) -> None:
        import struct
        silence = struct.pack("<1600h", *([0] * 1600))
        loud = struct.pack("<1600h", *([8000 if i % 2 == 0 else -8000 for i in range(1600)]))
        self.assertAlmostEqual(compute_pcm16_rms(silence), 0.0)
        self.assertGreater(compute_pcm16_rms(loud), 0.2)

        vad = VadSegmenter(speech_threshold=0.02, min_speech_sec=0.3, max_speech_sec=3.0, silence_commit_sec=0.2)
        emitted = None
        for _ in range(5):  # 0.5s speech
            self.assertIsNone(vad.feed(loud))
        for _ in range(3):  # 0.3s silence -> commits phrase
            out = vad.feed(silence)
            if out is not None:
                emitted = out
                break
        self.assertIsNotNone(emitted)
        self.assertGreater(len(emitted), len(loud) * 5)

        st = check_asr_status()
        self.assertIn("ready", st)
        self.assertIn("has_audio_capture", st)

        # Kiểm tra AGC khuếch đại tiếng nhỏ (khi video bị hạ âm nền)
        quiet = struct.pack("<1600h", *([400 if i % 2 == 0 else -400 for i in range(1600)]))
        boosted = normalize_pcm16_agc(quiet)
        self.assertGreater(compute_pcm16_rms(boosted), compute_pcm16_rms(quiet) * 3.0)

        # Kiểm tra ưu tiên chọn track tiếng Việt thủ công & tách XML timedtext
        picked = _pick_best_caption_track([
            {"languageCode": "en", "kind": "asr", "baseUrl": "https://x/1"},
            {"languageCode": "en-US", "baseUrl": "https://x/2"},
            {"languageCode": "vi", "baseUrl": "https://x/3"},
        ])
        self.assertIsNotNone(picked)
        self.assertEqual(picked["languageCode"], "vi")
        xml_cues = _parse_timedtext_xml('<timedtext format="3"><body><p t="1500" d="2200">Xin chào Hogwarts!</p></body></timedtext>')
        self.assertEqual(len(xml_cues), 1)
        self.assertEqual(xml_cues[0].text, "Xin chào Hogwarts!")

    def test_pip_geometry_and_tracker_js(self) -> None:
        from fone_browser.pip_helper import PIP_TRACKER_JS, compute_pip_geometry

        w, h, x, y = compute_pip_geometry(1920, 1080, screen_w=1920, screen_h=1080, default_width=480)
        self.assertEqual(w, 480)
        self.assertEqual(h, 302)  # 270 + 32px control bar
        self.assertGreater(x, 1200)
        self.assertGreater(y, 650)

        # Video dọc (TikTok / Shorts 9:16) không bị phình quá cao
        w2, h2, _, _ = compute_pip_geometry(1080, 1920, screen_w=1920, screen_h=1080)
        self.assertLessEqual(h2, 452)
        self.assertGreaterEqual(w2, 240)

        self.assertIn("__podPipEnter", PIP_TRACKER_JS)
        self.assertIn("__podPipExit", PIP_TRACKER_JS)
        self.assertIn("__podPipCmd", PIP_TRACKER_JS)


if __name__ == "__main__":
    unittest.main()

using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Web.Script.Serialization;

namespace FoneBrowser
{
    internal sealed class QuickLinkItem
    {
        public string title { get; set; } = "";
        public string url { get; set; } = "";
    }

    internal sealed class FoneConfig
    {
        public string search_engine { get; set; } = "google";
        public bool adblock_enabled { get; set; } = true;
        public bool block_autoplay { get; set; } = true;
        public bool eco_ram_mode { get; set; } = true;
        public int hibernate_minutes { get; set; } = 5;
        public bool restore_session { get; set; } = true;
        public bool dark_mode { get; set; } = true;
        public bool show_ram_badge { get; set; } = false;
        public bool show_bookmarks_bar { get; set; } = true;
        public bool show_sidebar_rail { get; set; } = true;
        public string homepage { get; set; } = "pod://newtab";
        public string download_dir { get; set; } = "";
        public bool download_ask_where { get; set; } = false;
        public string dub_voice { get; set; } = "vi-VN-HoaiMyNeural";
        public double dub_bg_volume { get; set; } = 0.18;
        public double dub_rate { get; set; } = 1.05;
        public bool dub_show_subtitles { get; set; } = true;
        public string dub_custom_tts_url { get; set; } = "";
        public List<QuickLinkItem> quick_links { get; set; }

        public static string BaseAppDir
        {
            get
            {
                string dir = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "FoneBrowser");
                Directory.CreateDirectory(dir);
                return dir;
            }
        }

        public static string ConfigFilePath => Path.Combine(BaseAppDir, "config.json");

        public static string DefaultDownloadDir()
        {
            string profile = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            return Path.Combine(profile, "Downloads");
        }

        public static List<QuickLinkItem> DefaultQuickLinks()
        {
            return new List<QuickLinkItem>
            {
                new QuickLinkItem { title = "Google", url = "https://www.google.com" },
                new QuickLinkItem { title = "YouTube", url = "https://www.youtube.com" },
                new QuickLinkItem { title = "GitHub", url = "https://github.com" },
                new QuickLinkItem { title = "Chipmunk", url = "https://lt-chipmunkt.pages.dev" },
                new QuickLinkItem { title = "OffitPod", url = "https://offitpod.pages.dev" },
                new QuickLinkItem { title = "Wikipedia", url = "https://vi.wikipedia.org" }
            };
        }

        public void EnsureDefaults()
        {
            if (string.IsNullOrWhiteSpace(search_engine)) search_engine = "google";
            if (string.IsNullOrWhiteSpace(homepage)) homepage = "pod://newtab";
            if (string.IsNullOrWhiteSpace(download_dir)) download_dir = DefaultDownloadDir();
            if (hibernate_minutes < 0) hibernate_minutes = 0;
            if (hibernate_minutes > 120) hibernate_minutes = 120;
            if (quick_links == null || quick_links.Count == 0) quick_links = DefaultQuickLinks();
        }

        public static FoneConfig Load()
        {
            var cfg = new FoneConfig();
            try
            {
                string path = ConfigFilePath;
                if (File.Exists(path))
                {
                    string json = File.ReadAllText(path, Encoding.UTF8);
                    var ser = new JavaScriptSerializer();
                    var loaded = ser.Deserialize<FoneConfig>(json);
                    if (loaded != null) cfg = loaded;
                }
            }
            catch { }
            cfg.EnsureDefaults();
            return cfg;
        }

        public void Save()
        {
            try
            {
                EnsureDefaults();
                var ser = new JavaScriptSerializer();
                string json = ser.Serialize(this);
                string tmp = ConfigFilePath + ".tmp";
                File.WriteAllText(tmp, json, new UTF8Encoding(false));
                if (File.Exists(ConfigFilePath)) File.Delete(ConfigFilePath);
                File.Move(tmp, ConfigFilePath);
            }
            catch { }
        }
    }
}

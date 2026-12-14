using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using Microsoft.Web.WebView2.Core;

namespace FoneBrowser
{
    /// <summary>
    /// Bộ lọc chặn quảng cáo & tracker đồng bộ 100% với fone_browser/adblock.py trên Linux.
    /// </summary>
    internal static class AdBlockEngine
    {
        public static readonly HashSet<string> BlockedDomains = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            // Google Ads & Analytics
            "doubleclick.net",
            "googlesyndication.com",
            "googleadservices.com",
            "google-analytics.com",
            "googletagmanager.com",
            "googletagservices.com",
            "pagead2.googlesyndication.com",
            "adservice.google.com",
            // Mạng xã hội / Pixel theo dõi (third-party)
            "connect.facebook.net",
            "analytics.tiktok.com",
            "ads-twitter.com",
            "static.ads-twitter.com",
            "snap.licdn.com",
            "bat.bing.com",
            // Quảng cáo & Tracker lớn
            "adnxs.com",
            "adsrvr.org",
            "amazon-adsystem.com",
            "criteo.com",
            "criteo.net",
            "taboola.com",
            "outbrain.com",
            "pubmatic.com",
            "rubiconproject.com",
            "openx.net",
            "casalemedia.com",
            "scorecardresearch.com",
            "quantserve.com",
            "hotjar.com",
            "fullstory.com",
            "mixpanel.com",
            "segment.io",
            "amplitude.com",
            "clarity.ms",
            "popads.net",
            "popcash.net",
            "propellerads.com",
            "exoclick.com",
            "mgid.com",
            "revcontent.com",
            "adroll.com",
            "smartadserver.com",
            "zedo.com",
            // Mạng quảng cáo phổ biến trên báo/web Việt Nam
            "admicro.vn",
            "mediacdn.vn",
            "eclick.vn",
            "ants.vn",
            "novanet.vn",
            "ambientdigital.com.vn",
            "adtima.vn",
            "geniee.jp",
            "yomedia.vn"
        };

        private static readonly Regex BlockedScriptPathRe = new Regex(
            @"/(ads|adserver|pagead|popunder|telemetry|beacon)\.js(\?|$)",
            RegexOptions.Compiled | RegexOptions.IgnoreCase);

        public static readonly string CosmeticHideCss =
            ".adsbygoogle, ins.adsbygoogle, [id^='google_ads_iframe'], [id^='div-gpt-ad'], " +
            ".ad-banner, .ads-container, .advertisement, [data-ad-slot], [data-google-query-id] " +
            "{ display: none !important; }";

        public static string BuildCosmeticInjectScript()
        {
            string css = CosmeticHideCss.Replace("\\", "\\\\").Replace("'", "\\'");
            return "(function(){try{if(location.protocol==='http:'||location.protocol==='https:'){" +
                   "if(!document.getElementById('fone-adblock-css')){" +
                   "var s=document.createElement('style');s.id='fone-adblock-css';s.textContent='" + css + "';" +
                   "(document.head||document.documentElement).appendChild(s);}}}catch(e){}})();";
        }

        public static bool ShouldBlock(string requestUrl, string pageUrl, CoreWebView2WebResourceContext context)
        {
            if (string.IsNullOrEmpty(requestUrl)) return false;
            if (!Uri.TryCreate(requestUrl, UriKind.Absolute, out var reqUri)) return false;
            if (reqUri.Scheme != "http" && reqUri.Scheme != "https") return false;

            string host = reqUri.Host.ToLowerInvariant();
            string pageHost = "";
            if (!string.IsNullOrEmpty(pageUrl) && Uri.TryCreate(pageUrl, UriKind.Absolute, out var pUri))
                pageHost = pUri.Host.ToLowerInvariant();

            // Chỉ chặn third-party ads/tracker để không hỏng trang chính
            if (!string.IsNullOrEmpty(pageHost) && IsSameOrSubdomain(host, pageHost))
                return false;

            if (MatchesBlockedDomain(host))
                return true;

            if (context == CoreWebView2WebResourceContext.Script && BlockedScriptPathRe.IsMatch(reqUri.PathAndQuery))
                return true;

            return false;
        }

        private static bool IsSameOrSubdomain(string host, string domain)
        {
            if (host == domain) return true;
            return host.Length > domain.Length &&
                   host.EndsWith(domain, StringComparison.OrdinalIgnoreCase) &&
                   host[host.Length - domain.Length - 1] == '.';
        }

        private static bool MatchesBlockedDomain(string host)
        {
            if (BlockedDomains.Contains(host)) return true;
            int dot = host.IndexOf('.');
            while (dot >= 0 && dot < host.Length - 1)
            {
                string parent = host.Substring(dot + 1);
                if (BlockedDomains.Contains(parent)) return true;
                dot = host.IndexOf('.', dot + 1);
            }
            return false;
        }
    }
}

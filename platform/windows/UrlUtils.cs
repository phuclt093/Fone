using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows.Forms;

namespace FoneBrowser
{
    internal static class UrlUtils
    {
        public static readonly Dictionary<string, Tuple<string, string>> SearchEngines =
            new Dictionary<string, Tuple<string, string>>(StringComparer.OrdinalIgnoreCase)
            {
                { "google", Tuple.Create("Google", "https://www.google.com/search?q={q}") },
                { "duckduckgo", Tuple.Create("DuckDuckGo", "https://duckduckgo.com/?q={q}") },
                { "bing", Tuple.Create("Bing", "https://www.bing.com/search?q={q}") }
            };

        private static readonly Regex SchemeRe = new Regex(@"^[a-zA-Z][a-zA-Z0-9+.-]*:", RegexOptions.Compiled);
        private static readonly Regex Ipv4Re = new Regex(@"^\d{1,3}(\.\d{1,3}){3}(:\d+)?(/.*)?$", RegexOptions.Compiled);
        private static readonly Regex LocalhostRe = new Regex(@"^localhost(:\d+)?(/.*)?$", RegexOptions.Compiled | RegexOptions.IgnoreCase);
        private static readonly Regex DomainRe = new Regex(@"^[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+(:\d+)?(/.*)?$", RegexOptions.Compiled);

        public static Tuple<string, string> GetSearchEngine(string key)
        {
            if (!string.IsNullOrWhiteSpace(key) && SearchEngines.TryGetValue(key.Trim(), out var eng))
                return eng;
            return SearchEngines["google"];
        }

        public static bool IsInternalUrl(string url)
        {
            string trimmed = (url ?? "").Trim();
            return trimmed.StartsWith("pod://", StringComparison.OrdinalIgnoreCase) ||
                   trimmed.StartsWith("fone://", StringComparison.OrdinalIgnoreCase);
        }

        public static string NormalizeInput(string raw, string searchEngine = "google")
        {
            string text = (raw ?? "").Trim();
            if (string.IsNullOrEmpty(text)) return "pod://newtab";
            if (text.StartsWith("pod://", StringComparison.OrdinalIgnoreCase))
                return text.ToLowerInvariant();
            if (text.StartsWith("fone://", StringComparison.OrdinalIgnoreCase))
                return "pod://" + text.Substring("fone://".Length).ToLowerInvariant();

            if (SchemeRe.IsMatch(text))
            {
                string low = text.ToLowerInvariant();
                if (low.StartsWith("http://") || low.StartsWith("https://") ||
                    low.StartsWith("file://") || low.StartsWith("about:") || low.StartsWith("data:"))
                    return text;
            }

            if (!text.Contains(" "))
            {
                if (LocalhostRe.IsMatch(text) || Ipv4Re.IsMatch(text))
                    return "http://" + text;
                if (DomainRe.IsMatch(text))
                    return "https://" + text;
            }

            string tpl = GetSearchEngine(searchEngine).Item2;
            return tpl.Replace("{q}", Uri.EscapeDataString(text));
        }

        public static string DisplayHost(string url)
        {
            string low = (url ?? "").Trim().ToLowerInvariant();
            if (low == "pod://settings" || low == "fone://settings") return "Cài đặt";
            if (string.IsNullOrEmpty(low) || low.StartsWith("pod://") || low.StartsWith("fone://")) return "Tab mới";
            if (Uri.TryCreate(url, UriKind.Absolute, out var u) && !string.IsNullOrEmpty(u.Host))
            {
                string h = u.Host.ToLowerInvariant();
                return h.StartsWith("www.") ? h.Substring(4) : h;
            }
            return url;
        }

        public static Tuple<string, string> ExtractDroppedUrl(IDataObject data)
        {
            if (data == null) return Tuple.Create("", "");

            // 1. Custom internal Fone drag formats are handled by caller first; here handle standard web/OS drags.
            try
            {
                if (data.GetDataPresent("UniformResourceLocatorW"))
                {
                    var obj = data.GetData("UniformResourceLocatorW");
                    string u = ReadNullTerminatedUnicode(obj);
                    if (IsHttpOrFile(u)) return Tuple.Create(u, "");
                }
                if (data.GetDataPresent("UniformResourceLocator"))
                {
                    var obj = data.GetData("UniformResourceLocator");
                    string u = ReadNullTerminatedAscii(obj);
                    if (IsHttpOrFile(u)) return Tuple.Create(u, "");
                }
                if (data.GetDataPresent("text/x-moz-url"))
                {
                    var obj = data.GetData("text/x-moz-url");
                    string decoded = ReadNullTerminatedUnicode(obj);
                    var lines = SplitNonEmptyLines(decoded);
                    if (lines.Count > 0 && IsHttpOrFile(lines[0]))
                        return Tuple.Create(lines[0], lines.Count > 1 ? lines[1] : "");
                }
                if (data.GetDataPresent(DataFormats.UnicodeText) || data.GetDataPresent(DataFormats.Text))
                {
                    string txt = (data.GetData(DataFormats.UnicodeText) ?? data.GetData(DataFormats.Text)) as string;
                    if (!string.IsNullOrWhiteSpace(txt))
                    {
                        var lines = SplitNonEmptyLines(txt);
                        if (lines.Count > 0)
                        {
                            string first = lines[0];
                            string title = (lines.Count > 1 && !IsHttpOrFile(lines[1])) ? lines[1] : "";
                            if (IsHttpOrFile(first)) return Tuple.Create(first, title);
                            string norm = NormalizeInput(first);
                            if ((norm.StartsWith("http://") || norm.StartsWith("https://")) &&
                                norm.IndexOf("search?q=", StringComparison.OrdinalIgnoreCase) < 0 &&
                                norm.IndexOf("?q=", StringComparison.OrdinalIgnoreCase) < 0)
                                return Tuple.Create(norm, title);
                        }
                    }
                }
                if (data.GetDataPresent(DataFormats.FileDrop))
                {
                    if (data.GetData(DataFormats.FileDrop) is string[] files && files.Length > 0 && File.Exists(files[0]))
                    {
                        return Tuple.Create(new Uri(files[0]).AbsoluteUri, Path.GetFileName(files[0]));
                    }
                }
            }
            catch { }

            return Tuple.Create("", "");
        }

        private static bool IsHttpOrFile(string s)
        {
            if (string.IsNullOrWhiteSpace(s)) return false;
            return s.StartsWith("http://", StringComparison.OrdinalIgnoreCase) ||
                   s.StartsWith("https://", StringComparison.OrdinalIgnoreCase) ||
                   s.StartsWith("file://", StringComparison.OrdinalIgnoreCase);
        }

        private static List<string> SplitNonEmptyLines(string text)
        {
            var list = new List<string>();
            if (string.IsNullOrEmpty(text)) return list;
            foreach (var raw in text.Replace("\r\n", "\n").Split('\n'))
            {
                string t = raw.Trim();
                if (!string.IsNullOrEmpty(t) && !t.StartsWith("#")) list.Add(t);
            }
            return list;
        }

        private static string ReadNullTerminatedUnicode(object obj)
        {
            if (obj is string s) return s.Trim('\0', ' ', '\r', '\n');
            if (obj is MemoryStream ms)
            {
                var bytes = ms.ToArray();
                string dec = Encoding.Unicode.GetString(bytes);
                int nul = dec.IndexOf('\0');
                return (nul >= 0 ? dec.Substring(0, nul) : dec).Trim();
            }
            return "";
        }

        private static string ReadNullTerminatedAscii(object obj)
        {
            if (obj is string s) return s.Trim('\0', ' ', '\r', '\n');
            if (obj is MemoryStream ms)
            {
                var bytes = ms.ToArray();
                string dec = Encoding.UTF8.GetString(bytes);
                int nul = dec.IndexOf('\0');
                return (nul >= 0 ? dec.Substring(0, nul) : dec).Trim();
            }
            return "";
        }

        public static int CompareSemVer(string a, string b)
        {
            int[] pa = ParseVer(a), pb = ParseVer(b);
            for (int i = 0; i < 3; i++)
                if (pa[i] != pb[i]) return pa[i] > pb[i] ? 1 : -1;
            return 0;
        }

        private static int[] ParseVer(string s)
        {
            var r = new[] { 0, 0, 0 };
            if (string.IsNullOrWhiteSpace(s)) return r;
            string cleaned = s.Trim().TrimStart('v', 'V').Split('+', '-')[0];
            var parts = cleaned.Split('.');
            for (int i = 0; i < Math.Min(3, parts.Length); i++)
            {
                var m = Regex.Match(parts[i], @"^\d+");
                if (m.Success) int.TryParse(m.Value, out r[i]);
            }
            return r;
        }
    }
}

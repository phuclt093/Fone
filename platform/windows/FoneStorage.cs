using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;

namespace FoneBrowser
{
    internal sealed class HistoryRecord
    {
        public string url { get; set; } = "";
        public string title { get; set; } = "";
        public int visit_count { get; set; } = 1;
        public double last_visited { get; set; }
    }

    internal sealed class BookmarkRecord
    {
        public string url { get; set; } = "";
        public string title { get; set; } = "";
        public double created_at { get; set; }
        public int position { get; set; }
    }

    internal sealed class SessionTabRecord
    {
        public string url { get; set; } = "";
        public string title { get; set; } = "";
        public bool active { get; set; }
        public bool pinned { get; set; }
    }

    internal sealed class DownloadRecord
    {
        public string id { get; set; } = "";
        public string name { get; set; } = "";
        public string path { get; set; } = "";
        public string url { get; set; } = "";
        public long total_bytes { get; set; }
        public string status { get; set; } = "done";
        public double created_at { get; set; }
    }

    internal sealed class StoragePayload
    {
        public List<HistoryRecord> history { get; set; } = new List<HistoryRecord>();
        public List<BookmarkRecord> bookmarks { get; set; } = new List<BookmarkRecord>();
        public List<SessionTabRecord> session_tabs { get; set; } = new List<SessionTabRecord>();
        public List<DownloadRecord> downloads { get; set; } = new List<DownloadRecord>();
    }

    internal sealed class FoneStorage
    {
        private readonly object _sync = new object();
        private readonly string _filePath;
        private StoragePayload _data = new StoragePayload();

        public FoneStorage()
        {
            _filePath = Path.Combine(FoneConfig.BaseAppDir, "data.json");
            Load();
        }

        private static double UnixNow()
        {
            return (DateTime.UtcNow - new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc)).TotalSeconds;
        }

        private void Load()
        {
            lock (_sync)
            {
                try
                {
                    if (File.Exists(_filePath))
                    {
                        var ser = new JavaScriptSerializer { MaxJsonLength = 16 * 1024 * 1024 };
                        string raw = File.ReadAllText(_filePath, Encoding.UTF8);
                        var parsed = ser.Deserialize<StoragePayload>(raw);
                        if (parsed != null)
                        {
                            _data = parsed;
                            if (_data.history == null) _data.history = new List<HistoryRecord>();
                            if (_data.bookmarks == null) _data.bookmarks = new List<BookmarkRecord>();
                            if (_data.session_tabs == null) _data.session_tabs = new List<SessionTabRecord>();
                            if (_data.downloads == null) _data.downloads = new List<DownloadRecord>();
                        }
                    }
                }
                catch
                {
                    _data = new StoragePayload();
                }
            }
        }

        private void PersistLocked()
        {
            try
            {
                var ser = new JavaScriptSerializer { MaxJsonLength = 16 * 1024 * 1024 };
                string json = ser.Serialize(_data);
                string tmp = _filePath + ".tmp";
                File.WriteAllText(tmp, json, new UTF8Encoding(false));
                if (File.Exists(_filePath)) File.Delete(_filePath);
                File.Move(tmp, _filePath);
            }
            catch { }
        }

        public void RecordVisit(string url, string title = "")
        {
            if (string.IsNullOrWhiteSpace(url)) return;
            string clean = url.Trim();
            if (UrlUtils.IsInternalUrl(clean) ||
                clean.StartsWith("about:", StringComparison.OrdinalIgnoreCase) ||
                clean.StartsWith("data:", StringComparison.OrdinalIgnoreCase))
                return;

            string cleanTitle = string.IsNullOrWhiteSpace(title) ? clean : title.Trim();
            if (cleanTitle.Length > 200) cleanTitle = cleanTitle.Substring(0, 200);

            lock (_sync)
            {
                var existing = _data.history.FirstOrDefault(h => string.Equals(h.url, clean, StringComparison.Ordinal));
                if (existing != null)
                {
                    if (!string.IsNullOrWhiteSpace(title)) existing.title = cleanTitle;
                    existing.visit_count++;
                    existing.last_visited = UnixNow();
                }
                else
                {
                    _data.history.Add(new HistoryRecord
                    {
                        url = clean,
                        title = cleanTitle,
                        visit_count = 1,
                        last_visited = UnixNow()
                    });
                }

                if (_data.history.Count > 1000)
                {
                    _data.history = _data.history
                        .OrderByDescending(h => h.last_visited)
                        .Take(1000)
                        .ToList();
                }
                PersistLocked();
            }
        }

        public List<HistoryRecord> RecentHistory(int limit = 80)
        {
            lock (_sync)
            {
                return _data.history
                    .OrderByDescending(h => h.last_visited)
                    .Take(limit)
                    .ToList();
            }
        }

        public int HistoryCount()
        {
            lock (_sync) { return _data.history.Count; }
        }

        public void ClearHistory()
        {
            lock (_sync)
            {
                _data.history.Clear();
                PersistLocked();
            }
        }

        public void DeleteHistoryItem(string url)
        {
            if (string.IsNullOrWhiteSpace(url)) return;
            lock (_sync)
            {
                if (_data.history.RemoveAll(h => string.Equals(h.url, url, StringComparison.Ordinal)) > 0)
                    PersistLocked();
            }
        }

        public bool IsBookmarked(string url)
        {
            if (string.IsNullOrWhiteSpace(url)) return false;
            lock (_sync)
            {
                return _data.bookmarks.Any(b => string.Equals(b.url, url, StringComparison.Ordinal));
            }
        }

        public HashSet<string> GetBookmarkUrlSet()
        {
            lock (_sync)
            {
                return new HashSet<string>(_data.bookmarks.Select(b => b.url), StringComparer.Ordinal);
            }
        }

        public bool AddBookmark(string url, string title = "")
        {
            string cleanUrl = (url ?? "").Trim();
            if (string.IsNullOrEmpty(cleanUrl) || UrlUtils.IsInternalUrl(cleanUrl)) return false;
            string cleanTitle = string.IsNullOrWhiteSpace(title) ? cleanUrl : title.Trim();
            if (cleanTitle.Length > 160) cleanTitle = cleanTitle.Substring(0, 160);

            lock (_sync)
            {
                var existing = _data.bookmarks.FirstOrDefault(b => string.Equals(b.url, cleanUrl, StringComparison.Ordinal));
                if (existing != null)
                {
                    if (!string.IsNullOrWhiteSpace(title))
                    {
                        existing.title = cleanTitle;
                        PersistLocked();
                    }
                    return false;
                }
                int nextPos = _data.bookmarks.Count > 0 ? _data.bookmarks.Max(b => b.position) + 1 : 0;
                _data.bookmarks.Add(new BookmarkRecord
                {
                    url = cleanUrl,
                    title = cleanTitle,
                    created_at = UnixNow(),
                    position = nextPos
                });
                PersistLocked();
                return true;
            }
        }

        public bool RemoveBookmark(string url)
        {
            if (string.IsNullOrWhiteSpace(url)) return false;
            lock (_sync)
            {
                int removed = _data.bookmarks.RemoveAll(b => string.Equals(b.url, url, StringComparison.Ordinal));
                if (removed > 0)
                {
                    PersistLocked();
                    return true;
                }
                return false;
            }
        }

        public bool UpdateBookmark(string oldUrl, string newTitle, string newUrl)
        {
            string cleanOld = (oldUrl ?? "").Trim();
            string cleanNew = (newUrl ?? "").Trim();
            if (string.IsNullOrEmpty(cleanOld) || string.IsNullOrEmpty(cleanNew) || UrlUtils.IsInternalUrl(cleanNew))
                return false;
            string cleanTitle = string.IsNullOrWhiteSpace(newTitle) ? cleanNew : newTitle.Trim();
            if (cleanTitle.Length > 160) cleanTitle = cleanTitle.Substring(0, 160);

            lock (_sync)
            {
                var existing = _data.bookmarks.FirstOrDefault(b => string.Equals(b.url, cleanOld, StringComparison.Ordinal));
                if (existing == null) return false;
                if (!string.Equals(cleanNew, cleanOld, StringComparison.Ordinal))
                {
                    var dup = _data.bookmarks.FirstOrDefault(b => string.Equals(b.url, cleanNew, StringComparison.Ordinal));
                    if (dup != null)
                    {
                        _data.bookmarks.Remove(existing);
                        dup.title = cleanTitle;
                    }
                    else
                    {
                        existing.url = cleanNew;
                        existing.title = cleanTitle;
                    }
                }
                else
                {
                    existing.title = cleanTitle;
                }
                PersistLocked();
                return true;
            }
        }

        public void ReorderBookmarks(List<string> orderedUrls)
        {
            if (orderedUrls == null) return;
            lock (_sync)
            {
                for (int i = 0; i < orderedUrls.Count; i++)
                {
                    var bm = _data.bookmarks.FirstOrDefault(b => string.Equals(b.url, orderedUrls[i], StringComparison.Ordinal));
                    if (bm != null) bm.position = i;
                }
                PersistLocked();
            }
        }

        public bool ToggleBookmark(string url, string title = "")
        {
            if (string.IsNullOrWhiteSpace(url) || UrlUtils.IsInternalUrl(url)) return false;
            if (IsBookmarked(url))
            {
                RemoveBookmark(url);
                return false;
            }
            AddBookmark(url, title);
            return true;
        }

        public List<BookmarkRecord> ListBookmarks(int limit = 80)
        {
            lock (_sync)
            {
                return _data.bookmarks
                    .OrderBy(b => b.position)
                    .ThenByDescending(b => b.created_at)
                    .Take(limit)
                    .ToList();
            }
        }

        public int BookmarkCount()
        {
            lock (_sync) { return _data.bookmarks.Count; }
        }

        public void SaveSession(List<SessionTabRecord> tabs)
        {
            lock (_sync)
            {
                _data.session_tabs = (tabs ?? new List<SessionTabRecord>())
                    .Where(t => !string.IsNullOrWhiteSpace(t.url) &&
                                !t.url.StartsWith("about:", StringComparison.OrdinalIgnoreCase) &&
                                !t.url.StartsWith("data:", StringComparison.OrdinalIgnoreCase))
                    .Select(t => new SessionTabRecord
                    {
                        url = t.url.Trim(),
                        title = string.IsNullOrWhiteSpace(t.title) ? t.url.Trim() : (t.title.Length > 180 ? t.title.Substring(0, 180) : t.title),
                        active = t.active,
                        pinned = t.pinned
                    })
                    .ToList();
                PersistLocked();
            }
        }

        public List<SessionTabRecord> LoadSession()
        {
            lock (_sync)
            {
                return _data.session_tabs.ToList();
            }
        }

        public string RecordDownload(string name, string path, string url, long totalBytes = 0, string status = "done")
        {
            lock (_sync)
            {
                string id = Guid.NewGuid().ToString("N");
                _data.downloads.Insert(0, new DownloadRecord
                {
                    id = id,
                    name = string.IsNullOrWhiteSpace(name) ? "download" : name,
                    path = path ?? "",
                    url = url ?? "",
                    total_bytes = Math.Max(0, totalBytes),
                    status = string.IsNullOrWhiteSpace(status) ? "done" : status,
                    created_at = UnixNow()
                });
                if (_data.downloads.Count > 60)
                    _data.downloads = _data.downloads.Take(60).ToList();
                PersistLocked();
                return id;
            }
        }

        public void UpdateDownload(string id, string name = null, string path = null, long? totalBytes = null, string status = null)
        {
            if (string.IsNullOrEmpty(id)) return;
            lock (_sync)
            {
                var item = _data.downloads.FirstOrDefault(d => d.id == id);
                if (item == null) return;
                if (name != null) item.name = name;
                if (path != null) item.path = path;
                if (totalBytes.HasValue) item.total_bytes = Math.Max(0, totalBytes.Value);
                if (status != null) item.status = status;
                PersistLocked();
            }
        }

        public List<DownloadRecord> ListDownloads(int limit = 40)
        {
            lock (_sync)
            {
                return _data.downloads
                    .OrderByDescending(d => d.created_at)
                    .Take(limit)
                    .ToList();
            }
        }

        public void DeleteDownloadRecord(string id)
        {
            if (string.IsNullOrEmpty(id)) return;
            lock (_sync)
            {
                _data.downloads.RemoveAll(d => d.id == id);
                PersistLocked();
            }
        }

        public void ClearDownloads()
        {
            lock (_sync)
            {
                _data.downloads.Clear();
                PersistLocked();
            }
        }
    }
}

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net.Http;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;

namespace FoneBrowser
{
    internal sealed class UpdateProgressDialog : Form
    {
        private readonly Label _lblTitle;
        private readonly Label _lblSub;
        private readonly ProgressBar _bar;

        public UpdateProgressDialog(ThemePalette palette, string title, string subtitle)
        {
            Text = "Cập nhật Fone";
            FormBorderStyle = FormBorderStyle.FixedDialog;
            StartPosition = FormStartPosition.CenterParent;
            MaximizeBox = false;
            MinimizeBox = false;
            ControlBox = false;
            ShowInTaskbar = false;
            Width = 420;
            Height = 148;
            BackColor = palette.PopupBg;
            ForeColor = palette.TextPrimary;

            _lblTitle = new Label
            {
                Text = title,
                Font = new Font("Segoe UI", 10.5f, FontStyle.Bold),
                ForeColor = palette.TextPrimary,
                Location = new Point(18, 16),
                Width = 370,
                Height = 24
            };
            _bar = new ProgressBar
            {
                Location = new Point(18, 48),
                Width = 368,
                Height = 20,
                Style = ProgressBarStyle.Marquee,
                MarqueeAnimationSpeed = 28
            };
            _lblSub = new Label
            {
                Text = subtitle,
                Font = new Font("Segoe UI", 8.8f),
                ForeColor = palette.TextMuted,
                Location = new Point(18, 76),
                Width = 370,
                Height = 36
            };

            Controls.Add(_lblTitle);
            Controls.Add(_bar);
            Controls.Add(_lblSub);

            HandleCreated += (s, e) => ThemePalette.ApplyWindowTitleBarTheme(Handle, palette.Dark, palette.PopupBg);
        }

        public void SetStatus(string title, string subtitle, int? percent)
        {
            if (IsDisposed) return;
            if (InvokeRequired)
            {
                BeginInvoke(new Action(() => SetStatus(title, subtitle, percent)));
                return;
            }
            if (title != null) _lblTitle.Text = title;
            if (subtitle != null) _lblSub.Text = subtitle;
            if (percent.HasValue)
            {
                _bar.Style = ProgressBarStyle.Continuous;
                _bar.Value = Math.Max(0, Math.Min(100, percent.Value));
            }
            else
            {
                _bar.Style = ProgressBarStyle.Marquee;
            }
        }
    }

    internal static class UpdaterService
    {
        public const string DownloadPage = "https://fone-browser.pages.dev/download.html";

        public static async Task CheckAndUpdateInteractiveAsync(Form owner, ThemePalette palette, string currentVersion, Action<string> onOpenUrl)
        {
            var dlg = new UpdateProgressDialog(
                palette,
                "Đang kiểm tra cập nhật Fone…",
                "Đang kết nối tới máy chủ phát hành, vui lòng chờ giây lát.");
            dlg.Show(owner);

            try
            {
                using (var http = new HttpClient { Timeout = TimeSpan.FromSeconds(15) })
                {
                    http.DefaultRequestHeaders.UserAgent.ParseAdd("Fone/" + currentVersion);
                    string json;
                    try
                    {
                        json = await http.GetStringAsync("https://api.github.com/repos/phuclt093/Fone/releases/latest");
                    }
                    catch
                    {
                        json = await http.GetStringAsync("https://fone-browser.pages.dev/update.json");
                    }

                    var ser = new JavaScriptSerializer();
                    var data = ser.Deserialize<Dictionary<string, object>>(json);
                    string tag = "";
                    if (data != null)
                    {
                        if (data.ContainsKey("tag_name")) tag = Convert.ToString(data["tag_name"]) ?? "";
                        else if (data.ContainsKey("version")) tag = Convert.ToString(data["version"]) ?? "";
                    }
                    string latest = tag.Trim().TrimStart('v', 'V');
                    string releaseUrl = (data != null && data.ContainsKey("html_url"))
                        ? (Convert.ToString(data["html_url"]) ?? DownloadPage)
                        : DownloadPage;

                    dlg.Close();
                    dlg.Dispose();
                    dlg = null;

                    if (string.IsNullOrEmpty(latest) || UrlUtils.CompareSemVer(latest, currentVersion) <= 0)
                    {
                        MessageBox.Show(
                            owner,
                            "Fone đã là bản mới nhất (v" + currentVersion + ").\nChưa có phiên bản mới hơn.",
                            "Cập nhật Fone",
                            MessageBoxButtons.OK,
                            MessageBoxIcon.Information);
                        return;
                    }

                    string setupUrl = null;
                    string assetName = "Fone-Setup-" + latest + ".exe";
                    if (data != null && data.ContainsKey("assets") && data["assets"] is ArrayList arr)
                    {
                        foreach (var item in arr)
                        {
                            if (item is Dictionary<string, object> a)
                            {
                                string name = Convert.ToString(a.ContainsKey("name") ? a["name"] : "") ?? "";
                                string dl = Convert.ToString(a.ContainsKey("browser_download_url") ? a["browser_download_url"] : "") ?? "";
                                if (name.EndsWith(".exe", StringComparison.OrdinalIgnoreCase) &&
                                    name.IndexOf("setup", StringComparison.OrdinalIgnoreCase) >= 0 &&
                                    !string.IsNullOrEmpty(dl))
                                {
                                    setupUrl = dl;
                                    assetName = name;
                                    break;
                                }
                            }
                        }
                    }

                    var ask = MessageBox.Show(
                        owner,
                        "Đã có Fone v" + latest + "!\nPhiên bản hiện tại: v" + currentVersion + ".\nBạn có muốn tải và cài đặt tự động ngay bây giờ không?",
                        "Có bản cập nhật Fone mới",
                        MessageBoxButtons.YesNo,
                        MessageBoxIcon.Question);

                    if (ask != DialogResult.Yes) return;

                    if (string.IsNullOrEmpty(setupUrl))
                    {
                        onOpenUrl?.Invoke(releaseUrl);
                        return;
                    }

                    dlg = new UpdateProgressDialog(palette, "Đang tải Fone v" + latest + "…", "Tệp: " + assetName);
                    dlg.Show(owner);

                    string dest = Path.Combine(Path.GetTempPath(), assetName);
                    string part = dest + ".part";
                    using (var dlClient = new HttpClient { Timeout = TimeSpan.FromMinutes(3) })
                    {
                        dlClient.DefaultRequestHeaders.UserAgent.ParseAdd("Fone-Updater/" + currentVersion);
                        using (var resp = await dlClient.GetAsync(setupUrl, HttpCompletionOption.ResponseHeadersRead))
                        {
                            resp.EnsureSuccessStatusCode();
                            long total = resp.Content.Headers.ContentLength ?? 0;
                            long received = 0;
                            using (var stream = await resp.Content.ReadAsStreamAsync())
                            using (var fs = new FileStream(part, FileMode.Create, FileAccess.Write, FileShare.None, 65536, true))
                            {
                                var buf = new byte[65536];
                                int read;
                                while ((read = await stream.ReadAsync(buf, 0, buf.Length)) > 0)
                                {
                                    await fs.WriteAsync(buf, 0, read);
                                    received += read;
                                    if (total > 0)
                                    {
                                        int pct = (int)Math.Min(100, received * 100 / total);
                                        dlg.SetStatus(
                                            "Đang tải Fone v" + latest + "…",
                                            string.Format("{0} ({1:F0} / {2:F0} KB) — {3}%", assetName, received / 1024.0, total / 1024.0, pct),
                                            pct);
                                    }
                                    else
                                    {
                                        dlg.SetStatus(
                                            "Đang tải Fone v" + latest + "…",
                                            string.Format("Đã tải {0:F0} KB…", received / 1024.0),
                                            null);
                                    }
                                }
                            }
                        }
                    }

                    if (File.Exists(dest)) File.Delete(dest);
                    File.Move(part, dest);

                    dlg.SetStatus("Đang cài đặt Fone v" + latest + "…", "Trình cài đặt sẽ tự cập nhật và mở lại Fone.", null);
                    await Task.Delay(300);

                    Process.Start(new ProcessStartInfo
                    {
                        FileName = dest,
                        Arguments = "/SILENT /CLOSEAPPLICATIONS /RESTARTAPPLICATIONS",
                        UseShellExecute = true
                    });

                    dlg.Close();
                    dlg.Dispose();
                    dlg = null;
                    Application.Exit();
                }
            }
            catch (Exception ex)
            {
                if (dlg != null && !dlg.IsDisposed)
                {
                    dlg.Close();
                    dlg.Dispose();
                }
                MessageBox.Show(
                    owner,
                    "Không kiểm tra được cập nhật Fone:\n" + ex.Message + "\n\nBạn có thể tải thủ công tại: " + DownloadPage,
                    "Cập nhật Fone",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Warning);
            }
        }
    }
}

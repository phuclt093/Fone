using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Reflection;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace FoneBrowser
{
    internal static class Program
    {
        [STAThread]
        private static void Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new FoneMainForm(args));
        }
    }

    internal sealed class TabState
    {
        public TabPage Page;
        public WebView2 View;
        public Label Placeholder;
        public string Url = "fone://newtab";
        public string Title = "Tab mới";
        public bool Hibernated;
        public DateTime LastActiveUtc = DateTime.UtcNow;
        public bool Initializing;
    }

    internal sealed class FoneMainForm : Form
    {
        private static readonly string AppVersion =
            (Assembly.GetExecutingAssembly().GetName().Version != null)
                ? string.Format(
                    "{0}.{1}.{2}",
                    Assembly.GetExecutingAssembly().GetName().Version.Major,
                    Assembly.GetExecutingAssembly().GetName().Version.Minor,
                    Assembly.GetExecutingAssembly().GetName().Version.Build)
                : "0.1.0";

        private static readonly string[] BlockedDomains =
        {
            "doubleclick.net", "googlesyndication.com", "googleadservices.com",
            "google-analytics.com", "googletagmanager.com", "googletagservices.com",
            "adservice.google.com", "connect.facebook.net", "analytics.tiktok.com",
            "ads-twitter.com", "adnxs.com", "adsrvr.org", "amazon-adsystem.com",
            "criteo.com", "criteo.net", "taboola.com", "outbrain.com", "pubmatic.com",
            "rubiconproject.com", "openx.net", "scorecardresearch.com", "quantserve.com",
            "hotjar.com", "fullstory.com", "mixpanel.com", "segment.io", "clarity.ms",
            "popads.net", "popcash.net", "propellerads.com", "mgid.com", "revcontent.com",
            "admicro.vn", "mediacdn.vn", "eclick.vn", "ants.vn", "novanet.vn", "adtima.vn"
        };

        private readonly TabControl _tabs = new TabControl();
        private readonly List<TabState> _tabStates = new List<TabState>();
        private readonly Stack<Tuple<string, string>> _closedTabs = new Stack<Tuple<string, string>>();
        private readonly TextBox _urlBox = new TextBox();
        private readonly Button _btnBack = new Button();
        private readonly Button _btnFwd = new Button();
        private readonly Button _btnReload = new Button();
        private readonly Button _btnNewTab = new Button();
        private readonly Button _btnAdBlock = new Button();
        private readonly Button _btnRam = new Button();
        private readonly Button _btnUpdate = new Button();
        private readonly Label _statusLabel = new Label();
        private readonly Timer _ramTimer = new Timer();
        private readonly Timer _hibTimer = new Timer();
        private readonly string _userDataDir;

        private CoreWebView2Environment _sharedEnv;
        private bool _adBlockEnabled = true;
        private int _blockedCount;
        private int _hibernateMinutes = 5;
        private double _lastRamMb;

        public FoneMainForm(string[] initialArgs)
        {
            Text = "Fone Browser v" + AppVersion;
            Width = 1280;
            Height = 820;
            StartPosition = FormStartPosition.CenterScreen;
            KeyPreview = true;
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

            _userDataDir = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "FoneBrowser",
                "WebView2Data"
            );
            Directory.CreateDirectory(_userDataDir);

            BuildLayout();
            KeyDown += OnMainKeyDown;

            _ramTimer.Interval = 3000;
            _ramTimer.Tick += (s, e) => UpdateRamDisplay();
            _ramTimer.Start();

            _hibTimer.Interval = 30000;
            _hibTimer.Tick += (s, e) => AutoHibernateIdleTabs();
            _hibTimer.Start();

            Shown += async (s, e) =>
            {
                await EnsureEnvironmentAsync();
                if (initialArgs != null && initialArgs.Length > 0)
                {
                    bool first = true;
                    foreach (var a in initialArgs)
                    {
                        if (string.IsNullOrWhiteSpace(a) || a.StartsWith("-")) continue;
                        await OpenTabAsync(NormalizeInput(a), first);
                        first = false;
                    }
                    if (_tabStates.Count == 0) await OpenTabAsync("fone://newtab", true);
                }
                else
                {
                    await OpenTabAsync("fone://newtab", true);
                }
                UpdateRamDisplay();
            };
        }

        private void BuildLayout()
        {
            var topBar = new Panel
            {
                Dock = DockStyle.Top,
                Height = 44,
                BackColor = Color.FromArgb(248, 250, 252),
                Padding = new Padding(6, 6, 6, 6)
            };

            var flowLeft = new FlowLayoutPanel
            {
                Dock = DockStyle.Left,
                AutoSize = true,
                WrapContents = false
            };

            ConfigureToolbarBtn(_btnBack, "←", "Quay lại (Alt+←)", (s, e) => ActiveTab()?.View?.CoreWebView2?.GoBack());
            ConfigureToolbarBtn(_btnFwd, "→", "Đi tiếp (Alt+→)", (s, e) => ActiveTab()?.View?.CoreWebView2?.GoForward());
            ConfigureToolbarBtn(_btnReload, "↻", "Tải lại (Ctrl+R)", (s, e) => ReloadActiveTab());
            ConfigureToolbarBtn(_btnNewTab, "+", "Tab mới (Ctrl+T)", async (s, e) => await OpenTabAsync("fone://newtab", true));
            flowLeft.Controls.AddRange(new Control[] { _btnBack, _btnFwd, _btnReload, _btnNewTab });

            var flowRight = new FlowLayoutPanel
            {
                Dock = DockStyle.Right,
                AutoSize = true,
                WrapContents = false
            };

            ConfigurePillBtn(_btnAdBlock, "🛡 AdBlock", "Bật/tắt chặn quảng cáo & tracker gốc", (s, e) => ToggleAdBlock());
            ConfigurePillBtn(_btnRam, "RAM: …", "Nhấn để ngủ đông mọi tab nền (Ctrl+Shift+H)", (s, e) => HibernateBackgroundTabs(true));
            ConfigurePillBtn(_btnUpdate, "🔄 Cập nhật", "Kiểm tra phiên bản Fone mới", async (s, e) => await CheckUpdatesAsync());
            flowRight.Controls.AddRange(new Control[] { _btnAdBlock, _btnRam, _btnUpdate });

            var urlWrap = new Panel
            {
                Dock = DockStyle.Fill,
                Padding = new Padding(8, 3, 8, 2)
            };
            _urlBox.Dock = DockStyle.Fill;
            _urlBox.Font = new Font("Segoe UI", 10.5f);
            _urlBox.KeyDown += async (s, e) =>
            {
                if (e.KeyCode == Keys.Enter)
                {
                    e.SuppressKeyPress = true;
                    await NavigateActiveAsync(_urlBox.Text);
                }
            };
            urlWrap.Controls.Add(_urlBox);

            topBar.Controls.Add(urlWrap);
            topBar.Controls.Add(flowLeft);
            topBar.Controls.Add(flowRight);

            _tabs.Dock = DockStyle.Fill;
            _tabs.Font = new Font("Segoe UI", 9.5f);
            _tabs.SelectedIndexChanged += async (s, e) => await OnTabSwitchedAsync();
            _tabs.MouseUp += OnTabMouseUp;

            _statusLabel.Dock = DockStyle.Bottom;
            _statusLabel.Height = 22;
            _statusLabel.BackColor = Color.FromArgb(241, 245, 249);
            _statusLabel.ForeColor = Color.FromArgb(71, 85, 105);
            _statusLabel.Padding = new Padding(8, 3, 8, 0);
            _statusLabel.Font = new Font("Segoe UI", 8.5f);
            _statusLabel.Text = "Fone v" + AppVersion + " sẵn sàng — siêu nhẹ, tối ưu RAM";

            Controls.Add(_tabs);
            Controls.Add(topBar);
            Controls.Add(_statusLabel);
            SyncAdBlockBtn();
        }

        private void ConfigureToolbarBtn(Button btn, string text, string tip, EventHandler onClick)
        {
            btn.Text = text;
            btn.Width = 34;
            btn.Height = 30;
            btn.FlatStyle = FlatStyle.Flat;
            btn.FlatAppearance.BorderSize = 0;
            btn.BackColor = Color.Transparent;
            btn.Font = new Font("Segoe UI", 10.5f, FontStyle.Bold);
            btn.Margin = new Padding(1, 0, 1, 0);
            btn.Click += onClick;
            new ToolTip().SetToolTip(btn, tip);
        }

        private void ConfigurePillBtn(Button btn, string text, string tip, EventHandler onClick)
        {
            btn.Text = text;
            btn.AutoSize = true;
            btn.Height = 30;
            btn.FlatStyle = FlatStyle.Flat;
            btn.FlatAppearance.BorderColor = Color.FromArgb(203, 213, 225);
            btn.BackColor = Color.White;
            btn.Font = new Font("Segoe UI", 8.5f, FontStyle.Bold);
            btn.Margin = new Padding(3, 0, 2, 0);
            btn.Padding = new Padding(6, 0, 6, 0);
            btn.Click += onClick;
            new ToolTip().SetToolTip(btn, tip);
        }

        private async Task EnsureEnvironmentAsync()
        {
            if (_sharedEnv != null) return;
            try
            {
                var opts = new CoreWebView2EnvironmentOptions("--disable-features=msSmartScreenProtection --autoplay-policy=document-user-activation-required");
                _sharedEnv = await CoreWebView2Environment.CreateAsync(null, _userDataDir, opts);
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    "Máy chưa có Microsoft Edge WebView2 Runtime.\nTải miễn phí tại: https://go.microsoft.com/fwlink/p/?LinkId=2124703\n\nChi tiết: " + ex.Message,
                    "Fone Browser",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Warning
                );
            }
        }

        private TabState ActiveTab()
        {
            int idx = _tabs.SelectedIndex;
            return (idx >= 0 && idx < _tabStates.Count) ? _tabStates[idx] : null;
        }

        private async Task OpenTabAsync(string url, bool selectTab)
        {
            var page = new TabPage("Tab mới");
            var state = new TabState
            {
                Page = page,
                Url = string.IsNullOrWhiteSpace(url) ? "fone://newtab" : url,
                Title = DisplayHost(url),
                Hibernated = false,
                LastActiveUtc = DateTime.UtcNow
            };
            _tabStates.Add(state);
            _tabs.TabPages.Add(page);

            if (selectTab)
            {
                _tabs.SelectedTab = page;
            }
            await WakeTabAsync(state);
        }

        private async Task WakeTabAsync(TabState state)
        {
            if (state == null || state.Initializing) return;
            state.LastActiveUtc = DateTime.UtcNow;
            if (!state.Hibernated && state.View != null) return;

            await EnsureEnvironmentAsync();
            if (_sharedEnv == null) return;

            state.Initializing = true;
            try
            {
                if (state.Placeholder != null)
                {
                    state.Page.Controls.Remove(state.Placeholder);
                    state.Placeholder.Dispose();
                    state.Placeholder = null;
                }

                var wv = new WebView2 { Dock = DockStyle.Fill };
                state.View = wv;
                state.Hibernated = false;
                state.Page.Controls.Add(wv);

                await wv.EnsureCoreWebView2Async(_sharedEnv);
                var core = wv.CoreWebView2;
                core.Settings.AreDevToolsEnabled = true;
                core.Settings.IsStatusBarEnabled = false;
                core.Settings.UserAgent = core.Settings.UserAgent + " Fone/" + AppVersion;

                core.AddWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All);
                core.WebResourceRequested += (s, args) => OnWebResourceRequested(state, core, args);
                core.NavigationStarting += (s, args) =>
                {
                    if (!args.Uri.StartsWith("data:", StringComparison.OrdinalIgnoreCase))
                    {
                        state.Url = args.Uri;
                        SyncToolbar(state);
                    }
                };
                core.DocumentTitleChanged += (s, args) =>
                {
                    if (!string.IsNullOrWhiteSpace(core.DocumentTitle))
                    {
                        state.Title = core.DocumentTitle;
                        UpdateTabTitle(state);
                    }
                };
                core.NewWindowRequested += async (s, args) =>
                {
                    args.Handled = true;
                    await OpenTabAsync(args.Uri, true);
                };

                NavigateTabCore(state, state.Url);
                UpdateTabTitle(state);
                SyncToolbar(state);
            }
            finally
            {
                state.Initializing = false;
            }
        }

        private void NavigateTabCore(TabState state, string url)
        {
            state.Url = string.IsNullOrWhiteSpace(url) ? "fone://newtab" : url;
            if (state.View == null || state.View.CoreWebView2 == null) return;
            if (state.Url.Equals("fone://newtab", StringComparison.OrdinalIgnoreCase))
            {
                state.Title = "Tab mới";
                state.View.CoreWebView2.NavigateToString(BuildNewTabHtml());
            }
            else
            {
                state.View.CoreWebView2.Navigate(state.Url);
            }
            UpdateTabTitle(state);
            SyncToolbar(state);
        }

        private async Task NavigateActiveAsync(string raw)
        {
            var tab = ActiveTab();
            if (tab == null)
            {
                await OpenTabAsync(NormalizeInput(raw), true);
                return;
            }
            tab.Url = NormalizeInput(raw);
            if (tab.Hibernated || tab.View == null)
            {
                await WakeTabAsync(tab);
            }
            else
            {
                NavigateTabCore(tab, tab.Url);
            }
        }

        private void ReloadActiveTab()
        {
            var tab = ActiveTab();
            if (tab == null || tab.View == null || tab.View.CoreWebView2 == null) return;
            if (tab.Url.Equals("fone://newtab", StringComparison.OrdinalIgnoreCase))
                NavigateTabCore(tab, "fone://newtab");
            else
                tab.View.CoreWebView2.Reload();
        }

        private void OnWebResourceRequested(TabState state, CoreWebView2 core, CoreWebView2WebResourceRequestedEventArgs args)
        {
            if (!_adBlockEnabled) return;
            try
            {
                var reqUri = new Uri(args.Request.Uri);
                var host = reqUri.Host.ToLowerInvariant();
                string pageHost = "";
                if (Uri.TryCreate(state.Url, UriKind.Absolute, out var pageUri))
                    pageHost = pageUri.Host.ToLowerInvariant();

                // Chỉ chặn third-party ads/tracker để không hỏng trang chính
                if (!string.IsNullOrEmpty(pageHost) && (host == pageHost || host.EndsWith("." + pageHost)))
                    return;

                foreach (var dom in BlockedDomains)
                {
                    if (host == dom || host.EndsWith("." + dom))
                    {
                        args.Response = _sharedEnv.CreateWebResourceResponse(null, 403, "Blocked", "Content-Type: text/plain");
                        _blockedCount++;
                        return;
                    }
                }
            }
            catch { }
        }

        private bool HibernateTab(TabState state)
        {
            if (state == null || state.Hibernated || state == ActiveTab() || state.View == null) return false;
            if (state.Url.Equals("fone://newtab", StringComparison.OrdinalIgnoreCase)) return false;

            state.Page.Controls.Remove(state.View);
            state.View.Dispose();
            state.View = null;
            state.Hibernated = true;

            state.Placeholder = new Label
            {
                Dock = DockStyle.Fill,
                TextAlign = ContentAlignment.MiddleCenter,
                ForeColor = Color.FromArgb(100, 116, 139),
                Font = new Font("Segoe UI", 10.5f),
                Text = "💤 Tab đang ngủ đông để tiết kiệm RAM\r\n" + state.Url
            };
            state.Page.Controls.Add(state.Placeholder);
            UpdateTabTitle(state);
            return true;
        }

        private void HibernateBackgroundTabs(bool notify)
        {
            int count = 0;
            foreach (var t in _tabStates)
            {
                if (HibernateTab(t)) count++;
            }
            UpdateRamDisplay();
            if (notify)
            {
                _statusLabel.Text = count > 0
                    ? string.Format("💤 Đã ngủ đông {0} tab nền để giải phóng RAM.", count)
                    : "Không có tab nền nào đang hoạt động để ngủ đông.";
            }
        }

        private void AutoHibernateIdleTabs()
        {
            if (_hibernateMinutes <= 0) return;
            var now = DateTime.UtcNow;
            int count = 0;
            foreach (var t in _tabStates)
            {
                if (t == ActiveTab() || t.Hibernated) continue;
                if ((now - t.LastActiveUtc).TotalMinutes >= _hibernateMinutes)
                {
                    if (HibernateTab(t)) count++;
                }
            }
            if (count > 0)
            {
                _statusLabel.Text = string.Format("💤 Tự ngủ đông {0} tab nền nhàn rỗi quá {1} phút.", count, _hibernateMinutes);
                UpdateRamDisplay();
            }
        }

        private async Task OnTabSwitchedAsync()
        {
            var tab = ActiveTab();
            if (tab == null) return;
            if (tab.Hibernated)
                await WakeTabAsync(tab);
            else
                tab.LastActiveUtc = DateTime.UtcNow;
            SyncToolbar(tab);
        }

        private void OnTabMouseUp(object sender, MouseEventArgs e)
        {
            if (e.Button != MouseButtons.Middle) return;
            for (int i = 0; i < _tabs.TabPages.Count; i++)
            {
                if (_tabs.GetTabRect(i).Contains(e.Location))
                {
                    CloseTabAt(i);
                    break;
                }
            }
        }

        private async void CloseTabAt(int idx)
        {
            if (idx < 0 || idx >= _tabStates.Count) return;
            var st = _tabStates[idx];
            if (!st.Url.Equals("fone://newtab", StringComparison.OrdinalIgnoreCase))
                _closedTabs.Push(Tuple.Create(st.Url, st.Title));

            if (st.View != null) st.View.Dispose();
            _tabStates.RemoveAt(idx);
            _tabs.TabPages.RemoveAt(idx);

            if (_tabStates.Count == 0)
                await OpenTabAsync("fone://newtab", true);
            else
                SyncToolbar(ActiveTab());
        }

        private void UpdateTabTitle(TabState st)
        {
            string raw = string.IsNullOrWhiteSpace(st.Title) ? DisplayHost(st.Url) : st.Title;
            if (raw.Length > 24) raw = raw.Substring(0, 23) + "…";
            st.Page.Text = (st.Hibernated ? "💤 " : "") + raw;
            if (st == ActiveTab()) Text = st.Title + " — Fone";
        }

        private void SyncToolbar(TabState st)
        {
            if (st == null || st != ActiveTab()) return;
            if (!_urlBox.Focused)
                _urlBox.Text = st.Url.Equals("fone://newtab", StringComparison.OrdinalIgnoreCase) ? "" : st.Url;
            bool hasCore = st.View != null && st.View.CoreWebView2 != null;
            _btnBack.Enabled = hasCore && st.View.CoreWebView2.CanGoBack;
            _btnFwd.Enabled = hasCore && st.View.CoreWebView2.CanGoForward;
            Text = (string.IsNullOrWhiteSpace(st.Title) ? "Fone Browser" : st.Title + " — Fone");
        }

        private void ToggleAdBlock()
        {
            _adBlockEnabled = !_adBlockEnabled;
            SyncAdBlockBtn();
            ReloadActiveTab();
            _statusLabel.Text = _adBlockEnabled ? "🛡 Đã bật chặn quảng cáo & tracker." : "🛡 Đã tắt chặn quảng cáo.";
        }

        private void SyncAdBlockBtn()
        {
            _btnAdBlock.Text = _adBlockEnabled ? "🛡 AdBlock" : "🛡 Tắt";
            _btnAdBlock.ForeColor = _adBlockEnabled ? Color.FromArgb(232, 72, 44) : Color.FromArgb(100, 116, 139);
        }

        private void UpdateRamDisplay()
        {
            try
            {
                long bytes = Process.GetCurrentProcess().WorkingSet64;
                int childCount = 0;
                foreach (var p in Process.GetProcessesByName("msedgewebview2"))
                {
                    try
                    {
                        bytes += p.WorkingSet64;
                        childCount++;
                        if (p.PriorityClass == ProcessPriorityClass.Normal)
                            p.PriorityClass = ProcessPriorityClass.BelowNormal;
                    }
                    catch { }
                    finally { p.Dispose(); }
                }
                _lastRamMb = bytes / (1024.0 * 1024.0);
                int hib = _tabStates.Count(t => t.Hibernated);
                _btnRam.Text = hib > 0
                    ? string.Format("RAM {0:F0}MB · {1}💤", _lastRamMb, hib)
                    : string.Format("RAM {0:F0}MB", _lastRamMb);
                _btnRam.ForeColor = _lastRamMb < 260
                    ? Color.FromArgb(21, 128, 61)
                    : (_lastRamMb < 520 ? Color.FromArgb(180, 83, 9) : Color.FromArgb(185, 28, 28));
            }
            catch { }
        }

        private async void OnMainKeyDown(object sender, KeyEventArgs e)
        {
            if (e.Control && !e.Shift && e.KeyCode == Keys.T)
            {
                e.SuppressKeyPress = true;
                await OpenTabAsync("fone://newtab", true);
                _urlBox.Focus();
            }
            else if (e.Control && e.Shift && e.KeyCode == Keys.T)
            {
                e.SuppressKeyPress = true;
                if (_closedTabs.Count > 0)
                {
                    var prev = _closedTabs.Pop();
                    await OpenTabAsync(prev.Item1, true);
                }
            }
            else if (e.Control && !e.Shift && e.KeyCode == Keys.W)
            {
                e.SuppressKeyPress = true;
                CloseTabAt(_tabs.SelectedIndex);
            }
            else if (e.Control && e.KeyCode == Keys.L)
            {
                e.SuppressKeyPress = true;
                _urlBox.Focus();
                _urlBox.SelectAll();
            }
            else if ((e.Control && e.KeyCode == Keys.R) || e.KeyCode == Keys.F5)
            {
                e.SuppressKeyPress = true;
                ReloadActiveTab();
            }
            else if (e.Control && e.Shift && e.KeyCode == Keys.H)
            {
                e.SuppressKeyPress = true;
                HibernateBackgroundTabs(true);
            }
            else if (e.Alt && e.KeyCode == Keys.Left)
            {
                ActiveTab()?.View?.CoreWebView2?.GoBack();
            }
            else if (e.Alt && e.KeyCode == Keys.Right)
            {
                ActiveTab()?.View?.CoreWebView2?.GoForward();
            }
        }

        private async Task CheckUpdatesAsync()
        {
            _btnUpdate.Enabled = false;
            _statusLabel.Text = "🔄 Đang kiểm tra phiên bản Fone mới…";
            try
            {
                using (var http = new HttpClient { Timeout = TimeSpan.FromSeconds(12) })
                {
                    http.DefaultRequestHeaders.UserAgent.ParseAdd("Fone/" + AppVersion);
                    string json = null;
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
                    string tag = (data.ContainsKey("tag_name") ? Convert.ToString(data["tag_name"]) : Convert.ToString(data["version"])) ?? "";
                    string latest = tag.Trim().TrimStart('v', 'V');
                    if (CompareSemVer(latest, AppVersion) <= 0)
                    {
                        MessageBox.Show("Fone đã là phiên bản mới nhất (v" + AppVersion + ").", "Cập nhật Fone", MessageBoxButtons.OK, MessageBoxIcon.Information);
                        return;
                    }

                    string setupUrl = null;
                    if (data.ContainsKey("assets") && data["assets"] is System.Collections.ArrayList arr)
                    {
                        foreach (Dictionary<string, object> a in arr)
                        {
                            string name = Convert.ToString(a["name"]) ?? "";
                            string dl = Convert.ToString(a["browser_download_url"]) ?? "";
                            if (name.EndsWith(".exe", StringComparison.OrdinalIgnoreCase) && name.IndexOf("setup", StringComparison.OrdinalIgnoreCase) >= 0)
                            {
                                setupUrl = dl;
                                break;
                            }
                        }
                    }

                    var ask = MessageBox.Show(
                        "Đã có phiên bản Fone v" + latest + " (hiện tại v" + AppVersion + ").\nBạn có muốn tải và tự động cài đặt ngay không?",
                        "Có bản cập nhật Fone mới",
                        MessageBoxButtons.YesNo,
                        MessageBoxIcon.Question
                    );
                    if (ask == DialogResult.Yes && !string.IsNullOrEmpty(setupUrl))
                    {
                        _statusLabel.Text = "⬇ Đang tải Fone v" + latest + "…";
                        string dest = Path.Combine(Path.GetTempPath(), "Fone-Setup-" + latest + ".exe");
                        var bytes = await http.GetByteArrayAsync(setupUrl);
                        File.WriteAllBytes(dest, bytes);
                        Process.Start(new ProcessStartInfo
                        {
                            FileName = dest,
                            Arguments = "/SILENT /CLOSEAPPLICATIONS /RESTARTAPPLICATIONS",
                            UseShellExecute = true
                        });
                        Application.Exit();
                    }
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show("Không kiểm tra được cập nhật: " + ex.Message, "Cập nhật Fone", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
            finally
            {
                _btnUpdate.Enabled = true;
                _statusLabel.Text = "Fone v" + AppVersion + " sẵn sàng";
            }
        }

        private static int CompareSemVer(string a, string b)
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
            var parts = s.Trim().TrimStart('v', 'V').Split('.');
            for (int i = 0; i < Math.Min(3, parts.Length); i++)
            {
                var m = Regex.Match(parts[i], @"^\d+");
                if (m.Success) int.TryParse(m.Value, out r[i]);
            }
            return r;
        }

        private static string NormalizeInput(string raw)
        {
            string t = (raw ?? "").Trim();
            if (string.IsNullOrEmpty(t)) return "fone://newtab";
            if (t.StartsWith("fone://", StringComparison.OrdinalIgnoreCase)) return t.ToLowerInvariant();
            if (Regex.IsMatch(t, @"^https?://", RegexOptions.IgnoreCase)) return t;
            if (!t.Contains(" ") && (Regex.IsMatch(t, @"^localhost(:\d+)?(/.*)?$", RegexOptions.IgnoreCase) || Regex.IsMatch(t, @"^\d+\.\d+\.\d+\.\d+")))
                return "http://" + t;
            if (!t.Contains(" ") && Regex.IsMatch(t, @"^[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+(:\d+)?(/.*)?$"))
                return "https://" + t;
            return "https://www.google.com/search?q=" + Uri.EscapeDataString(t);
        }

        private static string DisplayHost(string url)
        {
            if (string.IsNullOrEmpty(url) || url.StartsWith("fone://", StringComparison.OrdinalIgnoreCase))
                return "Tab mới";
            if (Uri.TryCreate(url, UriKind.Absolute, out var u))
                return u.Host.StartsWith("www.") ? u.Host.Substring(4) : u.Host;
            return url;
        }

        private string BuildNewTabHtml()
        {
            int hib = _tabStates.Count(t => t.Hibernated);
            return @"<!doctype html><html lang='vi'><head><meta charset='utf-8'><title>Tab mới — Fone</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px;background:radial-gradient(900px 460px at 50% -10%,rgba(255,90,54,.14),transparent 62%),#0e1017;color:#eef1f7;font-family:'Segoe UI',system-ui,sans-serif}
.wrap{width:100%;max-width:660px;text-align:center}
.head{display:inline-flex;align-items:center;gap:14px;margin-bottom:22px}.brand{font-size:30px;font-weight:800;letter-spacing:-.02em;text-align:left}.sub{font-size:13px;color:#8e97ab}
form{display:flex;gap:8px;background:#161923;border:1.5px solid #262c3d;border-radius:999px;padding:6px 8px 6px 20px;margin:18px 0;transition:border-color .15s}
form:focus-within{border-color:#ff5a36}
input{flex:1;border:0;outline:0;background:transparent;color:#eef1f7;font-size:15px}button{border:0;border-radius:999px;padding:9px 22px;background:linear-gradient(135deg,#ff3b5c,#ff6b35);color:#fff;font-weight:700;cursor:pointer}
.pills{display:flex;gap:12px;justify-content:center;flex-wrap:wrap;margin-bottom:24px;font-size:12.5px;color:#8e97ab}.pills b{color:#eef1f7}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(108px,1fr));gap:10px}
a.tile{display:flex;flex-direction:column;align-items:center;gap:6px;padding:14px 8px;border-radius:14px;background:#161923;border:1px solid #252b3b;color:#e6eaf3;text-decoration:none;font-size:13px;font-weight:600;transition:border-color .15s,transform .15s}
a.tile:hover{border-color:#ff5a36;transform:translateY(-2px)}
</style></head><body><div class='wrap'>
<div class='head'><svg width='48' height='48' viewBox='0 0 128 128' aria-hidden='true'><defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop offset='0%' stop-color='#ff3b5c'/><stop offset='52%' stop-color='#ff6b35'/><stop offset='100%' stop-color='#ffbe55'/></linearGradient></defs><rect x='6' y='6' width='116' height='116' rx='30' fill='#151822' stroke='#2b3145' stroke-width='2'/><path d='M32 32 L100 32 L87 51 L51 51 L46 61 L82 61 L71 78 L42 78 L34 98 L18 98 Z' fill='url(#g)'/></svg><div><div class='brand'>Fone <span style='font-size:13px;color:#8e97ab;font-weight:600'>v" + AppVersion + @"</span></div><div class='sub'>Lướt web siêu nhẹ · Tự ngủ đông tab nền · Chặn quảng cáo gốc</div></div></div>
<form id='sf'><input id='q' placeholder='Tìm với Google hoặc nhập địa chỉ web...' autofocus><button>Đi</button></form>
<div class='pills'><span>🛡 Đã chặn <b>" + _blockedCount + @"</b></span><span>·</span><span>💤 Ngủ đông <b>" + hib + @" tab</b></span><span>·</span><span>⚡ Nhân <b>WebView2</b></span></div>
<div class='grid'>
<a class='tile' href='https://www.google.com'>Google</a>
<a class='tile' href='https://www.youtube.com'>YouTube</a>
<a class='tile' href='https://github.com'>GitHub</a>
<a class='tile' href='https://lt-chipmunkt.pages.dev'>Chipmunk</a>
<a class='tile' href='https://offitpod.pages.dev'>OffitPod</a>
<a class='tile' href='https://vi.wikipedia.org'>Wikipedia</a>
</div></div>
<script>document.getElementById('sf').addEventListener('submit',e=>{e.preventDefault();const v=document.getElementById('q').value.trim();if(!v)return;if(/^https?:\/\//i.test(v))location.href=v;else if(!v.includes(' ')&&v.includes('.'))location.href='https://'+v;else location.href='https://www.google.com/search?q='+encodeURIComponent(v);});</script>
</body></html>";
        }
    }
}

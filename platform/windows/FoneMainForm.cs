using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace FoneBrowser
{
    internal sealed class DownloadItem
    {
        public string Name = "Đang chuẩn bị…";
        public string FullPath = "";
        public double Progress;
        public bool Done;
        public bool Failed;
    }

    internal sealed class FoneMainForm : Form
    {
        public static readonly string AppVersion =
            (Assembly.GetExecutingAssembly().GetName().Version != null)
                ? string.Format(
                    "{0}.{1}.{2}",
                    Assembly.GetExecutingAssembly().GetName().Version.Major,
                    Assembly.GetExecutingAssembly().GetName().Version.Minor,
                    Assembly.GetExecutingAssembly().GetName().Version.Build)
                : "0.1.13";

        private readonly FoneAppContext _app;
        private readonly FoneConfig _config;
        private readonly FoneStorage _storage;
        private readonly bool _isPrivate;
        private readonly string _userDataDir;
        private readonly string[] _initialArgs;

        private ThemePalette _palette;
        private readonly Bitmap _foneMiniIcon = ThemePalette.CreateFoneMiniIcon(16);
        private readonly Dictionary<string, Image> _faviconCache = new Dictionary<string, Image>(StringComparer.OrdinalIgnoreCase);

        private CoreWebView2Environment _sharedEnv;
        private int _webviewBrowserPid;

        private readonly List<BrowserTab> _tabs = new List<BrowserTab>();
        private BrowserTab _activeTab;
        private readonly Stack<Tuple<string, string>> _closedTabs = new Stack<Tuple<string, string>>();
        private readonly List<DownloadItem> _downloads = new List<DownloadItem>();
        private HashSet<string> _bookmarkUrls;

        private double _lastRamMb;
        private bool _ramMeasuring;
        private bool _isFullscreen;
        private FormWindowState _preFullState;
        private FormBorderStyle _preFullBorder;
        private string _sidebarMode; // null | "bookmarks" | "history"
        private bool _completionsDirty = true;
        private bool _omniboxFocused;
        private bool _omniboxDropHover;
        private bool _bookmarksBarDropHover;

        // UI Controls
        private readonly ToolTip _toolTip = new ToolTip();
        private ProtonTabStrip _tabStrip;
        private Panel _chromeTop;
        private Panel _toolbar;
        private Panel _omniboxWrap;
        private TextBox _urlBox;
        private Button _btnZoomPill;
        private VectorIconButton _btnSidebar;
        private VectorIconButton _btnBack;
        private VectorIconButton _btnFwd;
        private VectorIconButton _btnReload;
        private VectorIconButton _btnShield;
        private VectorIconButton _btnSecDrag;
        private VectorIconButton _btnBookmark;
        private VectorIconButton _btnDownloads;
        private VectorIconButton _btnMenu;

        private FlowLayoutPanel _bookmarksBar;
        private GradientProgressBar _progressBar;
        private Panel _mainBody;
        private Panel _sidebarRail;
        private VectorIconButton _btnRailBm;
        private VectorIconButton _btnRailHist;
        private VectorIconButton _btnRailDl;
        private VectorIconButton _btnRailShield;
        private VectorIconButton _btnRailSettings;
        private Panel _sidebarPanel;
        private Label _sidebarTitle;
        private FlowLayoutPanel _sidebarList;
        private Panel _webHost;
        private Label _toastPill;

        private Panel _findBar;
        private TextBox _findBox;
        private VectorIconButton _btnFindPrev;
        private VectorIconButton _btnFindNext;
        private VectorIconButton _btnFindClose;

        private readonly Timer _ramTimer = new Timer { Interval = 5000 };
        private readonly Timer _hibTimer = new Timer { Interval = 30000 };
        private readonly Timer _toastTimer = new Timer();

        public FoneMainForm(FoneAppContext app, string[] initialArgs, bool isPrivate)
        {
            _app = app;
            _config = app.Config;
            _storage = app.Storage;
            _isPrivate = isPrivate;
            _initialArgs = initialArgs;
            _bookmarkUrls = _storage.GetBookmarkUrlSet();
            _palette = ThemePalette.Create(_config.dark_mode, _isPrivate);

            Text = _isPrivate ? "[Ẩn danh] Pod" : "Pod";
            Width = 1280;
            Height = 820;
            MinimumSize = new Size(760, 480);
            StartPosition = FormStartPosition.CenterScreen;
            KeyPreview = true;
            DoubleBuffered = true;
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

            _userDataDir = Path.Combine(FoneConfig.BaseAppDir, "WebView2Data");
            Directory.CreateDirectory(_userDataDir);

            BuildLayout();
            ApplyTheme();

            _ramTimer.Tick += (s, e) => { if (_config.show_ram_badge) TriggerRamMeasureAsync(); };
            _ramTimer.Start();

            _hibTimer.Tick += (s, e) => AutoHibernateIdleTabs();
            _hibTimer.Start();

            _toastTimer.Tick += (s, e) => { _toastTimer.Stop(); _toastPill.Visible = false; };

            HandleCreated += (s, e) => ThemePalette.ApplyWindowTitleBarTheme(Handle, _palette.Dark, _palette.TabStripBg);
            FormClosing += OnMainFormClosing;
            Shown += OnFormShown;
        }

        private async void OnFormShown(object sender, EventArgs e)
        {
            await EnsureEnvironmentAsync();
            await InitializeStartupTabsAsync();
            if (_config.show_ram_badge) TriggerRamMeasureAsync();
        }

        private async Task InitializeStartupTabsAsync()
        {
            var urls = (_initialArgs ?? new string[0])
                .Where(a => !string.IsNullOrWhiteSpace(a) && !a.StartsWith("-"))
                .ToList();

            if (urls.Count > 0)
            {
                for (int i = 0; i < urls.Count; i++)
                    await OpenTabAsync(UrlUtils.NormalizeInput(urls[i], _config.search_engine), switchTab: i == 0);
            }
            else if (!_isPrivate && _config.restore_session)
            {
                var saved = _storage.LoadSession();
                if (saved.Count > 0)
                {
                    int activeIdx = saved.FindIndex(s => s.active);
                    if (activeIdx < 0) activeIdx = 0;
                    for (int i = 0; i < saved.Count; i++)
                    {
                        var s = saved[i];
                        var t = await OpenTabAsync(
                            s.url,
                            title: string.IsNullOrWhiteSpace(s.title) ? UrlUtils.DisplayHost(s.url) : s.title,
                            switchTab: i == activeIdx,
                            hibernated: i != activeIdx);
                        if (s.pinned) t.Pinned = true;
                    }
                    ReorderPinnedTabsFirst();
                }
                else
                {
                    await OpenTabAsync(_config.homepage, switchTab: true);
                }
            }
            else
            {
                await OpenTabAsync("pod://newtab", switchTab: true);
            }
        }

        // ==================== UI CONSTRUCTION ====================

        private void BuildLayout()
        {
            // 1. Proton Tab Strip
            _tabStrip = new ProtonTabStrip { Tabs = _tabs, FoneMiniIcon = _foneMiniIcon, ShowRamBadge = _config.show_ram_badge };
            _tabStrip.TabSelected += async t => await SelectTabAsync(t);
            _tabStrip.TabCloseRequested += t => CloseTab(t);
            _tabStrip.TabContextMenuRequested += ShowTabContextMenu;
            _tabStrip.NewTabRequested += async () =>
            {
                await OpenTabAsync("pod://newtab", switchTab: true);
                _urlBox.Focus();
            };
            _tabStrip.RamChipClicked += () => HibernateBackgroundTabs(notify: true);
            _tabStrip.TabReorderRequested += ReorderTab;
            _tabStrip.UrlDroppedOnStrip += async (url, title) => await OpenTabAsync(url, title: title, switchTab: true);

            // 2. Unified Chrome Top (Toolbar + Bookmarks Bar)
            _chromeTop = new Panel { Dock = DockStyle.Top, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink };
            _chromeTop.Paint += (s, e) =>
            {
                using (var pen = new Pen(_palette.ChromeBorder))
                    e.Graphics.DrawLine(pen, 0, _chromeTop.Height - 1, _chromeTop.Width, _chromeTop.Height - 1);
            };

            _toolbar = new Panel { Dock = DockStyle.Top, Height = 40, Padding = new Padding(6, 5, 6, 4) };

            var leftFlow = new FlowLayoutPanel { Dock = DockStyle.Left, AutoSize = true, WrapContents = false, BackColor = Color.Transparent, Margin = Padding.Empty };
            _btnSidebar = MakeIconBtn("sidebar", "Bật / Tắt thanh bên trái (Ctrl+Shift+S)", () => SetShowSidebarRail(!_config.show_sidebar_rail));
            _btnBack = MakeIconBtn("back", "Quay lại (Alt+←)", GoBack);
            _btnFwd = MakeIconBtn("forward", "Đi tiếp (Alt+→)", GoForward);
            _btnReload = MakeIconBtn("reload", "Tải lại / Dừng (Ctrl+R)", ReloadOrStop);
            leftFlow.Controls.AddRange(new Control[] { _btnSidebar, _btnBack, _btnFwd, _btnReload });

            var rightFlow = new FlowLayoutPanel { Dock = DockStyle.Right, AutoSize = true, WrapContents = false, BackColor = Color.Transparent, Margin = Padding.Empty };
            _btnDownloads = MakeIconBtn("download", "Tệp đã tải", () => ShowDownloadsPopup(_btnDownloads));
            _btnMenu = MakeIconBtn("menu", "Menu Pod", () => ShowMainMenuPopup(_btnMenu));
            rightFlow.Controls.AddRange(new Control[] { _btnDownloads, _btnMenu });

            var omniHost = new Panel { Dock = DockStyle.Fill, Padding = new Padding(8, 0, 8, 1), BackColor = Color.Transparent };
            _omniboxWrap = new Panel { Dock = DockStyle.Fill, Padding = new Padding(4, 3, 4, 3), AllowDrop = true };
            _omniboxWrap.Paint += PaintOmniboxWrap;
            _omniboxWrap.DragEnter += (s, e) => { _omniboxDropHover = true; e.Effect = DragDropEffects.Copy; _omniboxWrap.Invalidate(); };
            _omniboxWrap.DragLeave += (s, e) => { _omniboxDropHover = false; _omniboxWrap.Invalidate(); };
            _omniboxWrap.DragDrop += async (s, e) =>
            {
                _omniboxDropHover = false;
                _omniboxWrap.Invalidate();
                string url = ExtractAnyDroppedUrl(e.Data).Item1;
                if (!string.IsNullOrEmpty(url)) await NavigateCurrentAsync(url);
            };

            _btnShield = MakeIconBtn("shield", "Bảo vệ & Tối ưu RAM Pod", () => ShowShieldPopup(_btnShield), size: 24, iconSize: 14);
            _btnShield.Dock = DockStyle.Left;

            _btnSecDrag = MakeIconBtn("search", "Kéo biểu tượng này xuống thanh Dấu trang để tạo bookmark nhanh", () => { }, size: 24, iconSize: 13);
            _btnSecDrag.Dock = DockStyle.Left;
            _btnSecDrag.AllowDragOut = true;
            _btnSecDrag.DragInitiated += (s, e) =>
            {
                if (_activeTab == null || UrlUtils.IsInternalUrl(_activeTab.Url)) return;
                var data = new DataObject();
                data.SetData(DataFormats.UnicodeText, _activeTab.Url);
                data.SetData("FoneUrlTitle", _activeTab.Title ?? "");
                _btnSecDrag.DoDragDrop(data, DragDropEffects.Copy | DragDropEffects.Link);
            };

            _btnBookmark = MakeIconBtn("star", "Đánh dấu trang (Ctrl+D)", ToggleBookmark, size: 24, iconSize: 14);
            _btnBookmark.Dock = DockStyle.Right;

            _btnZoomPill = new Button
            {
                Dock = DockStyle.Right,
                Width = 46,
                FlatStyle = FlatStyle.Flat,
                Font = new Font("Segoe UI", 8f, FontStyle.Bold),
                Text = "100%",
                Visible = false,
                Cursor = Cursors.Hand,
                TabStop = false
            };
            _btnZoomPill.FlatAppearance.BorderSize = 0;
            _btnZoomPill.Click += (s, e) => ResetZoom();
            _toolTip.SetToolTip(_btnZoomPill, "Đặt lại thu phóng về 100% (Ctrl+0)");

            var urlBoxHolder = new Panel { Dock = DockStyle.Fill, Padding = new Padding(4, 3, 4, 0), BackColor = Color.Transparent };
            _urlBox = new TextBox
            {
                Dock = DockStyle.Fill,
                BorderStyle = BorderStyle.None,
                Font = new Font("Segoe UI", 9.8f),
                AutoCompleteMode = AutoCompleteMode.Suggest,
                AutoCompleteSource = AutoCompleteSource.CustomSource
            };
            _urlBox.GotFocus += (s, e) =>
            {
                _omniboxFocused = true;
                _urlBox.BackColor = _palette.OmniboxFocusBg;
                _omniboxWrap.Invalidate();
                if (_completionsDirty) RefreshUrlCompletions();
            };
            _urlBox.LostFocus += (s, e) =>
            {
                _omniboxFocused = false;
                _urlBox.BackColor = _palette.OmniboxBg;
                _omniboxWrap.Invalidate();
            };
            _urlBox.KeyDown += async (s, e) =>
            {
                if (e.KeyCode == Keys.Enter)
                {
                    e.SuppressKeyPress = true;
                    await NavigateCurrentAsync(_urlBox.Text);
                    _activeTab?.View?.Focus();
                }
            };
            _urlBox.ContextMenuStrip = BuildUrlBoxContextMenu();
            urlBoxHolder.Controls.Add(_urlBox);

            // WinForms Dock order: Fill first, then Left/Right
            _omniboxWrap.Controls.Add(urlBoxHolder);
            _omniboxWrap.Controls.Add(_btnSecDrag);
            _omniboxWrap.Controls.Add(_btnShield);
            _omniboxWrap.Controls.Add(_btnZoomPill);
            _omniboxWrap.Controls.Add(_btnBookmark);

            omniHost.Controls.Add(_omniboxWrap);
            _toolbar.Controls.Add(omniHost);
            _toolbar.Controls.Add(leftFlow);
            _toolbar.Controls.Add(rightFlow);

            // 2B. Bookmarks Bar
            _bookmarksBar = new FlowLayoutPanel
            {
                Dock = DockStyle.Top,
                Height = 30,
                WrapContents = false,
                AutoScroll = false,
                Padding = new Padding(8, 2, 8, 4),
                AllowDrop = true,
                Visible = _config.show_bookmarks_bar
            };
            _bookmarksBar.Paint += (s, e) =>
            {
                if (_bookmarksBarDropHover)
                {
                    using (var br = new SolidBrush(_palette.AccentSoft))
                    using (var pen = new Pen(_palette.Accent))
                    {
                        var r = new Rectangle(4, 1, _bookmarksBar.Width - 8, _bookmarksBar.Height - 4);
                        e.Graphics.FillRectangle(br, r);
                        e.Graphics.DrawRectangle(pen, r);
                    }
                }
            };
            _bookmarksBar.MouseUp += (s, e) =>
            {
                if (e.Button == MouseButtons.Right) ShowBookmarksBarEmptyMenu(_bookmarksBar.PointToScreen(e.Location));
            };
            _bookmarksBar.DragEnter += (s, e) => { _bookmarksBarDropHover = true; e.Effect = DragDropEffects.Copy; _bookmarksBar.Invalidate(); };
            _bookmarksBar.DragLeave += (s, e) => { _bookmarksBarDropHover = false; _bookmarksBar.Invalidate(); };
            _bookmarksBar.DragDrop += (s, e) =>
            {
                _bookmarksBarDropHover = false;
                _bookmarksBar.Invalidate();
                if (e.Data.GetDataPresent("FoneBookmarkUrl")) return;
                var dropped = ExtractAnyDroppedUrl(e.Data);
                if (!string.IsNullOrEmpty(dropped.Item1) && !UrlUtils.IsInternalUrl(dropped.Item1))
                    AddBookmarkDirect(dropped.Item1, dropped.Item2);
            };

            // Add bookmarksBar first (docked top below toolbar)
            _chromeTop.Controls.Add(_bookmarksBar);
            _chromeTop.Controls.Add(_toolbar);

            // 3. Progress Bar (2px)
            _progressBar = new GradientProgressBar();

            // 4. Find Bar (Dock Bottom, hidden by default)
            _findBar = new Panel { Dock = DockStyle.Bottom, Height = 38, Padding = new Padding(12, 5, 10, 5), Visible = false };
            _findBar.Paint += (s, e) =>
            {
                using (var pen = new Pen(_palette.ChromeBorder))
                    e.Graphics.DrawLine(pen, 0, 0, _findBar.Width, 0);
            };
            var lblFind = new Label { Text = "Tìm:", AutoSize = true, Dock = DockStyle.Left, TextAlign = ContentAlignment.MiddleLeft, Padding = new Padding(0, 5, 6, 0) };
            _findBox = new TextBox { Dock = DockStyle.Left, Width = 240, BorderStyle = BorderStyle.FixedSingle, Font = new Font("Segoe UI", 9.5f) };
            _findBox.TextChanged += (s, e) => FindInPage(forward: true);
            _findBox.KeyDown += (s, e) =>
            {
                if (e.KeyCode == Keys.Enter) { e.SuppressKeyPress = true; FindInPage(forward: !e.Shift); }
                else if (e.KeyCode == Keys.Escape) { e.SuppressKeyPress = true; HideFindBar(); }
            };
            _btnFindPrev = MakeIconBtn("up", "Kết quả trước", () => FindInPage(forward: false), size: 28, iconSize: 13);
            _btnFindPrev.Dock = DockStyle.Left;
            _btnFindNext = MakeIconBtn("down", "Kết quả tiếp", () => FindInPage(forward: true), size: 28, iconSize: 13);
            _btnFindNext.Dock = DockStyle.Left;
            _btnFindClose = MakeIconBtn("close", "Đóng (Esc)", HideFindBar, size: 28, iconSize: 13);
            _btnFindClose.Dock = DockStyle.Right;
            _findBar.Controls.Add(_btnFindNext);
            _findBar.Controls.Add(_btnFindPrev);
            _findBar.Controls.Add(_findBox);
            _findBar.Controls.Add(lblFind);
            _findBar.Controls.Add(_btnFindClose);

            // 5. Main Body: Sidebar Rail + Sidebar Panel + Web Host
            _mainBody = new Panel { Dock = DockStyle.Fill };

            _sidebarRail = new Panel { Dock = DockStyle.Left, Width = 40, Padding = new Padding(5, 6, 5, 6), Visible = _config.show_sidebar_rail };
            _sidebarRail.Paint += (s, e) =>
            {
                using (var pen = new Pen(_palette.ChromeBorder))
                    e.Graphics.DrawLine(pen, _sidebarRail.Width - 1, 0, _sidebarRail.Width - 1, _sidebarRail.Height);
            };
            _btnRailBm = MakeIconBtn("star", "Dấu trang (Bookmarks)", () => ToggleSidebarPanel("bookmarks"));
            _btnRailBm.Location = new Point(5, 8);
            _btnRailHist = MakeIconBtn("history", "Lịch sử duyệt web (Ctrl+H)", () => ToggleSidebarPanel("history"));
            _btnRailHist.Location = new Point(5, 44);
            _btnRailDl = MakeIconBtn("download", "Tệp đã tải xuống", () => ShowDownloadsPopup(_btnRailDl));
            _btnRailDl.Location = new Point(5, 80);
            _btnRailShield = MakeIconBtn("shield", "Trung tâm Tối ưu RAM & Chặn quảng cáo", () => ShowShieldPopup(_btnRailShield));
            _btnRailShield.Location = new Point(5, 116);
            _btnRailSettings = MakeIconBtn("settings", "Cài đặt Pod", async () => await OpenSettingsTabAsync());
            _sidebarRail.Controls.AddRange(new Control[] { _btnRailBm, _btnRailHist, _btnRailDl, _btnRailShield, _btnRailSettings });
            _sidebarRail.Resize += (s, e) => _btnRailSettings.Location = new Point(5, Math.Max(156, _sidebarRail.Height - 38));

            _sidebarPanel = new Panel { Dock = DockStyle.Left, Width = 256, Visible = false, Padding = new Padding(8, 8, 8, 8) };
            _sidebarPanel.Paint += (s, e) =>
            {
                using (var pen = new Pen(_palette.ChromeBorder))
                    e.Graphics.DrawLine(pen, _sidebarPanel.Width - 1, 0, _sidebarPanel.Width - 1, _sidebarPanel.Height);
            };
            var spHead = new Panel { Dock = DockStyle.Top, Height = 32 };
            _sidebarTitle = new Label { Text = "Dấu trang", Dock = DockStyle.Fill, Font = new Font("Segoe UI", 10f, FontStyle.Bold), TextAlign = ContentAlignment.MiddleLeft };
            var spClose = MakeIconBtn("close", "Đóng bảng bên", CloseSidebarPanel, size: 26, iconSize: 12);
            spClose.Dock = DockStyle.Right;
            spHead.Controls.Add(_sidebarTitle);
            spHead.Controls.Add(spClose);

            _sidebarList = new FlowLayoutPanel
            {
                Dock = DockStyle.Fill,
                FlowDirection = FlowDirection.TopDown,
                WrapContents = false,
                AutoScroll = true,
                Padding = new Padding(0, 6, 0, 6)
            };
            _sidebarPanel.Controls.Add(_sidebarList);
            _sidebarPanel.Controls.Add(spHead);

            _webHost = new Panel { Dock = DockStyle.Fill };
            _toastPill = new Label
            {
                AutoSize = true,
                MaximumSize = new Size(520, 28),
                Padding = new Padding(10, 5, 10, 5),
                Font = new Font("Segoe UI", 8.5f),
                BackColor = Color.FromArgb(28, 27, 34),
                ForeColor = Color.FromArgb(228, 228, 236),
                Visible = false,
                Anchor = AnchorStyles.Bottom | AnchorStyles.Left
            };
            _webHost.Controls.Add(_toastPill);
            _webHost.Resize += (s, e) => PositionToastPill();

            _mainBody.Controls.Add(_webHost);
            _mainBody.Controls.Add(_sidebarPanel);
            _mainBody.Controls.Add(_sidebarRail);

            // Root Z-Order (Fill first, then Bottom, then Top from inner to outer)
            Controls.Add(_mainBody);
            Controls.Add(_findBar);
            Controls.Add(_progressBar);
            Controls.Add(_chromeTop);
            Controls.Add(_tabStrip);

            RefreshBookmarksBar();
            RefreshUrlCompletions();
            SyncShieldButton();
        }

        private VectorIconButton MakeIconBtn(string iconName, string tip, Action onClick, int size = 30, int iconSize = 15)
        {
            var btn = new VectorIconButton
            {
                IconName = iconName,
                Size = new Size(size, size),
                IconSize = iconSize,
                Margin = new Padding(1, 0, 1, 0),
                Palette = _palette
            };
            btn.Click += (s, e) => onClick();
            _toolTip.SetToolTip(btn, tip);
            return btn;
        }

        private void PaintOmniboxWrap(object sender, PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            var r = new RectangleF(0.5f, 0.5f, _omniboxWrap.Width - 1.5f, _omniboxWrap.Height - 1.5f);
            Color fill = _omniboxDropHover ? _palette.AccentSoft : (_omniboxFocused ? _palette.OmniboxFocusBg : _palette.OmniboxBg);
            Color border = (_omniboxFocused || _omniboxDropHover) ? _palette.Accent : _palette.OmniboxBorder;
            using (var path = ThemePalette.RoundedRect(r, 6f))
            using (var br = new SolidBrush(fill))
            using (var pen = new Pen(border, _omniboxFocused ? 1.4f : 1f))
            {
                g.FillPath(br, path);
                g.DrawPath(pen, path);
            }
        }

        private void ApplyTheme()
        {
            _palette = ThemePalette.Create(_config.dark_mode, _isPrivate);
            BackColor = _palette.WindowBg;
            ForeColor = _palette.TextPrimary;

            _tabStrip.Palette = _palette;
            _tabStrip.Invalidate();

            _chromeTop.BackColor = _palette.ChromeTopBg;
            _toolbar.BackColor = _palette.ChromeTopBg;
            _bookmarksBar.BackColor = _palette.ChromeTopBg;
            _omniboxWrap.BackColor = _palette.ChromeTopBg;
            _urlBox.BackColor = _omniboxFocused ? _palette.OmniboxFocusBg : _palette.OmniboxBg;
            _urlBox.ForeColor = _palette.TextPrimary;
            _urlBox.ContextMenuStrip = BuildUrlBoxContextMenu();

            _btnZoomPill.BackColor = _palette.Dark ? Color.FromArgb(53, 52, 64) : Color.FromArgb(228, 228, 236);
            _btnZoomPill.ForeColor = _palette.TextPrimary;

            _sidebarRail.BackColor = _palette.SidebarRailBg;
            _sidebarPanel.BackColor = _palette.SidebarPanelBg;
            _sidebarTitle.ForeColor = _palette.TextPrimary;
            _sidebarList.BackColor = _palette.SidebarPanelBg;
            _webHost.BackColor = _palette.WindowBg;

            _findBar.BackColor = _palette.ChromeTopBg;
            _findBar.ForeColor = _palette.TextPrimary;
            _findBox.BackColor = _palette.OmniboxBg;
            _findBox.ForeColor = _palette.TextPrimary;

            foreach (var b in new[] { _btnSidebar, _btnBack, _btnFwd, _btnReload, _btnShield, _btnSecDrag, _btnBookmark, _btnDownloads, _btnMenu, _btnRailBm, _btnRailHist, _btnRailDl, _btnRailShield, _btnRailSettings, _btnFindPrev, _btnFindNext, _btnFindClose })
            {
                if (b != null) { b.Palette = _palette; b.Invalidate(); }
            }

            foreach (Control c in _sidebarPanel.Controls)
                foreach (Control sub in c.Controls)
                    if (sub is VectorIconButton vb) { vb.Palette = _palette; vb.Invalidate(); }

            if (IsHandleCreated)
                ThemePalette.ApplyWindowTitleBarTheme(Handle, _palette.Dark, _palette.TabStripBg);

            _omniboxWrap.Invalidate();
            _chromeTop.Invalidate(true);
            RefreshBookmarksBar();
            if (_sidebarPanel.Visible && !string.IsNullOrEmpty(_sidebarMode))
                PopulateSidebarPanel(_sidebarMode);
        }

        private void PositionToastPill()
        {
            if (_toastPill == null || _webHost == null) return;
            _toastPill.Location = new Point(10, Math.Max(8, _webHost.Height - _toastPill.Height - 10));
            _toastPill.BringToFront();
        }

        public void ShowToast(string msg, int autoHideMs = 2400)
        {
            if (IsDisposed) return;
            if (InvokeRequired) { BeginInvoke(new Action(() => ShowToast(msg, autoHideMs))); return; }
            _toastTimer.Stop();
            if (string.IsNullOrEmpty(msg)) { _toastPill.Visible = false; return; }
            _toastPill.Text = msg;
            _toastPill.Visible = true;
            PositionToastPill();
            if (autoHideMs > 0)
            {
                _toastTimer.Interval = autoHideMs;
                _toastTimer.Start();
            }
        }

        // ==================== WEBVIEW2 ENVIRONMENT & TABS ====================

        private async Task EnsureEnvironmentAsync()
        {
            if (_sharedEnv != null) return;
            try
            {
                string flags = "--disable-features=msSmartScreenProtection";
                if (_config.block_autoplay) flags += " --autoplay-policy=document-user-activation-required";
                var opts = new CoreWebView2EnvironmentOptions(flags);
                _sharedEnv = await CoreWebView2Environment.CreateAsync(null, _userDataDir, opts);
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    this,
                    "Máy chưa có Microsoft Edge WebView2 Runtime.\nTải miễn phí tại: https://go.microsoft.com/fwlink/p/?LinkId=2124703\n\nChi tiết: " + ex.Message,
                    "Pod Browser",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Warning);
            }
        }

        public async Task<BrowserTab> OpenTabAsync(string url = "pod://newtab", string title = "", bool switchTab = true, bool hibernated = false)
        {
            string cleanUrl = string.IsNullOrWhiteSpace(url) ? "pod://newtab" : url;
            var tab = new BrowserTab
            {
                Url = cleanUrl,
                Title = string.IsNullOrWhiteSpace(title) ? UrlUtils.DisplayHost(cleanUrl) : title,
                Hibernated = hibernated,
                LastActiveUtc = DateTime.UtcNow,
                Container = new Panel { Dock = DockStyle.Fill, Visible = false, BackColor = _palette.WindowBg }
            };

            _tabs.Add(tab);
            _webHost.Controls.Add(tab.Container);
            _toastPill.BringToFront();

            if (hibernated)
            {
                ShowHibernatedPlaceholder(tab);
            }

            if (switchTab || _activeTab == null)
                await SelectTabAsync(tab);
            else if (!hibernated)
                await WakeTabAsync(tab);

            _tabStrip.Invalidate();
            return tab;
        }

        public async Task SelectTabAsync(BrowserTab tab)
        {
            if (tab == null || !_tabs.Contains(tab)) return;
            foreach (var t in _tabs)
                t.Container.Visible = (t == tab);

            _activeTab = tab;
            _tabStrip.ActiveTab = tab;
            _tabStrip.Invalidate();

            if (tab.Hibernated || tab.View == null)
                await WakeTabAsync(tab);
            else
                tab.LastActiveUtc = DateTime.UtcNow;

            SyncToolbar(tab);
            UpdateWindowTitle();
        }

        private async Task WakeTabAsync(BrowserTab tab)
        {
            if (tab == null || tab.Initializing) return;
            tab.LastActiveUtc = DateTime.UtcNow;
            if (!tab.Hibernated && tab.View != null) return;

            await EnsureEnvironmentAsync();
            if (_sharedEnv == null) return;

            tab.Initializing = true;
            try
            {
                if (tab.Placeholder != null)
                {
                    tab.Container.Controls.Remove(tab.Placeholder);
                    tab.Placeholder.Dispose();
                    tab.Placeholder = null;
                }

                var wv = new WebView2 { Dock = DockStyle.Fill, DefaultBackgroundColor = _palette.WindowBg };
                tab.View = wv;
                tab.Hibernated = false;
                tab.Container.Controls.Add(wv);

                if (_isPrivate)
                {
                    var ctrlOpts = _sharedEnv.CreateCoreWebView2ControllerOptions();
                    ctrlOpts.IsInPrivateModeEnabled = true;
                    await wv.EnsureCoreWebView2Async(_sharedEnv, ctrlOpts);
                }
                else
                {
                    await wv.EnsureCoreWebView2Async(_sharedEnv);
                }

                var core = wv.CoreWebView2;
                if (_webviewBrowserPid == 0) _webviewBrowserPid = (int)core.BrowserProcessId;

                core.Settings.AreDevToolsEnabled = true;
                core.Settings.IsStatusBarEnabled = false;
                core.Settings.AreDefaultContextMenusEnabled = true;
                core.Settings.UserAgent = core.Settings.UserAgent + " Pod/" + AppVersion;
                wv.ZoomFactor = tab.ZoomLevel;

                await ApplyCosmeticAdblockAsync(tab);

                core.AddWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All);
                core.WebResourceRequested += (s, args) => OnWebResourceRequested(tab, args);
                core.NavigationStarting += (s, args) =>
                {
                    tab.IsLoading = true;
                    tab.Progress = 0.25;
                    if (!args.Uri.StartsWith("data:", StringComparison.OrdinalIgnoreCase) &&
                        !args.Uri.StartsWith("about:", StringComparison.OrdinalIgnoreCase))
                    {
                        tab.Url = args.Uri;
                    }
                    SyncToolbar(tab);
                };
                core.ContentLoading += (s, args) =>
                {
                    tab.Progress = 0.65;
                    if (tab == _activeTab) UpdateProgress(tab.Progress, true);
                };
                core.NavigationCompleted += (s, args) =>
                {
                    tab.IsLoading = false;
                    tab.Progress = 1.0;
                    string src = core.Source ?? "";
                    if (!string.IsNullOrEmpty(src) && !UrlUtils.IsInternalUrl(src) &&
                        !src.StartsWith("about:", StringComparison.OrdinalIgnoreCase) &&
                        !src.StartsWith("data:", StringComparison.OrdinalIgnoreCase))
                    {
                        tab.Url = src;
                        if (!string.IsNullOrWhiteSpace(core.DocumentTitle)) tab.Title = core.DocumentTitle;
                        if (!_isPrivate)
                        {
                            _storage.RecordVisit(tab.Url, tab.Title);
                            _completionsDirty = true;
                        }
                    }
                    _tabStrip.Invalidate();
                    SyncToolbar(tab);
                    UpdateWindowTitle();
                };
                core.SourceChanged += (s, args) =>
                {
                    string src = core.Source ?? "";
                    if (!string.IsNullOrEmpty(src) && !src.StartsWith("about:", StringComparison.OrdinalIgnoreCase) && !src.StartsWith("data:", StringComparison.OrdinalIgnoreCase))
                    {
                        tab.Url = src;
                        SyncToolbar(tab);
                    }
                };
                core.DocumentTitleChanged += (s, args) =>
                {
                    if (!string.IsNullOrWhiteSpace(core.DocumentTitle))
                    {
                        tab.Title = core.DocumentTitle;
                        _tabStrip.Invalidate();
                        if (tab == _activeTab) UpdateWindowTitle();
                    }
                };
                core.FaviconChanged += async (s, args) => await LoadTabFaviconAsync(tab);
                core.NewWindowRequested += async (s, args) =>
                {
                    args.Handled = true;
                    await OpenTabAsync(args.Uri, switchTab: true);
                };
                core.WindowCloseRequested += (s, args) => CloseTab(tab);
                core.WebMessageReceived += (s, args) => OnWebMessageReceived(tab, args);
                core.DownloadStarting += OnDownloadStarting;
                core.ContextMenuRequested += (s, args) => OnWebContextMenuRequested(tab, args);

                wv.ZoomFactorChanged += (s, args) =>
                {
                    tab.ZoomLevel = wv.ZoomFactor;
                    SyncToolbar(tab);
                };

                NavigateTabCore(tab, tab.Url);
            }
            catch (Exception ex)
            {
                ShowToast("Lỗi khởi tạo tab: " + ex.Message, 3200);
            }
            finally
            {
                tab.Initializing = false;
            }
        }

        private async Task ApplyCosmeticAdblockAsync(BrowserTab tab)
        {
            if (tab?.View?.CoreWebView2 == null) return;
            var core = tab.View.CoreWebView2;
            try
            {
                if (!string.IsNullOrEmpty(tab.CosmeticScriptId))
                {
                    core.RemoveScriptToExecuteOnDocumentCreated(tab.CosmeticScriptId);
                    tab.CosmeticScriptId = null;
                }
                if (_config.adblock_enabled)
                {
                    tab.CosmeticScriptId = await core.AddScriptToExecuteOnDocumentCreatedAsync(AdBlockEngine.BuildCosmeticInjectScript());
                }
            }
            catch { }
        }

        private async Task LoadTabFaviconAsync(BrowserTab tab)
        {
            if (tab?.View?.CoreWebView2 == null || UrlUtils.IsInternalUrl(tab.Url)) return;
            try
            {
                using (var stream = await tab.View.CoreWebView2.GetFaviconAsync(CoreWebView2FaviconImageFormat.Png))
                {
                    if (stream == null || stream.Length == 0) return;
                    using (var raw = Image.FromStream(stream))
                    {
                        var scaled = new Bitmap(16, 16);
                        using (var g = Graphics.FromImage(scaled))
                        {
                            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
                            g.DrawImage(raw, 0, 0, 16, 16);
                        }
                        var old = tab.Favicon;
                        tab.Favicon = scaled;
                        old?.Dispose();

                        string host = UrlUtils.DisplayHost(tab.Url);
                        if (!string.IsNullOrEmpty(host) && !_faviconCache.ContainsKey(host))
                        {
                            _faviconCache[host] = (Image)scaled.Clone();
                            RefreshBookmarksBar();
                        }
                        _tabStrip.Invalidate();
                    }
                }
            }
            catch { }
        }

        private void NavigateTabCore(BrowserTab tab, string url)
        {
            tab.Url = string.IsNullOrWhiteSpace(url) ? "pod://newtab" : url;
            tab.LastActiveUtc = DateTime.UtcNow;
            if (tab.View?.CoreWebView2 == null) return;

            if (UrlUtils.IsInternalUrl(tab.Url))
            {
                string low = tab.Url.Trim().ToLowerInvariant();
                tab.Favicon = null;
                if (low == "pod://settings" || low == "fone://settings")
                {
                    tab.Url = "pod://settings";
                    tab.Title = "Cài đặt";
                    tab.View.CoreWebView2.NavigateToString(BuildSettingsHtml());
                }
                else
                {
                    tab.Url = "pod://newtab";
                    tab.Title = "Tab mới";
                    tab.View.CoreWebView2.NavigateToString(BuildNewTabHtml());
                }
            }
            else
            {
                tab.View.CoreWebView2.Navigate(tab.Url);
            }
            _tabStrip.Invalidate();
            SyncToolbar(tab);
            if (tab == _activeTab) UpdateWindowTitle();
        }

        private async Task NavigateCurrentAsync(string raw)
        {
            if (_activeTab == null)
            {
                await OpenTabAsync(UrlUtils.NormalizeInput(raw, _config.search_engine), switchTab: true);
                return;
            }
            _activeTab.Url = UrlUtils.NormalizeInput(raw, _config.search_engine);
            if (_activeTab.Hibernated || _activeTab.View == null)
                await WakeTabAsync(_activeTab);
            else
                NavigateTabCore(_activeTab, _activeTab.Url);
        }

        private void OnWebResourceRequested(BrowserTab tab, CoreWebView2WebResourceRequestedEventArgs args)
        {
            // Chế độ Siêu nhẹ (Lite Mode): chặn ảnh trên tab này
            if (tab.LiteMode && args.ResourceContext == CoreWebView2WebResourceContext.Image)
            {
                args.Response = _sharedEnv.CreateWebResourceResponse(null, 403, "Blocked", "Content-Type: text/plain");
                return;
            }

            if (!_config.adblock_enabled) return;
            if (AdBlockEngine.ShouldBlock(args.Request.Uri, tab.Url, args.ResourceContext))
            {
                args.Response = _sharedEnv.CreateWebResourceResponse(null, 403, "Blocked", "Content-Type: text/plain");
            }
        }

        // ==================== HIBERNATION & TAB OPERATIONS ====================

        private void ShowHibernatedPlaceholder(BrowserTab tab)
        {
            tab.Placeholder = new Label
            {
                Dock = DockStyle.Fill,
                TextAlign = ContentAlignment.MiddleCenter,
                BackColor = _palette.WindowBg,
                ForeColor = _palette.TextMuted,
                Font = new Font("Segoe UI", 10.5f),
                Text = "Tab đang ngủ đông để tiết kiệm RAM\r\n" + tab.Url
            };
            tab.Container.Controls.Add(tab.Placeholder);
        }

        private bool HibernateTab(BrowserTab tab)
        {
            if (tab == null || tab.Hibernated || tab == _activeTab || tab.View == null) return false;
            if (UrlUtils.IsInternalUrl(tab.Url)) return false;

            try { tab.View.Stop(); } catch { }
            tab.Container.Controls.Remove(tab.View);
            tab.View.Dispose();
            tab.View = null;
            tab.Hibernated = true;
            tab.IsLoading = false;
            tab.Progress = 0;
            ShowHibernatedPlaceholder(tab);
            _tabStrip.Invalidate();
            return true;
        }

        private void HibernateBackgroundTabs(bool notify)
        {
            int count = 0;
            foreach (var t in _tabs)
                if (HibernateTab(t)) count++;
            if (_config.show_ram_badge) TriggerRamMeasureAsync();
            if (notify)
            {
                ShowToast(count > 0
                    ? string.Format("Đã ngủ đông {0} tab nền để giải phóng RAM.", count)
                    : "Không có tab nền nào đang chạy để ngủ đông.");
            }
        }

        private void AutoHibernateIdleTabs()
        {
            int mins = _config.hibernate_minutes;
            if (mins <= 0) return;
            var now = DateTime.UtcNow;
            int count = 0;
            foreach (var t in _tabs)
            {
                if (t == _activeTab || t.Hibernated || UrlUtils.IsInternalUrl(t.Url)) continue;
                if ((now - t.LastActiveUtc).TotalMinutes >= mins && HibernateTab(t))
                    count++;
            }
            if (count > 0 && _config.show_ram_badge) TriggerRamMeasureAsync();
        }

        private async void CloseTab(BrowserTab tab)
        {
            if (tab == null || !_tabs.Contains(tab)) return;
            int idx = _tabs.IndexOf(tab);
            bool wasActive = tab == _activeTab;

            if (!UrlUtils.IsInternalUrl(tab.Url))
                _closedTabs.Push(Tuple.Create(tab.Url, tab.Title));

            try { tab.View?.Dispose(); } catch { }
            tab.Favicon?.Dispose();
            _webHost.Controls.Remove(tab.Container);
            tab.Container.Dispose();
            _tabs.RemoveAt(idx);

            if (_tabs.Count == 0)
            {
                _activeTab = null;
                await OpenTabAsync("pod://newtab", switchTab: true);
            }
            else if (wasActive)
            {
                await SelectTabAsync(_tabs[Math.Min(idx, _tabs.Count - 1)]);
            }
            else
            {
                _tabStrip.Invalidate();
            }
        }

        private async void ReopenLastClosedTab()
        {
            if (_closedTabs.Count == 0) { ShowToast("Không có tab nào vừa đóng."); return; }
            var prev = _closedTabs.Pop();
            await OpenTabAsync(prev.Item1, title: prev.Item2, switchTab: true);
        }

        private void ReorderTab(BrowserTab src, BrowserTab dst)
        {
            if (src == null || dst == null || src == dst || src.Pinned != dst.Pinned) return;
            if (!_tabs.Remove(src)) return;
            int idx = _tabs.IndexOf(dst);
            if (idx < 0) _tabs.Add(src); else _tabs.Insert(idx, src);
            _tabStrip.Invalidate();
        }

        private void TogglePinTab(BrowserTab tab)
        {
            tab.Pinned = !tab.Pinned;
            ReorderPinnedTabsFirst();
        }

        private void ReorderPinnedTabsFirst()
        {
            var ordered = _tabs.Where(t => t.Pinned).Concat(_tabs.Where(t => !t.Pinned)).ToList();
            _tabs.Clear();
            _tabs.AddRange(ordered);
            _tabStrip.Invalidate();
        }

        // ==================== TOOLBAR SYNC & NAVIGATION ====================

        private void GoBack() { if (_activeTab?.View?.CoreWebView2?.CanGoBack == true) _activeTab.View.CoreWebView2.GoBack(); }
        private void GoForward() { if (_activeTab?.View?.CoreWebView2?.CanGoForward == true) _activeTab.View.CoreWebView2.GoForward(); }

        private void ReloadOrStop()
        {
            if (_activeTab?.View?.CoreWebView2 == null) return;
            if (_activeTab.IsLoading) _activeTab.View.CoreWebView2.Stop();
            else if (UrlUtils.IsInternalUrl(_activeTab.Url)) NavigateTabCore(_activeTab, _activeTab.Url);
            else _activeTab.View.CoreWebView2.Reload();
        }

        private void SyncToolbar(BrowserTab tab)
        {
            if (tab == null || tab != _activeTab) return;
            if (!_urlBox.Focused)
            {
                string low = (tab.Url ?? "").Trim().ToLowerInvariant();
                _urlBox.Text = (low == "pod://settings" || low == "fone://settings") ? "pod://settings" : (UrlUtils.IsInternalUrl(low) ? "" : tab.Url);
            }

            var core = tab.View?.CoreWebView2;
            _btnBack.Enabled = core != null && core.CanGoBack;
            _btnFwd.Enabled = core != null && core.CanGoForward;
            _btnReload.IconName = tab.IsLoading ? "stop" : "reload";
            _btnReload.Invalidate();
            UpdateProgress(tab.Progress, tab.IsLoading);

            if (UrlUtils.IsInternalUrl(tab.Url))
            {
                _btnSecDrag.IconName = "search";
                _toolTip.SetToolTip(_btnSecDrag, "Tìm kiếm hoặc nhập địa chỉ web");
            }
            else if (tab.Url.StartsWith("https://", StringComparison.OrdinalIgnoreCase))
            {
                _btnSecDrag.IconName = "lock";
                _toolTip.SetToolTip(_btnSecDrag, "Kết nối an toàn (HTTPS) · Kéo xuống thanh Dấu trang để ghim");
            }
            else
            {
                _btnSecDrag.IconName = "warn";
                _toolTip.SetToolTip(_btnSecDrag, "Kết nối chưa mã hóa (HTTP) · Kéo xuống thanh Dấu trang để ghim");
            }
            _btnSecDrag.Invalidate();

            bool bm = !UrlUtils.IsInternalUrl(tab.Url) && _bookmarkUrls.Contains(tab.Url);
            _btnBookmark.Filled = bm;
            _btnBookmark.AccentOn = bm;
            _btnBookmark.Invalidate();

            int pct = (int)Math.Round(tab.ZoomLevel * 100.0);
            _btnZoomPill.Visible = pct != 100;
            if (pct != 100) _btnZoomPill.Text = pct + "%";
        }

        private void UpdateProgress(double frac, bool loading)
        {
            if (loading && frac > 0 && frac < 1.0)
            {
                _progressBar.Fraction = frac;
                _progressBar.Visible = true;
            }
            else
            {
                _progressBar.Visible = false;
            }
        }

        private void UpdateWindowTitle()
        {
            string prefix = _isPrivate ? "[Ẩn danh] " : "";
            if (_activeTab != null && !string.IsNullOrWhiteSpace(_activeTab.Title) && !UrlUtils.IsInternalUrl(_activeTab.Url))
                Text = prefix + _activeTab.Title + " — Pod";
            else
                Text = prefix + "Pod";
        }

        private void SyncShieldButton()
        {
            _btnShield.Filled = _config.adblock_enabled;
            _btnShield.AccentOn = _config.adblock_enabled;
            _btnShield.Invalidate();
            _toolTip.SetToolTip(_btnShield, _config.adblock_enabled
                ? "Đang chặn quảng cáo & tracker · Bấm để mở Trung tâm Tối ưu"
                : "Chặn quảng cáo đang tắt · Bấm để bật lại");
        }

        // ==================== BOOKMARKS BAR & SIDEBAR ====================

        private void RefreshBookmarksBar()
        {
            _bookmarksBar.SuspendLayout();
            foreach (Control c in _bookmarksBar.Controls) c.Dispose();
            _bookmarksBar.Controls.Clear();

            var saved = _storage.ListBookmarks(24);
            bool isSaved = saved.Count > 0;
            var items = isSaved
                ? saved.Select(b => Tuple.Create(b.url, b.title)).ToList()
                : (_config.quick_links ?? FoneConfig.DefaultQuickLinks()).Take(6).Select(q => Tuple.Create(q.url, q.title)).ToList();

            foreach (var item in items)
            {
                string url = item.Item1;
                string title = string.IsNullOrWhiteSpace(item.Item2) ? UrlUtils.DisplayHost(url) : item.Item2;
                string shortTitle = title.Length <= 22 ? title : title.Substring(0, 21) + "…";

                var btn = new Button
                {
                    AutoSize = true,
                    Height = 24,
                    FlatStyle = FlatStyle.Flat,
                    BackColor = Color.Transparent,
                    ForeColor = _palette.TextSecondary,
                    Font = new Font("Segoe UI", 8.8f),
                    Text = shortTitle,
                    TextImageRelation = TextImageRelation.ImageBeforeText,
                    ImageAlign = ContentAlignment.MiddleLeft,
                    TextAlign = ContentAlignment.MiddleLeft,
                    Margin = new Padding(0, 0, 3, 0),
                    Padding = new Padding(4, 0, 6, 0),
                    Cursor = Cursors.Hand,
                    TabStop = false,
                    AllowDrop = true
                };
                btn.FlatAppearance.BorderSize = 0;
                btn.FlatAppearance.MouseOverBackColor = _palette.Dark ? Color.FromArgb(56, 55, 66) : Color.FromArgb(232, 232, 240);

                string host = UrlUtils.DisplayHost(url);
                if (_faviconCache.TryGetValue(host, out var fav))
                    btn.Image = fav;
                else
                    btn.Image = MakeGlobeIconBitmap();

                _toolTip.SetToolTip(btn, title + "\n" + url);

                Point downPt = Point.Empty;
                bool dragging = false;
                btn.MouseDown += (s, e) =>
                {
                    if (e.Button == MouseButtons.Left) { downPt = e.Location; dragging = false; }
                    else if (e.Button == MouseButtons.Middle) { var _ = OpenTabAsync(url, switchTab: true); }
                    else if (e.Button == MouseButtons.Right) ShowBookmarkItemMenu(url, title, isSaved, btn.PointToScreen(e.Location));
                };
                btn.MouseMove += (s, e) =>
                {
                    if (e.Button == MouseButtons.Left && !dragging && (Math.Abs(e.X - downPt.X) > 6 || Math.Abs(e.Y - downPt.Y) > 6))
                    {
                        dragging = true;
                        var data = new DataObject();
                        data.SetData("FoneBookmarkUrl", url);
                        data.SetData("FoneUrlTitle", title);
                        data.SetData(DataFormats.UnicodeText, url);
                        btn.DoDragDrop(data, DragDropEffects.Move | DragDropEffects.Copy);
                    }
                };
                btn.Click += async (s, e) => { if (!dragging) await NavigateCurrentAsync(url); };

                btn.DragEnter += (s, e) => e.Effect = DragDropEffects.Move | DragDropEffects.Copy;
                btn.DragDrop += (s, e) =>
                {
                    if (e.Data.GetDataPresent("FoneBookmarkUrl"))
                    {
                        string srcUrl = e.Data.GetData("FoneBookmarkUrl") as string;
                        if (!string.IsNullOrEmpty(srcUrl) && srcUrl != url)
                        {
                            var order = _storage.ListBookmarks(100).Select(b => b.url).ToList();
                            if (order.Contains(srcUrl) && order.Contains(url))
                            {
                                order.Remove(srcUrl);
                                int idx = order.IndexOf(url);
                                order.Insert(idx, srcUrl);
                                _storage.ReorderBookmarks(order);
                                RefreshBookmarksBar();
                            }
                        }
                        return;
                    }
                    var dropped = ExtractAnyDroppedUrl(e.Data);
                    if (!string.IsNullOrEmpty(dropped.Item1) && !UrlUtils.IsInternalUrl(dropped.Item1))
                        AddBookmarkDirect(dropped.Item1, dropped.Item2);
                };

                _bookmarksBar.Controls.Add(btn);
            }

            if (!isSaved)
            {
                var hint = new Label
                {
                    AutoSize = true,
                    Text = "· Kéo URL hoặc bấm ★ để ghim trang vào đây",
                    ForeColor = _palette.TextMuted,
                    Font = new Font("Segoe UI", 8.5f),
                    Padding = new Padding(6, 4, 0, 0)
                };
                _bookmarksBar.Controls.Add(hint);
            }

            _bookmarksBar.ResumeLayout();
            if (_sidebarPanel.Visible && _sidebarMode == "bookmarks")
                PopulateSidebarPanel("bookmarks");
        }

        private Bitmap MakeGlobeIconBitmap()
        {
            var bmp = new Bitmap(15, 15);
            using (var g = Graphics.FromImage(bmp))
                ThemePalette.DrawVectorIcon(g, "globe", new RectangleF(0, 0, 15, 15), _palette.TextMuted);
            return bmp;
        }

        private void ToggleBookmark()
        {
            if (_activeTab == null || UrlUtils.IsInternalUrl(_activeTab.Url)) return;
            bool added = _storage.ToggleBookmark(_activeTab.Url, _activeTab.Title);
            if (added) _bookmarkUrls.Add(_activeTab.Url); else _bookmarkUrls.Remove(_activeTab.Url);
            _completionsDirty = true;
            RefreshBookmarksBar();
            SyncToolbar(_activeTab);
            ShowToast(added ? "Đã lưu vào thanh dấu trang." : "Đã bỏ khỏi dấu trang.");
        }

        private void AddBookmarkDirect(string url, string title)
        {
            string clean = (url ?? "").Trim();
            if (string.IsNullOrEmpty(clean) || UrlUtils.IsInternalUrl(clean)) return;
            string cleanTitle = string.IsNullOrWhiteSpace(title) ? UrlUtils.DisplayHost(clean) : title.Trim();
            bool added = _storage.AddBookmark(clean, cleanTitle);
            _bookmarkUrls.Add(clean);
            _completionsDirty = true;
            RefreshBookmarksBar();
            if (_activeTab != null) SyncToolbar(_activeTab);
            ShowToast(added ? "Đã ghim vào thanh dấu trang: " + cleanTitle : "Đã cập nhật dấu trang: " + cleanTitle);
        }

        private void RemoveBookmarkUrl(string url)
        {
            if (_storage.RemoveBookmark(url))
            {
                _bookmarkUrls.Remove(url);
                _completionsDirty = true;
                RefreshBookmarksBar();
                if (_activeTab != null) SyncToolbar(_activeTab);
                ShowToast("Đã xóa khỏi thanh dấu trang.");
            }
        }

        private void OpenBookmarkEditor(string oldUrl, string oldTitle)
        {
            using (var dlg = new BookmarkEditorDialog(_palette, oldUrl, oldTitle))
            {
                if (dlg.ShowDialog(this) == DialogResult.OK && !string.IsNullOrWhiteSpace(dlg.BookmarkUrl))
                {
                    string rawU = dlg.BookmarkUrl;
                    string newUrl = (rawU.StartsWith("http://", StringComparison.OrdinalIgnoreCase) || rawU.StartsWith("https://", StringComparison.OrdinalIgnoreCase))
                        ? rawU : UrlUtils.NormalizeInput(rawU, _config.search_engine);
                    string newTitle = string.IsNullOrWhiteSpace(dlg.BookmarkTitle) ? UrlUtils.DisplayHost(newUrl) : dlg.BookmarkTitle;
                    if (string.IsNullOrWhiteSpace(oldUrl))
                    {
                        AddBookmarkDirect(newUrl, newTitle);
                    }
                    else if (_storage.UpdateBookmark(oldUrl, newTitle, newUrl))
                    {
                        _bookmarkUrls.Remove(oldUrl);
                        _bookmarkUrls.Add(newUrl);
                        _completionsDirty = true;
                        RefreshBookmarksBar();
                        if (_activeTab != null) SyncToolbar(_activeTab);
                        ShowToast("Đã cập nhật dấu trang.");
                    }
                }
            }
        }

        private void SetShowBookmarksBar(bool enabled)
        {
            _config.show_bookmarks_bar = enabled;
            _config.Save();
            _bookmarksBar.Visible = enabled;
            ShowToast(enabled ? "Đã hiện thanh dấu trang (Ctrl+Shift+B)." : "Đã ẩn thanh dấu trang (Ctrl+Shift+B).");
        }

        private void SetShowSidebarRail(bool enabled)
        {
            _config.show_sidebar_rail = enabled;
            _config.Save();
            _sidebarRail.Visible = enabled;
            if (!enabled) CloseSidebarPanel();
            ShowToast(enabled ? "Đã hiện thanh bên trái (Ctrl+Shift+S)." : "Đã ẩn thanh bên trái (Ctrl+Shift+S).");
        }

        private void CloseSidebarPanel()
        {
            _sidebarMode = null;
            _sidebarPanel.Visible = false;
            _btnSidebar.ActiveToggle = false;
            _btnRailBm.ActiveToggle = false;
            _btnRailHist.ActiveToggle = false;
            _btnSidebar.Invalidate();
            _btnRailBm.Invalidate();
            _btnRailHist.Invalidate();
        }

        private void ToggleSidebarPanel(string mode)
        {
            if (_sidebarMode == mode && _sidebarPanel.Visible)
            {
                CloseSidebarPanel();
                return;
            }
            if (!_sidebarRail.Visible) SetShowSidebarRail(true);
            _sidebarMode = mode;
            _btnSidebar.ActiveToggle = true;
            _btnRailBm.ActiveToggle = mode == "bookmarks";
            _btnRailHist.ActiveToggle = mode == "history";
            _sidebarTitle.Text = mode == "bookmarks" ? "Dấu trang" : "Lịch sử duyệt web";
            PopulateSidebarPanel(mode);
            _sidebarPanel.Visible = true;
            _btnSidebar.Invalidate();
            _btnRailBm.Invalidate();
            _btnRailHist.Invalidate();
        }

        private void PopulateSidebarPanel(string mode)
        {
            _sidebarList.SuspendLayout();
            foreach (Control c in _sidebarList.Controls) c.Dispose();
            _sidebarList.Controls.Clear();

            var rows = mode == "bookmarks"
                ? _storage.ListBookmarks(80).Select(b => Tuple.Create(b.url, b.title)).ToList()
                : _storage.RecentHistory(80).Select(h => Tuple.Create(h.url, h.title)).ToList();

            if (rows.Count == 0)
            {
                _sidebarList.Controls.Add(new Label
                {
                    Width = 228,
                    Height = 48,
                    ForeColor = _palette.TextMuted,
                    Font = new Font("Segoe UI", 9f),
                    Text = mode == "bookmarks" ? "Chưa có dấu trang nào.\nBấm ★ trên thanh địa chỉ để lưu." : "Chưa có lịch sử duyệt web."
                });
            }
            else
            {
                foreach (var r in rows)
                {
                    string url = r.Item1;
                    string title = string.IsNullOrWhiteSpace(r.Item2) ? UrlUtils.DisplayHost(url) : r.Item2;
                    string shortT = title.Length <= 28 ? title : title.Substring(0, 27) + "…";
                    var btn = new Button
                    {
                        Width = 224,
                        Height = 30,
                        FlatStyle = FlatStyle.Flat,
                        BackColor = Color.Transparent,
                        ForeColor = _palette.TextSecondary,
                        Font = new Font("Segoe UI", 9f),
                        Text = (mode == "bookmarks" ? "★  " : "🌐  ") + shortT,
                        TextAlign = ContentAlignment.MiddleLeft,
                        Cursor = Cursors.Hand,
                        TabStop = false
                    };
                    btn.FlatAppearance.BorderSize = 0;
                    btn.FlatAppearance.MouseOverBackColor = _palette.Dark ? Color.FromArgb(54, 53, 64) : Color.FromArgb(234, 234, 242);
                    _toolTip.SetToolTip(btn, title + "\n" + url);
                    btn.Click += async (s, e) => await NavigateCurrentAsync(url);
                    btn.MouseUp += (s, e) =>
                    {
                        if (e.Button == MouseButtons.Middle) { var _ = OpenTabAsync(url, switchTab: true); }
                        else if (e.Button == MouseButtons.Right) ShowSidebarItemMenu(url, title, mode, btn.PointToScreen(e.Location));
                    };
                    _sidebarList.Controls.Add(btn);
                }
            }
            _sidebarList.ResumeLayout();
        }

        private void RefreshUrlCompletions()
        {
            _completionsDirty = false;
            var src = new AutoCompleteStringCollection();
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var b in _storage.ListBookmarks(40)) if (seen.Add(b.url)) src.Add(b.url);
            foreach (var h in _storage.RecentHistory(60)) if (seen.Add(h.url)) src.Add(h.url);
            _urlBox.AutoCompleteCustomSource = src;
        }

        // ==================== CONTEXT MENUS & POPUPS ====================

        private ContextMenuStrip CreateThemedMenu()
        {
            return new ContextMenuStrip
            {
                Renderer = new ThemedMenuRenderer(_palette),
                ShowImageMargin = false,
                Font = new Font("Segoe UI", 9.2f),
                BackColor = _palette.PopupBg,
                ForeColor = _palette.TextPrimary
            };
        }

        private ContextMenuStrip BuildUrlBoxContextMenu()
        {
            var m = CreateThemedMenu();
            m.Opening += (s, e) =>
            {
                m.Items.Clear();
                string clip = "";
                try { if (Clipboard.ContainsText()) clip = (Clipboard.GetText() ?? "").Trim(); } catch { }
                if (!string.IsNullOrEmpty(clip))
                    m.Items.Add("Dán và đi tới", null, async (o, a) => await NavigateCurrentAsync(clip));
                if (_activeTab != null && !UrlUtils.IsInternalUrl(_activeTab.Url))
                    m.Items.Add("Sao chép địa chỉ trang", null, (o, a) => CopyText(_activeTab.Url, "Đã sao chép địa chỉ trang."));
                if (m.Items.Count > 0) m.Items.Add(new ToolStripSeparator());
                m.Items.Add("Cắt", null, (o, a) => _urlBox.Cut());
                m.Items.Add("Sao chép", null, (o, a) => _urlBox.Copy());
                m.Items.Add("Dán", null, (o, a) => _urlBox.Paste());
                m.Items.Add("Chọn tất cả", null, (o, a) => _urlBox.SelectAll());
            };
            return m;
        }

        private void ShowTabContextMenu(BrowserTab tab, Point screenPt)
        {
            var m = CreateThemedMenu();
            m.Items.Add("Tải lại tab", null, async (s, e) =>
            {
                if (tab.Hibernated) await WakeTabAsync(tab);
                else if (UrlUtils.IsInternalUrl(tab.Url)) NavigateTabCore(tab, tab.Url);
                else tab.View?.CoreWebView2?.Reload();
            });
            m.Items.Add("Nhân bản tab", null, async (s, e) => await OpenTabAsync(tab.Url, title: tab.Title, switchTab: true));
            m.Items.Add(tab.Pinned ? "Bỏ ghim tab" : "Ghim tab", null, (s, e) => TogglePinTab(tab));

            if (!UrlUtils.IsInternalUrl(tab.Url))
            {
                m.Items.Add("Sao chép địa chỉ tab", null, (s, e) => CopyText(tab.Url, "Đã sao chép địa chỉ tab."));
                m.Items.Add("Đánh dấu tab này", null, (s, e) => AddBookmarkDirect(tab.Url, tab.Title));
            }
            if (tab != _activeTab && !tab.Hibernated && !UrlUtils.IsInternalUrl(tab.Url))
            {
                m.Items.Add("Ngủ đông tab này (tiết kiệm RAM)", null, (s, e) =>
                {
                    if (HibernateTab(tab)) ShowToast("Đã ngủ đông tab nền.");
                });
            }

            m.Items.Add(new ToolStripSeparator());
            int idx = _tabs.IndexOf(tab);
            bool hasOthers = _tabs.Any(t => t != tab && !t.Pinned);
            bool hasRight = idx >= 0 && _tabs.Skip(idx + 1).Any(t => !t.Pinned);

            var miOthers = m.Items.Add("Đóng các tab khác", null, (s, e) =>
            {
                foreach (var t in _tabs.Where(x => x != tab && !x.Pinned).ToList()) CloseTab(t);
            });
            miOthers.Enabled = hasOthers;

            var miRight = m.Items.Add("Đóng các tab bên phải", null, (s, e) =>
            {
                foreach (var t in _tabs.Skip(idx + 1).Where(x => !x.Pinned).ToList()) CloseTab(t);
            });
            miRight.Enabled = hasRight;

            var miReopen = m.Items.Add("Mở lại tab vừa đóng", null, (s, e) => ReopenLastClosedTab());
            miReopen.Enabled = _closedTabs.Count > 0;

            if (!tab.Pinned)
            {
                m.Items.Add(new ToolStripSeparator());
                m.Items.Add("Đóng tab", null, (s, e) => CloseTab(tab));
            }
            m.Show(screenPt);
        }

        private void ShowBookmarkItemMenu(string url, string title, bool isSaved, Point screenPt)
        {
            var m = CreateThemedMenu();
            m.Items.Add("Mở trong tab mới", null, async (s, e) => await OpenTabAsync(url, switchTab: true));
            m.Items.Add("Mở ở cửa sổ Ẩn danh", null, (s, e) => _app.OpenNewWindow(new[] { url }, isPrivate: true));
            m.Items.Add("Sao chép liên kết", null, (s, e) => CopyText(url, "Đã sao chép liên kết."));
            m.Items.Add(new ToolStripSeparator());
            if (isSaved)
            {
                m.Items.Add("Sửa dấu trang…", null, (s, e) => OpenBookmarkEditor(url, title));
                m.Items.Add("Xóa khỏi thanh dấu trang", null, (s, e) => RemoveBookmarkUrl(url));
            }
            else
            {
                m.Items.Add("Ghim cố định vào thanh dấu trang", null, (s, e) => AddBookmarkDirect(url, title));
            }
            m.Show(screenPt);
        }

        private void ShowBookmarksBarEmptyMenu(Point screenPt)
        {
            var m = CreateThemedMenu();
            if (_activeTab != null && !UrlUtils.IsInternalUrl(_activeTab.Url))
                m.Items.Add("Đánh dấu trang hiện tại vào đây", null, (s, e) => AddBookmarkDirect(_activeTab.Url, _activeTab.Title));
            m.Items.Add("Thêm dấu trang mới…", null, (s, e) => OpenBookmarkEditor("", ""));
            m.Items.Add(new ToolStripSeparator());
            m.Items.Add("Ẩn thanh dấu trang (Ctrl+Shift+B)", null, (s, e) => SetShowBookmarksBar(false));
            m.Show(screenPt);
        }

        private void ShowSidebarItemMenu(string url, string title, string mode, Point screenPt)
        {
            var m = CreateThemedMenu();
            m.Items.Add("Mở trong tab mới", null, async (s, e) => await OpenTabAsync(url, switchTab: true));
            m.Items.Add("Sao chép liên kết", null, (s, e) => CopyText(url, "Đã sao chép liên kết."));
            m.Items.Add(new ToolStripSeparator());
            if (mode == "bookmarks")
            {
                m.Items.Add("Sửa dấu trang…", null, (s, e) => OpenBookmarkEditor(url, title));
                m.Items.Add("Xóa dấu trang", null, (s, e) => RemoveBookmarkUrl(url));
            }
            else
            {
                m.Items.Add("Lưu vào dấu trang", null, (s, e) => AddBookmarkDirect(url, title));
                m.Items.Add("Xóa khỏi lịch sử", null, (s, e) =>
                {
                    _storage.DeleteHistoryItem(url);
                    _completionsDirty = true;
                    PopulateSidebarPanel("history");
                    ShowToast("Đã xóa mục khỏi lịch sử.");
                });
            }
            m.Show(screenPt);
        }

        private void OnWebContextMenuRequested(BrowserTab tab, CoreWebView2ContextMenuRequestedEventArgs args)
        {
            if (_sharedEnv == null) return;
            var target = args.ContextMenuTarget;
            var items = args.MenuItems;
            int insertIdx = 0;

            void AddCustom(string label, Action action)
            {
                var mi = _sharedEnv.CreateContextMenuItem(label, null, CoreWebView2ContextMenuItemKind.Command);
                mi.CustomItemSelected += (s, e) => BeginInvoke(action);
                items.Insert(insertIdx++, mi);
            }
            void AddSep()
            {
                items.Insert(insertIdx++, _sharedEnv.CreateContextMenuItem("", null, CoreWebView2ContextMenuItemKind.Separator));
            }

            if (target.HasLinkUri && !string.IsNullOrEmpty(target.LinkUri))
            {
                string link = target.LinkUri;
                AddCustom("Mở liên kết trong tab mới", async () => await OpenTabAsync(link, switchTab: true));
                AddCustom("Mở liên kết ở cửa sổ Ẩn danh", () => _app.OpenNewWindow(new[] { link }, isPrivate: true));
                AddCustom("Lưu liên kết vào dấu trang", () => AddBookmarkDirect(link, UrlUtils.DisplayHost(link)));
                AddCustom("Sao chép địa chỉ liên kết", () => CopyText(link, "Đã sao chép liên kết."));
                AddSep();
            }

            if (target.Kind == CoreWebView2ContextMenuTargetKind.Image && target.HasSourceUri && !string.IsNullOrEmpty(target.SourceUri))
            {
                string img = target.SourceUri;
                AddCustom("Mở ảnh trong tab mới", async () => await OpenTabAsync(img, switchTab: true));
                AddCustom("Sao chép địa chỉ hình ảnh", () => CopyText(img, "Đã sao chép địa chỉ ảnh."));
                AddSep();
            }

            if (target.HasSelection && !string.IsNullOrWhiteSpace(target.SelectionText))
            {
                string sel = target.SelectionText.Trim();
                string engName = UrlUtils.GetSearchEngine(_config.search_engine).Item1;
                AddCustom("Tìm kiếm văn bản đã chọn bằng " + engName, async () =>
                    await OpenTabAsync(UrlUtils.NormalizeInput(sel, _config.search_engine), switchTab: true));
                AddSep();
            }

            if (!target.HasLinkUri && !target.IsEditable && !target.HasSelection && target.Kind == CoreWebView2ContextMenuTargetKind.Page)
            {
                if (!UrlUtils.IsInternalUrl(tab.Url))
                {
                    string bmLbl = _bookmarkUrls.Contains(tab.Url) ? "Bỏ đánh dấu trang này" : "Đánh dấu trang này (Ctrl+D)";
                    AddCustom(bmLbl, ToggleBookmark);
                    AddCustom("Sao chép địa chỉ trang", () => CopyText(tab.Url, "Đã sao chép địa chỉ trang."));
                }
                AddCustom("In / Xuất PDF… (Ctrl+P)", PrintCurrentPage);
                AddSep();
            }
        }

        private void ShowPopupPanel(Control anchor, Panel content, bool alignRight = false)
        {
            var host = new ToolStripControlHost(content) { Margin = Padding.Empty, Padding = Padding.Empty, AutoSize = false, Size = content.Size };
            var dd = new ToolStripDropDown
            {
                Padding = new Padding(1),
                BackColor = _palette.PopupBorder,
                DropShadowEnabled = true
            };
            dd.Items.Add(host);
            content.Tag = dd;
            Point pt = alignRight
                ? new Point(anchor.Width - content.Width, anchor.Height + 4)
                : new Point(0, anchor.Height + 4);
            dd.Show(anchor, pt);
        }

        private void ShowShieldPopup(Control anchor)
        {
            int hib = _tabs.Count(t => t.Hibernated);
            var panel = new Panel { Size = new Size(300, 232), BackColor = _palette.PopupBg, Padding = new Padding(14) };
            var lblTitle = new Label { Text = "Trung tâm Tối ưu Pod", Font = new Font("Segoe UI", 10.5f, FontStyle.Bold), ForeColor = _palette.TextPrimary, Location = new Point(14, 12), AutoSize = true };
            var lblSub = new Label
            {
                Text = string.Format("RAM hiện tại: {0} · {1} tab ({2} ngủ đông)", _lastRamMb > 0 ? _lastRamMb.ToString("F0") + " MB" : "đang đo…", _tabs.Count, hib),
                Font = new Font("Segoe UI", 8.5f),
                ForeColor = _palette.TextMuted,
                Location = new Point(14, 34),
                Size = new Size(272, 20)
            };
            TriggerRamMeasureAsync(mb =>
            {
                if (!lblSub.IsDisposed)
                    lblSub.Text = string.Format("RAM hiện tại: {0:F0} MB · {1} tab ({2} ngủ đông)", mb, _tabs.Count, _tabs.Count(t => t.Hibernated));
            });

            var cbAd = MakePopupCheck("Chặn quảng cáo & tracker gốc", _config.adblock_enabled, 66, async v => await SetAdBlockAsync(v));
            var cbLite = MakePopupCheck("Chế độ Siêu nhẹ (tắt ảnh tab này)", _activeTab?.LiteMode == true, 98, v => ToggleLiteCurrent());
            var cbRam = MakePopupCheck("Hiển thị RAM trên thanh tab", _config.show_ram_badge, 130, v => SetShowRamBadge(v));

            var btnHib = new Button
            {
                Text = "Ngủ đông toàn bộ tab nền ngay",
                Location = new Point(14, 174),
                Size = new Size(272, 36),
                FlatStyle = FlatStyle.Flat,
                BackColor = _palette.Accent,
                ForeColor = Color.White,
                Font = new Font("Segoe UI", 9.2f, FontStyle.Bold),
                Cursor = Cursors.Hand
            };
            btnHib.FlatAppearance.BorderSize = 0;
            btnHib.Click += (s, e) => { (panel.Tag as ToolStripDropDown)?.Close(); HibernateBackgroundTabs(notify: true); };

            panel.Controls.AddRange(new Control[] { lblTitle, lblSub, cbAd, cbLite, cbRam, btnHib });
            ShowPopupPanel(anchor, panel, alignRight: false);
        }

        private CheckBox MakePopupCheck(string text, bool initial, int y, Action<bool> onChanged)
        {
            var cb = new CheckBox
            {
                Text = text,
                Checked = initial,
                Location = new Point(14, y),
                Size = new Size(272, 26),
                ForeColor = _palette.TextPrimary,
                Font = new Font("Segoe UI", 9.2f),
                Cursor = Cursors.Hand
            };
            cb.CheckedChanged += (s, e) => onChanged(cb.Checked);
            return cb;
        }

        private void ShowDownloadsPopup(Control anchor)
        {
            int h = Math.Min(320, 110 + Math.Max(1, Math.Min(8, _downloads.Count)) * 24);
            var panel = new Panel { Size = new Size(320, h), BackColor = _palette.PopupBg };
            var lblT = new Label { Text = "Tệp tải xuống", Font = new Font("Segoe UI", 10.5f, FontStyle.Bold), ForeColor = _palette.TextPrimary, Location = new Point(14, 12), AutoSize = true };
            panel.Controls.Add(lblT);

            if (_downloads.Count == 0)
            {
                panel.Controls.Add(new Label { Text = "Chưa có tệp nào trong phiên này.", ForeColor = _palette.TextMuted, Location = new Point(14, 44), Size = new Size(292, 24) });
            }
            else
            {
                int y = 40;
                foreach (var d in _downloads.Take(8))
                {
                    string state = d.Done ? "Xong" : (d.Failed ? "Lỗi" : string.Format("{0:F0}%", d.Progress * 100));
                    panel.Controls.Add(new Label
                    {
                        Text = d.Name + " — " + state,
                        ForeColor = _palette.TextSecondary,
                        Font = new Font("Segoe UI", 8.8f),
                        Location = new Point(14, y),
                        Size = new Size(292, 22),
                        AutoEllipsis = true
                    });
                    y += 24;
                }
            }

            var btnOpen = new Button
            {
                Text = "Mở thư mục Downloads",
                Location = new Point(14, h - 44),
                Size = new Size(292, 32),
                FlatStyle = FlatStyle.Flat,
                BackColor = _palette.ChromeTopBg,
                ForeColor = _palette.TextPrimary,
                Cursor = Cursors.Hand
            };
            btnOpen.FlatAppearance.BorderColor = _palette.ChromeBorder;
            btnOpen.Click += (s, e) =>
            {
                (panel.Tag as ToolStripDropDown)?.Close();
                string dir = _config.download_dir;
                Directory.CreateDirectory(dir);
                try { Process.Start("explorer.exe", dir); } catch { }
            };
            panel.Controls.Add(btnOpen);
            ShowPopupPanel(anchor, panel, alignRight: anchor == _btnDownloads);
        }

        private void ShowMainMenuPopup(Control anchor)
        {
            var panel = new Panel { Width = 264, BackColor = _palette.PopupBg, Padding = new Padding(6) };
            int y = 6;
            ToolStripDropDown ddRef() => panel.Tag as ToolStripDropDown;

            void AddItem(string text, Action act)
            {
                var b = new Button
                {
                    Text = "  " + text,
                    Location = new Point(6, y),
                    Size = new Size(252, 29),
                    FlatStyle = FlatStyle.Flat,
                    BackColor = Color.Transparent,
                    ForeColor = _palette.TextPrimary,
                    Font = new Font("Segoe UI", 9.1f),
                    TextAlign = ContentAlignment.MiddleLeft,
                    Cursor = Cursors.Hand
                };
                b.FlatAppearance.BorderSize = 0;
                b.FlatAppearance.MouseOverBackColor = _palette.Dark ? Color.FromArgb(66, 65, 77) : Color.FromArgb(232, 232, 240);
                b.Click += (s, e) => { ddRef()?.Close(); act(); };
                panel.Controls.Add(b);
                y += 30;
            }
            void AddSep()
            {
                panel.Controls.Add(new Panel { Location = new Point(10, y + 3), Size = new Size(244, 1), BackColor = _palette.ChromeBorder });
                y += 8;
            }

            AddItem("Tab mới  (Ctrl+T)", async () => { await OpenTabAsync("pod://newtab", switchTab: true); _urlBox.Focus(); });
            AddItem("Cửa sổ Ẩn danh  (Ctrl+Shift+N)", () => _app.OpenNewWindow(isPrivate: true));
            AddItem("Mở lại tab vừa đóng  (Ctrl+Shift+T)", ReopenLastClosedTab);
            AddSep();

            // Inline Zoom row: Thu phóng  [-] [100%] [+]
            var zLbl = new Label { Text = "  Thu phóng", Location = new Point(6, y + 4), Size = new Size(104, 22), ForeColor = _palette.TextPrimary, Font = new Font("Segoe UI", 9.1f) };
            var zMinus = MakeZoomMiniBtn("−", 114, y, 36);
            var zReset = MakeZoomMiniBtn(string.Format("{0}%", (int)Math.Round((_activeTab?.ZoomLevel ?? 1.0) * 100)), 154, y, 60);
            var zPlus = MakeZoomMiniBtn("+", 218, y, 36);
            zMinus.Click += (s, e) => { AdjustZoom(-0.1); zReset.Text = ((int)Math.Round((_activeTab?.ZoomLevel ?? 1.0) * 100)) + "%"; };
            zReset.Click += (s, e) => { ResetZoom(); zReset.Text = "100%"; };
            zPlus.Click += (s, e) => { AdjustZoom(0.1); zReset.Text = ((int)Math.Round((_activeTab?.ZoomLevel ?? 1.0) * 100)) + "%"; };
            panel.Controls.AddRange(new Control[] { zLbl, zMinus, zReset, zPlus });
            y += 34;

            AddSep();
            AddItem(_config.show_bookmarks_bar ? "Ẩn thanh dấu trang  (Ctrl+Shift+B)" : "Hiện thanh dấu trang  (Ctrl+Shift+B)", () => SetShowBookmarksBar(!_config.show_bookmarks_bar));
            AddItem(_config.show_sidebar_rail ? "Ẩn thanh bên trái  (Ctrl+Shift+S)" : "Hiện thanh bên trái  (Ctrl+Shift+S)", () => SetShowSidebarRail(!_config.show_sidebar_rail));
            AddItem("Bookmark & Lịch sử  (Ctrl+H)", () => ToggleSidebarPanel("history"));
            AddItem("Tìm trong trang  (Ctrl+F)", ShowFindBar);
            AddItem("In trang / Xuất PDF  (Ctrl+P)", PrintCurrentPage);
            AddItem("Toàn màn hình  (F11)", ToggleFullscreen);
            AddItem(_config.dark_mode ? "Chuyển giao diện Sáng" : "Chuyển giao diện Tối", ToggleDarkMode);
            AddSep();
            AddItem("Công cụ nhà phát triển  (F12)", OpenDevTools);
            AddItem("Cài đặt Pod…", async () => await OpenSettingsTabAsync());
            AddItem("Kiểm tra cập nhật (v" + AppVersion + ")", async () => await CheckUpdatesAsync());

            panel.Height = y + 6;
            ShowPopupPanel(anchor, panel, alignRight: true);
        }

        private Button MakeZoomMiniBtn(string text, int x, int y, int w)
        {
            var b = new Button
            {
                Text = text,
                Location = new Point(x, y + 1),
                Size = new Size(w, 26),
                FlatStyle = FlatStyle.Flat,
                BackColor = _palette.ChromeTopBg,
                ForeColor = _palette.TextPrimary,
                Font = new Font("Segoe UI", 8.8f, FontStyle.Bold),
                Cursor = Cursors.Hand
            };
            b.FlatAppearance.BorderColor = _palette.ChromeBorder;
            return b;
        }

        // ==================== DOWNLOADS, SETTINGS BRIDGE, HTML ====================

        private void OnDownloadStarting(object sender, CoreWebView2DownloadStartingEventArgs args)
        {
            string dlDir = _config.download_dir;
            Directory.CreateDirectory(dlDir);
            string fileName = Path.GetFileName(args.ResultFilePath);
            if (string.IsNullOrWhiteSpace(fileName)) fileName = "download.bin";

            string dest = Path.Combine(dlDir, fileName);
            string stem = Path.GetFileNameWithoutExtension(fileName);
            string ext = Path.GetExtension(fileName);
            int idx = 1;
            while (File.Exists(dest))
            {
                dest = Path.Combine(dlDir, string.Format("{0} ({1}){2}", stem, idx++, ext));
            }

            args.ResultFilePath = dest;
            args.Handled = true;

            var entry = new DownloadItem { Name = Path.GetFileName(dest), FullPath = dest };
            _downloads.Insert(0, entry);
            if (_downloads.Count > 20) _downloads.RemoveAt(_downloads.Count - 1);
            ShowToast("Đang tải: " + entry.Name);

            var op = args.DownloadOperation;
            op.BytesReceivedChanged += (s, e) =>
            {
                if (op.TotalBytesToReceive.HasValue && op.TotalBytesToReceive.Value > 0)
                    entry.Progress = (double)op.BytesReceived / op.TotalBytesToReceive.Value;
            };
            op.StateChanged += (s, e) =>
            {
                if (op.State == CoreWebView2DownloadState.Completed)
                {
                    entry.Done = true;
                    entry.Progress = 1.0;
                    ShowToast("Đã tải xong: " + entry.Name);
                }
                else if (op.State == CoreWebView2DownloadState.Interrupted)
                {
                    entry.Failed = true;
                    ShowToast("Tải thất bại: " + entry.Name);
                }
            };
        }

        private async Task OpenSettingsTabAsync()
        {
            var existing = _tabs.FirstOrDefault(t =>
                string.Equals(t.Url, "pod://settings", StringComparison.OrdinalIgnoreCase) ||
                string.Equals(t.Url, "fone://settings", StringComparison.OrdinalIgnoreCase));
            if (existing != null)
            {
                await SelectTabAsync(existing);
                NavigateTabCore(existing, "pod://settings");
                return;
            }
            await OpenTabAsync("pod://settings", title: "Cài đặt", switchTab: true);
        }

        private async void OnWebMessageReceived(BrowserTab tab, CoreWebView2WebMessageReceivedEventArgs args)
        {
            if (!string.Equals(tab.Url, "pod://settings", StringComparison.OrdinalIgnoreCase) &&
                !string.Equals(tab.Url, "fone://settings", StringComparison.OrdinalIgnoreCase)) return;
            try
            {
                string raw = args.TryGetWebMessageAsString();
                var ser = new JavaScriptSerializer();
                var msg = ser.Deserialize<Dictionary<string, object>>(raw);
                if (msg == null || !msg.ContainsKey("type")) return;
                string type = Convert.ToString(msg["type"]);

                if (type == "set")
                {
                    string key = Convert.ToString(msg.ContainsKey("key") ? msg["key"] : "");
                    object val = msg.ContainsKey("value") ? msg["value"] : null;
                    switch (key)
                    {
                        case "dark_mode":
                            bool wantDark = Convert.ToBoolean(val);
                            if (_config.dark_mode != wantDark) ToggleDarkMode();
                            break;
                        case "show_bookmarks_bar":
                            SetShowBookmarksBar(Convert.ToBoolean(val));
                            break;
                        case "show_sidebar_rail":
                            SetShowSidebarRail(Convert.ToBoolean(val));
                            break;
                        case "show_ram_badge":
                            SetShowRamBadge(Convert.ToBoolean(val));
                            break;
                        case "adblock_enabled":
                            await SetAdBlockAsync(Convert.ToBoolean(val));
                            break;
                        case "eco_ram_mode":
                            _config.eco_ram_mode = Convert.ToBoolean(val);
                            _config.Save();
                            break;
                        case "block_autoplay":
                            _config.block_autoplay = Convert.ToBoolean(val);
                            _config.Save();
                            break;
                        case "restore_session":
                            _config.restore_session = Convert.ToBoolean(val);
                            _config.Save();
                            break;
                        case "hibernate_minutes":
                            _config.hibernate_minutes = Math.Max(0, Math.Min(120, Convert.ToInt32(val ?? 0)));
                            _config.Save();
                            break;
                        case "search_engine":
                            _config.search_engine = string.IsNullOrWhiteSpace(Convert.ToString(val)) ? "google" : Convert.ToString(val).Trim();
                            _config.Save();
                            ReloadInternalNewTabs();
                            break;
                        case "homepage":
                            _config.homepage = string.IsNullOrWhiteSpace(Convert.ToString(val)) ? "pod://newtab" : Convert.ToString(val).Trim();
                            _config.Save();
                            break;
                    }
                }
                else if (type == "action")
                {
                    string act = Convert.ToString(msg.ContainsKey("action") ? msg["action"] : "");
                    switch (act)
                    {
                        case "hibernate_now":
                            HibernateBackgroundTabs(notify: true);
                            break;
                        case "clear_cache":
                            if (_activeTab?.View?.CoreWebView2?.Profile != null)
                            {
                                await _activeTab.View.CoreWebView2.Profile.ClearBrowsingDataAsync(CoreWebView2BrowsingDataKinds.DiskCache);
                                ShowToast("Đã xóa bộ nhớ đệm (Cache) WebView2.");
                            }
                            break;
                        case "clear_history":
                            _storage.ClearHistory();
                            _completionsDirty = true;
                            if (_sidebarPanel.Visible && _sidebarMode == "history") PopulateSidebarPanel("history");
                            ShowToast("Đã xóa toàn bộ lịch sử duyệt web.");
                            break;
                        case "check_updates":
                            await CheckUpdatesAsync();
                            break;
                        case "open_private":
                            _app.OpenNewWindow(isPrivate: true);
                            break;
                    }
                }
            }
            catch { }
        }

        private string BuildNewTabHtml()
        {
            return HtmlPages.RenderNewTabHtml(
                AppVersion,
                _config,
                _storage.ListBookmarks(8),
                _tabs.Count(t => t.Hibernated),
                _lastRamMb);
        }

        private string BuildSettingsHtml()
        {
            return HtmlPages.RenderSettingsHtml(
                AppVersion,
                _config,
                _lastRamMb,
                _tabs.Count,
                _tabs.Count(t => t.Hibernated),
                _storage.BookmarkCount(),
                _storage.HistoryCount());
        }

        private void ReloadInternalNewTabs()
        {
            foreach (var t in _tabs)
                if (!t.Hibernated && (string.Equals(t.Url, "pod://newtab", StringComparison.OrdinalIgnoreCase) || string.Equals(t.Url, "fone://newtab", StringComparison.OrdinalIgnoreCase)))
                    NavigateTabCore(t, "pod://newtab");
        }

        // ==================== SETTINGS ACTIONS, ZOOM, FIND, RAM ====================

        private void ToggleDarkMode()
        {
            _config.dark_mode = !_config.dark_mode;
            _config.Save();
            ApplyTheme();
            foreach (var t in _tabs)
                if (!t.Hibernated && UrlUtils.IsInternalUrl(t.Url))
                    NavigateTabCore(t, t.Url);
        }

        private async Task SetAdBlockAsync(bool enabled)
        {
            _config.adblock_enabled = enabled;
            _config.Save();
            SyncShieldButton();
            foreach (var t in _tabs) await ApplyCosmeticAdblockAsync(t);
            if (_activeTab?.View?.CoreWebView2 != null && !UrlUtils.IsInternalUrl(_activeTab.Url))
                _activeTab.View.CoreWebView2.Reload();
            ShowToast(enabled ? "Đã bật chặn quảng cáo gốc." : "Đã tắt chặn quảng cáo.");
        }

        private void ToggleLiteCurrent()
        {
            if (_activeTab == null) return;
            _activeTab.LiteMode = !_activeTab.LiteMode;
            if (_activeTab.View?.CoreWebView2 != null && !UrlUtils.IsInternalUrl(_activeTab.Url))
                _activeTab.View.CoreWebView2.Reload();
            _tabStrip.Invalidate();
            ShowToast(_activeTab.LiteMode ? "Đã bật chế độ Siêu nhẹ cho tab này." : "Đã tắt chế độ Siêu nhẹ.");
        }

        private void SetShowRamBadge(bool enabled)
        {
            _config.show_ram_badge = enabled;
            _config.Save();
            _tabStrip.ShowRamBadge = enabled;
            _tabStrip.Invalidate();
            if (enabled) TriggerRamMeasureAsync();
            ReloadInternalNewTabs();
        }

        private void TriggerRamMeasureAsync(Action<double> onDone = null)
        {
            if (_ramMeasuring) return;
            _ramMeasuring = true;
            bool eco = _config.eco_ram_mode;
            int extraPid = _webviewBrowserPid;

            Task.Run(() =>
            {
                try
                {
                    var snap = RamMonitor.Measure(eco, extraPid);
                    BeginInvoke(new Action(() =>
                    {
                        _ramMeasuring = false;
                        _lastRamMb = snap.TotalMb;
                        int hib = _tabs.Count(t => t.Hibernated);
                        _tabStrip.RamMb = snap.TotalMb;
                        _tabStrip.RamText = hib > 0
                            ? string.Format("{0:F0} MB · {1} ngủ", snap.TotalMb, hib)
                            : string.Format("{0:F0} MB", snap.TotalMb);
                        _tabStrip.Invalidate();
                        onDone?.Invoke(snap.TotalMb);
                    }));
                }
                catch
                {
                    try { BeginInvoke(new Action(() => _ramMeasuring = false)); } catch { }
                }
            });
        }

        private void AdjustZoom(double delta)
        {
            if (_activeTab?.View == null) return;
            _activeTab.ZoomLevel = Math.Max(0.5, Math.Min(2.5, Math.Round(_activeTab.ZoomLevel + delta, 2)));
            _activeTab.View.ZoomFactor = _activeTab.ZoomLevel;
            SyncToolbar(_activeTab);
            ShowToast(string.Format("Thu phóng: {0}%", (int)Math.Round(_activeTab.ZoomLevel * 100)));
        }

        private void ResetZoom()
        {
            if (_activeTab?.View == null) return;
            _activeTab.ZoomLevel = 1.0;
            _activeTab.View.ZoomFactor = 1.0;
            SyncToolbar(_activeTab);
            ShowToast("Thu phóng: 100%");
        }

        private void ShowFindBar()
        {
            _findBar.Visible = true;
            _findBox.Focus();
            _findBox.SelectAll();
        }

        private void HideFindBar()
        {
            _findBar.Visible = false;
            _activeTab?.View?.Focus();
        }

        private async void FindInPage(bool forward)
        {
            if (_activeTab?.View?.CoreWebView2 == null) return;
            string q = _findBox.Text ?? "";
            if (string.IsNullOrEmpty(q)) return;
            var ser = new JavaScriptSerializer();
            string qJs = ser.Serialize(q);
            string backJs = forward ? "false" : "true";
            try { await _activeTab.View.CoreWebView2.ExecuteScriptAsync("window.find(" + qJs + ", false, " + backJs + ", true, false, false, false);"); }
            catch { }
        }

        private void PrintCurrentPage()
        {
            try { _activeTab?.View?.CoreWebView2?.ShowPrintUI(); }
            catch (Exception ex) { ShowToast("Không mở được hộp thoại in: " + ex.Message); }
        }

        private void OpenDevTools()
        {
            try { _activeTab?.View?.CoreWebView2?.OpenDevToolsWindow(); } catch { }
        }

        private void ToggleFullscreen()
        {
            if (_isFullscreen)
            {
                FormBorderStyle = _preFullBorder;
                WindowState = _preFullState;
                _isFullscreen = false;
            }
            else
            {
                _preFullState = WindowState;
                _preFullBorder = FormBorderStyle;
                FormBorderStyle = FormBorderStyle.None;
                WindowState = FormWindowState.Normal;
                WindowState = FormWindowState.Maximized;
                _isFullscreen = true;
            }
        }

        private async Task CheckUpdatesAsync()
        {
            await UpdaterService.CheckAndUpdateInteractiveAsync(this, _palette, AppVersion, async url => await OpenTabAsync(url, switchTab: true));
        }

        private void CopyText(string text, string toast)
        {
            if (string.IsNullOrEmpty(text)) return;
            try { Clipboard.SetText(text); ShowToast(toast); } catch { }
        }

        private Tuple<string, string> ExtractAnyDroppedUrl(IDataObject data)
        {
            if (data == null) return Tuple.Create("", "");
            if (data.GetDataPresent("FoneTabId"))
            {
                string id = data.GetData("FoneTabId") as string;
                var t = _tabs.FirstOrDefault(x => x.TabId == id);
                if (t != null && !UrlUtils.IsInternalUrl(t.Url)) return Tuple.Create(t.Url, t.Title ?? "");
                return Tuple.Create("", "");
            }
            if (data.GetDataPresent("FoneBookmarkUrl"))
            {
                string u = data.GetData("FoneBookmarkUrl") as string ?? "";
                string title = data.GetData("FoneUrlTitle") as string ?? UrlUtils.DisplayHost(u);
                return Tuple.Create(u, title);
            }
            var ext = UrlUtils.ExtractDroppedUrl(data);
            string tHint = data.GetDataPresent("FoneUrlTitle") ? (data.GetData("FoneUrlTitle") as string ?? "") : ext.Item2;
            if (string.IsNullOrEmpty(tHint) && _activeTab != null && _activeTab.Url == ext.Item1) tHint = _activeTab.Title;
            return Tuple.Create(ext.Item1, tHint);
        }

        // ==================== KEYBOARD SHORTCUTS (WINFORMS + WEBVIEW2) ====================

        protected override bool ProcessCmdKey(ref Message msg, Keys keyData)
        {
            if (HandleShortcutKey(keyData)) return true;
            return base.ProcessCmdKey(ref msg, keyData);
        }

        private bool HandleShortcutKey(Keys keyData)
        {
            bool ctrl = (keyData & Keys.Control) == Keys.Control;
            bool shift = (keyData & Keys.Shift) == Keys.Shift;
            bool alt = (keyData & Keys.Alt) == Keys.Alt;
            Keys code = keyData & Keys.KeyCode;

            if (ctrl && !shift && !alt && code == Keys.T)
            {
                BeginInvoke(new Action(async () => { await OpenTabAsync("pod://newtab", switchTab: true); _urlBox.Focus(); }));
                return true;
            }
            if (ctrl && shift && !alt && code == Keys.T) { BeginInvoke(new Action(ReopenLastClosedTab)); return true; }
            if (ctrl && !shift && !alt && code == Keys.W) { BeginInvoke(new Action(() => CloseTab(_activeTab))); return true; }
            if (ctrl && !shift && !alt && code == Keys.L) { BeginInvoke(new Action(() => { _urlBox.Focus(); _urlBox.SelectAll(); })); return true; }
            if ((ctrl && !alt && code == Keys.R) || (!ctrl && !alt && code == Keys.F5)) { BeginInvoke(new Action(ReloadOrStop)); return true; }
            if (ctrl && !shift && !alt && code == Keys.F) { BeginInvoke(new Action(ShowFindBar)); return true; }
            if (ctrl && !shift && !alt && code == Keys.D) { BeginInvoke(new Action(ToggleBookmark)); return true; }
            if (ctrl && shift && !alt && code == Keys.B) { BeginInvoke(new Action(() => SetShowBookmarksBar(!_config.show_bookmarks_bar))); return true; }
            if (ctrl && shift && !alt && code == Keys.S) { BeginInvoke(new Action(() => SetShowSidebarRail(!_config.show_sidebar_rail))); return true; }
            if (ctrl && !shift && !alt && code == Keys.H) { BeginInvoke(new Action(() => ToggleSidebarPanel("history"))); return true; }
            if (ctrl && shift && !alt && code == Keys.H) { BeginInvoke(new Action(() => HibernateBackgroundTabs(notify: true))); return true; }
            if (ctrl && !shift && !alt && code == Keys.P) { BeginInvoke(new Action(PrintCurrentPage)); return true; }
            if (ctrl && shift && !alt && code == Keys.N) { BeginInvoke(new Action(() => _app.OpenNewWindow(isPrivate: true))); return true; }
            if ((ctrl && shift && !alt && code == Keys.I) || (!ctrl && !alt && code == Keys.F12)) { BeginInvoke(new Action(OpenDevTools)); return true; }
            if (!ctrl && !alt && code == Keys.F11) { BeginInvoke(new Action(ToggleFullscreen)); return true; }
            if (ctrl && !alt && (code == Keys.Oemplus || code == Keys.Add)) { BeginInvoke(new Action(() => AdjustZoom(0.1))); return true; }
            if (ctrl && !alt && (code == Keys.OemMinus || code == Keys.Subtract)) { BeginInvoke(new Action(() => AdjustZoom(-0.1))); return true; }
            if (ctrl && !alt && (code == Keys.D0 || code == Keys.NumPad0)) { BeginInvoke(new Action(ResetZoom)); return true; }
            if (ctrl && !shift && !alt && code >= Keys.D1 && code <= Keys.D9 && _tabs.Count > 0)
            {
                int idx = code == Keys.D9 ? _tabs.Count - 1 : Math.Min(code - Keys.D1, _tabs.Count - 1);
                BeginInvoke(new Action(async () => await SelectTabAsync(_tabs[idx])));
                return true;
            }
            if (ctrl && !alt && code == Keys.Tab && _tabs.Count > 1)
            {
                int cur = _tabs.IndexOf(_activeTab);
                if (cur < 0) cur = 0;
                int nxt = shift ? (cur - 1 + _tabs.Count) % _tabs.Count : (cur + 1) % _tabs.Count;
                BeginInvoke(new Action(async () => await SelectTabAsync(_tabs[nxt])));
                return true;
            }
            if (alt && !ctrl && code == Keys.Left) { BeginInvoke(new Action(GoBack)); return true; }
            if (alt && !ctrl && code == Keys.Right) { BeginInvoke(new Action(GoForward)); return true; }
            if (!ctrl && !alt && code == Keys.Escape && _findBar.Visible) { BeginInvoke(new Action(HideFindBar)); return true; }
            return false;
        }

        private void OnMainFormClosing(object sender, FormClosingEventArgs e)
        {
            _ramTimer.Stop();
            _hibTimer.Stop();
            _toastTimer.Stop();

            if (!_isPrivate && _config.restore_session)
            {
                var session = _tabs
                    .Where(t => !string.IsNullOrWhiteSpace(t.Url))
                    .Select(t => new SessionTabRecord
                    {
                        url = t.Url,
                        title = t.Title,
                        active = t == _activeTab,
                        pinned = t.Pinned
                    })
                    .ToList();
                _storage.SaveSession(session);
            }
        }
    }
}

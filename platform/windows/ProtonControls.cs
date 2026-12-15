using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace FoneBrowser
{
    internal sealed class BrowserTab
    {
        private static int _seq;
        public readonly string TabId = "tab-" + (++_seq);
        public string Url = "fone://newtab";
        public string Title = "Tab mới";
        public bool Hibernated;
        public bool LiteMode;
        public bool Pinned;
        public double ZoomLevel = 1.0;
        public DateTime LastActiveUtc = DateTime.UtcNow;
        public bool IsLoading;
        public double Progress;
        public bool Initializing;
        public Image Favicon;
        public Microsoft.Web.WebView2.WinForms.WebView2 View;
        public Panel Container;
        public Label Placeholder;
        public string CosmeticScriptId;
        public bool DubEnabled;
        public string DubStatus = "Đang tắt";
        public string DubVideoKey = "";
    }

    internal sealed class VectorIconButton : Control
    {
        public string IconName { get; set; } = "menu";
        public bool Filled { get; set; }
        public bool AccentOn { get; set; }
        public bool ActiveToggle { get; set; }
        public ThemePalette Palette { get; set; } = ThemePalette.Create(true, false);
        public int IconSize { get; set; } = 15;
        public int CornerRadius { get; set; } = 6;
        public bool AllowDragOut { get; set; }

        private bool _hover;
        private bool _pressed;
        private Point _mouseDownPt;

        public event EventHandler DragInitiated;

        public VectorIconButton()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.ResizeRedraw | ControlStyles.SupportsTransparentBackColor, true);
            SetStyle(ControlStyles.Selectable, false);
            BackColor = Color.Transparent;
            Size = new Size(30, 30);
            Cursor = Cursors.Hand;
        }

        protected override void OnMouseEnter(EventArgs e) { _hover = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { _hover = false; _pressed = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnMouseDown(MouseEventArgs e)
        {
            if (e.Button == MouseButtons.Left)
            {
                _pressed = true;
                _mouseDownPt = e.Location;
                Invalidate();
            }
            base.OnMouseDown(e);
        }
        protected override void OnMouseMove(MouseEventArgs e)
        {
            if (AllowDragOut && _pressed && e.Button == MouseButtons.Left)
            {
                if (Math.Abs(e.X - _mouseDownPt.X) > 4 || Math.Abs(e.Y - _mouseDownPt.Y) > 4)
                {
                    _pressed = false;
                    DragInitiated?.Invoke(this, EventArgs.Empty);
                }
            }
            base.OnMouseMove(e);
        }
        protected override void OnMouseUp(MouseEventArgs e) { _pressed = false; Invalidate(); base.OnMouseUp(e); }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            var rect = new RectangleF(1, 1, Width - 2, Height - 2);

            if ((_hover || ActiveToggle) && Enabled)
            {
                Color bg = ActiveToggle
                    ? (Palette.Dark ? Color.FromArgb(38, 255, 255, 255) : Color.FromArgb(26, 21, 20, 26))
                    : Palette.HoverBg;
                using (var path = ThemePalette.RoundedRect(rect, CornerRadius))
                using (var br = new SolidBrush(bg))
                    g.FillPath(br, path);
            }

            Color fg = AccentOn ? Palette.Accent : Palette.TextPrimary;
            if (!Enabled)
                fg = Color.FromArgb(100, fg);

            var ir = new RectangleF((Width - IconSize) / 2f, (Height - IconSize) / 2f, IconSize, IconSize);
            ThemePalette.DrawVectorIcon(g, IconName, ir, fg, Filled);
        }
    }

    internal sealed class GradientProgressBar : Control
    {
        private double _fraction;
        public double Fraction
        {
            get => _fraction;
            set { _fraction = Math.Max(0.0, Math.Min(1.0, value)); Invalidate(); }
        }

        public GradientProgressBar()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);
            Height = 2;
            Dock = DockStyle.Top;
            Visible = false;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            if (_fraction <= 0) return;
            int w = Math.Max(8, (int)(Width * _fraction));
            var r = new Rectangle(0, 0, w, Height);
            using (var br = new LinearGradientBrush(r, Color.FromArgb(255, 59, 92), Color.FromArgb(255, 190, 85), 0f))
            {
                var cb = new ColorBlend(3)
                {
                    Colors = new[] { Color.FromArgb(255, 59, 92), Color.FromArgb(255, 107, 53), Color.FromArgb(255, 190, 85) },
                    Positions = new[] { 0f, 0.52f, 1f }
                };
                br.InterpolationColors = cb;
                e.Graphics.FillRectangle(br, r);
            }
        }
    }

    internal sealed class ProtonTabStrip : Control
    {
        public ThemePalette Palette { get; set; } = ThemePalette.Create(true, false);
        public Bitmap FoneMiniIcon { get; set; }
        public List<BrowserTab> Tabs { get; set; } = new List<BrowserTab>();
        public BrowserTab ActiveTab { get; set; }
        public bool ShowRamBadge { get; set; }
        public string RamText { get; set; } = "… MB";
        public double RamMb { get; set; }

        public event Action<BrowserTab> TabSelected;
        public event Action<BrowserTab> TabCloseRequested;
        public event Action<BrowserTab, Point> TabContextMenuRequested;
        public event Action NewTabRequested;
        public event Action RamChipClicked;
        public event Action<BrowserTab, BrowserTab> TabReorderRequested;
        public event Action<string, string> UrlDroppedOnStrip;

        private readonly List<Rectangle> _tabRects = new List<Rectangle>();
        private readonly List<Rectangle> _closeRects = new List<Rectangle>();
        private Rectangle _addRect;
        private Rectangle _ramRect;
        private int _hoverTabIdx = -1;
        private int _hoverCloseIdx = -1;
        private bool _hoverAdd;
        private bool _hoverRam;
        private int _scrollOffset;
        private BrowserTab _dragCandidate;
        private Point _dragStartPt;
        private int _dropIndicatorTabIdx = -1;

        private readonly Font _fontNormal = new Font("Segoe UI", 9f, FontStyle.Regular);
        private readonly Font _fontActive = new Font("Segoe UI", 9f, FontStyle.Bold);
        private readonly Font _fontHib = new Font("Segoe UI", 9f, FontStyle.Italic);
        private readonly Font _fontRam = new Font("Segoe UI", 8.2f, FontStyle.Bold);
        private readonly ToolTip _tip = new ToolTip();
        private string _lastTip = "";

        public ProtonTabStrip()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.ResizeRedraw, true);
            Height = 40;
            Dock = DockStyle.Top;
            AllowDrop = true;
        }

        private void ComputeLayout()
        {
            _tabRects.Clear();
            _closeRects.Clear();

            int rightReserved = 10;
            if (ShowRamBadge)
            {
                Size sz = TextRenderer.MeasureText(RamText, _fontRam);
                int rw = Math.Max(66, sz.Width + 18);
                _ramRect = new Rectangle(Width - rw - 8, 8, rw, 24);
                rightReserved = rw + 18;
            }
            else
            {
                _ramRect = Rectangle.Empty;
            }

            int availForTabs = Math.Max(120, Width - rightReserved - 44);
            int pinnedCount = 0;
            int normalCount = 0;
            foreach (var t in Tabs)
            {
                if (t.Pinned) pinnedCount++; else normalCount++;
            }

            int pinnedW = 36;
            int normalW = 210;
            int usedByPinned = pinnedCount * (pinnedW + 3);
            if (normalCount > 0)
            {
                int ideal = (availForTabs - usedByPinned) / normalCount - 3;
                normalW = Math.Max(56, Math.Min(210, ideal));
            }

            int totalWidth = usedByPinned + normalCount * (normalW + 3) + 34;
            int maxScroll = Math.Max(0, totalWidth - (Width - rightReserved - 8));
            if (_scrollOffset > maxScroll) _scrollOffset = maxScroll;
            if (_scrollOffset < 0) _scrollOffset = 0;

            int x = 8 - _scrollOffset;
            for (int i = 0; i < Tabs.Count; i++)
            {
                var t = Tabs[i];
                int w = t.Pinned ? pinnedW : normalW;
                var r = new Rectangle(x, 4, w, 32);
                _tabRects.Add(r);
                _closeRects.Add(t.Pinned ? Rectangle.Empty : new Rectangle(r.Right - 24, r.Y + 6, 20, 20));
                x += w + 3;
            }

            _addRect = new Rectangle(Math.Min(x + 2, Width - rightReserved - 32), 5, 30, 30);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            ComputeLayout();
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.Clear(Palette.TabStripBg);

            int clipRight = ShowRamBadge ? _ramRect.Left - 6 : Width - 6;
            var savedClip = g.Clip;
            g.SetClip(new Rectangle(0, 0, Math.Max(10, clipRight), Height));

            for (int i = 0; i < Tabs.Count; i++)
            {
                var tab = Tabs[i];
                var r = _tabRects[i];
                if (r.Right < 0 || r.Left > clipRight) continue;

                bool isActive = tab == ActiveTab;
                bool isHover = i == _hoverTabIdx;

                if (isActive)
                {
                    using (var p = ThemePalette.RoundedRect(r, 6f))
                    using (var br = new SolidBrush(Palette.ActiveTabBg))
                    {
                        g.FillPath(br, p);
                        if (!Palette.Dark)
                        {
                            using (var borderPen = new Pen(Color.FromArgb(26, 21, 20, 26)))
                                g.DrawPath(borderPen, p);
                        }
                    }
                }
                else if (isHover)
                {
                    using (var p = ThemePalette.RoundedRect(r, 6f))
                    using (var br = new SolidBrush(Palette.HoverBg))
                        g.FillPath(br, p);
                }

                // Drop indicator bar when reordering
                if (i == _dropIndicatorTabIdx)
                {
                    using (var p = new Pen(Palette.Accent, 2.5f))
                        g.DrawLine(p, r.Left + 1, r.Top + 3, r.Left + 1, r.Bottom - 3);
                }

                // Favicon
                int icoX = tab.Pinned ? r.X + (r.Width - 15) / 2 : r.X + 10;
                int icoY = r.Y + (r.Height - 15) / 2;
                var icoRect = new RectangleF(icoX, icoY, 15, 15);
                string lowUrl = (tab.Url ?? "").Trim().ToLowerInvariant();
                if (lowUrl == "fone://settings")
                {
                    ThemePalette.DrawVectorIcon(g, "settings", icoRect, isActive ? Palette.TextPrimary : Palette.TextMuted);
                }
                else if (UrlUtils.IsInternalUrl(lowUrl) && FoneMiniIcon != null)
                {
                    g.DrawImage(FoneMiniIcon, icoRect);
                }
                else if (tab.Favicon != null)
                {
                    try { g.DrawImage(tab.Favicon, icoRect); }
                    catch { ThemePalette.DrawVectorIcon(g, "globe", icoRect, Palette.TextMuted); }
                }
                else
                {
                    ThemePalette.DrawVectorIcon(g, "globe", icoRect, tab.Hibernated ? Color.FromArgb(150, Palette.TextMuted) : Palette.TextMuted);
                }

                if (!tab.Pinned)
                {
                    int textLeft = icoX + 20;
                    if (tab.LiteMode && !tab.Hibernated)
                    {
                        using (var dotBr = new SolidBrush(Palette.Accent))
                            g.FillEllipse(dotBr, textLeft, r.Y + 13, 6, 6);
                        textLeft += 10;
                    }

                    var closeR = _closeRects[i];
                    var textRect = new Rectangle(textLeft, r.Y, Math.Max(10, closeR.Left - textLeft - 4), r.Height);
                    string title = string.IsNullOrWhiteSpace(tab.Title) ? UrlUtils.DisplayHost(tab.Url) : tab.Title;
                    Color textColor = isActive ? Palette.TextPrimary : Palette.TextSecondary;
                    if (tab.Hibernated) textColor = Color.FromArgb(180, textColor);
                    Font font = tab.Hibernated ? _fontHib : (isActive ? _fontActive : _fontNormal);

                    TextRenderer.DrawText(
                        g,
                        title,
                        font,
                        textRect,
                        textColor,
                        TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis | TextFormatFlags.SingleLine | TextFormatFlags.NoPrefix);

                    if (i == _hoverCloseIdx)
                    {
                        using (var cp = ThemePalette.RoundedRect(closeR, 5f))
                        using (var cbr = new SolidBrush(Palette.Dark ? Color.FromArgb(40, 255, 255, 255) : Color.FromArgb(28, 21, 20, 26)))
                            g.FillPath(cbr, cp);
                    }
                    Color closeCol = i == _hoverCloseIdx ? Palette.TextPrimary : Palette.TextMuted;
                    ThemePalette.DrawVectorIcon(g, "close", new RectangleF(closeR.X + 4, closeR.Y + 4, 12, 12), closeCol);
                }
            }

            // Add Tab button (+)
            if (_hoverAdd)
            {
                using (var p = ThemePalette.RoundedRect(_addRect, 6f))
                using (var br = new SolidBrush(Palette.HoverBg))
                    g.FillPath(br, p);
            }
            ThemePalette.DrawVectorIcon(g, "plus", new RectangleF(_addRect.X + 8, _addRect.Y + 8, 14, 14), _hoverAdd ? Palette.TextPrimary : Palette.TextSecondary);

            g.Clip = savedClip;

            // Optional RAM chip pill
            if (ShowRamBadge && !_ramRect.IsEmpty)
            {
                using (var p = ThemePalette.RoundedRect(_ramRect, 12f))
                using (var bg = new SolidBrush(Palette.Dark ? Palette.ChromeTopBg : Color.FromArgb(200, 255, 255, 255)))
                using (var bd = new Pen(_hoverRam ? Palette.Accent : Palette.ChromeBorder))
                {
                    g.FillPath(bg, p);
                    g.DrawPath(bd, p);
                }
                Color ramColor = RamMb < 300 ? Palette.RamOk : (RamMb < 600 ? Palette.RamWarn : Palette.RamHigh);
                TextRenderer.DrawText(g, RamText, _fontRam, _ramRect, ramColor, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix);
            }
        }

        private int HitTestTab(Point pt)
        {
            for (int i = 0; i < _tabRects.Count; i++)
                if (_tabRects[i].Contains(pt)) return i;
            return -1;
        }

        protected override void OnMouseMove(MouseEventArgs e)
        {
            if (_dragCandidate != null && e.Button == MouseButtons.Left)
            {
                if (Math.Abs(e.X - _dragStartPt.X) > 6 || Math.Abs(e.Y - _dragStartPt.Y) > 6)
                {
                    var tab = _dragCandidate;
                    _dragCandidate = null;
                    var data = new DataObject();
                    data.SetData("FoneTabId", tab.TabId);
                    if (!UrlUtils.IsInternalUrl(tab.Url))
                    {
                        data.SetData(DataFormats.UnicodeText, tab.Url);
                        data.SetData("FoneUrlTitle", tab.Title ?? "");
                    }
                    DoDragDrop(data, DragDropEffects.Move | DragDropEffects.Copy);
                    _dropIndicatorTabIdx = -1;
                    Invalidate();
                    return;
                }
            }

            int hTab = HitTestTab(e.Location);
            int hClose = (hTab >= 0 && !_closeRects[hTab].IsEmpty && _closeRects[hTab].Contains(e.Location)) ? hTab : -1;
            bool hAdd = _addRect.Contains(e.Location);
            bool hRam = ShowRamBadge && _ramRect.Contains(e.Location);

            if (hTab != _hoverTabIdx || hClose != _hoverCloseIdx || hAdd != _hoverAdd || hRam != _hoverRam)
            {
                _hoverTabIdx = hTab;
                _hoverCloseIdx = hClose;
                _hoverAdd = hAdd;
                _hoverRam = hRam;
                Invalidate();

                string tip = "";
                if (hRam) tip = "RAM thực tế của Fone · Bấm để ngủ đông ngay mọi tab nền (Ctrl+Shift+H)";
                else if (hAdd) tip = "Mở tab mới (Ctrl+T) · Thả liên kết vào đây để mở tab mới";
                else if (hTab >= 0 && hTab < Tabs.Count)
                {
                    var t = Tabs[hTab];
                    string state = t.Hibernated ? " (Ngủ đông)" : (t.LiteMode ? " (Siêu nhẹ)" : "");
                    tip = (t.Title ?? UrlUtils.DisplayHost(t.Url)) + state + "\n" + t.Url;
                }
                if (tip != _lastTip)
                {
                    _lastTip = tip;
                    _tip.SetToolTip(this, tip);
                }
            }
            base.OnMouseMove(e);
        }

        protected override void OnMouseLeave(EventArgs e)
        {
            _hoverTabIdx = -1;
            _hoverCloseIdx = -1;
            _hoverAdd = false;
            _hoverRam = false;
            Invalidate();
            base.OnMouseLeave(e);
        }

        protected override void OnMouseDown(MouseEventArgs e)
        {
            if (e.Button == MouseButtons.Left)
            {
                if (ShowRamBadge && _ramRect.Contains(e.Location))
                {
                    RamChipClicked?.Invoke();
                    return;
                }
                if (_addRect.Contains(e.Location))
                {
                    NewTabRequested?.Invoke();
                    return;
                }
                int idx = HitTestTab(e.Location);
                if (idx >= 0 && idx < Tabs.Count)
                {
                    if (!_closeRects[idx].IsEmpty && _closeRects[idx].Contains(e.Location))
                    {
                        TabCloseRequested?.Invoke(Tabs[idx]);
                        return;
                    }
                    TabSelected?.Invoke(Tabs[idx]);
                    _dragCandidate = Tabs[idx];
                    _dragStartPt = e.Location;
                }
            }
            else if (e.Button == MouseButtons.Middle)
            {
                int idx = HitTestTab(e.Location);
                if (idx >= 0 && idx < Tabs.Count && !Tabs[idx].Pinned)
                    TabCloseRequested?.Invoke(Tabs[idx]);
            }
            else if (e.Button == MouseButtons.Right)
            {
                int idx = HitTestTab(e.Location);
                if (idx >= 0 && idx < Tabs.Count)
                    TabContextMenuRequested?.Invoke(Tabs[idx], PointToScreen(e.Location));
            }
            base.OnMouseDown(e);
        }

        protected override void OnMouseUp(MouseEventArgs e)
        {
            _dragCandidate = null;
            base.OnMouseUp(e);
        }

        protected override void OnMouseWheel(MouseEventArgs e)
        {
            _scrollOffset = Math.Max(0, _scrollOffset - e.Delta / 2);
            Invalidate();
            base.OnMouseWheel(e);
        }

        protected override void OnDragOver(DragEventArgs drgevent)
        {
            var pt = PointToClient(new Point(drgevent.X, drgevent.Y));
            if (drgevent.Data.GetDataPresent("FoneTabId"))
            {
                drgevent.Effect = DragDropEffects.Move;
                _dropIndicatorTabIdx = HitTestTab(pt);
                Invalidate();
            }
            else if (drgevent.Data.GetDataPresent("FoneBookmarkUrl") ||
                     drgevent.Data.GetDataPresent(DataFormats.UnicodeText) ||
                     drgevent.Data.GetDataPresent(DataFormats.Text) ||
                     drgevent.Data.GetDataPresent("UniformResourceLocatorW") ||
                     drgevent.Data.GetDataPresent(DataFormats.FileDrop))
            {
                drgevent.Effect = DragDropEffects.Copy;
                _dropIndicatorTabIdx = -1;
                Invalidate();
            }
            else
            {
                drgevent.Effect = DragDropEffects.None;
            }
            base.OnDragOver(drgevent);
        }

        protected override void OnDragLeave(EventArgs e)
        {
            _dropIndicatorTabIdx = -1;
            Invalidate();
            base.OnDragLeave(e);
        }

        protected override void OnDragDrop(DragEventArgs drgevent)
        {
            var pt = PointToClient(new Point(drgevent.X, drgevent.Y));
            _dropIndicatorTabIdx = -1;
            Invalidate();

            if (drgevent.Data.GetDataPresent("FoneTabId"))
            {
                string srcId = drgevent.Data.GetData("FoneTabId") as string;
                int dstIdx = HitTestTab(pt);
                if (!string.IsNullOrEmpty(srcId) && dstIdx >= 0 && dstIdx < Tabs.Count)
                {
                    var src = Tabs.Find(t => t.TabId == srcId);
                    if (src != null && src != Tabs[dstIdx])
                        TabReorderRequested?.Invoke(src, Tabs[dstIdx]);
                }
                return;
            }

            if (drgevent.Data.GetDataPresent("FoneBookmarkUrl"))
            {
                string url = drgevent.Data.GetData("FoneBookmarkUrl") as string;
                string title = drgevent.Data.GetData("FoneUrlTitle") as string;
                if (!string.IsNullOrWhiteSpace(url))
                    UrlDroppedOnStrip?.Invoke(url, title ?? "");
                return;
            }

            var extracted = UrlUtils.ExtractDroppedUrl(drgevent.Data);
            if (!string.IsNullOrEmpty(extracted.Item1) && !UrlUtils.IsInternalUrl(extracted.Item1))
                UrlDroppedOnStrip?.Invoke(extracted.Item1, extracted.Item2);
        }
    }

    internal sealed class ThemedColorTable : ProfessionalColorTable
    {
        private readonly ThemePalette _p;
        public ThemedColorTable(ThemePalette p) { _p = p; }
        public override Color ToolStripDropDownBackground => _p.PopupBg;
        public override Color MenuBorder => _p.PopupBorder;
        public override Color MenuItemBorder => Color.Transparent;
        public override Color MenuItemSelected => _p.Dark ? Color.FromArgb(66, 65, 77) : Color.FromArgb(232, 232, 240);
        public override Color ImageMarginGradientBegin => _p.PopupBg;
        public override Color ImageMarginGradientMiddle => _p.PopupBg;
        public override Color ImageMarginGradientEnd => _p.PopupBg;
        public override Color SeparatorDark => _p.ChromeBorder;
        public override Color SeparatorLight => _p.PopupBg;
    }

    internal sealed class ThemedMenuRenderer : ToolStripProfessionalRenderer
    {
        private readonly ThemePalette _p;
        public ThemedMenuRenderer(ThemePalette p) : base(new ThemedColorTable(p)) { _p = p; RoundedEdges = true; }

        protected override void OnRenderItemText(ToolStripItemTextRenderEventArgs e)
        {
            e.TextColor = e.Item.Enabled ? _p.TextPrimary : _p.TextMuted;
            base.OnRenderItemText(e);
        }
    }

    internal sealed class BookmarkEditorDialog : Form
    {
        public string BookmarkTitle => _txtTitle.Text.Trim();
        public string BookmarkUrl => _txtUrl.Text.Trim();

        private readonly TextBox _txtTitle;
        private readonly TextBox _txtUrl;

        public BookmarkEditorDialog(ThemePalette palette, string oldUrl, string oldTitle)
        {
            bool isNew = string.IsNullOrWhiteSpace(oldUrl);
            Text = isNew ? "Thêm dấu trang mới" : "Sửa dấu trang";
            FormBorderStyle = FormBorderStyle.FixedDialog;
            StartPosition = FormStartPosition.CenterParent;
            MaximizeBox = false;
            MinimizeBox = false;
            ShowInTaskbar = false;
            Width = 440;
            Height = 190;
            BackColor = palette.PopupBg;
            ForeColor = palette.TextPrimary;
            Font = new Font("Segoe UI", 9.5f);

            var lblT = new Label { Text = "Tên:", Location = new Point(16, 20), Width = 68, ForeColor = palette.TextPrimary };
            _txtTitle = new TextBox
            {
                Location = new Point(88, 17),
                Width = 320,
                Text = oldTitle ?? "",
                BackColor = palette.OmniboxBg,
                ForeColor = palette.TextPrimary,
                BorderStyle = BorderStyle.FixedSingle
            };

            var lblU = new Label { Text = "Địa chỉ:", Location = new Point(16, 56), Width = 68, ForeColor = palette.TextPrimary };
            _txtUrl = new TextBox
            {
                Location = new Point(88, 53),
                Width = 320,
                Text = oldUrl ?? "",
                BackColor = palette.OmniboxBg,
                ForeColor = palette.TextPrimary,
                BorderStyle = BorderStyle.FixedSingle
            };

            var btnCancel = new Button
            {
                Text = "Hủy",
                DialogResult = DialogResult.Cancel,
                Location = new Point(242, 102),
                Width = 78,
                Height = 30,
                FlatStyle = FlatStyle.Flat,
                BackColor = palette.ChromeTopBg,
                ForeColor = palette.TextPrimary
            };
            btnCancel.FlatAppearance.BorderColor = palette.ChromeBorder;

            var btnSave = new Button
            {
                Text = "Lưu",
                DialogResult = DialogResult.OK,
                Location = new Point(330, 102),
                Width = 78,
                Height = 30,
                FlatStyle = FlatStyle.Flat,
                BackColor = palette.Accent,
                ForeColor = Color.White
            };
            btnSave.FlatAppearance.BorderSize = 0;

            AcceptButton = btnSave;
            CancelButton = btnCancel;
            Controls.AddRange(new Control[] { lblT, _txtTitle, lblU, _txtUrl, btnCancel, btnSave });
            HandleCreated += (s, e) => ThemePalette.ApplyWindowTitleBarTheme(Handle, palette.Dark, palette.PopupBg);
        }
    }
}

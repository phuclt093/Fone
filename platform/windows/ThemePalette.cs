using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Runtime.InteropServices;

namespace FoneBrowser
{
    /// <summary>
    /// Bảng màu Firefox Proton Graphite Dark / Alabaster Light / Private Violet đồng bộ 1-1 với fone_browser/styles.css
    /// cùng các helper vẽ icon vector sắc nét ở mọi mức DPI.
    /// </summary>
    internal sealed class ThemePalette
    {
        public bool Dark { get; private set; }
        public bool Private { get; private set; }

        public Color WindowBg { get; private set; }
        public Color TabStripBg { get; private set; }
        public Color ActiveTabBg { get; private set; }
        public Color HoverBg { get; private set; }
        public Color ChromeTopBg { get; private set; }
        public Color ChromeBorder { get; private set; }
        public Color OmniboxBg { get; private set; }
        public Color OmniboxHoverBg { get; private set; }
        public Color OmniboxFocusBg { get; private set; }
        public Color OmniboxBorder { get; private set; }
        public Color SidebarRailBg { get; private set; }
        public Color SidebarPanelBg { get; private set; }
        public Color PopupBg { get; private set; }
        public Color PopupBorder { get; private set; }
        public Color TextPrimary { get; private set; }
        public Color TextSecondary { get; private set; }
        public Color TextMuted { get; private set; }
        public Color Accent { get; private set; }
        public Color AccentSoft { get; private set; }
        public Color RamOk { get; private set; }
        public Color RamWarn { get; private set; }
        public Color RamHigh { get; private set; }

        public static ThemePalette Create(bool dark, bool isPrivate)
        {
            if (isPrivate)
            {
                return new ThemePalette
                {
                    Dark = true,
                    Private = true,
                    WindowBg = Color.FromArgb(33, 24, 59),
                    TabStripBg = Color.FromArgb(33, 24, 59),        // #21183b
                    ActiveTabBg = Color.FromArgb(58, 43, 102),      // #3a2b66
                    HoverBg = Color.FromArgb(40, 255, 255, 255),
                    ChromeTopBg = Color.FromArgb(46, 34, 82),       // #2e2252
                    ChromeBorder = Color.FromArgb(69, 53, 117),     // #453575
                    OmniboxBg = Color.FromArgb(30, 22, 54),
                    OmniboxHoverBg = Color.FromArgb(38, 28, 68),
                    OmniboxFocusBg = Color.FromArgb(30, 22, 54),
                    OmniboxBorder = Color.FromArgb(80, 62, 134),
                    SidebarRailBg = Color.FromArgb(46, 34, 82),
                    SidebarPanelBg = Color.FromArgb(35, 26, 64),
                    PopupBg = Color.FromArgb(46, 34, 82),
                    PopupBorder = Color.FromArgb(75, 58, 128),
                    TextPrimary = Color.FromArgb(251, 251, 254),
                    TextSecondary = Color.FromArgb(214, 210, 234),
                    TextMuted = Color.FromArgb(164, 156, 196),
                    Accent = Color.FromArgb(255, 107, 74),
                    AccentSoft = Color.FromArgb(42, 255, 107, 74),
                    RamOk = Color.FromArgb(74, 222, 128),
                    RamWarn = Color.FromArgb(251, 191, 36),
                    RamHigh = Color.FromArgb(251, 113, 133)
                };
            }

            if (dark)
            {
                return new ThemePalette
                {
                    Dark = true,
                    Private = false,
                    WindowBg = Color.FromArgb(28, 27, 34),          // #1c1b22
                    TabStripBg = Color.FromArgb(28, 27, 34),        // #1c1b22
                    ActiveTabBg = Color.FromArgb(66, 65, 77),       // #42414d
                    HoverBg = Color.FromArgb(28, 255, 255, 255),
                    ChromeTopBg = Color.FromArgb(43, 42, 51),       // #2b2a33
                    ChromeBorder = Color.FromArgb(58, 57, 69),      // #3a3945
                    OmniboxBg = Color.FromArgb(28, 27, 34),         // #1c1b22
                    OmniboxHoverBg = Color.FromArgb(33, 32, 40),    // #212028
                    OmniboxFocusBg = Color.FromArgb(28, 27, 34),
                    OmniboxBorder = Color.FromArgb(58, 57, 70),     // #3a3946
                    SidebarRailBg = Color.FromArgb(43, 42, 51),     // #2b2a33
                    SidebarPanelBg = Color.FromArgb(35, 34, 43),    // #23222b
                    PopupBg = Color.FromArgb(43, 42, 51),           // #2b2a33
                    PopupBorder = Color.FromArgb(66, 65, 77),
                    TextPrimary = Color.FromArgb(251, 251, 254),    // #fbfbfe
                    TextSecondary = Color.FromArgb(203, 203, 224),  // #cbcbe0
                    TextMuted = Color.FromArgb(158, 158, 169),      // #9e9ea9
                    Accent = Color.FromArgb(255, 107, 74),          // #ff6b4a
                    AccentSoft = Color.FromArgb(38, 255, 107, 74),
                    RamOk = Color.FromArgb(74, 222, 128),
                    RamWarn = Color.FromArgb(251, 191, 36),
                    RamHigh = Color.FromArgb(251, 113, 133)
                };
            }

            return new ThemePalette
            {
                Dark = false,
                Private = false,
                WindowBg = Color.FromArgb(249, 249, 251),           // #f9f9fb
                TabStripBg = Color.FromArgb(230, 230, 236),         // #e6e6ec
                ActiveTabBg = Color.FromArgb(255, 255, 255),        // #ffffff
                HoverBg = Color.FromArgb(20, 21, 20, 26),
                ChromeTopBg = Color.FromArgb(249, 249, 251),        // #f9f9fb
                ChromeBorder = Color.FromArgb(220, 220, 222),       // #dcdcde
                OmniboxBg = Color.FromArgb(239, 239, 244),          // #efeff4
                OmniboxHoverBg = Color.FromArgb(233, 233, 240),     // #e9e9f0
                OmniboxFocusBg = Color.FromArgb(255, 255, 255),
                OmniboxBorder = Color.FromArgb(215, 215, 223),      // #d7d7df
                SidebarRailBg = Color.FromArgb(244, 244, 247),      // #f4f4f7
                SidebarPanelBg = Color.FromArgb(249, 249, 251),     // #f9f9fb
                PopupBg = Color.FromArgb(255, 255, 255),
                PopupBorder = Color.FromArgb(216, 216, 226),
                TextPrimary = Color.FromArgb(21, 20, 26),           // #15141a
                TextSecondary = Color.FromArgb(74, 73, 86),         // #4a4956
                TextMuted = Color.FromArgb(107, 106, 120),          // #6b6a78
                Accent = Color.FromArgb(232, 72, 44),               // #e8482c
                AccentSoft = Color.FromArgb(28, 232, 72, 44),
                RamOk = Color.FromArgb(21, 128, 61),
                RamWarn = Color.FromArgb(217, 119, 6),
                RamHigh = Color.FromArgb(225, 29, 72)
            };
        }

        [DllImport("dwmapi.dll")]
        private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);

        public static void ApplyWindowTitleBarTheme(IntPtr handle, bool dark, Color captionColor)
        {
            if (handle == IntPtr.Zero) return;
            try
            {
                int useDark = dark ? 1 : 0;
                // DWMWA_USE_IMMERSIVE_DARK_MODE (Windows 10 2004+ / Windows 11)
                if (DwmSetWindowAttribute(handle, 20, ref useDark, sizeof(int)) != 0)
                    DwmSetWindowAttribute(handle, 19, ref useDark, sizeof(int));

                // DWMWA_CAPTION_COLOR (Windows 11) — đồng bộ liền mạch thanh tiêu đề với dải tab!
                int colorRef = captionColor.R | (captionColor.G << 8) | (captionColor.B << 16);
                DwmSetWindowAttribute(handle, 35, ref colorRef, sizeof(int));
            }
            catch { }
        }

        public static GraphicsPath RoundedRect(RectangleF bounds, float radius)
        {
            var path = new GraphicsPath();
            float d = radius * 2f;
            if (d <= 0.1f)
            {
                path.AddRectangle(bounds);
                return path;
            }
            path.AddArc(bounds.X, bounds.Y, d, d, 180, 90);
            path.AddArc(bounds.Right - d, bounds.Y, d, d, 270, 90);
            path.AddArc(bounds.Right - d, bounds.Bottom - d, d, d, 0, 90);
            path.AddArc(bounds.X, bounds.Bottom - d, d, d, 90, 90);
            path.CloseFigure();
            return path;
        }

        public static Bitmap CreateFoneMiniIcon(int size = 16)
        {
            var bmp = new Bitmap(size, size);
            using (var g = Graphics.FromImage(bmp))
            {
                g.SmoothingMode = SmoothingMode.AntiAlias;
                float s = size / 128f;
                // Luminous emerald green orb
                using (var globeBrush = new LinearGradientBrush(new RectangleF(20 * s, 20 * s, 90 * s, 90 * s), Color.FromArgb(134, 239, 172), Color.FromArgb(4, 120, 87), 55f))
                {
                    g.FillEllipse(globeBrush, 24 * s, 25 * s, 82 * s, 82 * s);
                }
                // Jet-black obsidian fox crescent around green orb
                using (var pen = new Pen(Color.FromArgb(17, 19, 27), Math.Max(2.2f, 22 * s)) { StartCap = LineCap.Round, EndCap = LineCap.Round })
                {
                    g.DrawArc(pen, 16 * s, 18 * s, 96 * s, 96 * s, 16, 205);
                }
                // Stylized jet-black fox head & sharp ears
                using (var headBrush = new LinearGradientBrush(new PointF(20 * s, 14 * s), new PointF(84 * s, 56 * s), Color.FromArgb(49, 56, 74), Color.FromArgb(9, 11, 16)))
                {
                    g.FillPolygon(headBrush, new[]
                    {
                        new PointF(30 * s, 14 * s),
                        new PointF(46 * s, 26 * s),
                        new PointF(60 * s, 12 * s),
                        new PointF(68 * s, 30 * s),
                        new PointF(86 * s, 43 * s),
                        new PointF(60 * s, 52 * s),
                        new PointF(32 * s, 68 * s),
                        new PointF(20 * s, 46 * s),
                    });
                }
                // Piercing electric-blue fox eye
                using (var eyeBrush = new SolidBrush(Color.FromArgb(56, 189, 248)))
                {
                    g.FillEllipse(eyeBrush, 49 * s, 34 * s, 12 * s, 7.5f * s);
                }
                // Tiny burning bomb fuse spark at top-right
                using (var fusePen = new Pen(Color.FromArgb(203, 213, 225), Math.Max(1.1f, 5 * s)) { StartCap = LineCap.Round, EndCap = LineCap.Round })
                using (var sparkBrush = new SolidBrush(Color.FromArgb(253, 224, 71)))
                {
                    g.DrawLine(fusePen, 86 * s, 26 * s, 104 * s, 13 * s);
                    g.FillEllipse(sparkBrush, 99 * s, 6 * s, 16 * s, 16 * s);
                }
            }
            return bmp;
        }

        public static void DrawVectorIcon(Graphics g, string name, RectangleF r, Color color, bool filled = false)
        {
            g.SmoothingMode = SmoothingMode.AntiAlias;
            float cx = r.X + r.Width / 2f;
            float cy = r.Y + r.Height / 2f;
            float s = Math.Min(r.Width, r.Height);
            float u = s / 16f;

            using (var pen = new Pen(color, Math.Max(1.35f, 1.45f * u)) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round })
            using (var brush = new SolidBrush(color))
            {
                switch (name)
                {
                    case "back":
                        g.DrawLine(pen, cx + 4.5f * u, cy, cx - 4.5f * u, cy);
                        g.DrawLines(pen, new[] { new PointF(cx - 0.5f * u, cy - 4.2f * u), new PointF(cx - 4.8f * u, cy), new PointF(cx - 0.5f * u, cy + 4.2f * u) });
                        break;
                    case "forward":
                        g.DrawLine(pen, cx - 4.5f * u, cy, cx + 4.5f * u, cy);
                        g.DrawLines(pen, new[] { new PointF(cx + 0.5f * u, cy - 4.2f * u), new PointF(cx + 4.8f * u, cy), new PointF(cx + 0.5f * u, cy + 4.2f * u) });
                        break;
                    case "reload":
                        g.DrawArc(pen, cx - 5f * u, cy - 5f * u, 10f * u, 10f * u, 35, 290);
                        g.DrawLines(pen, new[] { new PointF(cx + 2.2f * u, cy - 5.8f * u), new PointF(cx + 5.2f * u, cy - 3.2f * u), new PointF(cx + 2.0f * u, cy - 2.2f * u) });
                        break;
                    case "stop":
                    case "close":
                        float d = (name == "close" ? 3.2f : 4.0f) * u;
                        g.DrawLine(pen, cx - d, cy - d, cx + d, cy + d);
                        g.DrawLine(pen, cx + d, cy - d, cx - d, cy + d);
                        break;
                    case "plus":
                        g.DrawLine(pen, cx - 4.5f * u, cy, cx + 4.5f * u, cy);
                        g.DrawLine(pen, cx, cy - 4.5f * u, cx, cy + 4.5f * u);
                        break;
                    case "sidebar":
                        using (var p = RoundedRect(new RectangleF(cx - 6f * u, cy - 5f * u, 12f * u, 10f * u), 2f * u))
                            g.DrawPath(pen, p);
                        g.DrawLine(pen, cx - 2f * u, cy - 5f * u, cx - 2f * u, cy + 5f * u);
                        break;
                    case "shield":
                        var shPts = new[]
                        {
                            new PointF(cx, cy - 6.2f * u),
                            new PointF(cx + 5.2f * u, cy - 3.8f * u),
                            new PointF(cx + 4.6f * u, cy + 1.4f * u),
                            new PointF(cx, cy + 6.2f * u),
                            new PointF(cx - 4.6f * u, cy + 1.4f * u),
                            new PointF(cx - 5.2f * u, cy - 3.8f * u)
                        };
                        if (filled)
                        {
                            using (var soft = new SolidBrush(Color.FromArgb(46, color))) g.FillPolygon(soft, shPts);
                        }
                        g.DrawPolygon(pen, shPts);
                        break;
                    case "lock":
                        using (var body = RoundedRect(new RectangleF(cx - 4.2f * u, cy - 0.5f * u, 8.4f * u, 6.2f * u), 1.5f * u))
                            g.DrawPath(pen, body);
                        g.DrawArc(pen, cx - 2.7f * u, cy - 5.4f * u, 5.4f * u, 6.4f * u, 180, 180);
                        break;
                    case "warn":
                        g.DrawPolygon(pen, new[] { new PointF(cx, cy - 5.5f * u), new PointF(cx + 5.6f * u, cy + 4.8f * u), new PointF(cx - 5.6f * u, cy + 4.8f * u) });
                        g.DrawLine(pen, cx, cy - 1.5f * u, cx, cy + 1.5f * u);
                        g.FillEllipse(brush, cx - 0.8f * u, cy + 2.6f * u, 1.6f * u, 1.6f * u);
                        break;
                    case "search":
                        g.DrawEllipse(pen, cx - 5.2f * u, cy - 5.2f * u, 7.8f * u, 7.8f * u);
                        g.DrawLine(pen, cx + 1.6f * u, cy + 1.6f * u, cx + 5.5f * u, cy + 5.5f * u);
                        break;
                    case "star":
                        var starPts = new PointF[10];
                        for (int i = 0; i < 10; i++)
                        {
                            double ang = -Math.PI / 2.0 + i * Math.PI / 5.0;
                            float rad = (i % 2 == 0 ? 6.0f : 2.6f) * u;
                            starPts[i] = new PointF(cx + (float)(Math.Cos(ang) * rad), cy + (float)(Math.Sin(ang) * rad));
                        }
                        if (filled) g.FillPolygon(brush, starPts);
                        g.DrawPolygon(pen, starPts);
                        break;
                    case "download":
                        g.DrawLine(pen, cx, cy - 5.5f * u, cx, cy + 2.5f * u);
                        g.DrawLines(pen, new[] { new PointF(cx - 3.3f * u, cy - 0.5f * u), new PointF(cx, cy + 2.8f * u), new PointF(cx + 3.3f * u, cy - 0.5f * u) });
                        g.DrawLine(pen, cx - 5.2f * u, cy + 5.5f * u, cx + 5.2f * u, cy + 5.5f * u);
                        break;
                    case "mic":
                        using (var cap = RoundedRect(new RectangleF(cx - 2.3f * u, cy - 5.8f * u, 4.6f * u, 6.8f * u), 2.3f * u))
                        {
                            if (filled) g.FillPath(brush, cap);
                            g.DrawPath(pen, cap);
                        }
                        g.DrawArc(pen, cx - 4.4f * u, cy - 2.4f * u, 8.8f * u, 6.4f * u, 0f, 180f);
                        g.DrawLine(pen, cx, cy + 4.0f * u, cx, cy + 6.0f * u);
                        g.DrawLine(pen, cx - 2.6f * u, cy + 6.0f * u, cx + 2.6f * u, cy + 6.0f * u);
                        break;
                    case "menu":
                        g.DrawLine(pen, cx - 5.2f * u, cy - 4f * u, cx + 5.2f * u, cy - 4f * u);
                        g.DrawLine(pen, cx - 5.2f * u, cy, cx + 5.2f * u, cy);
                        g.DrawLine(pen, cx - 5.2f * u, cy + 4f * u, cx + 5.2f * u, cy + 4f * u);
                        break;
                    case "history":
                        g.DrawEllipse(pen, cx - 5.6f * u, cy - 5.6f * u, 11.2f * u, 11.2f * u);
                        g.DrawLines(pen, new[] { new PointF(cx, cy - 3.2f * u), new PointF(cx, cy), new PointF(cx + 2.6f * u, cy + 1.8f * u) });
                        break;
                    case "settings":
                        g.DrawEllipse(pen, cx - 2.4f * u, cy - 2.4f * u, 4.8f * u, 4.8f * u);
                        g.DrawEllipse(pen, cx - 5.4f * u, cy - 5.4f * u, 10.8f * u, 10.8f * u);
                        break;
                    case "globe":
                        g.DrawEllipse(pen, cx - 5.8f * u, cy - 5.8f * u, 11.6f * u, 11.6f * u);
                        g.DrawEllipse(pen, cx - 2.8f * u, cy - 5.8f * u, 5.6f * u, 11.6f * u);
                        g.DrawLine(pen, cx - 5.6f * u, cy, cx + 5.6f * u, cy);
                        g.DrawLine(pen, cx - 4.5f * u, cy - 3f * u, cx + 4.5f * u, cy - 3f * u);
                        g.DrawLine(pen, cx - 4.5f * u, cy + 3f * u, cx + 4.5f * u, cy + 3f * u);
                        break;
                    case "up":
                        g.DrawLines(pen, new[] { new PointF(cx - 4f * u, cy + 2f * u), new PointF(cx, cy - 2.4f * u), new PointF(cx + 4f * u, cy + 2f * u) });
                        break;
                    case "down":
                        g.DrawLines(pen, new[] { new PointF(cx - 4f * u, cy - 2f * u), new PointF(cx, cy + 2.4f * u), new PointF(cx + 4f * u, cy - 2f * u) });
                        break;
                }
            }
        }
    }
}

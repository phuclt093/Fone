using System;
using System.Collections.Generic;
using System.Windows.Forms;

namespace FoneBrowser
{
    internal sealed class FoneAppContext : ApplicationContext
    {
        public static FoneAppContext Current { get; private set; }
        public FoneConfig Config { get; }
        public FoneStorage Storage { get; }
        private readonly List<FoneMainForm> _windows = new List<FoneMainForm>();

        public FoneAppContext(string[] initialArgs)
        {
            Current = this;
            Config = FoneConfig.Load();
            Storage = new FoneStorage();
            OpenNewWindow(initialArgs, isPrivate: false);
        }

        public FoneMainForm OpenNewWindow(string[] initialArgs = null, bool isPrivate = false)
        {
            var form = new FoneMainForm(this, initialArgs, isPrivate);
            _windows.Add(form);
            form.FormClosed += (s, e) =>
            {
                _windows.Remove(form);
                if (_windows.Count == 0)
                    ExitThread();
            };
            form.Show();
            return form;
        }
    }

    internal static class Program
    {
        [STAThread]
        private static void Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new FoneAppContext(args));
        }
    }
}

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;

namespace FoneBrowser
{
    internal sealed class MemorySnapshot
    {
        public double TotalMb { get; set; }
        public double UiMb { get; set; }
        public int WebProcesses { get; set; }
    }

    /// <summary>
    /// Đo RAM thực tế của Fone và cây tiến trình con msedgewebview2 trên background thread (0% lag UI).
    /// </summary>
    internal static class RamMonitor
    {
        private const uint TH32CS_SNAPPROCESS = 0x00000002;

        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Auto)]
        private struct PROCESSENTRY32
        {
            public uint dwSize;
            public uint cntUsage;
            public uint th32ProcessID;
            public IntPtr th32DefaultHeapID;
            public uint th32ModuleID;
            public uint cntThreads;
            public uint th32ParentProcessID;
            public int pcPriClassBase;
            public uint dwFlags;
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 260)]
            public string szExeFile;
        }

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern IntPtr CreateToolhelp32Snapshot(uint dwFlags, uint th32ProcessID);

        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Auto)]
        private static extern bool Process32First(IntPtr hSnapshot, ref PROCESSENTRY32 lppe);

        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Auto)]
        private static extern bool Process32Next(IntPtr hSnapshot, ref PROCESSENTRY32 lppe);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool CloseHandle(IntPtr hObject);

        private static List<int> GetDescendantPids(int rootPid)
        {
            var childrenMap = new Dictionary<int, List<int>>();
            IntPtr snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
            if (snap == IntPtr.Zero || snap == new IntPtr(-1))
                return new List<int> { rootPid };

            try
            {
                var pe = new PROCESSENTRY32 { dwSize = (uint)Marshal.SizeOf(typeof(PROCESSENTRY32)) };
                if (Process32First(snap, ref pe))
                {
                    do
                    {
                        int pid = (int)pe.th32ProcessID;
                        int ppid = (int)pe.th32ParentProcessID;
                        if (!childrenMap.TryGetValue(ppid, out var list))
                        {
                            list = new List<int>();
                            childrenMap[ppid] = list;
                        }
                        list.Add(pid);
                    } while (Process32Next(snap, ref pe));
                }
            }
            finally
            {
                CloseHandle(snap);
            }

            var result = new List<int>();
            var visited = new HashSet<int>();
            var stack = new Stack<int>();
            stack.Push(rootPid);
            while (stack.Count > 0)
            {
                int cur = stack.Pop();
                if (!visited.Add(cur)) continue;
                result.Add(cur);
                if (childrenMap.TryGetValue(cur, out var kids))
                {
                    foreach (int k in kids) stack.Push(k);
                }
            }
            return result;
        }

        public static MemorySnapshot Measure(bool lowerChildPriority, int extraBrowserPid = 0)
        {
            int rootPid = Process.GetCurrentProcess().Id;
            var pids = new HashSet<int>(GetDescendantPids(rootPid));
            if (extraBrowserPid > 0)
            {
                foreach (int p in GetDescendantPids(extraBrowserPid))
                    pids.Add(p);
            }

            long uiBytes = 0;
            long totalBytes = 0;
            int webCount = 0;

            foreach (int pid in pids)
            {
                try
                {
                    using (var proc = Process.GetProcessById(pid))
                    {
                        long ws = proc.WorkingSet64;
                        if (pid == rootPid)
                        {
                            uiBytes = ws;
                        }
                        else
                        {
                            webCount++;
                            if (lowerChildPriority && proc.PriorityClass == ProcessPriorityClass.Normal)
                            {
                                try { proc.PriorityClass = ProcessPriorityClass.BelowNormal; } catch { }
                            }
                        }
                        totalBytes += ws;
                    }
                }
                catch { }
            }

            return new MemorySnapshot
            {
                TotalMb = Math.Round(totalBytes / (1024.0 * 1024.0), 1),
                UiMb = Math.Round(uiBytes / (1024.0 * 1024.0), 1),
                WebProcesses = webCount
            };
        }
    }
}

"""Theo dõi RAM thực tế (RSS) của Fone và tiến trình con WebKit cực nhanh trên Linux (/proc)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Dict, List, Set


@dataclass
class MemorySnapshot:
    total_mb: float
    ui_mb: float
    web_processes: int
    pids: List[int]


def _direct_children_fast(pid: int) -> List[int] | None:
    """Đọc /proc/<pid>/task/*/children (chỉ tốn ~0.05ms thay vì quét toàn bộ /proc)."""
    task_dir = f"/proc/{pid}/task"
    try:
        tids = os.listdir(task_dir)
    except OSError:
        return None

    found: List[int] = []
    any_readable = False
    for tid in tids:
        try:
            with open(f"{task_dir}/{tid}/children", "r", encoding="utf-8") as f:
                any_readable = True
                raw = f.read().strip()
                if raw:
                    for tok in raw.split():
                        if tok.isdigit():
                            found.append(int(tok))
        except OSError:
            continue
    return found if any_readable else None


def _list_descendant_pids(root_pid: int) -> List[int]:
    """Liệt kê toàn bộ tiến trình con/cháu của root_pid bằng /proc/<pid>/task/*/children (fallback quét /proc)."""
    fast_root = _direct_children_fast(root_pid)
    if fast_root is not None:
        result: List[int] = [root_pid]
        seen: Set[int] = {root_pid}
        stack = list(fast_root)
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            result.append(cur)
            kids = _direct_children_fast(cur)
            if kids:
                stack.extend(kids)
        return result

    children: Dict[int, List[int]] = {}
    try:
        entries = os.listdir("/proc")
    except OSError:
        return [root_pid]

    for name in entries:
        if not name.isdigit():
            continue
        pid = int(name)
        try:
            with open(f"/proc/{pid}/stat", "r", encoding="utf-8", errors="ignore") as f:
                stat = f.read()
            rparen = stat.rfind(")")
            if rparen == -1:
                continue
            fields = stat[rparen + 2 :].split()
            if len(fields) >= 2:
                ppid = int(fields[1])
                children.setdefault(ppid, []).append(pid)
        except OSError:
            continue

    result = []
    seen = set()
    stack = [root_pid]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        result.append(cur)
        stack.extend(children.get(cur, []))
    return result


def _read_pid_memory_kb(pid: int) -> int:
    """Đọc PSS thực tế (không tính trùng shared libs) từ smaps_rollup (chạy trên background thread), fallback VmRSS."""
    try:
        with open(f"/proc/{pid}/smaps_rollup", "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if line.startswith("Pss:"):
                    parts = line.split()
                    if len(parts) >= 2:
                        return int(parts[1])
    except OSError:
        pass
    try:
        with open(f"/proc/{pid}/status", "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    parts = line.split()
                    if len(parts) >= 2:
                        return int(parts[1])
    except OSError:
        pass
    return 0


def measure_browser_memory(root_pid: int | None = None) -> MemorySnapshot:
    pid = root_pid if root_pid is not None else os.getpid()
    pids = _list_descendant_pids(pid)
    ui_kb = _read_pid_memory_kb(pid)
    total_kb = ui_kb
    web_count = 0
    for p in pids:
        if p == pid:
            continue
        kb = _read_pid_memory_kb(p)
        if kb > 0:
            total_kb += kb
            web_count += 1
    return MemorySnapshot(
        total_mb=round(total_kb / 1024.0, 1),
        ui_mb=round(ui_kb / 1024.0, 1),
        web_processes=web_count,
        pids=pids,
    )


def lower_child_priorities(root_pid: int | None = None, niceness: int = 8) -> int:
    """Hạ mức ưu tiên CPU (nice) khi người dùng chủ động gọi."""
    pid = root_pid if root_pid is not None else os.getpid()
    adjusted = 0
    for child in _list_descendant_pids(pid):
        if child == pid:
            continue
        try:
            cur = os.getpriority(os.PRIO_PROCESS, child)
            if cur < niceness:
                os.setpriority(os.PRIO_PROCESS, child, niceness)
                adjusted += 1
        except OSError:
            continue
    return adjusted

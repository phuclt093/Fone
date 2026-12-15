"""Lưu trữ nhẹ bằng SQLite: lịch sử duyệt web, bookmark và phiên tab."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Dict, List, Optional

from .config import data_dir


class BrowserStorage:
    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = db_path if db_path is not None else (data_dir() / "fone.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        cur = self._conn.cursor()
        cur.executescript(
            """
            PRAGMA journal_mode=WAL;
            PRAGMA synchronous=NORMAL;

            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL DEFAULT '',
                visit_count INTEGER NOT NULL DEFAULT 1,
                last_visited REAL NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_history_last ON history(last_visited DESC);

            CREATE TABLE IF NOT EXISTS bookmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL DEFAULT '',
                created_at REAL NOT NULL,
                position INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS session_tabs (
                position INTEGER PRIMARY KEY,
                url TEXT NOT NULL,
                title TEXT NOT NULL DEFAULT '',
                active INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS downloads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                path TEXT NOT NULL,
                url TEXT NOT NULL DEFAULT '',
                total_bytes INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'done',
                created_at REAL NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_downloads_created ON downloads(created_at DESC);
            """
        )
        # Tự động nâng cấp bảng bookmarks cũ chưa có cột position
        cols = {r[1] for r in cur.execute("PRAGMA table_info(bookmarks)").fetchall()}
        if "position" not in cols:
            cur.execute("ALTER TABLE bookmarks ADD COLUMN position INTEGER NOT NULL DEFAULT 0")
            rows = cur.execute("SELECT id FROM bookmarks ORDER BY created_at DESC").fetchall()
            for idx, r in enumerate(rows):
                cur.execute("UPDATE bookmarks SET position = ? WHERE id = ?", (idx, r[0]))
        self._conn.commit()

    def record_visit(self, url: str, title: str = "") -> None:
        if not url or url.startswith(("fone://", "about:", "data:")):
            return
        now = time.time()
        clean_title = (title or url).strip()[:200]
        self._conn.execute(
            """
            INSERT INTO history (url, title, visit_count, last_visited)
            VALUES (?, ?, 1, ?)
            ON CONFLICT(url) DO UPDATE SET
                title = CASE WHEN excluded.title != '' THEN excluded.title ELSE history.title END,
                visit_count = history.visit_count + 1,
                last_visited = excluded.last_visited
            """,
            (url, clean_title, now),
        )
        self._conn.commit()

    def recent_history(self, limit: int = 30) -> List[Dict]:
        rows = self._conn.execute(
            "SELECT url, title, visit_count, last_visited FROM history ORDER BY last_visited DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    def search_suggestions(self, query: str, limit: int = 12) -> List[Dict]:
        q = (query or "").strip()
        if not q:
            return []
        tokens = [t for t in q.split() if t][:5]
        if not tokens:
            return []
        cond = " AND ".join(["(url LIKE ? OR title LIKE ?)"] * len(tokens))
        params: List[object] = []
        for tok in tokens:
            like = f"%{tok}%"
            params.extend([like, like])
        all_params = params + params + [limit]
        rows = self._conn.execute(
            f"""
            SELECT url, title, 1 AS is_bookmark, 999999 AS score, 10 AS visit_count FROM bookmarks
            WHERE {cond}
            UNION ALL
            SELECT url, title, 0 AS is_bookmark, visit_count AS score, visit_count FROM history
            WHERE ({cond})
              AND url NOT IN (SELECT url FROM bookmarks)
            ORDER BY is_bookmark DESC, score DESC
            LIMIT ?
            """,
            all_params,
        ).fetchall()
        return [dict(r) for r in rows]

    def clear_history(self) -> None:
        self._conn.execute("DELETE FROM history")
        self._conn.commit()

    def delete_history_item(self, url: str) -> None:
        if not url:
            return
        self._conn.execute("DELETE FROM history WHERE url = ?", (url,))
        self._conn.commit()

    def is_bookmarked(self, url: str) -> bool:
        if not url:
            return False
        row = self._conn.execute("SELECT 1 FROM bookmarks WHERE url = ?", (url,)).fetchone()
        return row is not None

    def add_bookmark(self, url: str, title: str = "") -> bool:
        """Thêm mới (hoặc cập nhật tên nếu đã có) dấu trang — dùng cho Drag & Drop và thêm thủ công."""
        clean_url = (url or "").strip()
        if not clean_url or clean_url.startswith("fone://"):
            return False
        clean_title = (title or clean_url).strip()[:160]
        if self.is_bookmarked(clean_url):
            if title:
                self._conn.execute("UPDATE bookmarks SET title = ? WHERE url = ?", (clean_title, clean_url))
                self._conn.commit()
            return False
        row = self._conn.execute("SELECT COALESCE(MAX(position), -1) FROM bookmarks").fetchone()
        next_pos = int(row[0]) + 1 if row else 0
        self._conn.execute(
            "INSERT OR REPLACE INTO bookmarks (url, title, created_at, position) VALUES (?, ?, ?, ?)",
            (clean_url, clean_title, time.time(), next_pos),
        )
        self._conn.commit()
        return True

    def remove_bookmark(self, url: str) -> bool:
        if not url:
            return False
        cur = self._conn.execute("DELETE FROM bookmarks WHERE url = ?", (url,))
        self._conn.commit()
        return cur.rowcount > 0

    def update_bookmark(self, old_url: str, new_title: str, new_url: str) -> bool:
        clean_old = (old_url or "").strip()
        clean_new = (new_url or "").strip()
        if not clean_old or not clean_new or clean_new.startswith("fone://"):
            return False
        clean_title = (new_title or clean_new).strip()[:160]
        if clean_new != clean_old and self.is_bookmarked(clean_new):
            self._conn.execute("DELETE FROM bookmarks WHERE url = ?", (clean_old,))
            self._conn.execute("UPDATE bookmarks SET title = ? WHERE url = ?", (clean_title, clean_new))
        else:
            self._conn.execute(
                "UPDATE bookmarks SET title = ?, url = ? WHERE url = ?",
                (clean_title, clean_new, clean_old),
            )
        self._conn.commit()
        return True

    def reorder_bookmarks(self, ordered_urls: List[str]) -> None:
        cur = self._conn.cursor()
        for idx, u in enumerate(ordered_urls):
            cur.execute("UPDATE bookmarks SET position = ? WHERE url = ?", (idx, u))
        self._conn.commit()

    def toggle_bookmark(self, url: str, title: str = "") -> bool:
        if not url or url.startswith("fone://"):
            return False
        if self.is_bookmarked(url):
            self.remove_bookmark(url)
            return False
        self.add_bookmark(url, title)
        return True

    def list_bookmarks(self, limit: int = 50) -> List[Dict]:
        rows = self._conn.execute(
            "SELECT url, title, created_at, position FROM bookmarks ORDER BY position ASC, created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    def save_session(self, tabs: List[Dict]) -> None:
        cur = self._conn.cursor()
        cur.execute("DELETE FROM session_tabs")
        for idx, t in enumerate(tabs):
            url = (t.get("url") or "").strip()
            if not url or url.startswith(("about:", "data:")):
                continue
            cur.execute(
                "INSERT INTO session_tabs (position, url, title, active) VALUES (?, ?, ?, ?)",
                (idx, url, (t.get("title") or url)[:180], 1 if t.get("active") else 0),
            )
        self._conn.commit()

    def load_session(self) -> List[Dict]:
        rows = self._conn.execute(
            "SELECT url, title, active FROM session_tabs ORDER BY position ASC"
        ).fetchall()
        return [dict(r) for r in rows]

    def record_download(
        self,
        name: str,
        path: str,
        url: str = "",
        total_bytes: int = 0,
        status: str = "done",
    ) -> int:
        cur = self._conn.execute(
            """
            INSERT INTO downloads (name, path, url, total_bytes, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                (name or "download")[:240],
                str(path or ""),
                str(url or ""),
                max(0, int(total_bytes or 0)),
                str(status or "done"),
                time.time(),
            ),
        )
        self._conn.commit()
        return int(cur.lastrowid or 0)

    def update_download(
        self,
        dl_id: int,
        *,
        name: Optional[str] = None,
        path: Optional[str] = None,
        total_bytes: Optional[int] = None,
        status: Optional[str] = None,
    ) -> None:
        if not dl_id:
            return
        fields: List[str] = []
        vals: List[object] = []
        if name is not None:
            fields.append("name = ?")
            vals.append(name[:240])
        if path is not None:
            fields.append("path = ?")
            vals.append(str(path))
        if total_bytes is not None:
            fields.append("total_bytes = ?")
            vals.append(max(0, int(total_bytes)))
        if status is not None:
            fields.append("status = ?")
            vals.append(str(status))
        if not fields:
            return
        vals.append(dl_id)
        self._conn.execute(f"UPDATE downloads SET {', '.join(fields)} WHERE id = ?", vals)
        self._conn.commit()

    def list_downloads(self, limit: int = 50) -> List[Dict]:
        rows = self._conn.execute(
            "SELECT id, name, path, url, total_bytes, status, created_at FROM downloads ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    def delete_download_record(self, dl_id: int) -> None:
        if not dl_id:
            return
        self._conn.execute("DELETE FROM downloads WHERE id = ?", (dl_id,))
        self._conn.commit()

    def clear_downloads(self) -> None:
        self._conn.execute("DELETE FROM downloads")
        self._conn.commit()

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass

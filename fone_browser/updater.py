"""Trình kiểm tra & tự cập nhật 1 chạm cho Fone Browser trên Linux (0 phụ thuộc ngoài).
Kiểm tra GitHub Releases (phuclt093/Fone), tự động dự phòng sang https://fone-browser.pages.dev/update.json."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from . import __version__

DEFAULT_REPO = os.environ.get("FONE_UPDATE_REPO", "phuclt093/Fone")
FALLBACK_MANIFEST_URL = os.environ.get(
    "FONE_UPDATE_MANIFEST_URL", "https://fone-browser.pages.dev/update.json"
)
DOWNLOAD_PAGE = "https://fone-browser.pages.dev/download.html"


def normalize_version(raw: str) -> Tuple[int, int, int]:
    cleaned = str(raw or "").strip().lstrip("vV").split("+", 1)[0].split("-", 1)[0]
    nums: List[int] = []
    for tok in cleaned.split("."):
        m = re.match(r"(\d+)", tok)
        nums.append(int(m.group(1)) if m else 0)
    while len(nums) < 3:
        nums.append(0)
    return (nums[0], nums[1], nums[2])


def compare_versions(a: str, b: str) -> int:
    va, vb = normalize_version(a), normalize_version(b)
    if va == vb:
        return 0
    return 1 if va > vb else -1


def detect_deb_arch() -> str:
    try:
        out = subprocess.check_output(
            ["dpkg", "--print-architecture"], stderr=subprocess.DEVNULL, text=True, timeout=2
        ).strip()
        if out:
            return out
    except Exception:
        pass
    mach = os.uname().machine.lower()
    return "arm64" if mach in ("aarch64", "arm64") else "amd64"


def select_linux_deb_asset(assets: List[Dict], arch: Optional[str] = None) -> Optional[Dict]:
    target = (arch or detect_deb_arch()).lower()
    cands = [a for a in (assets or []) if isinstance(a, dict) and a.get("name") and a.get("browser_download_url")]
    for pred in (
        lambda n: n.endswith(".deb") and target in n,
        lambda n: n.endswith(".deb") and "all" in n,
        lambda n: n.endswith(".deb"),
    ):
        for a in cands:
            if pred(str(a["name"]).lower()):
                return {
                    "name": str(a["name"]),
                    "size": int(a.get("size") or 0),
                    "download_url": str(a["browser_download_url"]),
                }
    return None


def _fetch_json(url: str, ua: str, accept: str, timeout: float) -> Dict:
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": ua})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_latest_release(
    repo: str = DEFAULT_REPO,
    current_version: str = __version__,
    arch: Optional[str] = None,
    timeout: float = 10.0,
    fallback_url: Optional[str] = FALLBACK_MANIFEST_URL,
) -> Dict:
    ua = f"Fone/{current_version}"
    data = None
    last_err: Optional[Exception] = None
    try:
        data = _fetch_json(
            f"https://api.github.com/repos/{repo}/releases/latest",
            ua,
            "application/vnd.github+json",
            timeout,
        )
    except Exception as exc:
        last_err = exc
        if fallback_url:
            try:
                data = _fetch_json(fallback_url, ua, "application/json", timeout)
            except Exception as fb_exc:
                last_err = fb_exc

    if not isinstance(data, dict):
        raise RuntimeError(f"Không kết nối được máy chủ cập nhật: {last_err}")

    tag = str(data.get("tag_name") or data.get("version") or "").strip()
    latest = tag.lstrip("vV")
    if not latest:
        raise RuntimeError("Không đọc được phiên bản phát hành mới nhất.")

    return {
        "current_version": current_version,
        "latest_version": latest,
        "update_available": compare_versions(latest, current_version) > 0,
        "release_url": str(data.get("html_url") or DOWNLOAD_PAGE),
        "asset": select_linux_deb_asset(data.get("assets") or [], arch=arch),
    }


def download_deb(
    asset: Dict,
    timeout: float = 120.0,
    on_progress: Optional[Callable[[int, int], None]] = None,
) -> Path:
    name = re.sub(r"[^a-zA-Z0-9._-]", "_", os.path.basename(asset["name"]))
    dest_dir = Path(tempfile.gettempdir()) / "fone-updates"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / name
    part = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(asset["download_url"], headers={"User-Agent": "Fone-Updater"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        total = int(resp.headers.get("Content-Length") or asset.get("size") or 0)
        received = 0
        if on_progress:
            on_progress(0, total)
        with open(part, "wb") as f:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                received += len(chunk)
                if on_progress:
                    on_progress(received, total)
    part.replace(dest)
    return dest


def install_deb(deb_path: Path) -> Tuple[bool, str]:
    if shutil.which("pkexec"):
        proc = subprocess.run(
            ["pkexec", "apt-get", "install", "-y", str(deb_path)],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if proc.returncode == 0:
            return True, "Đã cập nhật Fone thành công! Hãy mở lại Fone để dùng bản mới."
        # Chỉ mã 126 mới là người dùng bấm Hủy mật khẩu; mã 127 (không có auth agent) → fallback xdg-open
        if proc.returncode == 126:
            return False, "Bạn đã hủy xác thực cài đặt."
    if shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", str(deb_path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return False, f"Đã mở tệp {deb_path.name}. Hãy bấm Install trong trình cài gói."
    return False, f"Đã tải tại {deb_path}. Chạy: sudo apt install '{deb_path}'"

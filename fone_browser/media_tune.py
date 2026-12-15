"""Tối ưu tự động bộ giải mã video phần cứng (VA-API) cho WebKit2GTK trên Linux.

Mục tiêu:
- Ưu tiên tối đa bộ giải mã phần cứng GPU (vavp9dec, vah264dec, vah265dec, vaav1dec).
- Khi GPU không có giải mã phần cứng AV1 và máy chỉ có libaom software (`av1dec`, rất chậm ở 1080p60/4K),
  tự động hạ hạng `av1dec:NONE,msdkav1dec:NONE` để YouTube/web tự chuyển sang VP9 / H.264 chạy thẳng trên GPU.
- Kết quả dò phần cứng được lưu cache (~0.2ms cho các lần mở trình duyệt sau).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Iterable, Optional, Set

from .config import cache_dir

_CACHE_VERSION = 1
_TRACKED_FEATURES = (
    "vavp9dec",
    "vah264dec",
    "vah265dec",
    "vaav1dec",
    "nvav1dec",
    "v4l2av1dec",
    "dav1ddec",
    "av1dec",
    "msdkav1dec",
)


def _gpu_fingerprint() -> str:
    """Định danh nhanh GPU hiện tại (để tự dò lại nếu đổi phần cứng/driver)."""
    parts = []
    drm = Path("/sys/class/drm")
    if drm.is_dir():
        for dev in sorted(drm.glob("card*/device")):
            try:
                vendor = (dev / "vendor").read_text(encoding="utf-8").strip()
                device = (dev / "device").read_text(encoding="utf-8").strip()
                parts.append(f"{vendor}:{device}")
            except OSError:
                continue
    return "|".join(parts) or "unknown"


def _probe_gst_features() -> Set[str]:
    """Dò nhanh danh sách GStreamer decoder thực sự có trên máy (~60-120ms, chỉ chạy 1 lần)."""
    exe = shutil.which("gst-inspect-1.0")
    if not exe:
        return set()
    try:
        out = subprocess.check_output(
            [exe],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2.5,
        )
    except Exception:
        return set()

    found: Set[str] = set()
    wanted = set(_TRACKED_FEATURES)
    for line in out.splitlines():
        # Định dạng chuẩn: "plugin:  feature_name: Long description"
        parts = line.split(":", 2)
        if len(parts) >= 2:
            feat = parts[1].strip()
            if feat in wanted:
                found.add(feat)
    return found


def detect_gst_features(cache_file: Optional[Path] = None) -> Set[str]:
    """Đọc danh sách decoder từ cache hoặc dò 1 lần và lưu cache."""
    fp = _gpu_fingerprint()
    cpath = cache_file or (cache_dir() / "media-caps.json")
    try:
        if cpath.is_file():
            data = json.loads(cpath.read_text(encoding="utf-8"))
            if (
                isinstance(data, dict)
                and data.get("v") == _CACHE_VERSION
                and data.get("gpu") == fp
                and isinstance(data.get("features"), list)
            ):
                return {str(x) for x in data["features"]}
    except Exception:
        pass

    feats = _probe_gst_features()
    try:
        cpath.parent.mkdir(parents=True, exist_ok=True)
        cpath.write_text(
            json.dumps({"v": _CACHE_VERSION, "gpu": fp, "features": sorted(feats)}),
            encoding="utf-8",
        )
    except OSError:
        pass
    return feats


def build_gst_feature_rank(
    available_features: Iterable[str],
    existing_rank: str = "",
    keep_av1: bool = False,
) -> str:
    """Tính chuỗi GST_PLUGIN_FEATURE_RANK tối ưu cho GPU hiện tại (hàm thuần dễ kiểm thử)."""
    feats = set(available_features)
    # Giữ nguyên thứ tự & ưu tiên cấu hình người dùng đã truyền tay
    ordered: list[str] = []
    seen_keys: Set[str] = set()
    for token in (existing_rank or "").split(","):
        t = token.strip()
        if not t or ":" not in t:
            continue
        k = t.split(":", 1)[0].strip()
        if k and k not in seen_keys:
            seen_keys.add(k)
            ordered.append(t)

    def add_rule(feat: str, rank: str) -> None:
        if feat not in seen_keys:
            seen_keys.add(feat)
            ordered.append(f"{feat}:{rank}")

    # 1. Ưu tiên tuyệt đối các bộ giải mã phần cứng VA-API
    for hw in ("vavp9dec", "vah264dec", "vah265dec", "vaav1dec"):
        if hw in feats:
            add_rule(hw, "MAX")

    # 2. Nếu GPU không có AV1 phần cứng và máy không có dav1d nhanh -> tắt libaom CPU AV1 chậm
    # để YouTube tự động phát VP9/H.264 giải mã bằng GPU mượt 4K60fps
    has_hw_av1 = bool(feats & {"vaav1dec", "nvav1dec", "v4l2av1dec"})
    has_fast_sw_av1 = "dav1ddec" in feats
    if not keep_av1 and not has_hw_av1 and not has_fast_sw_av1:
        if "av1dec" in feats:
            add_rule("av1dec", "NONE")
        if "msdkav1dec" in feats:
            add_rule("msdkav1dec", "NONE")

    return ",".join(ordered)


def configure_linux_tls_env() -> str:
    """Ưu tiên ECDHE (giống Chrome/Firefox) để tránh lỗi GnuTLS với server DHE 1024-bit cũ.

    Nhiều máy chủ nội bộ/trường học (vd: multilib.tdtu.edu.vn) vẫn quảng bá DHE 1024-bit
    song song với ECDHE; GnuTLS mặc định chọn DHE rồi báo lỗi
    'The Diffie-Hellman prime sent by the server is not acceptable (not long enough)'.
    Loại DHE-RSA/DHE-DSS buộc bắt tay bằng ECDHE hiện đại (vừa an toàn hơn vừa phát video/tải ảnh mượt).
    """
    return os.environ.setdefault("G_TLS_GNUTLS_PRIORITY", "NORMAL:%COMPAT:-DHE-RSA:-DHE-DSS")


def configure_linux_media_env(cache_file: Optional[Path] = None) -> str:
    """Áp dụng tối ưu TLS + GStreamer VA-API trước khi khởi tạo WebKit2GTK."""
    configure_linux_tls_env()
    if os.environ.get("POD_DISABLE_MEDIA_TUNE") == "1":
        return os.environ.get("GST_PLUGIN_FEATURE_RANK", "")

    keep_av1 = os.environ.get("POD_KEEP_AV1") == "1"
    existing = os.environ.get("GST_PLUGIN_FEATURE_RANK", "")
    feats = detect_gst_features(cache_file=cache_file)
    rank_str = build_gst_feature_rank(feats, existing_rank=existing, keep_av1=keep_av1)
    if rank_str:
        os.environ["GST_PLUGIN_FEATURE_RANK"] = rank_str
    return rank_str

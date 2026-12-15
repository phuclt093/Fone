"""Tầng 2 — AI Nghe trực tiếp Offline (0 token · 0 API key) cho video không có phụ đề.

Cách hoạt động trên Linux (PipeWire / PulseAudio):
1. Bắt âm thanh trực tiếp từ luồng phát của Pod (hoặc default monitor) bằng `parec` (16kHz mono PCM16).
2. Cắt câu tự nhiên theo năng lượng giọng nói (RMS VAD thuần Python — không cần numpy).
3. Chuyển giọng nói thành chữ 100% OFFLINE bằng mô hình `faster-whisper` (int8, miễn phí, 0 token)
   chạy trong worker bền bỉ ở `~/.local/share/fone/asr-venv` để model luôn ấm trong RAM.
4. Dịch sang tiếng Việt miễn phí -> tổng hợp giọng đọc Neural tiếng Việt truyền cảm -> phát đè lên video!
"""

from __future__ import annotations

import array
import json
import math
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .config import data_dir
from .dubbing import DEFAULT_DUB_VOICE, clean_caption_text, synthesize_vietnamese_tts, translate_to_vietnamese

_SAMPLE_RATE = 16000
_BYTES_PER_SAMPLE = 2
_CHUNK_MS = 100
_CHUNK_BYTES = int(_SAMPLE_RATE * (_CHUNK_MS / 1000.0)) * _BYTES_PER_SAMPLE

_ASR_WORKER_CODE = r"""
import json, sys, os
from faster_whisper import WhisperModel

model_name = sys.argv[1] if len(sys.argv) > 1 else "base"
cache_dir = sys.argv[2] if len(sys.argv) > 2 else None
model = WhisperModel(model_name, device="cpu", compute_type="int8", download_root=cache_dir)
sys.stdout.write(json.dumps({"ready": True}) + "\n")
sys.stdout.flush()

for line in sys.stdin:
    path = line.strip()
    if not path or path == "__QUIT__":
        break
    try:
        segments, info = model.transcribe(
            path,
            beam_size=1,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        text = " ".join((seg.text or "").strip() for seg in segments).strip()
        lang = getattr(info, "language", "auto") or "auto"
        sys.stdout.write(json.dumps({"ok": True, "text": text, "lang": lang}, ensure_ascii=False) + "\n")
    except Exception as exc:
        sys.stdout.write(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False) + "\n")
    sys.stdout.flush()
"""


def asr_venv_dir() -> Path:
    return data_dir() / "asr-venv"


def asr_model_dir() -> Path:
    d = data_dir() / "whisper-models"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _find_faster_whisper_python() -> Optional[str]:
    venv_py = asr_venv_dir() / "bin" / "python3"
    candidates = [str(venv_py)] if venv_py.is_file() else []
    candidates.append(sys.executable)
    for py in candidates:
        try:
            r = subprocess.run(
                [py, "-c", "import faster_whisper"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=4,
            )
            if r.returncode == 0:
                return py
        except Exception:
            continue
    return None


def check_asr_status() -> Dict[str, Any]:
    """Kiểm tra trạng thái công cụ nghe AI offline trên máy hiện tại."""
    parec = shutil.which("parec")
    pactl = shutil.which("pactl")
    fw_py = _find_faster_whisper_python()
    return {
        "has_audio_capture": bool(parec),
        "has_pactl": bool(pactl),
        "has_whisper": bool(fw_py),
        "whisper_python": fw_py or "",
        "ready": bool(parec and fw_py),
        "venv_path": str(asr_venv_dir()),
    }


def install_offline_asr_async(
    on_progress: Optional[Callable[[str], None]] = None,
    on_done: Optional[Callable[[bool, str], None]] = None,
    model_name: str = "base",
) -> threading.Thread:
    """Cài 1 chạm bộ nghe AI Offline `faster-whisper` (miễn phí, 0 token) vào venv riêng của Pod."""

    def _emit(msg: str) -> None:
        if on_progress:
            try:
                on_progress(msg)
            except Exception:
                pass

    def _finish(ok: bool, msg: str) -> None:
        if on_done:
            try:
                on_done(ok, msg)
            except Exception:
                pass

    def _worker() -> None:
        venv = asr_venv_dir()
        py_bin = venv / "bin" / "python3"
        pip_bin = venv / "bin" / "pip"
        try:
            if not py_bin.is_file():
                _emit("Đang tạo môi trường AI Offline riêng cho Pod…")
                r = subprocess.run(
                    [sys.executable, "-m", "venv", str(venv)],
                    capture_output=True,
                    text=True,
                    timeout=90,
                )
                if r.returncode != 0:
                    _finish(False, f"Không tạo được venv: {(r.stderr or r.stdout).strip()[:200]}")
                    return

            _emit("Đang tải bộ nhận diện giọng nói Offline (faster-whisper, miễn phí 0 token)…")
            r = subprocess.run(
                [str(pip_bin), "install", "--quiet", "--disable-pip-version-check", "faster-whisper"],
                capture_output=True,
                text=True,
                timeout=300,
            )
            if r.returncode != 0:
                _finish(False, f"Lỗi cài faster-whisper: {(r.stderr or r.stdout).strip()[:220]}")
                return

            _emit(f"Đang tải mô hình Whisper '{model_name}' (~145 MB, dùng vĩnh viễn offline)…")
            r = subprocess.run(
                [
                    str(py_bin),
                    "-c",
                    (
                        "from faster_whisper import WhisperModel; "
                        f"WhisperModel({model_name!r}, device='cpu', compute_type='int8', "
                        f"download_root={str(asr_model_dir())!r}); print('OK')"
                    ),
                ],
                capture_output=True,
                text=True,
                timeout=360,
            )
            if r.returncode != 0:
                _finish(False, f"Lỗi tải mô hình Whisper: {(r.stderr or r.stdout).strip()[:220]}")
                return

            _finish(True, "Đã cài xong bộ AI Nghe trực tiếp Offline (0 token)! Sẵn sàng lồng tiếng mọi video.")
        except Exception as exc:
            _finish(False, f"Lỗi cài đặt AI Offline: {exc}")

    t = threading.Thread(target=_worker, name="pod-asr-install", daemon=True)
    t.start()
    return t


def compute_pcm16_rms(pcm_bytes: bytes) -> float:
    """Tính mức năng lượng RMS chuẩn hóa (0.0 -> 1.0) cho luồng PCM 16-bit little-endian."""
    if not pcm_bytes or len(pcm_bytes) < 2:
        return 0.0
    usable = len(pcm_bytes) - (len(pcm_bytes) % 2)
    samples = array.array("h")
    samples.frombytes(pcm_bytes[:usable])
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples:
        return 0.0
    sq = sum(s * s for s in samples)
    return math.sqrt(sq / len(samples)) / 32768.0


class VadSegmenter:
    """Cắt luồng âm thanh 16kHz PCM16 thành từng câu nói tự nhiên bằng năng lượng RMS."""

    def __init__(
        self,
        speech_threshold: float = 0.012,
        min_speech_sec: float = 1.4,
        max_speech_sec: float = 5.8,
        silence_commit_sec: float = 0.65,
    ) -> None:
        self.speech_threshold = speech_threshold
        self.min_speech_sec = min_speech_sec
        self.max_speech_sec = max_speech_sec
        self.silence_commit_sec = silence_commit_sec
        self._buf = bytearray()
        self._in_speech = False
        self._silence_sec = 0.0
        self._speech_sec = 0.0

    def feed(self, pcm_chunk: bytes) -> Optional[bytes]:
        """Nạp 1 khung PCM16; trả về trọn câu PCM16 khi phát hiện ngắt câu hoặc đủ độ dài."""
        if not pcm_chunk:
            return None
        dur = len(pcm_chunk) / float(_SAMPLE_RATE * _BYTES_PER_SAMPLE)
        rms = compute_pcm16_rms(pcm_chunk)

        if rms >= self.speech_threshold:
            self._in_speech = True
            self._silence_sec = 0.0
            self._speech_sec += dur
            self._buf.extend(pcm_chunk)
        elif self._in_speech:
            self._silence_sec += dur
            self._buf.extend(pcm_chunk)
            if self._silence_sec >= self.silence_commit_sec:
                if self._speech_sec >= self.min_speech_sec:
                    out = bytes(self._buf)
                    self.reset()
                    return out
                self.reset()
                return None

        if self._in_speech and (len(self._buf) / float(_SAMPLE_RATE * _BYTES_PER_SAMPLE)) >= self.max_speech_sec:
            out = bytes(self._buf)
            self.reset()
            return out
        return None

    def reset(self) -> None:
        self._buf.clear()
        self._in_speech = False
        self._silence_sec = 0.0
        self._speech_sec = 0.0


def _write_wav(path: str, pcm_bytes: bytes) -> None:
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(_BYTES_PER_SAMPLE)
        wf.setframerate(_SAMPLE_RATE)
        wf.writeframes(pcm_bytes)


def find_capture_args() -> List[str]:
    """Chọn nguồn ghi âm tối ưu của PipeWire/PulseAudio (ưu tiên luồng của WebKitWebProcess)."""
    base = ["parec", "--format=s16le", f"--rate={_SAMPLE_RATE}", "--channels=1"]
    pactl = shutil.which("pactl")
    if not pactl:
        return base

    # Ưu tiên bắt đúng luồng sink-input của WebKitWebProcess (chỉ nghe tab Pod, không lẫn tiếng app khác)
    try:
        r = subprocess.run([pactl, "list", "sink-inputs"], capture_output=True, text=True, timeout=3)
        if r.returncode == 0 and r.stdout:
            cur_id = ""
            for ln in r.stdout.splitlines():
                s = ln.strip()
                if s.startswith("Sink Input #"):
                    cur_id = s.split("#", 1)[1].strip()
                elif cur_id and (
                    "WebKitWebProcess" in s
                    or "pod-browser" in s.lower()
                    or "fone" in s.lower()
                ):
                    return base + [f"--monitor-stream={cur_id}"]
    except Exception:
        pass

    # Fallback: bắt từ default sink monitor
    try:
        r = subprocess.run([pactl, "get-default-sink"], capture_output=True, text=True, timeout=2)
        sink = (r.stdout or "").strip()
        if sink:
            return base + ["-d", f"{sink}.monitor"]
    except Exception:
        pass
    return base


class LiveAudioDubber:
    """Bộ lồng tiếng trực tiếp (Tier 2) nghe âm thanh video -> Whisper Offline -> Dịch -> Giọng Neural VI."""

    def __init__(
        self,
        get_voice: Callable[[], str],
        get_rate: Callable[[], float],
        get_custom_tts_url: Callable[[], str],
        on_audio: Callable[[str, bytes], None],
        on_status: Optional[Callable[[str], None]] = None,
        model_name: str = "base",
    ) -> None:
        self._get_voice = get_voice
        self._get_rate = get_rate
        self._get_custom_tts_url = get_custom_tts_url
        self._on_audio = on_audio
        self._on_status = on_status
        self._model_name = model_name

        self._stop_evt = threading.Event()
        self._pcm_queue: "queue.Queue[bytes]" = queue.Queue(maxsize=4)
        self._parec_proc: Optional[subprocess.Popen] = None
        self._whisper_proc: Optional[subprocess.Popen] = None
        self._threads: List[threading.Thread] = []
        self._started = False

    def _emit_status(self, msg: str) -> None:
        if self._on_status:
            try:
                self._on_status(msg)
            except Exception:
                pass

    def start(self) -> Tuple[bool, str]:
        if self._started:
            return True, "Đang nghe trực tiếp"
        st = check_asr_status()
        if not st["has_audio_capture"]:
            return False, "Thiếu công cụ `parec` (PulseAudio/PipeWire) trên hệ thống."
        if not st["has_whisper"]:
            return False, "Chưa cài bộ nghe AI Offline (bấm nút Cài 1 chạm miễn phí trong menu Lồng tiếng)."

        self._stop_evt.clear()
        self._started = True
        whisper_py = st["whisper_python"]

        t_cap = threading.Thread(target=self._capture_loop, name="pod-live-cap", daemon=True)
        t_asr = threading.Thread(target=self._transcribe_loop, args=(whisper_py,), name="pod-live-asr", daemon=True)
        self._threads = [t_cap, t_asr]
        t_cap.start()
        t_asr.start()
        return True, "Đang khởi động AI Nghe trực tiếp (Offline · 0 token)…"

    def stop(self) -> None:
        self._stop_evt.set()
        self._started = False
        for proc in (self._parec_proc, self._whisper_proc):
            if proc is not None:
                try:
                    proc.terminate()
                except Exception:
                    pass
                try:
                    proc.wait(timeout=1.0)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
        self._parec_proc = None
        self._whisper_proc = None
        try:
            while not self._pcm_queue.empty():
                self._pcm_queue.get_nowait()
        except Exception:
            pass

    def _capture_loop(self) -> None:
        cmd = find_capture_args()
        vad = VadSegmenter()
        try:
            self._parec_proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            stdout = self._parec_proc.stdout
            if stdout is None:
                return
            while not self._stop_evt.is_set():
                chunk = stdout.read(_CHUNK_BYTES)
                if not chunk:
                    break
                segment = vad.feed(chunk)
                if segment:
                    if self._pcm_queue.full():
                        try:
                            self._pcm_queue.get_nowait()
                        except queue.Empty:
                            pass
                    try:
                        self._pcm_queue.put_nowait(segment)
                    except queue.Full:
                        pass
        except Exception as exc:
            self._emit_status(f"Lỗi thu âm tab: {exc}")

    def _transcribe_loop(self, whisper_py: str) -> None:
        self._emit_status("Đang nạp mô hình AI Offline (0 token)…")
        try:
            self._whisper_proc = subprocess.Popen(
                [whisper_py, "-u", "-c", _ASR_WORKER_CODE, self._model_name, str(asr_model_dir())],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
            assert self._whisper_proc.stdout is not None and self._whisper_proc.stdin is not None
            ready_line = self._whisper_proc.stdout.readline()
            if not ready_line:
                self._emit_status("Không khởi động được worker Whisper Offline.")
                return
            self._emit_status("AI Nghe trực tiếp (Offline · 0 token) đang hoạt động")

            with tempfile.TemporaryDirectory(prefix="pod-asr-") as tmpdir:
                wav_path = os.path.join(tmpdir, "seg.wav")
                last_spoken = ""
                while not self._stop_evt.is_set():
                    try:
                        pcm = self._pcm_queue.get(timeout=0.4)
                    except queue.Empty:
                        continue
                    if self._stop_evt.is_set():
                        break
                    _write_wav(wav_path, pcm)
                    self._whisper_proc.stdin.write(wav_path + "\n")
                    self._whisper_proc.stdin.flush()
                    resp_line = self._whisper_proc.stdout.readline()
                    if not resp_line:
                        break
                    try:
                        resp = json.loads(resp_line)
                    except json.JSONDecodeError:
                        continue
                    if not resp.get("ok"):
                        continue
                    raw_text = clean_caption_text(resp.get("text", ""))
                    if not raw_text or len(raw_text) < 3 or raw_text == last_spoken:
                        continue
                    last_spoken = raw_text

                    lang = resp.get("lang", "auto")
                    vi_text = translate_to_vietnamese(raw_text, src_lang=lang)
                    if not vi_text or self._stop_evt.is_set():
                        continue
                    try:
                        mp3_bytes, _prov = synthesize_vietnamese_tts(
                            vi_text,
                            voice=self._get_voice() or DEFAULT_DUB_VOICE,
                            rate=self._get_rate(),
                            custom_tts_url=self._get_custom_tts_url(),
                        )
                        if mp3_bytes and not self._stop_evt.is_set():
                            self._on_audio(vi_text, mp3_bytes)
                    except Exception:
                        continue
        except Exception as exc:
            if not self._stop_evt.is_set():
                self._emit_status(f"Lỗi AI Nghe trực tiếp: {exc}")

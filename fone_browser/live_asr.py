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
from typing import Any, Callable, Dict, List, Optional, Tuple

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
    raw = line.strip()
    if not raw or raw == "__QUIT__":
        break
    try:
        req = json.loads(raw) if raw.startswith("{") else {"path": raw, "prompt": ""}
        path = req.get("path", "")
        prompt = (req.get("prompt") or "")[-220:]
        segments, info = model.transcribe(
            path,
            beam_size=2,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 420},
            condition_on_previous_text=False,
            no_speech_threshold=0.58,
            initial_prompt=prompt or None,
        )
        text = " ".join((seg.text or "").strip() for seg in segments).strip()
        lang = getattr(info, "language", "auto") or "auto"
        sys.stdout.write(json.dumps({"ok": True, "text": text, "lang": lang}, ensure_ascii=False) + "\n")
    except Exception as exc:
        sys.stdout.write(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False) + "\n")
    sys.stdout.flush()
"""

_HALLUCINATION_PHRASES = {
    "thank you.", "thank you", "thank you for watching.", "thank you for watching",
    "thanks for watching.", "thanks for watching", "subscribe", "bye.", "bye",
    "you", "mbc", "...", "cảm ơn các bạn đã xem.", "hẹn gặp lại các bạn.",
}


def asr_venv_dir() -> Path:
    return data_dir() / "asr-venv"


def asr_packages_dir() -> Path:
    d = data_dir() / "asr-packages"
    d.mkdir(parents=True, exist_ok=True)
    return d


def asr_model_dir() -> Path:
    d = data_dir() / "whisper-models"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _env_with_pythonpath(extra_path: str) -> Dict[str, str]:
    env = os.environ.copy()
    if extra_path:
        prev = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{extra_path}:{prev}" if prev else extra_path
    return env


def _find_faster_whisper_runtime() -> Tuple[Optional[str], str]:
    """Trả về `(python_exe, extra_pythonpath)` nếu faster-whisper đã sẵn sàng."""
    pkg_dir = asr_packages_dir()
    venv_py = asr_venv_dir() / "bin" / "python3"
    candidates: List[Tuple[str, str]] = []
    if pkg_dir.is_dir() and any(pkg_dir.iterdir()):
        candidates.append((sys.executable, str(pkg_dir)))
    if venv_py.is_file():
        candidates.append((str(venv_py), ""))
    candidates.append((sys.executable, ""))

    for py, extra in candidates:
        try:
            r = subprocess.run(
                [py, "-c", "import faster_whisper"],
                env=_env_with_pythonpath(extra),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
            )
            if r.returncode == 0:
                return py, extra
        except Exception:
            continue
    return None, ""


def check_asr_status() -> Dict[str, Any]:
    """Kiểm tra trạng thái công cụ nghe AI offline trên máy hiện tại."""
    parec = shutil.which("parec")
    pactl = shutil.which("pactl")
    fw_py, fw_pp = _find_faster_whisper_runtime()
    return {
        "has_audio_capture": bool(parec),
        "has_pactl": bool(pactl),
        "has_whisper": bool(fw_py),
        "whisper_python": fw_py or "",
        "whisper_pythonpath": fw_pp,
        "ready": bool(parec and fw_py),
        "venv_path": str(asr_packages_dir()),
    }


def _find_pip_cmd() -> Optional[List[str]]:
    """Tìm lệnh pip khả dụng trên hệ thống (không cần python3-venv/ensurepip)."""
    try:
        r = subprocess.run(
            [sys.executable, "-m", "pip", "--version"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=4,
        )
        if r.returncode == 0:
            return [sys.executable, "-m", "pip"]
    except Exception:
        pass
    for exe in ("pip3", "pip"):
        found = shutil.which(exe)
        if found:
            return [found]
    return None


def install_offline_asr_async(
    on_progress: Optional[Callable[[str], None]] = None,
    on_done: Optional[Callable[[bool, str], None]] = None,
    model_name: str = "base",
) -> threading.Thread:
    """Cài 1 chạm bộ nghe AI Offline `faster-whisper` (miễn phí, 0 token) vào thư mục riêng của Pod.

    Ưu tiên `pip install --target ~/.local/share/fone/asr-packages` để hoạt động trên mọi máy
    Ubuntu / Linux Mint kể cả khi chưa cài gói `python3-venv` (`ensurepip`).
    """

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
        pkg_dir = asr_packages_dir()
        venv = asr_venv_dir()
        try:
            # Dọn thư mục asr-venv lỗi cũ (tạo dở do thiếu ensurepip) nếu có
            if venv.is_dir() and not (venv / "bin" / "pip").is_file():
                shutil.rmtree(venv, ignore_errors=True)

            pip_cmd = _find_pip_cmd()
            run_py = sys.executable
            run_pp = str(pkg_dir)

            if pip_cmd is not None:
                _emit("Đang tải bộ nhận diện giọng nói Offline (faster-whisper · 0 token)…")
                r = subprocess.run(
                    pip_cmd + [
                        "install",
                        "--upgrade",
                        "--quiet",
                        "--disable-pip-version-check",
                        "--target",
                        str(pkg_dir),
                        "faster-whisper",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=360,
                )
                if r.returncode != 0:
                    _finish(False, f"Lỗi cài faster-whisper: {(r.stderr or r.stdout).strip()[:240]}")
                    return
            else:
                # Máy chưa có sẵn pip3 -> thử venv (nếu có ensurepip)
                _emit("Đang tạo môi trường AI Offline riêng cho Pod…")
                r = subprocess.run(
                    [sys.executable, "-m", "venv", str(venv)],
                    capture_output=True,
                    text=True,
                    timeout=90,
                )
                pip_bin = venv / "bin" / "pip"
                if r.returncode != 0 or not pip_bin.is_file():
                    shutil.rmtree(venv, ignore_errors=True)
                    _finish(False, "Máy thiếu `python3-pip` và `python3-venv`. Hãy chạy: sudo apt install python3-pip rồi thử lại.")
                    return
                run_py = str(venv / "bin" / "python3")
                run_pp = ""
                _emit("Đang tải bộ nhận diện giọng nói Offline (faster-whisper · 0 token)…")
                r = subprocess.run(
                    [str(pip_bin), "install", "--quiet", "--disable-pip-version-check", "faster-whisper"],
                    capture_output=True,
                    text=True,
                    timeout=360,
                )
                if r.returncode != 0:
                    _finish(False, f"Lỗi cài faster-whisper: {(r.stderr or r.stdout).strip()[:240]}")
                    return

            _emit(f"Đang tải mô hình Whisper '{model_name}' (~145 MB, dùng vĩnh viễn offline)…")
            r = subprocess.run(
                [
                    run_py,
                    "-c",
                    (
                        "from faster_whisper import WhisperModel; "
                        f"WhisperModel({model_name!r}, device='cpu', compute_type='int8', "
                        f"download_root={str(asr_model_dir())!r}); print('OK')"
                    ),
                ],
                env=_env_with_pythonpath(run_pp),
                capture_output=True,
                text=True,
                timeout=360,
            )
            if r.returncode != 0:
                _finish(False, f"Lỗi tải mô hình Whisper: {(r.stderr or r.stdout).strip()[:240]}")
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


def normalize_pcm16_agc(pcm_bytes: bytes, target_rms: float = 0.095, max_gain: float = 6.0) -> bytes:
    """Khuếch đại tự động (AGC) để Whisper nghe rõ hội thoại ngay cả khi video đang bị hạ âm nền xuống 18-25%."""
    if not pcm_bytes or len(pcm_bytes) < 2:
        return pcm_bytes
    rms = compute_pcm16_rms(pcm_bytes)
    if rms < 0.002 or rms >= target_rms:
        return pcm_bytes
    gain = min(max_gain, target_rms / rms)
    usable = len(pcm_bytes) - (len(pcm_bytes) % 2)
    samples = array.array("h")
    samples.frombytes(pcm_bytes[:usable])
    if sys.byteorder != "little":
        samples.byteswap()
    for i in range(len(samples)):
        v = int(samples[i] * gain)
        if v > 32767:
            v = 32767
        elif v < -32768:
            v = -32768
        samples[i] = v
    if sys.byteorder != "little":
        samples.byteswap()
    return samples.tobytes()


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


def find_capture_args() -> Tuple[List[str], bool]:
    """Chọn nguồn ghi âm tối ưu của PipeWire/PulseAudio.

    Trả về `(cmd_args, isolated_webkit_stream)`.
    Khi `isolated_webkit_stream == True`, `parec` chỉ nghe đúng luồng của `WebKitWebProcess`
    nên phát giọng tiếng Việt ở tiến trình ngoài sẽ KHÔNG BAO GIỜ bị vọng (echo) ngược vào Whisper!
    """
    base = ["parec", "--format=s16le", f"--rate={_SAMPLE_RATE}", "--channels=1"]
    pactl = shutil.which("pactl")
    if not pactl:
        return base, False

    # Ưu tiên bắt đúng luồng sink-input của WebKitWebProcess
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
                    return base + [f"--monitor-stream={cur_id}"], True
    except Exception:
        pass

    # Fallback: bắt từ default sink monitor
    try:
        r = subprocess.run([pactl, "get-default-sink"], capture_output=True, text=True, timeout=2)
        sink = (r.stdout or "").strip()
        if sink:
            return base + ["-d", f"{sink}.monitor"], False
    except Exception:
        pass
    return base, False


def _find_external_mp3_player() -> Optional[List[str]]:
    """Tìm trình phát MP3 gốc chạy ngoài WebKit để tránh hoàn toàn vòng lặp vọng âm thanh."""
    ffplay = shutil.which("ffplay")
    if ffplay:
        return [ffplay, "-nodisp", "-autoexit", "-loglevel", "quiet"]
    gst = shutil.which("gst-play-1.0")
    if gst:
        return [gst, "--quiet", "--no-interactive"]
    mpg123 = shutil.which("mpg123")
    if mpg123:
        return [mpg123, "-q"]
    return None


class LiveAudioDubber:
    """Bộ lồng tiếng trực tiếp (Tier 2) nghe âm thanh video -> AGC -> Whisper Offline (kèm ngữ cảnh) -> Dịch -> Giọng Neural VI."""

    def __init__(
        self,
        get_voice: Callable[[], str],
        get_rate: Callable[[], float],
        get_custom_tts_url: Callable[[], str],
        on_audio: Callable[[str, bytes], None],
        on_status: Optional[Callable[[str], None]] = None,
        on_external_speaking: Optional[Callable[[bool, str], None]] = None,
        get_context_hint: Optional[Callable[[], str]] = None,
        model_name: str = "base",
    ) -> None:
        self._get_voice = get_voice
        self._get_rate = get_rate
        self._get_custom_tts_url = get_custom_tts_url
        self._on_audio = on_audio
        self._on_status = on_status
        self._on_external_speaking = on_external_speaking
        self._get_context_hint = get_context_hint
        self._model_name = model_name

        self._stop_evt = threading.Event()
        self._speaking_evt = threading.Event()
        self._isolated_stream = False
        self._pcm_queue: "queue.Queue[bytes]" = queue.Queue(maxsize=4)
        self._play_queue: "queue.Queue[Tuple[str, bytes]]" = queue.Queue(maxsize=4)
        self._parec_proc: Optional[subprocess.Popen] = None
        self._whisper_proc: Optional[subprocess.Popen] = None
        self._player_proc: Optional[subprocess.Popen] = None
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
        self._speaking_evt.clear()
        self._started = True
        whisper_py = st["whisper_python"]
        whisper_pp = st.get("whisper_pythonpath", "")

        t_cap = threading.Thread(target=self._capture_loop, name="pod-live-cap", daemon=True)
        t_asr = threading.Thread(target=self._transcribe_loop, args=(whisper_py, whisper_pp), name="pod-live-asr", daemon=True)
        t_play = threading.Thread(target=self._playback_loop, name="pod-live-play", daemon=True)
        self._threads = [t_cap, t_asr, t_play]
        t_cap.start()
        t_asr.start()
        t_play.start()
        return True, "Đang khởi động AI Nghe trực tiếp (Offline · 0 token)…"

    def stop(self) -> None:
        self._stop_evt.set()
        self._speaking_evt.clear()
        self._started = False
        for proc in (self._parec_proc, self._whisper_proc, self._player_proc):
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
        self._player_proc = None
        for q in (self._pcm_queue, self._play_queue):
            try:
                while not q.empty():
                    q.get_nowait()
            except Exception:
                pass
        if self._on_external_speaking:
            try:
                self._on_external_speaking(False, "")
            except Exception:
                pass

    def _capture_loop(self) -> None:
        cmd, isolated = find_capture_args()
        self._isolated_stream = isolated
        # Hạ ngưỡng nhẹ xuống 0.0065 để vẫn bắt rõ tiếng video ngay cả khi đang hạ âm nền 18–25%
        vad = VadSegmenter(speech_threshold=0.0065, min_speech_sec=1.3, max_speech_sec=5.5, silence_commit_sec=0.58)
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
                # Nếu đang bắt từ default_sink.monitor (không tách riêng WebKit) -> bỏ qua khung khi giọng Việt đang đọc để chống vọng 100%!
                if not self._isolated_stream and self._speaking_evt.is_set():
                    vad.reset()
                    continue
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

    def _playback_loop(self) -> None:
        """Phát giọng đọc tiếng Việt bằng trình phát độc lập ngoài WebKit (chống vọng 100% vào micro tab)."""
        ext_player = _find_external_mp3_player()
        with tempfile.TemporaryDirectory(prefix="pod-play-") as tmpdir:
            mp3_path = os.path.join(tmpdir, "tts.mp3")
            while not self._stop_evt.is_set():
                try:
                    vi_text, mp3_bytes = self._play_queue.get(timeout=0.4)
                except queue.Empty:
                    continue
                if self._stop_evt.is_set() or not mp3_bytes:
                    continue
                if ext_player is None or self._on_external_speaking is None:
                    # Dự phòng phát trong JS nếu máy không có ffplay/gst-play
                    self._on_audio(vi_text, mp3_bytes)
                    continue
                try:
                    with open(mp3_path, "wb") as f:
                        f.write(mp3_bytes)
                    self._speaking_evt.set()
                    self._on_external_speaking(True, vi_text)
                    env = os.environ.copy()
                    env["PULSE_PROP"] = "application.name=pod-dub-tts"
                    self._player_proc = subprocess.Popen(
                        ext_player + [mp3_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        env=env,
                    )
                    self._player_proc.wait()
                except Exception:
                    pass
                finally:
                    self._player_proc = None
                    self._speaking_evt.clear()
                    if self._play_queue.empty():
                        try:
                            self._on_external_speaking(False, "")
                        except Exception:
                            pass

    def _transcribe_loop(self, whisper_py: str, whisper_pp: str = "") -> None:
        self._emit_status("Đang nạp mô hình AI Offline (0 token)…")
        try:
            self._whisper_proc = subprocess.Popen(
                [whisper_py, "-u", "-c", _ASR_WORKER_CODE, self._model_name, str(asr_model_dir())],
                env=_env_with_pythonpath(whisper_pp),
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
            self._emit_status("AI Nghe trực tiếp (Offline · chống vọng · 0 token) đang hoạt động")

            with tempfile.TemporaryDirectory(prefix="pod-asr-") as tmpdir:
                wav_path = os.path.join(tmpdir, "seg.wav")
                last_spoken = ""
                recent_context: List[str] = []
                while not self._stop_evt.is_set():
                    try:
                        pcm = self._pcm_queue.get(timeout=0.4)
                    except queue.Empty:
                        continue
                    if self._stop_evt.is_set():
                        break
                    # Chuẩn hóa AGC để Whisper nghe rõ kể cả khi video bị hạ âm nền
                    norm_pcm = normalize_pcm16_agc(pcm)
                    _write_wav(wav_path, norm_pcm)

                    title_hint = ""
                    if self._get_context_hint:
                        try:
                            title_hint = (self._get_context_hint() or "").strip()
                        except Exception:
                            title_hint = ""
                    prompt = " ".join(([title_hint] if title_hint else []) + recent_context[-2:]).strip()
                    self._whisper_proc.stdin.write(json.dumps({"path": wav_path, "prompt": prompt}, ensure_ascii=False) + "\n")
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
                    if raw_text.lower().strip() in _HALLUCINATION_PHRASES:
                        continue
                    last_spoken = raw_text
                    recent_context.append(raw_text)
                    recent_context = recent_context[-3:]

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
                            if self._play_queue.full():
                                try:
                                    self._play_queue.get_nowait()
                                except queue.Empty:
                                    pass
                            self._play_queue.put_nowait((vi_text, mp3_bytes))
                    except Exception:
                        continue
        except Exception as exc:
            if not self._stop_evt.is_set():
                self._emit_status(f"Lỗi AI Nghe trực tiếp: {exc}")

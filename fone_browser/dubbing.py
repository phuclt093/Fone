"""Lõi lồng tiếng tiếng Việt miễn phí (0 token / 0 API key) cho Pod Browser.

Bao gồm:
1. Edge Neural TTS v2 thuần Python stdlib (không phụ thuộc pip):
   - Giọng vi-VN-HoaiMyNeural (Nữ · Truyền cảm)
   - Giọng vi-VN-NamMinhNeural (Nam · Trầm ấm)
   - Hỗ trợ tự chỉnh lệch đồng hồ (clock skew) + fallback Google Translate TTS
     + tùy chọn trỏ về server TTS cục bộ chuẩn OpenAI (vd: VieNeu-TTS).
2. Bộ dịch tiếng Việt miễn phí (Google Translate gtx endpoint) có gộp batch & LRU cache,
   tự nhận diện văn bản đã là tiếng Việt để bỏ qua bước dịch (0 độ trễ).
3. Bộ tách & gộp phụ đề thông minh (YouTube JSON3, WebVTT/SRT, cue list) thành câu hoàn chỉnh
   có dấu câu tự nhiên để giọng đọc có ngữ điệu truyền cảm, không bị ngắt cụt.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import secrets
import socket
import ssl
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import OrderedDict
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape as xml_escape

from .config import cache_dir

# ---------------------------------------------------------------------------
# Danh sách giọng đọc tiếng Việt
# ---------------------------------------------------------------------------

DUB_VOICES: List[Tuple[str, str]] = [
    ("vi-VN-HoaiMyNeural", "Hoài My (Nữ · Truyền cảm)"),
    ("vi-VN-NamMinhNeural", "Nam Minh (Nam · Trầm ấm)"),
]

DEFAULT_DUB_VOICE = "vi-VN-HoaiMyNeural"

# ---------------------------------------------------------------------------
# Hằng số Microsoft Edge Neural TTS v2 (Sec-MS-GEC v2)
# ---------------------------------------------------------------------------

_EDGE_HOST = "speech.platform.bing.com"
_EDGE_PATH = "/consumer/speech/synthesize/readaloud/edge/v1"
_TRUSTED_CLIENT_TOKEN = "6A5AA1D4EAFF4E9FB37E23D68491D6F4"
_SEC_MS_GEC_VERSION = "2-143.0.3650.75"
_WIN_EPOCH = 11644473600
_U32 = 0xFFFFFFFF

_SHA256_INITIAL = (
    0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
    0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
)
_SHA256_STATE = (
    0xFD9FBEA2, 0x91243CE7, 0xBE499094, 0xCD2E1E0A,
    0x6C006F49, 0x04BD35AB, 0xFEB0A7E4, 0x03EFFBD2,
)
_SHA256_SCHEDULE = (
    0xEB24BF9E, 0x1558691F, 0xA0C09EE2, 0x0CFA32BA,
    0xA622EE8C, 0xD1DD9491, 0xC0DD25A0, 0xF9E70AB6,
    0xF0C31573, 0x7058CE4E, 0x7188E606, 0x00E5AB33,
    0xD258B060, 0x72766564,
)
_SHA256_K = (
    0x428A2F98, 0x71374491, 0xB5C0FBCF, 0xE9B5DBA5,
    0x3956C25B, 0x59F111F1, 0x923F82A4, 0xAB1C5ED5,
    0xD807AA98, 0x12835B01, 0x243185BE, 0x550C7DC3,
    0x72BE5D74, 0x80DEB1FE, 0x9BDC06A7, 0xC19BF174,
    0xE49B69C1, 0xEFBE4786, 0x0FC19DC6, 0x240CA1CC,
    0x2DE92C6F, 0x4A7484AA, 0x5CB0A9DC, 0x76F988DA,
    0x983E5152, 0xA831C66D, 0xB00327C8, 0xBF597FC7,
    0xC6E00BF3, 0xD5A79147, 0x06CA6351, 0x14292967,
    0x27B70A85, 0x2E1B2138, 0x4D2C6DFC, 0x53380D13,
    0x650A7354, 0x766A0ABB, 0x81C2C92E, 0x92722C85,
    0xA2BFE8A1, 0xA81A664B, 0xC24B8B70, 0xC76C51A3,
    0xD192E819, 0xD6990624, 0xF40E3585, 0x106AA070,
    0x19A4C116, 0x1E376C08, 0x2748774C, 0x34B0BCB5,
    0x391C0CB3, 0x4ED8AA4A, 0x5B9CCA4F, 0x682E6FF3,
    0x748F82EE, 0x78A5636F, 0x84C87814, 0x8CC70208,
    0x90BEFFFA, 0xA4506CEB, 0xBEF9A3F7, 0xC67178F2,
)
_SHA256_ADJ = 0xC9DC06A7
_SHA256_BLOCK_K = (*_SHA256_K[:14], _SHA256_ADJ, *_SHA256_K[15:])
_CS64_COEFF = (
    (0xE82E91B1, 0xB32700D0), (0x44DE24C6, 0x88DFF51D),
    (0x3BEB65BC, 0x29514038), (0xC89C5933, 0xB328CBDF),
    (0x8D1EC211, 0xD405B4D5), (0x314EF5D5, 0x26E55F3C),
    (0xE92491B1, 0x607801C6), (0xF0A5B9D5, 0x82B2C1FB),
    (0x06064CF3, 0xFA51A3DA), (0xDA79FA60, 0x207CC464),
    (0xBED20560, 0x3C3C74F3), (0x89F9C9F8, 0xD2D14B61),
    (0x35FA38C6, 0xBB04A2C1), (0xCB49E3C6, 0xC5626167),
)

_clock_skew_lock = threading.Lock()
_clock_skew_seconds = 0.0

_MEM_TTS_LOCK = threading.Lock()
_MEM_TTS_CACHE: "OrderedDict[str, bytes]" = OrderedDict()
_MEM_TTS_MAX = 128

_TRANSLATE_LOCK = threading.Lock()
_TRANSLATE_CACHE: "OrderedDict[str, str]" = OrderedDict()
_TRANSLATE_MAX = 512


def _rol16(value: int) -> int:
    value &= _U32
    return ((value << 16) | (value >> 16)) & _U32


def _sigma0(value: int) -> int:
    return ((value >> 7) ^ (value << 25) ^ (value >> 18) ^ (value << 14) ^ (value >> 3)) & _U32


def _sigma1(value: int) -> int:
    return ((value >> 17) ^ (value << 15) ^ (value >> 19) ^ (value << 13) ^ (value >> 10)) & _U32


def _sha256_rounds(state: Tuple[int, ...], words: List[int], first_round: int = 0) -> Tuple[int, ...]:
    a, b, c, d, e, f, g, h = state
    ks = _SHA256_BLOCK_K if first_round == 14 else _SHA256_K
    for i in range(first_round, 64):
        rot_e = e * 0x100000001
        rot_a = a * 0x100000001
        t1 = h + ((rot_e >> 6) ^ (rot_e >> 11) ^ (rot_e >> 25)) + (g ^ (e & (f ^ g))) + ks[i] + words[i]
        t2 = ((rot_a >> 2) ^ (rot_a >> 13) ^ (rot_a >> 22)) + ((a & b) | (c & (a | b)))
        a, b, c, d, e, f, g, h = (t1 + t2) & _U32, a, b, c, (d + t1) & _U32, e, f, g
    return a, b, c, d, e, f, g, h


def _expand_schedule(words: List[int], first_word: int = 16) -> None:
    for i in range(first_word, 64):
        words.append((_sigma1(words[i - 2]) + words[i - 7] + _sigma0(words[i - 15]) + words[i - 16]) & _U32)


def _edge_sha256_digest(data: bytes) -> bytes:
    if len(data) < 7:
        raise ValueError("Token salt too short")
    words = [0] * 14 + [int.from_bytes(data[:3], "big"), int.from_bytes(data[3:7], "big")]
    for i in range(16, 30):
        v = _SHA256_SCHEDULE[i - 16]
        if i - 2 >= 14:
            v += (_sigma1(words[i - 2]) ^ 0x000B92C0) if i == 16 else _sigma1(words[i - 2])
        if i - 7 >= 14:
            v += words[i - 7]
        if i - 15 >= 14:
            v += (_sigma0(words[i - 15]) ^ 0x059C0B80) if i == 29 else _sigma0(words[i - 15])
        words.append(v & _U32)
    words.append(
        (_sigma1(words[28]) + words[23] + _sigma0(words[15]) + words[14] + _SHA256_ADJ - _SHA256_K[14]) & _U32
    )
    _expand_schedule(words, 31)
    working = _sha256_rounds(_SHA256_STATE, words, 14)
    state = tuple((x + y) & _U32 for x, y in zip(_SHA256_INITIAL, working))

    length = 57 + len(data)
    padded = data[7:] + b"\x80" + b"\x00" * ((55 - length) % 64) + struct.pack(">Q", length * 8)
    for offset in range(0, len(padded), 64):
        bw = list(struct.unpack(">16I", padded[offset:offset + 64]))
        _expand_schedule(bw)
        wk = _sha256_rounds(state, bw)
        state = tuple((x + y) & _U32 for x, y in zip(state, wk))
    return struct.pack(">8I", *state)


def _edge_cs64_digest(data: bytes, digest: bytes) -> Tuple[int, int]:
    ka, kb = struct.unpack_from("<II", digest)
    ka |= 1
    kb |= 1
    fac = ((ka * 0x82893933) & _U32, (kb * 0x82893933) & _U32)
    terms = [(c * fac[i % 2]) & _U32 for i, (c, _) in enumerate(_CS64_COEFF)]
    offs = [o for _, o in _CS64_COEFF]

    raw = b"\x00" + data
    pad = raw + b"\x00" * ((-len(raw)) % 4)
    wlist = list(struct.unpack(f"<{len(pad) // 4}I", pad))
    if len(wlist) % 2:
        wlist.append(0)

    for i, wd in enumerate(wlist):
        t = wd * (ka if i % 2 == 0 else kb)
        o = _rol16(wd) * (0xEF0569FB if i % 2 == 0 else 0xC31713DB)
        if i == 0:
            t += 0xF2F90B1A * fac[0]
            o += 0x0B1A0000
        terms.append(t & _U32)
        offs.append(o & _U32)

    sa = sl = st = acc = 0
    for i in range(0, len(terms), 2):
        x, y = terms[i], terms[i + 1]
        t = _rol16((offs[i] + x) & _U32)
        q = (t * 0x76F50F34) & _U32
        sa = (sa + ((_rol16(q) * 0xC3EFEA97 + q) & _U32)) & _U32
        t = _rol16((offs[i + 1] + y) & _U32)
        q = (t * 0x1881CE3C) & _U32
        sl = (_rol16(q) * 0x35BD1EC9 + q) & _U32
        sa = (sa + sl) & _U32

        st = (st * ka + x) & _U32
        for m in (0xCF98B111, 0x87085B9F, 0x12CEB96D, 0x257E1D83):
            st = (_rol16(st) * m) & _U32
        acc = (acc + st) & _U32

        t = (st * kb + y) & _U32
        for m in (0xA27416F5, 0xD38396FF, 0x7C932B89):
            t = (_rol16(t) * m) & _U32
        st = (_rol16(t) * 0xBFA49F69) & _U32
        acc = (acc + st) & _U32
    return sl ^ st, sa ^ acc


def generate_sec_ms_gec_v2(unix_timestamp: Optional[float] = None) -> str:
    """Sinh mã Sec-MS-GEC v2 cho Microsoft Edge Neural TTS (không cần thư viện ngoài)."""
    if unix_timestamp is None:
        with _clock_skew_lock:
            ticks = time.time() + _clock_skew_seconds
    else:
        ticks = float(unix_timestamp)
    ticks += _WIN_EPOCH
    ticks -= ticks % 300
    ticks *= 1e7
    raw = f"{ticks:.0f}{_TRUSTED_CLIENT_TOKEN}".encode("ascii")
    dig = _edge_sha256_digest(raw)
    cs = struct.pack("<II", *_edge_cs64_digest(raw, dig)).hex().upper()
    return f"{cs}-{dig.hex().upper()}"


def _ws_send_text(sock: ssl.SSLSocket, payload: str) -> None:
    data = payload.encode("utf-8")
    mask = secrets.token_bytes(4)
    hdr = bytearray([0x81])
    n = len(data)
    if n < 126:
        hdr.append(0x80 | n)
    elif n < 65536:
        hdr.append(0x80 | 126)
        hdr.extend(struct.pack("!H", n))
    else:
        hdr.append(0x80 | 127)
        hdr.extend(struct.pack("!Q", n))
    hdr.extend(mask)
    masked = bytes(data[i] ^ mask[i & 3] for i in range(n))
    sock.sendall(bytes(hdr) + masked)


def _recv_exact(sock: ssl.SSLSocket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise EOFError("WebSocket closed prematurely")
        buf.extend(chunk)
    return bytes(buf)


def _ws_recv_frame(sock: ssl.SSLSocket) -> Tuple[int, bytes]:
    b1, b2 = _recv_exact(sock, 2)
    opcode = b1 & 0x0F
    masked = bool(b2 & 0x80)
    length = b2 & 0x7F
    if length == 126:
        length = struct.unpack("!H", _recv_exact(sock, 2))[0]
    elif length == 127:
        length = struct.unpack("!Q", _recv_exact(sock, 8))[0]
    mask = _recv_exact(sock, 4) if masked else b""
    payload = _recv_exact(sock, length) if length else b""
    if masked and payload:
        payload = bytes(payload[i] ^ mask[i & 3] for i in range(len(payload)))
    return opcode, payload


def _format_rate_pct(rate: float) -> str:
    pct = int(round((max(0.6, min(1.8, float(rate))) - 1.0) * 100.0))
    return f"+{pct}%" if pct >= 0 else f"{pct}%"


def _synthesize_edge_neural(
    text: str,
    voice: str = DEFAULT_DUB_VOICE,
    rate: float = 1.0,
    pitch: str = "+0Hz",
    timeout: float = 8.0,
    _retried_skew: bool = False,
) -> bytes:
    """Tổng hợp giọng nói Neural tiếng Việt từ Microsoft Edge TTS (tái sử dụng kết nối WebSocket ấm)."""
    return _EDGE_POOL.synthesize(
        text=text,
        voice=voice,
        rate=rate,
        pitch=pitch,
        timeout=timeout,
        _retried_skew=_retried_skew,
    )


class _EdgeTtsPool:
    """Tổng hợp Edge Neural TTS siêu nhanh (socket mới cho mỗi turn tránh treo 4.5s khi tái sử dụng + Circuit Breaker)."""

    def __init__(self) -> None:
        self._state_lock = threading.Lock()
        self._consecutive_fails = 0
        self._cooldown_until = 0.0

    def _connect(self, timeout: float, _retried_skew: bool) -> ssl.SSLSocket:
        global _clock_skew_seconds
        gec = generate_sec_ms_gec_v2()
        cid = uuid.uuid4().hex
        muid = secrets.token_hex(16).upper()
        path = (
            f"{_EDGE_PATH}?TrustedClientToken={_TRUSTED_CLIENT_TOKEN}"
            f"&ConnectionId={cid}&Sec-MS-GEC={gec}&Sec-MS-GEC-Version={_SEC_MS_GEC_VERSION}"
        )
        ws_key = base64.b64encode(secrets.token_bytes(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {_EDGE_HOST}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {ws_key}\r\n"
            "Sec-WebSocket-Version: 13\r\n"
            "Origin: chrome-extension://jdiccldimpdaibmpdkjnbmckianbfold\r\n"
            "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0\r\n"
            f"Cookie: muid={muid};\r\n"
            "Pragma: no-cache\r\n"
            "Cache-Control: no-cache\r\n\r\n"
        ).encode("ascii")

        ctx = ssl.create_default_context()
        raw_sock = socket.create_connection((_EDGE_HOST, 443), timeout=timeout)
        sock = ctx.wrap_socket(raw_sock, server_hostname=_EDGE_HOST)
        sock.settimeout(timeout)
        sock.sendall(req)
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = sock.recv(4096)
            if not chunk:
                break
            resp += chunk
            if len(resp) > 16384:
                break
        header_block = resp.split(b"\r\n\r\n", 1)[0].decode("latin1", errors="replace")
        status_line = header_block.split("\r\n", 1)[0]
        if "101" not in status_line:
            sock.close()
            if "403" in status_line and not _retried_skew:
                for ln in header_block.split("\r\n")[1:]:
                    if ln.lower().startswith("date:"):
                        try:
                            srv_dt = parsedate_to_datetime(ln.split(":", 1)[1].strip())
                            with _clock_skew_lock:
                                _clock_skew_seconds = srv_dt.timestamp() - time.time()
                        except Exception:
                            pass
                        break
                return self._connect(timeout, True)
            raise RuntimeError(f"Edge TTS handshake failed: {status_line}")

        ts = time.strftime("%a %b %d %Y %H:%M:%S GMT+0000 (Coordinated Universal Time)", time.gmtime())
        cfg_msg = (
            f"X-Timestamp:{ts}\r\n"
            "Content-Type:application/json; charset=utf-8\r\n"
            "Path:speech.config\r\n\r\n"
            '{"context":{"synthesis":{"audio":{"metadataoptions":'
            '{"sentenceBoundaryEnabled":"true","wordBoundaryEnabled":"false"},'
            '"outputFormat":"audio-24khz-48kbitrate-mono-mp3"}}}}\r\n'
        )
        _ws_send_text(sock, cfg_msg)
        return sock

    def synthesize(
        self,
        text: str,
        voice: str,
        rate: float,
        pitch: str,
        timeout: float = 3.2,
        _retried_skew: bool = False,
    ) -> bytes:
        with self._state_lock:
            if time.monotonic() < self._cooldown_until:
                raise RuntimeError("Edge TTS in fast cooldown")

        t_lim = min(timeout, 3.2)
        sock: Optional[ssl.SSLSocket] = None
        try:
            sock = self._connect(t_lim, _retried_skew)
            sock.settimeout(t_lim)
            ts = time.strftime("%a %b %d %Y %H:%M:%S GMT+0000 (Coordinated Universal Time)", time.gmtime())
            safe_text = xml_escape(text)
            rate_str = _format_rate_pct(rate)
            ssml_msg = (
                f"X-RequestId:{uuid.uuid4().hex}\r\n"
                "Content-Type:application/ssml+xml\r\n"
                f"X-Timestamp:{ts}Z\r\n"
                "Path:ssml\r\n\r\n"
                "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='vi-VN'>"
                f"<voice name='{voice}'>"
                f"<prosody pitch='{pitch}' rate='{rate_str}' volume='+0%'>{safe_text}</prosody>"
                "</voice></speak>"
            )
            _ws_send_text(sock, ssml_msg)

            audio = bytearray()
            while True:
                opcode, data = _ws_recv_frame(sock)
                if opcode == 1:
                    if b"Path:turn.end" in data:
                        break
                elif opcode == 2 and len(data) > 2:
                    hlen = struct.unpack("!H", data[:2])[0]
                    if 2 + hlen <= len(data) and b"Path:audio" in data[2:2 + hlen]:
                        audio.extend(data[2 + hlen:])
                elif opcode == 8:
                    break
            if not audio:
                raise RuntimeError("Edge TTS returned empty audio")
            with self._state_lock:
                self._consecutive_fails = 0
                self._cooldown_until = 0.0
            return bytes(audio)
        except Exception:
            with self._state_lock:
                self._consecutive_fails += 1
                if self._consecutive_fails >= 3:
                    self._cooldown_until = time.monotonic() + 60.0
            raise
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass


_EDGE_POOL = _EdgeTtsPool()


def _synthesize_custom_local_tts(text: str, url: str, voice: str, rate: float, timeout: float = 15.0) -> bytes:
    """Tùy chọn gọi server TTS cục bộ (vd: VieNeu-TTS chuẩn OpenAI /v1/audio/speech)."""
    payload = json.dumps({
        "model": "tts-1",
        "input": text,
        "voice": voice or "default",
        "speed": max(0.6, min(1.8, float(rate))),
        "response_format": "mp3",
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "PodBrowser/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if not data:
        raise RuntimeError("Custom local TTS returned empty bytes")
    return data


def _synthesize_google_tts_fallback(text: str, timeout: float = 10.0) -> bytes:
    """Dự phòng miễn phí (0 token) qua Google Translate TTS khi Edge gặp sự cố mạng."""
    chunks = _split_for_tts(text, max_len=175)
    out = bytearray()
    for ch in chunks:
        qs = urllib.parse.urlencode({"ie": "UTF-8", "client": "tw-ob", "tl": "vi", "q": ch})
        url = f"https://translate.googleapis.com/translate_tts?{qs}"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/143.0.0.0 Safari/537.36",
                "Referer": "https://translate.google.com/",
            },
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            out.extend(resp.read())
    if not out:
        raise RuntimeError("Google TTS fallback returned empty bytes")
    return bytes(out)


def _split_for_tts(text: str, max_len: int = 240) -> List[str]:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return []
    if len(clean) <= max_len:
        return [clean]
    parts: List[str] = []
    cur = ""
    for piece in re.split(r"(?<=[.!?;,…])\s+", clean):
        if not piece:
            continue
        if len(cur) + len(piece) + 1 <= max_len:
            cur = f"{cur} {piece}".strip()
        else:
            if cur:
                parts.append(cur)
            if len(piece) <= max_len:
                cur = piece
            else:
                words = piece.split(" ")
                cur = ""
                for w in words:
                    if len(cur) + len(w) + 1 <= max_len:
                        cur = f"{cur} {w}".strip()
                    else:
                        if cur:
                            parts.append(cur)
                        cur = w
    if cur:
        parts.append(cur)
    return parts


def _tts_cache_dir() -> Path:
    d = cache_dir() / "dub_tts"
    d.mkdir(parents=True, exist_ok=True)
    return d


def synthesize_vietnamese_tts(
    text: str,
    voice: str = DEFAULT_DUB_VOICE,
    rate: float = 1.0,
    custom_tts_url: str = "",
    use_cache: bool = True,
) -> Tuple[bytes, str]:
    """Trả về `(mp3_bytes, provider_name)` với cache thông minh + fallback tự động.

    Thứ tự ưu tiên (100% miễn phí, 0 token):
    1. Server TTS cục bộ (nếu người dùng cấu hình `custom_tts_url`, vd VieNeu-TTS).
    2. Microsoft Edge Neural TTS (`vi-VN-HoaiMyNeural` / `vi-VN-NamMinhNeural`).
    3. Google Translate TTS dự phòng.
    """
    clean = clean_caption_text(text)
    if not clean:
        return b"", "empty"

    voice_id = voice if voice in {v for v, _ in DUB_VOICES} else DEFAULT_DUB_VOICE
    rate_clamped = round(max(0.75, min(1.5, float(rate))), 2)
    cache_key = hashlib.sha256(
        f"{custom_tts_url}|{voice_id}|{rate_clamped:.2f}|{clean}".encode("utf-8")
    ).hexdigest()[:24]

    if use_cache:
        with _MEM_TTS_LOCK:
            cached = _MEM_TTS_CACHE.get(cache_key)
            if cached:
                _MEM_TTS_CACHE.move_to_end(cache_key)
                return cached, "cache"
        disk_path = _tts_cache_dir() / f"{cache_key}.mp3"
        if disk_path.is_file() and disk_path.stat().st_size > 256:
            data = disk_path.read_bytes()
            with _MEM_TTS_LOCK:
                _MEM_TTS_CACHE[cache_key] = data
                while len(_MEM_TTS_CACHE) > _MEM_TTS_MAX:
                    _MEM_TTS_CACHE.popitem(last=False)
            return data, "disk-cache"

    audio = b""
    provider = ""

    if custom_tts_url and custom_tts_url.strip().startswith(("http://", "https://")):
        try:
            audio = _synthesize_custom_local_tts(clean, custom_tts_url.strip(), voice_id, rate_clamped)
            provider = "local-tts"
        except Exception:
            audio = b""

    if not audio:
        try:
            audio = _synthesize_edge_neural(clean, voice=voice_id, rate=rate_clamped)
            if audio:
                provider = "edge-neural"
        except Exception:
            audio = b""

    if not audio:
        audio = _synthesize_google_tts_fallback(clean)
        provider = "google-fallback"

    if use_cache and audio:
        with _MEM_TTS_LOCK:
            _MEM_TTS_CACHE[cache_key] = audio
            while len(_MEM_TTS_CACHE) > _MEM_TTS_MAX:
                _MEM_TTS_CACHE.popitem(last=False)
        try:
            (_tts_cache_dir() / f"{cache_key}.mp3").write_bytes(audio)
        except OSError:
            pass

    return audio, provider


# ---------------------------------------------------------------------------
# Nhận diện tiếng Việt & Dịch miễn phí (0 token / 0 API key)
# ---------------------------------------------------------------------------

_VI_UNIQUE_CHARS = set(
    "ăâđêôơưĂÂĐÊÔƠƯ"
    "àảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ"
    "ÀẢÃÁẠẰẲẴẮẶẦẨẪẤẬÈẺẼÉẸỀỂỄẾỆÌỈĨÍỊÒỎÕÓỌỒỔỖỐỘỜỞỠỚỢÙỦŨÚỤỪỬỮỨỰỲỶỸÝỴ"
)
_VI_EXTRA_MARKERS = set("ăđơưĂĐƠƯạảấầẩẫậắằẳẵặẹẻẽếềểễệịỉĩọỏốồổỗộớờởỡợụủũứừửữựỵỷỹ")


def is_vietnamese_text(text: str) -> bool:
    """Phát hiện nhanh văn bản đã là tiếng Việt (để không cần dịch lại)."""
    if not text:
        return False
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return False
    if any(ch in _VI_EXTRA_MARKERS for ch in letters):
        return True
    vi_count = sum(1 for ch in letters if ch in _VI_UNIQUE_CHARS)
    return (vi_count / max(1, len(letters))) >= 0.08


def translate_to_vietnamese(text: str, src_lang: str = "auto", timeout: float = 8.0) -> str:
    """Dịch 1 câu sang tiếng Việt qua Google Translate endpoint miễn phí (0 API key)."""
    clean = clean_caption_text(text)
    if not clean:
        return ""
    if is_vietnamese_text(clean):
        return clean

    key = f"{src_lang}:{clean}"
    with _TRANSLATE_LOCK:
        hit = _TRANSLATE_CACHE.get(key)
        if hit is not None:
            _TRANSLATE_CACHE.move_to_end(key)
            return hit

    qs = urllib.parse.urlencode({
        "client": "gtx",
        "sl": src_lang or "auto",
        "tl": "vi",
        "dt": "t",
        "q": clean,
    })
    url = f"https://translate.googleapis.com/translate_a/single?{qs}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/143.0.0.0 Safari/537.36",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        translated = "".join(seg[0] for seg in (data[0] or []) if seg and seg[0]).strip()
        result = translated or clean
    except Exception:
        result = clean

    with _TRANSLATE_LOCK:
        _TRANSLATE_CACHE[key] = result
        while len(_TRANSLATE_CACHE) > _TRANSLATE_MAX:
            _TRANSLATE_CACHE.popitem(last=False)
    return result


def translate_batch_to_vietnamese(texts: Sequence[str], src_lang: str = "auto") -> List[str]:
    """Dịch danh sách câu theo lô (giảm 10x số request HTTP, giữ nguyên thứ tự)."""
    out = [clean_caption_text(t) for t in texts]
    pending_indices = [i for i, t in enumerate(out) if t and not is_vietnamese_text(t)]
    if not pending_indices:
        return out

    # Kiểm tra cache trước
    still_needed: List[int] = []
    with _TRANSLATE_LOCK:
        for idx in pending_indices:
            hit = _TRANSLATE_CACHE.get(f"{src_lang}:{out[idx]}")
            if hit is not None:
                out[idx] = hit
            else:
                still_needed.append(idx)

    # Gộp lô tối đa 10 câu / <= 1200 ký tự bằng dấu phân tách an toàn
    sep = "\n[[[P]]]\n"
    pos = 0
    while pos < len(still_needed):
        batch_ids: List[int] = []
        batch_len = 0
        while pos < len(still_needed) and len(batch_ids) < 10:
            t = out[still_needed[pos]]
            if batch_ids and batch_len + len(t) + len(sep) > 1200:
                break
            batch_ids.append(still_needed[pos])
            batch_len += len(t) + len(sep)
            pos += 1

        if len(batch_ids) == 1:
            idx = batch_ids[0]
            out[idx] = translate_to_vietnamese(out[idx], src_lang=src_lang)
            continue

        joined = sep.join(out[idx] for idx in batch_ids)
        translated_joined = translate_to_vietnamese(joined, src_lang=src_lang)
        parts = re.split(r"\s*\[\[\[\s*P\s*\]\]\]\s*", translated_joined)
        if len(parts) == len(batch_ids):
            with _TRANSLATE_LOCK:
                for idx, tr in zip(batch_ids, parts):
                    orig = out[idx]
                    val = clean_caption_text(tr) or orig
                    out[idx] = val
                    _TRANSLATE_CACHE[f"{src_lang}:{orig}"] = val
        else:
            # Nếu Google dịch làm lệch dấu phân tách -> dịch từng câu dự phòng
            for idx in batch_ids:
                out[idx] = translate_to_vietnamese(out[idx], src_lang=src_lang)

    return out


# ---------------------------------------------------------------------------
# Tách & Gộp phụ đề thông minh (YouTube JSON3 / WebVTT / SRT)
# ---------------------------------------------------------------------------

@dataclass
class SubtitleCue:
    start: float
    end: float
    text: str


_NOISE_RE = re.compile(
    r"(\[(?:music|applause|laughter|cheering|âm nhạc|nhạc|vỗ tay|cười|tiếng [^\]]{1,25})\]"
    r"|\((?:music|applause|laughter|âm nhạc|nhạc|vỗ tay)\)"
    r"|[♪♫♬]+)",
    re.IGNORECASE,
)
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def clean_caption_text(text: str) -> str:
    """Làm sạch phụ đề khỏi thẻ HTML, ký tự nhạc [Music]/♪, khoảng trắng thừa."""
    if not text:
        return ""
    s = html.unescape(str(text))
    s = _HTML_TAG_RE.sub(" ", s)
    s = s.replace("\u200b", "").replace("\ufeff", "")
    s = _NOISE_RE.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_youtube_json3(raw_json: str | Dict[str, Any]) -> List[SubtitleCue]:
    """Phân tích phụ đề định dạng YouTube `fmt=json3` thành danh sách SubtitleCue."""
    data = json.loads(raw_json) if isinstance(raw_json, str) else raw_json
    events = data.get("events") if isinstance(data, dict) else None
    if not isinstance(events, list):
        return []
    cues: List[SubtitleCue] = []
    for ev in events:
        if not isinstance(ev, dict):
            continue
        segs = ev.get("segs")
        if not isinstance(segs, list):
            continue
        txt = clean_caption_text("".join(str(s.get("utf8", "")) for s in segs if isinstance(s, dict)))
        if not txt:
            continue
        start = float(ev.get("tStartMs", 0)) / 1000.0
        dur = float(ev.get("dDurationMs", 2500)) / 1000.0
        if dur <= 0.15:
            dur = 2.0
        cues.append(SubtitleCue(start=max(0.0, start), end=max(start + 0.2, start + dur), text=txt))
    return cues


def _parse_ts(ts: str) -> float:
    ts = ts.strip().replace(",", ".")
    parts = ts.split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    return float(parts[0])


_VTT_TIME_RE = re.compile(
    r"(?P<start>(?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{3})\s*-->\s*(?P<end>(?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{3})"
)


def parse_webvtt(vtt_text: str) -> List[SubtitleCue]:
    """Phân tích phụ đề WebVTT hoặc SRT chuẩn thành danh sách SubtitleCue."""
    if not vtt_text:
        return []
    lines = vtt_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    cues: List[SubtitleCue] = []
    i = 0
    n = len(lines)
    while i < n:
        m = _VTT_TIME_RE.search(lines[i])
        if not m:
            i += 1
            continue
        start = _parse_ts(m.group("start"))
        end = _parse_ts(m.group("end"))
        i += 1
        body_lines: List[str] = []
        while i < n and lines[i].strip() != "":
            body_lines.append(lines[i].strip())
            i += 1
        txt = clean_caption_text(" ".join(body_lines))
        if txt:
            cues.append(SubtitleCue(start=max(0.0, start), end=max(start + 0.25, end), text=txt))
    return cues


def merge_subtitle_cues(
    cues: Iterable[SubtitleCue],
    max_duration: float = 7.5,
    max_chars: int = 165,
    max_gap: float = 1.15,
) -> List[SubtitleCue]:
    """Gộp các mảnh phụ đề ngắn rời rạc thành câu tự nhiên có dấu ngắt.

    Giúp giọng đọc Neural đọc liền mạch, truyền cảm thay vì ngắt nghỉ giật cục mỗi 2 giây.
    """
    ordered = sorted((c for c in cues if clean_caption_text(c.text)), key=lambda c: c.start)
    if not ordered:
        return []

    merged: List[SubtitleCue] = []
    cur_start = ordered[0].start
    cur_end = ordered[0].end
    cur_text = clean_caption_text(ordered[0].text)

    for nxt in ordered[1:]:
        nxt_txt = clean_caption_text(nxt.text)
        if not nxt_txt:
            continue
        # Loại bỏ trùng lặp kiểu phụ đề cuộn (rolling auto-caption YouTube)
        if nxt_txt == cur_text or cur_text.endswith(nxt_txt):
            cur_end = max(cur_end, nxt.end)
            continue
        if nxt_txt.startswith(cur_text) and len(nxt_txt) > len(cur_text):
            cur_text = nxt_txt
            cur_end = max(cur_end, nxt.end)
            continue

        gap = nxt.start - cur_end
        ends_sentence = bool(re.search(r"[.!?…。！？]$", cur_text))
        combined_len = len(cur_text) + 1 + len(nxt_txt)
        combined_dur = max(cur_end, nxt.end) - cur_start

        # Gộp cả câu cực ngắn liên tiếp sát nhau (<= 0.45s, câu cũ <= 42 ký tự) để giọng đọc liền mạch, không ngắt 1 giây 1 lần
        short_rapid_pair = (
            ends_sentence
            and gap <= 0.45
            and len(cur_text) <= 42
            and combined_len <= 120
            and combined_dur <= 5.5
        )
        if (
            (not ends_sentence and gap <= max_gap and combined_len <= max_chars and combined_dur <= max_duration)
            or short_rapid_pair
        ):
            cur_text = f"{cur_text} {nxt_txt}"
            cur_end = max(cur_end, nxt.end)
        else:
            merged.append(SubtitleCue(start=cur_start, end=cur_end, text=cur_text))
            cur_start = nxt.start
            cur_end = nxt.end
            cur_text = nxt_txt

    merged.append(SubtitleCue(start=cur_start, end=cur_end, text=cur_text))

    # Đảm bảo end của câu trước không đè quá xa lên start của câu sau
    for idx in range(len(merged) - 1):
        if merged[idx].end > merged[idx + 1].start + 0.15:
            merged[idx].end = max(merged[idx].start + 0.4, merged[idx + 1].start)
    return merged


def fetch_url_text(url: str, referer: str = "", timeout: float = 10.0) -> str:
    """Tải nội dung phụ đề từ URL (vượt CORS cho các trang HTML5 <track src>)."""
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/143.0.0.0 Safari/537.36",
    }
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _parse_timedtext_xml(xml_text: str) -> List[SubtitleCue]:
    """Phân tích phụ đề XML (`<timedtext format="3">` / `<transcript>`) từ YouTube ANDROID."""
    if not xml_text:
        return []
    cues: List[SubtitleCue] = []
    # Định dạng format="3": <p t="1234" d="2500">...</p>
    for m in re.finditer(r'<p\b([^>]*)>(.*?)</p>', xml_text, re.DOTALL | re.IGNORECASE):
        attrs, body = m.group(1), m.group(2)
        tm = re.search(r'\bt="(\d+)"', attrs)
        dm = re.search(r'\bd="(\d+)"', attrs)
        if not tm:
            continue
        txt = clean_caption_text(body)
        if not txt:
            continue
        start = float(tm.group(1)) / 1000.0
        dur = float(dm.group(1)) / 1000.0 if dm else 2.2
        cues.append(SubtitleCue(start=max(0.0, start), end=max(start + 0.25, start + max(0.3, dur)), text=txt))
    if cues:
        return cues
    # Định dạng cũ <text start="1.23" dur="2.5">...</text>
    for m in re.finditer(r'<text\b([^>]*)>(.*?)</text>', xml_text, re.DOTALL | re.IGNORECASE):
        attrs, body = m.group(1), m.group(2)
        sm = re.search(r'\bstart="([\d.]+)"', attrs)
        dm = re.search(r'\bdur="([\d.]+)"', attrs)
        if not sm:
            continue
        txt = clean_caption_text(body)
        if not txt:
            continue
        start = float(sm.group(1))
        dur = float(dm.group(1)) if dm else 2.2
        cues.append(SubtitleCue(start=max(0.0, start), end=max(start + 0.25, start + max(0.3, dur)), text=txt))
    return cues


def _pick_best_caption_track(tracks: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Chọn track phụ đề chất lượng cao nhất: ưu tiên tiếng Việt thủ công -> Việt tự động -> Anh thủ công -> bất kỳ thủ công -> ASR."""
    if not tracks:
        return None
    def _rank(tr: Dict[str, Any]) -> Tuple[int, int]:
        lang = str(tr.get("languageCode") or "").lower()
        is_asr = str(tr.get("kind") or "").lower() == "asr"
        if lang.startswith("vi") and not is_asr:
            return (0, 0)
        if lang.startswith("vi"):
            return (1, 0)
        if lang.startswith("en") and not is_asr:
            return (2, 0)
        if not is_asr:
            return (3, 0)
        if lang.startswith("en"):
            return (4, 0)
        return (5, 0)
    return min(tracks, key=_rank)


def fetch_youtube_captions(video_id: str, timeout: float = 10.0) -> Tuple[str, str, str]:
    """Lấy trọn bộ phụ đề chuẩn thời gian của YouTube qua Innertube IOS/ANDROID (không bị POT/429).

    Trả về `(fmt, raw_text, lang)` với `fmt` là `"json3"` hoặc `"xml"`, hoặc `("", "", "")` nếu video không có phụ đề.
    """
    vid = re.sub(r"[^A-Za-z0-9_-]", "", (video_id or "").strip())
    if not vid:
        return "", "", ""

    clients = [
        ("IOS", "20.10.4", "com.google.ios.youtube/20.10.4 (iPhone16,2; U; CPU iOS 18_3_2 like Mac OS X;)"),
        ("ANDROID", "20.10.38", "com.google.android.youtube/20.10.38 (Linux; U; Android 14) gzip"),
    ]
    for client_name, client_ver, ua in clients:
        try:
            body = json.dumps({
                "videoId": vid,
                "context": {"client": {"clientName": client_name, "clientVersion": client_ver, "hl": "vi", "gl": "VN"}},
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://www.youtube.com/youtubei/v1/player?prettyPrint=false",
                data=body,
                headers={"Content-Type": "application/json", "User-Agent": ua},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            tracks = (
                data.get("captions", {})
                .get("playerCaptionsTracklistRenderer", {})
                .get("captionTracks", [])
            )
            picked = _pick_best_caption_track(tracks)
            if not picked or not picked.get("baseUrl"):
                continue
            bu = str(picked["baseUrl"])
            lang = str(picked.get("languageCode") or "auto")
            sep = "&" if "?" in bu else "?"
            # Ưu tiên lấy json3 trước (rất chính xác & đầy đủ timestamp)
            for fmt_param in ("fmt=json3", "fmt=srv3", ""):
                url = f"{bu}{sep}{fmt_param}" if fmt_param else bu
                try:
                    c_req = urllib.request.Request(url, headers={"User-Agent": ua})
                    with urllib.request.urlopen(c_req, timeout=timeout) as c_resp:
                        raw = c_resp.read().decode("utf-8", errors="replace").strip()
                    if len(raw) < 40:
                        continue
                    if raw.startswith("{") and '"events"' in raw:
                        return "json3", raw, lang
                    if "<timedtext" in raw or "<transcript" in raw or "<p " in raw or "<text " in raw:
                        return "xml", raw, lang
                except Exception:
                    continue
        except Exception:
            continue
    return "", "", ""


def prepare_dub_cues(
    fmt: str,
    raw: Any,
    lang: str = "auto",
    translate_first_n: int = 45,
) -> Tuple[List[Dict[str, Any]], bool]:
    """Chuẩn hóa + gộp câu + dịch trước N câu đầu theo đoạn ngữ cảnh sang tiếng Việt (để phát tức thì).

    Trả về `(cue_dicts, needs_translation)`.
    """
    if fmt == "json3":
        parsed = parse_youtube_json3(raw)
    elif fmt == "xml":
        parsed = _parse_timedtext_xml(str(raw or ""))
    elif fmt == "vtt":
        parsed = parse_webvtt(str(raw or ""))
    elif fmt == "cues" and isinstance(raw, list):
        parsed = [
            SubtitleCue(
                start=float(item.get("start", 0.0)),
                end=float(item.get("end", 0.0)),
                text=clean_caption_text(str(item.get("text", ""))),
            )
            for item in raw
            if isinstance(item, dict) and item.get("text")
        ]
    else:
        parsed = []

    merged = merge_subtitle_cues(parsed)
    if not merged:
        return [], False

    # Kiểm tra nhanh xem toàn bộ phụ đề đã là tiếng Việt chưa
    sample = " ".join(c.text for c in merged[:6])
    already_vi = (lang or "").lower().startswith("vi") or is_vietnamese_text(sample)

    if not already_vi:
        head = [c.text for c in merged[:translate_first_n]]
        translated_head = translate_batch_to_vietnamese(head, src_lang="auto")
        for idx, tr in enumerate(translated_head):
            merged[idx].text = tr

    result = [
        {
            "id": i,
            "start": round(c.start, 3),
            "end": round(c.end, 3),
            "text": c.text,
            "translated": already_vi or (i < translate_first_n),
        }
        for i, c in enumerate(merged)
    ]
    return result, (not already_vi)

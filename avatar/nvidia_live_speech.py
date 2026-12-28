#!/usr/bin/env python3
"""Synthesize speech on this NVIDIA computer and feed it live into the avatar model.

Pokka runs on the CPU. Each 16 kHz chunk is pushed into AvatarForcing as soon as
it is produced. After audio enters the avatar model, that audio journey ends.
Each raw RGB frame from the model goes to a plain Win32 window. GDI 24-bit DIBs
are BGR, so the window uses WGL and glDrawPixels(GL_RGB) to blit the model bytes
with no channel swap. The model still produces 10-frame batches. Those batches
stay in memory until 4 batches are ready, then frames are shown in order every
40 ms while the GPU keeps producing later batches. If the buffer runs empty, the
last frame is held until the next batch arrives. No pygame, no OpenCV, no
ffplay, no MP4, and no pixel log. Timing logs record which function and line
take time from model frame to window. No TCP server, no HTTP viewer, no browser.
The live server stays in avatar_live_stream.py.
"""
import argparse
import array
import collections
import ctypes
from ctypes import wintypes
import glob
import hashlib
import inspect
import json
import math
import os
import shutil
import subprocess
import sys
import threading
import time

AVATAR_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(AVATAR_DIR)
JARVIS_DIR = os.path.dirname(ROOT)
AF_COMMIT = "193d102b91ccc5e8b77d8508749acfc234936228"
AF_GGUF_SHA256 = "273d16016b099627c24153e3f25b02e27669d4f92e0d75762d24607df08a0a1d"
AF_GGUF_BYTES = 703_769_248
AVATARFORCING_ABI_VERSION = 1
AVATARFORCING_LIVE_QUEUE_FULL = -2
SAMPLE_RATE = 16000
POKKA_SAMPLE_RATE = 24000
PHRASE_MS = 400
PREFILL_BATCHES = 4
FRAME_INTERVAL_S = 0.040
SILENCE_DBFS = -48.0
STREAM_GAIN = float(10 ** (3.0 / 20.0))
PEAK_CEILING = float(10 ** (-1.5 / 20.0))
_NO_WINDOW = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}


def default_home_dir():
    return os.path.join(AVATAR_DIR, ".avatar_live_stream_home")


def default_ref_path():
    return os.path.join(JARVIS_DIR, "wojciech_portrait.png")


def default_voice_path():
    return os.path.join(JARVIS_DIR, "reference.wav")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def home_paths(home):
    dll_name = "avatarforcing.dll" if os.name == "nt" else "libavatarforcing.so"
    return {
        "home": home,
        "ready": os.path.join(home, ".ready"),
        "dll": os.path.join(home, "build", dll_name),
        "gguf": os.path.join(home, "models", "avatarforcing-f16.gguf"),
    }


def is_home_ready(home):
    p = home_paths(home)
    if not (os.path.isfile(p["ready"]) and os.path.isfile(p["dll"]) and os.path.isfile(p["gguf"])):
        return False
    with open(p["ready"], "r", encoding="utf-8") as handle:
        stamp = json.load(handle)
    if stamp.get("commit") != AF_COMMIT:
        return False
    gguf = p["gguf"]
    return (
        os.path.isfile(gguf)
        and os.path.getsize(gguf) == AF_GGUF_BYTES
        and sha256_file(gguf) == AF_GGUF_SHA256
    )


def find_cuda_bin():
    nvcc = shutil.which("nvcc")
    if nvcc:
        return os.path.dirname(os.path.abspath(nvcc))
    cuda_path = os.environ.get("CUDA_PATH")
    if cuda_path and os.path.isfile(os.path.join(cuda_path, "bin", "nvcc.exe")):
        return os.path.join(cuda_path, "bin")
    candidates = sorted(
        glob.glob(r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v*\bin\nvcc.exe"),
        reverse=True,
    )
    if candidates:
        return os.path.dirname(candidates[0])
    return None


def portrait_size(path):
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height", "-of", "csv=p=0", path,
        ],
        text=True,
        **_NO_WINDOW,
    ).strip()
    width_s, height_s = out.split(",")[:2]
    return int(width_s), int(height_s)


def resolve_ref(explicit):
    path = os.path.abspath(explicit) if explicit else default_ref_path()
    if not os.path.isfile(path):
        raise SystemExit(f"portrait not found: {path}")
    width, height = portrait_size(path)
    if (width, height) != (512, 512):
        raise SystemExit(f"portrait must be 512x512, got {width}x{height}: {path}")
    return path


def pcm16_bytes_to_f32(raw_bytes):
    if len(raw_bytes) & 1:
        raw_bytes = raw_bytes[:-1]
    s16 = array.array("h")
    s16.frombytes(raw_bytes)
    scale = 1.0 / 32768.0
    return array.array("f", (v * scale for v in s16))


def pcm16_rms_dbfs(raw_bytes):
    if not raw_bytes or not any(raw_bytes):
        return -120.0
    if len(raw_bytes) & 1:
        raw_bytes = raw_bytes[:-1]
    s16 = array.array("h")
    s16.frombytes(raw_bytes)
    n = len(s16)
    if n == 0:
        return -120.0
    acc = 0.0
    for v in s16:
        acc += v * v
    mean_sq = acc / (n * 1073741824.0)
    if mean_sq <= 0.0:
        return -120.0
    return 10.0 * math.log10(mean_sq)


def stream_gain_16k(wav):
    import numpy as np
    if wav.size == 0:
        return wav
    y = wav * STREAM_GAIN
    knee = 0.75 * PEAK_CEILING
    mag = np.abs(y)
    over = mag > knee
    if np.any(over):
        headroom = PEAK_CEILING - knee
        y = np.where(over, np.sign(y) * (knee + headroom * np.tanh((mag - knee) / headroom)), y)
    return y.astype(np.float32, copy=False)


def f32_to_s16le(wav):
    import numpy as np
    clipped = np.clip(np.asarray(wav, dtype=np.float32).reshape(-1), -1.0, 1.0)
    return np.round(clipped * 32767.0).astype("<i2").tobytes()


class AvatarForcingLib:
    def __init__(self, dll_path):
        self._dll_handles = []
        if os.name == "nt":
            cuda_bin = find_cuda_bin()
            if cuda_bin and os.path.isdir(cuda_bin):
                self._dll_handles.append(os.add_dll_directory(cuda_bin))
            dll_dir = os.path.dirname(os.path.abspath(dll_path))
            if os.path.isdir(dll_dir):
                self._dll_handles.append(os.add_dll_directory(dll_dir))

        lib = ctypes.CDLL(dll_path)
        self.lib = lib
        lib.avatarforcing_abi_version.argtypes = []
        lib.avatarforcing_abi_version.restype = ctypes.c_int
        lib.avatarforcing_load.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_void_p)]
        lib.avatarforcing_load.restype = ctypes.c_void_p
        lib.avatarforcing_free.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_free.restype = None
        lib.avatarforcing_last_error.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_last_error.restype = ctypes.c_char_p
        lib.avatarforcing_free_string.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_free_string.restype = None
        lib.avatarforcing_info_json.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_info_json.restype = ctypes.c_void_p
        lib.avatarforcing_session_open.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
        lib.avatarforcing_session_open.restype = ctypes.c_void_p
        lib.avatarforcing_session_push_phrase.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_float), ctypes.c_int, ctypes.c_int, ctypes.c_int64,
        ]
        lib.avatarforcing_session_push_phrase.restype = ctypes.c_int64
        lib.avatarforcing_session_step.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_session_step.restype = ctypes.c_int64
        lib.avatarforcing_session_frames_ready.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_session_frames_ready.restype = ctypes.c_int
        lib.avatarforcing_session_pull_frames.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
        lib.avatarforcing_session_pull_frames.restype = ctypes.c_int
        lib.avatarforcing_session_stats_json.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_session_stats_json.restype = ctypes.c_void_p
        lib.avatarforcing_session_close.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_session_close.restype = None
        abi = lib.avatarforcing_abi_version()
        if abi != AVATARFORCING_ABI_VERSION:
            raise RuntimeError(f"Unsupported avatarforcing ABI version {abi} (expected {AVATARFORCING_ABI_VERSION})")

    def take_string(self, ptr):
        if not ptr:
            return None
        try:
            return ctypes.string_at(ptr).decode("utf-8", errors="replace")
        finally:
            self.lib.avatarforcing_free_string(ptr)

    def last_error(self, ctx):
        raw = self.lib.avatarforcing_last_error(ctx)
        return raw.decode("utf-8", errors="replace") if raw else ""

    def load(self, gguf_path, options_dict):
        err_ptr = ctypes.c_void_p(0)
        opts_b = json.dumps(options_dict).encode("utf-8")
        ctx = self.lib.avatarforcing_load(gguf_path.encode("utf-8"), opts_b, ctypes.byref(err_ptr))
        if not ctx:
            msg = self.take_string(err_ptr.value) or "unknown error"
            raise RuntimeError(f"avatarforcing_load failed: {msg}")
        return ctx

    def info(self, ctx):
        s = self.take_string(self.lib.avatarforcing_info_json(ctx))
        return json.loads(s) if s else {}

    def open_session(self, ctx, portrait_path, options_dict):
        opts_b = json.dumps(options_dict).encode("utf-8")
        sess = self.lib.avatarforcing_session_open(ctx, portrait_path.encode("utf-8"), opts_b)
        if not sess:
            raise RuntimeError(f"avatarforcing_session_open failed: {self.last_error(ctx)}")
        return sess

    def push_phrase(self, ctx, sess, samples_f32, sample_rate, at_frame=-1):
        n = len(samples_f32)
        if n == 0:
            raise RuntimeError("avatar phrase has no samples")
        buf_addr, _ = samples_f32.buffer_info()
        c_ptr = ctypes.cast(buf_addr, ctypes.POINTER(ctypes.c_float))
        rc = self.lib.avatarforcing_session_push_phrase(sess, c_ptr, n, sample_rate, at_frame)
        if rc == -1:
            raise RuntimeError(f"avatarforcing_session_push_phrase failed: {self.last_error(ctx)}")
        return int(rc)

    def step(self, ctx, sess):
        rc = int(self.lib.avatarforcing_session_step(sess))
        if rc == -1:
            raise RuntimeError(f"avatarforcing_session_step failed: {self.last_error(ctx)}")
        return rc

    def frames_ready(self, sess):
        return int(self.lib.avatarforcing_session_frames_ready(sess))

    def pull_frames(self, ctx, sess, dst_buf, max_frames):
        rc = int(self.lib.avatarforcing_session_pull_frames(sess, dst_buf, max_frames))
        if rc < 0:
            raise RuntimeError(f"avatarforcing_session_pull_frames failed: {self.last_error(ctx)}")
        return rc

    def stats(self, sess):
        s = self.take_string(self.lib.avatarforcing_session_stats_json(sess))
        return json.loads(s) if s else {}


def load_pokka_cpu(voice_path, max_ref_seconds):
    from pokka.inference.tts import PokkaTTS

    if not os.path.isfile(voice_path):
        raise SystemExit(f"reference wav not found: {voice_path}")
    tts = PokkaTTS.from_pretrained(backend="cpu")
    resolved = str(tts.backend)
    engine_backend = str(tts.model.engine.backend)
    if resolved != "cpu" or engine_backend != "cpu":
        raise SystemExit(
            f"Pokka CPU backend required, got tts.backend={resolved!r} engine.backend={engine_backend!r}"
        )
    seconds = float(max_ref_seconds)
    if seconds <= 0:
        raise SystemExit("max_ref_seconds must be positive")
    voice = tts.encode_voice(voice_path, max_seconds=seconds)
    sample_rate = int(getattr(tts, "SAMPLE_RATE", PokkaTTS.SAMPLE_RATE))
    if sample_rate != POKKA_SAMPLE_RATE:
        raise SystemExit(f"Pokka sample rate must be {POKKA_SAMPLE_RATE}, got {sample_rate}")
    return tts, voice


def parse_args():
    parser = argparse.ArgumentParser(
        description="Synthesize speech on CPU, feed it into the avatar model, and show each raw RGB frame."
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--say", default=None, help="Text to synthesize")
    src.add_argument("--say-file", default=None, help="UTF-8 text file to synthesize")
    parser.add_argument("--ref", default=None, help="512x512 portrait")
    parser.add_argument("--voice", default=None, help="reference.wav for Pokka cloning")
    parser.add_argument("--home", default=default_home_dir(), help="Ready avatar home")
    parser.add_argument("--max-ref-seconds", type=float, default=5.0)
    parser.add_argument("--cfg-scale", type=float, default=1.0)
    parser.add_argument("--seed", type=int, default=108)
    parser.add_argument("--nfe", type=int, default=3)
    parser.add_argument("--backend", default="cuda")
    parser.add_argument("--no-overlap", dest="overlap", action="store_false", default=True)
    parser.add_argument("--time-limit", type=float, default=1200.0)
    return parser.parse_args()


def caller_line():
    return inspect.currentframe().f_back.f_lineno


class PathLog:
    def __init__(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = path
        self.handle = open(path, "w", encoding="utf-8", newline="")
        self.handle.write("unix,frame,func,line,event,ms,ready,n_frames,gap_ms\n")
        self.frame = -1
        self.last_present = None
        self._lock = threading.Lock()

    def write(self, func, line, event, ms, ready="", n_frames="", gap_ms=""):
        with self._lock:
            self.handle.write(
                f"{time.time():.6f},{self.frame},{func},{line},{event},{ms:.3f},{ready},{n_frames},{gap_ms}\n"
            )

    def span(self, func, line, event, t0, ready="", n_frames="", gap_ms=""):
        ms = (time.perf_counter() - t0) * 1000.0
        self.write(func, line, event, ms, ready, n_frames, gap_ms)
        return ms

    def mark_present(self):
        now = time.perf_counter()
        gap_ms = ""
        with self._lock:
            if self.last_present is not None:
                gap_ms = f"{(now - self.last_present) * 1000.0:.3f}"
            self.last_present = now
        return gap_ms

    def flush(self):
        with self._lock:
            self.handle.flush()

    def close(self):
        with self._lock:
            self.handle.close()


class FrameBuffer:
    def __init__(self, block_frames):
        self.block_frames = int(block_frames)
        self._lock = threading.Lock()
        self._frames = collections.deque()
        self.batches = 0
        self.produced_done = False

    def add_pulled(self, frames):
        n = len(frames)
        batches = n // self.block_frames
        if n and batches == 0:
            batches = 1
        with self._lock:
            self._frames.extend(frames)
            self.batches += batches

    def mark_done(self):
        with self._lock:
            self.produced_done = True

    def snapshot(self):
        with self._lock:
            return len(self._frames), self.batches, self.produced_done

    def pop(self):
        with self._lock:
            if self._frames:
                return self._frames.popleft()
            return None


def load_text(args):
    if args.say is not None:
        text = str(args.say).strip()
    else:
        text = open(args.say_file, "r", encoding="utf-8").read().strip()
    if not text:
        raise SystemExit("text is empty")
    return text


LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
WS_OVERLAPPEDWINDOW = 0x00CF0000
WS_VISIBLE = 0x10000000
WS_CLIPCHILDREN = 0x02000000
WS_CLIPSIBLINGS = 0x04000000
CS_OWNDC = 0x0020
SW_SHOW = 5
PM_REMOVE = 0x0001
WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_QUIT = 0x0012
PFD_DRAW_TO_WINDOW = 0x00000004
PFD_SUPPORT_OPENGL = 0x00000020
PFD_DOUBLEBUFFER = 0x00000001
PFD_TYPE_RGBA = 0
GL_RGB = 0x1907
GL_UNSIGNED_BYTE = 0x1401
GL_PROJECTION = 0x1701
GL_MODELVIEW = 0x1700
GL_UNPACK_ALIGNMENT = 0x0CF5


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


class PIXELFORMATDESCRIPTOR(ctypes.Structure):
    _fields_ = [
        ("nSize", wintypes.WORD),
        ("nVersion", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("iPixelType", ctypes.c_byte),
        ("cColorBits", ctypes.c_byte),
        ("cRedBits", ctypes.c_byte),
        ("cRedShift", ctypes.c_byte),
        ("cGreenBits", ctypes.c_byte),
        ("cGreenShift", ctypes.c_byte),
        ("cBlueBits", ctypes.c_byte),
        ("cBlueShift", ctypes.c_byte),
        ("cAlphaBits", ctypes.c_byte),
        ("cAlphaShift", ctypes.c_byte),
        ("cAccumBits", ctypes.c_byte),
        ("cAccumRedBits", ctypes.c_byte),
        ("cAccumGreenBits", ctypes.c_byte),
        ("cAccumBlueBits", ctypes.c_byte),
        ("cAccumAlphaBits", ctypes.c_byte),
        ("cDepthBits", ctypes.c_byte),
        ("cStencilBits", ctypes.c_byte),
        ("cAuxBuffers", ctypes.c_byte),
        ("iLayerType", ctypes.c_byte),
        ("bReserved", ctypes.c_byte),
        ("dwLayerMask", wintypes.DWORD),
        ("dwVisibleMask", wintypes.DWORD),
        ("dwDamageMask", wintypes.DWORD),
    ]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", wintypes.POINT),
    ]


class LiveScreen:
    def __init__(self, width, height, path_log):
        self.width = int(width)
        self.height = int(height)
        self.path_log = path_log
        self.closed = False
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.opengl32 = ctypes.WinDLL("opengl32", use_last_error=True)
        self._bind()
        self.user32.SetProcessDPIAware()
        self._wndproc = WNDPROC(self._wnd_proc)
        self.hinstance = self.kernel32.GetModuleHandleW(None)
        self.class_name = "nvidia_live_speech_hwnd"
        wndclass = WNDCLASSW()
        wndclass.style = CS_OWNDC
        wndclass.lpfnWndProc = self._wndproc
        wndclass.hInstance = self.hinstance
        wndclass.lpszClassName = self.class_name
        if not self.user32.RegisterClassW(ctypes.byref(wndclass)):
            raise RuntimeError(f"RegisterClassW failed: {ctypes.get_last_error()}")
        style = WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN | WS_CLIPSIBLINGS
        rect = wintypes.RECT(0, 0, self.width, self.height)
        self.user32.AdjustWindowRect(ctypes.byref(rect), style, False)
        self.hwnd = self.user32.CreateWindowExW(
            0,
            self.class_name,
            "nvidia-live-speech",
            style | WS_VISIBLE,
            80,
            80,
            rect.right - rect.left,
            rect.bottom - rect.top,
            None,
            None,
            self.hinstance,
            None,
        )
        if not self.hwnd:
            raise RuntimeError(f"CreateWindowExW failed: {ctypes.get_last_error()}")
        self.user32.ShowWindow(self.hwnd, SW_SHOW)
        self.user32.UpdateWindow(self.hwnd)
        self.hdc = self.user32.GetDC(self.hwnd)
        if not self.hdc:
            raise RuntimeError(f"GetDC failed: {ctypes.get_last_error()}")
        pfd = PIXELFORMATDESCRIPTOR()
        pfd.nSize = ctypes.sizeof(PIXELFORMATDESCRIPTOR)
        pfd.nVersion = 1
        pfd.dwFlags = PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL | PFD_DOUBLEBUFFER
        pfd.iPixelType = PFD_TYPE_RGBA
        pfd.cColorBits = 24
        pixel_format = self.gdi32.ChoosePixelFormat(self.hdc, ctypes.byref(pfd))
        if pixel_format == 0:
            raise RuntimeError(f"ChoosePixelFormat failed: {ctypes.get_last_error()}")
        if not self.gdi32.SetPixelFormat(self.hdc, pixel_format, ctypes.byref(pfd)):
            raise RuntimeError(f"SetPixelFormat failed: {ctypes.get_last_error()}")
        self.glrc = self.opengl32.wglCreateContext(self.hdc)
        if not self.glrc:
            raise RuntimeError(f"wglCreateContext failed: {ctypes.get_last_error()}")
        if not self.opengl32.wglMakeCurrent(self.hdc, self.glrc):
            raise RuntimeError(f"wglMakeCurrent failed: {ctypes.get_last_error()}")
        self.opengl32.glViewport(0, 0, self.width, self.height)
        self.opengl32.glMatrixMode(GL_PROJECTION)
        self.opengl32.glLoadIdentity()
        self.opengl32.glOrtho(0.0, float(self.width), 0.0, float(self.height), -1.0, 1.0)
        self.opengl32.glMatrixMode(GL_MODELVIEW)
        self.opengl32.glLoadIdentity()
        self.opengl32.glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
        self.opengl32.glRasterPos2i(0, self.height)
        self.opengl32.glPixelZoom(1.0, -1.0)
        print(f"hwnd={int(self.hwnd)}", flush=True)

    def _bind(self):
        user32 = self.user32
        gdi32 = self.gdi32
        kernel32 = self.kernel32
        opengl32 = self.opengl32
        user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.DefWindowProcW.restype = LRESULT
        user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
        user32.RegisterClassW.restype = wintypes.ATOM
        user32.CreateWindowExW.argtypes = [
            wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
        ]
        user32.CreateWindowExW.restype = wintypes.HWND
        user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.UpdateWindow.argtypes = [wintypes.HWND]
        user32.GetDC.argtypes = [wintypes.HWND]
        user32.GetDC.restype = wintypes.HDC
        user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        user32.DestroyWindow.argtypes = [wintypes.HWND]
        user32.AdjustWindowRect.argtypes = [ctypes.POINTER(wintypes.RECT), wintypes.DWORD, wintypes.BOOL]
        user32.PeekMessageW.argtypes = [ctypes.POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
        user32.PeekMessageW.restype = wintypes.BOOL
        user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
        user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
        user32.DispatchMessageW.restype = LRESULT
        user32.PostQuitMessage.argtypes = [ctypes.c_int]
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = wintypes.HINSTANCE
        gdi32.ChoosePixelFormat.argtypes = [wintypes.HDC, ctypes.POINTER(PIXELFORMATDESCRIPTOR)]
        gdi32.ChoosePixelFormat.restype = ctypes.c_int
        gdi32.SetPixelFormat.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.POINTER(PIXELFORMATDESCRIPTOR)]
        gdi32.SetPixelFormat.restype = wintypes.BOOL
        gdi32.SwapBuffers.argtypes = [wintypes.HDC]
        gdi32.SwapBuffers.restype = wintypes.BOOL
        opengl32.wglCreateContext.argtypes = [wintypes.HDC]
        opengl32.wglCreateContext.restype = wintypes.HANDLE
        opengl32.wglMakeCurrent.argtypes = [wintypes.HDC, wintypes.HANDLE]
        opengl32.wglMakeCurrent.restype = wintypes.BOOL
        opengl32.wglDeleteContext.argtypes = [wintypes.HANDLE]
        opengl32.wglDeleteContext.restype = wintypes.BOOL
        opengl32.glViewport.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        opengl32.glMatrixMode.argtypes = [ctypes.c_uint]
        opengl32.glLoadIdentity.argtypes = []
        opengl32.glOrtho.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double]
        opengl32.glPixelStorei.argtypes = [ctypes.c_uint, ctypes.c_int]
        opengl32.glRasterPos2i.argtypes = [ctypes.c_int, ctypes.c_int]
        opengl32.glPixelZoom.argtypes = [ctypes.c_float, ctypes.c_float]
        opengl32.glDrawPixels.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]

    def _wnd_proc(self, hwnd, msg, wparam, lparam):
        if msg == WM_CLOSE:
            self.user32.DestroyWindow(hwnd)
            return 0
        if msg == WM_DESTROY:
            self.closed = True
            self.user32.PostQuitMessage(0)
            return 0
        return self.user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _pump(self):
        t0 = time.perf_counter()
        msg = MSG()
        n_msg = 0
        while self.user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_REMOVE):
            n_msg += 1
            if msg.message == WM_QUIT:
                self.closed = True
                break
            t_tr = time.perf_counter()
            self.user32.TranslateMessage(ctypes.byref(msg))
            self.path_log.span("_pump", caller_line(), "TranslateMessage", t_tr)
            t_di = time.perf_counter()
            self.user32.DispatchMessageW(ctypes.byref(msg))
            self.path_log.span("_pump", caller_line(), "DispatchMessageW", t_di)
        self.path_log.span("_pump", caller_line(), "PeekMessage_loop", t0, n_frames=n_msg)
        if self.closed:
            raise RuntimeError("live window closed")

    def show_rgb(self, rgb_ptr):
        t_pump = time.perf_counter()
        self._pump()
        self.path_log.span("show_rgb", caller_line(), "_pump", t_pump)
        t_draw = time.perf_counter()
        self.opengl32.glDrawPixels(self.width, self.height, GL_RGB, GL_UNSIGNED_BYTE, rgb_ptr)
        self.path_log.span("show_rgb", caller_line(), "glDrawPixels", t_draw)
        t_swap = time.perf_counter()
        self.gdi32.SwapBuffers(self.hdc)
        self.path_log.span("show_rgb", caller_line(), "SwapBuffers", t_swap)
        gap_ms = self.path_log.mark_present()
        self.path_log.write("show_rgb", caller_line(), "present_gap", 0.0, gap_ms=gap_ms)

    def close(self):
        if getattr(self, "glrc", None):
            self.opengl32.wglMakeCurrent(None, None)
            self.opengl32.wglDeleteContext(self.glrc)
            self.glrc = None
        if getattr(self, "hdc", None) and getattr(self, "hwnd", None):
            self.user32.ReleaseDC(self.hwnd, self.hdc)
            self.hdc = None
        if getattr(self, "hwnd", None):
            self.user32.DestroyWindow(self.hwnd)
            self.hwnd = None


def main():
    if sys.version_info < (3, 12):
        raise SystemExit("This runner needs Python 3.12 or newer for Pokka.")
    import numpy as np
    import soxr

    args = parse_args()
    text = load_text(args)
    home = os.path.abspath(args.home)
    if not is_home_ready(home):
        raise SystemExit(f"avatar home is not ready: {home}")
    portrait = resolve_ref(args.ref)
    voice_path = os.path.abspath(args.voice) if args.voice else default_voice_path()

    phrase_samples = int(SAMPLE_RATE * PHRASE_MS / 1000)
    phrase_bytes = phrase_samples * 2
    deadline = time.time() + float(args.time_limit)
    run_start = time.time()
    timing_path = os.path.join(AVATAR_DIR, "logs", "nvidia_live_speech_smoke", "frame_to_window_timing.csv")
    path_log = PathLog(timing_path)
    producer_error = []
    producer_info = {}
    info_ready = threading.Event()
    stop_display = threading.Event()
    shown_count = 0
    held_count = 0
    live = None
    frame_buffer = None

    def check_deadline():
        if time.time() >= deadline:
            raise RuntimeError(f"time limit {args.time_limit} s exceeded")

    def producer():
        nonlocal frame_buffer
        frame_count = 0
        step_count = 0
        speech_chunks = 0
        silent_chunks = 0
        pcm_bytes = 0
        pokka_backend = None
        lib = None
        ctx = None
        sess = None
        try:
            tts, voice = load_pokka_cpu(voice_path, args.max_ref_seconds)
            pokka_backend = tts.backend
            p = home_paths(home)
            lib = AvatarForcingLib(p["dll"])
            ctx = lib.load(p["gguf"], {"backend": args.backend, "overlap": bool(args.overlap)})
            info = lib.info(ctx)
            width = int(info["width"])
            height = int(info["height"])
            fps = int(info["fps"])
            block_frames = int(info["block_frames"])
            frame_bytes = width * height * 3
            session_opts = {
                "live": True,
                "cfg_scale": float(args.cfg_scale),
                "seed": int(args.seed),
                "nfe": int(args.nfe),
                "audio_mode": "raw",
                "live_queue_blocks": 6,
                "live_max_ahead_seconds": 30,
                "live_reanchor_every": 38,
                "live_reanchor_max_defer": 75,
                "live_reanchor_fade": "pixel",
                "live_reanchor_fade_frames": 10,
            }
            sess = lib.open_session(ctx, portrait, session_opts)
            pull_cap = block_frames * 2
            pull_buf = (ctypes.c_uint8 * (pull_cap * frame_bytes))()
            frame_buffer = FrameBuffer(block_frames)
            producer_info.update({
                "width": width,
                "height": height,
                "fps": fps,
                "block_frames": block_frames,
                "frame_bytes": frame_bytes,
            })
            info_ready.set()

            def pull_ready():
                nonlocal frame_count
                pulled = 0
                while True:
                    t_ready = time.perf_counter()
                    ready = lib.frames_ready(sess)
                    path_log.span("pull_ready", caller_line(), "frames_ready", t_ready, ready=ready)
                    if ready <= 0:
                        break
                    t_pull = time.perf_counter()
                    n = lib.pull_frames(ctx, sess, pull_buf, min(ready, pull_cap))
                    path_log.span("pull_ready", caller_line(), "pull_frames", t_pull, ready=ready, n_frames=n)
                    if n <= 0:
                        break
                    t_copy = time.perf_counter()
                    base = ctypes.addressof(pull_buf)
                    held = []
                    for i in range(n):
                        frame = (ctypes.c_uint8 * frame_bytes)()
                        ctypes.memmove(frame, base + i * frame_bytes, frame_bytes)
                        held.append(frame)
                    path_log.span("pull_ready", caller_line(), "copy_batch", t_copy, n_frames=n)
                    frame_buffer.add_pulled(held)
                    frame_count += n
                    pulled += n
                    depth, batches, _done = frame_buffer.snapshot()
                    path_log.write("pull_ready", caller_line(), "buffer_store", 0.0, n_frames=depth, ready=batches)
                path_log.flush()
                return pulled

            def step_one_block():
                nonlocal step_count
                while True:
                    check_deadline()
                    if stop_display.is_set():
                        raise RuntimeError("live window closed")
                    pull_ready()
                    t_step = time.perf_counter()
                    rc = lib.step(ctx, sess)
                    path_log.span("step_one_block", caller_line(), "avatarforcing_session_step", t_step)
                    if rc == AVATARFORCING_LIVE_QUEUE_FULL:
                        pull_ready()
                        continue
                    step_count += 1
                    pull_ready()
                    return rc

            pending = bytearray()

            def feed_phrase(piece):
                nonlocal speech_chunks, silent_chunks, pcm_bytes
                if len(piece) != phrase_bytes:
                    raise RuntimeError(f"phrase is {len(piece)} bytes, expected {phrase_bytes}")
                pcm_bytes += len(piece)
                rms = pcm16_rms_dbfs(piece)
                silent = rms < SILENCE_DBFS
                if silent:
                    silent_chunks += 1
                    step_one_block()
                else:
                    speech_chunks += 1
                    f32 = pcm16_bytes_to_f32(piece)
                    lib.push_phrase(ctx, sess, f32, SAMPLE_RATE, -1)
                    t_stats = time.perf_counter()
                    st = lib.stats(sess)
                    path_log.span("feed_phrase", caller_line(), "stats", t_stats)
                    while st.get("next_frame", 0) + block_frames <= st.get("speech_end", 0):
                        step_one_block()
                        t_stats = time.perf_counter()
                        st = lib.stats(sess)
                        path_log.span("feed_phrase", caller_line(), "stats", t_stats)
                if (speech_chunks + silent_chunks) % 25 == 0:
                    depth, batches, _done = frame_buffer.snapshot()
                    print(
                        f"chunk {speech_chunks + silent_chunks} frames {frame_count} steps {step_count} silent {silent_chunks} speech {speech_chunks} buffer {depth} batches {batches}",
                        flush=True,
                    )

            def take_ready_phrases():
                while len(pending) >= phrase_bytes:
                    piece = bytes(pending[:phrase_bytes])
                    del pending[:phrase_bytes]
                    feed_phrase(piece)

            def push_16k(wav_16k):
                if wav_16k.size == 0:
                    return
                pending.extend(f32_to_s16le(stream_gain_16k(wav_16k)))
                take_ready_phrases()

            resampler = soxr.ResampleStream(POKKA_SAMPLE_RATE, SAMPLE_RATE, 1, dtype="float32")
            emitted = 0
            for pcm in tts.stream(
                text,
                lang="en",
                voice=voice,
                variety="en-US",
                temp=0.25,
                pause_seconds=0,
                paragraph_pause_seconds=0,
            ):
                check_deadline()
                arr = np.asarray(pcm, dtype=np.float32).reshape(-1)
                if not arr.size:
                    continue
                out = resampler.resample_chunk(arr, last=False)
                if out.size:
                    emitted += int(np.asarray(out).size)
                    push_16k(np.asarray(out, dtype=np.float32).reshape(-1))
            flushed = resampler.resample_chunk(np.empty(0, dtype=np.float32), last=True)
            if flushed.size:
                emitted += int(np.asarray(flushed).size)
                push_16k(np.asarray(flushed, dtype=np.float32).reshape(-1))
            if emitted == 0:
                raise RuntimeError("Pokka produced 0 samples")
            if pending:
                pad = phrase_bytes - len(pending)
                if pad:
                    pending.extend(b"\x00" * pad)
                take_ready_phrases()
            if pcm_bytes == 0:
                raise RuntimeError("no 16 kHz PCM entered the model")

            st = lib.stats(sess)
            while st.get("next_frame", 0) < st.get("speech_end", 0):
                step_one_block()
                st = lib.stats(sess)
            drain_deadline = time.time() + 30.0
            while time.time() < drain_deadline:
                pull_ready()
                st = lib.stats(sess)
                if st.get("queued_frames", 0) == 0 and lib.frames_ready(sess) == 0:
                    break
            pull_ready()
            producer_info.update({
                "frames": frame_count,
                "steps": step_count,
                "speech_chunks": speech_chunks,
                "silent_chunks": silent_chunks,
                "pcm_bytes": pcm_bytes,
                "pokka_backend": pokka_backend,
            })
        except Exception as exc:
            producer_error.append(exc)
            info_ready.set()
        finally:
            if frame_buffer is not None:
                frame_buffer.mark_done()
            if sess is not None and lib is not None:
                lib.lib.avatarforcing_session_close(sess)
            if ctx is not None and lib is not None:
                lib.lib.avatarforcing_free(ctx)

    worker = threading.Thread(target=producer, name="nvidia-live-produce", daemon=True)
    worker.start()
    info_ready.wait()
    if producer_error:
        path_log.close()
        raise producer_error[0]

    try:
        live = LiveScreen(producer_info["width"], producer_info["height"], path_log)
        last_frame = None
        started = False
        next_present = None
        while True:
            if producer_error:
                raise producer_error[0]
            depth, batches, produced_done = frame_buffer.snapshot()
            if not started:
                live._pump()
                if batches >= PREFILL_BATCHES or (produced_done and depth > 0):
                    started = True
                    next_present = time.perf_counter()
                    path_log.write("display", caller_line(), "prefill_ready", 0.0, n_frames=depth, ready=batches)
                elif produced_done:
                    break
                else:
                    time.sleep(0.005)
                    continue
            frame = frame_buffer.pop()
            held = 0
            if frame is None:
                if last_frame is None:
                    if produced_done:
                        break
                    time.sleep(0.005)
                    continue
                if produced_done:
                    break
                frame = last_frame
                held = 1
            path_log.frame = shown_count
            t_show = time.perf_counter()
            live.show_rgb(ctypes.addressof(frame))
            path_log.span("display", caller_line(), "show_rgb", t_show, n_frames=depth, ready=batches)
            path_log.write("display", caller_line(), "hold_last" if held else "show_stored", 0.0, n_frames=depth, ready=held)
            last_frame = frame
            shown_count += 1
            if held:
                held_count += 1
            next_present += FRAME_INTERVAL_S
            delay = next_present - time.perf_counter()
            t_wait = time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            path_log.span("display", caller_line(), "pace_40ms", t_wait)
            path_log.flush()
    finally:
        stop_display.set()
        if live is not None:
            live.close()
        worker.join()
        path_log.close()

    if producer_error:
        raise producer_error[0]

    run_end = time.time()
    pcm_bytes = int(producer_info.get("pcm_bytes", 0))
    print(json.dumps({
        "frames": producer_info.get("frames", 0),
        "shown": shown_count,
        "held": held_count,
        "steps": producer_info.get("steps", 0),
        "speech_chunks": producer_info.get("speech_chunks", 0),
        "silent_chunks": producer_info.get("silent_chunks", 0),
        "audio_duration_s": round((pcm_bytes // 2) / float(SAMPLE_RATE), 3) if pcm_bytes else 0.0,
        "text_length": len(text),
        "elapsed_s": round(run_end - run_start, 3),
        "pokka_backend": producer_info.get("pokka_backend"),
        "timing_log": timing_path,
        "prefill_batches": PREFILL_BATCHES,
        "frame_interval_s": FRAME_INTERVAL_S,
    }, indent=2))


if __name__ == "__main__":
    main()

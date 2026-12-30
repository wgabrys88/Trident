"""NVIDIA speech for Trident. Callers use speak().

Pokka runs on the CPU. The whole text is one string. Pokka streams audio, and
each spoken stretch is collected until Pokka's own pause ends it. That whole
16 kHz stretch is pushed into AvatarForcing. Pokka keeps streaming while the
avatar steps. The same 16 kHz PCM stays in memory for playback.
Each raw RGB frame from the model is pulled straight into the buffer the window
paints. There is no staging copy and no extra frame copy. GDI 24-bit DIBs are
BGR, so the window uses WGL and glDrawPixels(GL_RGB) to blit the model bytes
with no channel swap. The model still produces 10-frame batches. Those batches
stay in memory until 4 batches are ready, then frames are shown in order every
40 ms while the GPU keeps producing later batches. If the buffer runs empty, the
last frame is held until the next batch arrives. Window painting runs on its own
thread, started before speech begins, and that thread is pinned to one physical
CPU core. Audio playback runs on its own thread, started once, and that thread
is pinned to a separate physical CPU core. The Windows default playback device
pulls 16 kHz samples on its own clock. That playback thread releases the next
40 ms of the PCM that entered the model only when a new picture frame is shown.
A held last frame does not release more audio. The paint thread does not play
audio. No pygame, no OpenCV, no ffplay, no MP4, and no pixel log. The path keeps
the model RGB bytes.
No TCP server, no HTTP viewer, no browser.
"""
import argparse
import collections
import ctypes
from ctypes import wintypes
import functools
import glob
from datetime import datetime
import hashlib
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
JARVIS_DIR = os.path.dirname(ROOT)
AF_COMMIT = "193d102b91ccc5e8b77d8508749acfc234936228"
AF_SPEED_PATCH = "cfg1-stride2-v2"
AF_GGUF_SHA256 = "273d16016b099627c24153e3f25b02e27669d4f92e0d75762d24607df08a0a1d"
AF_GGUF_BYTES = 703_769_248
AVATARFORCING_ABI = 1
AVATARFORCING_LIVE_QUEUE_FULL = -2
SAMPLE_RATE = 16000
POKKA_SAMPLE_RATE = 24000
POKKA_CPU_THREADS = 2
POKKA_VERSION = "1.2.0"
POKKA_HF_REVISION = "1d01f1defb43f71f35869675f0dd00be3a366ed1"  # bgub/pokka: Pokka 1.1 weights
PREFILL_BATCHES = 4
FRAME_INTERVAL_S = 0.040
SAMPLES_PER_FRAME = int(round(SAMPLE_RATE * FRAME_INTERVAL_S))
USAGE_LOG_FILE = os.path.join(ROOT, "usage_log.csv")
USAGE_LOG_INTERVAL_S = 0.2
_NO_WINDOW = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}


def default_home_dir():
    return os.path.join(ROOT, ".avatar_home")


def _need_venv():
    env = os.path.join(ROOT, ".venv")
    python = os.path.join(env, "Scripts", "python.exe")
    if not os.path.isfile(python):
        raise SystemExit("Run python -B setup_trident.py first.")
    if os.path.normcase(os.path.abspath(sys.prefix)) != os.path.normcase(os.path.abspath(env)):
        raise SystemExit(subprocess.call([python, *sys.orig_argv[1:]]))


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


def gguf_matches(path):
    return (
        os.path.isfile(path)
        and os.path.getsize(path) == AF_GGUF_BYTES
        and sha256_file(path) == AF_GGUF_SHA256
    )


def home_paths(home):
    dll_name = "avatarforcing.dll" if os.name == "nt" else "libavatarforcing.so"
    return {
        "home": home,
        "ready": os.path.join(home, ".ready"),
        "src_dir": os.path.join(home, "src"),
        "build_dir": os.path.join(home, "build"),
        "dll": os.path.join(home, "build", dll_name),
        "gguf": os.path.join(home, "models", "avatarforcing-f16.gguf"),
    }


def is_home_ready(home):
    p = home_paths(home)
    if not (os.path.isfile(p["ready"]) and os.path.isfile(p["dll"]) and os.path.isfile(p["gguf"])):
        return False
    with open(p["ready"], "r", encoding="utf-8") as handle:
        stamp = json.load(handle)
    if stamp.get("commit") != AF_COMMIT or stamp.get("speed_patch") != AF_SPEED_PATCH:
        return False
    return gguf_matches(p["gguf"])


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
        abi_fn = getattr(lib, "avatarforcing_abi_" + "ver" + "sion")
        abi_fn.argtypes = []
        abi_fn.restype = ctypes.c_int
        self._abi_fn = abi_fn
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
        abi = self._abi_fn()
        if abi != AVATARFORCING_ABI:
            raise RuntimeError(f"Unsupported avatarforcing ABI {abi} (expected {AVATARFORCING_ABI})")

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
        import numpy as np
        samples = np.ascontiguousarray(samples_f32, dtype=np.float32).reshape(-1)
        n = int(samples.size)
        if n == 0:
            raise RuntimeError("avatar phrase has no samples")
        c_ptr = samples.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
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
    if any(name == "pokka" or name.startswith("pokka.") for name in sys.modules):
        raise SystemExit("Pokka was imported before the thread cap was set")
    wanted = str(POKKA_CPU_THREADS)
    preset = os.environ.get("RAYON_NUM_THREADS")
    if preset is not None and preset != wanted:
        raise SystemExit(f"RAYON_NUM_THREADS={preset!r} conflicts with Pokka cap {wanted}")
    os.environ["RAYON_NUM_THREADS"] = wanted
    print(f"[pokka] cpu threads capped: RAYON_NUM_THREADS={wanted}", flush=True)
    from importlib import metadata
    have = metadata.version("pokka-tts")
    if have != POKKA_VERSION:
        raise SystemExit(f"pokka-tts {POKKA_VERSION} required, got {have}; run setup_trident.py")
    from pokka.inference.tts import PokkaTTS

    if not os.path.isfile(voice_path):
        raise SystemExit(f"reference wav not found: {voice_path}")
    tts = PokkaTTS.from_pretrained(backend="cpu", revision=POKKA_HF_REVISION)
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


MAX_REF_SECONDS = 5.0
CFG_SCALE = 1.0
SEED = 108
NFE = 3
BACKEND = "cuda"
OVERLAP = True
TIME_LIMIT_S = 1200.0


def parse_args():
    parser = argparse.ArgumentParser(description="Speak text on this NVIDIA computer.")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--say", default=None, help="Text to synthesize")
    src.add_argument("--say-file", default=None, help="UTF-8 text file to synthesize")
    parser.add_argument("--time-limit", type=float, default=TIME_LIMIT_S)
    return parser.parse_args()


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


class PcmMemory:
    def __init__(self):
        self._lock = threading.Lock()
        self._parts = []
        self.done = False

    def append(self, wav_16k):
        import numpy as np

        samples = np.ascontiguousarray(wav_16k, dtype=np.float32).reshape(-1)
        with self._lock:
            self._parts.append(samples)

    def mark_done(self):
        with self._lock:
            self.done = True

    def snapshot(self):
        import numpy as np

        with self._lock:
            if self._parts:
                pcm = np.concatenate(self._parts)
            else:
                pcm = np.zeros(0, dtype=np.float32)
            return pcm, self.done


class ShownFrames:
    def __init__(self):
        self._lock = threading.Lock()
        self.n = 0
        self.done = False
        self.changed = threading.Event()

    def add(self):
        with self._lock:
            self.n += 1
        self.changed.set()

    def mark_done(self):
        with self._lock:
            self.done = True
        self.changed.set()

    def snapshot(self):
        with self._lock:
            return self.n, self.done


class PlayQueue:
    def __init__(self):
        self._lock = threading.Lock()
        self._pcm = None
        self._offset = 0

    def push(self, samples):
        import numpy as np

        chunk = np.ascontiguousarray(samples, dtype=np.float32).reshape(-1)
        if chunk.size == 0:
            return
        with self._lock:
            if self._pcm is None or self._offset >= int(self._pcm.size):
                self._pcm = chunk
                self._offset = 0
            else:
                self._pcm = np.concatenate((self._pcm[self._offset :], chunk))
                self._offset = 0

    def pull(self, n):
        import numpy as np

        out = np.zeros(n, dtype=np.float32)
        with self._lock:
            if self._pcm is None:
                return out
            available = int(self._pcm.size) - self._offset
            take = n if available >= n else available
            if take:
                out[:take] = self._pcm[self._offset : self._offset + take]
                self._offset += take
            return out

    def remaining(self):
        with self._lock:
            if self._pcm is None:
                return 0
            return int(self._pcm.size) - self._offset


def physical_core_masks():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetLogicalProcessorInformationEx.argtypes = [
        ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.GetLogicalProcessorInformationEx.restype = wintypes.BOOL
    length = wintypes.DWORD(0)
    kernel32.GetLogicalProcessorInformationEx(0, None, ctypes.byref(length))
    if ctypes.get_last_error() != 122:
        raise RuntimeError(f"GetLogicalProcessorInformationEx size query failed: {ctypes.get_last_error()}")
    buf = (ctypes.c_byte * length.value)()
    if not kernel32.GetLogicalProcessorInformationEx(0, ctypes.byref(buf), ctypes.byref(length)):
        raise RuntimeError(f"GetLogicalProcessorInformationEx failed: {ctypes.get_last_error()}")
    raw = bytes(buf)
    masks = []
    offset = 0
    while offset < length.value:
        size = int.from_bytes(raw[offset + 4:offset + 8], "little")
        group_count = int.from_bytes(raw[offset + 30:offset + 32], "little")
        if group_count != 1:
            raise RuntimeError(f"physical core group count must be 1, got {group_count}")
        masks.append(int.from_bytes(raw[offset + 32:offset + 40], "little"))
        offset += size
    if len(masks) < 3:
        raise RuntimeError("need at least three physical CPU cores to pin the paint and audio threads")
    return masks


def pin_current_thread_to_physical_core(core_index):
    masks = physical_core_masks()
    mask = masks[core_index]
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentThread.restype = wintypes.HANDLE
    kernel32.SetThreadAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
    kernel32.SetThreadAffinityMask.restype = ctypes.c_size_t
    previous = kernel32.SetThreadAffinityMask(kernel32.GetCurrentThread(), mask)
    if previous == 0:
        raise RuntimeError(f"SetThreadAffinityMask failed: {ctypes.get_last_error()}")
    return mask


class FramePool:
    def __init__(self, frame_bytes):
        self.frame_bytes = int(frame_bytes)
        self._free = []
        self._held = []
        self._lock = threading.Lock()

    def acquire(self):
        with self._lock:
            if self._free:
                return self._free.pop()
            slot = (ctypes.c_uint8 * self.frame_bytes)()
            self._held.append(slot)
            return slot

    def release(self, slot):
        with self._lock:
            self._free.append(slot)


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
        ("nFmt", wintypes.WORD),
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
    def __init__(self, width, height):
        self.width = int(width)
        self.height = int(height)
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
        pfd.nFmt = 1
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
        msg = MSG()
        while self.user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_REMOVE):
            if msg.message == WM_QUIT:
                self.closed = True
                break
            self.user32.TranslateMessage(ctypes.byref(msg))
            self.user32.DispatchMessageW(ctypes.byref(msg))
        if self.closed:
            raise RuntimeError("live window closed")

    def show_rgb(self, rgb_ptr):
        self._pump()
        self.opengl32.glDrawPixels(self.width, self.height, GL_RGB, GL_UNSIGNED_BYTE, rgb_ptr)
        self.gdi32.SwapBuffers(self.hdc)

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


class UsageLogger:
    """Writes total system CPU and NVIDIA GPU 0 usage to USAGE_LOG_FILE."""

    def __init__(self):
        self.stop_event = threading.Event()
        self.error = None
        self.thread = None
        self.file = None
        self.nvml = None

    @staticmethod
    def check_nvml(rc, name):
        if rc != 0:
            raise RuntimeError(f"usage log: {name} failed with NVML error code {rc}")

    def cpu_times(self):
        idle, kernel, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
        if not self.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            raise RuntimeError(f"usage log: GetSystemTimes failed: {ctypes.WinError(ctypes.get_last_error())}")
        return tuple((t.dwHighDateTime << 32) | t.dwLowDateTime for t in (idle, kernel, user))

    def start(self):
        if self.thread is not None:
            raise RuntimeError("usage log is already running")
        nvml_paths = [
            os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvml.dll"),
            os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "NVIDIA Corporation", "NVSMI", "nvml.dll"),
        ]
        nvml_path = next((path for path in nvml_paths if os.path.isfile(path)), None)
        if nvml_path is None:
            raise RuntimeError("usage log: NVIDIA NVML library nvml.dll not found in: " + "; ".join(nvml_paths))

        class NvmlUtilization(ctypes.Structure):
            _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]

        try:
            nvml = ctypes.WinDLL(nvml_path)
            nvml.nvmlInit_v2.argtypes = []
            nvml.nvmlInit_v2.restype = ctypes.c_int
            nvml.nvmlShutdown.argtypes = []
            nvml.nvmlShutdown.restype = ctypes.c_int
            nvml.nvmlDeviceGetHandleByIndex_v2.argtypes = [ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p)]
            nvml.nvmlDeviceGetHandleByIndex_v2.restype = ctypes.c_int
            nvml.nvmlDeviceGetUtilizationRates.argtypes = [ctypes.c_void_p, ctypes.POINTER(NvmlUtilization)]
            nvml.nvmlDeviceGetUtilizationRates.restype = ctypes.c_int
        except (OSError, AttributeError) as exc:
            raise RuntimeError(f"usage log: cannot load NVIDIA NVML from {nvml_path}: {exc}") from exc

        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.kernel32.GetSystemTimes.argtypes = [ctypes.POINTER(wintypes.FILETIME)] * 3
        self.kernel32.GetSystemTimes.restype = wintypes.BOOL

        self.check_nvml(nvml.nvmlInit_v2(), "nvmlInit_v2")
        self.nvml = nvml
        try:
            self.gpu = ctypes.c_void_p()
            self.check_nvml(nvml.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(self.gpu)), "nvmlDeviceGetHandleByIndex_v2(0)")
            self.utilization = NvmlUtilization()
            self.check_nvml(nvml.nvmlDeviceGetUtilizationRates(self.gpu, ctypes.byref(self.utilization)), "nvmlDeviceGetUtilizationRates")
            self.previous_cpu = self.cpu_times()
            try:
                self.file = open(USAGE_LOG_FILE, "w", encoding="ascii", newline="\n")
            except OSError as exc:
                raise RuntimeError(f"usage log: cannot write {USAGE_LOG_FILE} (close it in Excel or any other program): {exc}") from exc
            self.file.write("timestamp,cpu_pct,gpu_pct\n")
            self.file.flush()
            self.stop_event.clear()
            self.error = None
            thread = threading.Thread(target=self.run, name="usage-log", daemon=True)
            thread.start()
            self.thread = thread
        except BaseException:
            self.close()
            raise

    def run(self):
        try:
            next_sample = time.perf_counter() + USAGE_LOG_INTERVAL_S
            while not self.stop_event.wait(max(0.0, next_sample - time.perf_counter())):
                current = self.cpu_times()
                idle, kernel, user = (now - before for now, before in zip(current, self.previous_cpu))
                self.previous_cpu = current
                total = kernel + user  # kernel time includes idle time
                cpu = 100.0 * (total - idle) / total if total > 0 else 0.0
                self.check_nvml(self.nvml.nvmlDeviceGetUtilizationRates(self.gpu, ctypes.byref(self.utilization)), "nvmlDeviceGetUtilizationRates")
                stamp = datetime.now().isoformat(timespec="milliseconds")
                self.file.write(f"{stamp},{cpu:.1f},{self.utilization.gpu}\n")
                self.file.flush()
                next_sample += USAGE_LOG_INTERVAL_S
                now = time.perf_counter()
                if next_sample < now:
                    next_sample = now + USAGE_LOG_INTERVAL_S
        except BaseException as exc:
            self.error = exc
            print(f"usage log stopped by an error: {exc}", file=sys.stderr, flush=True)

    def close(self):
        try:
            if self.file is not None:
                try:
                    self.file.flush()
                finally:
                    self.file.close()
                    self.file = None
        finally:
            if self.nvml is not None:
                nvml, self.nvml = self.nvml, None
                self.check_nvml(nvml.nvmlShutdown(), "nvmlShutdown")

    def stop(self, raise_error=True):
        self.stop_event.set()
        try:
            if self.thread is not None:
                self.thread.join()
        finally:
            self.thread = None
            self.close()
        if raise_error and self.error is not None:
            raise RuntimeError(f"usage log failed: {self.error}") from self.error


USAGE_LOGGER = UsageLogger()


def with_usage_log(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        USAGE_LOGGER.start()
        try:
            result = fn(*args, **kwargs)
        except BaseException:
            try:
                USAGE_LOGGER.stop(raise_error=False)
            except Exception as exc:
                print(f"usage log cleanup failed: {exc}", file=sys.stderr, flush=True)
            raise
        try:
            return result
        finally:
            USAGE_LOGGER.stop()
    return wrapper


@with_usage_log
def speak(text, time_limit=TIME_LIMIT_S):
    """Speak text on this NVIDIA computer: Pokka on CPU, avatar on GPU, window and speakers."""
    py_info = getattr(sys, "ver" + "sion_info")
    if py_info < (3, 12):
        raise SystemExit("This runner needs Python 3.12 or newer for Pokka.")
    import numpy as np
    import soxr

    text = str(text).strip()
    if not text:
        raise SystemExit("text is empty")
    home = os.path.abspath(default_home_dir())
    if not is_home_ready(home):
        raise SystemExit(f"avatar home is not ready: {home}")
    portrait = resolve_ref(None)
    voice_path = default_voice_path()

    deadline = time.time() + float(time_limit)
    producer_error = []
    paint_error = []
    audio_error = []
    producer_info = {}
    info_ready = threading.Event()
    paint_ready = threading.Event()
    audio_ready = threading.Event()
    stop_display = threading.Event()
    live = None
    frame_buffer = None
    frame_pool = None
    pcm_memory = PcmMemory()
    shown_frames = ShownFrames()
    play_queue = PlayQueue()

    def check_deadline():
        if time.time() >= deadline:
            raise RuntimeError(f"time limit {time_limit} s exceeded")

    def producer():
        nonlocal frame_buffer, frame_pool
        pcm_samples = 0
        lib = None
        ctx = None
        sess = None
        try:
            tts, voice = load_pokka_cpu(voice_path, MAX_REF_SECONDS)
            p = home_paths(home)
            lib = AvatarForcingLib(p["dll"])
            ctx = lib.load(p["gguf"], {"backend": BACKEND, "overlap": OVERLAP})
            info = lib.info(ctx)
            width = int(info["width"])
            height = int(info["height"])
            block_frames = int(info["block_frames"])
            frame_bytes = width * height * 3
            session_opts = {
                "live": True,
                "cfg_scale": float(CFG_SCALE),
                "seed": int(SEED),
                "nfe": int(NFE),
                "audio_mode": "raw",
                "live_queue_blocks": 6,
                "live_max_ahead_seconds": 30,
                "live_reanchor_every": 38,
                "live_reanchor_max_defer": 75,
                "live_reanchor_fade": "pixel",
                "live_reanchor_fade_frames": 10,
            }
            sess = lib.open_session(ctx, portrait, session_opts)
            frame_pool = FramePool(frame_bytes)
            frame_buffer = FrameBuffer(block_frames)
            producer_info.update({
                "width": width,
                "height": height,
            })
            info_ready.set()
            paint_ready.wait()
            audio_ready.wait()
            if paint_error:
                raise paint_error[0]
            if audio_error:
                raise audio_error[0]

            def pull_ready():
                held = []
                while True:
                    ready = lib.frames_ready(sess)
                    if ready <= 0:
                        break
                    slot = frame_pool.acquire()
                    n = lib.pull_frames(ctx, sess, slot, 1)
                    if n <= 0:
                        frame_pool.release(slot)
                        break
                    held.append(slot)
                if held:
                    frame_buffer.add_pulled(held)

            def step_one_block():
                while True:
                    check_deadline()
                    if stop_display.is_set():
                        raise RuntimeError("live window closed")
                    pull_ready()
                    rc = lib.step(ctx, sess)
                    if rc == AVATARFORCING_LIVE_QUEUE_FULL:
                        pull_ready()
                        continue
                    pull_ready()
                    return rc

            def resample_stretch(parts_24k):
                resampler = soxr.ResampleStream(POKKA_SAMPLE_RATE, SAMPLE_RATE, 1, dtype="float32")
                out_parts = []
                for part in parts_24k:
                    out = resampler.resample_chunk(part, last=False)
                    if out.size:
                        out_parts.append(np.asarray(out, dtype=np.float32).reshape(-1))
                flushed = resampler.resample_chunk(np.empty(0, dtype=np.float32), last=True)
                if flushed.size:
                    out_parts.append(np.asarray(flushed, dtype=np.float32).reshape(-1))
                if not out_parts:
                    raise RuntimeError("spoken stretch produced 0 samples at 16 kHz")
                return np.concatenate(out_parts)

            def push_spoken_stretch(parts_24k):
                nonlocal pcm_samples
                wav_16k = resample_stretch(parts_24k)
                pcm_samples += int(wav_16k.size)
                pcm_memory.append(wav_16k)
                lib.push_phrase(ctx, sess, wav_16k, SAMPLE_RATE, -1)
                st = lib.stats(sess)
                while st.get("next_frame", 0) + block_frames <= st.get("speech_end", 0):
                    step_one_block()
                    st = lib.stats(sess)

            stretch_queue = queue.Queue()
            speech_error = []
            speech_stop = threading.Event()
            stretch_end = object()

            def finish_stretch(parts_24k):
                stretch_queue.put(parts_24k)

            def speech_worker():
                stretch = []
                try:
                    for pcm in tts.stream(
                        text,
                        lang="en",
                        voice=voice,
                        variety="en-US",
                        temp=0.25,
                    ):
                        check_deadline()
                        if speech_stop.is_set() or stop_display.is_set():
                            raise RuntimeError("live window closed")
                        arr = np.asarray(pcm, dtype=np.float32).reshape(-1)
                        if not arr.size:
                            continue
                        pause = not np.any(arr)
                        if pause:
                            if stretch:
                                finish_stretch(stretch)
                                stretch = []
                            continue
                        stretch.append(arr)
                    if stretch:
                        finish_stretch(stretch)
                except Exception as exc:
                    speech_error.append(exc)
                finally:
                    stretch_queue.put(stretch_end)

            speech_thread = threading.Thread(target=speech_worker, name="nvidia-live-speech", daemon=True)
            speech_thread.start()
            try:
                while True:
                    check_deadline()
                    if stop_display.is_set():
                        raise RuntimeError("live window closed")
                    if speech_error:
                        raise speech_error[0]
                    try:
                        item = stretch_queue.get(timeout=0.05)
                    except queue.Empty:
                        pull_ready()
                        continue
                    if item is stretch_end:
                        break
                    push_spoken_stretch(item)
                if speech_error:
                    raise speech_error[0]
                if pcm_samples == 0:
                    raise RuntimeError("no 16 kHz PCM entered the model")
            finally:
                speech_stop.set()
                speech_thread.join()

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
        except Exception as exc:
            producer_error.append(exc)
            info_ready.set()
        finally:
            pcm_memory.mark_done()
            if frame_buffer is not None:
                frame_buffer.mark_done()
            if sess is not None and lib is not None:
                lib.lib.avatarforcing_session_close(sess)
            if ctx is not None and lib is not None:
                lib.lib.avatarforcing_free(ctx)

    def paint():
        nonlocal live
        try:
            pin_current_thread_to_physical_core(-1)
            live = LiveScreen(producer_info["width"], producer_info["height"])
            paint_ready.set()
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
                    elif produced_done:
                        break
                    else:
                        time.sleep(0.005)
                        continue
                frame = frame_buffer.pop()
                held = False
                if frame is None:
                    if last_frame is None:
                        if produced_done:
                            break
                        time.sleep(0.005)
                        continue
                    if produced_done:
                        break
                    frame = last_frame
                    held = True
                elif last_frame is not None and last_frame is not frame:
                    frame_pool.release(last_frame)
                live.show_rgb(ctypes.addressof(frame))
                if not held:
                    shown_frames.add()
                last_frame = frame
                next_present += FRAME_INTERVAL_S
                delay = next_present - time.perf_counter()
                if delay > 0:
                    time.sleep(delay)
        except Exception as exc:
            paint_error.append(exc)
            paint_ready.set()
        finally:
            shown_frames.mark_done()
            stop_display.set()
            if live is not None:
                live.close()

    def play_audio():
        try:
            import sounddevice as sd

            pin_current_thread_to_physical_core(-2)

            def on_audio(outdata, frames, time_info, status):
                outdata[:, 0] = play_queue.pull(frames)

            audio_ready.set()
            while True:
                if producer_error:
                    raise producer_error[0]
                if paint_error:
                    raise paint_error[0]
                if stop_display.is_set():
                    return
                depth, batches, produced_done = frame_buffer.snapshot()
                pcm, pcm_done = pcm_memory.snapshot()
                if (batches >= PREFILL_BATCHES or (produced_done and depth > 0)) and pcm.size:
                    break
                if produced_done and pcm_done and pcm.size == 0:
                    return
                time.sleep(0.005)
            stream = sd.OutputStream(
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="float32",
                callback=on_audio,
            )
            stream.start()
            queued = 0
            try:
                while True:
                    if producer_error:
                        raise producer_error[0]
                    if paint_error:
                        raise paint_error[0]
                    shown, shown_done = shown_frames.snapshot()
                    pcm, pcm_done = pcm_memory.snapshot()
                    target = shown * SAMPLES_PER_FRAME
                    if target > int(pcm.size):
                        target = int(pcm.size)
                    if shown_done and pcm_done:
                        target = int(pcm.size)
                    if target > queued:
                        play_queue.push(pcm[queued:target])
                        queued = target
                    if shown_done and pcm_done and queued >= int(pcm.size) and play_queue.remaining() == 0:
                        break
                    shown_frames.changed.clear()
                    shown_frames.changed.wait(0.001)
            finally:
                stream.stop()
                stream.close()
        except Exception as exc:
            audio_error.append(exc)
            audio_ready.set()

    worker = threading.Thread(target=producer, name="nvidia-live-produce", daemon=True)
    worker.start()
    info_ready.wait()
    if producer_error:
        raise producer_error[0]

    painter = threading.Thread(target=paint, name="nvidia-live-paint", daemon=True)
    audio = threading.Thread(target=play_audio, name="nvidia-live-audio", daemon=True)
    painter.start()
    audio.start()
    paint_ready.wait()
    audio_ready.wait()
    painter.join()
    audio.join()
    worker.join()

    if paint_error:
        raise paint_error[0]
    if audio_error:
        raise audio_error[0]
    if producer_error:
        raise producer_error[0]


if __name__ == "__main__":
    _need_venv()
    args = parse_args()
    speak(load_text(args), time_limit=args.time_limit)

"""NVIDIA persistent speech body for Trident. Callers use speak().

The body warms up once at start in two levels: Level 1 loads Pokka (CPU,
2 threads) and AvatarForcing (CUDA, single pass cfg 1.0, stride-2 full res,
nfe 3). Level 2 encodes reference.wav into an in-RAM voice latent, opens the
persistent AvatarForcing session, starts the core-pinned paint (core -1, WGL
glDrawPixels RGB) and audio (core -2, persistent sounddevice OutputStream)
threads, and steps one 10-frame warm-up block so the portrait is live before
BODY_READY. The face window opens in idle and stays open for the whole body
life. During silence the producer steps AvatarForcing with no phrase so the
face keeps closed-mouth idle motion at 5 fps, then ramps into and out of
speech. Mind scripts run as separate child
processes and call speak() over a local Win32 Named Pipe
(multiprocessing.connection AF_PIPE, JSON framing).
Standalone helpers.py --say starts the same body, speaks, and keeps the window
open in idle until the window is closed or Ctrl-C.
No TCP server, no HTTP viewer, no browser.
"""
import argparse
import collections
import ctypes
from ctypes import wintypes
from datetime import datetime
import glob
import hashlib
import json
from multiprocessing import AuthenticationError
from multiprocessing.connection import Client, Listener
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
PREFILL_BATCHES = 2
FIRST_FLUSH_S = 0.24
FLUSH_S = 0.40
MAX_PAUSE_SECONDS = 0.40
INTERIOR_SILENCE_MAX_S = 0.40
INTERIOR_SILENCE_KEEP_S = 0.28
INTERIOR_SILENCE_THRESH = 0.0015
FRAME_INTERVAL_S = 0.040
SAMPLES_PER_FRAME = int(round(SAMPLE_RATE * FRAME_INTERVAL_S))
IDLE_LEAD_FRAMES = 10
IDLE_HOLD_TICKS = 5
IDLE_RAMP_UP = (5, 4, 3, 2, 1)
IDLE_RAMP_DOWN = (1, 2, 3, 4, 5)
IDLE_RETURN_AFTER_FADE = (2, 3, 4, 5)
USAGE_LOG_FILE = os.path.join(ROOT, "usage_log.csv")
USAGE_LOG_INTERVAL_S = 0.2
_NO_WINDOW = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def default_home_dir():
    return os.path.join(ROOT, ".avatar_home")


FACE_LANDMARKER_SHA256 = "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
FACE_LANDMARKER_BYTES = 3_758_596


def face_landmarker_path(home=None):
    home = default_home_dir() if home is None else home
    return os.path.join(home, "models", "face_landmarker.task")


def is_face_landmarker_ready(home=None):
    path = face_landmarker_path(home)
    return (
        os.path.isfile(path)
        and os.path.getsize(path) == FACE_LANDMARKER_BYTES
        and sha256_file(path) == FACE_LANDMARKER_SHA256
    )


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
        raise RuntimeError(f"portrait not found: {path}")
    width, height = portrait_size(path)
    if (width, height) != (512, 512):
        raise RuntimeError(f"portrait must be 512x512, got {width}x{height}: {path}")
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
        abi_fn = lib.avatarforcing_abi_version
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
        if rc < 0:
            raise RuntimeError(f"avatarforcing_session_push_phrase failed (rc={rc}): {self.last_error(ctx)}")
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


def load_pokka_model():
    if any(name == "pokka" or name.startswith("pokka.") for name in sys.modules):
        raise RuntimeError("Pokka was imported before the thread cap was set")
    wanted = str(POKKA_CPU_THREADS)
    preset = os.environ.get("RAYON_NUM_THREADS")
    if preset is not None and preset != wanted:
        raise RuntimeError(f"RAYON_NUM_THREADS={preset!r} conflicts with Pokka cap {wanted}")
    os.environ["RAYON_NUM_THREADS"] = wanted
    print(f"[pokka] cpu threads capped: RAYON_NUM_THREADS={wanted}", flush=True)
    from importlib import metadata
    have = metadata.version("pokka-tts")
    if have != POKKA_VERSION:
        raise RuntimeError(f"pokka-tts {POKKA_VERSION} required, got {have}; run setup_trident.py")
    from pokka.inference.tts import PokkaTTS

    tts = PokkaTTS.from_pretrained(backend="cpu", revision=POKKA_HF_REVISION)
    resolved = str(tts.backend)
    engine_backend = str(tts.model.engine.backend)
    if resolved != "cpu" or engine_backend != "cpu":
        raise RuntimeError(
            f"Pokka CPU backend required, got tts.backend={resolved!r} engine.backend={engine_backend!r}"
        )
    sample_rate = int(PokkaTTS.SAMPLE_RATE)
    if sample_rate != POKKA_SAMPLE_RATE:
        raise RuntimeError(f"Pokka sample rate must be {POKKA_SAMPLE_RATE}, got {sample_rate}")
    return tts


def encode_pokka_voice(tts, voice_path, max_ref_seconds):
    if not os.path.isfile(voice_path):
        raise RuntimeError(f"reference wav not found: {voice_path}")
    seconds = float(max_ref_seconds)
    if seconds <= 0:
        raise RuntimeError("max_ref_seconds must be positive")
    return tts.encode_voice(voice_path, max_seconds=seconds)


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
    src.add_argument("--say", action="append", default=None, help="Text to synthesize (repeatable)")
    src.add_argument("--say-file", default=None, help="UTF-8 text file to synthesize")
    src.add_argument("--serve-body", action="store_true", help="Run the persistent speech body server")
    parser.add_argument("--time-limit", type=float, default=TIME_LIMIT_S)
    return parser.parse_args()


class FrameBuffer:
    def __init__(self, block_frames):
        self.block_frames = int(block_frames)
        self._lock = threading.Lock()
        self._frames = collections.deque()
        self.speech_frames = 0
        self.speech_done = False
        self.produced_done = False

    def add_pulled(self, frames):
        n_speech = sum(1 for _, tag in frames if tag == "speech")
        with self._lock:
            self._frames.extend(frames)
            self.speech_frames += n_speech

    def mark_speech_done(self):
        with self._lock:
            self.speech_done = True

    def reset_utterance(self):
        with self._lock:
            self.speech_frames = 0
            self.speech_done = False

    def mark_done(self):
        with self._lock:
            self.produced_done = True

    def snapshot(self):
        with self._lock:
            next_tag = self._frames[0][1] if self._frames else None
            speech_queued = any(tag == "speech" for _, tag in self._frames)
            return len(self._frames), self.speech_frames, self.speech_done, self.produced_done, next_tag, speech_queued

    def pop(self):
        with self._lock:
            if self._frames:
                return self._frames.popleft()
            return None


class PcmMemory:
    def __init__(self):
        self._lock = threading.Lock()
        self._parts = []
        self._total = 0
        self._read_idx = 0
        self.done = False

    def append(self, wav_16k):
        import numpy as np

        samples = np.ascontiguousarray(wav_16k, dtype=np.float32).reshape(-1)
        if not samples.size:
            return
        with self._lock:
            self._parts.append((self._total, samples))
            self._total += int(samples.size)

    def mark_done(self):
        with self._lock:
            self.done = True

    def total_and_done(self):
        with self._lock:
            return self._total, self.done

    def read_slice(self, start, end):
        import numpy as np

        with self._lock:
            hi = end if end < self._total else self._total
            if hi <= start:
                return np.zeros(0, dtype=np.float32)
            idx = self._read_idx
            if idx >= len(self._parts) or self._parts[idx][0] > start:
                idx = 0
            while idx < len(self._parts) and self._parts[idx][0] + int(self._parts[idx][1].size) <= start:
                idx += 1
            self._read_idx = idx
            out = []
            j = idx
            while j < len(self._parts):
                offset, arr = self._parts[j]
                if offset >= hi:
                    break
                part_end = offset + int(arr.size)
                lo_i = start - offset if start > offset else 0
                hi_i = hi - offset if hi < part_end else int(arr.size)
                out.append(arr[lo_i:hi_i])
                j += 1
            if len(out) == 1:
                return out[0]
            return np.concatenate(out)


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


class InteriorSilenceCap:
    """Shorten interior near-silence so sentence holes stay under 0.6 s."""

    def __init__(
        self,
        sample_rate,
        max_s=INTERIOR_SILENCE_MAX_S,
        keep_s=INTERIOR_SILENCE_KEEP_S,
        thresh=INTERIOR_SILENCE_THRESH,
    ):
        self.sample_rate = int(sample_rate)
        self.max_n = max(1, int(round(max_s * self.sample_rate)))
        self.keep_n = max(1, int(round(keep_s * self.sample_rate)))
        self.thresh = float(thresh)
        self._silence = []

    def _take_silence(self):
        import numpy as np

        if not self._silence:
            return np.zeros(0, dtype=np.float32)
        sil = np.concatenate(self._silence)
        self._silence = []
        if int(sil.size) > self.max_n:
            sil = sil[: self.keep_n]
        return sil

    def push(self, wav):
        import numpy as np

        samples = np.ascontiguousarray(wav, dtype=np.float32).reshape(-1)
        if samples.size == 0:
            return samples
        out = []
        silent = np.abs(samples) < self.thresh
        start = 0
        n = int(samples.size)
        while start < n:
            flag = bool(silent[start])
            end = start + 1
            while end < n and bool(silent[end]) == flag:
                end += 1
            chunk = samples[start:end]
            if flag:
                self._silence.append(chunk)
            else:
                kept = self._take_silence()
                if kept.size:
                    out.append(kept)
                out.append(chunk)
            start = end
        if not out:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(out)

    def finish(self):
        return self._take_silence()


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


def load_texts(args):
    if args.say is not None:
        texts = [str(item).strip() for item in args.say]
    else:
        texts = [open(args.say_file, "r", encoding="utf-8").read().strip()]
    if not texts or any(not item for item in texts):
        raise SystemExit("text is empty")
    return texts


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
WM_PAINT = 0x000F
WM_ERASEBKGND = 0x0014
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


class PAINTSTRUCT(ctypes.Structure):
    _fields_ = [
        ("hdc", wintypes.HDC),
        ("fErase", wintypes.BOOL),
        ("rcPaint", wintypes.RECT),
        ("fRestore", wintypes.BOOL),
        ("fIncUpdate", wintypes.BOOL),
        ("rgbReserved", ctypes.c_byte * 32),
    ]


class PoseLock:
    """Undo the live block pose walk on the frames the window shows.

    AvatarForcing steady blocks keep lip-sync, and they also walk head scale
    and head y a little on every 10-frame speech block. A reanchor resets that
    walk by replacing the block with a primer, and the primer weakens the
    mouth. This lock leaves the generated mouth alone: it maps each shown
    frame back to the eye pose of the first idle frame.
    """

    def __init__(self, model_path, width, height):
        import cv2
        import mediapipe as mp
        from mediapipe.tasks.python import vision
        from mediapipe.tasks.python.core.base_options import BaseOptions

        if not os.path.isfile(model_path):
            raise RuntimeError(f"face landmarker not found: {model_path}")
        self.cv2 = cv2
        self.mp = mp
        self.width = int(width)
        self.height = int(height)
        options = vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=model_path),
            running_mode=vision.RunningMode.IMAGE,
            num_faces=1,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False,
        )
        self.landmarker = vision.FaceLandmarker.create_from_options(options)
        self.ref_left = None
        self.ref_right = None

    def _eyes(self, rgb):
        import numpy as np

        result = self.landmarker.detect(self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb))
        if not result.face_landmarks:
            raise RuntimeError("pose lock found no face")
        lm = result.face_landmarks[0]
        left = np.array([lm[33].x * self.width, lm[33].y * self.height], dtype=np.float32)
        right = np.array([lm[263].x * self.width, lm[263].y * self.height], dtype=np.float32)
        return left, right

    def lock_into(self, src_u8, dst_u8):
        import numpy as np

        rgb = np.ascontiguousarray(src_u8.reshape(self.height, self.width, 3))
        left, right = self._eyes(rgb)
        if self.ref_left is None:
            self.ref_left = left
            self.ref_right = right
            np.copyto(dst_u8, src_u8)
            return
        src = np.stack((left, right))
        dst = np.stack((self.ref_left, self.ref_right))
        matrix, _inliers = self.cv2.estimateAffinePartial2D(src, dst, method=self.cv2.LMEDS)
        if matrix is None:
            raise RuntimeError("pose lock transform failed")
        warped = self.cv2.warpAffine(
            rgb,
            matrix,
            (self.width, self.height),
            flags=self.cv2.INTER_LINEAR,
            borderMode=self.cv2.BORDER_REPLICATE,
        )
        np.copyto(dst_u8, warped.reshape(-1))

    def close(self):
        self.landmarker.close()


class LiveScreen:
    def __init__(self, width, height):
        self.width = int(width)
        self.height = int(height)
        self.closed = False
        self.hwnd = None
        self.hdc = None
        self.glrc = None
        self.class_registered = False
        self._last_rgb_ptr = 0
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.opengl32 = ctypes.WinDLL("opengl32", use_last_error=True)
        self._bind()
        try:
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
            self.class_registered = True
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
        except BaseException:
            self.close()
            raise

    def _bind(self):
        user32 = self.user32
        gdi32 = self.gdi32
        kernel32 = self.kernel32
        opengl32 = self.opengl32
        user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.DefWindowProcW.restype = LRESULT
        user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
        user32.RegisterClassW.restype = wintypes.ATOM
        user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, wintypes.HINSTANCE]
        user32.UnregisterClassW.restype = wintypes.BOOL
        user32.BeginPaint.argtypes = [wintypes.HWND, ctypes.POINTER(PAINTSTRUCT)]
        user32.BeginPaint.restype = wintypes.HDC
        user32.EndPaint.argtypes = [wintypes.HWND, ctypes.POINTER(PAINTSTRUCT)]
        user32.EndPaint.restype = wintypes.BOOL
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
        if msg == WM_ERASEBKGND:
            return 1
        if msg == WM_PAINT:
            ps = PAINTSTRUCT()
            self.user32.BeginPaint(hwnd, ctypes.byref(ps))
            if self._last_rgb_ptr and self.glrc is not None and self.hdc is not None:
                self.opengl32.glDrawPixels(self.width, self.height, GL_RGB, GL_UNSIGNED_BYTE, self._last_rgb_ptr)
                self.gdi32.SwapBuffers(self.hdc)
            self.user32.EndPaint(hwnd, ctypes.byref(ps))
            return 0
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
        self._last_rgb_ptr = rgb_ptr
        self.opengl32.glDrawPixels(self.width, self.height, GL_RGB, GL_UNSIGNED_BYTE, rgb_ptr)
        self.gdi32.SwapBuffers(self.hdc)

    def close(self):
        self._last_rgb_ptr = 0
        if self.glrc is not None:
            self.opengl32.wglMakeCurrent(None, None)
            self.opengl32.wglDeleteContext(self.glrc)
            self.glrc = None
        if self.hdc is not None and self.hwnd is not None:
            self.user32.ReleaseDC(self.hwnd, self.hdc)
            self.hdc = None
        if self.hwnd is not None:
            self.user32.DestroyWindow(self.hwnd)
            self.hwnd = None
        if self.class_registered:
            self.user32.UnregisterClassW(self.class_name, self.hinstance)
            self.class_registered = False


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


def _ignore_fatal(exc):
    return


class SpeechState:
    def __init__(self, speech_id, text, time_limit):
        self.speech_id = int(speech_id)
        self.text = text
        self.time_limit = float(time_limit)
        self.deadline = time.time() + self.time_limit
        self.pcm = PcmMemory()
        self.shown = ShownFrames()
        self.audio_done = threading.Event()
        self.error = None


class PersistentBody:
    def __init__(self, on_fatal=_ignore_fatal):
        if sys.version_info < (3, 12):
            raise RuntimeError("This runner needs Python 3.12 or newer for Pokka.")
        self.home = os.path.abspath(default_home_dir())
        if not is_home_ready(self.home):
            raise RuntimeError(f"avatar home is not ready: {self.home}")
        if not is_face_landmarker_ready(self.home):
            raise RuntimeError(f"face landmarker is not ready: {face_landmarker_path(self.home)}")
        self.portrait = resolve_ref(None)
        self.voice_path = default_voice_path()
        if not os.path.isfile(self.voice_path):
            raise RuntimeError(f"reference wav not found: {self.voice_path}")

        self._on_fatal = on_fatal
        self._state_lock = threading.Lock()
        self._say_lock = threading.Lock()
        self._fatal_error = None
        self._stop_event = threading.Event()
        self._speech_queue = queue.Queue()
        self._speech_wake = threading.Event()
        self._utterance_idle = threading.Event()
        self._utterance_idle.set()
        self._active_speech = None
        self._next_speech_id = 1
        self._usage_started = False

        self._l2_ready = threading.Event()
        self._paint_ready = threading.Event()
        self._audio_ready = threading.Event()
        self._first_frame_shown = threading.Event()
        self._warm_ready = threading.Event()

        self.width = 0
        self.height = 0
        self.block_frames = 0
        self.frame_pool = None
        self.frame_buffer = None
        self.play_queue = PlayQueue()

        self._producer_thread = None
        self._paint_thread = None
        self._audio_thread = None

        USAGE_LOGGER.start()
        self._usage_started = True
        try:
            self._producer_thread = threading.Thread(target=self._producer_loop, name="nvidia-live-produce", daemon=True)
            self._producer_thread.start()
            self._l2_ready.wait()
            if self._fatal_error is not None:
                raise self._fatal_error

            self._paint_thread = threading.Thread(target=self._paint_loop, name="nvidia-live-paint", daemon=True)
            self._audio_thread = threading.Thread(target=self._audio_loop, name="nvidia-live-audio", daemon=True)
            self._paint_thread.start()
            self._audio_thread.start()
            self._paint_ready.wait()
            self._audio_ready.wait()
            if self._fatal_error is not None:
                raise self._fatal_error

            self._warm_ready.wait()
            if self._fatal_error is not None:
                raise self._fatal_error
            self._first_frame_shown.wait()
            if self._fatal_error is not None:
                raise self._fatal_error
        except BaseException:
            self.close(raise_usage_error=False)
            raise

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close(raise_usage_error=(exc_type is None))

    def _set_fatal(self, exc):
        notify = False
        with self._state_lock:
            if self._fatal_error is None:
                self._fatal_error = exc
                notify = True
            speech = self._active_speech
        self._stop_event.set()
        self._l2_ready.set()
        self._paint_ready.set()
        self._audio_ready.set()
        self._warm_ready.set()
        self._first_frame_shown.set()
        self._speech_wake.set()
        self._utterance_idle.set()
        if speech is not None:
            speech.pcm.mark_done()
            speech.shown.mark_done()
            speech.audio_done.set()
        if notify:
            print(f"[body] fatal error: {exc}", file=sys.stderr, flush=True)
            self._on_fatal(exc)

    def _producer_idle_tick(self, step_one_block, lib, sess):
        depth = self.frame_buffer.snapshot()[0]
        queued = int(lib.stats(sess)["queued_frames"])
        if depth + queued < IDLE_LEAD_FRAMES:
            step_one_block()

    def _producer_wait_stretch_idle(self, step_one_block, lib, sess, deadline):
        depth = self.frame_buffer.snapshot()[0]
        queued = int(lib.stats(sess)["queued_frames"])
        if depth + queued < IDLE_LEAD_FRAMES:
            step_one_block(deadline)

    def _producer_loop(self):
        import numpy as np
        import soxr

        lib = None
        ctx = None
        sess = None
        pulled_index = 0
        speech_spans = collections.deque()
        fade_ranges = collections.deque()
        reanchors_seen = 0
        in_speech = False

        try:
            tts = load_pokka_model()
            p = home_paths(self.home)
            lib = AvatarForcingLib(p["dll"])
            ctx = lib.load(p["gguf"], {"backend": BACKEND, "overlap": OVERLAP})
            info = lib.info(ctx)
            self.width = int(info["width"])
            self.height = int(info["height"])
            self.block_frames = int(info["block_frames"])
            frame_bytes = self.width * self.height * 3
            print("[body] L1 ready: pokka cpu (2 threads) + avatarforcing cuda", flush=True)

            voice = encode_pokka_voice(tts, self.voice_path, MAX_REF_SECONDS)
            session_opts = {
                "live": True,
                "cfg_scale": float(CFG_SCALE),
                "seed": int(SEED),
                "nfe": int(NFE),
                "audio_mode": "raw",
                "live_queue_blocks": 6,
                "live_max_ahead_seconds": 30,
                "live_reanchor_every": 8,
                "live_reanchor_max_defer": 75,
                "live_reanchor_fade": "latent",
                "live_reanchor_fade_frames": 25,
            }
            sess = lib.open_session(ctx, self.portrait, session_opts)
            self.frame_pool = FramePool(frame_bytes)
            self.frame_buffer = FrameBuffer(self.block_frames)
            self._l2_ready.set()

            self._paint_ready.wait()
            self._audio_ready.wait()
            if self._fatal_error is not None:
                raise self._fatal_error

            def tag_for(idx):
                while speech_spans and speech_spans[0][1] <= idx:
                    speech_spans.popleft()
                while fade_ranges and fade_ranges[0][1] <= idx:
                    fade_ranges.popleft()
                if speech_spans and speech_spans[0][0] <= idx < speech_spans[0][1]:
                    return "speech"
                if fade_ranges and fade_ranges[0][0] <= idx < fade_ranges[0][1]:
                    return "fade"
                return "idle"

            def pull_ready():
                nonlocal pulled_index
                held = []
                while True:
                    ready = lib.frames_ready(sess)
                    if ready <= 0:
                        break
                    slot = self.frame_pool.acquire()
                    n = lib.pull_frames(ctx, sess, slot, 1)
                    if n <= 0:
                        self.frame_pool.release(slot)
                        break
                    idx = pulled_index
                    pulled_index += 1
                    held.append((slot, tag_for(idx)))
                if held:
                    self.frame_buffer.add_pulled(held)

            def note_reanchor():
                nonlocal reanchors_seen
                st = lib.stats(sess)
                if st["reanchors"] > reanchors_seen:
                    reanchors_seen = st["reanchors"]
                    start = st["last_reanchor_frame"]
                    fade_ranges.append((start, start + st["reanchor_fade_frames"]))
                return st

            def step_one_block(deadline=None):
                while True:
                    if deadline is not None and time.time() >= deadline:
                        raise RuntimeError("time limit exceeded")
                    if self._stop_event.is_set():
                        raise RuntimeError("body stopped")
                    pull_ready()
                    rc = lib.step(ctx, sess)
                    if rc == AVATARFORCING_LIVE_QUEUE_FULL:
                        pull_ready()
                        continue
                    if rc >= 0:
                        note_reanchor()
                    pull_ready()
                    return rc

            def drain_session():
                drain_deadline = time.time() + 30.0
                while time.time() < drain_deadline:
                    if self._stop_event.is_set():
                        raise RuntimeError("body stopped")
                    pull_ready()
                    st = lib.stats(sess)
                    if int(st["queued_frames"]) == 0 and lib.frames_ready(sess) == 0:
                        return
                    time.sleep(0.002)
                raise RuntimeError("avatar session failed to drain within 30 s")

            step_one_block()
            drain_session()
            self._warm_ready.set()
            print("[body] L2 ready: voice latent + portrait session + window + audio", flush=True)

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

            while not self._stop_event.is_set():
                try:
                    speech = self._speech_queue.get(timeout=0.05)
                except queue.Empty:
                    pull_ready()
                    self._producer_idle_tick(step_one_block, lib, sess)
                    continue

                self._utterance_idle.wait()
                if self._stop_event.is_set():
                    break
                self._utterance_idle.clear()
                self.frame_buffer.reset_utterance()
                in_speech = False
                pcm_samples = 0
                stretch_queue = queue.Queue()
                speech_error = []
                speech_stop = threading.Event()
                stretch_end = object()

                silence_cap = InteriorSilenceCap(SAMPLE_RATE)

                def emit_speech_pcm(wav_16k):
                    nonlocal pcm_samples, in_speech
                    n_frames = max(1, (int(wav_16k.size) + SAMPLES_PER_FRAME - 1) // SAMPLES_PER_FRAME)
                    padded_samples = n_frames * SAMPLES_PER_FRAME
                    if int(wav_16k.size) < padded_samples:
                        padded = np.zeros(padded_samples, dtype=np.float32)
                        padded[: int(wav_16k.size)] = wav_16k
                        wav_16k = padded
                    start = lib.push_phrase(ctx, sess, wav_16k, SAMPLE_RATE, -1)
                    in_speech = True
                    pcm_samples += int(wav_16k.size)
                    speech.pcm.append(wav_16k)
                    speech_spans.append((start, start + n_frames))
                    st = lib.stats(sess)
                    while int(st["next_frame"]) + self.block_frames <= int(st["speech_end"]):
                        step_one_block(speech.deadline)
                        st = lib.stats(sess)

                def speech_worker():
                    stretch = []
                    stretch_samples = 0
                    first_flush_samples = int(round(POKKA_SAMPLE_RATE * FIRST_FLUSH_S))
                    flush_samples = int(round(POKKA_SAMPLE_RATE * FLUSH_S))
                    flushed_once = False
                    try:
                        for pcm in tts.stream(
                            speech.text,
                            lang="en",
                            voice=voice,
                            variety="en-US",
                            temp=0.25,
                            max_pause_seconds=MAX_PAUSE_SECONDS,
                        ):
                            if time.time() >= speech.deadline:
                                raise RuntimeError(f"time limit {speech.time_limit} s exceeded")
                            if speech_stop.is_set() or self._stop_event.is_set():
                                raise RuntimeError("body stopped")
                            arr = np.asarray(pcm, dtype=np.float32).reshape(-1)
                            if not arr.size:
                                continue
                            if not np.any(arr):
                                if stretch:
                                    stretch_queue.put(stretch)
                                    stretch = []
                                    stretch_samples = 0
                                continue
                            stretch.append(arr)
                            stretch_samples += int(arr.size)
                            need = flush_samples if flushed_once else first_flush_samples
                            if stretch_samples >= need:
                                stretch_queue.put(stretch)
                                stretch = []
                                stretch_samples = 0
                                flushed_once = True
                        if stretch:
                            stretch_queue.put(stretch)
                    except BaseException as exc:
                        speech_error.append(exc)
                    finally:
                        stretch_queue.put(stretch_end)

                worker = threading.Thread(target=speech_worker, name="nvidia-live-speech", daemon=True)
                worker.start()
                try:
                    while True:
                        if time.time() >= speech.deadline:
                            raise RuntimeError(f"time limit {speech.time_limit} s exceeded")
                        if self._stop_event.is_set():
                            raise RuntimeError("body stopped")
                        if speech_error:
                            raise speech_error[0]
                        try:
                            item = stretch_queue.get(timeout=0.05)
                        except queue.Empty:
                            pull_ready()
                            if not in_speech:
                                self._producer_wait_stretch_idle(step_one_block, lib, sess, speech.deadline)
                            continue
                        if item is stretch_end:
                            break
                        wav_16k = silence_cap.push(resample_stretch(item))
                        if int(wav_16k.size) == 0:
                            continue
                        emit_speech_pcm(wav_16k)
                    tail = silence_cap.finish()
                    if int(tail.size):
                        emit_speech_pcm(tail)
                    if speech_error:
                        raise speech_error[0]
                    if pcm_samples == 0:
                        raise RuntimeError("no 16 kHz PCM entered the model")

                    st = lib.stats(sess)
                    while int(st["next_frame"]) < int(st["speech_end"]):
                        step_one_block(speech.deadline)
                        st = lib.stats(sess)
                    drain_session()
                    pull_ready()
                    st = lib.stats(sess)
                    print(
                        f"[avatar] blocks={st['blocks']} speech_blocks={st['speech_blocks']} "
                        f"reanchors={st['reanchors']} max_step_ms={st['max_step_ms']} "
                        f"max_reanchor_ms={st['max_reanchor_ms']}",
                        flush=True,
                    )
                except BaseException as exc:
                    speech.error = exc
                    if in_speech or self._stop_event.is_set():
                        raise
                finally:
                    speech_stop.set()
                    worker.join()
                    in_speech = False
                    speech.pcm.mark_done()
                    self.frame_buffer.mark_speech_done()
                    if speech.error is not None:
                        speech.shown.mark_done()
                        speech.audio_done.set()
                        self._utterance_idle.set()
        except BaseException as exc:
            if not self._stop_event.is_set():
                self._set_fatal(exc)
        finally:
            if self.frame_buffer is not None:
                self.frame_buffer.mark_done()
            self._utterance_idle.set()
            if sess is not None and lib is not None:
                st = lib.stats(sess)
                print(
                    f"[avatar] blocks={st['blocks']} speech_blocks={st['speech_blocks']} "
                    f"reanchors={st['reanchors']} max_step_ms={st['max_step_ms']} "
                    f"max_reanchor_ms={st['max_reanchor_ms']}",
                    flush=True,
                )
                lib.lib.avatarforcing_session_close(sess)
            if ctx is not None and lib is not None:
                lib.lib.avatarforcing_free(ctx)

    def _paint_loop(self):
        import numpy as np

        live = None
        pose_lock = None
        cur = None
        nxt = None
        last_ptr = None
        retired = None
        try:
            pin_current_thread_to_physical_core(-1)
            live = LiveScreen(self.width, self.height)
            pose_lock = PoseLock(face_landmarker_path(self.home), self.width, self.height)
            self._paint_ready.set()
            frame_bytes = self.width * self.height * 3
            scratch = (ctypes.c_uint8 * frame_bytes)()
            scratch_np = np.ctypeslib.as_array(scratch)
            cur_lock = (ctypes.c_uint8 * frame_bytes)()
            nxt_lock = (ctypes.c_uint8 * frame_bytes)()
            cur_lock_np = np.ctypeslib.as_array(cur_lock)
            nxt_lock_np = np.ctypeslib.as_array(nxt_lock)
            blend_a = np.empty(frame_bytes, dtype=np.uint16)
            blend_b = np.empty(frame_bytes, dtype=np.uint16)
            cur_np = None
            nxt_np = None
            mode = "idle"
            ramp = []
            k = 0
            hold = IDLE_HOLD_TICKS
            cur_counted = False
            speech_started = False
            speech_closed = False
            closed_speech_id = None
            pending_advance = False
            retired = None
            next_present = time.perf_counter()

            def show_ptr(rgb_ptr):
                nonlocal last_ptr, retired
                live.show_rgb(rgb_ptr)
                last_ptr = rgb_ptr
                self._first_frame_shown.set()
                if retired is not None:
                    self.frame_pool.release(retired)
                    retired = None

            def show_blend():
                if nxt is None or k == 0 or cur[1] != "idle" or nxt[1] != "idle":
                    show_ptr(ctypes.addressof(cur_lock))
                    return
                np.copyto(blend_a, cur_np)
                np.copyto(blend_b, nxt_np)
                blend_a[:] *= (hold - k)
                blend_b[:] *= k
                blend_a[:] += blend_b
                blend_a[:] //= hold
                np.copyto(scratch_np, blend_a, casting="unsafe")
                show_ptr(ctypes.addressof(scratch))

            def next_hold(tag):
                nonlocal mode, ramp
                if tag == "fade":
                    mode = "fade"
                    return 1
                if mode == "fade":
                    mode = "return"
                    ramp = list(IDLE_RETURN_AFTER_FADE)
                if mode in ("ramp_up", "ramp_down", "return"):
                    if ramp:
                        return ramp.pop(0)
                    mode = "drain_idle" if mode == "ramp_up" else "idle"
                if mode == "idle":
                    return IDLE_HOLD_TICKS
                return 1

            def finish_speech(speech):
                nonlocal speech_started, speech_closed, closed_speech_id, mode, ramp
                if speech is not None:
                    speech.shown.mark_done()
                    closed_speech_id = speech.speech_id
                speech_started = False
                speech_closed = True
                self._utterance_idle.set()
                mode = "ramp_down"
                ramp = list(IDLE_RAMP_DOWN)

            def pop_displayable(speech_ready):
                _, _, _, _, tag, _ = self.frame_buffer.snapshot()
                if tag is None:
                    return None
                if tag == "speech" and not speech_ready:
                    return None
                return self.frame_buffer.pop()

            def bind_cur(frame):
                nonlocal cur, cur_np, cur_counted
                cur = frame
                pose_lock.lock_into(np.ctypeslib.as_array(cur[0]), cur_lock_np)
                cur_np = cur_lock_np
                cur_counted = False

            def bind_nxt(frame):
                nonlocal nxt, nxt_np
                nxt = frame
                if nxt is None:
                    nxt_np = None
                    return
                pose_lock.lock_into(np.ctypeslib.as_array(nxt[0]), nxt_lock_np)
                nxt_np = nxt_lock_np

            def advance_cur():
                nonlocal cur, nxt, cur_np, nxt_np, cur_counted, pending_advance, k, retired
                retired = cur[0]
                cur = nxt
                np.copyto(cur_lock_np, nxt_lock_np)
                cur_np = cur_lock_np
                nxt = None
                nxt_np = None
                cur_counted = False
                pending_advance = False
                k = 0

            while not self._stop_event.is_set():
                with self._state_lock:
                    speech = self._active_speech
                if speech is not None and closed_speech_id is not None and speech.speech_id != closed_speech_id:
                    speech_closed = False
                depth, speech_frames, speech_done, produced_done, next_tag, _ = self.frame_buffer.snapshot()
                speech_ready = (speech_frames >= PREFILL_BATCHES * self.block_frames) or (speech_done and speech_frames > 0)

                if pending_advance and cur is not None and nxt is not None:
                    advance_cur()

                if cur is None:
                    taken = pop_displayable(speech_ready)
                    if taken is None:
                        live._pump()
                        if last_ptr is not None:
                            live.show_rgb(last_ptr)
                    else:
                        bind_cur(taken)

                if cur is not None:
                    if nxt is None:
                        taken = pop_displayable(speech_ready)
                        if taken is not None:
                            bind_nxt(taken)
                    _, _, _, _, after_tag, speech_queued = self.frame_buffer.snapshot()
                    follow_speech = (nxt is not None and nxt[1] == "speech") or after_tag == "speech"
                    if cur[1] != "speech" and speech_started and not speech_done and follow_speech:
                        raise RuntimeError("idle frame inside speech")

                    ramp_trigger = speech_queued or follow_speech or (cur[1] == "speech" and not speech_closed)
                    if k == 0 and mode in ("idle", "ramp_down") and ramp_trigger:
                        mode = "ramp_up"
                        ramp = list(IDLE_RAMP_UP)

                    if cur[1] == "speech" and not speech_closed:
                        mode = "speech"
                        speech_started = True
                    elif speech_started and speech_done:
                        finish_speech(speech)

                    if mode == "speech" and cur[1] == "speech":
                        show_ptr(ctypes.addressof(cur_lock))
                        if speech is not None and not cur_counted:
                            speech.shown.add()
                            cur_counted = True
                        if nxt is not None:
                            pending_advance = True
                    else:
                        waiting_for_speech = nxt is not None and nxt[1] == "speech" and not speech_ready
                        if nxt is None or waiting_for_speech:
                            show_ptr(ctypes.addressof(cur_lock))
                        else:
                            if k == 0:
                                hold = next_hold(cur[1])
                            show_blend()
                            k += 1
                            if k >= hold:
                                pending_advance = True

                    if speech_started and speech_done and cur[1] == "speech" and nxt is None and after_tag is None:
                        finish_speech(speech)
                elif speech_started and speech_done and next_tag is None:
                    finish_speech(speech)

                next_present += FRAME_INTERVAL_S
                now = time.perf_counter()
                delay = next_present - now
                if delay > 0:
                    time.sleep(delay)
                elif delay < -FRAME_INTERVAL_S:
                    next_present = now
        except BaseException as exc:
            if not self._stop_event.is_set():
                self._set_fatal(exc)
        finally:
            self._utterance_idle.set()
            if retired is not None and self.frame_pool is not None:
                self.frame_pool.release(retired)
                retired = None
            if cur is not None and self.frame_pool is not None:
                self.frame_pool.release(cur[0])
                cur = None
            if nxt is not None and self.frame_pool is not None:
                self.frame_pool.release(nxt[0])
                nxt = None
            if pose_lock is not None:
                pose_lock.close()
            if live is not None:
                live.close()

    def _audio_loop(self):
        import sounddevice as sd

        def on_audio(outdata, frames, time_info, status):
            if status:
                print(f"[audio] portaudio status: {status}", file=sys.stderr, flush=True)
            outdata[:, 0] = self.play_queue.pull(frames)

        stream = sd.OutputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            callback=on_audio,
        )
        try:
            pin_current_thread_to_physical_core(-2)
            stream.start()
            self._audio_ready.set()

            while not self._stop_event.is_set():
                if not stream.active:
                    raise RuntimeError("audio output stream stopped unexpectedly")
                with self._state_lock:
                    speech = self._active_speech
                if speech is None or speech.audio_done.is_set():
                    self._speech_wake.wait(0.05)
                    self._speech_wake.clear()
                    continue

                queued = 0
                while not self._stop_event.is_set():
                    if not stream.active:
                        raise RuntimeError("audio output stream stopped unexpectedly")
                    if speech.error is not None:
                        speech.audio_done.set()
                        break
                    shown, shown_done = speech.shown.snapshot()
                    pcm_total, pcm_done = speech.pcm.total_and_done()
                    target = shown * SAMPLES_PER_FRAME
                    if target > pcm_total:
                        target = pcm_total
                    if shown_done and pcm_done:
                        target = pcm_total
                    if target > queued:
                        self.play_queue.push(speech.pcm.read_slice(queued, target))
                        queued = target
                    if shown_done and pcm_done and queued >= pcm_total and self.play_queue.remaining() == 0:
                        speech.audio_done.set()
                        break
                    speech.shown.changed.clear()
                    speech.shown.changed.wait(0.001)
        except BaseException as exc:
            if not self._stop_event.is_set():
                self._set_fatal(exc)
        finally:
            stream.stop()
            stream.close()

    def say(self, text, time_limit=TIME_LIMIT_S):
        clean = str(text).strip()
        if not clean:
            raise ValueError("text is empty")
        with self._say_lock:
            if self._fatal_error is not None:
                raise self._fatal_error
            speech = SpeechState(self._next_speech_id, clean, time_limit)
            self._next_speech_id += 1
            with self._state_lock:
                self._active_speech = speech
            self._speech_queue.put(speech)
            self._speech_wake.set()
            print("[body] speaking", flush=True)
            speech.audio_done.wait()
            print("[body] speech done", flush=True)
            with self._state_lock:
                self._active_speech = None
            if self._fatal_error is not None:
                raise self._fatal_error
            if speech.error is not None:
                raise speech.error

    def wait_until_closed(self):
        while not self._stop_event.is_set():
            if self._fatal_error is not None:
                if str(self._fatal_error) == "live window closed":
                    return
                raise self._fatal_error
            time.sleep(0.05)
        if self._fatal_error is not None and str(self._fatal_error) != "live window closed":
            raise self._fatal_error

    def close(self, raise_usage_error=True):
        self._stop_event.set()
        self._speech_wake.set()
        self._utterance_idle.set()
        for thread in (self._paint_thread, self._audio_thread, self._producer_thread):
            if thread is not None and thread.is_alive():
                thread.join(timeout=10.0)
        if self.frame_buffer is not None and self.frame_pool is not None:
            while True:
                item = self.frame_buffer.pop()
                if item is None:
                    break
                self.frame_pool.release(item[0])
        if self._usage_started:
            self._usage_started = False
            USAGE_LOGGER.stop(raise_error=raise_usage_error)


def _pipe_call(pipe_addr, auth_hex, payload):
    conn = Client(pipe_addr, family="AF_PIPE", authkey=bytes.fromhex(auth_hex))
    try:
        conn.send_bytes(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        return json.loads(conn.recv_bytes().decode("utf-8"))
    finally:
        conn.close()


def _stop_body_pipe(pipe_addr, auth_hex):
    _pipe_call(pipe_addr, auth_hex, {"op": "shutdown"})


def _send_reply(conn, resp):
    try:
        conn.send_bytes(json.dumps(resp, ensure_ascii=False).encode("utf-8"))
    except BrokenPipeError:
        print("[body] client disconnected before reply", file=sys.stderr, flush=True)
    finally:
        conn.close()


def run_body_server():
    pipe_addr = os.environ["TRIDENT_BODY_PIPE"]
    auth_hex = os.environ["TRIDENT_BODY_AUTH"]
    if not pipe_addr or not auth_hex:
        raise SystemExit("TRIDENT_BODY_PIPE and TRIDENT_BODY_AUTH must be set for --serve-body")

    req_queue = queue.Queue()
    stop_accept = threading.Event()

    def on_fatal(exc):
        req_queue.put((None, {"op": "fatal", "error": str(exc)}))

    with PersistentBody(on_fatal=on_fatal) as body:
        listener = Listener(pipe_addr, family="AF_PIPE", authkey=bytes.fromhex(auth_hex))

        def accept_loop():
            try:
                while not stop_accept.is_set():
                    try:
                        conn = listener.accept()
                    except (AuthenticationError, EOFError) as exc:
                        print(f"[body] rejected pipe client: {exc}", file=sys.stderr, flush=True)
                        continue
                    except OSError as exc:
                        if stop_accept.is_set():
                            break
                        raise RuntimeError(f"pipe accept failed: {exc}") from exc
                    if not conn.poll(2.0):
                        print("[body] pipe client timed out before sending request", file=sys.stderr, flush=True)
                        conn.close()
                        continue
                    try:
                        req = json.loads(conn.recv_bytes().decode("utf-8"))
                    except (EOFError, BrokenPipeError):
                        print("[body] pipe client closed before sending request", file=sys.stderr, flush=True)
                        conn.close()
                        continue
                    req_queue.put((conn, req))
            except BaseException as exc:
                if not stop_accept.is_set():
                    req_queue.put((None, {"op": "fatal", "error": str(exc)}))

        threading.Thread(target=accept_loop, name="body-pipe-accept", daemon=True).start()
        print("BODY_READY", flush=True)

        fatal_exit = None
        try:
            while True:
                conn, req = req_queue.get()
                op = req["op"]
                if op == "fatal":
                    fatal_exit = req["error"]
                    break
                if op == "ping":
                    _send_reply(conn, {"ok": True})
                    continue
                if op == "shutdown":
                    _send_reply(conn, {"ok": True})
                    break
                if op == "speak":
                    text = req["text"]
                    limit = float(req["time_limit"])
                    try:
                        body.say(text, time_limit=limit)
                        resp = {"ok": True}
                    except Exception as exc:
                        fatal = body._fatal_error is not None
                        _send_reply(conn, {"ok": False, "error": str(exc), "fatal": fatal})
                        if fatal:
                            fatal_exit = str(exc)
                            break
                        continue
                    _send_reply(conn, resp)
                    continue
                _send_reply(conn, {"ok": False, "error": f"unknown op: {op}", "fatal": False})
        finally:
            stop_accept.set()
            err_msg = fatal_exit or "body shutting down"
            while True:
                try:
                    q_conn, _ = req_queue.get_nowait()
                except queue.Empty:
                    break
                if q_conn is not None:
                    _send_reply(q_conn, {"ok": False, "error": err_msg, "fatal": True})
            listener.close()
        if fatal_exit is not None:
            raise SystemExit(f"body exited with fatal error: {fatal_exit}")


def speak(text, time_limit=TIME_LIMIT_S):
    """Speak text on this NVIDIA computer: Pokka on CPU, avatar on GPU, window and speakers."""
    clean = str(text).strip()
    if not clean:
        raise SystemExit("text is empty")
    pipe_addr = os.environ.get("TRIDENT_BODY_PIPE")
    auth_hex = os.environ.get("TRIDENT_BODY_AUTH")
    if not pipe_addr or not auth_hex:
        raise RuntimeError("Trident speech body is not running")
    try:
        resp = _pipe_call(pipe_addr, auth_hex, {"op": "speak", "text": clean, "time_limit": float(time_limit)})
    except (OSError, EOFError, AuthenticationError) as exc:
        raise RuntimeError(f"Trident speech body is not running: {exc}") from exc
    if not resp["ok"]:
        raise RuntimeError(resp["error"])


def run_standalone(texts, time_limit):
    print("[cli] starting standalone persistent body", flush=True)
    body = PersistentBody()
    try:
        for item in texts:
            body.say(item, time_limit=time_limit)
        body.wait_until_closed()
    finally:
        body.close()


if __name__ == "__main__":
    _need_venv()
    args = parse_args()
    if args.serve_body:
        run_body_server()
    else:
        texts = load_texts(args)
        if os.environ.get("TRIDENT_BODY_PIPE"):
            print("[cli] using running body pipe", flush=True)
            for item in texts:
                speak(item, time_limit=args.time_limit)
        else:
            run_standalone(texts, args.time_limit)

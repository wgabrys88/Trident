#!/usr/bin/env python3
"""Synthesize speech on this NVIDIA computer and feed it live into the avatar model.

Pokka runs on the CPU. Each 16 kHz chunk is pushed into AvatarForcing as soon as
it is produced. A pygame presenter shows the original RGB frames on one media
clock and plays the matching 16 kHz audio to the Windows default playback
device. The same frames and PCM are muxed to one MP4. No TCP server, no HTTP
viewer, no browser. The live server stays in avatar_live_stream.py.
"""
import argparse
import array
import collections
import ctypes
import glob
import hashlib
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
        description="Synthesize speech on CPU and stream it live into the avatar model, then mux one MP4."
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--say", default=None, help="Text to synthesize")
    src.add_argument("--say-file", default=None, help="UTF-8 text file to synthesize")
    parser.add_argument("--out", required=True, help="Output MP4 path")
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


def load_text(args):
    if args.say is not None:
        text = str(args.say).strip()
    else:
        text = open(args.say_file, "r", encoding="utf-8").read().strip()
    if not text:
        raise SystemExit("text is empty")
    return text


class LivePlayback:
    def __init__(self, width, height, fps):
        import sounddevice as sd

        if SAMPLE_RATE % fps:
            raise RuntimeError(f"sample rate {SAMPLE_RATE} is not divisible by fps {fps}")
        self.width = int(width)
        self.height = int(height)
        self.fps = int(fps)
        self.samples_per_frame = SAMPLE_RATE // self.fps
        self.bytes_per_frame = self.samples_per_frame * 2
        self._lock = threading.Lock()
        self._frames = collections.deque()
        self._pcm_in = bytearray()
        self._pcm_out = bytearray()
        self._stop = threading.Event()
        self._error = None
        self.stream = sd.RawOutputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="int16",
            callback=self._on_audio,
        )
        self.stream.start()
        self._thread = threading.Thread(target=self._present, name="nvidia-live-speech", daemon=True)
        self._thread.start()

    def _on_audio(self, outdata, frames, time_info, status):
        need = frames * 2
        with self._lock:
            take = bytes(self._pcm_out[:need])
            del self._pcm_out[:need]
        if len(take) < need:
            take += b"\x00" * (need - len(take))
        outdata[:] = take

    def show_frame(self, rgb):
        if self._error is not None:
            raise RuntimeError(self._error)
        with self._lock:
            self._frames.append(rgb)

    def play_pcm(self, piece):
        if self._error is not None:
            raise RuntimeError(self._error)
        with self._lock:
            self._pcm_in.extend(piece)

    def _present(self):
        import pygame

        try:
            pygame.init()
            screen = pygame.display.set_mode((self.width, self.height))
            pygame.display.set_caption("nvidia-live-speech")
            clock = pygame.time.Clock()
            last = None
            while not self._stop.is_set():
                pygame.event.pump()
                frame = None
                audio = None
                with self._lock:
                    if self._frames and len(self._pcm_in) >= self.bytes_per_frame:
                        frame = self._frames.popleft()
                        audio = bytes(self._pcm_in[: self.bytes_per_frame])
                        del self._pcm_in[: self.bytes_per_frame]
                        self._pcm_out.extend(audio)
                if frame is not None:
                    last = frame
                if last is not None:
                    screen.blit(pygame.image.frombuffer(last, (self.width, self.height), "RGB"), (0, 0))
                    pygame.display.flip()
                clock.tick(self.fps)
            pygame.quit()
        except Exception as exc:
            self._error = f"{type(exc).__name__}: {exc}"

    def drain(self):
        while True:
            if self._error is not None:
                raise RuntimeError(self._error)
            with self._lock:
                frames_left = len(self._frames)
                pcm_in_left = len(self._pcm_in)
                pcm_out_left = len(self._pcm_out)
            if frames_left == 0 and pcm_in_left == 0 and pcm_out_left == 0:
                break
            time.sleep(0.005)
        time.sleep(float(self.stream.latency))

    def close(self):
        self.drain()
        self._stop.set()
        self._thread.join()
        self.stream.stop()
        self.stream.close()
        if self._error is not None:
            raise RuntimeError(self._error)


def write_run_log(path, payload):
    lines = [
        f"text_length={payload.get('text_length', 0)}",
        f"audio_duration_s={payload.get('audio_duration_s', 0)}",
        f"frames={payload.get('frames', 0)}",
        f"failed={int(bool(payload.get('failed')))}",
    ]
    if payload.get("error"):
        lines.append(f"error={payload['error']}")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def main():
    if sys.version_info < (3, 12):
        raise SystemExit("This runner needs Python 3.12 or newer for Pokka.")
    import numpy as np
    import soxr

    args = parse_args()
    text = load_text(args)
    out_path = os.path.abspath(args.out)
    home = os.path.abspath(args.home)
    if not is_home_ready(home):
        raise SystemExit(f"avatar home is not ready: {home}")
    portrait = resolve_ref(args.ref)
    voice_path = os.path.abspath(args.voice) if args.voice else default_voice_path()
    out_dir = os.path.dirname(out_path)
    os.makedirs(out_dir, exist_ok=True)
    log_dir = out_dir
    pcm_path = os.path.join(log_dir, "synth.s16le")
    video_path = os.path.join(log_dir, "video_only.mp4")
    frames_csv_path = os.path.join(log_dir, "frames.csv")
    steps_csv_path = os.path.join(log_dir, "steps.csv")
    chunks_csv_path = os.path.join(log_dir, "chunks.csv")
    summary_path = os.path.join(log_dir, "summary.json")
    run_log_path = os.path.join(log_dir, "run.log")
    text_path = os.path.join(log_dir, "text.txt")
    with open(text_path, "w", encoding="utf-8") as handle:
        handle.write(text)

    phrase_samples = int(SAMPLE_RATE * PHRASE_MS / 1000)
    phrase_bytes = phrase_samples * 2
    deadline = time.time() + float(args.time_limit)
    run_start = time.time()
    failed = False
    error = None
    frame_count = 0
    step_count = 0
    speech_chunks = 0
    silent_chunks = 0
    pcm_bytes = 0
    pokka_backend = None
    final_stats = {}
    ff_rc = None
    mux_rc = None
    lib = None
    ctx = None
    sess = None
    ff_proc = None
    frames_csv = None
    steps_csv = None
    chunks_csv = None
    pcm_file = None
    live = None

    def check_deadline():
        if time.time() >= deadline:
            raise RuntimeError(f"time limit {args.time_limit} s exceeded")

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

        ff_cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0",
            "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            video_path,
        ]
        ff_proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, **_NO_WINDOW)
        live = LivePlayback(width, height, fps)
        frames_csv = open(frames_csv_path, "w", encoding="utf-8", newline="")
        steps_csv = open(steps_csv_path, "w", encoding="utf-8", newline="")
        chunks_csv = open(chunks_csv_path, "w", encoding="utf-8", newline="")
        pcm_file = open(pcm_path, "wb")
        frames_csv.write("index,unix,media_time_s\n")
        steps_csv.write("index,unix,step_ms,next_frame,speech_end,reanchors\n")
        chunks_csv.write("index,unix,sample_offset,rms_dbfs,silent,start_frame\n")

        def pull_ready():
            nonlocal frame_count
            pulled = 0
            while True:
                ready = lib.frames_ready(sess)
                if ready <= 0:
                    break
                n = lib.pull_frames(ctx, sess, pull_buf, min(ready, pull_cap))
                if n <= 0:
                    break
                raw = memoryview(pull_buf)[: n * frame_bytes]
                unix = time.time()
                for i in range(n):
                    rgb = bytes(raw[i * frame_bytes:(i + 1) * frame_bytes])
                    ff_proc.stdin.write(rgb)
                    live.show_frame(rgb)
                    frames_csv.write(f"{frame_count},{unix:.6f},{frame_count / float(fps):.6f}\n")
                    frame_count += 1
                pulled += n
            if pulled:
                frames_csv.flush()
            return pulled

        def step_one_block():
            nonlocal step_count
            while True:
                check_deadline()
                pull_ready()
                t0 = time.perf_counter()
                rc = lib.step(ctx, sess)
                step_ms = (time.perf_counter() - t0) * 1000.0
                if rc == AVATARFORCING_LIVE_QUEUE_FULL:
                    if pull_ready() == 0:
                        time.sleep(0.005)
                    continue
                st = lib.stats(sess)
                steps_csv.write(
                    f"{step_count},{time.time():.6f},{step_ms:.3f},{st.get('next_frame', 0)},{st.get('speech_end', 0)},{st.get('reanchors', 0)}\n"
                )
                steps_csv.flush()
                step_count += 1
                pull_ready()
                return rc

        pending = bytearray()
        chunk_index = 0
        sample_offset = 0

        def feed_phrase(piece):
            nonlocal chunk_index, sample_offset, speech_chunks, silent_chunks, pcm_bytes
            if len(piece) != phrase_bytes:
                raise RuntimeError(f"phrase is {len(piece)} bytes, expected {phrase_bytes}")
            pcm_file.write(piece)
            pcm_file.flush()
            pcm_bytes += len(piece)
            rms = pcm16_rms_dbfs(piece)
            silent = rms < SILENCE_DBFS
            start_frame = -1
            if silent:
                silent_chunks += 1
                step_one_block()
            else:
                speech_chunks += 1
                f32 = pcm16_bytes_to_f32(piece)
                start_frame = lib.push_phrase(ctx, sess, f32, SAMPLE_RATE, -1)
                st = lib.stats(sess)
                while st.get("next_frame", 0) + block_frames <= st.get("speech_end", 0):
                    step_one_block()
                    st = lib.stats(sess)
            live.play_pcm(piece)
            chunks_csv.write(
                f"{chunk_index},{time.time():.6f},{sample_offset},{rms:.3f},{int(silent)},{start_frame}\n"
            )
            chunks_csv.flush()
            chunk_index += 1
            sample_offset += phrase_samples
            if chunk_index % 25 == 0:
                print(
                    f"chunk {chunk_index} frames {frame_count} steps {step_count} silent {silent_chunks} speech {speech_chunks}",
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
            raise RuntimeError("no 16 kHz PCM was written")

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
            time.sleep(0.01)
        pull_ready()
        final_stats = lib.stats(sess)
    except Exception as exc:
        failed = True
        error = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        if live is not None:
            live.close()
        if pcm_file is not None:
            pcm_file.close()
        if frames_csv is not None:
            frames_csv.close()
        if steps_csv is not None:
            steps_csv.close()
        if chunks_csv is not None:
            chunks_csv.close()
        if ff_proc is not None:
            if ff_proc.stdin:
                ff_proc.stdin.close()
            ff_rc = ff_proc.wait()
        if sess is not None and lib is not None:
            lib.lib.avatarforcing_session_close(sess)
        if ctx is not None and lib is not None:
            lib.lib.avatarforcing_free(ctx)
        audio_duration_s = (pcm_bytes // 2) / float(SAMPLE_RATE) if pcm_bytes else 0.0
        write_run_log(
            run_log_path,
            {
                "text_length": len(text),
                "audio_duration_s": round(audio_duration_s, 3),
                "frames": frame_count,
                "failed": failed or (ff_rc not in (None, 0)),
                "error": error,
            },
        )

    if ff_rc != 0:
        raise RuntimeError(f"ffmpeg video encode failed with exit {ff_rc}")
    if not os.path.isfile(video_path):
        raise RuntimeError(f"video MP4 was not written: {video_path}")
    if not os.path.isfile(pcm_path):
        raise RuntimeError(f"PCM was not written: {pcm_path}")

    mux_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", video_path,
        "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", "-i", pcm_path,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "96k", "-ar", "48000", "-ac", "1",
        "-shortest",
        out_path,
    ]
    mux = subprocess.run(mux_cmd, **_NO_WINDOW)
    mux_rc = mux.returncode
    if mux_rc != 0:
        write_run_log(
            run_log_path,
            {
                "text_length": len(text),
                "audio_duration_s": round((pcm_bytes // 2) / float(SAMPLE_RATE), 3),
                "frames": frame_count,
                "failed": True,
                "error": f"ffmpeg mux failed with exit {mux_rc}",
            },
        )
        raise RuntimeError(f"ffmpeg mux failed with exit {mux_rc}")
    if not os.path.isfile(out_path):
        raise RuntimeError(f"MP4 was not written: {out_path}")

    run_end = time.time()
    audio_duration_s = (pcm_bytes // 2) / float(SAMPLE_RATE)
    summary = {
        "text_length": len(text),
        "text_path": text_path,
        "pcm": pcm_path,
        "pcm_bytes": pcm_bytes,
        "pcm_samples": pcm_bytes // 2,
        "pcm_duration_s": audio_duration_s,
        "video_only": video_path,
        "out": out_path,
        "out_bytes": os.path.getsize(out_path),
        "portrait": portrait,
        "voice": voice_path,
        "home": home,
        "pokka_backend": pokka_backend,
        "frames": frame_count,
        "steps": step_count,
        "speech_chunks": speech_chunks,
        "silent_chunks": silent_chunks,
        "fps": fps,
        "width": width,
        "height": height,
        "block_frames": block_frames,
        "stats": final_stats,
        "failed": False,
        "run_start_unix": run_start,
        "run_end_unix": run_end,
        "elapsed_s": round(run_end - run_start, 3),
        "frames_csv": frames_csv_path,
        "steps_csv": steps_csv_path,
        "chunks_csv": chunks_csv_path,
        "run_log": run_log_path,
    }
    with open(summary_path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    write_run_log(
        run_log_path,
        {
            "text_length": len(text),
            "audio_duration_s": round(audio_duration_s, 3),
            "frames": frame_count,
            "failed": False,
        },
    )
    print(json.dumps({
        "out": out_path,
        "bytes": summary["out_bytes"],
        "frames": frame_count,
        "audio_duration_s": round(audio_duration_s, 3),
        "text_length": len(text),
        "elapsed_s": summary["elapsed_s"],
        "pokka_backend": pokka_backend,
    }, indent=2))


if __name__ == "__main__":
    main()

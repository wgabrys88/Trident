#!/usr/bin/env python3
"""Synthesize speech on this computer and run the avatar model.

Keeps the raw Pokka audio, converts it only as far as the avatar model requires,
and writes frames, raw audio, Unix timestamps, a spectrogram, and timing files.
No TCP server, no HTTP viewer, no browser.
"""
import argparse
import array
import ctypes
import gc
import glob
import json
import math
import os
import re
import struct
import subprocess
import sys
import time
import wave
import zlib

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AVATAR_DIR = os.path.dirname(os.path.abspath(__file__))
JARVIS_DIR = os.path.dirname(ROOT)
AF_COMMIT = "193d102b91ccc5e8b77d8508749acfc234936228"
AF_GGUF_SHA256 = "273d16016b099627c24153e3f25b02e27669d4f92e0d75762d24607df08a0a1d"
AF_GGUF_BYTES = 703_769_248
AVATARFORCING_ABI_VERSION = 1
AVATARFORCING_LIVE_QUEUE_FULL = -2
CONSUMED_AUDIO_DELAY_S = 0.12
_NO_WINDOW = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}


def default_home_dir():
    return os.path.join(AVATAR_DIR, ".avatar_live_stream_home")


def default_ref_path():
    return os.path.join(JARVIS_DIR, "wojciech_portrait.png")


def default_voice_path():
    return os.path.join(JARVIS_DIR, "reference.wav")


def sha256_file(path):
    import hashlib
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
    import shutil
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


def write_wav_f32(path, samples, sample_rate):
    pcm = np.asarray(samples, dtype="<f4").reshape(-1)
    data = pcm.tobytes()
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(data),
        b"WAVE",
        b"fmt ",
        16,
        3,
        1,
        int(sample_rate),
        int(sample_rate) * 4,
        4,
        32,
        b"data",
        len(data),
    )
    with open(path, "wb") as handle:
        handle.write(header)
        handle.write(data)


def write_png_rgb(path, width, height, rgb):
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])

    def chunk(tag, payload):
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as handle:
        handle.write(png)


def write_spectrogram_ppm(path, samples, sample_rate, n_fft=512, hop=160):
    wav = np.asarray(samples, dtype=np.float32).reshape(-1)
    if wav.size < n_fft:
        wav = np.pad(wav, (0, n_fft - wav.size))
    window = np.hanning(n_fft).astype(np.float32)
    n_frames = 1 + max(0, (wav.size - n_fft) // hop)
    spec = np.empty((n_fft // 2 + 1, n_frames), dtype=np.float32)
    for i in range(n_frames):
        start = i * hop
        frame = wav[start:start + n_fft]
        if frame.size < n_fft:
            frame = np.pad(frame, (0, n_fft - frame.size))
        mag = np.abs(np.fft.rfft(frame * window))
        spec[:, i] = mag
    log_spec = np.log10(np.maximum(spec, 1e-8))
    lo = float(np.min(log_spec))
    hi = float(np.max(log_spec))
    scale = 255.0 / max(hi - lo, 1e-6)
    pix = np.clip((log_spec - lo) * scale, 0, 255).astype(np.uint8)
    pix = np.flipud(pix)
    height, width = pix.shape
    rgb = np.stack([pix, pix, pix], axis=-1)
    with open(path, "wb") as handle:
        handle.write(f"P6\n{width} {height}\n255\n".encode("ascii"))
        handle.write(rgb.tobytes())
    return {
        "n_fft": n_fft,
        "hop": hop,
        "sample_rate": int(sample_rate),
        "width": int(width),
        "height": int(height),
        "duration_s": round(float(wav.size) / float(sample_rate), 6),
    }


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
        lib.avatarforcing_session_interrupt.argtypes = [ctypes.c_void_p, ctypes.c_int64]
        lib.avatarforcing_session_interrupt.restype = ctypes.c_int64
        lib.avatarforcing_session_reanchor.argtypes = [ctypes.c_void_p]
        lib.avatarforcing_session_reanchor.restype = ctypes.c_int64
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

    def interrupt(self, ctx, sess, at_frame=-1):
        rc = int(self.lib.avatarforcing_session_interrupt(sess, int(at_frame)))
        if rc == -1:
            raise RuntimeError(f"avatarforcing_session_interrupt failed: {self.last_error(ctx)}")
        return rc

    def reanchor(self, ctx, sess):
        rc = int(self.lib.avatarforcing_session_reanchor(sess))
        if rc == -1:
            raise RuntimeError(f"avatarforcing_session_reanchor failed: {self.last_error(ctx)}")
        return rc

    def stats(self, sess):
        s = self.take_string(self.lib.avatarforcing_session_stats_json(sess))
        return json.loads(s) if s else {}


def split_sentences(text):
    parts = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]
    if not parts:
        raise RuntimeError("text has no sentences")
    return parts


def collapse_internal_silence(samples, sample_rate, min_s=0.12, keep_s=0.04, thresh_dbfs=-45.0):
    wav = np.asarray(samples, dtype=np.float32).reshape(-1)
    hop = max(1, int(round(float(sample_rate) * 0.010)))
    win = max(hop, int(round(float(sample_rate) * 0.025)))
    if wav.size < win:
        return wav
    thr = 10.0 ** (float(thresh_dbfs) / 20.0)
    n = 1 + max(0, (wav.size - win) // hop)
    silent = np.empty(n, dtype=bool)
    for i in range(n):
        sl = wav[i * hop:i * hop + win]
        silent[i] = float(np.sqrt(np.mean(np.square(sl)))) < thr
    keep = max(1, int(round(float(keep_s) * float(sample_rate))))
    min_samples = max(keep + 1, int(round(float(min_s) * float(sample_rate))))
    pieces = []
    cursor = 0
    start = None
    for i, flag in enumerate(silent):
        if flag and start is None:
            start = i
        elif (not flag) and start is not None:
            a = start * hop
            b = min(wav.size, i * hop + win)
            if a > 0 and b < wav.size and (b - a) >= min_samples:
                pieces.append(wav[cursor:a])
                mid = a + max(0, ((b - a) - keep) // 2)
                pieces.append(wav[mid:mid + keep])
                cursor = b
            start = None
    pieces.append(wav[cursor:])
    return np.concatenate(pieces).astype(np.float32, copy=False)


def speech_silence_segments(samples, sample_rate, min_silence_s=0.20, thresh_dbfs=-45.0):
    wav = np.asarray(samples, dtype=np.float32).reshape(-1)
    hop = max(1, int(round(float(sample_rate) * 0.010)))
    win = max(hop, int(round(float(sample_rate) * 0.025)))
    if wav.size == 0:
        raise RuntimeError("avatar audio has no samples")
    if wav.size < win:
        return [("speech", wav)]
    thr = 10.0 ** (float(thresh_dbfs) / 20.0)
    n = 1 + max(0, (wav.size - win) // hop)
    silent = np.empty(n, dtype=bool)
    for i in range(n):
        sl = wav[i * hop:i * hop + win]
        silent[i] = float(np.sqrt(np.mean(np.square(sl)))) < thr
    min_hops = max(1, int(round(float(min_silence_s) / 0.010)))
    labels = np.zeros(wav.size, dtype=np.int8)
    start = None
    for i, flag in enumerate(list(silent) + [False]):
        if flag and start is None:
            start = i
        elif (not flag) and start is not None:
            if (i - start) >= min_hops:
                a = start * hop
                b = min(wav.size, (i - 1) * hop + win)
                labels[a:b] = 1
            start = None
    segments = []
    cursor = 0
    current = int(labels[0])
    for i in range(1, wav.size):
        if int(labels[i]) != current:
            kind = "silence" if current == 1 else "speech"
            segments.append((kind, wav[cursor:i]))
            cursor = i
            current = int(labels[i])
    kind = "silence" if current == 1 else "speech"
    segments.append((kind, wav[cursor:]))
    return segments


def synthesize_raw(text, voice_path, max_ref_seconds, pause_seconds=0.0):
    if not os.path.isfile(voice_path):
        raise SystemExit(f"reference wav not found: {voice_path}")
    from pokka.inference.tts import PokkaTTS

    t_load0 = time.time()
    tts = PokkaTTS.from_pretrained()
    seconds = float(max_ref_seconds)
    if seconds <= 0:
        with wave.open(voice_path, "rb") as handle:
            seconds = float(handle.getnframes()) / float(handle.getframerate())
    voice = tts.encode_voice(voice_path, max_seconds=seconds)
    sample_rate = int(getattr(tts, "SAMPLE_RATE", PokkaTTS.SAMPLE_RATE))
    pause_seconds = float(pause_seconds)
    units = split_sentences(text)
    pieces = []
    chunk_rows = []
    pause_rows = []
    t_synth0 = time.time()
    for index, unit in enumerate(units):
        unit_parts = []
        for pcm in tts.stream(
            unit,
            lang="en",
            voice=voice,
            variety="en-US",
            temp=0.25,
            pause_seconds=0,
            paragraph_pause_seconds=0,
        ):
            arr = np.asarray(pcm, dtype=np.float32).reshape(-1)
            if not arr.size:
                continue
            unix = time.time()
            unit_parts.append(arr)
            chunk_rows.append({
                "unix": unix,
                "samples": int(arr.size),
                "sample_rate": sample_rate,
                "sentence_index": index,
                "text": unit,
            })
        if not unit_parts:
            raise RuntimeError(f"Pokka produced 0 samples for {unit!r}")
        unit_wav = collapse_internal_silence(np.concatenate(unit_parts), sample_rate)
        if unit_wav.size == 0:
            raise RuntimeError(f"Pokka produced 0 samples for {unit!r}")
        pieces.append(unit_wav)
        if pause_seconds > 0 and index + 1 < len(units):
            n_pause = int(round(pause_seconds * sample_rate))
            if n_pause <= 0:
                raise RuntimeError("pause_seconds produced 0 samples")
            pieces.append(np.zeros(n_pause, dtype=np.float32))
            pause_rows.append({
                "after_sentence": index,
                "seconds": pause_seconds,
                "samples": n_pause,
                "unix": time.time(),
            })
    t_synth1 = time.time()
    if not pieces:
        raise RuntimeError("Pokka produced 0 samples")
    raw = np.concatenate(pieces).astype(np.float32, copy=False)
    backend = getattr(tts, "backend", "auto")
    del voice
    del tts
    gc.collect()
    return {
        "samples": raw,
        "sample_rate": sample_rate,
        "backend": backend,
        "load_unix": t_load0,
        "synth_start_unix": t_synth0,
        "synth_end_unix": t_synth1,
        "chunks": chunk_rows,
        "pauses": pause_rows,
        "sentences": units,
        "max_ref_seconds": seconds,
        "pause_seconds": pause_seconds,
    }


def pull_ready_frames(lib, ctx, sess, pull_buf, pull_cap, frame_bytes, frames_dir, frame_rows, fps, width, height):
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
            index = len(frame_rows)
            rgb = bytes(raw[i * frame_bytes:(i + 1) * frame_bytes])
            name = f"{index:06d}.png"
            write_png_rgb(os.path.join(frames_dir, name), width, height, rgb)
            frame_rows.append({
                "index": index,
                "file": f"frames/{name}",
                "unix": unix,
                "media_time_s": round(index / float(fps), 6),
            })
        pulled += n
    return pulled


def run_avatar(raw_samples, raw_sample_rate, portrait, home, frames_dir, cfg_scale, seed, nfe, backend, overlap,
               idle_seconds=0.0, reanchor_every=0, reanchor_max_defer=0, reanchor_fade="none", reanchor_fade_frames=0):
    p = home_paths(home)
    os.environ["AVATARFORCING_DEC_SKIP_LEVELS"] = "0"
    os.environ["AVATARFORCING_DEC_STRIDE"] = "1"
    lib = AvatarForcingLib(p["dll"])
    t_load0 = time.time()
    ctx = lib.load(p["gguf"], {"backend": backend, "overlap": bool(overlap)})
    t_load1 = time.time()
    info = lib.info(ctx)
    width = int(info.get("width", 512))
    height = int(info.get("height", 512))
    fps = int(info.get("fps", 25))
    model_sample_rate = int(info.get("sample_rate", 16000))
    block_frames = int(info.get("block_frames", 10))
    frame_bytes = width * height * 3
    session_opts = {
        "live": True,
        "cfg_scale": float(cfg_scale),
        "seed": int(seed),
        "nfe": int(nfe),
        "audio_mode": "raw",
        "live_queue_blocks": 6,
        "live_max_ahead_seconds": 30,
        "live_reanchor_every": int(reanchor_every),
        "live_reanchor_max_defer": int(reanchor_max_defer),
        "live_reanchor_fade": str(reanchor_fade),
        "live_reanchor_fade_frames": int(reanchor_fade_frames),
    }
    t_open0 = time.time()
    sess = lib.open_session(ctx, os.path.abspath(portrait), session_opts)
    t_open1 = time.time()
    raw = np.asarray(raw_samples, dtype=np.float32).reshape(-1)
    segments = speech_silence_segments(raw, int(raw_sample_rate))
    pull_cap = block_frames * 2
    pull_buf = (ctypes.c_uint8 * (pull_cap * frame_bytes))()
    frame_rows = []
    step_rows = []
    t_push = time.time()
    start_frame = 0
    speech_frame_count = 0
    idle_frame_count = 0

    def step_block(phase):
        while True:
            pull_ready_frames(lib, ctx, sess, pull_buf, pull_cap, frame_bytes, frames_dir, frame_rows, fps, width, height)
            t_step0 = time.time()
            rc = lib.step(ctx, sess)
            t_step1 = time.time()
            if rc == AVATARFORCING_LIVE_QUEUE_FULL:
                if pull_ready_frames(lib, ctx, sess, pull_buf, pull_cap, frame_bytes, frames_dir, frame_rows, fps, width, height) == 0:
                    time.sleep(0.005)
                continue
            st_now = lib.stats(sess)
            step_rows.append({
                "unix_start": t_step0,
                "unix_end": t_step1,
                "step_ms": round((t_step1 - t_step0) * 1000.0, 3),
                "rc": rc,
                "phase": phase,
                "reanchors": st_now.get("reanchors", 0),
                "next_frame": st_now.get("next_frame", 0),
            })
            pull_ready_frames(lib, ctx, sess, pull_buf, pull_cap, frame_bytes, frames_dir, frame_rows, fps, width, height)
            return rc

    try:
        consumed = 0
        pushed = False
        for index, (kind, segment) in enumerate(segments):
            consumed += int(segment.size)
            target = int(round(consumed / float(raw_sample_rate) * float(fps)))
            next_is_silence = index + 1 < len(segments) and segments[index + 1][0] == "silence"
            if kind == "speech":
                samples_f32 = array.array("f", segment.tolist())
                phrase_start = lib.push_phrase(ctx, sess, samples_f32, sample_rate=int(raw_sample_rate), at_frame=-1)
                if not pushed:
                    start_frame = phrase_start
                    pushed = True
                st = lib.stats(sess)
                if next_is_silence:
                    while (
                        st.get("next_frame", 0) + block_frames < target
                        and st.get("next_frame", 0) < st.get("speech_end", 0)
                    ):
                        step_block("speech")
                        st = lib.stats(sess)
                    lib.interrupt(ctx, sess, st.get("next_frame", 0))
                else:
                    while st.get("next_frame", 0) < st.get("speech_end", 0):
                        step_block("speech")
                        st = lib.stats(sess)
            else:
                lib.reanchor(ctx, sess)
                st = lib.stats(sess)
                while st.get("next_frame", 0) < target:
                    step_block("idle")
                    st = lib.stats(sess)
        drain_deadline = time.time() + 30.0
        while time.time() < drain_deadline:
            pull_ready_frames(lib, ctx, sess, pull_buf, pull_cap, frame_bytes, frames_dir, frame_rows, fps, width, height)
            st = lib.stats(sess)
            if st.get("queued_frames", 0) == 0 and lib.frames_ready(sess) == 0:
                break
            time.sleep(0.01)
        pull_ready_frames(lib, ctx, sess, pull_buf, pull_cap, frame_bytes, frames_dir, frame_rows, fps, width, height)
        speech_frame_count = len(frame_rows)
        idle_seconds = float(idle_seconds)
        if idle_seconds > 0:
            lib.reanchor(ctx, sess)
            idle_blocks = int(math.ceil(idle_seconds * float(fps) / float(block_frames)))
            for _ in range(idle_blocks):
                step_block("idle")
            drain_deadline = time.time() + 30.0
            while time.time() < drain_deadline:
                pull_ready_frames(lib, ctx, sess, pull_buf, pull_cap, frame_bytes, frames_dir, frame_rows, fps, width, height)
                st = lib.stats(sess)
                if st.get("queued_frames", 0) == 0 and lib.frames_ready(sess) == 0:
                    break
                time.sleep(0.01)
            pull_ready_frames(lib, ctx, sess, pull_buf, pull_cap, frame_bytes, frames_dir, frame_rows, fps, width, height)
            idle_frame_count = len(frame_rows) - speech_frame_count
        final_stats = lib.stats(sess)
    finally:
        lib.lib.avatarforcing_session_close(sess)
        lib.lib.avatarforcing_free(ctx)
    return {
        "info": info,
        "width": width,
        "height": height,
        "fps": fps,
        "model_sample_rate": model_sample_rate,
        "block_frames": block_frames,
        "load_start_unix": t_load0,
        "load_end_unix": t_load1,
        "open_start_unix": t_open0,
        "open_end_unix": t_open1,
        "push_unix": t_push,
        "phrase_start_frame": start_frame,
        "frames": frame_rows,
        "steps": step_rows,
        "stats": final_stats,
        "speech_frames": speech_frame_count,
        "idle_frames": idle_frame_count,
        "idle_seconds": float(idle_seconds),
        "reanchor_every": int(reanchor_every),
        "reanchor_max_defer": int(reanchor_max_defer),
        "conversion": {
            "from_sample_rate": int(raw_sample_rate),
            "to_sample_rate": model_sample_rate,
            "where": "avatarforcing_session_push_phrase resamples when the phrase rate differs from the model rate",
        },
    }


def parse_args():
    parser = argparse.ArgumentParser(description="Synthesize speech locally and run the avatar model. Writes frames, raw audio, timestamps, spectrogram, and timing.")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--say", default=None, help="Text to synthesize")
    src.add_argument("--say-file", default=None, help="UTF-8 text file to synthesize")
    parser.add_argument("--out-dir", default=None, help="Output directory (default: avatar/logs/local_speech_<timestamp>)")
    parser.add_argument("--ref", default=None, help="512x512 portrait")
    parser.add_argument("--voice", default=None, help="reference.wav for Pokka cloning")
    parser.add_argument("--home", default=default_home_dir(), help="Ready avatar home")
    parser.add_argument("--max-ref-seconds", type=float, default=5.0, help="Seconds of reference.wav to encode (default 5.0; <=0 uses the full clip)")
    parser.add_argument("--cfg-scale", type=float, default=1.0)
    parser.add_argument("--seed", type=int, default=108)
    parser.add_argument("--nfe", type=int, default=3)
    parser.add_argument("--backend", default="cuda")
    parser.add_argument("--no-overlap", dest="overlap", action="store_false", default=True)
    parser.add_argument("--pause-seconds", type=float, default=0.0, help="Insert this many seconds of digital silence between sentences")
    parser.add_argument("--idle-seconds", type=float, default=0.0, help="After speech, keep stepping native idle for this many seconds")
    parser.add_argument("--reanchor-every", type=int, default=0, help="Idle reanchor interval in blocks (0 disables)")
    parser.add_argument("--reanchor-max-defer", type=int, default=0, help="Forced reanchor after this many blocks")
    parser.add_argument("--reanchor-fade", default="none", help="Reanchor fade: pixel, latent, or none")
    parser.add_argument("--reanchor-fade-frames", type=int, default=0)
    return parser.parse_args()


def load_text(args):
    if args.say is not None:
        text = str(args.say).strip()
    else:
        text = open(args.say_file, "r", encoding="utf-8").read().strip()
    if not text:
        raise SystemExit("text is empty")
    return text


def main():
    if sys.version_info < (3, 12):
        raise SystemExit("This runner needs Python 3.12 or newer for Pokka.")
    args = parse_args()
    text = load_text(args)
    home = os.path.abspath(args.home)
    if not is_home_ready(home):
        raise SystemExit(f"avatar home is not ready: {home}")
    portrait = resolve_ref(args.ref)
    voice_path = os.path.abspath(args.voice) if args.voice else default_voice_path()
    stamp = time.strftime("%Y%m%d_%H%M%S")
    out_dir = os.path.abspath(args.out_dir) if args.out_dir else os.path.join(AVATAR_DIR, "logs", f"local_speech_{stamp}")
    frames_dir = os.path.join(out_dir, "frames")
    if os.path.isdir(frames_dir):
        for name in os.listdir(frames_dir):
            if name.endswith(".png"):
                os.remove(os.path.join(frames_dir, name))
    os.makedirs(frames_dir, exist_ok=True)
    run_start = time.time()

    synth = synthesize_raw(text, voice_path, args.max_ref_seconds, pause_seconds=args.pause_seconds)
    raw = synth["samples"]
    raw_sr = synth["sample_rate"]
    delay_samples = int(round(CONSUMED_AUDIO_DELAY_S * float(raw_sr)))
    raw = np.concatenate([np.zeros(delay_samples, dtype=np.float32), raw])
    raw_f32_path = os.path.join(out_dir, "raw_audio.f32")
    raw_wav_path = os.path.join(out_dir, "raw_audio.wav")
    raw.astype("<f4").tofile(raw_f32_path)
    write_wav_f32(raw_wav_path, raw, raw_sr)
    spectrogram_path = os.path.join(out_dir, "spectrogram.ppm")
    spectrogram_meta = write_spectrogram_ppm(spectrogram_path, raw, raw_sr)

    avatar = run_avatar(
        raw, raw_sr, portrait, home, frames_dir,
        args.cfg_scale, args.seed, args.nfe, args.backend, args.overlap,
        idle_seconds=args.idle_seconds,
        reanchor_every=args.reanchor_every,
        reanchor_max_defer=args.reanchor_max_defer,
        reanchor_fade=args.reanchor_fade,
        reanchor_fade_frames=args.reanchor_fade_frames,
    )
    if args.idle_seconds > 0:
        pad = int(round(float(args.idle_seconds) * raw_sr))
        analysis = np.concatenate([raw, np.zeros(pad, dtype=np.float32)])
    else:
        analysis = raw
    analysis.astype("<f4").tofile(os.path.join(out_dir, "analysis_audio.f32"))
    write_wav_f32(os.path.join(out_dir, "analysis_audio.wav"), analysis, raw_sr)
    run_end = time.time()

    timestamps = {
        "run_start_unix": run_start,
        "run_end_unix": run_end,
        "synth": {
            "load_unix": synth["load_unix"],
            "start_unix": synth["synth_start_unix"],
            "end_unix": synth["synth_end_unix"],
            "chunks": synth["chunks"],
            "pauses": synth["pauses"],
            "sentences": synth["sentences"],
        },
        "avatar": {
            "load_start_unix": avatar["load_start_unix"],
            "load_end_unix": avatar["load_end_unix"],
            "open_start_unix": avatar["open_start_unix"],
            "open_end_unix": avatar["open_end_unix"],
            "push_unix": avatar["push_unix"],
            "frames": avatar["frames"],
            "steps": avatar["steps"],
        },
    }
    with open(os.path.join(out_dir, "timestamps.json"), "w", encoding="utf-8") as handle:
        json.dump(timestamps, handle, indent=2)

    timing_path = os.path.join(out_dir, "timing.csv")
    with open(timing_path, "w", encoding="utf-8", newline="") as handle:
        handle.write("kind,index,unix,media_time_s,step_ms\n")
        handle.write(f"synth_start,,{synth['synth_start_unix']:.6f},,\n")
        handle.write(f"synth_end,,{synth['synth_end_unix']:.6f},,\n")
        for row in synth["chunks"]:
            handle.write(f"synth_chunk,{row['samples']},{row['unix']:.6f},,\n")
        for row in synth["pauses"]:
            handle.write(f"pause,{row['samples']},{row['unix']:.6f},,\n")
        handle.write(f"avatar_push,,{avatar['push_unix']:.6f},,\n")
        for row in avatar["steps"]:
            handle.write(f"avatar_step,,{row['unix_end']:.6f},,{row['step_ms']}\n")
        for row in avatar["frames"]:
            handle.write(f"frame,{row['index']},{row['unix']:.6f},{row['media_time_s']},\n")

    rms = float(np.sqrt(np.mean(np.square(raw)))) if raw.size else 0.0
    peak = float(np.max(np.abs(raw))) if raw.size else 0.0
    summary = {
        "text": text,
        "out_dir": out_dir,
        "portrait": portrait,
        "voice": voice_path,
        "home": home,
        "raw_audio": {
            "f32": raw_f32_path,
            "wav": raw_wav_path,
            "sample_rate": raw_sr,
            "samples": int(raw.size),
            "duration_s": round(float(raw.size) / float(raw_sr), 6),
            "rms": rms,
            "peak": peak,
            "rms_dbfs": round(20.0 * math.log10(max(rms, 1e-9)), 3),
            "peak_dbfs": round(20.0 * math.log10(max(peak, 1e-9)), 3),
        },
        "pokka": {
            "backend": synth["backend"],
            "max_ref_seconds": synth["max_ref_seconds"],
            "lang": "en",
            "variety": "en-US",
            "temp": 0.25,
            "pause_seconds": synth["pause_seconds"],
            "sentences": synth["sentences"],
        },
        "avatar": {
            "frames": len(avatar["frames"]),
            "speech_frames": avatar["speech_frames"],
            "idle_frames": avatar["idle_frames"],
            "idle_seconds": avatar["idle_seconds"],
            "fps": avatar["fps"],
            "width": avatar["width"],
            "height": avatar["height"],
            "model_sample_rate": avatar["model_sample_rate"],
            "phrase_start_frame": avatar["phrase_start_frame"],
            "conversion": avatar["conversion"],
            "stats": avatar["stats"],
            "settings": {
                "cfg_scale": args.cfg_scale,
                "seed": args.seed,
                "nfe": args.nfe,
                "backend": args.backend,
                "overlap": bool(args.overlap),
                "reanchor_every": args.reanchor_every,
                "reanchor_max_defer": args.reanchor_max_defer,
                "reanchor_fade": args.reanchor_fade,
                "reanchor_fade_frames": args.reanchor_fade_frames,
            },
        },
        "spectrogram": spectrogram_path,
        "spectrogram_meta": spectrogram_meta,
        "timestamps": os.path.join(out_dir, "timestamps.json"),
        "timing_csv": timing_path,
        "run_start_unix": run_start,
        "run_end_unix": run_end,
        "elapsed_s": round(run_end - run_start, 3),
    }
    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    print(json.dumps({"out_dir": out_dir, "frames": len(avatar["frames"]), "raw_samples": int(raw.size), "raw_sample_rate": raw_sr}, indent=2))


if __name__ == "__main__":
    main()

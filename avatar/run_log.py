#!/usr/bin/env python3
"""Live-run media logger for Trident.

A run writes the streams the measurement tools consume:
  - arrived PCM and played PCM, flushed packet by packet with timestamps
  - optional WAV copies of those PCM streams, written only on close()
  - the float32 phrases that enter the avatar model, with sample count and start frame
  - interrupt and reanchor calls at the model boundary
  - every generated frame as WebP, in order, plus each pull from the model
  - every played frame as WebP, in order
  - per-frame media time and Unix time
  - laptop sent PCM, plus received fMP4, audio, and video packets with timestamps
  - a manifest that names those files

PCM, WebP, and laptop receive packets are the records that survive a hang or
kill. WAV is not the only audio record. Operational text events go into the
same run directory. This module is the logging path for the NVIDIA avatar
server and for helpers.py on the laptop.
"""
import csv
import datetime
import json
import os
import queue
import struct
import threading
import time
import traceback
import wave
from io import BytesIO

from PIL import Image


AUDIO_CHANNELS = 1
AUDIO_SAMPLE_WIDTH = 2
AUDIO_ENCODING = "s16le"
MODEL_PHRASE_ENCODING = "f32le"
MODEL_PHRASE_SAMPLE_WIDTH = 4
VIDEO_PIXEL_FORMAT = "rgb24"
VIDEO_STORAGE_FORMAT = "webp"
VIDEO_STORAGE_EXT = ".webp"
WEBP_QUALITY = 95
WEBP_METHOD = 0


def default_log_dir():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")


def write_wav_s16le(wav_path, pcm_path, sample_rate):
    with open(pcm_path, "rb") as src:
        pcm = src.read()
    with wave.open(wav_path, "wb") as wav:
        wav.setnchannels(AUDIO_CHANNELS)
        wav.setsampwidth(AUDIO_SAMPLE_WIDTH)
        wav.setframerate(int(sample_rate))
        wav.writeframes(pcm)
    return len(pcm) // AUDIO_SAMPLE_WIDTH


def write_wav_f32le(wav_path, pcm_path, sample_rate):
    with open(pcm_path, "rb") as src:
        pcm = src.read()
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(pcm),
        b"WAVE",
        b"fmt ",
        16,
        3,
        AUDIO_CHANNELS,
        int(sample_rate),
        int(sample_rate) * MODEL_PHRASE_SAMPLE_WIDTH,
        MODEL_PHRASE_SAMPLE_WIDTH,
        32,
        b"data",
        len(pcm),
    )
    with open(wav_path, "wb") as wav:
        wav.write(header)
        wav.write(pcm)
    return len(pcm) // MODEL_PHRASE_SAMPLE_WIDTH


def encode_frame_webp(rgb_bytes, width, height):
    image = Image.frombytes("RGB", (int(width), int(height)), rgb_bytes)
    buf = BytesIO()
    image.save(buf, format="WEBP", quality=WEBP_QUALITY, method=WEBP_METHOD)
    return buf.getvalue()


def write_bytes_replace(path, data):
    tmp = path + ".tmp"
    with open(tmp, "wb") as handle:
        handle.write(data)
        handle.flush()
    os.replace(tmp, path)


class RunLog:
    """One live run: media streams, timestamps, events, and a manifest."""

    def __init__(self):
        self._lock = threading.Lock()
        self._q = queue.Queue()
        self._writer = None
        self._closed = False
        self._media_started = False
        self.run_dir = None
        self.run_id = None
        self.manifest_path = None
        self.role = None
        self.sample_rate = None
        self.width = None
        self.height = None
        self.fps = None
        self.frame_bytes = None
        self.started_unix = None
        self._event_log = None
        self._event_jsonl = None
        self._arrived_pcm = None
        self._played_pcm = None
        self._model_phrase_pcm = None
        self._sent_pcm = None
        self._recv_mp4 = None
        self._recv_audio = None
        self._recv_video = None
        self._generated_dir = None
        self._played_dir = None
        self._arrived_csv = None
        self._played_csv = None
        self._model_phrase_csv = None
        self._model_reset_csv = None
        self._model_pull_csv = None
        self._sent_csv = None
        self._recv_csv = None
        self._recv_audio_csv = None
        self._recv_video_csv = None
        self._generated_csv = None
        self._played_frames_csv = None
        self._arrived_csv_writer = None
        self._played_csv_writer = None
        self._model_phrase_csv_writer = None
        self._model_reset_csv_writer = None
        self._model_pull_csv_writer = None
        self._sent_csv_writer = None
        self._recv_csv_writer = None
        self._recv_audio_csv_writer = None
        self._recv_video_csv_writer = None
        self._generated_csv_writer = None
        self._played_frames_csv_writer = None
        self._arrived_samples = 0
        self._played_samples = 0
        self._model_phrase_samples = 0
        self._sent_samples = 0
        self._recv_bytes = 0
        self._recv_audio_bytes = 0
        self._recv_video_bytes = 0
        self._generated_frames = 0
        self._played_frames = 0
        self._arrived_chunks = 0
        self._played_chunks = 0
        self._model_phrase_chunks = 0
        self._model_resets = 0
        self._model_pulls = 0
        self._sent_chunks = 0
        self._recv_packets = 0
        self._recv_audio_packets = 0
        self._recv_video_packets = 0
        self.files = {}

    def start(self, log_dir=None, role="nvidia-avatar"):
        with self._lock:
            if self.run_dir is not None:
                return self.run_dir
            root = os.path.abspath(log_dir or default_log_dir())
            os.makedirs(root, exist_ok=True)
            now = datetime.datetime.now().astimezone()
            self.run_id = f"{now.strftime('%Y%m%d_%H%M%S')}_pid{os.getpid()}"
            prefix = "helpers" if role == "laptop-helpers" else "avatar_live"
            self.run_dir = os.path.join(root, f"{prefix}_{self.run_id}")
            os.makedirs(self.run_dir, exist_ok=True)
            self.role = role
            self.started_unix = time.time()
            self.manifest_path = os.path.join(self.run_dir, "manifest.json")
            self.files = {
                "manifest": "manifest.json",
                "events_log": "events.log",
                "events_jsonl": "events.jsonl",
            }
            self._event_log = open(os.path.join(self.run_dir, "events.log"), "a", encoding="utf-8", buffering=1)
            self._event_jsonl = open(os.path.join(self.run_dir, "events.jsonl"), "a", encoding="utf-8", buffering=1)
            latest = os.path.join(root, "LATEST_RUN.txt")
            with open(latest, "w", encoding="utf-8") as handle:
                handle.write(
                    f"run_id={self.run_id}\n"
                    f"run_dir={self.run_dir}\n"
                    f"manifest={self.manifest_path}\n"
                )
            self._write_manifest_locked(ended_unix=None)
            self._writer = threading.Thread(target=self._writer_loop, name="RunLogWriter", daemon=True)
            self._writer.start()
            return self.run_dir

    def start_media(self, sample_rate, width=None, height=None, fps=None):
        if self.run_dir is None:
            self.start()
        with self._lock:
            if self._media_started:
                return
            self.sample_rate = int(sample_rate)
            self.width = int(width) if width is not None else None
            self.height = int(height) if height is not None else None
            self.fps = int(fps) if fps is not None else None
            if self.width is not None and self.height is not None:
                self.frame_bytes = self.width * self.height * 3
            if self.role == "laptop-helpers":
                self.files.update({
                    "sent_pcm": "sent.s16le",
                    "sent_wav": "sent.wav",
                    "sent_index": "sent.csv",
                    "recv_mp4": "recv.mp4",
                    "recv_index": "recv.csv",
                    "recv_audio": "recv_audio.bin",
                    "recv_audio_index": "recv_audio.csv",
                    "recv_video": "recv_video.bin",
                    "recv_video_index": "recv_video.csv",
                })
                self._sent_pcm = open(os.path.join(self.run_dir, "sent.s16le"), "wb")
                self._sent_csv = open(os.path.join(self.run_dir, "sent.csv"), "w", encoding="utf-8", newline="")
                self._sent_csv_writer = csv.writer(self._sent_csv)
                self._sent_csv_writer.writerow(
                    ["index", "unix", "sample_offset", "sample_count", "media_time_s"]
                )
                self._sent_csv.flush()
                self._recv_mp4 = open(os.path.join(self.run_dir, "recv.mp4"), "wb")
                self._recv_audio = open(os.path.join(self.run_dir, "recv_audio.bin"), "wb")
                self._recv_video = open(os.path.join(self.run_dir, "recv_video.bin"), "wb")
                self._recv_csv = open(os.path.join(self.run_dir, "recv.csv"), "w", encoding="utf-8", newline="")
                self._recv_audio_csv = open(os.path.join(self.run_dir, "recv_audio.csv"), "w", encoding="utf-8", newline="")
                self._recv_video_csv = open(os.path.join(self.run_dir, "recv_video.csv"), "w", encoding="utf-8", newline="")
                self._recv_csv_writer = csv.writer(self._recv_csv)
                self._recv_audio_csv_writer = csv.writer(self._recv_audio_csv)
                self._recv_video_csv_writer = csv.writer(self._recv_video_csv)
                recv_header = ["index", "unix", "byte_offset", "byte_count", "kind", "media_time_s"]
                track_header = ["index", "unix", "byte_offset", "byte_count", "media_time_s"]
                self._recv_csv_writer.writerow(recv_header)
                self._recv_audio_csv_writer.writerow(track_header)
                self._recv_video_csv_writer.writerow(track_header)
                self._recv_csv.flush()
                self._recv_audio_csv.flush()
                self._recv_video_csv.flush()
            else:
                self.files.update({
                    "arrived_pcm": "arrived.s16le",
                    "arrived_wav": "arrived.wav",
                    "arrived_index": "arrived.csv",
                    "played_pcm": "played.s16le",
                    "played_wav": "played.wav",
                    "played_index": "played.csv",
                    "generated_frames_dir": "generated_frames",
                    "generated_frames_index": "generated_frames.csv",
                    "played_frames_dir": "played_frames",
                    "played_frames_index": "played_frames.csv",
                    "model_phrase_pcm": "model_phrases.f32le",
                    "model_phrase_wav": "model_phrases.wav",
                    "model_phrase_index": "model_phrases.csv",
                    "model_reset_index": "model_resets.csv",
                    "model_pull_index": "model_pulls.csv",
                })
                self._arrived_pcm = open(os.path.join(self.run_dir, "arrived.s16le"), "wb")
                self._played_pcm = open(os.path.join(self.run_dir, "played.s16le"), "wb")
                self._model_phrase_pcm = open(os.path.join(self.run_dir, "model_phrases.f32le"), "wb")
                self._generated_dir = os.path.join(self.run_dir, "generated_frames")
                self._played_dir = os.path.join(self.run_dir, "played_frames")
                os.makedirs(self._generated_dir, exist_ok=True)
                os.makedirs(self._played_dir, exist_ok=True)
                self._arrived_csv = open(os.path.join(self.run_dir, "arrived.csv"), "w", encoding="utf-8", newline="")
                self._played_csv = open(os.path.join(self.run_dir, "played.csv"), "w", encoding="utf-8", newline="")
                self._model_phrase_csv = open(os.path.join(self.run_dir, "model_phrases.csv"), "w", encoding="utf-8", newline="")
                self._model_reset_csv = open(os.path.join(self.run_dir, "model_resets.csv"), "w", encoding="utf-8", newline="")
                self._model_pull_csv = open(os.path.join(self.run_dir, "model_pulls.csv"), "w", encoding="utf-8", newline="")
                self._generated_csv = open(os.path.join(self.run_dir, "generated_frames.csv"), "w", encoding="utf-8", newline="")
                self._played_frames_csv = open(os.path.join(self.run_dir, "played_frames.csv"), "w", encoding="utf-8", newline="")
                self._arrived_csv_writer = csv.writer(self._arrived_csv)
                self._played_csv_writer = csv.writer(self._played_csv)
                self._model_phrase_csv_writer = csv.writer(self._model_phrase_csv)
                self._model_reset_csv_writer = csv.writer(self._model_reset_csv)
                self._model_pull_csv_writer = csv.writer(self._model_pull_csv)
                self._generated_csv_writer = csv.writer(self._generated_csv)
                self._played_frames_csv_writer = csv.writer(self._played_frames_csv)
                audio_header = ["index", "unix", "sample_offset", "sample_count", "media_time_s"]
                phrase_header = [
                    "index", "unix", "sample_offset", "sample_count", "media_time_s",
                    "start_frame", "sample_rate", "at_frame",
                ]
                reset_header = ["index", "unix", "kind", "at_frame", "result_frame"]
                pull_header = ["index", "unix", "n_frames", "first_frame_index"]
                frame_header = ["index", "unix", "media_time_s", "filename"]
                self._arrived_csv_writer.writerow(audio_header)
                self._played_csv_writer.writerow(audio_header)
                self._model_phrase_csv_writer.writerow(phrase_header)
                self._model_reset_csv_writer.writerow(reset_header)
                self._model_pull_csv_writer.writerow(pull_header)
                self._generated_csv_writer.writerow(frame_header)
                self._played_frames_csv_writer.writerow(frame_header)
                self._arrived_csv.flush()
                self._played_csv.flush()
                self._model_phrase_csv.flush()
                self._model_reset_csv.flush()
                self._model_pull_csv.flush()
                self._generated_csv.flush()
                self._played_frames_csv.flush()
            self._media_started = True
            self._write_manifest_locked(ended_unix=None)

    def write_event_line(self, line, record):
        if self._event_log is None:
            return
        with self._lock:
            if self._closed:
                return
            self._event_log.write(line + "\n")
            self._event_log.flush()
            self._event_jsonl.write(json.dumps(record, ensure_ascii=False) + "\n")
            self._event_jsonl.flush()

    def write_arrived(self, pcm_bytes, unix=None):
        self._enqueue(("arrived", bytes(pcm_bytes), float(unix if unix is not None else time.time())))

    def write_played_audio(self, pcm_bytes, unix=None):
        self._enqueue(("played_audio", bytes(pcm_bytes), float(unix if unix is not None else time.time())))

    def write_model_phrase(self, samples_f32, start_frame, sample_rate, at_frame, unix=None):
        self._enqueue((
            "model_phrase",
            samples_f32.tobytes(),
            int(start_frame),
            int(sample_rate),
            int(at_frame),
            float(unix if unix is not None else time.time()),
        ))

    def write_model_reset(self, kind, at_frame, result_frame, unix=None):
        self._enqueue((
            "model_reset",
            str(kind),
            int(at_frame),
            int(result_frame),
            float(unix if unix is not None else time.time()),
        ))

    def write_model_pull(self, n_frames, first_frame_index, unix=None):
        self._enqueue((
            "model_pull",
            int(n_frames),
            int(first_frame_index),
            float(unix if unix is not None else time.time()),
        ))

    def write_sent(self, pcm_bytes, unix=None):
        self._enqueue(("sent", bytes(pcm_bytes), float(unix if unix is not None else time.time())))

    def write_recv_packet(self, packet, kind, unix=None, media_time_s=None):
        self._write_recv("packet", bytes(packet), kind, unix, media_time_s)

    def write_recv_audio(self, packet, unix=None, media_time_s=None):
        self._write_recv("audio", bytes(packet), "audio", unix, media_time_s)

    def write_recv_video(self, packet, unix=None, media_time_s=None):
        self._write_recv("video", bytes(packet), "video", unix, media_time_s)

    def _write_recv(self, which, packet, kind, unix, media_time_s):
        unix = float(unix if unix is not None else time.time())
        media_txt = "" if media_time_s is None else f"{float(media_time_s):.6f}"
        with self._lock:
            if self.run_dir is None or not self._media_started or self._closed:
                return
            if which == "packet":
                handle, csv_writer, csv_handle = self._recv_mp4, self._recv_csv_writer, self._recv_csv
                offset = self._recv_bytes
                index = self._recv_packets
                self._recv_mp4.write(packet)
                self._recv_bytes += len(packet)
                self._recv_packets += 1
                csv_writer.writerow([index, f"{unix:.6f}", offset, len(packet), kind, media_txt])
            elif which == "audio":
                handle, csv_writer, csv_handle = self._recv_audio, self._recv_audio_csv_writer, self._recv_audio_csv
                offset = self._recv_audio_bytes
                index = self._recv_audio_packets
                self._recv_audio.write(packet)
                self._recv_audio_bytes += len(packet)
                self._recv_audio_packets += 1
                csv_writer.writerow([index, f"{unix:.6f}", offset, len(packet), media_txt])
            else:
                handle, csv_writer, csv_handle = self._recv_video, self._recv_video_csv_writer, self._recv_video_csv
                offset = self._recv_video_bytes
                index = self._recv_video_packets
                self._recv_video.write(packet)
                self._recv_video_bytes += len(packet)
                self._recv_video_packets += 1
                csv_writer.writerow([index, f"{unix:.6f}", offset, len(packet), media_txt])
            handle.flush()
            csv_handle.flush()

    def write_generated_frames(self, rgb_bytes, n_frames, unix=None):
        self._enqueue((
            "generated_frames",
            bytes(rgb_bytes),
            int(n_frames),
            float(unix if unix is not None else time.time()),
        ))

    def write_played_frames(self, rgb_bytes, n_frames, unix=None):
        self._enqueue((
            "played_frames",
            bytes(rgb_bytes),
            int(n_frames),
            float(unix if unix is not None else time.time()),
        ))

    def close(self):
        writer = None
        with self._lock:
            if self.run_dir is None or self._closed:
                return
            self._closed = True
            writer = self._writer
        self._q.put(None)
        if writer is not None:
            writer.join(timeout=30.0)
        with self._lock:
            self._finish_media_locked()
            self._write_manifest_locked(ended_unix=time.time())
            for handle in (self._event_log, self._event_jsonl):
                if handle is not None:
                    handle.flush()
                    os.fsync(handle.fileno())
                    handle.close()
            self._event_log = None
            self._event_jsonl = None

    def _enqueue(self, item):
        if self.run_dir is None or not self._media_started or self._closed:
            return
        self._q.put(item)

    def _writer_loop(self):
        while True:
            item = self._q.get()
            if item is None:
                break
            kind = item[0]
            if kind == "arrived":
                self._append_audio("arrived", item[1], item[2])
            elif kind == "played_audio":
                self._append_audio("played", item[1], item[2])
            elif kind == "sent":
                self._append_audio("sent", item[1], item[2])
            elif kind == "model_phrase":
                self._append_model_phrase(item[1], item[2], item[3], item[4], item[5])
            elif kind == "model_reset":
                self._append_model_reset(item[1], item[2], item[3], item[4])
            elif kind == "model_pull":
                self._append_model_pull(item[1], item[2], item[3])
            elif kind == "generated_frames":
                self._append_frames("generated", item[1], item[2], item[3])
            elif kind == "played_frames":
                self._append_frames("played", item[1], item[2], item[3])

    def _append_audio(self, which, pcm_bytes, unix):
        if len(pcm_bytes) & 1:
            pcm_bytes = pcm_bytes[:-1]
        samples = len(pcm_bytes) // AUDIO_SAMPLE_WIDTH
        if which == "arrived":
            handle, csv_writer = self._arrived_pcm, self._arrived_csv_writer
            offset = self._arrived_samples
            index = self._arrived_chunks
            self._arrived_pcm.write(pcm_bytes)
            self._arrived_samples += samples
            self._arrived_chunks += 1
        elif which == "played":
            handle, csv_writer = self._played_pcm, self._played_csv_writer
            offset = self._played_samples
            index = self._played_chunks
            self._played_pcm.write(pcm_bytes)
            self._played_samples += samples
            self._played_chunks += 1
        else:
            handle, csv_writer = self._sent_pcm, self._sent_csv_writer
            offset = self._sent_samples
            index = self._sent_chunks
            self._sent_pcm.write(pcm_bytes)
            self._sent_samples += samples
            self._sent_chunks += 1
        media_time_s = offset / float(self.sample_rate)
        csv_writer.writerow([index, f"{unix:.6f}", offset, samples, f"{media_time_s:.6f}"])
        handle.flush()
        if which == "arrived":
            self._arrived_csv.flush()
        elif which == "played":
            self._played_csv.flush()
        else:
            self._sent_csv.flush()

    def _append_model_phrase(self, pcm_bytes, start_frame, sample_rate, at_frame, unix):
        samples = len(pcm_bytes) // MODEL_PHRASE_SAMPLE_WIDTH
        offset = self._model_phrase_samples
        index = self._model_phrase_chunks
        self._model_phrase_pcm.write(pcm_bytes)
        self._model_phrase_samples += samples
        self._model_phrase_chunks += 1
        media_time_s = offset / float(sample_rate)
        self._model_phrase_csv_writer.writerow([
            index,
            f"{unix:.6f}",
            offset,
            samples,
            f"{media_time_s:.6f}",
            start_frame,
            sample_rate,
            at_frame,
        ])
        self._model_phrase_pcm.flush()
        self._model_phrase_csv.flush()

    def _append_model_reset(self, kind, at_frame, result_frame, unix):
        index = self._model_resets
        self._model_resets += 1
        self._model_reset_csv_writer.writerow([
            index,
            f"{unix:.6f}",
            kind,
            at_frame,
            result_frame,
        ])
        self._model_reset_csv.flush()

    def _append_model_pull(self, n_frames, first_frame_index, unix):
        index = self._model_pulls
        self._model_pulls += 1
        self._model_pull_csv_writer.writerow([
            index,
            f"{unix:.6f}",
            n_frames,
            first_frame_index,
        ])
        self._model_pull_csv.flush()

    def _append_frames(self, which, rgb_bytes, n_frames, unix):
        frame_bytes = self.frame_bytes
        if frame_bytes is None:
            raise RuntimeError("run log video size is not set")
        expected = n_frames * frame_bytes
        if len(rgb_bytes) < expected:
            raise RuntimeError(f"RGB block has {len(rgb_bytes)} bytes, need {expected}")
        if which == "generated":
            frame_dir = self._generated_dir
            dir_name = "generated_frames"
            csv_handle = self._generated_csv
            csv_writer = self._generated_csv_writer
            index0 = self._generated_frames
        else:
            frame_dir = self._played_dir
            dir_name = "played_frames"
            csv_handle = self._played_frames_csv
            csv_writer = self._played_frames_csv_writer
            index0 = self._played_frames
        fps = float(self.fps)
        for i in range(n_frames):
            index = index0 + i
            start = i * frame_bytes
            filename = f"{dir_name}/{index:08d}{VIDEO_STORAGE_EXT}"
            encoded = encode_frame_webp(
                rgb_bytes[start:start + frame_bytes],
                self.width,
                self.height,
            )
            write_bytes_replace(os.path.join(frame_dir, f"{index:08d}{VIDEO_STORAGE_EXT}"), encoded)
            media_time_s = index / fps
            csv_writer.writerow([index, f"{unix:.6f}", f"{media_time_s:.6f}", filename])
            csv_handle.flush()
        if which == "generated":
            self._generated_frames += n_frames
        else:
            self._played_frames += n_frames

    def _finish_media_locked(self):
        pairs = []
        if self.role == "laptop-helpers" and self._sent_pcm is not None:
            pairs.append(("sent.s16le", "sent.wav", self._sent_pcm, self._sent_csv))
            for handle in (self._recv_mp4, self._recv_audio, self._recv_video, self._recv_csv, self._recv_audio_csv, self._recv_video_csv):
                if handle is not None:
                    handle.flush()
                    handle.close()
        elif self._arrived_pcm is not None:
            pairs.extend([
                ("arrived.s16le", "arrived.wav", self._arrived_pcm, self._arrived_csv),
                ("played.s16le", "played.wav", self._played_pcm, self._played_csv),
            ])
        for pcm_name, wav_name, pcm_handle, csv_handle in pairs:
            pcm_handle.flush()
            pcm_handle.close()
            csv_handle.flush()
            csv_handle.close()
            write_wav_s16le(
                os.path.join(self.run_dir, wav_name),
                os.path.join(self.run_dir, pcm_name),
                self.sample_rate,
            )
        if self._model_phrase_pcm is not None:
            self._model_phrase_pcm.flush()
            self._model_phrase_pcm.close()
            self._model_phrase_csv.flush()
            self._model_phrase_csv.close()
            write_wav_f32le(
                os.path.join(self.run_dir, "model_phrases.wav"),
                os.path.join(self.run_dir, "model_phrases.f32le"),
                self.sample_rate,
            )
        for handle in (
            self._generated_csv,
            self._played_frames_csv,
            self._model_reset_csv,
            self._model_pull_csv,
        ):
            if handle is not None:
                handle.flush()
                handle.close()
        self._sent_pcm = None
        self._recv_mp4 = None
        self._recv_audio = None
        self._recv_video = None
        self._recv_csv = None
        self._recv_audio_csv = None
        self._recv_video_csv = None
        self._arrived_pcm = None
        self._played_pcm = None
        self._model_phrase_pcm = None
        self._generated_dir = None
        self._played_dir = None
        self._model_phrase_csv = None
        self._model_reset_csv = None
        self._model_pull_csv = None

    def _manifest_dict(self, ended_unix):
        audio = None
        video = None
        counts = {}
        if self.sample_rate is not None:
            audio = {
                "sample_rate": self.sample_rate,
                "channels": AUDIO_CHANNELS,
                "sample_width_bytes": AUDIO_SAMPLE_WIDTH,
                "encoding": AUDIO_ENCODING,
                "media_clock": "sample_offset / sample_rate",
            }
        if self.width is not None:
            video = {
                "width": self.width,
                "height": self.height,
                "fps": self.fps,
                "pixel_format": VIDEO_PIXEL_FORMAT,
                "storage_format": VIDEO_STORAGE_FORMAT,
                "storage_ext": VIDEO_STORAGE_EXT,
                "webp_quality": WEBP_QUALITY,
                "webp_method": WEBP_METHOD,
                "frame_bytes": self.frame_bytes,
                "media_clock": "frame_index / fps",
            }
        if self.role == "laptop-helpers":
            counts = {
                "sent_chunks": self._sent_chunks,
                "sent_samples": self._sent_samples,
                "recv_packets": self._recv_packets,
                "recv_bytes": self._recv_bytes,
                "recv_audio_packets": self._recv_audio_packets,
                "recv_audio_bytes": self._recv_audio_bytes,
                "recv_video_packets": self._recv_video_packets,
                "recv_video_bytes": self._recv_video_bytes,
            }
        elif self._media_started:
            counts = {
                "arrived_chunks": self._arrived_chunks,
                "arrived_samples": self._arrived_samples,
                "played_chunks": self._played_chunks,
                "played_samples": self._played_samples,
                "generated_frames": self._generated_frames,
                "played_frames": self._played_frames,
                "model_phrase_chunks": self._model_phrase_chunks,
                "model_phrase_samples": self._model_phrase_samples,
                "model_resets": self._model_resets,
                "model_pulls": self._model_pulls,
            }
        return {
            "run_id": self.run_id,
            "role": self.role,
            "run_dir": self.run_dir,
            "started_unix": self.started_unix,
            "ended_unix": ended_unix,
            "files": dict(self.files),
            "audio": audio,
            "video": video,
            "counts": counts,
        }

    def _write_manifest_locked(self, ended_unix):
        payload = self._manifest_dict(ended_unix)
        tmp = self.manifest_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
        os.replace(tmp, self.manifest_path)


RUN = RunLog()


_LEVEL_NUM = {"DEBUG": 10, "INFO": 20, "WARN": 30, "WARNING": 30, "ERROR": 40, "CRITICAL": 50}


class EventLogger:
    """Thread-safe operational event logger writing events.log and events.jsonl."""

    def __init__(self):
        self._lock = threading.Lock()
        self._start_mono = time.monotonic()
        self._level = _LEVEL_NUM["INFO"]
        self.log_path = None
        self.jsonl_path = None
        self.log_dir = None
        self.run_id = None
        self._closed = False

    def init(self, log_dir=None, level="INFO", role="nvidia-avatar"):
        with self._lock:
            if self.run_id is not None:
                return
            self._level = _LEVEL_NUM.get(str(level).upper(), 20)
            self.log_dir = os.path.abspath(log_dir or default_log_dir())
            RUN.start(log_dir=self.log_dir, role=role)
            self.run_id = RUN.run_id
            self.log_path = os.path.join(RUN.run_dir, "events.log")
            self.jsonl_path = os.path.join(RUN.run_dir, "events.jsonl")

    def emit(self, msg, level="INFO", tag="APP", event=None, data=None):
        lvl_name = str(level).upper()
        if lvl_name == "WARNING":
            lvl_name = "WARN"
        lvl_num = _LEVEL_NUM.get(lvl_name, 20)
        if lvl_num < self._level:
            return
        now = datetime.datetime.now().astimezone()
        ts_human = now.strftime("%Y-%m-%d %H:%M:%S.") + f"{now.microsecond // 1000:03d} " + (now.tzname() or "")
        ts_iso = now.isoformat(timespec="milliseconds")
        uptime_s = round(time.monotonic() - self._start_mono, 3)
        th = threading.current_thread().name
        msg_str = str(msg)
        line = f"{ts_human.strip()} [{lvl_name:<5}] [{th}] [{tag}] {msg_str}"
        if data:
            kv = " ".join(f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in data.items())
            line_file = f"{line} | {kv}"
        else:
            line_file = line
        rec = {
            "ts": ts_iso,
            "epoch": round(time.time(), 3),
            "uptime_s": uptime_s,
            "level": lvl_name,
            "thread": th,
            "tag": tag,
            "event": event or tag.lower(),
            "msg": msg_str,
        }
        if data is not None:
            rec["data"] = data
        try:
            print(line, file=__import__("sys").stderr, flush=True)
        except Exception:
            pass
        RUN.write_event_line(line_file, rec)
        if lvl_num >= 40 and RUN.run_dir is not None:
            for name in ("events.log", "events.jsonl"):
                path = os.path.join(RUN.run_dir, name)
                fd = os.open(path, os.O_RDWR)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)

    def close(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
        RUN.close()


LOGGER = EventLogger()


def log(msg, level="INFO", tag=None, event=None, data=None):
    s = str(msg)
    if tag is None:
        if s.startswith("[") and "]" in s[:24]:
            tag = s[1:s.index("]")].upper()
            s = s[s.index("]") + 1:].lstrip()
        else:
            tag = "APP"
    LOGGER.emit(s, level=level, tag=tag, event=event, data=data)


def install_crash_hooks():
    import sys

    def _sys_hook(exc_type, exc_value, exc_tb):
        tb_txt = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        LOGGER.emit(
            f"UNHANDLED_EXCEPTION {exc_type.__name__}: {exc_value}\n{tb_txt.rstrip()}",
            level="CRITICAL",
            tag="CRASH",
            event="unhandled_exception",
            data={"exc_type": exc_type.__name__, "exc_msg": str(exc_value)},
        )

    def _thread_hook(args):
        tb_txt = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        tname = args.thread.name if args.thread else "unknown"
        LOGGER.emit(
            f"THREAD_EXCEPTION ({tname}) {args.exc_type.__name__}: {args.exc_value}\n{tb_txt.rstrip()}",
            level="ERROR",
            tag="CRASH",
            event="thread_exception",
            data={"thread": tname, "exc_type": args.exc_type.__name__, "exc_msg": str(args.exc_value)},
        )

    sys.excepthook = _sys_hook
    if hasattr(threading, "excepthook"):
        threading.excepthook = _thread_hook
    import atexit
    atexit.register(LOGGER.close)

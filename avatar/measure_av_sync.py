#!/usr/bin/env python3
"""Measure audio, video, and audio-visual alignment from a live avatar run.

Reads the run manifest, played PCM, played WebP frames, and per-frame timestamps.
PCM and WebP are the streaming records, so a run that never reached close() can
still be measured. Writes numeric tables and plots. Does not open a browser, TCP
socket, or HTTP viewer.
"""
import argparse
import csv
import json
import math
import os
import sys

import cv2
import librosa
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import python_speech_features
import torch
import torch.nn as nn
import webrtcvad
from mediapipe.tasks.python import vision
from mediapipe.tasks.python.core import base_options as mp_base
from mediapipe.tasks.python.vision.core import image as mp_image_lib
import mediapipe as mp

AVATAR_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_LANDMARKER = os.path.join(AVATAR_DIR, "logs", "models", "face_landmarker.task")
DEFAULT_SYNCNET = os.path.join(AVATAR_DIR, "logs", "models", "syncnet_v2.model")

MOUTH_CORNERS = (61, 291)
MOUTH_PAIRS = ((81, 178), (13, 14), (311, 402))
MOUTH_OUTER = (13, 14)


class SyncNetS(nn.Module):
    def __init__(self, num_layers_in_fc_layers=1024):
        super().__init__()
        self.netcnnaud = nn.Sequential(
            nn.Conv2d(1, 64, kernel_size=(3, 3), stride=(1, 1), padding=(1, 1)),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=(1, 1), stride=(1, 1)),
            nn.Conv2d(64, 192, kernel_size=(3, 3), stride=(1, 1), padding=(1, 1)),
            nn.BatchNorm2d(192),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=(3, 3), stride=(1, 2)),
            nn.Conv2d(192, 384, kernel_size=(3, 3), padding=(1, 1)),
            nn.BatchNorm2d(384),
            nn.ReLU(inplace=True),
            nn.Conv2d(384, 256, kernel_size=(3, 3), padding=(1, 1)),
            nn.BatchNorm2d(256),
            nn.ReLU(inplace=True),
            nn.Conv2d(256, 256, kernel_size=(3, 3), padding=(1, 1)),
            nn.BatchNorm2d(256),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=(3, 3), stride=(2, 2)),
            nn.Conv2d(256, 512, kernel_size=(5, 4), padding=(0, 0)),
            nn.BatchNorm2d(512),
            nn.ReLU(),
        )
        self.netfcaud = nn.Sequential(
            nn.Linear(512, 512),
            nn.BatchNorm1d(512),
            nn.ReLU(),
            nn.Linear(512, num_layers_in_fc_layers),
        )
        self.netfclip = nn.Sequential(
            nn.Linear(512, 512),
            nn.BatchNorm1d(512),
            nn.ReLU(),
            nn.Linear(512, num_layers_in_fc_layers),
        )
        self.netcnnlip = nn.Sequential(
            nn.Conv3d(3, 96, kernel_size=(5, 7, 7), stride=(1, 2, 2), padding=0),
            nn.BatchNorm3d(96),
            nn.ReLU(inplace=True),
            nn.MaxPool3d(kernel_size=(1, 3, 3), stride=(1, 2, 2)),
            nn.Conv3d(96, 256, kernel_size=(1, 5, 5), stride=(1, 2, 2), padding=(0, 1, 1)),
            nn.BatchNorm3d(256),
            nn.ReLU(inplace=True),
            nn.MaxPool3d(kernel_size=(1, 3, 3), stride=(1, 2, 2), padding=(0, 1, 1)),
            nn.Conv3d(256, 256, kernel_size=(1, 3, 3), padding=(0, 1, 1)),
            nn.BatchNorm3d(256),
            nn.ReLU(inplace=True),
            nn.Conv3d(256, 256, kernel_size=(1, 3, 3), padding=(0, 1, 1)),
            nn.BatchNorm3d(256),
            nn.ReLU(inplace=True),
            nn.Conv3d(256, 256, kernel_size=(1, 3, 3), padding=(0, 1, 1)),
            nn.BatchNorm3d(256),
            nn.ReLU(inplace=True),
            nn.MaxPool3d(kernel_size=(1, 3, 3), stride=(1, 2, 2)),
            nn.Conv3d(256, 512, kernel_size=(1, 6, 6), padding=0),
            nn.BatchNorm3d(512),
            nn.ReLU(inplace=True),
        )

    def forward_aud(self, x):
        mid = self.netcnnaud(x)
        mid = mid.view((mid.size(0), -1))
        return self.netfcaud(mid)

    def forward_lip(self, x):
        mid = self.netcnnlip(x)
        mid = mid.view((mid.size(0), -1))
        return self.netfclip(mid)


def load_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def load_webp_frames(run_dir, frame_rows, width, height):
    frames = np.empty((len(frame_rows), int(height), int(width), 3), dtype=np.uint8)
    for i, row in enumerate(frame_rows):
        path = os.path.join(run_dir, row["filename"])
        bgr = cv2.imread(path, cv2.IMREAD_COLOR)
        if bgr is None:
            raise RuntimeError(f"could not read frame {path}")
        if bgr.shape[0] != int(height) or bgr.shape[1] != int(width):
            raise RuntimeError(f"{path} has shape {bgr.shape[:2]}, expected {(int(height), int(width))}")
        frames[i] = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    return frames


def load_played_pcm(pcm_path, sample_rate):
    raw = np.fromfile(pcm_path, dtype="<i2")
    if raw.size == 0:
        raise RuntimeError(f"{pcm_path} has no samples")
    audio = raw.astype(np.float32) / 32768.0
    return audio, int(sample_rate)


def load_csv_rows(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def resample_audio(samples, src_sr, dst_sr):
    if src_sr == dst_sr:
        return np.asarray(samples, dtype=np.float32)
    return librosa.resample(np.asarray(samples, dtype=np.float32), orig_sr=src_sr, target_sr=dst_sr)


def rms_envelope(samples, sample_rate, hop, win):
    wav = np.asarray(samples, dtype=np.float32)
    if wav.size < win:
        wav = np.pad(wav, (0, win - wav.size))
    n = 1 + max(0, (wav.size - win) // hop)
    env = np.empty(n, dtype=np.float32)
    for i in range(n):
        sl = wav[i * hop:i * hop + win]
        env[i] = float(np.sqrt(np.mean(np.square(sl)))) if sl.size else 0.0
    times = (np.arange(n) * hop + win / 2.0) / float(sample_rate)
    return times, env


def silence_runs(mask, times, min_s):
    runs = []
    start = None
    for i, silent in enumerate(mask):
        if silent and start is None:
            start = i
        elif not silent and start is not None:
            dur = float(times[i - 1] - times[start] + (times[1] - times[0] if len(times) > 1 else 0.0))
            if dur >= min_s:
                runs.append({"start_s": float(times[start]), "end_s": float(times[i - 1]), "duration_s": dur})
            start = None
    if start is not None:
        dur = float(times[-1] - times[start])
        if dur >= min_s:
            runs.append({"start_s": float(times[start]), "end_s": float(times[-1]), "duration_s": dur})
    return runs


def webrtc_vad_flags(samples_16k, sample_rate=16000, frame_ms=20, mode=2):
    vad = webrtcvad.Vad(mode)
    pcm = np.clip(samples_16k, -1.0, 1.0)
    s16 = np.round(pcm * 32767.0).astype("<i2")
    frame_len = int(sample_rate * frame_ms / 1000)
    flags = []
    times = []
    for i in range(0, len(s16) - frame_len + 1, frame_len):
        chunk = s16[i:i + frame_len].tobytes()
        flags.append(bool(vad.is_speech(chunk, sample_rate)))
        times.append((i + frame_len / 2.0) / float(sample_rate))
    return np.asarray(times, dtype=np.float32), np.asarray(flags, dtype=bool)


def dist(a, b):
    return float(np.linalg.norm(a[:2] - b[:2]))


def mouth_metrics(landmarks, width, height):
    pts = np.array([[lm.x * width, lm.y * height, lm.z * width] for lm in landmarks], dtype=np.float32)
    mouth_w = dist(pts[MOUTH_CORNERS[0]], pts[MOUTH_CORNERS[1]])
    opening = sum(dist(pts[a], pts[b]) for a, b in MOUTH_PAIRS) / float(len(MOUTH_PAIRS))
    aperture = dist(pts[MOUTH_OUTER[0]], pts[MOUTH_OUTER[1]])
    mar = opening / mouth_w if mouth_w > 1e-6 else 0.0
    return {
        "mar": mar,
        "aperture_px": aperture,
        "mouth_width_px": mouth_w,
        "lip_top": pts[13, :2].tolist(),
        "lip_bottom": pts[14, :2].tolist(),
    }


def detect_landmarks(frames, model_path, fps):
    options = vision.FaceLandmarkerOptions(
        base_options=mp_base.BaseOptions(model_asset_path=model_path),
        running_mode=vision.RunningMode.VIDEO,
        num_faces=1,
    )
    rows = []
    with vision.FaceLandmarker.create_from_options(options) as landmarker:
        for i, frame in enumerate(frames):
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(frame))
            result = landmarker.detect_for_video(image, int(round(i * 1000.0 / float(fps))))
            if not result.face_landmarks:
                raise RuntimeError(f"FaceLandmarker found no face in frame {i}")
            metrics = mouth_metrics(result.face_landmarks[0], frame.shape[1], frame.shape[0])
            metrics["index"] = i
            metrics["media_time_s"] = i / float(fps)
            rows.append(metrics)
    return rows


def video_dynamics(frames):
    n, h, w, _ = frames.shape
    gray = np.stack([cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY) for frame in frames], axis=0)
    motion = np.zeros(n, dtype=np.float32)
    flow_mag = np.zeros(n, dtype=np.float32)
    pixel_l2 = np.zeros(n, dtype=np.float32)
    first = frames[0].astype(np.float32)
    for i in range(n):
        pixel_l2[i] = float(np.sqrt(np.mean(np.square(frames[i].astype(np.float32) - first))))
        if i == 0:
            continue
        motion[i] = float(np.mean(np.abs(gray[i].astype(np.float32) - gray[i - 1].astype(np.float32))))
        flow = cv2.calcOpticalFlowFarneback(gray[i - 1], gray[i], None, 0.5, 3, 15, 3, 5, 1.2, 0)
        flow_mag[i] = float(np.mean(np.sqrt(flow[..., 0] ** 2 + flow[..., 1] ** 2)))
    y_mid = h // 2
    x_mid = w // 2
    xt = gray[:, y_mid, :]
    yt = gray[:, :, x_mid]
    return {
        "motion_energy": motion,
        "optical_flow_mag": flow_mag,
        "pixel_l2_to_first": pixel_l2,
        "xt_slice": xt,
        "yt_slice": yt,
        "y_mid": y_mid,
        "x_mid": x_mid,
    }


def interp_to_frames(times, values, n_frames, fps):
    frame_t = np.arange(n_frames, dtype=np.float32) / float(fps)
    return np.interp(frame_t, times, values).astype(np.float32)


def pearson(a, b):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    if a.size != b.size or a.size < 3:
        return float("nan")
    if np.std(a) < 1e-12 or np.std(b) < 1e-12:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def cross_corr_lag(audio_env, lip, fps, max_lag_s=1.0):
    a = np.asarray(audio_env, dtype=np.float64)
    b = np.asarray(lip, dtype=np.float64)
    a = (a - a.mean()) / (a.std() + 1e-12)
    b = (b - b.mean()) / (b.std() + 1e-12)
    corr = np.correlate(a, b, mode="full")
    lags = np.arange(-len(b) + 1, len(a))
    max_lag = int(round(max_lag_s * fps))
    center = len(b) - 1
    lo = max(0, center - max_lag)
    hi = min(len(corr), center + max_lag + 1)
    window = corr[lo:hi]
    window_lags = lags[lo:hi]
    best = int(np.argmax(window))
    lag_frames = int(window_lags[best])
    return {
        "lag_frames": lag_frames,
        "lag_s": lag_frames / float(fps),
        "peak_corr": float(window[best] / max(len(a), 1)),
        "lags_frames": window_lags.tolist(),
        "corr": (window / max(len(a), 1)).tolist(),
        "zero_lag_corr": pearson(a, b),
    }


def calc_pdist(feat1, feat2, vshift=15):
    win_size = vshift * 2 + 1
    feat2p = torch.nn.functional.pad(feat2, (0, 0, vshift, vshift))
    dists = []
    for i in range(0, len(feat1)):
        dists.append(torch.nn.functional.pairwise_distance(feat1[[i], :].repeat(win_size, 1), feat2p[i:i + win_size, :]))
    return dists


def run_syncnet(frames, samples_16k, model_path, fps=25, vshift=15, batch_size=20):
    result = {
        "ran": False,
        "device": "cpu",
        "reason": None,
        "offset_frames": None,
        "confidence": None,
        "min_distance": None,
        "lse_d": None,
        "lse_c": None,
    }
    if fps != 25:
        result["reason"] = f"SyncNet expects 25 fps, got {fps}"
        return result
    try:
        model = SyncNetS()
        state = torch.load(model_path, map_location="cpu", weights_only=False)
        model.load_state_dict(state)
        model.eval()
        images = []
        for frame in frames:
            face = cv2.resize(frame, (224, 224), interpolation=cv2.INTER_LINEAR)
            images.append(face)
        im = np.stack(images, axis=3)
        im = np.expand_dims(im, axis=0)
        im = np.transpose(im, (0, 3, 4, 1, 2))
        imtv = torch.from_numpy(im.astype(np.float32))
        audio_s16 = np.clip(samples_16k, -1.0, 1.0)
        audio_s16 = np.round(audio_s16 * 32767.0).astype(np.int16)
        mfcc = python_speech_features.mfcc(audio_s16, 16000)
        mfcc = np.stack([np.array(row) for row in zip(*mfcc)])
        cc = np.expand_dims(np.expand_dims(mfcc, axis=0), axis=0)
        cct = torch.from_numpy(cc.astype(np.float32))
        min_length = min(len(images), int(math.floor(len(audio_s16) / 640.0)))
        lastframe = min_length - 5
        if lastframe <= 0:
            result["reason"] = f"clip too short for SyncNet windows: frames={len(images)} audio_steps={len(audio_s16) / 640.0}"
            return result
        im_feat = []
        cc_feat = []
        with torch.no_grad():
            for i in range(0, lastframe, batch_size):
                im_batch = [imtv[:, :, vframe:vframe + 5, :, :] for vframe in range(i, min(lastframe, i + batch_size))]
                im_in = torch.cat(im_batch, 0)
                im_feat.append(model.forward_lip(im_in).cpu())
                cc_batch = [cct[:, :, :, vframe * 4:vframe * 4 + 20] for vframe in range(i, min(lastframe, i + batch_size))]
                cc_in = torch.cat(cc_batch, 0)
                cc_feat.append(model.forward_aud(cc_in).cpu())
        im_feat = torch.cat(im_feat, 0)
        cc_feat = torch.cat(cc_feat, 0)
        dists = calc_pdist(im_feat, cc_feat, vshift=vshift)
        mdist = torch.mean(torch.stack(dists, 1), 1)
        minval, minidx = torch.min(mdist, 0)
        offset = int(vshift - minidx)
        conf = float(torch.median(mdist) - minval)
        result.update({
            "ran": True,
            "offset_frames": offset,
            "confidence": conf,
            "min_distance": float(minval),
            "lse_d": float(minval),
            "lse_c": conf,
            "vshift": vshift,
            "windows": int(im_feat.shape[0]),
        })
        return result
    except Exception as exc:
        result["reason"] = f"{type(exc).__name__}: {exc}"
        return result


def save_plot(path, fig):
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def analyze_run(run_dir, case_name, plot_dir, table_dir, landmarker_path, syncnet_path):
    manifest = load_json(os.path.join(run_dir, "manifest.json"))
    files = manifest["files"]
    fps = int(manifest["video"]["fps"])
    raw_sr = int(manifest["audio"]["sample_rate"])
    width = int(manifest["video"]["width"])
    height = int(manifest["video"]["height"])
    frame_rows = load_csv_rows(os.path.join(run_dir, files["played_frames_index"]))
    frames = load_webp_frames(run_dir, frame_rows, width, height)
    pcm_path = os.path.join(run_dir, files["played_pcm"])
    audio, pcm_sr = load_played_pcm(pcm_path, raw_sr)
    if int(pcm_sr) != raw_sr:
        raise RuntimeError(f"{pcm_path} sample rate {pcm_sr} != manifest {raw_sr}")
    audio = np.asarray(audio, dtype=np.float32)
    audio_16k = resample_audio(audio, raw_sr, 16000)
    arrived_rows = load_csv_rows(os.path.join(run_dir, files["arrived_index"]))

    hop = int(raw_sr * 0.010)
    win = int(raw_sr * 0.025)
    n_fft = 1024
    env_t, env = rms_envelope(audio, raw_sr, hop, win)
    stft = np.abs(librosa.stft(audio, n_fft=n_fft, hop_length=hop, win_length=win))
    mel = librosa.feature.melspectrogram(y=audio, sr=raw_sr, n_fft=n_fft, hop_length=hop, n_mels=64)
    onset_env = librosa.onset.onset_strength(y=audio, sr=raw_sr, hop_length=hop)
    onset_frames = librosa.onset.onset_detect(onset_envelope=onset_env, sr=raw_sr, hop_length=hop, units="frames")
    onset_times = librosa.frames_to_time(onset_frames, sr=raw_sr, hop_length=hop)
    vad_t, vad_flags = webrtc_vad_flags(audio_16k)
    silence_mask = env < (10 ** (-45.0 / 20.0))
    internal_silences = silence_runs(silence_mask, env_t, 0.040)

    landmarks = detect_landmarks(frames, landmarker_path, fps)
    mar = np.array([row["mar"] for row in landmarks], dtype=np.float32)
    aperture = np.array([row["aperture_px"] for row in landmarks], dtype=np.float32)
    dyn = video_dynamics(frames)
    env_frames = interp_to_frames(env_t, env, len(frames), fps)
    speech_n = min(len(frames), len(mar), int(round(len(audio) / float(raw_sr) * float(fps))))
    xcorr = cross_corr_lag(env_frames[:speech_n], mar[:speech_n], fps)
    syncnet = run_syncnet(frames[:speech_n], audio_16k[: int(round(speech_n / float(fps) * 16000))], syncnet_path, fps=fps)

    chunk_gaps = []
    for i in range(1, len(arrived_rows)):
        dt = float(arrived_rows[i]["unix"]) - float(arrived_rows[i - 1]["unix"])
        expected = float(arrived_rows[i - 1]["sample_count"]) / float(raw_sr)
        chunk_gaps.append({
            "index": i,
            "unix_dt_s": dt,
            "expected_audio_s": expected,
            "gap_s": dt - expected,
        })

    portrait_l2_first = float(dyn["pixel_l2_to_first"][0])
    last_l2 = float(dyn["pixel_l2_to_first"][-1])
    speech_end_idx = max(0, speech_n - 1)
    silence = {}
    if len(frames) > speech_n:
        idle_mar = mar[speech_n:]
        idle_l2 = dyn["pixel_l2_to_first"][speech_n:]
        silence = {
            "idle_frames": int(len(frames) - speech_n),
            "mar_at_speech_end": float(mar[speech_end_idx]),
            "mar_last": float(mar[-1]),
            "mar_idle_mean": float(np.mean(idle_mar)),
            "mar_first": float(mar[0]),
            "pixel_l2_speech_end": float(dyn["pixel_l2_to_first"][speech_end_idx]),
            "pixel_l2_last": last_l2,
            "pixel_l2_idle_min": float(np.min(idle_l2)),
            "returned_toward_first_frame": bool(last_l2 < float(dyn["pixel_l2_to_first"][speech_end_idx])),
            "reanchors": 0,
            "reanchor_steps": [],
        }

    os.makedirs(plot_dir, exist_ok=True)
    os.makedirs(table_dir, exist_ok=True)
    prefix = case_name

    fig, axes = plt.subplots(3, 1, figsize=(10, 7), sharex=True)
    t_audio = np.arange(audio.size) / float(raw_sr)
    axes[0].plot(t_audio, audio, linewidth=0.6)
    axes[0].set_ylabel("amplitude")
    axes[0].set_title(f"{case_name}: waveform and RMS envelope")
    axes[1].plot(env_t, env, color="C1")
    axes[1].set_ylabel("RMS")
    axes[2].plot(vad_t, vad_flags.astype(np.float32), drawstyle="steps-mid")
    axes[2].set_ylabel("WebRTC VAD")
    axes[2].set_xlabel("time (s)")
    save_plot(os.path.join(plot_dir, f"{prefix}_audio_waveform_rms_vad.png"), fig)

    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    axes[0].imshow(librosa.amplitude_to_db(stft, ref=np.max), origin="lower", aspect="auto",
                   extent=[0, audio.size / raw_sr, 0, raw_sr / 2.0])
    axes[0].set_ylabel("Hz")
    axes[0].set_title(f"{case_name}: STFT")
    axes[1].imshow(librosa.power_to_db(mel, ref=np.max), origin="lower", aspect="auto",
                   extent=[0, audio.size / raw_sr, 0, 64])
    axes[1].set_ylabel("mel bin")
    axes[1].set_xlabel("time (s)")
    axes[1].set_title("mel spectrogram")
    save_plot(os.path.join(plot_dir, f"{prefix}_stft_mel.png"), fig)

    fig, ax = plt.subplots(figsize=(10, 3))
    ax.plot(librosa.times_like(onset_env, sr=raw_sr, hop_length=hop), onset_env)
    for t in onset_times:
        ax.axvline(t, color="C3", alpha=0.4, linewidth=0.8)
    ax.set_title(f"{case_name}: onset strength")
    ax.set_xlabel("time (s)")
    save_plot(os.path.join(plot_dir, f"{prefix}_onsets.png"), fig)

    fig, axes = plt.subplots(2, 1, figsize=(10, 6))
    axes[0].imshow(dyn["xt_slice"], aspect="auto", cmap="gray")
    axes[0].set_title(f"{case_name}: spatiotemporal XT slice at y={dyn['y_mid']}")
    axes[0].set_ylabel("frame")
    axes[1].imshow(dyn["yt_slice"].T, aspect="auto", cmap="gray")
    axes[1].set_title(f"YT slice at x={dyn['x_mid']}")
    axes[1].set_xlabel("frame")
    save_plot(os.path.join(plot_dir, f"{prefix}_spatiotemporal_slices.png"), fig)

    frame_t = np.arange(len(frames)) / float(fps)
    fig, axes = plt.subplots(3, 1, figsize=(10, 7), sharex=True)
    axes[0].plot(frame_t, dyn["motion_energy"])
    axes[0].set_ylabel("motion energy")
    axes[0].set_title(f"{case_name}: motion energy, optical flow, pixel L2")
    axes[1].plot(frame_t, dyn["optical_flow_mag"], color="C1")
    axes[1].set_ylabel("flow mag")
    axes[2].plot(frame_t, dyn["pixel_l2_to_first"], color="C2")
    axes[2].set_ylabel("L2 to frame 0")
    axes[2].set_xlabel("media time (s)")
    save_plot(os.path.join(plot_dir, f"{prefix}_motion_flow_l2.png"), fig)

    fig, ax1 = plt.subplots(figsize=(10, 4))
    ax1.plot(frame_t, mar, label="MAR", color="C0")
    ax1.set_ylabel("mouth aspect ratio")
    ax2 = ax1.twinx()
    ax2.plot(frame_t, env_frames, label="RMS", color="C1", alpha=0.8)
    ax2.set_ylabel("RMS envelope")
    ax1.set_xlabel("media time (s)")
    ax1.set_title(f"{case_name}: lip aperture vs audio envelope")
    save_plot(os.path.join(plot_dir, f"{prefix}_mar_vs_envelope.png"), fig)

    fig, ax = plt.subplots(figsize=(10, 3))
    ax.plot(np.array(xcorr["lags_frames"]) / float(fps), xcorr["corr"])
    ax.axvline(xcorr["lag_s"], color="C3", linestyle="--")
    ax.set_title(f"{case_name}: envelope vs MAR cross-correlation")
    ax.set_xlabel("lag (s), positive = lips lag audio")
    save_plot(os.path.join(plot_dir, f"{prefix}_xcorr.png"), fig)

    write_csv(
        os.path.join(table_dir, f"{prefix}_landmarks.csv"),
        ["index", "media_time_s", "mar", "aperture_px", "mouth_width_px"],
        [[row["index"], row["media_time_s"], row["mar"], row["aperture_px"], row["mouth_width_px"]] for row in landmarks],
    )
    write_csv(
        os.path.join(table_dir, f"{prefix}_audio_envelope.csv"),
        ["time_s", "rms"],
        [[float(t), float(v)] for t, v in zip(env_t, env)],
    )
    write_csv(
        os.path.join(table_dir, f"{prefix}_video_curves.csv"),
        ["index", "media_time_s", "motion_energy", "optical_flow_mag", "pixel_l2_to_first", "mar"],
        [[i, i / float(fps), float(dyn["motion_energy"][i]), float(dyn["optical_flow_mag"][i]),
          float(dyn["pixel_l2_to_first"][i]), float(mar[i])] for i in range(len(frames))],
    )
    write_csv(
        os.path.join(table_dir, f"{prefix}_chunk_gaps.csv"),
        ["index", "unix_dt_s", "expected_audio_s", "gap_s"],
        [[row["index"], row["unix_dt_s"], row["expected_audio_s"], row["gap_s"]] for row in chunk_gaps],
    )

    metrics = {
        "case": case_name,
        "run_dir": run_dir,
        "text": None,
        "audio": {
            "sample_rate": raw_sr,
            "samples": int(audio.size),
            "duration_s": float(audio.size) / float(raw_sr),
            "rms": float(np.sqrt(np.mean(np.square(audio)))),
            "peak": float(np.max(np.abs(audio))) if audio.size else 0.0,
            "onset_count": int(len(onset_times)),
            "onset_times_s": [float(t) for t in onset_times],
            "vad_speech_fraction": float(np.mean(vad_flags)) if vad_flags.size else 0.0,
            "internal_silences_ge_40ms": internal_silences,
            "internal_silence_count": len(internal_silences),
        },
        "video": {
            "frames": int(len(frames)),
            "fps": fps,
            "speech_frames": speech_n,
            "mar_mean": float(np.mean(mar)),
            "mar_std": float(np.std(mar)),
            "mar_max": float(np.max(mar)),
            "aperture_mean_px": float(np.mean(aperture)),
            "motion_energy_mean": float(np.mean(dyn["motion_energy"])),
            "optical_flow_mean": float(np.mean(dyn["optical_flow_mag"])),
            "pixel_l2_last": last_l2,
            "pixel_l2_first": portrait_l2_first,
        },
        "alignment": {
            "pearson_envelope_mar": pearson(env_frames[:speech_n], mar[:speech_n]),
            "xcorr_lag_frames": xcorr["lag_frames"],
            "xcorr_lag_s": xcorr["lag_s"],
            "xcorr_peak": xcorr["peak_corr"],
            "xcorr_zero_lag": xcorr["zero_lag_corr"],
            "syncnet": syncnet,
        },
        "timing": {
            "chunk_count": len(arrived_rows),
            "chunk_gap_mean_s": float(np.mean([row["gap_s"] for row in chunk_gaps])) if chunk_gaps else 0.0,
            "chunk_gap_max_s": float(np.max([row["gap_s"] for row in chunk_gaps])) if chunk_gaps else 0.0,
            "unix_run_start": manifest.get("started_unix"),
            "unix_run_end": manifest.get("ended_unix"),
            "frame_unix_first": float(frame_rows[0]["unix"]) if frame_rows else None,
            "frame_unix_last": float(frame_rows[-1]["unix"]) if frame_rows else None,
        },
        "silence": silence,
        "reanchors": 0,
    }
    with open(os.path.join(table_dir, f"{prefix}_metrics.json"), "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2)
    return metrics


def parse_args():
    parser = argparse.ArgumentParser(description="Measure AV sync from a live avatar run directory.")
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--plot-dir", required=True)
    parser.add_argument("--table-dir", required=True)
    parser.add_argument("--landmarker", default=DEFAULT_LANDMARKER)
    parser.add_argument("--syncnet", default=DEFAULT_SYNCNET)
    return parser.parse_args()


def main():
    args = parse_args()
    if not os.path.isfile(args.landmarker):
        raise SystemExit(f"FaceLandmarker model missing: {args.landmarker}")
    if not os.path.isfile(args.syncnet):
        raise SystemExit(f"SyncNet model missing: {args.syncnet}")
    metrics = analyze_run(args.run_dir, args.case, args.plot_dir, args.table_dir, args.landmarker, args.syncnet)
    print(json.dumps({
        "case": metrics["case"],
        "xcorr_lag_s": metrics["alignment"]["xcorr_lag_s"],
        "pearson": metrics["alignment"]["pearson_envelope_mar"],
        "syncnet": metrics["alignment"]["syncnet"],
        "reanchors": metrics["reanchors"],
    }, indent=2))


if __name__ == "__main__":
    main()

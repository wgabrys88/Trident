r"""Direct Pokka Q8 (default options) -> raw TCP 16 kHz mono s16le sender + live caption sync + full forensic logging.

Zero microphone, zero speakers, zero WASAPI loopback, zero Windows audio stack.
Pure in-memory Pokka Q8 (24 kHz) -> scipy resample_poly (16 kHz) -> RMS normalization (-20 dBFS,
peak ceiling -1.5 dBFS) -> 20 ms s16le TCP stream (Windows 1 ms timer), with a dedicated background
HTTP thread posting live captions to /caption without ever delaying the 20 ms audio clock.

Every run automatically writes a complete forensic bundle to:
  <this script>/logs/pokka_run_YYYYMMDD_HHMMSS/
    - sender.log          (full timestamped console + event log)
    - sent_audio_16k.wav  (exact byte-for-byte 16 kHz mono s16le audio sent over TCP)
    - chunks.csv          (per-chunk wall/mono timestamps, dt_ms, late_ms, send_ms, q_len, active, rms_dbfs)
    - summary.json        (percentiles, per-line RTF/RMS/peak/internal gaps, drops, caption stats)
"""
import argparse
import collections
import csv
import ctypes
import datetime as dt
import json
import math
import os
import queue
import socket
import sys
import threading
import time
import urllib.request
import wave

import numpy as np
from scipy.signal import resample_poly

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REFERENCE_WAV = os.path.join(os.path.dirname(os.path.dirname(_SCRIPT_DIR)), 'reference.wav')
DEFAULT_LOG_ROOT = os.path.join(_SCRIPT_DIR, 'logs')

POKKA_SR = 24000
SAMPLE_RATE = 16000
CHUNK_SAMPLES = 320              # 20 ms at 16 kHz
CHUNK_BYTES = CHUNK_SAMPLES * 2  # 640 bytes (s16le)
CHUNK_DT = 0.020
ZERO_CHUNK = b'\x00' * CHUNK_BYTES

TARGET_ACTIVE_RMS_DBFS = -20.0   # matches wojciech_speech_v5.wav (-20.2 dBFS) and AvatarForcing (-18..-22 dBFS)
PEAK_CEILING_DBFS = -1.5         # matches AvatarForcing (-1..-3 dBFS), prevents clipping

# Exact same 6 natural presenter blocks (natural speech first; counting + mama/papa lip check at the end).
PRESENTER_SCRIPT = [
    ('Good morning everyone, and welcome back to our live broadcast today. Today we are testing a clean voice stream from this laptop to the avatar.', 1.5),
    ('Breaking news is coming in quickly across the tech world this morning. Local AI models now run faster on everyday desktop computers at home.', 1.5),
    ('When a live presenter speaks, smooth motion and natural lip timing matter most. Even a tiny hesitation can pull your attention away from the story.', 2.5),
    ('We just took a short natural pause, so the avatar can wake up cleanly again. It should not drop a word or freeze on the first sound of a new sentence.', 1.5),
    ('Everything you hear right now is made ahead of time and kept in memory. That keeps the steady audio clock from leaving silent holes in a sentence.', 2.0),
    ('And finally, a quick closing lip check: one, two, three, four, five, six, seven, eight, nine, ten. Pop, boom, mama, papa, baby, bubble, bumper!', 1.5),
    ('Live stream test complete. Closing connection cleanly now.', 0.0),
]


class WindowsHighResTimer:
    """Request 1 ms Windows multimedia timer resolution so time.sleep() never oversleeps by 15.6 ms."""
    def __init__(self):
        self._active = False
        self._winmm = None

    def __enter__(self):
        if sys.platform == 'win32':
            try:
                self._winmm = ctypes.WinDLL('winmm')
                if self._winmm.timeBeginPeriod(1) == 0:
                    self._active = True
            except Exception:
                pass
        return self

    def __exit__(self, *exc):
        if self._active and self._winmm is not None:
            try:
                self._winmm.timeEndPeriod(1)
            except Exception:
                pass
            self._active = False


class Logger:
    def __init__(self, log_path=None):
        self.log_path = log_path
        self._fp = None
        if log_path:
            os.makedirs(os.path.dirname(log_path), exist_ok=True)
            self._fp = open(log_path, 'a', encoding='utf-8', buffering=1)

    def log(self, msg):
        ts = dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        line = f'[{ts}] {msg}'
        print(line, flush=True)
        if self._fp:
            self._fp.write(line + '\n')

    def close(self):
        if self._fp:
            self._fp.close()
            self._fp = None


class CaptionClient:
    """Dedicated background worker so HTTP POST /caption never blocks the 20 ms audio clock."""
    def __init__(self, url, logger):
        self.url = (url or '').strip()
        self.logger = logger
        self._q = queue.Queue()
        self._stop = threading.Event()
        self._thread = None
        self.sent_ok = 0
        self.sent_err = 0
        self.max_latency_ms = 0.0

    def start(self):
        if not self.url:
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def post(self, text):
        if not self.url:
            return
        self._q.put(text)

    def _send_once(self, text):
        body = json.dumps({'text': text}).encode('utf-8')
        req = urllib.request.Request(
            self.url,
            data=body,
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                resp.read()
            ms = (time.perf_counter() - t0) * 1000.0
            if ms > self.max_latency_ms:
                self.max_latency_ms = ms
            self.sent_ok += 1
        except Exception as e:
            ms = (time.perf_counter() - t0) * 1000.0
            self.sent_err += 1
            self.logger.log(f'caption POST err ({self.url}, {ms:.1f}ms): {e}')

    def _run(self):
        while not self._stop.is_set() or not self._q.empty():
            try:
                text = self._q.get(timeout=0.1)
            except queue.Empty:
                continue
            while not self._q.empty():
                try:
                    text = self._q.get_nowait()
                except queue.Empty:
                    break
            self._send_once(text)

    def stop(self):
        if not self.url:
            return
        self.post('')
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3.0)


def init_pokka_tts(logger, ref_path=REFERENCE_WAV):
    if not os.path.isfile(ref_path):
        raise FileNotFoundError(f'Missing reference.wav: {ref_path}')
    from pokka.inference.tts import PokkaTTS
    t0 = time.perf_counter()
    tts = PokkaTTS.from_pretrained()   # default options (bgub/pokka, pokka-q8, backend auto)
    voice = tts.encode_voice(ref_path) # default max_seconds
    logger.log(
        f'pokka-q8 ready on backend={getattr(tts, "backend", "auto")} '
        f'sr={getattr(tts, "SAMPLE_RATE", POKKA_SR)} '
        f'in {time.perf_counter()-t0:.2f}s (zero audio devices opened)'
    )
    return tts, voice


def normalize_speech(wav, target_rms_dbfs=TARGET_ACTIVE_RMS_DBFS, peak_ceiling_dbfs=PEAK_CEILING_DBFS):
    """Normalize active speech RMS toward -20 dBFS while capping peak at -1.5 dBFS."""
    if wav.size == 0:
        return wav, 0.0
    # Compute active RMS over 20 ms frames louder than -45 dBFS so pauses don't skew gain
    n_fr = wav.size // CHUNK_SAMPLES
    if n_fr > 0:
        fr = wav[:n_fr * CHUNK_SAMPLES].reshape(-1, CHUNK_SAMPLES)
        fr_rms = np.sqrt(np.mean(fr ** 2, axis=1))
        active = fr_rms > (10 ** (-45.0 / 20.0))
        active_rms = float(np.sqrt(np.mean(fr_rms[active] ** 2))) if np.any(active) else float(np.sqrt(np.mean(wav ** 2)))
    else:
        active_rms = float(np.sqrt(np.mean(wav ** 2)))

    peak = float(np.max(np.abs(wav)))
    if active_rms < 1e-6 or peak < 1e-6:
        return wav, 0.0

    target_rms = 10 ** (target_rms_dbfs / 20.0)
    ceiling = 10 ** (peak_ceiling_dbfs / 20.0)
    gain = min(target_rms / active_rms, ceiling / peak)
    gain_db = 20.0 * math.log10(max(gain, 1e-9))
    return (wav * gain).astype(np.float32, copy=False), gain_db


def analyze_internal_gaps(wav_16k):
    """Return list of (start_s, dur_s) for internal silence runs >= 0.36 s (< -45 dBFS)."""
    n_fr = wav_16k.size // CHUNK_SAMPLES
    if n_fr == 0:
        return []
    fr = wav_16k[:n_fr * CHUNK_SAMPLES].reshape(-1, CHUNK_SAMPLES)
    fr_rms = np.sqrt(np.mean(fr ** 2, axis=1))
    silent = fr_rms < (10 ** (-45.0 / 20.0))
    active_idx = np.where(~silent)[0]
    if active_idx.size == 0:
        return []
    a0, a1 = int(active_idx[0]), int(active_idx[-1])
    gaps = []
    cur = 0
    for i in range(a0, a1 + 1):
        if silent[i]:
            cur += 1
        else:
            if cur >= 18:  # >= 0.36 s
                gaps.append((round((i - cur) * CHUNK_DT, 2), round(cur * CHUNK_DT, 2)))
            cur = 0
    return gaps


def synth_text_to_buffer(tts, voice, text, logger, label='', normalize=True):
    """Synthesize a full line via PokkaTTS.stream (default options) into 20 ms 16 kHz s16le chunks."""
    t0 = time.perf_counter()
    start_unix_ms = int(time.time() * 1000)
    pieces = []
    for pcm in tts.stream(text, lang='auto', voice=voice):
        arr = np.asarray(pcm, dtype=np.float32).reshape(-1)
        if arr.size:
            pieces.append(arr)

    if not pieces:
        logger.log(f'ERROR synth {label}: produced 0 samples for {text!r}')
        return [], {'label': label, 'error': '0 samples'}

    wav_24k = np.concatenate(pieces)
    wav_16k = resample_poly(wav_24k, 2, 3).astype(np.float32, copy=False)

    raw_peak = float(np.max(np.abs(wav_16k)))
    raw_rms = float(np.sqrt(np.mean(wav_16k ** 2)))
    gain_db = 0.0
    if normalize:
        wav_16k, gain_db = normalize_speech(wav_16k)

    rem = wav_16k.size % CHUNK_SAMPLES
    if rem:
        wav_16k = np.pad(wav_16k, (0, CHUNK_SAMPLES - rem))

    clipped = np.clip(wav_16k, -1.0, 1.0)
    post_peak = float(np.max(np.abs(clipped)))
    post_rms = float(np.sqrt(np.mean(clipped ** 2)))
    gaps = analyze_internal_gaps(clipped)

    raw = np.round(clipped * 32767.0).astype('<i2').tobytes()
    buf = [(raw[off:off + CHUNK_BYTES], text) for off in range(0, len(raw), CHUNK_BYTES)]

    dur_s = len(buf) * CHUNK_DT
    gen_s = time.perf_counter() - t0
    rtf = gen_s / max(dur_s, 1e-3)
    meta = {
        'label': label,
        'start_unix_ms': start_unix_ms,
        'end_unix_ms': int(time.time() * 1000),
        'chunks': len(buf),
        'audio_s': round(dur_s, 3),
        'gen_s': round(gen_s, 3),
        'rtf': round(rtf, 3),
        'raw_rms_dbfs': round(20.0 * math.log10(max(raw_rms, 1e-9)), 1),
        'raw_peak_dbfs': round(20.0 * math.log10(max(raw_peak, 1e-9)), 1),
        'gain_db': round(gain_db, 2),
        'post_rms_dbfs': round(20.0 * math.log10(max(post_rms, 1e-9)), 1),
        'post_peak_dbfs': round(20.0 * math.log10(max(post_peak, 1e-9)), 1),
        'internal_gaps_ge_0.36s': gaps,
    }
    logger.log(
        f'synth {label} (pokka-q8): {len(buf)} chunks ({dur_s:.2f}s) in {gen_s:.2f}s (RTF={rtf:.2f}x) '
        f'rms={meta["raw_rms_dbfs"]}->{meta["post_rms_dbfs"]} dBFS '
        f'peak={meta["raw_peak_dbfs"]}->{meta["post_peak_dbfs"]} dBFS '
        f'gain={gain_db:+.1f}dB gaps={len(gaps)}'
    )
    return buf, meta


class TcpPacer:
    def __init__(self, host, port, chunk_queue, logger, captions=None, run_dir=None):
        self.host = host
        self.port = port
        self.queue = chunk_queue
        self.logger = logger
        self.captions = captions
        self.run_dir = run_dir
        self.stop_event = threading.Event()
        self.sock = None
        self.thread = None
        self.total_chunks = 0
        self.active_chunks = 0
        self.silent_chunks = 0
        self.drops = 0
        self.reconnects = 0
        self.dt_ms_list = []
        self.late_ms_list = []
        self.send_ms_list = []
        self._sent_pcm = bytearray()
        self._csv_rows = []

    def _connect(self):
        while not self.stop_event.is_set():
            t0 = time.perf_counter()
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                s.settimeout(3.0)
                s.connect((self.host, self.port))
                s.settimeout(5.0)
                self.sock = s
                ms = (time.perf_counter() - t0) * 1000.0
                self.logger.log(f'tcp connected to {self.host}:{self.port} (TCP_NODELAY=1, {ms:.1f}ms)')
                return True
            except Exception as e:
                self.logger.log(f'tcp connect retry ({self.host}:{self.port}): {e}')
                self.stop_event.wait(0.5)
        return False

    def _run(self):
        if not self._connect():
            return
        start = time.perf_counter()
        next_tick = start
        prev_send_t = None
        win_start = start
        win_chunks = 0
        win_active = 0
        win_silent = 0
        last_caption = None
        caption_idx = 0

        while not self.stop_event.is_set():
            now = time.perf_counter()
            wait = next_tick - now
            if wait > 0:
                if wait > 0.003:
                    time.sleep(wait - 0.002)
                while time.perf_counter() < next_tick:
                    pass
            elif wait < -0.25:
                next_tick = time.perf_counter()
            fire_t = time.perf_counter()
            late_ms = max(0.0, (fire_t - next_tick) * 1000.0)
            next_tick += CHUNK_DT

            if self.queue:
                payload, caption = self.queue.popleft()
                is_active = True
            else:
                payload = ZERO_CHUNK
                caption = ''
                is_active = False

            if self.captions is not None and caption != last_caption:
                last_caption = caption
                caption_idx += 1
                self.captions.post(caption)

            t_send0 = time.perf_counter()
            wall_ms = int(time.time() * 1000)
            try:
                self.sock.sendall(payload)
            except Exception as e:
                self.drops += 1
                self.reconnects += 1
                self.logger.log(f'tcp send error ({e}); reconnecting')
                try:
                    self.sock.close()
                except Exception:
                    pass
                self.sock = None
                if not self._connect():
                    break
                next_tick = time.perf_counter() + CHUNK_DT
                prev_send_t = None
                continue
            t_send1 = time.perf_counter()
            send_ms = (t_send1 - t_send0) * 1000.0
            dt_ms = (t_send0 - prev_send_t) * 1000.0 if prev_send_t is not None else 20.0
            prev_send_t = t_send0

            self.total_chunks += 1
            win_chunks += 1
            if is_active:
                self.active_chunks += 1
                win_active += 1
                arr = np.frombuffer(payload, '<i2').astype(np.float32) / 32768.0
                rms_db = round(20.0 * math.log10(max(float(np.sqrt(np.mean(arr ** 2))), 1e-9)), 1)
            else:
                self.silent_chunks += 1
                win_silent += 1
                rms_db = -180.0

            self.dt_ms_list.append(dt_ms)
            self.late_ms_list.append(late_ms)
            self.send_ms_list.append(send_ms)
            if self.run_dir:
                self._sent_pcm.extend(payload)
                self._csv_rows.append((
                    self.total_chunks,
                    wall_ms,
                    round((t_send0 - start) * 1000.0, 2),
                    round(dt_ms, 2),
                    round(late_ms, 2),
                    round(send_ms, 3),
                    len(self.queue),
                    1 if is_active else 0,
                    rms_db,
                    caption_idx,
                ))

            now2 = time.perf_counter()
            if now2 - win_start >= 5.0:
                dt_win = now2 - win_start
                rate = win_chunks / dt_win
                kbps = (win_chunks * CHUNK_BYTES * 8.0) / (dt_win * 1000.0)
                self.logger.log(
                    f'stats: {rate:.1f} chunks/s, {kbps:.1f} kbps, '
                    f'active={win_active}, silent={win_silent}, q={len(self.queue)}, drops={self.drops}'
                )
                win_start = now2
                win_chunks = win_active = win_silent = 0

        if self.sock is not None:
            try:
                self.sock.shutdown(socket.SHUT_WR)
            except Exception:
                pass
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None
            self.logger.log('tcp closed cleanly (SHUT_WR)')

    def flush_artifacts(self):
        if not self.run_dir:
            return
        os.makedirs(self.run_dir, exist_ok=True)
        wav_path = os.path.join(self.run_dir, 'sent_audio_16k.wav')
        with wave.open(wav_path, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(self._sent_pcm)
        csv_path = os.path.join(self.run_dir, 'chunks.csv')
        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['seq', 'wall_unix_ms', 'mono_ms', 'dt_ms', 'late_ms', 'send_ms', 'q_len', 'is_active', 'rms_dbfs', 'caption_idx'])
            w.writerows(self._csv_rows)

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=5.0)


def pcts(vals):
    if not vals:
        return {}
    a = np.array(vals, dtype=np.float64)
    return {
        'n': int(a.size),
        'min': round(float(np.min(a)), 3),
        'p50': round(float(np.percentile(a, 50)), 3),
        'p95': round(float(np.percentile(a, 95)), 3),
        'p99': round(float(np.percentile(a, 99)), 3),
        'max': round(float(np.max(a)), 3),
        'gt_25ms': int(np.sum(a > 25.0)),
        'gt_50ms': int(np.sum(a > 50.0)),
    }


def main():
    ap = argparse.ArgumentParser(description='Direct Pokka Q8 -> raw TCP 16kHz s16le sender + /caption sync + forensic logging')
    ap.add_argument('--host', required=True, help='Avatar server LAN host')
    ap.add_argument('--port', type=int, default=1234)
    ap.add_argument('--caption-url', default=None, help='Override caption POST URL (default http://<host>:8080/caption; "" disables)')
    ap.add_argument('--duration', type=float, default=0.0, help='Optional max stream duration in seconds (0 = play full script)')
    ap.add_argument('--ref', default=REFERENCE_WAV, help='Path to reference.wav')
    ap.add_argument('--no-norm', action='store_true', help='Disable -20 dBFS active speech RMS normalization')
    ap.add_argument('--log-dir', default=None, help='Override forensic run output directory (default auto timestamped under logs/)')
    ap.add_argument('--smoke-test', action='store_true', help='Run a 1-line local 127.0.0.1 verification test')
    args = ap.parse_args()

    ts_tag = dt.datetime.now().strftime('%Y%m%d_%H%M%S')
    run_dir = args.log_dir or os.path.join(DEFAULT_LOG_ROOT, f'pokka_run_{ts_tag}')
    os.makedirs(run_dir, exist_ok=True)
    logger = Logger(os.path.join(run_dir, 'sender.log'))
    logger.log(f'RUN_DIR: {run_dir}')

    srv = None
    srv_done = threading.Event()
    try:
        with WindowsHighResTimer():
            host, port = args.host, args.port
            caption_url = f'http://{host}:8080/caption' if args.caption_url is None else args.caption_url
            script = PRESENTER_SCRIPT

            if args.smoke_test:
                srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                srv.bind(('127.0.0.1', 0))
                host, port = '127.0.0.1', srv.getsockname()[1]
                srv.listen(1)
                caption_url = ''
                script = [('Smoke test one, two, three. Everything is logging cleanly.', 0.0)]

                def _rx():
                    conn, _ = srv.accept()
                    with conn:
                        while conn.recv(65536):
                            pass
                    srv.close()
                    srv_done.set()

                threading.Thread(target=_rx, daemon=True).start()

            q = collections.deque()
            tts, voice = init_pokka_tts(logger, args.ref)
            line_metas = []

            # Pre-generate line #1 BEFORE opening TCP so PE-DMLW gets speech right away.
            next_buf, meta0 = synth_text_to_buffer(tts, voice, script[0][0], logger, '#1', normalize=not args.no_norm)
            line_metas.append(meta0)

            cap = CaptionClient(caption_url, logger)
            cap.start()
            pacer = TcpPacer(host, port, q, logger, captions=cap, run_dir=run_dir)
            pacer.start()

            t_start = time.perf_counter()
            time.sleep(0.5)
            idx = 0

            def time_left(margin=0.0):
                return args.duration <= 0 or (time.perf_counter() - t_start) < (args.duration - margin)

            try:
                while idx < len(script) and time_left(4.0):
                    _, pause = script[idx]
                    q.extend(next_buf)
                    next_idx = idx + 1
                    if next_idx < len(script) and time_left(6.0):
                        next_buf, meta = synth_text_to_buffer(
                            tts, voice, script[next_idx][0], logger, f'#{next_idx+1}', normalize=not args.no_norm
                        )
                        line_metas.append(meta)
                        logger.log(f'pipeline #{next_idx+1} ready while q={len(q)} chunks ({len(q)*CHUNK_DT:.2f}s left)')
                    else:
                        next_buf = None
                    while q and time_left(1.0):
                        time.sleep(0.02)
                    if next_buf is None:
                        idx += 1
                        break
                    if pause > 0:
                        time.sleep(pause)
                    idx += 1
                time.sleep(1.0)
            finally:
                pacer.stop()
                cap.stop()
                pacer.flush_artifacts()
                if args.smoke_test:
                    srv_done.wait(3.0)
                elapsed = time.perf_counter() - t_start
                summary = {
                    'run_dir': run_dir,
                    'host': host,
                    'port': port,
                    'elapsed_s': round(elapsed, 2),
                    'lines_played': idx,
                    'total_chunks': pacer.total_chunks,
                    'active_chunks': pacer.active_chunks,
                    'silent_chunks': pacer.silent_chunks,
                    'drops': pacer.drops,
                    'reconnects': pacer.reconnects,
                    'captions_ok': cap.sent_ok,
                    'captions_err': cap.sent_err,
                    'caption_max_ms': round(cap.max_latency_ms, 1),
                    'dt_ms': pcts(pacer.dt_ms_list),
                    'late_ms': pcts(pacer.late_ms_list),
                    'send_ms': pcts(pacer.send_ms_list),
                    'lines': line_metas,
                }
                with open(os.path.join(run_dir, 'summary.json'), 'w', encoding='utf-8') as sf:
                    json.dump(summary, sf, indent=2)
                logger.log(
                    f'SUMMARY: elapsed={elapsed:.1f}s, lines={idx}, '
                    f'chunks={pacer.total_chunks} (active={pacer.active_chunks}, silent={pacer.silent_chunks}), '
                    f'dt_p99={summary["dt_ms"].get("p99")}ms dt_max={summary["dt_ms"].get("max")}ms, '
                    f'send_max={summary["send_ms"].get("max")}ms, drops={pacer.drops}, '
                    f'captions_ok={cap.sent_ok}, captions_err={cap.sent_err}'
                )
    finally:
        logger.close()


if __name__ == '__main__':
    main()

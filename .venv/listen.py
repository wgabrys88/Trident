"""Open the microphone for a numbered while, then give back the words that were heard."""
import argparse
import os
import sys
import time
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / 'models'
os.environ.setdefault('CRISPASR_CACHE_DIR', str(MODELS))

import crispasr


def save_wav(path, pcm, sr):
    data = (np.clip(np.asarray(pcm, dtype=np.float32), -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), 'wb') as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes(data.tobytes())


def main():
    parser = argparse.ArgumentParser(description='Listen for a numbered while.')
    parser.add_argument('--seconds', type=float, default=60.0, help='how long the microphone stayeth open')
    parser.add_argument('--out', default='', help='WAV path; if empty, a file in evidence is written')
    parser.add_argument('--language', default='auto', help='spoken language, or auto')
    args = parser.parse_args()
    seconds = max(0.5, float(args.seconds))
    chunks = []

    def take(pcm):
        chunks.append(np.asarray(pcm, dtype=np.float32).copy())

    device = crispasr.mic_default_device_name()
    print('mic', device, file=sys.stderr)
    print(f'listen {seconds:.1f}s', file=sys.stderr)
    with crispasr.Mic(sample_rate=16000, callback=take) as mic:
        mic.start()
        time.sleep(seconds)
        mic.stop()
    pcm = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
    out = Path(args.out) if args.out else ROOT.parent / 'evidence' / 'listen_last.wav'
    out.parent.mkdir(parents=True, exist_ok=True)
    save_wav(out, pcm, 16000)
    print('wav', out, file=sys.stderr)
    print(f'heard_s {len(pcm) / 16000:.3f} rms {float(np.sqrt(np.mean(pcm ** 2))) if len(pcm) else 0.0:.5f}', file=sys.stderr)
    model = MODELS / 'ggml-base.bin'
    if not model.is_file():
        raise SystemExit('whisper model ggml-base.bin is not in .venv/models')
    crispasr.set_gpu_backend('vulkan')
    session = crispasr.Session(str(model), n_threads=4, use_gpu=True)
    language = None if args.language == 'auto' else args.language
    segs = session.transcribe(pcm, sample_rate=16000, language=language) if len(pcm) else []
    session.close()
    text = ' '.join(seg.text.strip() for seg in segs).strip()
    print(text)


if __name__ == '__main__':
    main()

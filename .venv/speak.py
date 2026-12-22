"""Speak with Chatterbox Nano on this computer. T3 sitteth on the CPU; S3Gen sitteth on Vulkan Iris Xe."""
import argparse
import os
import sys
import time
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / 'models'
VOICES = ROOT / 'voices'
os.environ.setdefault('CRISPASR_CACHE_DIR', str(MODELS))

import crispasr


def save_wav(path, pcm, sr):
    data = (np.clip(np.asarray(pcm, dtype=np.float32), -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), 'wb') as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes(data.tobytes())


def play_wav(path):
    import winsound
    winsound.PlaySound(str(path), winsound.SND_FILENAME)


def main():
    parser = argparse.ArgumentParser(description='Speak through Chatterbox Nano.')
    parser.add_argument('text', nargs='+', help='words to speak')
    parser.add_argument('--out', default='', help='WAV path; if empty, a file in evidence is written')
    parser.add_argument('--voice', default='', help='reference WAV; empty useth voices/reference.wav if it standeth, else the built-in Nano voice')
    parser.add_argument('--builtin', action='store_true', help='use the built-in Nano voice, and no reference WAV')
    parser.add_argument('--stream', action='store_true', help='emit sentence chunks as they are ready')
    parser.add_argument('--play', action='store_true', help='play the WAV when synthesis is finished')
    parser.add_argument('--play-stream', action='store_true', help='play each streamed chunk as it is ready')
    args = parser.parse_args()
    text = ' '.join(args.text)
    crispasr.set_gpu_backend('vulkan')
    session = crispasr.Session(str(MODELS / 'chatterbox-nano-t3-q8_0.gguf'), n_threads=4, backend='chatterbox-nano', use_gpu=True)
    session.set_codec_path(str(MODELS / 'chatterbox-turbo-s3gen-q8_0.gguf'))
    session.set_tts_steps(2)
    voice = ''
    if not args.builtin:
        voice = args.voice or (str(VOICES / 'reference.wav') if (VOICES / 'reference.wav').is_file() else '')
    if voice:
        session.set_voice(voice)
        print('voice', voice, file=sys.stderr)
    else:
        print('voice builtin', file=sys.stderr)
    sr = session.output_sample_rate()
    pieces = []
    first = None
    began = time.perf_counter()
    if args.stream or args.play_stream:
        chunk_dir = ROOT.parent / 'evidence' / 'speak_stream'
        chunk_dir.mkdir(parents=True, exist_ok=True)
        def take(pcm, _final):
            nonlocal first
            audio = np.asarray(pcm, dtype=np.float32)
            pieces.append(audio)
            if first is None:
                first = time.perf_counter()
            if args.play_stream and len(audio):
                chunk = chunk_dir / f'chunk_{len(pieces):03d}.wav'
                save_wav(chunk, audio, sr)
                play_wav(chunk)
        session.synthesize_streaming(text, take)
        pcm = np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.float32)
    else:
        pcm = session.synthesize(text)
        first = time.perf_counter()
    ended = time.perf_counter()
    session.close()
    out = Path(args.out) if args.out else ROOT.parent / 'evidence' / 'speak_last.wav'
    out.parent.mkdir(parents=True, exist_ok=True)
    save_wav(out, pcm, sr)
    audio_s = (len(pcm) / sr) if sr else 0.0
    wall_s = ended - began
    ttfa_s = (first - began) if first else wall_s
    rtf = (wall_s / audio_s) if audio_s else 0.0
    print(out)
    print(f'audio_s {audio_s:.3f} wall_s {wall_s:.3f} ttfa_s {ttfa_s:.3f} rtf {rtf:.3f} sr {sr}', file=sys.stderr)
    if args.play and not args.play_stream:
        play_wav(out)


if __name__ == '__main__':
    main()

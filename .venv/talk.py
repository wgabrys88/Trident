"""Resident full-duplex mouth and ear. Parakeet sitteth on the CPU; Chatterbox Nano sitteth with S3Gen upon Vulkan."""
import argparse, json, os, queue, socket, subprocess, sys, threading, time, wave
from pathlib import Path

import numpy as np
import sounddevice as sd

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / 'models'
VOICES = ROOT / 'voices'
HOST, PORT = '127.0.0.1', 17321
os.environ.setdefault('CRISPASR_CACHE_DIR', str(MODELS))
import crispasr

def resample(pcm, src, dst):
    pcm = np.asarray(pcm, dtype=np.float32).reshape(-1)
    if src == dst or pcm.size == 0:
        return pcm
    n = max(1, int(round(pcm.size * dst / src)))
    return np.interp(np.linspace(0, pcm.size - 1, n), np.arange(pcm.size), pcm).astype(np.float32)

def save_wav(path, pcm, sr):
    data = (np.clip(np.asarray(pcm, dtype=np.float32), -1.0, 1.0) * 32767.0).astype(np.int16)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), 'wb') as handle:
        handle.setnchannels(1); handle.setsampwidth(2); handle.setframerate(int(sr)); handle.writeframes(data.tobytes())

def load_wav(path):
    with wave.open(str(path), 'rb') as handle:
        sr, ch = handle.getframerate(), handle.getnchannels()
        pcm = np.frombuffer(handle.readframes(handle.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        if ch > 1:
            pcm = pcm.reshape(-1, ch).mean(axis=1)
    return pcm, sr

def wasapi_device(name, capture):
    host = next(i for i, api in enumerate(sd.query_hostapis()) if 'WASAPI' in api['name'])
    key = 'max_input_channels' if capture else 'max_output_channels'
    for i, dev in enumerate(sd.query_devices()):
        if dev['hostapi'] == host and name.lower() in dev['name'].lower() and dev[key] > 0:
            return i, int(dev[key]), int(dev['default_samplerate'] or 48000)
    raise RuntimeError('no WASAPI device matching ' + name)

class Echo:
    def __init__(self):
        self.delay = 0
        self.far = np.zeros(0, dtype=np.float32)
        self.near = np.zeros(0, dtype=np.float32)
        self.hold = self.far
    def push(self, near, far):
        self.near = np.concatenate([self.near, near.astype(np.float32)])[-16000:]
        self.far = np.concatenate([self.far, far.astype(np.float32)])[-19200:]
        self.hold = self.far
    def estimate(self):
        if self.near.size < 2400 or self.far.size < 2400:
            return
        n = min(4000, self.near.size)
        mic = self.near[-n:]
        window = self.far[-(n + 3200):]
        if window.size < n or float(np.dot(mic, mic)) < 1e-4:
            return
        corr = np.correlate(window, mic, mode='valid')
        lag = int(window.size - n - int(np.argmax(np.abs(corr))))
        if 0 <= lag <= 3200:
            self.delay = lag
    def cancel(self, near, far):
        self.push(near, far)
        self.estimate()
        if self.far.size < near.size + self.delay:
            return near
        aligned = self.far[-(near.size + self.delay):len(self.far) - self.delay if self.delay else None]
        if aligned.size != near.size:
            aligned = aligned[-near.size:] if aligned.size > near.size else np.pad(aligned, (near.size - aligned.size, 0))
        power = float(np.dot(aligned, aligned))
        if power < 1e-6:
            return near
        gain = max(-1.5, min(1.5, float(np.dot(near, aligned)) / power))
        return (near - gain * aligned).astype(np.float32)

class Talk:
    def __init__(self, mic, spk, wake):
        self.wake = wake
        self.mic_q, self.far_q = queue.Queue(), queue.Queue()
        self.play = np.zeros(0, dtype=np.float32)
        self.play_lock = threading.Lock()
        self.heard = queue.Queue()
        self.speaking = threading.Event()
        self.uttering = threading.Event()
        self.barge = threading.Event()
        self.ready = threading.Event()
        self.stop = threading.Event()
        self.mouth = threading.Lock()
        self.jobs = queue.Queue()
        self.last_wav = ''
        self.deaf_until = 0
        self.echo = Echo()
        self.mic_i, mic_ch, mic_sr = wasapi_device(mic, True)
        self.spk_i, spk_ch, spk_sr = wasapi_device(spk, False)
        self.sr = 48000
        self.mic_ch, self.spk_ch = max(1, mic_ch), 1 if spk_ch < 2 else 2
        print('mic', sd.query_devices(self.mic_i)['name'], 'spk', sd.query_devices(self.spk_i)['name'], file=sys.stderr)
        crispasr.set_gpu_backend('vulkan')
        self.asr = crispasr.Session(str(MODELS / 'parakeet-tdt-0.6b-v3-q8_0.gguf'), n_threads=4, backend='parakeet', use_gpu=False)
        self.tts = crispasr.Session(str(MODELS / 'chatterbox-nano-t3-q8_0.gguf'), n_threads=4, backend='chatterbox-nano', use_gpu=True)
        self.tts.set_codec_path(str(MODELS / 'chatterbox-turbo-s3gen-q8_0.gguf'))
        self.tts.set_tts_steps(2)
        voice = VOICES / 'reference.wav'
        if voice.is_file():
            self.tts.set_voice(str(voice))
        self.tts.synthesize('Ready.')
        self.asr.transcribe(np.zeros(16000, dtype=np.float32), sample_rate=16000, language='en')
        self.tts_sr = self.tts.output_sample_rate()
        threading.Thread(target=self.worker, daemon=True).start()
        threading.Thread(target=self.hear_loop, daemon=True).start()
        self.stream = sd.Stream(device=(self.mic_i, self.spk_i), samplerate=self.sr, blocksize=480,
                                channels=(self.mic_ch, self.spk_ch), dtype='float32', callback=self.callback)
        self.stream.start()
        self.ready.set()
        print('ready nano', file=sys.stderr)

    def callback(self, indata, outdata, frames, _time, status):
        mic = indata.mean(axis=1) if indata.ndim > 1 else indata.reshape(-1)
        with self.play_lock:
            take = min(frames, self.play.size)
            chunk = np.zeros(frames, dtype=np.float32)
            if take:
                chunk[:take] = self.play[:take]
                self.play = self.play[take:]
            if self.play.size == 0:
                self.speaking.clear()
        outdata[:, 0] = chunk
        if outdata.shape[1] > 1:
            outdata[:, 1] = chunk
        self.mic_q.put(mic.copy())
        self.far_q.put(chunk.copy())

    def worker(self):
        buf, voiced, silent, speaking_user = [], 0, 0, False
        noise, play_hops, tail = 0.008, 0, 0
        held, next_partial = 0, 16000 * 8
        while not self.stop.is_set():
            try:
                mic = self.mic_q.get(timeout=0.2)
                far = self.far_q.get(timeout=0.2)
            except queue.Empty:
                continue
            near16 = resample(mic, self.sr, 16000)
            far16 = resample(far, self.sr, 16000)
            with self.play_lock:
                playing = self.uttering.is_set() or self.speaking.is_set() or self.play.size > 0
            play_hops = play_hops + 1 if playing else 0
            tail = 80 if playing else max(0, tail - 1)
            clean = self.echo.cancel(near16, far16)
            rms = float(np.sqrt(np.mean(clean ** 2))) if clean.size else 0.0
            near_rms = float(np.sqrt(np.mean(near16 ** 2))) if near16.size else 0.0
            if not playing and not speaking_user:
                noise = 0.95 * noise + 0.05 * rms
            if playing and not self.barge.is_set():
                speech = rms > max(0.04, noise * 6.0) and rms > 0.55 * max(near_rms, 1e-6)
            elif tail and not speaking_user and not self.barge.is_set():
                speech = False
            else:
                speech = rms > max(0.014, noise * 3.5)
            if speech:
                voiced += 1; silent = 0
                speaking_user = speaking_user or voiced >= 4
                buf.append(clean)
                held += clean.size
                if speaking_user and held >= next_partial:
                    self.jobs.put(('partial', np.concatenate(buf)))
                    next_partial += 16000 * 8
                if playing and play_hops >= 40 and voiced >= 8:
                    self.barge.set()
                    with self.play_lock:
                        self.play = np.zeros(0, dtype=np.float32)
                    self.speaking.clear()
            elif speaking_user:
                silent += 1
                buf.append(clean)
                held += clean.size
                if held >= next_partial:
                    self.jobs.put(('partial', np.concatenate(buf)))
                    next_partial += 16000 * 8
                if silent >= 120:
                    pcm = np.concatenate(buf) if buf else np.zeros(0, np.float32)
                    buf, voiced, silent, speaking_user = [], 0, 0, False
                    held, next_partial = 0, 16000 * 8
                    if pcm.size >= 8000:
                        self.jobs.put(('final', pcm))
            else:
                voiced = 0
                buf = buf[-30:]
                held = sum(piece.size for piece in buf)
                next_partial = 16000 * 8

    def hear_loop(self):
        while not self.stop.is_set():
            try:
                item = self.jobs.get(timeout=0.2)
            except queue.Empty:
                continue
            kind, pcm = item if isinstance(item, tuple) else ('final', item)
            self.finish(pcm, partial=(kind == 'partial'))

    def finish(self, pcm, partial=False):
        spans = crispasr.vad_segments(pcm, str(MODELS / 'ggml-silero-v6.3.0.bin'), sample_rate=16000, threshold=0.45, min_speech_ms=180, min_silence_ms=120)
        if not spans:
            return
        segs = self.asr.transcribe(pcm, sample_rate=16000, language='en')
        text = ' '.join(seg.text.strip() for seg in segs).strip()
        if text:
            if time.time() < self.deaf_until:
                print('ignored', text, file=sys.stderr)
                return
            if partial:
                self.finish_partial(text)
                return
            self.finish_text(text)

    def finish_partial(self, text):
        print('partial', text, file=sys.stderr)
        if self.wake:
            threading.Thread(target=self.hand_partial, args=(text,), daemon=True).start()

    def finish_text(self, text):
        print('heard', text, file=sys.stderr)
        self.heard.put(text)
        if self.wake:
            threading.Thread(target=self.hand, args=(text,), daemon=True).start()

    def hand(self, text):
        try:
            ask_mind(dict(op='hear', text=text))
        except OSError:
            start_mind()
            for _ in range(40):
                time.sleep(0.1)
                try:
                    ask_mind(dict(op='hear', text=text)); return
                except OSError:
                    continue

    def hand_partial(self, text):
        try:
            ask_mind(dict(op='partial', text=text))
        except OSError:
            start_mind()
            for _ in range(40):
                time.sleep(0.1)
                try:
                    ask_mind(dict(op='partial', text=text)); return
                except OSError:
                    continue

    def speak(self, text, voice='', play=True):
        with self.mouth:
            return self._speak(text, voice, play)

    def _speak(self, text, voice='', play=True):
        self.barge.clear()
        self.uttering.set()
        try:
            return self._speak_now(text, voice, play)
        finally:
            self.uttering.clear()

    def _speak_now(self, text, voice='', play=True):
        if voice == 'builtin':
            pass
        elif voice:
            self.tts.set_voice(voice)
        pieces = []
        def take(chunk, _final):
            audio = np.asarray(chunk, dtype=np.float32)
            pieces.append(audio)
            if play and not self.barge.is_set():
                up = resample(audio, self.tts_sr, self.sr)
                with self.play_lock:
                    self.play = np.concatenate([self.play, up])
                self.speaking.set()
        self.tts.synthesize_streaming(text, take)
        pcm = np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.float32)
        out = Path(os.environ.get('TRIDENT_WAKES', str(ROOT.parent / 'evidence' / 'talk'))).parent / 'speak_last.wav'
        save_wav(out, pcm, self.tts_sr)
        self.last_wav = str(out)
        while play and self.play.size and not self.barge.is_set() and not self.stop.is_set():
            time.sleep(0.02)
        if play:
            self.deaf_until = time.time() + 1.5
        return str(out)

    def listen(self, seconds):
        deadline = time.time() + max(0.5, float(seconds))
        while time.time() < deadline and not self.stop.is_set():
            try:
                return self.heard.get(timeout=0.2)
            except queue.Empty:
                continue
        return ''

    def close(self):
        self.stop.set()
        try:
            self.stream.stop(); self.stream.close()
        except Exception:
            pass
        self.asr.close(); self.tts.close()

def ask_mind(asked):
    sock = socket.create_connection(('127.0.0.1', 17322), 1)
    sock.settimeout(2)
    sock.sendall((json.dumps(asked) + '\n').encode('utf-8'))
    data = b''
    while not data.endswith(b'\n'):
        piece = sock.recv(4096)
        if not piece:
            break
        data += piece
    sock.close()
    return json.loads(data.decode('utf-8'))

def mind_up():
    try:
        return bool(ask_mind(dict(op='status')).get('ok'))
    except OSError:
        return False

def start_mind():
    if mind_up():
        return
    subprocess.Popen([sys.executable, '-B', '-u', str(ROOT / 'mind.py')], cwd=str(ROOT), env=os.environ.copy(),
                     creationflags=0x09000200, close_fds=True)

def serve(talk):
    sock = socket.socket(); sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((HOST, PORT)); sock.listen(8); sock.settimeout(0.5)
    def handle(conn):
        with conn:
            data = b''
            while not data.endswith(b'\n'):
                piece = conn.recv(4096)
                if not piece:
                    break
                data += piece
            try:
                asked = json.loads(data.decode('utf-8'))
                op = asked.get('op')
                if op == 'speak':
                    path = talk.speak(asked.get('text', ''), asked.get('voice', ''), asked.get('play', True))
                    reply = dict(ok=True, path=path, barge=talk.barge.is_set())
                elif op == 'listen':
                    reply = dict(ok=True, text=talk.listen(asked.get('seconds', 60)))
                elif op == 'status':
                    if 'wake' in asked:
                        talk.wake = bool(asked.get('wake'))
                    if asked.get('wakes'):
                        os.environ['TRIDENT_WAKES'] = asked['wakes']
                    reply = dict(ok=True, ready=talk.ready.is_set(), speaking=talk.speaking.is_set(), mouth='nano', mind=mind_up())
                elif op == 'inject':
                    talk.finish_text(asked.get('text', ''))
                    reply = dict(ok=True)
                elif op == 'stop':
                    talk.stop.set(); reply = dict(ok=True)
                else:
                    reply = dict(ok=False, error='unknown op')
            except Exception as failure:
                reply = dict(ok=False, error=repr(failure))
            conn.sendall((json.dumps(reply) + '\n').encode('utf-8'))
    while not talk.stop.is_set():
        try:
            conn, _ = sock.accept()
        except socket.timeout:
            continue
        threading.Thread(target=handle, args=(conn,), daemon=True).start()
    sock.close()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mic', default='Microphone Array')
    parser.add_argument('--spk', default='Speakers (Realtek')
    parser.add_argument('--cable', action='store_true')
    parser.add_argument('--wake', action='store_true')
    args = parser.parse_args()
    mic, spk = ('CABLE Output', 'CABLE Input') if args.cable else (args.mic, args.spk)
    talk = Talk(mic, spk, args.wake)
    if args.wake:
        start_mind()
    try:
        serve(talk)
    finally:
        talk.close()

if __name__ == '__main__':
    main()

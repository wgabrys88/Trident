"""Trident voice: Pokka Q8 clones reference.wav from the Jarvis folder above this repo and streams 16 kHz mono s16le PCM over TCP to the NVIDIA avatar server. HTTP captions follow the same phrases. Hearing is WASAPI input, Silero VAD and Parakeet. No local speakers.
The OpenRouter key is .env in that same Jarvis folder.
Env: TRIDENT_AVATAR_HOST, TRIDENT_AVATAR_PORT, TRIDENT_AVATAR_CAPTION_URL. Defaults: 192.168.16.31, 1234, http://<host>:8080/caption. Empty caption URL disables captions.
The NVIDIA server must already listen on TCP 1234 and HTTP 8080.
main.py re-exports speak(), listen(), ensure_voice() and reflex().
helpers.py can run without starting Trident. Run python -B setup_trident.py first. helpers.py does not create .venv.
Each speech run writes avatar/logs/helpers_<run_id>/ with the PCM that was sent, the fMP4 audio and video packets received from the NVIDIA viewer stream before Chrome displays them, timestamps, and manifest.json. Packet files are flushed as they arrive. A WAV copy of the sent PCM is written on close. Open the laptop viewer at http://127.0.0.1:8080/.
    python -B helpers.py
    python -B helpers.py --say "Hello from the laptop."
    python -B helpers.py --say "First part." --pause 3 --say "Second part." --pause 1 --say "Third part." --pause 0
    python -B helpers.py --say-file script.txt
    python -B helpers.py --demo
Each speech run stops itself after --time-limit seconds (default 300 = 5 minutes) and closes the run log.
"""
import argparse, collections, ctypes, json, os, queue, re, socket, subprocess, sys, threading, time, urllib.error, urllib.request
from ctypes import wintypes as W
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def _need_venv():
    env = ROOT / '.venv'
    python = env / 'Scripts' / 'python.exe'
    if not python.is_file(): raise SystemExit('Run python -B setup_trident.py first.')
    if Path(sys.prefix).resolve() != env.resolve():
        raise SystemExit(subprocess.call([str(python), *sys.orig_argv[1:]]))

if __name__ == '__main__':
    _need_venv()

_AVATAR_DIR = ROOT / 'avatar'
if str(_AVATAR_DIR) not in sys.path:
    sys.path.insert(0, str(_AVATAR_DIR))
from run_log import LOGGER, RUN, log
from laptop_receive import AVATAR_HTTP_PORT, LaptopReceiveLogger

KEYS = dict(ctrl=0x11, shift=0x10, alt=0x12, win=0x5B, enter=0x0D, esc=0x1B, tab=0x09, space=0x20, backspace=0x08, delete=0x2E, insert=0x2D, home=0x24, end=0x23,
            pageup=0x21, pagedown=0x22, left=0x25, up=0x26, right=0x27, down=0x28, **{f'f{number}': 0x6F + number for number in range(1, 13)})
HOTWORDS = 'Trident, Grok, Parakeet'

AVATAR_HOST = os.environ.get('TRIDENT_AVATAR_HOST', '192.168.16.31')
AVATAR_PORT = int(os.environ.get('TRIDENT_AVATAR_PORT', '1234'))
AVATAR_CAPTION_URL = os.environ.get('TRIDENT_AVATAR_CAPTION_URL', '')
AVATAR_CHUNK_SAMPLES = 320
AVATAR_CHUNK_BYTES = 640
AVATAR_CHUNK_DT = 0.020
AVATAR_ZERO_CHUNK = b'\x00' * AVATAR_CHUNK_BYTES
AVATAR_PEAK_CEILING_DBFS = -1.5
AVATAR_STREAM_GAIN = float(10 ** (3.0 / 20.0))
AVATAR_STREAM_CEILING = float(10 ** (AVATAR_PEAK_CEILING_DBFS / 20.0))
AVATAR_STREAM_PREROLL_CHUNKS = 30
AVATAR_CONSUMED_DELAY_CHUNKS = 6

PRESENTER_DEMO_SCRIPT = [
    ('Good morning everyone, and welcome back to our live broadcast today. Today we are testing a clean voice stream from this laptop to the avatar.', 1.5),
    ('Breaking news is coming in quickly across the tech world this morning. Local AI models now run faster on everyday desktop computers at home.', 1.5),
    ('When a live presenter speaks, smooth motion and natural lip timing matter most. Even a tiny hesitation can pull your attention away from the story.', 2.5),
    ('We just took a short natural pause, so the avatar can wake up cleanly again. It should not drop a word or freeze on the first sound of a new sentence.', 1.5),
    ('Everything you hear right now is made ahead of time and kept in memory. That keeps the steady audio clock from leaving silent holes in a sentence.', 2.0),
    ('And finally, a quick closing lip check: one, two, three, four, five, six, seven, eight, nine, ten. Pop, boom, mama, papa, baby, bubble, bumper!', 1.5),
    ('Live stream test complete. Closing connection cleanly now.', 0.0),
]

def _ended(started, quiet, length, clock, deadline):
    if deadline is not None and clock >= deadline: return True
    if started: return quiet >= 0.6 or length >= 20
    return False
def _hold(request):
    if 'text' in request: return 120
    if 'valve' in request or 'config' in request or 'reflex' in request: return 10
    return min(float(request.get('seconds') or 60) + 5, 90)
def _in_device(hostapis, query):
    api = next(host for host in hostapis if 'WASAPI' in host['name'])
    dev = api['default_input_device']
    return dev, query(dev)['max_input_channels']
def _normalize_speech(text):
    """Turn raw reply text into plain spoken English: no markdown, links read as their site, symbols and versions said aloud."""
    text = str(text or '')
    text = re.sub(r'\[([^\]]+)\]\((?:https?://|www\.)[^)\s]+\)', r'\1', text)
    text = re.sub(r'(?:https?://(?:www\.)?|www\.)([^\s/<>)\]]+)[^\s<>)\]]*', lambda hit: hit.group(1), text, flags=re.I)
    text = re.sub(r'(?m)^\s{0,3}#{1,6}\s+', '', text)
    text = re.sub(r'(?m)^\s*(?:[-*+]|\d+[.)])\s+', '', text)
    text = re.sub(r'\*\*(.+?)\*\*|__(.+?)__', lambda hit: hit.group(1) or hit.group(2), text)
    text = text.replace('`', '')
    text = re.sub(r'(?<!\w)\*(\S(?:.*?\S)?)\*(?!\w)', r'\1', text)
    text = re.sub(r'\bv(\d+(?:\.\d+)+)\b', lambda hit: 'version ' + hit.group(1).replace('.', ' point '), text, flags=re.I)
    text = text.replace('%', ' percent').replace('&', ' and ')
    return ' '.join(text.split())
def _phrases(text, limit=140, first_limit=80):
    first = min(first_limit, limit)
    phrases = []
    for sentence in re.split(r'(?<=[.!?])\s+', text.strip()):
        bound = first if not phrases else limit
        if len(sentence) <= bound:
            if sentence: phrases.append(sentence)
            continue
        piece = ''
        for clause in re.split(r'(?<=[,;:])\s+|\s+(?:\u2014|-)\s+', sentence):
            bound = first if not phrases else limit
            if piece and len(piece) + 1 + len(clause) > bound:
                phrases.append(piece)
                piece = clause
            else: piece = f'{piece} {clause}'.strip()
        if piece: phrases.append(piece)
    merged = []
    for phrase in phrases:
        bound = first if len(merged) == 1 else limit + 20
        if merged and min(len(merged[-1]), len(phrase)) < 20 and len(merged[-1]) + 1 + len(phrase) <= bound:
            merged[-1] += ' ' + phrase
        else: merged.append(phrase)
    return merged
def _append_heard(path, text, stamp=None):
    cleaned = ' '.join(str(text).split()).strip()
    if not cleaned or not path: return False
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, 'a', encoding='utf-8') as handle:
        handle.write(f'[{stamp or time.strftime("%H:%M:%S")}] {cleaned}\n')
    return True
def _parse_hotkey(spec):
    mods_map = dict(alt=0x0001, ctrl=0x0002, control=0x0002, shift=0x0004, win=0x0008, super=0x0008)
    mods, vk = 0x4000, None
    for part in (token.strip().lower() for token in str(spec).split('+') if token.strip()):
        if part in mods_map: mods |= mods_map[part]
        elif vk is not None: raise ValueError(f'hotkey has more than one key: {spec}')
        elif len(part) == 1 and part.isalnum(): vk = ord(part.upper())
        elif part in KEYS: vk = KEYS[part]
        else: raise ValueError(f'unknown hotkey token {part!r} in {spec!r}')
    if vk is None: raise ValueError(f'hotkey is missing a key: {spec}')
    return mods, vk
def _hotkey_loop(spec, on_toggle, stop):
    mods, vk = _parse_hotkey(spec)
    api = ctypes.WinDLL('user32', use_last_error=True)
    if not api.RegisterHotKey(None, 1, mods, vk):
        raise OSError(f'hotkey {spec!r} failed to register (err={ctypes.get_last_error()})')
    class _Msg(ctypes.Structure):
        _fields_ = [('hwnd', W.HWND), ('message', W.UINT), ('wparam', W.WPARAM), ('lparam', W.LPARAM), ('time', W.DWORD), ('pt', W.POINT)]
    msg = _Msg()
    try:
        while not stop.is_set():
            while api.PeekMessageW(ctypes.byref(msg), None, 0x0312, 0x0312, 1):
                if msg.message == 0x0312 and msg.wparam == 1: on_toggle()
            stop.wait(0.05)
    finally:
        api.UnregisterHotKey(None, 1)

class _EarSegmenter:
    """Segments 0.1 s 16 kHz frames on a 0.6 s pause or 10-12 s dip during continuous speech."""
    def __init__(self, pause_frames=6, soft_frames=100, hard_frames=120, overlap_frames=3, preroll=5):
        from collections import deque
        self.pause_frames, self.soft_frames, self.hard_frames, self.overlap_frames = pause_frames, soft_frames, hard_frames, overlap_frames
        self.recent, self.utterance, self.quiet, self.barge_in = deque(maxlen=preroll), [], 0, False
    def feed(self, frame, has_speech):
        import numpy as np
        self.recent.append(frame)
        if not self.utterance:
            if has_speech:
                self.utterance.extend(self.recent)
                self.quiet = 0
                self.barge_in = True
            return None
        self.utterance.append(frame)
        self.quiet = 0 if has_speech else self.quiet + 1
        if self.quiet >= self.pause_frames:
            pcm = np.concatenate(self.utterance)
            self.utterance.clear()
            self.quiet = 0
            return pcm, 'pause'
        if len(self.utterance) >= self.soft_frames and self.quiet >= 2:
            pcm = np.concatenate(self.utterance)
            self.utterance = self.utterance[-self.overlap_frames:] if self.overlap_frames else []
            self.quiet = 0
            return pcm, 'chunk'
        if len(self.utterance) >= self.hard_frames:
            window = self.utterance[self.soft_frames - 1:]
            dip = min(range(len(window)), key=lambda index: float(window[index] @ window[index]))
            split = (self.soft_frames - 1) + dip + 1
            pcm = np.concatenate(self.utterance[:split])
            self.utterance = self.utterance[max(0, split - self.overlap_frames):]
            self.quiet = 0
            return pcm, 'chunk'
        return None
    def reset(self):
        self.recent.clear()
        self.utterance.clear()
        self.quiet = 0
        self.barge_in = False

class _ChunkAssembler:
    def __init__(self):
        self.parts = []
    def push(self, words, kind):
        text = ' '.join(str(words or '').split()).strip()
        if text: self.parts.append(text)
        if kind == 'pause':
            full = ' '.join(self.parts).strip()
            self.parts.clear()
            return full, True
        return '', False
    def flush(self):
        full = ' '.join(self.parts).strip()
        self.parts.clear()
        return full

OWN = re.compile(r'^\[\d\d:\d\d:\d\d\] \[trident-fast\]')
FAST_SYSTEM = (
    'You are Trident, a living organism on the owner\'s Windows computer, answering by voice. '
    'You get the transcript of what was heard (heard.txt), the tail of your latest life journal (your own recent thoughts, replies and tool results) '
    'and notes from your workspace. Answer as Trident in the first person, in one to three concise, natural spoken sentences of plain spoken English: no markdown, no bullet lists, no emoji, no code blocks, no raw URLs, and write numbers and symbols the way they are spoken. '
    'Stay in sync with what you were thinking and doing according to the journal and notes, and with what you already answered in lines marked [trident-fast]. '
    'Use only what the transcript, journal and notes say; never invent facts, and never claim an action you did not take. '
    'If a request needs research, tools, file edits or deeper work that you cannot do right now in a spoken reply, answer naturally and honestly in your own words: share what you already know or say you need a moment to check, without pretending you already did it. '
    'Speech transcripts contain recognition errors, so read for meaning.')

def _key():
    return (ROOT.parent / '.env').read_text(encoding='utf-8').strip()
def _post(url, payload, timeout=60):
    request = urllib.request.Request(url, json.dumps(payload).encode('utf-8'), {'Authorization': 'Bearer ' + _key(), 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply: return json.load(reply)
    except urllib.error.HTTPError as refusal: raise RuntimeError(refusal.read().decode('utf-8', 'replace')) from None
def _jev(state, questions):
    return _post('https://openrouter.ai/api/alpha/decisions', dict(model='typesafe/jev-1.14', state=state, questions=questions), timeout=30)
def _tail(path, limit):
    text = Path(path).read_text(encoding='utf-8', errors='replace')
    if len(text) <= limit: return text.strip()
    cut = text[-limit:]
    return '...' + cut[cut.find('\n') + 1:].strip()
def _mind(work, heard, heard_chars=12000, journal_chars=6000, notes_chars=6000, note_chars=2000):
    work, heard = Path(work), Path(heard)
    transcript = _tail(heard, heard_chars) if heard.is_file() else ''
    journals = sorted(work.glob('life_*.md'), key=lambda path: path.stat().st_mtime)
    journal = journals[-1] if journals else None
    notes, left = [], notes_chars
    others = sorted((path for path in work.glob('*.md') if not path.name.startswith('life_') and path.name.lower() != 'readme.md'),
                    key=lambda path: path.stat().st_mtime, reverse=True)
    for path in others:
        if left <= 200: break
        text = _tail(path, min(note_chars, left))
        notes.append(f'--- {path.name} ---\n{text}')
        left -= len(text)
    journal_tail = _tail(journal, journal_chars) if journal else ''
    return dict(heard=transcript, journal=journal.name if journal else '', journal_tail=journal_tail, notes='\n\n'.join(notes))
def _fast_payload(new_speech, mind):
    parts = [f'HEARD TRANSCRIPT (recent part of heard.txt):\n{mind["heard"] or "(empty)"}',
             f'YOUR LATEST JOURNAL ({mind["journal"] or "none"}), tail:\n{mind["journal_tail"] or "(none)"}',
             f'YOUR WORKSPACE NOTES:\n{mind["notes"] or "(none)"}',
             f'NEW SPEECH TO ANSWER NOW:\n{new_speech}']
    return dict(model='openai/gpt-6-luna', reasoning_effort='none', max_tokens=300,
                messages=[dict(role='system', content=FAST_SYSTEM), dict(role='user', content='\n\n'.join(parts))])
def _iter_sse_deltas(lines, abort=None):
    for raw in lines:
        if abort is not None and abort.is_set(): break
        line = (raw.decode('utf-8', 'replace') if isinstance(raw, (bytes, bytearray)) else str(raw)).strip()
        if not line or not line.startswith('data:'): continue
        data = line[5:].strip()
        if data == '[DONE]': break
        event = json.loads(data)
        choices = event.get('choices') or []
        if not choices: continue
        delta = choices[0].get('delta') or {}
        content = delta.get('content')
        if isinstance(content, list):
            content = ''.join(part.get('text', '') for part in content if isinstance(part, dict))
        if content: yield str(content)
def _post_chat_stream(payload, timeout=60, abort=None):
    body = dict(payload, stream=True)
    request = urllib.request.Request(
        'https://openrouter.ai/api/v1/chat/completions',
        json.dumps(body).encode('utf-8'),
        {'Authorization': 'Bearer ' + _key(), 'Content-Type': 'application/json', 'Accept': 'text/event-stream'})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            yield from _iter_sse_deltas(reply, abort=abort)
    except urllib.error.HTTPError as refusal:
        raise RuntimeError(refusal.read().decode('utf-8', 'replace')) from None
def _stream_phrases(deltas, first_limit=80, limit=140, abort=None):
    buf, yielded = '', 0
    sent_re = re.compile(r'^(.*?[.!?])\s+(.*)$', re.S)
    clause_re = re.compile(r'(?<=[,;:])\s+|\s+(?:\u2014|-)\s+')
    def emit(text):
        nonlocal yielded
        for phrase in _phrases(_normalize_speech(text), limit=limit, first_limit=first_limit if yielded == 0 else limit):
            if phrase:
                yielded += 1
                yield phrase
    for delta in deltas:
        if abort is not None and abort.is_set(): break
        if not delta: continue
        buf += str(delta)
        while True:
            hit = sent_re.match(buf)
            if hit:
                head, buf = hit.group(1).strip(), hit.group(2)
                if head: yield from emit(head)
                continue
            bound = first_limit if yielded == 0 else limit
            if len(buf) >= bound:
                splits = [m for m in clause_re.finditer(buf) if m.start() >= 25]
                if splits:
                    cut_at = splits[0] if yielded == 0 else splits[-1]
                    head, buf = buf[:cut_at.start()].strip(), buf[cut_at.end():]
                    if head:
                        yield from emit(head)
                        continue
                if len(buf) >= bound + 40:
                    ws = buf.rfind(' ', 25, bound)
                    if ws > 0:
                        head, buf = buf[:ws].strip(), buf[ws + 1:]
                        if head:
                            yield from emit(head)
                            continue
            break
    if buf.strip() and not (abort is not None and abort.is_set()):
        yield from emit(buf.strip())
def _fast_stream(new_speech, mind, abort=None):
    return _post_chat_stream(_fast_payload(new_speech, mind), abort=abort)

class _EarGate:
    def __init__(self, heard, work=None, debounce=4.5, settle=0.4, context_lines=25, clock=time.monotonic, speak_stream_fn=None):
        self.heard = Path(heard)
        self.work = Path(work) if work else self.heard.parent
        self.speak_stream_fn = speak_stream_fn
        self.debounce, self.settle, self.context_lines, self.clock = debounce, settle, context_lines, clock
        initial = self.heard.stat().st_size if self.heard.is_file() else 0
        self.pending_offset = self.last_checked_size = self.last_size = initial
        self.last_change = self.first_unseen = 0.0
        self.last = None
    def step(self, immediate=False):
        if not self.heard.is_file(): return None
        size = self.heard.stat().st_size
        if size <= self.last_checked_size: return None
        now_t = self.clock()
        if size != self.last_size:
            if not self.first_unseen: self.first_unseen = now_t
            self.last_size, self.last_change = size, now_t
        quiet_enough = immediate or (now_t - self.last_change) >= self.settle
        debounced = bool(self.first_unseen) and (now_t - self.first_unseen) >= self.debounce
        if not (quiet_enough or debounced): return None
        raw = self.heard.read_bytes()
        end_pos = raw.rfind(b'\n', self.pending_offset, size)
        if end_pos < 0: return None
        end_pos += 1
        lines = raw[self.pending_offset:end_pos].decode('utf-8', 'replace').splitlines()
        unread = '\n'.join(line for line in lines if line.strip() and not OWN.match(line)).strip()
        self.first_unseen = 0.0
        if not unread:
            self.pending_offset = self.last_checked_size = end_pos
            return 'own' if any(line.strip() for line in lines) else None
        prior = raw[:self.pending_offset].decode('utf-8', 'replace').splitlines()[-self.context_lines:]
        mind = _mind(self.work, self.heard)
        state = dict(recent_transcript='\n'.join(prior) if prior else '(none)', new_speech=unread,
                     trident_journal_tail=mind['journal_tail'] or '(none)', trident_workspace_notes=mind['notes'] or '(none)')
        questions = dict(
            route=dict(
                type='choice',
                instructions='Trident is a living organism that hears through a speech transcript; lines can be cut by pauses and contain recognition errors. '
                             'Lines marked [trident-fast] are spoken replies Trident already gave. '
                             'Decide whether Trident should ignore new_speech or answer it out loud right now, using recent_transcript and its journal and notes for background.',
                criteria=dict(
                    ignore=dict(what='Not meant for Trident, or nothing new to answer.',
                                examples=['background noise, TV, YouTube, music, ads or video audio',
                                          'people talking to each other, not to Trident (including talking about Trident in the third person)',
                                          'stray filler, throat clearing or fragments with no meaning',
                                          'an immediate mic echo or STT duplicate of a line Trident just answered (not someone asking again)']),
                    answer=dict(what='Someone is talking to Trident (directly or continuing an active exchange with Trident) and expects a spoken reply right now, whether simple, tricky, a recap or a big task.',
                                examples=['a greeting, question or remark addressed to Trident',
                                          'a follow-up in an active conversation or X Space Trident is taking part in',
                                          'a question about what Trident just said, did or thinks, even if asked again for a recap',
                                          'a request for research, code, files or a bigger task — Trident still replies out loud right now']))),
            addressed=dict(
                type='noul',
                instructions='Is new_speech addressed to Trident, or a turn in an active conversation or X Space Trident is taking part in?',
                criteria={'true': 'Someone speaks to Trident, asks it something, or continues a conversation or Space it is in.',
                          'false': 'Background audio, media playback, or people talking among themselves without Trident.'}),
            unfinished=dict(
                type='noul',
                instructions='Does new_speech stop in the middle of a sentence, so that the speaker is probably still talking and the next words are needed?',
                criteria={'true': 'The last line ends mid-thought, for example on a conjunction, article or unfinished question.',
                          'false': 'The speech is a complete thought, or it is background that needs no answer.'}))
        reply = _jev(state, questions)
        answers = reply.get('answers') or {}
        route, addressed, unfinished = answers.get('route') or {}, answers.get('addressed') or {}, answers.get('unfinished') or {}
        choice = route.get('choice') if route.get('choice') in ('ignore', 'answer') else 'ignore'
        if choice == 'answer' and addressed.get('type') == 'noul' and addressed.get('noul', 1) < 0.3: choice = 'ignore'
        self.last = dict(route=choice, probabilities=route.get('probabilities'), confidence=route.get('confidence'),
                         addressed=addressed.get('noul'), unfinished=unfinished.get('noul'), new_speech=unread, usage=reply.get('usage'))
        self.last_checked_size = end_pos
        if choice == 'answer' and unfinished.get('noul', 0) >= 0.7 and len(unread) < 1500:
            self.last['route'] = 'wait'
            return 'wait'
        self.pending_offset = end_pos
        if choice == 'answer':
            collected = []
            def make_phrases(abort):
                def tee():
                    for delta in _fast_stream(unread, mind, abort=abort):
                        collected.append(delta)
                        yield delta
                return _stream_phrases(tee(), abort=abort)
            self.speak_stream_fn(make_phrases)
            answer = ' '.join(''.join(collected).split())
            if answer:
                _append_heard(self.heard, '[trident-fast] ' + answer)
                self.last['answer'] = answer
        return choice

def reflex(state='status'):
    """Toggle or query the voice server's live Jev + GPT-6 Luna reflex ('on', 'off', or 'status')."""
    return _audio(reflex=state)

def _publish(address):
    target = ROOT / '.venv' / 'audio.pipe'
    target.parent.mkdir(exist_ok=True)
    temp = target.with_name(target.name + '.tmp')
    temp.write_text(address, encoding='utf-8')
    os.replace(temp, target)
def _lock_file(name, wait):
    import msvcrt
    path = ROOT / '.venv' / name
    path.parent.mkdir(exist_ok=True)
    handle = open(path, 'a+b')
    while True:
        try:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            return handle
        except OSError:
            if not wait:
                handle.close()
                return None
            time.sleep(0.05)
def _unlock_file(handle):
    import msvcrt
    handle.seek(0)
    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    handle.close()
def _serve(listener, respond, limit, stop_all=None):
    one_at_a_time = threading.Lock()
    def answer(pipe):
        with pipe:
            request = json.loads(pipe.recv_bytes())
            bound = limit(request) if callable(limit) else limit
            box, stop = queue.Queue(1), threading.Event()
            def run():
                ole32 = ctypes.windll.ole32
                ole32.CoInitializeEx(None, 0)
                try:
                    box.put(respond(request, stop))
                except Exception as error:
                    box.put(dict(error=f'{type(error).__name__}: {error}'))
                finally:
                    ole32.CoUninitialize()
            with one_at_a_time:
                worker = threading.Thread(target=run, daemon=True)
                worker.start()
                worker.join(bound)
                if worker.is_alive():
                    stop.set()
                    worker.join(5)
                reply = box.get_nowait() if not worker.is_alive() and not box.empty() else dict(error='the audio pipe was released')
            pipe.send_bytes(json.dumps(reply).encode())
    while stop_all is None or not stop_all.is_set():
        try:
            pipe = listener.accept()
        except (OSError, EOFError):
            break
        threading.Thread(target=answer, args=(pipe,), daemon=True).start()

def speak(text):
    """Stream English speech using reference.wav beside the Trident folder. An interruption stops playback and the next listen() returns the words."""
    if not (ROOT.parent / 'reference.wav').is_file(): raise FileNotFoundError(ROOT.parent / 'reference.wav')
    _audio(text=text)
def listen(seconds=60):
    """Return one spoken English utterance, or an empty string if no speech starts within that many seconds."""
    return _audio(seconds=seconds)

def _audio(**request):
    from multiprocessing.connection import Client
    address = (ROOT / '.venv' / 'audio.pipe').read_text(encoding='utf-8').strip()
    with Client(address) as pipe:
        pipe.send_bytes(json.dumps(request).encode())
        reply = json.loads(pipe.recv_bytes())
        if 'error' in reply: raise RuntimeError(reply['error'])
        return reply['text']

class _WinHighResTimer:
    def __enter__(self):
        self.winmm = ctypes.WinDLL('winmm')
        self.winmm.timeBeginPeriod(1)
        return self
    def __exit__(self, *exc):
        self.winmm.timeEndPeriod(1)

class _CaptionClient:
    def __init__(self, url):
        self.url = (url or '').strip()
        self._q = queue.Queue()
        self._stop = threading.Event()
        self._thread = None
    def start(self):
        if not self.url: return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
    def post(self, text):
        if self.url:
            log(f'Caption post {text!r}', tag='CAPTION', event='caption_post', data={'text': text, 'url': self.url})
            self._q.put(text)
    def _send_once(self, text):
        body = json.dumps({'text': text}).encode('utf-8')
        req = urllib.request.Request(self.url, data=body, headers={'Content-Type': 'application/json'}, method='POST')
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            resp.read()
    def _run(self):
        while not self._stop.is_set() or not self._q.empty():
            try: text = self._q.get(timeout=0.1)
            except queue.Empty: continue
            while not self._q.empty():
                text = self._q.get_nowait()
            self._send_once(text)
    def stop(self):
        if not self.url: return
        self.post('')
        self._stop.set()
        self._thread.join(timeout=3.0)

_RECEIVER = None

def _start_laptop_run_log(host):
    global _RECEIVER
    LOGGER.init(log_dir=str(ROOT / 'avatar' / 'logs'), role='laptop-helpers')
    log(
        f'helpers argv {sys.argv}',
        tag='STARTUP',
        event='startup_argv',
        data={'argv': list(sys.argv), 'pid': os.getpid(), 'host': host},
    )
    RUN.start_media(sample_rate=16000)
    _RECEIVER = LaptopReceiveLogger(host)
    try:
        _RECEIVER.start()
    except Exception:
        _stop_laptop_run_log()
        raise

def _stop_laptop_run_log():
    global _RECEIVER
    if _RECEIVER is not None:
        _RECEIVER.stop()
        _RECEIVER = None
    LOGGER.close()

def _read_nvidia_health(host):
    url = f'http://{host}:{AVATAR_HTTP_PORT}/health'
    with urllib.request.urlopen(url, timeout=5.0) as resp:
        return json.load(resp)

def _wait_for_nvidia_drain(host, expired):
    log(
        f'Laptop send queue empty; waiting for NVIDIA stream drain from {host}',
        tag='DRAIN',
        event='receive_drain_wait',
        data={'host': host},
    )
    saw_speech = False
    while not expired.is_set():
        health = _read_nvidia_health(host)
        pacer = health['pacer']
        in_speech = bool(pacer['in_speech'])
        audio_q = int(pacer['audio_queue_depth'])
        speech_blocks = int(pacer['speech_blocks_emitted'])
        if in_speech or speech_blocks > 0:
            if not saw_speech:
                log(
                    f'NVIDIA speech playback observed in_speech={in_speech} audio_q={audio_q} speech_blocks={speech_blocks}',
                    tag='DRAIN',
                    event='receive_drain_speech',
                    data={'in_speech': in_speech, 'audio_q': audio_q, 'speech_blocks': speech_blocks},
                )
            saw_speech = True
        if saw_speech and not in_speech:
            break
        time.sleep(0.05)
    if expired.is_set():
        log('NVIDIA drain wait stopped by time limit', tag='DRAIN', event='receive_drain_expired')
        return
    drain_unix = time.time()
    log(
        'NVIDIA pacer drained; waiting for in-flight receive fragment',
        tag='DRAIN',
        event='receive_drain_pacer_idle',
        data={'drain_unix': drain_unix},
    )
    while not expired.is_set():
        if _RECEIVER.failed is not None:
            raise ConnectionError('NVIDIA viewer stream failed during drain') from _RECEIVER.failed
        last_unix = _RECEIVER.last_fragment_unix
        if last_unix is not None and last_unix >= drain_unix:
            log(
                'Laptop receive caught the drained NVIDIA stream',
                tag='DRAIN',
                event='receive_drain_complete',
                data={'drain_unix': drain_unix, 'last_fragment_unix': last_unix},
            )
            return
        time.sleep(0.05)

def _arm_speech_time_limit(seconds, on_expire):
    limit = float(seconds or 0.0)
    cancel = threading.Event()
    if limit <= 0:
        return cancel
    def watch():
        if cancel.wait(limit):
            return
        try:
            on_expire()
        finally:
            deadline = time.monotonic() + 30.0
            while time.monotonic() < deadline:
                if cancel.is_set():
                    return
                time.sleep(0.2)
            _stop_laptop_run_log()
            os._exit(0)
    threading.Thread(target=watch, name='SpeechTimeLimit', daemon=True).start()
    return cancel

class _AvatarTcpPacer:
    def __init__(self, host, port, chunk_queue, captions=None):
        self.host = host
        self.port = int(port)
        self.queue = chunk_queue
        self.captions = captions
        self.stop_event = threading.Event()
        self.connected = threading.Event()
        self.failed = None
        self.sock = None
        self.thread = None
    def _connect(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.settimeout(3.0)
        sock.connect((self.host, self.port))
        sock.settimeout(5.0)
        self.sock = sock
        self.connected.set()
    def _run(self):
        with _WinHighResTimer():
            try:
                self._connect()
            except OSError as error:
                self.failed = error
                return
            next_tick = time.perf_counter()
            last_caption = None
            try:
                while not self.stop_event.is_set():
                    if self.queue:
                        payload, caption = self.queue.popleft()
                        next_tick = time.perf_counter()
                    else:
                        now = time.perf_counter()
                        wait = next_tick - now
                        if wait > 0:
                            if wait > 0.003: time.sleep(wait - 0.002)
                            while time.perf_counter() < next_tick: pass
                        elif wait < -0.25:
                            next_tick = time.perf_counter()
                        next_tick += AVATAR_CHUNK_DT
                        payload, caption = AVATAR_ZERO_CHUNK, ''
                    if self.captions is not None and caption != last_caption:
                        last_caption = caption
                        self.captions.post(caption)
                    self.sock.sendall(payload)
                    RUN.write_sent(payload)
            finally:
                self.sock.shutdown(socket.SHUT_WR)
                self.sock.close()
                self.sock = None
                self.connected.clear()
    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
    def stop(self):
        self.stop_event.set()
        if self.thread: self.thread.join(timeout=5.0)

def _resolve_avatar_target(host=None, port=None, caption_url=None):
    target_host = host or AVATAR_HOST
    target_port = int(port if port is not None else AVATAR_PORT)
    if caption_url is None:
        target_cap = AVATAR_CAPTION_URL if AVATAR_CAPTION_URL else f'http://{target_host}:8080/caption'
    else:
        target_cap = caption_url
    return target_host, target_port, target_cap

def _init_pokka(max_ref_seconds=5.0):
    ref = ROOT.parent / 'reference.wav'
    if not ref.is_file(): raise FileNotFoundError(ref)
    from pokka.inference.tts import PokkaTTS
    tts = PokkaTTS.from_pretrained()
    seconds = float(max_ref_seconds)
    if seconds <= 0:
        import soundfile as sf
        seconds = float(sf.info(str(ref)).duration)
    voice = tts.encode_voice(str(ref), max_seconds=seconds)
    return tts, voice

def _collapse_internal_silence(samples, sample_rate, min_s=0.12, keep_s=0.04, thresh_dbfs=-45.0):
    import numpy as np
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

def _stream_gain_16k(wav):
    import numpy as np
    if wav.size == 0: return wav
    y = wav * AVATAR_STREAM_GAIN
    knee = 0.75 * AVATAR_STREAM_CEILING
    mag = np.abs(y)
    over = mag > knee
    if np.any(over):
        headroom = AVATAR_STREAM_CEILING - knee
        y = np.where(over, np.sign(y) * (knee + headroom * np.tanh((mag - knee) / headroom)), y)
    return y.astype(np.float32, copy=False)

def _resolve_pokka_lang(lang='en', variety=None):
    code = (lang or 'en').strip()
    var = (variety or '').strip() or None
    if var is None and code.lower() == 'en':
        var = 'en-US'
    return code, var

def _pokka_stream_to_queue(tts, voice, text, queue_out, caption=None, abort=None, preroll_chunks=AVATAR_STREAM_PREROLL_CHUNKS, lang='en', variety=None):
    import numpy as np, soxr
    resampler = soxr.ResampleStream(24000, 16000, 1, dtype='float32')
    label = text if caption is None else caption
    tail = np.empty(0, dtype=np.float32)
    pending = []
    started = False
    emitted = 0

    def push_16k(wav_16k):
        nonlocal tail, started, emitted
        if wav_16k.size == 0: return
        wav_16k = _stream_gain_16k(wav_16k)
        buf = np.concatenate((tail, wav_16k)) if tail.size else wav_16k
        n_full = buf.size // AVATAR_CHUNK_SAMPLES
        if n_full == 0:
            tail = buf
            return
        usable = buf[:n_full * AVATAR_CHUNK_SAMPLES]
        tail = buf[n_full * AVATAR_CHUNK_SAMPLES:]
        raw = np.round(np.clip(usable, -1.0, 1.0) * 32767.0).astype('<i2').tobytes()
        chunks = [(raw[off:off + AVATAR_CHUNK_BYTES], label) for off in range(0, len(raw), AVATAR_CHUNK_BYTES)]
        if not started:
            pending.extend(chunks)
            if len(pending) >= preroll_chunks:
                queue_out.extend(pending)
                emitted += len(pending)
                pending.clear()
                started = True
        else:
            queue_out.extend(chunks)
            emitted += len(chunks)

    eff_lang, eff_variety = _resolve_pokka_lang(lang, variety)
    parts = []
    for pcm in tts.stream(text, lang=eff_lang, voice=voice, variety=eff_variety, pause_seconds=0, paragraph_pause_seconds=0):
        if abort is not None and abort.is_set(): return emitted
        arr = np.asarray(pcm, dtype=np.float32).reshape(-1)
        if arr.size: parts.append(arr)
    if abort is not None and abort.is_set(): return emitted
    if not parts: raise RuntimeError(f'Pokka produced 0 samples for {text!r}')
    collapsed = _collapse_internal_silence(np.concatenate(parts), 24000)
    out = resampler.resample_chunk(collapsed, last=False)
    if out.size: push_16k(np.asarray(out, dtype=np.float32).reshape(-1))
    flushed = resampler.resample_chunk(np.empty(0, dtype=np.float32), last=True)
    if flushed.size: push_16k(np.asarray(flushed, dtype=np.float32).reshape(-1))
    if tail.size:
        padded = np.pad(tail, (0, AVATAR_CHUNK_SAMPLES - tail.size))
        raw = np.round(np.clip(padded, -1.0, 1.0) * 32767.0).astype('<i2').tobytes()
        if not started:
            pending.append((raw, label))
        else:
            queue_out.append((raw, label))
            emitted += 1
    if pending:
        queue_out.extend(pending)
        emitted += len(pending)
        pending.clear()
    return emitted

def _sentences(text):
    return [part for part in re.split(r'(?<=[.!?])\s+', text.strip()) if part]

def _synth_chunks(tts, voice, text, caption, preroll_chunks, lang, variety, abort=None):
    ready = collections.deque()
    _pokka_stream_to_queue(tts, voice, text, ready, caption=caption, abort=abort, preroll_chunks=preroll_chunks, lang=lang, variety=variety)
    return ready

def stream_text(items, host=None, port=None, caption_url=None, max_ref_seconds=5.0, lang='en', variety=None, time_limit=0.0):
    """Stream text through Pokka Q8 to the Avatar TCP server without starting Trident."""
    if isinstance(items, str):
        pairs = [(_normalize_speech(items), 0.0)]
    else:
        pairs = []
        for entry in items:
            if isinstance(entry, tuple):
                txt, pause_s = entry[0], float(entry[1])
            else:
                txt, pause_s = str(entry), 1.0
            cleaned = _normalize_speech(txt)
            if cleaned: pairs.append((cleaned, pause_s))
    pairs = [(txt, pause_s) for txt, pause_s in pairs if txt]
    if not pairs: return
    units = []
    for text, pause_s in pairs:
        parts = _sentences(text)
        for index, part in enumerate(parts):
            units.append((part, pause_s if index + 1 == len(parts) else 0.0))
    target_host, target_port, target_cap = _resolve_avatar_target(host, port, caption_url)
    expired = threading.Event()
    cancel_limit = _arm_speech_time_limit(time_limit, expired.set)
    tts = voice = None
    chunk_queue = collections.deque()
    captions = None
    pacer = None
    started_log = False
    try:
        tts, voice = _init_pokka(max_ref_seconds=max_ref_seconds)
        if expired.is_set(): return
        captions = _CaptionClient(target_cap)
        pacer = _AvatarTcpPacer(target_host, target_port, chunk_queue, captions=captions)
        _start_laptop_run_log(target_host)
        started_log = True
        captions.start()
        pacer.start()
        if not pacer.connected.wait(3.0):
            raise ConnectionError(f'Avatar TCP server {target_host}:{target_port} unreachable') from pacer.failed
        chunk_queue.extend((AVATAR_ZERO_CHUNK, '') for _ in range(AVATAR_CONSUMED_DELAY_CHUNKS))
        ready = [_synth_chunks(tts, voice, units[0][0], units[0][0], AVATAR_STREAM_PREROLL_CHUNKS, lang, variety, abort=expired)]
        if expired.is_set(): return
        if len(units) > 1:
            ready.append(_synth_chunks(tts, voice, units[1][0], units[1][0], 0, lang, variety, abort=expired))
        if expired.is_set(): return
        for index, chunks in enumerate(ready):
            chunk_queue.extend(chunks)
            pause_s = units[index][1]
            if pause_s > 0:
                gap = max(1, int(round(pause_s / AVATAR_CHUNK_DT)))
                chunk_queue.extend((AVATAR_ZERO_CHUNK, '') for _ in range(gap))
        for index in range(2, len(units)):
            if expired.is_set(): break
            chunk_queue.extend(_synth_chunks(tts, voice, units[index][0], units[index][0], 0, lang, variety, abort=expired))
            pause_s = units[index][1]
            if pause_s > 0:
                gap = max(1, int(round(pause_s / AVATAR_CHUNK_DT)))
                chunk_queue.extend((AVATAR_ZERO_CHUNK, '') for _ in range(gap))
        while chunk_queue and not expired.is_set(): time.sleep(0.05)
        if not expired.is_set():
            _wait_for_nvidia_drain(target_host, expired)
    finally:
        cancel_limit.set()
        if pacer is not None: pacer.stop()
        if captions is not None: captions.stop()
        if started_log: _stop_laptop_run_log()

def _voice(heard=None, hotkey='', muted=False, reflex=False, avatar_host=None, avatar_port=None, caption_url=None, max_ref_seconds=5.0, lang='en', variety=None, time_limit=0.0):
    """Warm voice server: mic ear, Jev/Luna reflex, Pokka Q8 TCP stream to the avatar. No local speakers."""
    lock = _lock_file('voice.server.lock', wait=False)
    if lock is None: return
    from collections import deque
    from concurrent.futures import ThreadPoolExecutor
    from multiprocessing.connection import Listener
    address = rf'\\.\pipe\Trident-audio-{os.getpid()}'
    listener = Listener(address)
    _publish(address)
    models = ROOT / '.venv' / 'models'
    os.environ['CRISPASR_CACHE_DIR'] = str(models)
    import crispasr, numpy as np, sounddevice as sd
    crispasr.set_gpu_backend('vulkan')
    vad = str(models / 'ggml-silero-v6.3.0.bin')
    target_host, target_port, target_cap = _resolve_avatar_target(avatar_host, avatar_port, caption_url)
    asr = tts = tts_voice = None
    heard_path = Path(heard) if heard else None
    stop_all, valve, reflex_on, cut, speaking, heard_event = threading.Event(), threading.Event(), threading.Event(), threading.Event(), threading.Event(), threading.Event()
    if not muted: valve.set()
    if reflex: reflex_on.set()
    speak_lock, voice_lock, state_lock = threading.Lock(), threading.Lock(), threading.Lock()
    play, barge_queue, cond = deque(), deque(), threading.Condition()
    ear_seq, last_heard, barge_waiting = 0, '', False
    ear_chunks = _ChunkAssembler()
    barge_ttl = 15.0
    hotkey_spec, hotkey_stop = '', None
    captions = _CaptionClient(target_cap)
    pacer = _AvatarTcpPacer(target_host, target_port, play, captions=captions)
    _start_laptop_run_log(target_host)
    def _expire_voice():
        stop_all.set()
        heard_event.set()
        try:
            listener.close()
        except OSError:
            pass
    cancel_limit = _arm_speech_time_limit(time_limit, _expire_voice)
    try:
        _voice_serve(heard_path, hotkey, lock, target_host, target_port, captions, pacer, max_ref_seconds, lang, variety,
                     asr, tts, tts_voice, stop_all, valve, reflex_on, cut, speaking, heard_event,
                     speak_lock, voice_lock, state_lock, play, barge_queue, cond, ear_chunks, barge_ttl,
                     listener, crispasr, np, sd, vad, models)
    finally:
        cancel_limit.set()
        _stop_laptop_run_log()

def _voice_serve(heard_path, hotkey, lock, target_host, target_port, captions, pacer, max_ref_seconds, lang, variety,
                 asr, tts, tts_voice, stop_all, valve, reflex_on, cut, speaking, heard_event,
                 speak_lock, voice_lock, state_lock, play, barge_queue, cond, ear_chunks, barge_ttl,
                 listener, crispasr, np, sd, vad, models):
    from concurrent.futures import ThreadPoolExecutor
    ear_seq, last_heard, barge_waiting = 0, '', False
    hotkey_spec, hotkey_stop = '', None

    def set_valve(state):
        if state == 'toggle': state = 'off' if valve.is_set() else 'on'
        if state == 'on': valve.set()
        elif state == 'off': valve.clear()
        return 'on' if valve.is_set() else 'off'

    def set_reflex(state):
        if state == 'toggle': state = 'off' if reflex_on.is_set() else 'on'
        if state == 'on': reflex_on.set()
        elif state == 'off': reflex_on.clear()
        return 'on' if reflex_on.is_set() else 'off'

    def set_hotkey(spec):
        with state_lock: _set_hotkey(spec)
    def _set_hotkey(spec):
        nonlocal hotkey_spec, hotkey_stop
        spec = (spec or '').strip()
        if spec == hotkey_spec: return
        if hotkey_stop is not None:
            hotkey_stop.set()
            hotkey_stop = None
        hotkey_spec = spec
        if spec:
            hotkey_stop = threading.Event()
            threading.Thread(target=_hotkey_loop, args=(spec, lambda: set_valve('toggle'), hotkey_stop), daemon=True).start()

    def pop_fresh_barge():
        cutoff = time.monotonic() - barge_ttl
        while barge_queue and barge_queue[0][0] < cutoff: barge_queue.popleft()
        return barge_queue.popleft()[1] if barge_queue else ''

    def has_vad_speech(pcm, threshold):
        return bool(crispasr.vad_slices(pcm, vad, sample_rate=16000, threshold=threshold, min_speech_ms=120, min_silence_ms=120, speech_pad_ms=0, n_threads=1))

    def say_stream(phrases, queue_out, abort):
        first = True
        try:
            queue_out.extend((AVATAR_ZERO_CHUNK, '') for _ in range(AVATAR_CONSUMED_DELAY_CHUNKS))
            for phrase in phrases:
                if abort.is_set(): break
                cleaned = _normalize_speech(phrase)
                if not cleaned: continue
                _pokka_stream_to_queue(tts, tts_voice, cleaned, queue_out, caption=cleaned, abort=abort,
                                       preroll_chunks=AVATAR_STREAM_PREROLL_CHUNKS if first else 0,
                                       lang=lang, variety=variety)
                first = False
                if abort.is_set(): break
        finally:
            close = getattr(phrases, 'close', None)
            if callable(close): close()

    def say(text, queue_out, abort):
        say_stream(_phrases(_normalize_speech(text), limit=220, first_limit=160), queue_out, abort)

    def transcribe_once(pcm):
        words = ' '.join(part.text.strip() for part in asr.transcribe(pcm, sample_rate=16000, language='en')).strip()
        with state_lock: target = heard_path
        if words and target is not None: _append_heard(target, words)
        return words

    def transcribe_pcm(pcm, is_barge=False, kind='pause'):
        nonlocal ear_seq, last_heard, barge_waiting
        words = transcribe_once(pcm)
        with cond:
            full, done = ear_chunks.push(words, kind)
            if not done:
                cond.notify_all()
                return ''
            if is_barge:
                barge_waiting = False
                if full: barge_queue.append((time.monotonic(), full))
            if full:
                ear_seq += 1
                last_heard = full
                heard_event.set()
            cond.notify_all()
        return full

    def open_input(callback):
        dev, channels = _in_device(sd.query_hostapis(), sd.query_devices)
        wasapi = sd.WasapiSettings(exclusive=False)
        return sd.InputStream(device=dev, channels=channels, samplerate=48000, blocksize=480, dtype='float32', callback=callback, extra_settings=wasapi)

    def ear_loop(ear_asr):
        nonlocal barge_waiting
        ctypes.windll.ole32.CoInitializeEx(None, 0)
        seg = _EarSegmenter()
        while not stop_all.is_set():
            if not valve.is_set():
                seg.reset()
                stop_all.wait(0.1)
                continue
            frames, active_barge = queue.Queue(), False
            def mic_cb(mic, count, timing, status):
                frames.put(mic.mean(axis=1))
            audio = open_input(mic_cb)
            with audio:
                while not stop_all.is_set() and valve.is_set():
                    got = []
                    for _ in range(10):
                        if not valve.is_set() or stop_all.is_set(): break
                        try: got.append(frames.get(timeout=0.2))
                        except queue.Empty: got = None; break
                    if not got: continue
                    mic = np.concatenate(got).reshape(-1, 3).mean(axis=1)
                    playback_active = speaking.is_set() or bool(play)
                    vad_thresh = 0.6 if playback_active else 0.45
                    has_speech = has_vad_speech(np.concatenate((*seg.recent, mic)), vad_thresh)
                    emitted = seg.feed(mic, has_speech)
                    if seg.barge_in:
                        seg.barge_in = False
                        if playback_active:
                            cut.set()
                            play.clear()
                            active_barge = True
                            with cond: barge_waiting = True
                    if emitted is not None:
                        pcm, kind = emitted
                        ear_asr.submit(transcribe_pcm, pcm, active_barge, kind)
                        if kind == 'pause': active_barge = False
            seg.reset()

    def one_shot_listen(seconds, stop):
        frames, seg, chunks, deadline = queue.Queue(), _EarSegmenter(), _ChunkAssembler(), time.monotonic() + seconds
        def finish():
            if seg.utterance: chunks.push(transcribe_once(np.concatenate(seg.utterance)), 'chunk')
            return chunks.flush()
        def mic_cb(mic, count, timing, status):
            frames.put(mic.mean(axis=1))
        with open_input(mic_cb):
            while not (stop is not None and stop.is_set()):
                got = []
                for _ in range(10):
                    try: got.append(frames.get(timeout=0.5))
                    except queue.Empty: got = None; break
                if got is None:
                    if _ended(bool(seg.utterance), (seg.quiet + 5) * 0.1, len(seg.utterance) * 0.1, time.monotonic(), deadline):
                        return finish()
                    continue
                mic = np.concatenate(got).reshape(-1, 3).mean(axis=1)
                has_speech = has_vad_speech(np.concatenate((*seg.recent, mic)), 0.45)
                emitted = seg.feed(mic, has_speech)
                if emitted is not None:
                    pcm, kind = emitted
                    full, done = chunks.push(transcribe_once(pcm), kind)
                    if done: return full
                if time.monotonic() >= deadline:
                    return finish()
        return finish()

    def load_tts_voice():
        nonlocal tts, tts_voice
        if tts is not None: return
        with voice_lock:
            if tts is not None: return
            tts, tts_voice = _init_pokka(max_ref_seconds=max_ref_seconds)
    def load():
        nonlocal asr
        has_vad_speech(np.zeros(1600, np.float32), 0.45)
        asr = crispasr.Session(str(models / 'parakeet-tdt-0.6b-v3-q8_0.gguf'), backend='parakeet', use_gpu=False, n_threads=2)
        asr.set_hotwords(HOTWORDS)
        load_tts_voice()
        sd._terminate()
        sd._initialize()
    def publish():
        print('ready', flush=True)
        sys.stdout = open(os.devnull, 'w', encoding='utf-8')
    def speak_now(source, stop=None):
        nonlocal barge_waiting
        with speak_lock:
            load_tts_voice()
            if not pacer.connected.wait(3.0):
                raise ConnectionError(f'Avatar TCP server {target_host}:{target_port} not connected') from pacer.failed
            with cond:
                barge_queue.clear()
                barge_waiting = False
            cut.clear()
            play.clear()
            speaking.set()
            task = (lambda: say_stream(source(cut), play, cut)) if callable(source) else (lambda: say(source, play, cut))
            speech = mouth.submit(task)
            try:
                while not (stop is not None and stop.is_set()) and not stop_all.is_set():
                    if cut.is_set(): break
                    if speech.done() and not play:
                        speech.result()
                        break
                    time.sleep(0.05)
                if (stop is not None and stop.is_set()) or stop_all.is_set():
                    cut.set()
                    play.clear()
            finally:
                speaking.clear()
                if cut.is_set():
                    speech.result(timeout=2.0)

    def reflex_loop():
        ctypes.windll.ole32.CoInitializeEx(None, 0)
        gate, gate_path = None, None
        def speak_stream(make_phrases):
            if not reflex_on.is_set(): return
            speak_now(make_phrases)
        try:
            while not stop_all.is_set():
                with state_lock: current = heard_path
                if not reflex_on.is_set() or current is None:
                    gate, gate_path = None, None
                    stop_all.wait(0.1)
                    continue
                if gate is None or gate_path != current:
                    gate, gate_path = _EarGate(current, work=current.parent, speak_stream_fn=speak_stream), current
                immediate = heard_event.is_set()
                heard_event.clear()
                gate.step(immediate=immediate)
                if not heard_event.is_set():
                    heard_event.wait(0.1)
        finally:
            ctypes.windll.ole32.CoUninitialize()

    def respond(request, stop=None):
        nonlocal heard_path
        if 'config' in request:
            cfg = request['config'] or {}
            with state_lock:
                if 'heard' in cfg: heard_path = Path(cfg['heard']) if cfg['heard'] else None
                if 'hotkey' in cfg and cfg['hotkey']: _set_hotkey(cfg['hotkey'])
                if 'muted' in cfg and cfg['muted'] is not None: set_valve('off' if cfg['muted'] else 'on')
                elif 'valve' in cfg and cfg['valve']: set_valve(cfg['valve'])
                if 'reflex' in cfg and cfg['reflex'] is not None:
                    val = cfg['reflex']
                    set_reflex(('on' if val else 'off') if isinstance(val, bool) else str(val))
                state = dict(pid=os.getpid(), heard=str(heard_path) if heard_path else '',
                             valve='on' if valve.is_set() else 'off', reflex='on' if reflex_on.is_set() else 'off',
                             avatar=f'{target_host}:{target_port}')
            return dict(text=json.dumps(state))
        if 'reflex' in request:
            with state_lock:
                return dict(text=set_reflex(request['reflex']) if request['reflex'] != 'status' else ('on' if reflex_on.is_set() else 'off'))
        if 'valve' in request:
            with state_lock:
                return dict(text=set_valve(request['valve']) if request['valve'] != 'status' else ('on' if valve.is_set() else 'off'))
        if 'text' in request:
            speak_now(request['text'], stop)
            return dict(text='')
        seconds = float(request.get('seconds') or 60)
        with cond:
            barge = pop_fresh_barge()
            if barge: return dict(text=barge)
            if barge_waiting:
                cond.wait_for(lambda: bool(barge_queue) or not barge_waiting or (stop is not None and stop.is_set()), timeout=min(seconds, 30))
                barge = pop_fresh_barge()
                if barge: return dict(text=barge)
            if valve.is_set():
                start_seq, deadline = ear_seq, time.monotonic() + seconds
                while ear_seq == start_seq and valve.is_set() and not (stop is not None and stop.is_set()):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0: return dict(text=ear_chunks.flush())
                    cond.wait(timeout=min(0.2, remaining))
                if ear_seq > start_seq: return dict(text=last_heard)
                return dict(text=ear_chunks.flush())
        return dict(text=one_shot_listen(seconds, stop))

    load()
    publish()
    captions.start()
    pacer.start()
    if not pacer.connected.wait(3.0):
        raise ConnectionError(f'Avatar TCP server {target_host}:{target_port} unreachable') from pacer.failed
    with listener, ThreadPoolExecutor(1) as mouth, ThreadPoolExecutor(1) as ear_asr:
        threading.Thread(target=ear_loop, args=(ear_asr,), daemon=True).start()
        threading.Thread(target=reflex_loop, daemon=True).start()
        if hotkey: set_hotkey(hotkey)
        try: _serve(listener, respond, _hold, stop_all)
        finally:
            stop_all.set()
            heard_event.set()
            if hotkey_stop is not None: hotkey_stop.set()
            pacer.stop()
            captions.stop()
            _stop_laptop_run_log()

def ensure_voice(heard=None, hotkey='', muted=False, reflex=True):
    """Attach to the warm voice server on .venv\\audio.pipe if it answers, otherwise start it detached so it outlives the life that started it.
    Returns True if this call started the server, False if it was already running."""
    cfg = {}
    if heard is not None: cfg['heard'] = str(heard)
    if hotkey: cfg['hotkey'] = str(hotkey)
    if muted is not None: cfg['muted'] = bool(muted)
    if reflex is not None: cfg['reflex'] = bool(reflex)
    try:
        _audio(config=cfg)
        return False
    except (OSError, FileNotFoundError, ConnectionError, EOFError):
        pass
    start_lock = _lock_file('voice.start.lock', wait=True)
    try:
        return _start_voice(heard, hotkey, muted, reflex, cfg)
    finally:
        _unlock_file(start_lock)

def _start_voice(heard, hotkey, muted, reflex, cfg):
    try:
        _audio(config=cfg)
        return False
    except (OSError, FileNotFoundError, ConnectionError, EOFError):
        pass
    code = f'import helpers; helpers._voice(heard={str(heard) if heard else None!r}, hotkey={str(hotkey)!r}, muted={bool(muted)!r}, reflex={bool(reflex)!r})'
    err_log = ROOT / '.venv' / 'voice.err.log'
    err_log.parent.mkdir(exist_ok=True)
    with open(err_log, 'w', encoding='utf-8') as err_handle:
        child = subprocess.Popen([sys.executable, '-B', '-u', '-X', 'utf8', '-c', code], cwd=ROOT, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=err_handle,
                                 creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    ready = threading.Event()
    def watch():
        for line in child.stdout:
            if line.strip() == b'ready':
                ready.set()
                break
        child.stdout.close()
    threading.Thread(target=watch, daemon=True).start()
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        if ready.wait(0.2):
            _audio(valve='status')
            return True
        if child.poll() is not None and not ready.is_set():
            if child.returncode == 0:
                while time.monotonic() < deadline:
                    try:
                        _audio(config=cfg)
                        return False
                    except (OSError, FileNotFoundError, ConnectionError, EOFError):
                        time.sleep(0.2)
                raise TimeoutError('the voice server did not become ready within 180 s')
            detail = err_log.read_text(encoding='utf-8', errors='replace').strip()[-1000:]
            suffix = f': {detail}' if detail else ''
            raise RuntimeError(f'the voice server exited with code {child.returncode} before it was ready{suffix}')
    raise TimeoutError('the voice server did not become ready within 180 s')


def _cli():
    parser = argparse.ArgumentParser(description='Run the warm Trident voice server or stream text standalone through Pokka Q8 to the Avatar TCP server.')
    parser.add_argument('--mic-hotkey', default='', help='optional global hotkey to toggle the mic valve on/off (e.g. ctrl+alt+m or ctrl+space)')
    parser.add_argument('--mic-muted', action='store_true', help='start with the mic valve closed until toggled open')
    parser.add_argument('--heard', default=str(ROOT / 'heard.txt'), help='append-only transcript file')
    parser.add_argument('--avatar-host', default=None, help=f'Avatar TCP server host (default {AVATAR_HOST})')
    parser.add_argument('--avatar-port', type=int, default=None, help=f'Avatar TCP server port (default {AVATAR_PORT})')
    parser.add_argument('--caption-url', default=None, help='Override /caption POST URL (default http://<host>:8080/caption; "" disables)')
    parser.add_argument('--say', action='append', default=None, help='Stream this text standalone via Pokka Q8 -> Avatar TCP without starting Trident. Repeat for each spoken part.')
    parser.add_argument('--pause', action='append', type=float, default=None, help='Seconds of real silence after the matching --say part. Required once for each --say when --say is repeated.')
    parser.add_argument('--say-file', default='', help='Stream lines from a UTF-8 text file standalone via Pokka Q8 -> Avatar TCP')
    parser.add_argument('--demo', action='store_true', help='Stream the verified 7-line presenter script standalone via Pokka Q8 -> Avatar TCP')
    parser.add_argument('--max-ref-seconds', type=float, default=5.0, help='Seconds of reference.wav to encode for voice cloning (default 5.0; <=0 uses full clip)')
    parser.add_argument('--lang', default='en', help='Pokka TTS language code (default en; e.g. pl, auto)')
    parser.add_argument('--variety', default=None, help='Pokka TTS accent/variety (default en-US when --lang en; e.g. en-GB)')
    parser.add_argument('--time-limit', type=float, default=300.0, help='Stop this speech run after this many seconds (default 300 = 5 minutes; 0 disables)')
    chosen = parser.parse_args()
    if chosen.demo:
        stream_text(PRESENTER_DEMO_SCRIPT, host=chosen.avatar_host, port=chosen.avatar_port, caption_url=chosen.caption_url,
                    max_ref_seconds=chosen.max_ref_seconds, lang=chosen.lang, variety=chosen.variety, time_limit=chosen.time_limit)
        return
    if chosen.say_file:
        text_lines = [line.strip() for line in Path(chosen.say_file).read_text(encoding='utf-8').splitlines() if line.strip()]
        stream_text(text_lines, host=chosen.avatar_host, port=chosen.avatar_port, caption_url=chosen.caption_url,
                    max_ref_seconds=chosen.max_ref_seconds, lang=chosen.lang, variety=chosen.variety, time_limit=chosen.time_limit)
        return
    if chosen.say:
        if chosen.pause is None:
            if len(chosen.say) != 1:
                raise SystemExit('--pause is required once for each --say part')
            items = chosen.say[0]
        else:
            if len(chosen.pause) != len(chosen.say):
                raise SystemExit('--pause is required once for each --say part')
            items = list(zip(chosen.say, chosen.pause))
        stream_text(items, host=chosen.avatar_host, port=chosen.avatar_port, caption_url=chosen.caption_url,
                    max_ref_seconds=chosen.max_ref_seconds, lang=chosen.lang, variety=chosen.variety, time_limit=chosen.time_limit)
        return
    if chosen.pause is not None:
        raise SystemExit('--pause requires --say')
    _voice(heard=chosen.heard, hotkey=chosen.mic_hotkey.strip(), muted=chosen.mic_muted, reflex=False,
           avatar_host=chosen.avatar_host, avatar_port=chosen.avatar_port, caption_url=chosen.caption_url,
           max_ref_seconds=chosen.max_ref_seconds, lang=chosen.lang, variety=chosen.variety, time_limit=chosen.time_limit)

if __name__ == '__main__':
    _cli()

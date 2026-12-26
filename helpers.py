"""Trident's helpers: battle-tested plumbing a turn can use without caring how it works.
For now this holds the voice stack (WASAPI, the audio pipe server, the mic valve hotkey, the always-on ear and the fast voice reflex:
Jev decides whether new heard.txt lines should be ignored or answered, and GPT-6 Luna answers aloud as Trident synced with workspace .md files).
The voice stack was moved here from main.py. The reflex lives inside the warm voice server and is off when Trident rests. main.py re-exports speak(), listen(), ensure_voice() and reflex().
Run it directly to keep a warm voice server alive on its own:
    python helpers.py [--mic-hotkey ctrl+space] [--mic-muted] [--heard <path>]
"""
import argparse, ctypes, json, os, queue, re, subprocess, sys, threading, time, urllib.error, urllib.request, wave
from ctypes import wintypes as W
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KEYS = dict(ctrl=0x11, shift=0x10, alt=0x12, win=0x5B, enter=0x0D, esc=0x1B, tab=0x09, space=0x20, backspace=0x08, delete=0x2E, insert=0x2D, home=0x24, end=0x23,
            pageup=0x21, pagedown=0x22, left=0x25, up=0x26, right=0x27, down=0x28, **{f'f{number}': 0x6F + number for number in range(1, 13)})

HOTWORDS = 'Trident, Grok, Parakeet'

def _ended(started, quiet, length, clock, deadline):
    if deadline is not None and clock >= deadline: return True
    if started: return quiet >= 0.6 or length >= 20
    return False
def _hold(request):
    if 'text' in request: return 120
    if 'valve' in request or 'config' in request or 'reflex' in request: return 10
    return min(float(request.get('seconds') or 60) + 5, 90)
def _devices(hostapis, query):
    api = next(host for host in hostapis if 'WASAPI' in host['name'])
    chosen = api['default_input_device'], api['default_output_device']
    return chosen, (query(chosen[0])['max_input_channels'], 2)
def _out_device(hostapis):
    return next(host for host in hostapis if 'WASAPI' in host['name'])['default_output_device']
def _reference():
    import numpy as np, soxr
    with wave.open(str(ROOT.parent / 'reference.wav')) as clip:
        channels, width, rate = clip.getnchannels(), clip.getsampwidth(), clip.getframerate()
        pcm = np.frombuffer(clip.readframes(clip.getnframes()), '<i2').astype(np.float32) / 32768
    if width != 2: raise ValueError(f'reference.wav must be 16-bit PCM, not {width * 8}-bit')
    pcm = pcm.reshape(-1, channels).mean(axis=1)
    if rate != 24000 and pcm.size > 1:
        pcm = soxr.resample(pcm, rate, 24000, quality='HQ')
    return np.ascontiguousarray(pcm[:240_000], dtype=np.float32)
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
    """Split spoken text into phrases: a snappy opening clause (~80 chars) for fast first audio, wider (~140 chars) after."""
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
def _hotkey_loop(spec, on_toggle, stop, u32=None):
    mods, vk = _parse_hotkey(spec)
    api = u32 or ctypes.WinDLL('user32', use_last_error=True)
    if not api.RegisterHotKey(None, 1, mods, vk):
        err = ctypes.get_last_error() if u32 is None else -1
        sys.stderr.write(f'[mic] hotkey {spec!r} failed to register (err={err})\n')
        sys.stderr.flush()
        return False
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
    return True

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
    """Joins multi-chunk utterances from _EarSegmenter until a 'pause' (or flush)."""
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
    import urllib.error, urllib.request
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
    """Fresh context for the fast brain, read anew on every call: the recent heard.txt transcript, the tail of the newest life_*.md journal,
    and other .md notes in the workspace (newest first, README.md excluded). Reads only; heard.txt is never changed here."""
    work, heard = Path(work), Path(heard)
    try: transcript = _tail(heard, heard_chars) if heard.is_file() else ''
    except OSError: transcript = ''
    journals = sorted(work.glob('life_*.md'), key=lambda path: path.stat().st_mtime)
    journal = journals[-1] if journals else None
    notes, left = [], notes_chars
    others = sorted((path for path in work.glob('*.md') if not path.name.startswith('life_') and path.name.lower() != 'readme.md'),
                    key=lambda path: path.stat().st_mtime, reverse=True)
    for path in others:
        if left <= 200: break
        try: text = _tail(path, min(note_chars, left))
        except OSError: continue
        notes.append(f'--- {path.name} ---\n{text}')
        left -= len(text)
    try: journal_tail = _tail(journal, journal_chars) if journal else ''
    except OSError: journal_tail = ''
    return dict(heard=transcript, journal=journal.name if journal else '', journal_tail=journal_tail, notes='\n\n'.join(notes))
def _fast_payload(new_speech, mind):
    parts = [f'HEARD TRANSCRIPT (recent part of heard.txt):\n{mind["heard"] or "(empty)"}',
             f'YOUR LATEST JOURNAL ({mind["journal"] or "none"}), tail:\n{mind["journal_tail"] or "(none)"}',
             f'YOUR WORKSPACE NOTES:\n{mind["notes"] or "(none)"}',
             f'NEW SPEECH TO ANSWER NOW:\n{new_speech}']
    return dict(model='openai/gpt-6-luna', reasoning_effort='none', max_tokens=300,
                messages=[dict(role='system', content=FAST_SYSTEM), dict(role='user', content='\n\n'.join(parts))])
def _fast(new_speech, mind, fast_fn=None):
    """Ask GPT-6 Luna (OpenRouter chat completions, reasoning_effort none) to answer new speech as Trident, grounded in the mind context."""
    reply = (fast_fn or _post_chat)(_fast_payload(new_speech, mind))
    content = reply['choices'][0]['message'].get('content') or ''
    if isinstance(content, list): content = ' '.join(part.get('text', '') for part in content if isinstance(part, dict))
    return ' '.join(str(content).split())
def _post_chat(payload):
    return _post('https://openrouter.ai/api/v1/chat/completions', payload)
def _iter_sse_deltas(lines, abort=None):
    """Yield text delta chunks from OpenRouter/OpenAI SSE lines until [DONE] or abort."""
    for raw in lines:
        if abort is not None and abort.is_set(): break
        line = (raw.decode('utf-8', 'replace') if isinstance(raw, (bytes, bytearray)) else str(raw)).strip()
        if not line or not line.startswith('data:'): continue
        data = line[5:].strip()
        if data == '[DONE]': break
        try: event = json.loads(data)
        except json.JSONDecodeError: continue
        choices = event.get('choices') or []
        if not choices: continue
        delta = choices[0].get('delta') or {}
        content = delta.get('content')
        if isinstance(content, list):
            content = ''.join(part.get('text', '') for part in content if isinstance(part, dict))
        if content: yield str(content)
def _post_chat_stream(payload, timeout=60, abort=None):
    import urllib.error, urllib.request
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
    """Buffer streamed text deltas and yield normalized spoken phrases at sentence or clause boundaries."""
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
def _fast_stream(new_speech, mind, stream_fn=None, abort=None):
    """Stream GPT-6 Luna text deltas via OpenRouter SSE."""
    return (stream_fn or _post_chat_stream)(_fast_payload(new_speech, mind), abort=abort)

class _EarGate:
    """Event-driven voice reflex over append-only heard.txt: zero API calls in silence.
    Jev decides whether new speech lines should be ignored or answered right now (or holds a cut-off sentence as wait).
    On answer, GPT-6 Luna replies as Trident from heard.txt plus the workspace .md mind, and appends [trident-fast] to heard.txt.
    Nothing here plays sound directly. step() returns None, 'wait', 'own', 'ignore' or 'answer'; self.last holds the details of the last decision."""
    def __init__(self, heard, work=None, decide_fn=None, fast_fn=None, log_fn=None, debounce=4.5, settle=0.4, context_lines=25, clock=time.monotonic, stream_fn=None, speak_stream_fn=None):
        self.heard = Path(heard)
        self.work = Path(work) if work else self.heard.parent
        self.decide_fn, self.fast_fn, self.log_fn = decide_fn or _jev, fast_fn, log_fn
        self.stream_fn, self.speak_stream_fn = stream_fn, speak_stream_fn
        self.debounce, self.settle, self.context_lines, self.clock = debounce, settle, context_lines, clock
        initial = self.heard.stat().st_size if self.heard.is_file() else 0
        self.pending_offset = self.last_checked_size = self.last_size = initial
        self.last_change = self.first_unseen = 0.0
        self.last = None
    def _log(self, text):
        if self.log_fn:
            try: self.log_fn(text)
            except Exception: pass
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
        reply = self.decide_fn(state, questions)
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
            if self.speak_stream_fn is not None:
                collected = []
                def make_phrases(abort):
                    def tee():
                        for delta in _fast_stream(unread, mind, self.stream_fn, abort=abort):
                            collected.append(delta)
                            yield delta
                    return _stream_phrases(tee(), abort=abort)
                try:
                    self.speak_stream_fn(make_phrases)
                except Exception as error:
                    self.last['error'] = repr(error)
                answer = ' '.join(''.join(collected).split())
            else:
                try:
                    answer = _fast(unread, mind, self.fast_fn)
                except Exception as error:
                    answer = ''
                    self.last['error'] = repr(error)
            if answer:
                _append_heard(self.heard, '[trident-fast] ' + answer)
                self._log('[trident-fast] Q: ' + ' '.join(unread.split()) + ' | A: ' + answer)
                self.last['answer'] = answer
        return choice

def reflex(state='status'):
    """Toggle or query the voice server's live Jev + GPT-6 Luna reflex ('on', 'off', or 'status')."""
    return _audio(reflex=state)

def _publish(address, path=None):
    target = Path(path) if path else ROOT / '.venv' / 'audio.pipe'
    target.parent.mkdir(exist_ok=True)
    temp = target.with_name(target.name + '.tmp')
    temp.write_text(address, encoding='utf-8')
    os.replace(temp, target)
def _lock_file(name, wait):
    """Take an OS byte-range lock on .venv/<name> (released by Windows if the holder dies). Returns the open handle, or None if busy and not wait."""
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
    try:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    finally:
        handle.close()
def _arm(load, publish):
    load()
    publish()
def _serve(listener, respond, limit):
    """Accept every client at once (a Windows pipe client gives up connecting after 20 s) and answer requests one at a time."""
    one_at_a_time = threading.Lock()
    def answer(pipe):
        try:
            with pipe:
                try: request = json.loads(pipe.recv_bytes())
                except (EOFError, OSError, ValueError): return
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
                try: pipe.send_bytes(json.dumps(reply).encode())
                except (EOFError, OSError): pass
        except Exception as error:
            sys.stderr.write(f'[voice] client connection failed: {type(error).__name__}: {error}\n')
            sys.stderr.flush()
    while True:
        try: pipe = listener.accept()
        except OSError: continue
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

_server_lock = None
def _voice(heard=None, hotkey='', muted=False, reflex=False):
    """Run the one warm voice server. If another warm server already holds .venv/voice.server.lock, return at once without publishing."""
    global _server_lock
    if _server_lock is None:
        _server_lock = _lock_file('voice.server.lock', wait=False)
        if _server_lock is None: return
    from collections import deque
    from concurrent.futures import ThreadPoolExecutor
    from multiprocessing.connection import Listener
    address = rf'\\.\pipe\Trident-audio-{os.getpid()}'
    listener = Listener(address)
    _publish(address)
    models = ROOT / '.venv' / 'models'
    os.environ['CRISPASR_CACHE_DIR'] = str(models)
    import crispasr, numpy as np, sounddevice as sd, soxr
    crispasr.set_gpu_backend('vulkan')
    vad = str(models / 'ggml-silero-v6.3.0.bin')
    asr = tts = None
    tts_ready = False
    heard_path = Path(heard) if heard else None
    stop_all, valve, reflex_on, cut, speaking, play_ready, heard_event = threading.Event(), threading.Event(), threading.Event(), threading.Event(), threading.Event(), threading.Event(), threading.Event()
    if not muted: valve.set()
    if reflex: reflex_on.set()
    speak_lock, voice_lock, state_lock = threading.Lock(), threading.Lock(), threading.Lock()
    play, barge_queue, cond = deque(), deque(), threading.Condition()
    ear_seq, last_heard, barge_waiting, speak_ended_at = 0, '', False, 0.0
    ear_chunks = _ChunkAssembler()
    barge_ttl = 15.0
    hotkey_spec, hotkey_stop = '', None

    def set_valve(state):
        if state == 'toggle': state = 'off' if valve.is_set() else 'on'
        if state == 'on': valve.set()
        elif state == 'off': valve.clear()
        status = 'on' if valve.is_set() else 'off'
        sys.stderr.write(f'[mic] valve {status}\n')
        sys.stderr.flush()
        return status

    def set_reflex(state):
        if state == 'toggle': state = 'off' if reflex_on.is_set() else 'on'
        if state == 'on': reflex_on.set()
        elif state == 'off': reflex_on.clear()
        status = 'on' if reflex_on.is_set() else 'off'
        sys.stderr.write(f'[reflex] {status}\n')
        sys.stderr.flush()
        return status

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

    def say_stream(phrases, queue_out, ready, abort):
        tail = np.zeros(0, np.float32)
        resampler = soxr.ResampleStream(24000, 48000, 1, dtype='float32', quality='HQ')
        def emit(sound):
            nonlocal tail
            if abort.is_set(): return
            sound = np.asarray(sound, np.float32).reshape(-1)
            if not sound.size: return
            sound = np.concatenate((tail, sound))
            whole = sound.size // 480 * 480
            if whole:
                queue_out.extend(sound[:whole].reshape(-1, 480))
                if len(queue_out) >= 70: ready.set()
            tail = sound[whole:]
        def chunk(pcm, final):
            if abort.is_set(): return
            pcm = np.asarray(pcm, np.float32).reshape(-1)
            if not pcm.size: return
            emit(resampler.resample_chunk(pcm, last=False))
        try:
            for phrase in phrases:
                if abort.is_set(): break
                if not phrase: continue
                tts.synthesize_streaming(phrase, chunk)
        finally:
            close = getattr(phrases, 'close', None)
            if callable(close):
                try: close()
                except Exception: pass
        if not abort.is_set():
            emit(resampler.resample_chunk(np.zeros(0, np.float32), last=True))
        if tail.size and not abort.is_set(): queue_out.append(np.pad(tail, (0, 480 - tail.size)))
        ready.set()

    def say(text, queue_out, ready, abort):
        say_stream(_phrases(_normalize_speech(text)), queue_out, ready, abort)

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

    def open_duplex(callback):
        def opened():
            devices, channels = _devices(sd.query_hostapis(), sd.query_devices)
            wasapi = sd.WasapiSettings(exclusive=False)
            return sd.Stream(device=devices, channels=channels, samplerate=48000, blocksize=480, dtype='float32', callback=callback, extra_settings=(wasapi, wasapi))
        try: return opened()
        except sd.PortAudioError:
            sd._terminate()
            sd._initialize()
            return opened()

    def open_output(callback):
        def opened():
            wasapi = sd.WasapiSettings(exclusive=False)
            return sd.OutputStream(device=_out_device(sd.query_hostapis()), channels=2, samplerate=48000, blocksize=480, dtype='float32', callback=callback, extra_settings=wasapi)
        try: return opened()
        except sd.PortAudioError:
            sd._terminate()
            sd._initialize()
            return opened()

    def ear_loop(ear_asr):
        nonlocal barge_waiting
        ctypes.windll.ole32.CoInitializeEx(None, 0)
        seg = _EarSegmenter()
        while not stop_all.is_set():
            if not valve.is_set():
                seg.reset()
                stop_all.wait(0.1)
                continue
            frames, speaker, active_barge = queue.Queue(), np.zeros(4800, np.float32), False
            def duplex(mic, out, count, timing, status):
                if play_ready.is_set() and play and not seg.utterance: out[:] = play.popleft()[:, None]
                else: out.fill(0)
                frames.put((mic.mean(axis=1), out[:, 0].copy()))
            try:
                audio = open_duplex(duplex)
            except Exception:
                stop_all.wait(0.5)
                continue
            try:
                with audio:
                    while not stop_all.is_set() and valve.is_set():
                        got = []
                        for _ in range(10):
                            if not valve.is_set() or stop_all.is_set(): break
                            try: got.append(frames.get(timeout=0.2))
                            except queue.Empty: got = None; break
                        if not got: continue
                        mic, far = np.concatenate(got, axis=1).reshape(2, -1, 3).mean(axis=2)
                        speaker = np.concatenate((speaker[far.size:], far))
                        playback_active = play_ready.is_set() and (speaking.is_set() or bool(play))
                        if speaker.any():
                            lag = np.abs(np.correlate(speaker, mic, 'valid')).argmax()
                            echo = speaker[lag:lag + mic.size]
                            gain = np.clip((mic @ echo) / max(echo @ echo, 1e-6), -1.5, 1.5)
                            clean = mic - gain * echo
                            floor = 0.06 if playback_active else 0.04
                            if clean @ clean < max(floor ** 2 * mic.size, 0.3 * (mic @ mic)): clean.fill(0)
                            mic = clean
                        in_tail = (not active_barge and not seg.utterance and (time.monotonic() - speak_ended_at) < 0.45)
                        if in_tail:
                            has_speech = False
                        else:
                            vad_thresh = 0.7 if playback_active else 0.45
                            has_speech = has_vad_speech(np.concatenate((*seg.recent, mic)), vad_thresh)
                        emitted = seg.feed(mic, has_speech)
                        if seg.barge_in:
                            seg.barge_in = False
                            if play_ready.is_set() and (speaking.is_set() or play):
                                cut.set()
                                play.clear()
                                active_barge = True
                                with cond: barge_waiting = True
                        if emitted is not None:
                            pcm, kind = emitted
                            ear_asr.submit(transcribe_pcm, pcm, active_barge, kind)
                            if kind == 'pause': active_barge = False
            except Exception as error:
                sys.stderr.write(f'[mic] ear stream failed: {type(error).__name__}: {error}\n')
                sys.stderr.flush()
                try: audio.close()
                except Exception: pass
                stop_all.wait(0.5)
            seg.reset()

    def speak_out_only(source, stop):
        local_play, ready, local_cut = deque(), threading.Event(), threading.Event()
        def out_cb(out, count, timing, status):
            if ready.is_set() and local_play: out[:] = local_play.popleft()[:, None]
            else: out.fill(0)
        task = (lambda: say_stream(source(local_cut), local_play, ready, local_cut)) if callable(source) else (lambda: say(source, local_play, ready, local_cut))
        speech = mouth.submit(task)
        speech.add_done_callback(lambda future: ready.set())
        with open_output(out_cb):
            ready.wait()
            while not (stop is not None and stop.is_set()):
                if speech.done() and not local_play:
                    speech.result()
                    return
                time.sleep(0.05)
            local_cut.set()
            local_play.clear()

    def one_shot_listen(seconds, stop):
        frames, seg, chunks, deadline = queue.Queue(), _EarSegmenter(), _ChunkAssembler(), time.monotonic() + seconds
        def finish():
            if seg.utterance: chunks.push(transcribe_once(np.concatenate(seg.utterance)), 'chunk')
            return chunks.flush()
        def duplex(mic, out, count, timing, status):
            out.fill(0)
            frames.put(mic.mean(axis=1))
        with open_duplex(duplex):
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
        nonlocal tts_ready
        if tts_ready: return
        with voice_lock:
            if tts_ready: return
            _load_tts_voice()
    def _load_tts_voice():
        nonlocal tts_ready
        if not (ROOT.parent / 'reference.wav').is_file():
            raise FileNotFoundError(ROOT.parent / 'reference.wav')
        tts.set_voice_samples(_reference(), 24000)
        tts.synthesize_streaming('Ready.', lambda pcm, final: None)
        tts_ready = True
    def load():
        nonlocal asr, tts
        has_vad_speech(np.zeros(1600, np.float32), 0.45)
        asr = crispasr.Session(str(models / 'parakeet-tdt-0.6b-v3-q8_0.gguf'), backend='parakeet', use_gpu=False, n_threads=2)
        asr.set_hotwords(HOTWORDS)
        tts = crispasr.Session(str(models / 'pocket-tts-english-f16.gguf'), backend='pocket-tts', use_gpu=True, n_threads=3)
        if (ROOT.parent / 'reference.wav').is_file(): load_tts_voice()
        else:
            sys.stderr.write('[voice] reference.wav not found yet; ear ready, speak() requires reference.wav beside Trident\n')
            sys.stderr.flush()
        sd._terminate()
        sd._initialize()
    def publish():
        print('ready', flush=True)
        sys.stdout = open(os.devnull, 'w', encoding='utf-8')
    def speak_now(source, stop=None):
        nonlocal barge_waiting, speak_ended_at
        with speak_lock:
            load_tts_voice()
            with cond:
                barge_queue.clear()
                barge_waiting = False
            if not valve.is_set():
                speak_out_only(source, stop)
                speak_ended_at = time.monotonic()
                return
            cut.clear()
            play.clear()
            play_ready.clear()
            speaking.set()
            task = (lambda: say_stream(source(cut), play, play_ready, cut)) if callable(source) else (lambda: say(source, play, play_ready, cut))
            speech = mouth.submit(task)
            speech.add_done_callback(lambda future: play_ready.set())
            try:
                play_ready.wait()
                while not (stop is not None and stop.is_set()) and not stop_all.is_set():
                    if cut.is_set(): break
                    if not valve.is_set():
                        cut.set()
                        play.clear()
                        break
                    if speech.done() and not play:
                        speech.result()
                        break
                    time.sleep(0.05)
                if (stop is not None and stop.is_set()) or stop_all.is_set():
                    cut.set()
                    play.clear()
            finally:
                speaking.clear()
                play_ready.clear()
                speak_ended_at = time.monotonic()
                if cut.is_set():
                    try: speech.result(timeout=2.0)
                    except Exception: pass

    def reflex_loop():
        ctypes.windll.ole32.CoInitializeEx(None, 0)
        gate, gate_path = None, None
        def speak_stream(make_phrases):
            if not reflex_on.is_set(): return
            try:
                speak_now(make_phrases)
            except FileNotFoundError as error:
                sys.stderr.write(f'[reflex] skipped speech (missing {error})\n')
                sys.stderr.flush()
                raise
            except Exception as error:
                sys.stderr.write(f'[reflex] speak failed: {type(error).__name__}: {error}\n')
                sys.stderr.flush()
                raise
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
                try:
                    gate.step(immediate=immediate)
                except Exception as error:
                    sys.stderr.write(f'[reflex] step failed: {type(error).__name__}: {error}\n')
                    sys.stderr.flush()
                    stop_all.wait(0.5)
                    continue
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
                             valve='on' if valve.is_set() else 'off', reflex='on' if reflex_on.is_set() else 'off')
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

    _arm(load, publish)
    with listener, ThreadPoolExecutor(1) as mouth, ThreadPoolExecutor(1) as ear_asr:
        threading.Thread(target=ear_loop, args=(ear_asr,), daemon=True).start()
        threading.Thread(target=reflex_loop, daemon=True).start()
        if hotkey: set_hotkey(hotkey)
        try: _serve(listener, respond, _hold)
        finally:
            stop_all.set()
            heard_event.set()
            if hotkey_stop is not None: hotkey_stop.set()

def ensure_voice(heard=None, hotkey='', muted=False, reflex=True):
    """Attach to the warm voice server on .venv\audio.pipe if it answers (updating its heard path, hotkey, mute and reflex state), otherwise start it detached so it outlives the life that started it.
    Returns True if this call started the server, False if it was already running."""
    cfg = {}
    if heard is not None: cfg['heard'] = str(heard)
    if hotkey: cfg['hotkey'] = str(hotkey)
    if muted is not None: cfg['muted'] = bool(muted)
    if reflex is not None: cfg['reflex'] = bool(reflex)
    try:
        _audio(config=cfg)
        return False
    except Exception:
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
    except Exception:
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
        try:
            for line in child.stdout:
                if line.strip() == b'ready':
                    ready.set()
                    break
        finally:
            try: child.stdout.close()
            except Exception: pass
    threading.Thread(target=watch, daemon=True).start()
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        if ready.wait(0.2):
            try:
                _audio(valve='status')
                return True
            except Exception:
                pass
        if child.poll() is not None and not ready.is_set():
            if child.returncode == 0:
                while time.monotonic() < deadline:
                    try:
                        _audio(config=cfg)
                        return False
                    except Exception:
                        time.sleep(0.2)
                raise TimeoutError('the voice server did not become ready within 180 s')
            detail = ''
            try: detail = err_log.read_text(encoding='utf-8', errors='replace').strip()[-1000:]
            except OSError: pass
            suffix = f': {detail}' if detail else ''
            raise RuntimeError(f'the voice server exited with code {child.returncode} before it was ready{suffix}')
    raise TimeoutError('the voice server did not become ready within 180 s')

def _serve_forever():
    parser = argparse.ArgumentParser(description='Run the warm Trident voice server on its own.')
    parser.add_argument('--mic-hotkey', default='', help='optional global hotkey to toggle the mic valve on/off (e.g. ctrl+alt+m or ctrl+space)')
    parser.add_argument('--mic-muted', action='store_true', help='start with the mic valve closed until toggled open')
    parser.add_argument('--heard', default=str(ROOT / 'heard.txt'), help='append-only transcript file')
    chosen = parser.parse_args()
    _voice(heard=chosen.heard, hotkey=chosen.mic_hotkey.strip(), muted=chosen.mic_muted, reflex=False)

if __name__ == '__main__': _serve_forever()

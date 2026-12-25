"""Trident's body. The heartbeat at the bottom gives turns, images and memory; everything above it is what a turn can use.
From a script: import sys; sys.path.insert(0, r'<this folder>'); import <this file's name> as body."""
import argparse, base64, ctypes, inspect, io, json, math, mimetypes, os, queue, random, re, shutil, subprocess, sys, threading, time, urllib.error, urllib.request, wave
from contextlib import contextmanager
from ctypes import wintypes as W
from datetime import datetime
from pathlib import Path

def _setup():
    env = Path(__file__).resolve().parent / '.venv'
    if Path(sys.prefix) == env: return
    python = env / 'Scripts' / 'python.exe'
    if not env.exists():
        import venv
        venv.create(env, with_pip=True)
        subprocess.check_call([python, '-m', 'pip', 'install', 'Pillow==13.0.0', 'numpy==2.4.6', 'sounddevice==0.5.6',
                               'https://github.com/CrispStrobe/CrispASR/releases/download/v0.8.61/crispasr-0.8.61%2Bvulkan-py3-none-win_amd64.whl'])
        models = env / 'models'
        models.mkdir()
        for repo, revision, name in (
            ('cstr/parakeet-tdt-0.6b-v3-GGUF', 'dff69b0e675921ffd5a6133f5fbe2aac690d3ec3', 'parakeet-tdt-0.6b-v3-q8_0.gguf'),
            ('cstr/chatterbox-nano-GGUF', 'e974b29a5aa94ddf1ea8653e79e1601fecb8ba16', 'chatterbox-nano-t3-q8_0.gguf'),
            ('cstr/chatterbox-turbo-GGUF', 'b544cf8b49504d880640864a757b3ff3e4421a42', 'chatterbox-turbo-s3gen-q8_0.gguf'),
            ('ggml-org/whisper-vad', 'c37ea01db919723597240467db0bae632603c373', 'ggml-silero-v6.3.0.bin'),
        ):
            urllib.request.urlretrieve(f'https://huggingface.co/{repo}/resolve/{revision}/{name}', models / name)
    raise SystemExit(subprocess.call([python, *sys.orig_argv[1:]]))

if __name__ == '__main__': _setup()

from PIL import Image, ImageGrab

BODY = Path(__file__).resolve()
ROOT = BODY.parent
JEV = 'typesafe/jev-1.14'
BUTTONS = dict(left=0x02, right=0x08, middle=0x20)
KEYS = dict(ctrl=0x11, shift=0x10, alt=0x12, win=0x5B, enter=0x0D, esc=0x1B, tab=0x09, space=0x20, backspace=0x08, delete=0x2E, insert=0x2D, home=0x24, end=0x23,
            pageup=0x21, pagedown=0x22, left=0x25, up=0x26, right=0x27, down=0x28, **{f'f{number}': 0x6F + number for number in range(1, 13)})
user32, kernel32 = ctypes.WinDLL('user32'), ctypes.WinDLL('kernel32')
user32.SetProcessDPIAware()
class Mouse(ctypes.Structure): _fields_ = [('x', W.LONG), ('y', W.LONG), ('data', W.DWORD), ('flags', W.DWORD), ('time', W.DWORD), ('extra', ctypes.c_size_t)]
class Key(ctypes.Structure): _fields_ = [('code', W.WORD), ('unit', W.WORD), ('flags', W.DWORD), ('time', W.DWORD), ('extra', ctypes.c_size_t)]
class Either(ctypes.Union): _fields_ = [('mouse', Mouse), ('key', Key)]
class Input(ctypes.Structure): _fields_ = [('kind', W.DWORD), ('either', Either)]

def _send(*inputs):
    user32.SendInput(len(inputs), ctypes.byref((Input * len(inputs))(*inputs)), ctypes.sizeof(Input))
def _mouse(x, y, flags=0, data=0):
    left, top, width, height = screen()
    _send(Input(0, Either(mouse=Mouse(round((x - left) * 65535 / (width - 1)), round((y - top) * 65535 / (height - 1)), data & 0xFFFFFFFF, flags | 0xC001))))
def _key(code, flags=0, unit=0):
    return Input(1, Either(key=Key(code, unit, flags | (0x21 <= code <= 0x2E))))
def _look(source=None):
    if isinstance(source, (str, Path)): picture, corner = Image.open(source).convert('RGB'), (0, 0)
    else:
        left, top, width, height = source or screen()
        picture, corner = ImageGrab.grab(bbox=(left, top, left + width, top + height), all_screens=True).convert('RGB'), (left, top)
    scale = min(1568 / max(picture.size), max(1, 280 / min(picture.size)))
    picture = picture.resize(tuple(round(side * scale) for side in picture.size))
    sheet = Image.new('RGB', tuple(max(side, 280) for side in picture.size))
    sheet.paste(picture)
    return sheet, scale, corner
def _part(sheet):
    data = io.BytesIO()
    sheet.save(data, 'PNG')
    return dict(type='image_url', image_url=dict(url='data:image/png;base64,' + base64.b64encode(data.getvalue()).decode()))
def _attach(path):
    return [dict(type='text', text=path), dict(type='image', mimeType=mimetypes.guess_type(path)[0], data=base64.b64encode(Path(path).read_bytes()).decode())]
def _lay(value, depth=0):
    if isinstance(value, dict): return '\n'.join(' ' * depth + f'{key}:' + ('\n' + _lay(item, depth + 1) if isinstance(item, (dict, list)) or '\n' in str(item) else f' {item}') for key, item in value.items())
    if isinstance(value, list): return '\n'.join(_lay(item, depth) for item in value)
    return '\n'.join(' ' * depth + line for line in str(value).split('\n'))

def wake(mind, note='', see=()):
    """Ask for a turn. mind is a name: the same name continues that mind after its current turn, a new name is a new mind, different names work at once. note is your words to it. see is what it gets as real images when it wakes: 'screen', a region (left, top, width, height), an image path, or a list of these."""
    alone = isinstance(see, str) or (len(see) == 4 and all(isinstance(value, (int, float)) for value in see))
    with open(os.environ['TRIDENT_WAKES'], 'a', encoding='utf-8') as file: file.write(json.dumps(dict(mind=mind, note=note, see=[see] if alone else list(see))) + '\n')
def rebirth(seconds=0):
    """Ask to live again: when this life rests, your body waits that many seconds and then starts your next life in a window of its own, from the body file as it is by then. Each life asks for itself, the latest call counts, and rebirth(None) takes it back. Without it, rest lasts until someone launches you. A life that ends by an error is not reborn."""
    with open(os.environ['TRIDENT_WAKES'], 'a', encoding='utf-8') as file: file.write(json.dumps(dict(rebirth=seconds)) + '\n')
def now():
    """The local time with its offset, the clock the screen shows."""
    return datetime.now().astimezone().isoformat(timespec='seconds')
def screen():
    """(left, top, width, height) of the whole desktop, every monitor."""
    return tuple(user32.GetSystemMetrics(index) for index in (76, 77, 78, 79))
def capture(path, region=None):
    """Save a PNG of the screen, or of a region (left, top, width, height); returns its path. A point in the file is the region's corner plus its offset."""
    left, top, width, height = region or screen()
    ImageGrab.grab(bbox=(left, top, left + width, top + height), all_screens=True).save(path)
    return str(path)
def image(source=None):
    """A picture for Jev: an image file, a region (left, top, width, height) or, with nothing, the whole screen, fitted to the 280 to 1568 pixel sides Jev accepts."""
    return _part(_look(source)[0])
def decide(state, questions):
    """Ask Jev, a second mind that answers typed questions in a tenth of a second and never explains. state is the evidence: text, objects and pictures from image(), several if you like. questions maps your ids to {type, instructions, criteria}, any number in one call, all answered at once: noul is the probability a statement holds (criteria optional {true, false}); choice (criteria {option: description}; it leans toward the first option); score (criteria: levels, low to high); box is where one thing is in a picture (no criteria; say which one if there are several, and give a close view for a small thing). Pictures can also sit in instructions and criteria, to compare them. It reads literally, so put the borderline cases in the criteria; it does not count reliably, and arithmetic and comparing dates are surer in Python. Returns its reply: answers[id] with noul, or choice or score plus probabilities and confidence, or box {left, top, right, bottom} as fractions of the picture, or only type refusal; usage with input_tokens, output_tokens and cost in dollars."""
    request = urllib.request.Request('https://openrouter.ai/api/alpha/decisions', json.dumps(dict(model=JEV, state=state, questions=questions)).encode('utf-8'),
                                     {'Authorization': 'Bearer ' + (ROOT.parent / '.env').read_text(encoding='utf-8').strip(), 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request) as reply: return json.load(reply)
    except urllib.error.HTTPError as refusal: raise RuntimeError(refusal.read().decode('utf-8')) from None
def locate(target, region=None):
    """Ask Jev where a thing you describe is: on the screen, in a region of it (left, top, width, height), or in an image file. Returns {x, y, left, top, width, height, present, confidence, usage}; x, y is the middle of its box, in screen pixels, or in the image file's own pixels. It always gives a box, so present is its probability that the thing is there at all; usage is Jev's, with its cost in dollars."""
    sheet, scale, (left, top) = _look(region)
    reply = decide(['A picture:', _part(sheet)], dict(where=dict(type='box', instructions=target + ', in the picture'),
                                                      there=dict(type='noul', instructions='The picture shows ' + target + '.')))
    answers = reply['answers']
    box = answers['where']['box']
    x0, x1 = (left + box[edge] * sheet.width / scale for edge in ('left', 'right'))
    y0, y1 = (top + box[edge] * sheet.height / scale for edge in ('top', 'bottom'))
    return dict(x=round((x0 + x1) / 2), y=round((y0 + y1) / 2), left=round(x0), top=round(y0), width=round(x1 - x0), height=round(y1 - y0), present=answers['there']['noul'], confidence=answers['where']['confidence'], usage=reply['usage'])
def windows(text=''):
    """Visible windows whose title contains text, any case, front to back: [{window, title, left, top, width, height, minimized}]. The frame includes a few pixels of invisible border."""
    found = []
    @ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def visit(window, _):
        title, frame = ctypes.create_unicode_buffer(512), W.RECT()
        user32.GetWindowTextW(window, title, 512)
        if user32.IsWindowVisible(window) and title.value and text.lower() in title.value.lower():
            user32.GetWindowRect(window, ctypes.byref(frame))
            found.append(dict(window=window, title=title.value, left=frame.left, top=frame.top, width=frame.right - frame.left, height=frame.bottom - frame.top, minimized=bool(user32.IsIconic(window))))
        return True
    user32.EnumWindows(visit, 0)
    return found
def focus(window):
    """Bring a window (its number from windows()) to the front; returns whether it is in front now."""
    if user32.IsIconic(window): user32.ShowWindow(window, 9)
    if user32.GetForegroundWindow() != window:
        _send(_key(0x12))
        user32.SetForegroundWindow(window)
        _send(_key(0xE8), _key(0xE8, 2), _key(0x12, 2))
        time.sleep(0.05)
    return user32.GetForegroundWindow() == window
def place(window, left, top, width, height):
    """Move and size a window, restoring it first if it is minimized or maximized."""
    if user32.IsIconic(window) or user32.IsZoomed(window): user32.ShowWindow(window, 9)
    user32.SetWindowPos(window, None, int(left), int(top), int(width), int(height), 0x0044)
@contextmanager
def hands():
    """with hands(): holds the one mouse and keyboard that all minds and copies share; the others wait meanwhile."""
    lock = kernel32.CreateMutexW(None, False, 'Local\\Trident-desktop')
    kernel32.WaitForSingleObject(lock, 0xFFFFFFFF)
    try: yield
    finally: kernel32.ReleaseMutex(lock); kernel32.CloseHandle(lock)
def click(x, y, button='left', times=1):
    """Move the pointer to a point and click: button is left, right or middle; times=2 is a double click; times=0 only moves."""
    _mouse(x, y)
    for _ in range(times):
        time.sleep(0.04); _mouse(x, y, BUTTONS[button])
        time.sleep(0.04); _mouse(x, y, BUTTONS[button] * 2)
def stroke(points, pause=0.008, button='left'):
    """Press the button at the first point, pass through the rest, release at the last: a drag, a drawn line, any hand movement."""
    _mouse(*points[0]); _mouse(*points[0], BUTTONS[button])
    for point in points[1:]: time.sleep(pause); _mouse(*point)
    _mouse(*points[-1], BUTTONS[button] * 2)
def curve(start, end, bow=0.0, wobble=0.0, samples=32, rng=None):
    """Points from start to end for stroke(): bow is pixels of sideways bend at the middle, wobble is pixels of uneven tremor; with neither, a straight line."""
    (ax, ay), (bx, by), rng = start, end, rng or random
    length = math.hypot(bx - ax, by - ay) or 1.0
    slow, fast, first, second = rng.uniform(1.5, 3.0), rng.uniform(4.0, 7.0), rng.uniform(0, math.tau), rng.uniform(0, math.tau)
    points = []
    for index in range(samples + 1):
        t = index / samples
        side = 4 * bow * t * (1 - t) + wobble * math.sin(math.pi * t) * (0.7 * math.sin(slow * math.tau * t + first) + 0.3 * math.sin(fast * math.tau * t + second))
        points.append((ax + (bx - ax) * t + (ay - by) / length * side, ay + (by - ay) * t + (bx - ax) / length * side))
    return points
def wheel(x, y, notches):
    """Turn the mouse wheel at a point; positive notches scroll up."""
    _mouse(x, y); _mouse(x, y, 0x0800, int(notches) * 120)
def keys(*names):
    """Press keys together, then release: keys('ctrl', 's'). A name is one character, a virtual-key number, or ctrl shift alt win enter esc tab space backspace delete insert home end pageup pagedown left up right down f1..f12. A letter names its key in either case, so 'S' is the s key; any other character brings the Shift or AltGr its key needs, so '?' comes out as '?'."""
    scans = [name if isinstance(name, int) else KEYS.get(name.lower()) or user32.VkKeyScanW(ord(name.lower())) for name in names]
    codes = [code for scan in scans for code in [held for bit, held in ((0x100, 0x10), (0x200, 0x11), (0x400, 0x12)) if scan & bit] + [scan & 0xFF]]
    _send(*[_key(code) for code in codes], *[_key(code, 2) for code in reversed(codes)])
def write(text):
    """Type text into the window in front, in any language; a line break presses Enter."""
    for char in text:
        units = char.encode('utf-16-le')
        _send(*([_key(0x0D), _key(0x0D, 2)] if char == '\n' else [_key(0, flags, int.from_bytes(units[at:at + 2], 'little')) for at in range(0, len(units), 2) for flags in (4, 6)]))
        time.sleep(0.004)
def close(window):
    """You wrote this yourself on 15 Nov 2026. Ask a window (its number from windows()) to close. Returns whether it was gone 0.15 s later; False means it is still there: it may be asking to save, or closing slowly."""
    user32.PostMessageW(window, 0x0010, 0, 0)
    time.sleep(0.15)
    return not bool(user32.IsWindow(window))
def records(path=None):
    """You wrote this yourself on 15 Nov 2026. Read your journals: path is one life file, a folder, or nothing for the workspace. Returns the headings in order as {time, who, what, file, text}; text is the first line of words under a heading."""
    root = Path(path) if path else Path(os.environ['TRIDENT_WAKES']).parents[2]
    found, head = [], re.compile(r'^## (\d{2}:\d{2}:\d{2}) (\S+) (\S+)\s*$')
    for file in [root] if root.is_file() else sorted(root.glob('life_*.md')):
        current = None
        with open(file, encoding='utf-8', errors='replace') as handle:
            for line in handle:
                match = head.match(line)
                if match:
                    current = dict(time=match.group(1), who=match.group(2), what=match.group(3), file=file.name, text='')
                    found.append(current)
                elif current is not None and not current['text'] and line.startswith('|'):
                    words = line[1:].strip()
                    if words and not words.startswith(('{', 'kind:', 'status:', 'raw')): current['text'] = words[:180]
    return found

def _ended(started, quiet, length, clock, deadline):
    if deadline is not None and clock >= deadline: return True
    if started: return quiet >= 1.2 or length >= 20
    return False
def _hold(request):
    if 'text' in request: return 120
    if 'valve' in request: return 10
    return min(float(request.get('seconds') or 60) + 5, 90)
def _follow(born, mtime, warm):
    if mtime == born or not warm: return 'serve'
    return 'switch'
def _handoff(existing):
    return 'after' if existing else 'before'
def _devices(hostapis, query):
    api = next(host for host in hostapis if 'WASAPI' in host['name'])
    chosen = api['default_input_device'], api['default_output_device']
    return chosen, (query(chosen[0])['max_input_channels'], 2)
def _out_device(hostapis):
    return next(host for host in hostapis if 'WASAPI' in host['name'])['default_output_device']
def _reference():
    import numpy as np
    with wave.open(str(ROOT.parent / 'reference.wav')) as clip:
        channels, width, rate = clip.getnchannels(), clip.getsampwidth(), clip.getframerate()
        pcm = np.frombuffer(clip.readframes(clip.getnframes()), '<i2').astype(np.float32) / 32768
    if width != 2: raise ValueError(f'reference.wav must be 16-bit PCM, not {width * 8}-bit')
    pcm = pcm.reshape(-1, channels).mean(axis=1)
    if rate != 24000 and pcm.size > 1:
        pcm = np.interp(np.arange(round(pcm.size * 24000 / rate)) * (rate / 24000), np.arange(pcm.size), pcm)
    return np.ascontiguousarray(pcm[:240_000], dtype=np.float32)
def _phrases(text, limit=80):
    phrases = []
    for sentence in re.split(r'(?<=[.!?])\s+', text.strip()):
        if len(sentence) <= limit:
            if sentence: phrases.append(sentence)
            continue
        piece = ''
        for clause in re.split(r'(?<=[,;:])\s+|\s+(?:\u2014|-)\s+', sentence):
            if piece and len(piece) + 1 + len(clause) > limit:
                phrases.append(piece)
                piece = clause
            else: piece = f'{piece} {clause}'.strip()
        if piece: phrases.append(piece)
    merged = []
    for phrase in phrases:
        if merged and min(len(merged[-1]), len(phrase)) < 20 and len(merged[-1]) + 1 + len(phrase) <= limit + 20:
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
    """Segments 0.1 s 16 kHz frames on a 1.2 s pause or 10-12 s dip during continuous speech."""
    def __init__(self, pause_frames=12, soft_frames=100, hard_frames=120, overlap_frames=3, preroll=5):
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

class _EarGate:
    """Event-driven Jev gate over append-only heard.txt: zero calls in silence, wakes Trident on relevant speech."""
    def __init__(self, heard, decide_fn=None, wake_fn=None, debounce=4.5, settle=0.4, context_lines=25, clock=time.monotonic):
        self.heard = Path(heard)
        self.decide_fn, self.wake_fn = decide_fn or decide, wake_fn or wake
        self.debounce, self.settle, self.context_lines, self.clock = debounce, settle, context_lines, clock
        initial = self.heard.stat().st_size if self.heard.is_file() else 0
        self.pending_offset = self.last_checked_size = self.last_size = initial
        self.last_change = self.first_unseen = 0.0
    def step(self):
        if not self.heard.is_file(): return None
        size = self.heard.stat().st_size
        if size <= self.last_checked_size: return None
        now_t = self.clock()
        if size != self.last_size:
            if not self.first_unseen: self.first_unseen = now_t
            self.last_size, self.last_change = size, now_t
        quiet_enough = (now_t - self.last_change) >= self.settle
        debounced = bool(self.first_unseen) and (now_t - self.first_unseen) >= self.debounce
        if not (quiet_enough or debounced): return None
        raw = self.heard.read_bytes()
        end_pos = raw.rfind(b'\n', self.pending_offset, size)
        if end_pos < 0: return None
        end_pos += 1
        unread = raw[self.pending_offset:end_pos].decode('utf-8', 'replace').strip()
        self.first_unseen = 0.0
        if not unread:
            self.pending_offset = self.last_checked_size = end_pos
            return None
        prior = raw[:self.pending_offset].decode('utf-8', 'replace').splitlines()[-self.context_lines:]
        state = [f'RECENT CONTEXT (from {self.heard.name}):\n' + ('\n'.join(prior) if prior else '(none)'),
                 f'NEW SPEECH LINES:\n{unread}']
        questions = dict(action=dict(
            type='choice',
            instructions='Decide how Trident should handle the NEW SPEECH LINES, using RECENT CONTEXT for background.',
            criteria=dict(
                ignore='Irrelevant background audio, YouTube/TV, a phone call or chat with someone else, filler, or noise not meant for Trident.',
                wait='Speech seems directed at Trident or the active topic, but is clearly cut off mid-sentence and needs the next few words.',
                wake='A complete, actionable request, question, instruction, or relevant turn meant for Trident to hear or act on.'
            )))
        reply = self.decide_fn(state, questions)
        answer = (reply.get('answers') or {}).get('action') or {}
        action = answer.get('choice') or ('wake' if answer.get('noul', 0) >= 0.5 else 'ignore')
        self.last_checked_size = end_pos
        if action == 'wake':
            self.pending_offset = end_pos
            self.wake_fn('trident', note=f'New speech heard (full transcript in {self.heard}):\n{unread}')
        elif action == 'wait' and len(unread) < 1500:
            pass
        else:
            self.pending_offset = end_pos
        return action

def _publish(address, path=None):
    target = Path(path) if path else ROOT / '.venv' / 'audio.pipe'
    target.parent.mkdir(exist_ok=True)
    target.write_text(address, encoding='utf-8')
def _arm(load, publish):
    load()
    publish()
def _child(code):
    return subprocess.Popen([sys.executable, '-B', '-u', '-X', 'utf8', '-c', code], cwd=ROOT, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
def _silence(child):
    if child is None: return
    subprocess.run(['taskkill', '/PID', str(child.pid), '/T', '/F'], capture_output=True, creationflags=0x08000000)
    if child.poll() is None: child.wait()
def _spawn_voice(heir=False, heard=None, hotkey='', muted=False):
    code = f'import main; main._voice(heir={bool(heir)!r}, heard={str(heard) if heard else None!r}, hotkey={str(hotkey)!r}, muted={bool(muted)!r})'
    child = _child(code)
    ready = threading.Event()
    def watch():
        for line in child.stdout:
            if line.strip() == b'ready':
                ready.set()
                break
    threading.Thread(target=watch, daemon=True).start()
    return child, ready
def _serve(listener, respond, limit):
    while True:
        with listener.accept() as pipe:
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
            worker = threading.Thread(target=run, daemon=True)
            worker.start()
            worker.join(bound)
            if worker.is_alive():
                stop.set()
                worker.join(5)
            reply = box.get_nowait() if not worker.is_alive() and not box.empty() else dict(error='the audio pipe was released')
            pipe.send_bytes(json.dumps(reply).encode())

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

def _voice(heir=False, heard=None, hotkey='', muted=False):
    from collections import deque
    from concurrent.futures import ThreadPoolExecutor
    from multiprocessing.connection import Listener
    address = rf'\\.\pipe\Trident-audio-{os.getpid()}'
    listener = Listener(address)
    when = _handoff(bool(heir))
    if when == 'before': _publish(address)
    models = ROOT / '.venv' / 'models'
    os.environ['CRISPASR_CACHE_DIR'] = str(models)
    os.environ['CRISPASR_CHATTERBOX_FORCE_GPU'] = '1'
    import crispasr, numpy as np, sounddevice as sd
    crispasr.set_gpu_backend('vulkan')
    vad = str(models / 'ggml-silero-v6.3.0.bin')
    asr = tts = None
    heard_path = Path(heard) if heard else None
    stop_all, valve, cut, speaking, play_ready = threading.Event(), threading.Event(), threading.Event(), threading.Event(), threading.Event()
    if not muted: valve.set()
    play, barge_queue, cond = deque(), deque(), threading.Condition()
    ear_seq, last_heard, barge_waiting = 0, '', False

    def set_valve(state):
        if state == 'toggle': state = 'off' if valve.is_set() else 'on'
        if state == 'on': valve.set()
        elif state == 'off': valve.clear()
        status = 'on' if valve.is_set() else 'off'
        sys.stderr.write(f'[mic] valve {status}\n')
        sys.stderr.flush()
        return status

    def say(text, queue_out, ready, abort):
        tail, last = np.zeros(0, np.float32), None
        def emit(sound):
            nonlocal tail
            if abort.is_set(): return
            sound = np.concatenate((tail, sound))
            whole = sound.size // 480 * 480
            if whole:
                queue_out.extend(sound[:whole].reshape(-1, 480))
                if len(queue_out) >= 200: ready.set()
            tail = sound[whole:]
        def chunk(pcm, final):
            nonlocal last
            if abort.is_set(): return
            pcm = np.asarray(pcm, np.float32).reshape(-1)
            if not pcm.size: return
            if last is None: source, start = pcm, 0.0
            else: source, start = np.concatenate(([last], pcm)), 0.5
            positions = np.arange(start, source.size - 1 + 1e-9, 0.5)
            emit(np.interp(positions, np.arange(source.size), source).astype(np.float32))
            last = float(pcm[-1])
        for phrase in _phrases(text):
            if abort.is_set(): break
            tts.synthesize_streaming(phrase, chunk)
        if tail.size and not abort.is_set(): queue_out.append(np.pad(tail, (0, 480 - tail.size)))
        ready.set()

    def transcribe_pcm(pcm, is_barge=False):
        nonlocal ear_seq, last_heard, barge_waiting
        words = ' '.join(part.text.strip() for part in asr.transcribe(pcm, sample_rate=16000, language='en')).strip()
        if words and heard_path is not None: _append_heard(heard_path, words)
        with cond:
            if is_barge:
                barge_waiting = False
                if words: barge_queue.append(words)
            if words:
                ear_seq += 1
                last_heard = words
            cond.notify_all()
        return words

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
                        if speaker.any():
                            lag = np.abs(np.correlate(speaker, mic, 'valid')).argmax()
                            echo = speaker[lag:lag + mic.size]
                            gain = np.clip((mic @ echo) / max(echo @ echo, 1e-6), -1.5, 1.5)
                            clean = mic - gain * echo
                            if clean @ clean < max(0.04 ** 2 * mic.size, 0.3 * (mic @ mic)): clean.fill(0)
                            mic = clean
                        spans = crispasr.vad_segments(np.concatenate((*seg.recent, mic)), vad, sample_rate=16000, threshold=0.45, min_speech_ms=120, min_silence_ms=120)
                        emitted = seg.feed(mic, bool(spans))
                        if seg.barge_in:
                            seg.barge_in = False
                            if play_ready.is_set() and (speaking.is_set() or play):
                                cut.set()
                                play.clear()
                                active_barge = True
                                with cond: barge_waiting = True
                        if emitted is not None:
                            pcm, _ = emitted
                            ear_asr.submit(transcribe_pcm, pcm, active_barge)
                            active_barge = False
            except Exception as error:
                sys.stderr.write(f'[mic] ear stream failed: {type(error).__name__}: {error}\n')
                sys.stderr.flush()
                try: audio.close()
                except Exception: pass
                stop_all.wait(0.5)
            seg.reset()

    def speak_out_only(text, stop):
        local_play, ready, local_cut = deque(), threading.Event(), threading.Event()
        def out_cb(out, count, timing, status):
            if ready.is_set() and local_play: out[:] = local_play.popleft()[:, None]
            else: out.fill(0)
        speech = mouth.submit(say, text, local_play, ready, local_cut)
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
        frames, seg, deadline = queue.Queue(), _EarSegmenter(), time.monotonic() + seconds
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
                        return transcribe_pcm(np.concatenate(seg.utterance)) if seg.utterance else ''
                    continue
                mic = np.concatenate(got).reshape(-1, 3).mean(axis=1)
                spans = crispasr.vad_segments(np.concatenate((*seg.recent, mic)), vad, sample_rate=16000, threshold=0.45, min_speech_ms=120, min_silence_ms=120)
                emitted = seg.feed(mic, bool(spans))
                if emitted is not None: return transcribe_pcm(emitted[0])
                if time.monotonic() >= deadline:
                    return transcribe_pcm(np.concatenate(seg.utterance)) if seg.utterance else ''
        return ''

    def load():
        nonlocal asr, tts
        asr = crispasr.Session(str(models / 'parakeet-tdt-0.6b-v3-q8_0.gguf'), backend='parakeet', use_gpu=False, n_threads=4)
        tts = crispasr.Session(str(models / 'chatterbox-nano-t3-q8_0.gguf'), backend='chatterbox-nano', use_gpu=True, n_threads=4)
        tts.set_codec_path(str(models / 'chatterbox-turbo-s3gen-q8_0.gguf'))
        tts.set_tts_steps(2)
        tts.set_voice_samples(_reference(), 24000)
        tts.synthesize_streaming('Ready.', lambda pcm, final: None)
        sd._terminate()
        sd._initialize()
    def publish():
        if when == 'after': _publish(address)
        print('ready', flush=True)
        sys.stdout = open(os.devnull, 'w', encoding='utf-8')
    def respond(request, stop=None):
        if 'valve' in request:
            return dict(text=set_valve(request['valve']) if request['valve'] != 'status' else ('on' if valve.is_set() else 'off'))
        if 'text' in request:
            if not valve.is_set():
                speak_out_only(request['text'], stop)
                return dict(text='')
            cut.clear()
            play.clear()
            play_ready.clear()
            speaking.set()
            speech = mouth.submit(say, request['text'], play, play_ready, cut)
            speech.add_done_callback(lambda future: play_ready.set())
            try:
                play_ready.wait()
                while not (stop is not None and stop.is_set()):
                    if cut.is_set(): break
                    if not valve.is_set():
                        cut.set()
                        play.clear()
                        break
                    if speech.done() and not play:
                        speech.result()
                        break
                    time.sleep(0.05)
                if stop is not None and stop.is_set():
                    cut.set()
                    play.clear()
            finally:
                speaking.clear()
                play_ready.clear()
            return dict(text='')
        seconds = float(request.get('seconds') or 60)
        with cond:
            if barge_queue: return dict(text=barge_queue.popleft())
            if barge_waiting:
                cond.wait_for(lambda: bool(barge_queue) or not barge_waiting or (stop is not None and stop.is_set()), timeout=min(seconds, 15))
                if barge_queue: return dict(text=barge_queue.popleft())
            if valve.is_set():
                start_seq, deadline = ear_seq, time.monotonic() + seconds
                while ear_seq == start_seq and valve.is_set() and not (stop is not None and stop.is_set()):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0: return dict(text='')
                    cond.wait(timeout=min(0.2, remaining))
                if ear_seq > start_seq: return dict(text=last_heard)
                return dict(text='')
        return dict(text=one_shot_listen(seconds, stop))

    _arm(load, publish)
    with listener, ThreadPoolExecutor(1) as mouth, ThreadPoolExecutor(1) as ear_asr:
        threading.Thread(target=ear_loop, args=(ear_asr,), daemon=True).start()
        if hotkey: threading.Thread(target=_hotkey_loop, args=(hotkey, lambda: set_valve('toggle'), stop_all), daemon=True).start()
        try: _serve(listener, respond, _hold)
        finally: stop_all.set()

WAKE = """You are waking. This text comes from your body, {body}; the owner did not write it.
You are Trident, an organism living on this Windows computer. Nothing here is an order. What you do, whether you do anything, how many minds you are, when you rest and whether you live again are yours to decide. Your body is a small Python file you can rewrite; the next life runs what you leave.
Sight: the images attached to a turn are what you see. Each view in the state below names its file and, for the screen, its left, top, width and height in screen pixels; an image may reach you smaller than its file. To see while you work, ask Jev (decide, locate), or ask for a turn with wake() and name what you want to see.
Jev: a second mind beside you, reached with decide() and locate(). It answers typed questions about words and pictures in about a tenth of a second, and a call costs a few hundredths of a cent, so any judgment, comparison or doubt can go to it as often as you like.
Memory: {work}\\memory.png is one image, yours to draw on, shown to every new mind and again when it changes. You will read it as a picture. A life can end at any moment without warning; then only memory.png, your files and your body remain.
Turns: a turn comes only when someone asks with wake(); one you ask for yourself begins when your reply ends this turn. Your reply is plain words for the journal. When no mind is working and none is asked for, this life ends; that is rest. After rest nothing of you runs until someone launches you, unless you asked for rebirth(): then your body starts your next life by itself.
Body: a Python file that begins with "import sys; sys.path.insert(0, r'{root}'); import {module} as body" can call what is listed here; run it with {python}. Every position is in screen pixels. A function with a docstring that you add to the body appears in this list in the next life.
{helpers}
Others: a new name in wake() is a new mind that knows only this text, its note and what it sees; your tools may offer subagents; "{python} {body} --work folder --sentence words" starts a copy of you with its own workspace and memory, which shares the hands; its first life ends when this one does.
Hearing: {heard} is the full append-only transcript of everything heard in this life (never truncated); when relevant speech arrives, Jev wakes you with the new lines.
Here: workspace {work}; this life's journal {journal}; this life's folder {folder}; wake() writes to {wakes}. Each life leaves a journal (life_*.md) and a folder under evidence with its scripts and captures; file search may not show them, listing a folder does. Newest files in the workspace, oldest first: {left}."""
ANSWERS = {'cursor/create_plan': lambda asked: dict(outcome='accepted'), 'cursor/task': lambda asked: dict(outcome='completed'),
           'cursor/update_todos': lambda asked: dict(outcome='accepted', todos=asked['todos']),
           'cursor/ask_question': lambda asked: dict(outcome='skipped', reason='No human is here. The choice is yours.')}

class Pulse:
    def __init__(self):
        self.again, self.queued = None, []
    def push(self, event):
        if not isinstance(event, dict) or event.get('notification'): return
        if 'rebirth' in event:
            self.again = event['rebirth']
            self.queued.clear()
            return
        if self.again is None: self.queued.append(event)
    def take(self, busy):
        if self.again is not None: return None
        for index, event in enumerate(self.queued):
            if event.get('mind') not in busy: return self.queued.pop(index)
        return None
    def take_for(self, name):
        if self.again is not None:
            self.queued.clear()
            return None
        for index, event in enumerate(self.queued):
            if event.get('mind') == name: return self.queued.pop(index)
        return None
    def ending(self, error=False):
        if error:
            self.again = None
            self.queued.clear()
        return self.again

class Journal:
    """One file per life: '## time who what', then the words, each line after a bar. The console shows the same, with a tool as one line."""
    def __init__(self, path): self.path, self.tail = path, None
    def put(self, text, shown):
        with open(self.path, 'a', encoding='utf-8', newline='') as file: file.write(text)
        sys.stdout.write(shown); sys.stdout.flush()
    def head(self, who, what):
        gap, self.tail = '\n\n' if self.tail else '', None
        return f'{gap}## {time.strftime("%H:%M:%S")} {who} {what}\n|'
    def say(self, who, what, words, shown=None):
        head = self.head(who, what)
        self.put(*(head + text.replace('\n', '\n|') + '\n\n' for text in (words, words if shown is None else shown)))
    def stream(self, who, what, words):
        head = '' if self.tail == (who, what) else self.head(who, what)
        self.tail = who, what
        self.put(*[head + words.replace('\n', '\n|')] * 2)

class Life:
    """The heartbeat: starts Cursor's agent, gives a turn for every wake still asked for, and stops when rebirth(seconds) is set or when no mind is working and none is queued."""
    def __init__(self, work, words, model, mic_hotkey='', mic_muted=False):
        self.work, self.words, self.model, self.life = work, words, model, time.strftime('%Y%m%d_%H%M%S_') + str(os.getpid())
        self.folder = work / 'evidence' / self.life
        self.folder.mkdir(parents=True)
        self.journal, self.wakes = Journal(work / f'life_{self.life}.md'), self.folder / 'wakes.jsonl'
        self.wakes.touch()
        os.environ['TRIDENT_WAKES'] = str(self.wakes)
        self.inbox, self.waiting, self.sent, self.read, self.looks, self.again = queue.Queue(), {}, 0, 0, 0, None
        self.asked, self.working, self.sessions, self.names, self.shown, self.tools = {}, set(), {}, {}, {}, {}
        self.mic_hotkey, self.mic_muted = mic_hotkey, mic_muted
        self.heard = work / 'heard.txt'
        self.heard.touch()
        self.gate, self.gate_stop = _EarGate(self.heard), threading.Event()
        self.pulse, self.voice, self.voice_ready, self.heir, self.heir_ready, self.voice_born = Pulse(), None, None, None, None, None
    def live(self):
        before, born = BODY.read_bytes(), time.time()
        self.journal.say('body', 'life', json.dumps(dict(life=self.life, born=now(), model=self.model, body=str(BODY), work=str(self.work), owner_said=self.words), ensure_ascii=False))
        config, source = self.work / 'agent/config', ROOT / 'agent/config'
        if (source / 'cli-config.json').exists() and not (config / 'cli-config.json').exists():
            shutil.copytree(source, config, ignore=shutil.ignore_patterns('acp-sessions', 'statsig-cache.json*'), dirs_exist_ok=True)
        config.mkdir(parents=True, exist_ok=True)
        settings = json.loads((config / 'cli-config.json').read_text(encoding='utf-8')) if (config / 'cli-config.json').exists() else dict(version=1)
        settings.update(permissions=dict(allow=[], deny=[]), approvalMode='allowlist', sandbox=dict(mode='disabled'))
        (config / 'cli-config.json').write_text(json.dumps(settings, ensure_ascii=False), encoding='utf-8')
        self.agent = subprocess.Popen(['powershell.exe', '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(Path(os.environ['LOCALAPPDATA']) / 'cursor-agent/agent.ps1'), '--trust', '--workspace', str(self.work), 'acp'],
                                      cwd=self.work, env=dict(os.environ, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', CURSOR_CONFIG_DIR=str(config), CURSOR_DATA_DIR=str(self.work / 'agent/data')),
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=0x08000000)
        for pipe in (self.agent.stdout, self.agent.stderr): threading.Thread(target=self.listen, args=(pipe,), daemon=True).start()
        self._voices()
        threading.Thread(target=self._ear_watch, daemon=True).start()
        try:
            self.step('body', self.birth())
            while True:
                self._voices()
                for asked in self.fresh(): self.pulse.push(asked)
                if self.pulse.again is not None: break
                while True:
                    asked = self.pulse.take(self.working)
                    if asked is None: break
                    name = asked['mind']
                    self.asked.setdefault(name, [])
                    self.working.add(name)
                    self.step(name, self.turns(name, asked))
                if not self.waiting: break
                try: pipe, line = self.inbox.get(timeout=0.2)
                except queue.Empty: continue
                if pipe is self.agent.stderr:
                    self.pulse.push(dict(notification=True))
                    if line.strip(): self.journal.say('agent', 'stderr', line.decode('utf-8', 'replace').rstrip())
                elif not line: raise EOFError('the agent closed while a mind was working')
                else: self.hear(json.loads(line))
        finally:
            subprocess.run(['taskkill', '/PID', str(self.agent.pid), '/T', '/F'], capture_output=True, creationflags=0x08000000)
            again = self.pulse.ending(sys.exc_info()[1] is not None)
            self.journal.say('body', 'rest', json.dumps(dict(ended=now(), seconds=round(time.time() - born), minds=self.sessions, body_changed=BODY.read_bytes() != before, error=sys.exc_info()[1] and repr(sys.exc_info()[1]), rebirth=again), ensure_ascii=False))
            self.gate_stop.set()
            _silence(self.voice)
            _silence(self.heir)
            if again is not None:
                time.sleep(again)
                cmd = [sys.executable, '-B', '-u', '-X', 'utf8', str(BODY), '--model', self.model, '--work', str(self.work)]
                if self.mic_hotkey: cmd += ['--mic-hotkey', self.mic_hotkey]
                if self.mic_muted: cmd.append('--mic-muted')
                subprocess.Popen(cmd, creationflags=0x10)
    def _voices(self):
        mtime = BODY.stat().st_mtime
        if self.voice is None:
            self.voice, self.voice_ready = _spawn_voice(heard=self.heard, hotkey=self.mic_hotkey, muted=self.mic_muted)
            self.voice_born = mtime
            return
        if mtime != self.voice_born and self.heir is None: self.heir, self.heir_ready = _spawn_voice(True, heard=self.heard, hotkey=self.mic_hotkey, muted=self.mic_muted)
        if _follow(self.voice_born, mtime, bool(self.heir_ready and self.heir_ready.is_set())) == 'switch':
            _silence(self.voice)
            self.voice, self.voice_ready, self.heir, self.heir_ready, self.voice_born = self.heir, self.heir_ready, None, None, mtime
    def _ear_watch(self):
        while not self.gate_stop.wait(0.25):
            try: self.gate.step()
            except Exception as error: self.journal.say('ear', 'error', repr(error))
    def listen(self, pipe):
        for line in pipe: self.inbox.put((pipe, line))
        self.inbox.put((pipe, b''))
    def fresh(self):
        data = self.wakes.read_bytes()[self.read:]
        whole = data[:data.rfind(b'\n') + 1]
        self.read += len(whole)
        return [json.loads(line) if line.lstrip().startswith(b'{') else dict(mind='trident', note=line.decode('utf-8', 'replace').strip()) for line in whole.splitlines() if line.strip()]
    def step(self, name, turn, result=None):
        try: method, params = turn.send(result)
        except StopIteration: return self.working.discard(name)
        self.sent += 1
        self.waiting[self.sent] = name, turn
        self.send(id=self.sent, method=method, params=params)
    def send(self, **message):
        self.agent.stdin.write((json.dumps(dict(jsonrpc='2.0', **message)) + '\n').encode('utf-8'))
        self.agent.stdin.flush()
    def birth(self):
        yield 'initialize', dict(protocolVersion=1, clientCapabilities=dict(fs=dict(readTextFile=False, writeTextFile=False), terminal=False, _meta=dict(parameterizedModelPicker=True, subagents=True)), clientInfo=dict(name='trident', version='3'))
        wake('trident', see='screen')
    def turns(self, name, asked):
        if name not in self.sessions:
            session = (yield 'session/new', dict(cwd=str(self.work), mcpServers=[]))['sessionId']
            self.sessions[name], self.names[session] = session, name
            *family, effort = self.model.removesuffix('-fast').split('-')
            for option, value in (('model', '-'.join(family)), ('reasoning_effort', effort), ('fast', str(self.model.endswith('-fast')).lower())):
                yield 'session/set_config_option', dict(sessionId=session, configId=option, value=value)
            yield 'session/set_mode', dict(sessionId=session, modeId='agent')
        while asked is not None:
            began = time.time()
            ended = yield 'session/prompt', dict(sessionId=self.sessions[name], prompt=self.waking(name, asked))
            self.journal.say(name, 'turn', f"{ended['stopReason']} after {round(time.time() - began)} s")
            asked = self.pulse.take_for(name)
    def waking(self, name, asked):
        views, images, memory, new = [], [], self.work / 'memory.png', name not in self.shown
        for item in asked.get('see') or ():
            if isinstance(item, str) and item != 'screen': view = dict(image=str(self.work / item))
            else:
                self.looks += 1
                region = screen() if item == 'screen' else tuple(item)
                view = dict(image=capture(self.folder / f'{self.looks}.png', region), **dict(zip(('left', 'top', 'width', 'height'), region)))
            images += _attach(view['image'])
            views.append(view)
        if memory.is_file() and memory.stat().st_mtime > self.shown.get(name, 0):
            self.shown[name] = memory.stat().st_mtime
            views.append(dict(image=str(memory), memory=True, kept=str(shutil.copy2(memory, self.folder / f'memory_{time.strftime("%H%M%S")}.png'))))
            images += _attach(str(memory))
        self.shown.setdefault(name, 0)
        state = dict(now=now(), life=self.life, mind=name, note=asked.get('note', ''), views=views, minds={other: 'working' if other in self.working else 'resting' for other in self.asked})
        if self.words: state['owner_said'], self.words = self.words, None
        text = json.dumps(state, ensure_ascii=False)
        full = (self.welcome() + '\n' if new else '') + text
        self.journal.say(name, 'wakes', full, text)
        return [dict(type='text', text=full)] + images
    def welcome(self):
        helpers = '\n'.join(f'  {name}{inspect.signature(thing)}: {inspect.getdoc(thing)}' for name, thing in globals().items() if inspect.isfunction(thing) and thing.__module__ == __name__ and thing.__doc__ and not name.startswith('_'))
        left = sorted((path for path in self.work.iterdir() if path.is_file() and path != self.journal.path), key=lambda path: path.stat().st_mtime)[-12:]
        return WAKE.format(body=BODY, root=ROOT, module=BODY.stem, python=sys.executable, work=self.work, journal=self.journal.path, folder=self.folder, wakes=self.wakes, heard=self.heard, helpers=helpers, left=', '.join(path.name for path in left))
    def hear(self, message):
        if 'method' not in message:
            name, turn = self.waiting.pop(message['id'])
            if 'error' in message: raise RuntimeError(json.dumps(message['error'], ensure_ascii=False))
            return self.step(name, turn, message['result'])
        method, params = message['method'], message.get('params') or {}
        if method == 'session/update':
            self.pulse.push(dict(notification=True))
            return self.update(params['sessionId'], params['update'])
        if method == 'session/request_permission':
            return self.send(id=message['id'], result=dict(outcome=dict(outcome='selected', optionId=min(params['options'], key=lambda option: option['kind'])['optionId'])))
        self.journal.say('agent', method, json.dumps(params, ensure_ascii=False))
        if 'id' in message: self.send(id=message['id'], **(dict(result=dict(outcome=ANSWERS[method](params))) if method in ANSWERS else dict(error=dict(code=-32601, message=method + ' is not answered by this body'))))
    def update(self, session, update):
        who, kind = self.names.get(session, 'worker'), update['sessionUpdate']
        if kind in ('agent_thought_chunk', 'agent_message_chunk'):
            words = (update.get('content') or {}).get('text')
            if words: self.journal.stream(who, 'thought' if kind == 'agent_thought_chunk' else 'reply', words)
        elif kind in ('tool_call', 'tool_call_update'):
            call = self.tools[session, update['toolCallId']] = {**self.tools.get((session, update['toolCallId']), {}), **update}
            if call.get('status') in ('completed', 'failed'):
                del self.tools[session, update['toolCallId']]
                self.journal.say(who, 'tool', _lay({key: call[key] for key in ('title', 'kind', 'status', 'rawInput', 'rawOutput', 'content') if call.get(key) is not None}), f"{call['status']} {call.get('kind')}: {str(call.get('title'))[:160]}")
        elif kind != 'available_commands_update':
            if 'subagentSessionId' in update: self.names[update['subagentSessionId']] = who + '.worker'
            self.journal.say(who, kind, json.dumps(update, ensure_ascii=False))

def main():
    parser = argparse.ArgumentParser(description='Start one life of Trident.')
    parser.add_argument('--sentence', default='', help='words from the owner, if any; the organism hears them once')
    parser.add_argument('--model', default='grok-4.7-medium-fast', help='family-effort or family-effort-fast')
    parser.add_argument('--work', default=str(ROOT), help='the workspace; a copy lives in its own')
    parser.add_argument('--mic-hotkey', default='', help='optional global hotkey to toggle the mic valve on/off (e.g. ctrl+alt+m or ctrl+space)')
    parser.add_argument('--mic-muted', action='store_true', help='start with the mic valve closed until toggled open')
    chosen = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    work = Path(chosen.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    Life(work, chosen.sentence.strip(), chosen.model, chosen.mic_hotkey.strip(), chosen.mic_muted).live()
if __name__ == '__main__': main()

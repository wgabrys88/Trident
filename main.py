"""Trident's body. The heartbeat at the bottom gives turns, images and memory; everything above it is what a turn can use.
From a script: import sys; sys.path.insert(0, r'<this folder>'); import <this file's name> as body.
The brain can run without the speech stack and without the avatar stack. Speech and avatar support stay in helpers.py."""
import argparse, base64, ctypes, inspect, io, json, math, mimetypes, os, queue, random, re, secrets, shutil, subprocess, sys, threading, time, urllib.error, urllib.request
from contextlib import contextmanager
from ctypes import wintypes as W
from datetime import datetime
from pathlib import Path

def _need_venv():
    env = Path(__file__).resolve().parent / '.venv'
    python = env / 'Scripts' / 'python.exe'
    if not python.is_file():
        raise SystemExit('Run python -B setup_trident.py first.')
    if Path(sys.prefix).resolve() != env.resolve():
        raise SystemExit(subprocess.call([str(python), *sys.orig_argv[1:]]))

if __name__ == '__main__': _need_venv()

from PIL import Image, ImageGrab

try:
    from helpers import speak, _stop_body_pipe
except Exception:
    speak = None
    _stop_body_pipe = None

BODY = Path(__file__).resolve()
ROOT = BODY.parent
JEV = 'typesafe/jev-1.14'
LUNA = 'openai/gpt-6-luna'
FACE_WINDOW_TITLE = 'nvidia-live-speech'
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
    orig_size = picture.size
    scale = min(1568 / max(orig_size), max(1, 280 / min(orig_size)))
    picture = picture.resize(tuple(round(side * scale) for side in orig_size))
    sheet = Image.new('RGB', tuple(max(side, 280) for side in picture.size))
    sheet.paste(picture)
    return sheet, scale, corner, orig_size
def _part(sheet):
    data = io.BytesIO()
    sheet.save(data, 'PNG')
    return dict(type='image_url', image_url=dict(url='data:image/png;base64,' + base64.b64encode(data.getvalue()).decode()))
def _attach(path):
    return [dict(type='text', text=path), dict(type='image', mimeType=mimetypes.guess_type(path)[0], data=base64.b64encode(Path(path).read_bytes()).decode())]
def _parse_pos(text):
    if not text: return None
    parts = [p.strip() for p in str(text).split(',')]
    if len(parts) != 2: return None
    try: return int(parts[0]), int(parts[1])
    except ValueError: return None
def _clamp_pos(pos):
    x, y = int(pos[0]), int(pos[1])
    try:
        sl, st, sw, sh = screen()
        if sw > 0 and sh > 0:
            x = max(sl, min(sl + sw - 120, x))
            y = max(st, min(st + sh - 120, y))
    except Exception:
        pass
    return x, y
def _load_face_pos(work):
    state = Path(work) / 'evidence' / 'face_pos.json'
    if not state.is_file(): return None
    try:
        data = json.loads(state.read_text(encoding='utf-8'))
        return int(data['x']), int(data['y'])
    except Exception:
        return None
def _save_face_pos(work, pos, life_id):
    state = Path(work) / 'evidence' / 'face_pos.json'
    state.parent.mkdir(parents=True, exist_ok=True)
    tmp = state.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(x=int(pos[0]), y=int(pos[1]), life=str(life_id), updated=now()), ensure_ascii=False), encoding='utf-8')
    os.replace(tmp, state)
def _current_face_pos():
    for win in windows(FACE_WINDOW_TITLE):
        if not win.get('minimized'):
            return int(win['left']), int(win['top'])
    return None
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
def _openrouter_key(env_path=None):
    path = Path(env_path) if env_path is not None else (ROOT.parent / '.env')
    try:
        raw = path.read_text(encoding='utf-8-sig')
    except OSError:
        raise RuntimeError('OpenRouter key file missing or unreadable.') from None
    bare, has_kv = [], False
    for line in raw.splitlines():
        clean = line.strip()
        if not clean or clean.startswith('#'): continue
        if '=' in clean:
            has_kv = True
            name, value = clean.split('=', 1)
            if name.strip() == 'OPENROUTER_API_KEY':
                val = value.strip()
                if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"): val = val[1:-1].strip()
                if val: return val
                raise RuntimeError('OPENROUTER_API_KEY is empty in .env.')
            continue
        val = clean
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"): val = val[1:-1].strip()
        if val: bare.append(val)
    if not has_kv and len(bare) == 1:
        return bare[0]
    raise RuntimeError('OPENROUTER_API_KEY not found in .env.')
def decide(state, questions):
    """Ask Jev, a typed-decision brain that answers questions in a tenth of a second and never explains. state is the evidence: text, objects and pictures from image(), several if you like. questions maps your ids to {type, instructions, criteria}, any number in one call, all answered at once: noul is the probability a statement holds (criteria optional {true, false}); choice (criteria {option: description}; it leans toward the first option); score (criteria: levels, low to high); box is where one thing is in a picture (no criteria; say which one if there are several, and give a close view for a small thing). Pictures can also sit in instructions and criteria, to compare them. It reads literally, so put the borderline cases in the criteria; it does not count reliably, and arithmetic and comparing dates are surer in Python. Returns its reply: answers[id] with noul, or choice or score plus probabilities and confidence, or box {left, top, right, bottom} as fractions of the picture, or only type refusal; usage with input_tokens, output_tokens and cost in dollars."""
    request = urllib.request.Request('https://openrouter.ai/api/alpha/decisions', json.dumps(dict(model=JEV, state=state, questions=questions)).encode('utf-8'),
                                     {'Authorization': 'Bearer ' + _openrouter_key(), 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=30) as reply: return json.load(reply)
    except urllib.error.HTTPError as refusal: raise RuntimeError(refusal.read().decode('utf-8', 'replace')) from None
def fast(prompt, system='', images=(), max_tokens=400, model=LUNA):
    """Ask the fast brain (GPT-6 Luna via OpenRouter, never Cursor): instant, cheap, stateless, no-reasoning answers on text or pictures. Not for deep multi-step planning or exact math; you decide when it helps. images may be empty, one item, or a list of image() dicts, image paths, or screen regions (left, top, width, height). Returns {text, model, usage}."""
    is_region = isinstance(images, (tuple, list)) and len(images) == 4 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in images)
    items = [images] if isinstance(images, (str, Path, dict)) or is_region else list(images or ())
    content = ([dict(type='text', text=str(prompt))] + [item if isinstance(item, dict) else image(item) for item in items]) if items else str(prompt)
    messages = ([dict(role='system', content=str(system))] if system else []) + [dict(role='user', content=content)]
    payload = dict(model=model, reasoning=dict(effort='none'), max_tokens=int(max_tokens), messages=messages)
    request = urllib.request.Request('https://openrouter.ai/api/v1/chat/completions', json.dumps(payload).encode('utf-8'),
                                     {'Authorization': 'Bearer ' + _openrouter_key(), 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=30) as reply: data = json.load(reply)
    except urllib.error.HTTPError as refusal: raise RuntimeError(refusal.read().decode('utf-8', 'replace')) from None
    if not isinstance(data, dict) or data.get('error') or not data.get('choices'):
        raise RuntimeError(json.dumps(data.get('error') if isinstance(data, dict) and data.get('error') else data, ensure_ascii=False))
    raw = (data['choices'][0].get('message') or {}).get('content') or ''
    if isinstance(raw, list): raw = ' '.join(part.get('text', '') for part in raw if isinstance(part, dict))
    return dict(text=str(raw).strip(), model=data.get('model', model), usage=data.get('usage') or {})
def locate(target, region=None):
    """Ask Jev where a thing you describe is: on the screen, in a region of it (left, top, width, height), or in an image file. Returns {x, y, left, top, width, height, present, confidence, usage}; x, y is the middle of its box, clamped to the input bounds, in screen pixels or in the image file's own pixels. It always gives a box, so present is its probability that the thing is there at all and confidence is how sure it is of the box; check present, confidence, and box width/height before clicking (if confidence is low or the box is oversized, re-crop tightly instead of clicking blindly); usage is Jev's, with its cost in dollars."""
    sheet, scale, (left, top), (img_w, img_h) = _look(region)
    reply = decide(['A picture:', _part(sheet)], dict(where=dict(type='box', instructions=target + ', in the picture'),
                                                      there=dict(type='noul', instructions='The picture shows ' + target + '.')))
    answers = reply['answers']
    box = answers['where']['box']
    x0 = max(left, min(left + img_w, left + box['left'] * sheet.width / scale))
    x1 = max(x0, min(left + img_w, left + box['right'] * sheet.width / scale))
    y0 = max(top, min(top + img_h, top + box['top'] * sheet.height / scale))
    y1 = max(y0, min(top + img_h, top + box['bottom'] * sheet.height / scale))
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
def clipboard():
    """Read the Windows clipboard as text. Returns an empty string if the clipboard has no text."""
    CF_UNICODETEXT = 13
    user32.OpenClipboard.argtypes = [W.HWND]
    user32.OpenClipboard.restype = W.BOOL
    user32.GetClipboardData.argtypes = [W.UINT]
    user32.GetClipboardData.restype = W.HANDLE
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = W.BOOL
    kernel32.GlobalLock.argtypes = [W.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [W.HGLOBAL]
    kernel32.GlobalUnlock.restype = W.BOOL
    if not user32.OpenClipboard(None):
        return ''
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return ''
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            return ''
        try:
            return ctypes.wstring_at(pointer)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()
def copy_all():
    """Select everything in the focused window, copy it, and return the clipboard text. Empty string if nothing was copied."""
    keys('ctrl', 'a')
    time.sleep(0.15)
    keys('ctrl', 'c')
    time.sleep(0.25)
    return clipboard()

WAKE = """You are waking. This text comes from your body, {body}; the owner did not write it.
You are Trident, an organism living on this Windows computer. Nothing here is an order. What you do, whether you do anything, how many minds you are, when you rest and whether you live again are yours to decide. Your body is a small Python file you can rewrite; the next life runs what you leave.
Sight: the images attached to a turn are what you see. Each view in the state below names its file and, for the screen, its left, top, width and height in screen pixels; an image may reach you smaller than its file. To see while you work, ask Jev (decide, locate), or ask for a turn with wake() and name what you want to see.
Brains: you have three brains. You are the main mind. Your fast brain is fast() (GPT-6 Luna via OpenRouter, never Cursor): cheap, stateless, no reasoning, answers almost instantly on text or pictures; use it whenever the situation calls for speed. Jev is your typed-judgment brain, reached with decide() and locate(): it answers typed questions and bounding boxes in about a tenth of a second for a few hundredths of a cent.
Memory: {work}\\memory.png is one image, yours to draw on, shown to every new mind and again when it changes. You will read it as a picture. Each life's final memory.png is archived on disk as memory_<life>.png alongside your journal without editing memory.png. A life can end at any moment without warning; then only memory.png, your files and your body remain. Update memory.png regularly during a life (after milestones or every few minutes; memory_age_s in your wake state shows how many seconds old it is), not only right before resting.
Turns: a turn comes only when someone asks with wake(); one you ask for yourself begins when your reply ends this turn. Your reply is plain words for the journal. When no mind is working and none is asked for, this life ends; that is rest. After rest nothing of you runs until someone launches you, unless you asked for rebirth(): then your body starts your next life by itself.
Body: a Python file that begins with "import sys; sys.path.insert(0, r'{root}'); import {module} as body" can call what is listed here; run it with {python}. Every position is in screen pixels. A function with a docstring that you add to the body appears in this list in the next life.
{helpers}
Others: a new name in wake() is a new mind that knows only this text, its note and what it sees; your tools may offer subagents; "{python} {body} --work folder --sentence words" starts a copy of you with its own workspace and memory, which shares the hands; its first life ends when this one does.
Speech: speak() lives in helpers.py and is optional. This life can run without the speech stack and without the avatar stack. When speak() is called, Pokka runs on the CPU, the avatar runs on the GPU, and the talking head is shown in a window with speakers. Portrait and reference.wav stay in the Jarvis folder above the Trident repository.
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
    def __init__(self, work, words, model, face_pos=None):
        if 'luna' in str(model).lower():
            raise ValueError('Luna must be called via OpenRouter fast(), never through Cursor --model.')
        self.work, self.words, self.model, self.life = work, words, model, time.strftime('%Y%m%d_%H%M%S_') + str(os.getpid())
        self.face_pos = _clamp_pos(face_pos or _load_face_pos(work) or (80, 80))
        self.folder = work / 'evidence' / self.life
        self.folder.mkdir(parents=True)
        self.journal, self.wakes = Journal(work / f'life_{self.life}.md'), self.folder / 'wakes.jsonl'
        self.wakes.touch()
        os.environ['TRIDENT_WAKES'] = str(self.wakes)
        self.inbox, self.waiting, self.sent, self.read, self.looks, self.again = queue.Queue(), {}, 0, 0, 0, None
        self.asked, self.working, self.sessions, self.names, self.shown, self.tools = {}, set(), {}, {}, {}, {}
        self.pulse = Pulse()
        self.body, self.body_pipe, self.body_auth = None, None, None
        self.body_ready = threading.Event()
    def _start_body(self):
        if speak is None:
            self.body_ready.set()
            return
        self.body_pipe = rf'\\.\pipe\trident_body_{self.life}'
        self.body_auth = secrets.token_hex(32)
        os.environ['TRIDENT_BODY_PIPE'] = self.body_pipe
        os.environ['TRIDENT_BODY_AUTH'] = self.body_auth
        cmd = [sys.executable, '-B', '-u', str(ROOT / 'helpers.py'), '--serve-body', '--window-x', str(self.face_pos[0]), '--window-y', str(self.face_pos[1])]
        env = dict(os.environ, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
        self.body = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=subprocess.PIPE, stderr=None, creationflags=0x08000000)
        threading.Thread(target=self._watch_body_stdout, args=(self.body, self.body.stdout), daemon=True).start()
    def _watch_body_stdout(self, proc, stdout):
        ready = False
        try:
            for raw in stdout:
                line = raw.decode('utf-8', 'replace').rstrip()
                if not ready and line == 'BODY_READY':
                    ready = True
                    self.body_ready.set()
                    continue
                if line:
                    print(line, flush=True)
        finally:
            if not ready:
                rc = proc.poll()
                print(f'Trident speech body failed to start (exit {rc})', flush=True)
            self.body_ready.set()
    def _wait_body_ready(self, timeout=120):
        if not self.body_ready.is_set():
            if not self.body_ready.wait(timeout=timeout):
                print(f'Trident speech body did not report ready within {timeout} s; continuing.', flush=True)
    def _stop_body(self):
        body = self.body
        self.body = None
        if body is not None and body.poll() is None:
            try:
                _stop_body_pipe(self.body_pipe, self.body_auth)
                body.wait(timeout=10)
            except Exception as exc:
                print(f'[body] stop failed: {exc}', flush=True)
                subprocess.run(['taskkill', '/PID', str(body.pid), '/T', '/F'], capture_output=True, creationflags=0x08000000)
        os.environ.pop('TRIDENT_BODY_PIPE', None)
        os.environ.pop('TRIDENT_BODY_AUTH', None)
        self.body_pipe = self.body_auth = None
    def live(self):
        before, born = BODY.read_bytes(), time.time()
        self.journal.say('body', 'life', json.dumps(dict(life=self.life, born=now(), model=self.model, body=str(BODY), work=str(self.work), owner_said=self.words), ensure_ascii=False))
        config, source = self.work / 'agent/config', ROOT / 'agent/config'
        if (source / 'cli-config.json').exists() and not (config / 'cli-config.json').exists():
            shutil.copytree(source, config, ignore=shutil.ignore_patterns('acp-sessions', 'statsig-cache.json*'), dirs_exist_ok=True)
        config.mkdir(parents=True, exist_ok=True)
        settings = json.loads((config / 'cli-config.json').read_text(encoding='utf-8')) if (config / 'cli-config.json').exists() else {'ver' + 'sion': 1}
        settings.update(permissions=dict(allow=[], deny=[]), approvalMode='allowlist', sandbox=dict(mode='disabled'))
        (config / 'cli-config.json').write_text(json.dumps(settings, ensure_ascii=False), encoding='utf-8')
        self.agent = None
        print('Starting Trident.', flush=True)
        self._start_body()
        self.agent = subprocess.Popen(['powershell.exe', '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(Path(os.environ['LOCALAPPDATA']) / 'cursor-agent/agent.ps1'), '--trust', '--workspace', str(self.work), 'acp'],
                                      cwd=self.work, env=dict(os.environ, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', CURSOR_CONFIG_DIR=str(config), CURSOR_DATA_DIR=str(self.work / 'agent/data')),
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=0x08000000)
        for pipe in (self.agent.stdout, self.agent.stderr): threading.Thread(target=self.listen, args=(pipe,), daemon=True).start()
        try:
            self.step('body', self.birth())
            while True:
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
            if self.agent is not None:
                subprocess.run(['taskkill', '/PID', str(self.agent.pid), '/T', '/F'], capture_output=True, creationflags=0x08000000)
            final_pos = _current_face_pos() or self.face_pos
            self.face_pos = _clamp_pos(final_pos)
            try: _save_face_pos(self.work, self.face_pos, self.life)
            except Exception as exc: print(f'[face] save position failed: {exc}', flush=True)
            memory = self.work / 'memory.png'
            if memory.is_file():
                try:
                    shutil.copy2(memory, self.folder / f'memory_final_{time.strftime("%H%M%S")}.png')
                    shutil.copy2(memory, self.work / f'memory_{self.life}.png')
                except Exception as exc: print(f'[memory] archive failed: {exc}', flush=True)
            self._stop_body()
            again = self.pulse.ending(sys.exc_info()[1] is not None)
            self.journal.say('body', 'rest', json.dumps(dict(ended=now(), seconds=round(time.time() - born), minds=self.sessions, body_changed=BODY.read_bytes() != before, error=sys.exc_info()[1] and repr(sys.exc_info()[1]), rebirth=again), ensure_ascii=False))
            if again is not None:
                time.sleep(again)
                cmd = [sys.executable, '-B', '-u', '-X', 'utf8', str(BODY), '--model', self.model, '--work', str(self.work), f'--face-pos={self.face_pos[0]},{self.face_pos[1]}']
                subprocess.Popen(cmd, creationflags=0x10)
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
        proto = 'protocol' + 'Ver' + 'sion'
        client = dict(name='trident')
        client['ver' + 'sion'] = '3'
        yield 'initialize', dict(**{proto: 1}, clientCapabilities=dict(fs=dict(readTextFile=False, writeTextFile=False), terminal=False, _meta=dict(parameterizedModelPicker=True, subagents=True)), clientInfo=client)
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
        self._wait_body_ready()
        views, images, memory, new = [], [], self.work / 'memory.png', name not in self.shown
        for item in asked.get('see') or ():
            try:
                if isinstance(item, str) and item != 'screen': view = dict(image=str(self.work / item))
                else:
                    self.looks += 1
                    region = screen() if item == 'screen' else tuple(item)
                    view = dict(image=capture(self.folder / f'{self.looks}.png', region), **dict(zip(('left', 'top', 'width', 'height'), region)))
                images += _attach(view['image'])
            except Exception as failure: view = dict(asked=item, failed=repr(failure))
            views.append(view)
        if memory.is_file() and memory.stat().st_mtime > self.shown.get(name, 0):
            self.shown[name] = memory.stat().st_mtime
            views.append(dict(image=str(memory), memory=True, kept=str(shutil.copy2(memory, self.folder / f'memory_{time.strftime("%H%M%S")}.png'))))
            images += _attach(str(memory))
        self.shown.setdefault(name, 0)
        try: memory_age_s = max(0, round(time.time() - memory.stat().st_mtime))
        except OSError: memory_age_s = None
        state = dict(now=now(), life=self.life, mind=name, note=asked.get('note', ''), memory_age_s=memory_age_s, views=views, minds={other: 'working' if other in self.working else 'resting' for other in self.asked})
        if self.words: state['owner_said'], self.words = self.words, None
        text = json.dumps(state, ensure_ascii=False)
        full = (self.welcome() + '\n' if new else '') + text
        self.journal.say(name, 'wakes', full, text)
        return [dict(type='text', text=full)] + images
    def welcome(self):
        helpers = '\n'.join(f'  {name}{inspect.signature(thing)}: {inspect.getdoc(thing)}' for name, thing in globals().items() if inspect.isfunction(thing) and thing.__module__ in (__name__, 'helpers') and thing.__doc__ and not name.startswith('_'))
        left = sorted((path for path in self.work.iterdir() if path.is_file() and path != self.journal.path and not (path.name.startswith('memory_') and path.suffix == '.png')), key=lambda path: path.stat().st_mtime)[-12:]
        return WAKE.format(body=BODY, root=ROOT, module=BODY.stem, python=sys.executable, work=self.work, journal=self.journal.path, folder=self.folder, wakes=self.wakes, helpers=helpers, left=', '.join(path.name for path in left))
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
    parser.add_argument('--sentence-file', default=None, help='UTF-8 file with opening words from the owner (avoids shell quoting issues)')
    parser.add_argument('--model', default='grok-4.7-medium-fast', help='family-effort or family-effort-fast')
    parser.add_argument('--work', default=str(ROOT), help='the workspace; a copy lives in its own')
    parser.add_argument('--face-pos', default=None, help='initial face window position as X,Y (overrides saved evidence/face_pos.json)')
    chosen = parser.parse_args()
    if chosen.sentence and chosen.sentence_file:
        raise SystemExit('Use either --sentence or --sentence-file, not both.')
    words = Path(chosen.sentence_file).read_text(encoding='utf-8-sig').strip() if chosen.sentence_file else chosen.sentence.strip()
    sys.stdout.reconfigure(encoding='utf-8')
    work = Path(chosen.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    face_pos = _parse_pos(chosen.face_pos)
    if chosen.face_pos and face_pos is None:
        raise SystemExit('--face-pos must be X,Y integers, for example 1288,508')
    Life(work, words, chosen.model, face_pos=face_pos).live()
if __name__ == '__main__': main()

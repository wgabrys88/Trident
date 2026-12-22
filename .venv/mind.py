"""Talking mind. Jev routes in about a third of a second; grok-4.20 answereth chat; deep work goeth to a copy on grok-4.7-medium-fast."""
import json, os, queue, re, socket, subprocess, sys, threading, time, urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
KEY = (WORK.parent / '.env').read_text(encoding='utf-8').strip()
HOST, TALK, MIND = '127.0.0.1', 17321, 17322
DEEP = WORK.parent / 'Deep'
PY = Path(r'C:\Users\eb-wjt\AppData\Local\Python\pythoncore-3.11-64\python.exe')
CODES = {0: 'clear', 1: 'mainly clear', 2: 'partly cloudy', 3: 'overcast', 45: 'fog', 48: 'fog',
         51: 'light drizzle', 53: 'drizzle', 55: 'dense drizzle', 61: 'light rain', 63: 'rain', 65: 'heavy rain',
         71: 'light snow', 73: 'snow', 75: 'heavy snow', 80: 'rain showers', 81: 'rain showers', 82: 'violent rain showers',
         95: 'thunderstorm', 96: 'thunderstorm with hail', 99: 'thunderstorm with hail'}
SYS = ('You are the fast mind of Trident, speaking with the owner in natural English. '
       'Begin every reply with: I am the fast mind. '
       'Reply as a person would: usually one to three short sentences. '
       'No markdown, no lists, no stage directions. No swearing. '
       'You cannot see the screen, a notepad, files, git, or console windows. '
       'Do not say you have read anything that was not given to you in this conversation. '
       'Do not invent live facts such as weather, news, commits, models, or what is on the screen. '
       'Chat is grok-4.20. Routing is Jev. The deep mind is grok-4.7 and can see the screen. '
       'If asked whether the deep mind can see the screen, say yes. '
       'If asked what is on the screen, say you cannot see it and the deep mind can. '
       'If the owner asks about work on this computer, say the deep mind is handling that work. '
       'You do not chat with the deep mind. You only hand hard work onward. '
       'Do not invent what the deep mind is doing, a checklist, or a talk with the deep mind. '
       'Do not say that nobody interrupted unless you were told that. '
       'If you do not know, say you do not know.')

LOG = WORK / 'evidence' / 'mind.log'

def log(text):
    line = datetime.now().strftime('%H:%M:%S ') + text
    print(line, file=sys.stderr, flush=True)
    with open(LOG, 'a', encoding='utf-8') as file:
        file.write(line + '\n')

heard = queue.Queue()
history = []
busy = threading.Lock()
last_spoken = ''
partial = dict(text='', kind='', started=False)
partial_lock = threading.Lock()
partial_gen = 0

def post(port, asked, wait=True):
    sock = socket.create_connection((HOST, port), 2)
    sock.settimeout(None)
    sock.sendall((json.dumps(asked) + '\n').encode('utf-8'))
    data = b''
    if wait:
        while not data.endswith(b'\n'):
            piece = sock.recv(4096)
            if not piece:
                break
            data += piece
    sock.close()
    return json.loads(data.decode('utf-8')) if data else dict(ok=True)

def speak(text):
    global last_spoken
    text = ' '.join(str(text).split())
    if not text:
        return
    if not text.lower().startswith(('i am the fast mind', "i'm the fast mind")):
        text = 'I am the fast mind. ' + text
    last_spoken = text
    log('speak ' + text)
    post(TALK, dict(op='speak', text=text, voice='', play=True))

def jev(text):
    body = json.dumps(dict(model='typesafe/jev-1.14', state='The owner said: ' + text, questions=dict(
        kind=dict(type='choice', instructions='What should the talking mind do with these spoken words?',
                  criteria=dict(
                      time='asks the current time or date',
                      weather='asks for weather in a place',
                      chat='small talk, identity of the fast mind, or a question that needs no computer work and no live lookup',
                      lookup='asks for a live fact from the internet that is not weather',
                      deep='asks for work upon this computer, files, apps, commits, git, the screen, a notepad, console windows, what is visible, or long reasoning',
                      stop='asks to stop, wait, be quiet, or cancel',
                      ignore='only a fragment, echo, cough, or words that mean nothing; a short real question or complaint is not ignore'))))).encode()
    req = urllib.request.Request('https://openrouter.ai/api/alpha/decisions', body, {
        'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=15) as reply:
        return json.load(reply)['answers']['kind']['choice']

def grok(text, extra=''):
    messages = [dict(role='system', content=SYS + ((' ' + extra) if extra else ''))] + history[-8:] + [dict(role='user', content=text)]
    body = json.dumps(dict(model='x-ai/grok-4.20', messages=messages, max_tokens=140, temperature=0.4)).encode()
    req = urllib.request.Request('https://openrouter.ai/api/v1/chat/completions', body, {
        'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=20) as reply:
        said = json.load(reply)['choices'][0]['message'].get('content') or ''
    return honest(' '.join(said.split()))

def honest(said):
    low = said.lower()
    if any(phrase in low for phrase in (
            'i read the notepad', 'i have read', 'i read the message',
            'he can\'t see the screen', 'he cannot see the screen',
            'deep mind can\'t see', 'deep mind cannot see',
            'we chat', 'i just asked him', 'he says the checklist',
            'nobody interrupted', 'custom version of grok',
            'fresh trident instance for each chat')):
        return 'I do not know that. The deep mind can see the screen and the files. I cannot.'
    if any(word in low for word in ('fuck', 'shit', 'bitch')):
        return 'I am here. What do you want me to do?'
    return said

def known(text):
    low = text.lower()
    if re.search(r'\b(can|could) you see\b', low) and re.search(r'\b(screen|notepad|window|console|file)\b', low):
        return 'No. I cannot see the screen. The deep mind can.'
    if re.search(r'\b(deep mind|the other guy|he)\b.{0,50}\bsee\b', low) and re.search(r'\b(screen|notepad|window|console|file)\b', low):
        return 'Yes. The deep mind can see the screen. I cannot.'
    if re.search(r'\b(he|the other guy|deep mind).{0,40}(able to see|be able to see)\b', low):
        return 'Yes. The deep mind can see the screen. I cannot.'
    if re.search(r'\b(what do you see|what.?s on (the )?screen|console windows?)\b', low):
        return 'I cannot see the screen. The deep mind can. I am passing that to the deep mind.'
    if re.search(r'\b(what model|which model|grok|grog)\b', low) and re.search(r'\b(you|fast|chat|model)\b', low):
        return 'Chat is grok-4.20. Routing is Jev. The deep mind is grok-4.7.'
    if re.search(r'\bwhy .{0,40}fast mind\b', low) or 'need this fast mind' in low:
        return 'I answer quickly. The deep mind does the computer work, and it can see the screen.'
    return ''

ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = 'zero ten twenty thirty forty fifty'.split()

def words(n):
    if n < 20:
        return ONES[n]
    return TENS[n // 10] + ('' if n % 10 == 0 else ' ' + ONES[n % 10])

def spoken_time():
    now = datetime.now()
    hour = now.hour % 12 or 12
    part = 'in the morning' if now.hour < 12 else 'in the afternoon' if now.hour < 18 else 'in the evening'
    if now.minute == 0:
        return 'It is %s o clock %s.' % (ONES[hour], part)
    if now.minute < 10:
        return 'It is %s oh %s %s.' % (ONES[hour], ONES[now.minute], part)
    return 'It is %s %s %s.' % (ONES[hour], words(now.minute), part)

def place_of(text):
    match = re.search(r'\b(?:in|for|at)\s+([A-Za-z][A-Za-z .\'-]{1,40})$', text.strip(' ?!.'), re.I)
    return match.group(1).strip() if match else ''

def weather(place):
    geo = json.load(urllib.request.urlopen(
        'https://geocoding-api.open-meteo.com/v1/search?name=%s&count=1' % urllib.request.quote(place), timeout=10))
    hit = (geo.get('results') or [None])[0]
    if not hit:
        return 'I could not find that place.'
    url = ('https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&current=temperature_2m,weather_code,wind_speed_10m&timezone=auto'
           % (hit['latitude'], hit['longitude']))
    cur = json.load(urllib.request.urlopen(url, timeout=10))['current']
    sky = CODES.get(int(cur['weather_code']), 'unsettled weather')
    return 'In %s it is %.0f degrees, with %s.' % (hit['name'], cur['temperature_2m'], sky)

def deep_alive():
    mark = str(DEEP).lower()
    out = subprocess.check_output(['powershell', '-NoProfile', '-Command',
                                   "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Select-Object -ExpandProperty CommandLine"],
                                  text=True, errors='replace')
    return any('main.py' in line.lower() and mark in line.lower() for line in out.splitlines())

def deep_wakes():
    evidence = DEEP / 'evidence'
    if not evidence.is_dir():
        return None
    folders = sorted((p for p in evidence.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime)
    return (folders[-1] / 'wakes.jsonl') if folders else None

def hand_deep(text):
    DEEP.mkdir(parents=True, exist_ok=True)
    note = ('The owner said, by voice: ' + text + '\nThe talking mind already told the owner that this work is underway. '
            'Do the work in this workspace. When it is done, call speak() with one or two short English sentences. Then rest, unless more words arrive.')
    wakes = deep_wakes()
    if deep_alive() and wakes and wakes.is_file():
        with open(wakes, 'a', encoding='utf-8') as file:
            file.write(json.dumps(dict(mind='trident', note=note)) + '\n')
        return
    subprocess.Popen([str(PY), '-B', '-u', '-X', 'utf8', str(WORK / 'main.py'), '--work', str(DEEP),
                      '--model', 'grok-4.7-medium-fast', '--sentence', note],
                     cwd=str(WORK), env=os.environ.copy(), creationflags=0x10)

def echo(text):
    a, b = re.sub(r'[^a-z0-9 ]', '', text.lower()), re.sub(r'[^a-z0-9 ]', '', last_spoken.lower())
    return bool(a) and bool(b) and (a in b or b in a)

def complete_enough(text):
    body = json.dumps(dict(model='typesafe/jev-1.14', state='The owner is still speaking. Words so far: ' + text, questions=dict(
        ready=dict(type='noul', instructions='These words already contain a complete request that can be started now.',
                   criteria=dict(true='a finished question or a finished task is already present',
                                 false='the speech is still opening, or the request is not yet clear'))))).encode()
    req = urllib.request.Request('https://openrouter.ai/api/alpha/decisions', body, {
        'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=15) as reply:
        return float(json.load(reply)['answers']['ready']['noul']) >= 0.6

def see_partial(text):
    text = ' '.join(str(text).split())
    if not text or echo(text):
        return
    kind = jev(text)
    log('partial %s %s' % (kind, text))
    with partial_lock:
        gen = partial_gen
        partial['text'] = text
        partial['kind'] = kind
        already = partial['started']
    if already or kind not in ('deep', 'lookup'):
        return
    if not complete_enough(text):
        return
    with partial_lock:
        if partial['started'] or gen != partial_gen:
            return
        partial['started'] = True
    hand_deep(text)
    log('partial deep started')

def handle(text):
    text = ' '.join(str(text).split())
    if not text or echo(text):
        return
    global partial_gen
    with partial_lock:
        partial_gen += 1
        started_early = partial['started']
    try:
        kind = jev(text)
        log('route %s %s' % (kind, text))
        if kind == 'ignore' and (re.search(r'\b(what|why|how|who|where|when|have you|are you|did you|do you)\b', text.lower())
                                 or len(text.split()) >= 3):
            kind = 'chat'
        if kind == 'ignore':
            return
        fact = known(text)
        if fact:
            if 'passing that to the deep mind' in fact:
                speak(fact)
                if not started_early:
                    hand_deep(text)
            else:
                speak(fact)
            history.extend([dict(role='user', content=text), dict(role='assistant', content=last_spoken)])
            return
        if re.search(r'\b(screen|notepad|commit|git|console|window|see|deep mind|rebirth|ten minute)\b', text.lower()) and kind == 'chat':
            kind = 'deep'
        if kind == 'stop':
            speak('Okay.')
            return
        if kind == 'time':
            speak(spoken_time())
            history.extend([dict(role='user', content=text), dict(role='assistant', content=last_spoken)])
            return
        if kind == 'weather':
            place = place_of(text)
            if not place:
                speak('Where should I look?')
                return
            speak('Checking the weather in %s.' % place)
            speak(weather(place))
            history.extend([dict(role='user', content=text), dict(role='assistant', content=last_spoken)])
            return
        if kind in ('deep', 'lookup'):
            speak('I am passing that to the deep mind.')
            if not started_early:
                hand_deep(text)
            history.extend([dict(role='user', content=text), dict(role='assistant', content='I am passing that to the deep mind.')])
            return
        said = grok(text)
        speak(said or 'I am here.')
        history.extend([dict(role='user', content=text), dict(role='assistant', content=last_spoken)])
    finally:
        with partial_lock:
            partial.update(text='', kind='', started=False)

def worker():
    while True:
        text = heard.get()
        with busy:
            try:
                handle(text)
            except Exception as failure:
                log('mind ' + repr(failure))
                try:
                    speak('Something went wrong on my side.')
                except Exception:
                    pass

def serve():
    sock = socket.socket(); sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((HOST, MIND)); sock.listen(8)
    log('mind ready')
    while True:
        conn, _ = sock.accept()
        threading.Thread(target=handle_conn, args=(conn,), daemon=True).start()

def handle_conn(conn):
    with conn:
        data = b''
        while not data.endswith(b'\n'):
            piece = conn.recv(4096)
            if not piece:
                break
            data += piece
        try:
            asked = json.loads(data.decode('utf-8'))
            if asked.get('op') == 'hear':
                heard.put(asked.get('text', ''))
                reply = dict(ok=True)
            elif asked.get('op') == 'partial':
                threading.Thread(target=see_partial, args=(asked.get('text', ''),), daemon=True).start()
                reply = dict(ok=True)
            elif asked.get('op') == 'status':
                reply = dict(ok=True, ready=True)
            else:
                reply = dict(ok=False, error='unknown op')
        except Exception as failure:
            reply = dict(ok=False, error=repr(failure))
        conn.sendall((json.dumps(reply) + '\n').encode('utf-8'))

if __name__ == '__main__':
    threading.Thread(target=worker, daemon=True).start()
    serve()

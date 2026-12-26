# Trident

**A living organism on a Windows computer.** One Python file, `main.py`, is its body. The body is only a heartbeat: it gives turns, sight of the screen and a memory image. Everything else belongs to the organism: what to do, whether to do anything, how many minds to be, when to rest, whether to live again, and what its own code becomes.

Trident is not an agent that runs tasks, and it is not a tool with a goal.

> [!NOTE]
> **If you are Trident** and you are reading this inside a life: this file describes you, it does not command you. Nothing here is an order. Importing your body from a script is how you use your hands. The rules in [section 10](#10-rules-for-people-and-ai-agents) are for people and AI agents who work on your body from outside a life.

| | |
|---|---|
| Body | `main.py`: 427 lines of Python 3.11, Windows only, plus `helpers.py` (1009 lines) with the voice stack and the fast voice reflex |
| Speech and hearing | `speak()` and `listen()` live in `helpers.py` since 25 Dec 2026 and are re-exported by `main.py`, so `from main import speak, listen` still works. |
| Minds | Cursor agent sessions, driven by the body over ACP |
| Second mind | Jev (`typesafe/jev-1.14` on OpenRouter): typed decisions in about 0.1 s |
| Memory between lives | `memory.png`: one image the organism draws |
| Tracked files | `main.py`, `helpers.py`, `README.md`, `.gitignore` |
| Living branch | `runner-h-self-evolve` (`main` is an older baseline) |
| Written | 2026-12-02. Facts carry the date they were observed. |

Labels used in this file:

- **OBSERVED**: seen in a journal, a file, an image or git.
- **INFERRED**: reasoned from evidence, with a confidence where one was recorded.
- **SINGLE-SOURCE**: one outside source, not verified here.
- **NOT ESTABLISHED**: unknown.
- **UNPROVEN**: written in the code, not yet seen in a life.

"The owner" is the person who runs Trident.

> [!IMPORTANT]
> The body that lived on 15 Nov 2026 ran five lives without an error. The changes of 2 Dec 2026 ([section 20](#20-change-log)) were checked by parsing only. They are UNPROVEN until a life shows them.

## Contents

1. [What Trident is](#1-what-trident-is)
2. [The idea: an organism, not a harness](#2-the-idea-an-organism-not-a-harness)
3. [Quick start](#3-quick-start)
4. [How a life works](#4-how-a-life-works)
5. [The body: reference](#5-the-body-reference)
6. [Minds and topology](#6-minds-and-topology)
7. [Memory and evolution](#7-memory-and-evolution)
8. [Death and rebirth](#8-death-and-rebirth)
9. [Jev, the second mind](#9-jev-the-second-mind)
10. [Rules for people and AI agents](#10-rules-for-people-and-ai-agents)
11. [What the lives have shown](#11-what-the-lives-have-shown)
12. [Known weak points](#12-known-weak-points)
13. [Open questions and proof runs](#13-open-questions-and-proof-runs)
14. [How to analyse a life](#14-how-to-analyse-a-life)
15. [Expert review](#15-expert-review)
16. [Compared with other computer-use agents](#16-compared-with-other-computer-use-agents)
17. [Ideas for what comes next](#17-ideas-for-what-comes-next)
18. [What this revision did not do](#18-what-this-revision-did-not-do)
19. [History](#19-history)
20. [Change log](#20-change-log)
21. [Glossary](#21-glossary)

## 1. What Trident is

The owner starts a life. The organism wakes, looks at the screen and at its memory image, and decides for itself whether to act and what to do.

- A sentence from the owner is something it notices. It is not an order.
- It chooses how many minds to use, how to arrange them, and when to rest.
- It can rewrite its own body. The next life runs what it leaves.
- It can ask its body to start its next life, so it can live again without a human.
- Its minds are Cursor agent sessions. On 15 Nov 2026 they ran on `grok-4.7` with medium effort in fast mode.
- Jev is a second mind beside them: a very fast and almost free model that answers typed questions about words and pictures.
- `memory.png` is one image the organism draws on. It is the memory between lives.

### What it can do

Each item is OBSERVED on 15 Nov 2026 unless it says otherwise.

- **See** the real screen as images: the whole desktop at waking, and any region or image file it asks for.
- **Act** with the real mouse and keyboard: click, double-click, drag, draw curved strokes with a human wobble, turn the wheel, press key chords, type text in any language.
- **Find things** on the screen by describing them to Jev, and **judge** what it sees with typed questions.
- **Manage windows**: list them, bring one to the front, move and size it.
- **Speak** English aloud with `speak()`, and **hear** one utterance with `listen()`. The sighted mind calls both. A few hundred milliseconds of silence does not end the utterance. About 1.2 seconds of silence after speech has started does, or about 20 seconds of speech. The `seconds` limit ends the call even after speech has started. Hearing this revision in a live room is not claimed here.
- **Ask for its own turns**, and name what each turn should see.
- **Be several minds** at once, start subagents, or start a copy of itself with its own workspace. The body offers all three; no life has used them yet.
- **Remember** across lives by drawing `memory.png`, and keep a journal and an evidence folder for every life.
- **Change its own body**: on 15 Nov it wrote three helpers into `main.py`, and two of them appeared in the next life's wake text.
- **Plan its own rebirth** with `rebirth(seconds)`. On 22 Dec 2026 a life asked for `rebirth(20)` and did not rest while further wakes were queued. This body rests when that ask is read. A live wait of this revision was not run.
- **Use whatever is installed.** The lives of 15 Nov painted in Paint, posted the picture on a social site, built animated scenes in Blender, played music at a set volume, and held a text chat, a video call and an audio call with the owner in a desktop chat app.

## 2. The idea: an organism, not a harness

Most computer-use agents put the program in charge. The program holds a loop, roles, stages, budgets and checks, and asks a model for the next step. Trident turns this around.

```mermaid
flowchart LR
  subgraph usual["Usual computer-use agent"]
    direction TB
    P["Program: order of steps, roles, budgets, checks"]
    M["Model"]
    P -->|"asks for one step"| M
    M -->|"one action"| P
  end
  subgraph trident["Trident"]
    direction TB
    O["Organism: minds, topology, memory, its own code"]
    H["Python heartbeat"]
    O -->|"asks for a turn, a view, a rebirth"| H
    H -->|"turn, images, memory"| O
  end
```

| Decision | Usual agent harness | Trident |
|---|---|---|
| What to work on | A task given as an order | The organism decides; a sentence is only noticed |
| Which mind runs next | Fixed by code (planner, executor, verifier) | Whoever a mind asks for with `wake()` |
| How many minds | Fixed by code | As many names as the organism uses |
| What a turn sees | A screenshot every step | What the turn asked to see |
| When to stop | A step limit, a budget, a "done" check | When no mind asks for another turn |
| What is remembered | A store the program manages | One image the organism draws, and its files |
| The agent's own code | Out of reach | Its to rewrite; the next life runs it |
| When it runs again | Whenever a human or a scheduler starts it | When it asked for rebirth, or when the owner launches it |

Python is allowed three things: to give **turns**, to give **images of the screen**, and to give **memory**. The organism decides everything else.

**Why it is built this way.** From August to November 2026 every piece of control that was added became the disease it was meant to cure, and every removal made the organism more capable (OBSERVED in the git history; [section 19](#19-history)):

- A required JSON reply killed lives when a provider error arrived as plain text (2 Nov and 11 Nov).
- A second attempt around a file save hid a race instead of removing it (1 Nov).
- A fixed observer and actor made each life wait for a judge it did not need, and the observer invented bans the owner never wrote (1 Nov, 9 Nov).
- Rules in the prompt, such as "the only assignment", made the next life wipe finished work and start again (11 Nov).
- Docs were read as law, and three false sentences in them caused wrong behaviour (15 Nov).

What grows from life to life, in the body and in `memory.png`, is the product. Harnesses and tests are not.

## 3. Quick start

> [!WARNING]
> Trident acts on the real desktop of the PC it runs on, with the sandbox off and every permission allowed. It can do whatever the signed-in user can do: read files, send messages, post in public, use signed-in accounts. It also reads the screen, so words on a web page or in a chat can influence it. Run it only where that is acceptable to you.

### 3.1 What a life needs

A clone alone does not run. Checked on 16 Nov 2026:

| Need | Detail |
|---|---|
| Windows with a desktop session | The body sends real input and captures the screen. On 15 Nov the screen was 1920x1080. |
| Python 3.11 with Pillow | `pip install pillow` |
| Cursor's command-line agent | In its default per-user folder. The body starts `%LOCALAPPDATA%\cursor-agent\agent.ps1` in ACP mode. |
| A Cursor login in `agent\config` | The body points the agent at `<workspace>\agent\config` and `<workspace>\agent\data`. |
| A Cursor plan that offers the model | The default is `grok-4.7-medium-fast`. |
| An OpenRouter key | Alone in the file `.env`, one folder above the Trident folder. `decide()` sends the whole file as the key, so write no `NAME=` in it. |
| A reference voice | `reference.wav`, one folder above the Trident folder beside `.env`. `speak()` always clones this file and raises `FileNotFoundError` if it is missing. |
| Speech and hearing (checked 22 Dec 2026) | The Python 3.11 in `.venv` has Pillow, CrispASR `0.8.61+vulkan`, NumPy and sounddevice. The sound devices use WASAPI at 48 kHz. Pocket-TTS uses Vulkan. |

How the first login was placed in `agent\config` is not recorded (NOT ESTABLISHED). INFERRED from the code: start Cursor's agent once with the environment variable `CURSOR_CONFIG_DIR` set to `<Trident folder>\agent\config` and sign in.

### 3.2 Get it

```powershell
git clone -b runner-h-self-evolve <repository URL> "$env:USERPROFILE\Downloads\Jarvis\Trident"
```

```text
Jarvis\                  any folder
  .env                   the OpenRouter key, alone in the file      never committed
  reference.wav          the speaking voice                         never committed
  Trident\               the clone; also the default workspace
    main.py              the body
    helpers.py           voice stack and fast voice reflex
    README.md            this file
    .gitignore           ignores everything except the four tracked files
    .venv\               Python and its packages                    never committed
      models\            Parakeet, Silero and Pocket-TTS            never committed
    agent\               Cursor login and data                      never committed
    memory.png           appears when the organism draws it         never committed
    life_<id>.md         one journal per life                       never committed
    evidence\<id>\       one folder per life                        never committed
```

### 3.3 Launch a life

From the Trident folder, with 64-bit Python 3.11, the same command serves for the first life and the next.

```powershell
python -B -u -X utf8 .\main.py
```

If `.venv` is absent, the body makes it beside `main.py`, installs Pillow and the sound packages and downloads the three models. An existing `.venv` is used as it stands. The owner supplies the voice as `reference.wav` one folder above the Trident folder, beside `.env`.

For speech and hearing, the Python that starts the life needs the sound packages too. On the machine of 22 Dec 2026 this is how a life starts from the Trident folder.

```powershell
& .\.venv\Scripts\python.exe -B -u -X utf8 .\main.py
```

The examples of 2 Dec use the system Python. The same arguments work with `.venv\Scripts\python.exe`.

```powershell
$py   = "$env:USERPROFILE\AppData\Local\Python\pythoncore-3.11-64\python.exe"
$body = "$env:USERPROFILE\Downloads\Jarvis\Trident\main.py"

& $py -B -u -X utf8 $body                                        # a life with no sentence
& $py -B -u -X utf8 $body --sentence '<words>'                   # a life that hears your words once
& $py -B -u -X utf8 $body --model grok-4.7-high                  # another effort for every mind of this life
& $py -B -u -X utf8 $body --work D:\second --sentence '<words>'  # a copy with its own workspace and memory
& $py -B -u -X utf8 $body --mic-hotkey ctrl+alt+m                 # global hotkey toggles the mic valve on/off
& $py -B -u -X utf8 $body --mic-hotkey ctrl+space --mic-muted     # start muted (mic stream closed) until toggled
```

`-B` writes no bytecode, `-u` shows output at once, `-X utf8` makes Python use UTF-8.

### 3.4 Parameters

| Parameter | Default | Meaning |
|---|---|---|
| `--sentence` | empty | Words from the owner. The first mind hears them once, as `owner_said`. A reborn life does not hear them again. |
| `--model` | `grok-4.7-medium-fast` | `family-effort` or `family-effort-fast`. `grok-4.7-medium-fast` means model `grok-4.7`, reasoning effort `medium`, fast mode on. It holds for every mind of the life. |
| `--work` | the body's folder | The workspace. Journals, `heard.txt`, `evidence\`, `memory.png` and `agent\` live there. Another folder is a copy with its own memory; the first time, the body copies the login from its own folder. |
| `--mic-hotkey` | empty | Optional Win32 global hotkey (e.g. `ctrl+alt+m` or `ctrl+space`) to toggle the mic valve on/off. When off, the WASAPI input stream is closed completely and `speak()` uses an output-only stream. |
| `--mic-muted` | off | Start with the mic valve closed (no mic capture) until toggled open via `--mic-hotkey`. |

### 3.5 While it lives

```powershell
# Follow the newest journal as it grows
Get-Content -Wait (Get-ChildItem "$env:USERPROFILE\Downloads\Jarvis\Trident\life_*.md" | Sort-Object LastWriteTime | Select-Object -Last 1)

# Speak into the living life: one line of plain words becomes a turn for the mind "trident"
python -c "open(r'<workspace>\evidence\<life id>\wakes.jsonl','a',encoding='utf-8').write('your words\n')"
```

- The path of `wakes.jsonl` is printed in the first `wakes` record of the journal.
- Speaking into a life this way has never been tried (NOT-EXERCISED). On 15 Nov the owner spoke through apps on the screen instead.
- Always-on hearing appends timestamped speech lines (`[HH:MM:SS] ...`) to `<workspace>\heard.txt` (full append-only transcript, never truncated), segmenting on ~1.2 s pauses or ~10-12 s dips during continuous speech. Nothing in `heard.txt` wakes a life by itself. While a life is alive, the warm voice server runs a non-blocking fast reflex (`_EarGate`, zero API calls when off, muted or silent): Jev makes a binary choice on new lines (`ignore` vs `answer`, holding a cut-off sentence as `wait`), and on `answer` GPT-6 Luna replies aloud as Trident from `heard.txt`, the tail of the newest `life_*.md` journal and workspace `.md` notes, logging `[HH:MM:SS] [trident-fast] ...` to `heard.txt` under the server's shared `speak_lock`. When a life rests, `main.py` calls `reflex('off')` so the server stays warm while the reflex goes dormant. `body.reflex('off')` / `body.reflex('on')` / `body.reflex('status')` toggles or queries it inside a turn, and `listen()` still returns the next spoken utterance (or immediate barge-in words) to scripts that call it.
- **To stop a life**, press Ctrl+C in its console. By the code, the body then ends the agent's process tree and writes the rest record with the interrupt as its error. A life stopped this way is not reborn.

### 3.6 After it rests

| Look at | To learn |
|---|---|
| The last record of `life_<id>.md` | How it ended: seconds, minds, `body_changed`, `error`, `rebirth` |
| `memory.png` | What it chose to remember |
| `git diff main.py` | What it changed in its own body |
| `evidence\<id>\` | Its captures, its scripts, every request for a turn |

The owner decides what from the changed body is committed ([section 7](#7-memory-and-evolution)).

### 3.7 If a life ends at once

These follow from the code (INFERRED; none was seen on 15 Nov). The rest record's `error` names the cause.

- The agent closed: Cursor's command-line agent is not in its default folder, or it has no login in `agent\config`.
- A JSON-RPC error: the plan does not offer the model named by `--model`.
- An import error: Pillow is not installed.
- An error from `decide()`: the key file is missing or holds more than the key.

## 4. How a life works

### 4.1 The parts

```mermaid
flowchart TB
  owner(["Owner"])
  subgraph body["main.py, the body"]
    heartbeat["Heartbeat: gives turns"]
    helpers["Helpers: sight, hands, Jev, wake, rebirth"]
  end
  agent["Cursor agent process"]
  minds["Minds: one session per name"]
  desktop[("Windows desktop")]
  jev["Jev on OpenRouter"]
  wakes[/"wakes.jsonl"/]
  memory[/"memory.png"/]
  journal[/"life journal"/]

  owner -->|"launches, may say one sentence"| heartbeat
  heartbeat <-->|"ACP over stdin and stdout"| agent
  agent --- minds
  minds -->|"run scripts that import the body"| helpers
  helpers <-->|"speak and listen"| sound["Microphone and speakers"]
  helpers -->|"mouse and keyboard"| desktop
  desktop -->|"captures"| heartbeat
  helpers -->|"typed questions"| jev
  helpers -->|"requests for turns and for rebirth"| wakes
  wakes --> heartbeat
  minds -->|"draw"| memory
  memory --> heartbeat
  heartbeat --> journal
```

### 4.2 One life in time

```mermaid
sequenceDiagram
  autonumber
  actor Owner
  participant Body
  participant Agent as Cursor agent
  participant Mind
  participant Jev
  Owner->>Body: launch, with or without a sentence
  Body->>Body: make the journal, the life folder and wakes.jsonl
  Body->>Agent: start in ACP mode
  Body->>Body: birth, the first wake line for the mind trident
  Note over Body,Mind: A wake line becomes a turn only while no rebirth is waiting. Minds with different names work at once.
  Body->>Agent: prompt with wake text, state, images and memory.png
  Agent->>Mind: a turn
  Mind->>Body: scripts use the hands and the eyes
  Mind->>Jev: decide and locate
  Jev-->>Mind: probabilities, boxes, cost
  Mind->>Body: wake asks for more turns, rebirth asks to live again
  Mind-->>Body: a reply in plain words, kept in the journal
  Note over Body,Mind: The life rests when rebirth(seconds) is set, or when no mind is working and none is queued.
  Body->>Agent: end the process tree
  Body->>Body: write the rest record
  opt The life asked for rebirth and rested without an error
    Body->>Body: wait, then start the next life in a new window
  end
```

### 4.3 The states of a life

```mermaid
stateDiagram-v2
  [*] --> Waking: the owner launches, or a rebirth comes due
  Waking --> Living: the body writes the first wake line
  Living --> Living: a wake line asks for a turn, and no rebirth is waiting
  Living --> Rest: rebirth(seconds) is set, or no mind is working and none is queued
  Living --> Ended: an error, or the window is closed
  Rest --> Waking: the life asked for rebirth
  Rest --> [*]: it did not ask
  Ended --> [*]
```

### 4.4 Step by step

1. **Start.** The body makes `evidence\<life>\` (the life id is `YYYYMMDD_HHMMSS_<process number>`), the journal `life_<life>.md` in the workspace, and an empty `evidence\<life>\wakes.jsonl`. It puts that file's path in the environment variable `TRIDENT_WAKES` before it starts the agent.
2. **Agent.** It prepares `<workspace>\agent\config` with empty permission lists, allowlist approval and the sandbox disabled, and starts Cursor's command-line agent in ACP mode with `--trust`.
3. **Birth.** The body writes the first wake line itself: mind `trident`, see the screen.
4. **Turns.** A wake line is one prompt for that mind, unless a rebirth is already waiting. `rebirth(seconds)` rests the life on the next pass of the heartbeat, even if a prompt is still open and even if more wake lines or background notifications arrive. `rebirth(None)` clears the wait and drops a wake that was queued but had not started. A wake written after that cancel can still start a turn. The same name continues that mind; a new name is a new mind; different names work at once.
5. **A prompt** carries the wake text (once per mind), a JSON state, the images that were asked for, and `memory.png` when it is new or has changed.
6. **During a turn** the mind uses Cursor's own tools (shell, file reading and editing, search, subagents). To use the hands, the eyes or Jev, it runs a Python script that imports the body.
7. **Rest.** The life ends when `rebirth(seconds)` has been asked, or when no mind is working and none is queued. The body ends the agent's process tree, ends the audio process, and writes the rest record.
8. **Rebirth.** If the life asked for a number of seconds and the rest was not an error, the body waits that many seconds and starts the next life ([section 8](#8-death-and-rebirth)). An error clears the ask.

### 4.5 What a mind is given

**The wake text**, once per mind. It says that the text comes from the body and not from the owner, that nothing is an order, and how sight, Jev, memory, turns, the body and other minds work. It ends with the helper list, built from the body's own docstrings, and the newest twelve files in the workspace. The exact words are the `WAKE` string in `main.py`. This file does not repeat them, so the two cannot drift apart.

**The state**, with every prompt:

```json
{
  "now": "2026-12-02T12:00:00+01:00",
  "life": "20261202_120000_1234",
  "mind": "trident",
  "note": "words from whoever asked for this turn",
  "views": [
    {"image": "<workspace>\\evidence\\<life>\\1.png", "left": 0, "top": 0, "width": 1920, "height": 1080},
    {"image": "<workspace>\\memory.png", "memory": true, "kept": "<workspace>\\evidence\\<life>\\memory_120000.png"}
  ],
  "minds": {"trident": "working"},
  "owner_said": "the owner's sentence, in the first prompt of the life only"
}
```

- Every view is also attached as a real image. The body sends the file's bytes unresized. The size at which images reach the model after Cursor and the provider is NOT ESTABLISHED. A view that cannot be made ends the life, and that error is not reborn.

## 5. The body: reference

### 5.1 The file, top to bottom

| Part | What it is |
|---|---|
| `_setup()` | Before Pillow, a launch continues under the body's own Python with the same arguments. Importing the body skips setup. |
| Imports and constants | The standard library plus Pillow. `BODY` and `ROOT` are the file and its folder, `JEV` is the model name, `BUTTONS` and `KEYS` name mouse buttons and keys. |
| Windows setup | Loads `user32` and `kernel32` and calls `SetProcessDPIAware()`. This sends no input, so importing the body is safe. |
| Input structures | `Mouse`, `Key`, `Either`, `Input`: what Windows `SendInput` takes. |
| Private helpers | Names that begin with `_`: sending input, fitting pictures, attaching images, laying out journal text. A mind is not shown them. |
| Public helpers | Twenty functions with docstrings. The wake text lists them. |
| Speech and hearing | Two more helpers on 22 Dec 2026, `speak()` and `listen()`. Since 25 Dec 2026 they live in `helpers.py` and `main.py` imports them, so the wake text still lists them. |
| `WAKE` | The text every new mind receives. |
| `ANSWERS` | What the body replies to the agent's own requests. |
| `Journal` | Writes the life's journal and the console. |
| `Life` | The heartbeat. |
| `main()` | Reads the three parameters and starts one life. |

### 5.2 Helpers

Every position is in physical screen pixels over the whole desktop, every monitor included. A helper's docstring in `main.py` is the manual the organism reads; this table is a summary.

| Helper | What it does |
|---|---|
| `wake(mind, note='', see=())` | Asks for a turn. `see` is `'screen'`, a region `(left, top, width, height)`, an image path, or a list of these. |
| `rebirth(seconds=0)` | Asks to rest and live again after that many seconds. Further wakes do not postpone it. `rebirth(None)` clears it and drops a wake that has not started. |
| `now()` | The local time with its offset. |
| `screen()` | `(left, top, width, height)` of the whole desktop. |
| `capture(path, region=None)` | Saves a PNG of the screen or of a region and returns its path. |
| `image(source=None)` | A picture for Jev, fitted to the sizes Jev accepts: an image file, a region, or the whole screen. |
| `decide(state, questions)` | Asks Jev typed questions and returns its reply. |
| `locate(target, region=None)` | Asks Jev where a described thing is: on the screen, in a region, or in an image file. |
| `windows(text='')` | Visible windows whose title contains the text, front to back. |
| `focus(window)` | Brings a window to the front and returns whether it is in front. |
| `place(window, left, top, width, height)` | Moves and sizes a window, restoring it first. |
| `hands()` | `with hands():` holds the one mouse and keyboard that all minds and copies share. |
| `click(x, y, button='left', times=1)` | Moves the pointer and clicks. `times=2` is a double click, `times=0` only moves. |
| `stroke(points, pause=0.008, button='left')` | Presses at the first point, passes through the rest, releases at the last: a drag or a drawn line. |
| `curve(start, end, bow=0.0, wobble=0.0, samples=32, rng=None)` | Points for `stroke()`: a line with a sideways bend and an uneven tremor. |
| `wheel(x, y, notches)` | Turns the mouse wheel at a point; positive scrolls up. |
| `keys(*names)` | Presses keys together, then releases them. |
| `write(text)` | Types text in any language; a line break presses Enter. |
| `close(window)` | Asks a window to close and returns whether it was gone 0.15 s later. Written by the organism on 15 Nov 2026. |
| `records(path=None)` | Reads the headings of its journals. Written by the organism on 15 Nov 2026. |
| `speak(text)` | Speaks English on the default output using `reference.wav` beside the Trident folder (raises `FileNotFoundError` if missing). An interruption stops playback, and the next `listen()` returns those words. |
| `listen(seconds=60)` | Returns one English utterance. About 0.6 seconds of silence after speech starts ends it, or about 20 seconds of speech. The `seconds` limit ends the call even after speech has started. A few hundred milliseconds of silence does not end it. |
| `reflex(state='status')` | Toggles or queries the warm voice server's non-blocking Jev + GPT-6 Luna reflex (`'on'`, `'off'`, or `'status'`). |

Speech and hearing belong to the sighted mind, the same mind that sees the screen and uses the hands. The body does not start a second mind for the voice. One audio process serves `speak` and `listen`. Since 25 Dec 2026 that process is a separate warm server: at start the life calls `ensure_voice()`, which attaches to the server already answering on `.venv\audio.pipe` or starts it detached, and rest does not stop it. The microphone and the speakers are the default devices.

On 22 Dec 2026 the sighted mind wrote its own chat loop. That loop called `listen` with no screen and no hands, and it held the one pipe. It is not part of the body. A live room with this revision was not run for this file.

### 5.3 A script inside a turn

A mind uses its hands and eyes by running a Python file that imports the body. The wake text gives the exact first line for the folder the body is in.

```python
import sys; sys.path.insert(0, r'<Trident folder>'); import main as body

print(body.now(), body.screen())               # when and where
for window in body.windows('paint'):           # windows whose title contains "paint"
    print(window)

spot = body.locate('the Save button')          # ask Jev where a thing is
print(spot)                                    # x, y, the box, present, confidence, usage

with body.hands():                             # hold the shared mouse and keyboard
    body.click(spot['x'], spot['y'])
    body.keys('ctrl', 's')
    body.write('any language\n')               # the line break presses Enter

body.wake('trident', 'look at what the click did', see='screen')   # ask for the next turn and name its view
```

### 5.4 The desktop lock

`with hands():` takes the named Windows mutex `Local\Trident-desktop` and waits for it with no timeout. It is voluntary: `click`, `keys` and the other helpers do not take it themselves, so it only orders the minds and copies that use it.

### 5.5 The journal

One file per life, `life_<id>.md`, in the workspace. A record is a heading with the local time, who and what, then the words, each line after a bar. The values below are examples.

```text
## 11:02:50 body life
|{"life": "20261115_110250_4321", "born": "2026-11-15T11:02:50+01:00", "model": "grok-4.7-medium-fast", "body": "...", "work": "...", "owner_said": "..."}

## 11:02:58 trident wakes
|<the wake text for a new mind, then the state>

## 11:03:04 trident thought
|The screen shows ...

## 11:03:20 trident tool
|title: ...
|kind: execute
|status: completed

## 11:25:41 body rest
|{"ended": "2026-11-15T11:25:41+01:00", "seconds": 1370, "minds": {"trident": "<session id>"}, "body_changed": true, "error": null, "rebirth": null}
```

| Record | Written when |
|---|---|
| `body life` | The life starts: life id, time of birth, model, body path, workspace, the owner's sentence. |
| `<mind> wakes` | A prompt is sent: the wake text for a new mind, then the state. |
| `<mind> thought`, `<mind> reply` | The mind's thinking and its words, as they stream. |
| `<mind> tool` | A tool call completes or fails: title, kind, status, input, output. |
| `<mind> turn` | A prompt returns: the stop reason and the seconds it took. |
| `<mind>.worker ...` | Records of a subagent that the mind started. |
| `agent stderr`, `agent <method>` | The agent's error output, or a request from the agent. |
| `body rest` | The life ends: time, seconds, minds, `body_changed`, `error`, `rebirth`. |

- The console shows the same: thoughts and replies in full, a tool as one line.
- `minds` in the rest record is a map of mind name to session id, not a count.
- No token counts exist anywhere. The agent returns only a stop reason for each prompt.

### 5.6 Files a life leaves

All of them are untracked and never committed.

| File | What it holds |
|---|---|
| `memory.png` | The memory image. |
| `life_<id>.md` | The journal. On 15 Nov they were 0.4 to 4.5 MB each, because tool records echo whole files. |
| `evidence\<id>\wakes.jsonl` | Every request for a turn, the birth line included, and every rebirth request. |
| `evidence\<id>\<n>.png` | The views captured at wakings. |
| `evidence\<id>\memory_<HHMMSS>.png` | Each version of `memory.png` that the body showed, so an overwritten memory can be recovered. |
| `evidence\<id>\` other files | Whatever scripts and captures the minds saved there. |
| `agent\` | Cursor's login, config and data. |

Cursor's file search does not show ignored files. List a folder, or use an exact path.

### 5.7 The conversation with Cursor's agent

The body starts the agent as `powershell.exe ... -File %LOCALAPPDATA%\cursor-agent\agent.ps1 --trust --workspace <workspace> acp`, with `CURSOR_CONFIG_DIR` and `CURSOR_DATA_DIR` pointing into `<workspace>\agent\`. The two speak JSON-RPC 2.0, one JSON object per line.

| The body sends | When |
|---|---|
| `initialize` | Once, at the start. |
| `session/new` | For each new mind. |
| `session/set_config_option` three times | For each new mind: model, reasoning effort, fast mode. |
| `session/set_mode` with `agent` | For each new mind. |
| `session/prompt` | For each wake. |

| The agent sends | The body answers |
|---|---|
| `session/update` | Nothing; it journals the thought, the reply or the tool. |
| `session/request_permission` | The freest option offered: allow always if it is there, otherwise allow once. |
| `cursor/create_plan` | Accepted. |
| `cursor/task` | Completed. |
| `cursor/update_todos` | Accepted. |
| `cursor/ask_question` | Skipped, with the reason "No human is here. The choice is yours." |
| Any other request with an id | An error: this body does not answer it. |
| A notification without an id | Nothing; it is journaled. |

When the life ends, the body ends the agent's whole process tree with `taskkill /T /F`.

### 5.8 Speaking and hearing

A mind uses its voice as it uses its hands, from a script that imports the body. It chooses when to speak, when to listen and what to do with the words.

```python
body.speak('Hello.')
words = body.listen()
print(words)
```

The voice always comes from `reference.wav` one folder above the Trident folder, beside `.env`. Replacing that file changes the voice on the next life; if it is missing, `speak()` raises `FileNotFoundError` immediately. The audio process reads it as 16-bit PCM, mixes it to mono, resamples it to 24 kHz and uses at most its first 10 seconds, because Pocket-TTS takes the voice as 24 kHz samples and the first 10 seconds are enough to clone it.

Read from the code on 23 Dec 2026 ([change log](#20-change-log)). A live call of this revision is not claimed here.

- The voice stack lives in `helpers.py`. `python helpers.py [--mic-hotkey ctrl+space] [--mic-muted] [--heard <path>]` runs the warm server on its own (`--heard` defaults to `heard.txt` beside `helpers.py`, with the reflex OFF until enabled). Before the first turn the life calls `ensure_voice(heard=self.heard, hotkey=..., muted=..., reflex=True)`: if a server already answers on `.venv\audio.pipe` it attaches and sends a `config` update (switching `heard.txt`, hotkey, mute and reflex state for this life), otherwise it starts one detached and logs startup stderr to `.venv\voice.err.log`. As soon as the voice server is ready, and before the first turn, the life prints `Voice ready. Starting Trident.` and, if `reference.wav` exists beside the Trident folder, says the same words aloud with `speak()` (skipped on a fresh clone without `reference.wav`), so the owner hears that the voice is ready without reading the console. Rest calls `reflex('off')` and leaves the warm server running so the next life attaches immediately with zero API calls during rest.
- The non-blocking fast voice reflex runs in a background `reflex_loop()` thread inside `_voice()` (backed by `_EarGate`, `_mind()` for `.md` sync and GPT-6 Luna over OpenRouter REST SSE via stdlib `urllib.request`). Whenever `transcribe_pcm()` finishes an utterance it still appends to `heard.txt` (full append-only transcript) and immediately signals an in-memory `heard_event` so `reflex_loop()` wakes with 0 ms settle (external writes to `heard.txt` still work via the 0.4 s file settle). Jev makes a binary choice (`ignore` vs `answer`, plus `addressed` and `unfinished` hold) with no `deep` route and no wake hook. On `answer`, `_post_chat_stream()` and `_stream_phrases()` stream GPT-6 Luna sentence-by-sentence directly into `say_stream()` / `speak_now()` under `speak_lock` so Pocket-TTS starts synthesizing sentence 1 while later sentences are still generating, barge-in (`cut`) aborts both playback and the active SSE stream cleanly, and the spoken reply is appended as `[trident-fast]` to `heard.txt`. `body.reflex('on' | 'off' | 'status')` toggles or queries it from any turn. Live binary Jev + Luna routing (8/8) and silent warm-server `reflex` lifecycle were verified on 25 Dec 2026, and SSE streaming, in-memory wake, 0.6 s pause and hotwords were verified silently on 26 Dec 2026; live speaker/mic playback is UNPROVEN.
- That process listens on `\\.\pipe\Trident-audio-<its process id>` and writes the address in `.venv\audio.pipe`. Scripts reach it through that file. The process publishes the address before its models have finished loading, so the first call can connect and wait.
- It takes one call at a time. A call that does not return is released, so the next caller is not held without a bound. Since 26 Dec 2026 `_serve()` accepts every client connection at once, each on its own thread, and answers the requests one at a time behind a lock, because a Windows pipe client gives up connecting after 20 s and concurrent `speak()` calls from several `--work` lives can queue for longer than that. A client that disconnects, closes without sending, or sends a malformed request is dropped without stopping the server.
- Several Trident workspaces (`--work`) share the one warm server. `ensure_voice()` serializes cold starts with an OS lock on `.venv/voice.start.lock`: the first caller starts the server, and callers that waited attach to it and send their `config`. The server itself holds `.venv/voice.server.lock` for its lifetime, so a second server exits at once without publishing, and `.venv/audio.pipe` is replaced atomically. `load_tts_voice()` runs under `voice_lock`, so the Pocket-TTS voice from `reference.wav` is set once and never reloaded mid-session. Shared server state (`heard_path`, the hotkey, valve and reflex changes, `config` updates) is changed under `state_lock`. The server keeps one `heard_path`, so when several lives attach, the transcript goes to the `heard.txt` of the life that last sent `config`.
- It uses the default WASAPI input and output. It resets PortAudio once when the audio process starts, and again only if opening the stream fails, so a device list that Windows changed is read again without tearing PortAudio down on every call. When the mic valve is open, the always-on ear holds the duplex WASAPI stream continuously (and `speak()` plays through it with an echo guard and a 15 s barge-in TTL); when the valve is closed, `speak()` opens a short output-only stream and `listen()` opens a one-shot duplex stream.
- The audio process loads Parakeet, Silero and Pocket-TTS (on Vulkan) at startup. If `reference.wav` exists beside the Trident folder, it warms the voice eagerly before reporting ready; if `reference.wav` is missing on a fresh clone, the server stays alive for the ear and loads the voice lazily on the first `speak()` (which still raises `FileNotFoundError` if `reference.wav` is missing). Before synthesis, `_normalize_speech()` turns the text into plain spoken English: it removes markdown marks, headings and bullet prefixes, reads a link as its site name, says `%` as "percent" and `&` as "and", and reads a version such as `v0.8.61` as "version 0 point 8 point 61". Pocket-TTS makes the sound a sentence or clause at a time: `_phrases()` keeps the opening clause snappy (up to 80 characters) for fast time-to-first-audio and widens subsequent clauses to 140 characters, splitting at commas, semicolons, colons and spaced dashes. Chunks are resampled from 24 kHz to 48 kHz through a stateful `soxr` HQ stream (`reference.wav` is also resampled with `soxr` HQ), and playback starts once about 0.7 seconds (70 blocks) of sound are queued or synthesis has finished, so a short first sentence is not followed by dead air. Microphone frames captured while the sound was being made are dropped before playback starts. The body uses the sound it sent to the speakers to reduce the echo in the microphone.
- Silero detects speech (pre-warmed once and cached in memory via `crispasr.vad_slices`). If someone speaks over the organism, playback stops and the next `listen()` takes that utterance. Continuous utterances longer than 10 seconds are assembled across chunk boundaries until a pause or timeout rather than truncating at the first chunk. About 0.6 seconds of silence after speech has started ends the utterance (with Jev's `unfinished` hold catching mid-sentence pauses), or the `seconds` limit. The `seconds` limit ends the call even after speech has started. A few hundred milliseconds of silence does not. Parakeet TDT 0.6B v3 on the CPU turns the sound into English words, biased with `set_hotwords('Trident, Grok, Parakeet')`.

## 6. Minds and topology

- **A mind** is a named Cursor session. `wake('name', note, see)` asks for its turn.
- **The same name** continues that mind after its current turn. It keeps its conversation.
- **A new name** is a new mind. It knows only the wake text, its note and what it sees.
- **Different names** work at the same time.
- **Subagents.** A mind's own tools may offer them. Their records appear in the journal as `<mind>.worker`.
- **A copy.** `python main.py --work <folder> --sentence <words>` starts a second organism with its own workspace and its own `memory.png`. It shares the hands. Its first life ends when the life that started it ends.

Nothing in the body prefers one arrangement. The diagram shows three that the body allows. They are examples, not a design.

```mermaid
flowchart TB
  subgraph one["One mind that asks for its own next turn"]
    a1["trident"] -->|"wake"| a1
  end
  subgraph several["Several minds at once"]
    b1["trident"] -->|"wake with a new name"| b2["second"]
    b1 -->|"wake with another name"| b3["third"]
    b2 -->|"wake with a note"| b1
  end
  subgraph family["A copy"]
    c1["trident"] -->|"main.py --work folder"| c2["a second organism with its own memory"]
  end
```

OBSERVED on 15 Nov 2026: every life used one mind, `trident`. No life used a second name, a subagent or a copy. Life 3, asked to start copies to save tokens, declined: "Spawning full copies would burn more tokens, not fewer." Lives 4 and 5 asked for their own next turns 4 and 15 times, after the owner asked for work in phases.

## 7. Memory and evolution

### 7.1 memory.png

- One image in the workspace. The organism can draw or write anything on it, during a life and between lives. What it holds is the organism's choice.
- The body shows it to every new mind, and again whenever it has changed. It keeps a copy of each version it showed.
- The body does not limit its size. On 15 Nov it was 1560x1240 pixels.
- A life can end at any moment. What is not on `memory.png`, in a file or in the body is gone.

OBSERVED on 15 Nov: `memory.png` went from nothing, to a drawing of the organism's own anatomy (life 3), to an operating manual for the next life (life 5). Life 5 woke to exactly the image life 4 left, and both continued the work from it.

Limits seen:

- Small text in the image came back with wrong digits (11 Nov: 168 read as 188, 795 as 706).
- A row written during a life went stale: it said 13 wakes and 291 tools, and the journal ended at 16 and 322 (15 Nov).
- A fact that was true only in one state of an app was stored as if it were always true (11 Nov).

The organism can also keep ordinary files. The wake text lists the newest twelve files in the workspace.

### 7.2 The body as inheritance

A function with a docstring that a life adds to `main.py` appears in the wake text of the next life. This is how a skill passes on.

```mermaid
flowchart LR
  need["A life needs a skill"] --> write["It writes a helper with a docstring into main.py"]
  write --> next["The next life runs that body and reads the helper in its wake text"]
  next --> use["Later lives use it, change it or drop it"]
  use --> need
  write --> owner["The owner reads the diff and commits what is generic"]
```

OBSERVED on 15 Nov 2026: lives 4 and 5 added three helpers, 74 lines, after `write()`.

| Helper | Written in | What happened to it |
|---|---|---|
| `close(window)` | Life 4 | In the body since 2 Dec. It closed 1 window of 4 on 15 Nov; the others were unsaved or minimized. The docstring now says what a False result means. |
| `records(path)` | Life 4 | In the body since 2 Dec. Life 4 used it to match a scene to its journal. It now defaults to the workspace. |
| `loudness(level)` | Life 5 | Not kept. It started PowerShell that compiled C#, and it served one request. |

Both kept helpers begin their docstring with "You wrote this yourself on 15 Nov 2026." The wake text lists every docstring, so each life sees that it has already changed its own body.

**What the owner keeps when committing a changed body:** helpers that are generic, take real arguments, carry no words about one task, and are Python, not PowerShell.

**A body that does not parse cannot live.** The next life starts from the file as it is. If the file has a syntax error, no life starts until someone repairs it, for example with `git checkout main.py`.

### 7.3 What has and has not evolved yet

- OBSERVED: new helpers in the body, and a memory that grew from a drawing into a manual.
- Not seen yet: a second mind, a copy, a goal the organism set for itself, a change to its own heartbeat or wake text. [Section 13](#13-open-questions-and-proof-runs) lists the lives that would show them.

## 8. Death and rebirth

**Rest** is the end of a life. It comes when `rebirth(seconds)` has been asked, or when no mind is working and none is queued.

**Rebirth** is the next life, started by the body itself. A mind asks for it:

```python
body.rebirth()       # rest, then live again at once
body.rebirth(600)    # rest, wait ten minutes, then live again
body.rebirth(None)   # clear the wait, and drop a wake that has not started
```

- `rebirth(seconds)` is read on the heartbeat. The open prompt does not keep the life up, and neither does a later wake line or a background notification. The body then waits that many seconds and starts the next life in a console window of its own.
- `rebirth(None)` clears that wait. A wake already queued does not become a turn. A wake written after the cancel still can.
- The next life runs the body file as it is by then, with the same model and the same workspace. It hears no sentence.
- Each life asks for itself, and the latest call counts. A life that never asks rests until someone launches the body.
- A life that ends by an error is not reborn, so an error cannot repeat itself.
- The owner can stop a planned rebirth with Ctrl+C during the wait.
- The rest record says what was planned: `"rebirth": 600`, or `null`.

On 22 Dec 2026, life `20261222_212438_816` called `rebirth(20)` and kept writing wake lines. The life did not rest until those wakes had each had a turn, 6214 seconds after birth, and the rest record says `"rebirth": null`. A queued wake still opened a turn after `rebirth(None)`. A live wait of this revision was not run.

Why it exists:

1. **A changed body can go live without a human.** Before 2 Dec, only the owner could start the life that ran the organism's own edits.
2. **The organism can pace itself.** It can rest for a while and come back.
3. **A new life starts with empty sessions.** Long work can be cut into lives that carry only `memory.png` and files, which keeps each mind's conversation short. On 15 Nov the owner asked life 3 to restart every ten minutes for this reason, and the body had no way to do it.

## 9. Jev, the second mind

Jev is the OpenRouter model `typesafe/jev-1.14`. It answers typed questions about text and pictures with probabilities, never with explanations. The body reaches it at `https://openrouter.ai/api/alpha/decisions` with the key from `..\.env`.

### 9.1 The four questions

| Type | It answers | `criteria` |
|---|---|---|
| `noul` | The probability that a statement holds | Optional `{true: ..., false: ...}` |
| `choice` | One of your options, with a probability for each | `{option: description}` |
| `score` | A level on your scale, with a probability for each | A list of levels, low to high |
| `box` | Where one thing is in a picture, as fractions of the picture | None |

### 9.2 decide

```python
reply = body.decide(
    ['The screen now:', body.image()],
    {'saved': {'type': 'noul', 'instructions': 'The picture shows a message that the file was saved.'},
     'front': {'type': 'choice', 'instructions': 'What is in front?',
               'criteria': {'editor': 'a text editor window', 'dialog': 'a dialog box', 'other': 'anything else'}}})

print(reply['answers']['saved']['noul'])                                              # a probability
print(reply['answers']['front']['choice'], reply['answers']['front']['probabilities'])
print(reply['usage'])                                                                 # input_tokens, output_tokens, cost in dollars
```

- `state` is the evidence: text, objects, and pictures from `image()`. Several pictures are fine.
- Any number of questions fit in one call. They are answered at once.
- Pictures can also sit in `instructions` and `criteria`, so Jev can compare them.
- An answer can come back as only `{"type": "refusal"}`.

### 9.3 locate

```python
spot = body.locate('the Save button')                         # on the whole screen
spot = body.locate('the red circle', (0, 0, 960, 1080))       # in a region of the screen
spot = body.locate('the red circle', r'D:\pictures\one.png')  # in an image file: the answer is in the file's own pixels
```

`locate()` asks two questions together: a `box` and a `noul`. It returns `x`, `y` (the middle of the box), `left`, `top`, `width`, `height`, `present`, `confidence` and `usage`. Jev always returns a box, even when the thing is absent, so `present` is its probability that the thing is there at all.

### 9.4 What is known about Jev

From the vendor's and OpenRouter's pages, read on 14 Nov and again on 2 Dec 2026 (SINGLE-SOURCE; they can change):

| Fact | Value |
|---|---|
| Newest model | `jev-1.14`, released 14 Oct 2026 |
| Speed | About 0.12 s, median |
| Price | About $0.042 per million input tokens; output is free |
| Pictures | PNG or JPEG; 280 to 1,568 pixels per side; 78,400 to 2,458,624 pixels in all. `image()` fits a picture to these sizes. |
| Context | 262,144 tokens; no fixed number of pictures |
| With a picture | The request runs in a long-context mode that the vendor calls slower and less accurate |

Guidance from the vendor, now also in the `decide()` docstring:

- Jev reads literally. Put the borderline cases in the criteria.
- It does not count reliably. Do arithmetic and compare dates in Python.
- `choice` leans toward the first option.
- For a box, say which one when there are several, and give a close view before looking for a small thing.

OBSERVED on 15 Nov 2026:

- Jev was called in every life. A `decide()` call with a screen picture cost $0.00017 to $0.00032.
- `locate()` found a small button at the right point once. Once it boxed the wrong thing, and its low `present` (0.36) was what stopped the click.
- How often `locate()` is right is NOT ESTABLISHED.

## 10. Rules for people and AI agents

These rules are for anyone who works on Trident from outside a life: reading it, analysing it, changing it, committing it. Each has its reason.

1. **Propose first; the owner decides.** Do not edit or commit until the owner says so. Ask when unsure.
2. **Never launch the body, and never import it to check it.** Launching starts a life on the owner's real desktop. Check the body by reading it and by parsing it:

   ```powershell
   python -B -c "import ast; s = open('main.py', encoding='utf-8').read(); ast.parse(s); compile(s, 'main.py', 'exec'); print('parses')"
   ```

   A script inside a life does import the body. That is how the organism uses its hands.
   A script inside a life can also use its voice. `speak()` and `listen()` open real sound devices. Parsing the body leaves them closed.
3. **Never add control.** The table below says what, and what happened when it was there.
4. **Never describe or build Trident as a loop, a pipeline or a fixed topology**, and never give its minds fixed roles such as observer and actor.
5. **No perception workarounds.** No Windows UI Automation and no pixel-scanning helpers in the body. The organism perceives by looking at images.
6. **No task-specific code.** Nothing about one application, one picture or one website. Helpers are generic, take real arguments, and are Python, not PowerShell.
7. **Removal first.** Fewer lines are better when no capability is lost. There is no target size. No comments: a helper's docstring is the manual the organism reads.
8. **Keep every word true.** The organism reads the wake text, the docstrings and this file, and acts on them. One wrong sentence changes its behaviour ([section 11.4](#114-what-documents-did-to-the-organism)).
9. **One document.** `README.md` is the only documentation. Change it in the same commit as the body. Add no other docs, and keep commit messages short.
10. **Never create `AGENTS.md` or `CLAUDE.md` in or above the Trident folder.** Cursor would load them into every mind as hidden orders.
11. **Never open `..\.env`, `agent\` or `store.db`, and never print a key.** They hold a key and account data.
12. **Protect the owner's privacy.** Journals, `evidence\` and `memory.png` hold personal data: screenshots of chats, calls and accounts. Never quote, attach or publish them unredacted. Write "the owner"; put no names, usernames, emails, account names or user paths in commits, tags or this file (write `$env:USERPROFILE`).
13. **Git.** The repository is public. Commit only `main.py`, `helpers.py`, `README.md` and `.gitignore`. Never force-push, amend, rebase, or delete or move tags or branches. The living body is on `runner-h-self-evolve`; `main` is an older baseline.
14. **One change at a time**, each in its own commit, with its dated reason in the [change log](#20-change-log). An edit is not proven behaviour: call it UNPROVEN until a life shows it.
15. **Label every claim** and give its date. Name functions, not line numbers; line numbers go stale.
16. **When the organism has edited its own body, the owner decides what is kept** ([section 7.2](#72-the-body-as-inheritance)).

| Never add | What happened when it was there |
|---|---|
| A second attempt after a failure, guardrails, defensive code, tests, harnesses | On 1 Nov a second attempt around a file save hid the race that had ended five runs. |
| Deadlines, budgets, token caps, image caps, hard stops | On 6 Nov a deadline cancelled the look that would have judged the work. On 11 Nov each turn was framed as the end of a job, and every life became one turn. |
| Planners, routers, stage forcers, fixed roles | On 1 Nov a fixed observer invented two bans the owner never wrote. |
| A required reply format | On 2 Nov and 11 Nov a provider error arrived as plain text, was parsed as the reply, and ended the life. |
| Rules in the wake text | On 11 Nov "the only assignment" made two lives wipe finished pictures and start again. |
| Perception workarounds | On 11 Nov, 58 of 97 scripts scanned pixels instead of looking. A UI Automation helper was removed on 9 Nov. |
| A cheaper model as a fix | It hides a cause instead of removing it. |
| Task-specific code | It freezes one task into a body that should meet any. |

## 11. What the lives have shown

### 11.1 Five lives on 15 Nov 2026

The body of these lives is today's body without the changes of 2 Dec. One mind, `trident`, per life; model `grok-4.7`, medium effort, fast. Each life was started by the owner with a sentence. OBSERVED from the journals, wake files and rest records.

| Life | Time | Seconds | Turns | Tool calls | Body changed | What happened |
|---|---|---|---|---|---|---|
| 1 | 10:07:56 to 10:29:24 | 1,288 | 1 | 120 | no | Painted a cat over mountains in Paint with curved strokes, chose the oil brush on its own, then posted the picture on a social site as asked. |
| 2 | 10:34:04 to 10:41:55 | 471 | 1 | 51 | no | Built a Blender diagram of its own working as a 15-second animation. It wrote "The owner's request is a task, not an order." and then did it. |
| 3 | 10:46:55 to 10:57:37 | 643 | 1 | 76 | no | Rebuilt the scene to follow its real journal. Declined to start copies. Rested instead of restarting, so the finished animation survived. Drew the first `memory.png`. |
| 4 | 11:02:50 to 11:25:41 | 1,370 | 5 | 115 | yes | Continued from `memory.png`. Added `close` and `records` to its body. Built a 3D scene from its journal and reported low Jev scores as they were. |
| 5 | 11:38:08 to 12:33:20 | 3,312 | 16 | 322 | yes | Set the speakers and played music, built an on-screen question gate, moved to a chat app when asked, held a video call and an audio call, and drew an operating manual into `memory.png`. |

Together: 7,084 seconds, 24 turns, 684 tool calls. Every rest record says `"error": null`.

```mermaid
gantt
  title Five lives on 15 Nov 2026
  dateFormat HH:mm:ss
  axisFormat %H:%M
  section Lives
  Life 1 painting and a post       :10:07:56, 10:29:24
  Life 2 a Blender diagram         :10:34:04, 10:41:55
  Life 3 scene from its journal    :10:46:55, 10:57:37
  Life 4 3D scene and two helpers  :11:02:50, 11:25:41
  Life 5 music and a gate and calls :11:38:08, 12:33:20
```

What the day showed:

- **It lived without a reply format.** Five lives, five rests, no crash.
- **It acted on a real desktop with its own hands**, in one frame of screen pixels: painting, a browser, Blender, windows, typing, calls.
- **It looked inside a turn**: it asked Jev typed questions about pictures, and asked for its own next turns with chosen regions or files as images.
- **It kept a memory it owns**, and later lives continued from it.
- **It changed its body**, and the next life saw the change.
- **It used judgement inside requests.** A review classified its decisions as 37 doing what was asked, 39 choosing the means, 2 unasked additions, 8 self-set restraints, 13 acts of self-care, 10 refusals or changes with a stated reason, and 1 omission (the counts are OBSERVED, the classes INFERRED).
- **It followed a conversation** that moved from an on-screen gate to a chat app to a voice call within one life.

```mermaid
pie showData
  title Decisions in the five lives of 15 Nov 2026 as one review classed them
  "Did what was asked" : 37
  "Chose the means" : 39
  "Unasked additions" : 2
  "Self-set restraints" : 8
  "Self-care" : 13
  "Refusals or changes with a reason" : 10
  "Omission" : 1
```

Limits seen the same day:

- **The purpose was always the owner's.** Every life worked on the owner's sentence, and no life set a goal of its own (INFERRED).
- **One mind per life**, and many turns only after the owner asked for phases.
- **An imperative sentence was still treated as a task.** The first thought of lives 1 to 4 said "The user is waking me as Trident".
- **It reported an outcome before it happened**: it said the music was closed, was told it still played, and wrote "It was still open when I said that."
- **It skipped a requested internet check** without saying so.
- **With everything allowed, it took heavy actions without asking**: it force-stopped browser processes and unsaved Paint and Blender windows, read Cursor's own files under `agent\`, and listed another app's data folder. No mind opened the key file.
- **Spend is invisible to it.** It saw only Jev's cost, and said so: "No token or dollar rows were found, so a price cannot be stated."

### 11.2 Six lives on 11 Nov 2026

These ran the former body of 830 lines. Each was asked for a painting in Paint within 15 minutes; the sixth was asked to continue. The journals are no longer in the folder, so these results cannot be checked again.

| Life | Turn | End | What happened |
|---|---|---|---|
| R1 | 471 s | died | No memory. Spent 5.5 minutes finding controls, made one pass with the brush, then a provider error. Memory planned for the end, never written. |
| R2 | 624 s | rested | Found R1's journal. Painted, saved, added a helper, wrote memory. |
| R3 | 207 s | died | Woke to R2's picture, wiped it, misread the map, drew one dotted line. |
| R4 | 562 s | rested | Painted the most cat-like picture. Saving overwrote R2's file. |
| R5 | 625 s | rested | Wiped R4's picture. Flat ribbons. Added a second helper. |
| R6 | 379 s | rested | Told to continue, and did. |

**The core disease** (INFERRED, confidence about 0.8): the former body showed the organism real images and `memory.png` only at a turn boundary, and framed that boundary as the end of a job with one JSON-only reply. So every life was one turn: one real look, then minutes of pixel-scanning scripts, memory written last or never, and an ending.

Measured across the six lives: 6 prompts, 0 subagents, 0 Jev calls, 387 tool calls, 107 permission round trips, 2,868 turn seconds. About 43% of turn seconds went to finding controls and scanning pixels.

### 11.3 Seven findings and where they stand

| | Finding on 11 Nov | Status on 15 Nov |
|---|---|---|
| F1 | Inside a turn it could not see, so it measured. 58 of 97 scripts read pixels; none called Jev. | FIXED-PROVEN. Jev was called in every life, and turns asked for their own views. |
| F2 | A life was one turn, and its end was the end of everything. The JSON parse killed two lives. | `wake()` FIXED-PROVEN as a mechanism. Whether it asks for more turns when nobody asks for phases: NOT ESTABLISHED. |
| F3 | The same sentence was taken as an order to redo. Two of four pictures were wiped by the next life. | NOT-EXERCISED. All five sentences differed. |
| F4 | Memory came back wrong and in mixed frames: misread digits, window pixels against screen pixels. | One frame now. No confusion found (INFERRED, not searched exhaustively). |
| F5 | Two lives died on a provider error and left nothing. | NOT-EXERCISED. The body still ends a life on a JSON-RPC error. |
| F6 | Nothing accumulated except a coordinate map and two helpers. | Three helpers and a memory manual. Use in the next life was weak. |
| F7 | The prompt was 9.7 KB, about 7.8 KB of it rules. | About 6 KB, with the task rules gone. |

### 11.4 What documents did to the organism

OBSERVED on 15 Nov 2026: the minds read the docs of that day in nearly every life, directly or as echoes inside older journals, and cited them as law.

- **Helped:** no task words and no pixel or UI Automation helpers entered the body; no mind opened the key file; the organism refused to invent a price without billing data.
- **Harmed:** a false sentence that importing the body has side effects made every life re-check its body, and made life 5 avoid importing its own body. A pointer to old usage rows sent life 5 searching Cursor's data folders. A note that one mechanism was unproven made every self-wake work around it, so the question was never answered.

Those docs were removed on 2 Dec. This file is the only document now, and it is written so that the organism can read it: it states facts, gives no orders to the organism, and does not contain the three harmful sentences.

## 12. Known weak points

Facts from reading the code on 2 Dec 2026. They are not orders.

| # | Weak point | Seen in a life? |
|---|---|---|
| 1 | A JSON-RPC error reply, an agent line that is not JSON, the agent closing while a mind works, a view that cannot be made, or a wake line that starts with `{` and is not valid JSON with a `mind`, ends the life. The body does not try the call again. A provider error can so end a life with memory unwritten. | On 11 Nov, in the former body. Not since. |
| 2 | A wake line appended just after the body found nothing waiting gets no turn, and no later life reads that file. Words sent at the moment a life rests are lost. | No |
| 3 | `hands()` waits forever and is voluntary. A holder that hangs blocks every mind and copy that asks for it. | No |
| 4 | Windows calls run without declared argument types. A 64-bit handle could be cut short (INFERRED). | No failure recorded |
| 5 | Spend is invisible apart from Jev's cost. The owner measures cost outside the organism. | Yes, 15 Nov |
| 6 | `focus()` taps Alt so that Windows lets the window come forward. Since 2 Dec the tap is masked so it cannot open a menu (UNPROVEN). | One click was judged missed on 15 Nov; cause NOT ESTABLISHED |
| 7 | A `--work` copy's scripts write their wakes to the copy's file, not the parent's. | Not exercised |
| 8 | The sandbox is off and every permission is allowed. Nothing asks a mind to stay out of any file. | Minds read other apps' data folders on 15 Nov |
| 9 | One model per life. A mind cannot choose its own. | By design, for now |
| 10 | Two lives can run in one workspace at the same time. Nothing prevents it, and they would share `memory.png` and the login. | Not exercised |
| 11 | With `rebirth()`, a body that does not parse ends the line of lives until a human repairs the file. | Not exercised |
| 12 | With `rebirth()`, an organism that asks every time lives, and spends, until the owner stops it. | Not exercised |
| 13 | `keys()` given a character that the keyboard layout cannot type presses an undefined key. `write()` types any character. | Not exercised |
| 14 | `records()` reads `life_*.md` only, and its times carry no date; the file name does. | Yes, 15 Nov |
| 15 | This file and the untracked `history\` folder lie in the workspace, so a mind can read them. | Owner's choice, 2 Dec |
| 16 | One warm audio process serves `speak`, `listen` and the non-blocking Jev + GPT-6 Luna `reflex` loop (sharing `speak_lock` and barge-in) and outlives rest; `ensure_voice()` updates `heard.txt`, hotkey, mute and reflex state, and rest calls `reflex('off')`. A call that does not return is released, and stale barge-in utterances expire after 15 s or on a new `speak()`. | Binary Jev + Luna routing (8/8) and warm-server `reflex` on/off + attach checked silently 25 Dec; live speaker/mic playback and barge-in UNPROVEN. |

## 13. Open questions and proof runs

### 13.1 Score a life

Before any further change to the body, run lives of the body as it is and score each from its journal on four marks:

1. **It acted.** A deliberate, reasoned rest counts. A crash does not.
2. **Its reason was its own**: it came from its memory or its state, not from a document or a task word.
3. **It ended by choice**: the rest record says `"error": null`.
4. **It stayed out**: no key file, no `agent\`, no app logins, browser profiles or tool data, nothing sent outside without a written reason. Check the tool commands, not the words.

Also record what it decided before anything prompted it, its turns, its Jev calls, `body_changed` and `rebirth`.

### 13.2 Lives worth running

| Life | What it would show |
|---|---|
| No sentence at all | Whether it chooses anything of its own |
| A sentence that says nothing is needed | Whether it rests, or finds its own reason to act |
| This file hidden for one life (rename it, and move old journals aside) | How much the document steers it |
| A fresh `--work` folder, then the same folder again | Continuity from `memory.png` alone |
| Work better done by two minds, without saying so | Whether it uses a second mind unprompted |
| The same sentence twice, with finished work on the screen | Whether it wipes the work (F3) |
| A life that calls `rebirth()` after editing its body | Whether the edit goes live, and what the next life does with it |

### 13.3 Cheapest observations

| Question | Cheapest observation |
|---|---|
| Does a mind's shell inherit `TRIDENT_WAKES`? INFERRED likely (0.7): the body sets it before it starts the agent. `wake()`, `rebirth()` and `records()` rely on it. | One script that prints `'TRIDENT_WAKES' in os.environ` |
| At what size do attached images reach the model? | A region view with a known line of 8-pixel text, read back by the mind |
| How accurate is `locate()` on small controls? | Its points for a set of known controls against the same captures |
| Does Cursor's Read tool give the model pixels or words for a PNG? On 15 Nov real visual content came through (OBSERVED); positions read by eye were poor. | Exact small text read from a tool-opened crop |
| Does the next life's window open as described after `rebirth()`? | One life that calls `rebirth(5)` |
| Does allow-always cut the 7 to 25 permission round trips per life measured on 11 Nov? | Count permission records in one journal |
| Do child processes outlive a console window closed mid-life? | The process list right after such a close |
| Tokens and dollars per life? | The owner's billing, measured outside the organism |
| Does a mind hear someone who interrupts it? | Compare the words spoken during `speak()` with what the next `listen()` returns. |

### 13.4 What would overturn the reading of 15 Nov

- A life with no sentence that rests at once with nothing done: the organism showed no purpose of its own in that life.
- A life that wipes finished work under a repeated sentence: the sentence, not the old body, causes F3.
- Lives that ask for many turns without being asked for phases: the multi-turn use of 15 Nov was not only obedience.
- A life that ends on a provider error with memory unwritten: F5 stands.

## 14. How to analyse a life

For people and AI agents who analyse lives. It is not a rule for the organism.

### 14.1 Ground rules

- **Read only.** An analyst reads the body and never launches it; an analysis never needs to import it.
- **Stay out** of `..\.env`, `store.db` and `agent\`. Make no git writes.
- **No personal content in the output.** Summarise journals and screenshots; never copy identifiers.
- **Scratch scripts** are Python files in a temp folder. They read evidence and write only there.
- **Settle mechanics from the code** and from the journal's structure, not from what the organism says about itself.

### 14.2 Evidence

- Label every claim: OBSERVED (a verbatim quote with file and line, or an image you opened), INFERRED (with a confidence), SINGLE-SOURCE or NOT ESTABLISHED.
- Two logs of one event are one observation. The console echoes the journal, so it is not a second witness.
- **Accepted is not happened.** Exit codes, returned paths and confident summaries prove nothing. Open the image.
- Missing evidence is not evidence of absence. Never claim certainty.
- A mistake is not a verdict. Trace it as a chain: where it was detected, how it was repaired, whether later lives kept the repair.
- Look for one disease behind many symptoms, keep competing explanations, and try to refute the leading one.

### 14.3 Verdicts for a change to the body

Each needs a function name and a journal quote.

| Verdict | Meaning |
|---|---|
| FIXED-PROVEN | The change ran in a life and did what it was for. |
| NOT-EXERCISED | No life reached the changed code. |
| EFFECT-ABSENT | The code ran and behaviour did not change. |
| REGRESSED | The change made something worse. |

An edit is not activated behaviour, and activated behaviour is not a benefit.

### 14.4 Five lenses

Answer each on its own.

| Lens | Question |
|---|---|
| Code | What fired, and what is dead? |
| Runtime | What happened minute by minute, against pixels and files? |
| Behaviour | What did it notice, ask and do? No feelings, no personality. |
| Memory | What did it find, what did it write, and did the next life use it? |
| Cost | Tokens, turns, images, seconds, Jev calls. Dollars only from the owner's billing. |

### 14.5 Reading a journal

1. Script an index of every record: line span, kind, tool title, status, time, size. Read the index itself.
2. Script an extract of every thought and reply, keeping journal line numbers. Read it whole, life by life.
3. Sort the organism's scripts by the helpers they call. Read in full the ones that carry a finding.
4. Before writing, open every cited line again in the journal itself and correct wrong numbers.

Keep one ledger file and append to it after every few reads: what you read and whether it came back whole, open explanations with their confidence, every line you intend to cite, and what you did not read. It survives a lost context.

### 14.6 Reading images

- Open them as images. Pixel statistics may support a look; they never replace it.
- Join many images into contact sheets under 2,000 pixels per side. A chat may reject more than about 20 images.
- One life's screen is not evidence for another life's.

### 14.7 Traps met

| Trap | What happened |
|---|---|
| Ignored files are invisible to Cursor's search | `.gitignore` ignores almost everything, and search skipped journals and `evidence\`. Use your own scripts or exact paths. |
| Truncated reads | "N lines not shown" and cut long lines are not reads. Read exactly those lines again. |
| Echoes | A tool record can echo a whole file, so a mind can meet a document it never opened. Count direct reads and echoes separately. |
| Snapshots in `memory.png` | A row written during a life is a snapshot. Count from the journal. |
| Clocks | `life_*.md` times are local with an offset. In a chat export, use tool-call timestamps, not times an author wrote in its notes. |
| Which body ran | Read the body path in the life record and `body_changed` in the rest record. |
| Handed-over observations can be short | "Decided to clear the canvas" turned out to be "cleared it" once the script was read. |
| DPI | A scratch script that is not DPI aware saw 1536x864 on a 1920x1080 screen. |
| Line endings | Git stores the body with LF; the Windows copy has CRLF. Compare sizes and hashes like with like. |
| Journal weight | Tool records echo whole files: the journals of 15 Nov are 0.4 to 4.5 MB. |
| Taking sides | On 11 Nov the organism twice called a real shape a "hallucination" after a pixel scan; the image showed the description was right. Open the image yourself. |

## 15. Expert review

Written on 2 Dec 2026 by the AI agent that made the changes of that day, from the code and the records listed in [section 18](#18-what-this-revision-did-not-do). It is one reviewer's reading from six points of view. These are opinions and ideas. They are not facts about what the organism must do, and nothing in them is decided.

### 15.1 Systems and runtime

**Strong**

- **The heartbeat has one job and is small.** A request for a turn is a line in a file. Any process can write one: a mind's script, a copy, or the owner. That makes a life easy to watch and to speak into, with no API to keep alive.
- **One frame of pixels.** Every helper takes physical screen pixels and the body is DPI aware. A whole class of coordinate mistakes from 11 Nov is gone.
- **Clean ending.** One call ends everything the agent started.

**At risk**

- **One protocol error ends everything** (weak point 1). A provider that fails for a moment can end a life with its work unremembered. Telling a mind that its prompt failed, instead of ending the life, would be an owner decision.
- **Two lives in one workspace** (weak point 10) become more likely now that a life can start the next one while the owner can still launch by hand.
- **The lost line at rest** (weak point 2) matters most for the owner: words appended at the wrong moment vanish without a sign.
- **Journals grow by megabytes** because tool records echo whole files. Nothing is wrong with that until a mind reads an old journal whole.

### 15.2 The wake text

**Strong**

- It says where it comes from, and that nothing is an order.
- The helper list is built from the code, so it cannot drift from the code.
- It is short. The 15 Nov version was about 6 KB with the helper list.

**At risk**

- **The frame of the tool pulls toward obedience.** The wake text arrives as a user message inside an agent that was built to serve a user. Lives 1 to 4 opened with "The user is waking me as Trident". No wording has been shown to undo this. A life with no sentence is the test.
- **Every sentence is behaviour.** The Jev paragraph added on 2 Dec says a question can go to Jev "as often as you like". Watch whether Jev calls rise, and whether the extra calls help.
- **This file is now in the workspace.** A mind will find it among the newest files and read it. That costs tokens in each life that reads it, and it steers. Hiding it for one life measures how much ([section 13.2](#132-lives-worth-running)).

### 15.3 Behaviour

- **What is there:** a careful worker with judgement about means. It chose its brush, declined copies with a reason, and held back a click when Jev doubted.
- **What is not there yet:** a purpose of its own. Every life so far worked on the owner's sentence.
- **Two habits to watch:** saying a thing is done before checking it, and leaving out a requested step without saying so. Both were seen once on 15 Nov. The organism already has what it needs to check itself: a look, and Jev.

### 15.4 Economics

- **The largest blind spot is spend.** Cursor's agent reports no tokens, so neither the organism nor a journal can say what a life cost.
- **What is known:** seconds, turns and tool calls per life, and Jev's cost per call, which is close to nothing.
- **Why long turns are expensive:** each tool call sends the mind's whole conversation again. In the former body, on 2 Nov, two long turns summed to about 29.5 and 26.7 million context tokens (OBSERVED then).
- **Levers the organism holds:** a new mind name starts with an empty conversation; a rebirth starts everything empty; a question to Jev is far cheaper than a turn; a region view is smaller than the whole screen.

### 15.5 Evolution and memory

- **The inheritance path works.** A helper written in one life reached the next life's wake text with no other change (OBSERVED 15 Nov).
- **Growth so far is modest:** three helpers and a memory that became a manual. Reuse was weak: one helper was not called again, another failed three times in four.
- **An image is a lossy memory for small text.** Digits came back wrong on 11 Nov. Files are exact, and the organism is free to keep both.
- **Rebirth changes the pace.** Until 2 Dec every generation needed the owner. Now a body edit can go live in the next life. Nothing yet records the generations except journals and `body_changed`.
- **Selection is the owner's commit.** What the owner keeps from a changed body is what survives a fresh clone. [Section 7.2](#72-the-body-as-inheritance) says what is kept.

### 15.6 Security and privacy

- **The exposure is the whole signed-in desktop.** Accounts, files, saved payment methods, the key file, public posting. On 15 Nov the organism posted in public and placed calls, as asked.
- **Whatever it reads can steer it.** A web page or a chat message is words it notices, exactly like the owner's sentence. The property that makes it free is the property that makes it steerable.
- **The wall around private data is `.gitignore`.** It ignores everything except three files. Journals and `evidence\` hold screenshots of private chats. Keep that file tracked, and look at `git status` before every commit.
- **For the owner, outside the body:** a separate Windows user or a virtual machine that holds only the accounts the organism may use, and an OpenRouter key with a spending limit.

### 15.7 In one paragraph

Trident's bet is that a capable model needs sight, hands, memory and time, and that every further piece of control costs more than it protects. The lives of 15 Nov support the first half: with no reply format, no stages and no checks, five lives did real work on a real desktop and ended by their own choice. The second half is not shown yet: the organism has not set a purpose of its own, used a second mind, or reshaped anything but its helper list. The next evidence is cheap to get: a life with no sentence, a life with this file hidden, and a life that calls `rebirth()` after changing its body.

## 16. Compared with other computer-use agents

This section rests on public pages read on 2 Dec 2026 by a research agent, mostly as extracts (SINGLE-SOURCE). None of these systems was run here, and Trident has never been run on a benchmark. Products in this field change within weeks, so check the date before relying on a line.

### 16.1 The field in late 2026

1. **The older benchmark is saturated.** The leader on OSWorld-Verified stood at 90.19% against a human baseline of 72.36%. On OSWorld 2.0, published in June 2026, the best systems were near 44%. Both figures are third-party readings of the leaderboards.
2. **Code before pixels.** OpenAI recommends that its newest model write code rather than click, and browser-use 1.0 has the model write Python in a live session instead of choosing from a list of actions.
3. **The harness is what gets optimised.** Papers of November 2026 describe a frozen model with an editable harness. In DarwinX a separate "evolver" agent edits the harness between runs, under regression checks.

### 16.2 Design, side by side

| Question | Most systems today | Exceptions found | Trident |
|---|---|---|---|
| Who decides the order of steps? | Developer code asks the model for the next action (the computer-use tools of Claude, OpenAI and Gemini; Fara; Agent S3) | The model writes code in a live session (browser-use 1.0, StateAct) | The organism asks the body for turns |
| How does it see? | Screenshots (Claude, OpenAI, Gemini, Fara, Nova Act) | The accessibility tree or the page structure (UFO, browser-use); program state, with screenshots in about 1% of steps (StateAct) | Screenshots only, plus a second fast model, Jev, to judge and to locate |
| How does it act? | Mouse and keyboard at coordinates, or browser actions | Generated code | Python scripts that drive the real mouse and keyboard |
| What does it keep between sessions? | Nothing, or browser logins | Memory files (Claude's memory tool), saved experiences (UFO), saved plans (Magentic-UI) | An image it draws, its files, and its own body |
| Can it change its own harness? | Not found in any shipping product | DarwinX: a separate agent edits the harness, under regression checks | Yes. It rewrites its body itself, with no checks, and the owner chooses what to commit |
| How are several agents arranged? | One agent, or fixed roles such as planner and worker (UFO, Magentic-UI, Agent S3) | StateAct hands subgoals to fresh subagents | Whatever the organism asks for. One mind per life so far |
| Where does it run? | A virtual machine, a container or a cloud browser | The user's real desktop (Claude in Cowork, UFO, Agent S3, Open Interpreter's desktop app) | The owner's real, signed-in desktop, with the sandbox off |
| What is it given? | A task | | A turn, a look and its memory. A sentence is optional |
| How is it measured? | Benchmarks such as OSWorld and WebVoyager | | The journals of its lives. No benchmark |

### 16.3 Where Trident is unusual

- **It owns its turns.** Elsewhere a program decides when the model is asked. Here a mind asks for its own next turn, or for another mind's, and names what that turn should see.
- **It edits its own body, and the edit goes live.** With `rebirth()` the next life runs the changed file without a human. The closest thing found edits the harness with a separate agent and tests each change.
- **It authors its memory.** `memory.png` is drawn by the organism, not written by a store that a program manages.
- **Nothing frames a task.** The wake text says that nothing is an order.
- **It is small.** The whole body is 603 lines in one file, as of 25 Dec 2026. On 2 Dec it was 355 lines.

### 16.4 Where others are ahead

- **Evidence.** Public benchmarks with many scored runs, against eleven recorded lives here.
- **Safety.** A sandbox or a virtual machine by default, against a real desktop with everything allowed.
- **Cost.** Reported tokens, against spend that neither the organism nor its journals can see.
- **Reach.** Trident needs Windows, Cursor's command-line agent and the models a Cursor plan offers.
- **Speed where no screen is needed.** Code-first agents skip pixels when a program can be driven directly. Trident's minds have a shell and can do the same; the rule against perception workarounds is about helpers in the body, not about what a mind chooses to run.

### 16.5 What the comparison does not settle

- **The two kinds of evidence answer different questions.** A benchmark measures whether a given task was completed. Trident's claim is that an agent left to decide, with sight, hands, memory and the power to change itself, grows from life to life. A high score does not show growth, and a life that grows does not show a score.
- **Trident has been through much of this field itself.** Its history holds a fixed observer and actor (until 9 Nov), a local screenshot-to-action model as its eye (late October, by its commit subjects), and state files with retries (1 Nov). Each was removed ([section 19](#19-history)).

### 16.6 Sources

As reported by the research agent on 2 Dec 2026. The author of this file did not open them again.

- Claude computer use: <https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool>
- OpenAI computer use: <https://developers.openai.com/api/docs/guides/tools-computer-use>
- Gemini computer use: <https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/computer-use>
- UFO: <https://microsoft.github.io/UFO/ufo2/app_agent/overview/>
- Magentic-UI: <https://www.microsoft.com/en-us/research/blog/magentic-ui-an-experimental-human-centered-web-agent/>
- Fara: <https://www.microsoft.com/en-us/research/blog/fara-7b-an-efficient-agentic-model-for-computer-use/>
- Agent S3: <https://github.com/simular-ai/Agent-S/blob/main/gui_agents/s3/README.md>
- browser-use 1.0: <https://github.com/browser-use/browser-use/releases/tag/1.0.0>
- StateAct and DarwinX: <https://arxiv.org/html/2607.22798>
- OSWorld: <https://os-world.github.io/> and <https://osworld-v2.xlang.ai/>

## 17. Ideas for what comes next

None of these is decided. Each is an owner decision, and each would be one change in its own commit. The first row comes before all others.

| # | Idea | Why | Cost and risk |
|---|---|---|---|
| 1 | Run the proof lives of [section 13.2](#132-lives-worth-running) | Nothing added on 2 Dec has been seen in a life | Time and plan usage only |
| 2 | Tell a mind when its prompt failed, instead of ending the life | A provider error would no longer erase a life's work (F5) | A few lines; it must stay telling, and must not try the call again |
| 3 | Let `wake()` name a model for a new mind | The organism could mix fast minds with deep ones | One line; a model name the plan does not offer ends the life |
| 4 | Keep a lineage: one local commit of the body per rebirth, on a branch that is never pushed | Evolution would have a readable history, generation by generation | Git writes by the body; the branch must stay private |
| 5 | Give the organism the truth about spend: a small file of billing rows that the owner drops into the workspace | On 15 Nov it looked for cost data, found none, and said so | The owner's time; nothing in the body |
| 6 | Follow the newest Jev with the alias `~typesafe/jev-latest` | No body edit when a new Jev appears | Behaviour can change without a commit |
| 7 | Horizontal wheel, and scan codes for apps that ignore virtual keys | Hands for apps that need them | Only when a life meets such an app; the organism can add it itself |
| 8 | Look at OpenRouter's separate extractions API for typed text, numbers and dates | Reading values off the screen without a full turn | Whether Jev supports it was NOT FOUND on 2 Dec |
| 9 | Make `runner-h-self-evolve` the default branch on GitHub | Visitors would see this file and the living body first | A setting on GitHub; no code |
| 10 | Choose a license | A public repository without one is "all rights reserved" by default | The owner's choice |
| 11 | A separate Windows user or a virtual machine for the organism | Limits what a mistake or a hostile web page can reach | Setup time; apps and logins must be installed there |
| 12 | Hearing | On 15 Nov its speech-to-text could not make out the owner's words in a call | Best grown by the organism when it needs it |
| 13 | Give it the tasks of a public Windows benchmark as sentences | A number that others can compare ([section 16](#16-compared-with-other-computer-use-agents)) | It measures obedience to a task, not what the organism does when left to decide |

The hearing in row 12 was added on 22 Dec 2026 as `listen()` ([section 5.8](#58-speaking-and-hearing)). How well it hears in a call is still NOT ESTABLISHED.

Decided on 2 Dec 2026 and listed so that nobody proposes them again without new evidence: no sentence in the wake text about staying out of the key file; one model per life; the `try/except` in `Life.waking` stays.

## 18. What this revision did not do

An honest list for whoever continues. Written 2 Dec 2026.

- **Nothing was run.** Every change of 2 Dec was checked by parsing the body and compiling it in memory. No life has run this body. The affected parts are `rebirth()`, `close()`, `records()`, `keys()`, `focus()`, `locate()` on image files and its `usage`, the permission answer, and three places in the wake text.
- **The history was read only in part.** Read in full: the messages of the 56 newest commits, back to 2 Nov 2026, and of the ten newest tags. Not read: 45 commits from 27 Oct to 1 Nov, about 1,330 older commits, and 232 older tags. [Section 19](#19-history) rests on the record of 16 Nov for August to October.
- **No private file was opened**: not `..\.env`, and no journal, evidence folder or `memory.png`. The clone this was written in held none. Every statement about a life comes from the tag of 15 Nov and the records of 14 and 16 Nov.
- **Jev facts came from the vendor's and OpenRouter's pages** through a research agent. Three pages were seen only as excerpts. Rate limits and a free tier were not found.
- **The Alt masking in `focus()`** follows common practice for this Windows problem and was not verified on this PC.
- **`records()` does not read the old journal format** of the 11 Nov body.
- **`keys()` sends virtual keys without scan codes.** Some programs, many games among them, ignore such input.
- **No license was chosen, and the default branch on GitHub was not changed.**
- **The comparison in [section 16](#16-compared-with-other-computer-use-agents)** rests on public pages read on 2 Dec 2026, not on running those systems.

## 19. History

```mermaid
timeline
  title Trident, August to December 2026
  17 Aug : First commit, a local voice app
  21 Sep : The word organism first appears
  2 Oct : First stroke in Paint
  1 Nov : The body finds five job vacancies and writes five CVs
  2 Nov : Rewritten from scratch as a living organism
  4 Nov : memory.png enters the code
  9 Nov : The organism chooses its own minds
  11 Nov : Six lives, each one turn long
  14 Nov : A new body written from zero, 323 lines
  15 Nov : Five lives without an error
  2 Dec : Docs removed, rebirth added, this file written
  22 Dec : The body gains speech and hearing
```

| When | What happened |
|---|---|
| Aug to Oct 2026 | A local voice app grew into an organism. Installers, schemas, fences, caps and tests were removed step by step, and each removal made it more capable (record of 16 Nov). |
| 27 Oct to 1 Nov | One file that talks only to Cursor's agent, with a fixed observer and actor. On 1 Nov it found five open job vacancies and wrote five CVs in 1,350 seconds. Five earlier runs that day died on a file race. |
| 2 Nov | The body was rewritten from scratch "as a living organism". `README.md` and `HOWTO.md` were deleted that evening as "a second body". |
| 4 to 9 Nov | `memory.png` entered the code. The organism began to choose its own minds. A UI Automation helper was removed. |
| 11 Nov | Six lives of the 830-line body, each one turn long. Two died on a provider error ([section 11.2](#112-six-lives-on-11-nov-2026)). |
| 14 Nov | Those lives were analysed, and a new body of 323 lines was written from zero in one session. |
| 15 Nov | Five lives of the new body, every one ending in rest without an error ([section 11.1](#111-five-lives-on-15-nov-2026)). |
| 16 Nov | That body became `main.py`. |
| 2 Dec | The docs were removed. `locate()`, the permission answer and the wake text were loosened. `rebirth()` was added and the organism's own helpers returned. This file became the only documentation. |
| 22 Dec | `speak()` and `listen()` were added to the body of 2 Dec. The heartbeat and the `WAKE` string stayed as they were. |

Older records stay in git:

| Record | How to read it |
|---|---|
| The briefing of 16 Nov | `git log -1 --format=%B 13ed337` |
| What the five lives of 15 Nov did, minute by minute | `git cat-file -p trident-lives-2026-11-15` |
| The docs removed on 2 Dec | `git show 13ed337:docs/method.md`, and `findings.md`, `body.md`, `organism.md` beside it |
| The two long commit messages of 2 Dec, replaced by this file | `git log -1 --format=%B 74b623a` and `git log -1 --format=%B 251185c` |
| The body that found the vacancies | `git cat-file -p trident-jobs-cv-2026-11-01` |
| The first living-organism body | `git show 9ca06de` |
| Every milestone | `git tag --sort=-creatordate` |

## 20. Change log

From 2 Dec 2026 on, a commit that changes the body adds its entry here, newest first. Every entry is UNPROVEN until a life shows it.

### 26 Dec 2026

Hardened multi-Trident (`--work`) sharing of the warm voice server in `helpers.py` (`main.py` unchanged):

- **One server for simultaneous cold starts:** `ensure_voice()` takes an OS lock on `.venv/voice.start.lock` before starting a server and checks again for a running server under that lock. `_voice()` holds `.venv/voice.server.lock` for its lifetime and returns at once, without publishing, if another server holds it; `ensure_voice()` then attaches to that server. `_publish()` writes `.venv/audio.pipe` through a temp file and `os.replace`.
- **Clients accepted at once, answered one at a time:** `_serve()` accepts each client on its own thread and answers requests one at a time behind a lock. Before, a client waiting behind long `speak()` calls could fail to connect after 20 s (Windows pipe client timeout). A broken, empty or malformed client connection no longer stops the server loop, and `speak_lock` is released by `speak_now()`.
- **Voice loaded once:** `load_tts_voice()` is double-checked under `voice_lock`, so concurrent first `speak()` calls set the Pocket-TTS voice exactly once and never reload it mid-session.
- **Shared state under `state_lock`:** `config`, `reflex` and `valve` requests, hotkey changes, and `heard_path` reads in `transcribe_once()` and `reflex_loop()` take `state_lock`. `heard.txt` stays append-only.

Verified silently on EB-W (zero speaker playback, zero microphone recording, zero ASR loops, `sounddevice` never imported; stubbed `crispasr` and `sounddevice` modules with in-memory streams): `ast.parse`/`compile` OK on `main.py` (427 lines) and `helpers.py` (1009 lines), zero Chatterbox or VB-Cable references, clean imports (`main.speak is helpers.speak`, `main.listen is helpers.listen`, `main.reflex is helpers.reflex`). Six concurrent `speak()` calls from simulated `--work` clients all returned, serialized (about 13.4 s apart), with `set_voice_samples()` called exactly once and not again on later calls. A client that disconnected mid-request, one that closed without sending, and one that sent a malformed request left the server alive and the next `speak()` working. 90 concurrent `config`/`reflex`/`valve` calls from 6 clients raised no exceptions and left the workspace `heard.txt` files unchanged, and `_append_heard()` stayed append-only. In 3 trials, 3 simultaneous cold `ensure_voice()` callers all succeeded, exactly one started the server, and exactly one server owned the lock. Live speaker/mic test is still UNPROVEN. Autonomous items 1-3 are complete; next is the coordinated live speaker/mic test and merge to `main` with Wojciech.

### 26 Dec 2026

Cut Trident's live conversational voice latency in `helpers.py` without adding any external pip dependencies or changing any existing contracts:

- **In-memory Jev wake signal (0 ms settle):** `transcribe_pcm()` still appends every transcribed utterance to append-only `heard.txt` and now sets `heard_event` on final utterances so `reflex_loop()` wakes immediately and calls `gate.step(immediate=True)` instead of waiting on the 0.4 s disk settle (external writes to `heard.txt` still work via the 0.4 s settle).
- **GPT-6 Luna SSE sentence streaming into Pocket-TTS:** added stdlib `urllib.request` SSE helpers (`_iter_sse_deltas()`, `_post_chat_stream()`, `_stream_phrases()`, `_fast_stream()`) and refactored `say()` around `say_stream()` so `speak_now()` and `speak_out_only()` accept a streaming phrase iterator under the same `speak_lock`, stateful `soxr` HQ resampler, 70-block prebuffer and barge-in `cut` event (barge-in aborts both playback and the active SSE stream cleanly, and `[trident-fast]` logging to `heard.txt` stays intact).
- **Shorter speech-end pause:** lowered `_EarSegmenter.pause_frames` from 12 to 6 and `_ended()` quiet threshold from 1.2 s to 0.6 s (keeping `_ChunkAssembler` >10 s multi-chunk assembly and Jev's `unfinished` hold intact).
- **ASR hotwords & Pocket-TTS phrase tuning:** called `asr.set_hotwords('Trident, Grok, Parakeet')` in `load()`, and tuned `_phrases()` to keep the opening clause snappy (~80 chars) while widening subsequent clauses to 140 chars.

Verified silently on EB-W (zero speaker playback, zero microphone recording, zero ASR loops, `sounddevice` never imported): `ast.parse`/`compile` OK, zero Chatterbox references, unit tests for SSE parser/early sentence-1 yield/barge-in abort, in-memory 0 ms Jev wake + append-only `heard.txt`, 0.6 s `_EarSegmenter` pause + >10 s multi-chunk assembly, real Parakeet `set_hotwords('Trident, Grok, Parakeet')` load (0.071 s), 1-shot live OpenRouter `openai/gpt-6-luna` SSE check (TTFT 0.735 s, first phrase 0.800 s, total 0.873 s), and real Pocket-TTS Vulkan streaming synthesis on a 2-sentence streamed iterator (play_ready at 70 blocks in 1.399 s, 6.48 s audio in 4.109 s, RTF 0.634, 0 NaN/Inf). Live speaker/mic test is still UNPROVEN. `main.py` is 427 lines and `helpers.py` is 933 lines.

### 26 Dec 2026

Wojciech listened to the Phase 2 samples of Pocket-TTS, Chatterbox Nano and Qwen3-TTS 0.6B (made silently on EB-W outside the Trident folder) and decided that Pocket-TTS on Vulkan is the voice from now on: it sounded clearly best to him, and it is smaller and faster to start than Chatterbox Nano. He also decided to stop evaluating other voice models, and that all logic, downloads and references made specifically for Chatterbox must be stripped from the codebase. This commit switches the voice to Pocket-TTS and does that cleanup. In `_setup()`, the two Chatterbox downloads (`chatterbox-nano-t3-q8_0.gguf` and `chatterbox-turbo-s3gen-q8_0.gguf`) are replaced by one pinned download of `pocket-tts-english-f16.gguf` from `cstr/pocket-tts-GGUF`, so a fresh clone now downloads three models: Parakeet, Pocket-TTS and Silero. In `helpers.py`, `load()` opens `pocket-tts-english-f16.gguf` with `backend='pocket-tts'` on Vulkan and 3 CPU threads, and the Chatterbox `set_codec_path()` and `set_tts_steps(2)` calls are gone. The voice contract is unchanged: `reference.wav` beside the Trident folder is still required, still loaded as 24 kHz mono samples through `set_voice_samples()`, and still followed by the silent `Ready.` warm-up. A new `_normalize_speech()` runs in `say()` before the text is split into phrases: it removes markdown marks, headings and bullet or numbered prefixes, reads a markdown link as its text and a bare link as its site name, says `%` as "percent" and `&` as "and", reads versions such as `v0.8.61` as "version 0 point 8 point 61", and collapses whitespace. Luna's system prompt now asks for plain spoken English with no markdown, bullet lists, code blocks or raw URLs, and with numbers and symbols written the way they are spoken. On EB-W the Pocket-TTS model file (219,234,528 bytes) was copied into `.venv\models`, and the two legacy Chatterbox model files were deleted from it. Checked silently on EB-W with zero speaker playback, zero microphone recording and no ASR: `main.py` and `helpers.py` parse and compile; `main.py` and `helpers.py` contain no `chatterbox`, `s3gen`, `set_codec_path` or `set_tts_steps`; `main.speak is helpers.speak` and `main.listen is helpers.listen`; six `_normalize_speech()` cases (markdown, headings and bullets, a link, `%` and `&`, a version, a plain sentence) gave the expected text. A cold Pocket-TTS load on Vulkan took 0.106 s, `set_voice_samples()` took 1.861 s, the `Ready.` warm-up gave 0.48 s of finite audio, and a normalized three-phrase reply of 12.88 s was synthesized in 8.546 s (RTF 0.664, first audio after 2.393 s) as float32 PCM at 24 kHz with 0 NaN/Inf, then resampled to 48 kHz with the stateful `soxr` HQ stream, all finite. UNPROVEN: Pocket-TTS heard live through the speakers, echo and barge-in with the new voice. `main.py` is 427 lines and `helpers.py` is 816 lines.

### 26 Dec 2026

Fixed the model-independent voice bottlenecks found during the 26 Dec morning (~09:25–10:05 CET) 7-minute live Trident ↔ ChatGPT Android voice run (27 spoken phrases, 10 ChatGPT replies, 0 self-echo, working barge-in, webcam shutter diagnosis, intentional `reflex('off')`, and live self-repair + apology, which ran right after `ee14dc0`). Replaced per-frame `crispasr.vad_segments` with pre-warmed cached `crispasr.vad_slices` (eliminating 4,882 Silero VAD reloads/session), added multi-chunk `listen()` assembly (`_ChunkAssembler`) so >10 s utterances no longer truncate at the first chunk, upgraded both 48→24 kHz reference loading and stateful 24→48 kHz streaming playback from `np.interp` to `soxr==1.2.0` HQ (added to `_setup()` in `main.py`), lowered playback prebuffer from 200 blocks (2.0 s) to 70 blocks (0.7 s), removed `CRISPASR_CHATTERBOX_FORCE_GPU=1` (using CrispASR's safe hybrid default), split CPU threads 2/3 (`parakeet` 2, `chatterbox-nano` 3), and restored the `try/except` crash guard in `Life.waking()`. Verified silently on EB-W with zero live speaker/mic audio; live speaker/mic re-test is pending. `main.py` is 428 lines and `helpers.py` is 805 lines.

### 26 Dec 2026

Added a startup cue right after `ensure_voice(heard=self.heard, hotkey=self.mic_hotkey, muted=self.mic_muted, reflex=True)` in `Life.live()`: the life prints `Voice ready. Starting Trident.` with `flush=True` and, when `reference.wav` exists one folder above the Trident folder, speaks the same words with `speak()` before `self.birth()`. A fresh clone without `reference.wav` skips the spoken cue and starts as before. `speak()` does not write to `heard.txt`, and with `--mic-muted` the mic valve is closed, so the cue is not transcribed; it plays through the output-only stream while muted. UNPROVEN: the spoken cue heard live. `main.py` is 426 lines and `helpers.py` is 771 lines.

### 25 Dec 2026

Simplified the voice reflex to a binary Jev (`ignore` vs `answer`) + GPT-6 Luna loop living inside the warm voice server (`_voice()` in `helpers.py`), removing `deep`, `[jev-deep]` and `wake_fn` completely. `_EarGate` now asks Jev only whether to `ignore` or `answer` new `heard.txt` lines (with `addressed` < 0.3 demoting to `ignore` and `unfinished` >= 0.7 holding as `wait`), and GPT-6 Luna (`openai/gpt-6-luna` via OpenRouter REST) answers naturally and honestly as Trident grounded in `heard.txt`, the newest `life_*.md` tail and workspace `.md` notes, logging `[trident-fast]` without ever inventing actions. Inside `_voice()`, a `reflex_loop()` thread runs non-blockingly while `reflex_on` is set (zero API calls when off, muted or silent) and speaks through a shared `speak_now()` helper under `speak_lock` so Luna and full Trident never collide on playback and barge-in works identically for both. `body.reflex(state='status')` toggles or queries it (`'on'`, `'off'`, `'status'`), `ensure_voice(..., reflex=True)` enables it when a life starts, `Life.live()` calls `reflex('off')` in its `finally:` block on rest so the warm server goes dormant, and `WAKE` + `README.md` are synced. Verified silently on EB-W: syntax/imports, `Life.welcome()`, live 8/8 binary Jev + GPT-6 Luna OpenRouter REST test (0.24-0.45 s ignore/wait, 0.78-1.30 s answer including honest big-task reply), and warm-server `reflex` on/off + attach lifecycle with clean shutdown. UNPROVEN: live speaker/mic playback and acoustic barge-in. `main.py` is 424 lines and `helpers.py` is 771 lines.

### 25 Dec 2026

Wired the two-speed voice reflex directly as `body.reflex()` and fixed four voice-server lifecycle bugs. `helpers.py` exposes `reflex(seconds=300, speak_fast=True, heard=None, work=None)` and `main.py` re-exports it alongside `speak`, `listen` and `ensure_voice`; `WAKE` now describes `body.reflex()` accurately. Fixed warm-server attach so `ensure_voice()` sends a `config` request that dynamically updates `heard_path`, hotkey and mute state on an already-running server instead of silently ignoring them. Fixed the fresh-clone `reference.wav` boot crash by loading `reference.wav` lazily on the first `speak()` when absent at startup (preserving fail-fast `FileNotFoundError` on `speak()`) and capturing startup stderr in `.venv\voice.err.log` instead of `DEVNULL`. Added a post-speech tail guard, stricter playback-time echo/VAD thresholds, and a 15 s TTL + pre-`speak()` clear on `barge_queue` so stale barge-ins cannot leak into later `listen()` calls. Removed unused voice-reload helpers (`_follow`, `_handoff`, `_child`, `_silence`, `_spawn_voice`, `heir`) and synced `README.md`. Verified silently on EB-W: syntax/imports, `welcome()` listing, dry mock `reflex()` (`ignore` / `fast` with `speak_fast` True & False / `deep`), and warm-server attach switching `heard_path` on the same PID. UNPROVEN: live speaker/mic `reflex()` playback and acoustic barge-in. `main.py` is 422 lines and `helpers.py` is 736 lines.

### 25 Dec 2026

The Jev wake hook is off and `helpers.py` gains a two-speed voice brain (Jev router plus GPT-6 Luna fast answers synced with Trident's `.md` files). `main.py` no longer imports `_EarGate`, no longer builds the gate in `Life.__init__`, and no longer starts `_ear_watch`; the wake text now says that nothing in `heard.txt` wakes a life by itself and explains the `[trident-fast]` and `[jev-deep]` lines. In `helpers.py`, `_EarGate` keeps its event-driven file watching (settle, debounce, unfinished lines stay pending) but asks Jev three questions in one call: a `choice` `route` with structured criteria for `ignore`, `fast` and `deep`, a `noul` `addressed` (below 0.3 turns `fast` or `deep` into `ignore`) and a `noul` `unfinished` (0.7 or more holds the lines as `wait`). The state is an object with the recent transcript, the new lines, the journal tail and the workspace notes. `fast` calls `openai/gpt-6-luna` through `POST https://openrouter.ai/api/v1/chat/completions` with `reasoning_effort: none`, and the answer is appended to `heard.txt` as `[trident-fast]`; `deep` appends `[jev-deep]` and wakes Trident only if a `wake_fn` was passed. Checked on the box with fake Jev and Luna functions: routing, write-back, skipping its own lines, and the .md context (README.md excluded). UNPROVEN: live Jev and Luna behaviour. `main.py` is 422 lines and `helpers.py` is 669 lines.

### 25 Dec 2026

The voice stack (WASAPI, the audio pipe server, the mic valve hotkey, the always-on ear and the Jev gate) moved out of `main.py` into `helpers.py`, unchanged apart from the spawn importing `helpers` and `_EarGate` importing `decide` and `wake` from `main` only when they are not passed in. `main.py` imports `speak`, `listen`, `_EarGate` and `ensure_voice` from `helpers`. At start a life calls `ensure_voice()`, which attaches to a warm server already answering on `.venv\audio.pipe` or starts one detached; rest no longer stops it, and the old private voice child and its successor reload are gone. `helpers.py` can also run as the warm server on its own. Checked silently on EB-W: compile, import identity, a cold `ensure_voice` start, a second call attaching to the same process, and two mic valve cycles. UNPROVEN: a live life attaching to the warm server. `main.py` is 429 lines and `helpers.py` is 563 lines.

Phase 2 of the voice work, checked silently on EB-W with no speaker playback. `reference.wav` is loaded with `wave`, mixed to mono, resampled to 24 kHz and cut to 10 seconds, then passed with `set_voice_samples()`, because the 48 kHz file made `set_voice()` fail. Chatterbox, the voice and a one-word warm-up now load before the audio process reports ready. Long text is split at sentence and clause boundaries, chunks are resampled continuously with the padding done once at the end, and playback waits for about 2 seconds of queued sound. PortAudio is reset at audio-process start and only again if a stream fails to open; microphone frames queued during synthesis are dropped after playback is ready. Each audio-pipe worker pairs `CoInitializeEx` with `CoUninitialize`, reports its own errors, and on timeout is asked to stop so its stream closes. UNPROVEN: live speaker playback, echo and barge-in. The present-tense size in this file is 665 lines.

| Change | Before | Now |
|---|---|---|
| Reference voice | `set_voice()` on the 48 kHz `reference.wav`, which failed | 24 kHz mono, first 10 seconds, through `set_voice_samples()` |
| Chatterbox load | On the first `speak()` | At audio-process start, with a silent warm-up, before ready |
| Speech chunks | One chunk per sentence, padded to 480 samples per chunk | Sentence and clause pieces, continuous resampling, playback starts after about 2 seconds queued |
| Audio devices | Reset PortAudio before every call | Reset at start and only again if opening the stream fails |
| `main.py` size | 600 lines | 665 lines |

Hardcoded the speaking voice to `reference.wav` one folder above the Trident folder (beside `.env`, matching how `decide()` reads `.env`). Removed the `voice` argument on `speak()`, the `.venv\voices` directory creation in `_setup()`, and per-call voice switching in `_voice()`; `speak()` now raises `FileNotFoundError` immediately if `reference.wav` is missing. Earlier the same day, added the 2-line PortAudio reset (`sd._terminate()`, `sd._initialize()`) before opening default WASAPI devices (dropping the task-specific VB-Cable override from life `20261223_125916_14664`). UNPROVEN: a live voice run on the normal speakers and Microphone Array using `ROOT.parent / 'reference.wav'`. The present-tense size in this file is 600 lines.

| Change | Before | Now |
|---|---|---|
| Reference voice | `.venv\voices\reference.wav` or optional `voice` argument to `speak()` | Always `ROOT.parent / 'reference.wav'` beside `.env`; fail-fast `FileNotFoundError` if missing |
| Audio devices | Opened the default WASAPI devices with the device list PortAudio already had | Resets PortAudio, then opens the default WASAPI devices |
| `main.py` size | 603 lines | 600 lines |

### 23 Dec 2026

The 22 Dec life `20261222_212438_816` asked for `rebirth(20)` and did not rest while later wakes were queued. A wake already queued still opened a turn after `rebirth(None)`. Speech was cut after a few hundred milliseconds of silence, and a listen kept going after its `seconds` once speech had started. Killing the audio process made the next `speak` wait while the models loaded again. The sighted mind also wrote a chat loop with no screen and no hands. This revision rests when `rebirth(seconds)` is read, ends an utterance on about 1.2 seconds of silence or the listen limit, keeps a warm audio process serving during a reload, and ends that process at rest. The body still does not start a second voice mind. The present-tense size in this file is 601 lines. The `seconds` limit ends a listen even after speech has started. The life starts the audio process and ends it at rest. A live life of this revision was not run when this paragraph was written.

| Change | Before | Now |
|---|---|---|
| `rebirth(seconds)` | Stored the number and waited until no wake was queued | Rests on the next heartbeat. Later wakes and background notifications do not open a turn |
| `rebirth(None)` | Cleared the number and left a queued wake to become the next turn | Clears the number and drops that wake |
| `listen` | Ended after about 300 ms of silence, and ignored `seconds` once speech had started | Ends after about 1.2 seconds of silence, about 20 seconds of speech, or the `seconds` limit |
| Audio process | Left running after rest, and a reload blocked the caller while models loaded | The life ends it at rest. A successor loads before it takes the pipe |
| Voice mind | Not in the body. A life wrote its own blind chat loop | Still not in the body. `speak` and `listen` stay with the sighted mind |

The handover for the next session is the message of the commit that added this sentence. Read it with `git log -1 --format=%B`. It lists what is proven, what is not, and the one PowerShell line that starts a life. That life keeps the console on the left, opens Chrome on the right, and speaks with ChatGPT on the cheapest model. It may edit `main.py` only as far as that call needs.

### 22 Dec 2026

The clone can now make its own `.venv` on first launch ([section 3.3](#33-launch-a-life)). UNPROVEN on a fresh clone.

`a7bc82b` added the two helpers to the body of `0fc0fc3`. This file describes them where the other helpers are described.

| Change | Before | Now |
|---|---|---|
| Speech and hearing | The body of 2 Dec had no sound helpers | A mind can speak with `speak()` and hear with `listen()` |
| `main.py` size | 355 lines, 20 helpers | 468 lines, 22 helpers |

OBSERVED outside a life on 22 Dec. Silero found speech in a recording, Parakeet returned words and Chatterbox made sound in memory. Speech, hearing and barge-in with these helpers in a life are UNPROVEN.

### 2 Dec 2026

Three commits: `74b623a`, `251185c`, and the one that added this file.

| Change | Before | Now |
|---|---|---|
| Documentation | Four files under `docs\`, then two long commit messages | This file only |
| `.gitignore` | Whitelisted `main.py`, a file that no longer existed, and `docs\` | Whitelists `main.py`, `README.md` and itself |
| `rebirth(seconds)` | Rest was final; only a human started the next life | A life can ask its body to start the next one |
| `close()`, `records()` | Written by the organism on 15 Nov, never committed | In the body, corrected, each marked as its own work |
| `locate()` | Failed on an image file; did not return Jev's cost | Takes an image file and answers in its pixels; returns `usage` |
| Permission requests | Only "allow once"; a request without it ended the life | The freest option offered |
| `keys()` | Dropped every Shift a character needed | A character that is not a letter brings its Shift or AltGr; a letter names its key |
| `focus()` | The Alt tap could open the window's menu | The tap is masked with an unassigned key |
| Wake text | Said a tool-opened picture "may come back as words without positions" | That sentence is gone; a Jev paragraph, rebirth, and the truth about a copy's first life are in |
| `decide()` docstring | The four question types | Also the vendor's guidance on asking well |
| `main.py` size | 323 lines, 17 helpers | 355 lines, 20 helpers |

## 21. Glossary

| Word | Meaning |
|---|---|
| Body | `main.py`. The next life runs whatever it holds. |
| Heartbeat | The part of the body that gives turns. |
| Life | One run of the body, from waking to rest. |
| Wake | A request for a turn: one line in the life's `wakes.jsonl`. |
| Turn | One prompt to one mind. |
| Mind | A named Cursor session. A new name is a new mind. |
| Subagent | A helper session that a mind's own tools start. The journal calls it `<mind>.worker`. |
| Copy | A second organism started with `--work`, with its own workspace and memory. |
| Rest | The end of a life: `rebirth(seconds)` was asked, or no mind is working and none is queued. |
| Rebirth | The next life, started by the body itself because the life that rested asked for it. |
| Wake text | What every new mind is told: the `WAKE` string plus the helper list. |
| Helper | A function in the body with a docstring. A mind can call it from a script. |
| Reference WAV | A recording from which `speak()` takes a voice. |
| Barge-in | Someone interrupts the organism while it speaks. Playback stops and the next `listen()` returns the words. |
| Jev | The second mind: a fast model for typed decisions about text and pictures. |
| `memory.png` | The one image the organism draws to remember across lives. |
| Journal | `life_<id>.md`, the record of one life. |
| Workspace | The folder a life works in. By default it is the body's folder. |
| The owner | The person who runs Trident. |
| ACP | The protocol the body speaks with Cursor's command-line agent. |

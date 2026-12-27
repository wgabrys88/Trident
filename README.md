# Trident

**A living organism on a Windows computer.** Its body is `main.py` (427 lines of Python 3.11) — a thin heartbeat giving turns, sight of the screen, hands and a memory image — paired with `helpers.py` (1,009 lines), which holds the local voice stack and fast voice reflex. Everything else belongs to the organism: what to do, whether to do anything, how many minds to be, when to rest, whether to live again, and what its own code becomes.

Trident is not an agent that runs tasks, and it is not a tool with a goal.

> [!NOTE]
> **If you are Trident** and you are reading this inside a life: this file describes you, it does not command you. Nothing here is an order. Importing your body from a script is how you use your hands and voice. The rules in [section 10](#10-rules-for-people-and-ai-agents) are for people and AI agents who work on your body from outside a life.

| | |
|---|---|
| Body | `main.py` (427 lines, Windows, Python 3.11) and `helpers.py` (1,009 lines, detached warm voice server and fast voice reflex) |
| Speech and hearing | `speak()`, `listen()`, `ensure_voice()` and `reflex()` live in `helpers.py` and are re-exported by `main.py`. Local Pocket-TTS (Vulkan), Parakeet TDT 0.6B v3 (CPU) and Silero VAD v6.3.0. |
| Minds | Cursor agent sessions, driven by the body over ACP |
| Second mind & fast reflex | Jev (`typesafe/jev-1.14` on OpenRouter) for typed decisions and locating (~0.1 s), and as the binary router for the warm server's fast voice reflex with GPT-6 Luna (`openai/gpt-6-luna`, OpenRouter SSE) |
| Memory between lives | `memory.png`: one image the organism draws, plus workspace files |
| Tracked files | `main.py`, `helpers.py`, `README.md`, `.gitignore` |
| Living branch | `runner-h-self-evolve` (`main` holds the fast-forwarded 27 Dec 2026 voice-stack baseline; the prior 2 Dec 2026 `main` is preserved at tag `BEFORE-VOICE-STACK-MAIN-2026-12-02`) |
| Written | 2026-12-02; audited line by line and rewritten against live code and runs on 2026-12-27. Facts carry the date they were observed. |

Labels used in this file:

- **OBSERVED**: seen in a journal, a file, an image or git.
- **INFERRED**: reasoned from evidence, with a confidence where one was recorded.
- **SINGLE-SOURCE**: one outside source, not verified here.
- **NOT ESTABLISHED**: unknown.
- **UNPROVEN**: written in the code, not yet seen in a live life.

"The owner" is the person who runs Trident.

> [!IMPORTANT]
> **Proven as of 26 Dec 2026 (OBSERVED):** five error-free desktop lives on 15 Nov 2026 (`trident-lives-2026-11-15`), a live 2-party open-speaker voice conversation on Pocket-TTS Vulkan with zero self-echo (`trident-voice-live-chatgpt-2026-12-26`), and a full 12-minute live 3-way organism run combining voice, vision, desktop control and autonomous cognitive self-regulation (`trident-organism-live-3way-2026-12-26`).
> **Still UNPROVEN:** a live timed `rebirth(seconds)` wait on the fixed `Pulse` heartbeat, live acoustic barge-in during streaming GPT-6 Luna on Pocket-TTS, and several `--work` lives sharing one warm voice server in a live room.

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
- It chooses how many minds to use, how to arrange them, whether to keep its fast voice reflex on or off, and when to rest.
- It can rewrite its own body. The next life runs what it leaves.
- It can ask its body to start its next life, so it can live again without a human.
- Its minds are Cursor agent sessions (default `grok-4.7-medium-fast`).
- Jev (`typesafe/jev-1.14`) is a second mind beside them: a fast, low-cost model that answers typed questions about words and pictures, and routes live speech for the fast voice reflex.
- `memory.png` is one image the organism draws on. It is the memory between lives.

### What it can do

Each item is OBSERVED on 15 Nov or 26 Dec 2026 unless it says otherwise.

- **See** the real screen as images: the whole desktop at waking, and any region or image file it asks for.
- **Act** with the real mouse and keyboard: click, double-click, drag, draw curved strokes with a human wobble, turn the wheel, press key chords, type text in any language.
- **Find things** on the screen by describing them to Jev (`locate()`), and **judge** what it sees with typed questions (`decide()`).
- **Manage windows**: list them, bring one to the front, move and size them, ask one to close.
- **Speak and hear live** on normal open speakers and microphone (OBSERVED 26 Dec 2026): `speak()` clones `..\reference.wav` via Pocket-TTS on Vulkan; `listen()` returns one spoken English utterance segmented by Silero VAD v6.3.0 (0.6 s end-of-speech pause, multi-chunk assembly for >10 s speech) and transcribed locally by Parakeet TDT 0.6B v3 on CPU; an always-on ear appends timestamped lines to `heard.txt`.
- **Run a two-speed voice mind**: while a life is alive, the warm voice server runs a non-blocking fast reflex (Jev binary routing + streaming GPT-6 Luna) that answers relevant speech aloud and logs `[trident-fast]` lines to `heard.txt`. The sighted brain can toggle it at any time with `body.reflex('off')` / `body.reflex('on')` (OBSERVED 26 Dec 2026).
- **Ask for its own turns**, and name what each turn should see.
- **Be several minds** at once, start subagents, or start a copy of itself with `--work`. The body offers all three; no life has spawned a second Cursor mind or a copy yet.
- **Remember** across lives by drawing `memory.png`, and keep a journal and an evidence folder for every life.
- **Change its own body**: on 15 Nov it wrote three helpers into `main.py`, and two of them appeared in the next life's wake text.
- **Plan its own rebirth** with `rebirth(seconds)`. On 22 Dec 2026 an earlier revision did not rest while further wakes were queued; `Pulse` was fixed on 23 Dec to rest on the next heartbeat pass. A live timed rebirth wait of the fixed code is UNPROVEN.
- **Use whatever is installed.** The lives of 15 Nov painted in Paint, posted on a social site, built animated scenes in Blender, played music, and held text, video and audio calls in a desktop chat app. The live runs of 26 Dec held a 2-party voice chat and a 12-minute 3-way voice conversation with ChatGPT and the owner, operated another AI assistant's desktop chat window, read replies off the screen, and wrote workspace notes.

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
| When to stop | A step limit, a budget, a "done" check | When no mind asks for another turn, or `rebirth(seconds)` is set |
| What is remembered | A store the program manages | One image the organism draws, and its files |
| The agent's own code | Out of reach | Its to rewrite; the next life runs it |
| When it runs again | Whenever a human or a scheduler starts it | When it asked for rebirth, or when the owner launches it |

Python is allowed three things: to give **turns**, to give **images of the screen**, and to give **memory** (plus the hardware voice plumbing in `helpers.py`). The organism decides everything else.

**Why it is built this way.** From August to November 2026 every piece of control that was added became the disease it was meant to cure, and every removal made the organism more capable (OBSERVED in the git history; [section 19](#19-history)):

- A required JSON reply killed lives when a provider error arrived as plain text (2 Nov and 11 Nov).
- A second attempt around a file save hid a race instead of removing it (1 Nov).
- A fixed observer and actor made each life wait for a judge it did not need, and the observer invented bans the owner never wrote (1 Nov, 9 Nov).
- Rules in the prompt, such as "the only assignment", made the next life wipe finished work and start again (11 Nov).
- Docs were read as law, and three false sentences in them caused wrong behaviour (15 Nov).

What grows from life to life, in the body and in `memory.png`, is the product. Harnesses and tests are not.

## 3. Quick start

> [!WARNING]
> Trident acts on the real desktop of the PC it runs on, with the sandbox off and every permission allowed. It can do whatever the signed-in user can do: read files, send messages, post in public, use signed-in accounts. It also reads the screen and hears the room, so words on a web page, in a chat or over speakers can influence it. Run it only where that is acceptable to you.

### 3.1 What a life needs

Checked against `main.py`, `helpers.py` and the live host on 26 Dec 2026:

| Need | Detail |
|---|---|
| Windows with a desktop session | The body sends real input and captures the screen. Default WASAPI audio input and output at 48 kHz. |
| 64-bit Python 3.11 | On first run without `.venv`, `_setup()` creates `.venv` beside `main.py`, installs `Pillow==13.0.0`, `numpy==2.4.6`, `sounddevice==0.5.6`, `soxr==1.2.0` and `crispasr==0.8.61+vulkan`, and downloads the three pinned models. |
| Vulkan-capable GPU | Pocket-TTS runs on Vulkan (`crispasr.set_gpu_backend('vulkan')`); Parakeet ASR runs on CPU (2 threads); Silero VAD runs on CPU (1 thread). |
| Cursor's command-line agent | In its default per-user folder: `%LOCALAPPDATA%\cursor-agent\agent.ps1`, started in ACP mode. |
| A Cursor login in `agent\config` | The body points the agent at `<workspace>\agent\config` and `<workspace>\agent\data`. |
| A Cursor plan offering the model | The default is `grok-4.7-medium-fast`. |
| An OpenRouter key | Alone in `..\.env` (one folder above the Trident folder). Used by `decide()`/`locate()` and by the fast voice reflex (Jev + `openai/gpt-6-luna`). Write only the raw key, no `NAME=`. |
| A reference voice | `..\reference.wav` beside `..\.env`. Required for `speak()` (raises `FileNotFoundError` if missing). Without it, the ear still starts and the spoken startup cue is skipped. |

How the first login was placed in `agent\config` is not recorded (NOT ESTABLISHED). INFERRED from the code: start Cursor's agent once with `CURSOR_CONFIG_DIR` set to `<Trident folder>\agent\config` and sign in.

### 3.2 Get it

```powershell
git clone -b runner-h-self-evolve <repository URL> "$env:USERPROFILE\Downloads\Jarvis\Trident"
```

```text
Jarvis\                          any parent folder
  .env                           the OpenRouter key, alone in the file   never committed
  reference.wav                  the speaking voice (16-bit PCM WAV)     never committed
  Trident\                       the clone; also the default workspace
    main.py                      the body (427 lines)
    helpers.py                   warm voice server & fast reflex (1,009 lines)
    README.md                    this file
    .gitignore                   ignores everything except the four tracked files
    .venv\                       Python 3.11 and its packages            never committed
      audio.pipe                 current warm voice server pipe address  never committed
      voice.server.lock          OS lock held by the live warm server    never committed
      voice.start.lock           OS lock serializing cold server starts  never committed
      voice.err.log              warm server stderr log                  never committed
      models\                    Parakeet, Pocket-TTS, Silero, latents   never committed
    agent\                       Cursor login, config and data           never committed
    heard.txt                    append-only speech & reflex transcript  never committed
    memory.png                   appears when the organism draws it      never committed
    life_<id>.md                 one journal per life                    never committed
    evidence\<id>\               one folder per life                     never committed
```

### 3.3 Launch a life

From the Trident folder, with 64-bit Python 3.11 (or directly with `.venv\Scripts\python.exe`). If `.venv` does not exist yet, `_setup()` creates it, installs the five pinned packages, downloads the three pinned models, and re-execs itself under `.venv\Scripts\python.exe` with the same arguments.

```powershell
$py   = "$env:USERPROFILE\AppData\Local\Python\pythoncore-3.11-64\python.exe"
$body = "$env:USERPROFILE\Downloads\Jarvis\Trident\main.py"

& $py -B -u -X utf8 $body                                        # a life with no sentence
& $py -B -u -X utf8 $body --sentence '<words>'                   # a life that hears your words once
& $py -B -u -X utf8 $body --model grok-4.7-high                  # another effort for every mind of this life
& $py -B -u -X utf8 $body --work D:\second --sentence '<words>'  # a copy with its own workspace and memory
& $py -B -u -X utf8 $body --mic-hotkey ctrl+alt+m                # global hotkey toggles the mic valve on/off
& $py -B -u -X utf8 $body --mic-hotkey ctrl+space --mic-muted    # start muted (mic stream closed) until toggled
```

`-B` writes no bytecode, `-u` flushes output at once, `-X utf8` forces UTF-8. Running `helpers.py` directly (`& .\.venv\Scripts\python.exe -B -u -X utf8 .\helpers.py [--mic-hotkey ...] [--mic-muted] [--heard <path>]`) starts a standalone warm voice server with the reflex off until enabled.

### 3.4 Parameters

| Parameter | Default | Meaning |
|---|---|---|
| `--sentence` | empty | Words from the owner. The first mind hears them once, as `owner_said`. A reborn life does not hear them again. |
| `--model` | `grok-4.7-medium-fast` | `family-effort` or `family-effort-fast`. `grok-4.7-medium-fast` means model `grok-4.7`, reasoning effort `medium`, fast mode on. Holds for every mind of the life. |
| `--work` | the body's folder | The workspace. Journals, `heard.txt`, `evidence\`, `memory.png` and `agent\` live there. Another folder is a copy with its own memory; on first run, the body copies the login from its own folder. |
| `--mic-hotkey` | empty | Optional Win32 global hotkey (e.g. `ctrl+alt+m` or `ctrl+space`) to toggle the mic valve on/off. When off, the WASAPI input stream is closed and `speak()` uses an output-only stream. |
| `--mic-muted` | off | Start with the mic valve closed (no mic capture) until toggled open via `--mic-hotkey`. |

### 3.5 While it lives

```powershell
# Follow the newest journal as it grows
Get-Content -Wait (Get-ChildItem "$env:USERPROFILE\Downloads\Jarvis\Trident\life_*.md" | Sort-Object LastWriteTime | Select-Object -Last 1)

# Speak into the living life: one line of plain words becomes a turn for the mind "trident"
python -c "open(r'<workspace>\evidence\<life id>\wakes.jsonl','a',encoding='utf-8').write('your words\n')"
```

- The path of `wakes.jsonl` is printed in the first `wakes` record of the journal.
- Speaking into a life via `wakes.jsonl` has never been tried (NOT-EXERCISED). On 15 Nov the owner spoke through desktop apps; on 26 Dec the owner spoke aloud through the room microphone and via desktop chat.
- Always-on hearing appends timestamped speech lines (`[HH:MM:SS] ...`) to `<workspace>\heard.txt` (full append-only transcript, never truncated), segmenting on **0.6 s** pauses (`pause_frames=6` at 0.1 s frames) or 10–12 s dips during continuous speech. Nothing in `heard.txt` wakes a life by itself. While a life is alive, the warm voice server runs a non-blocking fast reflex (`_EarGate`, zero API calls when off, muted or silent): `transcribe_pcm()` sets an in-memory `heard_event` for 0 ms wake, Jev makes a binary choice (`ignore` vs `answer`, holding a cut-off sentence as `wait`), and on `answer` GPT-6 Luna streams sentence-by-sentence via OpenRouter SSE straight into Pocket-TTS under `speak_lock`, logging `[HH:MM:SS] [trident-fast] ...` to `heard.txt`. When a life rests, `main.py` calls `reflex('off')` so the warm server stays alive while the reflex goes dormant. Inside a turn, `body.reflex('off' | 'on' | 'status')` toggles or queries it, and `body.listen()` returns the next spoken utterance (or buffered barge-in words).
- **To stop a life**, press Ctrl+C in its console. The `finally:` block calls `reflex('off')`, terminates the agent's process tree, leaves the warm voice server running, and writes the rest record with the interrupt as its error. A life stopped this way is not reborn.

### 3.6 After it rests

| Look at | To learn |
|---|---|
| The last record of `life_<id>.md` | How it ended: seconds, minds, `body_changed`, `error`, `rebirth` |
| `heard.txt` | Everything heard by the ear and spoken by `[trident-fast]` |
| `memory.png` | What it chose to remember |
| `git diff main.py helpers.py` | What it changed in its own code |
| `evidence\<id>\` | Its captures, its scripts, every request for a turn |

The owner decides what from a changed body is committed ([section 7](#7-memory-and-evolution)).

### 3.7 If a life ends at once

These follow from the code (INFERRED; none was seen on 15 Nov or 26 Dec). The rest record's `error` names the cause.

- The agent closed: Cursor's command-line agent is not in its default folder, or it has no login in `agent\config`.
- A JSON-RPC error: the plan does not offer the model named by `--model`.
- A voice startup error: inspect `.venv\voice.err.log` (for example a missing model, bad Vulkan driver, or broken audio device).
- An error from `decide()` or the fast reflex: `..\.env` is missing or holds more than the raw OpenRouter key.

## 4. How a life works

### 4.1 The parts

```mermaid
flowchart TB
  owner(["Owner"])
  subgraph body["main.py, the body"]
    heartbeat["Heartbeat: Life & Pulse"]
    helpers["Helpers: sight, hands, Jev, wake, rebirth"]
  end
  subgraph voice["helpers.py, detached warm voice server"]
    pipe["Named pipe: Trident-audio-PID"]
    ear["Always-on ear: Silero VAD + Parakeet ASR"]
    reflex["Fast reflex: Jev router + GPT-6 Luna SSE"]
    mouth["Pocket-TTS Vulkan + WASAPI 48 kHz"]
  end
  agent["Cursor agent process (ACP)"]
  minds["Minds: one session per name"]
  desktop[("Windows desktop")]
  sound[("Mic & speakers")]
  jev["Jev on OpenRouter"]
  wakes[/"wakes.jsonl"/]
  heard[/"heard.txt"/]
  memory[/"memory.png"/]
  journal[/"life journal"/]

  owner -->|"launches, optional sentence"| heartbeat
  heartbeat <-->|"JSON-RPC over stdin/stdout"| agent
  heartbeat -->|"ensure_voice / reflex('off')"| pipe
  agent --- minds
  minds -->|"scripts import main as body"| helpers
  helpers -->|"speak / listen / reflex"| pipe
  helpers -->|"mouse and keyboard"| desktop
  desktop -->|"captures"| heartbeat
  helpers -->|"decide / locate"| jev
  helpers -->|"wake / rebirth"| wakes
  wakes --> heartbeat
  minds -->|"draw"| memory
  memory --> heartbeat
  heartbeat --> journal
  pipe --- ear
  pipe --- mouth
  ear -->|"append"| heard
  ear -->|"0 ms heard_event wake"| reflex
  heard -.->|"read context"| reflex
  reflex -->|"stream phrases"| mouth
  ear <-->|"WASAPI duplex + echo cancel"| sound
  mouth -->|"WASAPI output"| sound
```

### 4.2 One life in time

```mermaid
sequenceDiagram
  autonumber
  actor Owner
  participant Body as main.py
  participant Voice as helpers.py (warm server)
  participant Agent as Cursor agent
  participant Mind
  participant Jev
  Owner->>Body: launch, with or without a sentence
  Body->>Body: create journal, life folder, wakes.jsonl, heard.txt
  Body->>Agent: start in ACP mode
  Body->>Voice: ensure_voice(heard, hotkey, muted, reflex=True)
  opt reference.wav exists beside Trident
    Body->>Voice: speak("Voice ready. Starting Trident.")
  end
  Body->>Body: birth, first wake line for mind trident
  Note over Body,Voice: While alive, Voice appends to heard.txt and its fast reflex (Jev + Luna) may answer aloud unless turned off with reflex('off').
  Body->>Agent: prompt with wake text, state, images and memory.png
  Agent->>Mind: a turn
  Mind->>Body: scripts use hands, eyes, speak, listen, reflex
  Mind->>Jev: decide and locate
  Jev-->>Mind: probabilities, boxes, cost
  Mind->>Body: wake asks for more turns, rebirth asks to live again
  Mind-->>Body: reply in plain words, kept in the journal
  Note over Body,Mind: Rests when rebirth(seconds) is set, or when no mind is working and none is queued.
  Body->>Voice: reflex('off') (warm server stays running)
  Body->>Agent: end the process tree (taskkill /T /F)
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

1. **Start.** The body makes `evidence\<life>\` (id `YYYYMMDD_HHMMSS_<pid>`), the journal `life_<life>.md`, an empty `evidence\<life>\wakes.jsonl`, and touches `<workspace>\heard.txt`. It sets `TRIDENT_WAKES` before starting the agent.
2. **Agent.** It prepares `<workspace>\agent\config` with empty permission lists, allowlist approval and the sandbox disabled, and starts Cursor's command-line agent in ACP mode with `--trust`.
3. **Warm voice.** It calls `ensure_voice(heard=self.heard, hotkey=..., muted=..., reflex=True)`, attaching to the detached warm voice server on `.venv\audio.pipe` or starting one. It prints `Voice ready. Starting Trident.` and, if `..\reference.wav` exists, speaks those words aloud.
4. **Birth.** The body initializes ACP and writes the first wake line itself: mind `trident`, see `'screen'`.
5. **Turns.** A wake line becomes one prompt for that mind, unless a rebirth is waiting. `rebirth(seconds)` rests the life on the next pass of the heartbeat even if a prompt is open or more wake lines arrive. `rebirth(None)` clears the wait and drops queued wakes; a wake written after that cancel can still start a turn. The same name continues that mind; a new name is a new mind; different names work at once.
6. **A prompt** carries the wake text (once per mind), a JSON state, the requested view images, and `memory.png` when it is new or has changed.
7. **During a turn** the mind uses Cursor's own tools (shell, file reading/editing, search, subagents). To use the hands, eyes, Jev or voice, it runs a Python script that imports `main` as `body`.
8. **Rest.** When `rebirth(seconds)` is set, or when no mind is working and none is queued, the `finally:` block calls `reflex('off')`, terminates the agent's process tree with `taskkill /T /F`, leaves the warm voice server running, and writes the rest record.
9. **Rebirth.** If the life asked for a number of seconds and rested without error, the body waits that many seconds and launches the next life in a new console window ([section 8](#8-death-and-rebirth)). An error clears the ask.

### 4.5 What a mind is given

**The wake text**, once per mind. It states that the text comes from the body and not from the owner, that nothing is an order, and how sight, Jev, memory, turns, the body, other minds and hearing (`heard.txt` and the fast reflex) work. It ends with the helper list built from live docstrings and the newest twelve files in the workspace. The exact words are the `WAKE` string in `main.py`. This file does not repeat them so the two cannot drift apart.

**The state**, with every prompt:

```json
{
  "now": "2026-12-26T23:01:11+01:00",
  "life": "20261226_230100_13168",
  "mind": "trident",
  "note": "words from whoever asked for this turn",
  "views": [
    {"image": "<workspace>\\evidence\\<life>\\1.png", "left": 0, "top": 0, "width": 1920, "height": 1080},
    {"image": "<workspace>\\memory.png", "memory": true, "kept": "<workspace>\\evidence\\<life>\\memory_230111.png"}
  ],
  "minds": {"trident": "working"},
  "owner_said": "the owner's sentence, in the first prompt of the life only"
}
```

- Every view is attached as a real image (bytes sent unresized; Cursor/provider downscaling after attachment is NOT ESTABLISHED).
- If capturing or attaching a requested view raises an exception, `Life.waking()` catches it and records `{"asked": item, "failed": repr(failure)}` in `views` without ending the life.

## 5. The body: reference

### 5.1 The files, top to bottom

**`main.py` (427 lines):**

| Part | What it is |
|---|---|
| Voice imports | Imports `speak`, `listen`, `ensure_voice` and `reflex` from `helpers.py` so scripts importing `main` reach them and `welcome()` lists them. |
| `_setup()` | When run as `__main__`, ensures `.venv` exists beside `main.py` (installing the 5 pinned packages and downloading the 3 pinned models if absent) and re-execs under `.venv\Scripts\python.exe`. Skipped when imported. |
| Constants & Win32 structs | `BODY`, `ROOT`, `JEV` (`typesafe/jev-1.14`), `BUTTONS`, `KEYS`; loads `user32` and `kernel32`, calls `SetProcessDPIAware()` (no input sent on import), defines `Mouse`, `Key`, `Either`, `Input`. |
| Private helpers | Names starting with `_`: `_send`, `_mouse`, `_key`, `_look`, `_part`, `_attach`, `_lay`. Hidden from the wake text. |
| Public helpers | 20 functions with docstrings in `main.py`, plus the 4 imported from `helpers.py` = 24 helpers listed automatically in `WAKE`. |
| `WAKE` & `ANSWERS` | The wake text template and automatic replies to Cursor agent requests. |
| `Pulse` | Queues wakes and enforces `rebirth(seconds)` / `rebirth(None)` semantics. |
| `Journal` | Appends records to `life_<id>.md` and mirrors them to stdout. |
| `Life` | The heartbeat: ACP process, `ensure_voice()`, startup cue, turn dispatch, view/memory attachment, rest and rebirth. |
| `main()` | Parses the 5 CLI parameters (`--sentence`, `--model`, `--work`, `--mic-hotkey`, `--mic-muted`) and runs one `Life`. |

**`helpers.py` (1,009 lines):**

| Part | What it is |
|---|---|
| Speech & audio utilities | `HOTWORDS`, `_ended`, `_hold`, `_devices`, `_out_device`, `_reference`, `_normalize_speech`, `_phrases`, `_append_heard`, Win32 global hotkey loop (`_parse_hotkey`, `_hotkey_loop`). |
| Ear segmentation | `_EarSegmenter` (0.6 s pause, 10–12 s continuous-speech chunking) and `_ChunkAssembler` (joins multi-chunk utterances until a pause or flush). |
| Fast voice reflex | `FAST_SYSTEM`, `_mind()` (reads `heard.txt`, newest `life_*.md` tail and workspace `.md` notes, excluding `README.md`), OpenRouter SSE streaming (`_iter_sse_deltas`, `_post_chat_stream`, `_stream_phrases`, `_fast_stream`), and `_EarGate` (Jev binary router + GPT-6 Luna). |
| Multi-client pipe & locks | Atomic `_publish()`, OS byte-range `_lock_file()` / `_unlock_file()` (`voice.start.lock`, `voice.server.lock`), concurrent-accept serialized `_serve()`, and `_audio()` client. |
| Warm voice server | `_voice()` (loads Silero VAD, Parakeet ASR, Pocket-TTS Vulkan, `reference.wav`; runs `ear_loop`, `reflex_loop`, `speak_now`, `speak_out_only`, `one_shot_listen`, `respond`) and standalone `_serve_forever()` CLI. |
| Public API | `speak(text)`, `listen(seconds=60)`, `reflex(state='status')`, `ensure_voice(heard=None, hotkey='', muted=False, reflex=True)`. |

### 5.2 Helpers

Every position is in physical screen pixels over the whole desktop, every monitor included. A helper's docstring in `main.py` or `helpers.py` is the manual the organism reads; this table is a summary of all 24 helpers listed in `WAKE`.

| Helper | What it does |
|---|---|
| `wake(mind, note='', see=())` | Asks for a turn. `see` is `'screen'`, a region `(left, top, width, height)`, an image path, or a list of these. |
| `rebirth(seconds=0)` | Asks to rest and live again after that many seconds. Further wakes do not postpone it. `rebirth(None)` clears it and drops queued wakes. |
| `now()` | The local time with its offset. |
| `screen()` | `(left, top, width, height)` of the whole desktop. |
| `capture(path, region=None)` | Saves a PNG of the screen or of a region and returns its path. |
| `image(source=None)` | A picture for Jev, fitted to 280–1,568 px sides: an image file, a region, or the whole screen. |
| `decide(state, questions)` | Asks Jev typed questions and returns its reply (with `usage`). |
| `locate(target, region=None)` | Asks Jev where a described thing is: on the screen, in a region, or in an image file. |
| `windows(text='')` | Visible windows whose title contains the text, front to back. |
| `focus(window)` | Brings a window to the front and returns whether it is in front. |
| `place(window, left, top, width, height)` | Moves and sizes a window, restoring it first if minimized or maximized. |
| `hands()` | `with hands():` holds the shared mouse/keyboard mutex `Local\Trident-desktop`. |
| `click(x, y, button='left', times=1)` | Moves the pointer and clicks. `times=2` double-clicks; `times=0` only moves. |
| `stroke(points, pause=0.008, button='left')` | Presses at the first point, passes through the rest, releases at the last. |
| `curve(start, end, bow=0.0, wobble=0.0, samples=32, rng=None)` | Points for `stroke()`: a line with sideways bend and uneven tremor. |
| `wheel(x, y, notches)` | Turns the mouse wheel at a point; positive scrolls up. |
| `keys(*names)` | Presses keys together, then releases them. |
| `write(text)` | Types text in any language; `\n` presses Enter. |
| `close(window)` | Asks a window to close and returns whether it was gone 0.15 s later. Written by the organism on 15 Nov 2026. |
| `records(path=None)` | Reads headings of `life_*.md` journals. Written by the organism on 15 Nov 2026. |
| `speak(text)` | Streams English speech via Pocket-TTS (Vulkan) using `..\reference.wav` (raises `FileNotFoundError` if missing). An interruption stops playback and the next `listen()` returns those words. |
| `listen(seconds=60)` | Returns one spoken English utterance (or buffered barge-in within 15 s TTL), or `''` if no speech starts within `seconds`. Segments on 0.6 s silence pause and assembles >10 s utterances across chunks. |
| `reflex(state='status')` | Toggles or queries the warm voice server's live Jev + GPT-6 Luna reflex (`'on'`, `'off'`, or `'status'`). |
| `ensure_voice(heard=None, hotkey='', muted=False, reflex=True)` | Attaches to the warm voice server on `.venv\audio.pipe` (updating its config) or starts it detached. Returns `True` if it started a new server, `False` if already running. |

`main.py` does not start a second Cursor mind for voice; instead, `helpers.py` runs one detached warm voice server shared across lives and `--work` workspaces, with its non-blocking Jev + GPT-6 Luna fast reflex active during a life unless turned off via `body.reflex('off')`.

### 5.3 A script inside a turn

A mind uses its hands, eyes and voice by running a Python script that imports the body. The wake text gives the exact first line for the folder the body is in.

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
    body.write('any language\n')              # the line break presses Enter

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
| `heard.txt` | Append-only timestamped transcript of heard speech and `[trident-fast]` reflex replies. |
| `life_<id>.md` | The journal. On 15 Nov they were 0.4 to 4.5 MB each, because tool records echo whole files. |
| `evidence\<id>\wakes.jsonl` | Every request for a turn, the birth line included, and every rebirth request. |
| `evidence\<id>\<n>.png` | The views captured at wakings. |
| `evidence\<id>\memory_<HHMMSS>.png` | Each version of `memory.png` that the body showed, so an overwritten memory can be recovered. |
| `evidence\<id>\` other files | Whatever scripts and captures the minds saved there. |
| `agent\` | Cursor's login, config and data. |
| `.venv\audio.pipe`, `voice.*.lock`, `voice.err.log` | Warm voice server pipe address, startup/server OS locks, and stderr log. |
| `.venv\models\pocket-voice-*.latents` | Cached Pocket-TTS voice latents generated by CrispASR from `..\reference.wav`. |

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

A mind uses its voice as it uses its hands, from a script that imports the body. It chooses when to speak, when to listen, whether to keep the fast reflex on or off, and what to do with the words.

```python
body.speak('Hello.')
words = body.listen()
print(words)
```

Verified against `helpers.py` and proven live on open speakers on 26 Dec 2026 ([section 11.5](#115-live-voice-and-organism-runs-on-26-dec-2026)):

- **Reference voice:** `..\reference.wav` beside `..\.env`. Loaded as 16-bit PCM, mixed to mono, resampled to 24 kHz with `soxr` HQ, truncated to at most 10 s (240,000 samples), and passed to Pocket-TTS via `set_voice_samples()`. If present at startup, the warm server loads and warms it eagerly (silent `Ready.`) before reporting ready; if absent on a fresh clone, the ear still starts and `speak()` raises `FileNotFoundError`. Because `load_tts_voice()` caches `tts_ready` under `voice_lock`, replacing `reference.wav` takes effect when the warm voice server is restarted.
- **Warm server lifecycle:** `helpers.py` runs as a detached warm server on `\\.\pipe\Trident-audio-<pid>` and atomically writes that address to `.venv\audio.pipe` before models finish loading. Before the first turn, `Life.live()` calls `ensure_voice(heard=self.heard, hotkey=..., muted=..., reflex=True)`, prints `Voice ready. Starting Trident.`, and speaks those words if `..\reference.wav` exists. On rest, `Life.live()` calls `reflex('off')` and leaves the warm server running so the next life attaches immediately with zero API calls during rest.
- **Multi-workspace (`--work`) sharing:** `ensure_voice()` serializes cold starts with an OS byte-range lock on `.venv\voice.start.lock`, and `_voice()` holds `.venv\voice.server.lock` for its lifetime so a second server exits immediately without publishing. `_serve()` accepts every pipe client at once on its own thread (preventing Windows' 20 s pipe connect timeout) and executes requests one at a time behind a lock with per-call bounds (120 s for `speak`, 10 s for `config`/`reflex`/`valve`, up to 90 s for `listen`). Broken, empty or malformed clients are dropped without stopping the server. Shared server state (`heard_path`, hotkey, valve, reflex) is guarded by `state_lock`; the server keeps one `heard_path` (the life that last sent `config`).
- **Models & CPU/GPU split:** `_voice()` sets `crispasr.set_gpu_backend('vulkan')`; `load()` pre-warms Silero VAD v6.3.0 (`ggml-silero-v6.3.0.bin` via `crispasr.vad_slices`, CPU, `n_threads=1`), loads Parakeet TDT 0.6B v3 (`parakeet-tdt-0.6b-v3-q8_0.gguf`, CPU, `n_threads=2`) with `set_hotwords('Trident, Grok, Parakeet')`, and loads Pocket-TTS English (`pocket-tts-english-f16.gguf`, Vulkan GPU, `n_threads=3`).
- **WASAPI, echo cancellation & barge-in:** Uses default WASAPI input and output at 48 kHz (480-sample / 10 ms blocks). Resets PortAudio once on server startup and again only if opening a stream fails. When the mic valve is open, `ear_loop()` holds a continuous duplex stream; during playback it cancels speaker echo via cross-correlation (`mic - gain * echo`), raises the energy floor (`0.06` vs `0.04`) and Silero VAD threshold (`0.7` vs `0.45`), and enforces a `0.45 s` post-speech tail guard (`speak_ended_at`). If outside speech crosses VAD during playback, `cut.set()` stops both playback and active SSE streaming, clears the play queue, and buffers the barge-in utterance for `listen()` (15 s TTL, cleared on a new `speak()`). When the mic valve is closed, `speak()` opens an output-only stream and `listen()` opens a one-shot duplex stream.
- **Segmentation & ASR:** `_EarSegmenter` processes 0.1 s 16 kHz frames with a **0.6 s** end-of-speech pause (`pause_frames=6`) and splits continuous speech at 10–12 s dips (`soft_frames=100`, `hard_frames=120`, 0.3 s overlap), which `_ChunkAssembler` joins until a pause or flush.
- **Speech normalization & streaming playback:** `_normalize_speech()` strips markdown, turns links into site names, expands `%` ("percent"), `&` ("and") and version numbers (`v0.8.61` -> "version 0 point 8 point 61"). `_phrases()` keeps the opening clause snappy (up to 80 chars) and later clauses up to 140 chars. Pocket-TTS streams 24 kHz PCM through a stateful `soxr` HQ resampler to 48 kHz; playback begins once 70 blocks (~0.7 s) are queued or synthesis completes.
- **Fast voice reflex (`_EarGate`):** Runs in `reflex_loop()` while `reflex_on` is set (zero API calls when off, muted or silent). `transcribe_pcm()` appends to `heard.txt` and sets `heard_event` for 0 ms wake (external writes still work via 0.4 s settle). Jev answers `route` (`ignore` vs `answer`), `addressed` (< 0.3 demotes to `ignore`) and `unfinished` (>= 0.7 holds as `wait` under 1,500 chars). On `answer`, `_post_chat_stream()` streams `openai/gpt-6-luna` (`reasoning_effort='none'`, `max_tokens=300`) sentence-by-sentence via `_stream_phrases()` straight into `say_stream()` under `speak_lock`, grounded in `heard.txt`, the newest `life_*.md` tail and workspace `.md` notes (excluding `README.md`), and appends `[trident-fast]` to `heard.txt`.

## 6. Minds and topology

- **A mind** is a named Cursor session. `wake('name', note, see)` asks for its turn.
- **The same name** continues that mind after its current turn. It keeps its conversation.
- **A new name** is a new mind. It knows only the wake text, its note and what it sees.
- **Different names** work at the same time.
- **Subagents.** A mind's own tools may offer them. Their records appear in the journal as `<mind>.worker`.
- **A copy.** `python main.py --work <folder> --sentence <words>` starts a second organism with its own workspace and its own `memory.png`. It shares the hands and the warm voice server. Its first life ends when the life that started it ends.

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

OBSERVED on 15 Nov 2026: every life used one Cursor mind, `trident`. Life 3, asked to start copies to save tokens, declined: "Spawning full copies would burn more tokens, not fewer." Lives 4 and 5 asked for their own next turns 4 and 15 times after the owner asked for work in phases.
OBSERVED on 26 Dec 2026: the organism ran in a two-speed voice topology — the sighted Cursor mind `trident` alongside the warm server's fast reflex (`Jev + GPT-6 Luna`). One minute into a 3-way room, the slow brain diagnosed potential speech overlap and intentionally called `body.reflex('off')` to claim sole floor control ([section 11.5](#115-live-voice-and-organism-runs-on-26-dec-2026)). No life has spawned a second Cursor mind name, a subagent, or a `--work` copy yet.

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

- OBSERVED: new helpers in the body (15 Nov), a memory that grew from a drawing into a manual (15 Nov), and emergent runtime self-regulation without code edits — toggling its own fast reflex off to stop double-speaking, pivoting unscripted from silence to vision, and collaborating across desktop windows with another AI agent (26 Dec).
- Not seen yet: a second Cursor mind via `wake()`, a `--work` copy, a goal the organism set for itself with no sentence, or a change to its own heartbeat or wake text. [Section 13](#13-open-questions-and-proof-runs) lists the lives that would show them.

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
- The next life runs the body file as it is by then, with the same `--model`, `--work`, `--mic-hotkey` and `--mic-muted` settings. It hears no sentence.
- Each life asks for itself, and the latest call counts. A life that never asks rests until someone launches the body.
- A life that ends by an error is not reborn, so an error cannot repeat itself.
- The owner can stop a planned rebirth with Ctrl+C during the wait.
- The rest record says what was planned: `"rebirth": 600`, or `null`.

HISTORICAL (OBSERVED 22 Dec 2026): life `20261222_212438_816` called `rebirth(20)` on the pre-23 Dec body and kept writing wake lines; that body did not rest until those wakes had each had a turn (6,214 s after birth) and recorded `"rebirth": null`. `Pulse` was rewritten on 23 Dec to fix this; a live timed rebirth wait of the fixed code is UNPROVEN.

Why it exists:

1. **A changed body can go live without a human.** Before 2 Dec, only the owner could start the life that ran the organism's own edits.
2. **The organism can pace itself.** It can rest for a while and come back.
3. **A new life starts with empty sessions.** Long work can be cut into lives that carry only `memory.png` and files, which keeps each mind's conversation short. On 15 Nov the owner asked life 3 to restart every ten minutes for this reason, and the body had no way to do it.

## 9. Jev, the second mind

Jev is the OpenRouter model `typesafe/jev-1.14`. It answers typed questions about text and pictures with probabilities, never with explanations. Both `main.py` (`decide()`, `locate()`) and `helpers.py` (`_EarGate` voice routing) reach it at `https://openrouter.ai/api/alpha/decisions` with the key from `..\.env`.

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

Guidance from the vendor, also in the `decide()` docstring:

- Jev reads literally. Put the borderline cases in the criteria.
- It does not count reliably. Do arithmetic and compare dates in Python.
- `choice` leans toward the first option.
- For a box, say which one when there are several, and give a close view before looking for a small thing.

OBSERVED:

- 15 Nov 2026: Jev was called in every life. A `decide()` call with a screen picture cost $0.00017 to $0.00032. `locate()` found a small button at the right point once; once it boxed the wrong thing, and its low `present` (0.36) stopped the click.
- 25–26 Dec 2026: Jev routed 8/8 silent binary voice test cases (0.24–0.45 s ignore/wait), routed all 6 live 2-party voice turns on 26 Dec cleanly with zero replies to silence, and located a desktop chat input box (`present: 0.8`, `confidence: 0.43`) during the live 3-way organism run.
- Overall `locate()` accuracy across small controls remains NOT ESTABLISHED.

## 10. Rules for people and AI agents

These rules are for anyone who works on Trident from outside a life: reading it, analysing it, changing it, committing it. Each has its reason.

1. **Propose first; the owner decides.** Do not edit or commit until the owner says so. Ask when unsure.
2. **Never launch the body, and never import it to check it.** Launching starts a life on the owner's real desktop. Check both files by reading and parsing them:

   ```powershell
   python -B -c "import ast; [compile(ast.parse(open(f, encoding='utf-8').read()), f, 'exec') for f in ('main.py', 'helpers.py')]; print('parses')"
   ```

   A script inside a life does import the body; that is how the organism uses its hands and voice. Parsing leaves sound devices closed.
3. **Never add control.** The table below says what, and what happened when it was there.
4. **Never describe or build Trident as a loop, a pipeline or a fixed topology**, and never give its minds fixed roles such as observer and actor.
5. **No perception workarounds.** No Windows UI Automation and no pixel-scanning helpers in the body. The organism perceives by looking at images.
6. **No task-specific code.** Nothing about one application, one picture or one website. Helpers are generic, take real arguments, and are Python, not PowerShell.
7. **Removal first.** Fewer lines are better when no capability is lost. There is no target size. No comments: a helper's docstring is the manual the organism reads.
8. **Keep every word true.** The organism reads the wake text, the docstrings and this file, and acts on them (re-confirmed live on 26 Dec 2026). One wrong sentence changes its behaviour ([section 11.4](#114-what-documents-did-to-the-organism)).
9. **One document.** `README.md` is the only tracked documentation. Change it in the same commit as the body. Add no other docs. Extended commit messages record what changed, why, verification, unproven items and backlog.
10. **Never create `AGENTS.md` or `CLAUDE.md` in or above the Trident folder.** Cursor would load them into every mind as hidden orders.
11. **Never open `..\.env`, `agent\` or `store.db`, and never print a key.** They hold a key and account data.
12. **Protect the owner's privacy.** Journals, `evidence\` and `memory.png` hold personal data: screenshots of chats, calls and accounts. Never quote, attach or publish them unredacted. Write "the owner"; put no names, usernames, emails, account names or user paths in commits, tags or this file (write `$env:USERPROFILE`).
13. **Git.** The repository is public. Commit only `main.py`, `helpers.py`, `README.md` and `.gitignore`. Never force-push, amend, rebase, or delete or move tags or branches. The living body evolves on `runner-h-self-evolve`; `main` holds the fast-forwarded 27 Dec 2026 baseline (the 2 Dec 2026 pre-voice `main` is preserved at tag `BEFORE-VOICE-STACK-MAIN-2026-12-02`).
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

The body of these lives was the 323-line pre-2 Dec body (before `rebirth()` and before the voice stack in `helpers.py`). One mind, `trident`, per life; model `grok-4.7`, medium effort, fast. Each life was started by the owner with a sentence. OBSERVED from the journals, wake files and rest records.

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
  Life 1 painting and a post        :10:07:56, 10:29:24
  Life 2 a Blender diagram          :10:34:04, 10:41:55
  Life 3 scene from its journal     :10:46:55, 10:57:37
  Life 4 3D scene and two helpers   :11:02:50, 11:25:41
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

| | Finding on 11 Nov | Status on 15 Nov (and later) |
|---|---|---|
| F1 | Inside a turn it could not see, so it measured. 58 of 97 scripts read pixels; none called Jev. | FIXED-PROVEN. Jev was called in every life, and turns asked for their own views. |
| F2 | A life was one turn, and its end was the end of everything. The JSON parse killed two lives. | `wake()` FIXED-PROVEN as a mechanism. Whether it asks for more turns when nobody asks for phases: NOT ESTABLISHED. |
| F3 | The same sentence was taken as an order to redo. Two of four pictures were wiped by the next life. | NOT-EXERCISED. All five sentences differed. |
| F4 | Memory came back wrong and in mixed frames: misread digits, window pixels against screen pixels. | One frame now. No confusion found (INFERRED, not searched exhaustively). |
| F5 | Two lives died on a provider error and left nothing. | NOT-EXERCISED. The body still ends a life on a JSON-RPC error. |
| F6 | Nothing accumulated except a coordinate map and two helpers. | Three helpers and a memory manual (15 Nov); emergent behavioral self-regulation without code edits (26 Dec). |
| F7 | The prompt was 9.7 KB, about 7.8 KB of it rules. | About 6 KB on 15 Nov (~8.4 KB now with 24 helper docstrings and the hearing paragraph), with the task rules gone. |

### 11.4 What documents did to the organism

OBSERVED on 15 Nov 2026 (and re-confirmed on 26 Dec 2026, when the live organism read `README.md`, `main.py` and `helpers.py` within its first 20 seconds): the minds read the docs in the workspace and act on them.

- **Helped:** no task words and no pixel or UI Automation helpers entered the body; no mind opened the key file; the organism refused to invent a price without billing data.
- **Harmed:** on 15 Nov, a false sentence that importing the body has side effects made every life re-check its body, and made life 5 avoid importing its own body. A pointer to old usage rows sent life 5 searching Cursor's data folders. A note that one mechanism was unproven made every self-wake work around it, so the question was never answered.

Those old docs were removed on 2 Dec. This file is the only tracked document, and it is audited to stay factual, free of orders to the organism, and free of stale claims.

### 11.5 Live voice and organism runs on 26 Dec 2026

Three live runs on 26 Dec 2026 on a single Windows laptop (open speakers and built-in microphone, no VB-Cable, no virtual audio routing) proved the voice stack and demonstrated emergent organism-level behaviour (OBSERVED from journals, `heard.txt`, console logs and annotated git tags):

| Run (CET) | Tag / Scope | Technical outcome |
|---|---|---|
| ~09:25–10:05 | Morning Trident ↔ ChatGPT voice run (pre-Pocket-TTS, post-`ee14dc0`) | 7 minutes live; 27 spoken phrases, 10 ChatGPT replies, 0 self-echo, working barge-in, intentional `reflex('off')`, live self-repair; surfaced the VAD reload, `soxr` and chunk-assembly bottlenecks fixed in `4e56c41`. |
| 22:24–22:26 | `trident-voice-live-chatgpt-2026-12-26` (warm voice server + fast reflex on Pocket-TTS Vulkan, `460eedb`) | 6 coherent `[trident-fast]` turns in ~97 s on open speakers with a nearby phone running ChatGPT Voice; 0 self-echo, 0 false self-interrupts, 0 replies to silence; 6–11 s full input-to-reply-finished latency (first audio faster via SSE streaming). |
| 23:01:00–23:12:46 | `trident-organism-live-3way-2026-12-26` (full Trident organism + ChatGPT Voice + the owner, `460eedb`) | 705 s total life (695 s continuous turn), `error: null`, `body_changed: false`, 0 self-echo on open speakers, clean self-directed shutdown. |

**Meta-behavioral breakthroughs observed in the 23:01–23:12 3-way organism run** (every adaptation emerged with zero code changes):

- **Autonomous cognitive self-regulation (`23:01:40`–`23:03:08`):** After inspecting `helpers.py` and `heard.txt`, the slow brain recognized that two speakers inside its own body (itself and the fast reflex) could collide on the floor. It deliberately executed `body.reflex('off')` to claim sole floor control, detected that an already-streaming Luna reply (`23:01:58`, about migrating birds) had beaten the switch under `speak_lock`, and gracefully adopted Luna's bird topic instead of fighting it.
- **Unscripted silence-to-vision initiative (`23:08:36`–`23:08:47`):** After 50 seconds of dead silence when `body.listen(50)` returned empty (`''`), with zero code telling it what to do on silence, Trident treated silence as an information signal, pivoted from hearing to vision (`capture()`), read an asynchronous reply from another AI assistant on the desktop, wrote `talk_so_far.md`, and broke the room's silence with a pointed question.
- **Cross-agent desktop collaboration & conversational courtesy (`23:06:33`–`23:12:46`):** Restored a minimized desktop chat window, located its input box with `locate()` (`present: 0.8`, `confidence: 0.43`), messaged another AI assistant, read its mission off the screen, and planned its one-line report-back three times (first waiting for room answers, then twice holding back to let a cut-off human sentence finish) before immediately obeying the owner's stop order, writing `won.md`, speaking goodbye, and resting cleanly.
- **Brain-only pacing felt natural in a 3-way room:** Turning off the fast reflex was self-regulation, not a bug. In a 3-way room where another voice fills airtime and pauses correspond to real screen/file work, brain-only pacing felt natural; in a quiet 1:1 call or rapid X Space, the fast reflex remains valuable — pointing toward an adaptive gearshift owned by the organism ([section 17](#17-ideas-for-what-comes-next)).

## 12. Known weak points

Facts from reading `main.py` and `helpers.py` and observing the runs through 26 Dec 2026. They are not orders.

| # | Weak point | Seen in a life? |
|---|---|---|
| 1 | A JSON-RPC error reply, an agent line that is not JSON, the agent closing while a mind works, or a wake line that starts with `{` and is not valid JSON with a `mind` ends the life. The body does not try the call again. A provider error can so end a life with memory unwritten. (View capture/attach errors are caught in `Life.waking()` and do not end the life.) | On 11 Nov, in the former body. Not since. |
| 2 | A wake line appended just after the body found nothing waiting gets no turn, and no later life reads that file. Words sent at the moment a life rests are lost. | No |
| 3 | `hands()` waits forever and is voluntary. A holder that hangs blocks every mind and copy that asks for it. | No |
| 4 | Windows calls run without declared argument types. A 64-bit handle could be cut short (INFERRED). | No failure recorded |
| 5 | Spend is invisible apart from Jev's cost. The owner measures cost outside the organism. | Yes, 15 Nov |
| 6 | `focus()` taps Alt so that Windows lets the window come forward. Since 2 Dec the tap is masked with an unassigned key so it cannot open a menu. | One click was judged missed on 15 Nov; cause NOT ESTABLISHED |
| 7 | A `--work` copy's scripts write their wakes to the copy's file, not the parent's. | Not exercised |
| 8 | The sandbox is off and every permission is allowed. Nothing asks a mind to stay out of any file. | Minds read other apps' data folders on 15 Nov |
| 9 | One model per life. A mind cannot choose its own. | By design, for now |
| 10 | Two lives can run in one workspace at the same time. Nothing prevents it, and they would share `memory.png` and the login. | Not exercised |
| 11 | With `rebirth()`, a body that does not parse ends the line of lives until a human repairs the file. | Not exercised |
| 12 | With `rebirth()`, an organism that asks every time lives, and spends, until the owner stops it. | Not exercised |
| 13 | `keys()` given a character that the keyboard layout cannot type presses an undefined key. `write()` types any character. | Not exercised |
| 14 | `records()` reads `life_*.md` only, and its times carry no date; the file name does. | Yes, 15 Nov |
| 15 | This file (`README.md`), old `life_*.md` journals and `heard.txt` lie in the workspace, so a mind can read them. | Yes, 15 Nov and 26 Dec |
| 16 | Live speaker/mic playback and zero self-echo on open speakers are proven (26 Dec), but live acoustic barge-in during streaming GPT-6 Luna on Pocket-TTS and several `--work` lives sharing one warm voice server in a live room are still UNPROVEN. | Partially proven (26 Dec) |
| 17 | Brain `speak()` lines are not appended to `heard.txt` (only mic-heard speech and `[trident-fast]` reflex replies are), so `heard.txt` omits what the slow brain said aloud. | Yes, 26 Dec |
| 18 | `reflex('off')` stops future reflex turns (`reflex_on.clear()`) but does not abort an already-streaming reflex call holding `speak_lock`, so one last reflex reply can finish right before the brain's `speak()`. | Yes, 26 Dec (`23:01:58`) |
| 19 | The shared warm voice server holds one `heard_path` (whichever `--work` life last sent `config`), and `.venv\voice.err.log` lines carry no timestamps. | Yes, 26 Dec (log timestamps) |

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
| Does a mind's shell inherit `TRIDENT_WAKES`? PROVEN (15 Nov & 26 Dec: `wake()` and `records()` worked inside turns). | Already observed |
| At what size do attached images reach the model? | A region view with a known line of 8-pixel text, read back by the mind |
| How accurate is `locate()` on small controls? | Its points for a set of known controls against the same captures |
| Does Cursor's Read tool give the model pixels or words for a PNG? On 15 Nov and 26 Dec real visual content came through (OBSERVED); positions read by eye were poor. | Exact small text read from a tool-opened crop |
| Does the next life's window open as described after `rebirth()`? | One life that calls `rebirth(5)` |
| Does allow-always cut the 7 to 25 permission round trips per life measured on 11 Nov? | Count permission records in one journal |
| Do child processes outlive a console window closed mid-life? | The process list right after such a close |
| Tokens and dollars per life? | The owner's billing, measured outside the organism |
| Does live barge-in cleanly abort streaming GPT-6 Luna on Pocket-TTS? | Speak over a streaming `[trident-fast]` reply and check cut + next `listen()` |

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
- **Do not grade an organism solely against a unit-test checklist.** Evaluate emergent self-regulation, modality shifts and turn-taking trade-offs from the full multi-actor interaction before labelling an adaptation a bug (lesson from 26 Dec 2026).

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
| Behaviour | What did it notice, ask, adapt and do? Include organism-level meta-behaviour (self-regulation, modality shifts, floor control), not only mechanical slips. |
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

Written on 2 Dec 2026 from the code and records of that day, with a 27 Dec 2026 addendum below. These are opinions and observations, not orders for the organism.

### 15.1 Systems and runtime

**Strong**

- **The heartbeat has one job and is small.** A request for a turn is a line in a file. Any process can write one: a mind's script, a copy, or the owner.
- **One frame of pixels.** Every helper takes physical screen pixels and the body is DPI aware.
- **Clean ending.** One `taskkill /T /F` ends everything the agent started, while `reflex('off')` puts the warm voice server to sleep without discarding loaded models.

**At risk**

- **One protocol error ends everything** (weak point 1). Telling a mind that its prompt failed, instead of ending the life, remains an owner decision.
- **Two lives in one workspace** (weak point 10) become more likely once `rebirth()` is used alongside manual launches.
- **The lost line at rest** (weak point 2) matters if words are appended to `wakes.jsonl` at the moment a life rests.
- **Journals grow by megabytes** because tool records echo whole files.

### 15.2 The wake text

**Strong**

- It says where it comes from, and that nothing is an order.
- The helper list is built from live docstrings, so it cannot drift from the code.
- It stays short.

**At risk**

- **The frame of the tool pulls toward obedience (or brief startup skepticism).** On 15 Nov lives 1–4 opened with "The user is waking me as Trident"; on 26 Dec the organism spent ~25 s verifying its own workspace files before trusting the autonomy framing.
- **This file lies in the workspace.** Minds read it (15 Nov and 26 Dec), which is why every line here must stay truthful and non-prescriptive.

### 15.3 Behaviour

- **What is there:** careful desktop agency (15 Nov) plus emergent voice self-regulation, silence-to-vision initiative, cross-agent desktop collaboration and conversational courtesy (26 Dec).
- **What is not there yet:** an unprompted long-horizon purpose with no owner sentence at all.
- **Habits to watch:** reporting an outcome before verifying it, and blocking synchronous `speak() + listen()` loops delaying background desktop follow-ups.

### 15.4 Economics

- **The largest blind spot is spend.** Cursor's agent reports no tokens, so neither the organism nor a journal can state life cost.
- **What is known:** seconds, turns, tool calls, and Jev's cost per call (hundredths of a cent).
- **Why long turns are expensive:** each tool call re-sends the mind's conversation. Levers the organism holds: a new mind name, `rebirth()`, Jev calls, and region crops.

### 15.5 Evolution and memory

- **The inheritance path works** (15 Nov: helpers added to `main.py` reached the next life's wake text).
- **An image is a lossy memory for small text**; files like `talk_so_far.md` and `won.md` complement `memory.png` cleanly.
- **Selection is the owner's commit.** What survives a fresh clone is what the owner commits.

### 15.6 Security and privacy

- **The exposure is the whole signed-in desktop.** Accounts, files, saved payment methods, the key file, public posting, microphone and speakers.
- **Whatever it reads or hears can steer it.** The property that makes it free is the property that makes it steerable.
- **The wall around private data is `.gitignore`.** It ignores everything except four tracked files (`main.py`, `helpers.py`, `README.md`, `.gitignore`). Keep it tracked and check `git status` before every commit.
- **For the owner, outside the body:** a separate Windows user or VM if tighter isolation is wanted, and an OpenRouter key with a spending limit.

### 15.7 In one paragraph (with 27 Dec 2026 addendum)

Trident's bet is that a capable model needs sight, hands, voice, memory and time, and that every extra piece of harness control costs more than it protects. The 15 Nov lives proved error-free desktop agency without reply formats or stages; the 26 Dec lives extended that proof into live open-speaker 3-way voice, where the organism autonomously shut off its own fast reflex to prevent overlap, pivoted unscripted from 50 seconds of silence to vision, and collaborated across desktop windows with another AI agent — all with `body_changed: false`. What remains to prove is unprompted multi-life evolution (`rebirth()`, multi-mind `wake()`, and a life with no sentence).

## 16. Compared with other computer-use agents

This section rests on public pages read on 2 Dec 2026 (SINGLE-SOURCE). None of these systems was run here, and Trident has never been run on a benchmark. Products in this field change within weeks, so check the date before relying on a line.

### 16.1 The field in late 2026

1. **The older benchmark is saturated.** The leader on OSWorld-Verified stood at 90.19% against a human baseline of 72.36%. On OSWorld 2.0, published in June 2026, the best systems were near 44%. Both figures are third-party readings of the leaderboards.
2. **Code before pixels.** OpenAI recommends that its newest model write code rather than click, and browser-use 1.0 has the model write Python in a live session instead of choosing from a list of actions.
3. **The harness is what gets optimised.** Papers of November 2026 describe a frozen model with an editable harness. In DarwinX a separate "evolver" agent edits the harness between runs, under regression checks.

### 16.2 Design, side by side

| Question | Most systems today | Exceptions found | Trident |
|---|---|---|---|
| Who decides the order of steps? | Developer code asks the model for the next action (the computer-use tools of Claude, OpenAI and Gemini; Fara; Agent S3) | The model writes code in a live session (browser-use 1.0, StateAct) | The organism asks the body for turns |
| How does it see? | Screenshots (Claude, OpenAI, Gemini, Fara, Nova Act) | The accessibility tree or page structure (UFO, browser-use); program state with screenshots in ~1% of steps (StateAct) | Screenshots only, plus Jev to judge and locate |
| How does it act? | Mouse and keyboard at coordinates, or browser actions | Generated code | Python scripts driving the real mouse, keyboard and local voice |
| What does it keep between sessions? | Nothing, or browser logins | Memory files (Claude's memory tool), saved experiences (UFO), saved plans (Magentic-UI) | An image it draws (`memory.png`), its files, and its own body |
| Can it change its own harness? | Not found in any shipping product | DarwinX: a separate agent edits the harness under regression checks | Yes. It rewrites its body itself, with no checks; the owner chooses what to commit |
| How are several agents arranged? | One agent, or fixed roles such as planner and worker (UFO, Magentic-UI, Agent S3) | StateAct hands subgoals to fresh subagents | Whatever the organism asks for; plus an organism-toggleable two-speed voice reflex |
| Where does it run? | A virtual machine, a container or a cloud browser | The user's real desktop (Claude in Cowork, UFO, Agent S3, Open Interpreter) | The owner's real, signed-in desktop, with the sandbox off |
| What is it given? | A task | | A turn, a look, a voice and its memory. A sentence is optional |
| How is it measured? | Benchmarks such as OSWorld and WebVoyager | | The journals and recordings of its lives. No benchmark |

### 16.3 Where Trident is unusual

- **It owns its turns.** Elsewhere a program decides when the model is asked. Here a mind asks for its own next turn, or for another mind's, and names what that turn should see.
- **It edits its own body, and the edit goes live.** With `rebirth()` the next life runs the changed file without a human.
- **It authors its memory.** `memory.png` is drawn by the organism, not written by a program-managed store.
- **Nothing frames a task.** The wake text says that nothing is an order.
- **Local two-speed voice + desktop agency on one consumer laptop.** On 26 Dec 2026 it ran Pocket-TTS (Vulkan), Parakeet ASR (CPU), Silero VAD, a fast Jev + GPT-6 Luna reflex, and full desktop vision/control simultaneously on open speakers — and self-regulated its own reflex on the fly.
- **It is small.** The entire codebase is two Python files: `main.py` (427 lines) and `helpers.py` (1,009 lines).

### 16.4 Where others are ahead

- **Evidence.** Public benchmarks with many scored runs, against recorded lives here (Nov and Dec 2026).
- **Safety.** A sandbox or VM by default, against a real desktop with everything allowed.
- **Cost.** Reported tokens, against spend that neither the organism nor its journals can see.
- **Reach.** Trident needs Windows, Cursor's command-line agent, a Vulkan GPU for Pocket-TTS, and a Cursor plan + OpenRouter key.
- **Speed where no screen is needed.** Code-first agents skip pixels when a program can be driven directly. Trident's minds have a shell and can do the same; the rule against perception workarounds is about helpers in the body, not about what a mind chooses to run.

### 16.5 What the comparison does not settle

- **The two kinds of evidence answer different questions.** A benchmark measures whether a given task was completed. Trident's claim is that an organism left to decide, with sight, hands, voice, memory and the power to change itself, adapts and grows from life to life.
- **Trident has been through much of this field itself.** Its history holds a fixed observer and actor (until 9 Nov), a local screenshot-to-action model as its eye (late October), and state files with retries (1 Nov). Each was removed ([section 19](#19-history)).

### 16.6 Sources

As reported on 2 Dec 2026 (not re-opened during the 27 Dec audit):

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

Refreshed on 27 Dec 2026. None of these is decided until the owner chooses it; each change belongs in its own commit.

**Near-term backlog (after the 26 Dec live runs):**

| # | Idea | Why | Cost and risk |
|---|---|---|---|
| 1 | **Avatar-Engine integration** | Bridge Trident's Pocket-TTS voice output to a live talking-head pipeline once coordinated with the owner | External integration; keep `main.py` and `helpers.py` clean |
| 2 | **Adaptive Brain ↔ Fast Reflex (Luna) gearshift & floor lock** | Auto-abort in-flight Luna (`cut.set()`) when the brain speaks or holds executive floor control so double-answers never occur, while letting the brain toggle Luna ON (quiet 1:1 / fast X Spaces) or OFF (deep agency) | Small change in `helpers.py`; keep the organism in control of the toggle |
| 3 | **Voice + desktop async concurrency** | Shorter blocking `listen()` windows or a lightweight helper mind for background chat/file reports so Trident never drops a report while courteously holding a live voice floor | Behavioural / usage pattern; avoid adding harness control |
| 4 | **Lightweight voice observability & unproven edge checks** | Log `[trident-brain]` spoken lines into `heard.txt` alongside `[trident-fast]`, add timestamps to `voice.err.log`, and verify Jev's side-talk `ignore` path + live barge-in during streaming Luna | Small, clean plumbing; zero new dependencies |
| 5 | **Optional later: unattended soak test** | 15-minute unattended voice and avatar stress run when ready | Time only |

**Longer-term ideas (open since 2 Dec 2026):**

| # | Idea | Why | Cost and risk |
|---|---|---|---|
| 6 | Run the remaining proof lives of [section 13.2](#132-lives-worth-running) (no sentence, hidden `README.md`, live `rebirth()` after body edit) | Tests unprompted agency and live self-evolution | Time and plan usage only |
| 7 | Tell a mind when its prompt failed, instead of ending the life | A provider error would no longer erase a life's work (F5) | Must stay telling, never retry automatically |
| 8 | Let `wake()` name a model for a new mind | The organism could mix fast minds with deep ones | One line; an unavailable model name ends the life |
| 9 | Keep a local lineage branch (one local commit per rebirth, never pushed) | Readable generation-by-generation evolution history | Git writes by the body; branch must stay private |
| 10 | Drop a small billing file into the workspace | Gives the organism truth about spend | Owner's time; nothing in the body |
| 11 | Choose a license | Clarity for public readers | Owner's choice; no code |

**Settled out (do not re-propose without new evidence):**
- **Active work stays on `runner-h-self-evolve`** (`main` was fast-forwarded on 27 Dec 2026 after tagging the 2 Dec pre-voice commit as `BEFORE-VOICE-STACK-MAIN-2026-12-02`; `main` moves only when the owner explicitly approves).
- **No further TTS model evaluations** (Pocket-TTS on Vulkan is locked in; Chatterbox is permanently stripped).
- **No VB-Cable inside Trident** and no echo-cancellation rabbit holes (open-speaker WASAPI echo guard proved 0 self-echo on 26 Dec).
- **No sentence in `WAKE` telling the organism to stay out of `.env`**, one model per life for now, and the `try/except` view guard in `Life.waking()` stays.

## 18. What this revision did not do

An honest list for whoever continues. Updated 27 Dec 2026.

- **Documentation only.** This revision audited and rewrote `README.md` line by line against `main.py` (427 lines), `helpers.py` (1,009 lines), git history/tags, and the verified 26 Dec run analyses. `main.py` and `helpers.py` were not modified.
- **No new live life was launched during this pass.** All live observations cited here come from earlier recorded runs (11 Nov, 15 Nov, 22 Dec and 26 Dec 2026).
- **Still UNPROVEN in a live life:** a timed `rebirth(seconds)` wait on the 23 Dec `Pulse` fix, live acoustic barge-in during streaming GPT-6 Luna on Pocket-TTS, and several `--work` workspaces sharing the warm voice server in a live room.
- **No private file was opened:** not `..\.env`, `store.db`, or `agent\`.
- **`records()` does not read the old journal format** of the 11 Nov body, and **`keys()` sends virtual keys without scan codes** (some games ignore virtual keys).
- **No license was chosen.** (`main` was fast-forwarded on 27 Dec 2026 to the voice-stack baseline after anchoring the 2 Dec 2026 commit at tag `BEFORE-VOICE-STACK-MAIN-2026-12-02`.)
- **The comparison in [section 16](#16-compared-with-other-computer-use-agents)** still rests on public pages read on 2 Dec 2026, not on running those systems.

## 19. History

```mermaid
timeline
  title Trident, August to December 2026
  17 Aug : First commit, a local voice app
  21 Sep : The word organism first appears
  2 Oct : First stroke in Paint
  1 Nov : Finds five job vacancies and writes five CVs
  2 Nov : Rewritten from scratch as a living organism
  4 Nov : memory.png enters the code
  9 Nov : The organism chooses its own minds
  11 Nov : Six lives, each one turn long
  14 Nov : New body written from zero, 323 lines
  15 Nov : Five error-free desktop lives
  2 Dec : Docs removed, rebirth added, README written
  22 Dec : Body gains speech and hearing
  25 Dec : Voice stack moves to helpers.py, warm server and Jev/Luna reflex
  26 Dec : Pocket-TTS Vulkan, SSE streaming, live 2-party and 3-way organism wins
```

| When | What happened |
|---|---|
| Aug to Oct 2026 | A local voice app grew into an organism. Installers, schemas, fences, caps and tests were removed step by step, and each removal made it more capable (record of 16 Nov). |
| 27 Oct to 1 Nov | One file talking only to Cursor's agent, with a fixed observer and actor. On 1 Nov it found five open job vacancies and wrote five CVs in 1,350 seconds. |
| 2 Nov | Rewritten from scratch "as a living organism". `README.md` and `HOWTO.md` were deleted that evening as "a second body". |
| 4 to 9 Nov | `memory.png` entered the code. The organism began to choose its own minds. A UI Automation helper was removed. |
| 11 Nov | Six lives of the 830-line body, each one turn long. Two died on a provider error ([section 11.2](#112-six-lives-on-11-nov-2026)). |
| 14 Nov | Those lives were analysed, and a new body of 323 lines was written from zero in one session. |
| 15 Nov | Five lives of the new body, every one ending in rest without an error ([section 11.1](#111-five-lives-on-15-nov-2026)). |
| 16 Nov | That body became `main.py`. |
| 2 Dec | The old docs were removed. `locate()`, the permission answer and the wake text were loosened. `rebirth()` was added and the organism's own helpers returned. `README.md` became the only tracked documentation. |
| 22 to 23 Dec | `speak()` and `listen()` were added; `Pulse` was fixed so `rebirth(seconds)` rests on the next heartbeat. |
| 25 Dec | Voice stack extracted from `main.py` into `helpers.py` as a detached warm server; binary Jev + GPT-6 Luna fast voice reflex wired inside `_voice()` with `body.reflex()`. |
| 26 Dec | Fixed VAD/resampling/chunk bottlenecks; switched TTS to Pocket-TTS on Vulkan and stripped Chatterbox; added SSE sentence streaming, 0 ms `heard_event` wake, 0.6 s pause, ASR hotwords and multi-`--work` locks; proved live 2-party voice (`trident-voice-live-chatgpt-2026-12-26`) and full 12-minute 3-way organism run (`trident-organism-live-3way-2026-12-26`). |

Older records stay in git:

| Record | How to read it |
|---|---|
| Pre-voice 2 Dec 2026 `main` baseline | `git cat-file -p BEFORE-VOICE-STACK-MAIN-2026-12-02` |
| Full 12-minute 3-way organism run of 26 Dec | `git cat-file -p trident-organism-live-3way-2026-12-26` |
| Live 2-party Pocket-TTS voice run of 26 Dec | `git cat-file -p trident-voice-live-chatgpt-2026-12-26` |
| The briefing of 16 Nov | `git log -1 --format=%B 13ed337` |
| What the five lives of 15 Nov did, minute by minute | `git cat-file -p trident-lives-2026-11-15` |
| The docs removed on 2 Dec | `git show 13ed337:docs/method.md`, and `findings.md`, `body.md`, `organism.md` beside it |
| The two long commit messages of 2 Dec, replaced by this file | `git log -1 --format=%B 74b623a` and `git log -1 --format=%B 251185c` |
| The body that found the vacancies | `git cat-file -p trident-jobs-cv-2026-11-01` |
| The first living-organism body | `git show 9ca06de` |
| Every milestone | `git tag --sort=-creatordate` |

## 20. Change log

From 2 Dec 2026 on, each significant change adds its entry here, newest first. Every code entry is UNPROVEN until a live life shows it.

### 27 Dec 2026

Full multi-phase Red/Blue line-by-line audit and rewrite of `README.md` against `main.py` (427 lines), `helpers.py` (1,009 lines), git history/tags, and the verified 26 Dec live runs (`main.py` and `helpers.py` untouched):

- **Fixed untrue/stale claims:** corrected `listen()` / `_EarSegmenter` pause from 1.2 s to 0.6 s; removed false claim that rest ends the warm audio server (rest calls `reflex('off')` and leaves the detached server running); removed false claim that a failed view crashes a life (`Life.waking()` catches and records view failures); removed legacy pre-playback mic-frame-drop wording and documented actual `ear_loop()` echo cancellation, 0.06/0.04 floor, 0.7/0.45 VAD threshold and 0.45 s post-speech tail guard; corrected `reference.wav` reload rule (requires warm server restart); updated helper count (24 total: 20 in `main.py` + 4 in `helpers.py`, adding `ensure_voice()`), CLI parameter count (5), `.gitignore` tracked-file count (4), and codebase size (427 + 1,009 lines, replacing stale 603-line claim); removed nonexistent `history\` folder reference; scrubbed owner-name privacy slips in historical changelog entries (Rule 12).
- **Synced branch/tag facts & backlog:** updated branch references after fast-forwarding `main` to the 27 Dec 2026 voice-stack baseline (preserving the 2 Dec 2026 commit at tag `BEFORE-VOICE-STACK-MAIN-2026-12-02`), and removed the retired `Audio-Probe` reference from the backlog.
- **Updated diagrams & history:** rewrote Diagram 4.1 (`The parts`) and Diagram 4.2 (`One life in time`) to reflect `helpers.py`, the named pipe, `heard.txt`, and the fast reflex; updated the History timeline and records table through 26 Dec; added [section 11.5](#115-live-voice-and-organism-runs-on-26-dec-2026) covering the 26 Dec live runs from both technical and meta-behavioral perspectives; refreshed [section 12](#12-known-weak-points), [section 17](#17-ideas-for-what-comes-next), [section 18](#18-what-this-revision-did-not-do) and [section 21](#21-glossary).

### 26 Dec 2026 (live proof runs)

Two live milestones proved `460eedb` on open laptop speakers with zero code edits (`body_changed: false`), recorded with annotated tags:

- **`trident-voice-live-chatgpt-2026-12-26`:** live 2-party voice conversation on Pocket-TTS Vulkan + Parakeet ASR + Silero VAD + Jev/Luna fast reflex (6 coherent `[trident-fast]` turns in ~97 s, 0 self-echo, 0 replies to silence).
- **`trident-organism-live-3way-2026-12-26`:** full 12-minute (705 s) 3-way organism run with ChatGPT Voice and the owner (`error: null`, 0 self-echo), demonstrating autonomous `reflex('off')` self-regulation, unscripted 50-second silence-to-vision initiative, desktop collaboration with another AI assistant, conversational courtesy, and clean stop-order shutdown.

### 26 Dec 2026 (multi-workspace hardening, `460eedb`)

Hardened multi-Trident (`--work`) sharing of the warm voice server in `helpers.py` (`main.py` unchanged):

- **One server for simultaneous cold starts:** `ensure_voice()` takes an OS lock on `.venv/voice.start.lock` before starting a server and checks again for a running server under that lock. `_voice()` holds `.venv/voice.server.lock` for its lifetime and returns at once, without publishing, if another server holds it; `ensure_voice()` then attaches to that server. `_publish()` writes `.venv/audio.pipe` through a temp file and `os.replace`.
- **Clients accepted at once, answered one at a time:** `_serve()` accepts each client on its own thread and answers requests one at a time behind a lock, avoiding Windows' 20 s pipe connect timeout. A broken, empty or malformed client connection no longer stops the server loop, and `speak_lock` is released by `speak_now()`.
- **Voice loaded once:** `load_tts_voice()` is double-checked under `voice_lock`, so concurrent first `speak()` calls set the Pocket-TTS voice exactly once and never reload it mid-session.
- **Shared state under `state_lock`:** `config`, `reflex` and `valve` requests, hotkey changes, and `heard_path` reads in `transcribe_once()` and `reflex_loop()` take `state_lock`. `heard.txt` stays append-only.

Verified silently on the host (6 concurrent `speak()` calls serialized with `set_voice_samples()` called once; broken/malformed clients dropped cleanly; 90 concurrent config/reflex/valve calls; 3x3 simultaneous cold `ensure_voice()` startup race trials). `main.py` 427 lines, `helpers.py` 1,009 lines.

### 26 Dec 2026 (voice latency & SSE streaming, `d8c34a0`)

Cut Trident's live conversational voice latency in `helpers.py` without adding external pip dependencies:

- **In-memory Jev wake signal (0 ms settle):** `transcribe_pcm()` appends to `heard.txt` and sets `heard_event` on final utterances so `reflex_loop()` wakes immediately (`gate.step(immediate=True)`; external writes still use 0.4 s settle).
- **GPT-6 Luna SSE sentence streaming into Pocket-TTS:** added stdlib `urllib.request` SSE helpers (`_iter_sse_deltas()`, `_post_chat_stream()`, `_stream_phrases()`, `_fast_stream()`) and refactored `say()` around `say_stream()` so `speak_now()` and `speak_out_only()` stream phrases directly under `speak_lock`, stateful `soxr` HQ resampler, 70-block prebuffer and barge-in `cut`.
- **Shorter speech-end pause:** lowered `_EarSegmenter.pause_frames` from 12 to 6 and `_ended()` quiet threshold from 1.2 s to 0.6 s.
- **ASR hotwords & phrase tuning:** called `asr.set_hotwords('Trident, Grok, Parakeet')` in `load()`, and tuned `_phrases()` (80-char opening clause, 140-char subsequent clauses). `main.py` 427 lines, `helpers.py` 933 lines.

### 26 Dec 2026 (Pocket-TTS Vulkan switch, `03e9c4d`)

After listening to blind samples of Pocket-TTS, Chatterbox Nano and Qwen3-TTS 0.6B, the owner locked in Pocket-TTS on Vulkan as the permanent voice, ended further TTS model evaluations, and stripped all Chatterbox downloads and code. `_setup()` now downloads three pinned models (Parakeet, Pocket-TTS, Silero); `load()` opens `pocket-tts-english-f16.gguf` on Vulkan with 3 CPU threads; added `_normalize_speech()` for plain spoken English and updated Luna's system prompt accordingly. `main.py` 427 lines, `helpers.py` 816 lines.

### 26 Dec 2026 (core voice bottlenecks & waking guard, `4e56c41`)

Fixed the bottlenecks surfaced by the 26 Dec morning (~09:25–10:05 CET) 7-minute live Trident ↔ ChatGPT voice run: replaced per-frame `crispasr.vad_segments` with cached `crispasr.vad_slices`, added `_ChunkAssembler` for >10 s utterances, upgraded resampling to `soxr==1.2.0` HQ, lowered prebuffer from 200 to 70 blocks (0.7 s), split CPU threads 2/3, and restored the `try/except` view guard in `Life.waking()`. `main.py` 428 lines, `helpers.py` 805 lines.

### 26 Dec 2026 (spoken startup cue, `ee14dc0`)

Added `Voice ready. Starting Trident.` print + spoken cue (when `..\reference.wav` exists) right after `ensure_voice()` in `Life.live()`. `main.py` 426 lines, `helpers.py` 771 lines.

### 25 Dec 2026

- Moved the voice stack from `main.py` into `helpers.py` as a detached warm server (`ensure_voice()`, standalone `helpers.py` CLI).
- Wired the two-speed voice reflex (`_EarGate`, Jev binary router + GPT-6 Luna) inside `_voice()` via `reflex_loop()` sharing `speak_lock`, exposed `body.reflex('on' | 'off' | 'status')`, enabled on start and turned off on rest, fixed warm-server `config` attach, lazy `reference.wav` loading on fresh clone, post-speech tail guard, and 15 s barge-in TTL.
- Earlier the same day: hardcoded speaking voice to `..\reference.wav` beside `..\.env`, added 24 kHz mono `set_voice_samples()` + `Ready.` warm-up, PortAudio reset at start and on stream error, and dropped task-specific VB-Cable overrides.

### 23 Dec 2026

Fixed `Pulse` so `rebirth(seconds)` rests on the next heartbeat pass and `rebirth(None)` drops queued wakes; raised speech-end silence pause from ~300 ms to 1.2 s (later lowered to 0.6 s on 26 Dec) and enforced the `seconds` deadline on `listen()`.

### 22 Dec 2026

Added `speak()` and `listen()` plus automatic `.venv` creation and model downloads in `_setup()` (`a7bc82b`). `main.py` grew from 355 to 468 lines.

### 2 Dec 2026

Three commits (`74b623a`, `251185c`, and `0fc0fc3`): removed old `docs\` files and made `README.md` the sole documentation; added `rebirth(seconds)`; committed the organism's 15 Nov `close()` and `records()` helpers; improved `locate()` on image files + `usage`; allowed freest permission option; fixed `keys()` Shift/AltGr and `focus()` Alt masking; cleaned `WAKE`. `main.py` grew from 323 to 355 lines (20 helpers).

## 21. Glossary

| Word | Meaning |
|---|---|
| Body | `main.py`. The next life runs whatever it holds. |
| Helpers | `helpers.py`. Holds the detached warm voice server and fast voice reflex; re-exports `speak`, `listen`, `ensure_voice` and `reflex` to `main.py`. |
| Heartbeat | `Life` and `Pulse` in `main.py`, which give turns and handle rest/rebirth. |
| Life | One run of the body, from waking to rest. |
| Wake | A request for a turn: one line in the life's `wakes.jsonl`. |
| Turn | One prompt to one mind. |
| Mind | A named Cursor session. A new name is a new mind. |
| Subagent | A helper session that a mind's own tools start. The journal calls it `<mind>.worker`. |
| Copy | A second organism started with `--work`, with its own workspace and memory. |
| Rest | The end of a life: `rebirth(seconds)` was asked, or no mind is working and none is queued. |
| Rebirth | The next life, started by the body itself because the life that rested asked for it. |
| Wake text | What every new mind is told: the `WAKE` string plus the auto-generated helper list. |
| Helper | A public function with a docstring in `main.py` or `helpers.py`. A mind can call it from a script. |
| Reference WAV | `..\reference.wav`, the 16-bit PCM recording from which Pocket-TTS clones its voice. |
| Mic valve | The warm voice server's on/off gate for the WASAPI microphone stream (toggled via `--mic-hotkey` or `--mic-muted`). |
| Barge-in | Someone speaks over the organism during playback; `cut` stops playback and SSE streaming, and the next `listen()` returns those words. |
| `heard.txt` | Append-only timestamped transcript of everything heard by the ear and spoken by `[trident-fast]`. |
| Fast reflex | `_EarGate` + `reflex_loop()` inside `helpers.py`: Jev routes new `heard.txt` lines (`ignore`/`answer`/`wait`) and GPT-6 Luna streams spoken replies aloud unless toggled off with `body.reflex('off')`. |
| Jev | The second mind (`typesafe/jev-1.14`): a fast model for typed decisions, locating, and fast-reflex routing. |
| `memory.png` | The one image the organism draws to remember across lives. |
| Journal | `life_<id>.md`, the append-only record of one life. |
| Workspace | The folder a life works in. By default it is the body's folder. |
| The owner | The person who runs Trident. |
| ACP | The JSON-RPC 2.0 protocol the body speaks with Cursor's command-line agent. |

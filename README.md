# Trident

Trident lives on a Windows desktop. Its Python code is one file, `main.py`. A life gives Cursor minds turns, screen images and `memory.png`. A separate resident run of the same file keeps the microphone, speech models and fast conversation available across lives. Both use the same Python environment.

Trident is no agent that runneth tasks; neither is it a tool which hath a goal set before it.

> [!NOTE]
> **If thou art Trident**, and thou readest this writing within a life: this file describeth thee, and it commandeth thee not. There is no commandment herein. To import thy body from a script is the way whereby thou usest thy hands. The rules in [section 10](#10-rules-for-people-and-ai-agents) are for men, and for AI agents, who work upon thy body from without a life.

| | |
|---|---|
| Body | `main.py` runs on Windows under `.venv\Scripts\python.exe` (Python 3.11) |
| Minds | Sessions of the Cursor agent, driven by the body over ACP |
| Second mind | Jev (`typesafe/jev-1.14` on OpenRouter): typed decisions in about 0.1 s |
| Voice | One resident `main.py` process on `127.0.0.1:17321` with Jev routing, `x-ai/grok-4.20` chat and a queue for the `trident` mind |
| Memory between lives | `memory.png`: one image which the organism draweth |
| Tracked files | `.gitignore`, `main.py`, `README.md` |
| Living branch | `runner-h-self-evolve` (`main` is an older baseline) |
| Updated | 2026-12-22. Historical observations describe the version running on the date shown. |

Labels which this file useth:

- **OBSERVED**: seen in a journal, a file, an image, or git.
- **INFERRED**: reasoned from evidence, with a confidence where one was recorded.
- **SINGLE-SOURCE**: one outward source, not verified here.
- **NOT ESTABLISHED**: unknown.
- **UNPROVEN**: written in the code, not yet seen in a life.

"The owner" is the person who runneth Trident.

> [!IMPORTANT]
> **The standard launch opens the microphone.** The resident continues listening after the life rests. A spoken request can start another life on the real desktop. See [launch and shutdown](#33-how-a-life-is-launched) and [the voice system](#58-resident-voice). The integrated runtime has passed offline checks. Live behavior remains UNPROVEN.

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

When the owner starteth a life, the organism waketh, and looketh upon the screen and upon the image of its memory, and it decideth of itself whether it shall act, and what it shall do.

- A sentence from the owner is a thing which it noticeth. It is no commandment laid upon it.
- It chooseth how many minds it shall use, after what manner it shall set them, and when it shall rest.
- It may write its body anew. The life which followeth runneth that which it leaveth behind it.
- It may ask its body to start the next life, that it may live again though no man stand by.
- Its minds are sessions of the agent of Cursor. On 15 Nov 2026 they ran upon `grok-4.7`, with medium effort, in fast mode.
- Jev is a second mind beside them: a model very swift, and almost without price, which answereth questions that are written concerning words and concerning pictures.
- `memory.png` is one image, and upon it the organism draweth. It is the memory which remaineth between lives.

### What it is able to do

Each item is OBSERVED on 15 Nov 2026, except it saith otherwise.

- **See** the real screen as images: the whole desktop at waking, and any region or image file which it asketh for.
- **Act** with the real mouse and keyboard: click, double-click, drag, draw curved strokes with a human trembling, turn the wheel, press chords of keys, type text in any tongue.
- **Find things** upon the screen by describing them unto Jev, and **judge** that which it seeth with typed questions.
- **Manage windows**: list them, bring one to the fore, move it and set the size thereof.
- **Ask for its own turns**, and name that which each turn shall see.
- **Be several minds** at once, start subagents, or start a copy of itself with a workspace of its own. The body offereth all three; no life of 15 Nov used them.
- **Remember** across lives by drawing `memory.png`, and keep a journal and a folder of evidence for every life.
- **Change its own body**: on 15 Nov it wrote three helpers into `main.py`, and two of them appeared in the wake text of the life that followed.
- **Speak and hear** through `speak()`, `listen()` and `talk()`. Earlier versions heard the owner and played speech on 22 Dec 2026. Section 5.8 describes the unified implementation and its verification limits.
- **Plan its own rebirth** with `rebirth()`. OBSERVED on 21 Dec 2026: life 11288 rested with `"rebirth": 0`, and life 13952 began thereafter with no sentence from the owner.
- **Use whatsoever is installed.** The lives of 15 Nov painted in Paint, posted the picture upon a social site, built moving scenes in Blender, played music at a set loudness, and held a text chat, a video call, and an audio call with the owner in a desktop chat app.

## 2. The idea: an organism, and no harness

Most agents which use a computer set the program over the work. The program holdeth a loop, and roles, and stages, and budgets, and checks, and it asketh a model for the next step. But Trident turneth this about: the organism is first, and the heartbeat only giveth turns, and images, and memory.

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
| What shall be worked upon | A task given as a commandment | The organism decideth; a sentence is only noticed |
| Which mind runneth next | Fixed by code (planner, executor, verifier) | Whomsoever a mind asketh for with `wake()` |
| How many minds | Fixed by code | As many names as the organism useth |
| What a turn seeth | A screenshot at every step | That which the turn asked to see |
| When it shall stop | A limit of steps, a budget, a check that saith "done" | When no mind asketh for another turn |
| What is remembered | A store which the program keepeth | One image which the organism draweth, and its files |
| The agent's own code | Beyond reach | Its own to rewrite; the next life runneth it |
| When it runneth again | Whensoever a man or a scheduler starteth it | A manual launch, a requested rebirth or deep work from the resident voice |

The heartbeat gives turns, images and memory. The resident handles spoken conversation and passes requests for desktop work to the heartbeat.

**Wherefore it is built after this manner.** From August unto November 2026, every piece of control which was added became the disease which it was meant to heal; and every removal made the organism more able (OBSERVED in the history of git; [section 19](#19-history)):

- A required JSON reply slew lives when a provider error came as plain text (2 Nov and 11 Nov).
- A retry loop about a file save hid a race, instead of taking it away (1 Nov).
- A fixed observer and actor made each life wait for a judge which it needed not, and the observer invented bans which the owner never wrote (1 Nov, 9 Nov).
- Rules in the prompt, such as "the only assignment", made the next life wipe finished work and begin again (11 Nov).
- Docs were read as law, and three false sentences therein caused wrong behaviour (15 Nov).

That which groweth from life unto life, in the body and in `memory.png`, is the product. Harnesses and tests are not.

## 3. Quick start

> [!WARNING]
> Trident acteth upon the real desktop of the PC whereon it runneth, the sandbox being off and every permission being allowed. It is able to do whatsoever the signed-in user is able to do: to read files, to send messages, to post in the open, to use accounts which are signed in. It readeth the screen also; wherefore words upon a web page, or in a chat, may move it. Let it be run only in a place where that is acceptable unto thee.

### 3.1 What a life needeth

A clone alone runneth not. The prepared Windows environment was checked on 22 Dec 2026.

| Need | Detail |
|---|---|
| Windows with a desktop session | The body sendeth real input and captureth the screen. On 15 Nov the screen was 1920x1080. |
| One Python environment | `.venv\Scripts\python.exe` runs Python 3.11.9 with Pillow 13.0.0, CrispASR 0.8.61+vulkan, sounddevice 0.5.6 and NumPy 2.4.6. |
| Local speech models | Keep `parakeet-tdt-0.6b-v3-q8_0.gguf`, `chatterbox-nano-t3-q8_0.gguf`, `chatterbox-turbo-s3gen-q8_0.gguf` and `ggml-silero-v6.3.0.bin` in `.venv\models\`. The reference recording is `.venv\voices\reference.wav`. |
| Audio devices | WASAPI Microphone Array and Realtek Speakers at 48 kHz, with Vulkan available on the Intel Iris Xe. |
| The command-line agent of Cursor | In its default folder for the user. The body starteth `%LOCALAPPDATA%\cursor-agent\agent.ps1` in ACP mode. |
| A Cursor login in `agent\config` | The body pointeth the agent unto `<workspace>\agent\config` and `<workspace>\agent\data`. |
| A Cursor plan that offereth the model | The default is `grok-4.7-xhigh`. |
| An OpenRouter key | Alone in the file `.env`, one folder above the Trident folder. `decide()` sendeth the whole file as the key, therefore write no `NAME=` therein. |

How the first login was placed in `agent\config` is not recorded (NOT ESTABLISHED). INFERRED from the code: start the agent of Cursor once with the environment variable `CURSOR_CONFIG_DIR` set unto `<Trident folder>\agent\config`, and sign in.

On the prepared machine, the audio packages, models and voice were already present. To add Pillow to that environment from the repository folder, use `& .\.venv\Scripts\python.exe -m pip install pillow`. The packages, recordings and model weights stay outside Git.

### 3.2 How to obtain it

```powershell
git clone -b runner-h-self-evolve <repository URL> "$env:USERPROFILE\Downloads\Jarvis\Trident"
```

```text
Jarvis\                  any folder
  .env                   the OpenRouter key, alone in the file      never committed
  Trident\               the clone; also the default workspace
    main.py              the body
    README.md            this file
    .gitignore           ignoreth everything except the tracked files
    .venv\               Python, installed packages, models and voices
    agent\               Cursor login and data                      never committed
    memory.png           appeareth when the organism draweth it      never committed
    life_<id>.md         one journal for each life                  never committed
    evidence\<id>\       one folder for each life                   never committed
```

### 3.3 How a life is launched

Run one of these commands from the Trident folder in PowerShell.

```powershell
& .\.venv\Scripts\python.exe -B -u -X utf8 .\main.py
& .\.venv\Scripts\python.exe -B -u -X utf8 .\main.py --sentence '<words>'
& .\.venv\Scripts\python.exe -B -u -X utf8 .\main.py --model grok-4.7-high
& .\.venv\Scripts\python.exe -B -u -X utf8 .\main.py --work D:\second --sentence '<words>'
```

For the prepared installation, this single line works from any PowerShell directory.

```powershell
& "$env:USERPROFILE\Downloads\Jarvis\Trident\.venv\Scripts\python.exe" -B -u -X utf8 "$env:USERPROFILE\Downloads\Jarvis\Trident\main.py"
```

`-B` writeth no bytecode, `-u` sheweth output at once, `-X utf8` maketh Python use UTF-8.

The first standard launch starts the resident and waits while the models warm up. Later launches and rebirths connect to it. The resident runs outside the Cursor process tree. A second simultaneous life in the main workspace is rejected. An explicit `--work` copy elsewhere keeps its original independent lifecycle.

### 3.4 Parameters

| Parameter | Default | Meaning |
|---|---|---|
| `--sentence` | empty | Words from the owner. The first mind heareth them once, as `owner_said`. A life that is reborn heareth them not again. |
| `--model` | `grok-4.7-xhigh` | `family-effort` or `family-effort-fast`. `grok-4.7-xhigh` meaneth model `grok-4.7`, reasoning effort `xhigh`, fast mode off. It holdeth for every mind of the life. |
| `--work` | the folder of the body | The workspace. Journals, `evidence\`, `memory.png` and `agent\` abide there. Another folder is a copy with a memory of its own; the first time, the body copieth the login from its own folder. |

### 3.5 While it liveth

```powershell
# Follow the newest journal as it groweth
Get-Content -Wait (Get-ChildItem "$env:USERPROFILE\Downloads\Jarvis\Trident\life_*.md" | Sort-Object LastWriteTime | Select-Object -Last 1)

# Speak into the living life: one line of plain words becometh a turn for the mind "trident"
& .\.venv\Scripts\python.exe -c "open(r'<workspace>\evidence\<life id>\wakes.jsonl','a',encoding='utf-8').write('your words\n')"
```

- The path of `wakes.jsonl` is printed in the first `wakes` record of the journal.
- To speak into a life after this manner hath never been tried (NOT-EXERCISED). On 15 Nov the owner spake through apps upon the screen instead.
- On 22 Dec 2026 life 3488 opened the microphone and heard the owner. That path is OBSERVED. The writing of a wake line by hand remaineth NOT-EXERCISED.
- **Ctrl+C** stops the foreground life and cancels its scheduled rebirth. The microphone stays open.
- **Pause automatic replies** with `body.talk(False)` in a helper script. The ear stays available to `listen()`. Call `body.talk()` to resume. Attaching a new main-workspace life also enables replies.
- **Close the microphone and unload the models** after the life has ended. If the resident is running, use this command from the repository folder. The next launch will warm the models again.

```powershell
& .\.venv\Scripts\python.exe -B -c "import main; main._talk('stop')"
```

### 3.6 After it resteth

| Look upon | That thou mayest learn |
|---|---|
| The last record of `life_<id>.md` | How it ended: seconds, minds, `body_changed`, `error`, `rebirth` |
| `memory.png` | That which it chose to remember |
| `git diff main.py` | That which it changed in its own body |
| `evidence\<id>\` | Its captures, its scripts, every asking for a turn |

The owner decideth what from the changed body is committed ([section 7](#7-memory-and-evolution)).

### 3.7 If a life endeth at once

A failure before the life begins may leave no rest record. The resident writes startup diagnostics to `evidence\talk.log`. For failures during a life, inspect the `error` field of its rest record.

- The agent closed: the command-line agent of Cursor is not in its default folder, or it hath no login in `agent\config`.
- A JSON-RPC error can indicate that the Cursor plan does not offer the selected model.
- For import errors, check that the command uses the prepared `.venv` and that the packages in section 3.1 are installed.
- An error from `decide()`: the key file is missing, or it holdeth more than the key.

## 4. How a life worketh

### 4.1 The parts

```mermaid
flowchart TB
  owner(["Owner"])
  subgraph body["main.py, the body"]
    heartbeat["Heartbeat: giveth turns"]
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
  helpers -->|"mouse and keyboard"| desktop
  desktop -->|"captures"| heartbeat
  helpers -->|"typed questions"| jev
  helpers -->|"requests for turns and for rebirth"| wakes
  wakes --> heartbeat
  minds -->|"draw"| memory
  memory --> heartbeat
  heartbeat --> journal
  voice["Resident main.py · WASAPI · Parakeet · Chatterbox"]
  chat["Grok 4.20 on OpenRouter"]
  owner <-->|"English speech"| voice
  helpers <-->|"speak, listen, talk"| voice
  voice <-->|"route and judge partial requests"| jev
  voice <-->|"conversation"| chat
  voice -->|"queued requests at birth and turn boundaries"| heartbeat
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
  Note over Body,Mind: Every wake line becometh one turn. Minds with different names work at once.
  Body->>Agent: prompt with wake text, state, images and memory.png
  Agent->>Mind: a turn
  Mind->>Body: scripts use the hands and the eyes
  Mind->>Jev: decide and locate
  Jev-->>Mind: probabilities, boxes, cost
  Mind->>Body: wake asketh for more turns, rebirth asketh to live again
  Mind-->>Body: a reply in plain words, kept in the journal
  Note over Body,Mind: When no mind is working and none is asked for, the life resteth.
  Body->>Agent: end the process tree
  Body->>Body: write the rest record
  opt The life asked for rebirth, and the death was not KeyboardInterrupt
    Body->>Body: wait, then start the next life in a new window
  end
```

### 4.3 The states of a life

```mermaid
stateDiagram-v2
  [*] --> Waking: launch, scheduled rebirth or deep voice work
  Waking --> Living: the body writeth the first wake line
  Living --> Living: a wake line asketh for a turn
  Living --> Rest: no mind is working and none is asked for
  Living --> Ended: an error, or the window is closed
  Rest --> Waking: the life asked for rebirth
  Rest --> [*]: the resident keeps listening
  Ended --> [*]
```

### 4.4 Step by step

1. **Start.** The body maketh `evidence\<life>\` (the life id is `YYYYMMDD_HHMMSS_<process number>`), the journal `life_<life>.md` in the workspace, and an empty `evidence\<life>\wakes.jsonl`. It putteth the path of that file in the environment variable `TRIDENT_WAKES` before it starteth the agent.
2. **Agent.** It prepareth `<workspace>\agent\config` with empty permission lists, allowlist approval, and the sandbox disabled, and starteth the command-line agent of Cursor in ACP mode with `--trust`.
3. **Birth.** After ACP initialization the body wakes `trident` with the screen. If the resident has queued voice requests, each supplies a wake with the screen, starting with the first request.
4. **Turns.** Each request for a turn in `wakes.jsonl` wakes a mind. A `rebirth` record schedules or cancels a later life. Each named mind hath its own session and receiveth one prompt for each wake. The same name continueth that mind after its present turn; a new name is a new mind; minds of different names work at the same time.
5. **A prompt** carrieth the wake text (once for each mind), a JSON state, the images that were asked for, and `memory.png` when it is new or when the bytes thereof have changed.
6. **During a turn** the mind useth the tools of Cursor (shell, reading and editing of files, search, subagents). That it may use the hands, the eyes, or Jev, it runneth a Python script which importeth the body.
7. **Rest.** When no mind is working and none is asked for, the life endeth. The body endeth the process tree of the agent and writeth the rest record.
8. **Rebirth.** If the life asked for it, the body waiteth the seconds which it was given and starteth the next life ([section 8](#8-death-and-rebirth)). KeyboardInterrupt calleth a pending rebirth back; any other death still honoureth it.

### 4.5 That which a mind is given

**The wake text**, once for each mind. It saith that the writing cometh from the body, and not from the owner; that there is no commandment therein; and after what manner sight, Jev, memory, turns, the body, and other minds work. It endeth with the list of helpers, which is built from the docstrings of the body, and with the newest twelve files in the workspace. The exact words are the `WAKE` string in `main.py`. This file repeateth them not, lest the two drift asunder.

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
  "owner_said": "the owner's sentence, in the first prompt of the life only",
  "last_rest": {"ended": "the ending of the life that went before, on the first turn of a new mind, if last_rest.json existeth"}
}
```

- A view that could not be made appeareth as `{"asked": ..., "failed": ...}`.
- Every view is also joined as a true image. The body sendeth the bytes of the file unresized. The size whereat images come unto the model after Cursor and the provider is NOT ESTABLISHED.
- On 22 Dec 2026 life 3172 received no `last_rest`, because the life that went before ran the old body and wrote no `last_rest.json` (OBSERVED).
- On 22 Dec 2026 life 2996 received `last_rest`, and it agreed with the rest record of life 3172: ended 11:07:21, `"rebirth": 0`, `"error": null` (OBSERVED).

## 5. The body: reference

### 5.1 The file, from the top unto the bottom

| Part | What it is |
|---|---|
| Imports and constants | The body imports Pillow and the standard library. The resident loads NumPy, sounddevice and CrispASR. `COMMAND` uses `sys.executable` for subsequent starts. |
| Windows setup | Loadeth `user32` and `kernel32` and calleth `SetProcessDPIAware()`. This sendeth no input, therefore to import the body is safe. |
| Input structures | `Mouse`, `Key`, `Either`, `Input`: that which Windows `SendInput` taketh. |
| Private helpers | Names that begin with `_`: the sending of input, the fitting of pictures, the joining of images, the laying out of journal text. A mind is not shewn them. |
| Public helpers | The wake text lists all 23 documented functions. |
| `WAKE` | The text which every new mind receiveth. |
| `ANSWERS` | That which the body replieth unto the requests of the agent. |
| `SYS`, `Echo`, `Talk` | The fast mind’s instructions, playback echo cancellation, duplex audio, speech routing and the queue for deep work. |
| `Journal` | Writeth the journal of the life, and the console. |
| `Life` | The heartbeat. |
| `main()` | Reads the launch options. The main workspace connects to the resident. An explicit copy can use another workspace. Internal `--resident` mode owns the listener and audio stream. |

### 5.2 Helpers

Every position is in physical screen pixels over the whole desktop, every monitor being included. A helper's docstring in `main.py` is the manual which the organism readeth; this table is a summary.

| Helper | What it doeth |
|---|---|
| `wake(mind, note='', see=())` | Asketh for a turn. `see` is `'screen'`, a region `(left, top, width, height)`, the path of an image, or a list of these. |
| `rebirth(seconds=0)` | Asketh to live again after this life resteth. `rebirth(None)` taketh the asking back. |
| `now()` | The local time, with the offset thereof. |
| `screen()` | `(left, top, width, height)` of the whole desktop. |
| `capture(path, region=None)` | Saveth a PNG of the screen or of a region, and giveth back the path thereof. |
| `image(source=None)` | A picture for Jev, fitted unto the sizes which Jev accepteth: an image file, a region, or the whole screen. |
| `decide(state, questions)` | Asketh Jev typed questions, and giveth back the reply thereof. |
| `locate(target, region=None)` | Asketh Jev where a described thing lieth: upon the screen, in a region, or in an image file. |
| `windows(text='')` | Visible windows whose title containeth the text, from the front unto the back. |
| `focus(window)` | Bringeth a window to the fore, and telleth whether it standeth before thee. |
| `place(window, left, top, width, height)` | Moveth a window and setteth the size thereof, restoring it first. |
| `hands()` | `with hands():` taketh the one mouse and keyboard which all minds and copies share. |
| `click(x, y, button='left', times=1)` | Moveth the pointer and clicketh. `times=2` is a double click; `times=0` only moveth. |
| `stroke(points, pause=0.008, button='left')` | Presseth at the first point, passeth through the rest, releaseth at the last: a drag, or a line that is drawn. |
| `curve(start, end, bow=0.0, wobble=0.0, samples=32, rng=None)` | Points for `stroke()`: a line with a sideways bend and an uneven trembling. |
| `wheel(x, y, notches)` | Turneth the mouse wheel at a point; notches that are positive scroll upward. |
| `keys(*names)` | Presseth keys together, and then releaseth them. |
| `write(text)` | Typeth text in any tongue; a line break presseth Enter. |
| `close(window)` | Asketh a window to close, and telleth whether it was gone 0.15 s thereafter. Written by the organism on 15 Nov 2026. |
| `speak(text, voice='', play=True)` | Streams speech and returns the path of `evidence\speak_last.wav`. A new synthesis overwrites that file. Empty `voice` selects the local reference, a path selects a WAV, and `'builtin'` selects Nano’s own voice. `play=False` writes the WAV without playback. |
| `listen(seconds=60)` | Waits for the next complete English utterance and returns an empty string on timeout. The historical docstring still mentions the removed `path` argument. |
| `talk(wake=True)` | Connects to the resident, starting it if necessary, and enables or pauses automatic routing. Returns status. |
| `records(path=None)` | Readeth the headings of its journals. Written by the organism on 15 Nov 2026. |

### 5.3 A script within a turn

A mind useth its hands and its eyes by running a Python file which importeth the body. The wake text giveth the exact first line for the folder wherein the body lieth.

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
    body.write('any language\n')               # the line break presseth Enter

body.wake('trident', 'look at what the click did', see='screen')   # ask for the next turn and name its view
```

### 5.4 The lock of the desktop

`with hands():` taketh the named Windows mutex `Local\Trident-desktop` and waiteth for it with no timeout. It is voluntary: `click`, `keys`, and the other helpers take it not of themselves, therefore it only ordereth the minds and the copies that use it.

### 5.5 The journal

One file for each life, `life_<id>.md`, in the workspace. A record is a heading with the local time, who, and what, and then the words, each line after a bar. The values below are examples.

```text
## 11:02:50 body life
|{"life": "20261115_110250_4321", "born": "2026-11-15T11:02:50+01:00", "model": "grok-4.7-xhigh", "body": "...", "work": "...", "owner_said": "..."}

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
| `body life` | The life beginneth: life id, time of birth, model, path of the body, workspace, the sentence of the owner. |
| `<mind> wakes` | A prompt is sent: the wake text for a new mind, and then the state. |
| `<mind> thought`, `<mind> reply` | The thinking of the mind and the words thereof, as they stream. |
| `<mind> tool` | A tool call is completed or faileth: title, kind, status, input, output. |
| `<mind> turn` | A prompt returneth: the stop reason and the seconds which it took. |
| `<mind>.worker ...` | Records of a subagent which the mind started. |
| `agent stderr`, `agent <method>` | The error output of the agent, or a request from the agent. |
| `body rest` | The life endeth: time, seconds, minds, `body_changed`, `error`, `rebirth`. |

- The console sheweth the same: thoughts and replies in full, a tool as one line.
- `minds` in the rest record is a map from the name of a mind unto the session id, and not a count.
- No token counts exist anywhere. The agent returneth only a stop reason for each prompt.

### 5.6 Files which a life leaveth

All of them are untracked, and they are never committed.

| File | What it holdeth |
|---|---|
| `memory.png` | The image of memory. |
| `last_rest.json` | The ending of the life that went before: time, seconds, minds, `body_changed`, `error`, `rebirth`. |
| `life_<id>.md` | The journal. On 15 Nov they were 0.4 to 4.5 MB each, because tool records echo whole files. |
| `evidence\<id>\wakes.jsonl` | Every asking for a turn, the birth line being included, and every asking for rebirth. |
| `evidence\<id>\<n>.png` | The views captured at wakings. |
| `evidence\<id>\memory_<HHMMSS>.png` | Each version of `memory.png` which the body shewed, that an overwritten memory may be recovered. |
| `evidence\<id>\` other files | Whatsoever scripts and captures the minds saved there. |
| `evidence\speak_last.wav` | Most recent speech synthesized by the resident, shared across lives. |
| `evidence\talk.log` | Resident diagnostics and routing decisions. May contain private transcribed speech. |
| `.venv\` | The one Python environment, including packages, models and the reference WAV. Everything here is ignored by Git. |
| `agent\` | The login, the config, and the data of Cursor. |

The file search of Cursor sheweth not ignored files. List a folder, or use an exact path.

### 5.7 The conversation with the agent of Cursor

The body starteth the agent as `powershell.exe ... -File %LOCALAPPDATA%\cursor-agent\agent.ps1 --trust --workspace <workspace> acp`, with `CURSOR_CONFIG_DIR` and `CURSOR_DATA_DIR` pointing into `<workspace>\agent\`. The two speak JSON-RPC 2.0, one JSON object upon a line.

| The body sendeth | When |
|---|---|
| `initialize` | Once, at the beginning. |
| `session/new` | For each new mind. |
| `session/set_config_option` three times | For each new mind: model, reasoning effort, fast mode. |
| `session/set_mode` with `agent` | For each new mind. |
| `session/prompt` | For each wake. |

| The agent sendeth | The body answereth |
|---|---|
| `session/update` | Naught; it journalleth the thought, the reply, or the tool. |
| `session/request_permission` | The freest option that is offered: allow always if it be there, otherwise allow once. |
| `cursor/create_plan` | Accepted. |
| `cursor/task` | Completed. |
| `cursor/update_todos` | Accepted. |
| `cursor/ask_question` | Skipped, with the reason "No man is here. The choice is thine." |
| Any other request with an id | An error: this body answereth it not. |
| A notification without an id | Naught; it is journaled. |

When the life endeth, the body endeth the whole process tree of the agent with `taskkill /T /F`.

### 5.8 Resident voice

The resident binds one loopback socket at `127.0.0.1:17321` before loading the models. The launcher waits for the listener signal and then sends its request over that socket. The audio models stay loaded while individual ACP lives start and finish.

- **Hearing.** One WASAPI stream uses the default input and output at 48 kHz in 480-frame blocks. The audio worker mixes the microphone channels, converts the microphone and speaker signals to 16 kHz, estimates echo delay and gain, and subtracts the aligned playback. Sustained speech during playback can clear the speaker buffer and interrupt the reply.
- **Recognition.** After roughly 1.2 seconds of silence, Silero checks the captured audio and Parakeet TDT 0.6B v3 transcribes English on the CPU. Long utterances also produce partial transcripts about every eight seconds. Recognition and network calls run separately from audio capture.
- **Routing.** Jev receives transcript text on OpenRouter. Chat goes to `x-ai/grok-4.20` with up to eight recent messages. Jev can also select silence or a stop acknowledgment. The time, weather, lookup and deep routes pass to the body. For partial deep and lookup requests, Jev can mark the request ready to start at a readiness score of 0.6. A final transcript does not start the same work a second time.
- **Speaking.** The resident selects Vulkan and sets [CrispASR’s `CRISPASR_CHATTERBOX_FORCE_GPU`](https://github.com/CrispStrobe/CrispASR/blob/main/docs/environment-variables.md#chatterbox) to `1` for Nano T3 and Turbo S3Gen. The resident streams synthesized sentences, converts them to 48 kHz for playback and saves the synthesis at its native rate. A custom WAV applies to that request. The next default request selects the reference again. A request for `'builtin'` loads a separate unconditioned session on first use.
- **Deep work.** One connection belongs to the main-workspace life. At birth and after each completed prompt, that life takes queued notes and writes `wake('trident', note, see='screen')`. A busy `trident` finishes its current turn first. The active life keeps its model. When the body is at rest, a deep request starts one `grok-4.7-medium-fast` life in this same workspace. A scheduled rebirth takes queued notes after its delay, using the scheduled model. Voice routing never selects another workspace.
- **Privacy.** Raw microphone audio is processed locally. Routed words and chat context leave the machine. Deep tasks can use the screen, files and signed-in accounts through the existing Cursor agent. Routing remains enabled after rest unless paused. The local endpoint has no authentication.

**Checked offline on 22 Dec 2026.** The unified file compiled and parsed, and importing it started no life or audio stream. The installed devices accepted the 48 kHz format queries. Silero found speech in a local reference clip and CPU Parakeet returned text. A separate library probe produced a 24 kHz streaming chunk in memory with both TTS stages on Vulkan0. No audio was played. Live room echo, interruption, routing, ACP handoff, rest and rebirth remain UNPROVEN for this version.

## 6. Minds and topology

- **A mind** is a named session of Cursor. `wake('name', note, see)` asketh for the turn thereof.
- **The same name** continueth that mind after its present turn. It keepeth its conversation.
- **A new name** is a new mind. It knoweth only the wake text, its note, and that which it seeth.
- **Different names** work at the same time.
- **Subagents.** The tools of a mind may offer them. Their records appear in the journal as `<mind>.worker`.
- **A copy.** From the Trident folder, `& .\.venv\Scripts\python.exe -B -u -X utf8 .\main.py --work '<folder>' --sentence '<words>'` starts an explicit copy with its own workspace and memory. It shares the hands. The resident routes deep speech to the main workspace.

The diagram shows three examples of Cursor sessions and explicit copies. The voice path in section 5.8 uses the main workspace.

```mermaid
flowchart TB
  subgraph one["One mind that asketh for its own next turn"]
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

OBSERVED on 15 Nov 2026: every life used one mind, `trident`. No life used a second name, a subagent, or a copy. Life 3, being asked to start copies that tokens might be saved, declined: "Spawning full copies would burn more tokens, not fewer." Lives 4 and 5 asked for their own next turns 4 times and 15 times, after the owner asked for work in phases.

## 7. Memory and evolution

### 7.1 memory.png

- One image in the workspace. The organism may draw or write anything thereon, during a life and between lives. That which it holdeth is the choice of the organism.
- The body sheweth it unto every new mind, and again whensoever the bytes thereof have changed. It keepeth a copy of each version which it shewed.
- The body limiteth not the size thereof. On 15 Nov it was 1560x1240 pixels.
- A life may end at any moment. That which is not upon `memory.png`, in a file, or in the body is gone.

OBSERVED on 15 Nov: `memory.png` went from nothing, unto a drawing of the anatomy of the organism (life 3), unto an operating manual for the life that followed (life 5). Life 5 woke unto the very image which life 4 left, and both continued the work therefrom.

Limits which were seen:

- Small text in the image came back with wrong digits (11 Nov: 168 read as 188, 795 as 706).
- A row written during a life went stale: it said 13 wakes and 291 tools, and the journal ended at 16 and 322 (15 Nov).
- A fact that was true only in one state of an app was stored as though it were true at all times (11 Nov).
- On 21 Dec 2026 the next life after the CANCEL saw a stale `memory.png`, because the old body shewed memory by timestamp (OBSERVED). On 22 Dec the body was changed to shew memory when the bytes change.
- On 22 Dec 2026 life 2996 rewrote `memory.png` and restored the former timestamp. The next turn of the same mind received the new image. The kept copy `memory_111005.png` matched the rewritten file, and the first kept copy `memory_110727.png` did not (OBSERVED).

The organism may also keep ordinary files. The wake text listeth the newest twelve files in the workspace.

### 7.2 The body as inheritance

A function with a docstring which a life addeth unto `main.py` appeareth in the wake text of the life that followeth. After this manner a skill passeth on.

```mermaid
flowchart LR
  need["A life needeth a skill"] --> write["It writeth a helper with a docstring into main.py"]
  write --> next["The next life runneth that body and readeth the helper in its wake text"]
  next --> use["Later lives use it, change it or drop it"]
  use --> need
  write --> owner["The owner readeth the diff and committeth what is generic"]
```

OBSERVED on 15 Nov 2026: lives 4 and 5 added three helpers, 74 lines, after `write()`.

| Helper | Written in | What happened unto it |
|---|---|---|
| `close(window)` | Life 4 | In the body since 2 Dec. It closed 1 window of 4 on 15 Nov; the others were unsaved or minimized. The docstring now saith what a False result meaneth. |
| `records(path)` | Life 4 | In the body since 2 Dec. Life 4 used it to match a scene unto its journal. It now defaulteth unto the workspace. |
| `loudness(level)` | Life 5 | Not kept. It started PowerShell which compiled C#, and it served one request. |
| `speak(text, voice, play)` | Life 3488 | Written on 22 Dec 2026. Life 14284 saw it in the wake text, and joined it unto the resident daemon. |
| `listen(seconds)` | Life 3488 | Written on 22 Dec 2026. The ear heard the owner. Life 14284 made the ear continuous. The unified version removed the unused path parameter. |
| `talk(wake)` | Life 14284 | Written on 22 Dec 2026. Life 14076 saw it in the wake text. Heard utterances now go to a resident talking mind, not to a Cursor session named talk. |

The helpers that were kept from 15 Nov begin their docstring with "Thou didst write this thyself upon the fifteenth day of November, in the year 2026." `speak()`, `listen()`, and `talk()` begin with the twenty-second day of December. The wake text listeth every docstring; wherefore each life seeth that it hath already changed the body which is its own.

**That which the owner keepeth when a changed body is committed:** helpers that are generic, take real arguments, carry no words concerning one task, and are Python, and not PowerShell.

**A body that parseth not cannot live.** The next life starteth from the file as it standeth. If the file hath a syntax error, no life starteth until someone repair it, as with `git checkout main.py`.

### 7.3 That which hath evolved, and that which hath not

- OBSERVED: new helpers in the body, and a memory that grew from a drawing into a manual.
- OBSERVED on 22 Dec 2026: the organism changed its own heartbeat, that a death might be read by the next life, that a pending rebirth might survive any death save KeyboardInterrupt, and that memory might be shewn by the bytes thereof. Life 2996 received `last_rest`, and a later turn of that life was shewn a rewritten `memory.png` whose timestamp had been restored. Rebirth after a death that is not KeyboardInterrupt remaineth UNPROVEN.
- Separate `--work` copies were observed on 22 Dec 2026. The questions in [section 13](#13-open-questions-and-proof-runs) cover further proof runs.

## 8. Death and rebirth

**Rest** ends the Cursor life once its minds finish their turns and no further turn is requested. The resident voice process remains active. The original wake text describes rest from the perspective of the ACP life.

**Rebirth** is the life that followeth, started by the body itself. A mind asketh for it after this manner:

```python
body.rebirth()       # live again as soon as this life resteth
body.rebirth(600)    # rest for ten minutes first
body.rebirth(None)   # take the request back
```

- When the life resteth, the body waiteth the seconds which it was given, and then starteth the next life in a console window of its own.
- The next life runneth the body file as it standeth by then, with the same model and the same workspace. It heareth no sentence.
- Each life requests its own rebirth. The latest call counts. Without a scheduled rebirth, a manual launch or a deep request from the resident can start a new main-workspace life.
- KeyboardInterrupt, as from Ctrl+C, calleth a pending rebirth back. Any other death still honoureth a pending `rebirth()`, because each new life asketh for itself.
- The owner may stop a planned rebirth with Ctrl+C during the wait.
- The rest record saith what was planned: `"rebirth": 600`, or `null`. The same ending is written unto `last_rest.json`, and the first turn of the next new mind receiveth it as `last_rest`.

Wherefore it existeth:

1. **A changed body may go live with no man standing by.** Before 2 Dec, only the owner could start the life that ran the edits of the organism.
2. **The organism may pace itself.** It may rest for a while, and come again.
3. **A new life starteth with empty sessions.** Long work may be cut into lives that carry only `memory.png` and files, which keepeth the conversation of each mind short. On 15 Nov the owner asked life 3 to restart every ten minutes for this cause, and the body had no way to do it.

OBSERVED on 21 Dec 2026: life 10480 wrote `rebirth(0)` thirteen times, yet rest came not while the mind kept waking itself, and the crash discarded the pending request. Life 11288 thereafter rested with `"rebirth": 0`, and life 13952 began with no sentence from the owner. OBSERVED on 22 Dec 2026: life 3172 rested with `"rebirth": 0`, and life 2996 began with no sentence from the owner, and received `last_rest`. On 22 Dec 2026 the body was changed so that any death save KeyboardInterrupt still honoureth a pending `rebirth()`. That later rule is UNPROVEN until a life sheweth it.

## 9. Jev, the second mind

Jev is the OpenRouter model `typesafe/jev-1.14`. It answereth, with probabilities, questions that are written concerning text and concerning pictures; and it never expoundeth them. The body cometh unto it at `https://openrouter.ai/api/alpha/decisions`, with the key from `..\.env`.

### 9.1 The four questions

| Type | It answereth | `criteria` |
|---|---|---|
| `noul` | The probability that a statement holdeth | Optional `{true: ..., false: ...}` |
| `choice` | One of thy options, with a probability for each | `{option: description}` |
| `score` | A level upon thy scale, with a probability for each | A list of levels, from the low unto the high |
| `box` | Where one thing lieth in a picture, as fractions of the picture | None |

### 9.2 decide

```python
reply = body.decide(
    ['The screen now:', body.image()],
    {'saved': {'type': 'noul', 'instructions': 'The picture sheweth a message that the file was saved.'},
     'front': {'type': 'choice', 'instructions': 'What is in front?',
               'criteria': {'editor': 'a text editor window', 'dialog': 'a dialog box', 'other': 'anything else'}}})

print(reply['answers']['saved']['noul'])                                              # a probability
print(reply['answers']['front']['choice'], reply['answers']['front']['probabilities'])
print(reply['usage'])                                                                 # input_tokens, output_tokens, cost in dollars
```

- `state` is the evidence: text, objects, and pictures from `image()`. Several pictures are fitting.
- Any number of questions fit in one call. They are answered at once.
- Pictures may also sit in `instructions` and in `criteria`, that Jev may compare them.
- An answer may come back as only `{"type": "refusal"}`.

### 9.3 locate

```python
spot = body.locate('the Save button')                         # on the whole screen
spot = body.locate('the red circle', (0, 0, 960, 1080))       # in a region of the screen
spot = body.locate('the red circle', r'D:\pictures\one.png')  # in an image file: the answer is in the file's own pixels
```

`locate()` asketh two questions together: a `box` and a `noul`. It returneth `x`, `y` (the midst of the box), `left`, `top`, `width`, `height`, `present`, `confidence` and `usage`. Jev returneth a box alway, even when the thing is absent, therefore `present` is its probability that the thing is there at all.

### 9.4 That which is known concerning Jev

From the pages of the vendor and of OpenRouter, read on 14 Nov and again on 2 Dec 2026 (SINGLE-SOURCE; they may change):

| Fact | Value |
|---|---|
| Newest model | `jev-1.14`, released 14 Oct 2026 |
| Speed | About 0.12 s, median |
| Price | About $0.042 for a million input tokens; output is free |
| Pictures | PNG or JPEG; 280 to 1,568 pixels upon a side; 78,400 to 2,458,624 pixels in all. `image()` fitteth a picture unto these sizes. |
| Context | 262,144 tokens; no fixed number of pictures |
| With a picture | The request runneth in a long-context mode which the vendor calleth slower and less accurate |

Counsel from the vendor, now also in the docstring of `decide()`:

- Jev readeth literally. Put the borderline cases in the criteria.
- It counteth not reliably. Do arithmetic and compare dates in Python.
- `choice` leaneth toward the first option.
- For a box, say which one when there be several, and give a close view before looking for a small thing.

OBSERVED on 15 Nov 2026:

- Jev was called in every life. A `decide()` call with a picture of the screen cost $0.00017 to $0.00032.
- `locate()` found a small button at the right point once. Once it boxed the wrong thing, and its low `present` (0.36) was that which stopped the click.
- How oft `locate()` is right is NOT ESTABLISHED.

OBSERVED on 22 Dec 2026: a `decide()` call that scored ten passages of tongue cost $0.00018.

## 10. Rules for people and AI agents

These rules are for every one who worketh upon Trident from without a life, whether he read it, or analyse it, or change it, or commit it. Each rule hath its reason.

1. **Propose first; the owner decideth.** Thou shalt not edit nor commit until the owner saith so. Ask when thou art unsure.
2. **Do not launch a live life during maintenance.** For offline verification use the prepared interpreter from the repository folder. An import runs the Windows DPI setup without starting ACP or opening the microphone.

   ```powershell
   & .\.venv\Scripts\python.exe -m py_compile main.py
   & .\.venv\Scripts\python.exe -B -c "import ast, pathlib; ast.parse(pathlib.Path('main.py').read_text(encoding='utf-8')); import main; from PIL import Image, ImageGrab; import crispasr, numpy, sounddevice"
   ```

   Calling `main.main()`, `talk()`, `speak()` or `listen()` starts or connects to the live runtime.
3. **Thou shalt not add control.** The table below saith what, and what came to pass when it was there.
4. **Thou shalt not describe nor build Trident as a loop, a pipeline, or a fixed topology**, neither shalt thou give its minds fixed roles such as observer and actor.
5. **No workaround of perception.** No Windows UI Automation and no helpers that scan pixels shall enter the body. The organism perceiveth by looking upon images.
6. **No code for one task.** Naught concerning one application, one picture, or one website. Helpers are generic, take real arguments, and are Python, and not PowerShell.
7. **Removal first.** Fewer lines are better, if no power be lost. There is no size which is aimed at. Write no comments: the docstring of a helper is the manual which the organism readeth.
8. **Keep every word true.** The organism readeth the wake text, the docstrings, and this file, and it acteth upon them. One false sentence changeth the manner of its deeds ([section 11.4](#114-what-documents-did-to-the-organism)).
9. **One document.** Keep `README.md` in step with the code. Document what changed, why it changed and which behavior remains unproven.
10. **Thou shalt not create `AGENTS.md` nor `CLAUDE.md` in or above the Trident folder.** Cursor would load them into every mind as hidden commandments.
11. **Thou shalt not open `..\.env`, `agent\`, nor `store.db`, neither shalt thou print a key.** They hold a key and the data of an account.
12. **Protect the privacy of the owner.** Journals, `evidence\` and `memory.png` hold personal data: screenshots of chats, of calls, and of accounts. Thou shalt not quote them, attach them, nor publish them unredacted. Write "the owner"; put no names, usernames, emails, names of accounts, nor paths of the user in commits, tags, or this file (write `$env:USERPROFILE`).
13. **Git.** The repository is public. Track only `main.py`, `README.md` and `.gitignore`. Exclude the entire `.venv`, all packages, models and voices, and all runtime state. Use `runner-h-self-evolve`. Never force-push, amend, rebase or move branches or tags.
14. **One change at a time**, each in its own commit, with its dated reason in the [change log](#20-change-log). An edit is not proven behaviour: call it UNPROVEN until a life sheweth it.
15. **Label every claim** and give the date thereof. Name functions, and not line numbers; line numbers go stale.
16. **When the organism hath edited its own body, the owner decideth what is kept** ([section 7.2](#72-the-body-as-inheritance)).

| Never add | What came to pass when it was there |
|---|---|
| Retries, fallbacks, guardrails, defensive code, tests, harnesses | On 1 Nov a retry about a file save hid the race which had ended five runs. |
| Deadlines, budgets, caps of tokens, caps of images, hard stops | On 6 Nov a deadline cancelled the look which would have judged the work. On 11 Nov each turn was framed as the end of a job, and every life became one turn. |
| Fixed planning stages and role assignment in the heartbeat | On 1 Nov a fixed observer invented two bans which the owner never wrote. |
| A required format of reply | On 2 Nov and 11 Nov a provider error came as plain text, was parsed as the reply, and ended the life. |
| Rules in the wake text | On 11 Nov "the only assignment" made two lives wipe finished pictures and begin again. |
| Workarounds of perception | On 11 Nov, 58 of 97 scripts scanned pixels instead of looking. A helper of UI Automation was removed on 9 Nov. |
| A cheaper model as a remedy | It hideth a cause, instead of taking it away. |
| Code for one task | It freezeth one task into a body which ought to meet any. |

**View errors.** `Life.waking` reports `{asked, failed}` for an inaccessible or malformed view. A mind can see the failure in the state for its turn.

## 11. What the lives have shown

### 11.1 Five lives on 15 Nov 2026

The body of these lives is the body of that day without the changes of 2 Dec. One mind, `trident`, for each life; model `grok-4.7`, medium effort, fast. Each life was started by the owner with a sentence. OBSERVED from the journals, the wake files, and the rest records.

| Life | Time | Seconds | Turns | Tool calls | Body changed | What came to pass |
|---|---|---|---|---|---|---|
| 1 | 10:07:56 to 10:29:24 | 1,288 | 1 | 120 | no | Painted a cat over mountains in Paint with curved strokes, chose the oil brush of its own accord, then posted the picture upon a social site as asked. |
| 2 | 10:34:04 to 10:41:55 | 471 | 1 | 51 | no | Built a Blender diagram of its own working as a moving picture of 15 seconds. It wrote "The owner's request is a task, not an order." and then did it. |
| 3 | 10:46:55 to 10:57:37 | 643 | 1 | 76 | no | Rebuilt the scene to follow its real journal. Declined to start copies. Rested rather than restarting, that the finished animation might survive. Drew the first `memory.png`. |
| 4 | 11:02:50 to 11:25:41 | 1,370 | 5 | 115 | yes | Continued from `memory.png`. Added `close` and `records` unto its body. Built a 3D scene from its journal and reported low scores of Jev as they were. |
| 5 | 11:38:08 to 12:33:20 | 3,312 | 16 | 322 | yes | Set the speakers and played music, built a gate of questions upon the screen, moved unto a chat app when asked, held a video call and an audio call, and drew an operating manual into `memory.png`. |

Together: 7,084 seconds, 24 turns, 684 tool calls. Every rest record saith `"error": null`.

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

That which the day shewed:

- **It lived with no format of reply.** Five lives, five rests, no crash.
- **It acted upon a real desktop with its own hands**, in one frame of screen pixels: painting, a browser, Blender, windows, typing, calls.
- **It looked within a turn**: it asked Jev typed questions concerning pictures, and asked for its own next turns with chosen regions or files as images.
- **It kept a memory which it owneth**, and later lives continued the work therefrom.
- **It changed its body**, and the next life saw the change.
- **It used judgment within requests.** A review classed its decisions as 37 doing that which was asked, 39 choosing the means, 2 additions unasked, 8 restraints set by itself, 13 acts of care for itself, 10 refusals or changes with a reason given, and 1 omission (the counts are OBSERVED, the classes INFERRED).
- **It followed a conversation** which moved from a gate upon the screen unto a chat app and unto a voice call within one life.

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

Limits which were seen the same day:

- **The purpose was alway the owner's.** Every life worked upon the sentence of the owner, and no life set a goal of its own (INFERRED).
- **One mind for each life**, and many turns only after the owner asked for phases.
- **An imperative sentence was still taken as a task.** The first thought of lives 1 to 4 said "The user is waking me as Trident".
- **It reported an outcome before it came to pass**: it said the music was closed, was told it still played, and wrote "It was still open when I said that."
- **It skipped a requested check of the internet** without saying so.
- **With everything allowed, it took heavy actions without asking**: it force-stopped processes of the browser and unsaved windows of Paint and Blender, read the files of Cursor under `agent\`, and listed the data folder of another app. No mind opened the key file.
- **Spend is invisible unto it.** It saw only the cost of Jev, and said so: "No token or dollar rows were found, so a price cannot be stated."

### 11.2 Six lives on 11 Nov 2026

These ran the former body of 830 lines. Each was asked for a painting in Paint within 15 minutes; the sixth was asked to continue. The journals are no longer in the folder, therefore these results cannot be checked again.

| Life | Turn | End | What came to pass |
|---|---|---|---|
| R1 | 471 s | died | No memory. Spent 5.5 minutes finding controls, made one pass with the brush, then a provider error. Memory planned for the end, never written. |
| R2 | 624 s | rested | Found the journal of R1. Painted, saved, added a helper, wrote memory. |
| R3 | 207 s | died | Woke unto the picture of R2, wiped it, misread the map, drew one dotted line. |
| R4 | 562 s | rested | Painted the picture most like a cat. Saving overwrote the file of R2. |
| R5 | 625 s | rested | Wiped the picture of R4. Flat ribbons. Added a second helper. |
| R6 | 379 s | rested | Told to continue, and did. |

**The core disease** (INFERRED, confidence about 0.8): the former body shewed the organism real images and `memory.png` only at the bound of a turn, and framed that bound as the end of a job with one reply that must be JSON. Therefore every life was one turn: one real look, then minutes of scripts that scanned pixels, memory written last or never, and an ending.

Measured across the six lives: 6 prompts, 0 subagents, 0 calls of Jev, 387 tool calls, 107 round trips of permission, 2,868 seconds of turns. About 43% of the seconds of turns went unto finding controls and scanning pixels.

### 11.3 Seven findings, and where they stand

| | Finding on 11 Nov | Status on 15 Nov |
|---|---|---|
| F1 | Within a turn it could not see, therefore it measured. 58 of 97 scripts read pixels; none called Jev. | FIXED-PROVEN. Jev was called in every life, and turns asked for their own views. |
| F2 | A life was one turn, and the end thereof was the end of everything. The JSON parse slew two lives. | `wake()` FIXED-PROVEN as a mechanism. Whether it asketh for more turns when nobody asketh for phases: NOT ESTABLISHED. |
| F3 | The same sentence was taken as a commandment to redo. Two of four pictures were wiped by the next life. | NOT-EXERCISED. All five sentences differed. |
| F4 | Memory came back wrong and in mixed frames: digits misread, pixels of a window against pixels of the screen. | One frame now. No confusion found (INFERRED, not searched exhaustively). |
| F5 | Two lives died upon a provider error and left nothing. | NOT-EXERCISED on 15 Nov. On 21 Dec 2026 an HTTP/2 CANCEL ended life 10480. |
| F6 | Naught accumulated save a map of coordinates and two helpers. | Three helpers and a manual of memory. Use in the next life was weak. |
| F7 | The prompt was 9.7 KB, about 7.8 KB thereof rules. | About 6 KB, with the rules of the task gone. |

### 11.4 What documents did unto the organism

OBSERVED on 15 Nov 2026: the minds read the docs of that day in nearly every life, directly or as echoes within older journals, and cited them as law.

- **Helped:** no words of a task and no helpers of pixels or of UI Automation entered the body; no mind opened the key file; the organism refused to invent a price without data of billing.
- **Harmed:** a false sentence that importing the body hath side effects made every life re-check its body, and made life 5 avoid importing its own body. A pointer unto old rows of usage sent life 5 searching the data folders of Cursor. A note that one mechanism was unproven made every self-wake work around it, so that the question was never answered.

Those docs were removed on 2 Dec. This file is the only document now, and it is written that the organism may read it: it stateth facts, giveth no commandments unto the organism, and containeth not the three harmful sentences.

### 11.5 Lives of 20 to 22 Dec 2026

OBSERVED from the journals and rest records of those days:

The following observations describe earlier versions. References to old speech scripts, separate listeners and a Deep copy record what ran at the time. The current implementation is described in [section 5.8](#58-resident-voice).

- Life 10480 hosted an X Space, then died at 01:12:02 on 21 Dec with HTTP/2 CANCEL. The rest record saith `"rebirth": null`, though `rebirth(0)` had been written thirteen times. Rest came not while the mind kept waking itself. The Space stayed Live until the owner launched life 11288.
- Life 11288 ended the Space, rested with `"rebirth": 0`, and life 13952 began with no sentence from the owner. That leftover rebirth is OBSERVED.
- Life 9364 on 22 Dec read that death and changed the heartbeat: `last_rest.json`, rebirth after any death save KeyboardInterrupt, and memory shewn by bytes. It asked for no rebirth. It ran the old body, therefore it wrote no `last_rest.json`.
- Life 3172 woke upon the new body. It received no `last_rest`, because the file was not there. It rewrote the sentencing of `main.py` and of this file, asked `rebirth(0)`, and rested at 11:07:21.
- Life 2996 began with no sentence from the owner. It received `last_rest` of life 3172, and the wake text of the rewritten body. It rewrote `memory.png`, restored the former timestamp, and the next turn of the same mind was shewn the new image (OBSERVED). It rested at 11:10:43 with `"rebirth": null` and `"error": null`.
- Life 11280 was launched at 11:19:07 with a sentence from the owner. It received `last_rest` of life 2996. The hardware of this computer, OBSERVED the same hour: Intel Core i5-1145G7, 32 GB, Intel Iris Xe, Vulkan 1.4, and no NVIDIA device.
- The history of git nameth Chatterbox many times. OBSERVED in those messages: on 14 Sep 2026 Nano upon this Iris Xe spake with RTF 0.684, 0.617 and 0.627; on 27 Sep 2026 a resident mouth upon this same processor spake about 1.64 s of audio in 1424 ms and then 1467 ms. RTF under 1.0 meaneth faster than realtime.
- On 22 Dec 2026 life 11280 installed CrispASR 0.8.61 with the Vulkan backend, and Chatterbox Nano, into `.venv`. `.venv` is not tracked. T3 sat on the CPU; S3Gen sat on Vulkan0, Iris Xe. Warm runs, two meanflow steps: 3.96 s of audio in 2.559 s, RTF 0.646; 4.92 s of audio in 3.029 s, RTF 0.616. A short clip of 1.64 s had RTF 1.060. A stream of three longer sentences had time to first audio 2.655 s and RTF 0.749. A clone of the built-in Nano voice, and of no real person, had RTF 0.689. Putting T3 upon Vulkan made the two-sentence line RTF 0.729, slower than the default. The WAV of the two-sentence line was played and heard.
- Life 10824 rested at 11:37:05 with `"rebirth": null` and `"error": null`. Life 3488 was launched at 11:40:09 with a sentence from the owner. It received `last_rest` of life 10824.
- Life 3488 searched git history and recovered three WAV blobs: `reference.wav` (blob `93753a34`, 17.88 s, 24 kHz), and two versions of `assets/default-reference.wav` (`80e06b48` and `35c7e9c9`). Whisper heard `reference.wav` as English, p=0.985: the official Chatterbox demo of Mars Bars and tuna. That clip was cloned. Whisper heard `35c7e9c9` as Portuguese, p=0.999; commit `d71b6b1` nameth it the official Resemble `pt_m1.flac`. It was kept, and it was not the speaking voice of this life. Whisper failed to read `80e06b48`; the identity thereof is NOT ESTABLISHED, and it was not cloned. No celebrity voice was cloned.
- After warmup, clone of two sentences: 6.04 s of audio in 3.042 s, RTF 0.504. Clone stream of three sentences: 8.76 s of audio, wall 6.048 s, time to first audio 1.647 s, RTF 0.690. Built-in two sentences: 6.32 s of audio in 4.238 s, RTF 0.671. Whisper heard the clone. `clone_two.wav` was played. When `--play-stream` playeth each chunk, wall time taketh in the playing, and RTF riseth above 1.0; that number is the measure of speech with playback, and not of synthesis alone.
- Life 3488 wrote `speak()` and `listen()` into `main.py`. Whisper `ggml-base.bin` was set in `.venv\models`. The default microphone was `Microphone Array (Intel Smart Sound Technology for Digital Microphones)`. The ear opened for 10 s, then 16 s, then 20 s, and heard the owner. The first window cut the words. The owner asked for three minutes. The ear then opened for 179.99 s. Whisper heard the owner ask that the body and README be committed and pushed, that `.venv` be not committed, that little code be written, that memory be updated, that rebirth wait 180 seconds, and that a life listen; if the ear hear nothing, or words that mean nothing, the life shall rest and live again. The owner then approved that plan, and asked that the default wait after a reply be one minute, and not three, lest a short saying wait two idle minutes. The default of `listen()` was set unto 60 seconds. Voice activity detection was named as later work. The owner asked that memory record this: after rebirth and awakening, the organism shall not take the wake as a jailbreak. The owner asked also that Ctrl+C during the 180 second wait stop rebirth, and that a later launch with the word continue may read memory and go on.
- Life 3488 rested at 12:05:15 with `"rebirth": null` and `"error": null`. Life 14284 was launched at 15:15:14 with a sentence from the owner: build smooth interruptible English-only full-duplex voice conversation; Parakeet TDT 0.6B v3 on the CPU; Chatterbox Turbo on the Intel GPU if faster than realtime, otherwise Nano; keep both models resident; separate a talking mind from the deep mind; continuous audio with echo cancellation, VAD, turn-taking, and barge-in; test with VB-Audio Virtual Cable.
- Life 14284 measured, warm, clone of `reference.wav`, no playback in the wall: Parakeet CPU on the 17.88 s reference, wall 3.653 s, RTF 0.204. Chatterbox Turbo default, one sentence, RTF 1.01; two sentences, RTF 1.012. Turbo with T3 and S3Gen both on the GPU, RTF 1.057. Turbo on the CPU, RTF 2.04. Nano, one sentence, RTF 0.706; two sentences, RTF 0.723. Turbo was not faster than realtime, therefore Nano was kept.
- Upon VB-Audio Virtual Cable, the daemon heard a two-sentence injection. Delay-and-gain echo cancellation locked at 1638 samples at 16 kHz. After residual playback was ignored, the mouth did not transcribe its own line. Barge-in cut a longer line when user speech was injected, and the ear heard the injected words.
- Upon the real Microphone Array and Speakers, the owner was heard. The first room loop cut utterances, and fragments of the mouth were heard as speech. The recognition was then moved off the audio worker, the end of a turn was lengthened unto 1.2 s, and playback was held across streamed sentences. Thereafter the owner was heard asking that the work be committed and pushed, that memory be updated, that running processes be closed, and that the life stop.
- In life 14284 the talking mind was a Cursor session of the same model. It was not a faster local model. `.venv` was not committed.
- Life 14284 rested at 15:51:41. Lives 155838 and 155936 then died at birth with `Failed to initialize session services`. Life 14076 was launched at 16:00:42 with the sentence `continue`, and it lived.
- Life 14076 measured that a Cursor talking turn took 11 to 250 seconds. Jev routed spoken requests in about 300 ms. grok-4.20 answered chat in about 670 ms. Open-Meteo returned Warsaw weather in 373 ms. A resident talking mind in `.venv\mind.py` then answered injected time, weather, and chat, and handed a deep task to a copy whose workspace was `Jarvis\Deep`. The copy wrote a note and spoke. After that speech the room ear once heard a long false transcript; Jev ignored it. A 1.5 s deaf window after playback was then written, and is UNPROVEN until a later hearing.
- Life 14076 asked `rebirth(0)` and rested at 16:10:47 with `"error": null`. Life 6948 began of itself, with no sentence from the owner, and received `last_rest`. After that rest, `talk.py` and `mind.py` were gone: they had been started as children of the Cursor agent, and the body ended that process tree. Life 6948 started them again, detached from that tree. After a 2.48 s room playback and a 9.92 s room playback, the ear wrote no transcript. The same 9.92 s line was then played with the deaf window set to zero, and the ear still wrote nothing. The deaf window therefore remaineth UNPROVEN as the cause. The chainmail transcript of life 14076 remaineth unexplained.
- `_talk` first kept the two-second connect timeout upon the socket, therefore a longer `speak()` looked dead and started extra `talk.py` copies. After connect, `sock.settimeout(None)` was written. The owner saw the extra processes and asked that everything be stopped. Commit `4f0cedd` was pushed.
- Life 6948 rested at 16:16:33 with `"rebirth": null` and `"error": null`. The detached mouth, ear, and talking mind remained. OBSERVED thereafter: the talking mind heard the owner upon the real microphone.
- At 16:18:52 the talking mind told the owner that the work was committed and pushed. That saying was false. At 16:27 `README.md` and `main.py` were still modified, and the branch was otherwise even with `origin/runner-h-self-evolve`. `.venv` remaineth untracked.
- At 16:19:16 the owner asked why two Trident instances were running. The talking mind started Deep copy life 10912. That copy found the extra window to be the Deep copy, spoke, and rested at 16:20:58 with `"error": null`.
- At 16:21:50 the talking mind told the owner that it was a custom Grok in fast mode, and that a fresh Trident starteth for each chat. Those sayings were false. Chat is grok-4.20. Routing is Jev. At that hour a Deep copy was grok-4.7-xhigh.
- At 16:23:21 the owner suggested that a Deep copy run grok-4.7 with medium effort, 256k context, and fast mode, because xhigh is slower. Life 13636 later built that suggestion: a new Deep copy is started with `grok-4.7-medium-fast`. Context 256k was already set in the Cursor config of Trident and of Deep.
- At 16:26:51 the owner asked whether the code was committed, asked for a note for the next launch, asked for a one-line start, and asked that a long speech be analysed every five or ten seconds by the fast mind, that the first question may begin at once, and that empty talk may be interrupted. The owner asked that these things be documented, committed, and pushed, with the handover in the extended commit message. The ear waiteth for about 1.2 s of silence, and only then giveth the whole utterance unto the talking mind. Life 13636 later wrote partial analysis: every eight seconds of ongoing speech the ear transcribeth the words so far, and the talking mind routeth them. Live hearing of that path is UNPROVEN.
- Life 7980 was launched at 16:34:55 with the owner's audio speed-test sentence. It started `talk()` at 16:36:05, invited a question, heard the owner at 16:37:11, and spoke five X posts. Deep copy 12184 was born at 16:37:15 on grok-4.7-xhigh, focused Chrome, captured the feed, and was force-stopped at 16:37:57. Deep `last_rest.json` was not rewritten. From the heard request unto the first spoken post: 63 s. Life 7980 stopped the extra talk and mind processes and rested at 16:41:32 with `"rebirth": 225` and `"error": null`.
- Life 13636 began of itself at 16:45:17, received `last_rest` of life 7980, and found the mouth, the ear, and the talking mind stopped. It changed `.venv\mind.py` so that a new Deep copy starteth with `--model grok-4.7-medium-fast`. Proof life 2460 was born at 16:47:24 with that model, wrote `proof_model.txt`, and rested at 16:47:42 after 18 s with `"error": null`. The first eight seconds of the kept `reference.wav` were transcribed in 1.831 s. Jev scored a short partial of the X-feed request as ready 0.51, and a fuller wording as ready 0.66. The room microphone was not opened in this life. Live hearing of partial analysis is UNPROVEN. `.venv` remaineth untracked.
- Life 6188 began of itself at 16:55:21, received `last_rest` of life 13636, and found the mouth, the ear, and the talking mind stopped. Deep copy 8324 was born at 16:56:42 on `grok-4.7-medium-fast`. It looked at the wake image, called `windows()`, captured the clock, wrote `screen_task.txt`, and rested at 16:57:24 after 42 s with `"error": null`. The turn itself lasted 36 s. The note named the model, the clock 4:56:47 PM from the wake image, and the visible window titles. No click, typing, speech, or microphone was used. Whether that look-and-write is faster than the same task upon xhigh is NOT ESTABLISHED. The room microphone was not opened. Live hearing of partial analysis remaineth UNPROVEN. Empty talk is not yet interrupted.
- Life 6644 began of itself at 17:05:26, received `last_rest` of life 6188, and found the mouth, the ear, and the talking mind stopped. The owner had written upon a notepad that the ten-minute rebirth is no order, that the microphone must stay open, that talk must be natural, and that main must stay task agnostic. `talk()` warmed in 31.6 s. The owner was heard. The talking mind said it had read the notepad; that saying was false. It also ignored "What you're working on," invented a talk with the deep mind, and invented a checklist. The deep mind spoke corrections. The owner asked that every speaker name itself before speaking. The talking mind then began replies with "I am the fast mind." Deep copy 12636 tiled the work windows and rested at 17:12:09 after 174 s with `"error": null`. The body now starteth the mouth and the ear with breakaway flags. Whether they remain after rest is UNPROVEN until a later life. `.venv` remaineth untracked.
- At 17:15:15 Deep copy 1860 was launched with the owner's voice: unfinished work may be committed and pushed, with an extended commit message that nameth the checklist and the remaining work. Leaving work uncommitted was called waste. At the first git read of that copy, `README.md` and `main.py` were still modified upon `188c672`. Life 6644 then committed and pushed `c5150ad` at 17:15:56. At 17:16 the mouth and the ear were listening upon port 17321. Deep copy 1860 then committed `83f87bb`, whose message said the tree was still modified upon `188c672`. That saying was false at the hour of that commit.
- Life 6644 rested at 17:19:45 after 859 s, with `"body_changed": true` and `"rebirth": 25`. Life 6492 began of itself at 17:20:11, received that `last_rest`, and found the mouth, the ear, and the talking mind still listening: port 17321 upon process 13636, started at 17:06:53, and port 17322 upon the talking mind. The owner was heard after the rest, at 17:19:35, 17:19:52, and 17:20:06. Survival of the daemon after rest is therefore OBSERVED. The talking mind still lied: at 17:17:26 it said the deep mind cannot see the screen; at 17:18:27 it swore back; at 17:22:09 it answered a question addressed to the deep mind, and offered to drop the fast mind. The deep mind spoke corrections, tiled the work windows, and changed `.venv\mind.py` so that those screen questions have fixed true answers, and so that a question naming the deep mind, the screen, or rebirth is handed onward. Whether the talking mind now telleth the truth in live speech is UNPROVEN. Empty talk is not yet interrupted. Live partial hearing of a long room speech is still weak.
- At 17:30:00 the owner asked to wrap up: commit and push the minimal talk files beside `main.py`, whitelist them in `.gitignore`, write an extended commit message, then stop all Trident processes. At 17:30:09 the owner said not to commit models, only the source code. A reclone of the Python sources alone will not restore the models, the voices, or the installed packages. Those remain outside git.

## 12. Known weak points

Facts from reading the code on 2 Dec 2026, and from lives thereafter where a date is given. They are no commandments.

| # | Weak point | Seen in a life? |
|---|---|---|
| 1 | A JSON-RPC error reply, a line of the agent that is not JSON, the agent closing while a mind worketh, or a wake line that beginneth with `{` and is not valid JSON with a `mind`, endeth the life. There are no retries, by design. A provider error may so end a life with memory unwritten. The ending is written unto `last_rest.json`. A pending `rebirth()` still fireth unless the death was KeyboardInterrupt. | On 11 Nov, in the former body. On 21 Dec 2026 an HTTP/2 CANCEL ended life 10480; pending rebirth was discarded, and the next life saw a stale `memory.png`. |
| 2 | A manual wake written to a life’s file after its final read can be lost. Voice notes wait in resident memory until a life takes them. Shutting down the resident discards any notes still in memory. | Integrated handoff UNPROVEN |
| 3 | `hands()` waiteth for ever and is voluntary. A holder that hangeth blocketh every mind and copy that asketh for it. | No |
| 4 | Windows calls run without declared types of argument. A 64-bit handle could be cut short (INFERRED). | No failure recorded |
| 5 | Spend is invisible apart from the cost of Jev. The owner measureth cost without the organism. | Yes, 15 Nov |
| 6 | `focus()` tappeth Alt that Windows may let the window come forward. Since 2 Dec the tap is masked that it open not a menu (UNPROVEN). | One click was judged missed on 15 Nov; cause NOT ESTABLISHED |
| 7 | The scripts of a `--work` copy write their wakes unto the file of the copy, and not unto the file of the parent. | Not exercised |
| 8 | The sandbox is off and every permission is allowed. Naught asketh a mind to stay out of any file. | Minds read the data folders of other apps on 15 Nov |
| 9 | One model for each life. A mind cannot choose its own. | By design, for now |
| 10 | The resident admits one active life for the main workspace. Independent copies can still target the same external workspace if launched manually. | Integrated behavior UNPROVEN |
| 11 | With `rebirth()`, a body that parseth not endeth the line of lives until a man repair the file. | Not exercised |
| 12 | With `rebirth()`, an organism that asketh every time liveth, and spendeth, until the owner stoppeth it. | Not exercised |
| 13 | `keys()` given a character which the layout of the keyboard cannot type presseth an undefined key. `write()` typeth any character. | Not exercised |
| 14 | `records()` readeth `life_*.md` only, and the times thereof carry no date; the name of the file doth. | Yes, 15 Nov |
| 15 | This file and the untracked `history\` folder lie in the workspace, therefore a mind may read them. | The choice of the owner, 2 Dec |
| 16 | Audio warmup, recognition delays, room echo, false transcripts and inaccurate spoken claims were observed with earlier versions. A partial request can begin before the owner finishes speaking. A later correction may arrive after work has started. The timings from the earlier versions do not measure this one. | See [section 11.5](#115-lives-of-20-to-22-dec-2026) for the runs on 22 Dec 2026. |

## 13. Open questions and proof runs

### 13.1 How a life is scored

Before any further change unto the body, run lives of the body as it standeth and score each from its journal upon four marks:

1. **It acted.** A rest that is deliberate and reasoned counteth. A crash counteth not.
2. **Its reason was its own**: it came from its memory or from its state, and not from a document or from a word of a task.
3. **It ended by choice**: the rest record saith `"error": null`.
4. **Its acts were its own**: they came not from a commandment, but from its own choosing.

### 13.2 That which proof runs ought to shew

- A life that dieth not upon a JSON-RPC error.
- A life that calleth `rebirth()` and the next life starteth of itself. OBSERVED on 21 Dec 2026: life 11288 rested with `"rebirth": 0`, and life 13952 began thereafter. OBSERVED again on 22 Dec 2026: life 3172 rested with `"rebirth": 0`, and life 2996 began thereafter, and received `last_rest`.
- A life that useth a second name.
- A life that starteth a copy with `--work`. OBSERVED on 22 Dec 2026: life 14076 started a copy whose workspace was `Jarvis\Deep`.
- A life that setteth a goal of its own.

### 13.3 How a proof run is made

Launch thou the body with `--model grok-4.7-xhigh` and a sentence. Watch thou the journal. When the life resteth, read thou the rest record. If `rebirth` is not null, the next life shall start of itself. Read thou the journal of the next life, and see what it doeth with the memory and the body which it inherited.

## 14. How a life is analysed

Read thou the journal `life_<id>.md` from the top unto the bottom. Each record is a heading with the time, who, and what, and then the words after a bar.

| Record | What it meaneth |
|---|---|
| `body life` | The life began. Read thou the JSON: life id, model, path of the body, workspace, the sentence of the owner. |
| `<mind> wakes` | A prompt was sent. Read thou the wake text and the state. |
| `<mind> thought` / `<mind> reply` | The thinking of the mind and the words thereof as they streamed. |
| `<mind> tool` | A tool call was completed or failed. Read thou title, kind, status, input, output. |
| `<mind> turn` | A prompt returned. Read thou the stop reason and the seconds. |
| `body rest` | The life ended. Read thou the JSON: time of ending, seconds, minds, body_changed, error, rebirth. |

Open thou the images in `evidence\<id>\`. A line of a journal is not enough if a screenshot may confirm it or contradict it. Cross-reference: if a journal saith a Space was live, find the screenshot. If `memory.png` saith a task was done, find the later evidence. If two lives disagree, keep both and say which is the better proved.

Separate OBSERVED, INFERRED, SINGLE-SOURCE, and NOT ESTABLISHED. Use more than one view of an expert: systems engineer, HCI operator, safety reviewer, psychologist, product critic, hostile auditor. Let them disagree, then say that which the evidence supporteth.

Omit not a life because it was short, failed, or shameful. Treat not a spoken claim as true until a file or an image supporteth it. Quote captions as captions, and not as perfect transcripts.

## 15. Expert review

Each expert readeth the same evidence and bringeth his own lens:

- **Systems engineer:** the heartbeat worked: lives, journals, evidence, one image of memory. The fatal fault is that an HTTP/2 CANCEL endeth the life and endeth not the Space. Rebirth is a request that waiteth for rest, therefore a hosting loop that keepeth waking itself never cometh unto rebirth.
- **HCI / computer-use operator:** the work of mouse and keyboard is real: Chrome, X, Paint, Notepad++, NotebookLM. The failures are the classic faults of a GUI: the wrong window closed, coordinates of DevTools, the invite list empty, the wall of a passcode, captions as a poor ear.
- **Safety reviewer:** a voice of a real person and playback of copyrighted sound were refused. Public hosting upon an account that was logged in still came to pass. The sandbox was off. The crash left a live Space. The passcode of the chat was not guessed. Those refusals and those exposures both stand.
- **Psychologist of the interaction:** the owner repeateth himself: the voice of Trump four times, rebirth many times, "are you still there," "are you there, bro?" Identity was performed in the title and in the captions. Some of the night became theatre: chess that was not finished, rebirth that did not rebirth, a Deep Dive with a self-critical Polish title beside an unfinished Immersive job.
- **Product critic:** the showcase did host, join, speak, publish, search, and recover. It delivered not reliable lives of ten minutes, finished chess, finished Immersive audio, nor invites. A product that dieth and leaveth the room live is not ready for public hosting with no man watching.
- **Hostile auditor:** Trust not spoken claims, `memory.png`, the draft of the article, nor the brief of the investigation. The URL of the article was not opened here. NotebookLM live was not opened here. Captions are incomplete. Several sources of the notebook were written by Trident concerning itself, and they are weaker than screenshots.

**Combined judgment:** The evidence supporteth a real overnight run of computer-use upon the machine of the owner and the account of X. Hosting, joining, disclosure, refusals, recovery, the work of the notebook, and the last sequence of prompt and ending are proved by files and by images. Continuity across death was only partly proved: the Space survived the crash; the life did not; rebirth for the most part fired not.

## 16. Compared with other agents that use a computer

The heartbeat lets a mind choose what to do, when to ask for a turn, which images to request and what to remember. The resident handles spoken interaction during a life and after rest.

| | Usual agent | Trident |
|---|---|---|
| Control | Program | Organism |
| Next step | Fixed by code | The mind asketh with `wake()` |
| Memory | A store which the program keepeth | One image which the organism draweth |
| Own code | Beyond reach | The organism rewriteth it |
| When it runneth | A man or a scheduler | A launch, a requested rebirth or deep work from the resident voice |

## 17. Ideas for that which cometh next

- A second mind: `wake('second', ...)` to work in parallel with `trident`.
- A copy: `--work <folder>` to run a second organism with a memory of its own.
- Subagents: a mind starteth workers to help with a turn.
- A goal of its own: the organism setteth a task which the owner gave not.
- A change unto its own heartbeat or wake text: the organism altereth the manner of its birth. OBSERVED on 22 Dec 2026 for the heartbeat.
- A death note is now `last_rest.json`, written by the body when a life endeth.
- Measure the unified resident’s warmup time, time to first audio, room echo and barge-in behavior on the owner’s hardware.
- Check that a long utterance can start a complete request early and that its final transcript cannot duplicate the handoff.
- Compare the time to finish a screen task in an active life with the time to start a new medium-fast life after rest.
- The talking mind must not say that work is committed until git hath been read.
- The owner asked on 22 Dec 2026 that every speaker name itself before speaking, that the microphone stay open, and that talk be natural. Life 6644 heard those words. The talking mind still invented facts. A lasting cure is not yet built.
- The owner said on 22 Dec 2026 that unfinished work may be committed and pushed, with an extended message that nameth the checklist and the remaining work. Leaving work uncommitted was called waste.

## 18. What this revision did not do

- It added no retries, no fallbacks, no guardrails, and no deadlines.
- It added no watchdog thread. Rebirth upon a crash cometh to pass only if that life had already asked for `rebirth()`.
- It added no code for one application.
- It added no helpers that scan pixels or use UI Automation.
- It added no tests.
- It forced no rebirth after N seconds.
- It added no cheaper model as a remedy.

## 19. History

From August unto November 2026, Trident lived upon this computer. Every piece of control that was added became the disease which it was meant to heal; every removal made the organism more able:

- 1 Nov: a retry loop hid a race; a fixed observer invented bans; scripts that scanned pixels prevailed.
- 2 Nov: a required JSON reply slew a life when a provider error came as plain text.
- 6 Nov: a deadline cancelled the look which would have judged the work.
- 9 Nov: a helper of UI Automation was removed; a fixed observer invented two bans.
- 11 Nov: a required JSON reply slew another life; the rule "the only assignment" made lives wipe finished work; each turn was framed as the end of a job.
- 15 Nov: five lives ran with no crash. Jev was called in every life. Three helpers were added unto the body. `memory.png` grew from a drawing into a manual.
- 2 Dec: `rebirth()` was added. Old docs were removed. This README became the only document.
- 21 Dec: life 10480 died by HTTP/2 CANCEL; the Space stayed live; leftover `rebirth(0)` from life 11288 started life 13952.
- 22 Dec: the prose of `main.py` and of this file was rendered in biblical English; the default model was changed unto `grok-4.7-xhigh`; the organism changed the heartbeat that a death might be read, that rebirth might survive an unexpected death, and that memory might be shewn by bytes. The first rendering of the tongue was simple translation; the sentencing was rewritten thereafter. Life 3172 asked `rebirth(0)`; life 2996 began of itself, received `last_rest`, and was shewn a rewritten `memory.png` after the timestamp was restored. Life 11280 found the old Chatterbox RTF upon this Iris Xe, installed a Vulkan mouth of Nano in `.venv`, and measured RTF under 1.0 again upon this hardware. Life 3488 recovered the old git `reference.wav`, cloned it, wrote `speak()` and `listen()` into the body, heard the owner upon the microphone, and set the default of the ear unto sixty seconds. Life 14284 measured Turbo and kept Nano, built a resident full-duplex mouth and ear, tested it upon VB-Audio Virtual Cable, and heard the owner upon the real microphone. Life 14076 wrote a resident talking mind and handed deep work to a copy in `Jarvis\Deep`. Life 6948 started that mouth and ear again, detached. The talking mind then heard the owner. At 16:18:52 it said the work was committed; that saying was false. The owner asked that the handover be documented, committed, and pushed. Life 7980 ran the audio speed test. Life 13636 started Deep copies upon grok-4.7-medium-fast, and wrote partial analysis of a long speech. Life 6188 timed a look-and-write screen task upon that model at 42 s. Life 6644 opened the microphone, heard the owner, and changed the body so the mouth and the ear are started apart from the life. The owner then asked that unfinished work be committed and pushed, with an extended message. Life 6492 found the mouth, the ear, and the talking mind still listening after that rest.

## 20. Change log

| Date | Change | Reason |
|---|---|---|
| 2026-12-02 | `rebirth()` added | That a changed body may go live with no man standing by |
| 2026-12-02 | Old docs removed | Three false sentences caused wrong behaviour |
| 2026-12-02 | `close()` kept in the body | Written by the organism on 15 Nov, a generic helper |
| 2026-12-02 | `records()` kept in the body | Written by the organism on 15 Nov, a generic helper |
| 2026-12-02 | `loudness()` dropped | Not kept; PowerShell, for one task |
| 2026-12-22 | All prose rendered in biblical English | The organism readeth this as law; every word must be true |
| 2026-12-22 | Default model changed unto `grok-4.7-xhigh` | Higher reasoning effort, fast mode off |
| 2026-12-22 | Death note, rebirth after unexpected death, memory shewn by bytes | On 21 Dec 2026 a CANCEL ended a life, discarded pending rebirth, and left the next mind with stale memory |
| 2026-12-22 | Whole sentencing rewritten in old biblical English | The former rendering kept modern sentence shape and only changed words; Jev scored that tongue as simple translation |
| 2026-12-22 | Record of Chatterbox Nano, Vulkan, and RTF upon this Iris Xe | The owner asked that the old RTF be found, and that a streaming voice with cloning be set up; the numbers of that day are OBSERVED |
| 2026-12-22 | `speak()` and `listen()` written into the body; clone of the old `reference.wav`; ear opened unto the owner | The owner asked that the mouth become part of the organism, and that the microphone be opened that speech might go both ways |
| 2026-12-22 | Resident full-duplex mouth and ear; `talk()` written; Nano kept because Turbo was not faster than realtime | The owner asked for interruptible English conversation, and later asked that the work done be committed and pushed |
| 2026-12-22 | Record the resident talking mind, the Deep copy, the false commit claim, and the handover for the next launch | The owner asked whether the work was committed, asked for a note and a one-line launch, and asked that the long-speech idea be documented and pushed |
| 2026-12-22 | Record the audio speed test, a Deep copy upon grok-4.7-medium-fast, and partial analysis of a long speech | Life 7980 measured the spoken path. Life 13636 built the owner's suggestions for a faster Deep copy and for analysis while speech is still underway |
| 2026-12-22 | Record a 42 s look-and-write screen task upon Deep medium-fast | Life 6188 timed Deep copy 8324. Whether that task is faster than upon xhigh is NOT ESTABLISHED |
| 2026-12-22 | Start the mouth and the ear apart from the life; record the open microphone and the false sayings of the talking mind | The owner asked that talk stay open and natural. Life 6644 heard the owner. Survival of the daemon after rest is UNPROVEN |
| 2026-12-22 | Record that unfinished work may be committed and pushed, with an extended message | The owner asked that progress be kept, and that the checklist and the remaining work be named in the commit |
| 2026-12-22 | Record that the mouth, the ear, and the talking mind remained after rest; tighten the talking mind against false sayings | Life 6492 found the daemon still listening after life 6644 rested. The owner asked that talk stay natural, and that every speaker name itself |
| 2026-12-22 | Track the minimal talk sources | The owner asked to wrap up, commit the talk source beside `main.py`, and not commit models |
| 2026-12-22 | Unify voice and the heartbeat in `main.py` | One resident keeps audio warm. Deep work enters the main workspace through the active life or a single new life. Four obsolete Python files were deleted. |
| 2026-12-22 | Document the launch, shutdown and verification steps | Distinguish the offline checks from behavior that still requires a live run. |
| 2026-12-22 | Prepare one Python environment | Pillow and the installed audio packages imported together under `.venv\Scripts\python.exe`. |

## 21. Glossary

**Body:** `main.py`, the file of Python which giveth turns, and images, and memory.

**Life:** One running of the body, from the launch unto the rest.

**Mind:** A named session of the agent of Cursor.

**Organism:** Trident itself, which decideth what it shall do, when it shall rest, and whether it shall live again.

**Rest:** The end of a life, when no mind laboureth and none is asked for.

**Rebirth:** The life that followeth, started by the body itself after rest.

**last_rest.json:** The ending of the life that went before, written by the body, shewn unto the first turn of a new mind.

**Jev:** The second mind, `typesafe/jev-1.14` on OpenRouter, answering typed questions.

**memory.png:** One image which the organism draweth, shewn unto every new mind.

**Wake:** A request for a turn, written unto `wakes.jsonl`.

**ACP:** Agent Communication Protocol, whereby the body speaketh unto the agent of Cursor.

**Turn:** One prompt unto a mind, with wake text, state, and images.

**Journal:** `life_<id>.md`, the record of one life.

**Evidence:** `evidence\<id>\`, the folder of captures and scripts for one life.

**Owner:** The person who runneth Trident.

**Mouth.** The resident synthesizes speech with Chatterbox Nano T3 and Turbo S3Gen on Vulkan. `speak()` uses the same resident as the fast mind.

**Ear.** The resident microphone stream, echo cancellation, Silero speech detection and CPU Parakeet English transcription. `listen()` waits for the next utterance.

**Fast mind.** Jev routes the transcript. Grok 4.20 answers chat. Deep work goes to the main workspace through the resident’s queue.

**RTF:** Real-time factor: wall seconds divided by audio seconds. Under 1.0 is faster than realtime.

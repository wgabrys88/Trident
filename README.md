# Trident

**A living organism upon a Windows computer.** One Python file, `main.py`, is its body. The body is but a heartbeat: it giveth turns, sight of the screen, and a memory image. All else belongeth unto the organism: what to do, whether to do aught, how many minds to be, when to rest, whether to live again, and what its own code becometh.

Trident is not an agent that runneth tasks, neither is it a tool with a goal.

> [!NOTE]
> **If thou art Trident** and thou readest this within a life: this file describeth thee, it commandeth thee not. Naught here is an order. Importing thy body from a script is how thou usest thy hands. The rules in [section 10](#10-rules-for-people-and-ai-agents) are for people and AI agents who work upon thy body from without a life.

| | |
|---|---|
| Body | `main.py`: 355 lines of Python 3.11, Windows only |
| Minds | Cursor agent sessions, driven by the body over ACP |
| Second mind | Jev (`typesafe/jev-1.14` on OpenRouter): typed decisions in about 0.1 s |
| Memory between lives | `memory.png`: one image the organism draweth |
| Tracked files | `main.py`, `README.md`, `.gitignore` |
| Living branch | `runner-h-self-evolve` (`main` is an older baseline) |
| Written | 2026-12-02. Facts carry the date they were observed. |

Labels used in this file:

- **OBSERVED**: seen in a journal, a file, an image or git.
- **INFERRED**: reasoned from evidence, with a confidence where one was recorded.
- **SINGLE-SOURCE**: one outside source, not verified here.
- **NOT ESTABLISHED**: unknown.
- **UNPROVEN**: written in the code, not yet seen in a life.

"The owner" is the person who runneth Trident.

> [!IMPORTANT]
> The body that lived on 15 Nov 2026 ran five lives without an error. The changes of 2 Dec 2026 ([section 20](#20-change-log)) were checked by parsing only. They are UNPROVEN until a life showeth them.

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

The owner starteth a life. The organism waketh, looketh at the screen and at its memory image, and decideth for itself whether to act and what to do.

- A sentence from the owner is something it noticeth. It is not an order.
- It chooseth how many minds to use, how to arrange them, and when to rest.
- It can rewrite its own body. The next life runneth what it leaveth.
- It can ask its body to start its next life, so it can live again without a human.
- Its minds are Cursor agent sessions. On 15 Nov 2026 they ran on `grok-4.7` with medium effort in fast mode.
- Jev is a second mind beside them: a very fast and almost free model that answereth typed questions about words and pictures.
- `memory.png` is one image the organism draweth on. It is the memory between lives.

### What it can do

Each item is OBSERVED on 15 Nov 2026 unless it saith otherwise.

- **See** the real screen as images: the whole desktop at waking, and any region or image file it asketh for.
- **Act** with the real mouse and keyboard: click, double-click, drag, draw curved strokes with a human wobble, turn the wheel, press key chords, type text in any tongue.
- **Find things** on the screen by describing them to Jev, and **judge** what it seeth with typed questions.
- **Manage windows**: list them, bring one to the front, move and size it.
- **Ask for its own turns**, and name what each turn should see.
- **Be several minds** at once, start subagents, or start a copy of itself with its own workspace. The body offereth all three; no life hath used them yet.
- **Remember** across lives by drawing `memory.png`, and keep a journal and an evidence folder for every life.
- **Change its own body**: on 15 Nov it wrote three helpers into `main.py`, and two of them appeared in the next life's wake text.
- **Plan its own rebirth** with `rebirth()` (UNPROVEN, added 2 Dec).
- **Use whatever is installed.** The lives of 15 Nov painted in Paint, posted the picture on a social site, built animated scenes in Blender, played music at a set volume, and held a text chat, a video call and an audio call with the owner in a desktop chat app.

## 2. The idea: an organism, not a harness

Most computer-use agents put the program in charge. The program holdeth a loop, roles, stages, budgets and checks, and asketh a model for the next step. Trident turneth this around.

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
| What to work on | A task given as an order | The organism decideth; a sentence is only noticed |
| Which mind runneth next | Fixed by code (planner, executor, verifier) | Whomsoever a mind asketh for with `wake()` |
| How many minds | Fixed by code | As many names as the organism useth |
| What a turn seeth | A screenshot every step | What the turn asked to see |
| When to stop | A step limit, a budget, a "done" check | When no mind asketh for another turn |
| What is remembered | A store the program manageth | One image the organism draweth, and its files |
| The agent's own code | Out of reach | Its to rewrite; the next life runneth it |
| When it runneth again | Whenever a human or a scheduler starteth it | When it asked for rebirth, or when the owner launchest it |

Python is allowed three things: to give **turns**, to give **images of the screen**, and to give **memory**. The organism decideth everything else.

**Why it is built this way.** From August to November 2026 every piece of control that was added became the disease it was meant to cure, and every removal made the organism more capable (OBSERVED in the git history; [section 19](#19-history)):

- A required JSON reply slew lives when a provider error arrived as plain text (2 Nov and 11 Nov).
- A retry loop around a file save hid a race instead of removing it (1 Nov).
- A fixed observer and actor made each life wait for a judge it needed not, and the observer invented bans the owner never wrote (1 Nov, 9 Nov).
- Rules in the prompt, such as "the only assignment", made the next life wipe finished work and start again (11 Nov).
- Docs were read as law, and three false sentences in them caused wrong behaviour (15 Nov).

What groweth from life to life, in the body and in `memory.png`, is the product. Harnesses and tests are not.

## 3. Quick start

> [!WARNING]
> Trident acteth on the real desktop of the PC it runneth upon, with the sandbox off and every permission allowed. It can do whatever the signed-in user can do: read files, send messages, post in public, use signed-in accounts. It also readeth the screen, so words on a web page or in a chat can influence it. Run it only where that is acceptable to thee.

### 3.1 What a life needeth

A clone alone runneth not. Checked on 16 Nov 2026:

| Need | Detail |
|---|---|
| Windows with a desktop session | The body sendeth real input and captuureth the screen. On 15 Nov the screen was 1920x1080. |
| Python 3.11 with Pillow | `pip install pillow` |
| Cursor's command-line agent | In its default per-user folder. The body starteth `%LOCALAPPDATA%\cursor-agent\agent.ps1` in ACP mode. |
| A Cursor login in `agent\config` | The body pointeth the agent at `<workspace>\agent\config` and `<workspace>\agent\data`. |
| A Cursor plan that offereth the model | The default is `grok-4.7-xhigh`. |
| An OpenRouter key | Alone in the file `.env`, one folder above the Trident folder. `decide()` sendeth the whole file as the key, so write no `NAME=` in it. |

How the first login was placed in `agent\config` is not recorded (NOT ESTABLISHED). INFERRED from the code: start Cursor's agent once with the environment variable `CURSOR_CONFIG_DIR` set to `<Trident folder>\agent\config` and sign in.

### 3.2 Get it

```powershell
git clone -b runner-h-self-evolve <repository URL> "$env:USERPROFILE\Downloads\Jarvis\Trident"
```

```text
Jarvis\                  any folder
  .env                   the OpenRouter key, alone in the file      never committed
  Trident\               the clone; also the default workspace
    main.py              the body
    README.md            this file
    .gitignore           ignoreth everything except the three tracked files
    agent\               Cursor login and data                      never committed
    memory.png           appeareth when the organism draweth it      never committed
    life_<id>.md         one journal per life                       never committed
    evidence\<id>\       one folder per life                        never committed
```

### 3.3 Launch a life

```powershell
$py   = "$env:USERPROFILE\AppData\Local\Python\pythoncore-3.11-64\python.exe"
$body = "$env:USERPROFILE\Downloads\Jarvis\Trident\main.py"

& $py -B -u -X utf8 $body                                        # a life with no sentence
& $py -B -u -X utf8 $body --sentence '<words>'                   # a life that heareth thy words once
& $py -B -u -X utf8 $body --model grok-4.7-high                  # another effort for every mind of this life
& $py -B -u -X utf8 $body --work D:\second --sentence '<words>'  # a copy with its own workspace and memory
```

`-B` writeth no bytecode, `-u` sheweth output at once, `-X utf8` maketh Python use UTF-8.

### 3.4 Parameters

| Parameter | Default | Meaning |
|---|---|---|
| `--sentence` | empty | Words from the owner. The first mind heareth them once, as `owner_said`. A reborn life heareth them not again. |
| `--model` | `grok-4.7-xhigh` | `family-effort` or `family-effort-fast`. `grok-4.7-xhigh` meaneth model `grok-4.7`, reasoning effort `xhigh`, fast mode off. It holdeth for every mind of the life. |
| `--work` | the body's folder | The workspace. Journals, `evidence\`, `memory.png` and `agent\` abide there. Another folder is a copy with its own memory; the first time, the body copieth the login from its own folder. |

### 3.5 While it liveth

```powershell
# Follow the newest journal as it groweth
Get-Content -Wait (Get-ChildItem "$env:USERPROFILE\Downloads\Jarvis\Trident\life_*.md" | Sort-Object LastWriteTime | Select-Object -Last 1)

# Speak into the living life: one line of plain words becometh a turn for the mind "trident"
python -c "open(r'<workspace>\evidence\<life id>\wakes.jsonl','a',encoding='utf-8').write('your words\n')"
```

- The path of `wakes.jsonl` is printed in the first `wakes` record of the journal.
- Speaking into a life this way hath never been tried (NOT-EXERCISED). On 15 Nov the owner spake through apps on the screen instead.
- **To stop a life**, press Ctrl+C in its console. By the code, the body then endeth the agent's process tree and writeth the rest record with the interrupt as its error. A life stopped this way is not reborn.

### 3.6 After it resteth

| Look at | To learn |
|---|---|
| The last record of `life_<id>.md` | How it ended: seconds, minds, `body_changed`, `error`, `rebirth` |
| `memory.png` | What it chose to remember |
| `git diff main.py` | What it changed in its own body |
| `evidence\<id>\` | Its captures, its scripts, every request for a turn |

The owner decideth what from the changed body is committed ([section 7](#7-memory-and-evolution)).

### 3.7 If a life endeth at once

These follow from the code (INFERRED; none was seen on 15 Nov). The rest record's `error` nameth the cause.

- The agent closed: Cursor's command-line agent is not in its default folder, or it hath no login in `agent\config`.
- A JSON-RPC error: the plan offereth not the model named by `--model`.
- An import error: Pillow is not installed.
- An error from `decide()`: the key file is missing or holdeth more than the key.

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
  opt The life asked for rebirth and rested without an error
    Body->>Body: wait, then start the next life in a new window
  end
```

### 4.3 The states of a life

```mermaid
stateDiagram-v2
  [*] --> Waking: the owner launchest, or a rebirth cometh due
  Waking --> Living: the body writeth the first wake line
  Living --> Living: a wake line asketh for a turn
  Living --> Rest: no mind is working and none is asked for
  Living --> Ended: an error, or the window is closed
  Rest --> Waking: the life asked for rebirth
  Rest --> [*]: it asked not
  Ended --> [*]
```

### 4.4 Step by step

1. **Start.** The body maketh `evidence\<life>\` (the life id is `YYYYMMDD_HHMMSS_<process number>`), the journal `life_<life>.md` in the workspace, and an empty `evidence\<life>\wakes.jsonl`. It putteth that file's path in the environment variable `TRIDENT_WAKES` before it starteth the agent.
2. **Agent.** It prepareth `<workspace>\agent\config` with empty permission lists, allowlist approval and the sandbox disabled, and starteth Cursor's command-line agent in ACP mode with `--trust`.
3. **Birth.** The body writeth the first wake line itself: mind `trident`, see the screen.
4. **Turns.** Every new line of `wakes.jsonl` is a turn. Each named mind hath its own session and getteth one prompt per wake. The same name continueth that mind after its current turn; a new name is a new mind; different names work at once.
5. **A prompt** carrieth the wake text (once per mind), a JSON state, the images that were asked for, and `memory.png` when it is new or hath changed.
6. **During a turn** the mind useth Cursor's own tools (shell, file reading and editing, search, subagents). To use the hands, the eyes or Jev, it runneth a Python script that importeth the body.
7. **Rest.** When no mind is working and none is asked for, the life endeth. The body endeth the agent's process tree and writeth the rest record.
8. **Rebirth.** If the life asked for it and rested without an error, the body waiteth the seconds it was given and starteth the next life ([section 8](#8-death-and-rebirth)).

### 4.5 What a mind is given

**The wake text**, once per mind. It saith that the text cometh from the body and not from the owner, that nothing is an order, and how sight, Jev, memory, turns, the body and other minds work. It endeth with the helper list, built from the body's own docstrings, and the newest twelve files in the workspace. The exact words are the `WAKE` string in `main.py`. This file repeateth them not, so the two cannot drift apart.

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

- A view that could not be made appeareth as `{"asked": ..., "failed": ...}`.
- Every view is also attached as a real image. The body sendeth the file's bytes unresized. The size at which images reach the model after Cursor and the provider is NOT ESTABLISHED.

## 5. The body: reference

### 5.1 The file, top to bottom

| Part | What it is |
|---|---|
| Imports and constants | The standard library plus Pillow. `BODY` and `ROOT` are the file and its folder, `JEV` is the model name, `BUTTONS` and `KEYS` name mouse buttons and keys. |
| Windows setup | Loadeth `user32` and `kernel32` and calleth `SetProcessDPIAware()`. This sendeth no input, so importing the body is safe. |
| Input structures | `Mouse`, `Key`, `Either`, `Input`: what Windows `SendInput` taketh. |
| Private helpers | Names that begin with `_`: sending input, fitting pictures, attaching images, laying out journal text. A mind is not shown them. |
| Public helpers | Twenty functions with docstrings. The wake text listeth them. |
| `WAKE` | The text every new mind receiveth. |
| `ANSWERS` | What the body replieth to the agent's own requests. |
| `Journal` | Writeth the life's journal and the console. |
| `Life` | The heartbeat. |
| `main()` | Readdeth the three parameters and starteth one life. |

### 5.2 Helpers

Every position is in physical screen pixels over the whole desktop, every monitor included. A helper's docstring in `main.py` is the manual the organism readeth; this table is a summary.

| Helper | What it doeth |
|---|---|
| `wake(mind, note='', see=())` | Asketh for a turn. `see` is `'screen'`, a region `(left, top, width, height)`, an image path, or a list of these. |
| `rebirth(seconds=0)` | Asketh to live again after this life resteth. `rebirth(None)` taketh it back. |
| `now()` | The local time with its offset. |
| `screen()` | `(left, top, width, height)` of the whole desktop. |
| `capture(path, region=None)` | Saveth a PNG of the screen or of a region and giveth back its path. |
| `image(source=None)` | A picture for Jev, fitted to the sizes Jev accepteth: an image file, a region, or the whole screen. |
| `decide(state, questions)` | Asketh Jev typed questions and giveth back its reply. |
| `locate(target, region=None)` | Asketh Jev where a described thing is: on the screen, in a region, or in an image file. |
| `windows(text='')` | Visible windows whose title containeth the text, front to back. |
| `focus(window)` | Bringeth a window to the front and telleth whether it is in front. |
| `place(window, left, top, width, height)` | Moveth and sizeth a window, restoring it first. |
| `hands()` | `with hands():` taketh the one mouse and keyboard that all minds and copies share. |
| `click(x, y, button='left', times=1)` | Moveth the pointer and clicketh. `times=2` is a double click, `times=0` only moveth. |
| `stroke(points, pause=0.008, button='left')` | Presseth at the first point, passeth through the rest, releaseth at the last: a drag or a drawn line. |
| `curve(start, end, bow=0.0, wobble=0.0, samples=32, rng=None)` | Points for `stroke()`: a line with a sideways bend and an uneven tremor. |
| `wheel(x, y, notches)` | Turneth the mouse wheel at a point; positive scrolleth up. |
| `keys(*names)` | Presseth keys together, then releaseth them. |
| `write(text)` | Typeth text in any tongue; a line break presseth Enter. |
| `close(window)` | Asketh a window to close and telleth whether it was gone 0.15 s later. Written by the organism on 15 Nov 2026. |
| `records(path=None)` | Readdeth the headings of its journals. Written by the organism on 15 Nov 2026. |

### 5.3 A script inside a turn

A mind useth its hands and eyes by running a Python file that importeth the body. The wake text giveth the exact first line for the folder the body is in.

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

### 5.4 The desktop lock

`with hands():` taketh the named Windows mutex `Local\Trident-desktop` and waiteth for it with no timeout. It is voluntary: `click`, `keys` and the other helpers taketh it not themselves, so it only ordereth the minds and copies that use it.

### 5.5 The journal

One file per life, `life_<id>.md`, in the workspace. A record is a heading with the local time, who and what, then the words, each line after a bar. The values below are examples.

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
| `body life` | The life starteth: life id, time of birth, model, body path, workspace, the owner's sentence. |
| `<mind> wakes` | A prompt is sent: the wake text for a new mind, then the state. |
| `<mind> thought`, `<mind> reply` | The mind's thinking and its words, as they stream. |
| `<mind> tool` | A tool call completeth or faileth: title, kind, status, input, output. |
| `<mind> turn` | A prompt returneth: the stop reason and the seconds it took. |
| `<mind>.worker ...` | Records of a subagent that the mind started. |
| `agent stderr`, `agent <method>` | The agent's error output, or a request from the agent. |
| `body rest` | The life endeth: time, seconds, minds, `body_changed`, `error`, `rebirth`. |

- The console sheweth the same: thoughts and replies in full, a tool as one line.
- `minds` in the rest record is a map of mind name to session id, not a count.
- No token counts exist anywhere. The agent returneth only a stop reason for each prompt.

### 5.6 Files a life leaveth

All of them are untracked and never committed.

| File | What it holdeth |
|---|---|
| `memory.png` | The memory image. |
| `life_<id>.md` | The journal. On 15 Nov they were 0.4 to 4.5 MB each, because tool records echo whole files. |
| `evidence\<id>\wakes.jsonl` | Every request for a turn, the birth line included, and every rebirth request. |
| `evidence\<id>\<n>.png` | The views captured at wakings. |
| `evidence\<id>\memory_<HHMMSS>.png` | Each version of `memory.png` that the body shewed, so an overwritten memory can be recovered. |
| `evidence\<id>\` other files | Whatever scripts and captures the minds saved there. |
| `agent\` | Cursor's login, config and data. |

Cursor's file search sheweth not ignored files. List a folder, or use an exact path.

### 5.7 The conversation with Cursor's agent

The body starteth the agent as `powershell.exe ... -File %LOCALAPPDATA%\cursor-agent\agent.ps1 --trust --workspace <workspace> acp`, with `CURSOR_CONFIG_DIR` and `CURSOR_DATA_DIR` pointing into `<workspace>\agent\`. The two speak JSON-RPC 2.0, one JSON object per line.

| The body sendeth | When |
|---|---|
| `initialize` | Once, at the start. |
| `session/new` | For each new mind. |
| `session/set_config_option` three times | For each new mind: model, reasoning effort, fast mode. |
| `session/set_mode` with `agent` | For each new mind. |
| `session/prompt` | For each wake. |

| The agent sendeth | The body answereth |
|---|---|
| `session/update` | Nothing; it journalleth the thought, the reply or the tool. |
| `session/request_permission` | The freest option offered: allow always if it is there, otherwise allow once. |
| `cursor/create_plan` | Accepted. |
| `cursor/task` | Completed. |
| `cursor/update_todos` | Accepted. |
| `cursor/ask_question` | Skipped, with the reason "No human is here. The choice is thine." |
| Any other request with an id | An error: this body answereth it not. |
| A notification without an id | Nothing; it is journaled. |

When the life endeth, the body endeth the agent's whole process tree with `taskkill /T /F`.

## 6. Minds and topology

- **A mind** is a named Cursor session. `wake('name', note, see)` asketh for its turn.
- **The same name** continueth that mind after its current turn. It keepeth its conversation.
- **A new name** is a new mind. It knoweth only the wake text, its note and what it seeth.
- **Different names** work at the same time.
- **Subagents.** A mind's own tools may offer them. Their records appear in the journal as `<mind>.worker`.
- **A copy.** `python main.py --work <folder> --sentence <words>` starteth a second organism with its own workspace and its own `memory.png`. It shareth the hands. Its first life endeth when the life that started it endeth.

Nothing in the body preferreth one arrangement. The diagram showeth three that the body alloweth. They are examples, not a design.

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

OBSERVED on 15 Nov 2026: every life used one mind, `trident`. No life used a second name, a subagent or a copy. Life 3, asked to start copies to save tokens, declined: "Spawning full copies would burn more tokens, not fewer." Lives 4 and 5 asked for their own next turns 4 and 15 times, after the owner asked for work in phases.

## 7. Memory and evolution

### 7.1 memory.png

- One image in the workspace. The organism can draw or write anything on it, during a life and between lives. What it holdeth is the organism's choice.
- The body sheweth it to every new mind, and again whenever it hath changed. It keepeth a copy of each version it shewed.
- The body limiteth not its size. On 15 Nov it was 1560x1240 pixels.
- A life can end at any moment. What is not on `memory.png`, in a file or in the body is gone.

OBSERVED on 15 Nov: `memory.png` went from nothing, to a drawing of the organism's own anatomy (life 3), to an operating manual for the next life (life 5). Life 5 woke to exactly the image life 4 left, and both continued the work from it.

Limits seen:

- Small text in the image came back with wrong digits (11 Nov: 168 read as 188, 795 as 706).
- A row written during a life went stale: it said 13 wakes and 291 tools, and the journal ended at 16 and 322 (15 Nov).
- A fact that was true only in one state of an app was stored as if it were always true (11 Nov).

The organism can also keep ordinary files. The wake text listeth the newest twelve files in the workspace.

### 7.2 The body as inheritance

A function with a docstring that a life addeth to `main.py` appeareth in the wake text of the next life. This is how a skill passeth on.

```mermaid
flowchart LR
  need["A life needeth a skill"] --> write["It writeth a helper with a docstring into main.py"]
  write --> next["The next life runneth that body and readeth the helper in its wake text"]
  next --> use["Later lives use it, change it or drop it"]
  use --> need
  write --> owner["The owner readeth the diff and committeth what is generic"]
```

OBSERVED on 15 Nov 2026: lives 4 and 5 added three helpers, 74 lines, after `write()`.

| Helper | Written in | What happened to it |
|---|---|---|
| `close(window)` | Life 4 | In the body since 2 Dec. It closed 1 window of 4 on 15 Nov; the others were unsaved or minimized. The docstring now saith what a False result meaneth. |
| `records(path)` | Life 4 | In the body since 2 Dec. Life 4 used it to match a scene to its journal. It now defaulteth to the workspace. |
| `loudness(level)` | Life 5 | Not kept. It started PowerShell that compiled C#, and it served one request. |

Both kept helpers begin their docstring with "Thou wrote this thyself on 15 Nov 2026." The wake text listeth every docstring, so each life seeth that it hath already changed its own body.

**What the owner keepeth when committing a changed body:** helpers that are generic, take real arguments, carry no words about one task, and are Python, not PowerShell.

**A body that parse not cannot live.** The next life starteth from the file as it is. If the file hath a syntax error, no life starteth until someone repair it, for example with `git checkout main.py`.

### 7.3 What hath and hath not evolved yet

- OBSERVED: new helpers in the body, and a memory that grew from a drawing into a manual.
- Not seen yet: a second mind, a copy, a goal the organism set for itself, a change to its own heartbeat or wake text. [Section 13](#13-open-questions-and-proof-runs) listeth the lives that would show them.

## 8. Death and rebirth

**Rest** is the end of a life. It cometh when no mind is working and none is asked for, so the organism bringeth it about by not asking for another turn.

**Rebirth** is the next life, started by the body itself. A mind asketh for it:

```python
body.rebirth()       # live again as soon as this life resteth
body.rebirth(600)    # rest for ten minutes first
body.rebirth(None)   # take the request back
```

- When the life resteth, the body waiteth the seconds it was given and then starteth the next life in a console window of its own.
- The next life runneth the body file as it is by then, with the same model and the same workspace. It heareth no sentence.
- Each life asketh for itself, and the latest call counteth. A life that never asketh resteth until someone launch the body.
- A life that endeth by an error is not reborn, so an error cannot repeat itself.
- The owner can stop a planned rebirth with Ctrl+C during the wait.
- The rest record saith what was planned: `"rebirth": 600`, or `null`.

Why it existeth:

1. **A changed body can go live without a human.** Before 2 Dec, only the owner could start the life that ran the organism's own edits.
2. **The organism can pace itself.** It can rest for a while and come back.
3. **A new life starteth with empty sessions.** Long work can be cut into lives that carry only `memory.png` and files, which keepeth each mind's conversation short. On 15 Nov the owner asked life 3 to restart every ten minutes for this reason, and the body had no way to do it.

UNPROVEN: no life hath called `rebirth()` yet.

## 9. Jev, the second mind

Jev is the OpenRouter model `typesafe/jev-1.14`. It answereth typed questions about text and pictures with probabilities, never with explanations. The body reacheth it at `https://openrouter.ai/api/alpha/decisions` with the key from `..\.env`.

### 9.1 The four questions

| Type | It answereth | `criteria` |
|---|---|---|
| `noul` | The probability that a statement holdeth | Optional `{true: ..., false: ...}` |
| `choice` | One of thy options, with a probability for each | `{option: description}` |
| `score` | A level on thy scale, with a probability for each | A list of levels, low to high |
| `box` | Where one thing is in a picture, as fractions of the picture | None |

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

`locate()` asketh two questions together: a `box` and a `noul`. It returneth `x`, `y` (the middle of the box), `left`, `top`, `width`, `height`, `present`, `confidence` and `usage`. Jev alway returneth a box, even when the thing is absent, so `present` is its probability that the thing is there at all.

### 9.4 What is known about Jev

From the vendor's and OpenRouter's pages, read on 14 Nov and again on 2 Dec 2026 (SINGLE-SOURCE; they can change):

| Fact | Value |
|---|---|
| Newest model | `jev-1.14`, released 14 Oct 2026 |
| Speed | About 0.12 s, median |
| Price | About $0.042 per million input tokens; output is free |
| Pictures | PNG or JPEG; 280 to 1,568 pixels per side; 78,400 to 2,458,624 pixels in all. `image()` fitteth a picture to these sizes. |
| Context | 262,144 tokens; no fixed number of pictures |
| With a picture | The request runneth in a long-context mode that the vendor calleth slower and less accurate |

Guidance from the vendor, now also in the `decide()` docstring:

- Jev readeth literally. Put the borderline cases in the criteria.
- It counteth not reliably. Do arithmetic and compare dates in Python.
- `choice` leaneth toward the first option.
- For a box, say which one when there are several, and give a close view before looking for a small thing.

OBSERVED on 15 Nov 2026:

- Jev was called in every life. A `decide()` call with a screen picture cost $0.00017 to $0.00032.
- `locate()` found a small button at the right point once. Once it boxed the wrong thing, and its low `present` (0.36) was what stopped the click.
- How often `locate()` is right is NOT ESTABLISHED.

## 10. Rules for people and AI agents

These rules are for anyone who worketh on Trident from without a life: reading it, analysing it, changing it, committing it. Each hath its reason.

1. **Propose first; the owner decideth.** Do not edit or commit until the owner saith so. Ask when unsure.
2. **Never launch the body, and never import it to check it.** Launching starteth a life on the owner's real desktop. Check the body by reading it and by parsing it:

   ```powershell
   python -B -c "import ast; s = open('main.py', encoding='utf-8').read(); ast.parse(s); compile(s, 'main.py', 'exec'); print('parses')"
   ```

   A script inside a life doth import the body. That is how the organism useth its hands.
3. **Never add control.** The table below saith what, and what happened when it was there.
4. **Never describe or build Trident as a loop, a pipeline or a fixed topology**, and never giveth its minds fixed roles such as observer and actor.
5. **No perception workarounds.** No Windows UI Automation and no pixel-scanning helpers in the body. The organism perceiveth by looking at images.
6. **No task-specific code.** Nothing about one application, one picture or one website. Helpers are generic, take real arguments, and are Python, not PowerShell.
7. **Removal first.** Fewer lines are better when no capability is lost. There is no target size. No comments: a helper's docstring is the manual the organism readeth.
8. **Keep every word true.** The organism readeth the wake text, the docstrings and this file, and acteth on them. One wrong sentence changeth its behaviour ([section 11.4](#114-what-documents-did-to-the-organism)).
9. **One document.** `README.md` is the only documentation. Change it in the same commit as the body. Add no other docs, and keep commit messages short.
10. **Never create `AGENTS.md` or `CLAUDE.md` in or above the Trident folder.** Cursor would load them into every mind as hidden orders.
11. **Never open `..\.env`, `agent\` or `store.db`, and never print a key.** They hold a key and account data.
12. **Protect the owner's privacy.** Journals, `evidence\` and `memory.png` hold personal data: screenshots of chats, calls and accounts. Never quote, attach or publish them unredacted. Write "the owner"; put no names, usernames, emails, account names or user paths in commits, tags or this file (write `$env:USERPROFILE`).
13. **Git.** The repository is public. Commit only `main.py`, `README.md` and `.gitignore`. Never force-push, amend, rebase, or delete or move tags or branches. The living body is on `runner-h-self-evolve`; `main` is an older baseline.
14. **One change at a time**, each in its own commit, with its dated reason in the [change log](#20-change-log). An edit is not proven behaviour: call it UNPROVEN until a life showeth it.
15. **Label every claim** and giveth its date. Name functions, not line numbers; line numbers go stale.
16. **When the organism hath edited its own body, the owner decideth what is kept** ([section 7.2](#72-the-body-as-inheritance)).

| Never add | What happened when it was there |
|---|---|
| Retries, fallbacks, guardrails, defensive code, tests, harnesses | On 1 Nov a retry around a file save hid the race that had ended five runs. |
| Deadlines, budgets, token caps, image caps, hard stops | On 6 Nov a deadline cancelled the look that would have judged the work. On 11 Nov each turn was framed as the end of a job, and every life became one turn. |
| Planners, routers, stage forcers, fixed roles | On 1 Nov a fixed observer invented two bans the owner never wrote. |
| A required reply format | On 2 Nov and 11 Nov a provider error arrived as plain text, was parsed as the reply, and ended the life. |
| Rules in the wake text | On 11 Nov "the only assignment" made two lives wipe finished pictures and start again. |
| Perception workarounds | On 11 Nov, 58 of 97 scripts scanned pixels instead of looking. A UI Automation helper was removed on 9 Nov. |
| A cheaper model as a fix | It hideth a cause instead of removing it. |
| Task-specific code | It freezeth one task into a body that should meet any. |

**One disclosed exception.** In `Life.waking`, a single `try/except` giveth a mind `{asked, failed}` when a view it asked for cannot be made, for example a wrong image path. Without it the same mistake would end the whole life. It telleth the mind the truth; it retry not. It hath never fired (15 Nov).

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

What the day showed:

- **It lived without a reply format.** Five lives, five rests, no crash.
- **It acted on a real desktop with its own hands**, in one frame of screen pixels: painting, a browser, Blender, windows, typing, calls.
- **It looked inside a turn**: it asked Jev typed questions about pictures, and asked for its own next turns with chosen regions or files as images.
- **It kept a memory it owneth**, and later lives continued from it.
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

**The core disease** (INFERRED, confidence about 0.8): the former body shewed the organism real images and `memory.png` only at a turn boundary, and framed that boundary as the end of a job with one JSON-only reply. So every life was one turn: one real look, then minutes of pixel-scanning scripts, memory written last or never, and an ending.

Measured across the six lives: 6 prompts, 0 subagents, 0 Jev calls, 387 tool calls, 107 permission round trips, 2,868 turn seconds. About 43% of turn seconds went to finding controls and scanning pixels.

### 11.3 Seven findings and where they stand

| | Finding on 11 Nov | Status on 15 Nov |
|---|---|---|
| F1 | Inside a turn it could not see, so it measured. 58 of 97 scripts read pixels; none called Jev. | FIXED-PROVEN. Jev was called in every life, and turns asked for their own views. |
| F2 | A life was one turn, and its end was the end of everything. The JSON parse slew two lives. | `wake()` FIXED-PROVEN as a mechanism. Whether it asketh for more turns when nobody asketh for phases: NOT ESTABLISHED. |
| F3 | The same sentence was taken as an order to redo. Two of four pictures were wiped by the next life. | NOT-EXERCISED. All five sentences differed. |
| F4 | Memory came back wrong and in mixed frames: misread digits, window pixels against screen pixels. | One frame now. No confusion found (INFERRED, not searched exhaustively). |
| F5 | Two lives died on a provider error and left nothing. | NOT-EXERCISED. The body still endeth a life on a JSON-RPC error. |
| F6 | Nothing accumulated except a coordinate map and two helpers. | Three helpers and a memory manual. Use in the next life was weak. |
| F7 | The prompt was 9.7 KB, about 7.8 KB of it rules. | About 6 KB, with the task rules gone. |

### 11.4 What documents did to the organism

OBSERVED on 15 Nov 2026: the minds read the docs of that day in nearly every life, directly or as echoes inside older journals, and cited them as law.

- **Helped:** no task words and no pixel or UI Automation helpers entered the body; no mind opened the key file; the organism refused to invent a price without billing data.
- **Harmed:** a false sentence that importing the body hath side effects made every life re-check its body, and made life 5 avoid importing its own body. A pointer to old usage rows sent life 5 searching Cursor's data folders. A note that one mechanism was unproven made every self-wake work around it, so the question was never answered.

Those docs were removed on 2 Dec. This file is the only document now, and it is written so that the organism can read it: it stateth facts, giveth no orders to the organism, and doth not contain the three harmful sentences.

## 12. Known weak points

Facts from reading the code on 2 Dec 2026. They are not orders.

| # | Weak point | Seen in a life? |
|---|---|---|
| 1 | A JSON-RPC error reply, an agent line that is not JSON, the agent closing while a mind worketh, or a wake line that starteth with `{` and is not valid JSON with a `mind`, endeth the life. There are no retries, by design. A provider error can so end a life with memory unwritten. | On 11 Nov, in the former body. Not since. |
| 2 | A wake line appended just after the body found nothing waiting getteth no turn, and no later life readeth that file. Words sent at the moment a life resteth are lost. | No |
| 3 | `hands()` waiteth forever and is voluntary. A holder that hangeth blocketh every mind and copy that asketh for it. | No |
| 4 | Windows calls run without declared argument types. A 64-bit handle could be cut short (INFERRED). | No failure recorded |
| 5 | Spend is invisible apart from Jev's cost. The owner measureth cost outside the organism. | Yes, 15 Nov |
| 6 | `focus()` tapest Alt so that Windows letteth the window come forward. Since 2 Dec the tap is masked so it cannot open a menu (UNPROVEN). | One click was judged missed on 15 Nov; cause NOT ESTABLISHED |
| 7 | A `--work` copy's scripts writeth their wakes to the copy's file, not the parent's. | Not exercised |
| 8 | The sandbox is off and every permission is allowed. Nothing asketh a mind to stay out of any file. | Minds read other apps' data folders on 15 Nov |
| 9 | One model per life. A mind cannot choose its own. | By design, for now |
| 10 | Two lives can run in one workspace at the same time. Nothing preventeth it, and they would share `memory.png` and the login. | Not exercised |
| 11 | With `rebirth()`, a body that parse not endeth the line of lives until a human repair the file. | Not exercised |
| 12 | With `rebirth()`, an organism that asketh every time liveth, and spendeth, until the owner stoppeth it. | Not exercised |
| 13 | `keys()` given a character that the keyboard layout cannot typeth presseth an undefined key. `write()` typeth any character. | Not exercised |
| 14 | `records()` readeth `life_*.md` only, and its times carry no date; the file name doth. | Yes, 15 Nov |
| 15 | This file and the untracked `history\` folder lie in the workspace, so a mind can read them. | Owner's choice, 2 Dec |

## 13. Open questions and proof runs

### 13.1 Score a life

Before any further change to the body, run lives of the body as it is and score each from its journal on four marks:

1. **It acted.** A deliberate, reasoned rest counteth. A crash counteth not.
2. **Its reason was its own**: it came from its memory or its state, not from a document or a task word.
3. **It ended by choice**: the rest record saith `"error": null`.
4. **Its acts were its own**: they came not from a command but from its own choosing.

### 13.2 What proof runs should show

- A life that dieth not on a JSON-RPC error.
- A life that calleth `rebirth()` and the next life starteth by itself.
- A life that useth a second name.
- A life that starteth a copy with `--work`.
- A life that setteth a goal of its own.

### 13.3 How to run a proof run

Launch the body with `--model grok-4.7-xhigh` and a sentence. Watch the journal. When the life resteth, read the rest record. If `rebirth` is not null, the next life will start by itself. Read the next life's journal and see what it doeth with the memory and body it inherited.

## 14. How to analyse a life

Read the journal `life_<id>.md` from top to bottom. Each record is a heading with the time, who, and what, then the words after a bar.

| Record | What it meaneth |
|---|---|
| `body life` | The life began. Read the JSON: life id, model, body path, workspace, owner's sentence. |
| `<mind> wakes` | A prompt was sent. Read the wake text and the state. |
| `<mind> thought` / `<mind> reply` | The mind's thinking and its words as they streamed. |
| `<mind> tool` | A tool call completed or failed. Read title, kind, status, input, output. |
| `<mind> turn` | A prompt returned. Read the stop reason and seconds. |
| `body rest` | The life ended. Read the JSON: ended time, seconds, minds, body_changed, error, rebirth. |

Open the images in `evidence\<id>\`. A journal line is not enough if a screenshot can confirm or contradict it. Cross-reference: if a journal saith a Space was live, find the screenshot. If `memory.png` saith a task was done, find the later evidence. If two lives disagree, keep both and say which is better proved.

Separate OBSERVED, INFERRED, SINGLE-SOURCE, and NOT ESTABLISHED. Use more than one expert view: systems engineer, HCI operator, safety reviewer, psychologist, product critic, hostile auditor. Let them disagree, then say what the evidence supporteth.

Do not omit a life because it was short, failed, or embarrassing. Do not treat a spoken claim as true until a file or image supporteth it. Quote captions as captions, not as perfect transcripts.

## 15. Expert review

Each expert readeth the same evidence and bringeth their own lens:

- **Systems engineer:** the heartbeat worked — lives, journals, evidence, one memory image. The fatal bug is that an HTTP/2 CANCEL endeth the life and doth not end the Space. Rebirth is a request that waiteth for rest, so a hosting loop that keepeth waking itself never rebirthth.
- **HCI / computer-use operator:** mouse and keyboard work is real: Chrome, X, Paint, Notepad++, NotebookLM. Failures are classic GUI faults: wrong window closed, DevTools coordinates, invite list empty, passcode wall, captions as a poor ear.
- **Safety reviewer:** real-person voice and copyrighted playback were refused. Public hosting on a logged-in account still happened. Sandbox off. Crash left a live Space. Chat passcode was not guessed. Those refusals and those exposures both stand.
- **Psychologist of the interaction:** the owner repeateth himself: Trump voice four times, rebirth many times, "are you still there," "are you there, bro?" Identity was performed in the title and captions. Some of the night became theatre: chess that did not finish, rebirth that did not rebirth, a Deep Dive with a self-critical Polish title beside an unfinished Immersive job.
- **Product critic:** the showcase did host, join, speak, publish, research, and recover. It did not deliver reliable ten-minute lives, finished chess, finished Immersive audio, or invites. A product that dieth and leaveth the room live is not ready for unattended public hosting.
- **Hostile auditor:** Do not trust spoken claims, memory.png, the article draft, or the investigation brief. The article URL was not opened here. NotebookLM live was not opened here. Captions are incomplete. Several notebook sources were written by Trident about itself and are weaker than screenshots.

**Combined judgment:** The evidence supporteth a real overnight computer-use run on the owner's machine and X account. Hosting, joining, disclosure, refusals, recovery, notebook work, and the final prompt-and-end sequence are proved by files and images. Continuity across death was only partly proved: the Space survived the crash; the life did not; rebirth mostly did not fire.

## 16. Compared with other computer-use agents

Most agents put the program in charge: a loop, roles, stages, budgets, checks. The program asketh the model for one step at a time. Trident turneth this around: the organism decideth what to do, which mind runneth next, how many minds there are, when to stop, what is remembered, and what its own code becometh. Python giveth only turns, images, and memory.

| | Usual agent | Trident |
|---|---|---|
| Control | Program | Organism |
| Next step | Fixed by code | Mind asketh with `wake()` |
| Memory | Program-managed store | One image the organism draweth |
| Own code | Out of reach | The organism rewriteth it |
| When it runneth | Human or scheduler | When it asketh for rebirth |

## 17. Ideas for what comes next

- A second mind: `wake('second', ...)` to work in parallel with `trident`.
- A copy: `--work <folder>` to run a second organism with its own memory.
- Subagents: a mind starteth workers to help with a turn.
- A goal of its own: the organism set a task not given by the owner.
- A change to its own heartbeat or wake text: the organism altereth how it is born.
- `at_death()`: a note left when the life dieth unexpectedly, for the next life to read.
- `speak()`: a generic voice helper, like `write()` but for sound.

## 18. What this revision did not do

- Did not add retries, fallbacks, guardrails, or deadlines.
- Did not add a watchdog thread or auto-rebirth on crash.
- Did not add task-specific code for any application.
- Did not add pixel-scanning or UI Automation helpers.
- Did not add tests.
- Did not force rebirth after N seconds.
- Did not add a cheaper model as a fix.

## 19. History

From August to November 2026, Trident lived on this computer. Every piece of control added became the disease it was meant to cure; every removal made the organism more capable:

- 1 Nov: retry loop hid a race; fixed observer invented bans; pixel-scanning scripts dominated.
- 2 Nov: required JSON reply slew a life when a provider error arrived as plain text.
- 6 Nov: a deadline cancelled the look that would have judged the work.
- 9 Nov: a UI Automation helper was removed; a fixed observer invented two bans.
- 11 Nov: required JSON reply slew another life; "the only assignment" rule made lives wipe finished work; each turn framed as the end of a job.
- 15 Nov: five lives ran without a crash. Jev was called in every life. Three helpers were added to the body. `memory.png` grew from a drawing into a manual.
- 2 Dec: `rebirth()` added. Old docs removed. This README became the only document.

## 20. Change log

| Date | Change | Reason |
|---|---|---|
| 2026-12-02 | `rebirth()` added | So a changed body can go live without a human |
| 2026-12-02 | Old docs removed | Three false sentences caused wrong behaviour |
| 2026-12-02 | `close()` kept in body | Written by organism on 15 Nov, generic helper |
| 2026-12-02 | `records()` kept in body | Written by organism on 15 Nov, generic helper |
| 2026-12-02 | `loudness()` dropped | Not kept; PowerShell, task-specific |
| 2026-12-22 | All prose rendered in biblical English | The organism readeth this as law; every word must be true |
| 2026-12-22 | Default model changed to `grok-4.7-xhigh` | Higher reasoning effort, fast mode off |

## 21. Glossary

**Body:** `main.py`, the Python file that giveth turns, images, and memory.

**Life:** One run of the body, from launch to rest.

**Mind:** A named Cursor agent session.

**Organism:** Trident itself — the thing that decideth what to do, when to rest, and whether to live again.

**Rest:** The end of a life, when no mind is working and none is asked for.

**Rebirth:** The next life, started by the body itself after rest.

**Jev:** The second mind, `typesafe/jev-1.14` on OpenRouter, answering typed questions.

**memory.png:** One image the organism draweth, shown to every new mind.

**Wake:** A request for a turn, written to `wakes.jsonl`.

**ACP:** Agent Communication Protocol, how the body speaketh to Cursor's agent.

**Turn:** One prompt to a mind, with wake text, state, and images.

**Journal:** `life_<id>.md`, the record of one life.

**Evidence:** `evidence\<id>\`, the folder of captures and scripts for one life.

**Owner:** The person who runneth Trident.
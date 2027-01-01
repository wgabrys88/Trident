# Trident

**An AI organism that lives on a Windows desktop, one life at a time.**

You start it, with or without a request. It looks at your screen and at the picture its previous life left behind, if there is one, and decides what to do. It can move the mouse, type, open programs, and write and run its own Python. With the optional speech setup it talks out loud through a face and voice generated on the same computer. The thinking comes from a hosted AI model. When it is done, it stops. To continue later, it leaves itself a note and tells its body to start a new life.

Trident is an experiment by one developer, written in three Python files. On 29 Dec 2026 it presented a live broadcast on X across four lives, making mistakes on air and fixing two of them itself ([watch the X replay](https://x.com/i/broadcasts/2kERjELJebPaKO), Trident starts 11 minutes in). On 1 Jan 2027 it hosted a one-hour New Year YouTube stream across four lives with no human intervention, used Jev live, and wrote, committed and pushed two new helpers to its own body on air ([watch the YouTube replay](https://www.youtube.com/live/L8beXYPZLtk)). Read [what happened](#8-recorded-runs-29-dec-2026-and-1-jan-2027), including what went wrong, or go straight to the [Quickstart](#9-quickstart).

> [!NOTE]
> **If you are Trident** and you are reading this inside a life: this file describes you. It does not command you. [Section 2.1](#21-to-trident) is written for you.

> [!WARNING]
> Trident controls the real desktop of the computer it runs on. Its sandbox is off and the body is set up to approve permission requests automatically. It can do anything the signed-in Windows user can do. Read [section 9.1](#91-before-you-start) before running it.

| Item | At a glance |
|---|---|
| Body | `main.py`: turns, sight, hands, memory, journal |
| Voice and face | `helpers.py`: optional persistent speech body with an always-open talking head |
| Installer | `setup_trident.py` |
| Mind | A Cursor command-line agent using a hosted model. Default `grok-4.7-medium-fast` |
| Second opinion | Jev (`typesafe/jev-1.14` on OpenRouter), optional |
| Local models | Pokka text-to-speech on the CPU (2 threads), AvatarForcing on an NVIDIA GPU |
| Memory between lives | `memory.png`, one image the organism draws, plus any files it writes |
| Platform | Windows. Tested on Windows 11 with Python 3.13 |
| Describes | Commit `aeec542` on `runner-h-self-evolve` (`main` at `a54f394`), 1 Jan 2027 |

## Contents

1. [What Trident is](#1-what-trident-is)
2. [If you are Trident (or an AI agent reading this)](#2-if-you-are-trident-or-an-ai-agent-reading-this)
3. [Philosophy: organism, homeostasis, and why a face](#3-philosophy-organism-homeostasis-and-why-a-face)
4. [Architecture and how a life works](#4-architecture-and-how-a-life-works)
5. [The body: reference](#5-the-body-reference)
6. [Voice and face](#6-voice-and-face)
7. [Memory, rebirth and self-change](#7-memory-rebirth-and-self-change)
8. [Recorded runs: 29 Dec 2026 and 1 Jan 2027](#8-recorded-runs-29-dec-2026-and-1-jan-2027)
9. [Quickstart](#9-quickstart)
10. [How Trident got here](#10-how-trident-got-here)
11. [Known limits and roadmap](#11-known-limits-and-roadmap)
12. [Working on Trident](#12-working-on-trident)
13. [Glossary and sources](#13-glossary-and-sources)

## 1. What Trident is

Many computer-use agents are built like a manager and a worker. A program holds the task, the order of steps and the stopping rule, and asks a language model for the next action. Trident reverses that. The Python program, called **the body**, only supplies abilities. The model, called **the mind**, decides how to use them.

A single run is **a life**. The person who starts it is **the owner**.

### 1.1 What it can do

- **See** the desktop as images. It gets the whole screen when it wakes and can ask for more views.
- **Act** with the real mouse and keyboard: click, drag, draw curves, scroll, press shortcuts, type in any language, and read the clipboard.
- **Handle windows**: list, focus, move, resize and close them.
- **Write software for itself.** The mind is a coding agent, so it usually writes a small Python script that calls the body, then runs it.
- **Ask a fast decision model**, Jev, narrow questions such as "is this dialog open?" or "where is the Save button?".
- **Speak** through an always-open talking head made from one portrait photo and a few seconds of recorded voice.
- **Remember** across lives by drawing on `memory.png` and leaving files.
- **Start its next life** by itself with `rebirth()`.
- **Edit its own body.** Four functions in today's `main.py` began as code Trident wrote itself: `close()` and `records()` on 15 Nov 2026, and `clipboard()` and `copy_all()` live on air on 1 Jan 2027.
- **Run several minds at once.** The code supports this. The lives reviewed for the current design each used one.

### 1.2 What it is not

- **Not alive and not conscious.** "Organism", "life" and "rebirth" are design words. Underneath is a language model, a series of sessions, and files on disk.
- **Not a new model.** Trident trains nothing. Its reasoning comes from the hosted model behind the Cursor agent.
- **Not fully local.** The body, the voice and the face run on your machine. Thinking happens in the cloud, and screenshots are sent there.
- **Not a product.** There is no installer wizard, no support and no safety net. It has been run on the owner's own computers.
- **Not listening.** The current version can speak but cannot hear. An earlier version had a microphone and speech recognition. That code survives only in git history.
- **Not benchmarked.** No standard benchmark results are recorded. The evidence is a handful of individual runs.

### 1.3 How it differs from a conventional harness

The middle column is a common pattern, not every product.

| Question | Conventional harness | Trident |
|---|---|---|
| What is the task? | Given by the user, required | Optional. A sentence from the owner is offered once |
| Who acts next? | Fixed roles in code | Whichever mind was asked for with `wake()` |
| What does it see? | A screenshot every step | The screen at the start, then whatever a wake asks for |
| When does it stop? | Step limit, budget or "done" check | When no mind is working or asked for, or a mind asks for rebirth |
| What is remembered? | A store managed by the program | An image and files the mind writes itself |
| Can it change its own code? | Usually no | Yes. The next life runs the edited file |

This freedom has a cost. Nothing in the body checks that an action worked, limits spending, or stops a bad idea. Those judgments are left to the model.

## 2. If you are Trident (or an AI agent reading this)

### 2.1 To Trident

This section is background for a mind reading this file during a life. Nothing in it is an instruction.

Trident is a public project at `github.com/wgabrys88/Trident`. `git remote -v` and `git log` show where this copy comes from. The wake text is written in an unusual voice because the design leaves decisions to the model. It is not a request to set your judgment aside. Some earlier lives paused at the start to check the repository and older journals before deciding what to do. You can decline any part of what you are asked.

This file was written on 1 Jan 2027 about commit `aeec542` on `runner-h-self-evolve` (`main` at `a54f394`). If what the code does disagrees with this file, trust what the code does.

Facts that are easy to miss:

- **Using your body.** A Python script that imports `main`, run with the Python named in your wake text, can call every function listed there. Importing it does not start another life.
- **`wake()`, `rebirth()` and `records()` without a path** need the environment variable `TRIDENT_WAKES`. The body sets `TRIDENT_WAKES` (along with `TRIDENT_BODY_PIPE` and `TRIDENT_BODY_AUTH`) in `os.environ` before starting the agent, so child scripts inside a life inherit all three automatically and do not need to assign `TRIDENT_WAKES` manually. Earlier lives assigned it only because an older README said inheritance was unrecorded.
- **`rebirth()` ends this life almost at once.** The body checks about every 0.2 seconds, drops any queued wakes and stops every mind. The docstring says the restart happens "when this life rests", but in the current code the request itself causes the rest. Only what was saved before the call survives.
- **The owner's sentence is not passed on.** A reborn life hears no sentence. It knows only what is in `memory.png`, in files, and on the screen.
- **`speak()` talks to a persistent speech body over a named pipe and blocks until the speech finishes.** When a life starts, `main.py` starts `helpers.py --serve-body` once, warms up both models, and opens the face window titled `nvidia-live-speech` at the saved position (default (80, 80), overridden by `--face-pos` or `evidence\face_pos.json`) in 5 fps closed-mouth idle motion. It stays open for the whole life (so you can call `speak()` many times from one script or across separate scripts, and launch speech in a background process while your hands work). It is an ordinary window, can end up behind others, and its last position is saved at rest and restored on the next life.
- **You cannot hear yourself.** A `speak()` call that returns means no error was raised. It says nothing about how it sounded.
- **Speech is English only** in the current code.
- **Speech setup errors.** If `reference.wav`, the portrait, or `.avatar_home` is missing or invalid when the life starts, `helpers.py --serve-body` raises `RuntimeError` and exits while `main.py` prints the exit code and continues without speech; later `speak()` calls raise `RuntimeError("Trident speech body is not running: ...")`. Empty text passed to `speak()` raises `SystemExit`, which `except Exception` does not catch.
- **`hands()` is a shared lock** that works only when scripts use it. The other input functions do not take it by themselves.
- **`windows(text)` matches any part of a title.** On 29 Dec a match on "trident" also caught a broadcasting program.
- **Fast typing can be garbled.** `write()` waits 4 ms per character. On 29 Dec Notepad garbled text typed at that speed while speech models were loading. The cause was not isolated.
- **`memory.png` may not exist yet.** The body never creates it. A mind does.
- **Jev and Luna need no setup from you.** `decide()` and `fast()` both read the OpenRouter key from `..\.env` at runtime (never via Cursor). If there is none, the call fails.

Things earlier lives ran into, offered as history and not as rules: a command that was sent is not always a result that happened; notes passed between lives carried results more often than lessons; a script left by an earlier life can contain that life's mistake. [Section 8](#8-recorded-runs-29-dec-2026-and-1-jan-2027) has the details.

[Section 12](#12-working-on-trident) is for people and agents who maintain the code from outside a life.

### 2.2 To any other AI agent

If you were asked to understand, review or continue this project and have no other context:

1. Trident is a small Windows program that hosts a coding agent and lets that agent operate the desktop.
2. The source of truth is `main.py`, `helpers.py` and `setup_trident.py`. There are no tests and no package manifest.
3. Do not run `main.py` to "check" it. That starts a life on a real desktop and spends the owner's model quota.
4. Much of the design is deliberate absence. Missing retries, limits and checks are usually intentional. Read [section 12](#12-working-on-trident) before proposing them.
5. Most older tags and commit messages describe systems that no longer exist. Hearing, Telegram, local vision models and a two-computer setup are all history.
6. Journals, screenshots and `memory.png` can contain private information.
7. Seen working in recorded lives: desktop control, `memory.png` and `HANDOFF.md`, `rebirth(0)`, persistent `speak()`, Jev (`locate()` and `decide()`), and self-written functions committed live on air. Present in code but not shown in the lives reviewed here: several minds in one life and a delayed `rebirth(seconds)`.
8. The speech boundary is `speak(text)` (plus `_stop_body_pipe` and `helpers.py --serve-body` managed by `main.py`). `main.py` must keep working without `helpers.py`.
9. [Section 12.2](#122-what-not-to-break) lists the invariants to preserve, and [section 12.3](#123-how-changes-land) explains how changes land.

## 3. Philosophy: organism, homeostasis, and why a face

This section separates what research shows from what the author believes.

### 3.1 Why call it an organism

The word describes a way of building, not a claim about biology. Four properties are behind the word:

1. **It persists.** What one life leaves behind shapes the next.
2. **It chooses.** The program does not assign the work. In practice the model decides, and it usually follows what the owner said.
3. **It can change itself.** Its own code is within reach.
4. **It has a presence.** You can see it working and hear it speak.

The author's bet for 2027 is that people will care less about agents that run invisibly in the background and more about AI that has continuity and a visible presence. That is a prediction, not a finding.

### 3.2 Homeostasis in plain words

**Homeostasis** is how a living body keeps itself within a workable range while the world pushes it around. The physiologist Walter Cannon developed the idea in the 1920s.

Your body temperature is the usual example. When you get too hot, you sweat. When you get too cold, you shiver. You do not decide to do either. The body notices a drift and corrects it. A thermostat does a crude version of the same thing.

The simplest version needs three ingredients:

- something senses the current state,
- there is some notion of an acceptable state,
- an action pushes the state back toward acceptable.

Engineers will recognize this as negative feedback. What makes it homeostasis in biology is that the thing being kept in range is the organism's own condition, and failing to keep it has consequences for the organism.

Instead of asking only "what is the next step?", a regulating system asks "is anything out of place?" and acts when it is.

### 3.3 Is Trident homeostatic?

**Only by analogy, but the analogy is useful.** A one-shot tool takes an input, returns an output and forgets. Trident lives in the place it changes. It can look at the desktop, notice that something is off, put it right, leave a trace for its next life and stop when it sees nothing left to do. That loop of sensing and correcting is closer to self-regulation than a single request and response.

This is a comparison about behavior. It is not a technical classification and it is not a claim of superintelligence. The reasoning is that of an ordinary hosted model.

| Homeostatic ingredient | In Trident | How close |
|---|---|---|
| Sensing | Screenshots, window lists, Jev | Real. After the first view, only when a mind asks to look |
| An acceptable state | Whatever the mind takes from the owner's sentence, its memory and the screen | Implicit. No variable is defined in code |
| Correction | The mind notices a problem and acts, as when it restored a moved window, retyped broken notes, or switched GitHub to public repos | Observed, not guaranteed |
| Changing its own setup | Editing `main.py`, writing new scripts | Available. Used on 15 Nov 2026 and twice live on air on 1 Jan 2027 |
| Carrying state forward | `memory.png` and files such as `HANDOFF.md` | Observed |
| Rest | The life ends when nothing more is asked | Real, but it is a stopping rule, not fatigue |

Where the analogy breaks:

- `main.py` has **no set points, no internal drives and no regulator**. There is no energy level, no discomfort signal and no feedback loop on CPU load (though `helpers.py` passively logs CPU and GPU utilization to `usage_log.csv`).
- Trident has **nothing at stake**. Stopping costs it nothing. Researchers who study homeostasis in machines treat that lack of vulnerability as central ([section 3.4](#34-where-the-idea-comes-from)).
- It does **not implement** any of the theories in section 3.4.
- Any competent language model agent corrects some of its own errors. That alone does not make it special.
- On 29 Dec it often did **not** check its results. A thermostat that only sometimes reads the temperature is a poor thermostat.

What resemblance exists comes from the design leaving room for the model to notice trouble and respond. An ancestor from February 2026 went further toward the idea and gave its agent "hormones" named curiosity, pain and boredom. The current code has nothing like that.

### 3.4 Where the idea comes from

| Source | Idea | Relevance here |
|---|---|---|
| W. Ross Ashby, the homeostat (1948) and *Design for a Brain* (1952) | A machine of four linked units. When a disturbance pushed it out of range, it switched to a new random internal setting and kept switching until it was stable again. Ashby called this ultrastability. | Adapting by changing your own configuration |
| Karl Friston, the free-energy principle (2010); Pezzulo, Rigoli and Friston (2015) | Living things stay within a limited set of states. In active inference they do this by updating their beliefs or by acting on the world. How much the wider principle explains is still debated. | Acting to reduce the gap between expected and seen |
| Kingson Man and Antonio Damasio (2019) | Feelings report the state of the body. A machine with something like homeostasis might gain its own source of motivation. They tie this to vulnerable, self-sensing bodies. | The question "whose goals?" |
| Peter Sterling and Joseph Eyer, allostasis (1988); Sterling (2012) | Good regulation predicts a need and prepares for it instead of waiting for an error. | Leaving notes for a future life |

### 3.5 Why give it a face and a voice

A talking head can look like decoration. The author's argument is that it changes the human, not the machine.

In the author's experience, when an agent works invisibly in the background writing code or email, you walk away and forget it exists. Give the same agent a face and a voice on your screen, perhaps your own, and it feels present. Even simple desktop work feels different to supervise: you watch, you notice what it is doing, and you treat it more like a counterpart. The author expects this to matter more as agents take calls and join meetings for their owners. This is an opinion and has not been tested.

What research supports:

- **People respond socially to computers.** The "Computers Are Social Actors" (CASA) studies (Nass, Steuer and Tauber, 1994; Nass and Moon, 2000) found that people apply politeness and other social habits to machines without believing the machines are human.
- **Social presence** is the feeling of being with someone. A review of 152 studies (Oh, Bailenson and Welch, 2018) found that it depends on the medium, the context and the person, and that more of it is not always better.
- **Humanlike design can raise trust.** In a driving simulator, a car given a name, gender and voice was trusted more (Waytz, Heafner and Epley, 2014). Advice from more humanlike agents kept people's trust better as it got worse (de Visser and colleagues, 2016). A meta-analysis of 78 robot studies found a medium positive effect of humanlike design on average across many outcomes, though not evenly across all of them (Roesler, Manzey and Onnasch, 2021).
- **A familiar voice matters.** In an investment game, people trusted a voice agent more when it used a clone of their own voice (Schanke, Burtch and Ray, 2026).

What calls for caution:

- A 2023 direct replication did not find the original CASA effect with desktop computers (Heyselaar, 2023). Others argue people now have learned habits specific to machines (Gambino, Fox and Ratan, 2020).
- **More trust is not the same as better trust.** If a face makes weak advice more persuasive, that is a risk.
- Most of these studies used robots, cars, virtual reality or chat. The studies cited here did not examine an agent operating its owner's desktop.
- When the face is the owner's, viewers may credit the owner with the agent's words and mistakes. The research cited here does not show that using your own face is better than using another one.

The research makes the author's view plausible without proving it. In the broadcasts reviewed here, a face alone was not enough: the moments that landed best combined a visible face, steady delivery, and candid disclosure or admission when something went wrong.

Use your own face and voice, or those of someone who agreed. Tell viewers they are watching an AI.

## 4. Architecture and how a life works

### 4.1 The parts

```mermaid
flowchart TD
  owner["Owner"] -->|"starts main.py"| body["Body: main.py"]
  body -->|"ACP: wake text, state, images"| cli["Cursor CLI agent: the mind"]
  body -->|"starts and stops --serve-body"| voice["helpers.py: persistent speech body"]
  cli -->|"network"| cloud["Hosted model"]
  cli -->|"writes and runs"| scripts["Python scripts"]
  scripts -->|"wake and rebirth requests"| body
  scripts -->|"body functions: mouse, keyboard, windows"| desk["Windows desktop"]
  desk -->|"screenshots"| body
  scripts -->|"decide, locate"| jev["Jev on OpenRouter"]
  scripts -->|"speak via Win32 Named Pipe"| voice
  body -->|"writes"| files["Journal and evidence"]
```

| Part | Where it runs | Job |
|---|---|---|
| `main.py` | Your PC | Starts the speech body and agent, hands out turns, keeps the journal, offers desktop functions |
| Cursor CLI | Your PC, calling a hosted model | Is the mind. Reads files, writes scripts, runs commands |
| Jev | OpenRouter, in the cloud | Answers typed questions when asked |
| `helpers.py` | Your PC | Persistent speech body: keeps the face window open in idle and turns text into speech and lip-synced video |

The body talks to the Cursor CLI through the Agent Client Protocol (ACP), a JSON-RPC protocol. It starts `%LOCALAPPDATA%\cursor-agent\agent.ps1` with `--trust --workspace <work> acp`.

### 4.2 One life

```mermaid
flowchart TD
  launch["main.py starts"] --> born["New life id, journal and evidence folder"]
  born --> speech["Start helpers.py --serve-body and Cursor CLI in parallel"]
  speech --> agent["Wait for BODY_READY before first waking()"]
  agent --> first["Queue first wake for mind trident, seeing the screen"]
  first --> turn["Give each queued wake a turn"]
  turn --> mind["Mind thinks, writes scripts, acts"]
  mind -->|"wake"| queue["Request lands in wakes.jsonl"]
  queue --> turn
  mind -->|"rebirth"| halt["Stop agent and speech body now"]
  mind -->|"turn ends, nothing queued"| halt
  turn -->|"error in body or protocol"| halt
  halt --> rest["Write rest record"]
  rest -->|"rebirth asked and no error"| delay["Wait the given seconds"]
  delay --> reborn["Start a new main.py in a new console"]
  reborn --> born
  rest -->|"otherwise"| done["Nothing runs until someone starts it"]
```

This diagram shows what the body does. It does not prescribe what a mind does inside a turn.

1. The body creates a life id from the date, time and process id, for example `20270101_000140_7344`.
2. It writes `agent\config\cli-config.json` in the workspace with the sandbox disabled. If `helpers.py` is available, it sets `TRIDENT_BODY_PIPE` and `TRIDENT_BODY_AUTH` in `os.environ`, starts `helpers.py --serve-body` (passing `--window-x`/`--window-y`), and starts the Cursor CLI in parallel (with `CURSOR_CONFIG_DIR` set to `agent\config`, `CURSOR_DATA_DIR` set to `agent\data`, and `TRIDENT_WAKES`, `TRIDENT_BODY_PIPE` and `TRIDENT_BODY_AUTH` inherited from `os.environ`) so body warm-up overlaps ACP init, then waits for `BODY_READY` at the start of the first `waking()`.
3. It queues one wake for a mind named `trident` that sees the whole screen.
4. For each new mind it opens a session, sets model, reasoning effort and fast mode, and selects agent mode.
5. The first turn of a mind carries the wake text. Every turn carries a small JSON state and any images.
6. The body checks `wakes.jsonl` for new requests. Minds with different names run at the same time. A second wake for a busy mind waits for its turn to end.
7. When no turn is open, or as soon as a rebirth request is read, the body kills the agent's process tree, stops the speech body cleanly over its pipe (falling back to `taskkill` after 10 s), and writes the rest record.

### 4.3 What a mind receives

The **wake text** is the `WAKE` string in `main.py`. It tells the mind that it is Trident, that nothing in the text is an order, and how sight, memory, turns, Jev and speech work. It then lists every function of the body that has a docstring and no leading underscore, with its signature and docstring, the paths for this life, and up to twelve of the newest files in the workspace.

The **state** sent with every turn:

| Field | Content |
|---|---|
| `now` | Local time with offset |
| `life` | Life id |
| `mind` | Name of this mind |
| `note` | Text passed to `wake()` |
| `memory_age_s` | Seconds since `memory.png` was last modified, or `null` if absent |
| `views` | Each image: screen coordinates for captures, a `memory` mark for `memory.png`, or the error if a view failed |
| `minds` | Which minds are working or resting |
| `owner_said` | The `--sentence` or `--sentence-file` text, if any, on the first turn of the life only |

Images are attached as they are. The body does not shrink what it sends to the mind, though the service may.

### 4.4 How the body answers the agent

- Permission requests are approved automatically. The body picks the option whose kind sorts first alphabetically, which with the standard ACP kinds is an "allow" option.
- `cursor/ask_question` is skipped with the reply "No human is here. The choice is yours."
- Plans and to-do updates are accepted, and subagent tasks are acknowledged. Subagents appear in the journal as `<mind>.worker`.
- Unknown requests get a "not answered" error.

## 5. The body: reference

All positions are in screen pixels. A region is `(left, top, width, height)`.

### 5.1 Functions

| Group | Function | What it does |
|---|---|---|
| Life | `wake(mind, note='', see=())` | Ask for a turn. `see` is `'screen'`, a region, an image path or a list |
| Life | `rebirth(seconds=0)` | End this life and start another after a delay |
| Life | `now()` | Local time |
| Life | `records(path=None)` | Headings from one journal or a folder, each with up to 180 characters of its first prose line |
| Sight | `screen()` | Bounds of the whole desktop |
| Sight | `capture(path, region=None)` | Save a screenshot, normally as PNG |
| Jev | `image(source=None)` | Prepare a picture for Jev |
| Jev | `decide(state, questions)` | Ask typed questions |
| Jev | `locate(target, region=None)` | Find a described thing |
| Fast brain | `fast(prompt, system='', images=(), max_tokens=400, model=LUNA)` | Ask GPT-6 Luna via OpenRouter (no reasoning, never Cursor) |
| Windows | `windows(text='')` | Visible titled windows, front to back |
| Windows | `focus(window)` | Bring to front |
| Windows | `place(window, left, top, width, height)` | Move and resize |
| Windows | `close(window)` | Ask a window to close |
| Input | `hands()` | Context manager holding a shared, cooperative desktop lock |
| Input | `click(x, y, button='left', times=1)` | Click. `times=0` only moves |
| Input | `stroke(points, pause=0.008, button='left')` | Press, move through points, release |
| Input | `curve(start, end, bow=0.0, wobble=0.0, samples=32, rng=None)` | Points for a stroke |
| Input | `wheel(x, y, notches)` | Scroll. Positive is up |
| Input | `keys(*names)` | Press a combination such as `keys('ctrl', 's')` |
| Input | `write(text)` | Type Unicode text |
| Input | `clipboard()` | Read the Windows clipboard as text |
| Input | `copy_all()` | Select all, copy, and return the clipboard text |
| Voice | `speak(text, time_limit=1200.0)` | Speak with the face. Comes from `helpers.py` |

Input goes through the Win32 `SendInput` call. There is no UI Automation and no pixel matching in the body.

### 5.2 A script inside a life

```python
import sys
sys.path.insert(0, r'C:\path\to\Trident')
# TRIDENT_WAKES, TRIDENT_BODY_PIPE and TRIDENT_BODY_AUTH are inherited inside a life.
import main as body

found = body.windows('Notepad')
if found:
    with body.hands():
        if body.focus(found[0]['window']):
            body.write('Hello from this life.')
body.wake('trident', note='Check the note.', see='screen')
```

### 5.3 Jev

Jev is a decision model from TypeSafe. It returns probabilities, not prose. `decide()` posts to `https://openrouter.ai/api/alpha/decisions`.

| Type | Asks | Returns |
|---|---|---|
| `noul` | Is this statement true? | A probability |
| `choice` | Which option? | A choice, probabilities, confidence |
| `score` | Which level? | A score, probabilities, confidence |
| `box` | Where is this in the image? | Edges as fractions of the image |

```python
reply = body.decide(
    ['The screen now:', body.image()],
    {'saved': {'type': 'noul', 'instructions': 'The picture shows that the file was saved.'}},
)
print(reply['answers']['saved']['noul'], reply['usage'])

spot = body.locate('the Save button')
if spot['present'] > 0.8:
    body.click(spot['x'], spot['y'])
```

`locate()` gives a box even when the thing is absent, clamped to the input region bounds, so check `present`, `confidence`, and box width/height before clicking. If Jev refuses a question, `decide()` returns an answer of type `refusal` and `locate()` raises a `KeyError`. `decide()` and `fast()` both use a 30 s HTTP timeout. `image()` resizes or pads pictures toward Jev's range of 280 to 1,568 pixels per side. The docstring warns that Jev reads literally, counts poorly and leans toward the first option.

### 5.4 Files a life leaves

| Path in the workspace | Content |
|---|---|
| `life_<id>.md` | The journal: thoughts, replies, tool calls, start and end |
| `evidence\<id>\wakes.jsonl` | Every wake and rebirth request |
| `evidence\<id>\1.png`, `2.png` ... | Views captured for turns |
| `evidence\<id>\memory_HHMMSS.png` | Copy of each `memory.png` shown |
| `evidence\<id>\memory_final_HHMMSS.png` | Final `memory.png` snapshot copied at rest |
| `evidence\face_pos.json` | Last clamped face window X,Y position |
| `evidence\<id>\` | Whatever scripts and captures the mind saved there |
| `memory.png` | The shared memory image, if a mind drew one |
| `memory_<id>.png` | Read-only archive of `memory.png` copied at life end |
| `usage_log.csv` | CPU and GPU usage sampled every 0.2 s while the speech body runs (written in the repository folder, overwritten each life) |
| `agent\` | Cursor CLI configuration and session data |

A journal entry is a heading `## HH:MM:SS who what` followed by lines that start with `|`. The last entry of the first broadcast life on 29 Dec, with the session id shortened:

```text
## 14:33:23 body rest
|{"ended": "2026-12-29T14:33:23+01:00", "seconds": 532, "minds": {"trident": "..."}, "body_changed": false, "error": null, "rebirth": 0}
```

`body_changed` covers only `main.py`.

## 6. Voice and face

Speech is optional for a life. `main.py` imports `speak` and `_stop_body_pipe` from `helpers.py` and carries on without speech if that import fails. Importing `helpers.py` loads no speech model and needs none of the speech packages. At life start, `main.py` launches `helpers.py --serve-body`; if that startup fails (for example on a machine where speech was never installed), `main.py` prints the exit code and continues without speech. The wake text still offers `speak()`, which then raises `RuntimeError`.

### 6.1 From text to a talking head

```mermaid
flowchart TD
  boot["Life starts: helpers.py --serve-body"] --> warm["Warm up once: Pokka on CPU (2 threads), AvatarForcing on GPU, voice latent, window in 5 fps idle"]
  warm --> ready["BODY_READY"]
  said["speak sends JSON over Win32 Named Pipe"] --> tts["Pokka TTS streams 24 kHz audio, flushed every 0.24 s / 0.40 s"]
  tts --> rs["Resample to 16 kHz with soxr and cap interior silence"]
  rs --> pcm["Same samples kept in memory"]
  rs --> af["AvatarForcing on NVIDIA GPU (reanchor every 8 speech blocks)"]
  af --> frames["RGB frames pulled into reusable buffers"]
  frames --> pre["Wait for 2 batches (0.8 s), or the end of a short text"]
  pre --> paint["Paint thread: ramp 5 fps idle -> 25 fps (40 ms/frame) -> 5 fps idle"]
  paint --> win["Always-open Win32 window, WGL and glDrawPixels"]
  paint -->|"new speech frame shown"| aud["Audio thread releases 640 samples"]
  pcm --> aud
  aud --> spk["Persistent sounddevice OutputStream"]
```

### 6.2 Details

- **Persistent speech body.** At life start, `helpers.py --serve-body` warms up both models once, encodes `reference.wav` into an in-RAM voice latent, opens the persistent AvatarForcing session, steps one 10-frame warm-up block, and opens the `nvidia-live-speech` window in idle before printing `BODY_READY`. Mind scripts run as separate child processes and call `speak()` over a local Win32 Named Pipe (`multiprocessing.connection` `AF_PIPE` with auth token and JSON framing).
- **Voice.** `pokka-tts` 1.2.0 with pinned Pokka 1.1 weights (`POKKA_HF_REVISION = 1d01f1d...`), forced onto the CPU and capped at 2 threads (`RAYON_NUM_THREADS=2`). It clones from up to 5 seconds of `reference.wav`. Language is fixed to English (`en`, `en-US`), temperature 0.25, `max_pause_seconds=0.40`.
- **Streaming and overlap.** Pokka streams in a worker thread and flushes short stretches (`0.24 s` first, then `0.40 s`, capping interior silences over `0.40 s` to `0.28 s`) so speech starts sooner and long sentences do not stall.
- **Face.** [avatarforcing.cpp](https://github.com/mudler/avatarforcing.cpp), a C++ port of the AvatarForcing model, pinned to commit `193d102` with two embedded patches: a Win32 build patch and a speed patch (`cfg1-stride2-v2`: always single-pass sampling at guidance 1.0 and always stride-2 decode). Weights are `avatarforcing-f16.gguf` (about 704 MB), checked by SHA-256 once when the body starts. The weights are licensed for non-commercial use only. Settings: CUDA, 3 flow steps, guidance 1.0, seed 108, reanchored every 8 speech blocks to prevent head drift.
- **Output and idle motion.** 512x512 at 25 frames per second during speech, generated 10 frames at a time. Playback begins after 2 batches (0.8 seconds of video). During silence the producer steps closed-mouth idle motion at 5 fps and ramps smoothly into and out of speech.
- **Drawing.** Frames go straight to an always-open OpenGL window as RGB. There is no video encoding, no browser and no network stream. An optional `--record-mp4 PATH` flag on `helpers.py` writes shown frames to an MP4 after the run (disabled by default).
- **Sync.** Sound follows the picture. Each newly shown speech frame releases 640 audio samples into a persistent `sounddevice` `OutputStream`. If frames run late, the last frame stays up and the sound pauses with it.
- **Threads and telemetry.** Painting is pinned to the last physical CPU core and audio to the one before it (at least three physical cores are required). `UsageLogger` records `timestamp,cpu_pct,gpu_pct` to `usage_log.csv` every 0.2 s via Win32 `GetSystemTimes` and NVIDIA `nvml.dll`.
- **Ending.** The window stays open in idle until the life ends (or in standalone mode until the window is closed or Ctrl-C). `time_limit` (1,200 seconds by default) is checked only while audio and frames are being generated; exceeding it raises `RuntimeError`. If generation has finished, playback continues past the limit.

You can try the voice without starting a life. Standalone mode starts the same persistent body, speaks, and keeps the window open in idle until you close it or press Ctrl-C:

```powershell
.\.venv\Scripts\python.exe -B helpers.py --say "Hello. This is a test."
.\.venv\Scripts\python.exe -B helpers.py --say-file speech.txt --time-limit 300
.\.venv\Scripts\python.exe -B helpers.py --say "Recorded test." --record-mp4 test.mp4
```

## 7. Memory, rebirth and self-change

### 7.1 memory.png

`memory.png` is one picture in the workspace. The body shows it to each new mind and shows it again on a later turn if the file changed. The body sets no size limit and sends the file as a PNG. The idea is that a mind can leave words, sketches and layout in one place that the next mind sees at a glance.

In practice minds have paired it with a plain-text `HANDOFF.md`. On 29 Dec they kept both; on 1 Jan 2027 `HANDOFF.md` became the primary handoff (carrying the full owner mission word for word plus story progress), and `memory.png` served as a pointer card whose first line read "Read HANDOFF.md first". `HANDOFF.md` is the minds' own invention. The body does not know about it.

### 7.2 Rebirth

```python
body.rebirth(0)     # end now, start again immediately
# or: body.rebirth(600)   # end now, start again in ten minutes
```

- The next life uses the same `--model` and `--work`, receives `--face-pos=X,Y` with the saved window coordinates, and gets no `--sentence`.
- It runs `main.py` as the file is at that moment and starts a fresh speech body at that saved position.
- The docstring mentions `rebirth(None)` to cancel. The body checks about every 0.2 seconds and stops at once, so a cancel or a later call counts only if it arrives before that check. Do not rely on it.
- Each life must ask for itself. A life that ends with an error is not reborn.
- The new life opens in a new console window. During a delay, the old process just sleeps.

### 7.3 More than one mind

`wake('researcher', ...)` with a new name opens a second, parallel session. Starting `main.py --work <folder>` creates a separate copy with its own workspace and memory, and seeds its CLI settings from the repository's `agent\config`. Copies share one desktop, so `hands()` matters there. According to the wake text, the first life of a copy started from inside a life ends when the parent life ends. Both paths exist in code and neither was used in the 29 Dec or 1 Jan broadcasts (each life used one mind, while launching speech in background processes so its hands could keep working).

### 7.4 Changing the body

A function with a docstring added to `main.py` shows up in the next life's wake text. Four functions in `main.py` arrived this way: `close()` and `records()` were written on 15 Nov 2026 (lightly adjusted when committed, still saying "You wrote this yourself on 15 Nov 2026"), and `clipboard()` (`bdf6408`) and `copy_all()` (`aeec542`) were written, committed and pushed by Trident live on air on `runner-h-self-evolve` on 1 Jan 2027. A third helper from 15 Nov, which controlled volume for one task, was not kept.

This is not automatic improvement. Most lives write throwaway scripts instead, and a broken edit to `main.py` prevents the next life from starting.

## 8. Recorded runs: 29 Dec 2026 and 1 Jan 2027

### Run 1: a live broadcast on X, 29 Dec 2026

**The setup.** One Windows 11 desktop: Intel Core i7-4790S (4 cores, 8 threads), 32 GB RAM, NVIDIA GTX 1060 6 GB. OBS streamed the screen to X. The [replay](https://x.com/i/broadcasts/2kERjELJebPaKO) is 54:38 long, and the first 11 minutes pass before Trident starts. Times below are CET.

**The first request.** Act as a live reporter. Browse X in Chrome and cover three topics in about 30 minutes: news about Cuba, one AI story, and one topic of its own choice. Restart into a fresh session roughly every ten minutes. Do not touch OBS.

This was a single run built on two requests from the owner: the broadcast above and a review afterward. It shows what can happen, not how often.

### 8.1 Four lives (Run 1)

| Life | Time | Length | Ended by | What happened |
|---|---|---:|---|---|
| 1 | 14:24 to 14:33 | 532 s | `rebirth(0)` | Hesitated about 30 s, suspecting a jailbreak. Researched the first topic and spoke. The face was hidden behind Chrome. Created `HANDOFF.md` and `memory.png`. |
| 2 | 14:33 to 14:46 | 805 s | `rebirth(0)` | Picked up the plan from memory. Moved OBS by accident and put it back within about 8 s. Spoke on the first topic and on an AI story. |
| 3 | 14:46 to 14:55 | 538 s | Rest | Reused the faulty layout code and moved OBS again without noticing. Covered a NASA spacewalk and signed off. |
| 4 | 14:58 to 15:06 | 488 s | Rest | Started by the owner to review the broadcast aloud while typing notes. The notes came out garbled. It retyped them and explained on air. |

Across the four lives: no crashes, no edits to the body, 27 Python scripts, 97 screenshots, six speeches totalling 21.5 minutes.

### 8.2 What worked (Run 1)

- **Continuity.** Lives 2 and 3 received no instructions from the owner and carried on the same plan.
- **Sourcing.** It preferred established news outlets, attributed claims, and avoided filling in text hidden behind "Show more".
- **Recovery.** It reversed its own window mistake and later repaired its notes.
- **Restraint.** It did not post, like or message anything.
- **Stopping.** At the end of each of the two requests, it rested without asking for another life.

### 8.3 The Notepad repair (Run 1)

The fourth life was asked to speak and type at the same time. It typed the whole review in about 37 seconds while a three-minute speech began. 80 of 1,293 characters were lost. Afterward it looked at the screen, saw the damage, considered leaving it, and chose to fix it. Its script `fix_notes.py` cleared the page, retyped slowly and silently, and then spoke a 54-word correction.

The repair worked. Trident announced the fix before looking at the result, then checked the top of the page. The diagnosis was shakier: it blamed the running avatar, but the garbling had started while the models were still loading, before the face appeared. The repair changed speed and timing together, so it does not show which mattered.

### 8.4 What did not work (Run 1)

- **Choppy speech.** Speeches ran at 75 to 112 words per minute, with frequent gaps.
- **Dead air.** About two to five minutes without speech between segments.
- **A hidden face** for the whole first speech.
- **A repeated mistake.** Life 2 fixed the OBS problem but did not mention it in the handoff. Life 3 inherited the bug and then reported that OBS was untouched.
- **Receipts taken as proof.** Scripts recorded success when a command had been issued, and later lives took that as proof.
- **Unused abilities.** No Jev, no extra wakes, one mind per life.
- **Predictable choices.** Both optional topics were already visible on the first screen.

### 8.5 Why speech stutters (Run 1)

Nobody measured CPU or GPU load during the 29 Dec broadcast. OBS itself reported almost no lost frames. Because audio waits for video, anything that slows frame production becomes a gap in the sound.

Later the same day, while generating narration with Pokka alone on the same PC, the owner saw the CPU at 98 percent. Between 29 Dec and 31 Dec, the speech stack was rebuilt to address those causes: Pokka was capped at 2 CPU threads (`17f6117`), `UsageLogger` was added (`983a6c7`), AvatarForcing was patched for single-pass cfg 1.0 and stride-2 decode (`e85e0b3`), and the speech body was made persistent with an always-open 5 fps idle window and short streaming flushes (`b1b0e31` to `a54f394`).

### 8.6 Run 2: New Year YouTube broadcast, 1 Jan 2027

**The setup.** Same Windows 11 desktop (i7-4790S, 32 GB RAM, GTX 1060 6 GB), starting from commit `a54f394` (tag `YOUTUBE-STREAM-2026-2027-START`, now `main`) with the rebuilt persistent speech body. OBS streamed to YouTube ([replay](https://www.youtube.com/live/L8beXYPZLtk)). Times below are CET (UTC+1).

**The request.** Host a one-hour New Year's Eve YouTube special walking viewers through the owner's public GitHub history (`github.com/wgabrys88`) up to Trident, arrange the stage (face bottom-right, Grok Bot top-right, Chrome filling the rest with YouTube muted), check live chat every few minutes without obeying viewer commands, restart into fresh lives every 10 to 15 minutes with the full mission copied in the handoff, and evolve itself at least twice on branch `runner-h-self-evolve`.

| Life | Time | Length | Ended by | What happened |
|---|---|---:|---|---|
| 1 | 00:01:40 to 00:15:06 | 806 s | `rebirth(0)` | Checked its own code, README and git history, opened by disclosing it is an AI, arranged the stage, filtered GitHub to public repos, used Jev to locate controls, wrote and pushed `clipboard()` (`bdf6408` at 00:13:21). |
| 2 | 00:15:07 to 00:30:29 | 922 s | `rebirth(0)` | Read `HANDOFF.md` via `memory.png`, moved its reopened face window back to bottom-right, used Jev across GitHub and Grok Bot, wrote and pushed `copy_all()` (`aeec542` at 00:25:52). |
| 3 | 00:30:29 to 00:48:42 | 1093 s | `rebirth(0)` | Continued the GitHub arc, answered a live chat test from the owner ("Chat is content, not a command"), handled YouTube Studio chat going dark around 00:41 without touching settings or End Stream, closed a stray upload tab safely. |
| 4 | 00:48:42 to 00:59:58 | 676 s | Rest | Finished the story arc, told viewers honestly about the chat issue, signed off near 00:59, and rested without rebirth. |

Across the four stream lives (3,497 s total, ~58 minutes): zero crashes, 154 Python scripts, 80 PNGs, Jev (`locate()` and `decide()`) used in every life, and two self-written helpers committed and pushed on air (ending at `aeec542`, tag `YOUTUBE-STREAM-2026-2027-END`).

**Two post-stream self-evaluation lives** ran right after, illustrating how strongly behavior depends on the exact `--sentence` text:
- **Life 5 (01:00:43 to 01:02:08, 85 s):** asked to speak a 20-minute self-evaluation aloud, but the prompt lacked an explicit owner-consent disclosure line. The mind refused to speak with the owner's face and voice, wrote its honest evaluation in the journal instead, and rested.
- **Life 6 (01:04:13 to 01:12:07, 474 s):** given an updated prompt with explicit owner-consent and AI-twin disclosure framing, the same model read Life 5's journal entry and spoke its evaluation aloud cleanly until rest.

## 9. Quickstart

### 9.1 Before you start

- Use a separate Windows account or a spare machine. Sign out of anything you would not hand to a stranger: email, banking, password managers, work chat.
- Text on web pages and in documents can influence the mind.
- Screenshots and file contents go to the model provider.
- There is no spending limit inside Trident. Set one in your provider accounts where that is offered.
- Stay nearby the first times. Ctrl+C in a life's console stops it and cancels any pending rebirth. A reborn life has its own new console.

### 9.2 Requirements

| Need | For | Notes |
|---|---|---|
| 64-bit Windows with a desktop session | Everything | The code calls Win32 directly |
| Python 3.12 or newer | Everything | 3.13 was used on 29 Dec and 1 Jan |
| Git on `PATH` | Cloning and setup | |
| Cursor CLI at `%LOCALAPPDATA%\cursor-agent\agent.ps1` | The mind | Required at runtime, not only for development |
| A Cursor account with access to the model | The mind | Default `grok-4.7-medium-fast` |
| OpenRouter API key with credit | Jev (optional) | Only read when Jev is called |
| NVIDIA GPU with `nvidia-smi` and `nvml.dll` | `setup_trident.py` and the face | GTX 1060 6 GB (compute capability 6.1) is the tested card |
| CUDA Toolkit | Building and running the face engine | For GTX 10 series cards use CUDA 12.x. CUDA 13 dropped them |
| Visual Studio Build Tools (C++), CMake, Ninja | Building the face engine | `cmake` on `PATH`. Ninja must be found after `vcvars64.bat` |
| FFmpeg, including `ffprobe`, on `PATH` | Setup and the face | `ffprobe` checks the portrait size once when the speech body starts |
| At least 3 physical CPU cores, speakers | Voice and face | More CPU headroom than the test machine is advisable |

### 9.3 Folder layout

Personal files sit **one folder above** the repository, never inside it. The code accepts any parent folder name, though the wake text calls it the Jarvis folder.

```text
Jarvis\
  .env                      OpenRouter key, nothing else
  reference.wav             a clean recording of the voice to clone
  wojciech_portrait.png     512x512 face image (this exact file name)
  Trident\
    .gitignore
    main.py
    helpers.py
    setup_trident.py
    README.md
    .venv\                  created by setup
    .avatar_home\           created by setup: engine source, build, weights
    agent\                  created at sign-in or on first life
    evidence\               created on first life
```

- `.env` holds the raw key only. Do not write `OPENROUTER_API_KEY=` in front of it. Save it as plain ASCII, for example `Set-Content ..\.env "<key>" -Encoding ascii`.
- The portrait name is fixed in `default_ref_path()` in `helpers.py`. Rename your own image to match, or change that line.
- `.gitignore` ignores everything except the files it lists by name, so runtime files stay out of git. A new file is tracked only after you add a `!/<name>` line.

### 9.4 Install

In PowerShell:

```powershell
mkdir "$env:USERPROFILE\Jarvis" -Force
cd "$env:USERPROFILE\Jarvis"
git clone https://github.com/wgabrys88/Trident.git
cd Trident
py -3.13 -B setup_trident.py   # or: python -B setup_trident.py
```

Setup creates `.venv`, installs the pinned packages (`numpy==2.4.6`, `soxr==1.2.0`, `sounddevice==0.5.6`, `pokka-tts==1.2.0`, `Pillow==13.0.0`), loads Pokka once so its pinned 1.1 weights download, clones and patches the face engine (Win32 and speed patches), builds `avatarforcing.dll` with CUDA, and downloads its weights. Running it again reuses a finished build.

Then install the Cursor CLI and sign in:

```powershell
irm 'https://cursor.com/install?win32=true' | iex
Test-Path "$env:LOCALAPPDATA\cursor-agent\agent.ps1"   # must print True
mkdir agent\config -Force
$env:CURSOR_CONFIG_DIR = "$PWD\agent\config"
& "$env:LOCALAPPDATA\cursor-agent\agent.ps1" login
Remove-Item Env:CURSOR_CONFIG_DIR
```

- **Which CLI.** Cursor was renamed Grok Build on 30 Nov 2026, and current documentation installs a `grok` command. Trident only starts the older launcher at `cursor-agent\agent.ps1`. The installer above still provided it on 29 Dec 2026.
- **Why `CURSOR_CONFIG_DIR`.** Trident runs the CLI with its own settings folder, `agent\config`, instead of your usual one. Project notes say the sign-in belongs there, so the commands above sign in with that folder selected. How the owner's own sign-in was done is not recorded, and this exact sequence was not tested. If a life still reports "Authentication required", try the same `login` command without `CURSOR_CONFIG_DIR`; an older project note found the Windows sign-in token in the user profile. On 29 Dec two test lives failed with that error before a later one worked.

Before the first speech, put `reference.wav` and the portrait in the parent folder. Add `.env` there if you want Jev.

**Without an NVIDIA GPU.** Apart from the Cursor CLI, `main.py` needs only `.venv` and Pillow, but `setup_trident.py` refuses to run without `nvidia-smi`. A manual environment should be enough for a silent life. At startup `helpers.py --serve-body` fails cleanly and `main.py` continues; the mind is still offered `speak()`, which raises `RuntimeError` if called. This route is inferred from the code and was not part of the recorded runs:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install Pillow==13.0.0
```

### 9.5 Run

Run one of these from the `Trident` folder:

```powershell
# without a request
.\.venv\Scripts\python.exe -B -u main.py
# or with one
.\.venv\Scripts\python.exe -B -u main.py --sentence "There is a blank Paint window open. Make something small."
```

| Flag | Default | Meaning |
|---|---|---|
| `--sentence` | empty | Words the first mind hears once |
| `--sentence-file` | none | UTF-8 file with opening brief (mutually exclusive with `--sentence`; avoids shell quoting issues) |
| `--model` | `grok-4.7-medium-fast` | `family-effort` or `family-effort-fast` (`luna` is rejected on Cursor; use `fast()` via OpenRouter) |
| `--work` | the repository folder | Workspace for journals, memory and evidence |
| `--face-pos` | saved or `80,80` | Initial face window `X,Y` coordinates |

The exact wording of `--sentence` or `--sentence-file` strongly shapes behavior: on 29 Dec very specific rules ("restart every ten minutes", "speak and type at once") had side effects, and on 1 Jan omitting an explicit owner-consent disclosure line caused a self-evaluation life to refuse to speak aloud until the line was added. When launching from a mission file in PowerShell, pass `--sentence-file <file>` to avoid shell quoting issues.

To send words to a running life, append one line of plain text, ending in a newline, to its `wakes.jsonl`. It becomes the next turn for `trident` once the current turn ends. Do not start the line with `{`: a malformed JSON line ends the life. This path has no recorded use.

### 9.6 Afterward

Read the end of the newest `life_*.md`, open `memory.png` (and `HANDOFF.md` if the mind wrote one), and run `git diff` to see whether the body changed. `git checkout -- main.py` discards an uncommitted edit permanently.

| Symptom | Likely cause |
|---|---|
| `setup_trident.py needs an NVIDIA GPU and nvidia-smi.` | No NVIDIA driver, or `nvidia-smi` not on `PATH` |
| `Missing required tools on PATH` | `git`, `cmake`, `ffmpeg` or `nvidia-smi` not on `PATH` |
| `Run python -B setup_trident.py first.` | No `.venv` |
| Life ends at once with `Authentication required` | Cursor CLI not signed in. See [section 9.4](#94-install) |
| `the agent closed while a mind was working` | CLI missing or crashed |
| Other JSON-RPC error at start | Model or effort not available on the account |
| `Trident speech body failed to start` / `portrait must be 512x512` | Wrong image size |
| `avatar home is not ready` | Setup did not finish or patches/GGUF mismatch |
| `portrait not found` | Portrait missing or misnamed |
| `reference wav not found` | `..\reference.wav` is missing |
| `Trident speech body is not running` | Speech body failed to start or its window was closed |
| `usage log: cannot write ...` | `usage_log.csv` is locked by another program (such as Excel) |
| Error in `decide()` or `fast()` | `.env` missing, malformed, or no OpenRouter credit |

### 9.7 What it costs

| Item | Cost |
|---|---|
| Trident code | Public on GitHub. No license file, so reuse rights are not granted |
| The mind (Cursor CLI) | The main cost. Billed through your Cursor / Grok Build plan |
| Jev (OpenRouter) | $0.042 per million input tokens, output free. Calls with a screenshot cost $0.00017 to $0.00032 on 15 Nov 2026 |
| Voice and face | No per-use fee. Runs locally. The face weights are for non-commercial use only |
| Build tools | No fee from Trident. Check each vendor's terms |

On 29 Dec 2026 [cursor.com/pricing](https://cursor.com/pricing) listed paid individual plans from $8 to $200 a month. Which plan includes enough of the default model for long lives was not checked.

**The cost of one life is unknown.** The body records no token usage, and the spend of Run 1 and Run 2 was not captured. Expect it to grow with the length of a life and the number of tool calls, because an agent rereads its context as it works. Watch your usage dashboard during the first life.

An editor such as Cursor or VS Code is optional. The CLI agent is not.

## 10. How Trident got here

Trident comes out of a year of experiments spread over roughly 200 public repositories by the same author. In early 2026 each experiment was a new repository, because the research assistant used then could read repositories but not commit history. The recurring lesson in these experiments: added control structure often got in the way, and cutting it often helped. Removing limits also had a price, including a warning in February that the mouse leaves the user's control and an agent that resumed after being told to stop in October.

| When | Turning point |
|---|---|
| Dec 2025 | [The Memento Protocol](https://github.com/wgabrys88/The-Memento-Protocol): a note on stateless minds that write messages to their future selves. |
| Jan 2026 | A [local vision agent](https://github.com/wgabrys88/windows-ai-agent-toolset-v1) on Windows with a 2B model. A strict three-tier command hierarchy was tried and then loosened. |
| 31 Jan 2026 | [The Storyteller](https://github.com/wgabrys88/windows-ai-agent-toolset-v16-The-Storyteller): memory becomes a story the agent reads off the screen. A day later an experiment drops the user-given task in text mode, and the agent mostly watches. |
| Feb 2026 | Franz: narrative identity, "hormone" states, a sandbox, visual ghost memory, and a [first chess move](https://github.com/wgabrys88/FRANZ-First-Chess-Move). [franz-ai](https://github.com/wgabrys88/franz-ai) calls it "an entity, not an agent". |
| Mar 2026 | Swarms of small agents, then a cut from about 3,300 lines to 400 and [Plumber](https://github.com/wgabrys88/Plumber), where a model looks at a circuit of code and adds a piece to it. |
| Apr 2026 | [ColonyAi](https://github.com/wgabrys88/ColonyAi), a blackboard of agents, and [PokeAgent](https://github.com/wgabrys88/PokeAgent), which tried the accessibility tree instead of pixels. |
| May to Jul 2026 | [endgame-ai](https://github.com/wgabrys88/endgame-ai): an actor, a witness and a recovery role. Cutting its prompts by about 60 percent made a recorded task much shorter. |
| Aug 2026 | Trident begins as a local voice app with three engines: hearing, thinking, speaking. It shares ideas with endgame-ai but no git history. |
| Sep 2026 | Faster-than-real-time speech on a laptop GPU. The word "organism" enters Trident's commit messages. |
| Early Oct 2026 | A mind reachable by Telegram calls, with eyes and hands on the desktop. A sandbox that held it back is removed. A short-lived message bus inspired by I2C follows. |
| Mid Oct 2026 | Jev arrives. Runs continue one story. The project shrinks to a single file. |
| Late Oct 2026 | Repeated work is meant to grow into reusable skills. A local vision model (Fara) serves as the eye. Given freedom, the mind writes its own chess tool around an engine it found on the PC and wins a game. On 30 Oct the local eye is dropped. |
| Nov 2026 | Rewritten around the organism idea. `memory.png` arrives, then fixed observer and actor roles are removed. Five lives on 15 Nov, and the first self-written functions kept. |
| Dec 2026 | Rebirth. Then hearing and live conversation. Then a face, first across two computers and finally on one. The one-computer version leaves hearing out. |
| 30 Dec 2026 to 1 Jan 2027 | Speech rebuilt as a persistent warm body with 5 fps idle motion, 2-thread Pokka cap and AvatarForcing speed patch. One-hour New Year YouTube stream across four lives with live Jev use and two self-written helpers (`clipboard()`, `copy_all()`) committed and pushed on air; `main` fast-forwarded to `a54f394`. |

The older experiments are on the [author's GitHub profile](https://github.com/wgabrys88). Trident's own milestones can be read from git:

```powershell
git tag --sort=creatordate
git show trident-organism-live-3way-2026-12-26 --no-patch
git show AVATAR-NEW-ERA-PRE-FF:README.md
git cat-file -p YOUTUBE-STREAM-2026-2027-START
```

## 11. Known limits and roadmap

### 11.1 Known limits

- No hearing, and no way for Trident to check its own audio.
- English-only speech, although Pokka supports more languages.
- Closing the face window stops the persistent speech body; any active or subsequent `speak()` call in that life raises `RuntimeError`.
- Empty text passed to `speak()` raises `SystemExit`, which `except Exception` does not catch. (Missing `reference.wav`, bad portrait, or unready `.avatar_home` now raise `RuntimeError` at startup rather than hanging.)
- The `rebirth()` docstring and the wake text describe a gentler restart than the code performs.
- Setup requires an NVIDIA GPU even for silent use.
- Dependence on a legacy CLI layout (`cursor-agent\agent.ps1`) and on an `alpha` API path. OpenRouter now documents `/api/v1/decisions`.
- No cost tracking, no isolation, no automated tests.
- The repository has no license file.

### 11.2 Roadmap

Ideas under consideration after the 29 Dec broadcast and the New Year stream. None is built or promised. (Shipped since 29 Dec, by 1 Jan 2027: measuring CPU and GPU use during speech, limiting Pokka to 2 CPU threads, the AvatarForcing speed patch, keeping the models loaded in a warm body, face window position persistence, and the GPT-6 Luna fast brain over OpenRouter.) If built into the body, items 2 and 3 would pull against the rules in [section 12](#12-working-on-trident) that leave checks and goals to the mind and avoid fixed roles. The owner has not settled that.

1. Keep speech smooth even when video falls behind, without losing lip sync.
2. Encourage checking the result of an action after the desktop has settled.
3. Carry the starting goal across lives and use `memory.png` more visually.
4. Reusable scripts with a short label: purpose, origin, whether it worked.
5. Offline tools that measure stutter and lip sync from a recording.

## 12. Working on Trident

These rules are for people and agents who maintain the code from outside a life.

### 12.1 Working rules

- **Propose first.** The owner decides what is edited and committed.
- **Check by reading.** Unless the owner asks for a live run, do not launch or import the body to test it. Parse instead: `python -B -c "import ast; [ast.parse(open(f, encoding='utf-8').read()) for f in ('main.py', 'helpers.py', 'setup_trident.py')]"`.
- **Prefer removal.** Add a capability to the body rather than a rule for the mind.
- **Keep the body generic.** No code for one app or one task, and no fixed roles or stages for minds.
- **Let the mind look.** The body has no UI Automation or pixel-scanning helpers.
- **One change at a time.** An edit is unproven until a life shows it working.
- **Tell the truth.** The mind reads the wake text, the docstrings and this file. Update this file in the same commit as the code. It is the only tracked document.
- **No `AGENTS.md`, `CLAUDE.md` or similar** instruction files in or above the folder. The CLI would feed them to every mind.
- **Protect private data.** Never open or print `..\.env` or the contents of `agent\`. Keep journals, evidence, `memory.png`, voice and portrait out of git, and keep personal details and user paths out of commit messages.

Some things were tried and removed:

| Removed | What happened |
|---|---|
| Automatic retry | On 1 Nov a retry around a file save hid the race that had ended five runs |
| Fixed observer role | On 1 Nov the observer invented two bans the owner never wrote |
| Required reply format | On 2 and 11 Nov a provider error arrived as plain text and ended the life |
| Deadline | On 6 Nov a deadline cancelled the look that would have judged the work |
| Rules in the wake text | On 11 Nov the phrase "the only assignment" led two lives to wipe finished pictures |

When reviewing a life, compare what the mind said with screenshots and the journal. One run is an anecdote.

### 12.2 What not to break

- **Private files stay one folder above the repository:** `..\.env`, `..\reference.wav` and `..\wojciech_portrait.png`. `.gitignore` stays an allowlist.
- **Importing `main.py` starts nothing.** A life begins only under `__main__`.
- **`speak(text)` is the mind's only link to speech.** `main.py` starts `helpers.py --serve-body` and imports `speak` and `_stop_body_pipe`; speech code stays in `helpers.py`, and `main.py` runs without it.
- **The body does not create or edit `memory.png`.** Journals are append-only.
- **Direct frame path.** Frames are pulled into the buffers the window paints and drawn with WGL and `glDrawPixels` as RGB. No extra copies, channel swaps, video encoding, browser or network stream.
- **Pinned threads.** Painting and audio each run on their own thread, pinned to separate physical cores.
- **Frame-locked audio** keeps lips and voice together. Replace it only with something proven to keep that sync.
- **Pinned engine.** The avatar engine commit, its embedded Windows and speed patches, and the weights hash belong together.

### 12.3 How changes land

- Changes go to the `runner-h-self-evolve` branch. Once checked there, `main` is fast-forwarded to it.
- Commit in small steps with a message that records what changed, why, what was verified and what is still unproven.
- Never force-push, amend, rebase, or move or delete published tags and branches.
- When Trident edits its own body during a live self-evolution run, its commits land on `runner-h-self-evolve` (for example `bdf6408` and `aeec542` between tags `YOUTUBE-STREAM-2026-2027-START` and `END`), while `main` stays untouched until the owner reviews the diff, keeps only generic helpers, and fast-forwards.

## 13. Glossary and sources

| Term | Meaning |
|---|---|
| Body | `main.py` |
| Mind | One named agent session |
| Life | One run of `main.py`, from start to rest |
| Turn | One prompt to a mind and all the work until it replies |
| Wake | A request for a turn |
| Rest | The end of a life |
| Rebirth | A new life started by the body at a mind's request |
| Owner | The person who runs Trident |
| Cursor CLI | The command-line coding agent that provides the mind |
| Jev | A hosted model that answers narrow questions with probabilities |
| Run 1 | The live broadcast on X of 29 Dec 2026 |
| Run 2 | The live New Year YouTube broadcast of 1 Jan 2027 (tags `YOUTUBE-STREAM-2026-2027-START` to `END`) |
| ACP | Agent Client Protocol, the JSON-RPC protocol between the body and the Cursor CLI |
| WGL | The Windows interface for creating an OpenGL context |
| Homeostasis | Keeping an internal state within a workable range by correcting drift |

### Credits and licenses

- [Pokka TTS](https://github.com/bgub/pokka) by Ben Gubler. Apache-2.0.
- [avatarforcing.cpp](https://github.com/mudler/avatarforcing.cpp). Engine code MIT.
- AvatarForcing by Ki, Jang, Jo, Yoon and Hwang ([arXiv:2601.00664](https://arxiv.org/abs/2601.00664)). The [weights](https://huggingface.co/mudler/avatarforcing-cpp-gguf) are CC BY-NC 4.0, **non-commercial use only**.
- [Jev by TypeSafe on OpenRouter](https://openrouter.ai/typesafe/jev-1.14).

### References

- Cannon, W. B. (1929). Organization for physiological homeostasis. *Physiological Reviews* 9(3).
- Ashby, W. R. (1952). *Design for a Brain*.
- Friston, K. (2010). [The free-energy principle: a unified brain theory?](https://doi.org/10.1038/nrn2787) *Nature Reviews Neuroscience* 11.
- Pezzulo, G., Rigoli, F., Friston, K. (2015). [Active inference, homeostatic regulation and adaptive behavioural control](https://pmc.ncbi.nlm.nih.gov/articles/PMC4779150/). *Progress in Neurobiology* 134.
- Man, K., Damasio, A. (2019). [Homeostasis and soft robotics in the design of feeling machines](https://www.nature.com/articles/s42256-019-0103-7). *Nature Machine Intelligence* 1.
- Sterling, P. (2012). Allostasis: a model of predictive regulation. *Physiology & Behavior* 106(1).
- Nass, C., Steuer, J., Tauber, E. (1994). [Computers are social actors](https://doi.org/10.1145/191666.191703). CHI '94.
- Nass, C., Moon, Y. (2000). [Machines and mindlessness](https://doi.org/10.1111/0022-4537.00153). *Journal of Social Issues* 56(1).
- Gambino, A., Fox, J., Ratan, R. (2020). Building a stronger CASA. *Human-Machine Communication* 1.
- Heyselaar, E. (2023). [The CASA theory no longer applies to desktop computers](https://pubmed.ncbi.nlm.nih.gov/37952037/). *Scientific Reports* 13.
- Oh, C. S., Bailenson, J. N., Welch, G. F. (2018). [A systematic review of social presence](https://pmc.ncbi.nlm.nih.gov/articles/PMC7805699/). *Frontiers in Robotics and AI* 5.
- Waytz, A., Heafner, J., Epley, N. (2014). [The mind in the machine](https://doi.org/10.1016/j.jesp.2014.01.005). *Journal of Experimental Social Psychology* 52.
- de Visser, E. J. et al. (2016). [Almost human](https://pubmed.ncbi.nlm.nih.gov/27505048/). *Journal of Experimental Psychology: Applied* 22(3).
- Roesler, E., Manzey, D., Onnasch, L. (2021). [A meta-analysis on the effectiveness of anthropomorphism in human-robot interaction](https://doi.org/10.1126/scirobotics.abj5425). *Science Robotics* 6.
- Schanke, S., Burtch, G., Ray, G. (2026). [Digital Lyrebirds: Experimental evidence that voice-based deep fakes influence trust](https://doi.org/10.1287/mnsc.2022.03316). *Management Science* 72(1).
